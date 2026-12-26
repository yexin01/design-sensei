---
title: "Same-document view transition with a shared element"
kind: recipe
summary: "Morph a list thumbnail into a detail view with document.startViewTransition and view-transition-name, with an instant swap for unsupported browsers and reduced motion, and focus moved to the new view."
source_ids: [web-features]
pattern_ids: [same-document-view-transition, shared-element-morph-view-transition-name]
updated: "2026-12-25"
---

# Same-document view transition with a shared element

## Goal

A card's title block grows into the detail heading as everything else cross-fades. The DOM update is ordinary code; the browser animates from one state to the other.

## When to use

- Single-page apps and vanilla pages that swap views in one document.
- Not for separate HTML documents: see `knowledge/implementation-recipes/native-cross-document-view-transition.md`.
- Not if old and new states must are both interactive during the animation; the page is a snapshot while the transition runs.

## Prerequisites

- No packages. Same-document view transitions are Baseline newly available since 2025-10-14 (web-features id `view-transitions`: Chrome 111, Firefox 144, Safari 18). `view-transition-class` has the same date.

## Steps

1. Wrap the DOM update in `document.startViewTransition()` behind a feature check and a reduced-motion check; otherwise just run the update.
2. Give the element that should morph a `view-transition-name` on both sides. A name must be unique among rendered elements when the snapshot is taken, so set it on the clicked card only and remove it again afterwards.
3. Move focus to the new heading after the update so that people using a keyboard or screen reader keep their place.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>View transition</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; }
  .card { display: block; inline-size: 16rem; padding: 1rem; margin-block: .5rem; border: 1px solid #ccc; border-radius: 12px; background: #fff; text-align: start; }
  h1 { padding: 2rem; border-radius: 12px; background: #e7ecff; }
  [hidden] { display: none; }
  ::view-transition-group(hero) { animation-duration: 320ms; }
</style>
</head>
<body>
  <section id="list">
    <button class="card" data-title="Aurora">Aurora</button>
    <button class="card" data-title="Basalt">Basalt</button>
  </section>
  <section id="detail" hidden>
    <h1 tabindex="-1"></h1>
    <p>Detail text.</p>
    <button id="back">Back</button>
  </section>
  <script>
    const list = document.getElementById('list');
    const detail = document.getElementById('detail');
    const heading = detail.querySelector('h1');
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    let lastCard = null;

    function swap(update) {
      if (!document.startViewTransition || still.matches) { update(); return null; }
      return document.startViewTransition(update);
    }

    list.addEventListener('click', (event) => {
      const card = event.target.closest('.card');
      if (!card) return;
      lastCard = card;
      card.style.viewTransitionName = 'hero';
      const transition = swap(() => {
        card.style.viewTransitionName = '';
        heading.textContent = card.dataset.title;
        heading.style.viewTransitionName = 'hero';
        list.hidden = true;
        detail.hidden = false;
        heading.focus();
      });
      transition?.ready.catch(() => {}); // a newer transition skips this one; the DOM update still ran
    });

    document.getElementById('back').addEventListener('click', () => {
      const transition = swap(() => {
        heading.style.viewTransitionName = '';
        if (lastCard) lastCard.style.viewTransitionName = 'hero';
        list.hidden = false;
        detail.hidden = true;
        lastCard?.focus();
      });
      const done = transition ? transition.finished : Promise.resolve();
      done.finally(() => { if (lastCard) lastCard.style.viewTransitionName = ''; });
    });
  </script>
</body>
</html>
```

With many similar items, give each its own name plus a shared `view-transition-class`, then style `::view-transition-group(.card)` once.

## Reduced-motion path

`swap()` skips the transition when reduced motion is requested, so the view changes instantly. If you prefer a plain cross-fade for those visitors, keep the transition and set the group animations to `animation: none` inside `@media (prefers-reduced-motion: reduce)`.

## Verification checklist

- [ ] In a browser without `startViewTransition` the views still swap.
- [ ] Reduced motion swaps instantly.
- [ ] Focus lands on the new heading and returns to the originating card on Back.
- [ ] No console error about a duplicate `view-transition-name`; a duplicate skips the whole transition.

## Upstream references

web-features ids `view-transitions`, `view-transition-class`; MDN paths `Web/API/View_Transition_API` and `Web/CSS/view-transition-name`.
