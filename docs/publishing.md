# Publishing and releasing

This repository is both a Claude Code plugin and a one-plugin marketplace, so publishing means making the git repository reachable and tagging releases. **Nothing here is pushed automatically**; a maintainer runs these steps deliberately.

## Pre-release checklist

```bash
make check                                                  # tests, strict validation, index and attribution freshness, token budgets
make lint                                                   # ruff and mypy
python3 -m unittest discover -s tests -t .                  # repeat with the oldest and newest supported Python
DESIGN_SENSEI_NETWORK_TESTS=1 python3 -m unittest tests.integration.test_sync_local.RealNetworkTests   # one real download
./bin/design-sensei catalog validate --strict --require-sources
./bin/design-sensei index build --docs-only && ./bin/design-sensei index build --check
./bin/design-sensei licenses scan --write && ./bin/design-sensei licenses report
./bin/design-sensei licenses check --strict
claude plugin validate . --strict
claude plugin validate skills --strict      # skill front matter
./bin/design-sensei package-skill --out dist --zip   # portable skill bundle (see below); fails on any stray secret/ignored file
git status                                  # nothing unexpected; sources/, .state/ and dist/ are ignored
```

Review `ATTRIBUTION.md` and the items marked `needs_human_review` in `catalog/licenses.yaml` before announcing a release.

## Versioning

* Bump `version` in `.claude-plugin/plugin.json` (Claude Code uses it to decide whether users get an update; if it is unchanged, installed copies do not update).
* Update `CHANGELOG.md` and `skills/design-sensei/SKILL.md` `metadata.version`, `pyproject.toml`, and `scripts/dslib/__init__.py` `__version__`. A test fails when they disagree.
* If the skill `description:` changed, re-run the trigger evals ([evals/README.md](../evals/README.md)) or say that they were not.
* Tag: `git tag -a v0.2.0 -m "Design Sensei 0.2.0"`.

## Publish

1. Push the default branch and tags to the public repository (a maintainer does this; no script does this).
2. Users install with `/plugin marketplace add <owner>/design-sensei` and `/plugin install design-sensei@design-sensei` (see [installation.md](installation.md)).
3. Optional: submit to Anthropic's plugin directory following the Claude Code publishing documentation. A directory listing's icon (`.claude-plugin/icon.png`) can be set only once, so check it first. The claude.ai web app and Cowork do not install plugins with a `bin/` directory.

## Portable skill bundle (GitHub release asset)

Not everyone installs a plugin or clones the repository. `package-skill` builds a self-contained skill folder and a zip of it, which a maintainer attaches to the GitHub release of the same tag (what users do with it: [Option B2](installation.md#option-b2---portable-bundle-copy-it-no-clone-needed)).

```bash
git checkout v0.2.0                                          # build from the tagged commit, with a clean work tree
./bin/design-sensei package-skill --out dist --zip
# dist/design-sensei/                         the skill folder
# dist/design-sensei-skill-0.2.0.zip          single top-level folder design-sensei/
# dist/design-sensei-skill-0.2.0.zip.sha256   "<hash>  <file>", sha256sum format
```

Check it before it is attached, from a plain copy and with `DESIGN_SENSEI_ROOT` unset:

```bash
rm -rf /tmp/ds-check && cp -R dist/design-sensei /tmp/ds-check
env -u DESIGN_SENSEI_ROOT /tmp/ds-check/scripts/design-sensei doctor --brief
env -u DESIGN_SENSEI_ROOT /tmp/ds-check/scripts/design-sensei catalog validate --strict
env -u DESIGN_SENSEI_ROOT /tmp/ds-check/scripts/design-sensei search "liquid glass"
```

Attach it (a maintainer runs this deliberately; nothing is uploaded automatically):

```bash
gh release create v0.2.0 dist/design-sensei-skill-0.2.0.zip dist/design-sensei-skill-0.2.0.zip.sha256 \
  --title "Design Sensei 0.2.0" --notes-file <release-notes.md>
# release already exists:  gh release upload v0.2.0 dist/design-sensei-skill-0.2.0.zip dist/design-sensei-skill-0.2.0.zip.sha256
```

Things to know:

* The version in the file name is `scripts/dslib/__init__.py` `__version__`; bump it with the other version fields (see Versioning) before building.
* The build is deterministic: sorted entries, timestamps fixed at 1980-01-01, normalised permissions. The same commit gives a byte-identical zip with the same Python and zlib; a different zlib can compress differently, so publish the `.sha256` of the file you actually upload.
* The build refuses to proceed (exit 1, nothing written) if it meets symbolic links, a secret-looking file (`.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials*.json`, `secrets.*`, `.netrc`, `.npmrc`), `sources/`, `.state/`, git data, `node_modules/`, anything matched by `.gitignore`, a dead relative link in the skill or the knowledge notes, or an incomplete tree. With `--zip` it also refuses while a bundled file is not committed; without `--zip` it only names such files. Caches (`__pycache__`, `.DS_Store`) are skipped silently.
* A rebuild replaces a previous bundle in one step once the new one is complete. It refuses when the folder holds a file that no bundle put there, and never deletes it.
* The bundle contains no upstream code, so there is no third-party source to notice beyond what `ATTRIBUTION.md` and `NOTICE` (both included) already say. Re-run `licenses report --check` first so the bundled `ATTRIBUTION.md` is current.
* Included: `skills/design-sensei/` (as the skill folder) and, under `toolkit/`, `catalog/`, `knowledge/`, `scripts/`, `docs/` (except this page), `examples/glass-hero/`, `LICENSE`, `ATTRIBUTION.md`, `CONTRIBUTING.md`, `SECURITY.md`. Everything else (`tests/`, `.claude-plugin/`, `bin/`, `sources/`, `.state/`) stays out. New Python modules under `scripts/` are picked up automatically; a new top-level folder the CLI needs has to be added to `TOOLKIT_DIRS` in `scripts/build_portable_skill.py`.

## CI

`.github/workflows/ci.yml` runs for main, for `claude/**` branches and for pull requests: the test suite on Ubuntu and macOS (Python 3.9 to 3.14) and Windows (3.9 and 3.14), catalog checks (strict validation, pattern-index and attribution freshness, token budgets, doctor), the browser audit in Chromium, lint (ruff, mypy) and `claude plugin validate`. `.github/workflows/drift.yml` runs weekly and on demand: it downloads every source at its pinned commit and validates every file citation and licence, so a rewritten or deleted upstream is noticed. Check that both are green on the commit you tag; a run for an earlier commit says nothing about this one. There is **no release workflow**: the bundle zip is built and attached by hand as described above. CI does exercise the bundle, because `tests/unit/test_portable_skill.py` builds it, runs the launcher from a plain copy (doctor, search, strict catalog validation, eval) and checks that the zip is reproducible. If you later want automation, a workflow triggered by `release: published` would check out the tag, run `package-skill --out dist --zip` and `gh release upload ${{ github.event.release.tag_name }} dist/*.zip dist/*.sha256` (it needs `contents: write`); that job is intentionally not committed until a first release exists.

## After a release

Check `design-sensei sources status --check-upstream`, bump pins deliberately (`sources sync <id> --update --write-pins`), re-scan licenses, fix any citations the drift workflow reports, and release again.
