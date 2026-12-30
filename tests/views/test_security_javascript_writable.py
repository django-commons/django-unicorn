"""
Clients can only change primary keys and many-to-many fields that are in `Meta.javascript_writable`.
"""

import orjson
import pytest
import shortuuid
from django.contrib.auth.models import Group, User
from tests.views.message.utils import post_and_get_response

from django_unicorn.components import UnicornField, UnicornView
from django_unicorn.errors import UnicornViewError
from django_unicorn.typing import QuerySetType
from django_unicorn.views.action_parsers.utils import set_property_value
from example.coffee.models import Flavor, NewFlavor, Origin, Taste

MODULE = "tests.views.test_security_javascript_writable"


class Wrapper(UnicornField):
    def __init__(self):
        self.flavor = Flavor(name="wrapped")


class ModelsView(UnicornView):
    template_name = "templates/test_component.html"
    flavor = Flavor(name="original")
    new_flavor = NewFlavor(name="original")
    taste = Taste(name="original")
    flavors = Flavor.objects.none()
    empty_flavor: Flavor | None = None
    empty_flavors: QuerySetType[Flavor] = None  # type: ignore
    wrapper = Wrapper()
    empty_wrapper: Wrapper | None = None
    data = {"key": 1}  # noqa: RUF012


class UserView(UnicornView):
    template_name = "templates/test_component.html"
    user: User | None = None

    def mount(self):
        self.user = User.objects.get(username="user")

    def save(self):
        self.user.save()  # type: ignore


class WritableUserView(UserView):
    class Meta:
        javascript_writable = ("user.groups",)


def _sync(name, value):
    return {"type": "syncInput", "payload": {"name": name, "value": value}}


def _call(name):
    return {"type": "callMethod", "payload": {"name": name}}


def _create(writable=()):
    component = ModelsView(component_name="test", component_id=shortuuid.uuid()[:8])
    component.Meta = type("Meta", (), {"javascript_writable": writable})  # type: ignore

    return component


@pytest.fixture
def users(db):  # noqa: ARG001
    return User.objects.create(username="user"), User.objects.create(username="other")


@pytest.fixture
def group(db):  # noqa: ARG001
    return Group.objects.create(name="admins")


def _post(client, view, *actions):
    component = UnicornView.create(component_id=shortuuid.uuid()[:8], component_name=f"{MODULE}.{view}")

    return post_and_get_response(
        client,
        url=f"/message/{MODULE}.{view}",
        data=orjson.loads(component.get_frontend_context_variables()),
        action_queue=list(actions),
        component_id=component.component_id,
    )


@pytest.mark.parametrize(
    "actions",
    [
        lambda _, group: [_sync("user.groups", [group.pk])],
        lambda _, group: [_call(f"user.groups=[{group.pk}]")],
        lambda other, group: [_sync("user.pk", other.pk), _sync("user.groups", [group.pk])],
        # The data is used to set the model again
        lambda other, _: [_sync("user", {"pk": other.pk, "username": "changed"}), _call("$refresh"), _call("save")],
        lambda other, _: [_sync("user", {}), _sync("user.pk", other.pk), _call("$refresh"), _call("save")],
        lambda other, _: [_sync("user.id", other.pk), _call("save")],
    ],
)
def test_client_can_not_change_user(client, users, group, actions):
    user, other = users
    body = _post(client, "UserView", *actions(other, group))

    assert "error" in body
    assert not user.groups.exists()
    assert not other.groups.exists()
    other.refresh_from_db()
    assert other.username == "other"


def test_client_can_change_writable(client, users, group):
    user, other = users

    assert "error" not in _post(client, "WritableUserView", _sync("user.groups", [group.pk]))
    assert list(user.groups.all()) == [group]

    assert "error" in _post(client, "WritableUserView", _sync("user.pk", other.pk))


def test_refresh_does_not_save_many_to_many(client, users, group):
    user, _ = users
    component = UnicornView.create(component_id=shortuuid.uuid()[:8], component_name=f"{MODULE}.UserView")
    data = orjson.loads(component.get_frontend_context_variables())

    # Changed after the component was rendered
    user.groups.add(group)

    post_and_get_response(
        client,
        url=f"/message/{MODULE}.UserView",
        data=data,
        action_queue=[_call("$refresh")],
        component_id=component.component_id,
    )
    assert list(user.groups.all()) == [group]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "name", ["taste_set", "origins", "pk", "id", "parent.pk", "parent.origins", "favorite", "flavor_set"]
)
def test_flavor_is_not_writable(name):
    parent = Flavor.objects.create(name="parent")
    origin = Origin.objects.create(name="origin")
    component = _create()
    component.flavor = Flavor.objects.create(name="flavor", parent=parent)
    pk = component.flavor.pk

    with pytest.raises(UnicornViewError, match="javascript_writable"):
        set_property_value(component, f"flavor.{name}", [origin.pk], {"flavor": {}})

    assert component.flavor.pk == pk
    assert not parent.origins.exists()  # type: ignore


@pytest.mark.parametrize(
    "name", ["new_flavor.pk", "new_flavor.id", "new_flavor.flavor_ptr", "new_flavor.flavor_ptr_id"]
)
def test_inherited_primary_key_is_not_writable(name):
    with pytest.raises(UnicornViewError, match="javascript_writable"):
        set_property_value(_create(), name, 5, {"new_flavor": {}})


@pytest.mark.parametrize(
    "name, value",
    [
        ("flavor", {"pk": 5}),
        ("flavor", {}),
        ("flavor.parent", {"pk": 5}),
        ("flavors", [{"pk": 5}]),
        ("flavors", [5]),
        ("empty_flavor", {"pk": 5}),
        ("empty_flavors", [{"pk": 5}]),
        ("wrapper", {"flavor": {"pk": 5}}),
        ("wrapper.flavor", {"pk": 5}),
        ("empty_wrapper", {"flavor": {"pk": 5}}),
    ],
)
def test_model_can_not_be_replaced(name, value):
    with pytest.raises(UnicornViewError, match="can not be replaced"):
        set_property_value(_create(), name, value, {"flavor": {}, "wrapper": {}})


@pytest.mark.parametrize(
    "name, value",
    [("flavor.name", "changed"), ("flavor.parent", 5), ("flavors", []), ("data", {"pk": 5}), ("data.pk", 5)],
)
def test_other_properties_are_writable(name, value):
    set_property_value(_create(), name, value, {"flavor": {}, "data": {}})


@pytest.mark.parametrize("writable", [("flavors.pk",), ["flavors.id"], {"flavors.pk"}])
@pytest.mark.parametrize("name", ["pk", "id"])
def test_writable_without_index(writable, name):
    component = _create(writable)
    component.flavors = [Flavor(name="one")]  # type: ignore
    set_property_value(component, f"flavors.0.{name}", 5, {"flavors": [{}]})

    assert component.flavors[0].pk == 5

    with pytest.raises(UnicornViewError, match="javascript_writable"):
        set_property_value(component, "flavor.pk", 5, {"flavor": {}})


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["pk", "id"])
def test_values_primary_key_is_not_writable(name):
    Flavor.objects.create(name="one")
    component = _create()
    component.flavors = Flavor.objects.values("pk", "id", "name")
    data = {"flavors": [{}]}

    with pytest.raises(UnicornViewError, match="javascript_writable"):
        set_property_value(component, f"flavors.0.{name}", 5, data)

    set_property_value(component, "flavors.0.name", "changed", data)
    assert data == {"flavors": [{"name": "changed"}]}


def test_writable_string_is_an_error():
    with pytest.raises(AssertionError, match="javascript_writable should be"):
        set_property_value(_create("flavor.pk"), "flavor.pk", 5, {"flavor": {}})


def test_excluded_is_never_writable():
    component = _create()
    component.Meta = type(  # type: ignore
        "Meta", (), {"javascript_writable": ("flavor.pk",), "javascript_exclude": ("flavor.pk",)}
    )

    with pytest.raises(UnicornViewError, match="is not a valid property name"):
        set_property_value(component, "flavor.pk", 5, {"flavor": {}})
