# 0010. Escape values by default

Status: Accepted · 2021-10-03 · [`aa5b9835`](https://github.com/django-commons/django-unicorn/commit/aa5b9835) (0.36.0, CVE-2021-42053)

## Decision
- Values from the browser are HTML encoded in responses. `Meta.safe` turns that off for a field.
- JavaScript functions that a component calls have to be on a namespace in `ALLOWED_JS_CALL_LIST`, by default only
  `Unicorn` ([`47022860`](https://github.com/django-commons/django-unicorn/commit/47022860), 0.67.0).

## Consequences
- A breaking change in 0.36.0 for components that returned HTML.
- `Meta.safe` fields can still be changed by the browser. That is intended, so only use it for trusted HTML.
