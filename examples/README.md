# Examples

## 1. `glass-hero/` - a verified example of the `liquid-glass-css-fallback` approach

A static hero section (HTML + CSS, no JavaScript, no dependencies, no images): frosted glass panels over three blurred blobs that drift once and settle in under five seconds.
It is original work written for this repository following the plain-CSS glass guidance in
[`knowledge/implementation-recipes/liquid-glass-ui-with-css-fallback.md`](../knowledge/implementation-recipes/liquid-glass-ui-with-css-fallback.md) and the playbook
[`skills/design-sensei/patterns/liquid-glass.md`](../skills/design-sensei/patterns/liquid-glass.md). The studio and its figures are fictional and the page says so.

Open `glass-hero/index.html` in a browser.

What was checked (2026-12-25):

| Check | Result |
| --- | --- |
| `design-sensei eval examples/glass-hero --verbose` | no findings in any category |
| Chromium 159, 375x812 and 1280x800, light and dark preference, reduced motion on and off | screenshots inspected; no horizontal overflow; no console messages or failed requests |
| `browser-audit.js` | no small tap targets, missing focus styles, heading or naming issues; no animation running under reduced motion, or after five seconds without it |
| Text contrast | the audit cannot resolve it over the gradients and blurred blobs. Computed from the colours for the worst surface behind the text: primary text 6.4:1, secondary 4.9:1; the demo note 4.6:1 or better over the blobs before its scrim (WCAG AA needs 4.5:1) |
| Fallbacks | `@supports not (backdrop-filter ...)` solid surface and `forced-colors` rules present (not exercised in a browser) |

Not checked: other browsers, real devices, screen readers, `prefers-contrast` and `prefers-reduced-transparency` (the playbook lists them as gaps), performance measurement beyond the absence of images and scripts.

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
design-sensei config init      # writes a commented .design-sensei.yaml
design-sensei config show      # effective values and where each comes from
```

A restrained product site might set `design_variance: 4`, `motion_intensity: 3`, `visual_density: 7`, `allowed_dependencies: none`, `webgl_enabled: false`; a campaign microsite `design_variance: 9`, `motion_intensity: 8`, `reduced_motion: static_first`.
