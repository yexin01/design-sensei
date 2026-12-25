---
title: "Impeccable: modes, craft floor, isolated critique and a slop detector"
kind: guide
summary: "Guide to pbakaus/impeccable: its four surface modes, commands, direction and colour strategy steps, craft floor, the two-assessor critique with a finish reviewer, its detector rule set, hooks, limits, and what Design Sensei takes from it."
source_ids: [impeccable]
pattern_ids: [isolated-dual-critique, fresh-context-review-verdict, surface-mode-ambition, colour-strategy-first, tiered-design-gates]
updated: "2026-12-25"
---

# Impeccable

## What it is

A design skill by Paul Bakaus for coding agents, Apache-2.0, package version 4.13.20 at the pin `dfc1d23`
(`impeccable:package.json`, `impeccable:LICENSE`). It ships one skill with many commands (`impeccable:skill/SKILL.src.md`),
reference files per task and per surface (`impeccable:skill/reference/`), sub-agent definitions (`impeccable:skill/agents/`)
and a rule-based detector written in Rust (`impeccable:crates/foundation/src/registry.rs`). Upstream installs through
`npx impeccable` and may wire a design hook into the project. Design Sensei runs none of it and copies none of it.

## Surface modes

The skill sets ambition by what the visitor does on the surface (`impeccable:skill/SKILL.src.md`):

| Mode | Visitor | Examples | Ambition |
| --- | --- | --- | --- |
| Persuade | decides or acts | landing, marketing, pricing | full commitment to a point of view |
| Experience | is inside the work | portfolio, gallery | full commitment |
| Operate | completes a task | apps, dashboards | precision and restraint; known patterns earn their place |
| Read | understands something | docs, articles | precision and restraint |

It also states that a clear brief wins over its own warnings about saturated looks, and that refinement preserves while
redesign replaces.

## Direction before code

For new surfaces (`impeccable:skill/reference/new-work.md`):

- Ask two or three questions that match the mode; generate several structurally different options before choosing.
- Choose a **colour strategy before colours**: restrained (neutrals with a slight tint, a single accent), committed (one saturated colour
  across 30 to 60 percent), full palette (three or four named roles) or drenched (the surface is the colour).
- Decide light or dark from one sentence of physical scene (who is looking, where, in what light), not from the category.
- Name the faces and looks that have become reflexes (for example warm cream paired with a serif of strong thick-thin contrast and terracotta, or
  near-black with one neon accent) and rework if the look could be guessed from the category, or from the category plus
  "avoid the obvious".
- Write a short direction contract (thesis, its own visual world, story, first viewport, form, finish) and prove claims with
  real material rather than assert them.

## Craft floor

`impeccable:skill/reference/craft-floor.md` lists checks to verify and patterns to refuse. Selected numbers: body and
placeholder text at least 4.5:1 and large text 3:1; secondary text on coloured surfaces tinted rather than grey; body
measure 65 to 75 characters; display size at most 6rem and tracking no tighter than -0.04em; more space above a heading
than below it; one authored motion moment instead of identical fades; hover, disabled, loading, error and empty states.
Refused: same-size icon, heading and text card grids, nested cards, hero-metric templates, eyebrows above headings,
decorative numbering, gradient text, decorative glass, side stripes on rounded boxes, sparklines as filler and
emoji or unicode glyphs as icons.

## Two-assessor critique

`impeccable:skill/reference/critique.md` requires two assessments: **A**, a design review, and **B**, detector output plus
browser evidence. When a sub-agent tool exists they must run as two isolated agents, A must finish before B's findings
enter the synthesis, and a single-context run must open with a degraded marker. The report scores ten usability heuristics
0 to 4 (36 to 40 excellent, 12 to 19 poor), ranks findings P0 to P3, asks a few questions and saves a snapshot under
`.impeccable/critique/`. A separate finish reviewer runs in a fresh context without the build history and answers
`recapture`, `rebuild`, `fix` or `ship` (`impeccable:skill/agents/impeccable-finish-reviewer.md`,
`impeccable:skill/reference/new-work.md`).

## Detector

The registry holds 63 rules at the pin, 31 tagged slop and 32 quality (`impeccable:crates/foundation/src/registry.rs`;
count made by reading the file, excluding its test entries). Examples of slop rules: `side-tab`, `gradient-text`,
`icon-tile-stack`, `italic-serif-display`, `hero-eyebrow-chip`, `kicker-above-heading`, `numbered-section-labels`,
`cream-palette`, `dark-glow`, `nested-cards`, `marquee`, `em-dash-overuse`, `marketing-buzzword`. Quality rules include
`low-contrast`, `gray-on-color`, `line-length`, `tiny-text`, `skipped-heading`, `text-overflow`, `hover-layout-shift`
and `design-system-color`. A rule firing is a candidate finding, not proof of bad design.

`impeccable:skill/reference/hooks.md` describes a hook that runs the detector after UI file edits and can be switched off
in `.impeccable/config.json`. Ask before anyone installs it: it changes the agent's settings files.

## Strengths, limits and licence

Strengths: a deterministic detector next to judgement; isolation between assessors; explicit mode, so dashboards are not
pushed into landing-page boldness. Limits: large (dozens of reference files); many absolute bans are opinions; the detector
needs the upstream engine; no evaluation data was reviewed here.

Licence: Apache-2.0 (`impeccable:LICENSE`). `impeccable:NOTICE.md` says the iOS and Android references are distilled from
ehmo's MIT `platform-design-skills`, and extension fonts are under the OFL. Copying files means keeping the licence and
NOTICE and stating changes. This note paraphrases.

## Design Sensei use

Borrow the mode split, colour strategy first, the two-assessor critique and fresh-context verdicts (see
`knowledge/implementation-recipes/isolated-critique-and-fresh-review.md`). Use detector rule names as a vocabulary, never
as a gate nobody requested.
