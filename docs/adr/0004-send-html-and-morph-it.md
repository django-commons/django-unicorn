# 0004. Send HTML and merge it into the page

Status: Accepted · 2020-07-12 · [`2f52ea13`](https://github.com/django-commons/django-unicorn/commit/2f52ea13), Alpine.js since 0.56.0 ([`620d37e8`](https://github.com/django-commons/django-unicorn/commit/620d37e8), [`01e4f400`](https://github.com/django-commons/django-unicorn/commit/01e4f400))

## Context
After an action the page has to show the new state without losing focus, cursor position or the state of other scripts.

## Decision
- The server renders the whole component again and sends the HTML. The browser merges it with
  [morphdom](https://github.com/patrick-steele-idem/morphdom), which is bundled.
- `unicorn:key` and `unicorn:id` tell it which elements are the same, and `unicorn:ignore` leaves an element alone.
- Alpine.js' morph plugin is the only alternative. It keeps Alpine's state.

## Consequences
- Templates need no special structure, except one root element. LiveView's smaller diffs need their own template
  compiler.
- Responses contain unchanged HTML. A hash avoids sending it when nothing changed (304, [`bc721212`](https://github.com/django-commons/django-unicorn/commit/bc721212)), and
  `unicorn:partial` sends a piece ([`a1c7973a`](https://github.com/django-commons/django-unicorn/commit/a1c7973a), [0026](0026-regions-that-render-alone.md)).
- Browsers correct invalid HTML, e.g. a `div` in a `tbody`, and then the merge goes wrong.
