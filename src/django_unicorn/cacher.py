import logging
import pickle
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, cast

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


def _get_children(component: "UnicornView") -> "list[UnicornView | PointerUnicornView]":
    """
    Get the children without loading the ones that are only a pointer, which `component.children` would do.
    """

    return vars(component).setdefault("children", [])


def get_loaded_children(component: "UnicornView") -> "list[UnicornView]":
    """
    Get the children that do not have to be loaded from the cache.
    """

    return [child for child in _get_children(component) if not isinstance(child, PointerUnicornView)]


def add_child(parent: "UnicornView", child: "UnicornView") -> None:
    """
    Add a child to its parent, in the place of the pointer to it if there is one.
    """

    children = _get_children(parent)

    for index, existing in enumerate(children):
        if isinstance(existing, PointerUnicornView) and existing.component_cache_key == child.component_cache_key:
            children[index] = child
            return

    if child not in children:
        children.append(child)


def load_children(component: "UnicornView") -> "list[UnicornView]":
    """
    Get all of the children, and load the ones that are only a pointer from the cache.
    """

    children = _get_children(component)
    keys = [child.component_cache_key for child in children if isinstance(child, PointerUnicornView)]

    if keys:
        cached_children = caches[get_cache_alias()].get_many(keys)
        loaded_children = []

        for child in children:
            if isinstance(child, PointerUnicornView):
                cached_child = cached_children.get(child.component_cache_key)

                if cached_child is None:
                    # Will be created again if it is still in the template
                    continue

                cached_child.parent = component
                _prepare_restored(cached_child, component.request)
                loaded_children.append(cached_child)
            else:
                loaded_children.append(child)

        # Keep the same list because it could already be referenced
        children[:] = loaded_children

    return cast("list[UnicornView]", children)


class CacheableComponent:
    """
    Updates a component into something that is cacheable/pickleable. Also set pointers to parents/children.
    Use in a `with` statement or explicitly call `__enter__` `__exit__` to use. It will restore the original component
    on exit.

    Only includes the component itself, instead of all of its parents and children, when `full_tree` is `False`.
    Children that were never loaded from the cache are not included because they can't have changed.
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
            form_attributes: dict = {}
            for attr_name, attr_val in list(vars(component).items()):
                if isinstance(attr_val, BaseForm):
                    form_attributes[attr_name] = attr_val
                    setattr(component, attr_name, None)

            children = _get_children(component)

            self._state[component.component_id] = (
                component,
                request,
                extra_context,
                component.parent,
                children.copy(),
                template_name,
                form_attributes,
            )

            if component.parent:
                if self.full_tree:
                    components.append(component.parent)

                component.parent = PointerUnicornView(component.parent.component_cache_key)

            for index, child in enumerate(children):
                if isinstance(child, PointerUnicornView):
                    continue

                if self.full_tree:
                    components.append(child)

                children[index] = PointerUnicornView(child.component_cache_key)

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
        for component, request, extra_context, parent, children, template_name, form_attributes in self._state.values():
            component.request = request
            component.parent = parent
            component.children = children
            component.template_name = template_name

            # Restore any form instances that were stripped before pickling
            for attr_name, attr_val in form_attributes.items():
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


def _get_loaded_tree(root: "UnicornView") -> "dict[str, UnicornView]":
    """
    Get the components by id, without the ones that were never loaded from the cache.
    """

    tree = {}
    to_traverse = [root]

    while to_traverse:
        current = to_traverse.pop()

        if current.component_id not in tree:
            tree[current.component_id] = current
            to_traverse.extend(get_loaded_children(current))

    return tree


def cache_full_tree(component: "UnicornView", *, exclude: "frozenset[str] | set[str]" = frozenset()):
    """
    Caches a component with all of its parents and children, except for the component ids in `exclude` and
    children that were never loaded from the cache.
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

    tree = _get_loaded_tree(root)

    return {
        component.component_id
        for component in rendered_components
        if tree.get(component.component_id, component) is not component
    }


def _prepare_restored(component: "UnicornView", request: HttpRequest | None) -> None:
    """
    Make a component that comes from the cache usable again.
    """

    if request:
        component.setup(request)

    if component.template_name is None:
        # A `Template` is removed before the component is cached because it can't be pickled
        component._set_default_template_name()

    component._validate_called = False
    component.calls = []


def restore_from_cache(
    component_cache_key: str,
    request: HttpRequest | None = None,
    check_access: Callable[[type["UnicornView"]], None] | None = None,
    component_name: str | None = None,
    parent: "UnicornView | None" = None,
) -> "UnicornView | None":
    """
    Gets a cached unicorn view by key with its parents, and sets the request. Other components in the tree are
    loaded when `children` is used.

    `check_access` is called with the class of the cached component before `setup()` is called on
    anything in the tree. It should raise an exception to prevent the component from being used.

    Returns `None` if there is a `component_name` and the cached component has a different one.

    When there already is a `parent`, only the component is restored.

    Returns `None` if the component, or one of its parents, is not in the cache.
    """

    cache = caches[get_cache_alias()]
    cached_component = cache.get(component_cache_key)

    if not cached_component:
        return None

    if component_name is not None and cached_component.component_name != component_name:
        return None

    if check_access is not None:
        check_access(type(cached_component))

    if parent is not None:
        cached_component.parent = parent
        _prepare_restored(cached_component, request)

        return cached_component

    components: list[UnicornView] = [cached_component]

    while pointer := components[-1].parent:
        cached_parent = cache.get(pointer.component_cache_key)

        if cached_parent is None:
            return None

        components[-1].parent = cached_parent
        add_child(cached_parent, components[-1])
        components.append(cached_parent)

    # Start with the root
    for component in reversed(components):
        _prepare_restored(component, request)

    return cached_component
