# Performance

Keep a distinctive interface inside its budget: Core Web Vitals, what causes each, what to measure, the fix order, and what
`design-sensei eval` can and cannot see. Load this when adding any dependency, animation, canvas, font or large image, and before
saying done.

## Budgets and vitals

`design-sensei config show --project .` prints `performance_budget`: `initial_js_kb` 200 (gzipped first-render JS), `lcp_ms` 2500,
`cls` 0.1, `max_webgl_canvases` 1. A budget outranks an effect.

Core Web Vitals "good" thresholds at the 75th percentile: **LCP at most 2.5 s, INP at most 200 ms, CLS at most 0.1**. INP (which
replaced FID) covers the whole visit, so every interaction counts, not just the first. Lab tools approximate these; they are not
field data.

## LCP

- Name the LCP element (usually hero image or headline) and ship it in the HTML; do not build it in script or hide it for an
  entrance animation.
- Image LCP: `fetchpriority="high"`, never `loading="lazy"`; `srcset` and `sizes` so phones do not download desktop files; modern
  formats. A CSS background image cannot be discovered early: use `<img>`, or preload it.
- Text LCP: fonts with `font-display: swap` or `optional`, preloaded only if above the fold.
- Cut render-blocking CSS and synchronous scripts in the head; defer or lazy-load the rest.
- Below the fold, `loading="lazy"` on images and `content-visibility: auto` on long sections, with `contain-intrinsic-size` so
  scrollbars stay stable (check Baseline). Never apply either to above-fold content.

## CLS sources

| Cause | Fix |
| --- | --- |
| Images, video, iframes, ads, embeds without size | `width`/`height` or `aspect-ratio`; reserve a `min-height` slot |
| Font swap changes metrics | fallback face with `size-adjust` and metric overrides ([typography](typography.md)) |
| Late-loaded banners, notices, cookie bars pushing content | overlay them or reserve the space from the start |
| Skeletons smaller than content | skeleton at the content's size and line height |
| Changing numbers and labels | `tabular-nums`, fixed width for the longest label |
| Data refetch collapsing a list to a spinner | keep previous data while loading |

The element reported as moving is usually pushed by something above or beside it: find what changed size.

## INP and main thread

- Keep handlers short. Show visual feedback first, then do the work: `requestAnimationFrame` or yield (`scheduler.yield` where
  available, otherwise `setTimeout`; check Baseline).
- Avoid layout reads inside scroll or pointer handlers, and interleaved reads and writes. No per-frame framework state.
- Virtualise or `content-visibility` long lists; debounce expensive filtering; move heavy computation to a worker.
- Splitting text into thousands of characters inflates the DOM and style cost.

## JavaScript and third parties

- Count first-render gzipped JS from the build output. Native and CSS first; one animation system; no whole-library imports
  (`gsap/all`, entire icon sets).
- GSAP core plus ScrollTrigger is about 46 kB gzip ([GSAP note](../../../knowledge/animations/gsap.md), UMD builds; yours differs).
  three.js with R3F will not fit 200 kB: lazy-load it.
- Lazy-load below-fold and interaction-only code. Third-party tags (analytics, chat, video embeds) are often the largest cost: list
  them, load after interaction or idle, use a facade for heavy embeds, and ask before adding one.
- Navigation speed: `prefetch`/prerender via the Speculation Rules API where supported (Chromium; check Baseline), never for pages
  with side effects.

## GPU budget

| Control | Guidance |
| --- | --- |
| Canvases | one live at a time; `max_webgl_canvases` |
| Pixel ratio | `Math.min(devicePixelRatio, 1.5)` for full-viewport shaders, 2 otherwise |
| Frame rate | 30 fps is enough for ambient motion; render on demand when static |
| Offscreen | pause when not visible or tab hidden |
| Mount | after first paint, near the viewport; static layer underneath is the LCP candidate |
| Teardown | release context and buffers |

Gate heavy effects by reduced motion, coarse pointer or narrow width, and `saveData` where exposed (Chromium). Detail:
[shaders](shaders-and-webgl.md), [3D](three-dimensional-design.md).

## Animation and compositing

Animate `transform` and `opacity`. `backdrop-filter` and large blurs repaint on scroll; test on a mid-range phone. `will-change`
only briefly. Scroll-driven CSS keeps work off the main thread compared with scroll listeners.

## Triage order

Re-measure after each step: (1) baseline: LCP element, CLS, JS size, canvas count, device profile; (2) LCP; (3) JS weight and third
parties; (4) layout shift; (5) main thread and INP; (6) GPU; (7) animation leaks and offscreen loops.

## What `design-sensei eval` checks

A static source linter: it never runs the page. `--rules` lists every rule; `--select` and `--ignore` take ids or prefixes such
as `PERF,MOT-004`. Relevant here: images without reserved space (PERF-001), many `will-change` (PERF-003), canvases over budget
(PERF-004), WebGL while disabled (PERF-005), uncapped pixel ratio (PERF-006), dependencies outside `allowed_dependencies`
(PERF-007), font display and loading (PERF-008, PERF-011, PERF-012, TYPO-003), a lazy or unhinted hero image (PERF-009,
PERF-010), `100vh`, small field text, small targets and fixed widths (RESP-003 to RESP-006), and layout-property animation,
`transition: all`, missing cleanup, unguarded smooth scrolling and over-budget motion (MOT-004 to MOT-008). It cannot verify
`initial_js_kb`, `lcp_ms` or `cls`, bundle size, image formats or context loss.

In a browser, [browser-audit.js](../scripts/browser-audit.js) adds what source cannot show: layout shift so far, horizontal
overflow, images without reserved space or lazy above the fold, loaded and failed fonts, running animations and fixed layers
([how to run it](design-qa.md)).

## Measuring

Use a browser tool's Lighthouse or performance trace at a mobile profile with CPU throttling; network panel for transfer sizes;
console for failed assets. Record device profile and whether the number is lab. If no browser tool exists, say so and list what was
not measured. Never report a number you did not measure.

## Checklist before saying done

- [ ] LCP element identified, sized, eager, visible without script
- [ ] Space reserved for every image, embed, canvas, late block
- [ ] First-render JS within budget; heavy code and third parties deferred
- [ ] Handlers do no heavy work; long lists bounded
- [ ] Canvas count, pixel ratio and offscreen pause controlled; static fallback
- [ ] `eval` run; numbers measured or listed as unmeasured

## Common mistakes

- Treating a clean `eval` as a performance review.
- Lazy-loading the hero, or hiding it until a library initialises.
- Three libraries for one reveal; `gsap/all`; whole icon packs.
- Full-viewport canvas at native ratio on phones; loops running offscreen.
- Optimising by guess before finding the LCP element.

## Related

Patterns: [[r3f-adaptive-resolution-performance]], [[r3f-on-demand-rendering]], [[r3f-lazy-canvas-webgl-fallback]],
[[webgl-effect-fallback-and-reduced-motion]], [[react-bits-self-pausing-shader-backgrounds]], [[motion-principles]].
References: [motion](motion-design.md), [accessibility](accessibility.md), [responsive](responsive-design.md), [design QA](design-qa.md).
