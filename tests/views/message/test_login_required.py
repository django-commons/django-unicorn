"""
Tests for LoginRequiredMiddleware compatibility.

When `django.contrib.auth.middleware.LoginRequiredMiddleware` is present in
MIDDLEWARE, the per-component `Meta.login_not_required` attribute controls
whether unauthenticated users can trigger actions.  When the middleware is
absent the check is skipped entirely so existing projects are not affected.
"""

import time

import django
import pytest
import shortuuid
from django.contrib.auth.models import AnonymousUser, User
from django.core.cache import cache
from django.test import RequestFactory
from tests.views.message.utils import post_and_get_response, sign_message

from django_unicorn.components import UnicornView
from django_unicorn.errors import UnicornAuthenticationError
from django_unicorn.views import message
from django_unicorn.views.action import CallMethod
from django_unicorn.views.message import UnicornMessageHandler
from django_unicorn.views.request import ComponentRequest

try:
    from django.contrib.auth.middleware import LoginRequiredMiddleware
except ImportError:
    LoginRequiredMiddleware = None

LOGIN_REQUIRED_MIDDLEWARE = "django.contrib.auth.middleware.LoginRequiredMiddleware"

# ── Fake components ───────────────────────────────────────────────────────────


class FakePublicComponent(UnicornView):
    """Opts into public access — reachable without authentication."""

    template_name = "templates/test_component.html"
    count = 0

    class Meta:
        login_not_required = True

    def increment(self):
        self.count += 1


class FakeProtectedComponent(UnicornView):
    """Default behaviour — blocked when LoginRequiredMiddleware is active and
    the user is not authenticated."""

    template_name = "templates/test_component.html"
    count = 0

    def increment(self):
        self.count += 1


# ── Helper ────────────────────────────────────────────────────────────────────


def _build_handler(component_name: str, user) -> tuple:
    """
    Return *(handler, component_request)* for the given component and user.

    Uses RequestFactory so the actual middleware stack is not invoked —
    this lets us isolate just the per-component auth guard inside
    `UnicornMessageHandler._process_request`.
    """
    rf = RequestFactory()
    data: dict = {}
    payload = {
        "actionQueue": [],
        "data": data,
        "id": shortuuid.uuid()[:8],
        "epoch": time.time(),
        "hash": None,
    }
    request = rf.post(
        f"/message/{component_name}",
        data=sign_message(payload, f"/message/{component_name}"),
        content_type="application/json",
    )
    request.user = user
    component_request = ComponentRequest(request, component_name)
    handler = UnicornMessageHandler(request)
    return handler, component_request


# ── Tests ─────────────────────────────────────────────────────────────────────


def test_no_middleware_anonymous_user_passes_protected_component(settings):
    """Without LoginRequiredMiddleware in MIDDLEWARE the auth guard is never
    evaluated, so anonymous users are not blocked."""
    assert LOGIN_REQUIRED_MIDDLEWARE not in settings.MIDDLEWARE

    handler, component_request = _build_handler(
        "tests.views.message.test_login_required.FakeProtectedComponent",
        AnonymousUser(),
    )

    try:
        handler._process_request(component_request)
    except UnicornAuthenticationError:
        pytest.fail("UnicornAuthenticationError was raised even though LoginRequiredMiddleware is not configured")


def test_middleware_blocks_anonymous_on_protected_component(settings):
    """An unauthenticated user hitting a component that has not set
    `Meta.login_not_required = True` should receive UnicornAuthenticationError."""
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, LOGIN_REQUIRED_MIDDLEWARE]

    handler, component_request = _build_handler(
        "tests.views.message.test_login_required.FakeProtectedComponent",
        AnonymousUser(),
    )

    with pytest.raises(UnicornAuthenticationError):
        handler._process_request(component_request)


def test_middleware_allows_anonymous_on_public_component(settings):
    """Components that set `Meta.login_not_required = True` remain accessible
    to unauthenticated users even when LoginRequiredMiddleware is active."""
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, LOGIN_REQUIRED_MIDDLEWARE]

    handler, component_request = _build_handler(
        "tests.views.message.test_login_required.FakePublicComponent",
        AnonymousUser(),
    )

    try:
        handler._process_request(component_request)
    except UnicornAuthenticationError:
        pytest.fail("UnicornAuthenticationError was raised for a component with Meta.login_not_required=True")


def test_middleware_allows_authenticated_user_on_protected_component(settings, django_user_model):
    """An authenticated user can always interact with any component regardless
    of the `Meta.login_not_required` flag."""
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, LOGIN_REQUIRED_MIDDLEWARE]

    user = django_user_model.objects.create_user(username="lr_test_user", password="pass")

    handler, component_request = _build_handler(
        "tests.views.message.test_login_required.FakeProtectedComponent",
        user,
    )

    try:
        handler._process_request(component_request)
    except UnicornAuthenticationError:
        pytest.fail("UnicornAuthenticationError was raised for an authenticated user")


def test_handle_returns_401_json_for_unauthenticated_protected_component(client, settings):
    """The HTTP response for a blocked unauthenticated request is 401 JSON."""
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE,
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        LOGIN_REQUIRED_MIDDLEWARE,
    ]

    response = post_and_get_response(
        client,
        url="/message/tests.views.message.test_login_required.FakeProtectedComponent",
        data={},
        return_response=True,
    )

    assert response.status_code == 401
    assert "error" in response.json()


def test_message_view_has_login_not_required_attribute():
    """On Django 5.1+, the message endpoint carries `login_required=False` (set
    by Django's `login_not_required` decorator) so LoginRequiredMiddleware lets
    the AJAX call through to the view without redirecting."""

    if django.VERSION >= (5, 1):
        # Django's login_not_required decorator sets login_required=False
        assert getattr(message, "login_required", True) is False


# ── No component code should run before the authentication check ───────────────

lifecycle_calls = []


class CustomLoginRequiredMiddleware(LoginRequiredMiddleware or object):
    """Projects can subclass the middleware, e.g. to change the redirect."""


class FakeLifecycleComponent(UnicornView):
    template_name = "templates/test_component.html"

    def setup(self, request, *args, **kwargs):
        lifecycle_calls.append("setup")
        super().setup(request, *args, **kwargs)

    def mount(self):
        lifecycle_calls.append("mount")

    def hydrate(self):
        lifecycle_calls.append("hydrate")

    def complete(self):
        lifecycle_calls.append("complete")


@pytest.mark.skipif(LoginRequiredMiddleware is None, reason="Requires Django 5.1+")
@pytest.mark.parametrize(
    "middleware",
    [LOGIN_REQUIRED_MIDDLEWARE, "tests.views.message.test_login_required.CustomLoginRequiredMiddleware"],
)
@pytest.mark.parametrize("cached", [False, True])
def test_blocked_component_runs_no_code(settings, middleware, cached):
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, middleware]
    # pytest might import this file with a different name than its path, so use `__name__` to make sure
    # that the component and the test share the same `lifecycle_calls`
    name = f"{__name__}.FakeLifecycleComponent"
    handler, component_request = _build_handler(name, AnonymousUser())
    lifecycle_calls.clear()

    if cached:
        UnicornView.create(component_id=component_request.id, component_name=name)
        assert "mount" in lifecycle_calls

    lifecycle_calls.clear()

    with pytest.raises(UnicornAuthenticationError):
        handler._process_request(component_request)

    assert lifecycle_calls == []
    assert (cache.get(f"unicorn:component:{component_request.id}") is not None) is cached


class ProtectedParentView(FakeProtectedComponent):
    pass


@pytest.mark.skipif(LoginRequiredMiddleware is None, reason="Requires Django 5.1+")
@pytest.mark.parametrize("is_authenticated", [False, True])
def test_public_child_can_not_call_protected_parent(settings, is_authenticated):
    """Anonymous users can't use a public child to call a method on its protected parent."""

    settings.MIDDLEWARE = [*settings.MIDDLEWARE, LOGIN_REQUIRED_MIDDLEWARE]
    user = User(username="test") if is_authenticated else AnonymousUser()

    handler, component_request = _build_handler(f"{__name__}.FakePublicComponent", user)
    parent = UnicornView.create(
        component_id=shortuuid.uuid()[:8], component_name=f"{__name__}.ProtectedParentView", request=handler.request
    )
    UnicornView.create(
        component_id=component_request.id,
        component_name=component_request.name,
        parent=parent,
        request=handler.request,
    )
    component_request.action_queue = [
        CallMethod({"type": "callMethod", "payload": {"name": "$parent.increment()"}}),
    ]

    if is_authenticated:
        assert handler.handle(component_request)["parent"]["data"]["count"] == 1
    else:
        with pytest.raises(UnicornAuthenticationError):
            handler.handle(component_request)

        assert UnicornView.create(component_id=parent.component_id, component_name=parent.component_name).count == 0  # type: ignore
