---
title: "Layered shaders.com background with telemetry off"
kind: recipe
summary: "Compose a shaders package background in React with disableTelemetry set, an onUnavailable fallback to a CSS gradient, no mount at all without WebGPU or for reduced motion, with its telemetry behaviour written down."
source_ids: [shaders-com]
pattern_ids: [shaders-com-layered-background]
updated: "2026-12-25"
---

# shaders.com layered background

## Goal

Designer-style layered effects (gradient plus grain plus cursor trail) over a CSS gradient that stands alone.

## When to use

- You want composable layers without writing shaders and your audience has WebGPU.
- Not where Firefox or older browsers must see the effect: the engine is WebGPU only (`shaders-com:packages/core/src/gpu/support.ts`), and WebGPU is not Baseline.

## Prerequisites

- `shaders` 5.2.0 with React 18 or 19 (`shaders-com:packages/shaders/package.json`), MIT.
- **Telemetry.** By default the engine samples about 5 percent of sessions on hosts other than shaders.com, localhost and 127.0.0.1, unless the browser sends `doNotTrack`. After about five seconds it sends a POST to `https://shaders.com/api/telemetry` with the hostname, browser family, device type, renderer type, frame timing statistics, component names and a random session id (`shaders-com:packages/core/src/telemetry/config.ts`, `shaders-com:packages/core/src/telemetry/index.ts`, `shaders-com:packages/core/src/telemetry/collector.ts`, `shaders-com:packages/core/src/telemetry/types.ts`). Set `disableTelemetry` on every `<Shader>`; it is read on mount only (`shaders-com:packages/react/src/engine/Shader.tsx`). Treat any analytics as a consent matter in your jurisdiction.

## Steps

```jsx
// file: ShaderHero.jsx
import { useEffect, useState } from 'react';
import { Shader, FlowingGradient, FilmGrain, isWebGPUSupported } from 'shaders/react';

const fallback = 'linear-gradient(135deg, #0a0015, #6b17e6 55%, #c81e4a)'; // white text stays at 4.5:1 or better

export function ShaderHero({ children }) {
  const [unavailable, setUnavailable] = useState(null);
  // Reduced until the browser answers: the server has no matchMedia and the first client render must match it.
  const [still, setStill] = useState(true);
  useEffect(() => {
    const list = matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setStill(list.matches);
    update();
    list.addEventListener('change', update);
    return () => list.removeEventListener('change', update);
  }, []);
  const run = !still && unavailable === null && isWebGPUSupported();

  return (
    <section style={{ position: 'relative', minHeight: '60vh', background: fallback }}>
      {run && (
        <Shader
          disableTelemetry
          aria-hidden="true"
          onUnavailable={(reason) => setUnavailable(reason)}
          style={{ position: 'absolute', inset: 0 }}
        >
          <FlowingGradient colorA="#0a0015" colorB="#6b17e6" colorC="#c81e4a" speed={0.4} />
          <FilmGrain strength={0.2} />
        </Shader>
      )}
      <div style={{ position: 'relative' }} data-mode={run ? 'shader' : 'css'}>{children}</div>
    </section>
  );
}
```

```jsx
// file: main.jsx
import { createRoot } from 'react-dom/client';
import { ShaderHero } from './ShaderHero.jsx';

createRoot(document.getElementById('root')).render(
  <ShaderHero><h1 style={{ color: '#fff', margin: 0, padding: '4rem 2rem' }}>Studio</h1></ShaderHero>,
);
```

`isWebGPUSupported()` only checks that `navigator.gpu` exists; an adapter can still be refused, which is what `onUnavailable` reports (reasons include `unsupported`, `no-adapter`, `device-lost`, `out-of-memory`). The engine pauses when the element is hidden.

## Reduced-motion path

Under reduced motion the shader is not mounted and the gradient is shown, also when the setting changes on an open page.

## Verification checklist

- [ ] Every `<Shader>` in the source has `disableTelemetry`. A quiet network panel proves nothing on its own: without the
      prop only about 5 percent of loads send, and none from localhost.
- [ ] In a browser without WebGPU the gradient shows and the console is quiet.
- [ ] Reduced motion shows the gradient.
- [ ] Contrast is checked against the brightest layer colour.

## Upstream references

`shaders-com:packages/react/src/engine/Shader.tsx`, `shaders-com:packages/core/src/gpu/support.ts`, `shaders-com:packages/core/src/telemetry/index.ts`, `shaders-com:skills/shaders/SKILL.md`.
