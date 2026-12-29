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
