---
title: "CSS scroll-driven animations"
kind: animation
summary: "When animation-timeline view() and scroll() replace scroll libraries, how to write them safely, what they cannot do, and their Baseline status as read from web-features data."
source_ids: [web-features]
pattern_ids: [css-scroll-reveal-view-timeline, css-scroll-progress-bar]
updated: "2026-12-25"
---

# CSS scroll-driven animations

## What they are

A CSS animation can take its progress from scrolling instead of time. `animation-timeline: scroll()` follows a scroll container; `animation-timeline: view()` follows one element as it crosses the scrollport. `animation-range` picks the part of that travel to use (for example `entry 0% entry 100%`). Named timelines (`scroll-timeline-name`, `view-timeline-name`, `timeline-scope`) let a different element drive an animation.

## Status

Baseline newly available since 2026-10-27 (web-features id `scroll-driven-animations`: Chrome 115, Firefox 159, Safari 26), read from the pinned web-features data. Scroll-*triggered* animations (start a timed animation when an element crosses a point) are a different feature, `scroll-triggered-animations`, and are not Baseline. Statuses move: re-check before quoting one.

## Rules that keep it safe

- Put the finished state in the default styles and add motion only inside `@supports (animation-timeline: view())` and `prefers-reduced-motion: no-preference`.
- Declare `animation-timeline` after the `animation` shorthand, which resets it.
- Animate `opacity`, `translate`, `scale`, `rotate` and `clip-path` or colour; animating size or position forces layout on every scrolled frame.
- A view-driven animation reverses when the reader scrolls back. For a one-shot reveal use an `IntersectionObserver` that adds a class.

## The `overflow: hidden` trap

`view()` follows the nearest ancestor that is a scroll container, and `overflow: hidden` makes one even though the reader
cannot scroll it. A wrapper added to crop a decoration therefore takes over the timeline, the page scroll no longer moves
it, and the animation never progresses. `overflow-x: hidden` does the same, because the other axis then computes to
`auto`. Use `overflow: clip` (or `overflow-x: clip`), which crops without creating a scroll container. In headless
Chromium 159 on 2026-12-25, a card inside a `hidden` or `overflow-x: hidden` wrapper stayed at full opacity at every
scroll position, and revealed normally with `clip`. `body { overflow-x: hidden }` on its own was harmless there, because
it applies to the viewport; `html, body { overflow-x: hidden }` made `body` the scroll container and broke the reveal.
If a reveal does nothing, look for `hidden` on an ancestor first.

## When not to use

- Pinned sections that hold while a timeline of several steps scrubs, or sequences that need callbacks, snapping to labels or per-step logic. Use GSAP ScrollTrigger (`knowledge/animations/gsap.md`).
- Smooth-scroll inertia: these timelines follow native scroll; a library such as Lenis is a separate decision (`knowledge/animations/lenis.md`).

## Performance and accessibility cost

Browsers can run compositor-friendly properties off the main thread; this is engine behaviour, not a guarantee, so confirm with a performance profile. Scroll-linked movement is motion: large parallax and zoom effects can trigger vestibular discomfort, so keep travel small and always provide the reduced-motion path.

## Recipe and patterns

`knowledge/implementation-recipes/native-scroll-reveal-and-progress.md` (tested in Chromium 159). Patterns: `css-scroll-reveal-view-timeline`, `css-scroll-progress-bar`, `motion-scroll-linked-progress`. References: web-features ids `scroll-driven-animations`, `scroll-triggered-animations`; MDN paths `Web/CSS/CSS_scroll-driven_animations`, `Web/CSS/animation-range`.
