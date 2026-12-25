---
title: "Recipe: accessible toast feedback (Base UI or Sonner)"
kind: recipe
summary: "Save, undo and failure feedback with Base UI's toast manager or Sonner, with errors also shown inline, longer lifetimes for actions and reduced motion."
source_ids: [base-ui, sonner]
pattern_ids: [base-stacked-toasts, sonner-toast-feedback]
updated: "2026-12-24"
---

# Recipe: accessible toast feedback

## Goal

Confirm background actions without stealing focus, and never lose an error.

## When to use, and when not

Confirmations and undo. Errors the user must fix belong next to the control; decisions belong in a dialog.

## Prerequisites

`@base-ui/react` 1.10.0, or `sonner` 2.0.8 (React 18 or 19).

## Steps (Base UI)

```tsx
'use client'
import { Toast } from '@base-ui/react/toast'

export const toasts = Toast.createToastManager()

export function ToastHost({ children }: { children: React.ReactNode }) {
  return (
    <Toast.Provider toastManager={toasts}>
      {children}
      <Toast.Portal>
        <Toast.Viewport className="toast-viewport">
          <ToastList />
        </Toast.Viewport>
      </Toast.Portal>
    </Toast.Provider>
  )
}

function ToastList() {
  const { toasts: items } = Toast.useToastManager()
  return items.map((toast) => (
    <Toast.Root key={toast.id} toast={toast} className="toast">
      <Toast.Content>
        <Toast.Title />
        <Toast.Description />
        <Toast.Action />
        <Toast.Close aria-label="Dismiss">x</Toast.Close>
      </Toast.Content>
    </Toast.Root>
  ))
}

export function archiveWithUndo(archive: () => void, restore: () => void) {
  archive()
  let undone = false  // the toast stays clickable while it animates out
  const id = toasts.add({
    title: 'Project archived',
    timeout: 10000,
    actionProps: {
      children: 'Undo',
      onClick: () => {
        if (undone) return
        undone = true
        restore()
        toasts.close(id)  // Base UI does not close the toast on its action
      },
    },
  })
}
```

```css
.toast-viewport { position: fixed; right: 1rem; bottom: 1rem; width: min(20rem, calc(100vw - 2rem)); display: grid; gap: 0.5rem; }
.toast { padding: 0.75rem 1rem; border-radius: 0.5rem; background: Canvas; color: CanvasText; border: 1px solid; transition: opacity 150ms, translate 150ms; }
.toast[data-starting-style], .toast[data-ending-style] { opacity: 0; translate: 0 0.5rem; }
@media (prefers-reduced-motion: reduce) {
  .toast { transition: opacity 100ms; }
  .toast[data-starting-style], .toast[data-ending-style] { translate: none; }
}
```

## Steps (Sonner)

```tsx
import { Toaster, toast } from 'sonner'

// once, near the root
<Toaster closeButton />

toast('Project archived', { duration: 10000, action: { label: 'Undo', onClick: restore } })
toast.promise(save(), { loading: 'Saving', success: 'Saved', error: 'Could not save' })
```

## Reduced motion

The Base UI CSS above keeps only opacity; Sonner removes its own transitions under the media query.

## Verification checklist

- [ ] The message is announced; F6 (Base UI) or Alt+T (Sonner) reaches the toast.
- [ ] Hover or focus pauses the timer.
- [ ] "Undo" runs once, also on a double click, and the toast closes.
- [ ] A failed save is also visible next to the form.

## Upstream references

`base-ui:packages/react/src/toast/viewport/ToastViewport.tsx`, `base-ui:packages/react/src/toast/useToastManager.ts`,
`sonner:src/index.tsx`.

## Licence notes

Both libraries are MIT. The code above is original.
