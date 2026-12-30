# 0025. Realtime is a hook for any transport, not a dependency

Status: Proposed · 2026-12-30 · relates to [0002](0002-ajax-not-websockets.md), [0019](0019-cheap-polling.md)

## Context
Some sites do want updates pushed to the browser.
[django-asgi-realtime](https://github.com/tanrax/django-asgi-realtime) adds websockets without Channels. On 2026-12-30 it needed
an ASGI server, Python 3.12 and Django 6.1, and had 9 stars and 8 commits.

## Decision
- Unicorn doesn't depend on a transport. Polling stays the default.
- Add a small, documented way to tell components to refresh by a topic. Anything can call it: a websocket, server-sent
  events or another script.
- A pushed message only says that something changed. The component gets its content with a normal request.
- Document an example with django-asgi-realtime.

## Consequences
- Nothing changes for sites that don't need it.
- Permissions are still checked in one place, because no content is pushed.
- Each push costs a request from every visitor who listens to it.

## Alternatives considered
- **Depend on django-asgi-realtime or Channels.** Rejected: both need a different server, which [0001](0001-reactive-components-in-plain-django.md) and [0002](0002-ajax-not-websockets.md) rule out.
- **Server-sent events in Unicorn.** Rejected: each visitor would occupy a worker on a WSGI server.
