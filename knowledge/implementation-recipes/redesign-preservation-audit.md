---
title: "Redesign preservation inventory and triage"
kind: recipe
summary: "Original recipe that triages a redesign, inventories what must not change, and compares links, form fields, ids, hooks and handlers before and after with a dependency-free script and a source grep."
source_ids: [hallmark, taste-skill-classics, impeccable]
pattern_ids: [redesign-preservation-inventory, triage-before-redesign]
updated: "2026-12-25"
---

# Redesign preservation inventory

## Goal

Redesign without silently breaking links, forms, search, analytics or claims. The keep-list follows
`hallmark:skills/hallmark/references/redesign.md` and section 11 of
`taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md`; the code is original.

## When to use, when not to

Use it before any restyle or redesign of a page that already has users. Skip the script for brand-new pages.

## Prerequisites

Node 18 or newer and the rendered HTML before and after (for client-rendered apps, save the DOM from the browser), or the source files for the grep. No packages.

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

const Q = `("[^"]*"|'[^']*')`;
const attr = (tags, name) => new RegExp(`<(?:${tags})\\b[^>]*?\\s${name}=${Q}`, "gi");
const PATTERNS = {
  links: attr("a|area", "href"),
  fields: attr("input|select|textarea|button", "name"),
  formTargets: attr("form", "action"),
  ids: new RegExp(`\\sid=${Q}`, "g"),
  dataHooks: new RegExp(`\\s(data-(?:test|analytics|track)[\\w-]*=${Q})`, "gi"),
  handlers: new RegExp(`\\s(on[a-z]+=${Q})`, "gi"),
  headings: /<h[1-6]\b[^>]*>([\s\S]*?)<\/h[1-6]>/gi,
  title: /<title>([\s\S]*?)<\/title>/gi,
  description: new RegExp(`<meta\\s+name=["']description["']\\s+content=${Q}`, "gi"),
};

const read = (path) => {
  const html = readFileSync(path, "utf8").replace(/<!--[\s\S]*?-->/g, "");
  const found = {};
  for (const [key, re] of Object.entries(PATTERNS)) {
    found[key] = new Map();
    for (const m of html.matchAll(re)) {
      const value = m[1].replace(/\s+/g, " ").replace(/^(["'])([\s\S]*)\1$/, "$2").trim();
      found[key].set(value, (found[key].get(value) || 0) + 1);
    }
  }
  return found;
};

const paths = process.argv.slice(2);
if (paths.length !== 2) {
  console.error("usage: node keeplist.mjs before.html after.html");
  process.exit(2);
}
const [before, after] = paths.map(read);
let lost = 0;
for (const key of Object.keys(before)) {
  const gone = [...before[key]].filter(([v, n]) => (after[key].get(v) || 0) < n);
  if (gone.length) {
    lost += gone.length;
    const show = ([v, n]) => (n > 1 ? `${v} (${n} before, ${after[key].get(v) || 0} now)` : v);
    console.log(`${key}: removed or changed -> ${gone.map(show).join(" | ")}`);
  }
}
console.log(lost ? `${lost} item(s) to confirm with the user` : "nothing from the keep-list was lost");
process.exitCode = lost ? 1 : 0;
```

The script uses patterns, not a DOM parser: unquoted attributes, a `content` attribute before `name`, an attribute value
containing `>`, and links or listeners added by script are missed. A saved DOM from a framework app has no handler attributes
at all, so also compare the source:

```bash
inventory() {
  grep -rhoiE "\b(href|to|src|action|method|name|id|type|autocomplete|data-[a-z-]+)=(\"[^\"]*\"|'[^']*'|\{[^}]*\}?)|\bon[a-z]+=(\"[^\"]*\"|'[^']*'|\{[^}]*\}?)?|addEventListener\([^,)]*" "$@" | sort | uniq -c
}
inventory src > ../keep.before    # before the first edit
inventory src > ../keep.after     # after
diff ../keep.before ../keep.after # explain every line
```

Check the rest by eye and with the running page.

### 5. Ask what the old page did better

Compare screenshots. Name anything a visitor could see, do or read before that is now harder.

## Reduced motion

If the redesign adds movement the old page did not have, handle reduced motion for it and list it.

## Verification checklist

- [ ] Every removal reported by the script and every line of the source diff is intended and approved.
- [ ] Forms submit and analytics events still fire in the running page.
- [ ] Old URLs and anchors still work, or have redirects.
- [ ] No test files were edited to make the change pass.
- [ ] Before and after screenshots compared at both widths.

## Upstream references

`hallmark:skills/hallmark/references/redesign.md`, `taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md`,
`impeccable:skill/SKILL.src.md`.

## Licence notes

MIT (`hallmark:LICENSE`, `taste-skill-classics:LICENSE`) and Apache-2.0 (`impeccable:LICENSE`); ideas only.
