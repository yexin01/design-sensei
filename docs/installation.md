# Installation

Design Sensei has two parts that you install separately on purpose:

1. **The toolkit** (plugin, skill, catalog, knowledge notes, CLI). Small, text only, safe to update.
2. **The source library** (optional): shallow clones of the upstream projects, at pinned commits, stored *outside* the toolkit. About 0.9 GB for all 55 downloadable sources; `design-sensei setup` downloads nothing by default.

## Requirements

| Needed | For | Notes |
| --- | --- | --- |
| Claude Code | the skill | plugin commands need a version that has `claude plugin ...` (0.3.0 developed against 2.1.358) |
| Python 3.9 or newer | the CLI | standard library only, no `pip install` |
| git 2.25 or newer | downloading sources | not needed to search the catalog |
| A browser tool (Playwright MCP, Chrome DevTools, a headless browser skill) | visual verification | optional; the skill says so when it is missing |

What has actually been tested:

* **0.3.0:** Linux, Python 3.9 to 3.14 (test suite), git 2.25, 2.30, 2.35, 2.43 and 2.56, Claude Code 2.1.358 (installing, updating from 0.2.0 and `claude plugin validate . --strict`). CI also runs it on Ubuntu, macOS and Windows.
* **0.1.0:** macOS on Apple silicon with Python 3.9.6 and 3.13, and in CI on Ubuntu and macOS with Python 3.9 to 3.13. `marketplace add` and `install` were run in an isolated configuration directory with Claude Code 2.1.295.
* **Windows:** CI runs the test suite (Python 3.9 and 3.14) and `bin\design-sensei.cmd` there; tests that need symlinks, signals or file permissions are skipped. The skill calls `scripts/design-sensei` by its `python3` shebang, and using the plugin in Claude Code on Windows has not been tried.

## Option A - plugin install (recommended)

From a clone of this repository:

```bash
git clone https://github.com/yexin01/design-sensei.git
claude plugin marketplace add ./design-sensei
claude plugin install design-sensei@design-sensei
claude plugin list          # design-sensei@design-sensei  Status: enabled
```

Inside a Claude Code session the same steps are `/plugin marketplace add ./design-sensei` and `/plugin install design-sensei@design-sensei`.
You can also add it by GitHub name, without cloning: `claude plugin marketplace add yexin01/design-sensei` (tried with Claude Code 2.1.358).
To try it for one session without installing, Claude Code documents `claude --plugin-dir ./design-sensei`.

The claude.ai web app and Cowork do not install plugins that have a `bin/` directory. There, use the portable bundle below.

What you get:

* the **skill** `design-sensei` (Claude may load it on its own for UI work; to be sure, run `/design-sensei:design-sensei`),
* the commands `/design-sensei:brief`, `style`, `audit`, `design-system`, `review` and `sources`, and a read-only `design-reviewer` agent ([plugin-entrypoints.md](plugin-entrypoints.md)),
* the command **`design-sensei`** on the Bash tool's `PATH` while the plugin is enabled (`bin/`),
* nothing is copied into your application. You never copy this repository into a project.

Update: `claude plugin marketplace update design-sensei`, then `claude plugin update design-sensei@design-sensei`, then restart Claude Code. Without the first command the second can report an old version as the latest.

Remove: `claude plugin uninstall design-sensei@design-sensei`. Uninstalling does not delete the source library (see below).

## Option B - skill only (no plugin)

```bash
git clone https://github.com/yexin01/design-sensei.git ~/src/design-sensei
mkdir -p ~/.claude/skills
ln -s ~/src/design-sensei/skills/design-sensei ~/.claude/skills/design-sensei   # personal skill, all projects
# or, for one project, the same two commands with <project>/.claude/skills
```

The launcher `skills/design-sensei/scripts/design-sensei` follows the symlink back to the clone, so catalog, knowledge notes and scripts are found. A skill folder that is *copied* instead of linked cannot find them, because they live outside `skills/design-sensei/`. Three ways out: build a self-contained copy ([Option B2](#option-b2---portable-bundle-copy-it-no-clone-needed), recommended when you want to copy), set `DESIGN_SENSEI_ROOT=~/src/design-sensei`, or clone to `~/.design-sensei/toolkit`. With none of them the launcher exits with code 4 and tells you so.

## Option B2 - portable bundle (copy it, no clone needed)

A bundle is the skill plus a private copy of everything it needs, in one folder. Copy or unzip it to `~/.claude/skills/` (or `<project>/.claude/skills/`) and it works, from any location, with nothing else installed except Python 3.9+.

```bash
# build it (from a clone), or download design-sensei-skill-<version>.zip from a GitHub release
design-sensei package-skill --zip        # -> dist/design-sensei/ and dist/design-sensei-skill-<version>.zip (+ .sha256)
mkdir -p ~/.claude/skills                                # without the folder, cp would put the files one level too high
cp -R dist/design-sensei ~/.claude/skills/               # personal skill, all projects
# or:  unzip design-sensei-skill-<version>.zip -d ~/.claude/skills/
# or, for one project, the same two commands with <project>/.claude/skills

~/.claude/skills/design-sensei/scripts/design-sensei doctor --brief      # toolkit: .../design-sensei/toolkit
```

`package-skill [--out DIR] [--zip]` writes `DIR/design-sensei/` (default `DIR` is `dist/` in the checkout, which is git-ignored) and, with `--zip`, `DIR/design-sensei-skill-<version>.zip` plus its `.sha256`. A zip is meant to be passed on, so it is built from committed files only. It is also available as `python3 scripts/build_portable_skill.py`. Run it from a clone or plugin checkout, not from a bundle.

What the folder contains (about 320 files, 3.5 MB; the zip is about 1.3 MB):

```
design-sensei/
  SKILL.md  references/  patterns/  config/  scripts/design-sensei    the skill, exactly as in skills/design-sensei/
  toolkit/
    bundle.json           marks this toolkit as a bundle (see "Where the library lives")
    catalog/  knowledge/  registry, schemas, pattern catalog, notes, generated pattern index
    scripts/              every Python module of the command line (standard library only)
    docs/  examples/glass-hero/   user documentation and the original example
    LICENSE  ATTRIBUTION.md  NOTICE  CONTRIBUTING.md  SECURITY.md
```

What it never contains: the upstream source clones (`sources/`), local state (`.state/`), git data, tests, plugin manifests, secrets, caches, and anything the repository's `.gitignore` matches. If a stray secret-like or ignored file sits inside an included folder, the build **stops with an error** instead of quietly skipping it, and nothing is written. Upstream code is downloaded on demand into `~/.design-sensei/sources/`, as with every other install.

How it works:

* **Finding the toolkit.** The launcher tries, in order: `$DESIGN_SENSEI_ROOT`, the repository layout (three levels above the launcher: git checkout and plugin install), `<skill folder>/toolkit`, `~/.design-sensei/toolkit`. A symlinked bundle is resolved to its real folder first.
* **Where the library lives.** A bundle keeps the source library and state in `~/.design-sensei/` (or `$DESIGN_SENSEI_HOME`, or `--home`), never inside the skill folder, which may be read-only and is replaced when you update. `doctor` prints "portable skill bundle" as the reason. The folder is never written to while it runs.
* **One mechanical change to the Markdown.** In the repository the skill folder sits two levels below the root, so skill files reach notes with paths such as `../../../knowledge/...` (in `references/` and `patterns/`) or `${CLAUDE_SKILL_DIR}/../../catalog/...` (in `SKILL.md`). Those paths cannot work from a copied folder, so the build rewrites every relative path that climbs out of the skill folder to a top-level repository item (`catalog`, `knowledge`, `docs`, `examples`, `scripts`, `ATTRIBUTION.md`, `LICENSE`) so that it points into the bundled toolkit: `../../../knowledge/x.md` in `patterns/` becomes `../toolkit/knowledge/x.md`, and `${CLAUDE_SKILL_DIR}/../../catalog/patterns.yaml` becomes `${CLAUDE_SKILL_DIR}/toolkit/catalog/patterns.yaml`. Nothing else is changed in any file, the sources in the repository are never touched, and the build fails if a relative Markdown link in the skill or the knowledge notes does not resolve (a dead link in the bundled `docs/` only prints a warning). Everything the launcher and `${CLAUDE_SKILL_DIR}/scripts/design-sensei` do is unchanged.
* **Reproducible.** Entries are sorted, timestamps are fixed (1980-01-01), permissions are normalised (0644, the launcher 0755). The same checkout gives a byte-identical zip with the same Python and zlib; compare the `.sha256`.

Verify a copy: `design-sensei doctor --brief`, `design-sensei catalog validate --strict` and `design-sensei search "liquid glass"` all work from the installed folder with `DESIGN_SENSEI_ROOT` unset.

Limits: a bundle is a skill, not a plugin. It does not put `design-sensei` on the Bash tool's `PATH` (the skill calls `${CLAUDE_SKILL_DIR}/scripts/design-sensei`) and carries none of the plugin's other components. It is a snapshot: update it by building or downloading a newer bundle and replacing the folder (your library in `~/.design-sensei/` is untouched). The bundle's documentation folder includes `examples/glass-hero/` only; the other example is in the repository. Tools that unpack zips without Unix permissions (some GUI archivers, Python's `zipfile.extractall`) drop the launcher's executable bit; `doctor` reports it, and `chmod +x ~/.claude/skills/design-sensei/scripts/design-sensei` fixes it. On Windows CI builds and runs a bundle; using one in Claude Code there has not been tried.

## Option C - command line only

```bash
git clone https://github.com/yexin01/design-sensei.git
cd design-sensei
./bin/design-sensei doctor
./bin/design-sensei search "liquid glass button"
```

Add `bin/` to your `PATH` if you want to type `design-sensei` anywhere.

## The source library

`design-sensei setup` creates the library folder, validates the catalog and builds the file index. It downloads **nothing** unless you ask:

```bash
design-sensei setup                      # light: catalog, notes and search only
design-sensei setup --sources lenis,gsap # a few sources
design-sensei setup --full               # all 55 downloadable sources (about 0.9 GB)
design-sensei sources sync react-bits    # add one later, on demand
design-sensei sources status             # present / at pin / modified / missing
```

After updating the toolkit, pins may have moved. Bring existing checkouts to them with `design-sensei sources sync --all` (it also downloads anything missing; name ids to update only those). Checkouts you have edited are left alone.

Where the library lives (first match wins):

| Order | Location | When |
| --- | --- | --- |
| 1 | `--home DIR` | explicit |
| 2 | `$DESIGN_SENSEI_HOME` | environment variable |
| 3 | `<repository>/sources/` | the toolkit runs from a git checkout: your clone in options B and C, and also a plugin installed from a local clone, which Claude Code runs from that clone. The folder is git-ignored; `git clean -x` deletes it |
| 4 | `~/.design-sensei/sources/` | plugin installed by GitHub name, [portable bundle](#option-b2---portable-bundle-copy-it-no-clone-needed) (always, because it carries a `toolkit/bundle.json` marker) or any copy without `.git` |

`design-sensei doctor` prints the location it chose and why. Set `DESIGN_SENSEI_HOME=~/.design-sensei` to keep the downloads out of your clone. An installed copy never holds the library itself, because Claude Code replaces plugin directories on every update and a skill folder can be read-only.

Sources are cloned shallow (`--depth 1`) at the exact commit pinned in `catalog/sources.yaml`; large repositories use a sparse checkout. Fourteen catalog entries are websites, articles or restrictively licensed projects and are never downloaded. See [source-management.md](source-management.md).

### Source acquisition modes

Set `source_acquisition_mode` in `config.yaml` in the library home (all projects) or the project's `.design-sensei.yaml`:

| Mode | Behaviour |
| --- | --- |
| `on_demand` (default) | the skill asks to download a source when a pattern needs it (the command needs your permission) |
| `full` | you expect everything to be present; `doctor` reports what is missing |
| `offline` | `setup` and `sources sync` never touch the network; existing sources keep working. A project's file can turn this on but cannot turn off what you set for all projects |

## Using it in another application

1. Open Claude Code in your application. Nothing needs to be copied or installed into it.
2. Optional: `design-sensei config init` writes a `.design-sensei.yaml` in which every setting is explained and switched off (design variance, motion intensity, visual density, allowed dependencies, performance budget, WebGL on/off, reduced-motion policy). Settings are read from the working directory up to the first directory holding `.git`, never from above your home directory.
3. Ask for UI work ("redesign the landing page hero with a liquid glass look"). The skill inspects the project, writes down the art direction, searches the catalog, implements, and verifies what it can.

## Removing everything

```bash
claude plugin uninstall design-sensei@design-sensei
claude plugin marketplace remove design-sensei
rm -rf ~/.claude/skills/design-sensei   # a portable bundle or a skill symlink
rm -rf ~/.design-sensei          # the downloaded sources and state (your choice; it is a cache)
# installed from a local clone: the downloads are in sources/ and .state/ of that clone
```
