---
title: "Recipe: Base UI bottom sheet with snap points"
kind: recipe
summary: "A swipeable Base UI drawer with a peek snap point and full height, styled with the swipe CSS variables, with a close button and a reduced-motion version."
source_ids: [base-ui]
pattern_ids: [base-swipe-drawer]
updated: "2026-12-25"
---

# Recipe: Base UI bottom sheet with snap points

## Goal

A sheet that opens at a small height, drags to full height and closes with a swipe.

## When to use, and when not

Mobile filters, map details, secondary actions. On wide screens prefer a side panel or dialog.

## Prerequisites

`@base-ui/react` 1.10.0.

## Steps

```tsx
'use client'
import { useState } from 'react'
import { Drawer } from '@base-ui/react/drawer'

const snapPoints = ['12rem', 1] // 1 means full viewport height

export function FilterSheet({ children }: { children: React.ReactNode }) {
  const [snap, setSnap] = useState<Drawer.Root.SnapPoint | null>(snapPoints[0])

  return (
    <Drawer.Root snapPoints={snapPoints} snapPoint={snap} onSnapPointChange={setSnap}>
      <Drawer.Trigger>Filters</Drawer.Trigger>
      <Drawer.Portal>
        <Drawer.Backdrop className="sheet-backdrop" />
        <Drawer.Viewport className="sheet-viewport">
          <Drawer.Popup className="sheet">
            <div className="sheet-handle" aria-hidden="true" />
            <Drawer.Title>Filters</Drawer.Title>
            <Drawer.Content className="sheet-content">{children}</Drawer.Content>
            <Drawer.Close>Done</Drawer.Close>
          </Drawer.Popup>
        </Drawer.Viewport>
      </Drawer.Portal>
    </Drawer.Root>
  )
}
```

```css
.sheet-backdrop {
  position: fixed; inset: 0; background: rgb(0 0 0 / 0.4);
  opacity: calc(1 - var(--drawer-swipe-progress)); transition: opacity 450ms;
}
.sheet-viewport { position: fixed; inset: 0; display: flex; align-items: flex-end; touch-action: none; }
.sheet {
  box-sizing: border-box;                 /* without this the padding adds to max-height and the snap points break */
  display: flex; flex-direction: column;
  width: 100%; max-height: calc(100dvh - 1rem); padding: 1rem;
  background: Canvas; color: CanvasText; border-radius: 1rem 1rem 0 0;
  border: 1px solid transparent;          /* the sheet's edge in forced colours */
  padding-bottom: max(1rem, calc(var(--drawer-snap-point-offset) + var(--drawer-swipe-movement-y)));
  transform: translateY(calc(var(--drawer-snap-point-offset) + var(--drawer-swipe-movement-y)));
  transition: transform 450ms cubic-bezier(0.32, 0.72, 0, 1);
}
.sheet[data-swiping], .sheet-backdrop[data-swiping] { transition-duration: 0ms; }
.sheet[data-starting-style], .sheet[data-ending-style] { transform: translateY(100%); }
.sheet-backdrop[data-starting-style], .sheet-backdrop[data-ending-style] { opacity: 0; }
.sheet[data-ending-style], .sheet-backdrop[data-ending-style] {
  transition-duration: calc(var(--drawer-swipe-strength) * 400ms);
}
.sheet-content { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; touch-action: auto; }
.sheet-handle { flex-shrink: 0; width: 3rem; height: 0.25rem; margin: 0 auto 0.75rem; border-radius: 1rem; background: currentColor; opacity: 0.3; }
@media (prefers-reduced-motion: reduce) {
  .sheet, .sheet[data-ending-style] { transition-duration: 1ms; }  /* the second selector beats the exit rule above */
}
```

`Drawer.Content` is the only scrolling part; the title and "Done" stay outside it so they remain visible at every snap point.
The viewport sets `touch-action: none` for the swipe, so the content sets `auto` again to stay scrollable by touch. For forms
wrap the sheet in `Drawer.VirtualKeyboardProvider`.

## Reduced motion

The sheet appears, snaps and closes without sliding; dragging still follows the finger.

## Verification checklist

- [ ] Swipe down closes; swipe up reaches full height.
- [ ] Keyboard users can open, tab through and close it without swiping.
- [ ] With more content than fits (try 60 rows), the sheet opens at the peek height, the list scrolls inside it and "Done"
      stays on screen.

## Upstream references

`base-ui:docs/src/app/(docs)/react/components/drawer/page.mdx`,
`base-ui:packages/react/src/drawer/root/DrawerRoot.tsx`; the flex layout follows
`base-ui:docs/src/app/(docs)/react/components/drawer/demos/snap-points/tailwind/index.tsx`.

## Licence notes

Base UI is MIT. The code above is original.
