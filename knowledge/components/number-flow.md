---
title: "NumberFlow"
kind: component-library
summary: "NumberFlow 0.6.2 animates digit changes with Intl formatting: React usage, groups, the continuous plugin, default reduced-motion respect, role img labelling, browser support gates and when a plain number is better."
source_ids: [number-flow]
pattern_ids: [number-flow-kpi-transition, number-flow-grouped-price-toggle, number-flow-continuous-counter]
updated: "2026-12-25"
---

# NumberFlow

NumberFlow (MIT, copyright Maxwell Barvian) animates a number from its old value to its new one, digit by digit. The
packages are `number-flow` 0.6.2 (a web component) and `@number-flow/react` 0.6.2 (React 18 or 19 peer); Vue and Svelte
wrappers live in the same monorepo (`number-flow:packages/number-flow/package.json`,
`number-flow:packages/react/package.json`).

## React API

```tsx
import NumberFlow, { NumberFlowGroup, continuous } from '@number-flow/react'

<NumberFlow value={revenue} format={{ style: 'currency', currency: 'USD' }} />
```

| Prop | Meaning |
|---|---|
| `value`, `locales`, `format` | The number and `Intl.NumberFormat` options; `notation` may not be `scientific` or `engineering`. |
| `prefix`, `suffix` | Text around the number that animates with it. |
| `trend` | A number or `(oldValue, value) => number` that decides the spin direction; default is the sign of the change. |
| `transformTiming`, `spinTiming`, `opacityTiming` | `EffectTiming` objects; defaults are a 900 ms spring-like `linear()` curve and a 450 ms fade. |
| `animated`, `respectMotionPreference` | Both default to `true`. |
| `digits` | Limit a position, for example the tens digit of a clock. |
| `plugins` | `[continuous]` makes the digits pass through the values in between. |
| `isolate`, `willChange` | Do not take part in batched updates; hint the browser. |
| `onAnimationsStart`, `onAnimationsFinish` | Events. |

`NumberFlowGroup` updates its members together so a price and a percentage move as one. `useCanAnimate()` and
`usePrefersReducedMotion()` report whether animation will run (`number-flow:packages/react/src/NumberFlow.tsx`,
`number-flow:packages/react/src/index.tsx`).

## Behaviour from source

- Reduced motion: with `respectMotionPreference` left on, a change under `(prefers-reduced-motion: reduce)` is applied
  instantly (`number-flow:packages/number-flow/src/lite.ts`, `number-flow:packages/number-flow/src/styles.ts`).
- It also skips animation when its element is out of view or the document is hidden, and in browsers without CSS
  `mod()`, `linear()` easing and `@property` support; the number still updates (`lite.ts`, `styles.ts`).
- Accessibility: the element sets `role="img"` and an `aria-label` equal to the formatted value through
  `ElementInternals` where that API exists (`lite.ts`). That does not make it a live region: announce important changes with
  your own `aria-live` text.
- It renders in a shadow root and supports server rendering; with a strict Content Security Policy pass `nonce` or use the
  `number-flow/csp` helpers (`number-flow:packages/number-flow/src/csp.ts`).

## When to use it

Prices that switch between plans, KPI tiles that refresh, counters and countdowns. Use `tabular-nums` so digits do not
change width. Do not animate numbers that update several times a second (tickers, telemetry) or that people copy, and do
not count up from zero on every visit just to decorate a landing page.

## Licence and reuse

MIT (`number-flow:LICENSE.md`). Install from npm.

## Related

Patterns `number-flow-kpi-transition`, `number-flow-grouped-price-toggle`, `number-flow-continuous-counter`. Recipe
`number-flow-kpi-and-price-toggle`.
