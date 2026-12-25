---
title: "Emil Kowalski's skills: motion standards and UI stress tests"
kind: guide
summary: "Guide to emilkowalski/skills: the animation decision gates, easing and duration ranges, the review standard, performance, gesture and reduced-motion rules, the break-ui worst-case and fix-layout-shift procedures, taste capture, limits and licence."
source_ids: [emil-skills, design-md]
pattern_ids: [motion-timing-standards, animation-review-gate, worst-case-data-stress, layout-shift-diagnosis, taste-capture-from-corrections]
updated: "2026-12-25"
---

# Emil Kowalski's skills

## What it is

A set of narrow skills from a design engineer, MIT, at the pin `82d613b` (`emil-skills:README.md`, `emil-skills:LICENSE`).
Instead of one large rule file there is a folder per task under `emil-skills:skills/`: animating, reviewing animation,
finding where motion is missing or excessive, animation performance, gestures, vocabulary, a UI prototype step, a
worst-case data breaker, a layout-shift fixer and a taste recorder. Some are marked opt-in (`disable-model-invocation`).
Upstream installs with `npx skills` or through a plugin for Claude Code; Design Sensei only reads the files.

## Should it move at all?

`emil-skills:skills/animate/SKILL.md` gates motion on two questions before any code:

1. **How often is it seen?** A keyboard action done 100 or more times a day gets no animation. Tens of times a day: barely
   perceptible or none. Occasional: standard. Rare or first-run: room for delight.
2. **What is it for?** Feedback, spatial consistency, state indication, preventing a jarring change, explanation or delight.

Then it picks the cheapest tool that works (CSS transition, `@starting-style`, CSS animation, the Web Animations API, then
the Motion library), animates `transform` and `opacity` (plus `clip-path`, and height for accordions), never starts from
`scale(0)`, and anchors popovers at their trigger.

## Easing and duration

| Case | Curve | Duration |
| --- | --- | --- |
| button press | ease-out | 100 to 160 ms |
| tooltip, popover | ease-out | 125 to 200 ms |
| dropdown | ease-out | 150 to 250 ms |
| modal, drawer | drawer curve | 200 to 500 ms |
| moving within the view | ease-in-out | under 300 ms |

The suggested curves are `cubic-bezier(0.23, 1, 0.32, 1)` (ease-out), `cubic-bezier(0.77, 0, 0.175, 1)` (ease-in-out) and
`cubic-bezier(0.32, 0.72, 0, 1)` (drawer). UI motion stays under 300 ms except modals, drawers, sheets and toasts, and
`ease-in` is avoided. Springs use settings such as `{ type: "spring", duration: 0.5, bounce: 0.2 }`. Note that the Google
DESIGN.md spec says leaving elements accelerate (`design-md:docs/spec.md`); this is a real disagreement, so decide per project.

## Review standard

`emil-skills:skills/review-animations/STANDARDS.md` and its `SKILL.md` set ten non-negotiables and an order of remedies:
delete the animation, reduce it, fix easing, fix origin, make it interruptible, move it to the compositor, make enter and
exit asymmetric, polish, then check accessibility. Findings are a before/after/why table with file and line, ending in Block
or Approve. Other numbers: press scale 0.97, bounce 0.1 to 0.3, blur under 20px, stagger 30 to 80 ms, hover motion behind
`(hover: hover) and (pointer: fine)`, reduced motion means fewer and gentler movements rather than none. CSS transitions
retarget when interrupted; keyframe animations restart.

## Performance and gestures

`emil-skills:skills/animation-performance/SKILL.md` gives a frame budget (about 16.7 ms at 60 Hz, 8 ms at 120 Hz), prefers
compositor-only properties, forbids `transition: all`, asks for the cause to be named before changing code and says not to
trust a fast development machine. `emil-skills:skills/gestures/SKILL.md`: a dragged element stays 1:1 with the pointer without
easing, release springs inherit velocity, dismissal uses distance (about 40 to 50 percent) or velocity, and keyframes are
not used on anything the finger can grab.

## Break the UI before users do

`emil-skills:skills/break-ui/SKILL.md` and its catalogue swap the **data**, never the component: a developer toggle between
demo and worst-case values (long hyphenated names, two-letter names, CJK, Arabic, emoji sequences, unbreakable email
addresses and URLs, German compounds, zero, one, huge, negative and invalid numbers), checked at 320px, container limits,
widest screens, 200 percent zoom, dark mode and right-to-left, then reported as Broken, Ugly or Fragile. Fixes come on request.

## Layout shift

`emil-skills:skills/fix-layout-shift/SKILL.md` reproduces shift on a slow, cold load, records it with a
`PerformanceObserver` for `layout-shift` entries and a video, fixes causes (font metric overrides, image dimensions,
skeletons sized like content, tabular numerals, `scrollbar-gutter: stable`, `svh` units) and notes what the API misses:
movement by transform, cross-origin frames, growth that moves nothing and off-screen changes.

## Learning a user's taste

`emil-skills:skills/learn-taste/SKILL.md` turns a user's corrections into rules with a reason, never invents the reason,
proposes then waits, and records them in `DESIGN.md`; a rule a check can enforce beats one a sentence describes.

## Limits and licence

These are one practitioner's standards with no study behind the thresholds; they fit product UI and dense web apps better
than expressive campaign pages. MIT, attribution "Emil Kowalski" (`emil-skills:LICENSE`). This note paraphrases.

## Design Sensei use

See `knowledge/implementation-recipes/motion-review-gate.md`,
`knowledge/implementation-recipes/worst-case-data-stress-test.md` and
`knowledge/implementation-recipes/diagnose-layout-shift.md`, all written here with original code.
