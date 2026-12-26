---
title: "Recipe: CSS enter and exit transitions on a Base UI dialog"
kind: recipe
summary: "Animate a Base UI dialog with data-starting-style and data-ending-style only, with no animation library, keeping focus management and offering a reduced-motion version."
source_ids: [base-ui]
pattern_ids: [base-css-enter-exit]
updated: "2026-12-25"
---

# Recipe: CSS enter and exit on a Base UI dialog

## Goal

A dialog that fades and scales in and out, with focus trapping and Escape handled by Base UI.

## When to use, and when not

The default for popups. Use JavaScript animation only for spring physics or shared elements.

## Prerequisites

`@base-ui/react` 1.10.0 (`base-ui:packages/react/package.json`), React 17 or later.

## Steps

```tsx
'use client'
import { Dialog } from '@base-ui/react/dialog'

export function ArchiveDialog({ onConfirm }: { onConfirm: () => void }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="button">Archive project</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Backdrop className="backdrop" />
        <Dialog.Popup className="popup">
          <Dialog.Title>Archive this project?</Dialog.Title>
          <Dialog.Description>Members keep read access. You can restore it later.</Dialog.Description>
          <Dialog.Close className="button">Cancel</Dialog.Close>
          <Dialog.Close className="button" onClick={onConfirm}>Archive</Dialog.Close>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
```

```css
.backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.4); transition: opacity 150ms; }
.popup {
  position: fixed; top: 50%; left: 50%; translate: -50% -50%;
  box-sizing: border-box; width: min(28rem, calc(100vw - 2rem)); max-height: calc(100dvh - 2rem); overflow: auto;
  padding: 1.5rem; border-radius: 0.75rem; background: Canvas; color: CanvasText;
  border: 1px solid transparent; /* the popup's edge in forced colours */
  transition: opacity 150ms ease, scale 150ms ease;
}
.backdrop[data-starting-style], .backdrop[data-ending-style],
.popup[data-starting-style], .popup[data-ending-style] { opacity: 0; }
.popup[data-starting-style], .popup[data-ending-style] { scale: 0.96; }
/* Let a click reach the page while the dialog fades out, so it can be reopened at once. */
.backdrop[data-ending-style], .popup[data-ending-style] { pointer-events: none; }

@media (prefers-reduced-motion: reduce) {
  .popup { transition: opacity 100ms linear; }
  .popup[data-starting-style], .popup[data-ending-style] { scale: 1; }
}
```

The separate `translate` and `scale` properties keep the centring offset out of the transition.

## Reduced motion

Only opacity changes. Base UI still waits for that transition before unmounting.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 with `@base-ui/react` 1.10.0 and React 19.3 (Strict
Mode) on 2026-12-25.

- [ ] Focus moves into the dialog and returns to the trigger (run).
- [ ] Escape and backdrop click close it, and the exit transition is visible (run).
- [ ] Clicking the trigger again during the exit reverses smoothly (run).
- [ ] A 320 px wide, short screen: the popup stays inside it and scrolls if its copy is long (run).

## Upstream references

`base-ui:docs/src/app/(docs)/react/handbook/animation/page.mdx`,
`base-ui:packages/react/src/internals/useTransitionStatus.ts`.

## Licence notes

Base UI is MIT. The code above is original.
