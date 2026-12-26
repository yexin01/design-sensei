---
title: "Recipe: card to dialog morph with native focus handling"
kind: recipe
summary: "Morph a card into a modal using a native dialog and the View Transitions API, so focus containment, Escape and the accessible name come from the platform, with a no-motion path."
source_ids: [motion-primitives]
pattern_ids: [primitives-morphing-dialog]
updated: "2026-12-25"
---

# Recipe: card to dialog morph

## Goal

The morphing-card effect without the accessibility gaps of a hand-rolled modal (see
`knowledge/components/motion-primitives.md`).

## When to use, and when not

Gallery and quick-view cards. For forms, use an ordinary dialog.

## Prerequisites

No library. Browsers without `startViewTransition` open the dialog without the morph.

## Steps

```html
<button type="button" id="card">Lisbon guide</button>
<dialog id="detail" aria-labelledby="detail-title">
  <form method="dialog"><button>Close</button></form>
  <h2 id="detail-title">Lisbon guide</h2>
  <p>Three days on foot.</p>
</dialog>
```

```ts
const card = document.querySelector<HTMLButtonElement>('#card')!
const dialog = document.querySelector<HTMLDialogElement>('#detail')!
const reduce = window.matchMedia('(prefers-reduced-motion: reduce)')

function morph(from: HTMLElement, to: HTMLElement, update: () => void) {
  if (reduce.matches || !document.startViewTransition) return update()
  from.style.viewTransitionName = 'card-detail'
  const transition = document.startViewTransition(() => {
    from.style.viewTransitionName = ''
    to.style.viewTransitionName = 'card-detail'
    update()
  })
  transition.finished.finally(() => { to.style.viewTransitionName = '' })
}

// Not named open and close: in a plain script those collide with window.open and window.close.
const openDetail = () => morph(card, dialog, () => dialog.showModal())
const closeDetail = () => morph(dialog, card, () => dialog.close())

card.addEventListener('click', openDetail)
dialog.addEventListener('cancel', (event) => { event.preventDefault(); closeDetail() })
dialog.querySelector('form')!.addEventListener('submit', (event) => { event.preventDefault(); closeDetail() })
```

```css
/* the transparent border becomes the dialog's edge in forced colours */
dialog { border: 1px solid transparent; border-radius: 1rem; padding: 1.5rem; max-width: min(32rem, calc(100vw - 2rem)); }
dialog::backdrop { background: rgb(0 0 0 / 0.5); }
```

## Reduced motion

The dialog opens and closes immediately; behaviour is otherwise identical.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 on 2026-12-25.

- [ ] The background is not reachable while open; Escape closes; focus returns to the card (run).
- [ ] The dialog is exposed with its title as its name (run); that a screen reader announces it: not verified.
- [ ] In a browser without view transitions everything still works (run by removing `startViewTransition`; Safari and
      Firefox were not run).

## Upstream references

The effect and its limits: `motion-primitives:components/core/morphing-dialog.tsx`.

## Licence notes

The code above is original and uses only web platform APIs.
