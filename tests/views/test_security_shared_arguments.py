"""
Parsed arguments are cached, but the values should never be shared between requests.
"""

from django.template import Context, Template
from tests.views.message.utils import post_and_get_response

from django_unicorn.call_method_parser import parse_call_method_name, parse_kwarg
from django_unicorn.components import UnicornView

MODULE = "tests.views.test_security_shared_arguments"


class ListView(UnicornView):
    template_name = "templates/test_component.html"
    tags = None
    filters = None

    def set_tags(self, tags):
        self.tags = tags

    def add(self, tag):
        self.tags.append(tag)  # type: ignore


class InitialView(UnicornView):
    template_name = "templates/test_component_initial.html"
    initial = None

    def mount(self):
        self.initial.append("changed")  # type: ignore


def _call(name):
    return {"type": "callMethod", "payload": {"name": name}}


def _post(client, *actions):
    return post_and_get_response(
        client,
        url=f"/message/{MODULE}.ListView",
        data={"tags": None, "filters": {"old": 1}},
        action_queue=list(actions),
    )["data"]


def test_setter_is_not_shared(client):
    data = _post(
        client, _call("filters={}"), {"type": "syncInput", "payload": {"name": "filters.private", "value": "changed"}}
    )
    assert data["filters"] == {"private": "changed"}

    assert _post(client, _call("filters={}"))["filters"] == {}


def test_argument_is_not_shared(client):
    assert _post(client, _call("set_tags([])"), _call("add('private')"))["tags"] == ["private"]
    assert _post(client, _call("set_tags([])"))["tags"] == []


def test_parsers_return_new_values():
    parse_kwarg("a=[[]]")["a"][0].append(1)
    assert parse_kwarg("a=[[]]") == {"a": [[]]}

    _, args, kwargs = parse_call_method_name("a([], b={})")
    args[0].append(1)
    kwargs["b"]["c"] = 1
    assert parse_call_method_name("a([], b={})") == ("a", ([],), {"b": {}})


def test_template_argument_is_not_shared():
    template = Template("{% load unicorn %}{% unicorn '" + MODULE + ".InitialView' initial=[] %}")

    for _ in range(2):
        assert template.render(Context({})).count("==changed==") == 1
