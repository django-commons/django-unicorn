import pytest
from tests.views.message.utils import post_and_get_response

from django_unicorn.components import UnicornView


class MetaTemplateView(UnicornView):
    count = 0

    class Meta:
        template_html = "<div>{{ count }}</div>"

    def increment(self):
        self.count += 1


class ParentView(UnicornView):
    label = "before"
    template_html = (
        "{% load unicorn %}<div>{{ label }}"
        "{% unicorn 'tests.views.message.test_inline_template.ChildView' key='child' %}</div>"
    )


class ChildView(UnicornView):
    template_html = "<span>child</span>"

    def update_parent(self):
        self.parent.label = "after"
        self.parent.force_render = True


def _call(client, component, method_name, data):
    return post_and_get_response(
        client,
        url=f"/message/{component.component_name}",
        component_id=component.component_id,
        data=data,
        action_queue=[{"type": "callMethod", "payload": {"name": method_name}}],
    )


@pytest.mark.parametrize("requests", [1, 2])
def test_meta_template_html_after_cache(client, requests):
    component = UnicornView.create(
        component_id=f"inline-{requests}", component_name="tests.views.message.test_inline_template.MetaTemplateView"
    )

    for count in range(requests):
        response = _call(client, component, "increment", {"count": count})

    assert f">{requests}</div>" in response["dom"]


def test_child_updates_parent(client):
    parent = UnicornView.create(
        component_id="inline-parent", component_name="tests.views.message.test_inline_template.ParentView"
    )
    parent.render(init_js=True)

    response = _call(client, parent.children[0], "update_parent", {})

    assert "after" in response["parent"]["dom"]
    assert "<span" in response["parent"]["dom"]
