---
title: "Full-screen fragment shader with OGL in a small bundle"
kind: recipe
summary: "Draw one full-screen triangle with OGL for a custom shader background at a fraction of three.js size, with DPR cap, resize handling, offscreen pause, context-loss fallback and a frozen frame for reduced motion."
source_ids: [ogl]
pattern_ids: [ogl-fullscreen-triangle-shader, ogl-flowmap-cursor]
updated: "2026-12-25"
---

# Full-screen shader with OGL

## Goal

A custom fragment shader as a section background without a full 3D engine.

## When to use

- One or two full-screen effects you write yourself.
- Not for scenes with models, lights and loaders (use three.js), or for a gradient CSS can draw.

## Prerequisites

- `ogl` 1.0.11. The README and `package.json` declare the Unlicense, but the repository has no `LICENSE` file, so the catalog records the licence as unverified: use the npm dependency and do not copy its source (`ogl:README.md`, `ogl:package.json`).
- The API used: `Renderer`, `Program`, `Mesh`, `Triangle` (`ogl:src/index.js`, `ogl:src/core/Renderer.js`, `ogl:src/extras/Triangle.js`).

## Steps

```html
<!-- file: index.html -->
<div id="fx" style="position:relative;height:60vh;background:linear-gradient(#0b1020,#1c2a5a)"></div>
<script type="module" src="main.js"></script>
```

```js
// file: main.js
import { Renderer, Program, Mesh, Triangle } from 'ogl';

// Returns a teardown, for a single-page app that removes the section.
export function mountFx(host) {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  // OGL's Renderer throws when no context can be created, so probe first.
  const probe = document.createElement('canvas');
  const test = probe.getContext('webgl2') ?? probe.getContext('webgl');
  if (!test) return () => {};
  test.getExtension('WEBGL_lose_context')?.loseContext(); // browsers cap live contexts

  const renderer = new Renderer({ dpr: Math.min(devicePixelRatio, 1.5), alpha: true, powerPreference: 'low-power' });
  const gl = renderer.gl;
  Object.assign(gl.canvas.style, { position: 'absolute', inset: '0' });
  gl.canvas.setAttribute('aria-hidden', 'true');
  host.appendChild(gl.canvas);

  const program = new Program(gl, {
    vertex: /* glsl */ `
      attribute vec2 position;
      attribute vec2 uv;
      varying vec2 vUv;
      void main() { vUv = uv; gl_Position = vec4(position, 0.0, 1.0); }
    `,
    fragment: /* glsl */ `
      precision highp float;
      uniform float uTime;
      varying vec2 vUv;
      void main() {
        float wave = sin(vUv.x * 6.0 + uTime) * 0.12 + sin(vUv.x * 2.0 - uTime * 0.6) * 0.1;
        float band = smoothstep(0.02, 0.45, abs(vUv.y - 0.5 - wave));
        gl_FragColor = vec4(mix(vec3(0.35, 0.55, 1.0), vec3(0.04, 0.06, 0.13), band), 1.0);
      }
    `,
    uniforms: { uTime: { value: 0 } },
  });
  const mesh = new Mesh(gl, { geometry: new Triangle(gl), program });

  let raf = 0;
  let visible = true;
  let lost = false;
  const draw = (seconds) => { program.uniforms.uTime.value = seconds; renderer.render({ scene: mesh }); };
  const loop = (t) => { draw(t / 1000); raf = requestAnimationFrame(loop); };
  const start = () => {
    cancelAnimationFrame(raf);
    if (lost) return; // a resize or tab switch must not restart the loop on a dead context
    if (reduce.matches) draw(3);
    else if (visible && !document.hidden) raf = requestAnimationFrame(loop);
  };
  const ro = new ResizeObserver(() => { renderer.setSize(host.clientWidth, host.clientHeight); start(); });
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; visible ? start() : cancelAnimationFrame(raf); });
  const onVisibility = () => (document.hidden ? cancelAnimationFrame(raf) : start());
  const onLost = (e) => { e.preventDefault(); lost = true; cancelAnimationFrame(raf); gl.canvas.remove(); };
  ro.observe(host);
  io.observe(host);
  document.addEventListener('visibilitychange', onVisibility);
  reduce.addEventListener('change', start);
  gl.canvas.addEventListener('webglcontextlost', onLost);
  host.dataset.renderer = 'webgl';

  return function destroy() {
    cancelAnimationFrame(raf);
    ro.disconnect();
    io.disconnect();
    document.removeEventListener('visibilitychange', onVisibility);
    reduce.removeEventListener('change', start);
    gl.canvas.removeEventListener('webglcontextlost', onLost);
    gl.canvas.remove();
    gl.getExtension('WEBGL_lose_context')?.loseContext(); // this canvas is never used again
  };
}

mountFx(document.getElementById('fx'));
```

OGL's `Renderer` throws when no context exists and has no context-loss handling of its own (both visible in `ogl:src/core/Renderer.js`, the latter as a TODO), so the recipe probes first and removes the canvas on loss, leaving the CSS gradient. For a pointer trail, `Flowmap` keeps a small ping-pong texture you sample in the fragment shader (`ogl:src/extras/Flowmap.js`, `ogl:examples/mouse-flowmap.html`); it adds render passes, so enable it only on fine pointers.

## Reduced-motion path

One frame at a fixed time, no loop.

## Verification checklist

- [ ] The bundle of `main.js` with `ogl` is under 15 kB gzipped (this recipe measured it with esbuild).
- [ ] Without WebGL the gradient remains and nothing throws.
- [ ] Offscreen and hidden tabs stop the loop.
- [ ] After a lost context a resize or tab switch draws nothing; after teardown no frames are requested.
- [ ] Contrast is checked over the brightest part of the wave.

## Upstream references

`ogl:src/core/Renderer.js`, `ogl:src/extras/Triangle.js`, `ogl:src/extras/Flowmap.js`, `ogl:examples/mouse-flowmap.html`.
