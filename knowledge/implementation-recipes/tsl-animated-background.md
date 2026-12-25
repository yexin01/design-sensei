---
title: "Animated gradient background in TSL with a frozen reduced-motion frame"
kind: recipe
summary: "A full-screen noise gradient written once in Three Shading Language, rendered with QuadMesh on WebGPU or WebGL2, with a CSS gradient underneath, a controlled time uniform and offscreen pause."
source_ids: [threejs]
pattern_ids: [tsl-fullscreen-background]
updated: "2026-12-24"
---

# Animated gradient background in TSL

## Goal

A soft drifting gradient behind a hero, written in TSL so the same code compiles to WGSL or GLSL. The CSS gradient is the page's real background; the canvas only enriches it.

## When to use

- The art direction needs organic movement that `conic-gradient` and transform animation cannot give.
- Not for a static gradient, and not when `three` is not already in the project and a 3 KB shader library would do (`knowledge/shaders/ogl.md`).

## Prerequisites

- `three` 0.188.0 (`threejs:package.json`). `QuadMesh` renders a full-screen triangle with a node material and works only with `WebGPURenderer` (`threejs:src/renderers/common/QuadMesh.js`). TSL functions come from `three/tsl`.
- Boot it through `knowledge/implementation-recipes/webgpu-safe-boot.md` in production; this file keeps the renderer code short.

## Steps

```html
<!-- file: index.html -->
<div id="bg" style="position:relative;height:70vh;background:linear-gradient(160deg,#0b1020,#3b5bdb)">
  <canvas aria-hidden="true" style="position:absolute;inset:0;width:100%;height:100%"></canvas>
</div>
<script type="module" src="main.js"></script>
```

```js
// file: main.js
import * as THREE from 'three/webgpu';
import { Fn, color, mix, mx_noise_float, smoothstep, uniform, uv, vec3 } from 'three/tsl';

const host = document.getElementById('bg');
const canvas = host.querySelector('canvas');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');

const uTime = uniform(0);
const material = new THREE.MeshBasicNodeMaterial();
material.colorNode = Fn(() => {
  const n = mx_noise_float(vec3(uv().mul(2.2), uTime.mul(0.08))).mul(0.5).add(0.5);
  const base = mix(color('#0b1020'), color('#3b5bdb'), smoothstep(0.25, 0.65, n));
  return mix(base, color('#a5d8ff'), smoothstep(0.65, 0.95, n));
})();
const quad = new THREE.QuadMesh(material);

try {
  const renderer = new THREE.WebGPURenderer({ canvas, antialias: false });
  await renderer.init();
  const timer = new THREE.Timer();
  timer.connect(document);
  let raf = 0;
  let visible = true;

  const draw = () => quad.render(renderer);
  const loop = (stamp) => {
    timer.update(stamp);
    uTime.value = timer.getElapsed();
    draw();
    raf = requestAnimationFrame(loop);
  };
  const start = () => {
    cancelAnimationFrame(raf);
    if (reduce.matches) { uTime.value = 12; draw(); }
    else if (visible) raf = requestAnimationFrame(loop);
  };
  const resize = () => {
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1) * 0.75);
    renderer.setSize(host.clientWidth, host.clientHeight, false);
    start();
  };

  new ResizeObserver(resize).observe(host);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; visible ? start() : cancelAnimationFrame(raf); }).observe(host);
  reduce.addEventListener('change', start);
  host.dataset.renderer = renderer.backend.isWebGPUBackend ? 'webgpu' : 'webgl2';
} catch (error) {
  host.dataset.renderer = 'css';
  canvas.remove();
}
```

The `time` node from TSL advances by itself; a `uniform` you set yourself is what makes freezing and pausing explicit. `timer.connect(document)` stops hidden-tab time from jumping forward.

## Reduced-motion path

One frame is drawn at a fixed non-zero time, so the still image has structure, and no loop runs.

## Verification checklist

- [ ] The canvas renders in both `webgpu` and `webgl2` (force with `forceWebGL: true`).
- [ ] With no GPU support the CSS gradient remains and the canvas is removed.
- [ ] Text over the background passes contrast against the lightest band.
- [ ] Reduced motion and offscreen stop the loop.
- [ ] Render scale: the recipe renders at 75 percent of CSS pixels; raise it only if banding or softness is visible.

## Upstream references

`threejs:src/renderers/common/QuadMesh.js`, `threejs:examples/webgpu_tsl_galaxy.html`, `threejs:docs/llms.txt`.
