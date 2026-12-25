# Responsive design

Make layout, type, imagery and effects work from a 320 px phone to a wide desktop by letting components respond to their own space.

Load this when writing CSS for a section, adapting a desktop-first effect, or verifying responsive behaviour. Condensed recipes:
[responsive layouts playbook](../patterns/responsive-layouts.md). Values marked "heuristic" are starting points.

## Order of preference

Use the first that solves the problem.

1. **Intrinsic layout**, no breakpoint: `flex-wrap`, `repeat(auto-fit, minmax(min(100%, 16rem), 1fr))`, `clamp()`, `min()`,
   `max-width` in `ch`.
2. **Container queries** for anything reused: cards, tiles, tables, forms. The component adapts to its slot, not the device.
3. **Media queries** for page structure (navigation, columns, sidebar) and input capability.
4. **JavaScript measurement** only for what CSS cannot express.

```css
.panel { container: panel / inline-size; }
.panel__body { display: grid; gap: var(--space-4); }
@container panel (min-width: 36rem) { .panel__body { grid-template-columns: 2fr 1fr; } }
```

`inline-size` containment means the container cannot size itself from its content's width: give it a width from layout. Container
units (`cqi`) scale type or padding to the slot (check Baseline for your targets).

## Authoring rules

- `<meta name="viewport" content="width=device-width, initial-scale=1">` (eval RESP-001); never block zoom.
- Mobile-first unless the project already is desktop-first: base CSS is the narrow layout.
- Add a breakpoint where the layout breaks, not at a device width; reuse the project's tokens.
- Logical properties (`margin-inline`, `padding-block`, `inset-inline`, `text-align: start`) keep RTL correct.
- Flex and grid children that hold text need `min-width: 0`; long strings `overflow-wrap: anywhere` or `hyphens: auto` with `lang`.
- `min-height`, not `height`, around text. Avoid `100vw` (includes scrollbar width).
- Reflow at 320 CSS px and 400% zoom without two-axis scrolling (WCAG 1.4.10); data tables and maps are the exceptions.

## Fluid type and space

`clamp(min, rem + vw, max)`, always keeping a `rem` part so zoom works (1.4.4). Keep the largest within about 2.5 times the smallest
for predictability. Fluid for display type and section padding; fixed `rem` steps for UI and dense screens. Derive spacing from the same
scale ([design principles](design-principles.md)).

## Viewport units and safe areas

- `100vh` overshoots on mobile browsers with collapsing bars. `svh` for must-fit (pinned stages), `dvh` for tracking the visible
  area, `lvh` for backgrounds; keep a `vh` line first for older browsers. Eval RESP-003 flags bare `100vh`.
- Notched and rounded screens: `viewport-fit=cover`, then pad with `env(safe-area-inset-*)`, including fixed bottom bars.
- The on-screen keyboard shrinks the visual viewport: keep fixed footers and dialogs usable with it open; `scroll-margin` for
  focused fields.

## Input capability, not screen size

| Query | Use |
| --- | --- |
| `(hover: hover) and (pointer: fine)` | hover styling, cursor effects, dense rows |
| `(pointer: coarse)` | larger targets (44 px) and spacing |
| `(any-pointer: coarse)` | hybrid laptops with touch: do not shrink targets |
| `(max-height: 30rem)` | short landscape phones; drop sticky bars |

Never put information or actions behind hover only. Touch targets 24 px minimum, 44 recommended. Inputs at 16 px or more.
Do not hijack wheel or touch scrolling ([Lenis](../../../knowledge/animations/lenis.md) leaves touch native unless `syncTouch`).

## Scroll containment and touch gestures

- `overscroll-behavior: contain` on every scroller that sits inside or over a page (drawer, sheet, dialog body, chat or log pane,
  side panel; `overscroll-behavior-x` on a carousel): reaching its end then does not scroll the page behind or navigate back.
- A modal `dialog` does not stop the page scrolling: add `:root:has(dialog:modal) { overflow: hidden; }`.
- `touch-action` says which gestures the browser keeps: `pan-y` on a horizontal drag or swipe area so the page still scrolls,
  `none` only on a handle or canvas that needs both axes, never on the page; `manipulation` on controls tapped repeatedly.

## Images and media

- Intrinsic `width` and `height` or `aspect-ratio` on every image (PERF-001).
- `srcset` plus `sizes` for resolution, `<picture>` for art-directed crops, `object-fit` inside fixed boxes.
- Never lazy-load or animate in the LCP image. Video backgrounds: poster, `muted playsinline`, none for reduced motion or
  data-saver.
- Do not reuse media shipped inside upstream repositories ([source usage](source-usage.md)).

## Data and navigation on small screens

Do not shrink a desktop table: scroll it inside its own container with a sticky first column, collapse to cards with labelled
values, or let people choose columns ([tables](../patterns/tables-and-data-density.md)). Collapse navigation into a modal drawer or
bottom bar with the current location visible ([navigation](../patterns/navigation.md)). Design a deliberate single-column
composition for every experimental desktop layout; do not let it collapse by accident.

## Heavy effects on small devices

| Effect | Small-screen treatment |
| --- | --- |
| WebGL backgrounds | static layer below about 768 px or without a fine pointer; one canvas; pixel ratio capped |
| R3F scenes | lazy mount, `dpr` cap, render on demand, poster ([[r3f-lazy-canvas-webgl-fallback]]) |
| Pinned scroll | wide screen with fine pointer only; stacked sections below |
| Glass refraction | plain CSS glass ([[liquid-glass-css-fallback]]) |
| Cursor trails, physics | do not mount |

Combine `matchMedia` for width, pointer and motion with `saveData` where present (Chromium). Throttled DevTools only approximates a
phone.

## Widths to inspect

| Width | Look for |
| --- | --- |
| 320 | reflow, clipped text, horizontal scroll |
| 375 | one-column flow, tap targets, nav, first-screen content |
| 768 | awkward in-between grids, orphan cards, nav switch |
| 1280 | intended composition, line length, alignment |
| 1920 | max width, centring, upscaled images, stretched backgrounds |

Also a short landscape height, 200% zoom, and a reduced-motion pass. Detect overflow with
`document.documentElement.scrollWidth > document.documentElement.clientWidth`.

## Checklist before saying done

- [ ] Viewport meta present; narrow layout written first or preserved
- [ ] Components adapt by container; no overflow at 320, 375, 768, 1280, 1920
- [ ] Fluid sizes keep a `rem` term; `svh`/`dvh` where height matters; safe areas handled
- [ ] Hover-only interactions have touch and keyboard paths
- [ ] Images sized and responsive; LCP eager
- [ ] Heavy effects gated with static fallbacks

## Common mistakes

- Designing at 1280 and squeezing; breakpoints copied from device lists.
- `vw`-only font sizes; fixed-height text boxes; bare `100vh`.
- Sniffing user agents instead of capability.
- Tooltips as the only label; hover menus with no tap path.
- Checking one desktop width.

## Related

Patterns: [[astryx-responsive-layout-primitives]], [[astryx-card-and-grid-collections]], [[gsap-match-media-reduced-motion]],
[[style-bento-layouts]], [[r3f-adaptive-resolution-performance]].
References: [layout](layout-composition.md), [typography](typography.md), [accessibility](accessibility.md),
[performance](performance.md). Notes: [scroll storytelling](../../../knowledge/animations/scroll-storytelling.md),
[heavy backgrounds](../../../knowledge/implementation-recipes/react-bits-heavy-background-budget.md).
