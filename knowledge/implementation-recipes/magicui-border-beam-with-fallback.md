---
title: "Recipe: Magic UI border beam with a static fallback"
kind: recipe
summary: "Add the Magic UI border beam through the shadcn registry to one highlighted card, keep a visible border when motion is reduced and mount the beam only near the viewport."
source_ids: [magicui]
pattern_ids: [magicui-border-beam]
updated: "2026-12-24"
---

# Recipe: border beam with a static fallback

## Goal

Draw the eye to one recommended card without making the page busy or losing the highlight for reduced-motion users.

## When to use, and when not

One element per view. Not on lists of cards, forms or data tables.

## Prerequisites

A shadcn project with Tailwind v4 and `motion`. In `components.json` add
`"registries": { "@magicui": "https://magicui.design/r/{name}.json" }`.

## Steps

1. Preview, then add: `npx shadcn@latest add @magicui/border-beam --dry-run`, then without the flag. Read the file.
2. Use it:

```tsx
'use client'
import { useRef } from 'react'
import { useInView } from 'motion/react'
import { BorderBeam } from '@/components/ui/border-beam'

export function RecommendedPlan({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const near = useInView(ref, { margin: '100px' })

  return (
    <div ref={ref} className="relative rounded-xl border-2 border-primary p-6">
      <p className="text-sm font-medium">Recommended</p>
      {children}
      {near && <BorderBeam size={60} duration={8} />}
    </div>
  )
}
```

## Reduced motion

The upstream element has `motion-reduce:hidden`; the solid primary border and the "Recommended" text remain, so the
meaning does not depend on the animation.

## Verification checklist

The wrapper in step 2 was run on 2026-12-25 in headless Chromium 159 with `motion` 12.43, React 19.3 and Tailwind 4.3
against a small stand-in for `BorderBeam` with the same two props. The Magic UI component itself and the `shadcn`
commands were not run.

- [ ] With reduced motion, also switched on while the page is open, the card keeps its solid border and label and the
      moving part is hidden (run with the stand-in; the upstream class is in the source).
- [ ] The beam unmounts when scrolled far away and mounts again on return (run).
- [ ] The card radius matches the beam (upstream uses `rounded-[inherit]`; check it on screen, not verified with the real
      component).

## Upstream references

`magicui:apps/www/registry/magicui/border-beam.tsx`, `magicui:skills/magic-ui/SKILL.md`.

## Licence notes

Magic UI is MIT: keep the notice with the copied component.
