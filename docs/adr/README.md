# Architecture decision records

An ADR records a choice between alternatives, or an idea that was rejected or deferred. Bug
fixes live in commit messages and PR descriptions; the rules they left behind live in
`AGENTS.md` with the tests that guard them. How the pieces fit together is in
[architecture.md](../source/architecture.md).

Statuses: **Accepted** (on `main`), **Prototype** (branch / open PR), **Experimental**
(opt-in, being tested), **Proposed**, **Deferred**, **Rejected**.

The Status line links the commits, PRs and branches that carry the decision, e.g.
[`27e2e69f`](https://github.com/django-commons/django-unicorn/commit/27e2e69f) ([#846](https://github.com/django-commons/django-unicorn/pull/846)).
Link only what is pushed: a commit that was rebased gets its new hash.
A mention of another ADR links to its file, e.g. [0002](0002-ajax-not-websockets.md).

An unfixed vulnerability doesn't belong here. See [SECURITY.md](../../SECURITY.md).

## History

ADRs 0001 to 0013 were written on 2026-12-30, long after most of the code, from the changelog, commits,
PRs and issues. Their dates are when the decision was made.

| # | Decision | Status |
|---|---|---|
| 0001 | [Reactive components in plain Django: server-rendered, with nothing else to learn or run](0001-reactive-components-in-plain-django.md) | Accepted |
| 0002 | [AJAX requests, not websockets](0002-ajax-not-websockets.md) | Accepted |
| 0003 | [Components are class-based views, found by their name](0003-components-are-class-based-views.md) | Accepted |
| 0004 | [Send HTML and merge it into the page](0004-send-html-and-morph-it.md) | Accepted |
| 0005 | [A component's data is in the page, and signed](0005-signed-data-in-the-page.md) | Accepted |
| 0006 | [Keep the rest of a component in Django's cache, with pickle](0006-cache-components-with-pickle.md) | Accepted |
| 0007 | [Actions are written as method calls and parsed with `ast`](0007-actions-are-method-calls-in-the-template.md) | Accepted |
| 0008 | [Use Django's forms, models and messages instead of new ones](0008-use-djangos-forms-and-models.md) | Accepted |
| 0009 | [Child components render on their own](0009-children-render-on-their-own.md) | Accepted |
| 0010 | [Escape values by default](0010-escape-by-default.md) | Accepted |
| 0011 | [Few dependencies, but compiled ones are fine](0011-few-dependencies-compiled-ones-are-fine.md) | Accepted |
| 0012 | [Everything in a message is untrusted](0012-messages-are-untrusted.md) | Accepted |
| 0013 | [Don't queue requests on the server](0013-no-request-queue-on-the-server.md) | Rejected |

## Plans

| # | Decision | Status |
|---|---|---|
| 0014 | [Send one request at a time per component, from the browser](0014-queue-requests-in-the-browser.md) | Prototype |
| 0015 | [The browser can only change properties that are meant to be changed](0015-explicit-writable-properties.md) | Proposed |
| 0016 | [Restore template arguments from the page, and remove the caches in process memory](0016-remove-the-process-caches.md) | Prototype (removing the caches: Proposed) |
| 0017 | [Read and write the cache once per request](0017-batch-the-cache.md) | Proposed |
| 0018 | [Parse a component once, and send its data once](0018-parse-and-send-once.md) | Proposed (parsing once: Prototype) |
| 0019 | [Let a poll stop before rendering](0019-cheap-polling.md) | Proposed |
| 0020 | [A test client for applications](0020-public-test-client.md) | Proposed |
| 0021 | [Load slow components after the page](0021-lazy-components.md) | Proposed |
| 0022 | [Keep chosen properties in the URL](0022-state-in-the-url.md) | Proposed |
| 0023 | [Render Django forms in a component](0023-render-django-forms.md) | Proposed |
| 0024 | [File uploads](0024-file-uploads.md) | Proposed |
| 0025 | [Realtime is a hook for any transport, not a dependency](0025-realtime-is-a-refresh-hook.md) | Proposed |
| 0026 | [Replace `unicorn:partial` with regions that render on their own](0026-regions-that-render-alone.md) | Proposed |
| 0027 | [Remove what isn't worth keeping in 1.0](0027-remove-in-1-0.md) | Proposed |
| 0028 | [An htmx client](0028-htmx-client.md) | Deferred |
| 0029 | [An async message endpoint](0029-async-views.md) | Deferred |
| 0030 | [Load many-to-many fields of models together](0030-load-many-to-many-fields-together.md) | Proposed |
| 0031 | [Validate a form once when the data is restored](0031-validate-a-form-once-when-restoring.md) | Proposed |
