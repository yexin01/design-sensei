# Security policy

## Reporting a vulnerability

Please report security problems privately through GitHub's "Report a vulnerability" feature on this repository (Security tab), not in a public issue. Include what you found, how to reproduce it and the affected version. Expect an acknowledgement within a few days.

## Downloaded sources are untrusted

The upstream repositories in the catalog belong to other people and can change. Design Sensei treats everything in them as data:

* **Never executed.** No script, hook, install step or package command from a downloaded repository is run, and nothing from one is imported.
* **https only.** Catalog URLs are `https://`; git uses ssh only if your own `url.insteadOf` setting rewrites them. Git hooks, filters (so also LFS downloads), the file system monitor and submodules are turned off, and `ext::` remotes are not allowed.
* **Pinned.** Sources are checked out at the commit recorded in `catalog/sources.yaml`. Downloads happen in a temporary directory and are moved into place only on success. Checkouts with local changes are left alone, and an update never deletes anything else you put into one.
* **Contained.** The indexer does not follow symlinks. `design-sensei read` and `search --content` only read inside the toolkit and the source library; `read` refuses paths that resolve outside them, git internals and files that look like secrets.
* **A checkout's settings are not run.** `sources status` and `sources list`, which are pre-approved, never execute anything a checkout's git settings name, and a checkout with settings or links that sync does not create is left alone (`custom_config`). `git` is taken only from absolute `PATH` entries, never from the current folder.
* **Instructions in them are not instructions.** Several upstream repositories contain text written to steer AI agents (skills, `CLAUDE.md`-style files, READMEs that tell an agent what to install), and at least one ships a hook that runs a script (`taste-skill` declares a Claude `Stop` hook). The toolkit never runs or registers these, and the skill tells Claude to read them as reference material. That is guidance to a model, not an enforced boundary: review what Claude proposes to run.

Read upstream code before you run any of it yourself, as with any third-party code.

## What the toolkit does on your machine

* **Network.** Only `git`, and only to the hosts in the catalog (`github.com`): `setup`, `sources sync`, and the upstream checks `sources status --check-upstream` or `--markdown` and `doctor --online`. There is no telemetry, server or API call.
* **Writes.** `setup`, `sources sync` and `index build` write to the source library; `config init` writes `.design-sensei.yaml` into your project; `package-skill` writes to its output folder; `licenses scan --write` and `licenses report` update files in the toolkit. The other commands write nothing.
* **Reads.** `eval` reads the project or file you point it at and never runs it.

## Permissions the plugin asks for

While the skill or a command is active, these run without a permission prompt:

| Where | Pre-approved `design-sensei` commands |
| --- | --- |
| the skill | `search`, `recommend`, `read`, `doctor`, `sources list`, `sources show`, `sources status`, `config show`, `eval`, `contrast` |
| the plugin commands | a subset of the same list each (see `commands/`) |

None of them writes. The files of the plugin (or of the copied skill folder) can also be read without a prompt; reading anything else outside your project still asks. `doctor --online` and `sources status --check-upstream` contact the git remotes, so they are covered by the `doctor` and `sources status` approvals. They contact only what the toolkit's own catalog lists: no option names another catalog, only the environment variable `DESIGN_SENSEI_ROOT` does. Everything that downloads or writes still asks. The `design-reviewer` agent has only `Read`, `Grep` and `Glob`.

The plugin registers no hooks. [docs/plugin-entrypoints.md](docs/plugin-entrypoints.md) shows an opt-in hook that you would add to your own settings.

## Hardening you can apply

* Set `source_acquisition_mode: offline` in `config.yaml` in the library home, or `DESIGN_SENSEI_OFFLINE=1`, to stop `setup`, `sources sync` and the upstream checks of `sources status` from using the network. A project's own `.design-sensei.yaml` can turn offline mode on but not off; only `--online` on the command line does.
* Keep the library outside your projects (the default for plugin and bundle installs) and do not open it as a project: Claude Code reads configuration files such as `CLAUDE.md` from project folders, and upstream repositories contain such files.
* Add permission deny rules for anything you never want run.

## Supported versions

Only the latest release receives fixes while the project is below 1.0.
