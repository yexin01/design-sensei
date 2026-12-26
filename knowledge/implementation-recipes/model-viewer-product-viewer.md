---
title: "model-viewer product viewer with poster, lazy load and AR"
kind: recipe
summary: "A glTF product viewer with one web component: poster first, lazy loading near the viewport, orbit controls, AR modes, alt text, a custom AR button and no automatic rotation or prompt under reduced motion."
source_ids: [model-viewer]
pattern_ids: [model-viewer-product-ar, model-viewer-lazy-poster]
updated: "2026-12-24"
---

# model-viewer product viewer

## Goal

Shoppers rotate a product and, on supported phones, place it in their room. The page stays fast before anyone touches the model.

## When to use

- One product model that needs inspection and AR. This is the default choice before writing custom three.js.
- Not for custom shaders, many linked objects or scroll-driven camera work.

## Prerequisites

- `@google/model-viewer` 4.4.0, Apache-2.0. Its ES module build expects `three ^0.183.0` (`model-viewer:packages/model-viewer/package.json`); the self-contained `dist/model-viewer.min.js` bundles its own three.
- A `.glb` model, a poster image of the same framing, and for iOS Quick Look optionally a `.usdz` (`ios-src`).
- Attributes used here are declared in `model-viewer:packages/model-viewer/src/features/loading.ts`, `controls.ts`, `ar.ts` and `staging.ts`.

## Steps

```html
<!-- file: index.html -->
<model-viewer id="product" src="model.glb" poster="poster.svg" loading="lazy"
  alt="Ceramic travel mug, glazed blue, with a cork lid"
  camera-controls touch-action="pan-y" auto-rotate shadow-intensity="1"
  ar ar-modes="webxr scene-viewer quick-look"
  style="width:100%;height:60vh">
  <button slot="ar-button" type="button">View in your space</button>
</model-viewer>
<style> /* before the script has run, or if it never does: the poster, without the button */
  model-viewer:not(:defined) { display: block; background: url(poster.svg) center / contain no-repeat; }
  model-viewer:not(:defined) > * { display: none; }
</style>
<script type="module" src="main.js"></script>
```

```js
// file: main.js
import '@google/model-viewer/dist/model-viewer.min.js';

const viewer = document.getElementById('product');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');

function applyMotion() {
  if (reduce.matches) {
    viewer.removeAttribute('auto-rotate');
    viewer.setAttribute('interaction-prompt', 'none');
  } else {
    viewer.setAttribute('auto-rotate', '');
    viewer.setAttribute('interaction-prompt', 'auto');
  }
}
applyMotion();
reduce.addEventListener('change', applyMotion);

viewer.addEventListener('error', (event) => { // other errors (a lost context, an environment map) keep the viewer
  if (event.detail?.type !== 'loadfailure') return;
  viewer.replaceWith(Object.assign(new Image(), { src: 'poster.svg', alt: viewer.alt }));
});
viewer.addEventListener('load', () => { viewer.dataset.loaded = 'true'; });
```

The package source has no `prefers-reduced-motion` handling, so `auto-rotate` and the interaction prompt are yours to switch off. `loading="lazy"` loads near the viewport when `reveal="auto"`; `reveal="manual"` waits for `dismissPoster()` (`model-viewer:packages/model-viewer/src/features/loading.ts`). Draco, KTX2 and Meshopt decoder locations default to hosted URLs; set the static `dracoDecoderLocation`, `ktx2TranscoderLocation` and `meshoptDecoderLocation` to self-host them.

## Reduced-motion path

No automatic rotation and no finger-wiggle prompt; the user still rotates by dragging or arrow keys.

## Verification checklist

- [ ] The poster shows before the model and the model loads only when scrolled near.
- [ ] The viewer is focusable and arrow keys orbit it.
- [ ] `alt` describes the product, not the widget.
- [ ] AR button appears on a supported phone and is hidden elsewhere.
- [ ] Page scroll still works on touch (`touch-action="pan-y"`).

## Upstream references

`model-viewer:packages/model-viewer/src/features/loading.ts`, `model-viewer:packages/model-viewer/src/features/ar.ts`, `model-viewer:packages/model-viewer/src/features/controls.ts`, `model-viewer:packages/model-viewer/src/template.ts`.
