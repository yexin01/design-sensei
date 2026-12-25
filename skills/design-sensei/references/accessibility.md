# Accessibility

WCAG 2.2 AA rules and a test routine for interfaces with real forms, live updates, motion, canvas and translucency.

Load this before building any interactive component, motion or translucent surface, and again before saying done. Automated checks
cover only part of WCAG; a green tool run is not a conformance claim ([Astryx accessibility spec](../../../knowledge/components/astryx-accessibility-spec.md)).

## Semantics and names

- Native elements first: `button` acts, `a` navigates, `input`/`select`/`textarea` collect, `dialog` interrupts. Add ARIA only where
  HTML has no equivalent; a wrong role is worse than none.
- One `h1`, heading levels in order, landmarks (named when repeated), a skip link before navigation, `lang` on `<html>`.
- Every `img` has `alt` (empty when decorative). Every control has a persistent accessible name that contains its visible label.
- State uses attributes (`aria-expanded` with `aria-controls`, `aria-pressed`, `aria-current`, `aria-invalid`); the name stays put.
- Nothing essential lives only in a canvas, pseudo-element, hover tooltip or colour.
- No click handlers on `div`/`span` (eval A11Y-004).

## WCAG 2.2 points that are easy to miss

| Criterion (level) | Requirement |
| --- | --- |
| 2.4.11 Focus Not Obscured, minimum (AA) | a focused control is not entirely hidden by sticky headers, cookie bars or chat widgets; use `scroll-padding` / `scroll-margin` |
| 2.4.13 Focus Appearance (AAA, a good target) | indicator at least as large as a 2 px perimeter, 3:1 between focused and unfocused states |
| 2.5.7 Dragging Movements (AA) | every drag has a single-pointer alternative (buttons, menu, input) |
| 2.5.8 Target Size, minimum (AA) | 24 x 24 CSS px, or enough spacing that 24 px circles on targets do not overlap; inline text links are exempt. Use 44 px for touch |
| 3.2.6 Consistent Help (A) | help links or contacts in the same relative place across pages |
| 3.3.7 Redundant Entry (A) | do not ask twice in one process; prefill or offer a choice |
| 3.3.8 Accessible Authentication, minimum (AA) | no memory or puzzle test without an alternative: allow paste and password managers, `autocomplete` on fields, offer passkeys or links |

## Keyboard and focus

- Everything a pointer does works by keyboard. Arrow keys within composites (tabs, menus, grids) with one tab stop; Escape closes
  only the top layer.
- Visible `:focus-visible` from a token, 3:1 against adjacent colours, not clipped by `overflow: hidden`. Never remove an outline
  without replacing it (A11Y-002).
- Dialogs: `showModal()`, focus moves inside, returns to the invoker, no inescapable trap. After client-side navigation or an anchor
  jump, move focus to the new heading and set the document title.
- In Enter or Escape handlers on text fields, return early while `event.isComposing` (CJK input methods).
- Hover is an enhancement: guard with `@media (hover: hover)`. Content shown on hover or focus must be dismissible, hoverable and
  persistent (1.4.13).

## Forms

- Visible label bound with `for`/`id`; placeholder is not a label. Group related fields with `fieldset` and `legend`.
- `autocomplete` tokens (1.3.5), correct `type` and `inputmode`; never block paste.
- Errors: text next to the field, linked with `aria-describedby`, `aria-invalid="true"`, say what to do; on submit, move focus to the
  first error or an error summary that links to each.
- Mark required or optional in text. Do not disable the submit button as the only hint of what is missing.
- Pattern detail: [forms playbook](../patterns/forms-and-inputs.md).

## Live updates

Status that appears without moving focus must be announced (4.1.3): `role="status"` (polite) for saved, loaded, result counts;
`role="alert"` only for urgent errors. Put the live region in the DOM **before** its content changes. Do not announce every
keystroke, or every tick of a timer. Toasts that carry an action must stay until dismissed or be reachable another way.

## Contrast and text

| Requirement (AA) | Value |
| --- | --- |
| Body text | 4.5:1 |
| Large text (24 px, or 18.66 px bold) | 3:1 |
| What identifies a control or its state (a field's edge), meaningful icons and chart marks, focus indicator | 3:1 |

- Check rest, hover, pressed, focus and selected in every scheme, on the final composited background.
- Never colour alone for state or meaning.
- Text survives 200% zoom, 320 px reflow (1.4.10) and user text spacing (1.4.12). `rem` sizes; never `user-scalable=no`
  (A11Y-005). Inputs 16 px or larger where iOS zoom matters.
- Text over image, gradient or video: measure the worst region and frame; add a scrim.
- Older or low-vision audiences (beyond AA, by choice): body 18 px or more at weight 400 or more, body contrast 7:1, targets 44 px,
  labelled icons, no time limits.

## User preferences

| Query | Respond with |
| --- | --- |
| `prefers-reduced-motion: reduce` | remove travel, scale, parallax, scroll-linked and autoplay motion; keep colour and opacity feedback |
| `prefers-reduced-transparency: reduce` (limited support: check Baseline) | opaque surfaces instead of blur |
| `prefers-contrast: more` | stronger borders and text, no faint tints |
| `forced-colors: active` | system colours; shadows and gradients vanish, so states need borders or outlines (`CanvasText`, `Highlight`) |
| `prefers-color-scheme` | the designed dark theme, with `color-scheme` set |

Default CSS shows final content; hidden initial states belong inside the motion branch. Auto-playing motion over 5 s needs pause or
stop (2.2.2); nothing flashes more than three times a second (2.3.1). Libraries differ widely in honouring these (230 of 242
React Bits component files reference the preference and do different things with it; only 12 of 81 Vengeance UI catalog
components react to it): treat an unchecked component as unsupported
([motion-safe wrapper](../../../knowledge/implementation-recipes/vengeance-ui-motion-safe-wrapper.md)).

## Canvas, WebGL, glass and split text

- Decorative canvas: `aria-hidden="true"`, `pointer-events: none`, unfocusable. Informative canvas: `role="img"` with a label
  (`role="group"` if something in it takes focus) and a text or table equivalent. Under `reduce`, render a still frame; missing
  WebGL shows a designed static layer.
- Orbit controls on a decorative canvas trap scroll and keyboard: keep them off. Never ask for camera or other permissions on mount.
- Glass: contrast against the worst backdrop; solid fallback and visible edge; do not animate blur radius.
- Split text reads as one string: a visually hidden full copy with `aria-hidden` glyphs, or `aria-label` on a heading (verify in the
  accessibility tree; GSAP SplitText sets `aria-label` by default). Do not split paragraphs. Do not hide rotating words with
  `opacity: 0` alone.

## Testing routine

1. `design-sensei eval <project>` (A11Y and MOT rules); fix errors, read warnings.
2. Keyboard only: all controls reachable, focus visible and unobscured, order matches layout, Escape works, no traps.
3. Accessibility tree snapshot: names, roles, headings, landmarks, live regions, decorative canvas absent.
4. Automated rules if the project has axe or a browser tool offers Lighthouse; do not add a dependency just to test.
5. Emulate reduced motion (toggle live), forced colours, dark scheme, 200% zoom, 320 px.
6. Compute contrast from computed styles, including hover, focus and worst-case backdrop; record numbers.
7. State which steps were not done. Screen reader behaviour is unverified unless you used one.

## Checklist before saying done

- [ ] Semantic elements, one `h1`, landmarks, `lang`, alt text, labelled controls
- [ ] Keyboard path complete; focus visible and unobscured; dialogs restore focus
- [ ] 4.5:1 and 3:1 in every state and scheme; no colour-only meaning; targets 24 px (44 on touch)
- [ ] Errors identified, described and focused; status messages announced
- [ ] Drag has an alternative; sign-in allows paste and managers; no repeated entry
- [ ] Reduced motion, forced colours and static fallbacks tried or listed as untried

## Common mistakes

- `outline: none` with no replacement; focus hidden under a sticky header.
- Placeholder as label; error shown only in red; disabled submit with no explanation.
- Live region added at the same moment as its text, so nothing is announced.
- Reduced motion as "shorter durations"; hidden states outside the motion branch.
- Icon buttons without names; `div` buttons; contrast judged from one screenshot of an animated backdrop.
- Claiming accessibility from a green automated run.

## Related

Patterns: [[astryx-accessibility-spec-contracts]], [[astryx-button-family]], [[webgl-effect-fallback-and-reduced-motion]],
[[r3f-lazy-canvas-webgl-fallback]], [[smooth-scroll-lenis]], [[style-glassmorphism]].
Notes: [Astryx accessibility spec](../../../knowledge/components/astryx-accessibility-spec.md), [Lenis](../../../knowledge/animations/lenis.md).
References: [motion](motion-design.md), [colour](color-systems.md), [responsive](responsive-design.md), [performance](performance.md),
[design QA](design-qa.md).
