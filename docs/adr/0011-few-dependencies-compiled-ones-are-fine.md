# 0011. Few dependencies, but compiled ones are fine

Status: Accepted · 2026-01-12 · [`a96d46b6`](https://github.com/django-commons/django-unicorn/commit/a96d46b6) (0.64.0)

## Context
Every request parses HTML and JSON, so the speed of both matters. BeautifulSoup was a known cost since 2021 ([#110](https://github.com/django-commons/django-unicorn/issues/110)).

## Decision
- `orjson` for JSON and `lxml` for HTML. Both have wheels for common platforms.
- No JavaScript packages at runtime; everything is in one bundled file.

## Consequences
- A platform without wheels is hard to support, e.g. 32-bit Python on Windows ([#105](https://github.com/django-commons/django-unicorn/issues/105)).
- `lxml` doesn't parse exactly like a browser. It lost the page around direct views ([#848](https://github.com/django-commons/django-unicorn/pull/848)) and left some attributes
  unescaped ([`d9579e1f`](https://github.com/django-commons/django-unicorn/commit/d9579e1f)).
