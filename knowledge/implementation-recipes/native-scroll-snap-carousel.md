---
title: "Scroll-snap carousel with real buttons"
kind: recipe
summary: "A horizontally scrolling carousel built on scroll-snap and scrollBy, with keyboard access, visible controls and no autoplay."
source_ids: [web-features]
pattern_ids: [css-carousel-scroll-snap]
updated: "2026-12-25"
---

# Scroll-snap carousel

## Goal

Swipeable, keyboard-scrollable cards with previous and next buttons, using native scrolling instead of a slider library.

## When to use

- A row of equal items where seeing part of the next one signals more content.
- Not for content everyone must see; stack it instead.

## Prerequisites

- No packages. `scroll-snap` is Baseline widely available. CSS-generated `::scroll-button()` and `::scroll-marker` are **not** Baseline (`scroll-buttons`, `scroll-markers`), so this recipe uses real buttons.

## Steps

1. Make the list a scroll container with `scroll-snap-type: inline mandatory` and each item `scroll-snap-align: start`.
2. Make it focusable and labelled so arrow keys scroll it.
3. Buttons call `scrollBy()` by one item width; use instant scrolling under reduced motion.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Carousel</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; }
  .track { display: flex; gap: 1rem; overflow-x: auto; scroll-snap-type: inline mandatory; padding: 0 0 1rem; margin: 0; list-style: none; }
  .track li { flex: 0 0 14rem; scroll-snap-align: start; block-size: 9rem; border-radius: 12px; background: #e7ecff; display: grid; place-items: center; }
</style>
</head>
<body>
  <ul class="track" id="track" tabindex="0" aria-label="Projects">
    <li>One</li><li>Two</li><li>Three</li><li>Four</li><li>Five</li><li>Six</li><li>Seven</li><li>Eight</li>
  </ul>
  <button id="prev" aria-controls="track">Previous</button>
  <button id="next" aria-controls="track">Next</button>
  <script>
    const track = document.getElementById('track');
    const forward = () => (getComputedStyle(track).direction === 'rtl' ? -1 : 1); // right to left scrolls negative
    const step = () => forward() * (track.firstElementChild.getBoundingClientRect().width + 16);
    const behavior = () => matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';
    document.getElementById('next').addEventListener('click', () => track.scrollBy({ left: step(), behavior: behavior() }));
    document.getElementById('prev').addEventListener('click', () => track.scrollBy({ left: -step(), behavior: behavior() }));
  </script>
</body>
</html>
```

## Reduced-motion path

The buttons jump instead of gliding.

## Verification checklist

- [ ] Swiping snaps to an item; the keyboard can scroll the track after focusing it.
- [ ] Buttons advance by one item.
- [ ] No autoplay.
- [ ] With `dir="rtl"` Next still moves to the following item.

## Upstream references

web-features ids `scroll-snap`, `scroll-buttons`, `scroll-markers`; MDN path `Web/CSS/CSS_scroll_snap`.
