"""Load the catalog files and derive reuse/licence guidance from them."""

from __future__ import annotations

import json
import pickle
import posixpath
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, NamedTuple, Optional, Sequence, Tuple

from . import filelock, gitops, yamlite
from .paths import SOURCES_DIRNAME, Layout

# Ordered from least to most restrictive; used to derive a pattern's status from its sources.
LICENSE_STATUS_ORDER = ["verified", "custom_terms", "pending_verification", "unknown", "not_found", "proprietary_terms"]
REDISTRIBUTION_ORDER = ["redistributable_with_notice", "license_specific", "pending_verification", "unresolved", "reference_only"]

REUSE_GUIDANCE = {
    "redistributable_with_notice": ("copy_with_attribution", "Permissive license: code may be copied or adapted if you keep the copyright and license notice."),
    "license_specific": ("license_review_required", "License has special terms: read the license text and the review notes before copying anything."),
    "pending_verification": ("verify_first", "Rights not verified yet: treat as reference-only until the license is checked."),
    "unresolved": ("reimplement_only", "No license granted: study the idea, do not copy code or assets; reimplement independently."),
    "reference_only": ("reference_only", "Link and describe only: do not copy or redistribute any of its content."),
}

FREE_LICENSE_CLASSES = ("permissive", "public_domain")  # classes in the policy table of licenses.yaml that allow copying with the notice

SOURCE_TYPES_WITHOUT_CLONE = ("website", "article", "documentation_site")


class CatalogError(RuntimeError):
    pass


# Parsing is most of the cost of a command and one process often needs a file several times (recommend reads the
# catalog twice, `tokens` eight times). Keyed by the file's exact bytes, so an edited file is always parsed again.
# Held in memory only; the pickle makes each caller's copy private and never touches disk.
_PARSED = {}  # type: Dict[str, Tuple[bytes, bytes]]


def load_yaml(path: Path) -> Any:
    try:
        with open(str(path), "rb") as handle:
            raw = handle.read()
        cached = _PARSED.get(str(path))
        if cached is not None and cached[0] == raw:
            return pickle.loads(cached[1])
        data = yamlite.load(path)
    except FileNotFoundError:
        raise CatalogError("missing file: %s" % path) from None
    except yamlite.YamlError as exc:
        raise CatalogError(str(exc)) from exc
    _PARSED[str(path)] = (raw, pickle.dumps(data, pickle.HIGHEST_PROTOCOL))
    return data


def load_json(path: Path) -> Any:
    try:
        with open(str(path), encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        raise CatalogError("missing file: %s" % path) from None
    except ValueError as exc:
        raise CatalogError("invalid JSON in %s: %s" % (path, exc)) from exc


def library_dir(layout: Layout) -> Optional[Path]:
    """The real ``sources/`` folder of the library. The user may have moved it to another disk and left a link; None
    when --home named the library, which can be a folder that came with an untrusted project: a link there could point
    anywhere."""
    path = layout.home.resolve() / SOURCES_DIRNAME
    if path.is_symlink() and not layout.home_is_the_users_own():
        return None
    return path.resolve()


def checkout_dir(layout: Layout, source: Mapping[str, Any]) -> Optional[Path]:
    """Where a source's download really is, or None unless that is inside the library's ``sources/`` folder."""
    if unsafe_relative_path(str(source.get("local_path") or source["id"])):
        return None
    try:
        library, real = library_dir(layout), layout.source_path(source).resolve()
    except (OSError, RuntimeError):
        return None
    return real if library in real.parents else None


def load_sources(layout: Layout) -> List[Dict[str, Any]]:
    data = load_yaml(layout.sources_yaml)
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
        raise CatalogError("%s must contain a 'sources' list" % layout.sources_yaml)
    return [s for s in data["sources"] if isinstance(s, dict)]


def load_patterns(layout: Layout) -> List[Dict[str, Any]]:
    """All patterns from catalog/patterns.yaml and catalog/patterns.d/*.yaml, in file order."""
    merged = []  # type: List[Dict[str, Any]]
    files = layout.pattern_files()
    if not files:
        raise CatalogError("missing file: %s" % layout.patterns_yaml)
    for path in files:
        data = load_yaml(path)
        if not isinstance(data, dict) or not isinstance(data.get("patterns"), list):
            raise CatalogError("%s must contain a 'patterns' list" % path)
        merged.extend(p for p in data["patterns"] if isinstance(p, dict))
    return merged


def load_licenses(layout: Layout) -> Dict[str, Any]:
    data = load_yaml(layout.licenses_yaml)
    if not isinstance(data, dict):
        raise CatalogError("%s must be a mapping" % layout.licenses_yaml)
    return data


def by_id(items: Iterable[Mapping[str, Any]], key: str = "id") -> Dict[str, Mapping[str, Any]]:
    return {str(item.get(key)): item for item in items if item.get(key) is not None}


def split_source_path(value: str) -> Tuple[str, str]:
    """``'lenis:packages/core/src'`` -> ``('lenis', 'packages/core/src')``."""
    sid, _, rel = value.partition(":")
    return sid, rel


def unsafe_relative_path(rel: str) -> Optional[str]:
    """Return a reason when ``rel`` is not a safe path relative to a source root."""
    if rel == "" or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel) or "\\" in rel or "\0" in rel:
        return "must be a relative POSIX path"
    parts = rel.split("/")
    if any(p == ".." for p in parts):
        return "must not contain '..'"
    if any(p != p.strip(" ") for p in parts):  # Windows and git's own lists of folders drop them
        return "must not have a space at the beginning or end of a name"
    return None


def _most_restrictive(source_ids: List[str], sources: Mapping[str, Mapping[str, Any]], field: str, order: List[str]) -> str:
    """The most restrictive ``field`` value among the sources; the mildest one only when there are no sources.
    An unknown source or an unknown value counts as the most restrictive: a typo must never read as copyable."""
    worst = 0
    for sid in source_ids:
        status = str((sources.get(sid) or {}).get(field))
        worst = max(worst, order.index(status) if status in order else len(order) - 1)
    return order[worst]


def derive_license_status(source_ids: List[str], sources: Mapping[str, Mapping[str, Any]]) -> str:
    """Most restrictive ``license_status`` among the given sources ('verified' when there are none)."""
    return _most_restrictive(source_ids, sources, "license_status", LICENSE_STATUS_ORDER)


def derive_redistribution(source_ids: List[str], sources: Mapping[str, Mapping[str, Any]]) -> str:
    return _most_restrictive(source_ids, sources, "redistribution_status", REDISTRIBUTION_ORDER)


def license_exceptions(source_ids: Iterable[str], sources: Mapping[str, Mapping[str, Any]]) -> List[str]:
    """The parts of these sources that are not under the source's own licence, one short Markdown-safe line each."""
    out = []  # type: List[str]
    for sid in dict.fromkeys(source_ids):
        for item in (sources.get(sid) or {}).get("license_exceptions") or []:
            if isinstance(item, dict):
                out.append("`%s:%s` (%s): %s" % (sid, item.get("path"), item.get("license"), item.get("note")))
    return out


class Part(NamedTuple):
    """A file or folder of a source that is not under the source's own licence."""

    path: str
    license: str
    note: str
    redistribution_status: str


def part_finder(layout: Layout, sources: Mapping[str, Mapping[str, Any]]) -> Callable[[str, str], List[Part]]:
    """A function (source id, path in the source) -> the parts under other terms that the path belongs to or holds. Of a
    folder and a file in it, the closer one speaks for the file."""
    try:
        policy = load_licenses(layout)["policy"]["spdx"]
    except (CatalogError, KeyError, TypeError):
        policy = {}  # then no part reads as copyable
    recorded = {}  # type: Dict[str, List[Part]]
    for sid, src in sources.items():
        for item in src.get("license_exceptions") or []:
            if isinstance(item, dict):
                kind = (policy.get(item.get("license")) or {}).get("class")
                status = "pending_verification" if kind is None else "redistributable_with_notice" if kind in FREE_LICENSE_CLASSES else "license_specific"
                recorded.setdefault(sid, []).append(Part(posixpath.normpath(str(item.get("path"))), str(item.get("license")), str(item.get("note")), status))

    def find(sid: str, rel: str) -> List[Part]:
        here = posixpath.normpath(rel) + "/"
        parts = recorded.get(sid, [])
        around = [p for p in parts if here.startswith(p.path + "/")]
        closest = max((len(p.path) for p in around), default=0)
        return [p for p in around if len(p.path) == closest] + [p for p in parts if p.path.startswith(here)]

    return find


def combined_terms(parts: Sequence[Part]) -> Part:
    """What holds for one file that all these parts cover: every licence and note, and the strictest status."""
    return Part(parts[0].path, " and ".join(dict.fromkeys(p.license for p in parts)), " ".join(p.note for p in parts),
                max((p.redistribution_status for p in parts), key=REDISTRIBUTION_ORDER.index))


def stricter_files(pattern: Mapping[str, Any], status: str, parts_of: Callable[[str, str], List[Part]]) -> List[str]:
    """The files a pattern points to whose own terms allow less than ``status``, the pattern's; one line each."""
    order = REDISTRIBUTION_ORDER.index
    allowed = order(status) if status in REDISTRIBUTION_ORDER else 0
    return list(dict.fromkeys("%s:%s (%s): %s" % (sid, part.path, part.license, part.note)
                              for sid, rel in map(split_source_path, pattern.get("source_paths") or [])
                              for part in parts_of(sid, rel) if order(part.redistribution_status) > allowed))


def sparse_folders(src: Mapping[str, Any]) -> List[str]:
    """The folders to download of a source the way git names them: plain, and none inside another; empty for all."""
    if src.get("acquisition_method") != "git_sparse":
        return []
    paths = sorted({posixpath.normpath(rel) for rel in src.get("sparse_paths") or []})
    return [rel for rel in paths if not any(rel.startswith(other + "/") for other in paths)]


def stale_checkout(root: Path, src: Mapping[str, Any]) -> Optional[str]:
    """In what a download differs from the catalog, which has another pin or other folders by now; else None."""
    pin = src.get("pinned_commit")
    if not pin or src.get("acquisition_method") == "reference_only" or not gitops.is_repo(str(root)):
        return None
    head = gitops.head_commit(str(root))
    if head and head != str(pin):
        return "checkout is at %s but pin is %s" % (head[:7], str(pin)[:7])
    return "the catalog lists other folders of it now" if head and gitops.sparse_list(str(root)) != sparse_folders(src) else None


def reuse_for(redistribution_status: str) -> Tuple[str, str]:
    return REUSE_GUIDANCE.get(redistribution_status, REUSE_GUIDANCE["pending_verification"])


def update_source_fields(sources_yaml: Path, source_id: str, fields: Mapping[str, Optional[str]]) -> None:
    """Rewrite scalar fields of one source *in place*, preserving comments and layout.

    Only single-line scalar fields that already exist in the source's block are
    supported (``pinned_commit``, ``last_checked`` ...). Values are written quoted
    where needed; ``None`` writes ``null``.
    """
    text = sources_yaml.read_text(encoding="utf-8")
    lines = text.split("\n")
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^\s*-\s+id:\s*%s\s*(#.*)?$" % re.escape(source_id), line):
            start = i
            break
    if start is None:
        raise CatalogError("source %r not found in %s" % (source_id, sources_yaml))
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^\s*-\s+id:\s*", lines[j]):
            end = j
            break
    for key, value in fields.items():
        rendered = "null" if value is None else (value if re.match(r"^[0-9a-f]{40}$", value) else yamlite.quote(value))
        pattern = re.compile(r"^(\s+%s:\s*)(\S.*?)?(\s+#.*)?$" % re.escape(key))
        for k in range(start + 1, end):
            m = pattern.match(lines[k])
            if m:
                lines[k] = "%s%s%s" % (m.group(1), rendered, m.group(3) or "")
                break
        else:
            raise CatalogError("field %r not found in the block of source %r" % (key, source_id))
    filelock.replace_text(sources_yaml, "\n".join(lines))
