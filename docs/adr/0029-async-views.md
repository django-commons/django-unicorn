# 0029. An async message endpoint

Status: Deferred · 2026-12-30 · [#19](https://github.com/django-commons/django-unicorn/issues/19)

## Context
Proposed in 2020, for when Django supported async views.

## Why deferred
- The time goes to the ORM, the cache and rendering templates, which are mostly synchronous in Django.
- Components, hooks and signals would need an async version of each, or a thread for each call.
- It only helps on an ASGI server, which [0002](0002-ajax-not-websockets.md) doesn't require.

## Revisit when
Components often wait for something that is async, e.g. an external API, or Django renders templates and runs queries
natively async.
