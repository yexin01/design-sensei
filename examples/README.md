# Examples

## 1. `glass-hero/` - one glass panel, with its fallbacks

A static hero section (HTML, CSS and inline SVG; no JavaScript, dependencies or image files): one frosted panel holding sample
tide times over an original drawing of an invented harbour. The glass has a job (an overlay on a map should not hide it), and
the colours, names and data come from the subject. It is original work written for this repository, following
[`knowledge/implementation-recipes/liquid-glass-ui-with-css-fallback.md`](../knowledge/implementation-recipes/liquid-glass-ui-with-css-fallback.md)
and the playbook [`skills/design-sensei/patterns/liquid-glass.md`](../skills/design-sensei/patterns/liquid-glass.md). The studio,
harbour and figures are fictional and the page says so.

Open `glass-hero/index.html` in a browser.

What was checked (2026-12-25):

| Check | Result |
| --- | --- |
| `design-sensei eval examples/glass-hero --verbose` | 0 errors, 0 warnings; one info (ART-003, colours written outside tokens: the chart fills) |
| Chromium 159 at 320, 375, 768, 1280 and 1920 px, reduced motion off and on | screenshots inspected at 320, 375 and 1280; no horizontal overflow; no console messages or failed requests |
| `browser-audit.js` at the same widths | no low-contrast text, small tap targets, missing focus styles, heading or naming issues; nothing still moving after 1.6 s |
| Text on the glass | computed for the darkest colour the chart could put behind it: main text 8.5:1, secondary 5.6:1 (WCAG AA needs 4.5:1) |
| Keyboard | Tab reaches the skip link, three navigation links, both actions and the glass panel, each with a visible outline |
| Default font size doubled to 32 px, 320 to 1920 px wide | no horizontal page scroll; up to 414 px the tide table scrolls inside the glass panel |
| Fallbacks | `prefers-reduced-transparency`, `prefers-contrast: more` and `forced-colors` emulated: the panel turns solid; the `@supports not (backdrop-filter ...)` rule is present but cannot be emulated |

Not checked: other browsers, real devices, screen readers, performance measurement beyond the absence of image files and scripts.

## 2. `native-motion/` - platform features instead of libraries

A page showing scroll-driven animation, same-document view transitions, a popover with anchor positioning and `@starting-style`, container queries, `light-dark()` OKLCH tokens and `text-wrap: balance`, each with its Baseline status and fallback. HTML, CSS and a short script; no build step and no dependencies. Open `native-motion/index.html`. The art-direction brief and the checks are in [its README](native-motion/README.md).

## 3. Using the skill: a worked flow

The commands below are real; the output shape is shown abbreviated.

```bash
# 0. Is everything in place?
design-sensei doctor --brief

# 1. After inspecting the project and writing the art-direction brief, look for implementations
design-sensei search "frosted glass card" --max-gpu low --reduced-motion-safe
#   1. liquid-glass-css-fallback [liquid-glass] - Frosted glass with plain CSS
#      liquid-glass-js MIT | reuse: copy_with_attribution | gpu low | ... | recipe_available
#      doc: ... | recipe: knowledge/implementation-recipes/liquid-glass-ui-with-css-fallback.md

# 2. Read the recipe and the real file, compare an alternative
design-sensei search "glass" --scope all --limit 5
design-sensei sources show liquid-glass-js          # license, pin, local state

# 3. A source that is not downloaded yet (asks permission, needs git and network)
design-sensei sources sync liquid-glass-js

# 4. After implementing (then look at it in a browser)
design-sensei eval ./my-site
```

A restricted source shows its class in the result: for example `design-sensei search "aurora background" --source react-bits` prints `reuse: license_review_required`, and the skill then uses the library as a dependency or writes an original implementation instead of copying files.

## 4. Project configuration

```bash
cd my-site
design-sensei config init      # writes a .design-sensei.yaml with every setting explained and switched off
design-sensei config show      # effective values and where each comes from
```

A restrained product site might set `design_variance: 4`, `motion_intensity: 3`, `visual_density: 7`, `allowed_dependencies: none`, `webgl_enabled: false`; a campaign microsite `design_variance: 9`, `motion_intensity: 8`, `reduced_motion: static_first`.
