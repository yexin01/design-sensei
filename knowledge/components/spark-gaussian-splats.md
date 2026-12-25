---
title: "Spark: Gaussian splat renderer for three.js"
kind: component-library
summary: "World Labs' Spark renders Gaussian splats with THREE.WebGLRenderer: formats, splat budgets, dyno shader graphs for reveal effects, on-demand rendering and streaming levels of detail."
source_ids: [spark]
pattern_ids: [splat-hero-poster-load-on-intent, splat-reveal-shader, splat-on-demand-render]
updated: "2026-12-24"
---

# Spark

## What it is

`@sparkjsdev/spark` 2.4.0, MIT, built by World Labs; needs `three >=0.180.0` (`spark:package.json`, `spark:README.md`, `spark:LICENSE`).

## Verified behaviour

- Add a `SparkRenderer({ renderer })` to the scene and a `SplatMesh({ url })`; formats `.ply` (also compressed), `.spz`, `.splat`, `.ksplat`, `.sog` (`spark:README.md`). `SplatMesh.initialized` resolves when loaded; `onProgress` and `onLoad` exist (`spark:src/SplatMesh.ts`).
- `.ply` and `.spz` are detected from content; `.splat` and `.ksplat` from the name or `fileType` (`spark:src/SplatMesh.ts`, `spark:src/SplatLoader.ts`).
- `SparkRenderer` options include `maxStdDev` (default `sqrt(8)`), `minAlpha`, `autoUpdate`, `onDirty` for on-demand rendering and level-of-detail settings; `dispose()` exists (`spark:src/SparkRenderer.ts`, `spark:examples/on-demand/index.html`).
- Procedural effects use the `dyno` node graph on `objectModifier` (`spark:examples/splat-reveal-effects/index.html`).
- Budgets and tuning: Quest 3 up to 1M splats, Android 1 to 2M, iPhone 1 to 3M, desktop 1 to 5M; `antialias: false`; lower `maxStdDev` (`spark:docs/docs/performance.md`). Upstream figures, not measured here.

## When not to use

Small interface decoration, strict data budgets, or when a video or render would tell the same story. Splat scenes are pictures to assistive technology.

## Performance and accessibility

Memory and transfer scale with splat count: load on intent, show a poster and a text alternative, stop auto-rotation under reduced motion, and prefer demand rendering with `onDirty`.

## Licence and reuse

MIT for the library. The licence of captured splat assets is separate: confirm you may publish them. Recipe: `knowledge/implementation-recipes/spark-splat-hero-on-intent.md`.
