---
description: Audit an existing UI and plan ordered improvement passes
argument-hint: "[project dir, route or URL; default is the current project]"
disable-model-invocation: true
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei eval *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" eval *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei contrast *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" contrast *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei read *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" read *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei config show *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" config show *)
---

Audit target: $ARGUMENTS

If the target above is empty, audit the project in the current directory. This is for an interface that already exists. Audit first and change nothing until the user picks the passes.

In this file `design-sensei` means `"${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei"`. Run it as that quoted full path, one command per Bash call: shell
variables, `cd` and `&&` chains are not pre-approved. Read `design-sensei read ref:redesign --full` before you start.

1. **Scope and settings.** Name the screens in scope. Run `design-sensei config show --project .`; note existing tokens, `DESIGN.md`, component library and animation system. They are kept unless the user says otherwise.
2. **Triage.** Look at the rendered screens at 375 and 1280 px (or say that no browser tool is available) and choose one verdict from the redesign reference: **Leave it** (say so), **Polish** (keep palette, type and layout), **Restyle** (keep structure and content) or **Rebuild** (structure fails the job). Say why. Do not inflate a good screen into a rebuild.
3. **Preservation inventory.** Record what must not change silently: URLs and anchor ids, navigation labels, form field names and order, legal and consent text, logo, link targets, event handlers, analytics and test hooks, claims and figures (flag to verify, do not rewrite), page title, meta description and heading outline. Keep before screenshots outside the repository. A comparison script is in `design-sensei read recipe:redesign-preservation-audit --full`.
4. **Measure.** Run `design-sensei eval <project-dir> --verbose`. With a browser tool, run the browser audit in each screen at 375 and 1280 and keep the JSON (how: "Run the browser audit" in `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/references/critique-loop.md`; do not open the script itself, it is 40 kB). Stop any server you started once the captures are done. Check token pairs with `design-sensei contrast <fg> <bg>`. Run the project's own build and tests once so later breakage is attributable.
5. **Report findings** as `location: problem -> change`, each tagged Floor, Reflex or Finish (the Gates section of `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/SKILL.md`; generic tells in `design-sensei read ref:anti-slop --full`). State what was not checked.
6. **Plan ordered passes** using the ordered-passes table in the redesign reference, in its order (Floor failures first, motion last); list only the passes the findings need, each with its files, what it keeps and how you will re-check it.
7. **Ask which passes to apply** and stop. After approval, apply one pass at a time, re-run step 4 for the affected screens, compare with the inventory, and report anything the old page did better.
