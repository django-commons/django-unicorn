# 0008. Use Django's forms, models and messages instead of new ones

Status: Accepted · 2020-09-10 (0.6.0) · models redesigned in 0.26.0 ([`1686bfaa`](https://github.com/django-commons/django-unicorn/commit/1686bfaa)), `db_model` removed in 0.35.0
([`018f4a53`](https://github.com/django-commons/django-unicorn/commit/018f4a53))

## Decision
- Validation is a Django form in `form_class`. Actions can also raise `ValidationError`.
- A model or `QuerySet` can be an attribute, and `unicorn:model="book.title"` changes its field. Saving it is up to the
  component.
- `redirect()` and `messages` work in an action.

## Consequences
- The serializer has to support everything a model can contain. Many-to-many fields and relations took many fixes.
- A model in an attribute exposes its fields. Primary keys and many-to-many fields can't be changed by the browser
  unless they are in `Meta.javascript_writable` ([`c1933b6a`](https://github.com/django-commons/django-unicorn/commit/c1933b6a)).
- Forms are only used to validate. Rendering them is still manual ([0023](0023-render-django-forms.md)).

## Alternatives considered
- **A special syntax for models** (`db_model`, `unicorn:db`, `unicorn:field`, `unicorn:pk`). Built in 0.8.0 and removed in
  0.35.0: it was a second way to do what `unicorn:model` does.
