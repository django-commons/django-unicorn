# 0022. Keep chosen properties in the URL

Status: Proposed · 2026-12-30

## Context
Searches, filters and pages should survive a reload and be shareable. `LocationUpdate` can change the URL, but each component
has to read and write the query string itself.

## Decision
`Meta.url = ("search", "page")` sets those properties from the query string before `mount()`, and updates the URL when they
change. Defaults are left out of the URL.

## Consequences
- Values from the URL are untrusted. They go through the same conversion and checks as `unicorn:model`, and work for
  read-only properties only when those are listed too ([0015](0015-explicit-writable-properties.md)).
- The back button restores the state, building on the existing `popstate` support.
- Two components on a page can use the same name, so it needs an optional prefix.
