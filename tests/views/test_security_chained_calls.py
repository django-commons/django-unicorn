"""
An action can only call one method, which has to be the first name in the action.
"""

import pytest
from django.template import Context, Template
from tests.views.message.utils import post_and_get_response

from django_unicorn.call_method_parser import InvalidKwargError, parse_call_method_name, parse_kwarg
from django_unicorn.components import UnicornView
from django_unicorn.errors import UnicornViewError


class ChainedView(UnicornView):
    template_name = "templates/test_component.html"
    result = ""

    def rename(self, name):
        self.result = f"rename {name}"

    def delete(self):
        self.result = "delete"


def _post(client, name):
    return post_and_get_response(
        client,
        url="/message/tests.views.test_security_chained_calls.ChainedView",
        data={"result": ""},
        action_queue=[{"type": "callMethod", "payload": {"name": name}}],
    )


@pytest.mark.parametrize(
    "name", ["rename('a').delete()", "[].delete()", "a[0].delete()", "$parent.rename('a').delete()"]
)
def test_only_one_method(client, name):
    assert _post(client, name) == {"error": "Only one method can be called in an action"}

    with pytest.raises(UnicornViewError):
        parse_call_method_name(name)


@pytest.mark.parametrize("kwarg", ["a().called=1", "a[0]=1", "a[0].called=1", "a, called=1, 2", "a=called=1"])
def test_only_names_can_be_set(kwarg):
    with pytest.raises(InvalidKwargError):
        parse_kwarg(kwarg)


@pytest.mark.parametrize("name", ["$parent.rename('a')", "$parent.delete()", "delete()", "delete", "$toggle('a.b')"])
def test_valid_names(name):
    assert parse_call_method_name(name)[0] == name.split("(")[0]


def test_documented_escaping(client):
    """`escapejs` is documented for using values in an action."""

    value = "a').delete('\\"
    name = Template("rename('{{ value|escapejs }}')").render(Context({"value": value}))

    assert _post(client, name)["data"]["result"] == f"rename {value}"
