---
title: "Threlte, TresJS and uikit"
kind: component-library
summary: "Three.js wrappers for Svelte and Vue, each with a WebGPU canvas entry point, and pmndrs uikit for flexbox-laid interfaces rendered inside a 3D scene, with its accessibility limits."
source_ids: [threlte, tresjs, uikit]
pattern_ids: [threlte-webgpu-canvas, tresjs-webgpu-canvas, uikit-3d-interface]
updated: "2026-12-24"
---

# Threlte, TresJS and uikit

## Threlte (Svelte)

`@threlte/core` 8.7.0 with `svelte >=5` and `three >=0.172` (`threlte:packages/core/package.json`); `@threlte/extras` holds helpers. The `@threlte/core/webgpu` entry has a `Canvas` that creates a `WebGPURenderer` and calls `init()` before using it (`threlte:packages/core/src/lib/webgpu/Canvas.svelte`). MIT (`threlte:LICENSE.md`).

## TresJS (Vue)

`@tresjs/core` 5.13.0 with `vue >=3.4` and `three >=0.133`; a `./webgpu` export provides a WebGPU `TresCanvas` (`tresjs:packages/core/package.json`, `tresjs:packages/core/src/webgpu/index.ts`). The `renderer` prop takes a factory (`tresjs:packages/core/src/composables/useRenderer/useRendererManager.ts`). MIT (`tresjs:LICENSE`).

## uikit

Flexbox layout (Yoga) for UI inside three.js, for React (`@react-three/uikit`) and vanilla (`@pmndrs/uikit`), `three >=0.162` (`uikit:packages/uikit/package.json`). `Container` is like a `div`, `Fullscreen` binds to the viewport, and `localClippingEnabled` is set on the renderer in the getting-started example (`uikit:docs/getting-started/first-layout.mdx`, `uikit:docs/getting-started/components-and-properties.md`). MIT with two named copyright holders (`uikit:LICENSE`).

## When not to use

uikit draws text and controls as pixels: there is no DOM, so screen readers, browser find, text selection and native focus do not apply. Use HTML for interface content and reserve uikit for in-world panels such as XR, with an HTML equivalent.

## Performance and accessibility

Both framework wrappers add no reduced-motion handling; control the loop yourself. WebGPU entries fall back through three.js to WebGL 2; keep a poster.

## Licence and reuse

MIT for all three; keep notices when copying example code.
