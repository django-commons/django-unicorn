# 0009. Child components render on their own

Status: Accepted · 2023-12-23 · [`03d9b5c2`](https://github.com/django-commons/django-unicorn/commit/03d9b5c2) (0.58.0), cached once per render since 0.69.0 ([#846](https://github.com/django-commons/django-unicorn/pull/846))

## Context
Child components (0.15.0) always rendered their parent too. That was simple, but large and slow.

## Decision
- An action in a child renders only the child. It sets `self.parent.force_render = True` when the parent has to change.
- Children can use `self.parent`, `self.children` and `$parent`.
- The tree is cached once per render instead of once per child.

## Consequences
- A breaking change in 0.58.0 for children that relied on the parent rendering.
- A parent still renders all of its children, and each one is parsed and cached ([0017](0017-batch-the-cache.md), [0018](0018-parse-and-send-once.md)).
- Parents and children restored from the cache are different objects than the ones being rendered. Most nesting bugs
  came from that.
