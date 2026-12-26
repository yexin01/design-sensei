---
title: "Paper mesh gradient over a CSS gradient"
kind: recipe
summary: "A Paper Shaders MeshGradient mounted only where WebGL2 works, above a CSS gradient of the same colours, with a pixel cap, zero speed for reduced motion, plus the NOTICE credit of the package."
source_ids: [paper-shaders]
pattern_ids: [paper-mesh-gradient-with-css-fallback, paper-grain-gradient, paper-liquid-metal-logo]
updated: "2026-12-25"
---

# Paper mesh gradient over a CSS gradient

## Goal

A slow organic gradient behind a hero with a CSS gradient that looks right without it.

## When to use

- A designed gradient that CSS cannot express, with little custom code.
- Not when a still CSS gradient is enough, and not for long reading surfaces.

## Prerequisites

- `@paper-design/shaders-react` 0.0.84 with React 18 or 19 (`paper-shaders:packages/shaders-react/package.json`). Pin the exact version: the project says it will ship breaking changes under 0.0.x (`paper-shaders:README.md`).
- Apache-2.0 with a `NOTICE` file whose line, "Powered by Paper Shaders", must travel with copies of the work (`paper-shaders:NOTICE`). Put it in your third-party notices.
- The mount gets a `webgl2` context and throws when it cannot (`paper-shaders:packages/shaders/src/shader-mount.ts`). The React wrapper creates it inside an async function in an effect, so an error boundary does not catch it (`paper-shaders:packages/shaders-react/src/shader-mount.tsx`). Check support before mounting.

## Steps

```jsx
// file: HeroGradient.jsx
import { useEffect, useState } from 'react';
import { MeshGradient } from '@paper-design/shaders-react';

// White text is at least 4.5:1 on each of these; a pale stop would break that where the text sits over it.
const colors = ['#0b1020', '#3b5bdb', '#7950f2', '#4263eb'];
const fallback = `linear-gradient(135deg, ${colors[0]}, ${colors[1]} 40%, ${colors[2]} 70%, ${colors[3]})`;

function useCanUseWebGL2() {
  const [ok, setOk] = useState(false);
  useEffect(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    setOk(!!gl);
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
  }, []);
  return ok;
}

export function HeroGradient({ children }) {
  const canUse = useCanUseWebGL2();
  // Reduced until the browser answers: the server has no matchMedia and the first client render must match it.
  const [still, setStill] = useState(true);
  useEffect(() => {
    const list = matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setStill(list.matches);
    update();
    list.addEventListener('change', update);
    return () => list.removeEventListener('change', update);
  }, []);

  return (
    <section style={{ position: 'relative', minHeight: '60vh', background: fallback }}>
      {canUse && (
        <MeshGradient
          aria-hidden="true"
          colors={colors}
          distortion={0.8}
          swirl={0.1}
          speed={still ? 0 : 0.3}
          maxPixelCount={1280 * 720}
          style={{ position: 'absolute', inset: 0 }}
        />
      )}
      <div style={{ position: 'relative' }}>{children}</div>
    </section>
  );
}
```

```jsx
// file: main.jsx
import { createRoot } from 'react-dom/client';
import { HeroGradient } from './HeroGradient.jsx';

createRoot(document.getElementById('root')).render(
  <HeroGradient><h1 style={{ color: '#fff', margin: 0, padding: '4rem 2rem' }}>Release 4</h1></HeroGradient>,
);
```

`speed={0}` stops the animation loop; the mount only runs `requestAnimationFrame` while the speed is non-zero, and it pauses when the document is hidden or the element is offscreen (`paper-shaders:packages/shaders/src/shader-mount.ts`). It has no `prefers-reduced-motion` handling of its own and no context-loss listener was found in that file, so keep the CSS gradient.

`GrainGradient` and `LiquidMetal` follow the same shape. `LiquidMetal` processes an `image` you pass (a URL or element), so the logo must be same-origin or CORS-enabled (`paper-shaders:packages/shaders-react/src/shaders/liquid-metal.tsx`).

## Reduced-motion path

`speed` is zero, so one still frame is shown.

## Verification checklist

- [ ] With WebGL2 disabled the CSS gradient shows and no error is logged.
- [ ] Reduced motion shows a still frame.
- [ ] `maxPixelCount` keeps the drawing buffer bounded on large screens.
- [ ] Text contrast is at least 4.5:1 against the lightest colour.
- [ ] The NOTICE credit is in your third-party notices.

## Upstream references

`paper-shaders:README.md`, `paper-shaders:packages/shaders/src/shader-mount.ts`, `paper-shaders:packages/shaders-react/src/shaders/mesh-gradient.tsx`.
