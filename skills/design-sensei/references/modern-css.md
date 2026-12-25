# Modern CSS: native before libraries

Load this before adding a JavaScript library for layout, theming, forms, overlays or motion.

Statuses come from the web-features data (commit 45d176f, dated 2026-12-18), read 2026-12-24. They move: re-check before promising support. "Newly" means all major engines support it since that date; "widely" means 30 months or more; "limited" means at least one major engine lacks it.

## Prefer native over a library when

- The browser gives behaviour you would otherwise rebuild: focus return, Escape, light dismiss, scroll snapping, keyboard semantics.
- Every state is reachable without the feature: the fallback is the finished content, an instant change or a plain layout.
- The motion is a transition between two states, or a reveal or progress tied to scroll.
- Reach for a library instead when you need interruptible motion with velocity, pinned multi-step timelines, gestures, or behaviour your target browsers lack and users cannot do without.
- A missing feature must never hide content. Guard with `@supports` and keep defaults visible.

## Status and fallbacks

| Feature (web-features id) | Replaces | Baseline | Fallback |
| --- | --- | --- | --- |
| Scroll-driven animations (`scroll-driven-animations`) | reveal and progress libraries | newly 2026-10 | finished state by default |
| Scroll-triggered animations | one-shot observers | limited | `IntersectionObserver` |
| View transitions, same document | FLIP helpers | newly 2025-10 | instant swap |
| View transitions, cross document | router added only for fades | newly 2026-12 | plain navigation |
| `@starting-style`, `allow-discrete` | mount timers | newly 2024-08 | appears instantly |
| `popover` | dropdown libraries | newly 2025-01 | `details` or script |
| Anchor positioning | floating-position libraries | newly 2026-12 | centred popover |
| `dialog` | modal and focus-trap libraries | widely | none needed |
| Invoker commands | open and close handlers | newly 2025-12 | a few lines of script |
| Container queries | resize observers for layout | widely 2025-08 | media queries |
| `:has()` | state classes set by script | widely 2026-06 | class toggle |
| Scroll-state queries | stuck detection | limited | `IntersectionObserver` |
| `light-dark()` | duplicated dark stylesheet | widely 2026-11 | `prefers-color-scheme` |
| `oklch()`, `color-mix()` | preprocessor colour maths | widely 2025-11 | precomputed tokens |
| Relative colour | script palettes | newly 2024-09 | precomputed tokens |
| `contrast-color()` | black or white picking script | newly 2026-04 | explicit token |
| `@property` | script value tweening | newly 2024-07 | value snaps |
| `linear()` easing | spring solvers for fixed motion | widely 2026-06 | `cubic-bezier()` |
| `text-wrap: balance` | balancing scripts | widely 2026-11 | normal wrap |
| `text-wrap: pretty` | manual rag edits | limited | normal wrap |
| `text-box` | cap-height padding hacks | newly 2026-08 | padding |
| `field-sizing` | autosize scripts | newly 2026-06 | `scrollHeight` |
| `interpolate-size` | height measuring | limited | grid `0fr` to `1fr` |
| `sibling-index()` | index variables set by script | newly 2026-08 | inline `--i` |
| `details name`, `::details-content` | accordion libraries | newly 2024-09, 2025-09 | panels open independently |
| `content-visibility` | render deferral scripts | newly 2025-09 | renders normally |
| Scroll snap | slider libraries | widely | none needed |
| `::scroll-button()`, `::scroll-marker` | carousel controls | limited | real buttons |
| Customizable `select` | select libraries | limited | native `select` |
| WebGPU | n/a | limited | WebGL2 or CSS (see `shaders-and-webgl.md`) |

## Layout and theming snippets

Container query and `:has()` ([[container-query-card]], [[has-parent-state]]):

```css
.slot { container-type: inline-size; }
.card { display: grid; gap: 1rem; border: 2px solid transparent; }
@container (inline-size > 28rem) { .card { grid-template-columns: 10rem 1fr; } }
.card:has(input:checked) { border-color: var(--brand, Highlight); }
```

Colour tokens ([[light-dark-oklch-tokens]]):

```css
:root {
  color-scheme: light dark;
  --brand: oklch(55% 0.18 264);
  --surface: light-dark(oklch(98% 0.01 264), oklch(22% 0.02 264));
  --tint: color-mix(in oklch, var(--brand) 14%, var(--surface));
  --brand-hover: oklch(from var(--brand) calc(l - 0.08) c h);
}
```

Type and forms ([[text-wrap-balance-headings]], [[auto-growing-textarea-field-sizing]]):

```css
h1, h2 { text-wrap: balance; }
p { text-wrap: pretty; }
textarea { field-sizing: content; min-block-size: 3lh; max-block-size: 10lh; }
```

Long pages ([[content-visibility-long-pages]]):

```css
.section { content-visibility: auto; contain-intrinsic-size: auto 40rem; }
```

Stuck header ([[sticky-header-scroll-state]]):

```css
header { position: sticky; top: 0; container-type: scroll-state; }
@container scroll-state(stuck: top) { header > nav { box-shadow: 0 4px 16px rgb(0 0 0 / .15); } }
```

Accordion ([[accordion-interpolate-size]]):

```css
:root { interpolate-size: allow-keywords; }
details::details-content { block-size: 0; overflow: clip; transition: block-size .25s, content-visibility .25s allow-discrete; }
details[open]::details-content { block-size: auto; }
@media (prefers-reduced-motion: reduce) { details::details-content { transition: none; } }
```

Layout recipes, tested in Chromium 159: [scroll reveal](../../../knowledge/implementation-recipes/native-scroll-reveal-and-progress.md), [cards, `:has()` and tokens](../../../knowledge/implementation-recipes/native-container-cards-has-and-tokens.md), [form and text polish](../../../knowledge/implementation-recipes/native-form-and-text-polish.md), [sticky header](../../../knowledge/implementation-recipes/native-sticky-header-scroll-state.md), [accordion](../../../knowledge/implementation-recipes/native-accordion-and-disclosure.md), [carousel](../../../knowledge/implementation-recipes/native-scroll-snap-carousel.md). Other engines were not tested here.

## Motion and overlays

Every snippet needs a reduced-motion path, shown or noted.

### Scroll reveal and progress

[[css-scroll-reveal-view-timeline]], [[css-scroll-progress-bar]]. Declare the timeline after the `animation` shorthand.

```css
@media (prefers-reduced-motion: no-preference) {
  @supports (animation-timeline: view()) {
    .card { animation: reveal linear both; animation-timeline: view(); animation-range: entry 0% entry 100%; }  /* finishes at page bottom too */
    @keyframes reveal { from { opacity: 0; translate: 0 2.5rem; } }
  }
}
.progress { display: none; }                     /* <div class="progress" aria-hidden="true"> */
@media (prefers-reduced-motion: no-preference) {
  @supports (animation-timeline: scroll()) {
    .progress { display: block; position: fixed; inset: 0 0 auto; block-size: 4px; background: var(--brand, CanvasText);
      transform-origin: 0 50%; animation: grow linear both; animation-timeline: scroll(root block); }
    @keyframes grow { from { scale: 0 1; } }
  }
}
```

### View transitions

[[same-document-view-transition]], [[shared-element-morph-view-transition-name]]:

```js
const still = matchMedia('(prefers-reduced-motion: reduce)');
function swap(update) {
  if (!document.startViewTransition || still.matches) return update();
  return document.startViewTransition(update);
}
```

[[cross-document-view-transition-mpa]] (put on both pages):

```css
@view-transition { navigation: auto; }
@media (prefers-reduced-motion: reduce) { @view-transition { navigation: none; } }
.brand { view-transition-name: brand; }
```

### Popover, anchor and entry and exit

[[popover-menu-starting-style]], [[popover-anchor-tooltip]]:

```css
#menu { opacity: 0; translate: 0 -.5rem;
  transition: opacity .15s, translate .15s, overlay .15s allow-discrete, display .15s allow-discrete; }
#menu:popover-open { opacity: 1; translate: 0 0; }
@starting-style { #menu:popover-open { opacity: 0; translate: 0 -.5rem; } }
#trigger { anchor-name: --trigger; }
@supports (position-area: block-end) {
  #menu { position-anchor: --trigger; position-area: block-end span-inline-end;
    position-try-fallbacks: flip-block; inset: auto; margin: .25rem 0 0; }
}
@media (prefers-reduced-motion: reduce) { #menu { transition: none; translate: none; } }
```

```html
<button id="trigger" popovertarget="menu">Options</button>
<div id="menu" popover>...</div>
```

### Dialog and invoker commands

[[dialog-enter-exit-discrete]], [[invoker-commands-declarative-controls]]:

```html
<button commandfor="confirm" command="show-modal">Delete</button>
<dialog id="confirm" aria-labelledby="t"><h2 id="t">Delete?</h2>
  <button commandfor="confirm" command="close">Cancel</button></dialog>
```

```css
dialog { opacity: 0; transition: opacity .2s, overlay .2s allow-discrete, display .2s allow-discrete; }
dialog[open] { opacity: 1; }
@starting-style { dialog[open] { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { dialog { transition: none; } }
```

Engines without invoker commands (`'commandForElement' in HTMLButtonElement.prototype` is false) need the small click handler in the recipe.

### Spring easing and stagger

[[css-spring-linear-easing]], [[stagger-sibling-index]]:

```css
:root { --spring: linear(0, 0.099, 0.307, 0.533, 0.728, 0.873, 0.967, 1.02, 1.043, 1.046, 1.04, 1.03, 1.019, 1.011, 1.005, 1.001, 1); }
.knob { transition: translate 280ms var(--spring); }
/* one list you choose, never bare li; the cap keeps a long list from waiting seconds */
.stagger > li { --delay: min(calc(var(--i, 0) * 40ms), 400ms); animation: rise .4s ease-out var(--delay) both; }
@supports (z-index: sibling-index()) { .stagger > li { --delay: min(calc((sibling-index() - 1) * 40ms), 400ms); } }
@keyframes rise { from { opacity: 0; translate: 0 .75rem; } }
@media (prefers-reduced-motion: reduce) { .knob { transition: none; } .stagger > li { animation: none; } }
```

Motion recipes, tested in Chromium 159: [view transition](../../../knowledge/implementation-recipes/native-view-transition-same-document.md), [cross-document](../../../knowledge/implementation-recipes/native-cross-document-view-transition.md), [popover menu](../../../knowledge/implementation-recipes/native-popover-menu-with-anchor.md), [dialog](../../../knowledge/implementation-recipes/native-dialog-with-invoker-commands.md), [spring and stagger](../../../knowledge/implementation-recipes/native-spring-easing-and-stagger.md). Notes: [scroll-driven](../../../knowledge/animations/css-scroll-driven-animations.md), [view transitions](../../../knowledge/animations/view-transitions.md), [enter and exit](../../../knowledge/animations/native-enter-exit-and-anchoring.md). GSAP stays the choice for pinned sequences: `knowledge/animations/gsap.md`.
