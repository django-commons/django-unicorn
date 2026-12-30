# 0020. A test client for applications

Status: Proposed · 2026-12-30

## Context
Testing a component through the endpoint means building a message and signing it. The helper for that, `sign_message`, is
only in this repo's tests, and 0.68.0 broke applications that had written their own.

## Decision
Ship a client that sends real messages:

```python
component = UnicornTestClient(BookView, kwargs={"book": book}, user=user)
component.set("title", "New").call("save")
component.assert_no_errors()
```

## Consequences
- The message format stays private and can change.
- Uses the real checksum, permissions and cache, so tests find the same problems as a browser would, except for
  JavaScript.
- The tests of this repo can use it too, which keeps it working.
