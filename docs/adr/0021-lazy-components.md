# 0021. Load slow components after the page

Status: Proposed · 2026-12-30

## Decision
`{% unicorn 'report' lazy %}` renders a placeholder. The browser asks for the component after the page has loaded, or when it
becomes visible. `mount()` runs in that second request.

## Consequences
- A slow component doesn't delay the page, without a worker or async views.
- Template arguments have to be kept until the second request, so this needs [0016](0016-remove-the-process-caches.md).
- Many lazy components on a page are many requests.
- Content isn't in the first HTML, so it is not for content that search engines need.
