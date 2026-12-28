"""
Access control for property names that are sent by the client, e.g. `book.title` or `books.0.title`.

The names are untrusted, so every part of a dotted name has to stay inside of the component's data. Only
the types which get serialized to the client can be traversed. Anything else (e.g. classes, modules, forms,
model managers, or `Model._meta`) can lead to objects that are shared by the whole process.
"""

from collections.abc import Mapping
from dataclasses import is_dataclass
from typing import Any

from django.core.exceptions import FieldDoesNotExist
from django.db.models import Model, QuerySet

from django_unicorn.components.fields import UnicornField
from django_unicorn.errors import UnicornViewError

try:
    from pydantic import BaseModel as PydanticBaseModel
except ImportError:
    PydanticBaseModel = None  # type: ignore

# Returned when a property name is allowed, but there is nothing there
MISSING = object()


def validate_property_name(property_name: str) -> None:
    """
    Raises an `AssertionError` if any part of the property name is a dunder.
    """

    for part in property_name.split("."):
        if part.startswith("__") and part.endswith("__"):
            raise AssertionError("Invalid property name")


def is_data_object(obj: Any) -> bool:
    """
    Whether `obj` is an instance whose attributes are serialized to the client.
    """

    if isinstance(obj, type):
        return False

    if isinstance(obj, Model | UnicornField) or is_dataclass(obj):
        return True

    if PydanticBaseModel is not None and isinstance(obj, PydanticBaseModel):
        return True

    return callable(getattr(type(obj), "to_json", None))


def is_data_attribute(obj: Any, name: str) -> bool:
    """
    Whether `name` is a data attribute of `obj`, i.e. it is not private and not a method or nested class.
    """

    return is_data_object(obj) and not name.startswith("_") and not callable(getattr(type(obj), name, None))


def check_property_access(obj: Any, name: str, property_name: str) -> None:
    """
    Raises a `UnicornViewError` if the client is not allowed to access `name` on `obj`.

    Args:
        param obj: The component or an object that was reached from the component.
        param name: The part of the property name to look up on `obj`.
        param property_name: The complete property name. Only used for the error message.
    """

    if isinstance(obj, Mapping):
        # Keys are data
        return

    if isinstance(obj, QuerySet | list | tuple):
        allowed = name.isdecimal()
    elif not isinstance(obj, type) and hasattr(obj, "_is_public"):
        # Can assume that `obj` is a component
        allowed = obj._is_public(name)
    else:
        # Let `None` through because an optional field might not be set; there is nothing to reach from it
        allowed = obj is None or is_data_attribute(obj, name)

    if not allowed:
        raise UnicornViewError(f"'{property_name}' is not a valid property name")


def get_property_part(obj: Any, name: str, property_name: str) -> Any:
    """
    Gets one part of a property name from `obj`. Returns `MISSING` if there is nothing there.
    """

    check_property_access(obj, name, property_name)

    if isinstance(obj, Mapping):
        return obj.get(name, MISSING)

    if isinstance(obj, QuerySet | list | tuple):
        return obj[int(name)]

    if obj is None:
        return MISSING

    return getattr(obj, name, MISSING)


def _get_canonical_name(obj: Any, name: str) -> str:
    """
    Model fields can have more than one name, e.g. `author` and `author_id`, or `id` and `pk`.
    """

    if isinstance(obj, Model) and name != "pk":
        try:
            field = obj._meta.get_field(name)
        except FieldDoesNotExist:
            return name

        return "pk" if getattr(field, "primary_key", False) else field.name

    return name


def _peek(obj: Any, name: str) -> Any:
    """
    Gets `name` from `obj`, or `MISSING` for anything that can't be looked up.
    """

    try:
        if isinstance(obj, Mapping):
            return obj.get(name, MISSING)

        if isinstance(obj, QuerySet | list | tuple):
            return obj[int(name)]

        return getattr(obj, name, MISSING)
    except (ValueError, IndexError):
        # `ValueError` is also raised for many-to-many fields when the model isn't saved
        return MISSING


def is_javascript_excluded(component: Any, property_name: str, value: Any) -> bool:
    """
    Whether setting `property_name` to `value` changes anything in `Meta.javascript_exclude`.
    """

    property_name_parts = property_name.split(".")

    for exclude in component._get_javascript_exclude():
        exclude_parts = exclude.split(".")
        obj = component

        for property_name_part, exclude_part in zip(property_name_parts, exclude_parts, strict=False):
            if _get_canonical_name(obj, property_name_part) != _get_canonical_name(obj, exclude_part):
                break

            obj = _peek(obj, exclude_part)
        else:
            # Replacing a whole object also replaces the excluded property inside of it
            if len(property_name_parts) >= len(exclude_parts) or isinstance(value, dict | list):
                return True

    return False
