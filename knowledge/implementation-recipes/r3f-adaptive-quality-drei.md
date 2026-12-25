---
title: "R3F quality tiering with drei PerformanceMonitor"
kind: recipe
summary: "Step device pixel ratio up and down from measured frame rate with drei PerformanceMonitor, start low on small devices, stop rendering under reduced motion and give up to a fixed tier after repeated flip-flops."
source_ids: [drei, react-three-fiber]
pattern_ids: [adaptive-dpr-performance-monitor]
updated: "2026-12-24"
---

# R3F quality tiering with PerformanceMonitor

## Goal

The scene keeps its frame rate on weak hardware by rendering fewer pixels, and spends pixels only where the machine can.

## When to use

- A continuously animating scene whose cost is dominated by fill rate (shaders, transmission, post effects).
- Not for `frameloop="demand"` scenes that rarely draw; there is nothing to monitor.

## Prerequisites

- `@react-three/fiber` 9.x with React 19 (peer `>=19 <19.4`) and `three` (`react-three-fiber:packages/fiber/package.json`). `@react-three/drei` 10.x with `@react-three/fiber` `^9.0.0` and `three >=0.159` (`drei:package.json`).
- `PerformanceMonitor` averages the frame rate over windows and calls `onIncline` and `onDecline` against `bounds`; after `flipflops` reversals it calls `onFallback` (`drei:src/core/PerformanceMonitor.tsx`).

## Steps

```jsx
// file: AdaptiveStage.jsx
import { useEffect, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { PerformanceMonitor } from '@react-three/drei';

function useMedia(query) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const list = window.matchMedia(query);
    const update = () => setMatches(list.matches);
    list.addEventListener('change', update);
    return () => list.removeEventListener('change', update);
  }, [query]);
  return matches;
}

export function AdaptiveStage({ children, onDpr }) {
  const still = useMedia('(prefers-reduced-motion: reduce)');
  const small = useMedia('(max-width: 768px), (pointer: coarse)');
  const ceiling = Math.min(window.devicePixelRatio, small ? 1.5 : 2);
  const [dpr, setDpr] = useState(() => (small ? 1 : Math.min(ceiling, 1.5)));
  const step = (delta) => setDpr((d) => {
    const next = Math.min(ceiling, Math.max(0.75, d + delta));
    onDpr?.(next);
    return next;
  });

  return (
    <Canvas dpr={dpr} frameloop={still ? 'demand' : 'always'} gl={{ powerPreference: 'high-performance' }}>
      {!still && (
        <PerformanceMonitor
          flipflops={3}
          onIncline={() => step(0.25)}
          onDecline={() => step(-0.25)}
          onFallback={() => setDpr(1)}
        />
      )}
      {children}
    </Canvas>
  );
}
```

drei also ships `AdaptiveDpr`, which lowers resolution while `performance.regress()` is active, for example during camera drags (`drei:src/core/AdaptiveDpr.tsx`). It does not read `PerformanceMonitor`. Choose one of the two for a given canvas so they do not fight over the pixel ratio.

## Reduced-motion path

`frameloop="demand"` draws only when something invalidates, and the monitor is not mounted. Animations in your scene must also respect the setting, because `useFrame` callbacks only run when a frame is drawn.

## Verification checklist

- [ ] Under CPU throttling the pixel ratio steps down and stays within 0.75 and the ceiling.
- [ ] The default `bounds` come from the refresh rate; set them explicitly if your budget differs.
- [ ] With reduced motion on, the canvas draws once and stays idle.
- [ ] Post effects and render targets resize with the pixel ratio.

## Upstream references

`drei:src/core/PerformanceMonitor.tsx`, `drei:src/core/AdaptiveDpr.tsx`, `react-three-fiber:docs/advanced/scaling-performance.mdx`.
