"""
Values which are hidden from the client should not be shared between users either.
"""

from dataclasses import dataclass

import pytest
import shortuuid

from django_unicorn.cacher import cache_full_tree, restore_from_cache
from django_unicorn.components import UnicornField, UnicornView
from example.coffee.models import Flavor


class Author(UnicornField):
    def __init__(self):
        self.name = "original"


@dataclass
class Publisher:
    name: str = "original"


class Service:
    """Not data, so the component should use the same one as everyone else."""


class ExcludedView(UnicornView):
    template_name = "templates/test_component.html"
    hidden_list = []  # noqa: RUF012
    hidden_author = Author()
    hidden_flavor = Flavor(name="original")
    excluded_dictionary = {"names": []}  # noqa: RUF012
    excluded_set = set()  # noqa: RUF012
    excluded_publisher = Publisher()

    service = Service()
    flavors = Flavor.objects.all()
    not_pickleable = [lambda: 1]  # noqa: RUF012
    constant = ("a", "b")

    class Meta:
        javascript_exclude = ("hidden_list", "hidden_author", "hidden_flavor", "service", "flavors")
        exclude = ("excluded_dictionary", "excluded_set", "excluded_publisher", "not_pickleable", "constant")


def _create(**kwargs):
    return ExcludedView(component_name="test", component_id=shortuuid.uuid()[:8], **kwargs)


def test_containers_are_not_shared():
    component = _create()
    component.hidden_list.append("changed")
    component.excluded_dictionary["names"].append("changed")
    component.excluded_set.add("changed")

    other = _create()
    assert other.hidden_list == []
    assert other.excluded_dictionary == {"names": []}
    assert other.excluded_set == set()


@pytest.mark.parametrize("name", ["hidden_author", "hidden_flavor", "excluded_publisher"])
def test_objects_are_not_shared(name):
    getattr(_create(), name).name = "changed"

    assert getattr(_create(), name).name == "original"


@pytest.mark.parametrize("name", ["service", "flavors", "not_pickleable", "constant"])
def test_other_values_are_not_copied(name):
    component = _create()

    assert name not in vars(component)
    assert getattr(component, name) is getattr(ExcludedView, name)


def test_change_is_kept_in_cache():
    component = _create()
    component.hidden_list.append("changed")
    cache_full_tree(component)

    assert restore_from_cache(component.component_cache_key).hidden_list == ["changed"]


def test_argument_is_not_replaced():
    names = ["argument"]

    assert _create(hidden_list=names).hidden_list is names


def test_excluded_attributes_stay_hidden():
    component = _create()

    assert "hidden_list" not in component.get_frontend_context_variables()
    assert "excluded_dictionary" not in component.get_context_data()


def test_missing_or_nested_names():
    class NestedView(UnicornView):
        template_name = "templates/test_component.html"
        flavor = Flavor(name="original")
        annotated: list

        class Meta:
            javascript_exclude = ("flavor.taste_set", "annotated")

    component = NestedView(component_name="test", component_id="test")

    assert component.flavor is not NestedView.flavor
    assert not hasattr(component, "annotated")
