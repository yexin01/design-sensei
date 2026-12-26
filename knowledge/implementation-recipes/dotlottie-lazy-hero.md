---
title: "Recipe: lazy dotLottie hero with reduced motion and pause"
kind: recipe
summary: "Load a dotLottie animation only when rendered, keep a still frame for reduced motion, give a pause button, self-host the WASM file and rely on the default offscreen freeze."
source_ids: [dotlottie-web]
pattern_ids: [dotlottie-lazy-offscreen-pause]
updated: "2026-12-25"
---

# Recipe: lazy dotLottie hero

## Goal

A designer's animation in the hero that does not block the first paint or ignore user settings.

## When to use, and when not

Only for real illustration work. A spinner or a two-state icon is SVG and CSS.

## Prerequisites

`@lottiefiles/dotlottie-react` 0.22.5 (`dotlottie-web:packages/react/package.json`), a `.lottie` file whose licence you
have checked.

## Steps

1. `npm install @lottiefiles/dotlottie-react @lottiefiles/dotlottie-web@0.85.0`. The second is the version
   `dotlottie-react` 0.22.5 depends on; step 2 imports from it, which strict installers (pnpm) refuse unless it is a direct
   dependency. Keep the two in step when upgrading.
2. If your Content Security Policy or privacy rules forbid CDNs, copy `dotlottie-player.wasm` and
   `dotlottie-player.simd.wasm` from `@lottiefiles/dotlottie-web` (both are package exports) to your static folder.
   `setWasmUrl` turns off the automatic SIMD choice and CDN fallback, so choose yourself: call
   `setWasmUrl(isWasmSimdSupported() ? '/dotlottie-player.simd.wasm' : '/dotlottie-player.wasm')` in the lazy loader,
   with `isWasmSimdSupported` from `@lottiefiles/dotlottie-web`.
3. Component:

```tsx
'use client'
import { Component, lazy, Suspense, useCallback, useEffect, useState, type ReactNode } from 'react'
import type { DotLottie } from '@lottiefiles/dotlottie-react'

const DotLottieReact = lazy(async () => {
  const mod = await import('@lottiefiles/dotlottie-react')
  return { default: mod.DotLottieReact }
})

const LABEL = 'Orders moving from warehouse to door'
const still = ( // block: an inline image adds a few pixels below itself, and the page would move when the player replaces it
  <img src="/hero-still.svg" alt={LABEL} style={{ display: 'block', width: '100%', height: '100%', objectFit: 'contain' }} />
)

// A player chunk that fails to load throws while rendering: show the still, not a blank page.
class KeepStill extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch() { this.props.onError() } // also takes the pause button away
  render() { return this.state.failed ? still : this.props.children }
}

function useReduceMotion() {
  const [reduce, setReduce] = useState(true) // assume reduced until the browser answers
  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)')
    const sync = () => setReduce(query.matches)
    sync()
    query.addEventListener('change', sync)
    return () => query.removeEventListener('change', sync)
  }, [])
  return reduce
}

export function HeroAnimation() {
  const reduce = useReduceMotion()
  const [player, setPlayer] = useState<DotLottie | null>(null)
  const [paused, setPaused] = useState(false)
  const [failed, setFailed] = useState(false)

  const attach = useCallback((instance: DotLottie | null) => {
    instance?.addEventListener('loadError', () => setFailed(true)) // the .lottie or the WASM did not load
    setPlayer(instance)
  }, [])

  useEffect(() => {
    if (!player) return
    const apply = () => {
      if (reduce) {
        player.pause()
        player.setFrame(Math.max(0, player.totalFrames - 1))
      } else if (paused) {
        player.pause()
      } else {
        player.play()
      }
    }
    if (player.isLoaded) apply()
    player.addEventListener('load', apply)
    return () => player.removeEventListener('load', apply)
  }, [player, reduce, paused])

  return (
    <figure style={{ position: 'relative', aspectRatio: '4 / 3' }}>
      {failed ? still : (
        <KeepStill onError={() => setFailed(true)}>
          <Suspense fallback={still}>
            <DotLottieReact src="/hero.lottie" loop autoplay={false} dotLottieRefCallback={attach}
              role="img" aria-label={LABEL} />
          </Suspense>
        </KeepStill>
      )}
      {!reduce && !failed && ( // over the picture, so that it does not push the page when it appears
        <button type="button" aria-pressed={paused} onClick={() => setPaused((p) => !p)}
          style={{ position: 'absolute', insetInlineEnd: 8, insetBlockEnd: 8 }}>
          Pause animation
        </button>
      )}
    </figure>
  )
}
```

Pick the still frame that reads best; the last frame is only a default. The player freezes rendering off screen by itself
(`freezeOnOffscreen`, on by default).

## Reduced motion

No autoplay, a still frame and no pause button, because nothing moves. A file that fails to load leaves the still image.

## Verification checklist

- [ ] The WASM and player code load after first paint (network panel).
- [ ] Reduced motion shows one frame.
- [ ] Scrolling away stops rendering; navigating away leaves no growing memory.
- [ ] The box keeps its size while loading and when the pause button appears.
- [ ] A blocked `.lottie`, WASM file or player chunk leaves the still image and no empty canvas.

## Upstream references

`dotlottie-web:packages/web/src/dotlottie.ts`, `dotlottie-web:packages/react/src/base-dotlottie-react.tsx`.

## Licence notes

The player is MIT. Animation files have their own licences. The code above is original.
