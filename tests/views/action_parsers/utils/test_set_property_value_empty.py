import pytest

from django_unicorn.components import UnicornView
from django_unicorn.errors import UnicornViewError
from django_unicorn.property_access import MISSING, get_property_part
from django_unicorn.views.action_parsers.utils import set_property_value


class FakeComponent(UnicornView):
    template_name = "templates/test_component.html"

    book = None

    def updated(self, name, value):
        self.updated_with = (name, value)

    class Meta:
        exclude = ("updated_with",)

    updated_with = None


def _create_component(book):
    component = FakeComponent(component_id="test-empty", component_name="test")
    component.book = book

    return component


# A template variable for a related object that does not exist is an empty string, e.g. `model=flavor.favorite`.
# `title` and `count` are also methods of `str`.
@pytest.mark.parametrize("book", [None, ""])
@pytest.mark.parametrize("name", ["is_favorite", "title", "count"])
def test_set_property_value_empty_object(book, name):
    component = _create_component(book)

    set_property_value(component, f"book.{name}", "new", {"book": book})

    assert component.updated_with == (f"book.{name}", "new")
    assert component.book == book


@pytest.mark.parametrize("book", [None, ""])
@pytest.mark.parametrize("name", ["title.name", "format.name"])
def test_set_property_value_empty_object_can_not_be_traversed(book, name):
    component = _create_component(book)
    data = {"book": book}

    set_property_value(component, f"book.{name}", "new", data)

    assert component.book == book
    assert data == {"book": book}


def test_set_property_value_string_is_refused():
    component = _create_component("not empty")

    with pytest.raises(UnicornViewError):
        set_property_value(component, "book.title", "new", {"book": "not empty"})


@pytest.mark.parametrize("obj", [None, ""])
@pytest.mark.parametrize("name", ["is_favorite", "title", "format"])
def test_get_property_part_empty_object(obj, name):
    assert get_property_part(obj, name, f"book.{name}") is MISSING
