# 0019. Let a poll stop before rendering

Status: Proposed · 2026-12-30 · relates to [0002](0002-ajax-not-websockets.md)

## Context
Polling is how Unicorn does live updates. A poll without changes returns a 304, but only after the component was loaded,
its queries ran and it was rendered.

## Decision
An optional `poll_version()` returns a small value, e.g. the time of the last change. The browser sends back the last one,
and the server returns a 304 before rendering when it is the same.

## Consequences
- An idle poll costs one small query instead of a render, so shorter intervals are affordable.
- A component without `poll_version()` works like before.
- The component is still loaded from the cache, because the method can use its state.
