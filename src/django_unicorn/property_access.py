"""
Access control for property names that are sent by the client, e.g. `book.title` or `books.0.title`.

The names are untrusted, so every part of a dotted name has to stay inside of the component's data. Only
the types which get serialized to the client can be traversed. Anything else (e.g. classes, modules, forms,
model managers, or `Model._meta`) can lead to objects that are shared by the whole process.
"""

from collections.abc import Mapping
from dataclasses import is_dataclass
from types import UnionType
from typing import Any, Union, get_args, get_origin

from django.core.exceptions import FieldDoesNotExist
from django.db.models import Model, QuerySet

from django_unicorn.components.fields import UnicornField
from django_unicorn.errors import UnicornViewError
from django_unicorn.typer import get_type_hints
from django_unicorn.typing import QuerySetType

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


def is_empty_object(obj: Any) -> bool:
    """
    Whether `obj` is used in place of an object that is not set, so there is nothing to reach from it.

    A template variable for a related object that does not exist is an empty string, e.g. `model=flavor.favorite`.
    """

    return obj is None or (isinstance(obj, str) and not obj)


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


def is_component_attribute(component: Any, name: str) -> bool:
    """
    Whether `name` is a public attribute of the component, and not a method or a class.
    """

    return (
        component._is_public(name)
        and not callable(getattr(type(component), name, None))
        and not callable(vars(component).get(name))
    )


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
        allowed = is_component_attribute(obj, name)
    else:
        # Let empty objects through because an optional field might not be set; there is nothing to reach from it
        allowed = is_empty_object(obj) or is_data_attribute(obj, name)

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

    if is_empty_object(obj):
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

    if is_empty_object(obj):
        return MISSING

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


def _find_model_field(model: Model, name: str) -> Any:
    """
    Gets the model field, or relation, that is changed when `name` is set on `model`.
    """

    if name == "pk":
        return model._meta.pk

    for field in model._meta.get_fields():
        if field.auto_created and not field.concrete:
            # Reverse relations, e.g. `book_set`
            if name == field.get_accessor_name():  # type: ignore
                return field
        elif name in (field.name, getattr(field, "attname", None)):
            return field

    return None


def _is_restricted_field(model: Model, name: str) -> bool:
    """
    Whether changing the field does more than change a value on the model.

    Changing many-to-many fields immediately writes to the database, and changing the primary key means that
    another row gets written.
    """

    field = _find_model_field(model, name)

    if field is None:
        return False

    # `pk_fields` has every field of a composite primary key
    primary_keys = getattr(model._meta, "pk_fields", None) or [model._meta.pk]

    return bool(
        field.many_to_many
        or not getattr(field, "concrete", False)
        or getattr(field, "primary_key", False)
        or field in primary_keys
    )


def _is_same_property(obj: Any, name: str, other_name: str) -> bool:
    if name == other_name:
        return True

    if not isinstance(obj, Model):
        return False

    field = _find_model_field(obj, name)

    return field is not None and field == _find_model_field(obj, other_name)


def _holds_model(obj: Any) -> bool:
    """
    Whether `obj` is a model or `QuerySet`, or a field with one of them.
    """

    if isinstance(obj, UnicornField):
        return any(_holds_model(value) for value in vars(obj).values())

    return isinstance(obj, Model | QuerySet)


def _type_hint_holds_model(obj: Any, name: str) -> bool:
    """
    Same as `_holds_model`, but for a property that might not be set yet.
    """

    if isinstance(obj, Mapping | list | tuple | Model | QuerySet):
        return False

    type_hint = get_type_hints(obj).get(name)
    type_hints = get_args(type_hint) if get_origin(type_hint) in (Union, UnionType) else (type_hint,)

    for _type_hint in type_hints:
        if get_origin(_type_hint) is QuerySetType:
            return True

        if isinstance(_type_hint, type):
            if issubclass(_type_hint, Model):
                return True

            if issubclass(_type_hint, UnicornField):
                try:
                    return _holds_model(_type_hint())
                except TypeError:
                    # Can't be created without arguments, so it won't get created from the data either
                    pass

    return False


def _is_unsafe_replacement(obj: Any, name: str, value: Any) -> bool:
    """
    Whether `value` would replace a model, or `QuerySet`, with plain data. The data could be changed without any
    restrictions, and is used to create the model again for `$refresh`.
    """

    if isinstance(value, list | tuple):
        # Allow a `QuerySet` to be emptied
        if not value or all(isinstance(item, Model) for item in value):
            return False
    elif not isinstance(value, dict):
        return False

    if isinstance(obj, Model):
        # Lists are only for many-to-many fields
        return isinstance(value, dict) and getattr(_find_model_field(obj, name), "is_relation", False)

    return _holds_model(_peek(obj, name)) or _type_hint_holds_model(obj, name)


def check_property_writable(component: Any, property_name: str, value: Any) -> None:
    """
    Raises a `UnicornViewError` if the client is not allowed to set `property_name` to `value`.

    Primary keys and many-to-many fields need to be in `Meta.javascript_writable`.
    """

    *parent_names, name = property_name.split(".")
    obj = component
    parent = None
    path = []

    for parent_name in parent_names:
        # Indexes are not part of the names in `Meta.javascript_writable`
        if not isinstance(obj, QuerySet | list | tuple):
            path.append(parent_name)

        check_property_access(obj, parent_name, property_name)
        parent, obj = obj, _peek(obj, parent_name)

    if _is_unsafe_replacement(obj, name, value):
        raise UnicornViewError(f"'{property_name}' can not be replaced")

    is_restricted = isinstance(obj, Model) and _is_restricted_field(obj, name)

    if isinstance(parent, QuerySet) and isinstance(obj, Mapping):
        # Rows from `QuerySet.values()` are dictionaries, but they also get turned into models
        is_restricted = name in ("pk", parent.model._meta.pk.name)

    if is_restricted:
        for writable in component._get_javascript_writable():
            *writable_path, writable_name = writable.split(".")

            if writable_path == path and _is_same_property(obj, name, writable_name):
                return

        raise UnicornViewError(f"'{property_name}' needs to be in `Meta.javascript_writable` to be changed")
