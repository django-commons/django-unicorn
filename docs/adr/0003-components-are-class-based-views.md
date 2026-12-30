# 0003. Components are class-based views, found by their name

Status: Accepted · 2020-07-25 · [`53f04195`](https://github.com/django-commons/django-unicorn/commit/53f04195) ([#4](https://github.com/django-commons/django-unicorn/issues/4)), all apps since 0.30.0 ([#210](https://github.com/django-commons/django-unicorn/issues/210)), direct views since 0.40.0
([`2a271064`](https://github.com/django-commons/django-unicorn/commit/2a271064))

## Context
The first version had its own `Component` class, which repeated what Django's class-based views do.

## Decision
- `UnicornView` extends `TemplateView`. `Component` came back in 0.64.0, only as another name for it.
- `{% unicorn 'hello-world' %}` finds `HelloWorldView` in `components/hello_world.py` and
  `unicorn/hello-world.html` in any installed app. Nothing has to be registered.
- A fully qualified name, or the `COMPONENTS` and `APPS` settings, cover the cases that don't follow the convention.
- A component can also be used as the view of a url (a direct view).

## Consequences
- Django developers already know `as_view`, `template_name` and `get_context_data`.
- Everything inherited from `TemplateView` has to be kept away from the browser ([0012](0012-messages-are-untrusted.md)).
- The name comes from the browser with each request, so it is signed ([0005](0005-signed-data-in-the-page.md)).

## Alternatives considered
- **An allowlist of modules for components.** Rejected in 2026: it breaks fully qualified names, and signing the name
  solves the same problem.
