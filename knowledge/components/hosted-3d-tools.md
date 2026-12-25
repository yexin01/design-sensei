---
title: "Hosted 3D and effects tools: Spline and Unicorn Studio"
kind: website-reference
summary: "Two hosted editors that designers use for embeddable 3D and WebGL effects, registered as reference-only with unverified terms: what is known, what was not verified, and how to use them safely."
source_ids: [spline, unicorn-studio]
pattern_ids: []
updated: "2026-12-24"
---

# Spline and Unicorn Studio

## Status of this note

Both sites were unreachable from the research environment (the network policy denies `spline.design` and `unicorn.studio`), so nothing here comes from reading their pages or terms. Treat features, pricing and licences as **not verified**.

- **Spline** (`https://spline.design/`): a hosted 3D design tool with a web runtime published as `@splinetool/runtime` and `@splinetool/react-spline`. The npm registry metadata for both (read 2026-12-24, versions 2.0.259 and 4.2.0) declares no licence.
- **Unicorn Studio** (`https://unicorn.studio/`): a hosted no-code WebGL effects editor. An unofficial npm package `unicornstudio-react` (MIT, third party) exists.

## How to use them safely

- Read the vendor's current terms and export options before shipping.
- Embed behind a poster, lazy-load, and measure the runtime size and frame time.
- Add your own reduced-motion and no-WebGL fallbacks; do not assume the embed has them.
- Third-party embeds load remote code and may collect data; check privacy and CSP.
- Never copy exported scenes or code into a shared library without permission.

## Prefer first

`model-viewer` for one product, three.js or R3F for custom scenes, or a shader component library with a readable licence (`knowledge/components/model-viewer.md`, `knowledge/shaders/paper-shaders.md`).
