---
title: "Tailwind CSS v4 theme tokens"
kind: guide
summary: "Tailwind 4.3.5 CSS-first theming: @theme variables that create utilities, inline, static and reference options, clearing namespaces, the OKLCH palette, dark mode, motion and starting variants, and how shadcn maps semantic tokens."
source_ids: [tailwindcss, shadcn-ui]
pattern_ids: [tailwind-v4-theme-tokens, oklch-token-ramp]
updated: "2026-12-24"
---

# Tailwind CSS v4 theme tokens

Tailwind v4 is configured in CSS. MIT, version 4.3.5 (`tailwindcss:packages/tailwindcss/package.json`).

## `@theme`

Variables declared in `@theme` both exist as CSS variables and generate utilities: `--color-brand` gives `bg-brand` and
`text-brand`, `--breakpoint-*` gives variants, `--spacing`, `--radius-*`, `--ease-*` and `--animate-*` (with `@keyframes`
inside the block) work the same way (`tailwindcss:packages/tailwindcss/theme.css`).

Options after `@theme` (`tailwindcss:packages/tailwindcss/src/index.ts`): `inline` (utilities use the value itself, needed
when a token points at another variable), `static` (emit even if unused), `reference` (use for utilities without emitting)
and `default` (lower priority). `--color-*: initial` clears a namespace and `--*: initial` clears everything
(`tailwindcss:packages/tailwindcss/src/theme.ts`).

## Colour

The default palette is written in `oklch()` (`tailwindcss:packages/tailwindcss/theme.css`); alpha modifiers such as
`bg-brand/50` mix in OKLab (`tailwindcss:packages/tailwindcss/src/utilities.ts`). In OKLCH the first value is lightness
(0 to 1), then chroma and hue, so a ramp can step lightness with the hue fixed. High chroma values fall outside sRGB for
some hues; check the rendered colour and contrast of every step.

## Semantic tokens and dark mode

The shadcn convention keeps raw values on `:root` and `.dark` and registers them once:
`@theme inline { --color-warning: var(--warning); }`
(`shadcn-ui:skills/shadcn/customization.md`). Components then use `bg-warning` with no `dark:` variants.

The built-in `dark:` variant follows `prefers-color-scheme` (`tailwindcss:packages/tailwindcss/src/variants.ts`); for a
class toggle redefine it with `@custom-variant dark (&:where(.dark, .dark *));`. Plain CSS `light-dark()` also works for
tokens; it resolves by `color-scheme`, which the `scheme-light`, `scheme-dark` and `scheme-light-dark` utilities set
(`tailwindcss:packages/tailwindcss/src/utilities.ts`).

## Motion-related variants

`motion-safe:`, `motion-reduce:` and `starting:` (`@starting-style`) are built in
(`tailwindcss:packages/tailwindcss/src/variants.ts`). Put `transition` utilities behind `motion-safe:` when the movement
is large.

## Pitfalls

- Without `inline`, a token that references a variable defined on a deeper element resolves where the theme variable is
  declared and ignores the override.
- v3 projects configure colours in `tailwind.config.js`; check the version before writing tokens
  (`shadcn-ui:skills/shadcn/customization.md`).
- Arbitrary values scattered through components defeat the system; add a token instead.

## When not to use

A project on plain CSS or CSS modules can use the same custom properties without Tailwind.

## Licence and reuse

MIT (`tailwindcss:LICENSE`).

## Related

Patterns `tailwind-v4-theme-tokens`, `oklch-token-ramp`. Recipe `tailwind-v4-oklch-theme-tokens`.
