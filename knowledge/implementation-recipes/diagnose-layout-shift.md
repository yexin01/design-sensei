---
title: "Diagnose and fix layout shift"
kind: recipe
summary: "Original recipe to reproduce layout shift on a slow cold load, record layout-shift entries with their source elements, apply cause-specific CSS and data fixes, and verify with a before and after run."
source_ids: [emil-skills]
pattern_ids: [layout-shift-diagnosis]
updated: "2026-12-24"
---

# Diagnose layout shift

## Goal

Find which element moves, why and when, then stop it. The reproduce-first method follows
`emil-skills:skills/fix-layout-shift/SKILL.md`; the code is original.

## When to use, when not to

Use it when content jumps while loading, on font swap, or after data arrives. Movement the user asked for (opening a menu,
expanding a panel) is expected and not a bug.

## Prerequisites

A Chromium-based browser with developer tools (the Layout Instability API used below is Chromium-only). No packages.

## Steps

### 1. Reproduce cold and slow

In DevTools: disable cache, throttle the network to a slow mobile profile and the CPU by about four times, and test at 390
and 1440px widths. Record the screen.

### 2. Record the shifts

Paste before loading (for example as a DevTools snippet or an early inline script in development only):

```js
new PerformanceObserver((list) => {
  for (const entry of list.getEntries()) {
    if (entry.hadRecentInput) continue;
    for (const source of entry.sources ?? []) {
      const el = source.node instanceof Element ? source.node : source.node?.parentElement;
      console.log(
        `shift ${entry.value.toFixed(4)} at ${Math.round(entry.startTime)}ms`,
        el?.tagName, el?.className,
        source.previousRect.top, "->", source.currentRect.top,
      );
    }
  }
}).observe({ type: "layout-shift", buffered: true });
```

The element that moved is often not the cause: look for what grew or appeared above it.

### 3. Fix the cause

| Cause | Fix |
| --- | --- |
| image or embed without size | `width` and `height` attributes, or `aspect-ratio` on the box |
| web font swap changes metrics | fallback `@font-face` with `size-adjust` and `ascent-override` (generate values with your framework's font tooling), or preload the font |
| data arrives and grows the list | keep previous data while refetching; skeletons with the final size |
| numbers change width | `font-variant-numeric: tabular-nums` |
| bold on hover or active changes width | reserve the bold width with a hidden copy, or change colour instead |
| border appears on hover | give the element a transparent border of the same width at rest |
| scrollbar appears | `scrollbar-gutter: stable` on the root |
| mobile toolbar collapses a full-height area | `svh` for layout heights |

```css
img, video { max-width: 100%; height: auto; }   /* keep width/height attributes in the markup */
html { scrollbar-gutter: stable; }
.tile { border: 1px solid transparent; }
.tile:hover { border-color: var(--rule); }
.figure { font-variant-numeric: tabular-nums; }
```

### 4. Verify

Repeat the exact same slow, cold run. Compare the console output and recording with step 1. Field data (real users) is what
decides the Core Web Vitals score; a lab run only finds causes.

The API does not report movement made with `transform`, movement inside cross-origin frames, growth that moves no other
element, or changes off screen. Watch the recording for those.

## Reduced motion

Do not animate layout corrections. If a skeleton shimmers, stop it under `prefers-reduced-motion: reduce`.

## Verification checklist

- [ ] No unexplained shift entries on the cold, slow run at both widths.
- [ ] Every image, embed and ad slot reserves its space.
- [ ] Fallback and web font have comparable metrics.
- [ ] The before and after recordings are attached or described.

## Upstream references

`emil-skills:skills/fix-layout-shift/SKILL.md`, `emil-skills:skills/fix-layout-shift/CATALOG.md`.

## Licence notes

MIT (`emil-skills:LICENSE`); method only, all code original.
