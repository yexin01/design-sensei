---
title: "TSL fundamentals and shader reference sources"
kind: shader
summary: "Writing shaders in Three Shading Language: uniforms, noise, vertex displacement and compute, the differences from GLSL strings, plus where to read procedural shader technique without copying restricted code."
source_ids: [threejs, shader-skills, lygia]
pattern_ids: [tsl-fullscreen-background, tsl-compute-particles, tsl-vertex-displacement, shader-art-coding-reference]
updated: "2026-12-24"
---

# TSL fundamentals

## The model

TSL describes a shader as a graph of JavaScript nodes that three.js compiles to WGSL or GLSL (`threejs:docs/llms.txt`). Use it with `WebGPURenderer`; the same code then runs on the WebGL 2 fallback.

```js
import { Fn, uniform, uv, vec3, mx_noise_float, positionLocal, normalLocal } from 'three/tsl';

const uTime = uniform(0);                      // you advance it, so you can freeze it
const wobble = Fn(() => {
  const n = mx_noise_float(positionLocal.mul(2).add(uTime.mul(0.3)));
  return positionLocal.add(normalLocal.mul(n.mul(0.08)));
})();
material.positionNode = wobble;                // NodeMaterial
material.colorNode = vec3(uv(), 0.8);
```

## Rules

- Build a material once. Change values through `uniform().value`; rebuilding the node graph recompiles.
- Use `Fn(() => ...)()` for reusable blocks, and `.element(instanceIndex)` with `instancedArray` for storage buffers (`threejs:examples/webgpu_compute_particles.html`).
- Drive time with your own uniform when you need reduced-motion or pause control; the built-in `time` node always advances.
- Types are inferred from constructors (`float`, `vec2`, `color`); `.mul()`, `.add()` and friends replace operators.
- Debugging happens in the generated shader, so keep graphs small and test on both backends.

## Reference reading, with reuse limits

- `shader-skills` is an MIT agent skill with procedural GLSL for Shadertoy and WebGL2 and a checker (`shader-skills:skills/shader-art-coding/SKILL.md`). Its noise file states the functions are original and the math follows cited articles (`shader-skills:skills/shader-art-coding/glsl/noise.glsl`); the third-party articles themselves were not reviewed. It is GLSL, not TSL.
- `lygia` is a large GLSL and WGSL function library under the Prosperity Public License 3.0.0: non-commercial use, with a short commercial trial. It is registered reference-only; do not copy code from it into commercial work.

## When not to use

Projects staying on `WebGLRenderer` with existing `ShaderMaterial` code, or one-off 2D effects where GLSL with OGL is smaller.

## Performance and accessibility

Noise per pixel is the usual cost; lower the render scale before lowering quality. Animated shaders are motion: freeze the time uniform under `prefers-reduced-motion`.

## Licence and reuse

three.js is MIT. See each source's entry in the catalog before copying anything.
