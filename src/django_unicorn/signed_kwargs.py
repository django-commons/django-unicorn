"""
Keeps the arguments that a component got from the template in the page, so that the component can be created again
when it is not in the cache.

The original values are used instead of the component's data because the data can be changed by the client.
"""

import base64
import json
import logging
from typing import Any

from django.apps import apps
from django.db.models import Model

logger = logging.getLogger(__name__)

# Bigger arguments are not worth the increase in page size
MAX_LENGTH = 1024

VALUES_KEY = "v"
MODELS_KEY = "m"
INCOMPLETE_KEY = "x"


def _is_visible(component: Any, name: str) -> bool:
    """
    The arguments are readable by the client, so never include anything that is hidden.
    """

    hidden = {name, f"{name}.pk", f"{name}.id"}

    return component._is_public(name) and not hidden.intersection(component._get_javascript_exclude())


def _encode(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode().rstrip("=")


def pack_kwargs(component: Any, kwargs: dict[str, Any], args: list | None = None) -> str:
    """
    Encodes the arguments of a component. Returns an empty string if there are none.

    This is not signed; it needs to be included in the checksum.
    """

    if not kwargs and not args:
        return ""

    values = {}
    models = {}

    for name, value in kwargs.items():
        if not _is_visible(component, name):
            continue

        # Subclasses would turn into the base type, e.g. a `SafeString` would not be safe anymore
        if value is None or type(value) in (str, int, float, bool):
            values[name] = value
        elif isinstance(value, Model) and value.pk is not None and not value._state.adding:
            models[name] = [value._meta.label_lower, value._meta.pk.value_to_string(value)]

    data: dict[str, Any] = {}

    if values:
        data[VALUES_KEY] = values
    if models:
        data[MODELS_KEY] = models
    if args or len(values) + len(models) < len(kwargs):
        data[INCOMPLETE_KEY] = 1

    packed = _encode(data)

    return packed if len(packed) <= MAX_LENGTH else _encode({INCOMPLETE_KEY: 1})


def unpack_kwargs(packed: str, component_name: str) -> dict[str, Any]:
    """
    Decodes the arguments of a component. Models are loaded from the database.

    The checksum must be validated before calling this.
    """

    if not packed:
        return {}

    data = json.loads(base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4)))
    kwargs = data.get(VALUES_KEY, {})
    is_incomplete = INCOMPLETE_KEY in data

    for name, (label, pk) in data.get(MODELS_KEY, {}).items():
        instance = apps.get_model(label)._base_manager.filter(pk=pk).first()

        if instance is None:
            is_incomplete = True
        else:
            kwargs[name] = instance

    if is_incomplete:
        logger.warning(
            f"'{component_name}' was not in the cache and is created again without some of its template arguments. "
            "Use a cache that is shared between processes to prevent this."
        )

    return kwargs
