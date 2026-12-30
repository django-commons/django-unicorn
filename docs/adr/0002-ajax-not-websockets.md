# 0002. AJAX requests, not websockets

Status: Accepted · 2020-07-11 · [`27e2e69f`](https://github.com/django-commons/django-unicorn/commit/27e2e69f), explained in
[#100](https://github.com/django-commons/django-unicorn/issues/100#issuecomment-752151821)

## Context
LiveView, and Django projects like Reactor, keep a websocket open. In Django that means Channels, an ASGI server and
usually Redis.

## Decision
The browser sends a `POST` to one Django view for each interaction. From the discussion in 2020:

> one of the benefits of sticking to AJAX requests is to reduce the initial setup (no redis pub/sub or other broker
> required, no Django channels setup, etc). I also don't have to deal with websockets that disconnect, etc. Keeping
> everything simple (deployment, server ops, conceptually, etc) is a key goal of `Unicorn`.

## Consequences
- It works on any host that runs Django, and with normal middleware, sessions, authentication and CSRF protection.
- The server can't push. Polling (0.6.0) covers that; [0025](0025-realtime-is-a-refresh-hook.md) proposes how to allow more.
- Requests can overlap and arrive out of order ([0013](0013-no-request-queue-on-the-server.md), [0014](0014-queue-requests-in-the-browser.md)).
- State has to survive between requests ([0005](0005-signed-data-in-the-page.md), [0006](0006-cache-components-with-pickle.md)).
