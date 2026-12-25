# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-25

### Upgrade notes

- **Refresh the marketplace before updating the plugin:** `claude plugin marketplace update design-sensei`, then `claude plugin update design-sensei@design-sensei`, then restart. The second command alone can report 0.1.0 as the latest.
- **Update your downloaded sources.** Ten sources moved to new commits. Run `design-sensei sources sync --all`, or `sources sync <id>` for the ones you use. It moves clean checkouts to the new pins and leaves locally modified ones untouched.
- **`sources sync` needs ids or `--all`.** With neither it exits 2 and downloads nothing.
- **Disk use.** A full library is now about 0.9 GB (it was about 300 MB). Downloading only the sources you use is the default.
- **Project settings are found differently.** `.design-sensei.yaml` is read from the working directory up to the nearest directory that contains `.git`, or up to your home directory when there is none. A file in your home directory no longer applies inside a repository; put settings for all projects in `config.yaml` in the library home.
- **`eval` can report more.** It was rebuilt with more rules, so a project that passed before may now show findings or exit 1. Existing rule ids are unchanged.
- **Licence scope changed for React Bits.** Its Commons Clause condition now extends to React Bits' tools and sounds and to exports made with the tools.
- **Taste Skill was split upstream.** The older style skills are now the source `taste-skill-classics` and the image generation skills `imagegen-skills`; `taste-skill` tracks version 2.6.0 with a sparse checkout.

### Added

- `recommend --explain`: the signals behind each result. `recommend` also says "no confident match" and lists the closest options instead of guessing.
- `design-sensei contrast FG BG [--target N]`: WCAG 2.x contrast for hex, named, `rgb()`, `hsl()`, `hwb()`, `oklab()` and `oklch()` colours, with a passing lightness suggestion.
- `eval`: 73 rules in 9 categories (including advisory "AI-slop" tells), computed contrast for colours it can resolve, `--fail-on`, `--select`, `--ignore`, `--rules`, `--format text|json|sarif|github` and `design-sensei-ignore` comments.
- A dependency-free browser audit snippet (`skills/design-sensei/scripts/browser-audit.js`) for overflow, contrast, tap targets, images, focus, headings, names, motion and fonts.
- `design-sensei read`: quick cards, `--toc`, `--section`, `--max-tokens` and `--lines` with a licence header, so notes, references and recipes are read in parts.
- `--detail brief|normal|full` and the `output_detail` setting for `recommend` and `search`.
- `design-sensei tokens [--budget-check]` with budgets in `catalog/token-budgets.yaml`, enforced by tests.
- `design-sensei package-skill [--zip]`: a self-contained skill bundle.
- `design-sensei recommend`: a primary and supporting style, patterns, a licence gate, a fallback and next steps.
- Plugin commands `/design-sensei:brief`, `:style`, `:review`, `:audit`, `:design-system` and `:sources`, a read-only `design-reviewer` agent, and a plugin icon.
- Skill references for anti-slop tells, the critique loop, modern CSS (with Baseline status) and redesigning existing UIs, and ten playbooks (forms, states, tables, pricing, content pages, app shells, copy, imagery, theming, internationalisation).
- Knowledge: an anti-slop field guide and process notes, a UI stack decision guide, a WebGPU readiness note, native platform patterns (view transitions, scroll-driven animation, popovers and anchor positioning), WebGPU and 3D notes, motion engines and UI kits, and more recipes.
- Sources: 51 more upstream sources (18 to 69 in total, 55 of them downloadable), covering design-intelligence skills and formats, UI kits and component primitives, animation engines, 3D, shader and platform projects, and several link-only references.
- 12 design-style notes (40 in total).
- `evals/`: 54 trigger queries, with measured trigger rates, and 9 behavioural evals, two of which were run once (no outcomes recorded).
- An example built on native platform features (`examples/native-motion/`).
- `make check`, `make lint` (ruff and mypy), `pyproject.toml`, `bin/design-sensei.cmd`, a Windows CI job and `claude plugin validate` in CI.

### Changed

- SKILL.md rewritten around modes, tiered gates (floor, reflex, finish), a material inventory, a required divergence step and a closing report of what was and was not verified. It now requires the references to be opened before writing, and its description was rewritten and measured (see `evals/results-trigger.md`).
- References rewritten to teach a method instead of one house look; playbooks refreshed.
- `recommend` ranks by intent, industry, mood and audience using new `fit` metadata, drops poor fits, keeps intense motion and heavy GPU styles out of calm and accessibility briefs, and applies the dials set in a configuration file.
- `design-reviewer` can only read files; it returns a ship, fix or rebuild verdict with at most 8 findings, from evidence the caller supplies.
- `sources status` gained `--markdown` (a drift report), `--fail-on-drift`, and compare links in `--json` output.
- `eval` judges reduced motion per rule and per file instead of accepting one media query anywhere in the project.
- `astryx-theme-presets` is filed as a design system and `taste-skill-three-dials` as a workflow.
- `contrast` and `eval` judge OKLab and OKLCH colours outside sRGB by the worse of clipping and gamut mapping; `contrast --json` adds `out_of_srgb`, `ratios` and `schemes` (the light and dark values of `light-dark()`).
- `eval --json` adds `unverified`, `skipped` and `skipped_files`; it exits 2 when nothing could be scanned, skips and names files with more than 20,000 elements or style blocks, and counts contrast it cannot resolve instead of guessing.
- `recommend` returns fewer patterns: one generic word or a keyword collision no longer qualifies a pattern, and "don't use X" rules X out.
- `read` substitutes the skill directory, resolves every id the skill mentions and refuses library paths that link outside the library.

### Fixed

- `eval`: arrow functions in JSX attributes, SVG `<image>`, commented code, partials and `border-top-color` raised false errors; words in comments raised provenance findings; unsupported files reported a clean scan.
- `search`: a query with no searchable words returned the whole catalog; `--content` hits were cut off by `--limit`; `--limit` below 1 was accepted.
- The YAML and JSON Schema readers: several silent mis-parses and accepted invalid input.
- CLI failures (encodings on Windows-style terminals, bad directories, closed pipes) print one line instead of a traceback; `--debug` shows it.
- `doctor` reports unreadable paths as failed checks instead of stopping.
- Ctrl-C during a parallel download stops it promptly and can no longer hang the command or start new downloads; pressing it again after a second kills a `git` that ignored the first.
- On Windows, compact `search` and `recommend` output repeated the whole folder of every source file.
- The licence scanner recognises the zlib licence, keeps copyright lines that carry no year and reads NOTICE and nested package licence files.
- Second review: `recommend` no longer lets a question rule out its own subject and says why when it returns nothing; `eval` counts what it cannot judge instead of guessing or skipping it (`unverified` counts are higher), and large or unusual files no longer exhaust time or memory; the browser audit reports what its size limits left out; `search` accepts several words.
- Found by adversarial review before release: `eval` invented contrast failures from guessed backgrounds, could hang on small hostile files and echoed terminal control characters; a project's own `LICENSE` hid PROV-001; the browser audit misjudged overlapped and SVG text and skipped shadow roots.
- Recipes that got their first browser run showed live reduced-motion, focus, scrolling and crash defects; see each recipe's status line for what was and was not run.
- Found by a second review before release: wording taken from restricted sources, in the React Bits catalog table and in shorter runs across notes and catalog entries, was rewritten; the `animateView` recipe ran no transition, the gravity pile ignored new labels of the same count, the scroll reveal left the last cards faded and the popover note promised focus back after an outside click; missing copyright lines, a verification claim and several other facts were corrected.

### Security

- A catalog URL beginning with `--upload-pack=` could run a shell command through `sources status --check-upstream`. URLs, refs and commit ids are now validated and passed after `--`.
- With `GIT_DIR` set, or a broken checkout inside a repository, `sources sync` could move that repository's `HEAD`. Git environment variables are ignored and git cannot climb into an enclosing repository.
- `design-sensei read`, which the skill pre-approves, followed a symlinked note outside the toolkit. Reads stay inside the toolkit and library, and git internals and secret-looking files are refused.
- Only `https` and `ssh` transports are used for downloads; hooks, submodules and LFS filters stay off.
- `read --home` could print any file through a symlinked `sources/` directory, a long heading line could stall indexing, and a project config linking outside the project was echoed. All three are closed.
- `sources status` and `list`, which are pre-approved, could run commands named in a downloaded checkout's git settings when pointed at a hostile library with `--home` (present since 0.1.0). Settings are no longer run, and checkouts that sync did not configure are left alone.
- On Windows a `git.exe`, `py.bat` or `python.cmd` in the current folder could be picked up. `git` now comes only from absolute `PATH` entries and the `.cmd` launcher skips the current folder.

## [0.1.0] - 2026-10-09

### Added
- Claude Code plugin and single-plugin marketplace (`.claude-plugin/`), validated with `claude plugin validate --strict`.
- The `design-sensei` skill: inspect, art-direct, discover, implement, verify workflow with on-demand references and pattern playbooks.
- Source registry for all 18 requested upstream sources (15 git repositories, 3 websites/articles) with exact pinned commits, license status and redistribution status.
- `design-sensei` command line: `setup`, `sources list|sync|status|show`, `index build`, `search`, `catalog validate`, `licenses check|scan|report`, `doctor`, `config show|init`, `eval`.
- Non-destructive, resumable source sync with pinning, sparse checkout, retries, offline mode and disk-space guard.
- Deterministic file index of downloaded sources, ranked search over patterns, notes and files, license-aware results.
- License detection heuristics, review ledger (`catalog/licenses.yaml`) and generated `ATTRIBUTION.md`.
- Knowledge base: design-style taxonomy, component, shader and animation notes, implementation recipes and a generated pattern index.
- Static design evaluator (`eval`) and evaluation rubric.
- Test suite (unit and integration, local git repositories, no network) and GitHub Actions workflows.
