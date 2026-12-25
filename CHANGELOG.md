# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-25

### Upgrade notes

- **Update your downloaded sources.** Ten sources moved to new commits. Run `design-sensei sources sync --all`, or `sources sync <id>` for the ones you use. It moves clean checkouts to the new pins and leaves locally modified ones untouched.
- **`sources sync` needs ids or `--all`.** With neither it exits 2 and downloads nothing.
- **Disk use.** A full library is now about 0.9 GB (it was about 300 MB). Downloading only the sources you use is the default.
- **Project settings are found differently.** `.design-sensei.yaml` is read from the working directory up to the nearest directory that contains `.git`, or up to your home directory when there is none. A file in your home directory no longer applies inside a repository; put settings for all projects in `config.yaml` in the library home.
- **`eval` can report more.** It was rebuilt with more rules, so a project that passed before may now show findings or exit 1. Existing rule ids are unchanged.
- **Licence scope changed for React Bits.** Its Commons Clause condition now also covers the React Bits tools, sounds and exports made with the tools.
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
- `evals/`: 40 trigger queries and 9 behavioural evals. They were not re-run for this release (see Known limitations in the README).
- An example built on native platform features (`examples/native-motion/`).
- `make check`, `make lint` (ruff and mypy), `pyproject.toml`, `bin/design-sensei.cmd`, a non-blocking Windows CI job and `claude plugin validate` in CI.

### Changed

- SKILL.md rewritten around modes, tiered gates (floor, reflex, finish), a material inventory, a required divergence step and a closing report of what was and was not verified. Its description was rewritten again and its triggering has not been re-measured.
- References rewritten to teach a method instead of one house look; playbooks refreshed.
- `recommend` ranks by intent, industry, mood and audience using new `fit` metadata, drops poor fits, keeps intense motion and heavy GPU styles out of calm and accessibility briefs, and applies the dials set in a configuration file.
- `design-reviewer` can only read files; it returns a ship, fix or rebuild verdict with at most 8 findings, from evidence the caller supplies.
- `sources status` gained `--markdown` (a drift report), `--fail-on-drift`, and compare links in `--json` output.
- `eval` judges reduced motion per rule and per file instead of accepting one media query anywhere in the project.
- `astryx-theme-presets` is filed as a design system and `taste-skill-three-dials` as a workflow.

### Fixed

- `eval`: arrow functions in JSX attributes, SVG `<image>`, commented code, partials and `border-top-color` raised false errors; words in comments raised provenance findings; unsupported files reported a clean scan.
- `search`: a query with no searchable words returned the whole catalog; `--content` hits were cut off by `--limit`; `--limit` below 1 was accepted.
- The YAML and JSON Schema readers: several silent mis-parses and accepted invalid input.
- CLI failures (encodings on Windows-style terminals, bad directories, closed pipes) print one line instead of a traceback; `--debug` shows it.
- `doctor` reports unreadable paths as failed checks instead of stopping.
- Ctrl-C during a parallel download stops it promptly.
- The licence scanner recognises the zlib licence.

### Security

- A catalog URL beginning with `--upload-pack=` could run a shell command through `sources status --check-upstream`. URLs, refs and commit ids are now validated and passed after `--`.
- With `GIT_DIR` set, or a broken checkout inside a repository, `sources sync` could move that repository's `HEAD`. Git environment variables are ignored and git cannot climb into an enclosing repository.
- `design-sensei read`, which the skill pre-approves, followed a symlinked note outside the toolkit. Reads stay inside the toolkit and library, and git internals and secret-looking files are refused.
- Only `https` and `ssh` transports are used for downloads; hooks, submodules and LFS filters stay off.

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
