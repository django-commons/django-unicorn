# 0017. Read and write the cache once per request

Status: Proposed · 2026-12-30 · first step in [#847](https://github.com/django-commons/django-unicorn/pull/847) · relates to [0009](0009-children-render-on-their-own.md)

## Context
Updating a parent with 50 small children, measured on 2026-12-30 with the in-memory cache:

| Per request | Count |
|---|---:|
| Cache reads | 101 |
| Cache writes | 153 |
| `pickle.dumps` | 356 |

It takes about 25 ms there. With Redis or a database cache, each of the 254 reads and writes is a round trip.

## Decision
- Load a tree with `get_many`, one call per level.
- Collect changes and write them with one `set_many` at the end of the request.
- Pickle each component once. Now it is pickled to check that it works, and again by the cache.
- Pin the number of calls in a test, not the time.

## Consequences
- The same component can be used twice in one render, so what is waiting to be written has to be read first.
- Finding which component can't be pickled needs care when they are written together.
