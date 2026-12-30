# 0016. Restore template arguments from the page, and remove the caches in process memory

Status: Prototype · 2026-12-30 ·
[`kwargs-fallback`](https://github.com/django-commons/django-unicorn/tree/kwargs-fallback) ([`2026612c`](https://github.com/django-commons/django-unicorn/commit/2026612c)); removing the
caches: Proposed · relates to [0006](0006-cache-components-with-pickle.md)

## Context
When a component isn't in Django's cache, `constructed_views_cache` and `views_cache` can still have it in the memory of
the process.

- They hold live components with their request, which nothing else in the library is allowed to do.
- They hide a wrong cache setup on one process, and then it fails with several.
- `constructed_views_cache` isn't filled when `pytest` is running, so that path isn't tested.

## Decision
1. Keep the original template arguments in the page, covered by the checksum, up to a small size limit. Use them to
   create a component that isn't cached.
2. Then remove both caches. `location_cache` only has names of classes, so it stays.

## Consequences
- One place for state, and the same behaviour with one process or many.
- Arguments that are too large, hidden or not serializable are still lost with the cache.
- They have to be the original values. The component's data can be changed by the visitor and then signed.
