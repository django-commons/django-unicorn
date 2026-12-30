# 0027. Remove what isn't worth keeping in 1.0

Status: Proposed · 2026-12-30

## Decision
Deprecate these with a warning, and remove them in 1.0:

- **`MINIFY_HTML`.** `htmlmin` imports `cgi`, which Python 3.13 removed, so it doesn't work there. It was also part of an
  escaping bug that was fixed in 0.69.0. Compressing responses does more.
- **The `DJANGO_UNICORN` setting**, renamed to `UNICORN` in 0.18.0.
- **The `RELOAD_SCRIPT_ELEMENTS` setting**, which is now in `MORPHER`.
- **`unicorn:partial`**, when [0026](0026-regions-that-render-alone.md) replaces it.

1.0 is also when the browser can only change listed properties ([0015](0015-explicit-writable-properties.md)).

## Consequences
- 1.0 has breaking changes, but each one has a warning in a release before it.
