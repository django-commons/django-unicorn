import? 'adamghill.justfile'
import? '../dotfiles/just/justfile'

src := "src/django_unicorn"

# Set up a new clone: Python and npm packages, and the git hooks
sync:
    # Some of the locked packages do not have a wheel for the latest Python yet
    [ -d .venv ] || uv venv --python 3.12
    uv sync --all-extras
    npm ci
    uv run --all-extras pre-commit install

# Lint, type-check and run the Python and JavaScript tests: run before you commit
check: lint type test-python test-js

# Lint Python
lint:
    uv run --all-extras ruff check .
    uv run --all-extras ruff format --check .

# Format Python and fix what `ruff` can
fmt:
    uv run --all-extras ruff format .
    uv run --all-extras ruff check --fix .

# List commands
_default:
    just --list --unsorted --justfile {{ justfile() }} --list-heading $'Available commands:\n'

# Grab default `adamghill.justfile` from GitHub
fetch:
  curl https://raw.githubusercontent.com/adamghill/dotfiles/master/just/justfile > adamghill.justfile

# Run the dev server for the example project
runserver:
    -uv run --all-extras example/manage.py runserver 0:8080

# Create the database for the example project and load its data (resets the flavors that are in the fixture)
example-setup:
    uv run --all-extras example/manage.py migrate
    uv run --all-extras example/manage.py loaddata flavors

# Run the Python matrix test suite
test-python-matrix:
    act -W .github/workflows/python.yml -j test

# Run the JavaScript unit tests
test-js:
    npm run-script test

# Run the Python, JavaScript and browser tests
test-all: test-python test-js test-e2e

# Build the JavaScript library
js-build:
    npm run build

# Install JS dependencies
js-install:
    npm install

# Run Python unit tests
[positional-arguments]
test-python *args:
    uv run --all-extras pytest -m 'not slow and not playwright' "$@"

# Run Python unit tests with benchmarks
test-python-benchmarks:
    uv run --all-extras pytest tests/benchmarks/ --benchmark-autosave --benchmark-only

# Run Python unit tests with compared benchmarks
test-python-benchmarks-compare:
    uv run --all-extras pytest tests/benchmarks/ --benchmark-only --benchmark-compare

# Run tests with coverage
test-python-coverage:
    uv run --all-extras pytest --cov=django_unicorn

# Check the types of the package
type:
    uv run --all-extras ty check src

# Sphinx autobuild
docs-serve:
    uv run --all-extras sphinx-autobuild -W docs/source docs/build

# Build documentation
docs-build:
    uv run --all-extras sphinx-build -W docs/source docs/build

# Build everything (checks, JS, docs)
build:
    just type
    just test-python
    just js-install
    just js-build
    just docs-build

# Install the browser for the e2e tests
test-e2e-install:
    uv run --all-extras playwright install chromium

# Run e2e tests; this starts its own server and uses a separate database
[positional-arguments]
test-e2e *args:
    uv run --all-extras pytest -c tests/integration/pytest.toml tests/integration "$@"

# Run e2e tests with headed browser
[positional-arguments]
test-e2e-headed *args:
    just test-e2e --headed "$@"
