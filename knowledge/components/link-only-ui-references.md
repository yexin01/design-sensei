---
title: "Link-only UI references: Animate UI, Canvas UI, transitions.dev, Aceternity"
kind: website-reference
summary: "Four popular UI effect collections this plugin only links to, because their terms restrict reuse or there is no public repository to verify: what each offers, the licence that applies and how to use them without copying from here."
source_ids: [animate-ui, canvas-ui, transitions-dev, aceternity-ui]
pattern_ids: []
updated: "2026-12-25"
---

# Link-only UI references

These are not cloned or indexed for code. Use them by opening the upstream site and following its terms; nothing from
them is copied into this repository or its recipes.

| Source | What it is (upstream's own description) | Terms | Note |
|---|---|---|---|
| Animate UI, <https://github.com/imskyleen/animate-ui> | Motion animation layered over primitives from React Aria, Radix and Base UI; installed with `npx @animate-ui/cli@latest` (README at commit `43ac1f4`) | MIT with the Commons Clause (`LICENSE.md`) | you may build them into your own apps and sites; the components themselves may not be sold or redistributed, alone or bundled |
| Canvas UI, <https://github.com/DavidHDev/canvas-ui> | WebGL and WebGPU canvas effects over live HTML using HTML-in-Canvas, plus GPU scenes, for Preact, React, Solid, Svelte, Vue and plain JavaScript (README at commit `004b833`) | MIT with the Commons Clause (`LICENSE.md`) | same limit, and also covers ported versions; HTML-in-Canvas is not available in every browser, so require a plain HTML fallback |
| transitions.dev, <https://github.com/Jakubantalik/transitions.dev> | a library of CSS transitions with agent skills, with paid tiers (README at commit `fbd2aee`) | custom: transitions may be used in products but the library may not be redistributed as a competing product (`LICENSE`) | copy only for your own product, from upstream |
| Aceternity UI, <https://ui.aceternity.com> | Tailwind and Motion effect components | not verified: the site could not be read from this environment and no official public repository was found (2026-12-24) | read the terms on the site before copying |

## How to use them

- Treat them as visual reference. If the effect is needed, implement it with the engine already in the project; several
  have permissive equivalents here (Magic UI `border-beam`, Motion-Primitives `morphing-dialog`, Motion layout
  animation).
- If a user asks to install one, tell them which licence applies first. The two Commons Clause projects above allow use
  inside an application but not selling or redistributing the components; the wording differs between projects and
  versions, so read the file before shipping a template, kit or theme that contains them.

## Licence and reuse

Recorded as `reference_only` in `catalog/licenses.yaml` terms: link, describe, do not copy.
