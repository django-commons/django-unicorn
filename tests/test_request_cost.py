"""
Work that should not be repeated for every request. These count calls because measuring time is not reliable.
"""

import inspect
import logging

import pytest
from lxml import html

from django_unicorn.components import UnicornView, unicorn_view
from django_unicorn.decorators import timed
from django_unicorn.errors import MissingComponentElementError
from django_unicorn.serializer import _get_many_to_many_field_related_names, dumps
from example.coffee.models import Flavor
from tests.views.message.utils import post_and_get_response


class RequestCostView(UnicornView):
    template_name = "templates/test_component.html"
    count = 0

    def increase(self):
        self.count += 1


@pytest.fixture
def count_calls(monkeypatch):
    def _count_calls(obj, name):
        calls = []
        original = getattr(obj, name)

        def wrapper(*args, **kwargs):
            calls.append(args)
            return original(*args, **kwargs)

        monkeypatch.setattr(obj, name, wrapper)

        return calls

    return _count_calls


def test_component_is_parsed_once(client, count_calls):
    calls = count_calls(html, "fragments_fromstring")

    response = post_and_get_response(
        client,
        url="/message/tests.test_request_cost.RequestCostView",
        data={"count": 1},
        action_queue=[{"type": "callMethod", "payload": {"name": "increase"}}],
    )

    assert response["data"] == {"count": 2}
    assert f'unicorn:meta="{response["meta"].split(":")[0]}"' in response["dom"]
    assert len(calls) == 1


def test_inherited_attributes_are_looked_up_once_for_each_class():
    unicorn_view._is_inherited.cache_clear()
    RequestCostView(component_name="test", component_id="first")
    misses = unicorn_view._is_inherited.cache_info().misses

    RequestCostView(component_name="test", component_id="second")

    assert misses > 0
    assert unicorn_view._is_inherited.cache_info().misses == misses


def test_names_from_the_browser_are_not_cached():
    component = RequestCostView(component_name="test", component_id="test")
    size = unicorn_view._is_inherited.cache_info().currsize

    for index in range(10):
        component._is_public(f"from_the_browser_{index}")

    assert unicorn_view._is_inherited.cache_info().currsize == size


def test_many_to_many_fields_are_looked_up_once_for_each_model(db, monkeypatch):  # noqa: ARG001
    _get_many_to_many_field_related_names.cache_clear()

    for name in ("vanilla", "chocolate", "mint"):
        flavor = Flavor.objects.create(name=name)
        assert '"taste_set":[]' in dumps({"flavor": flavor})

    assert _get_many_to_many_field_related_names.cache_info().misses == 1


def test_timed_does_not_inspect_arguments(settings, count_calls):
    settings.DEBUG = False

    @timed
    def add(one, two=2):
        """Add numbers."""
        return one + two

    calls = count_calls(inspect.Signature, "bind")

    assert add(1, two=3) == 4
    assert calls == []
    assert add.__name__ == "add"
    assert add.__doc__ == "Add numbers."
    assert list(inspect.signature(add).parameters) == ["one", "two"]


def test_timed_logs_when_debug_is_enabled(settings, caplog):
    @timed
    def add(one, two=2):
        return one + two

    with caplog.at_level(logging.DEBUG, logger="profile"):
        settings.DEBUG = False
        add(1)
        assert caplog.messages == []

        settings.DEBUG = True
        add(1, two=3)

    assert len(caplog.messages) == 1
    assert caplog.messages[0].startswith("add((1,), two=3): ")


def test_html_that_cannot_be_parsed_is_only_tried_once(monkeypatch):
    calls = []

    def fragments_fromstring(content):
        calls.append(content)
        raise ValueError("bad html")

    monkeypatch.setattr(html, "fragments_fromstring", fragments_fromstring)
    component = RequestCostView(component_name="test", component_id="test_cannot_be_parsed")

    with pytest.raises(MissingComponentElementError, match="Failed to parse component HTML: bad html"):
        component.render()

    assert len(calls) == 1
