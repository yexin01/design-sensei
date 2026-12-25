---
title: "Anime.js v5"
kind: animation
summary: "Anime.js 5.1.0: named-export API for tweens, timelines, springs, scroll observers, SVG drawing and morphing, automatic layout transitions, draggables and text splitting, plus the reduced-motion work you must add yourself, read from src/."
source_ids: [animejs]
pattern_ids: [anime-svg-line-draw, anime-svg-shape-morph, anime-auto-layout-transition, anime-draggable-snap, anime-scroll-observer, anime-text-split-stagger]
updated: "2026-12-25"
---

# Anime.js v5

Anime.js is a JavaScript animation engine under MIT (copyright Julian Garnier). The checkout is version 5.1.0
(`animejs:package.json`). It has no React binding and no runtime dependency; `three` is an optional peer for the
`animejs/adapters/three` adapter.

Old training data is the main hazard: the version 3 style (a callable default export `anime({ targets, easing })`) does
not exist. Since version 4 the API is named exports: `animate(targets, params)`, `ease` instead of `easing`, and
`createTimeline`. This note describes what `src/` in the pinned checkout exports (`animejs:src/index.js`).

## Entry points

| Export | Purpose | Source |
|---|---|---|
| `animate(targets, params)` | Tween CSS, SVG, attributes or plain objects. `x`, `y`, `z` are shorthands for the translate transforms. | `animejs:src/animation/animation.js`, `animejs:src/core/consts.js` |
| `createTimeline(params)` | Sequence tweens with position offsets. | `animejs:src/timeline/timeline.js` |
| `createTimer`, `createAnimatable` | A clock with callbacks; cheap repeated setters for pointer followers. | `animejs:src/timer/timer.js`, `animejs:src/animatable/animatable.js` |
| `spring(params)`, `eases` | `spring({ bounce, duration })` or `{ mass, stiffness, damping }`. `createSpring` is deprecated. | `animejs:src/easings/spring/index.js` |
| `stagger(value, params)` | Offsets by index or grid: `from` (`first`, `center`, `last`, `random`, index), `grid`, `axis`. | `animejs:src/utils/stagger.js` |
| `onScroll(params)` | Scroll observer that plays or scrubs a linked animation. | `animejs:src/events/scroll.js` |
| `createDrawable`, `morphTo`, `createMotionPath` | SVG line drawing, shape morphing, movement along a path. | `animejs:src/svg/index.js` |
| `createLayout(root, params)` | Automatic layout transitions (enter, leave, reorder, resize). | `animejs:src/layout/layout.js` |
| `createDraggable(target, params)` | Drag, inertia and snap. | `animejs:src/draggable/draggable.js` |
| `splitText`, `scrambleText` | Split into lines, words, characters; scramble reveal. | `animejs:src/text/index.js` |
| `createScope(params)` | Collect animations for one component and revert them together; media queries. | `animejs:src/scope/scope.js` |
| `waapi.animate` | The same idea on the Web Animations API, off the main thread for transforms and opacity. | `animejs:src/waapi/waapi.js` |

Subpaths such as `animejs/timeline`, `animejs/svg` or `animejs/waapi` exist in `animejs:package.json` for smaller
imports. Defaults: duration 1000 ms, ease `out(2)`, no loop (`animejs:src/core/globals.js`).

## The APIs agents get wrong

- **SVG drawing.** `createDrawable(selector)` returns proxies; animate their `draw` property from `'0 0'` to `'0 1'`
  (start and end as fractions). It sets `pathLength` and dash attributes itself (`animejs:src/svg/drawable.js`).
- **Morphing.** `animate(path, { d: morphTo(otherPath, precision) })` for `<path>`, or `points` for polygons. Both
  shapes must be `<path>`, `<polygon>` or `<polyline>`; anything else throws (`animejs:src/svg/morphto.js`).
- **Layout.** `const layout = createLayout(container)` then `layout.update(() => { /* change the DOM */ })`. `update`
  records the old state, runs your callback and animates to the new one. Defaults: 350 ms, `inOut(3.5)`, and opacity fade
  for entering and leaving elements (`enterFrom`, `leaveTo`, `swapAt`) (`animejs:src/layout/layout.js`).
- **Scroll.** `onScroll({ target, enter, leave, sync })` is passed as `autoplay`. `sync` decides behaviour: a number or
  `true` scrubs with smoothing, a method string like `'play pause'` (the default) triggers. Default thresholds are
  `enter: 'end start'`, `leave: 'start end'` (`animejs:src/events/scroll.js`).
- **Draggable.** `x`, `y` (false disables an axis), `container`, `snap`, `releaseStiffness` (default 80) and
  `releaseDamping` (20), plus `onGrab`, `onDrag`, `onRelease`, `onSettle`, `onSnap` (`animejs:src/draggable/draggable.js`).
- **Text.** `splitText(el, { chars: true })` keeps a visually hidden copy of the original markup and hides the split
  spans with `aria-hidden` by default (`accessible: true`; `animejs:src/text/split.js`).

## Scope, cleanup and reduced motion

Nothing in `src/` reads `prefers-reduced-motion`; every animation runs at full motion unless you decide otherwise. A scope
handles this and cleanup together: `createScope({ root, mediaQueries: { reducedMotion: '(prefers-reduced-motion)' } })`,
then `.add(self => { const { reducedMotion } = self.matches; ... })`. When a query changes the scope reverts what it made
and runs the constructor again; `scope.revert()` reverts what the scope created (`animejs:src/scope/scope.js`). Reverting is
not the same as restoring the original markup: a drawable is left at a zero-length draw, so set the end state explicitly in
the reduced-motion branch. `root` accepts a React
ref, so call `revert()` in the effect cleanup.

Reduced-motion alternatives per feature, all behind one `matchMedia('(prefers-reduced-motion: reduce)')` check or the scope
query:

| Feature | Alternative |
|---|---|
| `createLayout` | call the DOM change directly instead of through `layout.update()` |
| `createDraggable` | keep dragging (it follows the pointer), set no release inertia, and offer buttons that set the position |
| `onScroll` scrubbing | skip the animation altogether; render the end state in CSS |
| `splitText` reveals | do not split; show the final text |

## Performance

- The engine pauses when the document is hidden by default (`pauseOnDocumentHidden`, `animejs:src/engine/engine.js`).
- Prefer `x`, `y`, `scale`, `rotate`, `opacity`. Animating `d`, `points`, `innerHTML` or layout costs main-thread work.
- `morphTo` with a precision samples `getPointAtLength` for every point of both paths at start; keep paths simple.
- Use `waapi.animate` for long, simple transforms on busy pages.

## When not to use

A CSS transition, `@starting-style` or a CSS scroll timeline covers hover, entrance and progress effects with no script.
In a React app that needs exit animations or shared layout, Motion fits the component model better. Choose Anime.js for
framework-free SVG work, timelines, draggables or layout transitions; see `choosing-a-ui-stack-2026`.

## Licence and reuse

MIT (`animejs:LICENSE.md`). The library also integrates with a visual editor that is a separate product; its terms were
not reviewed here. Depend on the `animejs` package; do not vendor `src/`.

## Related

Patterns `anime-svg-line-draw`, `anime-svg-shape-morph`, `anime-auto-layout-transition`, `anime-draggable-snap`,
`anime-scroll-observer`, `anime-text-split-stagger`. Recipe `animejs-svg-line-draw`.
