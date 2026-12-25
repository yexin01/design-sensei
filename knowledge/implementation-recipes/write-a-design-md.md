---
title: "Write and validate a DESIGN.md"
kind: recipe
summary: "Step-by-step recipe to create a DESIGN.md for a project from the verified spec: inspect the project, write tokens including motion, write the ten sections including voice, validate by hand or with the optional CLI, and wire the file into agent workflows."
source_ids: [design-md]
pattern_ids: [design-md-spec, design-md-lint-and-export, design-md-motion-and-voice]
updated: "2026-12-24"
---

# Write and validate a DESIGN.md

## Goal

One `DESIGN.md` at the project root that gives a coding agent exact token values and the intent behind them, and that
validates without errors. Format background: `knowledge/design-intelligence/design-md-format.md`.

## When to use, when not to

Use it when a project has no written design system, when tokens are scattered across config and CSS, before a redesign, or when
several agents or sessions must produce consistent UI. Do not use it for a one-off page. If another system (Figma variables,
Style Dictionary) is the single source of truth for tokens, write the prose sections only and list the skipped groups under
`omitted`, saying where the tokens live.

## Prerequisites

- Read access to the project (Tailwind config, CSS custom properties, theme files, components) and a short brief.
- Nothing to install to write the file. Optional validation uses Node 18 or newer and the npm package `@google/design.md`
  0.5.0 (`design-md:packages/cli/package.json`); that needs network access, so ask the user first.
- The spec is version `alpha` (`design-md:docs/spec.md`); details may change.

## Steps

1. **Inspect, read only.** Collect existing colours, fonts, spacing and radius scales and component styles. Existing tokens
   win; record gaps instead of inventing a second palette.
2. **Write a five-line brief**: product and audience; the feeling in the first seconds; one specific reference (an object,
   publication or era) instead of adjectives; spacious or dense; hard constraints (brand fonts, accessibility, performance).
3. **Copy the skeleton below** into `DESIGN.md` and replace every value. Keep the section order.
4. **Colours.** Name roles `primary`, `secondary`, `tertiary`, `neutral` plus `on-*`, `surface` and `error` as needed. In prose,
   give each role one bullet: what it is for and where it is never used. Refer to token names so prose and values cannot drift.
5. **Typography.** Start with four levels (display, headline, body, label); mature systems use 9-15. Always write units on
   `fontSize` and `letterSpacing`, `fontWeight` as a number, and `lineHeight` as a dimension or a quoted unitless string
   (the model code reads these three only from strings; see the format note).
6. **Layout and spacing.** Base unit, scale, gutter, maximum width in `spacing`; prose for the grid or margin model.
7. **Elevation and depth.** Prose only; the spec has no tokens for it. Say whether hierarchy comes from tonal layers, borders or shadows.
8. **Shapes.** A `rounded` scale plus the rule for which radius goes where.
9. **Motion.** Add `motion` tokens named by purpose (`state-change`, `surface-enter`, `surface-exit`), each with `duration`
   and `delay` in `ms` and a `timingFunction`. In prose say what moves, what never moves (keyboard-repeated actions, data
   being read) and what happens under `prefers-reduced-motion`. Use objects, not `feedback: 120ms` shorthand. The spec says
   leaving elements accelerate; other guides use ease-out for both directions (the skeleton does). Choose one and state it.
10. **Voice and content.** Tone in two or three adjectives with what they rule out, capitalisation, canonical product terms,
    button label grammar, empty, loading and error wording, number and date formats. Prose only.
11. **Components.** Start with `page`, `button-primary`, its hover variant and `card`; reference tokens as `"{group.name}"`;
    add `input` and others as the product needs. Variants are separate entries. Point to real component files with inline
    `@components/button.html#button-primary` references if they exist.
12. **Do's and Don'ts.** Three to eight specific rules tied to a token or behaviour; delete vague ones ("be modern").
13. **Extensions (optional).** Iconography, imagery or layout grids as extra `##` sections; unknown headings are kept.
14. **Validate** (next section), fix, repeat.
15. **Wire it in.** Mention `DESIGN.md` in the project's agent instructions and decide the source of truth: DESIGN.md, or the
    code tokens generated from it. Never hand-edit both.

## Skeleton

Original template; the values are placeholders that parse and pass the checks below, so replace them with the project's own.

```markdown
---
version: alpha
name: Example Product
description: One sentence naming the product, its audience and the feeling the interface should give.
colors:
  primary: "#16324F"
  primary-hover: "#0F2438"
  on-primary: "#FFFFFF"
  secondary: "#5B6B7A"
  tertiary: "#B54708"
  on-tertiary: "#FFFFFF"
  neutral: "#F6F4EF"
  surface: "#FFFFFF"
  on-surface: "#1B1F24"
  error: "#B3261E"
typography:
  display:
    fontFamily: Work Sans
    fontSize: 56px
    fontWeight: 700
    lineHeight: "1.05"
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Work Sans
    fontSize: 28px
    fontWeight: 600
    lineHeight: "1.2"
  body-md:
    fontFamily: Work Sans
    fontSize: 16px
    fontWeight: 400
    lineHeight: "1.6"
  label-sm:
    fontFamily: IBM Plex Mono
    fontSize: 12px
    fontWeight: 500
    lineHeight: "1.3"
    letterSpacing: 0.08em
rounded:
  sm: 4px
  md: 8px
  full: 9999px
spacing:
  base: 8px
  sm: 8px
  md: 16px
  lg: 32px
  xl: 64px
  gutter: 24px
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.23, 1, 0.32, 1)
  surface-exit:
    duration: 160ms
    delay: 0ms
    timingFunction: ease-out
components:
  page:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-md}"
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.md}"
    padding: "{spacing.md}"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.on-primary}"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.md}"
    padding: "{spacing.lg}"
---

## Overview

Who uses the product, in what situation, and what they should feel in the first seconds. Name one concrete reference.

## Colors

- **Primary ({colors.primary}):** what it is used for and, as importantly, where it is never used.

## Typography

Which family carries which job, and how sizes step between levels.

## Layout

Grid or margin model, the spacing scale and its base unit.

## Elevation & Depth

How hierarchy is shown: shadows, tonal layers or borders.

## Shapes

The corner language, with the rule for when each radius applies.

## Motion & Micro-interaction

Feedback uses state-change; panels and dialogs use surface-enter and surface-exit. Nothing loops. Keyboard-repeated actions
do not animate. Under `prefers-reduced-motion`, movement is removed and short opacity changes remain.

## Voice & Content Strategy

- Tone: plain and specific; no exclamation marks or marketing superlatives.
- Sentence case everywhere. Buttons name the outcome ("Save changes"), never "OK" or "Submit".
- Errors say what failed and the next step. Empty states say what belongs there and offer one action.

## Components

Buttons, inputs, cards and the states that matter.

## Do's and Don'ts

- Do keep one accent for the single most important action on a screen.
- Don't introduce a second accent colour.
```

Quote every colour (a bare `#` starts a YAML comment) and every `{reference}` (a bare `{` starts a flow mapping).

## Validation

Manual checklist (mirrors the lint rules in `design-md:packages/cli/src/linter/linter/rules/index.ts`):

- [ ] Front matter is fenced by lines that are exactly `---` and parses as YAML.
- [ ] Top-level keys are schema keys only (a typo such as `colours` is flagged).
- [ ] `primary` and at least one typography token exist; `spacing` and `rounded` exist or are listed under `omitted`.
- [ ] Every `{reference}` resolves and points to a primitive (components may point to a typography token).
- [ ] Units are px, em or rem; `fontWeight` is numeric; token names use letters, digits and hyphens (Tailwind v4 export needs this).
- [ ] Each component text and background pair reaches 4.5:1; for translucent colours composite over the real background first,
      because the linter ignores alpha.
- [ ] No unintended orphan colours; `##` headings follow the spec order with no duplicates (the spec rejects duplicates, the linter does not check).
- [ ] Motion entries are objects with `ms` durations; the prose names a reduced-motion behaviour.
- [ ] Every `@path` reference exists inside the project folder, including its `#fragment`.
- [ ] Prose names and values agree with the tokens.

Optional tool check, with the user's consent (this downloads from npm; run it on your own file, never on code under `sources/`):

```bash
npx @google/design.md lint DESIGN.md
npx @google/design.md export --format css-tailwind DESIGN.md > theme.css
npx @google/design.md diff DESIGN.md DESIGN-new.md
```

`lint` prints JSON and exits 1 on errors, but a YAML parse failure is reported as one warning with exit 0, so read every
warning. `export` supports `json-tailwind`, `css-tailwind`, `dtcg` and `css-vars`, never emits components, and exits 0 even
when the source has lint errors. `diff` exits 1 when the new file has more errors or warnings; it does not compare motion
tokens, so review motion changes by eye.

Run on 2026-12-25 with `@google/design.md` 0.5.0: the skeleton lints with no errors or warnings, the `lint`, `export` and
`diff` behaviour above was reproduced on edited copies of it (a duplicated heading and a nearly transparent text colour
passed without a warning), and the `css-tailwind` output built with Tailwind 4.3.5.

Only `json-tailwind` exports motion tokens. For CSS, write them yourself (original snippet):

```css
:root {
  --motion-state: 120ms ease-out;
  --motion-enter: 220ms cubic-bezier(0.23, 1, 0.32, 1);
  --motion-exit: 160ms ease-out;
}
@media (prefers-reduced-motion: reduce) {
  :root { --motion-enter: 120ms linear; --motion-exit: 120ms linear; }
}
/* Use with explicit properties, never `all`. */
.button { transition: background-color var(--motion-state); }
.panel { transition: transform var(--motion-enter), opacity var(--motion-enter); }
@media (prefers-reduced-motion: reduce) {
  .panel { transform: none; transition-property: opacity; }
}
```

## Verify after use

These apply to the pages you generate from the file; no sample page was generated here.

- Generate a sample page from the file and grep it for hard-coded colours, fonts or radii that are not in DESIGN.md.
- Check 375, 768 and 1280 px widths, console errors, keyboard focus, and contrast on real backgrounds.
- Confirm every animated element has the `prefers-reduced-motion` behaviour the Motion section describes.
- Load only the fonts the file names, with `font-display: swap`, to keep the performance budget.
- Compare the result with the Do's and Don'ts and report conflicts instead of resolving them silently.

## Upstream references

Format: `design-md:docs/spec.md`, `design-md:README.md`, `design-md:PHILOSOPHY.md`. Complete examples:
`design-md:examples/paws-and-paths/DESIGN.md`, `design-md:examples/atmospheric-glass/DESIGN.md`. Tooling:
`design-md:packages/cli/src/commands/export.ts`.

## Licence notes

The upstream project is Apache-2.0 (`design-md:LICENSE`). The skeleton above is original; the upstream examples are not, so
keep their notices if you copy any of them.
