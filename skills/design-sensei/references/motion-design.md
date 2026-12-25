# Motion design

Decide whether something should move, pick the lowest rung that does the job, time it to the interaction, and keep a path without
movement. Load this before adding any animation, scroll effect or transition.

Timings here are working standards of this skill, informed by [motion principles](../../../knowledge/animations/motion-principles-for-ui.md)
and [scroll storytelling](../../../knowledge/animations/scroll-storytelling.md); only the WCAG rules and `prefers-reduced-motion` are
formal standards.

## Should it move at all

| How often the person triggers it | Motion |
| --- | --- |
| Keyboard shortcuts, command palette, anything used constantly | **none**; animation reads as lag |
| Many times a day (hover, list navigation, tabs) | none or near-instant colour change |
| Occasionally (menu, dialog, drawer, toast) | short transition that shows origin and destination |
| Rarely (first run, success, marketing moment) | room for expression |

Motion needs a job: show where something came from or went, show a state changed, confirm an action, explain a relationship, or
soften a jarring jump. "Looks nice" on a frequent element is not one.

## The ladder

Start at the top and stop at the first rung that works. Each rung down costs code, bytes and cleanup.

| Rung | Use for | Notes |
| --- | --- | --- |
| 0 No animation | keyboard and high-frequency actions | the default for operate screens |
| 1 CSS transitions, `@starting-style`, `transition-behavior: allow-discrete` | hover, press, enter and exit of popovers, dialogs, toasts | interruptible, no JS; check Baseline |
| 2 Scroll-driven CSS (`animation-timeline`), View Transitions | progress and reveal tied to scroll; same-page or page-to-page morphs | progressive enhancement; check Baseline (cross-document transitions are recent) |
| 3 Web Animations API (`element.animate`) | computed values, sequences you must cancel or await | no dependency |
| 4 Motion (`motion` package) | React layout and shared-element animation, exit animation, springs, gestures | `MotionConfig reducedMotion="user"`; check the installed version's docs |
| 5 GSAP or anime.js | long multi-step timelines, scroll choreography, SVG morphing, text splitting | GSAP is `license_review_required`; neither honours reduced motion for you |

Rungs 1 and 2: Baseline status, fallbacks and recipes are in [modern CSS](modern-css.md). Rung 4 patterns:
[[motion-presence-exit]], [[motion-shared-layout-indicator]], [[motion-reduced-motion-policy]]; anime.js:
[[anime-svg-line-draw]], [[anime-scroll-observer]]. Use what the project already ships, one JS animation system per project.

```css
:root { --ease-out: cubic-bezier(0.22, 1, 0.36, 1); }
[popover] {
  transform-origin: top left;                   /* the corner that touches the trigger: match the placement */
  opacity: 0; transform: translateY(4px) scale(0.97);
  transition: opacity 160ms var(--ease-out), transform 160ms var(--ease-out),
              display 160ms allow-discrete, overlay 160ms allow-discrete;
}
[popover]:popover-open { opacity: 1; transform: none; }
@starting-style { [popover]:popover-open { opacity: 0; transform: translateY(4px) scale(0.97); } }
@media (prefers-reduced-motion: reduce) {       /* keep the fade, drop the travel; must stay last */
  [popover], [popover]:popover-open { transform: none; }
}
```

```css
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .reveal { animation: rise linear both; animation-timeline: view(); animation-range: entry 0% entry 60%; }
  }
}
@keyframes rise { from { opacity: 0; transform: translateY(24px); } }
```

Content stays visible wherever the feature is missing.

## Timing and easing

| Interaction | Duration | Easing |
| --- | --- | --- |
| Press feedback (scale about 0.97) | 100-160 ms | ease-out |
| Hover and focus colour | 80-150 ms | ease |
| Tooltip, popover | 120-200 ms | ease-out |
| Dropdown, select, accordion | 150-250 ms | ease-out; ease-in-out for movement on screen |
| Modal | 200-350 ms in, faster out | ease-out |
| Drawer, large sheet | up to 500 ms in, faster out | ease-out or a drawer curve |
| Toast | 200-300 ms in, faster out | ease-out |
| Scroll reveal on marketing pages | 400-700 ms, 16-32 px travel | strong ease-out |
| Page transition | 200-700 ms in total, scaled by `motion_intensity` | ease-in-out |

- Everyday UI feedback stays under 300 ms; the longer rows above (modals, drawers, page transitions, reveals) are the exceptions.
- **Ease-out by default.** Never ease-in for anything entering: it delays the moment the person is watching. Linear only for
  progress and scroll-linked values.
- Exits are shorter than enters. Feedback to input never waits for an animation to end.
- **Never scale from 0.** Start at 0.9 to 0.98 with opacity 0.
- **Origin-aware:** popovers and menus grow from their trigger (`transform-origin` set from the placement); modals stay centred.

```css
:root {
  --ease-out: cubic-bezier(0.22, 1, 0.36, 1);   /* the curve used above */
  --ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);
  --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);
}
```

## Interruptibility and gestures

- CSS transitions retarget from the current value; `@keyframes` restart from the beginning. Use transitions for anything that can be
  triggered again mid-flight (toasts, toggles, menus).
- WAAPI and Motion can reverse or retarget; do not queue animations or ignore input until one ends.
- Use **springs** for gestures and drag because they keep velocity on release; keep bounce low and out of forms, tables and data.
- Drag and swipe: capture the pointer, decide dismissal by velocity as well as distance, resist past the boundary, and always give a
  button and keyboard equivalent (WCAG 2.5.7).

## Choreography

One focal motion at a time. Order by importance. Stagger 30-80 ms with the total spread under about 500 ms, only for items in view,
once. Do not wrap every section in the same fade-up: it flattens hierarchy and reads as generated.

## Intensity budgets

The one table for motion, pinning and WebGL ceilings; other files point here. Exact durations, stagger and counts per level:
[motion principles](../../../knowledge/animations/motion-principles-for-ui.md).

| `motion_intensity` | Interface and scroll motion | Pinned sequences (desktop) | Shader and 3D motion |
| --- | --- | --- | --- |
| 1-3 | colour and opacity feedback; no travel, no scroll effects | none | none: a still frame, or a model the user turns |
| 4 | enter/exit, one orchestrated moment, one passive progress indicator | none | a still frame; no ambient loop |
| 5-6 | the same, plus light scrubbed accents | one, 3-4 beats | one slow ambient shader, or slow idle 3D rotation |
| 7-8 | hero timeline, shared-element transitions | two or three | one hero shader or scene with camera moves, plus at most one supporting effect |
| 9-10 | motion-led narrative; every scene has a static equivalent | four to six | as 7-8 |

Phones and coarse pointers use two levels less. `webgl_enabled`, `max_webgl_canvases` and the performance budget override the
dial.

## Scroll-led motion

Fits linear stories with few ideas; not docs, pricing, forms or checkout. Content and order must survive with motion removed. Never
take over scrolling. One pin at a time, sized in `svh`, about one viewport per beat, with a stacked fallback for narrow or coarse
pointers. Keep inactive beats in the accessibility tree (`opacity`, not GSAP `autoAlpha`).

Lenis plus ScrollTrigger: Lenis `autoRaf` off, GSAP's ticker drives `lenis.raf(seconds * 1000)`, Lenis `scroll` calls
`ScrollTrigger.update`, `gsap.ticker.lagSmoothing(0)`; never two `raf` drivers or CSS `scroll-behavior: smooth` alongside
([Lenis note](../../../knowledge/animations/lenis.md), [[lenis-gsap-scrolltrigger-sync]]).

## Reduced motion

Reduced motion means **fewer and gentler**, not no feedback. Keep what carries meaning (opacity and colour changes, progress);
remove what can cause discomfort (travel, scale, rotation, parallax, scroll-linked movement, autoplay).

| Normal | Under `reduce` |
| --- | --- |
| slide or scale in | short cross-fade or instant |
| shared-element morph | instant swap or cross-fade |
| parallax, pinned scrub | static, stacked |
| marquee, ambient loop, video | paused or poster, with a play control if it carries content |
| counters | final value |

`reduced_motion: static_first` builds the still page first and adds motion only inside `(prefers-reduced-motion: no-preference)`.
Libraries often ignore the setting: branch explicitly (`gsap.matchMedia()` or a `matchMedia` listener) and react to live
changes (Motion's `useReducedMotion` reads only at mount). Autoplaying motion over 5 s beside other content needs pause or stop (WCAG 2.2.2); nothing flashes more than three times a
second (2.3.1).

## Performance

- Animate `transform` and `opacity`. Width, height, top, left, margin and large shadows or blurs force layout or paint; `filter` and
  `clip-path` can be cheap in some engines, so measure.
- `will-change` only shortly before an animation, removed after; never on many elements.
- Interaction to Next Paint (at most 200 ms): no heavy work in pointer or scroll handlers, no per-frame React state; write to refs or
  CSS variables; yield long tasks.
- Pause loops when offscreen or the tab is hidden.

## Cleanup

Cancel `requestAnimationFrame` and timers; `gsap.context().revert()`; `lenis.destroy()`; unsubscribe observers; nothing runs during
server rendering.

## Checklist before saying done

- [ ] Each animation has a job and fits its frequency; lowest rung used
- [ ] Durations, easing and origin from tokens; no ease-in entrances, no scale from 0
- [ ] Interruptible; input never blocked
- [ ] Reduced motion keeps meaning and was tested by toggling it
- [ ] Content visible without script; only compositor-friendly properties
- [ ] Teardown verified

## Common mistakes

- Animating a command palette or keyboard-driven list.
- A library for a hover transition; two animation systems.
- Keyframes for toasts that pile up; `transition: all`.
- Reduced motion that only shortens durations, or deletes all feedback.
- Content at `opacity: 0` until an observer runs.

## Related

Patterns: [[motion-principles]], [[gsap-timeline-choreography]], [[gsap-match-media-reduced-motion]], [[gsap-scrolltrigger-pin-scrub]],
[[smooth-scroll-lenis]], [[page-transition-gsap]]. References: [performance](performance.md), [accessibility](accessibility.md),
[source usage](source-usage.md). Recipes: [Lenis setup](../../../knowledge/implementation-recipes/lenis-smooth-scroll-setup.md),
[pinned sequence](../../../knowledge/implementation-recipes/gsap-pinned-section-sequence.md). `design-sensei eval` MOT rules flag
layout-property animation, `transition: all`, missing cleanup or reduced-motion handling, unguarded smooth scrolling and motion
above a `motion_intensity` of 3 or lower.
