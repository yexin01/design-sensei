# Knowledge base

Project-authored notes about design styles, upstream libraries and implementation recipes. Original writing; upstream code is described and cited by path (`` `source-id:path` ``), never copied beyond short quotations from permissively licensed sources.

| Folder | Contents |
| --- | --- |
| [design-styles/](design-styles/README.md) | 40 style notes: characteristics, fit, typography, colour, motion, mistakes, how to build |
| [design-intelligence/](design-intelligence/) | design skill sources (Taste Skill, DESIGN.md, Impeccable, Hallmark and others), the anti-slop guides, design tokens and `DESIGN.md`, the Opus videos prompt collection |
| [components/](components/) | component libraries and 3D tooling: what they are, how they are consumed, pitfalls, and how to choose a UI stack |
| [shaders/](shaders/) | liquid metal and glass, shader gradients, GLSL and TSL basics, postprocessing, WebGPU readiness |
| [animations/](animations/) | GSAP, Motion, Lenis, scroll storytelling, motion principles, view transitions and other native motion |
| [website-references/](website-references/) | reference-only sites: what is known, terms stance |
| [implementation-recipes/](implementation-recipes/) | step-by-step recipes with original code and verification checklists |
| [pattern-index/](pattern-index/README.md) | generated, browsable views of the pattern catalog |

Good places to start (`design-sensei read note:<name>`):

* [anti-slop field guide](design-intelligence/anti-slop-field-guide-2026.md) and [process](design-intelligence/anti-slop-process-2026.md)
* [choosing a UI stack](components/choosing-a-ui-stack-2026.md)
* [WebGPU readiness](shaders/webgpu-readiness-2026.md)
* [the DESIGN.md format](design-intelligence/design-md-format.md), [DTCG tokens](design-intelligence/design-tokens-dtcg.md) and [Tailwind v4 tokens](components/tailwind-v4-tokens.md)
* native platform: [scroll-driven animations](animations/css-scroll-driven-animations.md), [view transitions](animations/view-transitions.md), [enter, exit and anchoring](animations/native-enter-exit-and-anchoring.md)

Every note has front matter (`title`, `kind`, `summary`, `source_ids`, `pattern_ids`, `updated`) validated by `design-sensei catalog validate`, and every cited file path is checked against the pinned upstream commit when the source is downloaded. Search: `design-sensei search "<words>" --scope docs`. Formats: [../docs/contributing.md](../docs/contributing.md).
