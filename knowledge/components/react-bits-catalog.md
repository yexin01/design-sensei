---
title: "React Bits component catalog"
kind: guide
summary: "Table of 100 design-relevant React Bits components (of 242) grouped by role, with render technology (GPU-driven rows flagged), the TS + Tailwind source file, npm imports and the matching catalog pattern."
source_ids: [react-bits]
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
updated: "2026-12-25"
---

# React Bits component catalog

How the library is organised, installed and where it is fragile is in `knowledge/components/react-bits.md`. This guide lists 100 of the 242 components that matter most for building distinctive pages. The licence forbids redistributing the components, so every row points at the upstream file and describes the effect in our own words; no code is reproduced (`knowledge/implementation-recipes/react-bits-license-safe-usage.md`).

## How to read the tables

- **Effect** was written for this project from each component's own source file (props, event handlers, shaders); upstream's description strings were not used as wording. It says what the code does, not how it looks on your machine: none of these rows was checked by rendering the component. Most components were rebuilt during late 2026, so older descriptions elsewhere may not match.
- **Render** is read from the imports and context requests of the file: `WebGL (OGL)`, `WebGL (three)`, `WebGL (R3F)`, `WebGL (raw)` and `WebGPU` rows are GPU-driven and must be budgeted (`knowledge/implementation-recipes/react-bits-heavy-background-budget.md`). `Canvas 2D` and `DOM/CSS` rows do not need a GPU.
- **File** is the TS + Tailwind copy, a single file per component. The same component exists as `react-bits:src/ts-default/` (TS + CSS, with a `.css` file for most), `react-bits:src/content/` (JS + CSS) and `react-bits:src/tailwind/` (JS + Tailwind) under the same `<Category>/<Name>/` path. Props, defaults and live controls are in `<Category>/<Name>Demo.jsx` under `react-bits:src/demo/`.
- **npm imports** come from the import statements of the TS + Tailwind file, React excluded. The TS + CSS twin imports the same packages at this pin, but the variants are maintained by hand, so re-read the imports of the variant you install (`knowledge/implementation-recipes/react-bits-choose-variant-and-install.md`).
- **Pattern** is the catalog pattern that covers the family; an empty cell means no dedicated pattern.

## Backgrounds: shader and WebGL (GPU-driven)

All rows in this section run on the GPU. Treat each as a budgeted resource, see the heavy-background recipe.

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| Aurora | Up to several noise-shaped curtains hung from the top or bottom edge, coloured by your stops and lifted locally where the cursor is; `paused` and `dpr` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Aurora/Aurora.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Balatro | Three colours churned into a pixelated whirl, with an optional CRT look; dragging shoves the pigment around and a click twists it. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Balatro/Balatro.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| DarkVeil | Muted colour wash computed by a tiny fixed-weight neural network in the shader, distorted around the cursor; `quality`, `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/DarkVeil/DarkVeil.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Galaxy | Star layers at several depths coming at the viewer, twinkling and flaring; stars move away from the pointer; clicking can trigger a speed burst. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Galaxy/Galaxy.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| LiquidChrome | Reflective metal sheet with rolling folds; pointer strokes leave wakes computed by a small wave simulation. Recovers from a lost WebGL context. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LiquidChrome/LiquidChrome.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| LightRays | Fan of beams from a chosen edge or corner that can aim at the cursor, leave a shadow around it and pulse on click. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LightRays/LightRays.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| SoftAurora | Two Perlin-noise glow bands tinted by two colours and a cosine palette; the pointer bends them; clicking sends out a ripple of brightness. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/SoftAurora/SoftAurora.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Orb | Noise-distorted luminous ring that wobbles and spins on hover and can lean toward the cursor; `paused` prop. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Orb/Orb.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Grainient | Multi-stop gradient warped by noise under film grain; dragging smears it, clicking twirls it, and drawing stops offscreen. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Grainient/Grainient.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Plasma | Ray-marched twisting volume of light; `quality`, `dpr` and `paused` props, pixel ratio limited to 2, a ceiling on volume pixels, and a still picture under reduced motion. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Plasma/Plasma.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| PatternWaves | Grid of dots, lines or characters shaded as a heaving surface disturbed by the pointer; `paused` prop. | WebGL (OGL) | `react-bits:src/ts-tailwind/Backgrounds/PatternWaves/PatternWaves.tsx` | `ogl` | `react-bits-self-pausing-shader-backgrounds` |
| MicroSlats | Field of tiny pill-shaped bars in perspective, rising and falling in swells and stirred by a fluid simulation; `paused` prop. | WebGL (OGL) | `react-bits:src/ts-tailwind/Backgrounds/MicroSlats/MicroSlats.tsx` | `ogl` | `react-bits-self-pausing-shader-backgrounds` |
| GhostFibers | Twisting bundle of bead-drawn strands with focus blur and bloom; `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GhostFibers/GhostFibers.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| Ferrofluid | Glossy black-liquid look: a simulated sheet bristles into peaks near the cursor and under noise-driven magnet spots. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Ferrofluid/Ferrofluid.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Topography | Perspective terrain traced by elevation lines; the pointer can raise, trace or light it, clicking emits a pulse. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Topography/Topography.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| GradientWaves | Ray-marched swell receding into a tinted haze, with parallax on pointer move; `quality` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GradientWaves/GradientWaves.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| WebThreads | Luminous lines gathered into pinch points; whichever one is closest to the cursor swells. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/WebThreads/WebThreads.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Iridescence | Shifting oil-film colour field that the pointer drags; `paused` prop, honours reduced motion. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Iridescence/Iridescence.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| Threads | Stack of hair-thin noise-driven lines that bulge away from the cursor; `paused` prop. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Threads/Threads.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| GridDistortion | Your image cut into a grid whose cells are shoved by the pointer and ease back into place. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GridDistortion/GridDistortion.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| Ballpit | Lit spheres (200 by default) under simple physics; grab one, throw it or shove the heap with the cursor. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Ballpit/Ballpit.tsx` | none | `react-bits-three-r3f-backgrounds` |
| CRTWarp | Sine-wave colour field shown through a fake tube monitor (curvature, scanlines, mask, afterglow); `fps` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/CRTWarp/CRTWarp.tsx` | none | `react-bits-three-r3f-backgrounds` |
| FloatingLines | Three sets of glowing sine lines that bend to follow the pointer and swirl when clicked. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/FloatingLines/FloatingLines.tsx` | none | `react-bits-three-r3f-backgrounds` |
| GridScan | Perspective wireframe box with a plane of light sweeping through it; fetches face-api.js from a CDN only if you turn the webcam on. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GridScan/GridScan.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Hyperspeed | Perspective highway of streaking tail lamps and headlamps; press and hold to accelerate. Checks reduced motion. | WebGL (three) | `react-bits:src/ts-tailwind/Backgrounds/Hyperspeed/Hyperspeed.tsx` | `three` | `react-bits-three-r3f-backgrounds` |
| LightPillar | Ray-marched vertical column of twisting light; `quality` (low, medium, high) and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LightPillar/LightPillar.tsx` | none | `react-bits-three-r3f-backgrounds` |
| LiquidEther | Real-time fluid solver stirred by the pointer, painted from your palette by velocity; restores after context loss. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LiquidEther/LiquidEther.tsx` | none | `react-bits-three-r3f-backgrounds` |
| PixelBlast | Noise clouds rendered as dithered squares, circles and other stamp shapes, with click ripples; `autoPauseOffscreen` is on by default. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/PixelBlast/PixelBlast.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Beams | Parallel ray-marched ridges catching a lamp that tracks the cursor; `quality`, `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Beams/Beams.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Dither | Noise swells thresholded into a few tones (Bayer matrix, halftone dots, hatching or grain), with a pointer trail. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Dither/Dither.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Silk | Folded-fabric shading with a moving highlight; a click drops a ripple; `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Silk/Silk.tsx` | none | `react-bits-three-r3f-backgrounds` |
| AeroShards | Flock of thick, lit glass slivers flowing in 3D, drawn with WebGPU; `paused`, `dpr` and `onError` props. | WebGPU | `react-bits:src/ts-tailwind/Backgrounds/AeroShards/AeroShards.tsx` | `vgpu` | `react-bits-webgpu-backgrounds` |
| ShapeWaves | WebGPU lattice of small shapes whose size follows moving noise, optionally masked by a word; `onError` prop. | WebGPU | `react-bits:src/ts-tailwind/Backgrounds/ShapeWaves/ShapeWaves.tsx` | `vgpu` | `react-bits-webgpu-backgrounds` |

## Backgrounds: texture and tile effects

DotGrid and LetterGlitch moved from canvas 2D to WebGL2 and are GPU-driven now; only GridMotion is pure DOM.

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| DotGrid | Dot matrix on spring physics: passing the cursor knocks dots about and a click sends out a shock ring. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/DotGrid/DotGrid.tsx` | none | `react-bits-canvas-grid-backgrounds` |
| LetterGlitch | Monospace character grid that keeps swapping glyphs and colours, brighter around the cursor. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LetterGlitch/LetterGlitch.tsx` | none | `react-bits-canvas-grid-backgrounds` |
| GridMotion | Angled rows of your tiles (images, words or JSX) creeping in opposite directions and reacting to the pointer; stops offscreen and checks reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/Backgrounds/GridMotion/GridMotion.tsx` | none | `react-bits-canvas-grid-backgrounds` |

## Text animations

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| SplitText | Breaks the `text` string into letters or words and tweens them in, by default when it enters the viewport. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/SplitText/SplitText.tsx` | `@gsap/react`, `gsap` | `react-bits-gsap-text-reveals` |
| ScrollReveal | Scroll position drives each word from dim, tilted and blurred to sharp. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrollReveal/ScrollReveal.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| ScrollFloat | Scroll position pulls each letter up into its place. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrollFloat/ScrollFloat.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| Shuffle | Each letter rolls through random characters before landing, triggered by scroll or hover. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/Shuffle/Shuffle.tsx` | `@gsap/react`, `gsap` | `react-bits-gsap-text-reveals` |
| TextType | Types and deletes a list of strings behind a blinking cursor, with configurable speeds and optional typos. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/TextType/TextType.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| ScrambledText | Characters within a radius of the cursor churn through random symbols, then settle. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrambledText/ScrambledText.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| BlurText | Words or letters sharpen out of a blur when seen, with an `sr-only` copy of the string. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/BlurText/BlurText.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| DecryptedText | Placeholder characters are replaced step by step by the real string, on view, hover or click. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/DecryptedText/DecryptedText.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| ShinyText | Band of highlight passing across the lettering, optionally steered by the pointer. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ShinyText/ShinyText.tsx` | none | `react-bits-lightweight-text-effects` |
| GradientText | Moving colour gradient clipped to the letters; no `paused` prop, but it holds still under reduced motion and can pause on hover. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/GradientText/GradientText.tsx` | none | `react-bits-lightweight-text-effects` |
| CountUp | Rolls a number from one value to another, with separators, decimals, prefix and suffix. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/CountUp/CountUp.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| RotatingText | Swaps one phrase for the next on a timer, piece by piece, using a slide, flip, blur, scale or drop transition. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/RotatingText/RotatingText.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| ScrollVelocity | Endless text ticker that speeds up, skews or reverses with how fast you scroll, and can be dragged. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrollVelocity/ScrollVelocity.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| VariableProximity | Interpolates variable-font axes per letter according to cursor distance. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/VariableProximity/VariableProximity.tsx` | none | `react-bits-lightweight-text-effects` |
| TextPressure | Each glyph widens and thickens as the pointer nears; loads Roboto Flex from Google Fonts unless you pass `fontUrl`. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/TextPressure/TextPressure.tsx` | none | `react-bits-lightweight-text-effects` |
| GlitchText | Offset colour-fringed clones of the word jitter in slices; `trigger` picks always, hover or click, and reduced motion is checked. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/GlitchText/GlitchText.tsx` | none | `react-bits-lightweight-text-effects` |
| ASCIIText | Renders a word as animated character art with a waving surface that turns toward the cursor. | WebGL (raw) | `react-bits:src/ts-tailwind/TextAnimations/ASCIIText/ASCIIText.tsx` | none |  |
| WarpText | Shader that bends lettering under the cursor like a lens, with colour fringing and click ripples. | WebGL (OGL) | `react-bits:src/ts-tailwind/TextAnimations/WarpText/WarpText.tsx` | `ogl` |  |

## Animations: cursor and pointer effects

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| TargetCursor | Four bracket corners replace the cursor (the native one is hidden by default) and clamp around matching elements. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/TargetCursor/TargetCursor.tsx` | none | `react-bits-target-cursor` |
| Crosshair | Full-width and full-height hairlines that follow the pointer, can print X/Y readouts and frame matching controls. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/Crosshair/Crosshair.tsx` | none | `react-bits-target-cursor` |
| GlowCursor | Luminous ribbon that lags behind the pointer and dies away. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/GlowCursor/GlowCursor.tsx` | none | `react-bits-webgl-cursor-trails` |
| SplashCursor | Coloured dye in a fluid solver, injected by pointer movement, plus a burst when clicked. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/SplashCursor/SplashCursor.tsx` | none | `react-bits-webgl-cursor-trails` |
| GhostCursor | Wispy bloom-lit smoke that trails the pointer and fades when it rests. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/GhostCursor/GhostCursor.tsx` | none | `react-bits-webgl-cursor-trails` |
| BlobCursor | Soft 3D metaball following the pointer (chrome by default, also jelly, pearl or ink) that stretches, drips and splashes. | WebGL (three) | `react-bits:src/ts-tailwind/Animations/BlobCursor/BlobCursor.tsx` | `three` | `react-bits-webgl-cursor-trails` |
| ImageTrail | Drops your pictures along the cursor path, each one disappearing after a set lifetime. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/ImageTrail/ImageTrail.tsx` | `gsap` |  |
| ClickSpark | Short radial sparks drawn where you click inside the wrapper. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/ClickSpark/ClickSpark.tsx` | none |  |
| Magnet | Pulls its child toward a nearby pointer and lets it spring home. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/Magnet/Magnet.tsx` | none |  |
| GlareHover | Sweeping reflection over a box on hover or focus, tracking the pointer if you ask it to. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/GlareHover/GlareHover.tsx` | none | `react-bits-pointer-lit-cards` |
| StarBorder | One or more glowing comets circling the edge of a button, pill or card. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/StarBorder/StarBorder.tsx` | none |  |
| ElectricBorder | Jittering lightning-like filaments around the edge of an element. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/ElectricBorder/ElectricBorder.tsx` | none |  |
| Noise | Grain layer with optional dust, scratches and scanlines; `fps` prop, checks reduced motion. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/Noise/Noise.tsx` | none |  |
| LogoLoop | Endless strip of logos that can slow on hover and be dragged; checks reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/LogoLoop/LogoLoop.tsx` | none |  |

## Animations: scroll and reveal

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| AnimatedContent | Wrapper that brings its children in as they are scrolled to, by sliding, blurring, tilting, wiping or staggering. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/AnimatedContent/AnimatedContent.tsx` | `gsap` | `react-bits-scroll-driven-components` |
| FadeContent | Wrapper that fades children in, optionally through blur, grayscale, grain or pixelation. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/FadeContent/FadeContent.tsx` | `gsap` | `react-bits-scroll-driven-components` |
| ScrollExpand | Inset image or video that widens to fill the screen as the page scrolls. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/ScrollExpand/ScrollExpand.tsx` | none | `react-bits-scroll-driven-components` |
| GradualBlur | Stack of backdrop-filter strips that blurs content more the nearer it is to an edge; does not query reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/GradualBlur/GradualBlur.tsx` | none | `react-bits-scroll-driven-components` |
| MetallicPaint | Turns a logo image or a word into flowing polished metal. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/MetallicPaint/MetallicPaint.tsx` | none |  |
| LaserFlow | Vertical laser that strikes a surface and spills light and fog along it. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/LaserFlow/LaserFlow.tsx` | none |  |

## Components: navigation

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| PillNav | Row of capsule links with a hover fill and an active marker; accepts your router link through `linkComponent`. | DOM/CSS | `react-bits:src/ts-tailwind/Components/PillNav/PillNav.tsx` | none | `react-bits-animated-navigation-menus` |
| StaggeredMenu | Off-canvas panel preceded by coloured sheets, entries arriving one after another; its default logo points at a file in the upstream repository. | DOM/CSS | `react-bits:src/ts-tailwind/Components/StaggeredMenu/StaggeredMenu.tsx` | `gsap` | `react-bits-animated-navigation-menus` |
| BubbleMenu | Round toggle that pops out a cluster of pill-shaped links; does not query reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/Components/BubbleMenu/BubbleMenu.tsx` | `gsap` | `react-bits-animated-navigation-menus` |
| CardNav | Header bar that unfolds to reveal grouped link cards, on click or hover. | DOM/CSS | `react-bits:src/ts-tailwind/Components/CardNav/CardNav.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-animated-navigation-menus` |
| FlowingMenu | Tall list where a coloured band with a ticker slides to whichever row the pointer is over. | DOM/CSS | `react-bits:src/ts-tailwind/Components/FlowingMenu/FlowingMenu.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-animated-navigation-menus` |
| GooeyNav | The highlight behind the active item melts and reforms at the new one with particle blobs. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/GooeyNav/GooeyNav.tsx` | none | `react-bits-animated-navigation-menus` |
| Dock | Icon bar whose items grow near the pointer, with badges, context menus, keyboard handling and a reduced-motion check. | DOM/CSS | `react-bits:src/ts-tailwind/Components/Dock/Dock.tsx` | none | `react-bits-animated-navigation-menus` |

## Components: cards, grids, galleries and glass

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| MagicBento | Uneven tile grid built from your `items`, with cursor spotlight, lit borders, particles, tilt and a ripple on click. | DOM/CSS + Canvas 2D | `react-bits:src/ts-tailwind/Components/MagicBento/MagicBento.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-bento-and-card-grids` |
| ChromaGrid | Desaturated cards that regain colour inside a circle following the pointer. | DOM/CSS | `react-bits:src/ts-tailwind/Components/ChromaGrid/ChromaGrid.tsx` | none | `react-bits-bento-and-card-grids` |
| Masonry | Column layout that animates items to their places, with drag reordering and an enlarged view. | DOM/CSS | `react-bits:src/ts-tailwind/Components/Masonry/Masonry.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-bento-and-card-grids` |
| SpotlightCard | Surface and rim lit at the cursor (circle or beam), able to respond before the pointer arrives (`proximity`). | DOM/CSS | `react-bits:src/ts-tailwind/Components/SpotlightCard/SpotlightCard.tsx` | none | `react-bits-pointer-lit-cards` |
| TiltedCard | Card that leans with the pointer, with glare, layered parallax and an optional back face. | DOM/CSS | `react-bits:src/ts-tailwind/Components/TiltedCard/TiltedCard.tsx` | none | `react-bits-pointer-lit-cards` |
| BorderGlow | Coloured rim light that brightens on the side nearest the cursor; does not query reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/Components/BorderGlow/BorderGlow.tsx` | none | `react-bits-pointer-lit-cards` |
| CircularGallery | Arched strip of pictures moved by drag, wheel or keys; clicking opens one large. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/CircularGallery/CircularGallery.tsx` | none | `react-bits-3d-image-galleries` |
| DomeGallery | Pictures tiled inside a CSS 3D sphere that you spin by dragging; does not query reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/Components/DomeGallery/DomeGallery.tsx` | `@use-gesture/react` | `react-bits-3d-image-galleries` |
| InfiniteMenu | Globe of round or square thumbnails that you rotate and that settles on the closest one. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/InfiniteMenu/InfiniteMenu.tsx` | none | `react-bits-3d-image-galleries` |
| ScrollStack | Each card catches under the previous one as you scroll; no Lenis import. | DOM/CSS | `react-bits:src/ts-tailwind/Components/ScrollStack/ScrollStack.tsx` | none | `react-bits-scroll-driven-components` |
| GlassSurface | Refracting pane that redraws the page behind it onto a canvas and bends it, falling back to CSS backdrop blur; very large file. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/GlassSurface/GlassSurface.tsx` | none | `react-bits-glass-surfaces` |
| FluidGlass | Glass lens that trails the pointer (or can be dragged) over your text, image or video, rendered with WebGL2. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/FluidGlass/FluidGlass.tsx` | none | `react-bits-glass-surfaces` |
| SpecularButton | Frosted button with a highlight along its edge that turns toward the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/SpecularButton/SpecularButton.tsx` | none | `react-bits-glass-surfaces` |

## Micro-interactions

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| HoldButton | Confirms only after a sustained press; a wavy fill sweeps across and drains if you let go early. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/HoldButton/HoldButton.tsx` | none | `react-bits-micro-spring-controls` |
| SlideCommit | Drag the knob to the end to run `onConfirm`, with pending, success and error states. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/SlideCommit/SlideCommit.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` | `react-bits-micro-spring-controls` |
| SquishSwitch | Toggle whose knob deforms as it travels, with `role="switch"`. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/SquishSwitch/SquishSwitch.tsx` | `motion` | `react-bits-micro-spring-controls` |
| CodeSlots | Segmented verification-code field accepting paste and `one-time-code` autofill. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/CodeSlots/CodeSlots.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` | `react-bits-micro-spring-controls` |
| PromptBar | Message box for an assistant UI with menus for models and commands, plus attach and dictate buttons. | WebGL (raw) | `react-bits:src/ts-tailwind/Micro/PromptBar/PromptBar.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` |  |
| SwipeToast | Notification with a countdown strip that you can flick downward to close. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/SwipeToast/SwipeToast.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` |  |


## Choosing quickly

| Need | Start with | Cost and caveat |
|---|---|---|
| Calm, dark hero atmosphere | Aurora, SoftAurora, Silk, GradientWaves, Grainient | GPU; keep a static gradient underneath for missing WebGL |
| Texture without a shader | GridMotion, Noise overlay | DOM and canvas; cheap |
| Pointer-reactive backdrop | PatternWaves, MicroSlats, Ferrofluid, Threads, Iridescence | GPU; PatternWaves, MicroSlats, Threads and Iridescence expose `paused` |
| One-off spectacle | LiquidEther, Hyperspeed, AeroShards, GridScan | large shaders or simulations; use once per page |
| Headline reveal | SplitText, BlurText, ScrollReveal, ShinyText, GradientText | DOM; each reads reduced motion, still test it |
| Hacker or glitch type | DecryptedText, ScrambledText, GlitchText, LetterGlitch | check flicker against flashing guidance |
| Cursor personality | TargetCursor, Crosshair (DOM or canvas), GlowCursor, BlobCursor (GPU) | pick one; gate on a fine pointer; TargetCursor hides the native cursor by default |
| Section entrance | AnimatedContent, FadeContent | hides content until JS runs; keep it off the LCP element |
| Navigation | PillNav, StaggeredMenu, CardNav, FlowingMenu, Dock | test keyboard, Escape and focus return; StaggeredMenu has no reduced-motion check |
| Feature grid | MagicBento, ChromaGrid, Masonry, SpotlightCard | pass your own `items` or content |
| Image showcase | CircularGallery, DomeGallery, InfiniteMenu | placeholders are remote images; DomeGallery ignores reduced motion |
| Glass look | GlassSurface, SpecularButton, FluidGlass | all WebGL2 now; measure before using more than one |
| Form and status micro-interactions | HoldButton, SlideCommit, SquishSwitch, CodeSlots | DOM; all 51 Micro components set ARIA and reduced-motion handling |

## Not in the tables

Remaining components, by folder name (all exist in the four variants):

- Backgrounds: AcidSquares, Antigravity, ColorBends, DotField, EvilEye, FaultyTerminal, FluxLines, GradientASCII, GradientBlinds, Heatwave, HoloMosaic, LightTunnel, Lightfall, Lightning, LineSpiral, LineWaves, MagicRings, MagnetLines, MoltenMetal, NeonGlyphs, ParticleRays, Particles, PixelSnow, PlasmaWave, Prism, PrismaticBurst, Radar, RippleGrid, Scanner, ShapeGrid, SideRays, SlicedWaves, Waves.
- TextAnimations: CircularText, CurvedLoop, DepthText, EchoText, FallingText, FoldText, FuzzyText, MaskedHeading, NeonText, ParticleText, SplitFlapText, StrokeText, TechText, TextCursor, TextLoop, TrueFocus.
- Animations: CrystalizedBall, Cubes, CursorGrid, DitherVeil, ElasticMesh, ElectricLogo, HalftoneReveal, MetaBalls, NeonLogo, OrbitImages, PixelSwap, PixelTrail, PixelTransition, Ribbons, RippleDistortion, ShapeBlur, StickerPeel, Strands, SwarmCursor.
- Components: AccordionGallery, AnimatedList, BounceCards, CardSwap, Carousel, CircularCarousel, Counter, CurvedInput, DecayCard, DepthCarousel, DriftWall, ElasticSlider, FlexCarousel, FlyingPosters, Folder, GlassIcons, HoloCard, InfiniteSpiral, Lanyard, LineSidebar, LiquidDrag, ModelViewer, MorphSlider, OptionWheel, PixelCard, ProfileCard, ReflectiveCard, Stack, Stepper.
- Micro: ActivityRibbon, AgentGate, AgentRelay, BellToggle, BranchedMenu, CallChip, ChapterRail, CometDial, ContextMeter, DodgeField, FlipCard, FlyingButton, FocusLens, FoldSend, FolderFloat, FuseButton, GhostComplete, GlideSelect, JellyRadio, KeyReveal, LatticeLoader, MentionDeck, PaperCrumple, PeekRating, PinCluster, PulseHeart, RefineFrame, RewriteDiff, RubberSegment, ScrubField, Shredder, SignalOrb, SlingButton, SloshGauge, SourceStack, SpringCheck, StatusMark, SwipeRow, TearTicket, ThoughtLine, TimeWheel, TrimRange, VoicePill, WakeSlider, WarmTooltip.

Notable among them: Lanyard, ModelViewer, HoloCard, Stack and BounceCards (card piles), PaperCrumple and Shredder (heavier Micro pieces).
