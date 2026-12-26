---
description: Review UI work and get a ship, fix or rebuild verdict
argument-hint: "[project dir, file or URL; default is the current project]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei eval *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" eval *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei contrast *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" contrast *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei read *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" read *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei sources show *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" sources show *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei config show *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" config show *)
---

Review target: $ARGUMENTS

If the target above is empty, review the project in the current directory and the UI work done in this conversation. A URL means a running site to inspect in the browser; a path means source to evaluate.

This is step 5 of the `design-sensei` skill. It follows `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/references/design-qa.md` (rubric, run order, browser procedure). It reviews and does not edit project files.

In this file `design-sensei` means `"${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei"`. Run it as that quoted full path, one command per Bash call: shell
variables, `cd` and `&&` chains are not pre-approved.

1. **Settings and brief.** Run `design-sensei config show --project .`. Find the art-direction brief (earlier in this conversation, `DESIGN.md`, or the project's tokens). The review is measured against it; with no brief, say so and judge against `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/references/anti-slop.md`.
2. **Project checks.** Run the project's own build, type-check, lint and test scripts. Quote exit codes and the tail of failing output.
3. **Static check.** Run `design-sensei eval <project-dir> --verbose`. Errors and warnings are findings; `SLOP` lines are advisory style tells to confirm by eye. A clean run is not a pass.
4. **Browser evidence.** If a browser tool exists (Playwright MCP, Chrome DevTools MCP, a headless browser), start the app with the project's dev command and save everything outside the repository (your session's scratchpad folder, if there is one, can be read without asking):
   - screenshots at 375, 768, 1280 and 1920 px;
   - at 375 and 1280, run the browser audit and keep the JSON (overflow, contrast, tap targets, images, focus, headings, names, motion, fonts). How: "Run the browser audit" in `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/references/critique-loop.md`; do not open the script itself, it is 45 kB;
   - console errors and non-2xx requests;
   - `prefers-reduced-motion: reduce` emulated (reload, then toggle once);
   - a keyboard walk with real Tab presses: visibility, order, traps.
   Stop the server you started when done. With no browser tool, say so in the first line of the report and list every check you could not run; never describe how the result "looks".
5. **Token contrast.** Run `design-sensei contrast <fg> <bg> <fg> <bg> ...` with every text pair of the design tokens in one call, and again with `--target 3` for large text and UI parts.
6. **Fresh verdict.** With no screenshots, skip this step (the agent could only answer `recapture`): report your own findings, labelled self-review, with no ship verdict. Otherwise start the `design-reviewer` agent (Agent tool, `subagent_type: design-reviewer`; if that name is not found, `design-sensei:design-reviewer`). It can only read files, so put all evidence in the prompt: target and project root, config, brief, build and test results, the full `eval` output, audit JSON, contrast results, screenshot paths, `design-sensei sources show <id>` output for borrowed sources, and the checks not run. Do not include your own rationale or opinions about the work.
7. **Report.** Relay the verdict (ship, fix or rebuild; or recapture), the findings (at most 8), licence problems and what was not verified. State where you disagree and why. Use no superlatives and no total score. End by asking which fixes to apply; apply nothing unasked.
