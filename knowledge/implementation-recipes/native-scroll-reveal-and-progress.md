---
title: "Scroll reveal and reading progress bar with CSS scroll timelines"
kind: recipe
summary: "Reveal cards as they enter the viewport and show a reading progress bar using animation-timeline view() and scroll(), with no JavaScript, an @supports guard and a reduced-motion path."
source_ids: [web-features]
pattern_ids: [css-scroll-reveal-view-timeline, css-scroll-progress-bar]
updated: "2026-12-25"
---

# Scroll reveal and reading progress bar with CSS scroll timelines

## Goal

Cards fade and slide in as they enter the viewport, and a thin bar at the top tracks page scroll. No script, no scroll listener, and a page that is complete and readable when the feature is missing.

## When to use

- Decorative reveals and progress indication on content pages.
- Not for pinned, multi-step sequences that need scrubbing across several elements; use `knowledge/implementation-recipes/gsap-pinned-section-sequence.md`.
- Not when the animation must run once and stay: a view timeline runs backwards when the reader scrolls up.

## Prerequisites

- No packages. Scroll-driven animations are Baseline newly available since 2026-10-27 (web-features id `scroll-driven-animations`: Chrome 115, Firefox 159, Safari 26). Older browsers ignore the block inside `@supports` and show the content in place.

## Steps

1. Put all motion inside `@supports (animation-timeline: view())` and `@media (prefers-reduced-motion: no-preference)`. The default styles are the finished state, so no content is ever hidden by a failed animation.
2. Declare `animation-timeline` after the `animation` shorthand, because the shorthand resets it.
3. Give the bar `animation-timeline: scroll(root block)` so it follows the document.
4. End the reveal inside the `entry` range. A range such as `entry 0% cover 30%` needs the card to travel well past the
   bottom edge, which the last cards of a page cannot do, so they stay faded for good (the last card stopped between 0.37
   and 0.65 opacity here, depending on the window height). `entry 100%` is reached as soon as the card is fully in view.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scroll reveal</title>
<style>
  body { margin: 0; font: 16px/1.5 system-ui, sans-serif; }
  .progress { display: none; position: fixed; inset-block-start: 0; inset-inline: 0; block-size: 4px; background: #3b5bdb; transform-origin: 0 50%; }
  main { max-inline-size: 40rem; margin-inline: auto; padding: 2rem 1rem; }
  .card { margin-block: 2rem; padding: 2rem; border: 1px solid #ccc; border-radius: 12px; }

  @media (prefers-reduced-motion: no-preference) {
    @supports (animation-timeline: scroll()) {
      .progress { display: block; animation: grow linear both; animation-timeline: scroll(root block); }
      @keyframes grow { from { scale: 0 1; } to { scale: 1 1; } }
    }
    @supports (animation-timeline: view()) {
      .card { animation: reveal linear both; animation-timeline: view(); animation-range: entry 0% entry 100%; }
      @keyframes reveal { from { opacity: 0; translate: 0 2.5rem; } to { opacity: 1; translate: 0 0; } }
    }
  }
</style>
</head>
<body>
  <div class="progress" aria-hidden="true"></div>
  <main>
    <h1>Release notes</h1>
    <p>Intro text.</p>
    <article class="card">First change</article>
    <article class="card">Second change</article>
    <article class="card">Third change</article>
    <article class="card">Fourth change</article>
    <article class="card">Fifth change</article>
    <article class="card">Sixth change</article>
    <article class="card">Seventh change</article>
    <article class="card">Eighth change</article>
    <article class="card">Ninth change</article>
    <article class="card">Tenth change</article>
  </main>
</body>
</html>
```

The progress bar is hidden where the feature is missing. It is decorative and hidden from assistive technology, so nothing is lost; if progress must be visible everywhere, set the scale from a passive scroll listener instead.

## Reduced-motion path

The reveal and the progress bar live inside `prefers-reduced-motion: no-preference`, so reduced-motion visitors get the finished cards and no moving bar (the scrollbar still shows position).

## Verification checklist

Lines marked (run) behaved as written when the page above ran in headless Chromium 159 on 2026-12-25; not run in Firefox
or Safari.

- [ ] With the feature disabled, every card is fully visible.
- [ ] With reduced motion on, cards are fully visible and do not move.
- [ ] A card halfway into the viewport is partly revealed, and scrolling back up reverses it (run).
- [ ] Scrolled to the very bottom, every card is at full opacity, at several window heights (run, 300 to 2000 px).
- [ ] No content depends on the reveal to be reachable or focusable.

## Upstream references

web-features ids `scroll-driven-animations`, `prefers-reduced-motion`; MDN paths `Web/CSS/CSS_scroll-driven_animations` and `Web/CSS/animation-timeline`.
