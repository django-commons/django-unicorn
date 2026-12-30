# 0014. Send one request at a time per component, from the browser

Status: Proposed · 2026-12-30 · relates to [0013](0013-no-request-queue-on-the-server.md), [#111](https://github.com/django-commons/django-unicorn/issues/111)

## Context
Three quick clicks on a counter send three requests at once, all with `count: 0`, so it ends at 1. A poll can overlap an
action in the same way. After an error, actions that were waiting are thrown away.

## Decision
- One request in flight per component. Actions that happen meanwhile wait, and are sent together in the next request.
- Build the payload when it is sent, not when the action happens, so that it has the latest data and checksum.
- Skip a poll while a request is running.
- Keep waiting actions after an error.

## Consequences
- No clicks are lost, and there are fewer requests.
- A slow action delays the next one on the same component. Livewire has the same default, and
  [`#[Async]`](https://livewire.laravel.com/docs/4.x/attribute-async) to opt out. Add that only if someone needs it.
- Parents and children share state, so decide whether a tree shares one queue.
- Needs a browser test with a slow action that fails without the change.
