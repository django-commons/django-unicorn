import logging
import pickle
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from django_unicorn.components.unicorn_view import UnicornView

from django.core.cache import caches
from django.forms import BaseForm
from django.http import HttpRequest

from django_unicorn.errors import UnicornCacheError
from django_unicorn.settings import get_cache_alias
from django_unicorn.utils import create_template

logger = logging.getLogger(__name__)

# Components that were cached on their own during the current render; `None` when nothing is being rendered
_rendered_components: ContextVar["list[UnicornView] | None"] = ContextVar("rendered_components", default=None)


class PointerUnicornView:
    """Lightweight placeholder for UnicornView during caching.

    This class is used to break circular references when pickling components.
    It should ONLY be used during cache serialization/deserialization.
    If this class is accessed outside of caching context, it indicates a bug.
    """

    def __init__(self, component_cache_key):
        self.component_cache_key = component_cache_key
        self.parent = None
        self.children = []


class CacheableComponent:
    """
    Updates a component into something that is cacheable/pickleable. Also set pointers to parents/children.
    Use in a `with` statement or explicitly call `__enter__` `__exit__` to use. It will restore the original component
    on exit.

    Only includes the component itself, instead of all of its parents and children, when `full_tree` is `False`.
    """

    def __init__(self, component: "UnicornView", *, full_tree: bool = True):
        self._state: dict = {}
        self.cacheable_component = component
        self.full_tree = full_tree

    def __enter__(self):
        components = []
        components.append(self.cacheable_component)

        while components:
            component = components.pop()

            if component.component_id in self._state:
                continue

            if hasattr(component, "extra_context"):
                extra_context = component.extra_context
                component.extra_context = None
            else:
                extra_context = None

            # Pop the request off for pickling
            request = component.request
            component.request = None

            template_name = component.template_name

            # Pop the template_name off for pickling, but only if it's not a string, aka it's a `Template`
            if not isinstance(component.template_name, str):
                component.template_name = None

            # Strip Django Form instances before pickling — forms contain unpicklable
            # references (e.g. lazily-bound validators) and are only needed for rendering.
            removed_attributes: dict = {}
            for attr_name, attr_val in list(vars(component).items()):
                if isinstance(attr_val, BaseForm):
                    removed_attributes[attr_name] = attr_val
                    setattr(component, attr_name, None)

            # Remove every `QuerySet` that is still the one from the class because pickling it would run the query
            class_querysets = vars(component).pop("_class_querysets", {})
            removed_attributes["_class_querysets"] = class_querysets

            for attr_name, queryset in class_querysets.items():
                if vars(component).get(attr_name) is queryset:
                    removed_attributes[attr_name] = vars(component).pop(attr_name)

            self._state[component.component_id] = (
                component,
                request,
                extra_context,
                component.parent,
                component.children.copy(),
                template_name,
                removed_attributes,
            )

            if component.parent:
                if self.full_tree:
                    components.append(component.parent)

                component.parent = PointerUnicornView(component.parent.component_cache_key)

            for index, child in enumerate(component.children):
                if self.full_tree:
                    components.append(child)

                component.children[index] = PointerUnicornView(child.component_cache_key)

        # Verify all components can be pickled. If any fail, we MUST restore state
        # before raising the exception, otherwise parent/children will be left as
        # PointerUnicornView objects.
        try:
            for component, *_ in self._state.values():
                pickle.dumps(component)
        except (
            TypeError,
            AttributeError,
            NotImplementedError,
            pickle.PicklingError,
        ) as e:
            # Restore state before raising!
            self.__exit__(None, None, None)
            raise UnicornCacheError(
                f"Cannot cache component '{type(component)}' because it is not picklable: {type(e)}: {e}"
            ) from e

        return self

    def __exit__(self, *args):
        for (
            component,
            request,
            extra_context,
            parent,
            children,
            template_name,
            removed_attributes,
        ) in self._state.values():
            component.request = request
            component.parent = parent
            component.children = children
            component.template_name = template_name

            # Restore anything that was stripped before pickling
            for attr_name, attr_val in removed_attributes.items():
                setattr(component, attr_name, attr_val)

            # Re-create the template_name `Template` object if it is `None`
            if component.template_name is None and hasattr(component, "template_html"):
                component.template_name = create_template(component.template_html)

            if extra_context:
                component.extra_context = extra_context

    def components(self) -> list["UnicornView"]:
        return [component for component, *_ in self._state.values()]


def _get_root(component: "UnicornView") -> "UnicornView":
    while component.parent:
        component = component.parent

    return component


def cache_full_tree(component: "UnicornView", *, exclude: "frozenset[str] | set[str]" = frozenset()):
    """
    Caches a component with all of its parents and children, except for the component ids in `exclude`.
    """

    cache = caches[get_cache_alias()]

    with CacheableComponent(_get_root(component)) as caching:
        for _component in caching.components():
            if _component.component_id not in exclude:
                cache.set(_component.component_cache_key, _component)


def cache_component(component: "UnicornView"):
    """
    Caches a component. While something is being rendered only the component itself is cached, and
    `cache_tree_after_render` takes care of the rest of the tree.
    """

    rendered_components = _rendered_components.get()

    if rendered_components is None:
        cache_full_tree(component)
        return

    # Needs to be cached now because the same component can be used again in the same template
    with CacheableComponent(component, full_tree=False):
        caches[get_cache_alias()].set(component.component_cache_key, component)

    rendered_components.append(component)


@contextmanager
def cache_tree_after_render() -> Iterator[None]:
    """
    Caches the full tree once after the outermost component is rendered, instead of once for every child component.
    """

    if _rendered_components.get() is not None:
        # Already inside of another component
        yield
        return

    rendered_components: list[UnicornView] = []
    token = _rendered_components.set(rendered_components)

    try:
        yield
    finally:
        _rendered_components.reset(token)

    roots = {id(root): root for root in map(_get_root, rendered_components)}

    for root in roots.values():
        try:
            cache_full_tree(root, exclude=_get_replaced_ids(root, rendered_components))
        except UnicornCacheError as e:
            logger.warning(e)


def _get_replaced_ids(root: "UnicornView", rendered_components: "list[UnicornView]") -> set[str]:
    """
    Get the ids of components in the tree that were restored from the cache again to be rendered. What is already in
    the cache is newer than the component in the tree.
    """

    tree = {}
    to_traverse = [root]

    while to_traverse:
        current = to_traverse.pop()

        if current.component_id not in tree:
            tree[current.component_id] = current
            to_traverse.extend(current.children)

    return {
        component.component_id
        for component in rendered_components
        if tree.get(component.component_id, component) is not component
    }


def restore_from_cache(
    component_cache_key: str,
    request: HttpRequest | None = None,
    check_access: Callable[[type["UnicornView"]], None] | None = None,
    component_name: str | None = None,
    parent: "UnicornView | None" = None,
) -> "UnicornView | None":
    """
    Gets a cached unicorn view by key, restoring and getting cached parents and children
    and setting the request.

    `check_access` is called with the class of the cached component before `setup()` is called on
    anything in the tree. It should raise an exception to prevent the component from being used.

    Returns `None` if there is a `component_name` and the cached component has a different one.

    When there already is a `parent`, only the component and its children are restored.

    Returns `None` if the component, or one of its parents, is not in the cache.
    """

    cache = caches[get_cache_alias()]
    cached_component = cache.get(component_cache_key)

    if cached_component and component_name is not None and cached_component.component_name != component_name:
        return None

    if cached_component:
        if check_access is not None:
            check_access(type(cached_component))

        roots = {}
        root: UnicornView = cached_component
        roots[root.component_cache_key] = root

        if parent is not None:
            root.parent = parent
        else:
            while root.parent:
                root = cache.get(root.parent.component_cache_key)

                if root is None:
                    return None

                roots[root.component_cache_key] = root

        to_traverse: list[UnicornView] = []
        to_traverse.append(root)

        while to_traverse:
            current = to_traverse.pop()
            if request:
                current.setup(request)

            if current.template_name is None:
                # A `Template` is removed before the component is cached because it can't be pickled
                current._set_default_template_name()

            current._set_class_querysets()
            current._validate_called = False
            current.calls = []

            children = []

            for child in current.children:
                key = child.component_cache_key
                cached_child = roots.pop(key, None) or cache.get(key)

                if cached_child is None:
                    # Will be created again if it is still in the template
                    continue

                cached_child.parent = current
                children.append(cached_child)
                to_traverse.append(cached_child)

            current.children = children

    return cached_component
