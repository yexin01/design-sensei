---
title: "Recipe: scroll progress bar, CSS first with a Motion fallback"
kind: recipe
summary: "A reading progress bar driven by a CSS scroll timeline where supported and by Motion scroll() elsewhere, hidden for users who ask for reduced motion."
source_ids: [motion]
pattern_ids: [motion-scroll-linked-progress]
updated: "2026-12-24"
---

# Recipe: scroll progress bar, CSS first

## Goal

Show how far through a long page the reader is, with no JavaScript where the browser can do it itself.

## When to use, and when not

Long articles and docs. Not on short pages, app screens with their own scroll containers, or as the only progress cue in
a multi-step task.

## Prerequisites

None for the CSS path. The fallback uses `motion` 15.0.3.

## Steps

1. Markup: `<div class="progress" aria-hidden="true"></div>`.
2. CSS. Keep `animation-timeline` after the `animation` shorthand, which would reset it:

```css
.progress {
  position: fixed;
  inset: 0 0 auto;
  height: 3px;
  background: var(--accent, currentColor);
  transform: scaleX(0);
  transform-origin: 0 50%;
}
@supports (animation-timeline: scroll()) {
  .progress {
    animation: progress-grow linear both;
    animation-timeline: scroll(root);
  }
}
@keyframes progress-grow { to { transform: scaleX(1); } }
@media (prefers-reduced-motion: reduce) { .progress { display: none; } }
```

3. Fallback, loaded only where needed:

```ts
if (!CSS.supports('animation-timeline', 'scroll()')) {
  const bar = document.querySelector<HTMLElement>('.progress')
  if (bar) {
    const { scroll } = await import('motion')
    const stop = scroll((progress: number) => { bar.style.transform = `scaleX(${progress})` })
    // call stop() when the page or component is torn down
  }
}
```

## Reduced motion

The bar is decorative, so it is removed. Keep it if your users rely on it; it moves only when they scroll.

## Verification checklist

- [ ] 0 percent at the top, 100 percent at the bottom, also after images load.
- [ ] No layout shift; only `transform` changes.
- [ ] In a browser without scroll timelines the fallback runs, and only one of the two paths updates the bar.

## Upstream references

`motion:packages/framer-motion/src/render/dom/scroll/index.ts`.

## Licence notes

`motion` is MIT. The code above is original.
