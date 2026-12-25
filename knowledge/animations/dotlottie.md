---
title: "dotLottie Web"
kind: animation
summary: "The dotLottie web player 0.85.0 and React wrapper 0.22.5: canvas rendering through WASM, offscreen freezing by default, workers, state machines, the WASM CDN default and what it does not do for reduced motion or screen readers."
source_ids: [dotlottie-web]
pattern_ids: [dotlottie-lazy-offscreen-pause, dotlottie-state-machine-interaction]
updated: "2026-12-24"
---

# dotLottie Web

dotLottie Web plays Lottie JSON and `.lottie` files on a canvas using a WebAssembly engine. MIT, copyright
LottieFiles.com. Packages: `@lottiefiles/dotlottie-web` 0.85.0 (`dotlottie-web:packages/web/package.json`) and
`@lottiefiles/dotlottie-react` 0.22.5 (`dotlottie-web:packages/react/package.json`, React 17, 18 or 19 peer). The
repository also ships an agent skill (`dotlottie-web:SKILL.md`).

## Shape of the API

| Piece | What it does | Source |
|---|---|---|
| `new DotLottie({ canvas, src, autoplay, loop })` | Vanilla player. `data` instead of `src` for inline content. | `dotlottie-web:packages/web/src/types.ts` |
| `<DotLottieReact>` | Wraps a `div` and a `canvas`; extra props reach the canvas. `dotLottieRefCallback` returns the instance. | `dotlottie-web:packages/react/src/base-dotlottie-react.tsx` |
| `DotLottieWorker`, `<DotLottieWorkerReact>` | Same API, renders in a shared Web Worker (`workerId` to separate). | `dotlottie-web:packages/web/src/worker/dotlottie.ts`, `dotlottie-web:packages/react/src/dotlottie-worker.tsx` |
| `play`, `pause`, `stop`, `setFrame`, `setSpeed`, `destroy` | Playback and cleanup; `destroy` frees WASM memory. | `dotlottie-web:packages/web/src/dotlottie.ts` |
| `stateMachineId`, `stateMachineLoad`, `stateMachineStart` | Interactive files that react to clicks and pointer events. | `dotlottie-web:packages/web/src/dotlottie.ts` |
| `renderConfig` | `autoResize`, `devicePixelRatio`, `freezeOnOffscreen`, `quality` (0 to 100). | `dotlottie-web:packages/web/src/types.ts` |

Other config keys: `loopCount`, `marker`, `mode`, `segment`, `speed`, `layout` (fit and align), `themeId`,
`backgroundColor`, `useFrameInterpolation`.

## Behaviour to know

- **Offscreen freeze is on by default.** `freezeOnOffscreen` defaults to `true`; an IntersectionObserver with threshold 0
  calls `freeze()` and `unfreeze()` (`dotlottie-web:packages/web/src/offscreen-observer.ts`). Playback state is unchanged,
  only rendering stops.
- **WASM comes from a CDN by default.** The player fetches `dotlottie-player.wasm` (a SIMD build first where supported)
  from jsDelivr, then unpkg, at the package version. Self-host it and call `setWasmUrl(url)` when a Content Security
  Policy, offline use or privacy rules require it (`dotlottie-web:packages/web/src/dotlottie.ts`,
  `dotlottie-web:packages/web/src/wasm-loader.ts`). A custom URL turns off the SIMD build and the fallback; choose the file
  with `isWasmSimdSupported()` (same loader).
- The React wrapper destroys its instance on unmount; vanilla code must call `destroy()`.

## Reduced motion and accessibility

The web and React sources contain no `prefers-reduced-motion` handling, and `autoplay` plays regardless. Decide it
yourself: do not autoplay under `(prefers-reduced-motion: reduce)`, show a meaningful still frame (`setFrame`) or a static
image, and give any loop longer than five seconds a pause control (WCAG 2.2.2). A canvas has no text content: pass
`role="img"` and `aria-label` (they reach the canvas element), or `aria-hidden="true"` for decoration. Keyboard users
cannot operate pointer-driven state machines, so offer a real button that does the same thing.

For interactive state machine files under reduced motion, do not start the state machine: show the still frame and let the
real button change the image or text.

## Performance and budget

The cost is the player, the WASM module and the animation file; lazy load the component when it is below the fold and use
`.lottie` (compressed) files. Canvas size scales with `devicePixelRatio`; lower it or `quality` for large animations.
Use the worker variant when several animations play beside interaction-heavy UI.

## When not to use

Icons that only toggle between two states, spinners and simple loaders are SVG plus CSS. Do not use a Lottie file for UI
text or anything that must be selectable or translated. Check the licence of each animation file separately; the player's
MIT licence does not cover the artwork.

## Licence and reuse

MIT (`dotlottie-web:LICENSE`). Depend on the npm packages. This project copies no animation files.

## Related

Patterns `dotlottie-lazy-offscreen-pause`, `dotlottie-state-machine-interaction`. Recipe `dotlottie-lazy-hero`.
