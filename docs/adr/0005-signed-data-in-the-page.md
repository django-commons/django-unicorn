# 0005. A component's data is in the page, and signed

Status: Accepted · 2020-07-13 · [`cc527c10`](https://github.com/django-commons/django-unicorn/commit/cc527c10), id and name since 0.68.0 ([`7dc18bec`](https://github.com/django-commons/django-unicorn/commit/7dc18bec))

## Context
The server needs a component's data for the next request, and `unicorn:model` needs it in the browser.

## Decision
- Public attributes are serialized to JSON in the page and sent back with every request.
- A checksum made with `SECRET_KEY` shows that the data came from the server. It also covers the component's id and
  name, so it can't be used for another component.
- `Meta.exclude` and `Meta.javascript_exclude` keep an attribute out of the page.

## Consequences
- An attribute is visible to visitors unless its name starts with an underscore or it is excluded.
- The checksum covers the data as it was rendered. Changes from inputs are applied after it is checked, so they are
  untrusted ([0012](0012-messages-are-untrusted.md), [0015](0015-explicit-writable-properties.md)).
- Data has to survive a round trip through JSON. Dictionaries, floats and dates each caused checksum errors.
