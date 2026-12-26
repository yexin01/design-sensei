---
title: "GPU particles with TSL compute"
kind: recipe
summary: "Thousands of particles simulated on the GPU with instancedArray and compute nodes, drawn as instanced sprites, with a particle budget per device tier and a still frame for reduced motion."
source_ids: [threejs]
pattern_ids: [tsl-compute-particles]
updated: "2026-12-25"
---

# GPU particles with TSL compute

## Goal

A field of points that moves entirely on the GPU: no per-particle JavaScript.

## When to use

- A hero or a data-art moment where particle behaviour is the content.
- Not on every page, and not where the user needs to read text on top.

## Prerequisites

- `three` 0.188.0. `instancedArray`, `instanceIndex`, `Fn`, `SpriteNodeMaterial` and `renderer.compute()` follow `threejs:examples/webgpu_compute_particles.html`. Call `await renderer.init()` first; `compute()` before init logs a warning, then takes the async path (`threejs:src/renderers/common/Renderer.js`).
- Compute on the WebGL 2 backend is emulated with transform feedback and has limits; test the fallback on real devices (this catalog did not measure it).

## Steps

```html
<!-- file: index.html -->
<canvas id="c" style="width:100%;height:70vh;display:block" aria-hidden="true"></canvas>
<script type="module" src="main.js"></script>
```

```js
// file: main.js
import * as THREE from 'three/webgpu';
import { Fn, deltaTime, hash, instanceIndex, instancedArray, uniform, uv, vec3, shapeCircle } from 'three/tsl';

const canvas = document.getElementById('c');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const small = matchMedia('(max-width: 768px), (pointer: coarse)');
const COUNT = small.matches ? 8000 : 40000;

const renderer = new THREE.WebGPURenderer({ canvas, antialias: false });
// init rejects without both WebGPU and WebGL 2: remove the empty canvas and stop here
await renderer.init().catch((error) => { canvas.remove(); throw error; });

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
camera.position.z = 9;

const positions = instancedArray(COUNT, 'vec3');
const spread = uniform(6);

const seed = Fn(() => {
  const i = instanceIndex;
  positions.element(i).assign(vec3(hash(i), hash(i.add(1)), hash(i.add(2))).sub(0.5).mul(spread));
})().compute(COUNT);

const drift = Fn(() => {
  const p = positions.element(instanceIndex);
  const swirl = vec3(p.y.negate(), p.x, p.z.mul(-0.2));
  p.addAssign(swirl.mul(deltaTime.min(1 / 30)).mul(0.15)); // a long gap must not fling the cloud apart
})().compute(COUNT);

const material = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false });
material.positionNode = positions.toAttribute();
material.colorNode = vec3(0.55, 0.72, 1.0).mul(uv().y.add(0.4));
material.opacityNode = shapeCircle();
material.scaleNode = uniform(0.035);
const particles = new THREE.Sprite(material);
particles.count = COUNT;
particles.frustumCulled = false;
scene.add(particles);

await renderer.computeAsync(seed);

const resize = () => {
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
  camera.aspect = canvas.clientWidth / canvas.clientHeight;
  camera.updateProjectionMatrix();
  if (reduce.matches) renderer.render(scene, camera); // setSize cleared the canvas and no loop will redraw it
};
new ResizeObserver(resize).observe(canvas);
resize();

const frame = () => { if (!reduce.matches) renderer.compute(drift); renderer.render(scene, camera); };
const apply = () => {
  if (reduce.matches) { renderer.setAnimationLoop(null); renderer.render(scene, camera); }
  else renderer.setAnimationLoop(frame);
};
reduce.addEventListener('change', apply);
new IntersectionObserver(([e]) => (e.isIntersecting ? apply() : renderer.setAnimationLoop(null))).observe(canvas);
canvas.dataset.renderer = renderer.backend.isWebGPUBackend ? 'webgpu' : 'webgl2';
```

## Reduced-motion path

The seed positions are drawn once and the compute step never runs.

## Verification checklist

- [ ] Particle count follows the tier.
- [ ] Offscreen the loop stops.
- [ ] Frame time on a mid-range phone is within budget, or lower `COUNT`.
- [ ] Wrap in the safe boot recipe so a failed init keeps a poster.

## Upstream references

`threejs:examples/webgpu_compute_particles.html`, `threejs:src/renderers/common/Renderer.js`, `threejs:src/nodes/shapes/Shapes.js`.
