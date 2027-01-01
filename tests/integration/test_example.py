"""
Browser tests for the example project. Run them with `just test-e2e`.

`expect` retries until it passes or times out, so there is no need to wait for a response.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from example.coffee.models import Favorite, Flavor

pytestmark = [
    pytest.mark.integration,
    pytest.mark.playwright,
]

PAGES = (
    "/",
    "/text-inputs",
    "/html-inputs",
    "/objects",
    "/validation",
    "/polling",
    "/models",
    "/nested",
    "/js",
    "/direct-view",
    "/redirects",
    "/wizard",
    "/test-datetime",
)


@pytest.mark.parametrize("path", PAGES)
def test_page_loads(page: Page, path):
    """`browser_errors` also checks that there are no errors."""

    page.goto(path)

    expect(page).to_have_title("django-unicorn examples")
    expect(page.locator("[unicorn\\:id]").first).to_be_visible()
    page.wait_for_function("window.Unicorn !== undefined")


def test_index_call_from_outside_of_component(page: Page):
    page.goto("/")

    page.get_by_role("button", name="Method call from outside").click()

    expect(page.locator("[unicorn\\:id]")).to_contain_text("set_name method called", ignore_case=True)


class TestTextInputs:
    @pytest.fixture(autouse=True)
    def component(self, page: Page, browser_errors):  # noqa: ARG002
        page.goto("/text-inputs")

        return page.locator("[unicorn\\:id]").first

    def test_model(self, page: Page, component):
        expect(component).to_contain_text("Hello World")

        component.locator("input[unicorn\\:model='name']").nth(1).fill("Playwright")

        expect(component).to_contain_text("Hello Playwright")
        # The other component on the page does not change
        expect(page.locator("[unicorn\\:id]").nth(1)).to_contain_text("Hello World")

    def test_model_lazy(self, component):
        text_input = component.locator("#lazyName")
        text_input.fill("Lazy")
        text_input.blur()

        expect(component).to_contain_text("Hello Lazy")

    def test_model_defer(self, component):
        component.locator("#deferName").fill("Deferred")
        expect(component).to_contain_text("Hello World")

        component.get_by_role("button", name="set_name(name='test kwarg')").click()
        expect(component).to_contain_text("Hello Test Kwarg")

    def test_partial(self, component):
        component.locator("#uniqueName").fill("Partial")

        expect(component).to_contain_text("Targeted by key: Partial")
        expect(component).to_contain_text("Targeted by id: World")

    def test_keydown_escape(self, component):
        component.locator("#keydownEscapeName").press("Escape")

        expect(component).to_contain_text("Hello Escape!")

    def test_set_and_reset(self, component):
        component.get_by_role("button", name="name='human'").click()
        expect(component).to_contain_text("Hello Human")

        component.get_by_role("button", name="Reset the component").click()
        expect(component).to_contain_text("Hello World")


class TestHtmlInputs:
    def test_checkbox(self, page: Page):
        page.goto("/html-inputs")
        toggles = page.locator("#boolean-toggles-id")
        expect(toggles).to_contain_text("Nope")

        page.locator("#check").check()

        expect(toggles).to_contain_text("Yes!")

    def test_todo(self, page: Page):
        page.goto("/html-inputs")
        todo = page.locator("[unicorn\\:name='todo']").first
        task = todo.locator("#task")

        task.fill("ab")
        todo.get_by_role("button", name="Add").click()
        expect(todo).to_contain_text("at least 3 characters")

        task.fill("laundry")
        todo.get_by_role("button", name="Add").click()
        expect(todo.get_by_role("listitem")).to_have_text("laundry")
        expect(task).to_have_value("")

        # Components do not share the list
        expect(page.locator("[unicorn\\:name='todo']").nth(1)).to_contain_text("No tasks")


class TestObjects:
    def test_nested_dictionary(self, page: Page):
        page.goto("/objects")

        page.locator("#nestedDictionary").fill("changed")

        expect(page.locator("body")).to_contain_text("dictionary.nested.name: changed")

    def test_pydantic(self, page: Page):
        page.goto("/objects")

        page.locator("#pydanticField").fill("Anansi Boys")

        expect(page.locator("body")).to_contain_text("pydantic_field.title: Anansi Boys")

    def test_enum(self, page: Page):
        page.goto("/objects")

        page.get_by_role("button", name="Color.GREEN").click()

        expect(page.locator("body")).to_contain_text("color: Color.GREEN")


class TestValidation:
    @pytest.fixture(autouse=True)
    def component(self, page: Page, browser_errors):  # noqa: ARG002
        page.goto("/validation")

        return page.locator("[unicorn\\:id]")

    def test_model(self, page: Page, component):
        expect(component).to_contain_text("{{ text }}: hello")

        page.locator("#textId").fill("testing")

        expect(component).to_contain_text("{{ text }}: testing")

    def test_validate(self, page: Page, component):
        page.get_by_role("button", name="$validate").click()

        expect(component).to_contain_text("This field is required")
        expect(page.locator("#emailId")).to_have_attribute("unicorn:error:required", re.compile("required"))

    def test_set_and_reset(self, page: Page, component):
        page.get_by_role("button", name="set_text_no_validation()").click()
        expect(component).to_contain_text("{{ text }}: no validation")

        page.get_by_role("button", name="$reset", exact=True).click()
        expect(component).to_contain_text("{{ text }}: hello")


class TestSlowRequest:
    """`slow_update` takes 0.8 seconds, so what happens next is before its response."""

    @pytest.fixture(autouse=True)
    def button(self, page: Page, browser_errors):  # noqa: ARG002
        page.goto("/polling")

        with page.expect_response(lambda r: "polling_disabled=True" in (r.request.post_data or "")):
            page.get_by_role("button", name="Disable Polling").click()

        return page.get_by_role("button", name="Increase counter")

    def test_quick_clicks_are_all_counted(self, button):
        for _ in range(3):
            button.click()

        expect(button).to_have_text("Increase counter: 3")

    def test_next_action_keeps_the_change(self, page: Page, button):
        button.click()

        with page.expect_response(lambda r: "polling_disabled=False" in (r.request.post_data or "")):
            page.get_by_role("button", name="Enable Polling").click()

        expect(button).to_have_text("Increase counter: 1")

    def test_typing_is_kept(self, page: Page, button):
        text_input = page.locator("#dateExampleId")

        with page.expect_response(lambda r: "slow_update" in (r.request.post_data or "")):
            button.click()
            text_input.fill("2024-01-02T03:04:05")

        expect(button).to_have_text("Increase counter: 1")
        expect(text_input).to_have_value(re.compile("2024-01-02T03:04:05"))
        expect(page.locator("[unicorn\\:id]")).to_contain_text("date_example: 2024-01-02T03:04:05")


def test_polling(page: Page):
    page.goto("/polling")
    messages = page.locator(".messages")

    # Each method returns a `PollUpdate` which changes the method to the other one
    expect(messages).to_contain_text("get_date called")
    expect(messages).to_contain_text("get_date2 called")
    expect(messages).to_contain_text("get_date called")


def test_models_save(page: Page):
    page.goto("/models")

    page.locator("input[unicorn\\:model='flavor.name']").fill("Playwright name")
    page.locator("input[unicorn\\:model='flavor.label']").fill("Playwright label")
    page.get_by_role("button", name="save_flavor").click()

    expect(page.locator("input[unicorn\\:model='flavors.0.name']")).to_have_value("Playwright name")
    assert Flavor.objects.filter(name="Playwright name", label="Playwright label").count() == 1


class TestNested:
    def test_edit_row(self, page: Page):
        flavor = Flavor.objects.all()[10]
        page.goto("/nested")
        rows = page.locator("tr[unicorn\\:id]")
        expect(rows).to_have_count(10)
        row = rows.first

        row.get_by_role("button", name="Edit").click()
        row.locator("input[unicorn\\:model\\.defer='model.name']").fill("Changed")
        row.get_by_role("button", name="Save").click()

        expect(row.get_by_role("button", name="Edit")).to_be_visible()
        expect(row).to_contain_text("Changed")
        flavor.refresh_from_db()
        assert flavor.name == "Changed"

    def test_child_updates_parent(self, page: Page):
        favorite = Favorite.objects.create(flavor=Flavor.objects.all()[10], is_favorite=False)
        page.goto("/nested")
        expect(page.locator("body")).to_contain_text("Favorite count: 0")

        page.locator("tr[unicorn\\:id]").first.get_by_role("checkbox").check()

        expect(page.locator("body")).to_contain_text("Favorite count: 1")
        favorite.refresh_from_db()
        assert favorite.is_favorite

    def test_child_creates_missing_model(self, page: Page):
        page.goto("/nested")

        page.locator("tr[unicorn\\:id]").first.get_by_role("checkbox").check()

        expect(page.locator("body")).to_contain_text("Favorite count: 1")
        assert Favorite.objects.filter(is_favorite=True).count() == 1


def test_js_call(page: Page):
    page.goto("/js")

    with page.expect_event("dialog") as dialog:
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Component view calls JavaScript", exact=True).click()

    assert dialog.value.message == "hello, world"


def test_direct_view(page: Page):
    page.goto("/direct-view")
    component = page.locator("[unicorn\\:id]")
    expect(component).to_contain_text("test")

    component.locator("input").fill("changed")

    expect(component).to_contain_text("changed")


class TestRedirects:
    def test_location(self, page: Page):
        page.goto("/redirects")

        page.get_by_text("Update Location").click()

        expect(page.locator("body")).to_contain_text("Current location count: 1")
        expect(page).to_have_url(re.compile(r"/redirects#1$"))
        expect(page).to_have_title("1")

    def test_back_and_forward(self, page: Page):
        body = page.locator("body")
        page.goto("/redirects")

        for count in (1, 2, 3):
            page.get_by_text("Update Location").click()
            expect(body).to_contain_text(f"Current location count: {count}")

        for count in (2, 1, 0):
            page.go_back()
            expect(body).to_contain_text(f"Current location count: {count}")

        page.go_forward()
        expect(body).to_contain_text("Current location count: 1")
        expect(page).to_have_url(re.compile(r"/redirects#1$"))

        # The component still works, and continues from the restored data
        page.get_by_text("Update Location").click()
        expect(body).to_contain_text("Current location count: 2")
        expect(page).to_have_url(re.compile(r"/redirects#2$"))

    def test_back_during_request(self, page: Page):
        body = page.locator("body")
        page.goto("/redirects")

        for count in (1, 2):
            page.get_by_text("Update Location").click()
            expect(body).to_contain_text(f"Current location count: {count}")

        routes = []
        page.route("**/message/**", lambda route: routes.append(route), times=1)
        with page.expect_request("**/message/**"):
            page.get_by_text("Update Location").click()

        page.go_back()
        expect(page).to_have_url(re.compile(r"/redirects#1$"))

        with page.expect_response(lambda r: "$refresh" in (r.request.post_data or "")):
            routes[0].continue_()

        expect(body).to_contain_text("Current location count: 1")
        expect(page).to_have_url(re.compile(r"/redirects#1$"))

    def test_hash(self, page: Page):
        page.goto("/redirects")

        page.get_by_text("Update Hash").click()

        expect(page.locator("body")).to_contain_text("Current hash count: 1")
        expect(page).to_have_url(re.compile(r"/redirects#1$"))


def test_wizard(page: Page):
    page.goto("/wizard")
    expect(page.locator("body")).to_contain_text("Step 1")

    page.get_by_role("button", name="Next").click()
    expect(page.locator("body")).to_contain_text("Address: 123 Main St")

    page.get_by_role("button", name="Next").click()
    expect(page.locator("body")).to_contain_text("Last step!")

    page.get_by_role("button", name="Start over").click()
    expect(page.locator("body")).to_contain_text("Step 1")
