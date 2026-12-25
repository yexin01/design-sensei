---
title: "drei helpers for React Three Fiber"
kind: component-library
summary: "The drei helpers that matter for performance and layout: PerformanceMonitor, AdaptiveDpr, View, MeshTransmissionMaterial, loaders, and the network defaults that affect privacy and CSP."
source_ids: [drei]
pattern_ids: [adaptive-dpr-performance-monitor, drei-view-many-canvases, transmission-glass-object, drei-adaptive-dpr-regress]
updated: "2026-12-25"
---

# drei

## What it is

A helper collection for R3F, MIT (`drei:LICENSE`). The 10.x line peers `@react-three/fiber ^9.0.0`, React 19 and `three >=0.159` (`drei:package.json`; the repository's version field is a release placeholder).

## Verified behaviour

- `PerformanceMonitor` samples frame rate in windows (`ms` 250, `iterations` 10, `threshold` 0.75) against `bounds`, which default to `[40, 60]` or `[60, 100]` for displays above 100 Hz; a source comment describes other numbers, so set bounds explicitly. Callbacks: `onIncline`, `onDecline`, `onChange`, `onFallback` after `flipflops` reversals (`drei:src/core/PerformanceMonitor.tsx`).
- `AdaptiveDpr` multiplies the initial pixel ratio by `performance.current`, so it follows `regress()` (for example during controls movement), not the monitor. `AdaptiveEvents` disables events while regressed (`drei:src/core/AdaptiveDpr.tsx`, `drei:src/core/AdaptiveEvents.tsx`).
- `View` renders many DOM-slotted scenes through one canvas with the scissor test, with `View.Port` inside the canvas (`drei:src/web/View.tsx`, `drei:docs/portals/view.mdx`).
- `MeshTransmissionMaterial` injects GLSL with `onBeforeCompile`, so it works on `WebGLRenderer` only; the component's `samples` defaults to 10 (the underlying material class and its doc comment say 6) and `backside` adds another pass (`drei:src/core/MeshTransmissionMaterial.tsx`).

## Network defaults to know

- `useGLTF` uses a Draco decoder from `www.gstatic.com` unless you call `useGLTF.setDecoderPath` (`drei:src/core/Gltf.tsx`).
- Environment presets download HDRIs from `raw.githack.com` (`drei:src/core/useEnvironment.tsx`). Self-host assets for offline use, strict CSP or privacy rules.

## When not to use

Do not add drei for one helper if a few lines of three.js suffice; it brings a list of dependencies (`drei:package.json`). Avoid transmission materials on mobile budgets.

## Performance and accessibility

Each `View` renders its own scene, so total cost is the sum. No reduced-motion handling is built in: stop your `useFrame` updates and use `frameloop="demand"`. Text rendered with drei text helpers is not readable by assistive technology.

## Licence and reuse

MIT, Copyright (c) 2020 react-spring (`drei:LICENSE`). Recipes: `knowledge/implementation-recipes/r3f-adaptive-quality-drei.md`, `drei-view-multiple-scenes.md`.
