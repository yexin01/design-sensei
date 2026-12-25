---
title: "Spring easing with linear() and stagger with sibling-index()"
kind: recipe
summary: "A spring-like transition curve written as linear() points and a list entrance stagger computed by sibling-index(), with inline custom property fallbacks and a reduced-motion path."
source_ids: [web-features]
pattern_ids: [css-spring-linear-easing, stagger-sibling-index]
updated: "2026-12-25"
---

# Spring easing and sibling stagger

## Goal

Overshoot-and-settle motion on a toggle, and a list that enters item by item, without an animation library.

## When to use

- Small state changes and short lists.
- Use a spring library when the animation must follow a gesture and be interruptible with velocity; a CSS curve cannot carry velocity.

## Prerequisites

- No packages. `linear()` easing is Baseline widely available since 2026-06-11 (`linear-easing`). `sibling-index()` is newly available since 2026-08-18 (`sibling-count`: Chrome 138, Firefox 154, Safari 26.2).

## Steps

1. Sample a damped spring into `linear()` points and keep them in one custom property. The curve below is a damped spring with stiffness 820 and damping 40 (about 5% overshoot), sampled over 280 ms which keeps it under the 300 ms ceiling for UI feedback; keep that duration with it.
2. Scope the stagger to one list, use an inline `--i` for the delay, override it where `sibling-index()` is supported, and cap the delay with `min()` so a long list is not blank for seconds.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Spring and stagger</title>
<style>
  :root {
    --spring: linear(0, 0.099, 0.307, 0.533, 0.728, 0.873, 0.967, 1.02, 1.043, 1.046, 1.04, 1.03,
      1.019, 1.011, 1.005, 1.001, 1);
    --spring-duration: 280ms;
  }
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; }
  .knob { inline-size: 3rem; block-size: 3rem; border-radius: 50%; background: #3b5bdb;
    transition: translate var(--spring-duration) var(--spring); }
  body:has(#move:checked) .knob { translate: 12rem 0; }

  .stagger > li { --delay: min(calc(var(--i, 0) * 40ms), 400ms); animation: rise .4s ease-out var(--delay) both; }
  @supports (z-index: sibling-index()) {
    .stagger > li { --delay: min(calc((sibling-index() - 1) * 40ms), 400ms); }
  }
  @keyframes rise { from { opacity: 0; translate: 0 .75rem; } }

  @media (prefers-reduced-motion: reduce) {
    .knob { transition: none; }
    .stagger > li { animation: none; }
  }
</style>
</head>
<body>
  <label><input id="move" type="checkbox"> Move</label>
  <div class="knob" aria-hidden="true"></div>
  <ul class="stagger">
    <li style="--i:0">Plan</li>
    <li style="--i:1">Build</li>
    <li style="--i:2">Ship</li>
  </ul>
</body>
</html>
```

Without the cap, item 100 would start about 6 seconds late. Never put the rule on bare `li`: it would hide every navigation list on the page.

## Reduced-motion path

The media query removes the transition and the entrance animation, leaving the final state.

## Verification checklist

- [ ] The knob overshoots slightly and settles.
- [ ] The third item starts 80 ms after the first; with 100 items the last starts 400 ms after the first.
- [ ] With reduced motion nothing animates and all items are visible.

## Upstream references

web-features ids `linear-easing`, `sibling-count`; MDN paths `Web/CSS/easing-function/linear` and `Web/CSS/sibling-index`.
