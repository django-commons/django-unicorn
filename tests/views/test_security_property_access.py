"""
Clients should only be able to reach the component's own data, and only the component's own methods.
"""

from dataclasses import dataclass

import pytest
import shortuuid
from django import forms
from django.conf import settings
from django.test import RequestFactory
from tests.views.message.utils import post_and_get_response

from django_unicorn.components import UnicornField, UnicornView
from django_unicorn.components.unicorn_template_response import UnicornTemplateResponse
from django_unicorn.errors import UnicornViewError
from django_unicorn.views.action_parsers.call_method import _call_method_name, _get_property_value
from django_unicorn.views.action_parsers.utils import set_property_value
from django_unicorn.views.utils import set_property_from_data
from example.coffee.models import Flavor

SETTINGS_PATH = "flavor._meta.apps.app_configs.django_unicorn.module.settings.settings.UNICORN_TEST_MARKER"


class AmountForm(forms.Form):
    amount = forms.CharField(required=True)


class Profile(UnicornField):
    name = "a"
    _role = "user"

    def is_admin(self):
        return False


@dataclass
class Point:
    x: int = 0


class ToJson:
    label = "a"

    def to_json(self):
        return {"label": self.label}


class Plain:
    label = "a"


class PropertyAccessView(UnicornView):
    template_name = "templates/test_component.html"
    name = "World"

    class Meta:
        safe = ()

    def __init__(self, *args, **kwargs):
        self.flavor = Flavor(id=1, name="vanilla", parent=Flavor(id=2, name="parent"))
        self.profile = Profile()
        self.point = Point()
        self.to_json_object = ToJson()
        self.plain = Plain()
        self.form = AmountForm(data={})
        self.rows = [{"name": "a", "items": 1}]
        self.answers = {"flavor": self.flavor, "_id": 1}
        self.empty = None
        super().__init__(*args, **kwargs)


class MessageView(UnicornView):
    template_name = "templates/test_component.html"
    name = "World"

    class Meta:
        safe = ()

    def __init__(self, *args, **kwargs):
        self.flavor = Flavor(id=1, name="vanilla")
        super().__init__(*args, **kwargs)


class CreateView(UnicornView):
    template_name = "templates/test_component.html"
    created = False

    def create(self):
        self.created = True


@pytest.fixture
def component():
    return PropertyAccessView(component_name="test", component_id=shortuuid.uuid()[:8])


@pytest.fixture
def marker(settings):
    settings.UNICORN_TEST_MARKER = "original"


FORBIDDEN = [
    SETTINGS_PATH,
    "flavor._meta.db_table",
    "flavor._state.adding",
    "flavor.parent._meta.db_table",
    "answers.flavor._meta.db_table",
    "flavor.save",
    "Meta.safe",
    "Meta.template_html",
    "response_class.rendered_content",
    "form.fields.amount.required",
    "profile._role",
    "profile.is_admin",
    "plain.label",
    "rows.append",
    "rows.-1.name",
    "create",
    "as_view",
]


@pytest.mark.usefixtures("marker")
@pytest.mark.parametrize("property_name", FORBIDDEN)
def test_set_property_value_forbidden(component, property_name):
    data = {}

    with pytest.raises(UnicornViewError):
        set_property_value(component, property_name, "changed", data)

    assert data == {}
    assert settings.UNICORN_TEST_MARKER == "original"
    assert component.Meta.safe == ()
    assert Flavor._meta.db_table == "coffee_flavor"
    assert component.form.fields["amount"].required is True
    assert "changed" not in vars(UnicornTemplateResponse).values()


@pytest.mark.usefixtures("marker")
@pytest.mark.parametrize("property_name", [*FORBIDDEN, "_methods_cache", "template_name"])
def test_get_property_value_forbidden(component, property_name):
    with pytest.raises(UnicornViewError):
        _get_property_value(component, property_name)


@pytest.mark.parametrize("property_name", ["__class__", "flavor.__class__", "answers.__class__"])
def test_get_property_value_dunder(component, property_name):
    with pytest.raises(AssertionError, match="Invalid property name"):
        _get_property_value(component, property_name)


@pytest.mark.parametrize(
    "property_name",
    [
        "name",
        "flavor.name",
        "flavor.parent.name",
        "profile.name",
        "point.x",
        "to_json_object.label",
        "rows.0.name",
        "rows.0.items",  # also the name of a `dict` method
        "answers.new",
        "answers._id",
        "answers.flavor.label",
    ],
)
def test_set_property_value_allowed(component, property_name):
    data = {
        "flavor": {"parent": {}},
        "rows": [{}],
        "answers": {"flavor": {}},
    }
    set_property_value(component, property_name, "changed", data)

    assert _get_property_value(component, property_name) == "changed"


def test_optional_property_is_ignored(component):
    set_property_value(component, "empty.name", "changed", {})

    assert component.empty is None
    assert _get_property_value(component, "empty.name") is None


def test_set_property_from_data_ignores_internals(component):
    set_property_from_data(component, "flavor", {"_meta": "changed", "save": "changed", "name": "changed"})
    set_property_from_data(component, "profile", {"_role": "admin", "name": "changed"})

    assert component.flavor.name == "changed"
    assert component.flavor._meta is Flavor._meta
    assert callable(component.flavor.save)
    assert component.profile.name == "changed"
    assert component.profile._role == "user"


def test_only_own_names_are_public(component):
    """Fails when a public name gets added to the base component."""
    component.setup(RequestFactory().get("/"))
    own_names = {"name", *vars(component)} - set(vars(UnicornView(component_name="a", component_id="b")))

    names = {name for name in dir(component) if component._is_public(name)}

    # Django's `View.setup` adds `head` as an alias of `get`
    assert names - own_names - {"head"} == set()


def test_inherited_create_is_not_callable(component):
    with pytest.raises(UnicornViewError, match="create"):
        _call_method_name(component, "create", args=(), kwargs={"component_id": "a", "component_name": "b"})


def test_own_create_is_callable():
    component = CreateView(component_name="test", component_id=shortuuid.uuid()[:8])

    _call_method_name(component, "create", args=(), kwargs={})

    assert component.created is True


@pytest.mark.django_db
@pytest.mark.usefixtures("marker")
@pytest.mark.parametrize(
    "action",
    [
        {"type": "syncInput", "payload": {"name": SETTINGS_PATH, "value": "changed"}},
        {"type": "syncInput", "payload": {"name": "Meta.safe", "value": ["name"]}},
        {"type": "callMethod", "payload": {"name": f"{SETTINGS_PATH}='changed'"}},
        {"type": "callMethod", "payload": {"name": f"$toggle('{SETTINGS_PATH}')"}},
        {"type": "callMethod", "payload": {"name": "create(component_id='a', component_name='b')"}},
    ],
)
def test_message_forbidden(client, action):
    body = post_and_get_response(
        client,
        url="/message/tests.views.test_security_property_access.MessageView",
        data={"name": "World"},
        action_queue=[action],
    )

    assert "is not a valid" in body["error"]
    assert settings.UNICORN_TEST_MARKER == "original"
    assert MessageView.Meta.safe == ()
