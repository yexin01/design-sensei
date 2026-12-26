---
title: "Letter swap text (hover roll) with Motion"
kind: recipe
summary: "Build a short label whose letters roll up into a duplicate on hover or keyboard focus, staggered, with one screen-reader label, cleanup of listeners and animations, and a no-movement reduced-motion variant. Original code inspired by the Fancy letter-swap components."
source_ids: [fancy]
pattern_ids: [fancy-letter-swap-text]
updated: "2026-12-25"
---

# Letter swap text (hover roll)

## Goal

A short label (navigation item, button, footer link) whose letters roll up and are replaced by an identical copy, one after another, on hover of the surrounding link or button or keyboard focus lands on it. Leaving rolls them back.

## When to use

- Navigation links, buttons and short link-like headings of roughly 3 to 20 characters.
- Do not use it for body text or anything that wraps: every letter becomes its own box, so kerning and ligatures are lost.
- Do not rely on it where hover alone would reveal information.

## Where the idea comes from

Inspired by `fancy:src/fancy/components/text/letter-swap-pingpong-anim.tsx` (hover plays forward, leave plays back) and `fancy:src/fancy/components/text/letter-swap-forward-anim.tsx`, documented in `fancy:src/content/docs/components/text/letter-swap.mdx`. **The code below is original glue code written for Design Sensei. It is not copied from Fancy** and only calls the public `motion/react` API.

Differences from upstream: one track per letter holds two stacked copies, so no reset step is needed; listeners sit on the closest link or button, so keyboard focus works (upstream reacts to the mouse only); no lodash debounce; reduced motion is handled; listeners and playback are stopped on unmount.

## Prerequisites

- React and `motion`. Fancy pins `motion` ^12.23.24 and React ^19.2.1 (`fancy:package.json`); the code uses `stagger` and `useAnimate` from `motion/react`, which Fancy components also import.
- Tailwind CSS for the class names (`sr-only`, `select-none`, `motion-reduce:`, `data-[active=true]:`). Use plain CSS if you do not run Tailwind.
- Status: run in headless Chromium 159 with `motion` 12.43, React 19.3 (server-rendered and hydrated, Strict Mode) and
  Tailwind 4.3 on 2026-12-25. Not run in Safari, Firefox or on a phone (touch was emulated).

## Steps

1. Install `motion`.
2. Add the component, for example as `letter-swap.tsx`:

```tsx
"use client"

import { useEffect, useMemo, useRef, useSyncExternalStore } from "react"
import { stagger, useAnimate } from "motion/react"

type LetterSwapProps = {
  label: string
  /** Delay between neighbouring letters, in seconds. */
  step?: number
  className?: string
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

export function LetterSwap({ label, step = 0.03, className }: LetterSwapProps) {
  const [scope, animate] = useAnimate<HTMLSpanElement>()
  const reduced = useReducedMotion()
  const letters = useMemo(() => toGraphemes(label), [label])
  const playback = useRef<ReturnType<typeof animate> | null>(null)

  useEffect(() => {
    const root = scope.current
    if (!root) return

    // Listen on the closest link or button so keyboard focus triggers the swap too.
    const host = root.closest<HTMLElement>("a, button, [role='button']") ?? root

    // the preference may have been switched on while the letters were swapped
    if (reduced) playback.current = animate(".swap-track", { y: "0%" }, { duration: 0 })

    const setActive = (active: boolean) => {
      // removing a focused link fires focusout after React has already cleared the ref
      if (!scope.current) return
      root.dataset.active = String(active) // styling hook, also used by the reduced-motion cue
      if (reduced) return // reduced motion: no movement at all
      playback.current?.stop()
      playback.current = animate(
        ".swap-track",
        { y: active ? "-50%" : "0%" },
        { type: "spring", duration: 0.5, bounce: 0, delay: stagger(step) }
      )
    }
    const on = () => setActive(true)
    const off = () => setActive(false)
    // keyboard focus only: a tap also focuses, and would leave the letters swapped on a phone
    const onFocus = (event: FocusEvent) => {
      if ((event.target as Element).matches(":focus-visible")) setActive(true)
    }

    host.addEventListener("pointerenter", on)
    host.addEventListener("pointerleave", off)
    host.addEventListener("focusin", onFocus)
    host.addEventListener("focusout", off)

    return () => {
      host.removeEventListener("pointerenter", on)
      host.removeEventListener("pointerleave", off)
      host.removeEventListener("focusin", onFocus)
      host.removeEventListener("focusout", off)
      playback.current?.stop()
    }
  }, [animate, scope, reduced, step])

  const rootClass = [
    "inline-flex whitespace-nowrap",
    // Reduced-motion cue: dim slightly while the link or button is hovered or focused.
    "motion-reduce:data-[active=true]:opacity-70",
    className,
  ]
    .filter(Boolean)
    .join(" ")

  return (
    <span ref={scope} dir="auto" data-active="false" className={rootClass}>
      <span className="sr-only">{label}</span>
      {letters.map((letter, index) => {
        const glyph = letter === " " ? "\u00A0" : letter
        return (
          <span
            key={index}
            aria-hidden="true"
            className="inline-block h-[1.2em] select-none overflow-hidden leading-[1.2]"
          >
            <span className="swap-track flex flex-col">
              <span>{glyph}</span>
              <span>{glyph}</span>
            </span>
          </span>
        )
      })}
    </span>
  )
}
```

3. Place it inside the element that should trigger it:

```tsx
<a href="/work" className="text-lg font-medium">
  <LetterSwap label="Selected work" />
</a>
```

4. Tune `step` (seconds between letters), the spring `duration` and `bounce`, and the box height (`h-[1.2em]`, `leading-[1.2]`) so descenders and accents are not clipped in your font.

## How it works

- Each glyph sits in an `overflow-hidden` box one line high. Inside it a flex column holds two identical copies; moving the column up by 50 percent brings the second copy into view.
- `stagger(step)` delays each glyph to make the wave. Leaving or blurring animates the same value back to 0.
- The component finds the closest link or button and listens there with `pointerenter`, `pointerleave`, `focusin` and `focusout`. If there is none it listens on itself. Focus counts only when it matches `:focus-visible`.
- `data-active` mirrors the state on the root. Under `prefers-reduced-motion: reduce` nothing moves; the CSS variant only dims the label slightly while it is hovered or focused.
- Text in a joined script (Arabic, Syriac, N'Ko, Adlam, Mongolian) is not split and moves as one piece, because a box per letter would break the letter shapes. `dir="auto"` keeps the boxes of other right-to-left text, such as Hebrew, in reading order on a left-to-right page.
- Screen readers get one `sr-only` label and the glyph layers are `aria-hidden`, the same approach Fancy uses. `select-none` stops users selecting the doubled glyphs.
- Cleanup: the effect removes all four listeners and stops the running animation.

## Verification checklist

Lines marked (run) behaved as written in the Chromium run above; repeat them in your app.

- Hover and Tab focus both trigger the effect; leaving or blurring reverses it; fast in-and-out never strands letters half
  way (run).
- Emulate `prefers-reduced-motion: reduce`, also with the page already open: no movement, label dims on hover and focus
  (run). Motion prints a development warning while the preference is on.
- Accessibility tree: the label appears once, and selecting the link returns it once (run). Screen reader: not verified.
- A narrow viewport: no wrapping (run). Clipped descenders or accents and 200 percent zoom: not verified, test with your
  real font.
- Console: no hydration warnings, and no errors when the component is unmounted while focused (run).
- Idle instances run no animations until hovered or focused (run). Performance with dozens of instances: not verified.
- Tapping a link or button does not leave the letters swapped (run, emulated touch).

## Upstream references

- `fancy:src/fancy/components/text/letter-swap-pingpong-anim.tsx`, `fancy:src/fancy/components/text/letter-swap-forward-anim.tsx`, `fancy:src/fancy/components/text/random-letter-swap-forward-anim.tsx` and `fancy:src/content/docs/components/text/letter-swap.mdx`.
- Facts read there: the effect is mouse-hover only; the ping-pong and random variants use lodash debounce; the visible letters are `aria-hidden` next to an `sr-only` label.
- Overview and caveats: `knowledge/components/fancy.md`.

## Licence notes

The code on this page is original. Fancy is MIT (`fancy:LICENSE`, Copyright (c) 2024 Daniel Petho); if you copy a Fancy file instead of using this recipe, keep its copyright and permission notice.
