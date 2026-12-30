# 0030. Load many-to-many fields of models together

Status: Proposed · 2026-12-30 · relates to [0008](0008-use-djangos-forms-and-models.md),
[0018](0018-parse-and-send-once.md)

## Context
The data of a component includes the primary keys of each many-to-many field of its models. Reverse relations are
included, e.g. `taste_set`, although the model doesn't mention them. Each field of each model is its own query, and a
component is serialized twice per request.

Measured on 2026-12-30 with a `QuerySet` of 100 models that have two of these fields, on SQLite:

| | Queries per action | Time |
|---|---:|---:|
| Now | 400 | 82 ms |
| Prototype: load each field once for all models | 4 | 28 ms |
| Models in `Meta.javascript_exclude` | 0 | 8 ms |

SQLite has no network, so 400 queries cost more on most sites. The same happens when a model is passed to a child
component: 20 rows with one of these fields took 40 extra queries.

## Decision
- When a `QuerySet` is serialized, load each many-to-many field with one query for all of its models. A field that is
  already prefetched isn't loaded again.
- Load them on copies of the models. Otherwise the rows would be cached with the component and be out of date in the
  next request.
- Do the same for a list of models, which is as common as a `QuerySet`.
- Pin the number of queries in a test.
- Document `javascript_exclude` for models that are only shown in the template. It is the fastest option, and works
  today.

## Consequences
- The data in the page doesn't change.
- A model that is passed to each child is still loaded on its own, because children are serialized one at a time. A
  `prefetch_related` in the parent should help there, which needs a test.
- Serializing once per request would halve what is left. The template is rendered in between and could change the data, so
  that is a separate decision.

## Alternatives considered
- **Leave out reverse relations.** They are rarely used in the browser, and it would avoid most of the queries. It changes
  the data that components rely on, so only consider it for 1.0.
- **Only document `prefetch_related`.** Rejected: nobody expects a query for a relation that they don't use.
