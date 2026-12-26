---
title: "Merged post effects in R3F with bloom, vignette and SMAA"
kind: recipe
summary: "Add bloom, vignette and SMAA to an R3F scene with one merged EffectPass where possible, a half-resolution tier for small devices, a version pin for the postprocessing three range and a still frame under reduced motion."
source_ids: [react-postprocessing, postprocessing, react-three-fiber]
pattern_ids: [merged-effect-pass, selective-bloom-emissive, smaa-pass]
updated: "2026-12-25"
---

# Merged post effects in R3F

## Goal

Glow on bright objects, a gentle vignette and anti-aliasing with few full-screen passes.

## When to use

- A hero scene where glow is part of the art direction.
- Not to hide a flat scene, and not for UI text rendered in WebGL (bloom and blur reduce legibility).

## Prerequisites

- `@react-three/postprocessing` 3.2.x with `@react-three/fiber >=9.7.0`, `postprocessing ^6.36.0`, React 19 and `three >=0.156` (`react-postprocessing:package.json`).
- `postprocessing` 6.39.6 declares `three >= 0.168.0 < 0.188.0` (`postprocessing:package.json`), so it does **not** accept three 0.188 yet. Pin `three` to a supported minor (for example `~0.187.0`) until a release widens the range.
- This composer is WebGL only. With `WebGPURenderer` use the TSL `RenderPipeline` instead (`knowledge/shaders/tsl-fundamentals.md`).

## Steps

`EffectComposer` groups consecutive effects into one `EffectPass`; it keeps a convolution effect apart from another convolution or an effect that rewrites UVs (`react-postprocessing:src/EffectComposer.tsx`). The defaults are 4x multisampling and half-float buffers, and it switches the renderer to `NoToneMapping`.

```jsx
// file: Effects.jsx
import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, SMAA, ToneMapping, Vignette } from '@react-three/postprocessing';
import { ToneMappingMode } from 'postprocessing';

export function Scene({ still, small }) {
  return (
    <Canvas dpr={small ? 1 : [1, 1.5]} frameloop={still ? 'demand' : 'always'} gl={{ antialias: false }}>
      <color attach="background" args={['#05070f']} />
      <mesh>
        <icosahedronGeometry args={[1, 1]} />
        {/* bloom starts where luminance passes 1: this blue needs an intensity of about 8 to get there */}
        <meshStandardMaterial emissive="#4c6ef5" emissiveIntensity={8} color="#111" />
      </mesh>
      {/* kept under reduced motion: these effects do not move, and dropping them changes the picture */}
      <EffectComposer multisampling={0}>
        <Bloom mipmapBlur intensity={0.8} luminanceThreshold={1} />
        <Vignette offset={0.2} darkness={0.7} />
        <SMAA />
        <ToneMapping mode={ToneMappingMode.ACES_FILMIC} /> {/* the curve R3F uses without a composer */}
      </EffectComposer>
    </Canvas>
  );
}
```

```jsx
// file: main.jsx
import { useSyncExternalStore } from 'react';
import { createRoot } from 'react-dom/client';
import { Scene } from './Effects.jsx';

function useMedia(query) { // follows changes on an open page
  return useSyncExternalStore((notify) => {
    const list = matchMedia(query);
    list.addEventListener('change', notify);
    return () => list.removeEventListener('change', notify);
  }, () => matchMedia(query).matches);
}

function App() {
  const still = useMedia('(prefers-reduced-motion: reduce)');
  const small = useMedia('(pointer: coarse)');
  return <div style={{ height: '60vh' }}><Scene still={still} small={small} /></div>;
}

createRoot(document.getElementById('root')).render(<App />);
```

`Bloom` above 1.0 threshold with emissive intensity above 1 gives selective glow without a second scene. For object lists use `SelectiveBloom` with a `selection` (`react-postprocessing:src/effects/SelectiveBloom.tsx`), which costs an extra pass.

## Reduced-motion path

The frame loop is on demand, so the same picture is drawn once and then left alone. The effects stay: they are not motion.

## Verification checklist

- [ ] `npm ls three` shows a version inside the postprocessing range.
- [ ] Only the emissive object glows.
- [ ] Colours match the un-composed scene closely (tone mapping is applied once, at the end).
- [ ] Frame time is measured with the effects on and off on a mid-range phone.

## Upstream references

`react-postprocessing:src/EffectComposer.tsx`, `react-postprocessing:src/effects/Bloom.tsx`, `react-postprocessing:src/effects/SMAA.tsx`, `postprocessing:src/effects/BloomEffect.js`.
