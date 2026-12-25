---
description: Audit an existing UI and plan ordered improvement passes
argument-hint: "[project dir, route or URL; default is the current project]"
disable-model-invocation: true
allowed-tools:
  - Read
  - Grep
  - Glob
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei eval *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei contrast *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei read *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei config show *)
---

Audit target: $ARGUMENTS

If the target above is empty, audit the project in the current directory. This is for an interface that already exists. Audit first and change nothing until the user picks the passes.

In this file `design-sensei` means `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei` (quote the path if it contains spaces). Read `design-sensei read ref:redesign --full` before you start.

1. **Scope and settings.** Name the screens in scope. Run `design-sensei config show --project .`; note existing tokens, `DESIGN.md`, component library and animation system. They are kept unless the user says otherwise.
2. **Triage.** Look at the rendered screens at 375 and 1280 px (or say that no browser tool is available) and choose one depth: **nothing to change** (say so), **polish** (keep palette, type and layout), **restyle** (keep structure and content) or **redesign** (structure fails the job). Say why. Do not inflate a good screen into a redesign.
3. **Preservation inventory.** Record what must not change silently: URLs and anchor ids, navigation labels, form field names and order, legal and consent text, logo, link targets, event handlers, analytics and test hooks, claims and figures (flag to verify, do not rewrite), page title, meta description and heading outline. Keep before screenshots outside the repository. A comparison script is in `design-sensei read recipe:redesign-preservation-audit --full`.
4. **Measure.** Run `design-sensei eval <project-dir> --verbose`. With a browser tool, evaluate `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/browser-audit.js` in each screen at 375 and 1280 and keep the JSON. Check token pairs with `design-sensei contrast <fg> <bg>`. Run the project's own build and tests once so later breakage is attributable.
5. **Report findings** as `location: problem -> change`, each tagged floor, reflex or finish (`design-sensei read ref:critique-loop`; generic tells in `design-sensei read ref:anti-slop`). State what was not checked.
6. **Plan ordered passes**, smallest risk first, each with its files, what it keeps and how you will re-check it:
   1. floor failures: accessibility, broken or missing states, overflow, invented or unverifiable content;
   2. structure and hierarchy: grouping, layout, the primary action;
   3. type, colour and spacing tokens;
   4. components and states;
   5. motion and effects, each with a reduced-motion path;
   6. finish.
7. **Ask which passes to apply** and stop. After approval, apply one pass at a time, re-run step 4 for the affected screens, compare with the inventory, and report anything the old page did better.
