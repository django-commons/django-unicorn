"""
Clients should only be able to send messages to a component that was rendered by the server.
"""

import sys
import time

import orjson
import pytest
from tests.views.message.utils import sign_message

from django_unicorn.components import UnicornView
from django_unicorn.components.unicorn_template_response import get_root_element
from django_unicorn.errors import ComponentClassLoadError
from django_unicorn.utils import generate_component_checksum

PREFIX = "tests.views.test_security_component_identity"
UNUSED_MODULE = "sndhdr_unicorn_test"


class PublicView(UnicornView):
    template_name = "templates/test_component.html"
    name = "World"


class AdminView(UnicornView):
    template_name = "templates/test_component.html"
    name = "World"
    approved = False

    def approve(self):
        type(self).approved = True


def _render(component_id="public-id"):
    """Get what a visitor can see on the page."""
    component = UnicornView.create(component_id=component_id, component_name=f"{PREFIX}.PublicView")
    root = get_root_element(component.render())

    return {
        "id": root.get("unicorn:id"),
        "data": orjson.loads(root.get("unicorn:data")),
        "meta": root.get("unicorn:meta"),
        "epoch": time.time(),
        "actionQueue": [],
    }


def _post(client, name, message):
    return client.post(f"/message/{name}", message, content_type="application/json").json()


def test_rendered_component_works_repeatedly(client):
    message = _render()
    message["actionQueue"] = [{"type": "syncInput", "payload": {"name": "name", "value": "a"}}]
    body = _post(client, f"{PREFIX}.PublicView", message)
    assert body["data"] == {"name": "a"}

    # The checksum from the response is valid for the next message
    message = {**message, "data": {**message["data"], **body["data"]}, "meta": body["meta"]}
    message["actionQueue"] = [{"type": "syncInput", "payload": {"name": "name", "value": "b"}}]
    assert _post(client, f"{PREFIX}.PublicView", message)["data"] == {"name": "b"}


def test_checksum_is_rejected_for_other_component(client):
    message = {**_render(), "actionQueue": [{"type": "callMethod", "payload": {"name": "approve"}}]}

    assert _post(client, f"{PREFIX}.AdminView", message)["error"] == "Checksum does not match"
    assert AdminView.approved is False


def test_checksum_is_rejected_for_other_id(client):
    message = {**_render(), "id": "other-id"}

    assert _post(client, f"{PREFIX}.PublicView", message)["error"] == "Checksum does not match"


def test_module_is_not_imported(client, tmp_path, monkeypatch):
    (tmp_path / f"{UNUSED_MODULE}.py").write_text("")
    monkeypatch.syspath_prepend(tmp_path)

    assert _post(client, f"{UNUSED_MODULE}.Anything", _render())["error"] == "Checksum does not match"
    assert UNUSED_MODULE not in sys.modules


def test_checksum_parts_are_unambiguous():
    assert generate_component_checksum({}, component_id="b", component_name="a") != generate_component_checksum(
        {}, component_id="", component_name="a', 'b"
    )


@pytest.mark.parametrize("name", ["json.JSONDecoder", "json.dumps"])
def test_only_components_are_constructed(client, name):
    message = {"id": "not-a-component", "data": {}, "epoch": time.time(), "actionQueue": []}

    with pytest.raises(ComponentClassLoadError, match="is not a component"):
        _post(client, name, sign_message(message, f"/message/{name}"))
