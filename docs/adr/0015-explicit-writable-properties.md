# 0015. The browser can only change properties that are meant to be changed

Status: Proposed · 2026-12-30 · relates to [0012](0012-messages-are-untrusted.md)

## Context
A public attribute is both visible and writable, even when the template has no input for it. A component that shows
`price` and uses it in `buy()` trusts a value that the visitor can set. `javascript_exclude` prevents that, but also hides
the attribute. Livewire has `#[Locked]` for this.

## Decision
1. **Now:** `Meta.javascript_readonly` lists attributes that are sent to the browser but can't be changed by it.
2. **In 1.0:** only names used in `unicorn:model`, or set by an action in the template, are writable. The server renders the
   template, so it can sign that list. A setting tries this out earlier.

## Consequences
- The second step makes the safe choice the default, and removes most of what [0012](0012-messages-are-untrusted.md) has to defend.
- It breaks code that sets properties from JavaScript without an input, so those need to be listed.
- Names in a template can depend on data, so the list is made for each render.

## Alternatives considered
- **Only document it.** That is the current state, and the mistake is easy to make.
