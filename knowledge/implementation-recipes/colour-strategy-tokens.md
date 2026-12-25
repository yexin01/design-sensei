---
title: "Colour strategy before colours, with checked OKLCH tokens"
kind: recipe
summary: "Original recipe that picks a colour strategy (restrained, committed, full palette or drenched) before values, writes OKLCH tokens with light and dark roles, and checks contrast with a small dependency-free script."
source_ids: [impeccable, hallmark]
pattern_ids: [colour-strategy-first]
updated: "2026-12-25"
---

# Colour strategy and tokens

## Goal

Choose how much colour a surface carries before choosing hues, then ship named roles that pass contrast. The strategy names
come from `impeccable:skill/reference/new-work.md` (Hallmark calls them postures); the values and script are original.

## When to use, when not to

Use it for new palettes and restyles. If the brand or `DESIGN.md` already fixes the colours, use them and only run the
contrast check.

## Prerequisites

Browser support for `oklch()` in your targets (check before shipping; provide hex fallbacks if old browsers matter). Node 18
or newer for the check script. No packages.

## Steps

### 1. Pick the strategy

| Strategy | Accent share of a screen | Good for |
| --- | --- | --- |
| restrained | rare: actions, links, selection | operate and read surfaces |
| committed | about a third to more than half | brand and persuade pages |
| full palette | three or four roles, each with a job | data, editorial |
| drenched | the surface is the colour | campaigns, posters |

State it in one line with the reason. Let the viewing situation, not the product category, settle light or dark.

### 2. Choose an anchor hue from the product's world

Take it from a material, place or object the audience knows. Avoid the framework's default indigo and violet.

### 3. Write roles, not swatches

```css
:root {
  --bg: oklch(0.985 0.004 160);
  --surface: oklch(0.955 0.008 160);
  --ink: oklch(0.22 0.02 160);
  --ink-muted: oklch(0.45 0.02 160);
  --accent: oklch(0.48 0.12 160);
  --accent-ink: oklch(0.985 0.004 160);
  --rule: oklch(0.86 0.012 160);
}
:root[data-theme="dark"] {
  --bg: oklch(0.18 0.015 160);
  --surface: oklch(0.23 0.018 160);
  --ink: oklch(0.95 0.008 160);
  --ink-muted: oklch(0.75 0.015 160);
  --accent: oklch(0.78 0.13 160);
  --accent-ink: oklch(0.18 0.015 160);
  --rule: oklch(0.36 0.02 160);
}
```

Neutrals carry a little of the anchor hue. Status colours (danger, warning, success) are separate roles and never the only
signal. A dark theme is designed, not inverted: raise surfaces by lightness, and lower accent chroma if it vibrates.

### 4. Check contrast

Original script; converts OKLCH to linear sRGB (values outside the gamut are clipped) and reports WCAG 2 ratios.

```js
// contrast.mjs - usage: node contrast.mjs
function linearRgb(L, C, h) {
  const rad = (h * Math.PI) / 180;
  const a = C * Math.cos(rad), b = C * Math.sin(rad);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ].map((v) => Math.min(1, Math.max(0, v)));
}
const luminance = ([r, g, b]) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
function ratio(x, y) {
  const [hi, lo] = [luminance(linearRgb(...x)), luminance(linearRgb(...y))].sort((p, q) => q - p);
  return (hi + 0.05) / (lo + 0.05);
}

const pairs = [
  ["ink on bg", [0.22, 0.02, 160], [0.985, 0.004, 160], 4.5],
  ["muted on surface", [0.45, 0.02, 160], [0.955, 0.008, 160], 4.5],
  ["accent-ink on accent", [0.985, 0.004, 160], [0.48, 0.12, 160], 4.5],
  ["dark: ink on bg", [0.95, 0.008, 160], [0.18, 0.015, 160], 4.5],
  ["dark: accent-ink on accent", [0.18, 0.015, 160], [0.78, 0.13, 160], 4.5],
];
let bad = 0;
for (const [name, fg, bg, min] of pairs) {
  const r = ratio(fg, bg);
  if (r < min) bad++;
  console.log(`${r >= min ? "ok " : "LOW"} ${r.toFixed(2)}:1 ${name} (needs ${min}:1)`);
}
process.exitCode = bad ? 1 : 0;
```

Use 4.5:1 for body text, 3:1 for large text, icons, focus rings and field borders. Check text over images in the render, not
with this script.

### 5. Apply with discipline

One job per accent. In restrained mode, count the accent uses in one viewport and remove the decorative ones.

## Reduced motion

No motion here. If the theme toggle animates, keep it instant under `prefers-reduced-motion: reduce`.

## Verification checklist

- [ ] A written strategy and viewing scene.
- [ ] Every text pair passes in both themes; borders and focus rings at 3:1.
- [ ] No status information carried by colour alone.
- [ ] Forced-colours or high-contrast mode still shows borders and focus.

## Upstream references

`impeccable:skill/reference/new-work.md`, `hallmark:skills/hallmark/references/craft.md`.

## Licence notes

Apache-2.0 (`impeccable:LICENSE`) and MIT (`hallmark:LICENSE`); ideas only, original code and values.
