"""Build a deterministic file-level index of the sources in the local library.

For every downloaded source the index records real file paths with a kind
(component, shader, style, docs, ...), a title, exported names and technology tags
detected from imports and keywords, plus package manifests and README summaries.
Dependency folders, build output, lock files, binaries and secrets are skipped, and
symlinks are never followed. The same input always produces the same output file
(no timestamps inside the index).

Written by ``design-sensei index build``, ``setup`` and ``sources sync``; read by
``design-sensei search --scope files``.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from dslib import catalog, filelock, gitops
from dslib.cli import eprint
from dslib.paths import Layout
from dslib.textutil import truncate

INDEX_VERSION = 1
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", ".next", ".turbo", ".cache", "coverage", "__pycache__",
    ".venv", "venv", "vendor", ".nuxt", ".output", ".svelte-kit", ".parcel-cache", "out", ".vercel",
    ".github", ".vscode", ".husky", ".changeset", ".idea", ".storybook",
}
SKIP_FILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb", "npm-shrinkwrap.json", ".DS_Store"}
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico", ".bmp", ".tiff", ".mp4", ".webm", ".mov", ".mp3", ".wav",
    ".ogg", ".woff", ".woff2", ".ttf", ".otf", ".eot", ".zip", ".gz", ".tgz", ".wasm", ".pdf", ".glb", ".gltf", ".hdr",
    ".exr", ".ktx2", ".bin", ".psd", ".fig", ".sketch", ".map", ".svg", ".lottie", ".riv",
}
SHADER_EXTS = {".glsl", ".frag", ".vert", ".wgsl", ".fs", ".vs"}
COMPONENT_EXTS = {".tsx", ".jsx", ".vue", ".svelte", ".astro"}
SCRIPT_EXTS = {".ts", ".js", ".mjs", ".cjs", ".mts", ".cts"}
STYLE_EXTS = {".css", ".scss", ".sass", ".less", ".styl", ".pcss"}
DOC_EXTS = {".md", ".mdx", ".markdown", ".txt"}
DATA_EXTS = {".json", ".yaml", ".yml", ".toml"}
MAX_FILE_BYTES = 1_000_000
HEAD_BYTES = 65536
MAX_FILES_PER_SOURCE = 25000

# quoted module name -> tag; WITH_SUBPATHS also count when a path follows ("three/addons/...")
PACKAGE_TAGS = {
    "three": "three", "@react-three/fiber": "r3f", "@react-three/drei": "drei", "@react-three/postprocessing": "postprocessing",
    "postprocessing": "postprocessing", "gsap": "gsap", "@gsap/react": "gsap", "lenis": "lenis", "@studio-freight/lenis": "lenis",
    "framer-motion": "motion", "motion": "motion", "ogl": "ogl", "react": "react", "vue": "vue", "svelte": "svelte", "next": "nextjs",
    "@stylexjs/stylex": "stylex", "tailwind-merge": "tailwind", "clsx": "tailwind",
}
WITH_SUBPATHS = {"three", "gsap", "@gsap/react", "lenis", "@studio-freight/lenis", "framer-motion", "motion", "next"}
PACKAGE_RE = re.compile(r"""['"](%s)(/[^'"]*)?['"]""" % "|".join(re.escape(name) for name in PACKAGE_TAGS))
# tag, words of which one must be there, and (when the words alone do not settle it) the pattern: looking for a word is
# far quicker than running a pattern over every file
KEYWORD_TAGS = [
    ("glsl", ("gl_FragColor", "gl_FragCoord"), None),
    ("glsl", ("precision", "#version", "void"), re.compile(r"precision\s+(highp|mediump|lowp)\s+float|#version\s+\d{3}|void\s+main\s*\(")),
    ("webgl", ("WebGLRenderer", "WebGL2RenderingContext"), None),
    ("webgl", ("getContext",), re.compile(r"getContext\(\s*['\"]webgl2?['\"]")),
    ("backdrop-filter", ("backdrop-filter",), None),
    ("reduced-motion", ("prefers-reduced-motion", "useReducedMotion"), None),
    ("css-keyframes", ("@keyframes",), None),
    ("scrolltrigger", ("ScrollTrigger",), None),
    ("raf", ("requestAnimationFrame",), None),
    ("r3f-frame-loop", ("useFrame",), re.compile(r"useFrame\s*\(")),
    ("intersection-observer", ("IntersectionObserver",), None),
    ("blend-mode", ("mix-blend-mode", "mixBlendMode"), None),
    ("clip-path", ("clip-path", "clipPath"), None),
    ("svg-filter", ("feTurbulence", "feDisplacementMap"), re.compile(r"\b(feTurbulence|feDisplacementMap)\b")),
    ("view-transition", ("startViewTransition",), None),
    ("view-transition", ("view-transition",), re.compile(r"(?<![\w-])view-transition")),
    ("shader-material", ("ShaderMaterial",), re.compile(r"\b(Raw)?ShaderMaterial\b")),
    ("canvas", ("canvas", "Canvas", "CANVAS"), re.compile(r"\bcanvas\b", re.IGNORECASE)),
]
EXPORT_RE = re.compile(r"export\s+(?:default\s+)?(?:async\s+)?(?:function\*?|const|class|let)\s+([A-Za-z_$][\w$]*)")
HEADING_RE = re.compile(r"^#{1,3}[ \t]+(\S.*)$", re.MULTILINE)  # trailing "#"s are stripped afterwards: see heading()
EXAMPLE_DIR_RE = re.compile(r"(^|/)(examples?|demos?|playground|stories|storybook|sandbox)(/|$)", re.IGNORECASE)
TEST_RE = re.compile(r"(\.(test|spec)\.[a-z]+$)|(^|/)(__tests__|tests?|e2e|__mocks__)(/|$)", re.IGNORECASE)


def classify(rel: str, ext: str, name: str) -> Optional[str]:
    low = name.lower()
    if re.match(r"^(licen[cs]e|copying|notice)([-_.].*)?$", low):
        return "license"
    if low.startswith("readme"):
        return "readme"
    if low == "skill.md":
        return "skill"
    if low == "design.md":
        return "design-md"
    if low == "package.json":
        return "package"
    if ext in SHADER_EXTS:
        return "shader"
    if TEST_RE.search(rel):
        return "test"
    if ext in COMPONENT_EXTS:
        return "component"
    if ext in SCRIPT_EXTS:
        return "script"
    if ext in STYLE_EXTS:
        return "style"
    if ext in DOC_EXTS:
        return "docs"
    if ext == ".html":
        return "markup"
    if ext == ".py":
        return "python"
    if ext in DATA_EXTS:
        return "data"
    return None


def heading(text: str) -> str:
    """The first level 1-3 heading of a markdown text, or "". The closing "#"s are cut outside the pattern,
    which would otherwise backtrack over every run of spaces in a downloaded file."""
    m = HEADING_RE.search(text)
    if not m:
        return ""
    title = m.group(1).rstrip()
    return title.rstrip("#").rstrip() or title


def first_paragraph(text: str) -> str:
    for block in re.split(r"\n\s*\n", text):
        stripped = block.strip()
        if not stripped or stripped.startswith(("#", "![", "<", "[!", "|", "```", "---", "===")):
            continue
        if re.match(r"^(\[!\[|<img|<p|<div|<a )", stripped):
            continue
        return truncate(re.sub(r"[`*_>]", "", stripped), 240)
    return ""


def technology_tags(text: str) -> "set[str]":
    tags = {PACKAGE_TAGS[name] for name, subpath in PACKAGE_RE.findall(text) if not subpath or name in WITH_SUBPATHS}
    tags.update(tag for tag, words, pattern in KEYWORD_TAGS
                if any(word in text for word in words) and (pattern is None or pattern.search(text)))
    return tags


def analyse_file(path: Path, rel: str, kind: str, size: int) -> Dict[str, Any]:
    entry = {"path": rel, "kind": kind, "size": size}  # type: Dict[str, Any]
    try:
        with open(str(path), "rb") as handle:
            head = handle.read(HEAD_BYTES).decode("utf-8", errors="replace")
    except OSError:
        return entry
    tags = set()
    if kind in ("component", "script", "style", "shader", "markup", "python"):
        tags = technology_tags(head)
        if kind == "script" and "glsl" in tags:
            entry["kind"] = "shader"
    if kind in ("component", "script"):
        names: List[str] = []
        for match in EXPORT_RE.finditer(head):
            if match.group(1) not in names:
                names.append(match.group(1))
        if names:
            entry["title"] = names[0]
            if len(names) > 1:
                entry["exports"] = names[:6]
    elif kind in ("docs", "readme", "skill", "design-md"):
        title = heading(head)
        if title:
            entry["title"] = truncate(title, 120)
        if kind == "skill":
            fm = re.search(r"^---\n(.*?)\n---", head, re.DOTALL)
            if fm:
                nm = re.search(r"^name:\s*(.+)$", fm.group(1), re.MULTILINE)
                if nm:
                    entry["title"] = nm.group(1).strip().strip("\"'")
    elif kind == "package":
        try:
            pkg = json.loads(head if len(head) < HEAD_BYTES else path.read_text(encoding="utf-8"))
        except (ValueError, OSError, RecursionError):  # upstream files are untrusted input
            pkg = None
        if isinstance(pkg, dict):
            entry["title"] = str(pkg.get("name", ""))
    if EXAMPLE_DIR_RE.search(rel):
        tags.add("example")
    if tags:
        entry["tags"] = sorted(tags)
    return entry


def package_summary(path: Path, rel: str) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or not data.get("name"):
        return None
    deps = sorted(set((data.get("dependencies") or {}).keys())) if isinstance(data.get("dependencies"), dict) else []
    peers = sorted(set((data.get("peerDependencies") or {}).keys())) if isinstance(data.get("peerDependencies"), dict) else []
    lic = data.get("license")
    if isinstance(lic, dict):
        lic = lic.get("type")
    return {
        "path": rel, "name": str(data["name"]), "version": str(data.get("version", "")),
        "description": truncate(str(data.get("description", "")), 200),
        "license": lic if isinstance(lic, str) else None,
        "private": bool(data.get("private", False)),
        "dependencies": deps[:40], "peer_dependencies": peers[:20],
    }


def _present(layout: Layout, src: Mapping[str, Any]) -> bool:
    """Downloaded, and not a link that leaves the library."""
    return src["acquisition_method"] != "reference_only" and layout.source_path(src).is_dir() and catalog.checkout_dir(layout, src) is not None


def index_source(layout: Layout, src: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not _present(layout, src):
        return None
    root = layout.source_path(src)
    commit, folders = gitops.head_commit(str(root)), gitops.sparse_list(str(root))  # first: a sync could replace it meanwhile
    files: List[Dict[str, Any]] = []
    packages: List[Dict[str, Any]] = []
    kinds = {}  # type: Dict[str, int]
    media = {}  # type: Dict[str, int]
    readme = None  # type: Optional[Dict[str, str]]
    truncated = False
    for dirpath, dirnames, filenames in os.walk(str(root), followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and d.isprintable() and not os.path.islink(os.path.join(dirpath, d)))
        for name in sorted(filenames):
            full = Path(dirpath) / name
            if full.is_symlink() or name in SKIP_FILES or not name.isprintable():
                continue
            rel = full.relative_to(root).as_posix()
            ext = full.suffix.lower()
            if ext in BINARY_EXTS:
                media[ext] = media.get(ext, 0) + 1
                continue
            try:
                size = full.stat().st_size
            except OSError:
                continue
            if size > MAX_FILE_BYTES:
                continue
            kind = classify(rel, ext, name)
            if kind is None:
                continue
            if len(files) >= MAX_FILES_PER_SOURCE:
                truncated = True
                break
            entry = analyse_file(full, rel, kind, size)
            files.append(entry)
            kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
            if kind == "package" and len(packages) < 60:
                summary = package_summary(full, rel)
                if summary:
                    packages.append(summary)
            if kind == "readme" and rel.lower() in ("readme.md", "readme.mdx", "readme.markdown", "readme.txt", "readme") and readme is None:
                try:
                    text = full.read_text(encoding="utf-8", errors="replace")[:20000]
                except OSError:
                    text = ""
                readme = {"path": rel, "title": heading(text), "summary": first_paragraph(text)}
    files.sort(key=lambda e: e["path"])
    packages.sort(key=lambda p: p["path"])
    return {
        "commit": commit,
        "folders": folders,
        "file_count": len(files),
        "kinds": dict(sorted(kinds.items())),
        "media_files": dict(sorted(media.items())),
        "packages": packages,
        "readme": readme,
        "files": files,
        "truncated": truncated,
    }


def build_index(layout: Layout, ids: Sequence[str] = ()) -> Dict[str, Any]:
    sources = catalog.load_sources(layout)
    result = {"version": INDEX_VERSION, "sources": {}}  # type: Dict[str, Any]
    for src in sources:
        if ids and src["id"] not in ids:
            continue
        entry = index_source(layout, src)
        if entry is not None:
            result["sources"][src["id"]] = entry
    return result


def _describes(layout: Layout, src: Mapping[str, Any], entry: Mapping[str, Any]) -> bool:
    """Whether an index entry was made from the download as it is now: the same commit and folders."""
    root = str(layout.source_path(src))
    return entry.get("commit") == gitops.head_commit(root) and entry.get("folders", []) == gitops.sparse_list(root)


def update_index(layout: Layout, ids: Sequence[str] = ()) -> Dict[str, Any]:
    """Index every download, or only ``ids``, and keep the other entries. Writes the index and returns it."""
    fresh = build_index(layout, ids)["sources"]
    with filelock.locked(layout.state_dir / "source-index.json.lock"):  # another run may have added its own sources by now
        previous = (load_index(layout) or {"sources": {}})["sources"]
        entries = {}
        for src in catalog.load_sources(layout):
            entry, there = fresh.get(src["id"]), previous.get(src["id"]) if _present(layout, src) else None
            if there and (not entry or (_describes(layout, src, there) and not _describes(layout, src, entry))):
                entry = there  # not asked for, or a sync replaced the source and indexed it while this run was reading
            if entry is not None:
                entries[src["id"]] = entry
        index = {"version": INDEX_VERSION, "sources": entries}
        write_index(layout, index)
    return index


def out_of_step(layout: Layout, sources: Iterable[Mapping[str, Any]], index: Optional[Mapping[str, Any]]) -> List[str]:
    """Downloads the index does not describe: never indexed, another commit or other folders since, or gone."""
    entries = index["sources"] if index else {}
    out = []  # type: List[str]
    for src in sources:
        entry = entries.get(src["id"])
        if (entry is not None) != _present(layout, src) or (entry and not _describes(layout, src, entry)):
            out.append(src["id"])
    return out


def refresh(layout: Layout) -> Dict[str, Any]:
    """Index what is out of step and return the whole index."""
    index = load_index(layout)
    behind = out_of_step(layout, catalog.load_sources(layout), index)
    if index is not None and not behind:
        return index
    if len(behind) > 5:
        eprint("indexing the files of %d sources" % len(behind))
    return update_index(layout, behind)


def unknown_ids(layout: Layout, ids: Sequence[str]) -> List[str]:
    known = {s["id"] for s in catalog.load_sources(layout)}
    return [i for i in ids if i not in known]


def write_index(layout: Layout, index: Dict[str, Any]) -> Path:
    # ASCII only: package.json files hold escapes ("\ud800") that cannot be written as UTF-8
    filelock.replace_text(layout.source_index_path, json.dumps(index, indent=1, sort_keys=True) + "\n")
    return layout.source_index_path


def load_index(layout: Layout) -> Optional[Dict[str, Any]]:
    """The index, or None when there is none that can be used (missing, damaged, of another version)."""
    try:
        with open(str(layout.source_index_path), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get("version") != INDEX_VERSION or not isinstance(data.get("sources"), dict):
        return None
    return data if all(_usable(entry) for entry in data["sources"].values()) else None


def _usable(entry: Any) -> bool:
    def texts(value: Any) -> bool:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)

    return isinstance(entry, dict) and isinstance(entry.get("files"), list) and all(
        isinstance(f, dict) and isinstance(f.get("path"), str) and isinstance(f.get("kind"), str) and texts(f.get("tags", [])) and texts(f.get("exports", []))
        for f in entry["files"])
