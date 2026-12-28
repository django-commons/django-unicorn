"""
Clients should not be able to see, or change, anything in `Meta.javascript_exclude`.
"""

import orjson
import pytest
import shortuuid
from tests.views.message.utils import post_and_get_response

from django_unicorn.components import UnicornView
from django_unicorn.errors import UnicornViewError
from django_unicorn.serializer import InvalidFieldNameError, dumps
from django_unicorn.views.action_parsers.utils import set_property_value
from example.coffee.models import Flavor


class ExcludeView(UnicornView):
    template_name = "templates/test_component.html"
    name = "World"
    level = "user"

    class Meta:
        javascript_exclude = ("level", "flavor.label", "flavor.parent", "flavor.pk", "bundle.auth.token")

    def __init__(self, *args, **kwargs):
        self.flavor = Flavor(id=1, name="vanilla", label="original")
        self.bundle = {"auth": {"token": "secret", "code": "a"}, "rows": [1]}
        super().__init__(*args, **kwargs)


class LevelView(UnicornView):
    template_name = "templates/test_component.html"
    level = "user"
    seen = ""

    class Meta:
        javascript_exclude = ("level",)

    def show(self):
        self.seen = self.level


@pytest.fixture
def component():
    return ExcludeView(component_name="test", component_id=shortuuid.uuid()[:8])


@pytest.mark.parametrize(
    "property_name, value",
    [
        ("level", "admin"),
        ("level.name", "admin"),
        ("flavor.label", "changed"),
        ("flavor.parent", 2),
        ("flavor.parent_id", 2),  # same column as `parent`
        ("flavor.parent.name", "changed"),
        ("flavor.pk", 2),
        ("flavor.id", 2),  # same column as `pk`
        ("bundle.auth.token", "changed"),
        ("bundle.auth", {"token": "changed"}),
        ("bundle", {"auth": {"token": "changed"}}),
        ("flavor", {"label": "changed"}),
    ],
)
def test_excluded_is_not_writable(component, property_name, value):
    data = {}

    with pytest.raises(UnicornViewError, match="is not a valid property name"):
        set_property_value(component, property_name, value, data)

    assert data == {}
    assert component.level == "user"
    assert component.flavor.label == "original"
    assert component.flavor.pk == 1
    assert component.flavor.parent_id is None
    assert component.bundle["auth"]["token"] == "secret"


@pytest.mark.parametrize("property_name", ["name", "flavor.name", "bundle.auth.code", "bundle.rows.0"])
def test_not_excluded_is_writable(component, property_name):
    set_property_value(component, property_name, "changed", {"flavor": {}, "bundle": {"auth": {}, "rows": [1]}})


@pytest.mark.parametrize(
    "action",
    [
        {"type": "syncInput", "payload": {"name": "level", "value": "admin"}},
        {"type": "callMethod", "payload": {"name": "level='admin'"}},
        {"type": "callMethod", "payload": {"name": "$toggle('level')"}},
    ],
)
def test_message_excluded_is_not_writable(client, action):
    body = post_and_get_response(
        client,
        url="/message/tests.views.test_security_javascript_exclude.LevelView",
        data={"seen": ""},
        action_queue=[action, {"type": "callMethod", "payload": {"name": "show"}}],
    )

    assert body == {"error": "'level' is not a valid property name"}


def test_every_nested_exclude_is_hidden():
    data = {"a": {"b": {"token": 1, "code": 2, "name": 3}}, "c": {"d": {"e": 1}}, "f": None}
    actual = dumps(data, exclude_field_attributes=("a.b.token", "a.b.code", "f.g.h", "c.d.e"))

    assert orjson.loads(actual) == {"a": {"b": {"name": 3}}, "c": {"d": {}}, "f": None}


def test_nested_exclude_invalid_field_name():
    with pytest.raises(InvalidFieldNameError):
        dumps({"a": {}}, exclude_field_attributes=("b.c.d",))


@pytest.mark.parametrize("javascript_exclude", [{"level"}, ["level"]])
def test_exclude_sequence_types(javascript_exclude):
    class TestView(ExcludeView):
        class Meta:
            pass

    TestView.Meta.javascript_exclude = javascript_exclude
    component = TestView(component_name="test", component_id=shortuuid.uuid()[:8])
    component.flavor = None

    assert "level" not in orjson.loads(component.get_frontend_context_variables())


def test_exclude_string_is_an_error(component):
    class Meta:
        javascript_exclude = "level"

    component.Meta = Meta

    with pytest.raises(AssertionError, match="javascript_exclude should be"):
        component.get_frontend_context_variables()
