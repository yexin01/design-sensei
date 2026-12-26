---
title: "Worst-case data and UI state stress test"
kind: recipe
summary: "Original recipe that swaps a component's data, not the component, with a demo or worst-case toggle, then checks loading, empty, error, populated and edge states at narrow, wide, zoomed, dark and right-to-left layouts."
source_ids: [emil-skills, open-design]
pattern_ids: [worst-case-data-stress, ui-state-coverage]
updated: "2026-12-24"
---

# Worst-case data and state stress test

## Goal

Find what breaks before real users do. The method follows `emil-skills:skills/break-ui/SKILL.md` (change the data, never the
component) and the five states in `open-design:craft/state-coverage.md`; the code is original.

## When to use, when not to

Use it for lists, tables, cards, headers, forms and anything showing user or database text. Skip it for static marketing
copy you control, though translated copy still needs the long-string check.

## Prerequisites

A running page and a way to pass data in. TypeScript types are optional. No packages.

## Steps

### 1. Map the data

List each field the component shows, its type and its real limits (schema maximum, nullability, list sizes). Values must be
plausible and allowed by the schema; use `example.com` and `.test` addresses.

### 2. Add a dev-only toggle

```ts
export type Person = { name: string; email: string; amount: number; tags: string[] };

const demo: Person[] = [{ name: "Ana Ruiz", email: "ana@example.com", amount: 128, tags: ["billing"] }];

const worst: Person[] = [
  { name: "Wolfgang-Maximilian Featherstonehaugh-Schwarzenegger", email: "a-very-long-unbreakable-local-part.with.dots@subdomain.example.test", amount: 1234567890.55, tags: ["Donaudampfschifffahrtsgesellschaft"] },
  { name: "Jo", email: "j@example.com", amount: -0.01, tags: [] },
  { name: "田中太郎 مرحبا 👩‍👩‍👧‍👦", email: "x@example.test", amount: Number.NaN, tags: ["a", "b", "c", "d", "e", "f", "g", "h"] },
];

export function pickData(search: string, isDev: boolean): Person[] {
  if (!isDev) return demo;
  const mode = new URLSearchParams(search).get("data");
  if (mode === "worst") return worst;
  if (mode === "empty") return [];
  if (mode === "one") return demo.slice(0, 1);
  if (mode === "huge") return Array.from({ length: 500 }, (_, i) => ({ ...worst[i % worst.length] }));
  return demo;
}
```

Call it where the component's data enters, for example `pickData(location.search, import.meta.env.DEV)` in a Vite app, and
keep it out of production builds.

### 3. Break it

For each data set check: the component's real container width, 320px, the widest layout, browser zoom at 200 percent, dark
mode and `dir="rtl"`. Look for overflow, clipped text, pushed buttons, wrapped numbers, broken avatars and `NaN` on screen.

### 4. Check the five states

| State | What to verify |
| --- | --- |
| loading | a placeholder shaped like the content; past about 2 s show a skeleton, past about 10 s progress and a cancel |
| empty | says what belongs here and offers one action |
| error | what happened, what to do; input preserved |
| populated | normal data |
| edge | the worst-case set above, plus offline and permission denied |

The time thresholds are Open Design's rules of thumb, not measurements.

### 5. Report and fix

Group findings as broken, ugly or fragile, each with the input that caused it. Typical fixes: `min-width: 0` on flex
children, `overflow-wrap: anywhere` for addresses, `text-wrap: balance` for headings, `Intl.NumberFormat`, tabular numerals.
Fix only when asked, then rerun all data sets.

## Reduced motion

Skeleton shimmer and spinners should be static or replaced by a text status under `prefers-reduced-motion: reduce`; the state
must still be announced (`role="status"`).

## Verification checklist

- [ ] All five states render on purpose.
- [ ] No horizontal page scroll at 320px; nothing clipped at 200 percent zoom.
- [ ] RTL mirrors layout; numbers and email stay readable.
- [ ] No `NaN`, `undefined` or invented data shown.
- [ ] The toggle is absent from production.

## Upstream references

`emil-skills:skills/break-ui/SKILL.md`, `emil-skills:skills/break-ui/CATALOG.md`, `open-design:craft/state-coverage.md`.

## Licence notes

MIT (`emil-skills:LICENSE`). `open-design:craft/README.md` says its craft notes are adapted from the MIT-licensed refero_skill; the repository's `LICENSE` is headed Apache-2.0 but is not its standard text. The values and code here are original.
