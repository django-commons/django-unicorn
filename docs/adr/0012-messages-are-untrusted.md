# 0012. Everything in a message is untrusted

Status: Accepted · 2026-12-27 · [`7dc18bec`](https://github.com/django-commons/django-unicorn/commit/7dc18bec) (0.68.0), [`c1933b6a`](https://github.com/django-commons/django-unicorn/commit/c1933b6a) (0.69.0)

## Context
Reports in 2025 and 2026 (CVE-2025-24370, CVE-2026-31815 and the advisories for 0.68.0 and 0.69.0) had a few causes in
common: names from the browser reached objects that were never meant to be public.

## Decision
- One module, `property_access.py`, decides which properties the browser can read and change. It checks every part of a
  dotted name, and only follows types that are serialized to the page.
- Anything inherited from the base component can't be called or changed, unless the component defines its own.
- Login is checked before any code of the component runs.
- State is never shared between visitors, so values on the class are copied for each instance.
- Fix causes, not single reports, and pin each one with a test.

## Alternatives considered
- **Refuse the action name `create`.** Rejected: applications define their own. Only the inherited method is refused.
- **Only refuse suspicious names.** The fix in 0.62.0 refused names like `__init__`, and later reports got around it with
  names that look normal.

## Consequences
- Dotted names through plain objects and forms are refused, which broke some applications.
- Public attributes are still writable by default ([0015](0015-explicit-writable-properties.md)).
