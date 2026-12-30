"""
Nested components should be cached once per render, instead of the whole tree for every child component.
"""

import pytest
from django.core.cache import cache
from django.core.cache.backends.locmem import LocMemCache
from django.test import RequestFactory
from tests.views.message.utils import post_and_get_response

from django_unicorn.cacher import (
    PointerUnicornView,
    _rendered_components,
    get_loaded_children,
    restore_from_cache,
)
from django_unicorn.components import UnicornView, unicorn_view

MODULE = "tests.views.message.test_nested_cache"


class TableView(UnicornView):
    template_html = (
        "{% load unicorn %}<div>{{ label }}{% for row in rows %}"
        f"{{% unicorn '{MODULE}.RowView' number=row label=label key=row %}}"
        "{% endfor %}</div>"
    )
    label = "before"
    rows = ()

    def mount(self):
        self.rows = list(range(self.component_kwargs.get("size", 2)))


class RowView(UnicornView):
    template_html = (
        f"{{% load unicorn %}}<div>{{{{ number }}}}{{{{ label }}}}{{% unicorn '{MODULE}.CellView' key='cell' %}}</div>"
    )
    number = 0
    label = ""

    def rename(self):
        self.parent.label = "after"
        self.parent.force_render = True

    def renumber(self):
        self.number = 100

    def renumber_all(self):
        for row in self.parent.children:
            row.number += 100

    def change_in_other_request(self, component_cache_key):
        sibling = cache.get(component_cache_key)
        sibling.number = 200
        cache.set(sibling.component_cache_key, sibling)


class CellView(UnicornView):
    template_html = "<span>{{ clicks }}</span>"
    clicks = 0

    def click(self):
        self.clicks += 1


class DuplicateView(UnicornView):
    template_html = (
        f"{{% load unicorn %}}<div>{{% unicorn '{MODULE}.CellView' %}}{{% unicorn '{MODULE}.CellView' %}}</div>"
    )


class NotPickleableView(TableView):
    def mount(self):
        super().mount()
        self._generator = (i for i in range(1))


class BrokenView(UnicornView):
    template_html = f"{{% load unicorn %}}<div>{{% unicorn '{MODULE}.CellView' %}}{{% unicorn 'missing' %}}</div>"


@pytest.fixture(autouse=True)
def _clear_cache():
    _forget()


def _forget():
    cache.clear()
    unicorn_view.views_cache.clear()
    unicorn_view.constructed_views_cache.clear()


def _render(class_name, component_id="nested", **kwargs):
    component = UnicornView.create(component_id=component_id, component_name=f"{MODULE}.{class_name}", kwargs=kwargs)
    component.render(init_js=True)

    return component


def _call(client, component, method_name, data):
    return post_and_get_response(
        client,
        url=f"/message/{component.component_name}",
        component_id=component.component_id,
        data=data,
        action_queue=[{"type": "callMethod", "payload": {"name": method_name}}],
    )


def _restore(component):
    return restore_from_cache(component.component_cache_key)


@pytest.fixture
def cache_calls(monkeypatch):
    calls = {"get": 0, "set": 0}

    def count(name):
        original = getattr(LocMemCache, name)

        def wrapped(self, key, *args, **kwargs):
            calls[name] += "unicorn:component" in key
            return original(self, key, *args, **kwargs)

        monkeypatch.setattr(LocMemCache, name, wrapped)

    count("get")
    count("set")

    return calls


def test_cache_calls_are_linear(client, cache_calls):
    totals = {}

    for size in (10, 40):
        _forget()
        cache_calls.update(get=0, set=0)
        table = _render("TableView", size=size)
        render = sum(cache_calls.values())

        cache_calls.update(get=0, set=0)
        assert "error" not in _call(client, table.children[0], "rename", {"number": 0, "label": "before"})
        totals[size] = (render, sum(cache_calls.values()))

    # Four times as many rows should be around four times as much work, not sixteen times
    assert totals[40][0] < totals[10][0] * 5
    assert totals[40][1] < totals[10][1] * 5


def test_tree_is_cached_after_render():
    table = _render("TableView")

    restored = _restore(table)

    assert [row.number for row in restored.children] == [0, 1]
    assert all(row.parent is restored for row in restored.children)
    assert all(len(row.children) == 1 for row in restored.children)

    cell = _restore(table.children[1].children[0])

    assert cell.parent.number == 1
    assert cell.parent.parent.component_id == table.component_id
    assert len(cell.parent.parent.children) == 2


def test_parent_change_is_cached_for_every_component(client):
    table = _render("TableView")

    response = _call(client, table.children[0], "rename", {"number": 0, "label": "before"})

    assert response["parent"]["dom"].count("after") >= 3

    restored = _restore(table)

    assert restored.label == "after"
    # The new template arguments of the children also need to be cached
    assert [row.label for row in restored.children] == ["after", "after"]


def test_sibling_state_is_kept(client):
    table = _render("TableView")
    cells = [row.children[0] for row in table.children]

    _call(client, cells[0], "click", {"clicks": 0})
    _call(client, cells[1], "click", {"clicks": 0})
    _call(client, table.children[0], "rename", {"number": 0, "label": "before"})

    assert [row.children[0].clicks for row in _restore(table).children] == [1, 1]


def test_same_component_twice_is_only_created_once():
    component = _render("DuplicateView")

    assert len(component.children) == 1
    assert len(_restore(component).children) == 1


def test_parent_that_cannot_be_cached(caplog):
    """
    The children are cached before the parent fails, but can't be restored without it.
    """

    table = _render("NotPickleableView")

    assert "Cannot cache component" in caplog.text
    assert _restore(table.children[0]) is None


def test_missing_parent():
    table = _render("TableView")
    cache.delete(table.component_cache_key)

    assert _restore(table.children[0]) is None


def test_missing_child():
    table = _render("TableView")
    cache.delete(table.children[0].component_cache_key)

    assert [row.number for row in _restore(table).children] == [1]


def test_error_does_not_affect_next_render():
    with pytest.raises(Exception, match="missing"):
        _render("BrokenView")

    assert _rendered_components.get() is None

    table = _render("TableView", component_id="after-error")

    assert len(_restore(table).children) == 2


def test_child_update_does_not_depend_on_number_of_siblings(client, cache_calls):
    totals = []

    for size in (10, 40):
        _forget()
        table = _render("TableView", size=size)

        cache_calls.update(get=0, set=0)
        assert "error" not in _call(client, table.children[0], "renumber", {"number": 0, "label": "before"})
        totals.append(dict(cache_calls))

    assert totals[0] == totals[1]
    assert totals[0]["get"] <= 3


def test_siblings_are_loaded_when_children_is_used():
    table = _render("TableView", size=3)
    request = RequestFactory().get("/")

    row = restore_from_cache(table.children[1].component_cache_key, request)

    assert get_loaded_children(row.parent) == [row]
    assert get_loaded_children(row) == []

    children = row.parent.children

    assert [child.number for child in children] == [0, 1, 2]
    assert children[1] is row
    assert all(child.parent is row.parent for child in children)
    assert all(child.request is request for child in children)
    # Only loaded once
    assert row.parent.children is children
    assert row.parent.children[0] is children[0]


def test_new_child_does_not_load_siblings():
    table = _restore(_render("TableView"))

    row = RowView(component_id="new", component_name=f"{MODULE}.RowView", parent=table)

    assert get_loaded_children(table) == [row]
    assert len(table.children) == 3


def test_methods_does_not_load_children():
    """
    The members of a component are inspected to find its methods.
    """

    table = _restore(_render("TableView"))
    table.get_context_data()

    assert get_loaded_children(table) == []


def test_sibling_changes_are_cached(client):
    table = _render("TableView")

    _call(client, table.children[0], "renumber_all", {"number": 0, "label": "before"})

    assert [row.number for row in _restore(table).children] == [100, 101]


def test_child_update_keeps_siblings_in_the_tree(client):
    table = _render("TableView", size=3)

    _call(client, table.children[1], "renumber", {"number": 1, "label": "before"})

    assert [row.number for row in _restore(table).children] == [0, 100, 2]


def test_child_update_does_not_overwrite_sibling(client):
    """
    A sibling that is changed by another request at the same time keeps its change.
    """

    table = _render("TableView")

    method_name = f"change_in_other_request('{table.children[1].component_cache_key}')"

    response = _call(client, table.children[0], method_name, {"number": 0, "label": "before"})

    assert "error" not in response

    assert [row.number for row in _restore(table).children] == [0, 200]


def test_child_missing_from_parent_is_added():
    table = _render("TableView")
    cached_table = cache.get(table.component_cache_key)
    cached_table.children = []
    cache.set(table.component_cache_key, cached_table)

    row = _restore(table.children[0])

    assert row.parent.component_id == table.component_id
    assert row.parent.children == [row]


def test_component_cached_by_previous_version():
    """
    `children` was a regular attribute before.
    """

    table = _render("TableView")
    cached_table = cache.get(table.component_cache_key)

    assert all(isinstance(child, PointerUnicornView) for child in vars(cached_table)["children"])
    assert "_children" not in vars(cached_table)
