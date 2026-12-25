---
title: "Motion-Primitives"
kind: component-library
summary: "Motion-Primitives (MIT, beta): copy-in Motion components for React; verified behaviour and limits of morphing dialog, progressive blur, transition panel, text effect, in-view and text shimmer, including missing ARIA targets and no reduced-motion handling."
source_ids: [motion-primitives]
pattern_ids: [primitives-morphing-dialog, primitives-progressive-blur, primitives-direction-aware-panel, primitives-text-effect-presets, primitives-in-view-reveal, primitives-expandable-toolbar, primitives-text-shimmer]
updated: "2026-12-25"
---

# Motion-Primitives

Animated UI components by ibelick for React, Motion and Tailwind, installed by copying source
(`npx motion-primitives@latest add <name>`, or `npx shadcn@latest add "https://motion-primitives.com/c/<name>.json"`;
`motion-primitives:components/website/installation-cli.tsx`). The README calls the project beta
(`motion-primitives:README.md`). MIT, copyright ibelick (`motion-primitives:LICENCE.md`). The repository pins Motion 11
and React 18 (`motion-primitives:package.json`); imports are from `motion/react`, so test against your Motion version.

**None of the 33 files in `motion-primitives:components/core` handles reduced motion.** Wrap them in
`<MotionConfig reducedMotion="user">` (which covers transforms and layout, not every effect) and add your own check for
loops, blur and text effects.

Alternatives to write for visitors who ask for less motion (branch on a live `matchMedia` value; `useReducedMotion()` reads the setting once at mount):

| Component | Alternative |
|---|---|
| `transition-panel` | use opacity-only `enter` and `exit` variants |
| `text-effect` | render the string in its element without the component |
| `toolbar-expandable` | open the panel with no height animation (`transition={{ duration: 0 }}`) |
| `text-shimmer` | render muted static text with the same words |

## Components worth using, and their limits

| Component | Behaviour | Watch out |
|---|---|---|
| `morphing-dialog` | card morphs into a modal with shared `layoutId`; portal, Escape, Tab wrap, click outside, body scroll lock | see below |
| `progressive-blur` | 8 stacked layers (default) with `backdrop-filter` and gradient masks | each layer is a backdrop filter; keep the area small |
| `transition-panel` | `AnimatePresence mode="popLayout"` keyed by `activeIndex` with `enter`, `center`, `exit` variants | pass the direction through `custom` yourself for direction-aware slides |
| `text-effect` | presets `blur`, `fade-in-blur`, `scale`, `fade`, `slide`, per `word`, `char` or `line`; adds an `sr-only` copy and hides the fragments for word and char | `children` has to be a string |
| `in-view` | `useInView` with `variants` and `viewOptions`; `once` keeps it visible | content starts hidden until JavaScript runs |
| `toolbar-expandable` | spring height animation from measured content | ships hard-coded demo items; treat as a template |
| `text-shimmer` | infinite `backgroundPosition` loop over clipped gradient text | repaints continuously; text is transparent if the gradient fails |

Each name is a `.tsx` file in `motion-primitives:components/core`.

## Morphing dialog accessibility gaps

Read from `morphing-dialog.tsx` at the pinned commit: the dialog sets `aria-labelledby` and `aria-describedby` to ids
(`motion-ui-morphing-dialog-title-*`, `motion-ui-morphing-dialog-description-*`) that no element carries (the title has no
id and the description uses `dialog-description-*`), so it has no accessible name; the trigger's `aria-label` is
`Open dialog <generated id>`, which replaces its content; the Tab wrap is computed when it opens; and the background is not
made inert. Fix the ids and label before shipping, or build the morph on an accessible dialog (Base UI or a native
`<dialog>`).

## When not to use

Forms and dense product UI, anything that must work without JavaScript, or a codebase that cannot own and patch copied
components.

## Licence and reuse

MIT: keep the notice with substantial copies.

## Related

Patterns `primitives-morphing-dialog`, `primitives-progressive-blur`, `primitives-direction-aware-panel`,
`primitives-text-effect-presets`, `primitives-in-view-reveal`, `primitives-expandable-toolbar`,
`primitives-text-shimmer`. Recipe `morphing-dialog-with-focus`.
