---
title: "Recipe: command palette with shadcn and cmdk"
kind: recipe
summary: "A Ctrl or Cmd K palette built from the shadcn command components and cmdk, with a visible trigger, keyword search, empty state and reduced motion."
source_ids: [shadcn-ui, cmdk]
pattern_ids: [shadcn-command-palette]
updated: "2026-12-24"
---

# Recipe: command palette

## Goal

Reach any action by typing, without hiding it from people who do not know the shortcut.

## When to use, and when not

Apps with many actions or destinations. Not as the only navigation.

## Prerequisites

shadcn `command` component (`npx shadcn@latest add command`), `cmdk` 1.1.1 (`cmdk:cmdk/package.json`), React 19.

## Steps

```tsx
'use client'
import { useEffect, useRef, useState, type RefObject } from 'react'
import { useCommandState } from 'cmdk'
import {
  Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList,
} from '@/components/ui/command'

type Action = { id: string; label: string; keywords?: string[]; run: () => void }
type Next = { opener: HTMLElement | null; action: (() => void) | null }

// cmdk's empty state is not a live region, so announce the result count.
function ResultStatus() {
  const count = useCommandState((state) => state.filtered.count)
  return <p role="status" className="sr-only">{count === 0 ? 'No matching actions.' : `${count} actions`}</p>
}

// Lives inside the dialog. Once the dialog content has left the page it returns focus (a Radix dialog
// without a trigger element drops it on <body>) and then runs the chosen action.
function AfterDialog({ next }: { next: RefObject<Next> }) {
  const marker = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const node = marker.current
    return () => {
      setTimeout(() => {
        if (node?.isConnected) return // still open: Strict Mode runs effects twice
        const { opener, action } = next.current
        next.current.action = null
        if (document.activeElement === document.body && opener?.isConnected) opener.focus()
        action?.()
      })
    }
  }, [next])
  return <span ref={marker} hidden />
}

export function CommandMenu({ actions }: { actions: Action[] }) {
  const [open, setOpen] = useState(false)
  const next = useRef<Next>({ opener: null, action: null })
  const show = (opener: HTMLElement | null) => {
    next.current = { opener, action: null }
    setOpen(true)
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.isComposing || event.altKey || event.shiftKey) return
      if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== 'k') return
      if (!open && event.defaultPrevented) return // an editor on the page already used the shortcut
      event.preventDefault()
      if (event.repeat) return
      if (open) setOpen(false)
      else show(document.activeElement as HTMLElement | null)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open])

  return (
    <>
      <button type="button" onClick={(event) => show(event.currentTarget)} aria-keyshortcuts="Meta+K Control+K">
        Search actions <kbd>Ctrl K</kbd>
      </button>
      <CommandDialog open={open} onOpenChange={setOpen} title="Actions" description="Type to filter, Enter to run.">
        <Command>
          <CommandInput placeholder="Type an action" />
          <CommandList>
            <CommandEmpty>No matching actions.</CommandEmpty>
            <CommandGroup heading="Go to">
              {actions.map((action) => (
                <CommandItem
                  key={action.id}
                  value={action.label}
                  keywords={action.keywords}
                  onSelect={() => { next.current.action = action.run; setOpen(false) }}
                >
                  {action.label}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
          <ResultStatus />
        </Command>
        <AfterDialog next={next} />
      </CommandDialog>
    </>
  )
}
```

`value` must be unique. For server results set `shouldFilter={false}` on `Command` and pass the fetched items.

The action runs just after the dialog has closed, not inside the key press. A call that a browser only allows
during the key press itself (clipboard writes can be one) belongs directly in `onSelect`.

The code above puts `Command` inside `CommandDialog`, which matches the Base UI variant in the upstream reference. If
your copy of `CommandDialog` already renders a `Command` around its children, remove the inner one.

## Reduced motion

```css
@media (prefers-reduced-motion: reduce) {
  [data-slot="dialog-overlay"], [data-slot="dialog-content"] { animation: none !important; transition: none !important; }
}
```

## Verification checklist

Run on 2026-12-25 in headless Chromium 159 with `cmdk` 1.1.1 and React 19.3 (Strict Mode), against small stand-ins for
the shadcn `command` parts over `@radix-ui/react-dialog` 1.3.6 and over `@base-ui/react` 1. The shadcn files and CLI
were not run.

- [ ] Opens from button and shortcut; Escape and the shortcut close it and focus returns to where it was (run with both
      dialog primitives).
- [ ] Arrow keys and Enter work, and an action that moves focus keeps it there (run).
- [ ] The empty state and result count are written to a `role="status"` element (run; not tried with a screen reader).
- [ ] With reduced motion, also switched on while the page is open, the dialog has no animation (run with stand-in
      animations).
- [ ] The shortcut does not steal a browser or editor binding your users need. Ctrl or Cmd K can be a browser shortcut,
      and this code takes it unless the focused element calls `preventDefault` first.

## Upstream references

`cmdk:cmdk/src/index.tsx`, `shadcn-ui:apps/v4/registry/bases/base/ui/command.tsx`.

## Licence notes

cmdk and shadcn are MIT. The code above is original and uses their public components.
