---
title: "Right-to-left and CJK basics"
kind: recipe
summary: "Original CSS and HTML recipe for a page that works in Arabic or Hebrew and in Korean, Japanese and Chinese: language attributes, logical properties, bidi isolation, per-script type rules and a test list."
source_ids: [open-design]
pattern_ids: [rtl-logical-properties, cjk-typography-basics]
updated: "2026-12-24"
---

# Right-to-left and CJK basics

## Goal

Make layout follow the writing direction and give each script the type settings it needs. The rules follow
`open-design:craft/rtl-and-bidi.md`, `open-design:craft/typography.md` and the CC BY 4.0
[unslop references](https://github.com/heydamir/unslop/tree/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references)
by Damir Sokolovsky; the code is original.

## When to use, when not to

Use it as soon as translation is planned; retrofitting direction is costlier than using logical properties from the start. It
is a floor, not localisation: a native reader must still review wording, line breaks and fonts.

## Prerequisites

HTML and CSS; `Intl` for numbers and dates. No packages.

## Steps

### 1. Declare language and direction

```html
<html lang="ar" dir="rtl">
  <body>
    <p dir="auto">{{ user text }}</p>
    <p>السعر: <bdi dir="ltr">-12.5%</bdi></p>
    <input type="email" dir="ltr" style="text-align: end" />
  </body>
</html>
```

Use `dir="auto"` on user-written content, `<bdi>` around names and inserted values, and left-to-right for email, URL, code
and phone fields.

### 2. Use logical properties

```css
.card { padding-inline: 1.5rem; border-inline-start: 1px solid var(--rule); }
.icon { margin-inline-end: 0.5rem; }
.badge { position: absolute; inset-inline-end: 0.75rem; inset-block-start: 0.75rem; }
.title { text-align: start; }
[dir="rtl"] .icon-directional { transform: scaleX(-1); }   /* arrows and chevrons only */
```

Never mirror logos, photos, media controls or clocks.

### 3. Script type rules

```css
:lang(ar), :lang(he) { letter-spacing: 0; font-style: normal; line-height: 1.7; }
h1:lang(ar), h2:lang(ar), h1:lang(he), h2:lang(he) { line-height: 1.35; }

:lang(ko), :lang(ja), :lang(zh) { letter-spacing: 0; font-style: normal; line-height: 1.7; }
h1:lang(ko), h2:lang(ko), h1:lang(ja), h2:lang(ja), h1:lang(zh), h2:lang(zh) { line-height: 1.35; }
:lang(ko) { word-break: keep-all; overflow-wrap: anywhere; }
:lang(ja), :lang(zh) { line-break: strict; }
```

Choose a font drawn for the script (for example a Noto or Pretendard family) and set the correct `lang`, so shared Han
characters render in the right regional form. Do not fake bold or italic.

### 4. Numbers and dates

```js
const price = new Intl.NumberFormat("ar-EG", { style: "currency", currency: "EGP" }).format(1250);
const when = new Intl.DateTimeFormat("he-IL", { dateStyle: "long" }).format(new Date());
```

Pick one digit system per product and keep it.

### 5. Test

Switch `dir` on the root and set realistic strings: a long German word, Arabic with numbers and Latin brand names, a Korean
heading, a Chinese two-line headline, an emoji sequence.

## Reduced motion

Slide-in direction must follow the writing direction; under `prefers-reduced-motion: reduce` use opacity only.

## Verification checklist

- [ ] No `margin-left`, `left` or `text-align: left` in direction-sensitive styles.
- [ ] Mixed text with numbers reads in the right order.
- [ ] Headings in Arabic and CJK do not clip marks or collide between lines.
- [ ] Focus order follows visual order in both directions.
- [ ] A native reader has reviewed the result.

## Upstream references

`open-design:craft/rtl-and-bidi.md`, `open-design:craft/typography.md`, unslop `rtl.md` and `cjk.md` (CC BY 4.0, linked above).

## Licence notes

Open Design is Apache-2.0 (`open-design:LICENSE`); unslop is CC BY 4.0 and is credited. Nothing is copied; code is original.
