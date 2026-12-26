---
title: "WebGPU safe boot with WebGL2 fallback and poster"
kind: recipe
summary: "Start a three.js WebGPURenderer without risking a blank hero: poster first, awaited init, automatic WebGL2 fallback, device-loss handling, reduced-motion still frame and offscreen pause."
source_ids: [threejs]
pattern_ids: [webgpu-safe-boot, webgpu-device-loss-fallback]
updated: "2026-12-25"
---

# WebGPU safe boot with WebGL2 fallback and poster

## Goal

The page shows a poster immediately. The renderer replaces it only after the first successful frame. Missing GPU support, a failed `init()` or a lost device leaves the poster in place.

## When to use

- Any three.js hero or background built on `three/webgpu`.
- Not for a plain animated gradient: CSS or a still image is cheaper (`knowledge/shaders/webgpu-readiness-2026.md`).

## Prerequisites

- `three` 0.188.0 was read at the pin (`threejs:package.json`). `WebGPURenderer` falls back to a WebGL 2 backend when WebGPU cannot start (`threejs:src/renderers/webgpu/WebGPURenderer.js`); the constructor options `forceWebGL`, `antialias` and `canvas` are read there and in `threejs:src/renderers/common/Backend.js`.
- `renderer.init()` is async and must finish before `render()`; it rejects only if both backends fail (`threejs:src/renderers/common/Renderer.js`).

## Steps

1. Markup: a poster image and an empty canvas in a sized box.

```html
<!-- file: index.html -->
<div id="stage" style="position:relative;width:100%;height:60vh">
  <img id="poster" src="poster.svg" alt="" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover">
  <canvas aria-hidden="true" style="position:absolute;inset:0;width:100%;height:100%;opacity:0"></canvas>
</div>
<script type="module" src="main.js"></script>
```

2. Boot function. three.js is fetched and the renderer created only when the section is near the viewport, and every failure path ends on the same fallback. A failed or lost renderer returns `null`.

```js
// file: safe-boot.js
const reduceQuery = matchMedia('(prefers-reduced-motion: reduce)');

export async function bootStage(stage, createScene, { forceWebGL = false } = {}) {
  const canvas = stage.querySelector('canvas');
  const fail = (reason) => {
    canvas.style.opacity = '0';
    stage.dataset.renderer = 'poster';
    stage.dataset.reason = reason;
    return null;
  };

  if (!navigator.gpu) {
    const test = document.createElement('canvas').getContext('webgl2');
    if (!test) return fail('no-webgl2-no-webgpu');
    test.getExtension('WEBGL_lose_context')?.loseContext(); // browsers cap live contexts
  }

  // Fetch three.js only once the section is near the viewport.
  await new Promise((resolve) => {
    const near = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { near.disconnect(); resolve(); }
    }, { rootMargin: '400px' });
    near.observe(stage);
  });

  let renderer;
  try {
    const THREE = await import('three/webgpu');
    renderer = new THREE.WebGPURenderer({ canvas, antialias: true, forceWebGL });
    await renderer.init();
  } catch (error) {
    console.warn('3D unavailable, keeping poster', error);
    return fail('init-failed');
  }

  const defaultLost = renderer.onDeviceLost;
  let raf = 0;
  let visible = true;
  let stopped = false; // device lost or torn down: nothing may restart the loop
  renderer.onDeviceLost = function (info) {
    defaultLost.call(this, info);
    stopped = true;
    cancelAnimationFrame(raf);
    fail('device-lost');
  };

  let built;
  try {
    built = await createScene(renderer);
  } catch (error) {
    console.warn('3D scene failed, keeping poster', error);
    renderer.dispose();
    return fail('scene-failed');
  }
  const { scene, camera, update } = built;
  const resize = () => {
    const { clientWidth: w, clientHeight: h } = stage;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  resize();

  const draw = (t) => { update(t / 1000); renderer.render(scene, camera); };
  const loop = (t) => { draw(t); raf = requestAnimationFrame(loop); };
  const start = () => {
    cancelAnimationFrame(raf);
    if (stopped) return;
    if (reduceQuery.matches) draw(0);
    else if (visible && !document.hidden) raf = requestAnimationFrame(loop);
  };

  const sized = new ResizeObserver(() => { resize(); start(); });
  const seen = new IntersectionObserver(([e]) => { visible = e.isIntersecting; visible ? start() : cancelAnimationFrame(raf); });
  const onVisibility = () => (document.hidden ? cancelAnimationFrame(raf) : start());
  sized.observe(stage);
  seen.observe(stage);
  document.addEventListener('visibilitychange', onVisibility);
  reduceQuery.addEventListener('change', start);

  draw(0);
  canvas.style.opacity = '1';
  stage.dataset.renderer = renderer.backend.isWebGPUBackend ? 'webgpu' : 'webgl2';
  start();

  const destroy = () => {
    stopped = true;
    cancelAnimationFrame(raf);
    sized.disconnect();
    seen.disconnect();
    document.removeEventListener('visibilitychange', onVisibility);
    reduceQuery.removeEventListener('change', start);
    renderer.dispose();
  };
  return { renderer, destroy };
}
```

3. A minimal scene and the call.

```js
// file: main.js
import { bootStage } from './safe-boot.js';

bootStage(document.getElementById('stage'), async () => {
  const THREE = await import('three/webgpu');
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 10);
  camera.position.z = 3;
  const mesh = new THREE.Mesh(new THREE.TorusKnotGeometry(0.6, 0.2, 128, 32), new THREE.MeshNormalNodeMaterial());
  scene.add(mesh);
  return { scene, camera, update: (seconds) => { mesh.rotation.y = seconds * 0.4; } };
}, { forceWebGL: new URLSearchParams(location.search).has('webgl') });
```

`?webgl` forces the fallback backend so you can test it on a WebGPU machine. In a single-page app call `destroy()` when the section goes away; it ends the loop and calls `renderer.dispose()` (which waits for init, `threejs:src/renderers/common/Renderer.js`). Dispose the geometries and materials you created yourself.

## Reduced-motion path

One frame is drawn at time zero and the loop never starts. Changing the setting while the page is open restarts or stops it.

## Verification checklist

- [ ] With WebGPU available the stage reports `webgpu`; with `?webgl` it reports `webgl2`.
- [ ] With both disabled the poster stays and `data-reason` says why.
- [ ] A failed `init()` or a scene that throws keeps the poster and logs one warning.
- [ ] Reduced motion draws a still frame.
- [ ] Scrolled off screen or in a hidden tab the loop stops.
- [ ] The poster matches the first frame closely enough that the swap is not jarring.

## Upstream references

`threejs:src/renderers/webgpu/WebGPURenderer.js`, `threejs:src/renderers/common/Renderer.js`, `threejs:docs/llms.txt`.
