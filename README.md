# Design Sensei

Design intelligence for [Claude Code](https://code.claude.com): a skill, a catalog of 69 sources and 278 patterns, 179 knowledge notes with recipes, and a command line that searches them and checks the result. Upstream projects (UI kits, animation engines, 3D and shader libraries, design guides) are recorded at pinned commits and downloaded only when you ask.

The aim is to stop interfaces that look generated. The skill has Claude look at your project, write the art direction down, prefer what the browser already does, borrow real implementations with their licences respected, and check the result in a browser or say that it could not.

Version 0.3.0. Read [Limitations](#limitations) before relying on it.

## New in 0.3

Every part of the toolkit was reviewed again by trying to break it. This release is mostly corrections:

* **`recommend` says how it read the brief** in a line `understood:`. It takes a refusal for what it covers ("anything but brutalism", "no page load animation"), leaves out what the brief only mentions, and knows everyday kinds of site, from plumbers to football clubs. `--avoid` keeps out what you name, whatever the brief says.
* **`eval` reports what it can know.** Fewer wrong findings, more real ones (focus styles that draw nothing, icon-only button components, small targets), no scores, and exit code 3 when files were left out.
* **The browser audit** judges a focus style by what can be seen, also when React, Vue or a component library sets it, and counts what it cannot measure.
* **Updating a source** can be stopped at any point without damage and never deletes your own files in it.
* **Fewer questions, less access.** The skill reads its own files without asking and no longer pre-approves reading any other file.
* A short path for small fixes, so that a button does not get an art direction.

Read the upgrade notes in the [changelog](CHANGELOG.md) if you use `eval` in scripts. The pinned commits are those of 0.2.0, so downloaded sources need no update.

## Quick start

```bash
claude plugin marketplace add yexin01/design-sensei
claude plugin install design-sensei@design-sensei
```

Inside Claude Code the same steps are `/plugin marketplace add yexin01/design-sensei` and `/plugin install design-sensei@design-sensei`. Then ask for UI work in any project ("redesign the pricing page so it does not look like every other one"). Claude may load it on its own for UI work; to be sure, run `/design-sensei:design-sensei`.

From a clone, without installing anything:

```bash
./bin/design-sensei doctor
./bin/design-sensei recommend "calm website for a physiotherapy clinic" --explain
./bin/design-sensei search "liquid glass button"
```

Other ways to install (skill only, a copyable bundle, command line only): [docs/installation.md](docs/installation.md).

## How it works

| Step | What Claude does | Tools |
| --- | --- | --- |
| 1. Inspect | stack, tokens, components, constraints, what real content exists | `doctor`, `config show` |
| 2. Art-direct | material inventory, surface mode, directions that differ, a written brief | `recommend`, `:brief`, `:style` |
| 3. Discover | native platform first, then patterns, notes and real upstream files, with a licence check | `search`, `read`, `sources` |
| 4. Implement | adapt into the existing system; static first; fallbacks and reduced motion for every effect | recipes, playbooks |
| 5. Verify | build and tests, static checks, browser inspection, a critique loop and a fresh review | `eval`, `contrast`, browser audit, `:review` |

## Plugin commands

| Command | For |
| --- | --- |
| `/design-sensei:brief <goal>` | an art-direction brief before any code |
| `/design-sensei:style <mood>` | 2 or 3 style options with a recommendation |
| `/design-sensei:audit [target]` | improving an existing UI: triage, what must not change, ordered passes |
| `/design-sensei:design-system [format]` | a `DESIGN.md` and design tokens (DTCG or Tailwind v4 `@theme`) |
| `/design-sensei:review [target]` | a ship, fix or rebuild verdict with at most 8 findings |
| `/design-sensei:sources [id]` | what is downloaded and under which licence |

There is also a read-only `design-reviewer` agent. Which commands Claude may start on its own, and an optional lint-on-edit hook, are in [docs/plugin-entrypoints.md](docs/plugin-entrypoints.md).

## Command line

```text
design-sensei setup [--full | --sources a,b] [--offline]      prepare the local source library
design-sensei sources list | show <id> | status | sync <id...|--all>
design-sensei recommend <brief> [--avoid A,B] [--explain]     style, patterns, licence gate, fallback
design-sensei search <words> [filters] [--scope ...]          patterns, notes and downloaded files
design-sensei read <target> [--toc | --section A,B | --full]  one part of a note, reference or recipe
design-sensei eval <project-dir|file> [--fail-on ...]         static design checks (heuristic)
design-sensei contrast <foreground> <background> [...]        WCAG contrast of one or more pairs, with a passing suggestion
design-sensei doctor [--brief] [--online]                     diagnose the installation
design-sensei config show | init                              project settings
design-sensei tokens [--budget-check]                         estimated context cost of the skill
design-sensei index build [--docs] [--check]                  file index and pattern index
design-sensei catalog validate [--strict] [--require-sources]
design-sensei licenses check | scan | report
design-sensei package-skill [--out DIR] [--zip]               self-contained skill folder
```

`recommend` reads a brief by rules, not with a language model: its `understood:` line says what it took from it. List what you do not want in `--avoid "gradients,brutalism"` instead of relying on how the brief words it.

`design-sensei <command> --help` documents every option. Exit codes: `0` ok, `1` failure or findings at the failing level, `2` usage error, `3` partial success, `4` a required tool or the network is unavailable, `5` a bug in the tool (please report it); and, as for other commands, `130` when interrupted and `141` when the program reading the output left before it had all of it.

Search filters include `--framework`, `--max-gpu`, `--reduced-motion-safe`, `--no-webgl`, `--category` and `--source`; `search --facets` lists the values. Browsable views of the catalog: [knowledge/pattern-index/](knowledge/pattern-index/README.md).

## Checking a page

```bash
design-sensei eval ./my-site
design-sensei contrast "#767676" "#ffffff"
```

`eval` reads source files and never runs them. It reports accessibility, motion, performance, responsive, typography, art-direction, provenance and technical findings, plus advisory style tells. It cannot see the rendered page, so the skill also has Claude run [the browser audit](skills/design-sensei/scripts/browser-audit.js) with a browser tool (overflow, contrast, tap targets, focus, names, motion), look at screenshots and say what it could not check.

## Sources

| Family | Downloadable | Link only | Some of them |
| --- | --- | --- | --- |
| Design intelligence | 15 | 6 | Taste Skill, DESIGN.md, Impeccable, Hallmark, the DTCG token format; Refero Styles (link) |
| UI components and effects | 13 | 5 | shadcn/ui, Base UI, Magic UI, React Bits, Vengeance UI, Fancy, Astryx, Tailwind CSS; Aceternity UI (link) |
| 3D, shaders, rendering | 18 | 3 | three.js, React Three Fiber, drei, Paper Shaders, Spark, model-viewer; Spline (link) |
| Animation and platform data | 9 | 0 | Motion, Anime.js, GSAP, Lenis, dotLottie, web-features |
| **Total** | **55** | **14** | |

Installing the plugin downloads none of them. A source is fetched when needed (`design-sensei sources sync <id>`); all 55 together take about 0.9 GB on disk, with Astryx, ShaderGradient, Vengeance UI and React Bits the largest. The catalog, notes and recipes work without them. Full list: `design-sensei sources list` and [ATTRIBUTION.md](ATTRIBUTION.md).

## Licences

Upstream code is never committed to this repository or bundled with it. Every search result carries a licence status and a reuse class (a file's own, where it is recorded as being under other terms than its source):

| Reuse class | Meaning |
| --- | --- |
| `copy_with_attribution` | permissive licence: adapt and copy, keep the notice |
| `license_review_required` | custom terms (for example React Bits with its Commons Clause, or GSAP's own licence): read them; use the published package |
| `reimplement_only` | no licence granted: study the idea and write your own |
| `reference_only` | link and describe |
| `verify_first` | not yet checked: treat as reference only |

Licence detection is heuristic and this is not legal advice. Details: [docs/licensing.md](docs/licensing.md).

Downloaded files are data. The toolkit never runs their scripts, hooks or package installs, and some of them contain instructions written for AI agents, which the skill is told not to follow. See [SECURITY.md](SECURITY.md).

## Project settings

`design-sensei config init` writes a `.design-sensei.yaml` with every setting explained and switched off into your project. It is read from the working directory up to the directory with `.git`; settings for all projects go in `config.yaml` in the library home.

| Key | Default | Effect |
| --- | --- | --- |
| `design_variance`, `motion_intensity`, `visual_density` | 6, 5, 5 | guide the art direction; `recommend` uses the ones a file changes |
| `allowed_dependencies` | `minimal` | `none`, `existing`, `minimal`, `any` or a list; used by `recommend` and `eval` |
| `webgl_enabled` | `true` | `false` removes WebGL and 3D from `recommend`, unless the brief itself asks for it; `eval` reports their use as errors |
| `reduced_motion` | `respect` | `static_first` is stricter in `recommend` and `eval` |
| `preferred_frameworks` | `[]` | a soft preference in `recommend` |
| `performance_budget` | 200 KB JS, LCP 2500 ms, CLS 0.1, 1 WebGL canvas | `eval` can check only the canvas count; measure the rest in a browser |
| `eval_exclude` | `[]` | globs of files `eval` leaves out; tests, stories, fixtures and generated files are left out anyway |
| `source_acquisition_mode` | `on_demand` | or `full`, `offline` |
| `output_detail` | `normal` | `brief`, `normal` or `full` text output |

## Examples

* [examples/native-motion](examples/native-motion/README.md): scroll-driven animation, view transitions, popover with anchor positioning, container queries and OKLCH tokens, with no dependencies.
* [examples/glass-hero](examples/README.md): frosted glass in plain CSS.

## Repository layout

```text
.claude-plugin/     plugin and marketplace manifests, icon
bin/                the command on PATH while the plugin is enabled
commands/, agents/  plugin entry points
skills/             the design-sensei skill: SKILL.md, 18 references, 25 playbooks, config, scripts
catalog/            sources, patterns, licence ledger, schemas, token budgets
knowledge/          design styles, components, shaders, animations, recipes, pattern index (generated)
scripts/            command line modules (standard library only)
tests/  evals/      test suite; trigger and behaviour evals
docs/  examples/    documentation and examples
```

## Development

```bash
make check     # tests, strict catalog validation, index and attribution freshness, token budgets
make lint      # ruff and mypy (developer tools only; the toolkit has no dependencies)
```

Contribution rules: [CONTRIBUTING.md](CONTRIBUTING.md), formats: [docs/contributing.md](docs/contributing.md), releasing: [docs/publishing.md](docs/publishing.md), design: [docs/architecture.md](docs/architecture.md), problems: [docs/troubleshooting.md](docs/troubleshooting.md).

## Limitations

* **Platforms.** 0.3.0 was developed on Linux. CI runs it on Ubuntu and macOS (Python 3.9 to 3.14) and Windows (3.9 and 3.14). Windows skips the tests that need symlinks, signals or file permissions, and using the plugin in Claude Code on Windows has not been tried.
* **The skill itself.** Claude loading it on its own is not guaranteed; run `/design-sensei:design-sensei` to be sure. In one headless run per prompt it loaded for 21 of 22 design requests inside a small project and 5 of 5 plain "make me a website" requests, with no false triggers on 27 others; its description was written after seeing those prompts, so expect less on new ones. Two of the nine behavioural evals, the six commands and the reviewer agent were run headlessly. Nothing was tried in an interactive session or with competing design skills installed.
* **Judgement.** `eval` and the browser audit are heuristics. They can show that something required is missing, never that a design is good.
* **Recipes** were checked against the pinned source files. The native platform recipes and a selection of the animation, form, UI, 3D and shader recipes were run in headless Chromium. The Fancy-inspired recipes ran their own original code. No Magic UI, Vengeance UI or React Bits component was executed: the Magic UI, Vengeance UI wrapper and React Bits recipes ran against small stand-ins, the Vengeance install recipe ran only its import-check script, and the Vengeance gooey text hero was not run. Others were type-checked or read against source, and only some recipes record which in the file itself. Nothing was tested on real devices or in other browser engines.
* **Facts age.** Library behaviour, licences and Baseline status are as of the pinned commits. A weekly workflow reports upstream movement.
* **claude.ai and Cowork** do not install plugins that have a `bin/` directory; there, use the skill bundle from `design-sensei package-skill`.

## Licence

Original work in this repository: MIT, see [LICENSE](LICENSE). Upstream projects are not included, keep their own licences and are listed with their status in [ATTRIBUTION.md](ATTRIBUTION.md). Items marked "needs human review" in `catalog/licenses.yaml` need a person to read the upstream terms.
