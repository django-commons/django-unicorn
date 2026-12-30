"""
Values defined on the component class should not be shared between instances, i.e. between users.
"""

from dataclasses import dataclass

import pytest
import shortuuid

from django_unicorn.components import UnicornField, UnicornView
from django_unicorn.views.action_parsers.utils import set_property_value
from django_unicorn.views.utils import set_property_from_data
from example.coffee.models import Flavor


class Author(UnicornField):
    def __init__(self):
        self.name = "original"


@dataclass
class Publisher:
    name: str = "original"


class NotCopyable:
    def __deepcopy__(self, memo):
        raise TypeError("nope")

    def to_json(self):
        return {}


class ClassAttributesView(UnicornView):
    template_name = "templates/test_component.html"
    author = Author()
    flavor = Flavor(name="original")
    publisher = Publisher()
    flavors = Flavor.objects.none()
    filters = {"name": "original"}  # noqa: RUF012
    choices = [lambda: 1]  # noqa: RUF012
    number = 1

    class Meta:
        javascript_exclude = ("choices",)

    @property
    def computed(self):
        return []


def _create():
    return ClassAttributesView(component_name="test", component_id=shortuuid.uuid()[:8])


@pytest.mark.parametrize("name", ["author", "flavor", "publisher"])
def test_attribute_of_object_is_not_shared(name):
    component = _create()
    set_property_value(component, f"{name}.name", "changed", {name: {}})

    assert getattr(component, name).name == "changed"
    assert getattr(_create(), name).name == "original"


@pytest.mark.parametrize("name", ["author", "flavor"])
def test_attribute_from_data_is_not_shared(name):
    component = _create()
    set_property_from_data(component, name, {"name": "changed"})

    assert getattr(component, name).name == "changed"
    assert getattr(_create(), name).name == "original"


def test_dictionary_is_not_shared():
    set_property_value(_create(), "filters.name", "changed", {"filters": {}})

    assert _create().filters == {"name": "original"}


def test_queryset_is_not_shared():
    component = _create()
    set_property_from_data(component, "flavors", [{"name": "changed"}])

    assert [f.name for f in component.flavors] == ["changed"]
    assert list(_create().flavors) == []


def test_only_changeable_attributes_are_copied():
    component = _create()

    # Can't be changed by the client, and would prevent the component from being cached
    assert "choices" not in vars(component)
    assert "computed" not in vars(component)
    assert "number" not in vars(component)


def test_argument_is_not_replaced():
    author = Author()
    component = ClassAttributesView(component_name="test", component_id="test", author=author)

    assert component.author is author


def test_value_that_can_not_be_copied(caplog):
    class NotCopyableView(UnicornView):
        template_name = "templates/test_component.html"
        value = NotCopyable()

    component = NotCopyableView(component_name="test", component_id="test")

    assert component.value is NotCopyableView.value
    assert "Copying 'value' failed" in caplog.text
