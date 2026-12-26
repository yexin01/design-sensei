---
title: "Many 3D views in the page from one canvas with drei View"
kind: recipe
summary: "Place several small 3D scenes inside ordinary HTML layout while rendering them through a single fixed canvas using drei View and View.Port, avoiding the browser WebGL context limit."
source_ids: [drei, react-three-fiber]
pattern_ids: [drei-view-many-canvases]
updated: "2026-12-24"
---

# One canvas, many views

## Goal

Product cards, feature tiles or diagrams each show their own 3D content, but the page creates one WebGL context.

## When to use

- Three or more 3D elements on one page.
- Not for a single hero, and not when the views need separate transparent stacking above other content.

## Prerequisites

- As in `knowledge/implementation-recipes/r3f-adaptive-quality-drei.md`. `View` cuts the one canvas with the scissor test into the rectangles of its HTML placeholders; `View.Port` renders them inside the canvas (`drei:src/web/View.tsx`, `drei:docs/portals/view.mdx`).

## Steps

```jsx
// file: Gallery.jsx
import { useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { PerspectiveCamera, View } from '@react-three/drei';

function Shape({ color, still }) {
  const ref = useRef(null);
  useFrame((_, delta) => { if (!still) ref.current.rotation.y += delta * 0.5; });
  return (
    <mesh ref={ref}>
      <torusKnotGeometry args={[0.6, 0.2, 100, 16]} />
      <meshStandardMaterial color={color} />
    </mesh>
  );
}

export function Gallery({ items, still }) {
  const container = useRef(null);
  return (
    <div ref={container} style={{ position: 'relative' }}>
      {items.map((item) => (
        <article key={item.id} style={{ display: 'grid', justifyItems: 'center' }}>
          <View className="tile" style={{ width: 220, height: 220 }}>
            <PerspectiveCamera makeDefault position={[0, 0, 3]} />
            <ambientLight intensity={0.6} />
            <directionalLight position={[2, 2, 3]} intensity={2} />
            <Shape color={item.color} still={still} />
          </View>
          <h3>{item.title}</h3>
        </article>
      ))}
      <Canvas
        eventSource={container}
        style={{ position: 'fixed', inset: 0, pointerEvents: 'none' }}
        dpr={[1, 1.5]}
        aria-hidden="true"
      >
        <View.Port />
      </Canvas>
    </div>
  );
}
```

```jsx
// file: main.jsx
import { useSyncExternalStore } from 'react';
import { createRoot } from 'react-dom/client';
import { Gallery } from './Gallery.jsx';

const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const subscribe = (notify) => {
  reduce.addEventListener('change', notify);
  return () => reduce.removeEventListener('change', notify);
};
const items = [
  { id: 'a', title: 'Plan', color: '#3b5bdb' },
  { id: 'b', title: 'Build', color: '#2f9e44' },
  { id: 'c', title: 'Ship', color: '#e8590c' },
];
function App() {
  const still = useSyncExternalStore(subscribe, () => reduce.matches); // follows changes on an open page
  return <Gallery items={items} still={still} />;
}

createRoot(document.getElementById('root')).render(<App />);
```

Each view needs its own camera and lights: they are separate scenes. `eventSource` points at the parent that holds both the HTML and the canvas, so pointer events reach the views (`drei:docs/portals/view.mdx`).

## Reduced-motion path

Views still render, but their `useFrame` animation is skipped. Add `frameloop="demand"` when nothing else moves and call `invalidate` when scroll or layout changes, since view rectangles follow the DOM.

## Verification checklist

- [ ] Only one canvas element exists.
- [ ] Views follow their tiles when the page scrolls and resizes.
- [ ] Text near a view is not hidden by the fixed canvas.
- [ ] Each tile has a text heading so the content does not exist only in pixels.

## Upstream references

`drei:src/web/View.tsx`, `drei:docs/portals/view.mdx`.
