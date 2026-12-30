import pytest
from django.core.cache import cache, caches
from django.core.checks import run_checks
from django.core.management import call_command

from django_unicorn.checks import check_cache_is_shared
from django_unicorn.components import UnicornView, unicorn_view
from tests.views.message.utils import post_and_get_response

LOCMEM = {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
DUMMY = {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}
DATABASE = {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "unicorn_cache"}


class KwargView(UnicornView):
    template_html = "<div>{{ start }}</div>"
    _start = None

    def mount(self):
        self._start = self.component_kwargs.get("start")

    def get_start(self):
        return self._start


@pytest.mark.parametrize("backend", [LOCMEM, DUMMY])
def test_cache_is_not_shared(settings, backend):
    settings.CACHES = {"default": backend}

    (warning,) = check_cache_is_shared(None)

    assert warning.id == "django_unicorn.W001"
    assert "'default'" in warning.msg


def test_cache_is_shared(settings):
    settings.CACHES = {"default": DATABASE}

    assert check_cache_is_shared(None) == []


def test_cache_alias(settings):
    settings.CACHES = {"default": LOCMEM, "unicorn": DATABASE}
    settings.UNICORN = {**settings.UNICORN, "CACHE_ALIAS": "unicorn"}

    assert check_cache_is_shared(None) == []


def test_missing_cache_alias(settings):
    settings.UNICORN = {**settings.UNICORN, "CACHE_ALIAS": "missing"}

    assert check_cache_is_shared(None) == []


def test_only_checked_for_deploy(settings):
    settings.CACHES = {"default": LOCMEM}

    def ids(**kwargs):
        return [message.id for message in run_checks(**kwargs)]

    assert "django_unicorn.W001" not in ids()
    assert "django_unicorn.W001" in ids(include_deployment_checks=True)


@pytest.mark.django_db
def test_database_cache_keeps_component_state(client, settings):
    """
    The setup from the documentation should work when the next request goes to another process.
    """

    settings.CACHES = {"default": LOCMEM, "unicorn": DATABASE}
    settings.UNICORN = {**settings.UNICORN, "CACHE_ALIAS": "unicorn"}
    call_command("createcachetable", verbosity=0)

    name = f"{__name__}.KwargView"
    UnicornView.create(component_id="db-cache", component_name=name, kwargs={"start": 5})

    # Another process doesn't have anything in memory
    cache.clear()
    unicorn_view.views_cache.clear()
    unicorn_view.constructed_views_cache.clear()

    response = post_and_get_response(
        client,
        url=f"/message/{name}",
        component_id="db-cache",
        action_queue=[{"type": "callMethod", "payload": {"name": "get_start"}}],
    )

    assert response["return"]["value"] == 5
    assert caches["unicorn"].get("unicorn:component:db-cache") is not None
