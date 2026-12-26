# Plugin entry points

Besides the `design-sensei` skill (Claude may load it on its own for UI work; to be sure, run `/design-sensei:design-sensei`), the plugin ships six slash commands and one subagent. They are direct entry points to single steps of the skill's workflow (inspect, art-direct, discover, implement, verify). They link to the skill's files instead of copying them, so the skill remains the single place to change.

Commands live in `commands/` and the agent in `agents/` at the plugin root. Claude Code discovers both directories by default, so `.claude-plugin/plugin.json` declares nothing for them. Commands are namespaced by the plugin name.

| Entry point | Invoke as | What it does | Writes files? |
| --- | --- | --- | --- |
| Brief | `/design-sensei:brief <goal>` | Inspects the project, lists the real and missing material, names the surface mode, sketches directions that differ, writes the art-direction brief and asks for approval. | No |
| Style | `/design-sensei:style <mood words>` | Compares 2 or 3 design styles from `recommend` and `search`, with fit, poor fit and a recommendation. | No |
| Audit | `/design-sensei:audit [target]` | For an existing UI: triage (leave it, polish, restyle, rebuild), preservation inventory, `eval` and browser audit, then ordered passes. Applies only the passes you approve. | Only after approval |
| Design system | `/design-sensei:design-system [format]` | Writes or refreshes `DESIGN.md` and design tokens (DTCG JSON or Tailwind v4 `@theme`), with contrast checked. | Only after approval |
| Review | `/design-sensei:review [target]` | Runs the project checks, `eval`, the browser audit and contrast, then asks the reviewer agent for a ship, fix or rebuild verdict (or a request to recapture) with at most 8 findings. | No |
| Sources | `/design-sensei:sources [id]` | Lists downloaded sources, licences, reuse classes and the patterns that cite them. Prints `sources sync` commands and asks before running any. | No |
| Reviewer agent | `design-reviewer` (Claude picks it, or `:review` delegates) | Read-only verdict over the ten categories of `skills/design-sensei/references/design-qa.md`, with licence problems and what could not be verified. | Never |

## Who can start a command

`disable-model-invocation: true` means only you can run the command; Claude does not start it by itself. When the skill is loaded, it follows the same steps itself as a task calls for them.

| Command | Claude may start it | Reason |
| --- | --- | --- |
| `:brief` | No | It stops the work to ask for approval, which should be your choice. |
| `:style` | No | It ends with a question; the skill already selects styles during normal work. |
| `:audit` | No | It plans changes to an existing product, a scope you decide. |
| `:design-system` | No | It ends in writing project files. |
| `:sources` | No | It is an inventory for a person and can lead to downloads. |
| `:review` | Yes | It reads and measures; an independent check before "done" is useful unasked. |

## Permissions

Commands list only read-only subcommands in their `allowed-tools` (`search`, `recommend`, `read`, `contrast`, `eval`, `doctor`, `config show`, `sources show`, `sources list|status`), called through `${CLAUDE_PLUGIN_ROOT}/skills/design-sensei/scripts/design-sensei`. `allowed-tools` pre-approves tools; it does not forbid others. Reading is pre-approved for the toolkit's own files only (`Read(/${CLAUDE_PLUGIN_ROOT}/**)`: the variable is an absolute path, and the extra `/` in front makes the rule absolute). An installed plugin lies outside your project, so without that rule Claude Code would ask before opening each reference file, or refuse in a run without prompts; files in your project need no rule. `sources sync` is deliberately not listed, so Claude Code prompts for it under your permission settings.

The reviewer agent's `tools` are `Read`, `Grep` and `Glob`. It has no `Bash`, because an agent's tool list cannot be narrowed to particular commands, so a reviewer with `Bash` would not be read-only by construction. The caller runs the builds, `eval`, the browser audit and `contrast`, and passes the results and screenshot paths in the prompt. Anything missing is reported as not verified. When you call the agent yourself, give it that evidence.

## Optional hook: lint UI files as they are edited

The plugin ships no hooks and enables none. If you want Claude to see `eval` findings after each edit, add the following to a project you own. It needs a local clone of this repository (there is no pip-installed `design-sensei` command); set `DESIGN_SENSEI_BIN` to the clone's `bin/design-sensei`.

`.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "python3 -I \"$CLAUDE_PROJECT_DIR/.claude/hooks/design_eval.py\"" }
        ]
      }
    ]
  }
}
```

`.claude/hooks/design_eval.py`:

```python
"""PostToolUse hook: give Claude the eval findings for the UI file it just edited."""
import json
import os
import shutil
import subprocess
import sys

UI = (".html", ".css", ".scss", ".less", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".astro")
cli = os.environ.get("DESIGN_SENSEI_BIN") or shutil.which("design-sensei")
path = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")

if cli and path.lower().endswith(UI) and os.path.isfile(path):
    run = subprocess.run([cli, "eval", path, "--fail-on", "never", "--format", "json"],
                         capture_output=True, text=True, timeout=30)
    found = json.loads(run.stdout or "{}").get("findings", [])
    lines = ["%s:%s %s %s" % (f["file"], f["line"], f["rule"], f["message"])
             for f in found if f["severity"] in ("error", "warning")]
    if lines:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": "design-sensei eval (heuristic, one file):\n" + "\n".join(lines[:10]),
        }}))
```

The script returns the findings as `additionalContext` because plain standard output from a `PostToolUse` hook is not shown to Claude. It never blocks an edit. A single-file run cannot see a guard that lives in another file (for example a global reduced-motion rule), so treat what it says as a prompt to look, and run `design-sensei eval` on the project before finishing. Review any hook before you add it: hooks run with your permissions.

## Icon

`.claude-plugin/icon.png` is original artwork for this project (a square and a slightly larger circle on a baseline: optical overshoot). The plugin directory may set the listing icon only once, at the first save or submission, so replace the file before then if you want another.

## Checks

`tests/unit/test_plugin_entrypoints.py` parses the front matter of every file in `commands/` and `agents/`, checks that each mentioned CLI subcommand, flag, `${CLAUDE_PLUGIN_ROOT}` path, repository path and relative link exists, and that the reviewer stays read-only and names all ten rubric categories. `claude plugin validate . --strict` checks the plugin with Claude Code itself.
