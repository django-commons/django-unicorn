# 0001. Reactive components in plain Django: server-rendered, with nothing else to learn or run

Status: Accepted · 2020-07-11 · [`27e2e69f`](https://github.com/django-commons/django-unicorn/commit/27e2e69f)

## Context
Adding interactivity to a Django site usually meant building an API and a separate JavaScript application. Laravel's
[Livewire](https://livewire.laravel.com) and Phoenix's
[LiveView](https://github.com/phoenixframework/phoenix_live_view) showed that the server can render it instead.

## Decision
- A component is a Python class and a Django template. State and logic stay in Python.
- The template language is Django's. The only additions are the `unicorn` template tags and `unicorn:*` attributes.
- Installing it is `pip install`, `INSTALLED_APPS`, one url and one script tag. There is no JavaScript build, broker,
  worker or special server for users to set up.
- It should feel like part of Django: forms, models, messages and redirects work the way they do elsewhere
  ([0008](0008-use-djangos-forms-and-models.md)).

When a feature conflicts with this, simplicity wins. That is the test for the records after this one.

## Consequences
- Every interaction that needs the server costs a request, so it isn't a fit for everything React or Vue is used for.
- The library carries the complexity instead: parsing, state, merging HTML and security.
