"""
Nested components that are cached during a render should stay separate for every user, and still be checked.
"""

import re

import pytest
from django.template import RequestContext, Template
from django.test import RequestFactory

from django_unicorn.cacher import _rendered_components, restore_from_cache
from django_unicorn.components import UnicornView, unicorn_view
from django_unicorn.errors import UnicornAuthenticationError

MODULE = "tests.views.message.test_nested_cache_isolation"


class ParentView(UnicornView):
    template_html = f"""{{% load unicorn %}}<div>{{{{ items }}}}
{{% unicorn '{MODULE}.ChildView' key='a' %}}
{{% unicorn '{MODULE}.ChildView' key='b' %}}
</div>"""

    # Defined on the class on purpose, because it should not be shared
    items = []  # noqa: RUF012

    def mount(self):
        self.items.append(self.request.username)


class ChildView(UnicornView):
    template_html = "<span>{{ items }}</span>"

    items = []  # noqa: RUF012

    def mount(self):
        self.items.append(self.request.username)


# Compiled once because templates are shared between requests
TEMPLATE = Template(f"{{% load unicorn %}}{{% unicorn '{MODULE}.ParentView' id='same' %}}")


def _get_request(username):
    request = RequestFactory().get("/")
    request.username = username

    return request


def _render(username):
    """
    Get the HTML and the cache keys of the parent and its two children, which are then only in the Django cache.
    """

    html = TEMPLATE.render(RequestContext(_get_request(username)))
    unicorn_view.constructed_views_cache.clear()
    unicorn_view.views_cache.clear()

    return html, [f"unicorn:component:{id_}" for id_ in re.findall(r'unicorn:id="([^"]+)"', html)]


def test_nested_components_are_separate_for_every_user():
    alice_html, alice_keys = _render("alice")
    bob_html, bob_keys = _render("bob")

    assert len(alice_keys) == len(bob_keys) == 3
    assert not set(alice_keys) & set(bob_keys)
    assert "bob" not in alice_html
    assert "alice" not in bob_html
    assert _rendered_components.get() is None

    for keys, username in ((alice_keys, "alice"), (bob_keys, "bob")):
        parent = restore_from_cache(keys[0])

        assert parent.items == [username]
        assert [child.items for child in parent.children] == [[username], [username]]
        assert all(child.parent is parent for child in parent.children)


def test_component_name_is_checked_when_there_is_a_parent():
    _, keys = _render("alice")
    parent = restore_from_cache(keys[0])

    assert restore_from_cache(keys[1], parent=parent, component_name="other") is None

    child = restore_from_cache(keys[1], parent=parent, component_name=f"{MODULE}.ChildView")

    assert child.parent is parent


def test_access_is_checked_before_setup_when_there_is_a_parent(monkeypatch):
    _, keys = _render("alice")
    parent = restore_from_cache(keys[0])
    setup_calls = []
    monkeypatch.setattr(ChildView, "setup", lambda *args, **kwargs: setup_calls.append((args, kwargs)))

    def deny(component_class):
        raise UnicornAuthenticationError(component_class.__name__)

    with pytest.raises(UnicornAuthenticationError, match="ChildView"):
        restore_from_cache(keys[1], request=_get_request("bob"), check_access=deny, parent=parent)

    assert setup_calls == []
