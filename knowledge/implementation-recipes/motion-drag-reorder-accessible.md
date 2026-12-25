---
title: "Recipe: accessible drag to reorder (Motion Reorder)"
kind: recipe
summary: "A reorderable list using Motion Reorder with a drag handle, built-in keyboard grab and move, move up and down buttons, spoken position changes and reduced motion."
source_ids: [motion]
pattern_ids: [motion-drag-reorder]
updated: "2026-12-24"
---

# Recipe: accessible drag to reorder

## Goal

Users reorder a short list by dragging, by keyboard, or with buttons, and hear where the item went.

## When to use, and when not

Short lists (tens of items) where order is meaningful. For hundreds of rows use a position field or move-to-top actions.

## Prerequisites

`motion` 15.0.3; keyboard support in `Reorder` exists from 14.6.0.

## Steps

```tsx
'use client'
import { useState } from 'react'
import { MotionConfig, Reorder, useDragControls } from 'motion/react'

type Task = { id: string; label: string }

export function TaskOrder({ initial }: { initial: Task[] }) {
  const [tasks, setTasks] = useState(initial)
  const [message, setMessage] = useState('')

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
    <MotionConfig reducedMotion="user">
      <p id="reorder-help" className="sr-only">
        Press Space to pick up an item, arrow keys to move it, Space to drop, Escape to cancel.
      </p>
      <Reorder.Group axis="y" values={tasks} onReorder={commit}>
        {tasks.map((task, index) => (
          <Row key={task.id} task={task} first={index === 0} last={index === tasks.length - 1} step={step} />
        ))}
      </Reorder.Group>
      <p aria-live="polite" className="sr-only">{message}</p>
    </MotionConfig>
  )
}

function Row({ task, first, last, step }: { task: Task; first: boolean; last: boolean; step: (t: Task, d: number) => void }) {
  const controls = useDragControls()
  return (
    <Reorder.Item value={task} dragListener={false} dragControls={controls} aria-describedby="reorder-help">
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

`reducedMotion="user"` removes the sliding of other items; the order still changes. The buttons never need motion. Rows read
the setting when they mount; for a change on an open page see [live version](reduced-motion-paths-for-library-effects.md).

## Verification checklist

- [ ] Keyboard only: focus a row, Space, arrows, Space; Escape restores.
- [ ] A screen reader speaks the new position.
- [ ] Touch: dragging the handle does not scroll the page; the rest of the row still scrolls.
- [ ] Persist the order only after drop if each change calls a server.

## Upstream references

`motion:packages/framer-motion/src/components/Reorder/Group.tsx`,
`motion:packages/framer-motion/src/components/Reorder/Item.tsx`.

## Licence notes

`motion` is MIT. The code above is original.
