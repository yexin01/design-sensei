---
title: "three.js WebGPURenderer, TSL and RenderPipeline"
kind: component-library
summary: "What three.js 0.188 ships for WebGPU work: WebGPURenderer with a WebGL2 fallback, async init, node materials and TSL, compute, RenderPipeline post-processing, device-loss behaviour and migration limits."
source_ids: [threejs]
pattern_ids: [webgpu-safe-boot, webgpu-device-loss-fallback, webgpu-capability-gate, tsl-fullscreen-background, tsl-compute-particles, renderpipeline-bloom, tsl-vertex-displacement]
updated: "2026-12-24"
---

# three.js WebGPU path

## What it is

Version 0.188.0 at the pin (`threejs:package.json`), MIT (`threejs:LICENSE`). Two renderers ship side by side. `WebGLRenderer` is the default and mature choice; `WebGPURenderer` is the path for TSL, compute, node materials and `RenderPipeline` (`threejs:docs/llms.txt`). Import from `three/webgpu` and `three/tsl`; add-ons under `three/addons/`.

## Verified behaviour

- `new THREE.WebGPURenderer(options)` builds a WebGPU backend and falls back to a WebGL 2 backend if initialisation fails, with a console warning. `forceWebGL: true` skips WebGPU (`threejs:src/renderers/webgpu/WebGPURenderer.js`).
- `await renderer.init()` before `render()`. `init()` caches its promise and rejects only if both backends fail; `compute()` before init warns and uses the async path (`threejs:src/renderers/common/Renderer.js`).
- `renderer.onDeviceLost` is assignable. The default sets an internal lost flag after which `render()` and `compute()` do nothing, so call the original from your override (`threejs:src/renderers/common/Renderer.js`). The WebGPU backend reports `device.lost` unless the reason is `destroyed`; the WebGL backend reports `webglcontextlost` (`threejs:src/renderers/webgpu/WebGPUBackend.js`, `threejs:src/renderers/webgl-fallback/WebGLBackend.js`). No automatic restore path was found.
- `examples/jsm/capabilities/WebGPU.js` offers `WebGPU.isAvailable()` (it requests an adapter at module load) and `getErrorMessage()` (`threejs:examples/jsm/capabilities/WebGPU.js`).
- Post-processing: `new THREE.RenderPipeline(renderer, outputNode)` with `render()`, `needsUpdate` and `dispose()` (`threejs:src/renderers/common/RenderPipeline.js`). The older `PostProcessing` name is deprecated since r183.
- Full-screen node materials: `QuadMesh` (`threejs:src/renderers/common/QuadMesh.js`). `scene.backgroundNode` is supported (`threejs:src/renderers/common/Background.js`).

Bloom through the pipeline, following the example (`threejs:examples/webgpu_postprocessing_bloom.html`):

```js
import * as THREE from 'three/webgpu';
import { pass } from 'three/tsl';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';

const renderPipeline = new THREE.RenderPipeline(renderer);
const scenePassColor = pass(scene, camera).getTextureNode('output');
const bloomPass = bloom(scenePassColor);
renderPipeline.outputNode = scenePassColor.add(bloomPass);
// bloomPass.threshold.value, .strength.value and .radius.value are uniforms
// in the loop: renderPipeline.render();
```

## When not to use

- Projects that depend on `ShaderMaterial`, `onBeforeCompile` or `postprocessing` effects: those are WebGL paths. Under `WebGPURenderer` they need TSL rewrites, and the old `GTAOPass`, `SAOPass` and `SSAOPass` are replaced by TSL `ao()` and `ssao()` (`threejs:docs/llms.txt`).
- A decorative gradient in a project without three.js: use CSS, Paper Shaders or OGL.

## Performance and accessibility cost

The full build is large; lazy-load it. WebGPU does not by itself make a scene fast: fill rate, draw calls and post passes still dominate. There is no reduced-motion handling in the library; freeze your own time uniform and render on demand. Canvas content is invisible to assistive technology, so keep text and controls in the DOM.

## Licence and reuse

MIT. Keep the copyright and licence notice when copying example code. Recipes: `knowledge/implementation-recipes/webgpu-safe-boot.md`, `tsl-animated-background.md`, `tsl-compute-particles.md`. Related: `knowledge/shaders/tsl-fundamentals.md`, `knowledge/shaders/webgpu-readiness-2026.md`.
