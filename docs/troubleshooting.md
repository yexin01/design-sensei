# Troubleshooting

Start with `design-sensei doctor`. It checks Python, git, the toolkit, the catalog, plugin packaging, every downloaded source, the file index and your configuration, and prints a hint for each problem.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `design-sensei: command not found` | the plugin is disabled for this session, or `bin/` is not on `PATH` | run `claude plugin list`; or call `${CLAUDE_SKILL_DIR}/scripts/design-sensei`; or `./bin/design-sensei` from a clone |
| `cannot find the toolkit (catalog/ and scripts/)`, exit 4 | the skill folder was copied on its own | install as a plugin, symlink the skill folder from a clone, copy a [portable bundle](installation.md#option-b2---portable-bundle-copy-it-no-clone-needed) instead (`design-sensei package-skill`), or set `DESIGN_SENSEI_ROOT` |
| `cannot find the Design Sensei catalog under ...` | `DESIGN_SENSEI_ROOT` points at the wrong directory | point it at the directory that contains `catalog/sources.yaml` |
| `sources sync` exits 2 with "name the sources to sync" | since 0.2.0 it no longer downloads everything when called without arguments | name the ids (`design-sensei sources sync lenis gsap`) or pass `--all` |
| `sources sync` exits 4 | git is missing, or `--offline` / `source_acquisition_mode: offline` and the source is not downloaded yet | install git, or sync without `--offline`, or pass `--online` once |
| after updating the toolkit, `setup --full` or `catalog validate` report that cited files do not exist | existing checkouts are still at the previous pins | `design-sensei sources sync --all`, then run the command again |
| `sources sync` exits 3 | some sources failed (network, disk, blocked checkout) | read the printed reasons; rerun for just those ids, one failing source never stops the others |
| `blocked: ... locally modified file(s)` | you edited a file inside a clone | the clone is never touched; commit or discard your change inside it, or delete the clone (it is a cache) and sync again |
| `status` reports `custom_config`, or sync says a checkout has its own settings | the clone's `.git` holds settings, links or other files that sync does not create, so git is not run on it | delete the clone (it is a cache) and sync again, or move it elsewhere |
| `blocked: ... exists but is not a git checkout` | a directory with the same name is in the library | move it away or change `local_path` |
| `pinned commit ... is not reachable` | the upstream rewrote history or deleted the commit | `design-sensei sources sync <id> --update --write-pins`, then review the diff and revalidate |
| `only N MB free ... need 1024 MB` | the disk-space guard | free space or lower `--min-free-mb` |
| search shows `(not downloaded)` next to files | the source is not in the library yet | `design-sensei sources sync <id>` |
| `no source index yet` | `--scope files` without an index | `design-sensei index build` |
| `catalog validate` reports `does not exist in <id> at the checked-out commit` | the pin moved or a note cites a wrong path | fix the path, or sync to the pinned commit with `sources sync <id>` |
| a YAML file fails with `ambiguous plain scalar` | the catalog dialect rejects values such as `yes`, `2026-10-09`, `0123` | quote the value: `"2026-10-09"` |
| `config show` exits 1 | invalid value in `.design-sensei.yaml` or `config.yaml` in the library home | the message says which file and which rule; see `catalog/schemas/config.schema.json` |
| a `.design-sensei.yaml` in a parent folder is ignored | the search stops at the folder that contains `.git`, and never goes above your home directory | put the file inside the repository, or put shared settings in `config.yaml` in the library home; `config show` lists where each value came from |
| `recommend` says "no design style matched with confidence" | the brief names neither an audience nor a mood | add them ("calm, trustworthy, for patients"), or `design-sensei search --category design-style <words>` |
| an error ends without enough detail | tracebacks are hidden by default | add `--debug`, or set `DESIGN_SENSEI_DEBUG=1` |
| Claude does not use the skill | description did not match the request, or plugin disabled | invoke it explicitly with `/design-sensei:design-sensei`; check `claude plugin list` |
| `claude plugin validate` warns about `CLAUDE.md` | a `CLAUDE.md` at the plugin root is not loaded as context | do not add one to this repository root |

## Resetting

* Local state only: delete `<library>/.state/` (it is rebuilt by `design-sensei index build`; the lock file is informational).
* Everything downloaded: delete `<library>/sources/`. Nothing in the repository depends on it.
* Where is the library? `design-sensei doctor` prints `library: <path> (<reason>)`.

## Reporting a problem

Include the output of `design-sensei doctor --json`, your OS, Python and git versions, and the command that failed (with `--debug` if it crashed). Remove any private paths. Security problems: see [SECURITY.md](../SECURITY.md).
