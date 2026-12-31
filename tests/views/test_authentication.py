import subprocess
import sys

SCRIPT = """
import django
from django.conf import settings

settings.configure(
    INSTALLED_APPS=["django.contrib.staticfiles", "django_unicorn"],
    MIDDLEWARE=["django.middleware.common.CommonMiddleware"],
    ROOT_URLCONF="django_unicorn.urls",
    SECRET_KEY="secret",
)
django.setup()

from django.test import RequestFactory
from django.urls import get_resolver

from django_unicorn.components import UnicornView
from django_unicorn.views.authentication import check_authentication

# Import the views
get_resolver().url_patterns

check_authentication(RequestFactory().get("/"), UnicornView)
"""


def test_auth_app_not_installed():
    """
    `django.contrib.auth` is optional. This needs a new process because the settings for the other
    tests include it.
    """

    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", SCRIPT], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stderr
