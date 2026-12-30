# 0024. File uploads

Status: Proposed · 2026-12-30 · [#164](https://github.com/django-commons/django-unicorn/issues/164), an earlier attempt in [#167](https://github.com/django-commons/django-unicorn/pull/167)

## Context
Messages are JSON, so `unicorn:model` on a file input can't work. The advice since 2021 is to use a normal form.

## Decision
- The browser uploads the file to its own endpoint first, and gets back a signed reference. The component's data has only
  that reference.
- The file goes to temporary storage through Django's storage API and is validated before the component sees it.
- Saving it is up to the component, like with models.

## Consequences
- Messages stay small, and a file isn't sent again with each action.
- Uploads that are never used need to be deleted, without a worker. Do it during later uploads.
- An upload endpoint needs limits, and the same permission check as the component.
- Downloads ([#486](https://github.com/django-commons/django-unicorn/issues/486)) are separate: returning a `FileResponse` from an action.
