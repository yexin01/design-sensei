"""Locate the toolkit root, the local source library and the state directory.

Three places matter and they are deliberately separate:

* **toolkit root**  - the directory holding ``catalog/``, ``knowledge/`` and ``scripts/``.
  For a plugin install this is the plugin cache directory (read-only by convention,
  replaced on update); for a contributor it is the git checkout.
* **library home**  - where downloaded upstream sources and local state live. It must
  survive plugin updates, so it is *not* inside an installed plugin.
* **project dir**   - the application being designed (``.design-sensei.yaml`` lives here).

Library home resolution, first match wins:
  1. ``--home PATH`` on the command line
  2. ``DESIGN_SENSEI_HOME`` environment variable
  3. ``~/.design-sensei`` when the toolkit is the ``toolkit/`` folder of a portable skill
     bundle (it carries a ``bundle.json`` marker; the library never lives inside a skill
     folder, which can be read-only and is replaced on update)
  4. the toolkit root itself when it is a git checkout (contributor workflow;
     ``sources/`` and ``.state/`` are git-ignored there)
  5. ``~/.design-sensei``

In a portable bundle the skill folder is the parent of the toolkit root: SKILL.md,
references/, patterns/ and config/ sit next to ``toolkit/`` instead of under
``skills/design-sensei/`` (see ``scripts/build_portable_skill.py``).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping, Optional

ENV_ROOT = "DESIGN_SENSEI_ROOT"
ENV_HOME = "DESIGN_SENSEI_HOME"
STATE_DIRNAME = ".state"
SOURCES_DIRNAME = "sources"
BUNDLE_MARKER = "bundle.json"  # present in toolkit/ of a portable skill bundle only
HOME_FLAG = "--home option"


class LayoutError(RuntimeError):
    """The toolkit cannot find its own files."""


class Layout(object):
    """Resolved filesystem locations for one invocation."""

    def __init__(self, root: Path, home: Path, home_reason: str):
        self.root = Path(root)
        self.home = Path(home)
        self.home_reason = home_reason

    # toolkit (read-only) ---------------------------------------------------
    @property
    def catalog_dir(self) -> Path:
        return self.root / "catalog"

    @property
    def schemas_dir(self) -> Path:
        return self.catalog_dir / "schemas"

    @property
    def sources_yaml(self) -> Path:
        return self.catalog_dir / "sources.yaml"

    @property
    def patterns_yaml(self) -> Path:
        return self.catalog_dir / "patterns.yaml"

    @property
    def patterns_d(self) -> Path:
        return self.catalog_dir / "patterns.d"

    def pattern_files(self) -> "list[Path]":
        """patterns.yaml plus any drop-in catalog/patterns.d/*.yaml files (sorted)."""
        files = [self.patterns_yaml] if self.patterns_yaml.exists() else []
        if self.patterns_d.is_dir():
            files.extend(sorted(self.patterns_d.glob("*.yaml")))
        return files

    @property
    def licenses_yaml(self) -> Path:
        return self.catalog_dir / "licenses.yaml"

    @property
    def knowledge_dir(self) -> Path:
        return self.root / "knowledge"

    @property
    def skill_dir(self) -> Path:
        if self.is_bundle():
            return self.root.parent
        return self.root / "skills" / "design-sensei"

    @property
    def defaults_yaml(self) -> Path:
        return self.skill_dir / "config" / "defaults.yaml"

    # library (writable) ------------------------------------------------------
    def home_problem(self) -> Optional[str]:
        """Why the library home can never work (it, or a parent of it, is a file), else None."""
        probe = self.home
        while probe.parent != probe and not os.path.lexists(str(probe)):
            probe = probe.parent
        if probe.exists() and not probe.is_dir():
            return "library home %s (%s): %s is not a directory" % (self.home, self.home_reason, probe)
        return None

    @property
    def sources_dir(self) -> Path:
        return self.home / SOURCES_DIRNAME

    @property
    def state_dir(self) -> Path:
        return self.home / STATE_DIRNAME

    @property
    def lock_path(self) -> Path:
        return self.state_dir / "lock.json"

    @property
    def source_index_path(self) -> Path:
        return self.state_dir / "source-index.json"

    @property
    def user_config_path(self) -> Path:
        return self.home / "config.yaml"

    def source_path(self, source: Mapping[str, object]) -> Path:
        """Directory of one source inside the local library."""
        return self.sources_dir / str(source.get("local_path") or source["id"])

    # What --home and --root may reach. Both can be given to commands that run without a permission prompt, and
    # can name a folder that came with an untrusted project.
    def is_running_toolkit(self) -> bool:
        return self.root.resolve() == default_root()

    def own_skill_dir(self) -> Optional[Path]:
        """``skill_dir`` when it is part of this toolkit, else None. Only the bundle that is running may claim its
        parent folder: a ``bundle.json`` anywhere else must not open the folder above it."""
        root = self.root.resolve()
        try:
            skill = self.skill_dir.resolve()
        except (OSError, RuntimeError):
            return None
        if skill == root or root in skill.parents:
            return skill
        return skill if self.is_bundle() and skill == root.parent and root == default_root() else None

    def leaves_toolkit(self, path: Path) -> bool:
        """``path`` is reached through a link that leads out of a toolkit other than the running one."""
        root = self.root.resolve()
        if root == default_root():
            return False
        try:
            real = Path(path).resolve()
        except (OSError, RuntimeError):
            return True
        return real != root and root not in real.parents

    def home_is_the_users_own(self) -> bool:
        """The user chose this library: it is not named on the command line and is not a foreign --root."""
        return self.home_reason != HOME_FLAG and (self.home != self.root or self.is_running_toolkit())

    def is_dev_checkout(self) -> bool:
        return (self.root / ".git").exists()

    def is_bundle(self) -> bool:
        """True when the toolkit root is ``toolkit/`` inside a portable skill bundle."""
        return (self.root / BUNDLE_MARKER).is_file()


def default_root() -> Path:
    # scripts/dslib/paths.py -> scripts/dslib -> scripts -> <root>
    return Path(__file__).resolve().parents[2]


def expand(text: str) -> Path:
    """``text`` as a path, with a leading ``~`` or ``~user`` replaced."""
    try:
        return Path(text).expanduser()
    except RuntimeError:
        raise LayoutError("%s: no home directory is known for that user" % text) from None


def _user_library() -> Path:
    try:
        return Path.home() / ".design-sensei"
    except RuntimeError:  # neither HOME nor an account, as in some containers
        raise LayoutError("no home directory is known for this user; set %s to a folder for the library" % ENV_HOME) from None


def resolve_layout(
    root: Optional[str] = None,
    home: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Layout:
    """Resolve toolkit root and library home. ``env`` defaults to ``os.environ``."""
    env = os.environ if env is None else env
    root_path = expand(str(root or env.get(ENV_ROOT) or default_root())).resolve()
    if not (root_path / "catalog" / "sources.yaml").is_file():
        raise LayoutError(
            "cannot find the Design Sensei catalog under %s (expected catalog/sources.yaml). "
            "Set %s to a checkout or plugin directory of design-sensei." % (root_path, ENV_ROOT)
        )
    if home:
        home_path, reason = expand(home), HOME_FLAG
    elif env.get(ENV_HOME):
        home_path, reason = expand(env[ENV_HOME]), "%s environment variable" % ENV_HOME
    elif (root_path / BUNDLE_MARKER).is_file():
        home_path, reason = _user_library(), "portable skill bundle: the library stays outside the skill folder"
    elif (root_path / ".git").exists():
        home_path, reason = root_path, "development checkout (sources/ inside the repository, git-ignored)"
    else:
        home_path, reason = _user_library(), "default user library (~/.design-sensei)"
    # os.path.exists: an inaccessible home is reported by the command using it, not raised here
    return Layout(root_path, home_path.resolve() if os.path.exists(str(home_path)) else home_path.absolute(), reason)


def user_home() -> Optional[Path]:
    try:
        return Path.home().resolve()
    except (OSError, RuntimeError):
        return None


def project_scope(start: Path) -> "list[Path]":
    """Directories that belong to the project containing ``start`` (an absolute path), nearest first.

    The walk upwards stops at the project boundary: the nearest directory that contains ``.git``
    (a folder, or a file in worktrees and submodules). Without one it stops at the user's home
    directory. It never goes above home and never reaches the file system root; outside both a
    repository and home, only ``start`` itself counts. A file left higher up (in ``/``, ``/tmp``
    or a shared parent folder) therefore cannot change how a project behaves.
    """
    home = user_home()
    scope = []  # type: list[Path]
    for directory in [start] + list(start.parents):
        if directory == directory.parent:  # the file system root
            break
        scope.append(directory)
        if directory == home or os.path.lexists(str(directory / ".git")):
            return scope
    return scope[:1]


def find_project_config(start: Optional[Path] = None) -> Optional[Path]:
    """The nearest ``.design-sensei.yaml`` from ``start`` (default: cwd) within :func:`project_scope`.

    Settings for every project belong in the user layer (``config.yaml`` in the library home).
    """
    for directory in project_scope(Path(start or Path.cwd()).resolve()):
        candidate = directory / ".design-sensei.yaml"
        try:
            found = candidate.is_file()
        except OSError:  # an unreadable directory holds no settings
            found = False
        if found:
            return candidate
    return None
