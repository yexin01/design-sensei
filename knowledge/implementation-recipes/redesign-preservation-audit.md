---
title: "Redesign preservation inventory and triage"
kind: recipe
summary: "Original recipe that triages a redesign, inventories what must not change, and compares before and after HTML for links, form fields, ids and headings with a dependency-free script."
source_ids: [hallmark, taste-skill-classics, impeccable]
pattern_ids: [redesign-preservation-inventory, triage-before-redesign]
updated: "2026-12-24"
---

# Redesign preservation inventory

## Goal

Redesign without silently breaking links, forms, search, analytics or claims. The keep-list follows
`hallmark:skills/hallmark/references/redesign.md` and section 11 of
`taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md`; the code is original.

## When to use, when not to

Use it before any restyle or redesign of a page that already has users. Skip the script for brand-new pages.

## Prerequisites

Node 18 or newer and the rendered HTML before and after (for client-rendered apps, save the DOM from the browser). No packages.

## Steps

### 1. Triage

| Finding | Action |
| --- | --- |
| no real problem | say so; suggest at most two or three refinements |
| a few issues | polish: keep palette, type and layout |
| many issues, brand still right | restyle: keep structure and content |
| structure fails the job | full redesign, with the user's agreement |

A refinement preserves; a redesign replaces. State which one this is.

### 2. Write the keep-list

URLs and anchor ids, navigation labels, form field names and order, legal and consent text, logo, link targets, event
handlers, analytics and test hooks (`data-*`), claims and figures (flag them to verify, do not rewrite them), page title,
meta description and heading outline. Ask which of these the user wants changed.

### 3. Capture before

Screenshots at 390 and 1440px, and the HTML.

### 4. Compare after building

```js
// keeplist.mjs - usage: node keeplist.mjs before.html after.html
import { readFileSync } from "node:fs";

const grab = (html, re) => new Set([...html.matchAll(re)].map((m) => m[1].replace(/\s+/g, " ").trim()));
const read = (path) => {
  const html = readFileSync(path, "utf8").replace(/<!--[\s\S]*?-->/g, "");
  return {
    links: grab(html, /<a\b[^>]*\bhref="([^"]*)"/gi),
    fields: grab(html, /<(?:input|select|textarea)\b[^>]*\bname="([^"]*)"/gi),
    ids: grab(html, /\bid="([^"]*)"/g),
    dataHooks: grab(html, /\b(data-(?:test|testid|analytics|track)[\w-]*="[^"]*")/gi),
    headings: grab(html, /<h[1-3]\b[^>]*>([\s\S]*?)<\/h[1-3]>/gi),
    title: grab(html, /<title>([\s\S]*?)<\/title>/gi),
    description: grab(html, /<meta\s+name="description"\s+content="([^"]*)"/gi),
  };
};

const [before, after] = process.argv.slice(2).map(read);
let lost = 0;
for (const key of Object.keys(before)) {
  const gone = [...before[key]].filter((v) => !after[key].has(v));
  if (gone.length) {
    lost += gone.length;
    console.log(`${key}: removed or changed -> ${gone.join(" | ")}`);
  }
}
console.log(lost ? `${lost} item(s) to confirm with the user` : "nothing from the keep-list was lost");
process.exitCode = lost ? 1 : 0;
```

The script uses patterns, not a DOM parser: attributes in single quotes, a `content` attribute before `name`, and links built
by script are missed. Check those by eye and with the running page.

### 5. Ask what the old page did better

Compare screenshots. Name anything a visitor could see, do or read before that is now harder.

## Reduced motion

If the redesign adds movement the old page did not have, give it a reduced-motion path and list it.

## Verification checklist

- [ ] Every removal reported by the script is intended and approved.
- [ ] Forms submit and analytics events still fire in the running page.
- [ ] Old URLs and anchors still work, or have redirects.
- [ ] No test files were edited to make the change pass.
- [ ] Before and after screenshots compared at both widths.

## Upstream references

`hallmark:skills/hallmark/references/redesign.md`, `taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md`,
`impeccable:skill/SKILL.src.md`.

## Licence notes

MIT (`hallmark:LICENSE`, `taste-skill-classics:LICENSE`) and Apache-2.0 (`impeccable:LICENSE`); ideas only.
