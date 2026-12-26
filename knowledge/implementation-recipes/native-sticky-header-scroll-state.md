---
title: "Sticky header that reacts when it sticks"
kind: recipe
summary: "Add a shadow to a sticky header with a scroll-state container query, with an IntersectionObserver fallback for engines without it."
source_ids: [web-features]
pattern_ids: [sticky-header-scroll-state]
updated: "2026-12-25"
---

# Sticky header that reacts when it sticks

## Goal

The header gains a shadow once content scrolls underneath it, without a scroll listener.

## When to use

- Any sticky bar that should look different once stuck.
- Not for hiding the header on scroll direction; that needs scroll history.

## Prerequisites

- No packages. Scroll-state container queries are **not** Baseline (`container-scroll-state-queries`: Chromium 144 and later in the data used here), so the observer fallback is required. `position: sticky` is widely available.

## Steps

1. Make the sticky element a `scroll-state` container and style a **child** inside `@container scroll-state(stuck: top)`; a container cannot style itself.
2. In engines without support, watch a zero-height sentinel above the header with `IntersectionObserver` and toggle a class.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sticky header</title>
<style>
  body { margin: 0; font: 16px/1.5 system-ui, sans-serif; }
  .sentinel { block-size: 1px; margin-block-end: -1px; }
  header { position: sticky; inset-block-start: 0; container-type: scroll-state; }
  header > nav { padding: 1.25rem 1rem; background: #fff; border-block-end: 1px solid transparent; /* forced colours */
    transition: box-shadow .2s; }
  @container scroll-state(stuck: top) {
    header > nav { box-shadow: 0 4px 16px rgb(0 0 0 / .15); }
  }
  header.is-stuck > nav { box-shadow: 0 4px 16px rgb(0 0 0 / .15); }
  main { padding: 1rem; block-size: 200vh; }
  @media (prefers-reduced-motion: reduce) { header > nav { transition: none; } }
</style>
</head>
<body>
  <p style="padding:1rem">Intro block above the header.</p>
  <div class="sentinel"></div>
  <header><nav>Fieldnotes</nav></header>
  <main><p>Long content.</p></main>
  <script>
    if (!CSS.supports('container-type', 'scroll-state')) {
      const header = document.querySelector('header');
      new IntersectionObserver(([entry]) => {
        header.classList.toggle('is-stuck', !entry.isIntersecting && entry.boundingClientRect.top < 0);
      }).observe(document.querySelector('.sentinel'));
    }
  </script>
</body>
</html>
```

## Reduced-motion path

The shadow still appears, without the transition.

## Verification checklist

- [ ] Unscrolled, the header has no shadow; after scrolling past the header there is.
- [ ] Forcing the fallback branch gives the same result.
- [ ] The header keeps its height when it sticks: a shorter header would move the content and can flip the state back and forth.
- [ ] Anchor targets are not hidden under the header (`scroll-margin-top`).

## Upstream references

web-features ids `container-scroll-state-queries`, `sticky-positioning`; MDN path `Web/CSS/CSS_conditional_rules/Container_scroll-state_queries`.
