# 0013. Don't queue requests on the server

Status: Rejected · 2026-12-29 · [`459c47a8`](https://github.com/django-commons/django-unicorn/commit/459c47a8) (0.69.0). Added in 0.18.0 ([`119b8e61`](https://github.com/django-commons/django-unicorn/commit/119b8e61), [#120](https://github.com/django-commons/django-unicorn/pull/120))

## Context
Quick actions, or a poll during a slow action, send requests that overlap. The experimental `SERIAL` setting queued them
in the cache on the server.

## Why rejected
- It didn't reliably prevent race conditions, because it read and wrote the queue in the cache without a lock.
- It was off by default, so most sites weren't protected.
- [#765](https://github.com/django-commons/django-unicorn/pull/765) would have rewritten it, but the queue would still be in the wrong place.

## What there is instead
The browser ignores a response that is older than the last one ([`abf508be`](https://github.com/django-commons/django-unicorn/commit/abf508be), 0.66.0). That prevents going back to old
content, but not lost clicks. [0014](0014-queue-requests-in-the-browser.md) moves the queue to the browser.
