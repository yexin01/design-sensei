---
title: "Auto-growing textarea and balanced headings"
kind: recipe
summary: "Grow a textarea with its content using field-sizing with a small script fallback, and set heading and paragraph wrapping with text-wrap balance and pretty."
source_ids: [web-features]
pattern_ids: [auto-growing-textarea-field-sizing, text-wrap-balance-headings]
updated: "2026-12-24"
---

# Auto-growing textarea and balanced headings

## Goal

A comment box that grows between a minimum and maximum height, and headings that do not leave a single short word on the last line.

## When to use

- Comment and chat inputs; short headings and pull quotes.
- `balance` costs layout time and engines limit how many lines they balance, so keep it off long body text.

## Prerequisites

- No packages. `field-sizing` is Baseline newly available since 2026-06-16 (`field-sizing`), `text-wrap: balance` widely since 2026-11-13 (`text-wrap-balance`). `text-wrap: pretty` is **not** Baseline (`text-wrap-pretty`); unsupported engines wrap normally.

## Steps

1. Use `field-sizing: content` with `min-block-size` and `max-block-size` in `lh` units.
2. Fall back to measuring `scrollHeight` only where `CSS.supports('field-sizing', 'content')` is false.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Form and text</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem; max-inline-size: 30rem; }
  h1 { text-wrap: balance; }
  p { text-wrap: pretty; }
  textarea { field-sizing: content; inline-size: 100%; min-block-size: 3lh; max-block-size: 10lh; font: inherit; }
</style>
</head>
<body>
  <h1>Tell us what you changed in this release and why</h1>
  <p>Short notes are fine. The box grows as you type.</p>
  <label for="note">Note</label>
  <textarea id="note"></textarea>
  <script>
    if (!CSS.supports('field-sizing', 'content')) {
      const area = document.getElementById('note');
      const fit = () => { area.style.height = 'auto'; area.style.height = area.scrollHeight + 'px'; };
      area.addEventListener('input', fit);
      fit();
    }
  </script>
</body>
</html>
```

## Reduced-motion path

Nothing animates.

## Verification checklist

- [ ] The box starts at three lines, grows with text and stops at ten, then scrolls.
- [ ] The heading has no single-word last line at 320 px.
- [ ] The label is associated with the textarea.

## Upstream references

web-features ids `field-sizing`, `text-wrap-balance`, `text-wrap-pretty`; MDN paths `Web/CSS/field-sizing` and `Web/CSS/text-wrap`.
