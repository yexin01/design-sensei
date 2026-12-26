---
title: "Animated accordion with details, interpolate-size and a grid fallback"
kind: recipe
summary: "An exclusive accordion built from details elements that animates height where interpolate-size is supported and snaps open elsewhere, plus a grid-rows technique for custom disclosure widgets that must animate everywhere."
source_ids: [web-features]
pattern_ids: [accordion-interpolate-size]
updated: "2026-12-25"
---

# Animated accordion

## Goal

Panels that open smoothly to their natural height, only one open at a time, with real keyboard and screen reader semantics.

## When to use

- FAQ lists and settings groups.
- Not for content users need to compare side by side.

## Prerequisites

- No packages. `details name` for exclusive groups is Baseline newly available since 2024-09-03 (`details-name`), `::details-content` since 2025-09-16 (`details-content`). `interpolate-size` is **not** Baseline (`interpolate-size`, Chromium only): elsewhere the panels open without animation, which is acceptable.

## Steps

1. Use `<details name="faq">` for each item. A `name` is one group across the whole page, so give each accordion its own.
2. Opt into keyword interpolation and transition `::details-content`.
3. For a custom disclosure that must animate in every engine, animate `grid-template-rows` from `0fr` to `1fr` and set `inert` on the closed panel.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Accordion</title>
<style>
  :root { interpolate-size: allow-keywords; }
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; max-inline-size: 40rem; }
  details { border-block-end: 1px solid #ccc; }
  summary { padding: .75rem 0; cursor: pointer; }
  details::details-content { block-size: 0; overflow: clip;
    transition: block-size .25s ease, content-visibility .25s allow-discrete; }
  details[open]::details-content { block-size: auto; }

  .panel { display: grid; grid-template-rows: 0fr; transition: grid-template-rows .25s ease; }
  .panel > div { overflow: hidden; }
  .panel[data-open] { grid-template-rows: 1fr; }

  @media (prefers-reduced-motion: reduce) { details::details-content, .panel { transition: none; } }
</style>
</head>
<body>
  <details name="faq"><summary>Shipping</summary><p>Ships in two days.</p></details>
  <details name="faq"><summary>Returns</summary><p>Thirty days, unused.</p></details>

  <h2>Custom disclosure</h2>
  <button aria-expanded="false" aria-controls="more">Show details</button>
  <div class="panel" id="more" inert><div><p>More text with a <a href="#">link</a>.</p></div></div>
  <script>
    const button = document.querySelector('button[aria-controls="more"]');
    const panel = document.getElementById('more');
    button.addEventListener('click', () => {
      const open = button.getAttribute('aria-expanded') !== 'true';
      button.setAttribute('aria-expanded', String(open));
      panel.toggleAttribute('data-open', open);
      panel.inert = !open;
    });
  </script>
</body>
</html>
```

## Reduced-motion path

The media query removes both transitions, so panels open and close instantly.

## Verification checklist

- [ ] Opening one `details` in the group closes the others.
- [ ] Keyboard: the summary and the button toggle with Enter and Space.
- [ ] The closed custom panel's link cannot be reached with Tab.
- [ ] A find-in-page match expands a closed `details` in browsers that support it.

## Upstream references

web-features ids `details`, `details-name`, `details-content`, `interpolate-size`, `grid`; MDN paths `Web/CSS/interpolate-size` and `Web/CSS/::details-content`.
