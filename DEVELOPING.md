# Developing

## Local development

1. Fork https://github.com/adamghill/django-unicorn`
1. `git clone` your forked repository
1. `cd django-unicorn`
1. Install [`uv`](https://docs.astral.sh/uv/), [`just`](https://just.systems/man/en/packages.html) and [Node.js](https://nodejs.org)
1. `just sync` to install the packages and git hooks
1. `just example-setup` to create the database for the example project
1. `just runserver`
1. Go to `localhost:8080` in your browser

`just check` runs the linter, type checker, Python tests and JavaScript tests. Run it before you commit.

If [django-lib-conventions](https://github.com/adamghill/django-lib-conventions) is checked out beside this repo, Claude Code uses its hooks. They are skipped otherwise.

## To install in another project

1. Download the repo to your local
1. `pip install -e ../django-unicorn` from inside the other project's virtualenv _or_ add `django-unicorn = { path="../django-unicorn", develop=true }` to the other project's `pyproject.toml`

## Build Sphinx documentation

1. `just docs-serve`

## Run unit tests on local environment

1. Python: `just test-python`
1. JavaScript: `npm run test`

## Run browser tests

These start the example project and use it with [Playwright](https://playwright.dev/python/). They use their own database, so `just runserver` is not needed.

1. `just test-e2e-install` to install the browser
1. `just test-e2e` _or_ `just test-e2e-headed` to see the browser
1. Arguments are passed to `pytest`, e.g. `just test-e2e -k wizard --tracing retain-on-failure`

## Run Python/Django matrix unit tests

1. Install [`act`](https://nektosact.com)
1. `act -W .github/workflows/python.yml -j test`

# Minify JavaScript

1. `npm install`
1. `npm run build`

## Release

1. Update `docs/source/changelog.md`
1. Update version in `pyproject.toml` and `uv.lock`, and the supported version in `SECURITY.md`
1. Commit changes
1. Tag the release: `git tag #.##.#`
1. Push `main` and wait for CI to pass
1. Push the tag: `git push origin #.##.#`
1. Approve the `pypi` environment in the "Publish" GitHub Action
1. The GitHub Action will automatically:
    - Build the JavaScript assets with the correct version
    - Build the Python package with the correct version
    - Publish to PyPI
    - Create a GitHub release
1. Make sure live package can be installed as expected (https://pypi.org/project/django-unicorn/)
