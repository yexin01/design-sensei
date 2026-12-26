---
title: "Recipe: Lenis smooth scroll setup"
kind: recipe
summary: "Install Lenis, load its CSS, start it in vanilla JavaScript or React with reduced-motion handling and cleanup, lock scroll for modals, keep nested scrollers working, and optionally add section snap."
source_ids: [lenis]
pattern_ids: [smooth-scroll-lenis, lenis-react-provider, lenis-scroll-snap, lenis-nested-scroll-and-modals]
updated: "2026-12-25"
---

# Recipe: Lenis smooth scroll setup

## Goal

Smooth wheel scrolling that keeps native scroll semantics (sticky, anchors, keyboard, scrollbars), respects reduced
motion, cleans up after itself, and does not break modals or nested scroll areas.

## When to use, and when not

Use it on marketing, portfolio and editorial pages where the brand includes how scrolling feels. Skip it for app-like UIs with
many nested scroll panes, documentation, iframe-heavy pages, or when `allowed_dependencies` forbids a new package. If you
only need smooth jumps to anchors, CSS `scroll-behavior: smooth` is enough.

## Prerequisites

- `lenis` 1.3.32 (`lenis:package.json`): `npm i lenis`. No runtime dependencies.
- Browser APIs used by the library: `matchMedia`, `ResizeObserver`, `requestAnimationFrame`.
- React 17 or newer only for the `lenis/react` entry; it is an optional peer dependency. The build adds a `"use client"`
  banner to that entry (`lenis:vite.config.ts`), so Next.js App Router layouts can render it.
- Do not set `scroll-behavior: smooth` on `html` while Lenis is active.
- Status: the code below was run in headless Chromium 159 with `lenis` 1.3.32 and React 19.3 on 2026-12-25 (wheel,
  keyboard and synthetic touch input, live reduced-motion changes). Not run in Safari, Firefox, Next.js or on a device.

## Steps

### 1. Load the stylesheet once

Import `lenis/dist/lenis.css` (README, "Recommended CSS"). It makes `html.lenis` and its body `height: auto`, turns
`lenis-stopped` into `overflow: clip`, applies `overscroll-behavior: contain` to `data-lenis-prevent*` elements, disables
iframe pointer events while smooth-scrolling, and supports `autoToggle`. Remove app CSS that locks `html` or `body` to
`height: 100%` with `overflow: hidden`; it fights the page-level scroll that Lenis drives.

### 2. Vanilla controller with reduced-motion handling and cleanup

```js
// smooth-scroll.js
import Lenis from 'lenis'
import 'lenis/dist/lenis.css'

// `setup(lenis)` runs for every new instance and may return a cleanup (snap, scroll listeners).
export function startSmoothScroll(options = {}, setup) {
  // Read inside the function, so importing this module during server rendering is safe.
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const html = document.documentElement
  let lenis = null
  let cleanup = null
  let locked = false
  let styled = false

  // With and without Lenis the scroll lock differs, so re-apply it after every switch.
  const holdLock = () => {
    if (styled) {
      html.style.removeProperty('overflow')
      styled = false
    }
    if (!locked) return
    if (lenis) lenis.stop()
    else {
      html.style.overflow = 'hidden'
      styled = true
    }
  }
  const create = () => {
    if (lenis) return
    lenis = new Lenis({ autoRaf: true, anchors: true, ...options })
    cleanup = setup?.(lenis) ?? null
  }
  const remove = () => {
    cleanup?.()
    cleanup = null
    lenis?.destroy()
    lenis = null
  }
  const apply = () => {
    if (reduceMotion.matches) remove()
    else create()
    holdLock()
  }

  apply()
  reduceMotion.addEventListener('change', apply)

  return {
    get lenis() {
      return lenis
    },
    lockScroll() {
      locked = true
      holdLock()
    },
    unlockScroll() {
      locked = false
      lenis?.start()
      holdLock()
    },
    destroy() {
      reduceMotion.removeEventListener('change', apply)
      remove()
      locked = false
      holdLock()
    },
  }
}
```

This is policy B: no Lenis at all while the visitor prefers reduced motion, native scroll instead, and it follows
live preference changes. Policy A is to always construct Lenis: with `respectReducedMotion` left at its default `true`
it disables smoothing and makes `scrollTo` instant by itself (`lenis:README.md`, Reduced motion). Prefer B for
`reduced_motion: static_first`, A when other code (ScrollTrigger sync, WebGL) needs the instance to exist.

### 3. Programmatic scrolling and anchors

```js
const scroller = startSmoothScroll()

export function scrollToSelector(selector, offset = 0) {
  if (scroller.lenis) return scroller.lenis.scrollTo(selector, { offset })
  const target = document.querySelector(selector)
  if (!target) return
  target.scrollIntoView({ block: 'start' })
  window.scrollBy(0, offset)
}
```

With `anchors: true`, same-page `href="#pricing"` links scroll smoothly. Put `scroll-margin-top` on targets (or
`scroll-padding-top` on `html`); Lenis subtracts both (`lenis:packages/core/src/lenis.ts`). The handler does not call
`preventDefault`, so the URL hash still updates. Move keyboard focus to the target yourself if it matters.

### 4. Modals and nested scrollers

The controller from step 2 holds the lock, so it survives a live reduced-motion change while the dialog is open.
Calling `lockScroll` twice needs only one `unlockScroll`.

```js
const dialog = document.querySelector('dialog.dialog')

export function openDialog() {
  dialog.showModal() // focus moves in, the page behind is inert, Escape closes
  scroller.lockScroll()
}

// fires for the button, Escape and dialog.close() alike
dialog.addEventListener('close', () => scroller.unlockScroll())
```

```html
<dialog class="dialog" aria-labelledby="dialog-title" data-lenis-prevent>
  <form method="dialog"><button>Close</button></form>
  <h2 id="dialog-title">Title</h2>
  <div>Long content</div>
</dialog>
```

`stop()` adds `lenis-stopped`, which the stylesheet turns into `overflow: clip`, and Lenis cancels wheel and touch
defaults. That would also block the dialog's own scrolling, so the dialog carries `data-lenis-prevent`; the
nested-scroll check runs before the stopped check. A `<dialog>` scrolls by itself once taller than the window; add
`.dialog { max-height: 80vh; overscroll-behavior: contain }` (set `overscroll-behavior` yourself: the stylesheet's rule
applies only while Lenis exists). Other nested scrollers use the same attribute, or `allowNestedScroll: true` for
automatic detection at a per-event DOM cost. With a modal library instead of `<dialog>`, lock and unlock from its open
and close events.

### 5. React or Next.js

```tsx
// components/smooth-scroll.tsx
'use client'

import { useEffect, useState } from 'react'
import { ReactLenis } from 'lenis/react'

const QUERY = '(prefers-reduced-motion: reduce)'

function useReducedMotion() {
  // Reduced until the browser answers, so server and first client render agree and Lenis never starts unasked.
  const [reduced, setReduced] = useState(true)
  useEffect(() => {
    const query = window.matchMedia(QUERY)
    const update = () => setReduced(query.matches)
    update()
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])
  return reduced
}

export function SmoothScroll() {
  const reduced = useReducedMotion()
  if (reduced) return null
  return <ReactLenis root options={{ autoRaf: true, anchors: true }} />
}
```

```tsx
// app/layout.tsx (a Server Component is fine)
import 'lenis/dist/lenis.css'
import { SmoothScroll } from '@/components/smooth-scroll'

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <SmoothScroll />
        {children}
      </body>
    </html>
  )
}
```

`root` makes Lenis drive `<html>` and publishes the instance so `useLenis` works anywhere; with no children the component
renders nothing (`lenis:packages/react/src/provider.tsx`). Consume it:

```tsx
'use client'

import { useCallback, useEffect, useRef } from 'react'
import type Lenis from 'lenis'
import { useLenis } from 'lenis/react'

export function ScrollProgress() {
  const bar = useRef<HTMLDivElement>(null)
  const set = useCallback((value: number) => {
    bar.current?.style.setProperty('--progress', String(value))
  }, [])
  // Stable identity: useLenis re-registers whenever the callback changes.
  const onScroll = useCallback((lenis: Lenis) => set(lenis.progress), [set])
  const lenis = useLenis(onScroll)

  // No Lenis (reduced motion): read the native scroll position, or the bar would freeze.
  useEffect(() => {
    if (lenis) return undefined
    const read = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight
      set(max > 0 ? window.scrollY / max : 0)
    }
    read()
    window.addEventListener('scroll', read, { passive: true })
    window.addEventListener('resize', read)
    return () => {
      window.removeEventListener('scroll', read)
      window.removeEventListener('resize', read)
    }
  }, [lenis, set])

  return <div ref={bar} className="progress" aria-hidden="true" />
}

export function useScrollLock(locked: boolean) {
  const lenis = useLenis()
  useEffect(() => {
    if (!locked) return undefined
    if (lenis) {
      lenis.stop()
      return () => {
        // If the instance was just destroyed (preference changed), start() would put `lenis` back on <html>.
        if (lenis.rootElement.classList.contains('lenis')) lenis.start()
      }
    }
    const html = document.documentElement
    const previous = html.style.overflow
    html.style.overflow = 'hidden'
    return () => {
      html.style.overflow = previous
    }
  }, [locked, lenis])
}
```

Style the bar with `transform: scaleX(var(--progress, 0))` and `transform-origin: left` (`.progress:dir(rtl) { transform-origin: right }` mirrors it); writing a CSS variable keeps React from re-rendering on every frame. Function-valued options (`easing`, `prevent`) do not trigger instance recreation when they
change, because the wrapper compares options through JSON (`lenis:packages/react/src/provider.tsx`); define them once.

### 6. Optional: section snap

```js
import Snap from 'lenis/snap'

export function addSectionSnap(lenis, sections) {
  if (!lenis || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return () => {}
  const snap = new Snap(lenis, {
    type: 'proximity',
    distanceThreshold: '30%',
    debounce: 300,
    duration: 0.9,
  })
  snap.addElements([...sections], { align: ['start'] })
  return () => snap.destroy()
}
```

Pass it as the `setup` argument so that a new instance, created when motion is allowed again, gets snapping back:

```js
const sections = document.querySelectorAll('[data-snap]')
const scroller = startSmoothScroll({}, (lenis) => addSectionSnap(lenis, sections))
```

Use `align: ['start', 'end']` for sections taller than the viewport so their content can be read. Snap reacts to Lenis
`virtual-scroll` events, so wheel and touch input trigger it (keys too only when `smoothKeyboard` is on). `snap.destroy()`
removes its listeners and destroys every element (`lenis:packages/snap/src/snap.ts`, `lenis:packages/snap/src/element.ts`).
Skipping Snap under reduced motion is the alternative defined here.

### 7. Teardown

Call `scroller.destroy()` (or unmount `SmoothScroll`) on route-level unmounts and hot-module disposal. `destroy()` removes
listeners, observers, the rAF loop and all `lenis*` classes from the root.

## Verification checklist

Lines marked (run) behaved as written in the Chromium run above; repeat them in your app.

- [ ] Console is clean (run). Importing the modules and server-rendering `SmoothScroll` without `window` works (run);
      a Next.js production build was not run.
- [ ] `html` carries the `lenis` class after load and `lenis-smooth` while wheel-scrolling (run).
- [ ] Wheel scrolling is eased; Space, PageDown, Home, End and Tab to an off-screen link still scroll the page (run).
- [ ] Hash links scroll smoothly, update the URL and clear a fixed header through `scroll-margin-top` (run).
- [ ] Emulate `prefers-reduced-motion: reduce` and back while the page is open: no smoothing, then smoothing again,
      including section snap (run).
- [ ] Modal open: the page behind does not move and the panel scrolls; it stays locked if the preference changes while
      open; after closing, the page scrolls again (run with the wheel; page keys were also tried with Lenis active).
- [ ] A nested scroller with `data-lenis-prevent` scrolls on wheel without moving the page (run).
- [ ] Touch keeps native scrolling (`syncTouch` off): with synthetic touch events no `touchmove` was cancelled (run).
      Momentum on a real phone: not verified.
- [ ] With snap enabled, a swipe or wheel that ends near a section start settles on it (run, desktop wheel and one
      synthetic swipe). Snap predicts from the last input delta, so test with your input devices.
- [ ] Unmounting leaves no `lenis` class on `html` and no second instance (run).
- [ ] Performance panel while scrolling: no long tasks from `scroll` listeners (not verified).
- [ ] Safari: the README documents a 60 fps cap and, on pre-M1 Macs, lag on `position: fixed` elements (not verified).

## Upstream references

`lenis:README.md`, `lenis:packages/core/src/lenis.ts`, `lenis:packages/core/lenis.css`, `lenis:packages/react/README.md`,
`lenis:packages/react/src/provider.tsx`, `lenis:packages/react/src/use-lenis.ts`, `lenis:packages/snap/README.md`,
`lenis:playground/core/test.ts`, `lenis:playground/react/app.tsx`. Overview note: `knowledge/animations/lenis.md`.

## Licence notes

Lenis is MIT licensed (`lenis:LICENSE`, copyright darkroom.engineering). The code above is original and only calls the
package's public API. Install Lenis from npm; if you ever copy upstream code, keep the licence notice.
