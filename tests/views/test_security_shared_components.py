"""
The state of a component should never be shared between requests from different users.
"""

import json

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.template import RequestContext, Template
from django.test import RequestFactory

from django_unicorn.components import UnicornView
from django_unicorn.components.unicorn_template_response import get_root_element
from django_unicorn.views import message

MODULE = "tests.views.test_security_shared_components"


class SecretView(UnicornView):
    template_name = "templates/test_component.html"
    secret = ""

    class Meta:
        javascript_exclude = ("secret",)

    def mount(self):
        self.secret = f"secret of {self.request.user.username}"

    def get_secret(self):
        return self.secret


class DirectSecretView(SecretView):
    template_name = "templates/test_direct_view_shared.html"


class PublicView(UnicornView):
    template_name = "templates/test_component.html"


class ChildIdView(UnicornView):
    template_name = "templates/test_component_child_id.html"
    row_id = 5


def _get(user):
    request = RequestFactory().get("/")
    request.user = user

    return request


def _render(template, user, **context):
    html = Template("{% load unicorn %}" + template).render(RequestContext(_get(user), context))

    return get_root_element(html)


def _post(root, method_name, user):
    """
    Sends a message like the browser would for an element that was rendered.
    """

    name = root.get("unicorn:name")
    body = {
        "id": root.get("unicorn:id"),
        "data": json.loads(root.get("unicorn:data")),
        "meta": f"{root.get('unicorn:meta')}::1",
        "actionQueue": [{"type": "callMethod", "payload": {"name": method_name}}],
    }
    request = RequestFactory().post(f"/message/{name}", body, content_type="application/json")
    request._dont_enforce_csrf_checks = True  # type: ignore
    request.user = user

    return json.loads(message(request, component_name=name).content)


@pytest.fixture
def alice():
    return User(username="alice")


@pytest.fixture
def bob():
    return User(username="bob")


@pytest.mark.parametrize("initkwargs", [{}, {"component_id": "fixed"}])
def test_direct_view_is_not_shared(alice, bob, initkwargs):
    view = DirectSecretView.as_view(component_name=f"{MODULE}.DirectSecretView", **initkwargs)
    alice_root = get_root_element(view(_get(alice)).render().content.decode())
    bob_root = get_root_element(view(_get(bob)).render().content.decode())

    assert alice_root.get("unicorn:id") != bob_root.get("unicorn:id")
    assert _post(alice_root, "get_secret", alice)["return"]["value"] == "secret of alice"
    assert _post(bob_root, "get_secret", bob)["return"]["value"] == "secret of bob"


def test_id_argument_is_not_shared_between_users(alice, bob):
    template = "{% unicorn '" + MODULE + ".SecretView' id='cart' %}"
    bob_root = _render(template, bob)
    alice_root = _render(template, alice)

    assert _post(bob_root, "get_secret", bob)["return"]["value"] == "secret of bob"
    assert _post(alice_root, "get_secret", alice)["return"]["value"] == "secret of alice"


def test_id_argument_is_not_shared_between_components(alice):
    public_root = _render("{% unicorn '" + MODULE + ".PublicView' id='5' %}", AnonymousUser())
    _render("{% unicorn '" + MODULE + ".SecretView' id='5' %}", alice)

    assert "secret of" not in str(_post(public_root, "get_secret", AnonymousUser()))


def test_id_argument_can_be_an_integer(alice):
    root = _render("{% unicorn '" + MODULE + ".ChildIdView' %}", alice)
    children = [el for el in root.iterdescendants() if el.get("unicorn:id")]

    assert len(children) == 1
    assert children[0].get("unicorn:id") != "5"


def test_cached_component_with_another_name_is_ignored(alice):
    secret = UnicornView.create(
        component_id="sameid", component_name=f"{MODULE}.SecretView", request=_get(alice), kwargs={}
    )
    component = UnicornView.create(component_id="sameid", component_name=f"{MODULE}.PublicView", request=_get(alice))

    assert type(secret).__name__ == "SecretView"
    assert type(component).__name__ == "PublicView"


def test_compiled_template_does_not_keep_parent(alice, bob):
    """
    The same compiled template can be used inside of a component, and then on a page without one.
    """

    template = Template("{% load unicorn %}{% unicorn '" + MODULE + ".SecretView' %}")
    parent = UnicornView.create(component_id="parentid", component_name=f"{MODULE}.PublicView", request=_get(alice))

    template.render(RequestContext(_get(alice), {"unicorn": {"component": parent}}))
    bob_root = get_root_element(template.render(RequestContext(_get(bob))))

    assert _post(bob_root, "get_secret", bob)["return"]["value"] == "secret of bob"
