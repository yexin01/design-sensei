# Licensing and attribution

> Everything on this page is a description of how this project treats licenses. It is **not legal advice**. License detection in the tooling is a heuristic text match; anything it cannot recognise, or that looks restrictive, is flagged for a person to read.

## Scope of this repository's own license

The original work in this repository (scripts, plugin, skill, schemas, catalog metadata, knowledge notes, recipes, playbooks, documentation) is MIT licensed, see `LICENSE`.
It does **not** contain upstream code. Upstream projects are never committed here; each keeps its own license and copyright notices in the clone on the user's machine, and the generated [`ATTRIBUTION.md`](../ATTRIBUTION.md) lists them.
Knowledge notes describe upstream projects in their own words and cite files by path (`source-id:path`). Recipes contain original code that calls public APIs. Short quotations (at most about eight lines, with a citation) are used only from permissively licensed sources.

## What is recorded for every source

In `catalog/sources.yaml`: URL, name, license identifier, `license_status`, `redistribution_status`, attribution line, acquisition method, pinned commit, last-checked date, notes, and `license_exceptions` (see below).
In `catalog/licenses.yaml` (written by `design-sensei licenses scan --write`): the license files found at the pinned commit with their SHA-256, copyright lines, license fields declared by package manifests, the commit that was reviewed, restrictions, and a review status.

### `license_status`

| Value | Meaning |
| --- | --- |
| `verified` | the license text was found at the pinned commit and matches the SPDX identifier |
| `custom_terms` | non-standard or modified license text: read it |
| `proprietary_terms` | terms restrict redistribution (for example a paid product) |
| `not_found` | no license or terms found: all rights reserved by default |
| `pending_verification` | not inspected yet |
| `unknown` | inspected, but the situation could not be decided (for example MIT declared in a README but no license file) |

### `redistribution_status` and the reuse class shown by search

| `redistribution_status` | Reuse class | What it means for your project |
| --- | --- | --- |
| `redistributable_with_notice` | `copy_with_attribution` | permissive license: adapt and copy, keep the copyright and license notice, list the project in `THIRD_PARTY_NOTICES.md` |
| `license_specific` | `license_review_required` | custom terms: read `design-sensei sources show <id>` and the upstream license; use the published package rather than copying source; never bundle or republish |
| `unresolved` | `reimplement_only` | no license granted: study the idea, write your own code |
| `reference_only` | `reference_only` | link and describe only |
| `pending_verification` | `verify_first` | treat as reference-only until checked |

A pattern's reuse class is the most restrictive class among its sources. Patterns that are project-authored guidance show `original`.

### Parts under other terms

A source's licence rarely covers every file in it: fonts, icons, vendored libraries and shader snippets often bring their own. `license_exceptions` lists the parts that were found, each with a `path` (a file or folder, relative to the source), a `license` (an SPDX identifier, or `NOASSERTION` when the file states no standard licence) and a one-line `note` saying what the file itself says. They appear in `ATTRIBUTION.md`, in `knowledge/pattern-index/by-source.md` and in the output of `sources show`, `licenses check --verbose` and `licenses scan`. `read` and `search` state such a file's own licence and reuse class instead of its source's. A pattern keeps the class of its sources; `search` and `recommend` add which of its files have stricter terms. The list is what was noticed, not a full audit: read the header of any file before copying it.

## Source-by-source status (2026-12-25)

The authoritative, regenerated version is [`ATTRIBUTION.md`](../ATTRIBUTION.md). Of 69 sources, 47 have a permissive licence found and matched at the pinned commit (MIT, Apache-2.0 or Zlib). For those, keep the notice. Apache-2.0 also asks you to keep any NOTICE file and state significant changes; Zlib asks that altered source be marked. Media inside these repositories (logos, photos, avatars, sample images, fonts) may have other owners: do not reuse it.

The other 22:

| Sources | Situation | Handling |
| --- | --- | --- |
| `react-bits` | MIT plus the Commons Clause. Building it into your own application or site is allowed, commercial use included. Passing the components on to others as components is not, paid or free, whether singly, bundled or rewritten for another framework. The same limit covers its tools and sounds, and files exported from the tools may be used in your work but not sold or handed out by themselves | `license_review_required`; use it as upstream intends and do not republish |
| `gsap` | GSAP's own "Standard 'no charge' license" on gsap.com, not a file in the repository (read 2026-10-09; the site could not be re-read on 2026-12-24). The pinned README says the whole toolset is free, commercial use included, while the summary recorded from the licence page set a condition about charging end users. Read the licence before relying on either | `license_review_required`; use the npm package |
| `design-tokens` | W3C licences assigned by link; neither text was read | `license_review_required`; link to designtokens.org |
| `anthropic-frontend-design` | the skill folder has its own Apache-2.0 file; the repository has no root licence and other folders differ | `license_review_required` until a person confirms the scope |
| `open-design` | headed Apache-2.0, but two passages of the terms differ from the standard text | `license_review_required`; read the file |
| `shadergradient`, `ogl` | MIT or Unlicense declared in the README or `package.json`, but no licence file at the pin | `license_review_required`; do not copy source until the maintainers add one |
| `skiper-ui` | no licence anywhere; described upstream as an educational clone of another design | `reimplement_only` |
| `animmaster-lib` | commercial library; redistribution prohibited | `reference_only` |
| `animate-ui`, `canvas-ui` | MIT plus the Commons Clause | `reference_only`: never cloned or copied |
| `lygia` | Prosperity Public License: non-commercial, with a short commercial trial | `reference_only`; do not copy |
| `transitions-dev`, `figma-mcp-server-guide` | custom or vendor terms | `reference_only` |
| `awesome-design-md`, `ui-ux-pro-max` | MIT repository, but the content describes other companies' identities or has unreviewed data provenance | `reference_only` |
| `unslop` | CC BY 4.0; the detector reads it wrongly, so it is not downloaded | `reference_only`; credit the author if you reuse anything |
| `refero-styles`, `uxplanet-50-design-styles`, `aceternity-ui`, `spline`, `unicorn-studio` | websites or an article whose terms were not read, blocked, or disallow AI crawlers | `reference_only`: not fetched by this project |

Items that still need a person are marked `needs_human_review` in `catalog/licenses.yaml`: `react-bits`, `gsap`, `design-tokens`, `open-design`, `shadergradient`, `ogl`, `skiper-ui`. `anthropic-frontend-design` is one more, although the ledger shows `auto_checked` for it: the scan read an Apache-2.0 folder licence, but the source's licence status stays `unknown` until a person confirms what that licence covers.

## Rules the tooling enforces

* `redistributable_with_notice` requires `license_status: verified` and an SPDX identifier whose policy class is permissive or public domain (`catalog/licenses.yaml` `policy.spdx`).
* `verified` also requires a ledger review that detected that same identifier (status `auto_checked` or `human_reviewed`); a person may accept an unrecognised text by setting `human_reviewed` on a source declared as a `LicenseRef-Custom` detection.
* A source with no license cannot be anything but `unresolved` or `reference_only`; a proprietary one must be `reference_only`.
* `verified` is impossible for a reference-only source (nothing was inspected).
* A pattern's declared `license_status` must equal the status derived from its sources. An unknown source or status counts as the most restrictive.
* A licence text counts as standard only when the whole body matches; an added, removed or changed clause makes it `LicenseRef-Custom`, for a person to read. Two differences that change no term are accepted: the widespread copy of the Apache terms that says "submitted to the Licensor", and a stray file path on a line of its own.
* `design-sensei licenses check` compares each downloaded clone's license files against the catalog and the recorded SHA-256, and reports mismatches, missing files, stale reviews, package manifests that disagree and licence files anywhere in the clone that are neither the same as the root licence nor covered by `license_exceptions`. A changed licence file, manifest field or detection is an error; the drift workflow runs with `--strict`.
* `licenses scan --write` marks such a change `needs_human_review` and moves the old `notes` to `previous_notes`, so that no earlier conclusion is taken to cover the new text.
* `design-sensei eval` warns when project code credits a source whose reuse class forbids copying, or credits a permissive source without a notice file.

## Regenerating the attribution report

```bash
design-sensei licenses scan --write        # refresh catalog/licenses.yaml from downloaded clones
design-sensei licenses report              # rewrites ATTRIBUTION.md from the catalog (deterministic)
design-sensei licenses report --check      # exit 1 if ATTRIBUTION.md is stale (used by CI)
```

## If you reuse code from a source

1. Check the reuse class in the search result or `sources show <id>`.
2. For `copy_with_attribution`: keep the upstream copyright line and license text with the copied code (a comment header and an entry in `THIRD_PARTY_NOTICES.md`), and note significant changes for Apache-2.0.
3. For anything else: depend on the published package, or reimplement from the idea.
4. Never copy media. Never assume that what you can see on a website may be redistributed.
