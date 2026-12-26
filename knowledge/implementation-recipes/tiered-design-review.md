---
title: "Tiered design review with written waivers"
kind: recipe
summary: "Original recipe for reviewing a UI in three tiers (floor, reflex, finish): a dependency-free scanner for a few mechanical tells, a finding format, waiver rules and a verification checklist."
source_ids: [hallmark, impeccable]
pattern_ids: [tiered-design-gates, generic-ui-tell-audit, rendered-page-verification]
updated: "2026-12-25"
---

# Tiered design review

## Goal

Review a page so that real failures block, default-looking choices need a reason and polish never becomes a gate. The
idea of three tiers with waivers comes from `hallmark:skills/hallmark/references/gates.md`; the checks, code and wording
here are original.

## When to use, when not to

Use it before handing over new or redesigned UI, and when a user asks "does this look AI-made". Do not use it to push style
opinions on a screen the user likes, and do not treat a clean scan as proof of quality: it only sees text patterns.

## Tiers

| Tier | Rule | Examples |
| --- | --- | --- |
| Floor | fix before shipping | missing focus style, movement that ignores reduced motion, content invisible without script, invented numbers or quotes, horizontal scroll at 320px |
| Reflex | fix, or waive with a page-specific reason | framework default gradient, thick side stripe, gradient text, eyebrow on every section, identical card trio |
| Finish | report only | straight quotes, three dots for an ellipsis, unbalanced headings |

A waiver names the rule, says what was checked and why it suits this page, in one sentence about this page. A floor rule
cannot be waived. If several pages need the same waiver, it is a house style: write it into `DESIGN.md`.

## Prerequisites

Node 18 or newer (only built-in modules). No packages.

## Steps

### 1. Run the mechanical pass

Original script. It flags text patterns and nothing else; read each hit before reporting it.

```js
// scan.mjs - usage: node scan.mjs file.css file.html ...
import { readFileSync } from "node:fs";

const RULES = [
  ["floor", "transition-all", /transition(-property)?\s*:\s*all\b/i],
  ["floor", "outline-removed", /outline(-style|-width)?\s*:\s*(none|0(px|r?em)?)(?![.\w%])/i],
  ["reflex", "gradient-text", /background-clip\s*:\s*text/i],
  ["reflex", "side-stripe", /border-(left|inline-start)\s*:\s*([3-9]|\d\d)px/i],
  ["reflex", "default-indigo", /#(6366f1|4f46e5|8b5cf6|7c3aed)\b/i],
  ["finish", "three-dot-ellipsis", />[^<]*\.\.\.[^<]*</],
];

// Colour and opacity changes are not movement; animations and other transitions may be.
const STILL = /^(none|([\w-]+-)?color|background|opacity|box-shadow|fill|stroke|visibility)(\s|$)/i;
const moves = (text) =>
  /animation(-name)?\s*:(?!\s*none)/i.test(text) ||
  [...text.matchAll(/transition(?:-property)?\s*:\s*["']?([^;{}"']+)/gi)].some(([, value]) =>
    value.replace(/\([^()]*\)/g, "").split(",").some((part) => !STILL.test(part.trim())));

let failed = false;
for (const file of process.argv.slice(2)) {
  const text = readFileSync(file, "utf8");
  const lines = text.split("\n");
  lines.forEach((line, i) => {
    for (const [tier, rule, re] of RULES) {
      if (re.test(line)) {
        console.log(`${tier}\t${rule}\t${file}:${i + 1}\t${line.trim().slice(0, 80)}`);
        if (tier === "floor") failed = true;
      }
    }
  });
  if (moves(text) && !/prefers-reduced-motion/i.test(text)) {
    console.log(`floor\tno-reduced-motion\t${file}:1\tfile moves but has no reduced-motion query`);
    failed = true;
  }
}
process.exitCode = failed ? 1 : 0;
```

A removed outline is acceptable when a `:focus-visible` rule replaces it; check before calling it a failure. A stylesheet may
also centralise the reduced-motion query in another file.

### 2. Judge what text cannot show

Render the page at 390 and 1440px wide and look. Check the floor items by hand: keyboard through the main path, zoom to 200
percent, narrow to 320px, emulate reduced motion, and trace every figure, quote and logo to the user. Then apply the reflex
list in `knowledge/design-intelligence/anti-slop-field-guide-2026.md`.

### 3. Report

One line per finding, most costly first:

```text
[floor]  checkout.css:41  focus outline removed with no replacement  -> add a :focus-visible ring at 3:1 or better
[reflex] hero.tsx:12      gradient text in the headline              -> solid ink, or waive: "gradient is the brand's logo treatment"
[finish] faq.html:8       three dots instead of an ellipsis
```

State what was not checked (for example, no screen reader test).

### 4. Fix once and re-check

Fix floor items, then reflex items the user wants fixed, and rerun. Do not change anything outside the request without saying so.

## Reduced motion

The review itself has no motion. Floor checks require a reduced-motion path for any movement found: keep short opacity or
colour changes, remove travel, parallax and pinning.

## Verification checklist

- [ ] The scanner exits non-zero on a file with `transition: all` and zero on a clean file.
- [ ] Every finding has a file and line or a screenshot.
- [ ] Every waiver names a rule, evidence and a reason specific to the page; no floor rule is waived.
- [ ] The report lists what was not tested.

## Upstream references

Tier and waiver idea: `hallmark:skills/hallmark/references/gates.md`. Pattern names to compare with:
`impeccable:crates/foundation/src/registry.rs`.

## Licence notes

Hallmark is MIT and Impeccable Apache-2.0; no upstream code or wording is reproduced.
