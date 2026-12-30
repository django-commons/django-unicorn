# 0023. Render Django forms in a component

Status: Proposed · 2026-12-30 · [#745](https://github.com/django-commons/django-unicorn/issues/745), [#469](https://github.com/django-commons/django-unicorn/issues/469), [#362](https://github.com/django-commons/django-unicorn/issues/362), [#220](https://github.com/django-commons/django-unicorn/issues/220), [#797](https://github.com/django-commons/django-unicorn/pull/797) · relates to [0008](0008-use-djangos-forms-and-models.md)

## Context
A form validates a component, but each input, error and `unicorn:model` is written by hand. This is the most requested
improvement that is still open, and no general library like htmx can do it.

## Decision
- `{{ unicorn.form }}` renders the form of a component with `unicorn:model` on its widgets.
- Errors and values come from the component, so there is one source of truth.
- Support more than one form, and forms for objects, e.g. `book`.
- Stay with Django's form rendering, so that crispy forms and custom templates keep working.

## Consequences
- A form in a component becomes a few lines, close to how a normal Django view does it.
- Widgets with their own JavaScript still need `unicorn:ignore`.
- Formsets and file inputs come later ([0024](0024-file-uploads.md)).
