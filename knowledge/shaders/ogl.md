---
title: "OGL: minimal WebGL library"
kind: shader
summary: "What OGL gives you for small custom shader effects, its Triangle and Flowmap helpers, missing context-loss handling, constructor throwing without WebGL, and why its licence is recorded as unverified."
source_ids: [ogl]
pattern_ids: [ogl-fullscreen-triangle-shader, ogl-flowmap-cursor]
updated: "2026-12-24"
---

# OGL

## What it is

A small zero-dependency WebGL library, version 1.0.11 (`ogl:package.json`): renderer, programs, geometry, meshes, render targets and extras such as `Triangle`, `Flowmap`, `Post`, `GLTFLoader` (`ogl:src/index.js`). It is closer to raw WebGL than three.js.

## Verified behaviour

- `new Renderer({ dpr, alpha, antialias, powerPreference, webgl })` tries WebGL 2 and then WebGL 1. If neither exists it logs an error and then throws on the next line, so probe for a context first (`ogl:src/core/Renderer.js`).
- `Triangle` is the oversized full-screen triangle with `position` and `uv` attributes (`ogl:src/extras/Triangle.js`).
- `Flowmap` keeps two render targets (default 128 px) and fades pointer velocity into them for trail distortion (`ogl:src/extras/Flowmap.js`, `ogl:examples/mouse-flowmap.html`).
- The renderer carries a TODO for context loss: handle `webglcontextlost` yourself (`ogl:src/core/Renderer.js`).

## When to use and not

Use for one or two full-screen shaders or a cursor effect where bundle size matters. Do not use it for lit 3D scenes, loaders and animation systems (three.js), or for effects CSS can draw.

## Performance and accessibility

The recipe bundle was under 15 kB gzipped with esbuild. Fill cost is the shader's, not the library's: cap DPR, stop loops offscreen, draw one frame for reduced motion, mark the canvas `aria-hidden`.

## Licence and reuse

The README and `package.json` declare the Unlicense (public domain dedication) but there is no `LICENSE` file at the pin (`ogl:README.md`, `ogl:package.json`). The catalog therefore records the licence as unverified: depend on the npm package, do not vendor or copy source, and confirm with the authors if you need to. Recipe: `knowledge/implementation-recipes/ogl-fullscreen-shader.md`.
