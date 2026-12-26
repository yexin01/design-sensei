---
title: "Recipe: sliding tab indicator and exit transitions (Motion)"
kind: recipe
summary: "Accessible React tabs whose highlight slides with layoutId and whose panel cross-fades with AnimatePresence, with keyboard support and a reduced-motion setting at the root."
source_ids: [motion]
pattern_ids: [motion-presence-exit, motion-shared-layout-indicator, motion-reduced-motion-policy]
updated: "2026-12-25"
---

# Recipe: sliding tab indicator and exit transitions

## Goal

A tab bar where one highlight slides under whichever tab is chosen while panels swap with a short fade.

## When to use, and when not

Use it for a few peer views. Do not use tabs for sequential steps or for content people need to compare side by side. A
plain CSS highlight is enough if the movement adds nothing.

## Prerequisites

`motion` 15.0.3 (`motion:packages/motion/package.json`) with React 18 or 19.

## Steps

1. Install: `npm install motion`.
2. Component:

```tsx
'use client'
import { useId, useState, useSyncExternalStore, type KeyboardEvent } from 'react'
import { AnimatePresence, LayoutGroup, MotionConfig, motion } from 'motion/react'

const tabs = [
  { id: 'overview', label: 'Overview', body: 'Usage at a glance.' },
  { id: 'activity', label: 'Activity', body: 'Recent events.' },
  { id: 'billing', label: 'Billing', body: 'Plan and invoices.' },
]

const REDUCED = '(prefers-reduced-motion: reduce)'

// Follows live changes. MotionConfig reducedMotion="user" reaches an element only when it mounts.
function useReducedMotion() {
  return useSyncExternalStore(
    (onChange) => {
      const query = window.matchMedia(REDUCED)
      query.addEventListener('change', onChange)
      return () => query.removeEventListener('change', onChange)
    },
    () => window.matchMedia(REDUCED).matches,
    () => false,
  )
}

export function ProjectTabs() {
  const shift = useReducedMotion() ? 0 : 8
  const [active, setActive] = useState(tabs[0].id)
  const base = useId()
  const current = tabs.find((t) => t.id === active)!

  function onKeyDown(event: KeyboardEvent) {
    const i = tabs.findIndex((t) => t.id === active)
    const step = getComputedStyle(event.currentTarget).direction === 'rtl' ? -1 : 1 // arrows follow what is seen
    const keys: Record<string, number> = { ArrowRight: i + step, ArrowLeft: i - step, Home: 0, End: tabs.length - 1 }
    if (!(event.key in keys)) return
    event.preventDefault()
    const next = tabs[(keys[event.key] + tabs.length) % tabs.length]
    setActive(next.id)
    document.getElementById(`${base}-tab-${next.id}`)?.focus()
  }

  return (
    <MotionConfig reducedMotion="user" transition={{ type: 'spring', visualDuration: 0.25, bounce: 0.15 }}>
      <LayoutGroup id={base}>
        <div role="tablist" aria-label="Project views" className="tabs" onKeyDown={onKeyDown}>
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              id={`${base}-tab-${tab.id}`}
              aria-selected={tab.id === active}
              aria-controls={`${base}-panel`}
              tabIndex={tab.id === active ? 0 : -1}
              className="tab"
              onClick={() => setActive(tab.id)}
            >
              {tab.id === active && <motion.span layoutId="indicator" className="indicator" aria-hidden="true" />}
              <span className="tab-label">{tab.label}</span>
            </button>
          ))}
        </div>
      </LayoutGroup>
      <div role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-tab-${active}`} className="panel">
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.p
            key={current.id}
            initial={{ opacity: 0, y: shift }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -shift }}
          >
            {current.body}
          </motion.p>
        </AnimatePresence>
      </div>
    </MotionConfig>
  )
}
```

3. Styles:

```css
.tab { position: relative; padding: 0.5rem 1rem; border: 0; border-radius: 0.5rem; background: none; }
.indicator { position: absolute; inset: 0; border-radius: inherit; background: color-mix(in oklab, currentColor 12%, transparent); }
.tab-label { position: relative; }
.panel { position: relative; }  /* popLayout places the leaving element against this box */
/* forced colours drop the tint, so the highlight needs a border */
@media (forced-colors: active) { .indicator { border: 2px solid Highlight; } }
```

## Reduced motion

`reducedMotion="user"` makes the indicator jump while opacity still fades; without it Motion animates regardless of the
OS setting. It reaches an element only when that element mounts, so the panel offset comes from a live media query.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 with `motion` 15.0.3 and React 19.3 (Strict Mode) on
2026-12-25.

- [ ] Selection and focus follow the arrow, Home and End keys, also right to left; Tab reaches only the selected one (run).
- [ ] With forced colours the selected tab is still marked (run, emulated).
- [ ] With reduced motion, also switched on while the page is open, nothing slides (run).
- [ ] Two instances on one page keep separate indicators (the `LayoutGroup` id) (run).
- [ ] The panel height change does not move content the user is reading. The code does not fix the height: a taller
      panel pushes what follows, so set a `min-height` if that matters (not verified).

## Upstream references

`motion:packages/framer-motion/src/components/AnimatePresence/types.ts`,
`motion:packages/framer-motion/src/components/LayoutGroup/index.tsx`,
`motion:packages/framer-motion/src/context/MotionConfigContext.tsx`.

## Licence notes

`motion` is MIT; install it from npm. The code above is original.
