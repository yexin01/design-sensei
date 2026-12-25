---
title: "Unslop: triage, direction and nine repair passes"
kind: guide
summary: "Attributed summary of heydamir/unslop (CC BY 4.0): audit and triage before changing anything, the five-line direction, ordered repair passes, right-to-left and CJK rules, where it conflicts with other sources, and how to reuse it."
source_ids: [unslop]
pattern_ids: [triage-before-redesign, rtl-logical-properties, cjk-typography-basics]
updated: "2026-12-25"
---

# Unslop

## Attribution and changes

Based on **unslop** by Damir Sokolovsky ([@heydamir](https://x.com/heydamir)),
[heydamir/unslop](https://github.com/heydamir/unslop) at commit `7b01aa9`, licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: this note summarises and condenses the skill and its
references in different words, leaves out most values and examples, and adds Design Sensei's judgement about conflicts.
The catalog entry is reference-only, so nothing from it is downloaded.

## What it does

It turns an AI-looking screen into a designed one while keeping the product and its features
([SKILL.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/SKILL.md)).

1. Look at the rendered screen, not only the code.
2. Audit it against a list of signs
   ([signs.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/signs.md)).
3. **Triage.** Heavy slop gets the full process; light slop gets polish that keeps the palette, type and layout; a screen with
   no slop is left alone with a few small suggestions. A good screen is never changed only for the sake of change.
4. Write a **five-line direction** (product, character, world, moments, signature) and wait for approval. Words such as
   clean, modern, minimal and premium are refused: any template could claim them.
5. Fix in nine ordered passes: spacing, colour, icons, wording, typography, layout, finishing, imagery, movement.
6. Re-render, check it against the earlier findings and report.

Its quality picture is a single vivid focal element on each screen (the object, scene or chart no other product would have), quiet
chrome and real material. Placeholders are written visibly, for example `[clinic count]`, rather than invented.

## Right-to-left and CJK

The references
([rtl.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/rtl.md),
[cjk.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/cjk.md))
give concrete rules: set `dir` and `lang`, use logical properties, flip only directional icons, isolate mixed-direction
runs, keep email and URL fields left-to-right, use one digit system, and for Arabic use no letter spacing or italics and a
looser leading. In Chinese, Japanese or Korean text, use a script-drawn font, the right `lang`, no italics, zero tracking,
heavier leading, `word-break: keep-all` for Korean and strict line breaking for Japanese and Chinese. A native reader should
still review the result.

## Where it disagrees

- It suggests faces (for example Space Grotesk, Fraunces, DM Sans, Instrument Serif) that Impeccable lists as reflex picks.
- It uses a live status dot as a possible signature; Hallmark bans decorative status dots.
- It defaults to the Lucide icon set; other sources treat the set as a choice, not a default.

Treat these as taste, decide from the brand, and write the decision down.

## Design Sensei use

The triage step, the banned-adjective rule, visible placeholders and the RTL/CJK lists. The skill's scripts and story video
are not used.
