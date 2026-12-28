import json
import re

import pytest
from django.http import HttpResponseRedirect

from django_unicorn.components.unicorn_view import UnicornView


def _render_redirect(url):
    component = UnicornView(component_name="test", component_id="123")
    component._mount_result = HttpResponseRedirect(url)

    return component._mount_result.url, component.render()


@pytest.mark.parametrize(
    "url",
    [
        "/safe';alert(document.cookie);//",
        '/safe";alert(document.cookie);//',
        "/safe\\';alert(document.cookie);//",
        "/safe\n';alert(document.cookie);//",
        "/safe</script><script>alert(document.cookie)</script>",
        "/dashboard/?a=1&b=2",
    ],
)
def test_render_redirect_url_stays_inside_string(url):
    """The script should only contain one string literal, which is exactly the redirect URL."""
    redirect_url, html = _render_redirect(url)

    match = re.fullmatch(r'<script>window\.location\.href = ("(?:[^"\\]|\\.)*");</script>', html)

    assert match
    assert json.loads(match.group(1)) == redirect_url
    assert html.count("<") == 2  # only the opening and closing script tag


def test_render_redirect_safe_url():
    """Test that safe URLs still work correctly."""
    _, html = _render_redirect("/dashboard/")

    assert html == '<script>window.location.href = "/dashboard/";</script>'
