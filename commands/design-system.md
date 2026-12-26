---
description: Write or refresh a project DESIGN.md and design tokens
argument-hint: "[what to produce: design.md, dtcg, tailwind, or empty]"
disable-model-invocation: true
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei read *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" read *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei search *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" search *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei contrast *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" contrast *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei config show *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" config show *)
---

Requested output: $ARGUMENTS

Produce a written design system for this project: a `DESIGN.md` at the project root, design tokens in the format the project can use, or both. If the request above is empty, choose from what the project already has and say why.

In this file `design-sensei` means `"${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei"`. Run it as that quoted full path, one command per Bash call: shell
variables, `cd` and `&&` chains are not pre-approved. Recipes (read the ones you use with `--full`):

| Output | Recipe |
| --- | --- |
| `DESIGN.md` | `design-sensei read recipe:write-a-design-md --full` |
| DTCG `*.tokens.json` | `design-sensei read recipe:author-dtcg-tokens --full` |
| Tailwind v4 `@theme` | `design-sensei read recipe:tailwind-v4-oklch-theme-tokens --full` |
| Colour roles and strategy | `design-sensei read recipe:colour-strategy-tokens --full` |

1. **Inspect, read only.** Existing colours, fonts, type and spacing scales, radii, motion values, theme files, components, and any `DESIGN.md`. Existing values win; record gaps and conflicts instead of inventing a second palette.
2. **Brief.** Product and audience, what it should feel like, one concrete reference, dense or spacious, hard constraints. Take it from the conversation; if the audience is unknown, ask one question and stop.
3. **One source of truth.** Say which file owns the values (`DESIGN.md`, a token file or the CSS theme) and what is generated from it. Do not maintain two by hand.
4. **Colour.** Pick the strategy (restrained, committed, full palette or drenched), then OKLCH ramps and semantic roles for each scheme the product supports. Run `design-sensei contrast <fg> <bg> <fg> <bg> ...` with every text pair in one call (a second call with `--target 3` for large text, control edges and focus) and fix failures before writing.
5. **Show the plan and ask.** List the files to create or change and the values that differ from today's. Write only after the user agrees. Keep names the code already uses.
6. **Verify.** Re-check contrast from the written files, run the project's build, and grep for hard-coded values the new tokens should replace (report them; replace only if asked). The recipe's optional npm linter downloads a package: ask first.
