# 0026. Replace `unicorn:partial` with regions that render on their own

Status: Proposed · 2026-12-30 · replaces [`a1c7973a`](https://github.com/django-commons/django-unicorn/commit/a1c7973a) (0.17.0)

## Context
`unicorn:partial` renders the whole component and then sends a piece of it. That saves bandwidth but no work on the server. It
also drops other changes when it is sent together with a normal action.

## Decision
- Mark a region in the template, and render only that region when an action targets it. Livewire 4 calls these
  [islands](https://livewire.laravel.com/docs/4.x/islands).
- Look at Django 6.0's template partials first, before adding a template tag.
- Deprecate `unicorn:partial` when this works, and remove it in 1.0.

## Consequences
- A lighter option than a child component for a slow or busy part of a page.
- It only saves the work that happens while the region renders, so queries need to be lazy.
- Older Django versions have no template partials. Decide between a small tag and requiring Django 6.0.
