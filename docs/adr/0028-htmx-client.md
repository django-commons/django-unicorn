# 0028. An htmx client

Status: Deferred · 2026-12-29 · prototype on a local branch

## Context
Components could run on [htmx](https://htmx.org) instead of `unicorn.js`, which would suit sites that already load it. A
prototype did that without changing any templates:

- The server turns `unicorn:*` attributes into `hx-*` attributes when it renders a component.
- htmx's form posts are translated into the messages that the server already understands, so checksums, actions,
  validation and rendering are shared.

| | `unicorn.js` | htmx 2 prototype |
|---|---:|---:|
| Behaviour checks passed, of 31 | 28 | 31 |
| JavaScript, gzipped | 10.4 KB | 22.4 KB |
| Nested example page, gzipped | 2.9 KB | 5.0 KB |

The checks were written for the example project, so they don't cover everything.

## Why deferred
- It still needs its own JavaScript: about 160 lines, before loading states, dirty states with a target and other missing
  features. htmx can't track edited inputs, choose between several actions on an element, or call Python from JavaScript.
- Two clients means building and testing each feature twice.
- Nobody has asked for it, and the download is bigger for everyone who doesn't use htmx already.
- The checks it did better on are bugs to fix in `unicorn.js`: lost clicks ([0014](0014-queue-requests-in-the-browser.md)),
  mixed partial actions ([0026](0026-regions-that-render-alone.md)) and direct views (fixed in
  [#848](https://github.com/django-commons/django-unicorn/pull/848)).

## If it is built
- It is a setting, and `unicorn.js` stays the default. Nobody has to write `hx-*` attributes in a component.
- Build it on htmx 4 only. Morphing is built in there, but most of the extra JavaScript would have to change, and
  supporting both versions means writing it twice.
- Send only the inputs that were edited. Sending all of them with `hx-include` lost edits and made up others.
- Key filters and `.prevent` need `eval` in htmx, so a strict content security policy needs another solution.
- Run the same browser tests against both clients.

## Revisit when
Users ask for it, and htmx 4 is the stable version. Port the prototype first, and stop if the extra JavaScript doesn't get
smaller.
