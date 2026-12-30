"""
A `QuerySet` which is defined on the component class and hidden from the client should run its query for every
request, instead of keeping the first result until the process restarts.
"""

import pytest
import shortuuid

from django_unicorn.cacher import CacheableComponent, cache_full_tree, restore_from_cache
from django_unicorn.components import UnicornView
from example.coffee.models import Flavor

NAMES = ("hidden", "excluded")


class QuerySetView(UnicornView):
    template_name = "templates/test_component.html"
    hidden = Flavor.objects.all()
    excluded = Flavor.objects.all()

    class Meta:
        javascript_exclude = ("hidden",)
        exclude = ("excluded",)


def _create(**kwargs):
    return QuerySetView(component_name="test", component_id=shortuuid.uuid()[:8], **kwargs)


def _restore(component):
    cache_full_tree(component)

    return restore_from_cache(component.component_cache_key)


@pytest.mark.django_db
@pytest.mark.parametrize("name", NAMES)
def test_new_component_has_new_rows(name):
    assert len(getattr(_create(), name)) == 0

    Flavor.objects.create(name="new")

    assert len(getattr(_create(), name)) == 1


@pytest.mark.django_db
@pytest.mark.parametrize("name", NAMES)
def test_restored_component_has_new_rows(name):
    component = _create()
    assert len(getattr(component, name)) == 0

    Flavor.objects.create(name="new")

    assert len(getattr(_restore(component), name)) == 1
    # Restoring does not change the class either
    assert getattr(QuerySetView, name)._result_cache is None


@pytest.mark.django_db
def test_caching_does_not_run_the_query(django_assert_num_queries):
    component = _create()

    with django_assert_num_queries(0):
        restored = _restore(component)
        _restore(restored)


@pytest.mark.django_db
def test_caching_keeps_the_result_on_the_component(django_assert_num_queries):
    component = _create()
    assert len(component.hidden) == 0
    hidden = component.hidden

    with CacheableComponent(component):
        assert "hidden" not in vars(component)

    assert component.hidden is hidden
    with django_assert_num_queries(0):
        assert len(component.hidden) == 0


@pytest.mark.django_db
@pytest.mark.parametrize("name", NAMES)
def test_replaced_queryset_is_cached(name):
    Flavor.objects.create(name="a")
    Flavor.objects.create(name="b")
    component = _create()
    setattr(component, name, Flavor.objects.filter(name="a"))

    restored = _restore(component)
    assert [f.name for f in getattr(restored, name)] == ["a"]
    assert [f.name for f in getattr(_restore(restored), name)] == ["a"]


@pytest.mark.django_db
def test_argument_is_cached():
    Flavor.objects.create(name="a")
    Flavor.objects.create(name="b")

    assert [f.name for f in _restore(_create(hidden=Flavor.objects.filter(name="b"))).hidden] == ["b"]


@pytest.mark.django_db
def test_child_and_parent_have_new_rows():
    parent = _create()
    child = _create(parent=parent)
    assert (len(parent.hidden), len(child.hidden)) == (0, 0)
    cache_full_tree(child)

    Flavor.objects.create(name="new")
    restored = restore_from_cache(child.component_cache_key)

    assert (len(restored.hidden), len(restored.parent.hidden)) == (1, 1)
