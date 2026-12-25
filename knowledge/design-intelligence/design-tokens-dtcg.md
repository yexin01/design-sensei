---
title: "Design Tokens (DTCG) format 2025.10"
kind: guide
summary: "Guide to the W3C Design Tokens Community Group format: status and versions, token and group properties, value types, references, resolver, JSON schemas, a small example, how DESIGN.md export relates to it, and the W3C licences."
source_ids: [design-tokens, design-md]
pattern_ids: [design-token-dtcg-format]
updated: "2026-12-25"
---

# Design Tokens format (DTCG)

## Status

The Design Tokens Community Group publishes a vendor-neutral JSON format for design decisions such as colour, spacing and
type. Its README lists **2025.10** (published 2025-10-28, at `www.designtokens.org/TR/2025.10/`) as **stable** and notes
that tools may treat the publication date as the version (`design-tokens:README.md`). The `technical-reports/` folder at the pinned
commit `882ebd6` is a later working draft (it says not to cite it directly), so treat the published 2025.10 page as
normative and the JSON schemas under `design-tokens:schemas/src/2025.10/format.json` as machine checks. These are Community
Group reports, not W3C Recommendations.

## File shape

- A token is an object with `$value` (required) and `$type`, plus optional `$description`, `$extensions` (vendor data keyed by
  reverse domain name, to be preserved) and `$deprecated` (`design-tokens:technical-reports/format/design-token.md`).
- `$type` may be set on the token, inherited from a group, or come from the referenced token. A tool must not guess the type
  from the value (`design-tokens:technical-reports/format/types.md`).
- Groups are nested objects and may extend another group with `$extends`
  (`design-tokens:technical-reports/format/groups.md`). Token names may not start with `$` or contain `{`, `}` or `.`.
- A reference such as `{color.brand}` points at a whole token; a JSON Pointer `$ref` is needed to reach into a value
  (`design-tokens:technical-reports/format/aliases.md`). Circular references are errors.
- Files use `.tokens` or `.tokens.json` and the media type `application/design-tokens+json`
  (`design-tokens:technical-reports/format/file-format.md`).

## Value types

| Type | Value shape |
| --- | --- |
| color | `{colorSpace, components, alpha?, hex?}`; spaces include srgb, oklab, oklch, display-p3, rec2020 (`design-tokens:schemas/src/2025.10/format/values/color.json`) |
| dimension | `{value, unit}` with `px` or `rem` |
| duration | `{value, unit}` with `ms` or `s` |
| cubicBezier | four numbers; the two x values are 0 to 1 |
| fontFamily, fontWeight, number | string or list; 1 to 1000 or a keyword; a number |
| composites | strokeStyle, border, transition, shadow, gradient, typography (`fontFamily`, `fontSize`, `fontWeight`, `letterSpacing`, unitless `lineHeight`) |

A separate **resolver** module (`design-tokens:schemas/src/2025.10/resolver.json`) combines token sets with modifiers and
contexts, such as light and dark, in a stated resolution order.

## Example

Original file, valid in shape:

```json
{
  "color": {
    "$type": "color",
    "brand": { "$value": { "colorSpace": "oklch", "components": [0.55, 0.15, 160] } },
    "link": { "$value": "{color.brand}" }
  },
  "motion": {
    "enter": { "$type": "duration", "$value": { "value": 220, "unit": "ms" } },
    "ease-out": { "$type": "cubicBezier", "$value": [0.23, 1, 0.32, 1] }
  }
}
```

## Relation to DESIGN.md

`design.md export --format dtcg` writes colour, spacing, rounded and typography groups under the 2025.10 schema URL, with
sRGB colour objects; it omits motion tokens and components
(`design-md:packages/cli/src/linter/dtcg/handler.ts`). Author motion tokens by hand in DTCG if a tool needs them.

## When to use it, and limits

Use it when tokens must move between design tools and build tools, or when a team wants one typed source. Do not adopt it
for a small site: CSS custom properties are enough. Tool support for the newest features (colour objects, resolver,
`$extends`) varies and was not tested here; check the consumer before committing to them.

## Licence

`design-tokens:LICENSE.md`: the community group's reports are under the W3C Software and Document License, specification
contributions under the W3C Community Contributor License Agreement, and test suites and software under the W3C 3-clause
BSD licence. Design Sensei marks this license-specific: it describes the format in its own words and copies no schema or
spec text.
