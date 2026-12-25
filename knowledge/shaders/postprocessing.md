---
title: "postprocessing and @react-three/postprocessing"
kind: shader
summary: "Merged full-screen effects for WebGL: EffectComposer and EffectPass, how the React wrapper merges effects, selective bloom, tone mapping, the three version ceiling and the zlib licence."
source_ids: [postprocessing, react-postprocessing]
pattern_ids: [merged-effect-pass, selective-bloom-emissive, smaa-pass]
updated: "2026-12-24"
---

# postprocessing

## What it is

A WebGL post-processing library for three.js that merges compatible effects into one fragment shader and draws full-screen work with a single triangle (`postprocessing:README.md`). `@react-three/postprocessing` wraps it as R3F components.

## Verified behaviour

- Vanilla: `new EffectComposer(renderer)`, `addPass(new RenderPass(scene, camera))`, `addPass(new EffectPass(camera, ...effects))`, then `composer.render()` (`postprocessing:README.md`).
- Recommended renderer flags: `antialias: false`, `stencil: false`, `depth: false`; set `toneMapping` to `NoToneMapping` and add a tone mapping effect at the end; use `HalfFloatType` buffers for HDR-like output (`postprocessing:README.md`).
- React wrapper defaults: `multisampling={4}`, `HalfFloatType`, `renderPriority={1}`, `mergeMode="auto"`, which keeps convolution and UV-rewriting effects in separate passes, and it forces `NoToneMapping` while mounted (`react-postprocessing:src/EffectComposer.tsx`).
- `BloomEffect` uses mipmap blur by default with intensity 1, threshold 1 and radius 0.85; `kernelSize` and resolution options are deprecated (`postprocessing:src/effects/BloomEffect.js`).
- `SelectiveBloom` takes a `selection`, a `selectionLayer` (default 10) and optional `lights` (`react-postprocessing:src/effects/SelectiveBloom.tsx`).

## Version and renderer limits

- 6.39.6 declares `three >= 0.168.0 < 0.188.0` (`postprocessing:package.json`): pin three below 0.188.
- It targets `WebGLRenderer`. With `WebGPURenderer` use `THREE.RenderPipeline` and TSL effect nodes. R3F v10 keeps `EffectComposer` behind its legacy entry according to the branch's beta migration guide (not pinned here).

## When not to use

Flat pages, text-heavy views, low-end targets, or to disguise weak lighting. Every extra pass costs fill rate proportional to pixels.

## Performance and accessibility

Fewer passes is the main lever; SMAA and convolution effects add their own. Lower DPR before adding effects. Bloom and depth of field reduce legibility; keep UI out of the canvas. Animated noise and glitch effects are motion: disable them under reduced motion, and avoid flashing.

## Licence and reuse

`postprocessing` is Zlib (`postprocessing:LICENSE.md`): credit is appreciated but not required, altered source versions must be marked, and the notice stays in source distributions. `@react-three/postprocessing` is MIT (`react-postprocessing:LICENSE`). Recipe: `knowledge/implementation-recipes/r3f-merged-postprocessing.md`.
