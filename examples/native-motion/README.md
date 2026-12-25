# native-motion: six platform features, no dependencies

A static page (HTML, CSS and a short script) that shows six web platform features working, each with its Baseline status and what happens without it. Original work written for this repository. Open `index.html` in a browser.

## Art-direction brief

Written with the method in [art direction](../../skills/design-sensei/references/art-direction.md) before the page was built.

| Item | Decision | Reason |
| --- | --- | --- |
| Design read | Reference page for front-end developers, mode: read | They are deciding whether a library is still needed |
| Audience and feeling | Developers; clear and exact, with no sales tone; they must find a feature, see it work and learn its fallback | |
| Inventory | Real: the feature facts and dates from [modern CSS](../../skills/design-sensei/references/modern-css.md), the page's own behaviour. Pictures: none. Absent: logos, metrics, quotes; none are needed | Nothing is invented |
| Directions considered | A: one committed colour, headline and index first, then a working specimen per feature. B: two-column manual with a sticky index and hairline rules. C: grid of six demo cards | B reads as the newspaper-layout default, C as identical cards. Chose A |
| Colour strategy | Committed: a poppy field (`oklch(66% 0.19 36)`, dark scheme `oklch(44% 0.13 34)`) on a cool neutral ground. Body text on the field: 5.6:1 light, 7.6:1 dark | Not the cream and terracotta or near-black and acid defaults |
| Type | System UI stack, heavy tight headlines against regular body; monospace for code only | No font files; contrast comes from size and weight |
| Layout | The first screen answers the question (six features and their status); each feature pairs explanation with a specimen | |
| Motion | Only where it demonstrates something: scroll-driven bars and progress line, view transitions, popover entrance. All removed or made instant under reduced motion | |
| Dials | variance 5, motion 5 (light scrubbed accents), density 5 | |

## Features and fallbacks

| Feature | Where | Without it |
| --- | --- | --- |
| Scroll-driven animation (`view()`, `scroll()`), behind `@supports` and `prefers-reduced-motion` | top line and the six bars | bars drawn full, no top line |
| Same-document view transition | tile layout and colour scheme switch | instant change (also with reduced motion) |
| `popover`, anchor positioning, `@starting-style` | contents menu and the demo panel | centred panel; without `popover`, ordinary text |
| Container queries | the resizable card | stacked card |
| `light-dark()` with OKLCH tokens | whole page | `prefers-color-scheme` block with hex values |
| `text-wrap: balance` | headings and the comparison | normal wrapping |

Controls that need the script (scheme switch, layout button, width slider) are hidden until it runs.

## What was checked (2026-12-25)

| Check | Result |
| --- | --- |
| `design-sensei eval examples/native-motion` | 0 errors, 0 warnings, no other findings |
| Chromium 159, 375x812 and 1280x800, light and dark, reduced motion on and off | screenshots inspected; no horizontal overflow; no console messages or failed requests |
| `browser-audit.js` in each of those states | no low contrast, small tap targets, missing focus styles, heading or naming issues; the only moving elements are the scroll-driven ones, and none with reduced motion |
| Default font size doubled to 32 px, 320, 360, 768 and 1440 px wide | no horizontal overflow or cut-off text; long words break inside narrow headings |
| Bar ranges | scrolled through the six bars in Chromium 159: each one moves from empty to full over its own range |
| Interactions | contents menu, demo panel (stays with its button while scrolling, closes on Escape, focus returns), layout toggle, width slider, scheme switch by click and arrow key |
| JavaScript disabled | content renders; script-only controls stay hidden |

Not checked: other engines, real devices, screen readers, forced colours, the fallback branches (Chromium 159 supports every feature used, so they were read but not run).
