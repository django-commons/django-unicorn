import pytest
from tests.views.message.utils import post_and_get_response

from django_unicorn.views.message import _warn_about_serial_setting

URL = "/message/tests.views.fake_components.FakeComponent"


@pytest.fixture(autouse=True)
def reset_warning():
    _warn_about_serial_setting.cache_clear()
    yield
    _warn_about_serial_setting.cache_clear()


@pytest.mark.parametrize("serial, count", [({"ENABLED": True}, 1), ({"ENABLED": False}, 0), (None, 0)])
def test_removed_serial_setting_warns_once(client, settings, caplog, serial, count):
    settings.UNICORN = {**settings.UNICORN, "SERIAL": serial}

    for _ in range(2):
        body = post_and_get_response(client, url=URL, data={})
        assert "queued" not in body

    assert len([r for r in caplog.records if "SERIAL" in r.getMessage()]) == count
