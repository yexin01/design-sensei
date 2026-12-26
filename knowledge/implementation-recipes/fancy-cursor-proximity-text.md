---
title: "Cursor proximity text (per-letter response)"
kind: recipe
summary: "Make each letter of a heading react to pointer distance with one measuring pass, event-driven animation frames instead of an always-on loop, CSS variables for the look, a touch and reduced-motion fallback, and full cleanup. Original code inspired by Fancy's proximity text components."
source_ids: [fancy]
pattern_ids: [fancy-cursor-proximity-text]
updated: "2026-12-25"
---

# Cursor proximity text

## Goal

Letters of a heading scale, lift or fade according to how close the pointer is, within a radius. The strength (0 to 1) is written to a CSS custom property on every letter, so the look is plain CSS.

## When to use

- Large display text on desktop: hero headings, posters, one to three lines.
- Do not use it for paragraphs: every letter is a box, so long text means many style writes and lost kerning.
- Touch screens have no hover, so the text stays static there by design.

## Where the idea comes from

Inspired by `fancy:src/fancy/components/text/text-cursor-proximity.tsx` (interpolates any CSS property by proximity), `fancy:src/fancy/components/text/variable-font-cursor-proximity.tsx` (font axes) and the ref-based pointer hook `fancy:src/hooks/use-mouse-position-ref.ts`. **The code below is original glue code written for Design Sensei and is not copied from Fancy.**

What upstream does, as read in the source: a `useAnimationFrame` loop runs while the component is mounted and calls `getBoundingClientRect()` for the container and every letter on each frame; it listens for the pointer on `window`. Its docs advise limiting the text length (`fancy:src/content/docs/components/text/text-cursor-proximity.mdx`).

Differences in this recipe: letter centres are measured once with layout metrics (unaffected by the scale transform) and again on resize and font load; a pointer event schedules at most one update per frame, and nothing runs when the pointer rests or outside; touch pointers are ignored; reduced motion leaves the letters untouched.

## Prerequisites

- React 18 or newer. No animation library: Fancy itself uses `motion`, this recipe does not need it.
- The class names are Tailwind's (`relative`, `inline-block`, `whitespace-nowrap`, `sr-only`); write them in your CSS
  if you do not run Tailwind. The CSS below is required.
- Status: run in headless Chromium 159 with React 19.3 (Strict Mode) and Tailwind 4.3 on 2026-12-25, including a
  web font that arrived late. Not run in Safari, Firefox or on a touch device (touch was emulated).

## Steps

1. Add the component, for example as `proximity-text.tsx`:

```tsx
"use client"

import { useEffect, useMemo, useRef, useSyncExternalStore, type RefObject } from "react"

type Falloff = "linear" | "smooth" | "sharp"

const falloffs: Record<Falloff, (distance: number, radius: number) => number> = {
  linear: (d, r) => Math.max(0, 1 - d / r),
  smooth: (d, r) => {
    const t = Math.max(0, 1 - d / r)
    return t * t * (3 - 2 * t) // smoothstep
  },
  sharp: (d, r) => Math.max(0, 1 - d / r) ** 2,
}

// Joined scripts lose their letter shapes when each letter gets its own box, so such text stays whole.
const JOINED = /[\p{Script=Arabic}\p{Script=Syriac}\p{Script=Nko}\p{Script=Adlam}\p{Script=Mongolian}]/u

// Otherwise split by grapheme, so emoji and combined characters stay in one piece.
function toGraphemes(text: string): string[] {
  if (JOINED.test(text)) return [text]
  if (typeof Intl !== "undefined" && "Segmenter" in Intl) {
    const segmenter = new Intl.Segmenter(undefined, { granularity: "grapheme" })
    return Array.from(segmenter.segment(text), (part) => part.segment)
  }
  return Array.from(text)
}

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

type ProximityTextProps = {
  text: string
  /** Distance in px at which the effect has faded to zero. */
  radius?: number
  falloff?: Falloff
  /** Optional larger area to listen on (a card, a section). Defaults to the text itself. */
  container?: RefObject<HTMLElement | null>
  className?: string
}

export function ProximityText({
  text,
  radius = 120,
  falloff = "smooth",
  container,
  className,
}: ProximityTextProps) {
  const rootRef = useRef<HTMLSpanElement>(null)
  const letterRefs = useRef<(HTMLSpanElement | null)[]>([])
  const reduced = useReducedMotion()
  const words = useMemo(() => text.split(" ").map(toGraphemes), [text])
  const total = useMemo(() => words.reduce((sum, word) => sum + word.length, 0), [words])

  useEffect(() => {
    const root = rootRef.current
    if (!root || reduced) return // reduced motion: letters stay at --prox: 0

    const target = container?.current ?? root
    const letters = letterRefs.current.slice(0, total)
    const ease = falloffs[falloff]
    let centres: { x: number; y: number }[] = []
    let pointer: { x: number; y: number } | null = null
    let frame = 0
    let disposed = false

    // Layout metrics ignore transforms, so the scaled letters do not move their own targets.
    // The root is `relative`, which makes it the offsetParent of every letter.
    const measure = () => {
      if (disposed) return
      centres = letters.map((el) =>
        el
          ? { x: el.offsetLeft + el.offsetWidth / 2, y: el.offsetTop + el.offsetHeight / 2 }
          : { x: 0, y: 0 }
      )
    }

    const reset = () => letters.forEach((el) => el?.style.setProperty("--prox", "0"))

    const update = () => {
      frame = 0
      if (!pointer) return
      const box = root.getBoundingClientRect()
      const px = pointer.x - box.left - root.clientLeft
      const py = pointer.y - box.top - root.clientTop
      letters.forEach((el, i) => {
        if (!el || !centres[i]) return
        const strength = ease(Math.hypot(px - centres[i].x, py - centres[i].y), radius)
        el.style.setProperty("--prox", strength.toFixed(3))
      })
    }

    const onMove = (event: PointerEvent) => {
      if (event.pointerType === "touch") return // no hover on touch: text stays static
      pointer = { x: event.clientX, y: event.clientY }
      if (!frame) frame = requestAnimationFrame(update) // at most one update per frame
    }

    const onLeave = () => {
      pointer = null
      if (frame) cancelAnimationFrame(frame)
      frame = 0
      reset()
    }

    measure()
    const resizeObserver = new ResizeObserver(measure)
    resizeObserver.observe(root)
    document.fonts?.ready.then(measure) // web fonts change glyph widths after first paint
    target.addEventListener("pointermove", onMove)
    target.addEventListener("pointerleave", onLeave)

    return () => {
      disposed = true
      target.removeEventListener("pointermove", onMove)
      target.removeEventListener("pointerleave", onLeave)
      resizeObserver.disconnect()
      onLeave()
    }
  }, [container, falloff, radius, reduced, total])

  let index = 0
  return (
    <span ref={rootRef} dir="auto" className={["relative inline-block", className].filter(Boolean).join(" ")}>
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {words.map((word, wordIndex) => (
          <span key={wordIndex}>
            {wordIndex > 0 ? " " : null}
            <span className="inline-block whitespace-nowrap">
              {word.map((letter) => {
                const i = index++
                return (
                  <span
                    key={i}
                    ref={(el) => {
                      letterRefs.current[i] = el
                    }}
                    className="prox-letter inline-block"
                  >
                    {letter}
                  </span>
                )
              })}
            </span>
          </span>
        ))}
      </span>
    </span>
  )
}
```

2. Add the look in CSS. Change the numbers to taste, or drive opacity or colour from `--prox` instead:

```css
.prox-letter {
  transform: translateY(calc(var(--prox, 0) * -0.12em)) scale(calc(1 + var(--prox, 0) * 0.2));
  margin-inline: 0.03em; /* room for the scaled neighbours */
  transition: transform 120ms ease-out;
}

@media (prefers-reduced-motion: reduce) {
  .prox-letter {
    transform: none;
    transition: none;
  }
}
```

3. Use it, optionally listening on a larger area such as the card around the heading:

```tsx
const card = useRef<HTMLDivElement>(null)

<div ref={card} className="p-12">
  <ProximityText text="Move closer" container={card} radius={160} className="text-5xl font-semibold" />
</div>
```

4. Tune `radius` and `falloff` (`linear`, `smooth`, `sharp`). Fancy's variable-font variant writes `font-variation-settings` from JavaScript; this recipe sticks to a CSS variable because custom-property maths inside that property was not verified here.

## How it works

- `relative` on the root makes it the offset parent of every letter, so `offsetLeft` and `offsetWidth` give the centres without being affected by the transform the effect applies.
- `pointermove` stores the pointer and schedules one animation frame. The frame reads one rectangle (the root), computes distance and falloff per letter and writes `--prox`. `pointerleave` cancels the frame and resets every letter to 0.
- A `ResizeObserver` and `document.fonts.ready` re-measure when the layout or the web font changes. Cleanup removes the listeners, the observer and any pending frame.
- Words in a joined script (Arabic, Syriac, N'Ko, Adlam, Mongolian) are not split, because a box per letter would break the letter shapes: the word responds as one piece. `dir="auto"` keeps the boxes of other right-to-left text, such as Hebrew, in reading order on a left-to-right page.
- Words sit in `nowrap` boxes so lines break between words. An `sr-only` copy carries the text for screen readers and the letter layer is `aria-hidden`.

## Verification checklist

Lines marked (run) behaved as written in the Chromium run above; repeat them in your app.

- Mouse: letters near the pointer respond, the response fades to zero at the radius, leaving the area resets all letters
  (run).
- Idle pointer: no animation frames are requested while the mouse is still (run, by counting calls).
- With a web font that arrives after first paint, the letter beneath the cursor still responds most (run).
- Emulate `prefers-reduced-motion: reduce`, also with the page already open, and a touch device: letters never change
  (run, emulated).
- A narrow viewport at device scale factor 2: words wrap as whole words and a letter on a later line responds (run).
  Browser zoom itself: not verified.
- Unmounting removes both pointer listeners and a remount works; console clean (run).
- Overlap: check neighbouring letters at full strength in your font. The original 0.35 scale without spacing collided in
  the run above; 0.2 with 0.03em margins did not in a default sans-serif (one screenshot).

## Pitfalls

- Do not add other positioned wrappers between the root and the letters: the measurement assumes the root is their offset parent.
- Per-letter boxes break kerning and ligatures; keep it to display text.
- Smoothness comes from the CSS `transition`, not from per-frame easing in script.
- Scaled ancestors are not handled: the layout metrics ignore a scaled ancestor, whereas pointer coordinates come from a rectangle that includes it.

## Upstream references

- `fancy:src/fancy/components/text/text-cursor-proximity.tsx`, `fancy:src/fancy/components/text/variable-font-cursor-proximity.tsx`, `fancy:src/fancy/components/text/variable-font-and-cursor.tsx`, `fancy:src/hooks/use-mouse-position-ref.ts`.
- Observed there: three falloff curves (linear, exponential, gaussian), per-frame layout reads, and hook calls inside loops in `text-cursor-proximity.tsx`; see `knowledge/components/fancy.md`.

## Licence notes

The code on this page is original. Fancy is MIT (`fancy:LICENSE`, Copyright (c) 2024 Daniel Petho); keep its notice if you copy any Fancy file.
