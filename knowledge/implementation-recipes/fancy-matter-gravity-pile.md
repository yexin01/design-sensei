---
title: "Matter.js gravity pile for DOM chips"
kind: recipe
summary: "Make DOM labels fall and pile up under Matter.js while the DOM stays the visual layer: static layout without JavaScript or under reduced motion, physics only while visible, cached sizes, and full teardown of engine, runner, frames and observers. Original code inspired by Fancy's Gravity component."
source_ids: [fancy]
pattern_ids: [fancy-matter-gravity]
updated: "2026-12-25"
---

# Matter.js gravity pile for DOM chips

## Goal

A box of short labels (tags, skills, tech names) renders as a normal wrapped list. When the box scrolls into view the labels fall, collide and settle at the bottom. Resizing the window rebuilds the world.

## When to use

- Playful footers and "stack" sections with up to a few dozen short labels.
- Do not use it for essential navigation, long text or large element counts: every body costs physics time and the labels move until they settle.
- Reduced-motion visitors, visitors without JavaScript and crawlers get the static list, so that list must make sense on its own.

## Where the idea comes from

Inspired by `fancy:src/fancy/components/physics/gravity.tsx` and its docs `fancy:src/content/docs/components/physics/gravity.mdx`. **The code below is original glue code written for Design Sensei and is not copied from Fancy.**

What upstream does, as read in the source: it wraps children in a Matter.js world, creates rectangle, circle or SVG-path bodies, runs a Matter `Runner` plus Matter's own canvas renderer (transparent unless `debug`) and a separate `requestAnimationFrame` loop that writes a `transform` per body, and supports dragging through a mouse constraint. It rebuilds the world on resize (`resetOnResize`, debounced 500 ms).

Differences in this recipe: rectangle bodies only, no canvas renderer and no dragging, sizes cached once instead of read per frame, physics runs only while the box is on screen, the static flow layout is the fallback, and every observer, frame and body is removed on teardown.

## Prerequisites

- `matter-js` and `@types/matter-js`. Fancy pins `matter-js` ^0.20.0 and `@types/matter-js` ^0.19.7 (`fancy:package.json`). No animation library is needed. The class names are Tailwind's.
- Every Matter call used here (`Engine.create`, `Bodies.rectangle`, `World.add`, `Runner.create`, `Runner.run`, `Runner.stop`, `World.clear`, `Engine.clear`) also appears in `gravity.tsx`, so it is known to exist in the pinned version. Check Matter's own docs for newer replacements before upgrading.
- Status: the component below passes a strict TypeScript 5.9 check against `@types/matter-js` 0.19.8, and was run with
  `matter-js` 0.20.0, React 19.3 (Strict Mode) and Tailwind 4.3 in headless Chromium 159 on 2026-12-25. Not run in
  Safari, Firefox or on a phone.

## Steps

1. Install `matter-js` and `@types/matter-js`.
2. Add the component, for example as `gravity-pile.tsx`:

```tsx
"use client"

import { useEffect, useRef, useState, useSyncExternalStore, type RefObject } from "react"
import { Bodies, Engine, Runner, World } from "matter-js"

const REDUCED = "(prefers-reduced-motion: reduce)"

function subscribeReduced(onChange: () => void) {
  const query = window.matchMedia(REDUCED)
  query.addEventListener("change", onChange)
  return () => query.removeEventListener("change", onChange)
}

// Follows live changes. Motion's useReducedMotion() reads the preference once, when the component mounts.
function useReducedMotion() {
  return useSyncExternalStore(subscribeReduced, () => window.matchMedia(REDUCED).matches, () => false)
}

// Re-read the width only after resizing has settled (matches the "reset on resize" idea).
// Height is not watched: the component pins it while the physics runs.
function useSettledWidth(ref: RefObject<HTMLElement | null>, delay = 250) {
  const [width, setWidth] = useState(0)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    let timer: ReturnType<typeof setTimeout> | undefined

    const read = () => setWidth(el.clientWidth)

    read()
    const observer = new ResizeObserver(() => {
      clearTimeout(timer)
      timer = setTimeout(read, delay)
    })
    observer.observe(el)

    return () => {
      clearTimeout(timer)
      observer.disconnect()
    }
  }, [ref, delay])

  return width
}

type GravityPileProps = {
  items: string[]
  /** Give the container a minimum height, for example "min-h-[420px]", so that long lists can grow. */
  className?: string
  itemClassName?: string
  gravityY?: number
}

export function GravityPile({ items, className, itemClassName, gravityY = 1 }: GravityPileProps) {
  const hostRef = useRef<HTMLDivElement>(null)
  const itemRefs = useRef<(HTMLSpanElement | null)[]>([])
  const reduced = useReducedMotion()
  const width = useSettledWidth(hostRef)
  // The labels themselves, not their number: new labels are new spans, which need new bodies. A string, so that
  // an array literal with the same content does not restart the pile.
  const labels = JSON.stringify(items)

  useEffect(() => {
    const host = hostRef.current
    if (!host || reduced || width === 0) return

    let cancelled = false
    let teardown = () => {}

    const build = () => {
      const els = itemRefs.current
        .slice(0, items.length)
        .filter((el): el is HTMLSpanElement => el !== null)
      const height = host.clientHeight
      if (els.length === 0 || height === 0) return () => {}

      // 1. Read the static flow layout once. Sizes are cached, so no layout reads happen per frame.
      const rects = els.map((el) => ({
        x: el.offsetLeft,
        y: el.offsetTop,
        w: el.offsetWidth + 1, // offsetWidth is rounded; half a pixel short would break the last letter onto a new line
        h: el.offsetHeight,
      }))

      // 2. Build the physics world from those rectangles plus a floor and two side walls.
      const engine = Engine.create()
      engine.gravity.y = gravityY

      const bodies = rects.map((r) =>
        Bodies.rectangle(r.x + r.w / 2, r.y + r.h / 2, r.w, r.h, {
          restitution: 0.25,
          friction: 0.6,
          angle: (Math.random() - 0.5) * 0.3,
        })
      )
      const inner = host.clientWidth
      const wall = 60
      World.add(engine.world, [
        ...bodies,
        Bodies.rectangle(inner / 2, height + wall / 2, inner * 2, wall, { isStatic: true }),
        Bodies.rectangle(-wall / 2, height / 2, wall, height * 2, { isStatic: true }),
        Bodies.rectangle(inner + wall / 2, height / 2, wall, height * 2, { isStatic: true }),
      ])

      // 3. Take the elements out of flow and keep them in sync with the bodies. Pin the box height
      // (it would collapse to its minimum) and each size (a wrapped label would re-wrap).
      host.style.height = `${host.offsetHeight}px`
      els.forEach((el, i) => {
        el.style.boxSizing = "border-box"
        el.style.width = `${rects[i].w}px`
        el.style.height = `${rects[i].h}px`
        el.style.position = "absolute"
        el.style.left = "0"
        el.style.top = "0"
        el.style.willChange = "transform"
      })

      const draw = () => {
        bodies.forEach((body, i) => {
          const { w, h } = rects[i]
          els[i].style.transform = `translate(${body.position.x - w / 2}px, ${
            body.position.y - h / 2
          }px) rotate(${body.angle}rad)`
        })
      }
      draw() // same task as the style changes above, so there is no visible jump

      const runner = Runner.create()
      let frame = 0
      let running = false
      const loop = () => {
        draw()
        frame = requestAnimationFrame(loop)
      }
      const play = () => {
        if (running) return // Runner.run starts a new loop each call, so never call it twice
        running = true
        Runner.run(runner, engine)
        frame = requestAnimationFrame(loop)
      }
      const pause = () => {
        if (!running) return
        running = false
        Runner.stop(runner)
        cancelAnimationFrame(frame)
        frame = 0
      }

      // Run only while the container is on screen; the pile starts to fall when it scrolls into view.
      const observer = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) play()
        else pause()
      })
      observer.observe(host)

      return () => {
        observer.disconnect()
        pause()
        World.clear(engine.world, false)
        Engine.clear(engine)
        host.style.height = ""
        els.forEach((el) => {
          el.style.boxSizing = ""
          el.style.width = ""
          el.style.height = ""
          el.style.position = ""
          el.style.left = ""
          el.style.top = ""
          el.style.transform = ""
          el.style.willChange = ""
        })
      }
    }

    // Measure after web fonts have loaded, or the bodies get the fallback font's sizes.
    document.fonts.ready.then(() => {
      if (!cancelled) teardown = build()
    })

    return () => {
      cancelled = true
      teardown()
    }
  }, [labels, items.length, reduced, width, gravityY])

  return (
    <div
      ref={hostRef}
      className={["relative flex flex-wrap content-start gap-2 overflow-hidden", className]
        .filter(Boolean)
        .join(" ")}
    >
      {items.map((label, i) => (
        <span
          key={`${label}-${i}`}
          ref={(el) => {
            itemRefs.current[i] = el
          }}
          // a label wider than the box wraps instead of sticking through the walls
          className={["max-w-full [overflow-wrap:anywhere]", itemClassName].filter(Boolean).join(" ")}
        >
          {label}
        </span>
      ))}
    </div>
  )
}
```

3. Use it. The container needs a minimum height; use `min-h-*`, not `h-*`, so that a list that does not fit on a narrow
   screen makes the box taller instead of being cut off:

```tsx
<GravityPile
  items={["React", "Motion", "Matter", "Tailwind"]}
  className="min-h-[420px] rounded-3xl bg-neutral-100"
  itemClassName="rounded-full bg-black px-5 py-2 text-white"
/>
```

4. Tune `gravityY`, `restitution` (bounciness) and `friction` in the body options, and the wall thickness.

## How it works

1. The static flow layout is the baseline: the server renders it, visitors without JavaScript see it and reduced-motion users keep it.
2. In an effect, after `document.fonts.ready`, each item's rectangle is read once and turned into a body at the same position, plus a floor and two side walls sized from the container. Bodies start inside the box because the static layout fits it.
3. The box height and each item size are pinned, the items are taken out of flow and a frame loop writes `translate` and `rotate` from each body. Cached sizes mean no layout reads per frame.
4. An `IntersectionObserver` starts and stops the Matter runner and the frame loop together; a `running` flag prevents a second runner from starting.
5. A debounced `ResizeObserver` updates the width, which re-runs the effect and rebuilds the world, like upstream's reset on resize. So does a change to the labels, including a new set of the same size. Teardown stops everything, clears the world and engine and restores the inline styles.

## Verification checklist

Lines marked (run) behaved as written in the Chromium run above; repeat them in your app.

- Off screen no animation frames are requested; scrolled into view, the labels fall and settle at the bottom inside the
  box (run with 8 and 40 labels; in a pile of 80 one label sank up to 11 px into the floor).
- Scroll away: frame requests stop. Scroll back: they resume at the same rate, so one runner is active (run).
- Resize the window: the world rebuilds inside the new width, with no duplicated items (run, 1280 to 600 px).
- Replace the labels with others of the same count, and reorder them: the new spans fall and settle like the first
  ones; passing an equal array again does not restart the pile (run).
- Emulate `prefers-reduced-motion: reduce`, also with the page already open: the labels become a static list (run).
- Forty labels on a 390 px screen, and a single label wider than the box, stay visible: the box grows and the long label
  wraps (run).
- Unmount: no console errors and no frame loop left running (run).
- A web font that arrives late: the pile stays inside the box (run).
- Frame time with 40 or more labels on a mid-range phone (not verified).

## Pitfalls

- The component measures after `document.fonts.ready`. A font that starts loading later than that is not picked up until the next rebuild.
- Do not give the box a fixed height: labels that do not fit would be cut off, for everyone.
- Rectangle bodies approximate pill shapes, so small gaps appear at the corners.
- The frame loop keeps writing transforms while the box is visible, even after everything has settled. Consider pausing once bodies rest; Matter has a sleeping feature for that, which was not verified here.
- Dragging needs Matter's mouse constraint on a canvas, as upstream does. It is not included, and how Matter's mouse handling interacts with page scrolling was not verified.
- Resizing rebuilds the world, so the pile restarts from the top.

## Upstream references

- `fancy:src/fancy/components/physics/gravity.tsx`, `fancy:src/fancy/components/physics/cursor-attractor-and-gravity.tsx`, `fancy:src/content/docs/components/physics/gravity.mdx`.
- Observed there and worth avoiding: anonymous listeners and a Matter `beforeUpdate` handler that are not removed on teardown, an always-running frame loop, and `require("poly-decomp")` inside the component. See `knowledge/components/fancy.md`.

## Licence notes

The code on this page is original. Fancy is MIT (`fancy:LICENSE`, Copyright (c) 2024 Daniel Petho); keep its notice if you copy any Fancy file. Matter.js and its types have their own licences; check them before shipping.
