# Django Unicorn

A reactive component framework for Django: components are Python classes with Django templates, and the browser library sends actions to the server and morphs the returned HTML into the page. `docs/source/architecture.md` has the overview and `docs/source/views.md` the component API.

## Commands

`just --list` shows every recipe.

- `just sync` sets up a new clone: Python and npm packages, and the git hooks.
- `just check` before every commit: lint, types, Python tests and JavaScript tests, in about 10 seconds. `just fmt` fixes formatting.
- `just test-e2e` after changing the JavaScript, the message endpoint, rendering, or the example project. It runs Chromium against its own server and database; `-k` selects tests.
- `just js-build` after changing the JavaScript, and commit the new `unicorn.min.js`. CI fails when it doesn't match the source, and it is what sites use when `DEBUG` is off.
- `just docs-build` after changing the docs. Warnings are errors.

## Where things are

- `src/django_unicorn/components/unicorn_view.py`: `UnicornView`, including `_is_public`, which decides what the browser can see.
- `src/django_unicorn/views/`: the message endpoint. `message.py` handles a request, `action_parsers/` run its actions.
- `src/django_unicorn/property_access.py`: which properties the browser can read and change.
- `src/django_unicorn/cacher.py`: stores components, with their parents and children, between requests.
- `src/django_unicorn/static/unicorn/js/`: the browser library.
- `example/`: the example project. `tests/integration/` tests it in a browser and has its own `pytest.toml`, because the unit tests use the settings in `conftest.py`.

## Rules

- **Everything in a message is untrusted**, including the parts covered by the checksum, because `syncInput` changes data after the checksum is validated. Go through `property_access.py` to follow a property name from the browser, and check every part of a dotted name.
- **Component state is per visitor.** Set lists, dictionaries and objects in `mount()`. Never keep a component or a request on something shared by the process, e.g. a compiled template or a module-level cache.
- **Cached components are pickled**, so anything stored on one has to be pickleable.
- **Pin every bug with a test that fails without the fix.** Behaviour that depends on the browser gets its test in `tests/integration/`.
- **Report vulnerabilities privately** (`SECURITY.md`): keep the details out of public commits, issues and pull requests until the release.

## Decided

Decisions are in `docs/adr/` (index: `docs/adr/README.md`), including what is planned, deferred and rejected. Read the index before proposing a new approach. A new decision, or a rejected or deferred idea, gets an ADR.

Bring new information before proposing these again:

- An allowlist of modules for components: it breaks fully qualified component names. The checksum covers the name instead (ADR 0003).
- Refusing the action name `create`: applications define their own. Only the inherited method is refused (ADR 0012).
- Keeping all component state in the page instead of the cache: too large a breaking change, and it makes pages bigger (ADR 0006).

Tests that post a message sign it with `sign_message` from `tests/views/message/utils.py`.

## Changelog and release

Add changes that users can see to `docs/source/changelog.md` under `## Unreleased`, with a link to the pull request and credit for the contributor. `DEVELOPING.md` has the release steps. Pushing a tag publishes to PyPI, so a person does that.
