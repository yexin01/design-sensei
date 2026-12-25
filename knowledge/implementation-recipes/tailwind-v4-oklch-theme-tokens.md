---
title: "Recipe: Tailwind v4 OKLCH theme tokens with light and dark"
kind: recipe
summary: "A brand ramp and semantic tokens in OKLCH using @theme and @theme inline, with light-dark() for both schemes, a class override and contrast checks."
source_ids: [tailwindcss]
pattern_ids: [tailwind-v4-theme-tokens, oklch-token-ramp]
updated: "2026-12-25"
---

# Recipe: OKLCH theme tokens in Tailwind v4

## Goal

One place defines colour, radius and easing; components use names, not values.

## When to use, and when not

New Tailwind 4 projects. In an existing token system, map to it instead of adding a second one.

## Prerequisites

Tailwind CSS 4.3.5 (`tailwindcss:packages/tailwindcss/package.json`). Browsers with `oklch()` and `light-dark()`.

## Steps

```css
@import "tailwindcss";

@theme {
  --color-brand-100: oklch(94% 0.028 255);
  --color-brand-300: oklch(82% 0.09 255);
  --color-brand-500: oklch(62% 0.19 255);
  --color-brand-700: oklch(48% 0.155 255);
  --color-brand-900: oklch(32% 0.1 255);
  --radius-card: 0.75rem;
  --ease-emphasized: cubic-bezier(0.2, 0, 0, 1);
}

:root {
  color-scheme: light dark;
  --surface: light-dark(oklch(99% 0.003 255), oklch(18% 0.015 255));
  --ink: light-dark(oklch(22% 0.02 255), oklch(95% 0.005 255));
  --action: light-dark(oklch(48% 0.155 255), oklch(78% 0.11 255));
  --on-action: light-dark(oklch(99% 0.003 255), oklch(18% 0.015 255));
}
:root[data-theme="light"] { color-scheme: light; }
:root[data-theme="dark"] { color-scheme: dark; }

@theme inline {
  --color-surface: var(--surface);
  --color-ink: var(--ink);
  --color-action: var(--action);
  --color-on-action: var(--on-action);
}
```

```html
<article class="rounded-card bg-surface text-ink">
  <button class="bg-action text-on-action ease-emphasized motion-safe:transition-colors">Continue</button>
</article>
```

`light-dark()` resolves by `color-scheme`, so the `data-theme` attribute switches both without `dark:` variants. The
Tailwind CLI 4.3.5 leaves `light-dark()` as written, also with `--minify`, so an older browser gets no fallback: check
your support range first. Preflight removes button padding; add your own.

## Reduced motion

Tokens do not move; put transitions behind `motion-safe:`.

## Verification checklist

- [ ] Text pairs meet 4.5:1 and large text or control borders 3:1 in both schemes (measure, do not assume). The pairs
  above measured 16.3:1 or more for body text and 6.4:1 or more for the button label.
- [ ] Ramp steps stay inside the gamut you target. The values above are inside sRGB (computed); a higher chroma at this
  hue falls outside it at the lighter steps.
- [ ] No raw hex values left in components.

Built with `tailwindcss` and `@tailwindcss/cli` 4.3.5 and run on 2026-12-25 in headless Chromium 159: both system
schemes and both `data-theme` overrides give the expected surface, the default focus ring shows on the button, and the
colour transition is absent under reduced motion. Other browsers and the Vite or PostCSS plugins were not run.

## Upstream references

`tailwindcss:packages/tailwindcss/theme.css`, `tailwindcss:packages/tailwindcss/src/index.ts`.

## Licence notes

Tailwind CSS is MIT. The values above are original.
