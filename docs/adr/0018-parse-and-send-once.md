# 0018. Parse a component once, and send its data once

Status: Proposed · 2026-12-30 · parsing once: Prototype in [#857](https://github.com/django-commons/django-unicorn/pull/857) · relates to [0004](0004-send-html-and-morph-it.md), [0011](0011-few-dependencies-compiled-ones-are-fine.md)

## Context
A single component is parsed three times and serialized three times per request. Its data is in the response twice: as JSON
and in the `unicorn:data` attribute of the HTML.

## Decision
- Pass the parsed root element from rendering to the response instead of its HTML.
- Leave `unicorn:data` out of the root element of an update. Children keep it, because the browser reads it from there.

## Consequences
- The most gain is for components with a lot of data.
- `rendered(html)` and its signal still need the HTML as a string.
- The content hash includes `unicorn:data` now, so data that changes without changing the HTML has to be detected
  separately.
