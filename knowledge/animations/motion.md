---
title: "Motion (motion, framer-motion)"
kind: animation
summary: "Motion 15.0.3 for React and plain JavaScript: entry points, lazy layout and drag code, AnimatePresence, layout and layoutId, Reorder keyboard support, scroll APIs, springs and what reduced motion does by default, read from source."
source_ids: [motion]
pattern_ids: [motion-presence-exit, motion-shared-layout-indicator, motion-layout-animation, motion-drag-reorder, motion-scroll-linked-progress, motion-in-view-reveal, motion-spring-presets, motion-gesture-feedback, motion-view-transition, motion-reduced-motion-policy]
updated: "2026-12-25"
---

# Motion (motion, framer-motion)

Motion is an MIT animation library for React and plain JavaScript, the successor name of Framer Motion. Version 15.0.3
in `motion:packages/motion/package.json`; `framer-motion` carries the same version and `motion` depends on it. Peer
dependencies are React and React DOM 18 or 19 (optional for the vanilla API). The README says to import from
`motion/react` instead of `framer-motion` (`motion:packages/motion/README.md`).

## Entry points (`motion:packages/motion/package.json` exports)

| Import | What you get |
|---|---|
| `motion` | Vanilla `animate`, `scroll`, `inView`, `stagger`, `animateLayout`, `animateView` and the motion value utilities (`motion:packages/framer-motion/src/dom.ts`). |
| `motion/mini` | A smaller `animate` built on WAAPI. |
| `motion/react` | `motion` components, `AnimatePresence`, `LayoutGroup`, `MotionConfig`, `Reorder`, hooks. Layout and drag code is fetched when first needed (`motion:packages/motion/src/react.ts`). |
| `motion/react-sync` | The same API with every feature bundled and nothing fetched, for single-file builds (`motion:packages/motion/src/react-sync.ts`). |
| `motion/react-m` | The lighter `m` components, used with `LazyMotion` and `domAnimation` or `domMax`. |
| `motion/react-animate-view` | `AnimateView`, for React 19.3 and up (`motion:packages/framer-motion/src/components/AnimateView/index.tsx`). |

15.0.0 moved `layout` and `drag` to on-demand loading; its changelog says this makes the initial bundle about 30% smaller
(`motion:CHANGELOG.md`, their figure). The cost: the first layout change or drag can happen before the code arrives. Call
`preloadFeatures()` (exported from `motion/react`) before the first interaction that needs it, or use `react-sync`
(`motion:packages/framer-motion/src/render/components/motion-async/proxy.ts`).

## Reduced motion: off by default

No other fact about Motion matters more in a design review.

- `MotionConfigContext` defaults to `reducedMotion: "never"` (`motion:packages/framer-motion/src/context/MotionConfigContext.tsx`),
  so `motion` components animate fully even if the operating system requests less motion.
- Wrap the app in `<MotionConfig reducedMotion="user">`. Then transform, size and position values (`x`, `y`, `scale`,
  `rotate`, `width`, `height`, `top`, `left`, ...) and layout animations jump to their end value, while opacity and
  colour still animate (`motion:packages/motion-dom/src/animation/interfaces/visual-element-target.ts`,
  `motion:packages/motion-dom/src/render/utils/keys-position.ts`).
- The setting is read once per element, when it mounts (`motion:packages/motion-dom/src/render/VisualElement.ts`): switching
  it on an open page left a mounted `layout` animation running (Chromium, 15.0.3). For live changes pass
  `layout`/`transition` from your own `matchMedia` listener
  ([recipe](../implementation-recipes/reduced-motion-paths-for-library-effects.md)).
- `useReducedMotion()` returns the preference, but reads it once when the component mounts, despite its doc comment
  saying it updates (`motion:packages/framer-motion/src/utils/reduced-motion/use-reduced-motion.ts`).
- `useAnimate` follows the `MotionConfig` setting (`motion:packages/framer-motion/src/animation/hooks/use-animate.ts`).
- The vanilla `animate()` on an element no component owns applies no default; pass `{ reduceMotion: true }` from your own
  `matchMedia` check (`motion:packages/motion-dom/src/animation/animate/effects.ts`). Read from source, not run.

Alternative for view transitions, which `MotionConfig` does not cover: skip the transition
(`if (matchMedia('(prefers-reduced-motion: reduce)').matches) update(); else animateView(update).layout()`), or keep it
and set `::view-transition-group(*) { animation: none; }` under the same media query so content swaps without movement.
Keep the chained call: a bare `animateView(update)` applies the update with no transition, because Motion switches the
page's own layer off until `.layout()`, `.enter()`, `.add()` or another builder method asks for one
(`motion:packages/motion-dom/src/view/start.ts`; run in headless Chromium 159 with `motion` 15.0.3 for `.layout()` and
`.enter().exit()`).

## Core React APIs

| Need | API | Facts |
|---|---|---|
| Enter and exit | `AnimatePresence` with `exit` | Direct children need unique `key`. `mode` is `"sync"` (default), `"wait"` or `"popLayout"`; also `initial`, `custom`, `onExitComplete`, `propagate` (`motion:packages/framer-motion/src/components/AnimatePresence/types.ts`). |
| Layout changes | `layout`, `layoutId` | `layout` is `true`, `"position"`, `"size"`, `"preserve-aspect"`, `"x"` or `"y"`. Two elements with one `layoutId` animate between each other. `layoutScroll` for scrolling ancestors, `layoutRoot` for fixed or sticky roots (`motion:packages/motion-dom/src/node/types.ts`). |
| Scope shared layout | `LayoutGroup` | `id` namespaces `layoutId`s, so two tab bars do not share an indicator (`motion:packages/framer-motion/src/components/LayoutGroup/index.tsx`). |
| Drag to reorder | `Reorder.Group`, `Reorder.Item` | `values` and `onReorder(newOrder, moved)`; renders `ul` and `li` by default (`motion:packages/framer-motion/src/components/Reorder/Group.tsx`). `Reorder.Board` moves items between lists. |
| Scroll linking | `useScroll`, `useTransform`, `useSpring` | `useScroll({ target, container, offset })` returns `scrollY` and `scrollYProgress` among others; uses a native scroll or view timeline when the browser and offsets allow (`motion:packages/framer-motion/src/value/use-scroll.ts`). |
| In view | `whileInView`, `viewport`, `useInView` | `viewport: { once, amount, margin, root }`; `useInView(ref, { once, amount })` for logic (`motion:packages/framer-motion/src/utils/use-in-view.ts`). |
| Gestures | `whileHover`, `whileTap`, `whileFocus`, `drag` | `dragConstraints`, `dragElastic`, `dragListener={false}` with `useDragControls` for a drag handle. |
| Imperative | `useAnimate`, `animate` | Sequences and controls outside the render cycle. |
| Offscreen | `usePageInView`, `useAnimationFrame` | Pause work when the tab is hidden. |

`AnimatePresence` adds the `inert` attribute to exiting elements from 15.0.0, so leaving content cannot be focused or
clicked (`motion:CHANGELOG.md`, `motion:packages/framer-motion/src/components/AnimatePresence/PopChild.tsx`).

### Reorder and the keyboard

`Reorder.Item` is focusable with one tab stop per group. Space grabs and drops, arrows move focus or the grabbed item,
Home and End go to the ends and Escape restores the order; keys with modifiers or from children are ignored
(`motion:packages/framer-motion/src/components/Reorder/Group.tsx`). The changelog dates this to 14.6.0. The component adds
no ARIA instructions or live announcements (none in `components/Reorder`), so add them yourself (recipe
`motion-drag-reorder-accessible`).

## Springs and transitions

Spring options: `stiffness` (default 100), `damping` (default 10), `mass` (a number or `"auto"`), or the friendlier
`bounce` (0 to 1) with `duration` or `visualDuration` (seconds until it looks arrived). Setting `stiffness`, `damping` or
`mass` overrides `bounce` and `duration` (`motion:packages/motion-dom/src/animation/types.ts`). Set a tree default with
`<MotionConfig transition={...}>`, stagger children with `delayChildren: stagger(0.05)`.

## Performance

- Prefer `transform` and `opacity`. `layout` measures the DOM on each change and corrects scale distortion, so use
  `layout="position"` for text and avoid `layout` on very large lists (`motion:packages/motion-dom/src/projection/node/create-projection-node.ts`).
- Motion values update the DOM without React re-renders; do not copy `scrollYProgress` into state on every frame.
- `LazyMotion` with `m` and `strict` keeps a feature set small (`motion:packages/framer-motion/src/components/LazyMotion/index.tsx`).

## Pitfalls

- A child of `AnimatePresence` without a stable `key`, or an `AnimatePresence` that itself unmounts, plays no exit.
- `mode="popLayout"` needs a child that forwards its ref to a DOM element. The exiting element is placed absolutely
  relative to its `offsetParent`, so give the list container `position: relative`
  (`motion:packages/framer-motion/src/components/AnimatePresence/PopChild.tsx`).
- Do not transition the same property with CSS and Motion; they fight.
- `whileInView` with `initial={{ opacity: 0 }}` hides content until script runs. Keep server output readable.
- `motion` components run on the client. In a React Server Component import `* as motion from "motion/react-client"`
  or move the animated part into a client component (`motion:packages/motion/src/react-client.ts`).

## When not to use

A hover or focus transition, a single fade or a marquee is CSS. An entrance or exit in a browser with `@starting-style`
can be CSS too (recipe `base-ui-css-enter-exit`). Use Motion when you need interruptible springs, exit animation in
React, layout or shared element transitions, gestures, or scroll values in React. GSAP (custom licence) suits long
scripted timelines; see `choosing-a-ui-stack-2026`.

## Licence and reuse

MIT, copyright Motion B.V. (`motion:LICENSE.md`): attribution and notice required when you redistribute the code. Depend on
the npm package. Motion+ and other paid products linked from the README are not covered here.

## Related

Patterns `motion-presence-exit`, `motion-shared-layout-indicator`, `motion-layout-animation`, `motion-drag-reorder`,
`motion-scroll-linked-progress`, `motion-in-view-reveal`, `motion-spring-presets`, `motion-gesture-feedback`,
`motion-view-transition`, `motion-reduced-motion-policy`. Recipes `motion-presence-and-tab-indicator`,
`motion-drag-reorder-accessible`, `native-scroll-reveal-and-progress`.
