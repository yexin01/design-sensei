---
title: "React Bits component library"
kind: component-library
summary: "Source-verified map of React Bits (MIT + Commons Clause): 242 copy-in animated React components in four variants, its agent skill, how they are installed, what they import, and where they are heavy, fragile or weak on accessibility."
source_ids: [react-bits, gsap]
pattern_ids:
  - react-bits-ogl-shader-backgrounds
  - react-bits-self-pausing-shader-backgrounds
  - react-bits-three-r3f-backgrounds
  - react-bits-webgpu-backgrounds
  - react-bits-canvas-grid-backgrounds
  - react-bits-gsap-text-reveals
  - react-bits-lightweight-text-effects
  - react-bits-target-cursor
  - react-bits-webgl-cursor-trails
  - react-bits-scroll-driven-components
  - react-bits-bento-and-card-grids
  - react-bits-pointer-lit-cards
  - react-bits-animated-navigation-menus
  - react-bits-3d-image-galleries
  - react-bits-glass-surfaces
  - react-bits-micro-spring-controls
updated: "2026-12-24"
---

# React Bits

Read from the checkout pinned in `catalog/sources.yaml` (commit `fe3cfe8`; sparse checkout of `src/`, `scripts/` and `skills/` plus root files). Nothing was executed. Counts come from directory listings and regular-expression scans of the TS + Tailwind files, so treat them as approximate. The component code is licence-restricted: this note describes behaviour and cites paths, it never reproduces code.

Much of the library has been rebuilt since the previous pin of this note (commit `d86fccb`, October 2026): most shader backgrounds moved from OGL or three.js to hand-written WebGL2, nearly every component now reads the reduced-motion preference, and several imports changed. Older tutorials and remembered prop lists are unreliable, so read the file you install.

## What it is

- A collection of animated, interactive React components by David Haz (`react-bits:README.md`, `react-bits:LICENSE.md`). It is not an npm library. The repository is the documentation site (a private Vite + React 19 app, `react-bits:package.json`, version 0.0.0) plus the component sources and a registry definition (`react-bits:jsrepo.config.ts`). The upstream introduction describes the model: you install source you then own, props are the main customisation surface, and nothing depends on React Bits at runtime (`react-bits:src/docs/Introduction.jsx`).
- 242 component folders in five categories (`react-bits:src/constants/Information.js`); the README says "220+". The sidebar list (`react-bits:src/constants/Categories.js`) shows 240 of them; `EvilEye` and `FlyingButton` have folders but no sidebar entry.
- Beyond components: 200 UI sound recipes under `react-bits:src/sounds/` that share one Web Audio engine (`react-bits:src/sounds/ts/react-bits-sound.ts`), and browser tools under `react-bits:src/tools/` (Background Studio, Center Stage, Shape Magic, Sound Lab, Texture Lab). React Bits Pro is a separate paid product and is out of scope. The README also names official Vue, Svelte and Solid ports, which were not read.
- Contribution policy (`react-bits:CONTRIBUTING.md`): no new community components, only fixes and enhancements, and every change must land in all four variants.

## The official agent skill

`react-bits:skills/react-bits/SKILL.md` (frontmatter name `react-bits`) tells an agent how to choose and verify free components. In summary: start from the task and the project's own tokens, give motion one job per region, keep backgrounds inside a positioned section rather than fixed to the viewport, confirm the exact case-sensitive item name in the registry before installing, never invent a prop, and test reduced motion, keyboard and touch. It links four guides: `react-bits:skills/react-bits/references/art-direction.md`, `react-bits:skills/react-bits/references/backgrounds.md`, `react-bits:skills/react-bits/references/interactions.md` and `react-bits:skills/react-bits/references/installation.md`. The documented install command is `npx skills add DavidHDev/react-bits --skill react-bits` (`react-bits:src/constants/skill.js`); it was not run here. The skill is part of the repository and carries the same licence.

## Repository map

| Path | Contents |
|---|---|
| `react-bits:src/content/`, `react-bits:src/tailwind/`, `react-bits:src/ts-default/`, `react-bits:src/ts-tailwind/` | the four variant trees, one folder per component under `<Category>/<Name>/` |
| `react-bits:src/demo/` | one `<Name>Demo.jsx` per component: live preview, prop controls and the props table (the best prop reference) |
| `react-bits:src/constants/Information.js` | per component: description, category, docs URL, dates and update notes |
| `react-bits:src/constants/code/` | per component: the source strings, a usage snippet and a dependency string |
| `react-bits:src/docs/` | Introduction, Installation, MCP Server, Skill and Changelog pages |
| `react-bits:skills/react-bits/` | the agent skill described above |
| `react-bits:scripts/` | scaffolding, registry watcher, prop-docs checker, llms.txt, sitemap and site scripts |

## The four variants

| Registry suffix | Folder | Language | Styling | Files per component |
|---|---|---|---|---|
| JS-CSS | `react-bits:src/content/` | JavaScript | plain CSS file imported by the component (228 of 242 have one) | `.jsx` + `.css` |
| JS-TW | `react-bits:src/tailwind/` | JavaScript | Tailwind utility classes | `.jsx` |
| TS-CSS | `react-bits:src/ts-default/` | TypeScript | plain CSS | `.tsx` + `.css` |
| TS-TW | `react-bits:src/ts-tailwind/` | TypeScript | Tailwind | `.tsx` |

The mapping is declared in `react-bits:jsrepo.config.ts` and mirrored by the Vite aliases in `react-bits:vite.config.js`. All four trees hold the same component folders, and all 968 component files start with the client-component directive. The variants are hand-maintained copies: nothing generates one from another, and `react-bits:scripts/checkPropDocs.js` exists to catch default-value drift. The documentation site's live previews import the JS-CSS copy (one demo imports JS-TW), so TypeScript and Tailwind copies get less real-world testing.

## Installing (as the source documents it)

| Route | Shape of the command | Where documented |
|---|---|---|
| shadcn CLI | `npx shadcn@latest add @react-bits/<Name>-<Variant>` | `react-bits:README.md`, `react-bits:src/docs/Installation.jsx` |
| jsrepo CLI | `npx jsrepo@latest add https://reactbits.dev/r/<Name>-<Variant>` | `react-bits:src/docs/Installation.jsx`, `react-bits:src/utils/cli.js` |
| Manual copy | copy the files and install the npm packages they import | `react-bits:src/docs/Installation.jsx` |
| AI client via shadcn MCP | add an `@react-bits` entry to `registries` in `components.json`, then `npx shadcn@latest mcp init --client claude` (or cursor, vscode) and restart the client | `react-bits:src/docs/McpServer.jsx` |

`<Variant>` is JS-CSS, JS-TW, TS-CSS or TS-TW. Sound items are named `<Name>-JS` or `<Name>-TS` and pull in a `SoundEngine` item through `registryDependencies` (`react-bits:jsrepo.config.ts`). The agent skill's installation guide adds a safer flow: search and view first, run `add --dry-run`, inspect diffs before overwriting a local copy.

Not verified from this checkout: the generated registry JSON (`public/` is not checked out), whether the CLIs install npm dependencies for you, and minimum React or Tailwind versions (the upstream site runs React 19 and Tailwind 4).

## Categories

| Folder (site label) | Components | GPU-driven | What is in it |
|---|---|---|---|
| `Backgrounds` | 69 | 67 | full-bleed backdrops: 60 raw WebGL2, 3 OGL, 2 WebGPU, 2 three.js; one canvas 2D and one DOM |
| `Animations` | 39 | 23 | cursor effects and trails, animated borders, grain overlay, scroll wrappers, shader widgets |
| `Components` | 49 | 17 | navigation menus, cards, bento grids, carousels, galleries, glass |
| `TextAnimations` | 34 | 3 | reveals, scramble, marquees, gradient and shader text |
| `Micro` | 51 | 7 | form and status micro-interactions (switch, hold-to-confirm, OTP input, toast, loaders) |

"GPU-driven" means the file imports `ogl`, `three`, `@react-three/fiber` or `vgpu`, or requests a WebGL context. 117 of 242 qualify.

## What components import (TS + Tailwind files)

| Package | Components | Version in upstream `package.json` |
|---|---|---|
| `motion` (imported as `motion/react`) | 40 | ^12.23.12 |
| `@hugeicons/core-free-icons`, `@hugeicons/react` | 37, 35 | ^4.3.3, ^1.1.10 |
| `gsap` | 18 | ^3.13.0 |
| `ogl` | 10 | ^1.0.11 |
| `three` | 6 | ^0.180.0 |
| `vgpu` | 2 | ^0.3.1 |
| `matter-js`, `@gsap/react` | 2, 2 | ^0.20.0, ^2.1.2 |
| `@use-gesture/react`, `@react-three/fiber`, `@react-three/drei` | 1 each | ^10.2.27, ^9.3.0, ^10.7.4 |

145 of 242 import nothing beyond React. GSAP plugins in use: ScrollTrigger (8 files), SplitText (3), ScrambleTextPlugin (1). GSAP has its own licence terms (see `catalog/licenses.yaml`). The dependency strings in `react-bits:src/constants/code/` match the TS + Tailwind imports at this pin, but `react-bits:package.json` is not a per-component list: 18 of its packages (for example `meshline`, `lucide-react`, `face-api.js`) are imported by no component. GridScan loads `face-api.js` from a CDN at run time only when the webcam is enabled.

## Performance observations

- Cost is dominated by GPU components. Of the 67 GPU-driven backgrounds the scan found an IntersectionObserver in 66, a `visibilitychange` listener in 59, a capped device pixel ratio or pixel budget in 65, a `prefers-reduced-motion` check in 65 and a context-loss handler in 21. Only `react-bits:src/ts-tailwind/Backgrounds/EvilEye/EvilEye.tsx` has neither an observer nor a tab listener.
- Many components add a `paused` prop (51 files), for example `react-bits:src/ts-tailwind/Backgrounds/Plasma/Plasma.tsx` (with `quality` and `dpr`), `react-bits:src/ts-tailwind/Backgrounds/AeroShards/AeroShards.tsx` and `react-bits:src/ts-tailwind/Backgrounds/ShapeWaves/ShapeWaves.tsx` (WebGPU, `onError`).
- Failure without WebGL is usually silent: the component renders nothing where a canvas should be, so keep a designed static layer underneath.
- Size matters. Several files are very large (`react-bits:src/ts-tailwind/Components/GlassSurface/GlassSurface.tsx` is over 4,000 lines and repaints the DOM behind it into a WebGL2 canvas; AeroShards over 2,000), and you own the code you install.
- Upstream's own advice (`react-bits:src/docs/Introduction.jsx`): two or three animated components per page, lighter versions or static images on small screens, test on real devices. The docs site gates previews with `react-bits:src/hooks/usePreviewMediaAllowed.js` and `react-bits:src/utils/renderGate.js`.
- 15 files default to remote placeholder images (Unsplash, picsum or pravatar), for example CircularGallery, DomeGallery and MorphSlider. Replace them and size real images.
- Budgeting and fallbacks: `knowledge/implementation-recipes/react-bits-heavy-background-budget.md`.

## Accessibility observations

- Reduced motion: 230 of 242 TS + Tailwind files reference it (a media query in script or CSS, `useReducedMotion` or Tailwind `motion-reduce:`). The twelve that do not: GradualBlur, PixelTrail, Ribbons, ColorBends, EvilEye, BorderGlow, BubbleMenu, CurvedInput, DomeGallery, LineSidebar, OptionWheel and StaggeredMenu. What "reduced" means differs (still frame, no drift, no intro), so check the one you use.
- All 51 Micro components set ARIA attributes and 40 handle keyboard events. Elsewhere it is uneven, so test focus order and keys yourself.
- Text splitters now usually keep a readable copy: BlurText and ScrollFloat render `sr-only` text, ScrollReveal sets `aria-label`, and SplitText uses GSAP's SplitText, whose `aria` option defaults to adding an `aria-label` and hiding the split nodes (`gsap:src/SplitText.js`). A label on a generic element may be ignored by some screen readers, so test with one.
- 58 of 69 backgrounds mark something `aria-hidden`; wrap decorative canvases yourself for the rest.
- TargetCursor hides the native cursor on the whole page by default. ReflectiveCard uses the camera only when `webcam` is set, and GridScan only when `enableWebcam` is set.
- Several effects flicker or glitch by design (GlitchText, LetterGlitch, FaultyTerminal, Noise); check them against flashing-content guidance before using them near reading text.

## Pitfalls

1. **Variants are not perfect twins.** The JS + Tailwind StaggeredMenu still has stray import-like text inside an embedded CSS rule that corrupts the panel's `position` declaration (`react-bits:src/tailwind/Components/StaggeredMenu/StaggeredMenu.jsx`). Check the exact variant.
2. **"Tailwind variant" can still need extra CSS.** 21 of the TS + Tailwind files embed a `<style>` block.
3. **Content and assets are baked in as defaults.** StaggeredMenu defaults to the upstream repository's logo path (`react-bits:src/ts-tailwind/Components/StaggeredMenu/StaggeredMenu.tsx`); TextPressure fetches a Google-hosted font by default (`react-bits:src/ts-tailwind/TextAnimations/TextPressure/TextPressure.tsx`); image components default to remote photos.
4. **Entrance wrappers hide content until script runs.** AnimatedContent renders with an `invisible` class until its effect runs (`react-bits:src/ts-tailwind/Animations/AnimatedContent/AnimatedContent.tsx`). Do not wrap the LCP element in it.
5. **Heavy, general-purpose wrappers.** GlassSurface and the other large rebuilds are effectively small rendering engines; read them before adding a second one to a page.

## Licence and reuse

`react-bits:LICENSE.md` is a custom text, "MIT + Commons Clause", copyright David Haz. It changed with the sound library and tools. In paraphrase:

- You may use, copy, modify, merge, publish and distribute the software as part of an application, website or product, commercial ones included, keeping the copyright and permission notice with copies.
- You may not sell, sublicense or redistribute the components themselves, whether alone, in a bundle or as a port. The same now applies to the React Bits tools (Background Studio, Texture Lab, Shape Magic, Center Stage, Sound Lab and later ones) and to the sounds in the sound library, including offering a tool or a substantially similar copy as a hosted service.
- What you make with the tools is yours to use (exported code, images, video, audio, in any application, website or product, paid or not), but you may not sell or redistribute an export on its own, individually or as the product itself, for example as a sound, texture, background or template pack.

Design Sensei therefore describes and cites React Bits and never copies or republishes its components, tool code or sounds. This is not legal advice; see `knowledge/implementation-recipes/react-bits-license-safe-usage.md`.

## Related

- Catalog of 100 components: `knowledge/components/react-bits-catalog.md`.
- Recipes: `knowledge/implementation-recipes/react-bits-choose-variant-and-install.md`, `knowledge/implementation-recipes/react-bits-heavy-background-budget.md`, `knowledge/implementation-recipes/react-bits-license-safe-usage.md`.
