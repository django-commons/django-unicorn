# 0007. Actions are written as method calls and parsed with `ast`

Status: Accepted · 2020-07-15 · [`d4d0b3a2`](https://github.com/django-commons/django-unicorn/commit/d4d0b3a2), `ast` since 0.19.0 ([`130d149f`](https://github.com/django-commons/django-unicorn/commit/130d149f))

## Decision
- `unicorn:click="add(1, name='x')"` calls that method. Any browser event works, not only `click`.
- Arguments are parsed with Python's `ast` and only literals are allowed; nothing is evaluated. Type hints convert them
  further, e.g. to a date or a model.
- `count=5` sets a property. Built-in actions start with `$`, e.g. `$refresh`, `$reset` and `$toggle` (0.11.0).

## Consequences
- Templates read like Python, and there are no urls or handlers to write.
- Every public method can be called by a visitor, so it has to check permissions like a view does.
- An action is a string with values in it. More than one call in an action has been refused since 0.69.0.
