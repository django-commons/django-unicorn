import hmac
import inspect
import logging
import re
from collections.abc import Callable, Sequence, Set
from inspect import signature
from pprint import pprint
from uuid import uuid4

import shortuuid
from django.conf import settings
from django.template import engines
from django.template.backends.django import Template
from django.utils.html import (
    _json_script_escapes,  # type: ignore
    escape,
)
from django.utils.safestring import SafeText, mark_safe
from lxml import html

try:
    from cachetools.lru import LRUCache  # type: ignore
except ImportError:
    from cachetools import LRUCache


logger = logging.getLogger(__name__)

function_signature_cache = LRUCache(maxsize=100)


def html_element_to_string(element: html.HtmlElement, **kwargs) -> str:
    """
    Convert an lxml element to a string with unicode encoding.
    """

    result = html.tostring(element, encoding="unicode", **kwargs)

    if "<!--" not in result:
        return result

    # `lxml` does not escape attribute values with an HTML comment. Browsers read the content of some elements
    # as text, e.g. `noscript`, so a closing tag in an attribute would end the element. Serialize a placeholder
    # instead, and replace it with the escaped value.
    replacements = {}
    originals = []

    try:
        for el in element.iter():
            for name, value in el.attrib.items():
                if "<!--" in value:
                    placeholder = f"unicorn-{uuid4().hex}"
                    replacements[placeholder] = str(escape(value))
                    originals.append((el, name, value))
                    el.set(name, placeholder)

        if replacements:
            result = html.tostring(element, encoding="unicode", **kwargs)
    finally:
        for el, name, value in originals:
            el.set(name, value)

    if replacements:
        # Replace all of them at once so that values are never searched for placeholders
        result = re.sub("|".join(replacements), lambda match: replacements[match.group()], result)

    return result


def generate_checksum(data: bytes | str | dict | None) -> str:
    """Generates a checksum for the passed-in data.

    Args:
        data: The raw input to generate the checksum against.

    Returns:
        The generated checksum.
    """

    data_bytes: bytes | None = None

    if isinstance(data, bytes):
        data_bytes = data
    elif isinstance(data, dict):
        data_bytes = str.encode(str(data))
    elif isinstance(data, str):
        data_bytes = str.encode(data)
    else:
        raise TypeError(f"Invalid type: {type(data)}")

    checksum = hmac.new(
        str.encode(settings.SECRET_KEY),
        data_bytes,
        digestmod="sha256",
    ).hexdigest()
    checksum = shortuuid.uuid(checksum)[:8]

    return checksum


def generate_component_checksum(data: dict | None, *, component_id: str | None, component_name: str | None) -> str:
    """
    Generates a checksum for the data of a specific component.

    The id and name are included so that the checksum can't be reused for a component that was never rendered.
    """

    if not isinstance(data, dict):
        raise TypeError(f"Invalid type: {type(data)}")

    # `repr` of a tuple with strings is unambiguous, and the prefix makes sure that it can't match
    # a checksum which was generated for anything else
    return generate_checksum(f"unicorn:component:{(str(component_name), str(component_id))!r}:{data}")


def dicts_equal(dictionary_one: dict, dictionary_two: dict) -> bool:
    """
    Return True if all keys and values are the same between two dictionaries.
    """

    is_valid = all(k in dictionary_two and dictionary_one[k] == dictionary_two[k] for k in dictionary_one) and all(
        k in dictionary_one and dictionary_one[k] == dictionary_two[k] for k in dictionary_two
    )

    if not is_valid:
        print("dictionary_one:")  # noqa: T201
        pprint(dictionary_one)  # noqa: T203
        print()  # noqa: T201
        print("dictionary_two:")  # noqa: T201
        pprint(dictionary_two)  # noqa: T203

    return is_valid


def get_method_arguments(func) -> list[str]:
    """
    Gets the arguments for a method.

    Returns:
        A list of strings, one for each argument.
    """

    # Do not use a bound method in the key because the cache would keep its instance alive. Whether the method is bound
    # is part of the key because the arguments of an unbound method include `self`.
    is_bound = inspect.ismethod(func)
    key = (func.__func__ if is_bound else func, is_bound)

    if key in function_signature_cache:
        return function_signature_cache[key]

    arguments = list(signature(func).parameters)
    function_signature_cache[key] = arguments

    return arguments


def sanitize_html(html: str) -> SafeText:
    """
    Escape all the HTML/XML special characters with their unicode escapes, so
    value is safe to be output in JSON.

    This is the same internals as `django.utils.html.json_script` except it takes a string
    instead of an object to avoid calling DjangoJSONEncoder.
    """

    html = html.translate(_json_script_escapes)
    return mark_safe(html)  # noqa: S308


def is_non_string_sequence(obj):
    """
    Checks whether the object is a sequence (i.e. `list`, `tuple`, `set`), but _not_ `str` or `bytes` type.
    Helpful when you expect to loop over `obj`, but explicitly don't want to allow `str`.
    """

    if isinstance(obj, Sequence | Set) and not isinstance(obj, (str | bytes | bytearray)):
        return True

    return False


def is_int(s: str) -> bool:
    """
    Checks whether a string is actually an integer.
    """

    try:
        int(s)
    except ValueError:
        return False
    else:
        return True


def create_template(template_html: str | Callable, engine_name: str | None = None) -> Template:
    """Create a `Template` from a string or callable."""

    if callable(template_html):
        template_html = str(template_html())

    for engine in engines.all():
        if engine_name is None or engine_name == engine.name:
            try:
                return engine.from_string(template_html)  # type: ignore
            except NotImplementedError:
                pass

    raise AssertionError("Template could not be created based on configured template engines")
