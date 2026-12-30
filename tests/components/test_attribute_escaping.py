"""
Values which Django escaped should still be escaped after the HTML is parsed and serialized by `lxml`.
"""

import pytest
import shortuuid
from lxml import html

from django_unicorn.components import UnicornView
from django_unicorn.utils import html_element_to_string

VALUES = [
    "</noscript><img src=x onerror=alert(1)>",
    "<!--</noscript><img src=x onerror=alert(1)>-->",
    "<!--\"'</noscript><img src=x onerror=alert(1)>-->",
    "<!-- unfinished </noscript><img src=x>",
]


class NoScriptView(UnicornView):
    template_name = "templates/test_component_noscript.html"
    value = ""


@pytest.mark.parametrize("value", VALUES)
@pytest.mark.parametrize("minify", [False, True])
def test_attributes_stay_escaped(settings, value, minify):
    if minify:
        pytest.importorskip("htmlmin")

    settings.UNICORN = {**settings.UNICORN, "MINIFY_HTML": minify}
    component = NoScriptView(component_name="test", component_id=shortuuid.uuid()[:8], value=value)
    rendered = component.render()

    assert "<img src=x" not in rendered
    assert rendered.count("</noscript>") == 1

    root = html.fragment_fromstring(rendered)
    assert root.xpath("//img/@alt") == [value]
    assert root.xpath("//p/@title") == [value]


def test_element_is_not_changed():
    element = html.fragment_fromstring('<div title="<!--a-->" id="b"><!-- comment --><p class="<!--c-->">d</p></div>')

    actual = html_element_to_string(element)

    assert actual == ('<div title="&lt;!--a--&gt;" id="b"><!-- comment --><p class="&lt;!--c--&gt;">d</p></div>')
    assert element.get("title") == "<!--a-->"
    assert html_element_to_string(element) == actual
