---
title: "Native enter and exit transitions, popovers, dialogs and anchoring"
kind: animation
summary: "@starting-style, allow-discrete transitions, the popover attribute, modal dialog, invoker commands, CSS anchor positioning and interpolate-size: what each replaces, its Baseline status and pitfalls."
source_ids: [web-features]
pattern_ids: [popover-anchor-tooltip, popover-menu-starting-style, dialog-enter-exit-discrete, invoker-commands-declarative-controls, accordion-interpolate-size, css-spring-linear-easing, stagger-sibling-index]
updated: "2026-12-24"
---

# Native enter, exit and anchoring

## What replaces what

| Native feature | Replaces | web-features id and Baseline |
|---|---|---|
| `@starting-style` | mount-then-add-class animation code | `starting-style`, newly 2024-08-06 |
| `transition-behavior: allow-discrete` | timeouts before `display:none` | `transition-behavior`, newly 2024-08-06 |
| `overlay` in the transition list | keeping a closing layer on top | `overlay`, not Baseline |
| `popover` | dropdown and light-dismiss libraries | `popover`, newly 2025-01-27 |
| `popover="hint"` | tooltip state machines | `popover-hint`, newly 2026-12-14 |
| Anchor positioning | floating-position libraries | `anchor-positioning`, newly 2026-12-08 |
| `dialog` | modal and focus-trap libraries | `dialog`, widely |
| `commandfor` / `command` | click handlers that only open things | `invoker-commands`, newly 2025-12-12 |
| `interpolate-size` | height measuring for `auto` | `interpolate-size`, not Baseline |
| `linear()` easing | runtime spring solvers for fixed motion | `linear-easing`, widely 2026-06-11 |
| `sibling-index()` | scripts that number list items | `sibling-count`, newly 2026-08-18 |

## Pitfalls

- List every discrete property (`display`, `overlay`, `content-visibility`) with `allow-discrete`, or the element disappears before the fade.
- `@starting-style` must select the open state (`:popover-open`, `[open]`), and in source order after the open rule so it wins at equal specificity.
- Without `overlay` support a closing popover or dialog leaves the top layer immediately and may be painted under later content.
- A popover with `position-area` also needs `inset: auto` and `margin` set, because user agent styles centre popovers.
- `popover="auto"` gives light dismiss; use `manual` when the page must control closing.
- Anchor positioning is recent. Keep a layout that works without it (a centred popover is fine for menus, not for a tooltip tied to a point).

## When not to use

Drag interactions, gestures with velocity, and layouts that animate between two arbitrary positions across the page. Those still need the Web Animations API, a FLIP helper or a motion library.

## Performance and accessibility

Opacity and translate transitions are cheap. Native `dialog` and `popover` give focus return and Escape for free; you still provide names, roles for custom widgets and a reduced-motion rule that removes transitions.

## Recipes and patterns

Recipes (tested in Chromium 159): `native-popover-menu-with-anchor`, `native-dialog-with-invoker-commands`, `native-accordion-and-disclosure`, `native-spring-easing-and-stagger`. Patterns are listed in the front matter. MDN paths: `Web/CSS/@starting-style`, `Web/CSS/transition-behavior`, `Web/API/Popover_API`, `Web/CSS/CSS_anchor_positioning`.
