# 0014. Send one request at a time per component, from the browser

Status: Prototype · 2026-12-30 · [#862](https://github.com/django-commons/django-unicorn/pull/862) · relates to [0013](0013-no-request-queue-on-the-server.md), [#111](https://github.com/django-commons/django-unicorn/issues/111)

## Context
Three quick clicks on a counter send three requests at once, all with `count: 0`, so it ends at 1. A poll can overlap an
action in the same way. After an error, actions that were waiting are thrown away.

## Decision
- One request in flight per component. Actions that happen meanwhile wait, and are sent in order.
- Inputs that wait are sent together, but each method call gets its own request:
  - An error only loses the click that caused it. In a shared request the response for all of them would be lost, although
    the earlier ones may have saved to the database.
  - The server only returns the result of the last method in a request, so an earlier return value, hash or poll update
    would be lost. Letting a redirect win does not solve that for the others.
- Build the payload when it is sent, not when the action happens, so that it has the latest data and checksum.
- Skip a poll while a request is running.
- Keep waiting actions after an error, and send them with the data from before it.
- Drop waiting actions after a redirect to another page, so that a double click does not save twice.
- Going back or forward drops waiting actions and ignores the response in flight, because both belong to the page that the
  user left. The refresh still waits for that response.

## Consequences
- No clicks are lost, except when a redirect does not leave the page, e.g. because it starts a download.
- A slow action delays the next one on the same component. Livewire has the same default, and
  [`#[Async]`](https://livewire.laravel.com/docs/4.x/attribute-async) to opt out. Add that only if someone needs it.
- Parents and children share state but not a queue. A child's response can update its parent while the parent has a request
  in flight, and the parent's response then replaces that update. Not solved: one queue for a tree would make unrelated
  children wait for each other.
