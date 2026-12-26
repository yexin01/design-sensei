---
description: Compare 2-3 design style options for an audience and mood
argument-hint: "[audience and mood, e.g. calm editorial for readers]"
disable-model-invocation: true
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei recommend *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" recommend *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei search *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" search *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei read *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" read *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei contrast *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" contrast *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei config show *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" config show *)
---

Audience and mood: $ARGUMENTS

If the words above are empty, take them from the conversation or the project (product type, audience, an existing brief). If there is nothing to go on, ask who it is for and how it should feel, and stop.

This is the style-selection part of step 2 of the `design-sensei` skill. Present options and a recommendation; do not write code or files. A `DESIGN.md` or brand in the project outranks any style here: say so and stay within it.

In this file `design-sensei` means `"${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei"`. Run it as that quoted full path, one command per Bash call: shell
variables, `cd` and `&&` chains are not pre-approved.

1. **Settings and surface.** Run `design-sensei config show --project .` and name the surface mode (persuade, operate, read, experience). If `webgl_enabled` is false, drop shader and 3D styles; if `reduced_motion` is `static_first`, prefer styles that work without motion.
2. **Candidates.** Run `design-sensei recommend "<audience, mood, product type>" --avoid "<what the user refuses>" --project . --explain` (leave `--avoid` out when nothing is refused) and compare its `understood:` line with the words above. Use its styles as the baseline and ignore its patterns (those belong to implementation). If it reports no style with confidence, treat the "closest options" as weak: add audience or mood words and rerun once. For alternatives, run `design-sensei search "<mood words>" --category design-style --scope patterns --limit 6`; `design-sensei search --facets` lists the vocabulary.
3. **Read the notes.** `design-sensei read <style-slug>` (quick card) for the top three or four; `--section "When it fits,Colour"` for detail. Reject any that does not fit the product. If nothing fits, use `${CLAUDE_PLUGIN_ROOT}/knowledge/design-styles/README.md` and the signal table in `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/references/art-direction.md`.
4. **Present 2 or 3 options** that differ on a named axis (composition, type voice, colour strategy, imagery), one block each: style name and pattern id; why it fits; poor fit and cautions for this product; the one supporting influence that works; type, colour and motion consequences in one line each; reuse class and source ids (style notes are original guidance, but upstream code follows its source's class). Check any accent you propose with `design-sensei contrast <fg> <bg>`.
5. **Recommend one** primary style and at most one supporting influence, with a reason tied to the words and the project. Say what you would change in it so it does not read as that style's default.
6. **End with a question**: which option to take into `/design-sensei:brief`, or what to adjust. Do not choose for the user beyond the recommendation.
