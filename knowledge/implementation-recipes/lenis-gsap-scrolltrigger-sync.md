---
title: "Recipe: Lenis and GSAP ScrollTrigger sync"
kind: recipe
summary: "Keep ScrollTrigger updated on every Lenis scroll event with exactly one frame-loop driver, register plugins safely, refresh after layout changes, handle reduced motion and teardown, in vanilla JavaScript and React."
source_ids: [lenis, gsap]
pattern_ids: [lenis-gsap-scrolltrigger-sync]
updated: "2026-12-25"
---

# Recipe: Lenis and GSAP ScrollTrigger sync

## Goal

One scroll position and one driver for Lenis. Lenis smooths wheel input, ScrollTrigger updates on the same frame, and
scrubbed or pinned animations stay glued to the page with no jitter.

## When to use, and when not

Use it when scroll-linked GSAP animation (scrub, pin, scroll triggers) is combined with Lenis. ScrollTrigger alone needs
none of this, and Lenis alone does not need GSAP. If the project forbids new dependencies, drop both and use CSS plus
IntersectionObserver (`knowledge/animations/motion-principles-for-ui.md`).

## Prerequisites

- `lenis` 1.3.32 (`lenis:package.json`) and `gsap` 3.15.1 (`gsap:package.json`); ScrollTrigger ships inside the `gsap`
  package. `npm i lenis gsap`.
- GSAP has a custom licence. This recipe installs it from npm and never copies its code. Read
  `knowledge/animations/gsap.md` (Licence and handling) and https://gsap.com/standard-license first.
- Client-side code only: both libraries touch `window`.
- Status: the code below was run in headless Chromium 159 with `lenis` 1.3.32, `gsap` 3.15.1 and React 19.3 (Strict
  Mode) on 2026-12-25, with one extra pinned timeline for the pin lines. Not run in Safari, Firefox or on a device.

## The approach, and why

The method below follows the GSAP ScrollTrigger sections of the Lenis README, its React and Vue READMEs and the official
Lenis skill. Earlier releases documented a shared GSAP-ticker loop; it still works (see the variant below), and projects
that already use it can stay as they are.

| Piece | Reason | Evidence |
|---|---|---|
| `autoRaf: true` | Lenis runs its own loop (only while something is animating). One driver; never also call `raf`. | `lenis:packages/core/src/lenis.ts` |
| `lenis.on('scroll', ScrollTrigger.update)` | Without it ScrollTrigger waits for the browser's own `scroll` event, one frame late. `update` takes no meaningful argument. | `lenis:README.md`, `gsap:src/ScrollTrigger.js` |
| No `lagSmoothing(0)` | The official skill says the sync does not need it, and it makes every other GSAP animation skip ahead after a long frame. | `lenis:skills/lenis/SKILL.md` |
| No `scrollerProxy` | Lenis writes the real window scroll position. | `gsap:types/scroll-trigger.d.ts` |

## Steps

### 1. Register GSAP plugins in one shared client module

```ts
// lib/gsap.ts
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

if (typeof window !== 'undefined') gsap.registerPlugin(ScrollTrigger)

export { gsap, ScrollTrigger }
```

Registering at module scope matters in React: child effects run before parent effects, so a registration inside a parent
`useEffect` would come too late. `registerPlugin` is safe to repeat.

### 2. The engine (vanilla JavaScript)

```js
// scroll-engine.js
import Lenis from 'lenis'
import 'lenis/dist/lenis.css'
import { ScrollTrigger } from './lib/gsap'

let engine = null

export function startScrollEngine(options = {}) {
  if (engine) return engine

  const lenis = new Lenis({ autoRaf: true, anchors: true, ...options })

  const offScroll = lenis.on('scroll', ScrollTrigger.update)

  engine = {
    lenis,
    refresh() {
      lenis.resize()
      ScrollTrigger.refresh()
    },
    destroy() {
      offScroll()
      lenis.destroy()
      engine = null
    },
  }
  return engine
}
```

**Variant: one loop for both.** Turn `autoRaf` off and drive Lenis from GSAP's ticker (it passes seconds, Lenis wants
milliseconds). Keep the `scroll` listener, and remove the ticker callback on teardown:

```js
const lenis = new Lenis({ autoRaf: false })
lenis.on('scroll', ScrollTrigger.update)
const tick = (seconds) => lenis.raf(seconds * 1000)
gsap.ticker.add(tick)
// teardown: gsap.ticker.remove(tick); lenis.destroy()
```

Reduced motion: Lenis keeps `respectReducedMotion: true` by default, so under `prefers-reduced-motion: reduce` wheel
input settles within a few frames instead of easing, and the sync stays valid. If you prefer no Lenis at all under `reduce`, skip constructing it and let
ScrollTrigger read native scroll; then none of the glue above is needed.

### 3. Build scroll animation inside `gsap.matchMedia`

```js
import { gsap } from './lib/gsap'
import { startScrollEngine } from './scroll-engine.js'

const engine = startScrollEngine()
const mm = gsap.matchMedia()

mm.add('(prefers-reduced-motion: no-preference)', () => {
  gsap.to('[data-parallax]', {
    yPercent: -12,
    ease: 'none',
    scrollTrigger: {
      trigger: '[data-parallax-section]',
      start: 'top bottom',
      end: 'bottom top',
      scrub: 0.5,
    },
  })
})

document.fonts.ready.then(() => engine.refresh())

// on route change or unmount
export function teardown() {
  mm.revert() // kills the triggers built above; destroy() alone does not
  engine.destroy()
}
```

Under `reduce` the callback never runs, so the content stays in its authored position. GSAP does not read the preference
itself, so this branch is yours to write. ScrollTrigger already refreshes on `load` and `resize`; call `engine.refresh()`
after fonts, lazy images or injected content change the layout.

### 4. React or Next.js

```tsx
'use client'

import { ReactLenis, useLenis } from 'lenis/react'
import { ScrollTrigger } from '@/lib/gsap'

export function ScrollEngine() {
  // Same function identity every render, so the hook registers once.
  useLenis(ScrollTrigger.update)

  // ReactLenis runs its own loop by default (autoRaf).
  return <ReactLenis root options={{ anchors: true }} />
}
```

Mount `ScrollEngine` once in the root layout and import `lenis/dist/lenis.css` there. Components that animate use
`gsap.context` so route changes clean up:

```tsx
'use client'

import { useEffect, useRef } from 'react'
import { gsap, ScrollTrigger } from '@/lib/gsap'

export function Reveal({ children }: { children: React.ReactNode }) {
  const root = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const element = root.current!
    const ctx = gsap.context(() => {
      const mm = gsap.matchMedia()
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        // opacity, not autoAlpha: links inside must stay reachable with Tab
        const tween = gsap.from('[data-reveal]', {
          opacity: 0,
          y: 24,
          duration: 0.7,
          ease: 'power3.out',
          stagger: 0.08,
          scrollTrigger: {
            trigger: element,
            // 'top 80%', capped so that a block at the end of the page still fires
            start: () =>
              Math.min(
                element.getBoundingClientRect().top + window.scrollY - window.innerHeight * 0.8,
                ScrollTrigger.maxScroll(window) - 1,
              ),
            once: true,
          },
        })
        const show = () => tween.progress(1)
        element.addEventListener('focusin', show)
        return () => element.removeEventListener('focusin', show)
      })
    }, root)
    return () => ctx.revert()
  }, [])

  return <div ref={root}>{children}</div>
}
```

```css
/* globals.css: paper shows blocks the reader has not scrolled to */
@media print { [data-reveal] { opacity: 1 !important; transform: none !important; } }
```

A plain `top 80%` start is never reached by a block near the end of a page, and `autoAlpha` would take its links out of
the Tab order, hence the start function and `opacity`. `ctx.revert()` also reverts the nested `matchMedia` and the ScrollTriggers created inside, and survives React Strict Mode's
double effect run. For Vue and Nuxt see the GSAP examples in `lenis:packages/vue/README.md` and
`lenis:playground/nuxt/app.vue`; the principle is identical.

### 5. Development drift check

```js
// development only
lenis.on('scroll', ({ animatedScroll }) => {
  const drift = Math.abs(animatedScroll - window.scrollY)
  if (drift > 1.5) console.warn('Lenis and native scroll differ by', drift)
})
```

## Failure modes

| Symptom | Likely cause | Fix |
|---|---|---|
| Pinned or scrubbed elements jitter | Two drivers (`autoRaf: true` plus a manual `raf`), or `ScrollTrigger.update` not wired | One driver, wire the listener. |
| Start and end positions wrong after load | Fonts, images or injected content changed layout | `engine.refresh()` after they settle. |
| Anchors land off target | Triggers created after the anchor position was computed | Refresh, then scroll. |
| Animations stack after navigation | No `gsap.context` revert | Build inside a context; revert on unmount. |
| `window is not defined` | Constructed during server rendering | Create inside an effect or `onMounted`. |

## Verification checklist

Lines marked (run) behaved as written in the Chromium run above; repeat them in your app.

- [ ] Exactly one driver: `lenis.options.autoRaf` is `true` with no manual `raf`, or `false` with only the ticker calling
      it (run, both variants).
- [ ] With `markers: true` on one trigger, markers stay fixed to the page while flicking and while scrollbar-dragging
      (not verified).
- [ ] A pinned section does not move inside its range at slow, medium and fast wheel speeds (run: its top stayed at 0).
- [ ] Reload part-way down the page and resize the window: the pinned position recovers (run). Device rotation: not
      verified.
- [ ] Emulate `prefers-reduced-motion: reduce` while the page is open: scroll-linked motion reverts and content is
      visible; switching back restores it (run).
- [ ] After a route change or unmount with `ctx.revert()` or `mm.revert()`, `ScrollTrigger.getAll().length` is 0 (run).
- [ ] Drift check stays quiet after wheel, keys and anchor jumps (run). Performance panel shows no long tasks from
      scroll callbacks (not verified).
- [ ] Remove `markers` before shipping.

## Upstream references

`lenis:README.md`, `lenis:skills/lenis/SKILL.md`, `lenis:packages/react/README.md`, `lenis:packages/vue/README.md`,
`lenis:playground/nuxt/app.vue`,
`lenis:packages/core/src/lenis.ts`, `gsap:types/scroll-trigger.d.ts`, `gsap:types/gsap-core.d.ts`,
`gsap:src/ScrollTrigger.js`, `gsap:src/gsap-core.js`. Notes: `knowledge/animations/lenis.md`,
`knowledge/animations/gsap.md`, `knowledge/animations/scroll-storytelling.md`.

## Licence notes

Lenis is MIT (`lenis:LICENSE`). GSAP is under its own no-charge licence: the recipe uses the published npm package and
original glue code only; no GSAP source is copied or quoted. The approach itself is described in the Lenis README, which
is MIT licensed. Check the current GSAP terms before shipping, and see `catalog/licenses.yaml` for the project's review
status. This is not legal advice.
