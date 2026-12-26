# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-26

Every part of 0.1.0 and 0.2.0 was reviewed again by trying to break it. This release is mostly the result: corrections, and a few things removed because they were wrong too often.

### Upgrade notes

- **Refresh the marketplace first,** as before: `claude plugin marketplace update design-sensei`, then `claude plugin update design-sensei@design-sensei`, then restart.
- **A clone of 0.2.0 needs a reset, not a pull.** The history of `main` since 0.1.0 was rewritten into one line for this release. In such a clone run `git fetch origin && git reset --hard origin/main` (this drops commits of your own there), or clone again. An installed plugin updates as usual.
- **`eval` has no 0-100 scores any more** and its JSON says `schema_version` 3. They were a weighted count of findings, so one noisy rule moved them and a high score said nothing about the page. Rules ART-001, SLOP-003 and SLOP-008 are gone; ART-002, PERF-003, RESP-002 and SLOP-013 report only when `--select` names them (`--select all` takes every rule).
- **Two more exit codes.** `5`: a bug in the tool, which used to look like findings. `141`: the program reading the output left before it had all of it (`eval ... | head`), which used to look like success.
- **`eval` exits `3` when files were left out** because of their number, their size or an error. It exited `0`, as if everything had been checked. The limit is 5,000 files now instead of 600, and what you leave out with `--exclude` does not count.
- **`recommend --json` has no `query` field any more,** and `search --framework X` shows what works with X, plain CSS included, not only what names it.
- **The same brief can get another style or other patterns** than in 0.2.0, see below. `recommend` can also list fewer than `--limit`: it used to fill the rest with whatever the chosen style mentions.
- **Check what you copied from Vengeance UI.** Nine of its components say in their header that they are ported from other people's demos, with no licence stated: search-modal, verse-cards, circular-gallery, music-player, awwwards-nav, highlight-grid, animated-footer, interactive-particles, wave-grid-background. 0.2.0 called them free to copy.

### Added

- `recommend` prints an `understood:` line: what it took from the brief, the options and the settings, with the effects and packages it takes for wanted. Check it first; a brief is read by rules, and they can be wrong.
- `recommend --avoid gradients,brutalism,gsap`: what must not come back, whatever the brief says. It takes styles, effects, moods, libraries however they are written ("three.js", "magic ui") and the id of a single pattern. The skill and the commands put there what you refuse.
- `recommend` knows the everyday kinds of site: 90 of 141 plain requests ("website for a plumber", "a to-do app") got no style, most of them no patterns either; now it is 10. Services and sports are new domains, and ages ("over 65") are read as an audience.
- `read`, `search`, `recommend` and `sources show` state the licence of a file where it differs from that of its source. The catalog records such files for 16 sources (`license_exceptions`): share-alike data, CC BY icons, vendored libraries, fonts, ported shaders and components.
- `contrast` takes several colour pairs in one call.
- `eval --exclude` and the setting `eval_exclude`. Tests, stories, fixtures and generated files are left out of a folder by themselves, and counted.
- `--online` for `setup` and `sources status`, as `sources sync` had it.
- `catalog validate` checks the links, anchors, ids, cited files and cited line numbers of all Markdown, and that what the catalog says about a licence agrees with what the licence scan found.
- CI also runs Python 3.14 and the browser audit in Chromium.

### Changed

- **Reading a brief** has one place and one rule for refusals. In 0.2.0 "anything but brutalism" gave brutalism and "glassmorphism is overdone" gave glassmorphism, while "glass vases" and "three plans" picked a glass and a 3D style. Now 465 ways of refusing something, 198 of welcoming it and 92 of only mentioning it are tested with a style, an effect and motion, from "drop the X" to "can't have too much X", and more than 900 whole briefs with what they ask for; the ones known to be misread are marked. On the last set of new phrases, written by somebody who had not seen the rules, this version took 5 % of the refusals for wishes at first sight (0.2.0: 66 %). In the whole briefs of that set it got 10 % of the refused things wrong (46 %), left out 14 % of the wanted ones (12 %) and took about half of what was only mentioned for wanted (95 %); the misreadings found were fixed afterwards, and new wording will bring new ones. So `--avoid` stays the sure way to rule something out. A style or effect refused by one name is refused under its others ("no glassmorphism" covers "frosted glass"), and "video testimonials, not a video background" rules out the background only. A "no" is dropped only when the words around it show that it refuses nothing ("why won't the drawer open"), and a look counts as asked for only in a noun phrase, next to a word that wishes or in a sentence about the page. What is mentioned otherwise ("our current site is brutalist", "the last agency suggested parallax", "is neumorphism still a thing?") is left out, and a note says so. A word of a company name ("Bold Accounting LLP") or of a trade ("sound engineer") counts for nothing. "Not too corporate" asks for less of it, not for the opposite. "No page load animation" leaves out one kind of motion, not all of it, and "no JavaScript" leaves the CSS patterns. An option wins over the brief, the brief over the settings. A style asked for by name stays although it suits the audience badly, with a warning. For emails, print, slides, logos and native apps no web patterns are listed. What was refused and nothing can be sorted by ("no comic sans") is said, so that somebody checks it.
- **What a site gets when only its subject is known** is a choice now, held by 170 reference briefs, not the accident of a list's order: neumorphism was the default for robotics, a drifting gradient for AI products, Art Deco for weddings. A landing page gets the patterns its subject needs instead of the same three animation libraries, and none that need React when nothing says that the page uses it.
- **Settings:** `config init` writes every setting switched off. The old file repeated all defaults, which `recommend` took for wishes: a quarter of our test briefs got another style. A dial now counts only when it differs from its default, so existing files need no change. A project file that sets one limit of `performance_budget` keeps the others.
- **Offline mode** works the same in every command: `--offline`, then `--online`, then `DESIGN_SENSEI_OFFLINE`, then the settings. A project's file can turn it on, not off, and settings with a mistake stop the command instead of counting as "online".
- **`eval` reports what it can know.** What caused wrong findings in a sample of real projects is fixed: focus styles drawn by a wrapper, a pseudo-element or a component library; images that reserve their space by CSS, by a style kept in a constant or by a rule for wherever they end up; motion that is paused, covered by a rule elsewhere or ended by a mark on the page (`html[data-motion="reduced"] *`); colours, sizes and pages it cannot resolve; budgets summed over a whole site instead of per page; framework bindings read as missing attributes; motion behind a named media query, a mixin or a Tailwind variant; focus styles that come from a constant, a mixin, a script or a state kept by one; the options of a list that takes the keys itself; labels that a combo box, picker or form row gives its fields; text kept for screen readers; icon fonts; `"#" + id`. `design-sensei-ignore` counts only inside a comment. Options that would check nothing or contradict each other are refused.
- **`eval` finds what it missed:** a focus style that draws nothing (`ring-0`, a transparent outline or ring, a shadow without size, `transform: none` where nothing was moved) or only changes the text colour, and one switched off for `.touch-card`, which is no way of using the page; a `Button`, `IconButton` or `Link` component that shows only an icon, from the usual packages or a folder of icons, and an `Input` or `TextField` with a placeholder and no label, also inside a `FormProvider` or an `EmojiPicker`; small buttons sized by a class; fixed widths in Tailwind classes and inline styles; motion of styled-components; a positive `tabindex` on a control that has a name; a single dead `href="#"`; folders called `build` or `vendor` that are pages of the site or part of its source. TECH-005 asks for `color-scheme` on dark pages and themes only.
- **The browser audit** sees focus styles that React, Vue and their component libraries set a moment after the focus; 0.2.0 reported every control of such a page. It also sees those that an animation draws and those shown on a box further away or before the control, and does not count one that cannot be seen, nor what a page does by itself: tickers, carousels, news that arrive, a field that turns red when it is left. It leaves the page as it was: every focus is followed by a blur, for scripts that count or switch on both, and a style that a script sets up to a quarter of a second later is taken away again. A dialog that the focus opens is closed and named in `closedDialogs`, one that the page opens by itself later stays, and what it covers counts as not checked, as do the controls for which no time was left after ten seconds. It measures the text of form fields, looks into the animations of shadow roots, and afterwards Tab starts at the top of the page again. It knows forced colours, dark colour schemes, right-to-left pages, enlarged hit areas and closed drawers, leaves hidden content out, and counts what it cannot measure, such as text that has not faded in. A page that breaks one check no longer hides the others.
- **The skill** has a short path for small fixes, asks for a surprising direction only where one is wanted (not in dashboards, documents or an existing design system), and fixes findings in the files it changed instead of in the whole project.
- **`sources sync`** prints each result when it is there and exits `4` when nothing could be downloaded because of the network. `sync` and `setup` create the file index themselves. `sources status` and `doctor` know the state `other_folders` and give the reason for the others.
- `package-skill` puts the new bundle in place in one step, only from committed files with `--zip`, and refuses when the folder holds a file that no bundle put there. It used to delete the folder first.
- open-design is `license_review_required`: its licence file is not the standard text it is named after.

### Removed

- The recipes `scroll-progress-css-first` (now part of `native-scroll-reveal-and-progress`) and `gsap-official-skills-routing` (now in `knowledge/animations/gsap-skills.md`).
- The undocumented `--root` option. Only the variable `DESIGN_SENSEI_ROOT` names another copy of the toolkit.

### Fixed

- **An update that was stopped half-way** left the source "locally modified" or locked for good. An update is a new download now that takes the place of the old folder once it is complete, so a stop at any point changes nothing. It also checks the free disk space, and starts again when the connection is lost.
- **`sync` could lose your own work in a checkout:** commits that were on no branch, and files that the source's `.gitignore` names. A checkout with changed files is left alone as before. Whatever else you added to one (files, commits, branches, stashes) now stays in the old folder, which is kept as `<id>.old-<time>`; in 0.2.0 added files stayed where they were. One with linked worktrees is not updated while they exist, because it would break them. `doctor` names the folders of a sync that was stopped, and how to finish it.
- Git settings of the user (split index, shared repositories, template folder, attributes, filters, no symbolic links, SHA-256 or reftable by default) broke downloads or made them look modified; so did checkouts of 0.1.0 made with `core.autocrlf=true`, the default of Git for Windows, and a source whose own attributes ask for a conversion that its files do not follow. Every file is now exactly as upstream committed it.
- Sources limited to some folders: updated on every sync when the folders were listed with a slash, twice or inside each other; reported as updated when they could not be completed; not downloadable with git 2.25 and 2.26, or with a folder called `[slug]`. After a change of the list, the file index and `catalog validate` went by the old one.
- A source whose default branch is gone took the remote's present default branch without saying so.
- Ctrl-C, a closed terminal, `timeout` or a closed pipe during downloads lost the record of what had arrived or left temporary folders behind.
- The file index: two runs at the same time lost each other's entries, and a damaged index or a file name that is not UTF-8 stopped it. With a full library `sources list` and `index build` are several times faster.
- Error messages quote the line in which git says what went wrong instead of its last line. HTTP 403 and 404 and certificate errors are not retried, and a repository with "tls" in its name is not a network problem.
- Commands stopped with an exception for accounts without a home directory, and `doctor` when git was missing and a source had been left half downloaded.
- `eval`: a stray brace could take 500 MB, a few patterns (deeply nested styles among them) took quadratic time, and an odd colour ended the run. A file that cannot be analysed is named, and the rest is still checked.
- `search` filters were case sensitive, did not apply to notes and files without saying so, accepted misspelt values in silence, and `--no-webgl` dropped CSS patterns while it kept some that need a canvas. `search --facets` ignored the words of the query. In `recommend`, words such as "number", "fancy" and "model" no longer find the libraries of that name. `read` keeps to its budget in every mode.
- **Licence checks** took a text for MIT or Apache when it only contained most of it, so an added condition went unseen, and `licenses scan --write` could turn a changed licence into a clean check. Only an unaltered text is recognised now; everything else asks for a person. The checks refuse ids they do not know instead of checking nothing.
- **Recipes** read the browser while rendering on a server, ignored a reduced-motion setting changed on an open page, did not recover from lost WebGL contexts and failed loads, hid content in print and without JavaScript, went the wrong way in right-to-left pages, split joined scripts such as Arabic into letters, had text below 4.5:1 and broke when used twice on a page.
- Thirteen patterns named the wrong packages. Several values in the references were wrong or disagreed: line length in `ch`, display sizes that did not grow with zoom, the pixel ratio cap, `line-clamp`.
- A library whose `sources` folder is a link to another disk works when it is your own.

### Security

- **The plugin's commands could read any file on the computer without asking.** Commands and skill now pre-approve only the toolkit's own folder. That also ends the question for every reference the skill opens, which made it work without them in headless runs.
- `--root` could have made a pre-approved command contact hosts listed by a project's own catalog.
- With a home directory kept in git, a project's settings file could link to a private file there, and the error message quoted it.
- An 84 KB settings file in a project could keep a command busy for many seconds.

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
