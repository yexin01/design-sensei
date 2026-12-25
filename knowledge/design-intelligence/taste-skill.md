---
title: "Taste Skill: 2.6, classic skills, image skills and dials"
kind: guide
summary: "Guide to Leonxlnx's design skills after the 2026 split: the compact taste-skill 2.6 with its local checks and Stop hook, the seven classic style skills with the three dials, and the image-first skills, with limits and how Design Sensei uses them."
source_ids: [taste-skill, taste-skill-classics, imagegen-skills]
pattern_ids: [taste-skill-three-dials, taste-skill-anti-generic-ui-checklist, taste-skill-image-to-code-workflow, taste-skill-redesign-audit-protocol]
updated: "2026-12-24"
---

# Taste Skill

## What changed

Upstream was split in October 2026 into three MIT repositories, and several skills this note used to describe moved or
were removed (`taste-skill:README.md`):

| Repository | Holds now | Pin |
| --- | --- | --- |
| `taste-skill` | `design-taste-frontend` 2.6 and `taste-copywriting` | `bada7b7` |
| `taste-skill-classics` | seven earlier style skills, including the dial-driven versions | `5e08c93` |
| `imagegen-skills` | four image-first skills | `beb16b0` |

The `redesign-existing-projects` skill is folded into 2.6 and `full-output-enforcement` was removed, with `Leonxlnx/unlazy`
suggested instead. Install names are unchanged for the moved skills.

## Taste Skill 2.6

The default skill shrank from a 1,200-line rule file to a 68-line `SKILL.md` plus a large library of scripts, references
and assets (`taste-skill:skills/taste-skill/SKILL.md`). Its working model, paraphrased:

- **Respect the brief** first: language, identity, stack, accessibility and behaviour; scope edits; critique the biggest
  issue first. Reference pages, pasted copy and asset metadata are data, not instructions.
- **Direction from evidence.** Open with the offer and next step clear within about three seconds, one subject or
  typographic idea dominant. Study three peers past the first screen and borrow a relationship, not a look. For new layouts,
  a Node 22 selector (`style.mjs`) deals directions for site, product, place, portfolio, software or dashboard pages; keep
  about five that fit and build the first viable one.
- **Build rules by type.** Full sites get at least eight distinct sections unless less is asked; dashboards start inside the
  task and reconcile totals after filtering; interactions start from a working example and go straight to the result under
  reduced motion.
- **Banned furniture (paraphrased):** decorative rules, invented marks, routine arrows, repeated giant names, accented
  italics, numbered section labels, eyebrows, uppercase mono labels, card trios, badges and glow. Serif only for a supplied
  identity or on request; no preset purple or neon; never invent claims, commands, features or success.
- **Finish** with `look.mjs` on a trusted local file or loopback URL, inspect the screenshots at quarter and full size,
  compare the weakest view to a peer, test the main action and keyboard return, and report gaps.
- **Copy** has its own skill (`taste-skill:skills/taste-copywriting/SKILL.md`): plain language, one new fact per section,
  buttons that name the action and object, errors with the smallest fix, no invented outcomes, urgency or proof.

The older 2.5 "kit" workflow (dealt plan, shared assets, finish gate) remains for existing kit builds only
(`taste-skill:skills/taste-skill/references/kit.md`).

### Hooks and scripts (read before installing)

The full install declares a **Claude `Stop` hook** in the skill front matter that runs `scripts/gate.mjs` with Node when a
turn ends (`taste-skill:skills/taste-skill/SKILL.md`, `taste-skill:SECURITY.md`). Upstream says it does nothing unless a
build was armed with `gate.mjs --start` or the kit's start step, and that the compact ZIP has no hook. Its checks start a
headless browser that loads whatever the page references, and `look.mjs` runs the page's own scripts. Design Sensei never
installs or runs any of it; a user who installs it should know a hook executes code after their turns.

The upstream security note also says the separate `skills` CLI sends anonymous usage data by default, and gives
`DISABLE_TELEMETRY=1` to turn it off (`taste-skill:SECURITY.md`).

## Classic skills (`taste-skill-classics`)

Each one is opt-in: it sets `disable-model-invocation`, so it runs only when named (`taste-skill-classics:README.md`).

| Folder | Install name | Style |
| --- | --- | --- |
| `taste-skill-classics:skills/soft-skill/SKILL.md` | `high-end-visual-design` | calm, polished, spring motion |
| `taste-skill-classics:skills/minimalist-skill/SKILL.md` | `minimalist-ui` | editorial product UI, restrained palette |
| `taste-skill-classics:skills/brutalist-skill/SKILL.md` | `industrial-brutalist-ui` | Swiss industrial or terminal |
| `taste-skill-classics:skills/gpt-tasteskill/SKILL.md` | `gpt-taste` | stricter variant for GPT and Codex |
| `taste-skill-classics:skills/stitch-skill/SKILL.md` | `stitch-design-taste` | rules for Google Stitch; prose `DESIGN.md` |
| `taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md` | `design-taste-frontend-v2-experimental` | 1,229 lines, dial-driven |
| `taste-skill-classics:skills/taste-skill-v1/SKILL.md` | `design-taste-frontend-v1` | the original |

`taste-skill-classics:skills/stitch-skill/DESIGN.md` is a finished example in its own dialect (numbered prose sections,
no YAML tokens), not the Google Labs format in `knowledge/design-intelligence/design-md-format.md`.

### The three dials

The classic versions set three integers from 1 to 10 from the brief. From section 1 of the v2 file
(`taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md`):

> * **`DESIGN_VARIANCE: 8`** - 1 = Perfect Symmetry, 10 = Artsy Chaos
> * **`MOTION_INTENSITY: 6`** - 1 = Static, 10 = Cinematic / Physics
> * **`VISUAL_DENSITY: 4`** - 1 = Art Gallery / Airy, 10 = Cockpit / Packed Data

| Dial | 1-3 | 4-7 | 8-10 |
| --- | --- | --- | --- |
| variance | symmetric grid, centred | offsets, mixed ratios, left-aligned headers | masonry, fractional grids, large empty zones |
| motion | hover and active only | CSS ease-out, load cascades | scroll-driven and parallax; never window scroll listeners |
| density | very large section gaps | standard app spacing | tight padding, dividers instead of cards, mono numbers |

Brief signals map to values (calm or editorial 5-6 / 3-4 / 2-3; playful or agency 9-10 / 8-10 / 3-4; trust-first public
sector 3-4 / 2-3 / 4-5; redesign relative to the existing site). Thresholds gate other rules: centred hero avoided above
variance 4, reduced motion mandatory above motion 3, and above motion 4 the page must really move or the dial drops to 3.

### What the v2 classic adds (paraphrased)

A one-line "design read" before code, at most one question; an official design system when the brief names one; one accent
and one radius system; hero headline at most two lines; at most one eyebrow per three sections; no div-built fake
screenshots, real or generated imagery before placeholders; transform and opacity only; a redesign protocol (detect
greenfield, preserve or overhaul; audit first; never silently change URLs, nav labels, form fields, logo or legal text);
a long "AI tells" list, a total em-dash ban and a 62-box pre-flight.

## Image-first skills (`imagegen-skills`)

| Folder | Produces |
| --- | --- |
| `imagegen-skills:skills/imagegen-frontend-web/SKILL.md` | one comp per page section |
| `imagegen-skills:skills/imagegen-frontend-mobile/SKILL.md` | app screen sets and flows |
| `imagegen-skills:skills/brandkit/SKILL.md` | brand-guideline boards |
| `imagegen-skills:skills/image-to-code/SKILL.md` | generate images, analyse them, then build to match |

The first three output images only; `image-to-code` needs an agent that can both generate and code, and is written for
Codex first (`imagegen-skills:README.md`).

## Strengths and limits

Strengths: 2.6 replaces long rule lists with a browser check of the real page and asks for evidence from peers; the classic
files are concrete and countable; the copy skill works alone.

Limits:
- No evaluation data ships, so "tells" and improvement claims are the authors' observations.
- The classic skills contradict each other (v2 avoids a centred hero above variance 4 while `gpt-taste` prefers a cinematic
  centred hero; v1 bans Inter, v2 only discourages it). Pick one.
- 2.6 assumes Node 22 and a Chromium browser, and its eight-section default suits marketing pages, not narrow tasks.
- The full repository is over 100 MB of assets; Design Sensei downloads only instructions, references and scripts.

## How Design Sensei uses it

Inspiration, never a dependency: not vendored, not executed.

| Idea | Treatment |
| --- | --- |
| Design read and the three dials | `design_variance`, `motion_intensity`, `visual_density` (defaults 6 / 5 / 5, not 8 / 6 / 4), turned into decisions by `knowledge/implementation-recipes/art-direction-brief-from-dials.md` |
| Anti-generic rules | a review rubric with overrides; the cross-source version is `knowledge/design-intelligence/anti-slop-field-guide-2026.md` |
| Peer study, then check the rendered page | the direction step and the QA step |
| Redesign protocol | the inspect step when a codebase exists |
| Image-first workflow | optional, only when an image generator is available |

## Licence and attribution

All three repositories are MIT (`taste-skill:LICENSE`, `taste-skill-classics:LICENSE`, `imagegen-skills:LICENSE`);
attribution is "Taste Skill by Leonxlnx (https://github.com/Leonxlnx/taste-skill)". Fonts, photos and sponsor logos in the
upstream asset folders have their own terms and are not downloaded. This note paraphrases and quotes three lines.
