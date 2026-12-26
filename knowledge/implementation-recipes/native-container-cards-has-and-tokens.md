---
title: "Component cards with container queries, :has() and light-dark tokens"
kind: recipe
summary: "A card that changes layout by its own width, reacts to a checkbox inside it through :has(), and takes its colours from light-dark() and oklch() tokens with derived hover and tint values."
source_ids: [web-features]
pattern_ids: [container-query-card, has-parent-state, light-dark-oklch-tokens]
updated: "2026-12-25"
---

# Cards with container queries, :has() and colour tokens

## Goal

One card component that works in a sidebar and in a wide column, shows a selected state from its own control, and follows the user's colour scheme without a duplicate dark stylesheet.

## When to use

- Component libraries and dashboards where the same card appears at several widths.
- Page-level breakpoints are still the right tool for page layout.

## Prerequisites

- No packages. Container size queries are Baseline widely available (`container-queries`), `:has()` widely since 2026-06-19 (`has`), `light-dark()` widely since 2026-11-13 (`light-dark`), `color-mix()` and `oklch()` widely (`color-mix`, `oklab`), relative colour syntax newly since 2024-09-16 (`relative-color`).

## Steps

1. Put `container-type: inline-size` on a wrapper and query it; a container cannot query itself.
2. Style the card from its own state with `:has(input:checked)`.
3. Declare `color-scheme: light dark` and derive tints from one brand colour.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cards</title>
<style>
  :root {
    color-scheme: light dark;
    --brand: oklch(55% 0.18 264);
    --surface: light-dark(oklch(98% 0.01 264), oklch(22% 0.02 264));
    --text: light-dark(oklch(22% 0.02 264), oklch(94% 0.01 264));
    --tint: color-mix(in oklch, var(--brand) 14%, var(--surface));
    --brand-hover: oklch(from var(--brand) calc(l - 0.08) c h);
    --link: light-dark(oklch(48% 0.18 264), oklch(80% 0.11 264)); /* the brand itself is too dim on the dark tint */
  }
  body { margin: 2rem; background: var(--surface); color: var(--text); font: 16px/1.5 system-ui, sans-serif; }
  .slot { container-type: inline-size; max-inline-size: 36rem; }
  .card { display: grid; gap: 1rem; padding: 1rem; border: 2px solid var(--tint); border-radius: 14px; }
  .art { aspect-ratio: 16 / 9; border-radius: 8px; background: var(--tint); }
  @container (inline-size > 28rem) { .card { grid-template-columns: 10rem 1fr; } }
  .card:has(input:checked) { border-color: var(--brand); background: var(--tint); }
  .card:has(input:focus-visible) { outline: 3px solid var(--brand-hover); outline-offset: 2px; }
  a { color: var(--link); }
  a:hover { text-decoration-thickness: 2px; }
</style>
</head>
<body>
  <div class="slot">
    <article class="card">
      <div class="art" role="img" aria-label="Plan artwork"></div>
      <div>
        <h2>Team plan</h2>
        <label><input type="checkbox"> Select this plan</label>
        <p><a href="#">Compare plans</a></p>
      </div>
    </article>
  </div>
</body>
</html>
```

`light-dark()` follows `color-scheme`, so a manual theme switch can set `color-scheme: light` or `dark` on the root element. Check text contrast for both modes; derived tints are not automatically accessible.

## Reduced-motion path

Nothing moves, so there is no separate path.

## Verification checklist

- [ ] The card is stacked below 28rem of its slot and two-column above.
- [ ] Checking the box changes border and background.
- [ ] Both colour schemes meet your contrast target.
- [ ] State is not communicated by colour alone: the checkbox stays visible.

## Upstream references

web-features ids `container-queries`, `has`, `light-dark`, `color-mix`, `relative-color`; MDN paths `Web/CSS/@container`, `Web/CSS/:has`, `Web/CSS/color_value/light-dark`.
