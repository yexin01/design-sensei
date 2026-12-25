# Dark mode and theming playbook

Add light and dark (and brand) themes from semantic tokens, without a flash on load and without simply inverting colours.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use when adding a theme switch, a dark scheme, multi-brand theming or cleaning hard-coded colours.
- Not when the audience and scene do not call for it: a single well-made scheme beats two weak ones. Say so.
- Existing theming (Tailwind `dark:`, design-system provider, CSS variables) is extended, never doubled.

## Pick the mechanism

| Situation | Mechanism | Notes |
| --- | --- | --- |
| Follow the OS only | `color-scheme: light dark` and `light-dark()` or a media query | no script |
| User can override | `data-theme` (or class) on `<html>` plus saved choice, default "system" | set before first paint |
| Framework theme library | use it (for example the one already installed) | verify no flash, system option |
| Several brands | semantic tokens with one primitive file per brand | components unchanged |
| Design system | its provider and token layer ([[astryx-theme-token-system]]) | do not override in components |

## Order of work

1. Replace raw colours with semantic tokens in components (`--bg`, `--surface`, `--text`, `--text-muted`, `--border`,
   `--border-control`, `--accent`, `--on-accent`, states). Grep for hex, `rgb(`, `white`, `black`.
2. Define light and dark values together ([colour](../references/color-systems.md)).
3. Add the switch and persistence.
4. Measure both schemes.

## Designing the dark scheme

- **Not inversion.** Backgrounds are very dark but not pure black; text is off-white, not pure white.
- Elevation goes lighter: `bg` < `surface` < `raised`. Shadows barely show, so use surface steps and hairlines.
- Lower chroma and raise lightness for accents and states; saturated colours vibrate on dark.
- Images: dim slightly (`filter: brightness(.9)`) or swap assets; logos need a light variant; charts need their own series colours.
- Borders: low-alpha light lines for separation, 3:1 for control edges.

## No flash on load

The theme must be applied before the first paint. Put a tiny inline script in `<head>` (or use the framework's equivalent), then let
CSS do the rest.

```html
<script>
  (function () {
    try {
      var t = localStorage.getItem("theme");
      if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
    } catch (e) {}
  })();
</script>
```

```css
:root { color-scheme: light dark; }
:root[data-theme="light"] { color-scheme: light; }
:root[data-theme="dark"] { color-scheme: dark; }
```

With server rendering, a cookie can set the attribute on the server; do not render a theme-dependent tree that will differ on the
client (hydration mismatch). `light-dark()` follows `color-scheme` (check Baseline).

## The control

A switch or menu with **Light, Dark, System**; label it, show the current choice, announce nothing extra. Set `theme-color` meta per
scheme so browser chrome matches. Changing theme must not animate every element; a short cross-fade via View Transitions is
optional and off under reduced motion.

## Also honour

`prefers-contrast: more`, `forced-colors: active` (system colours, borders for state) and `color-scheme` on native controls and
scrollbars.

## Search commands

```bash
design-sensei search "theme tokens dark mode" --scope all --limit 6
design-sensei search "theme toggle view transition" --scope all
```

## Implementation steps

1. Audit colour literals; group them into roles; delete near duplicates.
2. Introduce tokens with no visual change in light; commit.
3. Add the dark values; capture each screen in both.
4. Add the switch, persistence and pre-paint script; test reload, system change, private mode, no storage.
5. Check charts, code blocks, syntax colours, images, emails and embeds that ignore the theme.

## Accessibility and performance gates

- Every pair 4.5:1 or 3:1 in both schemes, including hover, selected, disabled-readable and focus ring.
- No meaning by colour alone in either scheme.
- No layout shift or flash when the theme applies.
- Do not load two full stylesheets or image sets eagerly.

## Common mistakes

- `filter: invert()` as dark mode.
- Pure black with pure white text; neon accent on dark as a style.
- A white flash on reload; theme stored but applied in an effect after paint.
- A toggle that ignores "system".
- Hard-coded colours left in icons, shadows, charts and third-party widgets.

## Where to read more

- References: [colour](../references/color-systems.md), [accessibility](../references/accessibility.md), [performance](../references/performance.md).
- Related playbooks: [icons and imagery](icons-and-imagery.md), [data visualization](data-visualization.md), [dashboards](dashboards-and-app-shells.md).
- Notes: [Astryx themes and tokens](../../../knowledge/components/astryx-themes-and-tokens.md), [theme tokens in an existing app](../../../knowledge/implementation-recipes/astryx-theme-tokens-in-existing-app.md).
- Patterns: [[vengeance-ui-theme-token-layer]], [[skiper-ui-theme-toggle-view-transition]] (reimplement_only: idea only).
