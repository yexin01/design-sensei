# Icons and imagery playbook

One icon system, imagery that carries information, correct sizes and crops, and the metadata that decides how a page looks when shared.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use when choosing or cleaning up icons, adding photos, illustrations, screenshots, logos, avatars, favicons or social cards.
- Not for chart marks ([data visualization](data-visualization.md)) or 3D assets ([product showcases](product-showcases.md)).
- Never ship images from upstream repositories or random web hotlinks; use the owner's assets or properly licensed ones and record the source.

## Icons

| Rule | Detail |
| --- | --- |
| One set | the one already installed; do not mix sets or hand-draw icons next to library ones |
| One style | one stroke width and corner style; outline or filled with a meaning (filled for selected only) |
| Optical size | draw or pick at the size used; 16 px icons need heavier relative strokes than 32 px |
| Alignment | size to text (`1em` to `1.25em`), align to cap height or centre, fixed box in lists so labels line up |
| Colour | `currentColor`; meaningful icons 3:1 |
| Never | emoji as interface icons, or unicode glyphs standing in for arrows and marks |
| Restraint | an icon only where it speeds recognition; a row of decorative icon tiles is noise |

```html
<button type="button" aria-label="Delete">
  <svg aria-hidden="true" focusable="false" width="20" height="20">…</svg>
</button>
```

Icons next to a text label are decorative (`aria-hidden`). Icon-only controls need a name and a visible tooltip or label on focus.
Prefer inline SVG or a sprite over icon fonts, which flash glyphs and break with custom fonts. Mirror directional icons in RTL.

## Imagery direction

Decide before picking files: what each image must show (product, people, place, evidence), its crop, its grade and where text sits.

- Real screenshots and photos over abstract blobs; no `div` mock-ups posing as the product.
- One grade across a set; consistent focal point and ratio per context.
- Use illustration when there is a distinctive brand style, or one you can sustain; generic flat people look like stock.
- If no imagery exists, design type-led or data-led instead of filling with placeholders.
- AI-generated imagery: only if the owner asks; never imply real people, customers or places.

## Delivery

- Intrinsic `width` and `height` or `aspect-ratio`; `object-fit` and `object-position` for crops; `<picture>` for art direction.
- `srcset` with `sizes`; AVIF or WebP with a fallback; SVG for flat artwork, optimised.
- LCP image eager with `fetchpriority="high"`; below-fold lazy with `decoding="async"`.
- Avatars: fixed box, initials fallback, never a broken-image icon; logos on light and dark variants with clear space.
- Text over images: scrim or panel, measured on the worst region.
- Dark mode: dim or swap bright images and dark logos; do not invert photographs.

## Sharing metadata and favicons

- `title`, `meta description`, canonical URL per page.
- Open Graph `og:title`, `og:description`, `og:image` (about 1200 x 630, legible as a thumbnail, key content inside the centre), `og:url`; `twitter:card` summary_large_image where used.
- Favicon: SVG plus fallback PNG or ICO, Apple touch icon (180 px), web manifest icons if installable; `theme-color` matching the page in both schemes.
- Never put a claim in a social image that the page does not make.

## Search commands

```bash
design-sensei search "3d image carousel gallery" --category product-showcase
design-sensei search "duotone photography" --category design-style --scope patterns
design-sensei search "background removal logo" --scope all --limit 5
```

## Implementation steps

1. Inventory existing icons and assets with their licences; find duplicates and mixed sets.
2. Choose one set and size scale (16, 20, 24); replace emoji and stray glyphs.
3. Define image ratios per context; write `alt` for each as content or purpose.
4. Optimise files; add dimensions, `srcset`, loading hints.
5. Add metadata and check how the card crops; verify dark mode and 320 px.

## Accessibility and performance gates

- Informative images have specific `alt`; decorative ones `alt=""`; complex ones get a nearby text equivalent.
- No text baked into images.
- Total image bytes and the LCP image reviewed; no oversized source served to phones.
- Animated imagery over 5 s pausable; reduced motion shows a still.

## Common mistakes

- Two icon libraries in one header; emoji bullets.
- `alt="image"` or keyword stuffing; meaningful charts as PNG with no text.
- Stock handshake photos; blurred blobs as "visuals".
- Missing OG image, or one with 10 px text.
- Hotlinked demo images from a component library.

## Where to read more

- References: [accessibility](../references/accessibility.md), [performance](../references/performance.md), [layout](../references/layout-composition.md), [source usage](../references/source-usage.md).
- Related playbooks: [hero sections](hero-sections.md), [dark mode](dark-mode-and-theming.md), [product showcases](product-showcases.md), [internationalization](internationalization-rtl-cjk.md).
- Patterns: [[image-background-removal-for-logos]], [[style-duotone-monochrome]].
