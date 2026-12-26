---
description: Write the art-direction brief for a UI task (no code yet)
argument-hint: "[goal, e.g. landing page for a ceramics studio]"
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
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei doctor *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" doctor *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei config show *)
  - Bash("${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei" config show *)
---

Goal: $ARGUMENTS

If the goal above is empty, infer it from the conversation and the project. If you still cannot tell what is being built or for whom, ask exactly one question and stop.

Run steps 1 and 2 of the `design-sensei` skill (inspect, art-direct) and then stop. In this command do not write, edit or generate any code, config or file, and do not install anything. The deliverable is a written brief in your reply.

In this file `design-sensei` means `"${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei"`. Run it as that quoted full path, one command per Bash call: shell
variables, `cd` and `&&` chains are not pre-approved.

1. **Settings.** Run `design-sensei doctor --brief` and `design-sensei config show --project .`: the dials, `reduced_motion`, `webgl_enabled`, `allowed_dependencies`.
2. **Inspect.** Framework, styling system, existing tokens or `DESIGN.md`, installed motion and 3D libraries, constraints (step 1 of `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/SKILL.md`). A `DESIGN.md` or token system outranks everything else; only fill the gaps it leaves.
3. **Material inventory.** List what the page is made of as `real`, `pictures` or `absent`. No fact gets invented: it is asked for, shown as a labelled slot, or its section is cut. Non-factual copy may be drafted and is marked as a draft; drafts and slots are listed as open items.
4. **Surface mode.** persuade, operate, read or experience, with one line on who uses it, where and to do what.
5. **Diverge, then commit.** Sketch 2-3 directions with different page structures that also differ in type voice, colour strategy or imagery, three lines each. Run `design-sensei recommend "<audience, mood, goal>" --avoid "<what the user refuses>" --project . --explain` for styles (leave `--avoid` out when nothing is refused), compare its `understood:` line with the goal, and check the top cards with `design-sensei read <style-slug>`; if it reports no confident match, work from the brief instead. Apply the mirror test (would a neighbouring brief get the same plan?), pick one direction and say why. For a new persuade or experience page, also name one choice a stranger could not predict from the category.
6. **Write the brief.** Read `design-sensei read ref:art-direction --full` (and `ref:typography --full` for the type rows) and fill its template in order, with a reason per line and concrete values (families, scale ratio, colour tokens, easing, durations). State the colour strategy before the colours and check each text pair with `design-sensei contrast <fg> <bg>`. Cite borrowed ideas by catalog pattern id with their reuse class.
7. **Check it.** Read `design-sensei read ref:anti-slop --full` and remove or justify each tell, without swapping one default for its neighbour.
8. **Ask for approval.** Show the brief, list the absent material you need, and end with a short question: approve it as written, or say what to change? Do not start implementation until the user approves. State assumptions instead of sending a questionnaire.
