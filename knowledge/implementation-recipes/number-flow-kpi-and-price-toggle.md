---
title: "Recipe: animated KPI and billing toggle with NumberFlow"
kind: recipe
summary: "Prices and KPI values that roll on change with NumberFlow and NumberFlowGroup, a native radio toggle, one polite announcement and the built-in reduced-motion behaviour."
source_ids: [number-flow]
pattern_ids: [number-flow-kpi-transition, number-flow-grouped-price-toggle, number-flow-continuous-counter]
updated: "2026-12-25"
---

# Recipe: animated KPI and billing toggle

## Goal

Make a changed figure noticeable without hiding it behind animation.

## When to use, and when not

Values that change on user action or every few seconds. Not for fast tickers or numbers people select and copy.

## Prerequisites

`@number-flow/react` 0.6.2 (`number-flow:packages/react/package.json`), React 18 or 19.

## Steps

```tsx
'use client'
import { useId, useState } from 'react'
import NumberFlow, { NumberFlowGroup } from '@number-flow/react'

const money = { style: 'currency', currency: 'USD', maximumFractionDigits: 0 } as const

export function Pricing() {
  const [yearly, setYearly] = useState(false)
  const price = yearly ? 16 : 20
  const id = useId() // two copies on a page must not share ids, or one radio group

  return (
    <section aria-labelledby={`${id}title`}>
      <h2 id={`${id}title`}>Pro plan</h2>
      <fieldset>
        <legend>Billing period</legend>
        <label><input type="radio" name={`${id}period`} checked={!yearly} onChange={() => setYearly(false)} /> Monthly</label>
        <label><input type="radio" name={`${id}period`} checked={yearly} onChange={() => setYearly(true)} /> Yearly</label>
      </fieldset>
      <NumberFlowGroup>
        <p style={{ fontVariantNumeric: 'tabular-nums' }}>
          <NumberFlow value={price} format={money} suffix=" per month" />
          {' '}
          {/* Hidden, not removed, so monthly billing shows no "Save 0%" and nothing shifts. */}
          <NumberFlow value={yearly ? 0.2 : 0} format={{ style: 'percent' }} prefix="Save "
            style={{ visibility: yearly ? 'visible' : 'hidden' }} />
        </p>
      </NumberFlowGroup>
      <p className="sr-only" aria-live="polite">
        {yearly ? 'Yearly billing, 16 dollars per month' : 'Monthly billing, 20 dollars per month'}
      </p>
    </section>
  )
}
```

For a countdown or counter add `plugins={[continuous]}` (imported from the same package) so digits pass through the
values in between.

## Reduced motion

Nothing to add: `respectMotionPreference` defaults to on, so the value updates instantly.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 with `@number-flow/react` 0.6.2 and React 19.3 (Strict
Mode) on 2026-12-25.

- [ ] A polite live region holds the new price after a change (run). That a screen reader announces it once: not
      verified.
- [ ] Width does not jump between values: prices equal in digit count kept their width and the longer saving
      animated wider (run).
- [ ] Server rendered HTML shows the real value, also with JavaScript off (run).
- [ ] With reduced motion, also switched on while the page is open, values change without animating (run).

## Upstream references

`number-flow:packages/react/src/NumberFlow.tsx`, `number-flow:packages/number-flow/src/lite.ts`.

## Licence notes

NumberFlow is MIT. The code above is original.
