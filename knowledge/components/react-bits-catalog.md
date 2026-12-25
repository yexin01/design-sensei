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
updated: "2026-12-24"
---

# React Bits component catalog

How the library is organised, installed and where it is fragile is in `knowledge/components/react-bits.md`. This guide lists 100 of the 242 components that matter most for building distinctive pages. The licence forbids redistributing the components, so every row points at the upstream file and describes the effect in our own words; no code is reproduced (`knowledge/implementation-recipes/react-bits-license-safe-usage.md`).

## How to read the tables

- **Effect** is paraphrased from the metadata in `react-bits:src/constants/Information.js` and checked against the source where a prop, dependency or behaviour is named. Most components were rebuilt during late 2026, so older descriptions elsewhere may not match.
- **Render** is read from the imports and context requests of the file: `WebGL (OGL)`, `WebGL (three)`, `WebGL (R3F)`, `WebGL (raw)` and `WebGPU` rows are GPU-driven and must be budgeted (`knowledge/implementation-recipes/react-bits-heavy-background-budget.md`). `Canvas 2D` and `DOM/CSS` rows do not need a GPU.
- **File** is the TS + Tailwind copy, a single file per component. The same component exists as `react-bits:src/ts-default/` (TS + CSS, with a `.css` file for most), `react-bits:src/content/` (JS + CSS) and `react-bits:src/tailwind/` (JS + Tailwind) under the same `<Category>/<Name>/` path. Props, defaults and live controls are in `<Category>/<Name>Demo.jsx` under `react-bits:src/demo/`.
- **npm imports** come from the import statements of the TS + Tailwind file, React excluded. The TS + CSS twin imports the same packages at this pin, but the variants are maintained by hand, so re-read the imports of the variant you install (`knowledge/implementation-recipes/react-bits-choose-variant-and-install.md`).
- **Pattern** is the catalog pattern that covers the family; an empty cell means no dedicated pattern.

## Backgrounds: shader and WebGL (GPU-driven)

All rows in this section run on the GPU. Treat each as a budgeted resource, see the heavy-background recipe.

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| Aurora | Soft aurora ribbons from colour stops that drift toward the pointer; `paused` and `dpr` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Aurora/Aurora.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Balatro | Swirling paint-like shader in the style of a card game, pointer and click reactive. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Balatro/Balatro.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| DarkVeil | Dim drifting veil of light that bends around the pointer; `quality`, `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/DarkVeil/DarkVeil.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Galaxy | Flight through a twinkling starfield with warp jumps and pointer repulsion. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Galaxy/Galaxy.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| LiquidChrome | Flowing ribbons of liquid chrome that ripple under the pointer; handles context loss. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LiquidChrome/LiquidChrome.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| LightRays | Volumetric rays from any edge; the pointer steers the beam. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LightRays/LightRays.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| SoftAurora | Gentler borealis built from 3D noise and cosine gradient palettes. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/SoftAurora/SoftAurora.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Orb | Glowing swirling ring that reacts to the pointer; `paused` prop. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Orb/Orb.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Grainient | Grainy gradient flow that the pointer can stir; pauses offscreen. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Grainient/Grainient.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Plasma | Folds of satin light; `quality`, `dpr` and `paused` props, caps pixel ratio and volume, holds still under reduced motion. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Plasma/Plasma.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| PatternWaves | Lit halftone surface of dots, lines or glyphs moving like cloth, `paused` prop. | WebGL (OGL) | `react-bits:src/ts-tailwind/Backgrounds/PatternWaves/PatternWaves.tsx` | `ogl` | `react-bits-self-pausing-shader-backgrounds` |
| MicroSlats | Wall of small slats that becomes a rolling sea in perspective, `paused` prop. | WebGL (OGL) | `react-bits:src/ts-tailwind/Backgrounds/MicroSlats/MicroSlats.tsx` | `ogl` | `react-bits-self-pausing-shader-backgrounds` |
| GhostFibers | Ribbons of fine glowing fibres with depth of field, `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GhostFibers/GhostFibers.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| Ferrofluid | Magnetic-fluid surface with spikes that rise toward the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Ferrofluid/Ferrofluid.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Topography | 3D landscape drawn as glowing contour lines that lifts under the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Topography/Topography.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| GradientWaves | Lit satin waves rolling from a hazy horizon; `quality` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GradientWaves/GradientWaves.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| WebThreads | Glowing threads woven through pinch points that light up under the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/WebThreads/WebThreads.tsx` | none | `react-bits-ogl-shader-backgrounds` |
| Iridescence | Iridescent liquid surface you can stir, `paused` prop, reduced-motion aware. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Iridescence/Iridescence.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| Threads | Fine flowing threads that part around the pointer, `paused` prop. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Threads/Threads.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| GridDistortion | Image that breaks into grid blocks under the pointer and settles back. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GridDistortion/GridDistortion.tsx` | none | `react-bits-self-pausing-shader-backgrounds` |
| Ballpit | Soft-lit pit of physics balls you can grab, throw and scatter. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Ballpit/Ballpit.tsx` | none | `react-bits-three-r3f-backgrounds` |
| CRTWarp | Blocky plasma on a curved CRT with scanlines and a phosphor mask; `fps` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/CRTWarp/CRTWarp.tsx` | none | `react-bits-three-r3f-backgrounds` |
| FloatingLines | Ribbons of glowing lines that drift in waves and curl when clicked. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/FloatingLines/FloatingLines.tsx` | none | `react-bits-three-r3f-backgrounds` |
| GridScan | 3D grid room swept by a scanning light; loads face-api.js from a CDN only when the webcam is enabled. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/GridScan/GridScan.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Hyperspeed | Night highway of light trails that speeds up while held; reduced-motion aware. | WebGL (three) | `react-bits:src/ts-tailwind/Backgrounds/Hyperspeed/Hyperspeed.tsx` | `three` | `react-bits-three-r3f-backgrounds` |
| LightPillar | Swirling pillar of light with `quality` (low, medium, high) and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LightPillar/LightPillar.tsx` | none | `react-bits-three-r3f-backgrounds` |
| LiquidEther | Pointer-driven fluid simulation coloured by flow speed; handles context loss. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LiquidEther/LiquidEther.tsx` | none | `react-bits-three-r3f-backgrounds` |
| PixelBlast | Dithered pixel clouds with ripples and shapes; pauses offscreen by default (`autoPauseOffscreen`). | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/PixelBlast/PixelBlast.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Beams | Glossy ribbons lit by a light that follows the pointer; `quality`, `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Beams/Beams.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Dither | Retro dithered waves with Bayer, halftone, line and noise patterns. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Dither/Dither.tsx` | none | `react-bits-three-r3f-backgrounds` |
| Silk | Satin folds with glossy highlights that ripple on click; `dpr` and `paused` props. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/Silk/Silk.tsx` | none | `react-bits-three-r3f-backgrounds` |
| AeroShards | WebGPU streams of thick glass shards with depth; `paused`, `dpr` and `onError` props. | WebGPU | `react-bits:src/ts-tailwind/Backgrounds/AeroShards/AeroShards.tsx` | `vgpu` | `react-bits-webgpu-backgrounds` |
| ShapeWaves | WebGPU field of triangles, circles or squares swelling along waves, optional text cutout, `onError`. | WebGPU | `react-bits:src/ts-tailwind/Backgrounds/ShapeWaves/ShapeWaves.tsx` | `vgpu` | `react-bits-webgpu-backgrounds` |

## Backgrounds: texture and tile effects

DotGrid and LetterGlitch moved from canvas 2D to WebGL2 and are GPU-driven now; only GridMotion is pure DOM.

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| DotGrid | Springy dot grid the pointer flicks and drags, with click shockwaves. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/DotGrid/DotGrid.tsx` | none | `react-bits-canvas-grid-backgrounds` |
| LetterGlitch | Calm field of letters that flicker and scramble, stirred by the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Backgrounds/LetterGlitch/LetterGlitch.tsx` | none | `react-bits-canvas-grid-backgrounds` |
| GridMotion | Tilted wall of drifting tiles for images, words or JSX; pauses offscreen, reduced-motion aware. | DOM/CSS | `react-bits:src/ts-tailwind/Backgrounds/GridMotion/GridMotion.tsx` | none | `react-bits-canvas-grid-backgrounds` |

## Text animations

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| SplitText | Splits text into characters or words and reveals them once in view; `text` is a string. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/SplitText/SplitText.tsx` | `@gsap/react`, `gsap` | `react-bits-gsap-text-reveals` |
| ScrollReveal | Words fade and unblur while the block scrolls into view, driven by scroll. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrollReveal/ScrollReveal.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| ScrollFloat | Letters float up with parallax as you scroll. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrollFloat/ScrollFloat.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| Shuffle | Characters shuffle before settling, scroll-triggered. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/Shuffle/Shuffle.tsx` | `@gsap/react`, `gsap` | `react-bits-gsap-text-reveals` |
| TextType | Typewriter effect with a caret and adjustable cadence. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/TextType/TextType.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| ScrambledText | Letters near the pointer scramble and resolve back. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrambledText/ScrambledText.tsx` | `gsap` | `react-bits-gsap-text-reveals` |
| BlurText | Text resolves from blur once in view; keeps an `sr-only` copy. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/BlurText/BlurText.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| DecryptedText | Random glyphs resolve into the real text. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/DecryptedText/DecryptedText.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| ShinyText | Sheen sweeping across text, soft band to chrome-like reflection. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ShinyText/ShinyText.tsx` | none | `react-bits-lightweight-text-effects` |
| GradientText | Animated gradient fill (sliding, mesh or conic) with `paused` support. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/GradientText/GradientText.tsx` | none | `react-bits-lightweight-text-effects` |
| CountUp | Animated number counter with formatting and decimals. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/CountUp/CountUp.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| RotatingText | Cycles through phrases with 3D flip transitions. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/RotatingText/RotatingText.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| ScrollVelocity | Marquee whose speed and distortion follow scroll velocity. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/ScrollVelocity/ScrollVelocity.tsx` | `motion` | `react-bits-lightweight-text-effects` |
| VariableProximity | Letter weight changes with pointer distance (variable font). | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/VariableProximity/VariableProximity.tsx` | none | `react-bits-lightweight-text-effects` |
| TextPressure | Variable-font letters stretch near the pointer; fetches a Google font by default. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/TextPressure/TextPressure.tsx` | none | `react-bits-lightweight-text-effects` |
| GlitchText | Sliced RGB glitch over a copy of the text; `trigger` always, hover or click; still under reduced motion. | DOM/CSS | `react-bits:src/ts-tailwind/TextAnimations/GlitchText/GlitchText.tsx` | none | `react-bits-lightweight-text-effects` |
| ASCIIText | Waving text drawn in ASCII glyphs that tilts toward the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/TextAnimations/ASCIIText/ASCIIText.tsx` | none |  |
| WarpText | WebGL warp that bends and refracts text around the pointer. | WebGL (OGL) | `react-bits:src/ts-tailwind/TextAnimations/WarpText/WarpText.tsx` | `ogl` |  |

## Animations: cursor and pointer effects

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| TargetCursor | Corner brackets that snap around targets; hides the native cursor by default. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/TargetCursor/TargetCursor.tsx` | none | `react-bits-target-cursor` |
| Crosshair | Crosshair with live coordinates that locks onto links and buttons and measures them. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/Crosshair/Crosshair.tsx` | none | `react-bits-target-cursor` |
| GlowCursor | Light trail that pours from the pointer and fades. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/GlowCursor/GlowCursor.tsx` | none | `react-bits-webgl-cursor-trails` |
| SplashCursor | Fluid ink simulation that trails the pointer and bursts on click. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/SplashCursor/SplashCursor.tsx` | none | `react-bits-webgl-cursor-trails` |
| GhostCursor | Smoky ghost that floats after the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/GhostCursor/GhostCursor.tsx` | none | `react-bits-webgl-cursor-trails` |
| BlobCursor | Liquid-metal blob that stretches and splits into droplets. | WebGL (three) | `react-bits:src/ts-tailwind/Animations/BlobCursor/BlobCursor.tsx` | `three` | `react-bits-webgl-cursor-trails` |
| ImageTrail | Trail of images following the pointer, several variants. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/ImageTrail/ImageTrail.tsx` | `gsap` |  |
| ClickSpark | Burst of sparks at each click. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/ClickSpark/ClickSpark.tsx` | none |  |
| Magnet | Elements ease toward the pointer and spring back. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/Magnet/Magnet.tsx` | none |  |
| GlareHover | Glare streak across any element following pointer direction. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/GlareHover/GlareHover.tsx` | none | `react-bits-pointer-lit-cards` |
| StarBorder | A star travelling the outline of a button, pill or card. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/StarBorder/StarBorder.tsx` | none |  |
| ElectricBorder | Crackling electric strands around any element. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/ElectricBorder/ElectricBorder.tsx` | none |  |
| Noise | Film-grain overlay with dust, scratches and scanlines; `fps` prop, reduced-motion aware. | Canvas 2D | `react-bits:src/ts-tailwind/Animations/Noise/Noise.tsx` | none |  |
| LogoLoop | Seamless logo marquee that pauses on hover, reduced-motion aware. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/LogoLoop/LogoLoop.tsx` | none |  |

## Animations: scroll and reveal

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| AnimatedContent | Wrapper that reveals children on scroll (slide, blur, tilt, wipe, stagger). | DOM/CSS | `react-bits:src/ts-tailwind/Animations/AnimatedContent/AnimatedContent.tsx` | `gsap` | `react-bits-scroll-driven-components` |
| FadeContent | Fade-in wrapper with optional blur, grayscale, grain or pixel treatments. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/FadeContent/FadeContent.tsx` | `gsap` | `react-bits-scroll-driven-components` |
| ScrollExpand | Framed media that grows to full bleed while scrolling. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/ScrollExpand/ScrollExpand.tsx` | none | `react-bits-scroll-driven-components` |
| GradualBlur | Progressive edge blur for headers, footers and carousels; no reduced-motion check. | DOM/CSS | `react-bits:src/ts-tailwind/Animations/GradualBlur/GradualBlur.tsx` | none | `react-bits-scroll-driven-components` |
| MetallicPaint | Liquid-chrome shader over an image or text. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/MetallicPaint/MetallicPaint.tsx` | none |  |
| LaserFlow | Beam of light splashing onto content and pouring over its corners. | WebGL (raw) | `react-bits:src/ts-tailwind/Animations/LaserFlow/LaserFlow.tsx` | none |  |

## Components: navigation

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| PillNav | Pill navigation with a fill on hover and a sliding active dot; `linkComponent` prop for router links. | DOM/CSS | `react-bits:src/ts-tailwind/Components/PillNav/PillNav.tsx` | none | `react-bits-animated-navigation-menus` |
| StaggeredMenu | Layered slide-in menu with staggered items; default logo path points at the upstream repo. | DOM/CSS | `react-bits:src/ts-tailwind/Components/StaggeredMenu/StaggeredMenu.tsx` | `gsap` | `react-bits-animated-navigation-menus` |
| BubbleMenu | Floating toggle that expands into staggered bubble links; no reduced-motion check. | DOM/CSS | `react-bits:src/ts-tailwind/Components/BubbleMenu/BubbleMenu.tsx` | `gsap` | `react-bits-animated-navigation-menus` |
| CardNav | Navigation bar that springs open into a row of link cards. | DOM/CSS | `react-bits:src/ts-tailwind/Components/CardNav/CardNav.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-animated-navigation-menus` |
| FlowingMenu | Full-height menu with a liquid band that glides between rows. | DOM/CSS | `react-bits:src/ts-tailwind/Components/FlowingMenu/FlowingMenu.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-animated-navigation-menus` |
| GooeyNav | Active pill that breaks into goo and flows to the chosen item. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/GooeyNav/GooeyNav.tsx` | none | `react-bits-animated-navigation-menus` |
| Dock | macOS-style dock with magnification, badges and context menu; keyboard and reduced-motion aware. | DOM/CSS | `react-bits:src/ts-tailwind/Components/Dock/Dock.tsx` | none | `react-bits-animated-navigation-menus` |

## Components: cards, grids, galleries and glass

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| MagicBento | Bento grid with spotlight, edge light and click wave; takes `items`. | DOM/CSS + Canvas 2D | `react-bits:src/ts-tailwind/Components/MagicBento/MagicBento.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-bento-and-card-grids` |
| ChromaGrid | Grayscale cards where a spotlight brings colour back. | DOM/CSS | `react-bits:src/ts-tailwind/Components/ChromaGrid/ChromaGrid.tsx` | none | `react-bits-bento-and-card-grids` |
| Masonry | Masonry gallery with spring reflow and lightbox. | DOM/CSS | `react-bits:src/ts-tailwind/Components/Masonry/Masonry.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react` | `react-bits-bento-and-card-grids` |
| SpotlightCard | Card lit by a spotlight that can reach neighbouring cards. | DOM/CSS | `react-bits:src/ts-tailwind/Components/SpotlightCard/SpotlightCard.tsx` | none | `react-bits-pointer-lit-cards` |
| TiltedCard | 3D tilt with glare, shadow, floating layers and a flip side. | DOM/CSS | `react-bits:src/ts-tailwind/Components/TiltedCard/TiltedCard.tsx` | none | `react-bits-pointer-lit-cards` |
| BorderGlow | Mesh-gradient border glow that follows the pointer; no reduced-motion check. | DOM/CSS | `react-bits:src/ts-tailwind/Components/BorderGlow/BorderGlow.tsx` | none | `react-bits-pointer-lit-cards` |
| CircularGallery | Curved gallery you drag, scroll or tab through, cards open full image. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/CircularGallery/CircularGallery.tsx` | none | `react-bits-3d-image-galleries` |
| DomeGallery | Images on a hemisphere you drag around (CSS 3D); no reduced-motion check. | DOM/CSS | `react-bits:src/ts-tailwind/Components/DomeGallery/DomeGallery.tsx` | `@use-gesture/react` | `react-bits-3d-image-galleries` |
| InfiniteMenu | Draggable sphere of image tiles that snaps to the nearest. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/InfiniteMenu/InfiniteMenu.tsx` | none | `react-bits-3d-image-galleries` |
| ScrollStack | Cards pin and stack while scrolling (no Lenis dependency). | DOM/CSS | `react-bits:src/ts-tailwind/Components/ScrollStack/ScrollStack.tsx` | none | `react-bits-scroll-driven-components` |
| GlassSurface | Glass that repaints content behind it into WebGL2, with a backdrop-filter fallback; very large file. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/GlassSurface/GlassSurface.tsx` | none | `react-bits-glass-surfaces` |
| FluidGlass | 3D glass shape that refracts a headline, image or video behind it (raw WebGL2). | WebGL (raw) | `react-bits:src/ts-tailwind/Components/FluidGlass/FluidGlass.tsx` | none | `react-bits-glass-surfaces` |
| SpecularButton | Glass button with a rim highlight that follows the pointer. | WebGL (raw) | `react-bits:src/ts-tailwind/Components/SpecularButton/SpecularButton.tsx` | none | `react-bits-glass-surfaces` |

## Micro-interactions

| Component | Effect | Render | File (TS + Tailwind) | npm imports | Pattern |
|---|---|---|---|---|---|
| HoldButton | Hold-to-confirm button whose fill rises while pressed and snaps back. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/HoldButton/HoldButton.tsx` | none | `react-bits-micro-spring-controls` |
| SlideCommit | Slide-to-confirm handle that shows progress while the action runs. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/SlideCommit/SlideCommit.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` | `react-bits-micro-spring-controls` |
| SquishSwitch | Switch whose thumb stretches with speed. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/SquishSwitch/SquishSwitch.tsx` | `motion` | `react-bits-micro-spring-controls` |
| CodeSlots | One-time-code input with paste and SMS autofill. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/CodeSlots/CodeSlots.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` | `react-bits-micro-spring-controls` |
| PromptBar | Chat composer with sources, commands, model picker, dictation and attachments. | WebGL (raw) | `react-bits:src/ts-tailwind/Micro/PromptBar/PromptBar.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` |  |
| SwipeToast | Toast that swipes down to dismiss and burns a timer fuse. | DOM/CSS | `react-bits:src/ts-tailwind/Micro/SwipeToast/SwipeToast.tsx` | `@hugeicons/core-free-icons`, `@hugeicons/react`, `motion` |  |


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
