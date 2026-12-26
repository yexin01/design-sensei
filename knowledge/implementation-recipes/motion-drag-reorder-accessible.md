---
title: "Recipe: accessible drag to reorder (Motion Reorder)"
kind: recipe
summary: "A reorderable list using Motion Reorder with a drag handle, built-in keyboard grab and move, move up and down buttons, spoken position changes and reduced motion."
source_ids: [motion]
pattern_ids: [motion-drag-reorder]
updated: "2026-12-25"
---

# Recipe: accessible drag to reorder

## Goal

Users reorder a short list by dragging, by keyboard, or with buttons, and hear where the item went.

## When to use, and when not

Short lists (tens of items) where order is meaningful. For hundreds of rows use a position field or move-to-top actions.

## Prerequisites

`motion` 15.0.3; keyboard support in `Reorder` exists from 14.6.0. Do not use this code with older releases: with
12.43 `onReorder` receives no moved item and a drag throws (run).

## Steps

```tsx
'use client'
import { useId, useState, useSyncExternalStore } from 'react'
import { Reorder, useDragControls } from 'motion/react'

type Task = { id: string; label: string }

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

export function TaskOrder({ initial }: { initial: Task[] }) {
  const [tasks, setTasks] = useState(initial)
  const [message, setMessage] = useState('')
  const help = useId() // one per list, so two lists do not share an id

  function commit(next: Task[], moved: Task) {
    setTasks(next)
    setMessage(`${moved.label}, position ${next.indexOf(moved) + 1} of ${next.length}`)
  }

  function step(task: Task, delta: number) {
    const from = tasks.indexOf(task)
    if (from + delta < 0 || from + delta >= tasks.length) return
    const next = [...tasks]
    next.splice(from, 1)
    next.splice(from + delta, 0, task)
    commit(next, task)
  }

  return (
    <>
      <p id={help} className="sr-only">
        Press Space to pick up an item, arrow keys to move it, Space to drop, Escape to cancel.
      </p>
      <Reorder.Group axis="y" values={tasks} onReorder={commit}>
        {tasks.map((task, index) => (
          <Row key={task.id} task={task} help={help} first={index === 0} last={index === tasks.length - 1} step={step} />
        ))}
      </Reorder.Group>
      <p aria-live="polite" className="sr-only">{message}</p>
    </>
  )
}

type RowProps = { task: Task; help: string; first: boolean; last: boolean; step: (t: Task, d: number) => void }

function Row({ task, help, first, last, step }: RowProps) {
  const controls = useDragControls()
  const reduced = useReducedMotion()
  return (
    <Reorder.Item
      value={task}
      dragListener={false}
      dragControls={controls}
      transition={reduced ? { duration: 0 } : undefined}
      aria-describedby={help}
    >
      <span aria-hidden="true" style={{ touchAction: 'none', cursor: 'grab' }} onPointerDown={(e) => controls.start(e)}>
        ::
      </span>
      <span>{task.label}</span>
      <button type="button" aria-disabled={first} onClick={() => step(task, -1)} aria-label={`Move ${task.label} up`}>Up</button>
      <button type="button" aria-disabled={last} onClick={() => step(task, 1)} aria-label={`Move ${task.label} down`}>Down</button>
    </Reorder.Item>
  )
}
```

The edge buttons use `aria-disabled` so focus is not lost when an item reaches the end; style them as disabled. Define
`.sr-only` (visually hidden) in your CSS or use your utility. Keys pressed on the buttons do not grab the row:
the component ignores events from children.

## Reduced motion

A zero-length transition removes the sliding of other items, also when the setting changes while the page is open; the
order still changes. A dragged row still settles into place after you let go.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 with `motion` 15.0.3 and React 19.3 (Strict Mode) on
2026-12-25.

- [ ] Keyboard only: focus a row, Space, arrows, Space; Escape restores (run). The Up and Down buttons move the row and
      keep focus (run).
- [ ] The new position is written to the live region (run; not tried with a screen reader).
- [ ] Touch: dragging the handle does not scroll the page; the rest of the row still scrolls (run with emulated touch,
      not on a phone).
- [ ] With reduced motion, also switched on while the page is open, other rows do not slide (run).
- [ ] Persist the order only after drop if each change calls a server: `onReorder` also fires during a drag.

## Upstream references

`motion:packages/framer-motion/src/components/Reorder/Group.tsx`,
`motion:packages/framer-motion/src/components/Reorder/Item.tsx`.

## Licence notes

`motion` is MIT. The code above is original.
