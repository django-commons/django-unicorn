import os

import pytest
from django.conf import settings
from django.core.management import call_command


@pytest.fixture(scope="session", autouse=True)
def example_project():
    if settings.ROOT_URLCONF != "example.project.urls":
        pytest.exit("The browser tests need the settings of the example project. Use `just test-e2e`.", returncode=1)

    # Playwright runs an event loop in this thread, so Django would refuse to use the database
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"


@pytest.fixture(scope="session")
def base_url(example_project, live_server):  # noqa: ARG001
    """
    Lets tests use relative urls, e.g. `page.goto("/polling")`.
    """

    return live_server.url


@pytest.fixture(autouse=True)
def seed_data(example_project, transactional_db):  # noqa: ARG001
    # The database is flushed after every test
    call_command("loaddata", "flavors", verbosity=0)


@pytest.fixture(autouse=True)
def browser_errors(seed_data, page, base_url):  # noqa: ARG001
    """
    Fails the test if there was a JavaScript error, or an error response from the example server.

    A test that expects an error can check the list and then `clear()` it.
    """

    errors = []

    def on_console(message):
        # Responses are checked below, and other servers, e.g. a CDN, are ignored
        if message.type == "error" and not message.text.startswith("Failed to load resource"):
            errors.append(f"console: {message.text}")

    def on_response(response):
        if response.url.startswith(base_url) and response.status >= 400:
            errors.append(f"{response.status}: {response.request.method} {response.url}")

    page.on("console", on_console)
    page.on("pageerror", lambda error: errors.append(f"uncaught: {error}"))
    page.on("response", on_response)

    yield errors

    assert not errors, "Errors in the browser:\n" + "\n".join(errors)
