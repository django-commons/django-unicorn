# 0006. Keep the rest of a component in Django's cache, with pickle

Status: Accepted · 2021-02-22 · [`24c6d920`](https://github.com/django-commons/django-unicorn/commit/24c6d920) (0.22.0), [#844](https://github.com/django-commons/django-unicorn/pull/844)

## Context
Some state isn't in the page: template arguments, private and excluded attributes, and parents and children. At first
it was only in the memory of one process.

## Decision
- Components are pickled into Django's cache after each request. `CACHE_ALIAS` picks which one.
- Any shared cache works, including Django's database cache, so Redis isn't required. `check --deploy` warns with
  `django_unicorn.W001` when the cache isn't shared between processes.

## Consequences
- Anything stored on a component has to be pickleable.
- More than one process needs a shared cache, which surprises people.
- A component can be gone after the timeout (5 minutes by default). It is then created again without its template
  arguments ([0016](0016-remove-the-process-caches.md)).
- Whoever can write to the cache can run code on the server.

## Alternatives considered
- **Keep all state in the page.** Rejected on 2026-12-29: too large a breaking change, and it makes pages bigger, like
  ASP.NET's ViewState.
