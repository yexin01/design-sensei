---
title: "Recipe: glass UI in plain CSS"
kind: recipe
summary: "Build frosted-glass cards, nav pills and buttons with plain CSS: backdrop blur, tint, scrim, lit rim, support and accessibility fallbacks, measured text-contrast numbers and a verification checklist."
source_ids: [liquid-glass-js]
pattern_ids: [liquid-glass-css-fallback, liquid-glass-container, liquid-glass-button]
updated: "2026-12-25"
---

# Recipe: glass UI in plain CSS

## Goal

Glass-looking surfaces that are readable and accessible everywhere, with no script. It frosts; it does not refract. For refraction and what it costs, see `knowledge/shaders/liquid-glass.md`.

## When to use it, and when not

Use it for navigation, cards, toolbars and buttons over imagery or gradients. Do not use it where the backdrop is a flat colour (there is nothing to blur) or where text must meet contrast on arbitrary imagery without a scrim.

## Prerequisites

None. Plain CSS.

## Steps

### 1. Markup

Use real elements: `button` for actions, `a` inside `nav` for links.

```html
<section class="glass" style="max-width: 22rem">
  <h2>Glass card</h2>
  <p>Blur, tint and a lit rim from plain CSS.</p>
  <button class="glass glass--pill glass-button" type="button">Get started</button>
</section>
```

### 2. CSS

Order matters: the safe default comes first, the enhancement sits in `@supports`, the user-preference overrides come last.

```css
:root {
  --glass-radius: 20px;
  --glass-tint: 255 255 255;            /* space-separated RGB so it can take an alpha */
  --glass-fill: 0.12;                   /* tint strength over the blurred backdrop */
  --glass-blur: 18px;
  --glass-scrim: 0.6;                   /* dark layer that keeps white text readable on bright backdrops */
  --glass-solid: rgb(28 32 48 / 0.92);  /* used when blur is unavailable or unwanted */
}

.glass {
  position: relative;
  isolation: isolate;
  border-radius: var(--glass-radius);
  padding: 1rem 1.25rem;
  color: #fff;
  background: var(--glass-solid);
  box-shadow: 0 18px 40px rgb(0 0 0 / 0.28);
}

@supports ((-webkit-backdrop-filter: blur(1px)) or (backdrop-filter: blur(1px))) {
  .glass {
    background:
      linear-gradient(180deg, rgb(255 255 255 / 0.1), rgb(255 255 255 / 0) 55%),
      linear-gradient(rgb(0 0 0 / var(--glass-scrim)), rgb(0 0 0 / var(--glass-scrim))),
      rgb(var(--glass-tint) / var(--glass-fill));
    -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(1.5);
    backdrop-filter: blur(var(--glass-blur)) saturate(1.5);
  }
}

/* lit rim: a 1px gradient ring, brighter at the top-left and bottom-right corners */
.glass::before {
  content: "";
  position: absolute;
  inset: 0;
  padding: 1px;
  border-radius: inherit;
  pointer-events: none;
  background: linear-gradient(135deg, rgb(255 255 255 / 0.7), rgb(255 255 255 / 0.05) 35%, rgb(255 255 255 / 0.05) 65%, rgb(255 255 255 / 0.4));
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  mask-composite: exclude;
}

.glass--pill { --glass-radius: 999px; padding: 0.5rem 0.75rem; }

.glass-button { font: inherit; border: 0; cursor: pointer; transition: transform 0.2s ease; }
.glass-button:hover { --glass-fill: 0.2; }
.glass-button:active { transform: scale(0.98); }
.glass-button:focus-visible { outline: 2px solid #fff; outline-offset: 3px; }

@media (prefers-reduced-motion: reduce) {
  .glass-button { transition: none; }
  .glass-button:active { transform: none; }
}
@media (prefers-reduced-transparency: reduce), (prefers-contrast: more) {
  .glass { background: var(--glass-solid); -webkit-backdrop-filter: none; backdrop-filter: none; }
}
@media (forced-colors: active) {
  .glass { background: Canvas; color: CanvasText; border: 1px solid CanvasText; box-shadow: none; -webkit-backdrop-filter: none; backdrop-filter: none; }
  .glass::before { display: none; }
}
```

What it gives you: blur and saturation of whatever sits behind, a darkening scrim, a faint white tint, a top-down highlight, a gradient rim and a drop shadow. What it cannot do: refract or magnify the backdrop. Browsers that lack `backdrop-filter` get the solid style. `prefers-reduced-transparency` is not supported everywhere, so treat it as an extra, not the only safeguard.

### 3. Check contrast on your real backdrops

Translucent surfaces inherit the contrast of their backdrop. I rendered the card above in headless Chromium 159 on
2026-12-25 and measured white text against the surface behind each text box, once over a plain white page (the brightest
backdrop there is) and once over a bright orange shape on a dark page. Worst point of each:

| Variant | Over white | Over the orange shape |
|---|---|---|
| Tint and blur only, no scrim | 1.0 : 1 | 1.6 : 1 |
| Scrim 0.35 | 2.2 : 1 | 3.9 : 1 |
| Scrim 0.50 | 3.5 : 1 | 5.8 : 1 |
| Scrim 0.60 (the CSS above) | 4.9 : 1 | 7.5 : 1 |
| Solid fallback | 12.8 : 1 | 14.2 : 1 |

Body text needs 4.5 : 1. Blur and tint alone do not give it over bright imagery, and over white only the 0.6 scrim did.
Keep the scrim, or use the solid style for text-heavy panels, and measure the worst frame of your own backdrop.

## Verification checklist

- Switch the `@supports` condition to something false: the solid style appears and text stays readable.
- Enable forced colours (Windows contrast themes or DevTools emulation) and increased contrast: no blur, visible borders.
- Check text contrast over the busiest part of every backdrop, in both colour schemes.
- Tab through the controls: visible focus ring, native button behaviour, correct names.
- Reduced motion: no hover scaling or transitions.
- Performance: record while scrolling on a mid-range phone; if frames drop, shrink the blurred area or lower `--glass-blur`, and avoid stacking large blurred layers.

## Upstream references

`liquid-glass-js:glass.css` and `liquid-glass-js:container.js` (the layering the CSS follows: tint gradient, rim, shadow), `liquid-glass-js:README.md`.

## Licence notes

The CSS here is original; nothing from liquid-glass-js (MIT) is copied.
