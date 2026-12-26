---
title: "Magic UI"
kind: component-library
summary: "Magic UI: MIT animated components installed through a shadcn registry; verified behaviour of border beam, animated beam, globe, animated list, marquee, scroll progress and number ticker, including which of them ignore reduced motion."
source_ids: [magicui]
pattern_ids: [magicui-border-beam, magicui-animated-beam, magicui-webgl-globe, magicui-live-activity-feed, magicui-scroll-progress-bar, magicui-marquee-logo-wall, magicui-number-ticker]
updated: "2026-12-25"
---

# Magic UI

Animated marketing-page components for React and Tailwind, mostly built on Motion, which the shadcn
CLI copies into your project out of the `@magicui` registry (`https://magicui.design/r/{name}.json`). MIT, copyright Magic UI
(`magicui:LICENSE.md`). The repository has no package version; pin the commit you copied from. It ships its own agent
skill (`magicui:skills/magic-ui/SKILL.md`, with `components.md` and `recipes.md` references) that says to preview with
`--dry-run` before writing.

## Behaviour verified in source

| Component | How it works | Dependencies | Reduced motion |
|---|---|---|---|
| `border-beam` | a `motion.div` following `offsetPath` around the box, infinite, 6 s | motion | hidden with `motion-reduce:hidden` |
| `animated-beam` | SVG quadratic path between two element refs, re-measured by `ResizeObserver`, animated gradient, `aria-hidden` | motion | static gradient |
| `globe` | `cobe` WebGL canvas, rotates every frame, drag to spin | cobe ^0.6.4, motion | none |
| `animated-list` | reveals children one at a time (default 1000 ms) with spring and layout | motion | none |
| `marquee` | CSS keyframes, content repeated 4 times, copies `aria-hidden`, optional pause on hover and focus | CSS | `motion-reduce:animate-none` |
| `scroll-progress` | fixed bar with `scaleX` bound to `useScroll` | motion | none |
| `number-ticker` | spring motion value writes `textContent` once in view | motion | none |

Files are under `magicui:apps/www/registry/magicui/`, dependencies in `magicui:apps/www/registry/registry-ui.ts`. Of 81
component files, 32 mention reduced motion at all; check each one you add rather than assuming.

## Reduced-motion alternatives for the effects without one

Read the preference with a `matchMedia` listener (`useReducedMotion()` from `motion/react` reads it once, when the component mounts) and branch: render a static
globe image instead of the `Globe` canvas; render every activity item at once instead of `animated-list`; print the final
formatted number instead of `number-ticker`; hide the decorative `scroll-progress` bar.

## Pitfalls

- Every infinite effect keeps the compositor or GPU busy, and the globe keeps rendering off screen. Pause or unmount with
  `IntersectionObserver` and add a static fallback.
- `scroll-progress` sets `origin-left`, so on a right-to-left page the bar grows against the reading direction: pass
  `className="rtl:origin-right"`.
- Marquee copies are `aria-hidden` but not `inert`, so links or buttons inside them stay in the tab order. Keep marquee
  content non-interactive, or set `inert` on the copies.
- `number-ticker` starts from 0: the server-rendered text and what a screen reader meets before the animation is the start
  value. For live figures prefer `number-flow` (`knowledge/components/number-flow.md`).
- `animated-list` is a demo of arriving notifications, not an accessible log. Use your own list with `aria-live` for real
  events.

## When not to use

Product surfaces where users work all day, performance-budgeted landing pages that need no motion, and any page that would
need more than one or two of these effects in one viewport.

## Licence and reuse

MIT: keep the copyright notice with substantial copies. `cobe` and `motion` have their own licences.

## Related

Patterns `magicui-border-beam`, `magicui-animated-beam`, `magicui-webgl-globe`, `magicui-live-activity-feed`,
`magicui-scroll-progress-bar`, `magicui-marquee-logo-wall`, `magicui-number-ticker`. Recipe
`magicui-border-beam-with-fallback`.
