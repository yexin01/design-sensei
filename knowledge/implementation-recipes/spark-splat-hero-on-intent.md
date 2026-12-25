---
title: "Gaussian splat hero loaded on intent"
kind: recipe
summary: "Show a poster, and only when the visitor asks for it download three.js, Spark and a splat file, render with a capped pixel ratio and no MSAA, and dispose everything when closed."
source_ids: [spark]
pattern_ids: [splat-hero-poster-load-on-intent]
updated: "2026-12-24"
---

# Splat hero loaded on intent

## Goal

A captured scene or object in 3D without paying its download on every visit.

## When to use

- Real-world captures (rooms, objects) where a mesh would look wrong.
- Not for text-heavy pages, strict budgets or users on metered data without consent.

## Prerequisites

- `@sparkjsdev/spark` 2.4.0, MIT, with `three >=0.180.0` (`spark:package.json`). It renders with `THREE.WebGLRenderer` and supports `.ply`, `.spz`, `.splat`, `.ksplat` and `.sog` files (`spark:README.md`).
- Splat budget rule of thumb from the project: Quest 3 up to 1M, Android phones 1 to 2M, iPhone 1 to 3M, computers 1 to 5M; keep `antialias: false` (`spark:docs/docs/performance.md`). Figures are upstream guidance, not measured here.

## Steps

```html
<!-- file: index.html -->
<figure id="hero" style="position:relative;margin:0;width:100%;height:60vh;background:#10131a">
  <img src="poster.svg" alt="Captured workshop bench with tools" style="width:100%;height:100%;object-fit:cover">
  <canvas style="position:absolute;inset:0;width:100%;height:100%" hidden></canvas>
  <button type="button" style="position:absolute;right:1rem;bottom:1rem">View in 3D</button>
  <p role="status" style="position:absolute;left:1rem;bottom:0;color:#fff"></p>
</figure>
<script type="module" src="main.js"></script>
```

```js
// file: main.js
const figure = document.getElementById('hero');
const canvas = figure.querySelector('canvas');
const button = figure.querySelector('button');
const status = figure.querySelector('[role="status"]');
const URL_SPLAT = 'scene.splat';

button.addEventListener('click', async () => {
  button.disabled = true;
  status.textContent = 'Loading';
  try {
    const [THREE, { SparkRenderer, SplatMesh }, { OrbitControls }] = await Promise.all([
      import('three'),
      import('@sparkjsdev/spark'),
      import('three/addons/controls/OrbitControls.js'),
    ]);
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    renderer.setSize(figure.clientWidth, figure.clientHeight, false);
    canvas.hidden = false;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(60, figure.clientWidth / figure.clientHeight, 0.1, 100);
    camera.position.set(0, 0, 3);
    const spark = new SparkRenderer({ renderer });
    scene.add(spark);

    const splat = new SplatMesh({ url: URL_SPLAT });
    splat.quaternion.set(1, 0, 0, 0); // OpenCV captures are upside down for three.js
    scene.add(splat);
    await splat.initialized;

    const controls = new OrbitControls(camera, canvas);
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    controls.autoRotate = !still;
    renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
    status.textContent = '';
    figure.dataset.state = 'ready';
    button.textContent = 'Close 3D view';
    button.disabled = false;
    button.addEventListener('click', () => {
      renderer.setAnimationLoop(null);
      controls.dispose();
      splat.dispose();
      spark.dispose();
      renderer.dispose();
      location.reload();
    }, { once: true });
  } catch (error) {
    console.warn(error);
    canvas.hidden = true;
    status.textContent = 'This browser cannot show the 3D view.';
  }
}, { once: true });
```

For a long-running page replace `location.reload()` with your own teardown and re-create the objects on the next click. The `quaternion.set(1, 0, 0, 0)` re-orientation comes from the project's loading guide (`spark:docs/docs/loading-splats.md`).

## Reduced-motion path

Auto-rotation is off; dragging still works.

## Verification checklist

- [ ] No three or Spark request is made before the click.
- [ ] A missing file shows the message and keeps the poster.
- [ ] The poster has descriptive alt text; the splat view is not the only source of information.
- [ ] Orientation and scale are right for your capture.

## Upstream references

`spark:README.md`, `spark:docs/docs/performance.md`, `spark:docs/docs/loading-splats.md`, `spark:src/SparkRenderer.ts`.
