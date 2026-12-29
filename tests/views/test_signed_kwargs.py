"""
A component should get its original template arguments when it is not in the cache anymore.
"""

import base64
import json
import re

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.template import Context, Template
from django.utils.safestring import mark_safe

from django_unicorn.components import UnicornView, unicorn_view
from django_unicorn.signed_kwargs import MAX_LENGTH, pack_kwargs, unpack_kwargs
from example.coffee.models import Flavor

mounted = []


class KwargsView(UnicornView):
    template_html = "<div>{{ start }}</div>"
    start = 0
    secret = ""

    class Meta:
        javascript_exclude = ("secret",)

    def mount(self):
        mounted.append(self.component_kwargs)

    def noop(self):
        pass


NAME = f"{__name__}.KwargsView"


def _render(tag, **context):
    """
    Render like a page would, and get what the browser sends back.
    """

    html = Template("{% load unicorn %}" + tag).render(Context({"name": NAME, **context}))
    attributes = dict(re.findall(r"""unicorn:(\w+)=(?:"([^"]*)"|'[^']*')""", html))
    data = json.loads(re.search(r"unicorn:data='([^']*)'", html)[1])

    return {"id": attributes["id"], "data": data, "meta": attributes["meta"]}


def _lose_cache():
    cache.clear()
    unicorn_view.views_cache.clear()
    unicorn_view.constructed_views_cache.clear()
    mounted.clear()


def _send(client, page, *actions):
    actions = actions or ({"type": "callMethod", "payload": {"name": "noop"}},)
    message = {**page, "actionQueue": list(actions), "epoch": 1}
    response = client.post(f"/message/{NAME}", message, content_type="application/json")

    if response.status_code == 304:
        # Nothing changed, so the browser keeps what it has
        return {}, page

    response = response.json()

    if "error" not in response:
        page = {"id": page["id"], "data": response["data"], "meta": response["meta"]}

    return response, page


@pytest.mark.parametrize("value", ["a", "", 5, 1.5, True, None])
def test_kwarg_is_restored(client, value):
    page = _render("{% unicorn name start=value %}", value=value)
    _lose_cache()

    response, _ = _send(client, page)

    assert "error" not in response
    assert mounted == [{"start": value}]
    assert type(mounted[0]["start"]) is type(value)


@pytest.mark.django_db
def test_model_is_restored(client):
    flavor = Flavor.objects.create(name="vanilla")
    page = _render("{% unicorn name start=flavor %}", flavor=flavor)
    Flavor.objects.update(name="chocolate")
    _lose_cache()

    response, _ = _send(client, page)

    assert "error" not in response
    assert mounted[0]["start"] == flavor


@pytest.mark.django_db
def test_deleted_model_is_ignored(client, caplog):
    flavor = Flavor.objects.create(name="vanilla")
    page = _render("{% unicorn name start=flavor %}", flavor=flavor)
    flavor.delete()
    _lose_cache()

    _send(client, page)

    assert mounted == [{}]
    assert "without some of its template arguments" in caplog.text


def test_restored_after_responses(client):
    """
    The arguments have to be in every response, including after the component was restored.
    """

    page = _render("{% unicorn name start=5 %}")

    for _ in range(3):
        _, page = _send(client, page)
        _lose_cache()
        _, page = _send(client, page)

        assert mounted == [{"start": 5}]


def test_client_cannot_change_kwarg(client):
    """
    The client can change a public attribute and get the new data signed, but not what `mount` gets.
    """

    page = _render("{% unicorn name start=5 %}")
    _, page = _send(client, page, {"type": "syncInput", "payload": {"name": "start", "value": 999}})
    assert page["data"]["start"] == 999
    _lose_cache()

    _send(client, page)

    assert mounted == [{"start": 5}]


def test_client_cannot_forge_kwargs(client):
    page = _render("{% unicorn name start=5 %}")
    checksum, _ = page["meta"].split(".")
    forged = base64.urlsafe_b64encode(b'{"v":{"start":999}}').decode().rstrip("=")
    _lose_cache()

    for meta in (f"{checksum}.{forged}", checksum, f"{checksum}."):
        response, _ = _send(client, {**page, "meta": meta})

        assert response == {"error": "Checksum does not match"}

    assert mounted == []


def test_client_cannot_use_kwargs_of_other_component(client):
    page = _render("{% unicorn name start=5 %}")
    other = _render("{% unicorn name start=6 %}")
    _lose_cache()

    response, _ = _send(client, {**page, "meta": other["meta"]})

    assert response == {"error": "Checksum does not match"}


def test_hidden_kwarg_is_not_in_page(client, caplog):
    page = _render("{% unicorn name start=5 secret='hunter2' %}")
    packed = page["meta"].split(".")[1]
    decoded = base64.urlsafe_b64decode(packed + "==").decode()

    assert "secret" not in decoded
    assert "hunter2" not in decoded

    _lose_cache()
    _send(client, page)

    assert mounted == [{"start": 5}]
    assert "without some of its template arguments" in caplog.text


def test_no_kwargs_does_not_change_meta():
    assert "." not in _render("{% unicorn name %}")["meta"]


@pytest.mark.parametrize("value", [mark_safe("<b>"), ["a"], AnonymousUser(), "a" * MAX_LENGTH])
def test_unsupported_values(value, caplog):
    component = KwargsView(component_id="unsupported", component_name=NAME)
    packed = pack_kwargs(component, {"start": value})

    assert len(packed) < 20
    assert unpack_kwargs(packed, NAME) == {}
    assert "without some of its template arguments" in caplog.text


@pytest.mark.django_db
def test_database_is_not_used_when_blocked(client, settings, django_assert_num_queries):
    pytest.importorskip("django", minversion="5.1")
    flavor = Flavor.objects.create(name="vanilla")
    page = _render("{% unicorn name start=flavor %}", flavor=flavor)
    _lose_cache()
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE,
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.auth.middleware.LoginRequiredMiddleware",
    ]

    with django_assert_num_queries(0):
        response, _ = _send(client, page)

    assert response == {"error": "Authentication required"}


def test_cached_component_is_not_mounted_again(client):
    page = _render("{% unicorn name start=5 %}")
    mounted.clear()

    response, _ = _send(client, page)

    assert "error" not in response
    assert mounted == []
