"""
Clients should not be able to replace methods, or directly call the hooks of a property.
"""

import pytest
from tests.views.message.utils import post_and_get_response

from django_unicorn.components import UnicornView
from django_unicorn.errors import UnicornViewError
from django_unicorn.views.action_parsers.utils import set_property_value
from django_unicorn.views.utils import set_property_from_data
from example.coffee.models import Flavor


class MethodsView(UnicornView):
    template_name = "templates/test_component.html"
    name = ""
    model = Flavor

    def is_admin(self):
        return False

    @staticmethod
    def static():
        return False

    @classmethod
    def class_method(cls):
        return False


def _create(view=MethodsView):
    return view(component_name="test", component_id="test_security_methods")


METHOD_NAMES = ["is_admin", "static", "class_method", "model"]


@pytest.mark.parametrize("name", METHOD_NAMES)
def test_method_can_not_be_replaced(name):
    component = _create()
    original = getattr(component, name)

    with pytest.raises(UnicornViewError, match="is not a valid property name"):
        set_property_value(component, name, "changed", {})

    set_property_from_data(component, name, "changed")

    assert getattr(component, name) == original


@pytest.mark.parametrize(
    "action",
    [
        {"type": "syncInput", "payload": {"name": "is_admin", "value": "yes"}},
        {"type": "callMethod", "payload": {"name": "is_admin='yes'"}},
        {"type": "callMethod", "payload": {"name": "$toggle('is_admin')"}},
    ],
)
def test_message_method_can_not_be_replaced(client, action):
    body = post_and_get_response(
        client,
        url="/message/tests.views.test_security_methods.MethodsView",
        data={"name": ""},
        action_queue=[action],
    )

    assert body == {"error": "'is_admin' is not a valid property name"}


class HooksView(UnicornView):
    template_name = "templates/test_component.html"
    name = ""
    flavor = Flavor(name="original")
    log: list[str] = []  # noqa: RUF012

    def updating_name(self, value):
        self.log.append(f"updating_name {value}")

    def updated_name(self, value):
        self.log.append(f"updated_name {value}")

    def resolved_name(self, value):
        self.log.append(f"resolved_name {value}")

    def updating_flavor_name(self, value):
        self.log.append(f"updating_flavor_name {value}")

    def updated_flavor_name(self, value):
        self.log.append(f"updated_flavor_name {value}")

    def resolved_flavor_name(self, value):
        self.log.append(f"resolved_flavor_name {value}")

    def resolved_name_count(self):
        """Not a hook because `name` is a string."""

        self.log.append("resolved_name_count")

    def updated_all(self):
        """Not a hook because there is no `all` property."""

        self.log.append("updated_all")


def _post_hooks(client, action):
    return post_and_get_response(
        client,
        url="/message/tests.views.test_security_methods.HooksView",
        data={"name": "", "log": [], "flavor": {"name": "original"}},
        action_queue=[action],
    )


@pytest.mark.parametrize("prefix", ["updating", "updated", "resolved"])
@pytest.mark.parametrize("name", ["name", "flavor_name"])
def test_hook_can_not_be_called(client, prefix, name):
    body = _post_hooks(client, {"type": "callMethod", "payload": {"name": f"{prefix}_{name}('changed')"}})

    assert body == {"error": f"'{prefix}_{name}' is not a valid method name"}


@pytest.mark.parametrize("name", ["resolved_name_count", "updated_all"])
def test_action_named_like_a_hook_can_be_called(client, name):
    body = _post_hooks(client, {"type": "callMethod", "payload": {"name": name}})

    assert body["data"]["log"] == [name]


@pytest.mark.parametrize("name", ["name", "flavor.name"])
def test_hooks_are_called_for_changes(client, name):
    body = _post_hooks(client, {"type": "syncInput", "payload": {"name": name, "value": "changed"}})
    log = body["data"]["log"]

    for prefix in ("updating", "updated", "resolved"):
        assert f"{prefix}_{name.replace('.', '_')} changed" in log
