from functools import lru_cache

from django.apps import apps
from django.conf import settings
from django.http import HttpRequest
from django.utils.module_loading import import_string

from django_unicorn.components import UnicornView
from django_unicorn.errors import UnicornAuthenticationError


@lru_cache(maxsize=8)
def _has_login_required_middleware(middleware: tuple[str, ...]) -> bool:
    """
    Whether `LoginRequiredMiddleware`, or a subclass of it, is enabled.
    """

    # The middleware cannot be enabled without this app, and importing it would raise an error
    # because it imports the `User` model
    if not apps.is_installed("django.contrib.auth"):
        return False

    try:
        from django.contrib.auth.middleware import LoginRequiredMiddleware  # noqa: PLC0415
    except ImportError:
        # Django < 5.1
        return False

    for path in middleware:
        # Middleware can also be a function
        middleware_class = import_string(path)

        if isinstance(middleware_class, type) and issubclass(middleware_class, LoginRequiredMiddleware):
            return True

    return False


def check_authentication(request: HttpRequest | None, component_class: type[UnicornView]) -> None:
    """
    Enforce authentication for components that have not opted into public access, but only when
    `LoginRequiredMiddleware` is actually enabled in MIDDLEWARE.
    """

    if not _has_login_required_middleware(tuple(getattr(settings, "MIDDLEWARE", []))):
        return

    user = getattr(request, "user", None)

    if user is not None and not getattr(user, "is_authenticated", True):
        meta = getattr(component_class, "Meta", None)

        if not getattr(meta, "login_not_required", False):
            raise UnicornAuthenticationError("Authentication required")
