---
title: "Paper Shaders"
kind: shader
summary: "Zero-dependency canvas shaders for React and vanilla: mesh gradient, grain gradient and liquid metal, their mount lifecycle, pause behaviour, missing reduced-motion and context-loss handling, and Apache-2.0 with NOTICE."
source_ids: [paper-shaders]
pattern_ids: [paper-mesh-gradient-with-css-fallback, paper-grain-gradient, paper-liquid-metal-logo]
updated: "2026-12-24"
---

# Paper Shaders

## What it is

Ready-made fragment shaders as React components (`@paper-design/shaders-react`) or a vanilla `ShaderMount` (`@paper-design/shaders`), 0.0.84 at the pin (`paper-shaders:packages/shaders-react/package.json`, `paper-shaders:packages/shaders/package.json`). The project asks you to pin the version because it will ship breaking changes under 0.0.x (`paper-shaders:README.md`).

## Verified behaviour

- `ShaderMount` takes a `webgl2` context and throws when it cannot (`paper-shaders:packages/shaders/src/shader-mount.ts`). The React wrapper builds it inside an async function in an effect, so the error is not caught by an error boundary (`paper-shaders:packages/shaders-react/src/shader-mount.tsx`).
- It stops the frame loop when `speed` is 0, when the document is hidden, or when the element leaves the viewport; `maxPixelCount` (default about four 1080p frames) and `minPixelRatio` (default 2) bound the buffer (`paper-shaders:packages/shaders/src/shader-mount.ts`).
- No `prefers-reduced-motion` handling and no context-loss listener was found in that file. Pass `speed={0}` yourself and keep a CSS fallback.
- `MeshGradient` props include `colors`, `distortion`, `swirl`, `speed`, `frame` (`paper-shaders:packages/shaders-react/src/shaders/mesh-gradient.tsx`). `GrainGradient` adds `colorBack`, `softness`, `intensity`, `noise` and `shape` (`paper-shaders:packages/shaders-react/src/shaders/grain-gradient.tsx`). `LiquidMetal` processes an `image` (`paper-shaders:packages/shaders-react/src/shaders/liquid-metal.tsx`).

## When not to use

Static gradients (use CSS), pages with several canvases already, or a design that must work without WebGL 2 without a fallback you wrote.

## Performance and accessibility

Each instance owns a WebGL context; keep one or two per page. Full-screen shaders cost fill rate: lower `maxPixelCount`. Mark decorative instances `aria-hidden` and test contrast over the lightest colour.

## Licence and reuse

Apache-2.0 (`paper-shaders:LICENSE`) with a `NOTICE` asking for the credit line "Powered by Paper Shaders" (`paper-shaders:NOTICE`); keep the NOTICE with distributed copies and mark modified files. Recipe: `knowledge/implementation-recipes/paper-mesh-gradient-with-fallback.md`.
