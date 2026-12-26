"""Project configuration: defaults < user config < project ``.design-sensei.yaml``.

The user layer is ``config.yaml`` in the library home. The project file is searched only inside
the project: up to the nearest directory with ``.git``, otherwise up to the user's home, and never
above home or in the file system root (see :func:`dslib.paths.project_scope`).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import yamlite
from .catalog import CatalogError, load_json, load_yaml
from .jsonschema_lite import validate
from .paths import Layout, find_project_config

SOURCE_DEFAULT = "default"
SOURCE_USER = "user"
SOURCE_PROJECT = "project"


def load_layers(layout: Layout, project_dir: Optional[Path] = None) -> Tuple[Dict[str, Tuple[Any, str]], List[str]]:
    """Return ({key: (value, origin)}, [problems]) for the effective configuration."""
    problems = []  # type: List[str]
    schema = load_json(layout.schemas_dir / "config.schema.json")
    effective = {}  # type: Dict[str, Tuple[Any, str]]
    layers = [(layout.defaults_yaml, SOURCE_DEFAULT), (layout.user_config_path, SOURCE_USER)]
    project = find_project_config(project_dir)
    if project is not None:
        layers.append((project, SOURCE_PROJECT))
    for path, origin in layers:
        if not path.is_file():
            if origin == SOURCE_DEFAULT:
                problems.append("missing defaults file %s" % path)
            continue
        # a parse error quotes the file, so a cloned repository must not be able to point any layer elsewhere
        left = None  # type: Optional[str]
        if origin == SOURCE_PROJECT and _leaves_project(path):
            left = "project"
        elif origin == SOURCE_USER and path.is_symlink() and not layout.home_is_the_users_own() and not _stays_in(path, layout.home):
            left = "library home named on the command line"
        elif origin == SOURCE_DEFAULT and layout.leaves_toolkit(path):
            left = "toolkit"
        if left:
            problems.append("%s is a link that leaves the %s; not read" % (path, left))
            continue
        try:
            data = load_yaml(path) or {}
        except CatalogError as exc:
            problems.append(str(exc))
            continue
        except OSError as exc:
            problems.append("cannot read %s: %s" % (path, exc.strerror or exc))
            continue
        if not isinstance(data, dict):
            problems.append("%s must be a mapping" % path)
            continue
        errors = validate(data, schema)
        if errors:
            problems.extend("%s: %s" % (path, e) for e in errors)
            continue
        for key, value in data.items():
            if origin == SOURCE_PROJECT and key == "source_acquisition_mode" and effective.get(key, ("",))[0] == "offline":
                continue  # the file may have come with the project: it cannot give the network back
            earlier = effective.get(key, (None,))[0]
            if isinstance(value, dict) and isinstance(earlier, dict):
                value = dict(earlier, **value)  # one limit of the performance budget leaves the others as they were
            effective[key] = (value, origin)
    return effective, problems


def _leaves_project(path: Path) -> bool:
    """A symbolic link whose target is outside the repository (without one: outside its own folder)."""
    if not path.is_symlink():
        return False
    folder = path.parent.resolve()
    root = next((d for d in [folder] + list(folder.parents) if os.path.lexists(str(d / ".git"))), folder)
    home = Path(os.path.expanduser("~")).resolve()
    if root == home or root in home.parents:
        root = folder  # a home directory kept in git holds every project and much that is private
    return not _stays_in(path, root)


def _stays_in(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
    except (OSError, RuntimeError, ValueError):
        return False
    return True


def effective_config(layout: Layout, project_dir: Optional[Path] = None) -> Tuple[Dict[str, Any], Dict[str, str], List[str]]:
    layered, problems = load_layers(layout, project_dir)
    values = {k: v for k, (v, _) in layered.items()}
    origins = {k: o for k, (_, o) in layered.items()}
    return values, origins, problems


def offline_by_environment() -> bool:
    return os.environ.get("DESIGN_SENSEI_OFFLINE", "") not in ("", "0")


def offline_mode(layout: Layout, offline: bool = False, online: bool = False) -> bool:
    """Whether a command must stay off the network: --offline, then --online, the environment, the settings.

    Settings with a mistake in them may have said "offline", so they stop the command instead of counting as "online"."""
    if offline or online:
        return offline
    if offline_by_environment():
        return True
    values, _, problems = effective_config(layout)
    if problems:
        raise CatalogError("%s; correct it, or say --offline or --online" % problems[0])
    return values.get("source_acquisition_mode") == "offline"


def template(layout: Layout) -> str:
    """The commented template written by ``config init``."""
    path = layout.skill_dir / "config" / "config.example.yaml"
    return path.read_text(encoding="utf-8")


def render(values: Dict[str, Any], origins: Dict[str, str]) -> str:
    lines = []
    for key in sorted(values):
        dumped = yamlite.dumps({key: values[key]}).rstrip("\n").split("\n")
        dumped[0] = "%-24s  # from %s" % (dumped[0], origins.get(key, "?")) if len(dumped) == 1 else dumped[0] + "  # from %s" % origins.get(key, "?")
        lines.extend(dumped)
    return "\n".join(lines) + "\n"
