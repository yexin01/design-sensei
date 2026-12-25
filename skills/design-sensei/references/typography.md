# Typography

Choose type by method, scale it from tokens, load it without layout shift, and keep it readable in every language it must carry.

## When to load this

Load it at step 2 (type decision) and again when writing type tokens or loading fonts. A project with a type system keeps it; extend
it rather than add a family. Values are starting points; standards (WCAG) are labelled.

## Choose a face by method

1. **Roles.** What must the type do: display, running text, UI labels, data, code? Each role has different needs; one family often
   covers several.
2. **Voice from the subject.** Name it in concrete words drawn from the brief ("timetable", "field notes", "stadium board"), not
   "modern" or "elegant". Look for faces whose construction matches: condensed or wide, geometric or humanist, high or low contrast.
3. **Constraints**, which decide more than taste:
   - **x-height** large enough for small UI text;
   - **width** that fits the longest real labels, a condensed cut for dense tables;
   - **optical sizes** or separate display and text cuts;
   - **variable axes** and weights actually needed;
   - **numerals**: tabular, lining, slashed zero, fraction support;
   - **language coverage** for every locale, including accents, Cyrillic, Greek, CJK, Arabic or Hebrew;
   - **licence**: check it permits web embedding and self-hosting, and how it is priced for this use.
4. **Shortlist three**, set the real headline, a real paragraph and a real table in each, then pick. Pangrams hide problems.
5. **Pair by contrast, not similarity.** Two faces must differ clearly (serif against sans, condensed display against wide text) or
   be one family. Two near-identical geometric sans look like a mistake. Match x-height when they share a line.

**Reflex fonts.** Some faces are now chosen automatically: Inter, Roboto, Arial and system defaults on one side, and the
"designed-looking" replacements (Fraunces, Playfair Display, Instrument Serif, Space Grotesk, DM Sans, Outfit, Plus Jakarta Sans)
on the other. Each is fine when chosen for a reason this brief supplies, and a system stack is a good choice for operate and read
surfaces. "It looks designed" is not a reason. One opinionated source discourages several of these as unexamined defaults
([taste-skill note](../../../knowledge/design-intelligence/taste-skill.md)).

## Pairing shapes

| Shape | Why it works | Fits |
| --- | --- | --- |
| One variable family, wide weight and width range | one voice, few files | tools, minimal ([[style-minimalism]]) |
| Heavy or condensed display + plain text of the same family | hierarchy from form, no clash | campaign, product ([[style-swiss-international-typographic]]) |
| Serif text + sans UI | long reading with clear interface | reading surfaces ([[style-editorial]]) |
| Sans UI + mono for data and code only | separates prose from identifiers | developer tools ([[style-dark-technical-developer-tools]]) |
| Animatable display + stable text | motion only on the display line ([[style-kinetic-typography]]) | brand moments |

At most two families plus a mono for real code. Reserve the display face for display roles; section headings can use the text face.

## Scale and fluid type

Generate sizes from a base and ratio, name them by role, and size in `rem` so user settings and 200% zoom work (WCAG 1.4.4).

| Ratio | Use |
| --- | --- |
| 1.125-1.2 | dense operate screens |
| 1.25 | default |
| 1.333 | marketing pages |
| 1.5 | top steps of expressive pages only |

```css
:root {
  /* slope = (max - min) / (80 - 20) rem; intercept = min - 20 * slope; value = clamp(min, intercept + slope*100vw, max) */
  --text-body: clamp(1rem, 0.917rem + 0.417vw, 1.25rem);       /* 16 to 20px */
  --text-h3: clamp(1.25rem, 1.083rem + 0.833vw, 1.75rem);      /* 20 to 28px */
  --text-h2: clamp(1.75rem, 1.333rem + 2.083vw, 3rem);         /* 28 to 48px */
  --text-display: clamp(2.5rem, 1.333rem + 5.833vw, 6rem);     /* 40 to 96px */
  --leading-display: 1.05; --leading-heading: 1.2; --leading-body: 1.55;
}
```

Keep a `rem` term in the preferred value; `vw` alone ignores zoom. Dense product UI is usually better with fixed `rem` steps than
fluid ones. The [art-direction recipe](../../../knowledge/implementation-recipes/art-direction-brief-from-dials.md) can generate a
scale from the dials; [[astryx-typography-scale]] shows semantic roles over a base and ratio.

## Measure, leading and wrapping

| Property | Value |
| --- | --- |
| Line length | 55-75 characters; `max-width: 55ch` gives about 65-70 in common faces (`ch` is the width of a 0, wider than an average character); up to about 90 for wide data notes |
| Body leading | 1.45-1.65; more for long lines, serifs and scripts with marks |
| Heading leading | 1.05-1.25, tighter as size grows |
| Tracking | display slightly negative (about -0.01 to -0.03em); body 0; uppercase labels +0.05em or more |
| Alignment | left, ragged right; justify only with `hyphens: auto` and a correct `lang` |

- `text-wrap: balance` for headings, `text-wrap: pretty` for body (check Baseline; harmless where unsupported).
- `hanging-punctuation` improves display quotes where supported (limited support: check Baseline).
- Never fix the height of a text container; users override text spacing (WCAG 1.4.12) and translations run long.
- Use real quotes, apostrophes and the ellipsis character. Keep heading levels in order; style a kicker with a class.

## Weights, numerals and roles

- Two or three weights. Above four the hierarchy is noise. With a variable font, one file and `font-optical-sizing: auto`.
- Avoid weight 300 below 18 px and thin strokes on dark or textured grounds.
- Display styles from about 28 px: tight leading, one idea, under about 12 words. Never set paragraphs in a display face.
- `font-variant-numeric: tabular-nums` for tables, prices, timers and anything that updates; `slashed-zero` in code.
- Use the family's real italic and bold; set `font-synthesis: none` to catch faked ones during review.

## Language coverage

Set `lang` on `<html>` and on foreign passages. A Latin face falls back glyph by glyph for CJK or Arabic, mixing weights and
metrics; name script-specific fallbacks in the stack, and never add letter spacing to joined scripts. Rules:
[internationalization playbook](../patterns/internationalization-rtl-cjk.md).

## Loading fonts without shift

1. A system stack costs nothing and suits operate and read screens. Otherwise self-host `woff2`.
2. `font-display: swap` for text faces; `optional` for decorative display faces so a slow network never reflows the hero.
3. Preload only the one or two files used above the fold: `<link rel="preload" as="font" type="font/woff2" crossorigin>`.
4. Subset with `unicode-range`; budget about 2 families and 3-4 files on the critical path.
5. Match the fallback's metrics so the swap does not move text:

```css
@font-face {
  font-family: "Body Fallback";
  src: local("Arial");
  size-adjust: <computed>; ascent-override: <computed>; descent-override: <computed>; line-gap-override: <computed>;
}
body { font-family: "Body", "Body Fallback", system-ui, sans-serif; }
```

Compute the four values from the real font with a metrics tool or the framework's font feature; never guess. Split or measure text
only after `document.fonts.ready`.

## Type effects

Static final state first, reduced-motion path second, effect third; display lines only, never body text, forms or errors. Techniques,
licences and accessible splitting: [typography effects playbook](../patterns/typography-effects.md).

## Checklist before saying done

- [ ] Families chosen for stated reasons; licence and language coverage checked
- [ ] Scale, leading and measure tokenised; sizes in `rem`; works at 200% zoom and 320 px
- [ ] At most 2 families and 3 weights in use
- [ ] `font-display` set, critical files preloaded, fallback metrics matched
- [ ] Tabular numerals where numbers align or update; form controls 16 px or larger on touch
- [ ] Real strings, longest translation and a non-Latin sample set without breaking

## Common mistakes

- Swapping one reflex font for another and calling it a choice.
- Choosing from a specimen headline, then finding the face unreadable at 13 px.
- `vw`-only sizes; fixed-height containers that clip descenders or translations.
- Three families at five weights for a page with four styles.
- Uppercase paragraphs, tracked small text, or splitting paragraphs into spans.

## Related

References: [art direction](art-direction.md), [anti-slop](anti-slop.md), [colour](color-systems.md), [layout](layout-composition.md),
[accessibility](accessibility.md), [performance](performance.md). Notes: [editorial](../../../knowledge/design-styles/editorial.md),
[Swiss style](../../../knowledge/design-styles/swiss-international-typographic.md), [Fancy components](../../../knowledge/components/fancy.md),
[GSAP](../../../knowledge/animations/gsap.md).
