import pytest
from django.template import engines

from django_unicorn.components import UnicornView

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<title>Direct</title>
<script>if (1 < 2 && true) { window.before = "🦄"; }</script>
</head>
<body class="page">
<p>before</p>
<div unicorn:view>name: {{ name }}</div>
<p>after</p>
</body>
</html>"""


class DirectView(UnicornView):
    name = "World"
    rendered_html = ""

    def rendered(self, html):
        type(self).rendered_html = html

    class Meta:
        exclude = ("rendered_html",)


def _get(rf, template):
    view = DirectView.as_view(template_name=engines["django"].from_string(template))

    return view(rf.get("/")).render().content.decode()


def test_direct_view_includes_page(rf):
    actual = _get(rf, PAGE)

    assert actual.startswith('<!DOCTYPE html>\n<html lang="en">')
    assert actual.rstrip().endswith("</html>")
    assert '<meta http-equiv="Content-Type" content="text/html; charset=utf-8">' in actual
    assert "<title>Direct</title>" in actual
    assert '<script>if (1 < 2 && true) { window.before = "🦄"; }</script>' in actual
    assert '<body class="page">' in actual
    assert "<p>before</p>" in actual
    assert "<p>after</p>" in actual


def test_direct_view_only_initializes_component_element(rf):
    actual = _get(rf, PAGE)

    assert "<div unicorn:view unicorn:id=" in actual
    assert "name: World</div>" in actual

    for attribute in ("unicorn:id", "unicorn:name", "unicorn:data", "unicorn:meta"):
        assert actual.count(f"{attribute}=") == 1


@pytest.mark.parametrize("doctype", ["", "<!doctype html>", '<!DOCTYPE html SYSTEM "about:legacy-compat">'])
def test_direct_view_keeps_doctype(rf, doctype):
    actual = _get(rf, f"\n{doctype}<html><body><div unicorn:view>{{{{ name }}}}</div></body></html>")

    assert actual.lstrip().startswith(f"{doctype}\n<html>" if doctype else "<html>")
    assert actual.lower().count("<!doctype") == (1 if doctype else 0)


@pytest.mark.parametrize("comments", ["<!-- license -->", "<!-- first\nline -->\n<!-- <p>second</p> -->\n"])
def test_direct_view_keeps_doctype_after_comments(rf, comments):
    # Browsers use quirks mode when the doctype is missing
    actual = _get(rf, f"{comments}<!DOCTYPE html><html><body><div unicorn:view>{{{{ name }}}}</div></body></html>")

    assert actual.startswith(f"{comments}<!DOCTYPE html>\n<html>")


def test_direct_view_ignores_doctype_in_comment(rf):
    actual = _get(rf, "<!-- <!DOCTYPE html> --><html><body><div unicorn:view>{{ name }}</div></body></html>")

    assert actual.startswith("<html>")


def test_direct_view_without_page(rf):
    actual = _get(rf, "<div unicorn:view>{{ name }}</div>")

    assert actual.startswith("<div unicorn:view")
    assert "<html" not in actual
    assert "<body" not in actual


def test_direct_view_rendered_hook_gets_component(rf):
    _get(rf, PAGE)

    assert DirectView.rendered_html.startswith("<div unicorn:view")
    assert "<html" not in DirectView.rendered_html


def test_direct_view_minified_includes_page(rf, settings):
    pytest.importorskip("htmlmin")
    settings.UNICORN = {**getattr(settings, "UNICORN", {}), "MINIFY_HTML": True}

    actual = _get(rf, PAGE.replace("<p>after</p>", "<p>after</p>     \n\n     "))

    assert "<title>Direct</title>" in actual
    assert "unicorn:id=" in actual
    assert "<p>after</p>     \n" not in actual


def test_direct_view_rerender_only_includes_component(rf):
    # Updates from the message endpoint replace the component element, so they can't include the page
    component = DirectView(
        component_id="direct-view-rerender",
        component_name="direct-view",
        template_name=engines["django"].from_string(PAGE),
        request=rf.get("/"),
    )

    actual = component.render()

    assert actual.startswith("<div unicorn:view")
    assert "<html" not in actual
    assert "<title>" not in actual


def test_component_with_html_in_attribute_is_not_a_page(rf):
    actual = _get(rf, """<div><iframe srcdoc="<html><body>{{ name }}</body></html>"></iframe></div>""")

    assert actual.startswith("<div unicorn:id=")
    assert actual.endswith("</div>")
