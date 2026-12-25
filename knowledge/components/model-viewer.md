---
title: "model-viewer web component"
kind: component-library
summary: "Google's model-viewer custom element: the default for one-product 3D with poster, lazy loading, orbit controls and AR, its keyboard and alt behaviour, and the reduced-motion handling you must add."
source_ids: [model-viewer]
pattern_ids: [model-viewer-product-ar, model-viewer-lazy-poster]
updated: "2026-12-24"
---

# model-viewer

## What it is

A custom element that renders glTF with three.js, 4.4.0 at the pin, Apache-2.0 (`model-viewer:packages/model-viewer/package.json`, `model-viewer:LICENSE`). The module build expects `three ^0.183.0`; the `dist/model-viewer.min.js` bundle carries its own.

## Verified behaviour

- `poster`, `loading` (`auto`, `lazy`, `eager`) and `reveal` (`auto`, `manual`); `dismissPoster()` and `showPoster()` (`model-viewer:packages/model-viewer/src/features/loading.ts`).
- AR: `ar`, `ar-modes` (default `webxr scene-viewer quick-look`), `ar-scale`, `ar-placement`, `ios-src`, custom button in `slot="ar-button"` (`model-viewer:packages/model-viewer/src/features/ar.ts`, `model-viewer:packages/model-viewer/src/template.ts`).
- Controls: `camera-controls`, `camera-orbit`, min and max orbit and field of view, `touch-action`, `disable-zoom`, `interaction-prompt` (`auto` after 3000 ms or `none`) (`model-viewer:packages/model-viewer/src/features/controls.ts`). `auto-rotate` with delay and speed attributes (`model-viewer:packages/model-viewer/src/features/staging.ts`).
- The input surface is focusable (`tabindex="0"`), labelled from `alt`, with arrow-key orbit, and a status element announces the view direction while orbiting (`model-viewer:packages/model-viewer/src/template.ts`, `model-viewer:packages/model-viewer/src/features/controls.ts`).
- Draco, KTX2, Meshopt and Lottie decoder locations are static properties you can point at your own host (`model-viewer:packages/model-viewer/src/features/loading.ts`).

## When not to use

Custom shaders, multiple linked objects, scroll-driven camera paths or game-like interaction: use three.js or R3F.

## Performance and accessibility

The bundle is large for a single product image; lazy-load it and keep a poster. The source has no reduced-motion handling: remove `auto-rotate` and set `interaction-prompt="none"` yourself. Write `alt` for the product.

## Licence and reuse

Apache-2.0: keep licence and notices when redistributing and mark modifications. Recipe: `knowledge/implementation-recipes/model-viewer-product-viewer.md`.
