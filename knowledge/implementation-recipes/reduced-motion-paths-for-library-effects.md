---
title: "Recipe: reduced-motion paths for library effects"
kind: recipe
summary: "What each Motion, Anime.js, AutoAnimate, Magic UI, Motion Primitives, dotLottie, video lens, TSL and splat effect does for people who ask for less motion, with gates that also react when the setting changes on an open page."
source_ids: [motion, animejs, auto-animate]
pattern_ids: [motion-layout-animation, motion-view-transition, anime-auto-layout-transition, anime-draggable-snap, anime-scroll-observer, anime-text-split-stagger, dotlottie-state-machine-interaction, auto-animate-list-transition, canvas-refraction-liquid-glass-video, magicui-animated-beam, magicui-webgl-globe, magicui-live-activity-feed, magicui-marquee-logo-wall, primitives-direction-aware-panel, primitives-text-effect-presets, primitives-expandable-toolbar, primitives-text-shimmer, tsl-vertex-displacement, splat-reveal-shader]
updated: "2026-12-25"
---

# Recipe: reduced-motion paths for library effects

## Goal

Every effect below has a named still version, and switching the operating system setting while the page is open changes it
at once. Most libraries do neither by default.

## Prerequisites

React 18 or newer for the gate; `motion` 15.0.3, `animejs` 5.1.0, `@formkit/auto-animate` 0.11.0, `three` 0.188.0
for the parts that use them.

## What each effect does under reduced motion

| Pattern | Still version | Use |
| --- | --- | --- |
| `motion-layout-animation` | items take their new places at once | `calm.layout`, `calm.transition` |
| `motion-view-transition` | the DOM update is applied with no transition | `updateView` |
| `primitives-direction-aware-panel` | panels swap at once, no slide | `calm.transition` |
| `primitives-expandable-toolbar` | the panel opens at once | `calm.transition` on its height spring |
| `primitives-text-effect-presets` | plain text, no split, blur or stagger | `MotionGate` |
| `primitives-text-shimmer` | static muted text plus `role="status"` wording | `MotionGate` |
| `magicui-animated-beam` | a static line (upstream already reads the preference) | keep upstream; `MotionGate` if you changed it |
| `magicui-webgl-globe` | a still image and the locations as a list; no canvas is created | `MotionGate` |
| `magicui-live-activity-feed` | all items listed at once | `MotionGate` |
| `magicui-marquee-logo-wall` | one wrapped row of logos without the duplicates | `MotionGate` |
| `dotlottie-state-machine-interaction` | one still image per state; the same controls swap it | `MotionGate` |
| `anime-auto-layout-transition` | the DOM change runs directly | `listChange` |
| `anime-text-split-stagger` | the heading is never split | `revealHeading` |
| `anime-scroll-observer` | the end state; nothing is tied to scroll | `revealOnScroll` |
| `anime-draggable-snap` | dragging follows the pointer; release goes straight to the snap point, with no throw | `dragKnob` |
| `auto-animate-list-transition` | no animation, also after a live change | `gatedAutoAnimate` |
| `canvas-refraction-liquid-glass-video` | the video is paused on one frame, the lens is drawn once; offer a play button | `motionGate` |
| `tsl-vertex-displacement` | the clock uniform stops; one frame is rendered | `motionGate` |
| `splat-reveal-shader` | reveal progress is 1 from the first frame and no loop runs | `motionGate` |

## Steps

### 1. React: a live preference, a gate and Motion's own setting

```tsx
'use client'
import { useSyncExternalStore, type ReactNode } from 'react'
import { animateView } from 'motion'

const QUERY = '(prefers-reduced-motion: reduce)'
const subscribe = (onChange: () => void) => {
  const query = window.matchMedia(QUERY)
  query.addEventListener('change', onChange)
  return () => query.removeEventListener('change', onChange)
}

// the server snapshot is "reduced", so nothing moves before the browser has answered
export function useReducedMotionLive() {
  return useSyncExternalStore(subscribe, () => window.matchMedia(QUERY).matches, () => true)
}

export function MotionGate({ still, children }: { still: ReactNode; children: ReactNode }) {
  return useReducedMotionLive() ? <>{still}</> : <>{children}</>
}

// props for motion elements: <motion.li layout={calm.layout(true)} transition={calm.transition(spring)} />
export function useCalm() {
  const reduce = useReducedMotionLive()
  return {
    layout: <L,>(moving: L) => (reduce ? false : moving),
    transition: <T,>(moving: T) => (reduce ? { duration: 0 } : moving),
  }
}

export function updateView(update: () => void) {
  if (window.matchMedia(QUERY).matches || !document.startViewTransition) return update()
  animateView(update).layout() // without .layout(), .add() or .enter(), nothing animates
}
```

`<MotionConfig reducedMotion="user">` is not enough on its own. Motion reads the setting once per element, when it mounts,
so a layout animation kept running after the preference was switched on an open page (Chromium, `motion` 15.0.3). It also
leaves opacity, colour and gradient animations running. Pass the live values as props, and gate text effects, shimmer and
marquees.

`animateView(update)` with nothing chained applies the update with no transition at all, for everyone: Motion switches the
page's own transition layer off until a target asks for it (`motion:packages/motion-dom/src/view/start.ts`). `.layout()`
on the builder asks for the whole-page cross-fade.

### 2. Anime.js: decide inside the handler, end state in CSS

```ts
import { animate, createDraggable, createLayout, createScope, onScroll, splitText, stagger } from 'animejs'

const reduceQuery = () => window.matchMedia('(prefers-reduced-motion: reduce)')

export function listChange(list: HTMLElement) {
  const layout = createLayout(list)
  return (mutate: () => void) => { if (reduceQuery().matches) mutate(); else layout.update(mutate) }
}

// CSS shows the finished heading and cards; the scope only adds movement and reverts it on change
export function revealHeading(root: HTMLElement) {
  return createScope({ root, mediaQueries: { reduce: '(prefers-reduced-motion: reduce)' } }).add((scope) => {
    if (scope!.matches.reduce) return
    const split = splitText('h2', { words: true })
    animate(split.words, { opacity: [0, 1], translateY: [12, 0], delay: stagger(40), duration: 400 })
  })
}

export function revealOnScroll(root: HTMLElement) {
  return createScope({ root, mediaQueries: { reduce: '(prefers-reduced-motion: reduce)' } }).add((scope) => {
    if (scope!.matches.reduce) return
    for (const card of root.querySelectorAll<HTMLElement>('.card')) { // one observer per card, played once
      animate(card, { opacity: [0, 1], translateY: [40, 0], duration: 500,
        autoplay: onScroll({ target: card, enter: 'bottom top', repeat: false }) })
    }
  })
}

export function dragKnob(knob: HTMLElement, track: HTMLElement) {
  return createScope({ mediaQueries: { reduce: '(prefers-reduced-motion: reduce)' } }).add((scope) => {
    const reduce = scope!.matches.reduce
    createDraggable(knob, {
      container: track, y: false, x: { snap: 100 },
      ...(reduce ? { velocityMultiplier: 0, releaseEase: 'linear', releaseStiffness: 10000, releaseDamping: 200 } : {}),
    })
  })
}
```

```css
/* paper shows the cards nobody has scrolled to */
@media print { .card { opacity: 1 !important; transform: none !important; } }
```

A draggable also needs buttons or arrow keys (WCAG 2.5.7), with or without motion.

### 3. AutoAnimate: take over the preference

AutoAnimate reads the setting once, when it is attached (`auto-animate:src/index.ts`), so attach it with its own check off
and drive it from the gate.

```js
import autoAnimate from '@formkit/auto-animate'

export function motionGate({ start, stop, still }) {
  const query = window.matchMedia('(prefers-reduced-motion: reduce)')
  const apply = () => { stop(); if (query.matches) still(); else start() }
  query.addEventListener('change', apply)
  apply()
  return () => { query.removeEventListener('change', apply); stop() }
}

export function gatedAutoAnimate(list) {
  const controller = autoAnimate(list, { disrespectUserMotionPreference: true })
  return motionGate({ start: () => controller.enable(), stop: () => controller.disable(), still: () => {} })
}
```

### 4. Render loops: video lenses, TSL and splats

`motionGate` from step 3 takes three functions. For a video lens: `start` plays the video and runs the frame loop, `stop`
pauses both, `still` draws once. Do not put `autoplay` on the video. For a splat reveal: `still` sets the progress value to 1
and renders once. For TSL, advance your own uniform rather than use the built-in `time` node, which never stops:

```js
import * as THREE from 'three/webgpu'
import { normalLocal, positionLocal, sin, uniform } from 'three/tsl'

export function displacedMesh(renderer, scene, camera) {
  const clock = uniform(0)
  const material = new THREE.MeshBasicNodeMaterial({ color: '#2b6cb0', wireframe: true })
  material.positionNode = positionLocal.add(normalLocal.mul(sin(positionLocal.y.mul(6).add(clock)).mul(0.15)))
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), material))
  const draw = () => renderer.render(scene, camera)
  return motionGate({
    start: () => renderer.setAnimationLoop((ms) => { clock.value = ms / 1000; draw() }),
    stop: () => renderer.setAnimationLoop(null),
    still: draw,
  })
}
```

## Reduced motion

This recipe is the reduced-motion path. Keep the content identical in both versions: a still version that drops words,
locations or controls is a failure.

## Verification checklist

- [ ] With the setting on, `document.getAnimations()` is empty and no canvas changes between two screenshots.
- [ ] Switch the setting on an open page, both ways; repeat after scrolling and after a list change.
- [ ] Every still version shows the same content and controls.

The gate, `useCalm` (layout, position and height), `updateView`, the four Anime.js functions, the AutoAnimate gate, the video loop gate and the TSL mesh
were run in Chromium with the preference switched on an open page. For `updateView` that run also counted the transition
animations: root cross-fade with motion allowed, none with reduced motion (headless Chromium 159, `motion` 15.0.3). The Magic UI, Motion Primitives, dotLottie state machine
and Spark effects themselves were not run: their rows rely on the gate not mounting them, or on a progress value you control.

## Upstream references

`motion:packages/motion-dom/src/render/VisualElement.ts` (where the setting is read), `animejs:src/scope/scope.js`,
`animejs:src/draggable/draggable.js`, `auto-animate:src/index.ts`.

## Licence notes

Motion, Anime.js, AutoAnimate and three.js are MIT. The code above is original.
