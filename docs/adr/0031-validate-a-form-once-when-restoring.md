# 0031. Validate a form once when the data is restored

Status: Proposed · 2026-12-30 · relates to [0008](0008-use-djangos-forms-and-models.md)

## Context
At the start of a request, each property is set to the value that the browser sent back. For a component with a
`form_class`, setting a property creates the form and validates all of its fields, only to use the cleaned value of that one
property. The work grows with the square of the number of fields.

Measured on 2026-12-30, a component with 12 text fields validates its form 16 times per action:

| | Time per action |
|---|---:|
| Now | 3.0 ms |
| Prototype: validate once while restoring, with other small fixes | 1.2 ms |

Fields that use the database cost more. A `ModelChoiceField` with a value runs a query each time it is validated.

## Decision
- Create the form once with all of the restored values, and use its cleaned values for every property.
- Only for restoring. A changed input still validates on its own, because `updating` and `updated` hooks can change other
  properties in between.
- Properties that aren't in the form don't create one.

## Consequences
- A form with its own `clean()` sees all of the restored values together. Now it sees a mix of restored values and the ones
  from the cache, so the result can be different. That is closer to how Django uses a form, but it needs a test and a
  line in the changelog.
- A value that isn't valid is kept as it is, like now.
- A property with a setter that changes another property isn't seen by the form until the next validation.

## Alternatives considered
- **Don't use the form while restoring.** The values were already cleaned when they were sent to the browser. But JSON
  has no dates or decimals, so without a type hint the form is what converts them back.
- **Only validate the one field.** Rejected: `clean()` and `clean_<field>()` can depend on other fields.
