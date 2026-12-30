"""
`updating_{property_name}` should be called once, with the new value, and only when the property changes.
"""

import pytest
from tests.views.message.utils import post_and_get_response

from django_unicorn.components import UnicornView

calls = []


class UpdatingView(UnicornView):
    template_name = "templates/test_component.html"
    count: int = 0

    def updating_count(self, value):
        calls.append((self.count, value))

        if value > 10:
            raise AssertionError("Too high")

    def increment(self):
        self.count += 1


@pytest.fixture(autouse=True)
def clear_calls():
    calls.clear()


def _post(client, *actions):
    return post_and_get_response(
        client,
        # pytest might import this file with a different name than its path, so use `__name__` to share `calls`
        url=f"/message/{__name__}.UpdatingView",
        data={"count": 1},
        action_queue=list(actions),
    )


def _sync(value):
    return {"type": "syncInput", "payload": {"name": "count", "value": value}}


def _call(name):
    return {"type": "callMethod", "payload": {"name": name}}


@pytest.mark.parametrize("action", [_sync("5"), _call("count=5")])
def test_called_before_change(client, action):
    assert _post(client, action)["data"]["count"] == 5
    assert calls == [(1, 5)]


def test_called_once_with_refresh(client):
    assert _post(client, _sync(5), _call("$refresh"))["data"]["count"] == 5
    assert calls == [(1, 5)]


@pytest.mark.parametrize("name", ["increment", "$refresh"])
def test_not_called_without_change_from_client(client, name):
    _post(client, _call(name))

    assert calls == []


def test_can_reject_value(client):
    assert _post(client, _sync(11)) == {"error": "Too high"}
