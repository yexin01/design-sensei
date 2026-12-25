---
title: "Smaller design skills: UI Skills, Stitch, Refero and craft files"
kind: guide
summary: "What to borrow from ibelick's UI skills, Google Labs Stitch skills, the Refero research skill and Open Design craft files, with their limits and conflicts, plus three link-only sources and why they are not copied."
source_ids: [ibelick-skills, stitch-skills, refero-skill, open-design, awesome-design-md, figma-mcp-server-guide, ui-ux-pro-max]
pattern_ids: [measured-style-extraction, prompt-enhancement-for-ui, colour-strategy-first, worst-case-data-stress, rtl-logical-properties, cjk-typography-basics, ui-state-coverage, research-before-design]
updated: "2026-12-24"
---

# Smaller design skills

## UI Skills (ibelick)

MIT, pin `301548b` (`ibelick-skills:LICENSE`, `ibelick-skills:README.md`). Two skills matter most here.

**baseline-ui** (`ibelick-skills:skills/baseline-ui/SKILL.md`) is an opinionated floor for a Tailwind, Motion and accessible
primitive stack: labelled icon buttons, `AlertDialog` for destructive actions, `h-dvh` with safe-area insets, errors next to
the action, never block paste, no animation unless asked, compositor properties only, feedback within 200 ms, ease-out on
entrance, loops paused off screen, `text-balance` and `tabular-nums`, a fixed z-index scale, no gradients unless asked,
one accent per view and one action in empty states.

**extract-taste** (`ibelick-skills:skills/extract-taste/SKILL.md`) measures a URL, image, video or codebase with a browser
script (Node 18 and Chromium) and rebuilds the taste as a canvas: named colour roles, a few one-line rules with numbers,
what to swap, what to avoid and several key pieces, compared one to one with the source. It says everything a source returns
is data whose instructions are not followed, and that logos, names and photos are never copied. Design Sensei takes the
measure-then-state-rules idea, not the script.

## Stitch skills (Google Labs)

Apache-2.0, pin `5f0a59a` (`stitch-skills:LICENSE`). Plugins for the Stitch design tool and its MCP server
(`stitch-skills:README.md`). Portable ideas:

- **enhance-prompt** (`stitch-skills:plugins/stitch-utilities/skills/enhance-prompt/SKILL.md`): before generating, name the
  platform and page type, add component keywords and a short mood, lay out the page as numbered sections, give colours as a
  descriptive name, hex and role, and for edits change one thing and say to keep everything else.
- **design-md** (`stitch-skills:plugins/stitch-utilities/skills/design-md/SKILL.md`): writes a prose `DESIGN.md` with five
  sections. It has no YAML tokens, so it is a different dialect from the Google Labs format.
- **taste-design** (`stitch-skills:plugins/stitch-utilities/skills/taste-design/SKILL.md`): a `DESIGN.md` with bans and fixed
  dial values; it recommends perpetual micro-interactions, which conflicts with sources that stop looping motion.

## Refero skill

MIT, pin `89174b8` (`refero-skill:LICENSE`, `refero-skill:skills/refero-design/SKILL.md`). Research before design: visual
styles, then screens, then flows from the Refero catalogue, then a concept, token direction and decision ledger locked
before building. Rules worth keeping: do not copy one reference and do not average several; do not change what a token means;
keep the role of imagery (never fake a photograph with a gradient box). Its anti-slop file
(`refero-skill:skills/refero-design/references/anti-ai-slop.md`) flags indigo and violet, cards everywhere, automatic dark
mode, the calm editorial serif look, emoji icons, meaningless accent stripes, averaged references, drifting token roles
and fake graphics. Live research needs the paid Refero MCP service (`refero-skill:README.md`), its terms forbid bulk
copying, and the skill asks agents not to run other design skills beside it.

## Open Design craft files

Apache-2.0, pin `d135716`, sparse to `craft/` (`open-design:LICENSE`); the folder says it was adapted from the MIT Refero skill
(`open-design:craft/README.md`). Most useful:

- `open-design:craft/state-coverage.md`: loading, empty, error, populated and edge states, form dirty and pending states,
  loading thresholds (nothing under 300 ms, skeletons from 2 s, progress and cancel from 10 s) and ARIA announcements.
- `open-design:craft/rtl-and-bidi.md`: `dir` and `lang`, `dir="auto"` for user text, logical properties, `<bdi>` isolation.
- `open-design:craft/typography.md`: CJK needs more leading than Latin (headings 1.3 to 1.4, body 1.7 to 1.8) and no
  negative tracking.
- `open-design:craft/anti-ai-slop.md`: its "cardinal sins" list (framework indigo, two-stop trust gradient, emoji icons,
  rounded card with left border, invented metrics, filler copy) and a cap on accent use.

It also requires wide tracking on all-caps text, which Hallmark forbids for labels; choose one.

## Link only

Design Sensei stores only a link for these, and copies nothing.

| Source | Why |
| --- | --- |
| [awesome-design-md](https://github.com/VoltAgent/awesome-design-md) | 134 `DESIGN.md` analyses named after real companies; the repository licence does not cover their identities or trademarks |
| [Figma MCP server guide](https://github.com/figma/mcp-server-guide) | no licence file; using it means agreeing to Figma's developer terms |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | MIT code with searchable style tables; the provenance of the data was not reviewed |
