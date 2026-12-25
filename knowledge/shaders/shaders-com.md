---
title: "shaders (shaders.com engine)"
kind: shader
summary: "A WebGPU-only layered shader component library for React, Vue, Svelte, Solid and vanilla JS, its transparent-canvas failure behaviour, the onUnavailable fallback, and the telemetry that is on by default."
source_ids: [shaders-com]
pattern_ids: [shaders-com-layered-background]
updated: "2026-12-24"
---

# shaders

## What it is

The `shaders` npm package, 5.2.0 at the pin, MIT (`shaders-com:packages/shaders/package.json`, `shaders-com:LICENSE`). `<Shader>` renders one canvas and child components compose as layers, bottom to top (`shaders-com:skills/shaders/SKILL.md`). The same repository ships an agent skill that describes the API.

## Verified behaviour

- WebGPU only. When unavailable the canvas stays transparent and the console stays quiet unless debugging is on; `isWebGPUSupported()` checks only `navigator.gpu`, `getWebGPUSupport()` requests an adapter (`shaders-com:packages/core/src/gpu/support.ts`).
- `<Shader>` props include `disableTelemetry`, `colorSpace`, `toneMapping`, `onReady` and `onUnavailable(reason)`; it pauses when hidden (`shaders-com:packages/react/src/engine/Shader.tsx`). Reasons include `unsupported`, `no-adapter`, `no-device`, `device-lost`, `out-of-memory`, `limit-exceeded`.
- No `prefers-reduced-motion` handling was found in the package sources. Do not mount it, or stop motion yourself.

## Telemetry

On by default. The sampling rule: skip if `disableTelemetry`, or `navigator.doNotTrack === '1'`; otherwise about 5 percent of loads (preview components always) on hosts that are not shaders.com, localhost or 127.0.0.1. After a few seconds of sampling it posts to `https://shaders.com/api/telemetry`: hostname, browser family, device type, renderer type, frame statistics, component names and a random session id (`shaders-com:packages/core/src/telemetry/config.ts`, `shaders-com:packages/core/src/telemetry/index.ts`, `shaders-com:packages/core/src/telemetry/collector.ts`, `shaders-com:packages/core/src/telemetry/types.ts`). A local test confirmed that a build without `disableTelemetry` posts and one with it does not. Set it on every `<Shader>`; the value is read on mount.

## When not to use

Sites that must show the effect in browsers without WebGPU, strict privacy rules where third-party code with a default-on beacon is not acceptable without review, and single simple gradients.

## Performance and accessibility

Layers and effects multiply per-pixel work; check on integrated GPUs. Decorative canvases need `aria-hidden` and a CSS background that stands alone.

## Licence and reuse

MIT for the repository. Recipe: `knowledge/implementation-recipes/shaders-com-layered-background.md`.
