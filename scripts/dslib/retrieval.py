"""The catalog as searchable entries: words with weights, synonyms, filters and the licence facts of each result.

``design-sensei search`` and ``design-sensei recommend`` both rank with this; nothing here prints or parses options.
"""

from __future__ import annotations

import argparse
import math
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence

from . import catalog, frameworks, knowledge
from .paths import Layout
from .textutil import tokenize

GPU_ORDER = {"none": 0, "low": 1, "medium": 2, "unknown": 2, "high": 3}
PATTERN_WEIGHTS = {"id": 4.0, "title": 5.0, "tags": 4.0, "category": 3.0, "use_cases": 3.0, "summary": 2.0, "frameworks": 2.0, "dependencies": 1.5, "source_ids": 1.0, "notes": 1.0, "fit": 2.0}
DOC_WEIGHTS = {"title": 5.0, "summary": 3.0, "headings": 2.0, "body": 0.5, "kind": 1.0, "source_ids": 1.0}
FILE_WEIGHTS = {"path": 2.0, "title": 3.0, "exports": 2.5, "tags": 3.0, "kind": 1.5, "source": 1.0}
SYNONYM_WEIGHT = 0.5
FIT_SEARCH_KEYS = ("domains", "moods", "audiences", "names", "context_names")  # never `avoid_for`: it lists what a style is wrong for
# What needs a WebGL or WebGPU canvas (`--no-webgl` here and in `recommend`); CSS, SVG and canvas 2D do not.
WEBGL_FRAMEWORKS = frozenset(["webgl", "webgpu", "glsl", "three", "r3f", "tresjs"])
WEBGL_TAGS = frozenset(["webgl", "glsl", "r3f", "ogl", "shader", "fragment-shader"])
SYNONYMS = {
    "glass": ["glassmorphism", "frosted", "blur", "backdrop"], "frosted": ["glass", "blur"], "liquid": ["fluid", "metal", "chrome", "morph"],
    "fluid": ["liquid"], "gradient": ["aurora", "mesh", "shader"], "aurora": ["gradient", "mesh"],
    "scroll": ["lenis", "scrolltrigger", "parallax", "smooth"], "smooth": ["inertia", "lenis"], "parallax": ["scroll"],
    "text": ["typography", "type", "headline"], "headline": ["typography", "text"], "font": ["typography"], "type": ["typography"],
    "animation": ["motion", "animate", "transition"], "motion": ["animation", "animate"], "shader": ["glsl", "webgl", "fragment"],
    "webgl": ["glsl", "three", "shader"], "3d": ["three", "r3f", "webgl"], "threejs": ["three", "r3f"], "cursor": ["pointer", "mouse", "trail"],
    "mouse": ["cursor", "pointer"], "button": ["cta", "microinteraction"], "card": ["grid", "bento"], "hero": ["landing", "header"],
    "nav": ["navigation", "menu"], "menu": ["navigation", "nav"], "transition": ["page-transition", "route"], "logo": ["brand", "mark"],
    "dashboard": ["chart", "data", "visualization"], "chart": ["visualization", "dashboard", "graph"], "dark": ["night", "noir"],
    "retro": ["vintage", "nostalgia"], "futuristic": ["futurism", "cyberpunk"], "minimal": ["minimalism", "whitespace"], "brutal": ["brutalism"],
}


class Entry(object):
    def __init__(self, kind: str, key: str, fields: Mapping[str, List[str]], payload: Dict[str, Any], phrase_text: str = ""):
        self.kind = kind
        self.key = key
        self.fields = fields
        self.payload = payload
        self.phrase_text = phrase_text.lower()


def build_idf(entries: Sequence[Entry]) -> Dict[str, float]:
    df = {}  # type: Dict[str, int]
    for e in entries:
        seen = set()  # type: set
        for toks in e.fields.values():
            seen.update(toks)
        for t in seen:
            df[t] = df.get(t, 0) + 1
    n = max(len(entries), 1)
    return {t: math.log(1.0 + n / (1.0 + c)) + 0.5 for t, c in df.items()}


def score_entry(entry: Entry, qtokens: Sequence[str], expansions: Mapping[str, Sequence[str]], idf: Mapping[str, float], weights: Mapping[str, float], phrase: str) -> float:
    """Weighted token score. A query token matches directly, or at reduced weight through a synonym."""
    total = 0.0
    matched = 0
    for tok in qtokens:
        direct = 0.0
        for fname, toks in entry.fields.items():
            if tok in toks:
                direct = max(direct, weights.get(fname, 1.0) * (1.0 + math.log(toks.count(tok))))
        if direct:
            matched += 1
            total += direct * idf.get(tok, 1.0)
            continue
        via_synonym = 0.0
        for syn in expansions.get(tok, ()):
            for fname, toks in entry.fields.items():
                if syn in toks:
                    via_synonym = max(via_synonym, weights.get(fname, 1.0) * SYNONYM_WEIGHT * idf.get(syn, 1.0))
        if via_synonym:
            matched += 1
            total += via_synonym
    if not matched:
        return 0.0
    if len(qtokens) > 1:
        total *= 0.5 + 0.5 * (matched / float(len(qtokens)))
        if phrase and phrase in entry.phrase_text:
            total += 3.0
    return total


def license_info(source_ids: Sequence[str], sources: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    redis = catalog.derive_redistribution(list(source_ids), sources) if source_ids else "redistributable_with_notice"
    reuse = catalog.reuse_for(redis) if source_ids else ("original", "Project-authored guidance (MIT).")
    items = []
    for sid in source_ids:
        s = sources.get(sid)
        if s:
            items.append({"id": sid, "license": s["license"], "license_status": s["license_status"], "redistribution_status": s["redistribution_status"]})
    return {
        "sources": items,
        "license_status": catalog.derive_license_status(list(source_ids), sources) if source_ids else "verified",
        "redistribution_status": redis if source_ids else "original",
        "reuse": reuse[0],
        "reuse_guidance": reuse[1],
    }


def file_license_info(info: Dict[str, Any], source: Mapping[str, Any], parts: Sequence[catalog.Part]) -> Dict[str, Any]:
    """The licence facts of one file: those of its source, unless it is recorded as being under other terms."""
    if not parts:
        return dict(info, license=source["license"])
    own = catalog.combined_terms(parts)
    reuse = catalog.reuse_for(own.redistribution_status)
    status = "pending_verification" if own.redistribution_status == "pending_verification" else "verified"
    return dict(info, license=own.license, license_note=own.note, license_status=status, redistribution_status=own.redistribution_status, reuse=reuse[0], reuse_guidance=reuse[1])


def pattern_entries(layout: Layout, sources: Mapping[str, Mapping[str, Any]]) -> List[Entry]:
    entries = []
    parts_of = catalog.part_finder(layout, sources)
    for p in catalog.load_patterns(layout):
        sids = list(p.get("source_ids") or [])
        fields = {
            "id": tokenize(p["id"]), "title": tokenize(p["title"]), "tags": [t for tag in p.get("tags", []) for t in tokenize(tag)],
            "category": tokenize(p["category"]), "use_cases": [t for u in p.get("use_cases", []) for t in tokenize(u)],
            "summary": tokenize(p.get("summary", "")), "frameworks": [t for f in p.get("frameworks", []) for t in tokenize(f)],
            "dependencies": [t for d in p.get("dependencies", []) for t in tokenize(d)], "source_ids": [t for s in sids for t in tokenize(s)],
            "notes": tokenize(p.get("notes", "")),
            "fit": [t for key in FIT_SEARCH_KEYS for v in (p.get("fit") or {}).get(key, []) for t in tokenize(v)],
        }
        info = license_info(sids, sources)
        payload = dict(p)
        payload.update(info)
        payload["stricter_files"] = catalog.stricter_files(p, payload["redistribution_status"], parts_of)
        payload["type"] = "pattern"
        phrase = " ".join([p["title"], p.get("summary", ""), " ".join(p.get("use_cases", [])), " ".join(p.get("tags", []))])
        entries.append(Entry("pattern", p["id"], fields, payload, phrase))
    return entries


def doc_entries(layout: Layout, sources: Mapping[str, Mapping[str, Any]]) -> List[Entry]:
    entries = []
    for d in knowledge.iter_docs(layout):
        if not d.meta:
            continue
        sids = list(d.meta.get("source_ids") or [])
        headings = " ".join(re.findall(r"^#{1,4}\s+(.+)$", d.body, re.MULTILINE))
        fields = {
            "title": tokenize(str(d.meta.get("title", ""))), "summary": tokenize(str(d.meta.get("summary", ""))), "headings": tokenize(headings),
            "body": tokenize(d.body[:6000]), "kind": tokenize(str(d.meta.get("kind", ""))), "source_ids": [t for s in sids for t in tokenize(s)],
        }
        payload = {"type": "doc", "id": d.rel, "title": d.meta.get("title"), "kind": d.meta.get("kind"), "summary": d.meta.get("summary"),
                   "source_ids": sids, "pattern_ids": list(d.meta.get("pattern_ids") or []), "path": str(d.path)}
        payload.update(license_info(sids, sources))
        entries.append(Entry("doc", d.rel, fields, payload, str(d.meta.get("title", "")) + " " + str(d.meta.get("summary", ""))))
    return entries


def file_entries(layout: Layout, sources: Mapping[str, Mapping[str, Any]], index: Mapping[str, Any], behind: Sequence[str] = ()) -> List[Entry]:
    """Entries for indexed files; for a source whose index is ``behind`` its download only those that are still there."""
    entries = []
    parts_of = catalog.part_finder(layout, sources)
    for sid, sdata in sorted(index.get("sources", {}).items()):
        if sid not in sources:
            continue
        info = license_info([sid], sources)
        base = layout.source_path(sources[sid])
        for f in sdata.get("files", []):
            if f["kind"] in ("test", "license", "data", "package") or (sid in behind and not (base / f["path"]).is_file()):
                continue
            fields = {
                "path": tokenize(f["path"]), "title": tokenize(str(f.get("title", ""))), "exports": [t for e in f.get("exports", []) for t in tokenize(e)],
                "tags": [t for tag in f.get("tags", []) for t in tokenize(tag)], "kind": tokenize(f["kind"]), "source": tokenize(sid),
            }
            payload = {"type": "file", "id": "%s:%s" % (sid, f["path"]), "source_id": sid, "path": str(base / f["path"]), "kind": f["kind"],
                       "title": f.get("title"), "tags": f.get("tags", []), "size": f.get("size")}
            payload.update(file_license_info(info, sources[sid], parts_of(sid, f["path"])))
            entries.append(Entry("file", payload["id"], fields, payload, f["path"]))
    return entries


def gpu_of(p: Mapping[str, Any]) -> str:
    return (p.get("performance") or {}).get("gpu_intensity", "unknown")


def within_gpu(p: Mapping[str, Any], limit: Optional[str]) -> bool:
    """Whether a pattern stays below a GPU limit; an unknown load counts as medium."""
    return not limit or GPU_ORDER.get(gpu_of(p), 2) <= GPU_ORDER[limit]


def motion_safe(p: Mapping[str, Any]) -> bool:
    """Whether a pattern does not move, or says what to show instead when less motion is wanted."""
    acc = p.get("accessibility") or {}
    return acc.get("motion", "none") == "none" or bool(acc.get("reduced_motion_alternative"))


def passes_filters(p: Mapping[str, Any], args: argparse.Namespace) -> bool:
    """Whether a pattern, note or file passes the options of ``search``."""
    if p["type"] != "pattern":
        if args.source and not any(s in args.source for s in (p.get("source_ids") or [p.get("source_id")])):
            return False
        if args.license_status and p.get("license_status") not in args.license_status:
            return False
        if args.redistribution and p.get("redistribution_status") not in args.redistribution:
            return False
        return True

    def none_of(wanted: Sequence[str], have: Sequence[Any]) -> bool:
        return bool(wanted) and not {w.lower() for w in wanted} & {str(h).lower() for h in have}

    if none_of(args.category, [p["category"]]) or any(none_of([tag], p.get("tags", [])) for tag in args.tag):
        return False
    if args.framework and not frameworks.usable_with(p.get("frameworks") or [], args.framework):
        return False
    if none_of(args.source, p.get("source_ids", [])) or none_of(args.dependency, p.get("dependencies", [])):
        return False
    if args.license_status and p.get("license_status") not in args.license_status:
        return False
    if args.redistribution and p.get("redistribution_status") not in args.redistribution:
        return False
    if args.use_case and not any(args.use_case.lower() in u.lower() for u in p.get("use_cases", [])):
        return False
    if none_of(args.status, [p.get("implementation_status")]):
        return False
    if not within_gpu(p, args.max_gpu) or args.reduced_motion_safe and not motion_safe(p):
        return False
    return args.webgl is None or uses_webgl(p) == args.webgl


def uses_webgl(p: Mapping[str, Any]) -> bool:
    return bool(set(p.get("frameworks") or []) & WEBGL_FRAMEWORKS or set(p.get("tags") or []) & WEBGL_TAGS
                or gpu_of(p) == "high")


def decorate(layout: Layout, sources: Mapping[str, Mapping[str, Any]], p: Dict[str, Any], check_files: bool = True) -> Dict[str, Any]:
    """Add absolute paths and local availability to a result payload.

    Looking for every cited file costs far more than the rest, so a caller that only ranks passes ``check_files=False``.
    """
    out = dict(p)
    if p["type"] == "pattern":
        files = []
        missing = set()  # type: set
        for ref in (p.get("source_paths") or []) if check_files else []:
            sid, rel = catalog.split_source_path(ref)
            src = sources.get(sid)
            full = layout.source_path(src) / rel if src else None
            present = bool(full and full.exists())
            if src and not present and not layout.source_path(src).is_dir():
                missing.add(sid)
            files.append({"ref": ref, "path": str(full) if full else None, "present": present})
        out["files"] = files
        out["missing_sources"] = sorted(missing)
        for field in ("knowledge_doc", "recipe"):
            if p.get(field):
                out[field + "_path"] = str(layout.root / p[field])
    return out


def reuse_text(r: Mapping[str, Any]) -> str:
    """The reuse class of a pattern, never without the files it does not cover."""
    return r["reuse"] + (" except files with stricter terms" if r["stricter_files"] else "")
