---
title: "WebGPU readiness decision guide, 2026"
kind: guide
summary: "When to use CSS, WebGL2 or WebGPU, how to boot safely with a poster, version hazards across three, R3F, drei and postprocessing, device tiers, context loss, reduced motion and power."
source_ids: [threejs, react-three-fiber, drei, postprocessing, web-features]
pattern_ids: [webgpu-safe-boot, webgpu-capability-gate, webgpu-device-loss-fallback, webgpu-device-tiering-budget]
updated: "2026-12-24"
---

# WebGPU readiness, 2026

## Status

WebGPU is **not** Baseline: the pinned web-features data marks `webgpu` as limited (Chrome 144, Safari 26 listed; no Firefox entry there). WebGL 2 is Baseline widely available (`webgl2`). Treat WebGPU as an enhancement.

## Choose a tier

| Need | Use |
|---|---|
| Static or slow gradient, hover states, scroll reveals | CSS. See the `modern-css` reference |
| One full-screen shader, small bundle | WebGL 2 with OGL or a shader component |
| 3D models, lights, existing R3F or drei scene | WebGL 2 (`WebGLRenderer`) |
| Compute, TSL materials, many particles, node post-processing | `WebGPURenderer`, which falls back to WebGL 2 |
| A library that is WebGPU-only (`shaders`) | Only with a CSS fallback you designed first |

## Boot sequence

1. Paint a poster or CSS gradient that works on its own.
2. Probe cheaply (`navigator.gpu`, or a `webgl2` context) before downloading the 3D chunk.
3. `await renderer.init()` inside `try`; on failure keep the poster.
4. Subscribe to device loss and fall back to the poster.
5. Show the canvas after the first frame.

`navigator.gpu` only exists in secure contexts (HTTPS or localhost), so a plain `http` preview host will report no WebGPU. An adapter can still be refused when `navigator.gpu` exists.

## Version hazards (read 2026-12-24)

| Package | Constraint |
|---|---|
| `postprocessing` 6.39.6 | `three >= 0.168.0 < 0.188.0`, so three 0.188 is outside its range (`postprocessing:package.json`) |
| `@react-three/fiber` 9.x | React `>=19 <19.4`, `three >=0.156` (`react-three-fiber:packages/fiber/package.json`) |
| `@react-three/drei` 10.x | `@react-three/fiber ^9.0.0`, `three >=0.159` (`drei:package.json`) |
| `@react-three/fiber` 10 (upstream `v10` branch, not pinned here, commit 5818c9e, 2026-12-06) | Beta migration guide: default import renders `WebGPURenderer` with a WebGL 2 fallback, GLSL materials need `@react-three/fiber/legacy`, TSL hooks move to `@react-three/tsl`, `three >=0.185.0` |

Do not upgrade three across minors without checking every peer range.

## Device tiers

Start low and earn quality. Suggested starting budget (heuristic, not measured): small or coarse-pointer devices: DPR 1, no post effects, a third of the particle count; laptops: DPR 1.5, merged effect pass; desktops: DPR up to 2. Adjust from measured frame time (`knowledge/implementation-recipes/r3f-adaptive-quality-drei.md`).

## Context loss, motion and power

- Loss is normal (driver reset, tab eviction, memory). Plan the fallback; no automatic restore path was found in the three.js WebGPU or WebGL fallback backends (`threejs:src/renderers/common/Renderer.js`).
- Reduced motion: freeze time and render one frame; offer a pause control for long ambient motion.
- Power: cap frame rate for ambient effects, stop loops offscreen and in hidden tabs, prefer `low-power` adapters for decoration, and test on battery.

## Verify

Force the WebGL 2 backend (`forceWebGL: true`), disable GPU acceleration, emulate reduced motion and a slow CPU, and confirm the page still reads and works with the canvas gone. Recipe: `knowledge/implementation-recipes/webgpu-safe-boot.md`.
