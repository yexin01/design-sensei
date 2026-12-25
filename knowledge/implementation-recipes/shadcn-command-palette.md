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

shadcn `command` component (`npx shadcn@latest add command`), `cmdk` 1.1.1 (`cmdk:cmdk/package.json`).

## Steps

```tsx
'use client'
import { useEffect, useState } from 'react'
import {
  Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList,
} from '@/components/ui/command'

type Action = { id: string; label: string; keywords?: string[]; run: () => void }

export function CommandMenu({ actions }: { actions: Action[] }) {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.isComposing || !(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== 'k') return
      event.preventDefault()
      setOpen((value) => !value)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [])

  return (
    <>
      <button type="button" onClick={() => setOpen(true)} aria-keyshortcuts="Meta+K Control+K">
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
                  onSelect={() => { setOpen(false); action.run() }}
                >
                  {action.label}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>
      </CommandDialog>
    </>
  )
}
```

`value` must be unique. For server results set `shouldFilter={false}` on `Command` and pass the fetched items.

## Reduced motion

```css
@media (prefers-reduced-motion: reduce) {
  [data-slot="dialog-overlay"], [data-slot="dialog-content"] { animation: none !important; transition: none !important; }
}
```

## Verification checklist

- [ ] Opens from button and shortcut; Escape closes and focus returns.
- [ ] Arrow keys and Enter work; the empty state is announced.
- [ ] The shortcut does not steal a browser or editor binding your users need.

## Upstream references

`cmdk:cmdk/src/index.tsx`, `shadcn-ui:apps/v4/registry/bases/base/ui/command.tsx`.

## Licence notes

cmdk and shadcn are MIT. The code above is original and uses their public components.
