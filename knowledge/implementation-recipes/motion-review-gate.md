---
title: "Motion timing tokens and an animation review gate"
kind: recipe
summary: "Original recipe: decide whether each movement should exist, set a small token set for duration and easing with a reduced-motion variant, list transition-all offenders in the console and report findings as block or approve."
source_ids: [emil-skills, design-md]
pattern_ids: [motion-timing-standards, animation-review-gate]
updated: "2026-12-24"
---

# Motion standards and review gate

## Goal

Make motion fast, purposeful and interruptible, and review it the same way each time. The gates and ranges come from
`emil-skills:skills/animate/SKILL.md` and `emil-skills:skills/review-animations/STANDARDS.md`; the tokens, code and report
format are original.

## When to use, when not to

Use it for product UI transitions and feedback. Choreographed marketing or experience pages may use longer timings, but must
keep the frequency and reduced-motion rules.

## Prerequisites

Plain CSS; any library is optional. No packages.

## Steps

### 1. Gate every movement

| Question | Answer that removes it |
| --- | --- |
| How often is it seen? | many times a day or keyboard-triggered |
| What does it explain? | nothing: not feedback, origin, state, continuity or a rare delight |
| Can the user interrupt it? | no, and it blocks input |

### 2. Tokens

```css
:root {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-move: cubic-bezier(0.77, 0, 0.175, 1);
  --dur-press: 120ms;
  --dur-pop: 160ms;
  --dur-menu: 200ms;
  --dur-panel: 300ms;
}

.button { transition: transform var(--dur-press) var(--ease-out), background-color var(--dur-press) ease; }
.button:active { transform: scale(0.97); }

.popover {
  transform-origin: var(--origin, top center);
  transition: opacity var(--dur-pop) var(--ease-out), transform var(--dur-pop) var(--ease-out);
}
.popover[data-closed] { opacity: 0; transform: scale(0.95); }

@media (hover: hover) and (pointer: fine) {
  .card:hover { border-color: var(--accent); }
}

@media (prefers-reduced-motion: reduce) {
  .button:active { transform: none; }
  .popover { transition: opacity var(--dur-pop) linear; }
  .popover[data-closed] { transform: none; }
}
```

Use `ease-in-out` or `--ease-move` for things that move across the screen; avoid `ease-in` on entrances. The DESIGN.md spec
suggests accelerating exits instead (`design-md:docs/spec.md`); pick one rule per project and write it down. Exits are usually
shorter than entrances.

### 3. Find the risky declarations

Run in the console on the rendered page:

```js
[...document.querySelectorAll("*")].filter((el) => {
  const s = getComputedStyle(el);
  return s.transitionProperty.split(", ").includes("all") && parseFloat(s.transitionDuration) > 0;
});
```

Each result animates whatever changes, including layout properties.

### 4. Review

Check in this order, deleting before tuning: should it exist; duration; easing; origin; interruptible; runs on `transform` and
`opacity`; exit differs from entrance; polish; accessibility. Report:

```text
| Before | After | Why |
| transition: all 0.4s ease (nav.css:12) | transform 160ms var(--ease-out) | layout properties animated; slow |
| scale(0) entry (Menu.tsx:40) | scale(0.95) + opacity | nothing appears from nothing |
Verdict: Block (2) / Approve
```

## Reduced motion

Reduce, do not delete meaning: keep short opacity and colour changes, remove travel, scaling, parallax and loops. Anything
moving for more than five seconds needs a pause control.

## Verification checklist

- [ ] Keyboard-repeated actions do not animate.
- [ ] UI transitions are under 300 ms except sheets, drawers and dialogs.
- [ ] No `transition: all` on the rendered page.
- [ ] Reduced motion emulated and checked.
- [ ] Interrupting an open or close midway continues smoothly.

## Upstream references

`emil-skills:skills/animate/SKILL.md`, `emil-skills:skills/review-animations/SKILL.md`,
`emil-skills:skills/review-animations/STANDARDS.md`, `design-md:docs/spec.md`.

## Licence notes

MIT (`emil-skills:LICENSE`) and Apache-2.0 (`design-md:LICENSE`); ranges are credited above, code is original.
