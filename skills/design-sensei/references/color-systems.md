# Colour systems

A palette as a system: strategy first, then ramps in OKLCH, semantic tokens, contrast proven on the real surfaces, and light and
dark designed together.

## When to load this

Load it at step 2 (choosing colour) and when writing tokens, theming, or putting text on anything that is not flat. A project with
a token system keeps it; add roles, not parallel values. Contrast numbers below were computed from the hex values shown (WCAG
relative luminance); re-measure after any change. Standards are WCAG 2.2 AA; everything else is a starting point.

## Strategy before colours

Decide how much of the screen colour owns (restrained, committed, full palette, drenched; see [art direction](art-direction.md))
and whether the use scene forces light or dark. Then ask what colour this subject already has: its materials, signage, packaging,
data conventions. A palette taken from the category ("fintech is navy") is the thing to avoid.

| Decision | Options |
| --- | --- |
| Neutral temperature | tint toward the accent hue at very low chroma, or keep truly neutral on purpose |
| Accent roles | one action colour (default); a second only when it means something different |
| Colour as data | none, status only, or series with a legend (at most about 6 categorical hues) |
| Scheme | light, dark, or both designed together |

## Token layers

Three layers: **primitives** (ramp steps), **semantic** roles, and, only where needed, **component** tokens. Components read
semantic tokens, never primitives or raw hex.

| Semantic token | Role | Rule |
| --- | --- | --- |
| `--bg`, `--surface`, `--raised` | page, grouped areas, popovers | steps of one neutral ramp |
| `--text`, `--text-muted` | primary, secondary | 4.5:1 on every surface it meets; muted differs from disabled |
| `--border` | decorative divider | may be faint |
| `--border-control` | input and button edges | 3:1 against the surface |
| `--accent`, `--on-accent` | action, link, focus; text on it | both pairs 4.5:1 |
| `--danger`, `--warning`, `--success`, `--info` | state | each with icon or text; 4.5:1 as text where used |

## OKLCH workflow

OKLCH separates lightness, chroma and hue, so equal lightness steps look even and a hue change keeps contrast roughly stable.

1. Pick an anchor hue and chroma from the subject.
2. Build an 11-step ramp by fixed lightness and tapered chroma. Starting values, with `C` the anchor chroma (try 0.09):

| Step | 50 | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 | 950 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| L | .975 | .945 | .89 | .81 | .72 | .63 | .55 | .47 | .39 | .31 | .23 |
| C × | .12 | .25 | .45 | .70 | .90 | 1.0 | .95 | .85 | .70 | .55 | .40 |

At `C` 0.09 every step is inside sRGB at every hue (the limit for this table is about 0.094). From Chromium pixels over all 360
hues, 600 on white is 4.62 to 5.11:1 and 500 is 3.33 to 3.68:1, which fails. Some hues take more (150 holds the whole ramp at
0.14), but most leave sRGB somewhere by then: at 0.14, 600 on white falls to 4.28:1 and fails for hues 162 to 225. Measure
your own.
3. Make neutrals the same way with `C` about 0.008 to 0.025.
4. Map steps to semantic roles per scheme, then verify every pair.

```css
:root {
  color-scheme: light dark;                       /* also themes form controls and scrollbars */
  --bg: light-dark(oklch(0.985 0.004 230), oklch(0.180 0.014 240));
  --surface: light-dark(oklch(0.960 0.008 230), oklch(0.225 0.017 240));
  --text: light-dark(oklch(0.240 0.025 240), oklch(0.930 0.008 230));
  --text-muted: light-dark(oklch(0.470 0.025 240), oklch(0.730 0.018 235));
  --border-control: light-dark(oklch(0.620 0.025 235), oklch(0.570 0.022 237));
  --accent: light-dark(oklch(0.480 0.085 215), oklch(0.780 0.095 210));
  --on-accent: light-dark(oklch(0.985 0.004 230), oklch(0.180 0.014 240));
}
:root[data-theme="light"] { color-scheme: light; }
:root[data-theme="dark"]  { color-scheme: dark; }
```

`light-dark()` and `oklch()` are recent platform features: check Baseline against the project's support list and provide a
`@media (prefers-color-scheme: dark)` block if older browsers matter. Theme switching: [dark mode playbook](../patterns/dark-mode-and-theming.md).

## Three divergent palettes, measured

Examples of method, not defaults. Each answers a different scene.

| Role | Restrained tool (light) | Drenched campaign | Night reading (dark) |
| --- | --- | --- | --- |
| `bg` | `#F7FBFC` | `#1D44B9` | `#1D1120` |
| `text` | `#14212A` (15.74) | `#F3F7FE` (7.58) | `#EFE9F0` (15.25) |
| `muted` | `#4E5D68` (6.52) | `#C1D1F3` (5.30) | `#B6A9B9` (8.12) |
| `accent` | `#00697B` (6.10) | `#F5E05D` (6.09) | `#7EC8F2` (9.91) |
| `on-accent` | `#F7FBFC` (6.10) | `#0E1E47` (12.12) | `#1D1120` (9.91) |
| `control edge` | `#788993` (3.48) | `#86A4E4` (3.27) | `#89708F` (4.14) |

Ratios are against `bg`, except `on-accent`, which is against `accent`.

## Contrast verification

| Pair | Minimum |
| --- | --- |
| Body text | 4.5:1 |
| Large text (24 px, or 18.66 px bold) | 3:1 |
| What identifies a control or its state (a field's edge), meaningful icons, chart marks, focus indicator | 3:1 |

Check every pair that actually renders: text on surface, raised, hover and selected fills, in both schemes; the focus ring against
both the control and the page. Run `design-sensei contrast <fg> <bg> [<fg> <bg> ...]` for token pairs, then measure computed styles in the browser.
It reads hex, `rgb()`, `hsl()`, `oklch()`, `oklab()` and named colours (not `var()` or `color-mix()`); `--target 3` checks large
text and UI parts. Exit 0 the target is met, 1 it is not (with a passing lightness suggested), 2 a colour could not be read.
A colour outside sRGB is flagged `out of sRGB` and judged by its worse rendering (channels clipped or chroma reduced).
Disabled controls are exempt from the ratios but must stay distinguishable from muted text. Useful anchors: `#767676` on white is
4.54:1; `#9CA3AF` on white is 2.54:1 and fails.

## States and coloured surfaces

- Never put grey text on a coloured surface: it looks dirty and often fails (`#9CA3AF` on `#1D44B9` is 3.21:1). Tint secondary text
  from the surface hue or lower the foreground's lightness toward it.
- Derive hover and pressed from the base, not new hues: `color-mix(in oklab, var(--accent) 90%, var(--text))` (check Baseline).
  Recheck text contrast on the mixed result.
- Selected, current and error states need a second cue (weight, icon, border, position), never hue alone (WCAG 1.4.1).
- Focus: opaque outline, 2 px, offset 2 px, outside any blur or glass.
- Theme `::selection`, `caret-color`, `accent-color` and scrollbar colours so browser defaults do not fight the palette.

## Wide gamut

Ship a colour that works in sRGB, then raise chroma for P3 screens. Do not rely on the browser to map out-of-gamut colours the way
you expect: Chromium clips each channel, which changes lightness, hue and contrast, while CSS Color 4 specifies chroma reduction.

```css
:root { --accent: oklch(0.62 0.15 150); }        /* inside sRGB */
@media (color-gamut: p3) { :root { --accent: oklch(0.65 0.22 150); } }
```

Re-check contrast for the P3 value too.

## Token files and frameworks

For exchange between tools, use the Design Tokens Community Group format (stable version 2025.10): colour values are objects with
`colorSpace`, `components` and optional `hex` fallback, for example `{"colorSpace":"oklch","components":[0.48,0.085,215],"hex":"#00697B"}`.
A `DESIGN.md` is the agent-readable alternative ([[design-md-spec]], linted by [[design-md-lint-and-export]]).

In Tailwind v4, expose semantic variables to utilities with `@theme inline` so `bg-surface` and `text-muted` follow the theme:

```css
@theme inline {
  --color-surface: var(--surface);
  --color-muted: var(--text-muted);
  --color-accent: var(--accent);
}
```

Check the installed Tailwind version before using it; v3 uses `tailwind.config`.

## Data colour

Categorical series need distinct lightness as well as hue, direct labels where possible, and at most about six; ordered data uses a
single-hue sequential ramp; values around a midpoint use a diverging ramp with a neutral centre. Do not reuse status red and green
for unrelated series. Detail: [data visualization](../patterns/data-visualization.md), [[astryx-charts-config-model]].

## Gradients, glass and texture

- Interpolate in a perceptual space (`linear-gradient(in oklch, …)`, check Baseline) to avoid grey midpoints.
- Text over gradient, image or video: measure the worst region and frame; add a scrim or solid panel.
- Glass needs a solid fallback, a visible edge and a `forced-colors` branch ([[liquid-glass-css-fallback]]).
- Cheapest first: CSS gradient, then SVG motion ([[fancy-animated-gradient-svg]]), then shader ([[shader-gradient-background]],
  license_review_required).

## Checklist before saying done

- [ ] Strategy and scheme decided with a reason before any hex value
- [ ] Components read semantic tokens only
- [ ] Every rendered pair measured in both schemes, including states and focus
- [ ] Control identifiers, states and meaningful graphics 3:1; meaning never carried by hue alone
- [ ] No grey text on coloured surfaces; dark scheme designed, not inverted

## Common mistakes

- Reaching for the palette the category suggests, or the palette used on the last project.
- Measuring the accent on the page background only, then using it on tinted cards.
- Dark mode by inversion; pure black with pure white; neon accents that vibrate.
- Muted text set by lowering opacity, which changes with whatever is beneath.

## Related

References: [art direction](art-direction.md), [anti-slop](anti-slop.md), [typography](typography.md), [accessibility](accessibility.md).
Patterns: [[astryx-theme-token-system]], [[astryx-theme-presets]], [[vengeance-ui-theme-token-layer]], [[style-glassmorphism]].
Notes: [DESIGN.md format](../../../knowledge/design-intelligence/design-md-format.md),
[Astryx themes and tokens](../../../knowledge/components/astryx-themes-and-tokens.md).
