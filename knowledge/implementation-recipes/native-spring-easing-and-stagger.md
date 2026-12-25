---
title: "Spring easing with linear() and stagger with sibling-index()"
kind: recipe
summary: "A spring-like transition curve written as linear() points and a list entrance stagger computed by sibling-index(), with inline custom property fallbacks and a reduced-motion path."
source_ids: [web-features]
pattern_ids: [css-spring-linear-easing, stagger-sibling-index]
updated: "2026-12-24"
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

1. Sample a damped spring into `linear()` points and keep them in one custom property. The curve below is a damped spring with stiffness 180 and damping 14, sampled over 690 ms; keep that duration with it.
2. Use an inline `--i` for the delay and override it where `sibling-index()` is supported.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Spring and stagger</title>
<style>
  :root {
    --spring: linear(0, 0.065, 0.221, 0.42, 0.623, 0.804, 0.949, 1.052, 1.115, 1.143, 1.144, 1.128,
      1.101, 1.071, 1.043, 1.018, 1, 0.987, 0.981, 0.979, 0.98, 0.983, 0.987, 0.992, 1);
    --spring-duration: 690ms;
  }
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; }
  .knob { inline-size: 3rem; block-size: 3rem; border-radius: 50%; background: #3b5bdb;
    transition: translate var(--spring-duration) var(--spring); }
  body:has(#move:checked) .knob { translate: 12rem 0; }

  li { --delay: calc(var(--i, 0) * 60ms); animation: rise .4s ease-out var(--delay) both; }
  @supports (z-index: sibling-index()) {
    li { --delay: calc((sibling-index() - 1) * 60ms); }
  }
  @keyframes rise { from { opacity: 0; translate: 0 .75rem; } }

  @media (prefers-reduced-motion: reduce) {
    .knob { transition: none; }
    li { animation: none; }
  }
</style>
</head>
<body>
  <label><input id="move" type="checkbox"> Move</label>
  <div class="knob" aria-hidden="true"></div>
  <ul>
    <li style="--i:0">Plan</li>
    <li style="--i:1">Build</li>
    <li style="--i:2">Ship</li>
  </ul>
</body>
</html>
```

Keep the stagger total short: the last item of a long list should not wait more than a few hundred milliseconds, so cap the delay with `min()` for long lists.

## Reduced-motion path

The media query removes the transition and the entrance animation, leaving the final state.

## Verification checklist

- [ ] The knob overshoots slightly and settles.
- [ ] The third item starts 120 ms after the first.
- [ ] With reduced motion nothing animates and all items are visible.

## Upstream references

web-features ids `linear-easing`, `sibling-count`; MDN paths `Web/CSS/easing-function/linear` and `Web/CSS/sibling-index`.
