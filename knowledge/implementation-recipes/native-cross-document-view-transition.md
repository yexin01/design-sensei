---
title: "Cross-document view transitions for a multi-page site"
kind: recipe
summary: "Animate navigation between two ordinary HTML pages with the @view-transition at-rule, a shared view-transition-name, and a reduced-motion opt-out. No router and no JavaScript."
source_ids: [web-features]
pattern_ids: [cross-document-view-transition-mpa]
updated: "2026-12-24"
---

# Cross-document view transitions for a multi-page site

## Goal

A multi-page site cross-fades between pages and morphs a shared header, without turning into a single-page app.

## When to use

- Server-rendered or static sites where both pages are same-origin and opt in.
- Not across origins, and not where a navigation must feel instant on slow devices: the transition adds its duration to every page change.

## Prerequisites

- No packages. Cross-document view transitions are Baseline newly available since 2026-12-08 (web-features id `cross-document-view-transitions`: Chrome 126, Firefox 162, Safari 18.2). Because the date is recent, many visitors still run browsers without it and get a normal navigation.

## Steps

1. Add the at-rule to **both** pages. A shared stylesheet is the simplest way.
2. Give the element that persists across pages the same `view-transition-name` on each.
3. Turn the at-rule off for reduced motion.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page one</title>
<style>
  @view-transition { navigation: auto; }
  @media (prefers-reduced-motion: reduce) { @view-transition { navigation: none; } }
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; }
  .brand { view-transition-name: brand; inline-size: max-content; }
  ::view-transition-old(root), ::view-transition-new(root) { animation-duration: 250ms; }
</style>
</head>
<body>
  <header class="brand">Fieldnotes</header>
  <nav><a href="two.html">Next page</a></nav>
  <main><h1>Page one</h1></main>
</body>
</html>
```

The second page is the same file with its own title, heading and link back. To choose a different animation per direction, read `event.viewTransition` in a `pagereveal` listener; the at-rule alone needs no script.

## Reduced-motion path

The media query sets `navigation: none`, so reduced-motion visitors get an ordinary navigation.

## Verification checklist

- [ ] Both pages are same-origin and both include the at-rule.
- [ ] Each `view-transition-name` is unique on each page.
- [ ] With reduced motion on, `pagereveal` reports no transition.
- [ ] In a browser without support the link still navigates normally.

## Upstream references

web-features id `cross-document-view-transitions`; MDN path `Web/CSS/@view-transition`.
