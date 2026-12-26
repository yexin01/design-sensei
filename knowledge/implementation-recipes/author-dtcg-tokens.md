---
title: "Author DTCG tokens and build CSS variables"
kind: recipe
summary: "Original recipe: write a small Design Tokens (2025.10 shape) file with colour, dimension, duration and references, resolve aliases and emit CSS custom properties with a dependency-free Node script."
source_ids: [design-tokens]
pattern_ids: [design-token-dtcg-format]
updated: "2026-12-24"
---

# Author DTCG tokens

## Goal

Keep one typed token file and generate CSS from it. The format is described in
`knowledge/design-intelligence/design-tokens-dtcg.md`; the file and converter here are original and cover a subset.

## When to use, when not to

Use it when several tools or platforms need the same values. For one small site, write CSS custom properties directly. For
composite types, the resolver module or themes, use a maintained token build tool instead of this script.

## Prerequisites

Node 18 or newer. No packages.

## Steps

### 1. Write `tokens.tokens.json`

```json
{
  "color": {
    "$type": "color",
    "brand": { "$value": { "colorSpace": "oklch", "components": [0.48, 0.12, 160] } },
    "link": { "$value": "{color.brand}" }
  },
  "space": {
    "$type": "dimension",
    "md": { "$value": { "value": 1, "unit": "rem" } }
  },
  "motion": {
    "enter": { "$type": "duration", "$value": { "value": 220, "unit": "ms" } },
    "out": { "$type": "cubicBezier", "$value": [0.23, 1, 0.32, 1] }
  }
}
```

### 2. Convert

```js
// build-tokens.mjs - usage: node build-tokens.mjs tokens.tokens.json > tokens.css
import { readFileSync } from "node:fs";

const file = JSON.parse(readFileSync(process.argv[2], "utf8"));
const flat = new Map();

(function walk(node, path, type) {
  const inherited = node.$type ?? type;
  if (Object.hasOwn(node, "$value")) {
    flat.set(path.join("."), { value: node.$value, type: inherited });
    return;
  }
  for (const [key, child] of Object.entries(node)) {
    if (key === "$extends" || key === "$ref") {
      throw new Error(`${key} is not supported (${path.join(".") || "top level"})`); // skipping it would drop tokens
    }
    if (key === "$root" || !key.startsWith("$")) walk(child, [...path, key], inherited);
  }
})(file, [], undefined);

function resolve(name, seen = new Set()) {
  const token = flat.get(name);
  if (!token) throw new Error(`unknown token ${name}`);
  const ref = typeof token.value === "string" && token.value.match(/^\{(.+)\}$/);
  if (!ref) return token;
  if (seen.has(name)) throw new Error(`circular reference at ${name}`);
  seen.add(name);
  return resolve(ref[1], seen);
}

function css({ value, type }) {
  const alpha = (value.alpha ?? 1) < 1 ? ` / ${value.alpha}` : "";
  if (type === "color" && value.colorSpace === "oklch") return `oklch(${value.components.join(" ")}${alpha})`;
  if (type === "color" && value.colorSpace === "srgb") {
    return `rgb(${value.components.map((c) => Math.round(c * 255)).join(" ")}${alpha})`;
  }
  if (type === "dimension" || type === "duration") return `${value.value}${value.unit}`;
  if (type === "cubicBezier") return `cubic-bezier(${value.join(", ")})`;
  if (type === "number" || type === "fontWeight") return String(value);
  throw new Error(`unsupported type ${type}`);
}

const property = (name) => name.replace(/\.\$root$/, "").replaceAll(".", "-"); // a group's $root takes its name
const lines = [...flat.keys()].map((name) => `  --${property(name)}: ${css(resolve(name))};`);
console.log(`:root {\n${lines.join("\n")}\n}`);
```

### 3. Check the output

Run it, diff the CSS in review and fail the build on any thrown error. An alias takes the type of its target. The script
handles curly-brace aliases to whole tokens only, and stops on JSON Pointer `$ref`, `$extends` and unsupported types.
A colour's `alpha` and a group's `$root` token are kept.

### 4. Validate shape

For strict checking, validate against the published JSON schemas
(`design-tokens:schemas/src/2025.10/format.json`) with a JSON Schema validator of your choice.

## Reduced motion

Duration tokens alone do not respect user preference: override them in a `prefers-reduced-motion: reduce` media query in the
CSS you ship.

## Verification checklist

- [ ] Every token has a `$value`; types come from `$type` or a group, never guessed.
- [ ] References resolve and no cycle exists.
- [ ] The generated CSS is checked in or built in CI, not edited by hand.
- [ ] Contrast checked on the resolved colours.

## Upstream references

`design-tokens:technical-reports/format/design-token.md`, `design-tokens:technical-reports/format/groups.md`,
`design-tokens:schemas/src/2025.10/format.json`.

## Licence notes

Specification material is under W3C licences (`design-tokens:LICENSE.md`); nothing is copied from it. The file and script are
original.
