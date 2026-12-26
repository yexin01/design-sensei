#!/usr/bin/env python3
"""Validate the catalog: schemas, cross references, licenses and knowledge notes.

``design-sensei catalog validate`` checks

  * catalog/sources.yaml, patterns.yaml and licenses.yaml against their JSON Schemas
  * unique ids, source references, pinned commits and acquisition consistency
  * license / redistribution consistency (a source cannot claim to be redistributable
    with a custom or missing license, or be 'verified' against its review ledger entry)
  * every `source-id:path` file reference of every pattern and knowledge note: when a
    source is present in the local library the file must exist at the pinned commit.
    A checkout that is not at the pin (an old download) is reported once, with the
    sync command, and its files are not judged
  * front matter of every note under knowledge/
  * in all Markdown of the toolkit: relative links and their anchors, [[pattern-id]]s and
    `source-id:path` citations

Errors make the command exit 1. Warnings do not, unless --strict is given (CI uses it).
"""

from __future__ import annotations

import argparse
import datetime
import glob
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import EXIT_FAILURE, EXIT_OK
from dslib import catalog, gitops, knowledge, mdcheck
from dslib.cli import add_global_options, print_json, run_with_layout
from dslib.jsonschema_lite import SchemaError, validate
from dslib.paths import Layout

# The 18 sources the project was asked to track, normalized (lowercase, no trailing slash / .git).
REQUIRED_SOURCE_URLS = [
    "https://github.com/leonxlnx/taste-skill",
    "https://github.com/google-labs-code/design.md",
    "https://github.com/yihui-dev/awesome-opus5-5-videos",
    "https://styles.refero.design",
    "https://uxplanet.org/50-design-styles-every-designer-should-know-for-better-prompting-56c09d55db62",
    "https://github.com/collidingscopes/liquid-logo",
    "https://github.com/nischayhq/skiper-ui",
    "https://github.com/ashutoshx7/vengeanceui",
    "https://github.com/danielpetho/fancy",
    "https://github.com/davidhdev/react-bits",
    "https://animmasterlib.dev",
    "https://github.com/facebook/astryx",
    "https://github.com/pmndrs/react-three-fiber",
    "https://github.com/dashersw/liquid-glass-js",
    "https://github.com/ruucm/shadergradient",
    "https://github.com/img2threejs/img2threejs",
    "https://github.com/darkroomengineering/lenis",
    "https://github.com/greensock/gsap",
]


class Report(object):
    def __init__(self) -> None:
        self.errors = []  # type: List[str]
        self.warnings = []  # type: List[str]
        self.notes = []  # type: List[str]
        self.stale = {}  # type: Dict[str, str]  # source id -> why its file references cannot be judged
        self.check_files = True  # False: structure only (before a sync, when downloads may be older than the catalog)
        self.require_sources = False
        self.malformed = set()  # type: Set[str]  # source ids whose entry fails its schema: referred to, not judged

    def error(self, where: str, message: str) -> None:
        self.errors.append("%s: %s" % (where, message))

    def warn(self, where: str, message: str) -> None:
        self.warnings.append("%s: %s" % (where, message))

    def note(self, message: str) -> None:
        self.notes.append(message)


def _normalize(url: str) -> str:
    return gitops.normalize_url(url)


def _load(report: Report, layout: Layout, path: Path, schema_name: str) -> Optional[Any]:
    where = path.name
    try:
        data = catalog.load_yaml(path)
    except catalog.CatalogError as exc:
        report.error(where, str(exc))
        return None
    try:
        schema = catalog.load_json(layout.schemas_dir / schema_name)
        problems = validate(data, schema)
    except (catalog.CatalogError, SchemaError) as exc:
        report.error(schema_name, str(exc))
        return None
    for problem in problems:
        report.error(where, problem)
    return data


def _in_sparse_set(rel: str, sparse: List[str]) -> bool:
    return "/" not in rel.rstrip("/") or any(rel == s or rel.startswith(s.rstrip("/") + "/") for s in sparse)


def _downloaded(rel: str, sparse: List[str]) -> bool:
    """For a path a source entry declares: whether a cone-mode checkout can hold it at all. Besides the folders
    themselves it takes the files directly in each of their parent folders."""
    parent = rel.rstrip("/").rpartition("/")[0]
    return _in_sparse_set(rel, sparse) or any(s.startswith(parent + "/") for s in sparse)


def _items(data: Any, key: str) -> List[Any]:
    value = data.get(key) if isinstance(data, dict) else None
    return value if isinstance(value, list) else []


def _strings(value: Any) -> List[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _entry_checker(layout: Layout, schema_name: str, definition: str) -> Callable[[Any], bool]:
    """Whether one list entry fits its schema. The problems themselves are reported for the whole file by _load;
    the rules below read fields freely, so they only get entries that have the right shape."""
    try:
        schema = catalog.load_json(layout.schemas_dir / schema_name)
        node = schema["definitions"][definition]
    except (catalog.CatalogError, KeyError, TypeError):
        return lambda item: False

    def fits(item: Any) -> bool:
        try:
            return not validate(item, node, schema)
        except SchemaError:
            return False

    return fits


def stale_checkouts(layout: Layout, sources: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    """Downloaded sources whose checkout is not at the pinned commit, with what to do about each."""
    out = {}  # type: Dict[str, str]
    for sid, src in sources.items():
        if catalog.unsafe_relative_path(str(src.get("local_path", sid))) or "acquisition_method" not in src:
            continue  # reported by the structural checks
        found = catalog.stale_checkout(layout.source_path(src), src)
        if found:
            out[sid] = "stale checkout: checkout is at %s but pin is %s - run `design-sensei sources sync %s`" % (found[0][:7], found[1][:7], sid)
    return out


def check_path_reference(report: Report, layout: Layout, sources: Dict[str, Dict[str, Any]], sid: str, rel: str) -> Tuple[str, str]:
    """Return (state, detail) with state in ok | missing | unchecked | invalid."""
    src = sources.get(sid)
    if src is None:
        return "invalid", "unknown source id %r" % sid
    reason = catalog.unsafe_relative_path(rel)
    if reason:
        return "invalid", "path %r %s" % (rel, reason)
    if sid in report.malformed:
        return "unchecked", "the entry of %r in sources.yaml is malformed" % sid
    if src["acquisition_method"] == "reference_only":
        return "invalid", "source %r is reference-only, there are no local files to point at" % sid
    root = layout.source_path(src)
    if not report.check_files:
        return "unchecked", "file references are not checked"
    if sid in report.stale:
        return "unchecked", report.stale[sid]
    if not root.is_dir():
        return "unchecked", "source %r is not present locally" % sid
    target = rel.rstrip("/")
    if os.path.lexists(os.path.join(str(root), target)):  # the name as written first: route folders like "[slug]"
        return "ok", ""
    wildcard = any(ch in target for ch in "*?[")
    if wildcard:
        base = glob.escape(str(root)) + "/"
        if glob.glob(base + target) or ("[" in target and glob.glob(base + target.replace("[", "[[]"))):
            return "ok", ""
    if src["acquisition_method"] == "git_sparse" and not _in_sparse_set(target, list(src.get("sparse_paths") or [])):
        if report.require_sources:
            return "missing", "%s cannot be verified: it is outside the sparse checkout of %s" % (rel, sid)
        return "unchecked", "%s is outside the sparse checkout of %s" % (rel, sid)
    if wildcard:
        return "missing", "glob %r matches nothing in %s" % (rel, sid)
    return "missing", "%s does not exist in %s at the checked-out commit" % (rel, sid)


def _license_data(report: Report, layout: Layout) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """(policy by SPDX id, review by source id), reading only what has the right shape."""
    try:
        data = catalog.load_licenses(layout)
    except catalog.CatalogError:
        data = {}
    table = data.get("policy")
    spdx = table.get("spdx") if isinstance(table, dict) else None
    policy = {k: v for k, v in spdx.items() if isinstance(v, dict)} if isinstance(spdx, dict) else {}
    reviews = {}  # type: Dict[str, Dict[str, Any]]
    for review in _items(data, "reviews"):
        if not isinstance(review, dict) or not isinstance(review.get("source_id"), str):
            continue
        sid = review["source_id"]
        if sid in reviews:
            report.error("licenses.yaml[%s]" % sid, "duplicate review for this source")
        reviews[sid] = review
    return policy, reviews


def _check_review(report: Report, where: str, src: Dict[str, Any], review: Optional[Dict[str, Any]]) -> None:
    """Every downloadable source has a review of the pinned commit, and 'verified' agrees with it."""
    if review is None:
        report.warn(where, "no review entry in licenses.yaml (run: design-sensei licenses scan %s --write)" % src["id"])
        return
    if review.get("reviewed_commit") != src.get("pinned_commit"):
        report.warn(where, "license review was done at %s but the pin is %s" % (str(review.get("reviewed_commit") or "-")[:7], str(src.get("pinned_commit") or "-")[:7]))
    if src["license_status"] != "verified":
        return
    state, found, declared = review.get("review_status"), review.get("spdx_detected"), src["license"]
    if state not in ("auto_checked", "human_reviewed"):
        report.error(where, "license_status 'verified' but the license review is %s" % state)
    elif found != declared and not (state == "human_reviewed" and found == "LicenseRef-Custom"):  # a person may accept a variant, not another license
        report.error(where, "license_status 'verified' but the license review detected %s, not %s" % (found, declared))


def _check_exceptions(report: Report, where: str, src: Dict[str, Any]) -> None:
    sparse = [str(p) for p in src.get("sparse_paths") or []]
    for item in src.get("license_exceptions") or []:
        rel = item["path"]
        reason = catalog.unsafe_relative_path(rel)
        if reason:
            report.error(where, "license_exceptions path %r %s" % (rel, reason))
        elif src["acquisition_method"] == "reference_only":
            report.error(where, "license_exceptions need a downloadable source")
        elif src["acquisition_method"] == "git_sparse" and not _downloaded(rel, sparse):
            report.error(where, "license_exceptions path %s is outside sparse_paths, so it is never downloaded" % rel)


def validate_sources(report: Report, layout: Layout, data: Dict[str, Any], strict: bool) -> Dict[str, Dict[str, Any]]:
    index = {}  # type: Dict[str, Dict[str, Any]]
    seen_urls = {}  # type: Dict[str, str]
    seen_paths = {}  # type: Dict[str, str]
    policy, reviews = _license_data(report, layout)
    fits = _entry_checker(layout, "sources.schema.json", "source")
    # "Today" where it is already latest (UTC+14), so a maintainer east of the CI machine is not in its future.
    latest = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=14)).date().isoformat()
    for src in _items(data, "sources"):
        if not isinstance(src, dict) or not isinstance(src.get("id"), str):
            continue
        sid = src["id"]
        where = "sources.yaml[%s]" % sid
        if sid in index:
            report.error(where, "duplicate source id")
            continue
        index[sid] = src
        url = _normalize(str(src.get("url", "")))
        if url in seen_urls:
            report.error(where, "duplicate url (also used by %s)" % seen_urls[url])
        seen_urls[url] = sid
        if not fits(src):
            report.malformed.add(sid)
            continue
        local = str(src.get("local_path", sid))
        if catalog.unsafe_relative_path(local):
            report.error(where, "local_path %r %s" % (local, catalog.unsafe_relative_path(local)))
        if local in seen_paths:
            report.error(where, "local_path %r is also used by %s" % (local, seen_paths[local]))
        seen_paths[local] = sid
        method = src.get("acquisition_method")
        stype = src.get("type")
        if stype in catalog.SOURCE_TYPES_WITHOUT_CLONE and method != "reference_only":
            report.error(where, "type %s cannot be downloaded; acquisition_method must be reference_only" % stype)
        if stype == "git_repository" and method == "reference_only":
            report.note("%s is a git repository registered as reference-only (never cloned)" % sid)
        if method in ("git_shallow", "git_sparse"):
            if gitops.url_problem(str(src.get("url", ""))):
                report.error(where, "git sources are cloned over https only: %s" % gitops.url_problem(str(src.get("url", ""))))
            branch = src.get("default_branch")
            if branch is not None and gitops.ref_problem(str(branch)):
                report.error(where, "default_branch: %s" % gitops.ref_problem(str(branch)))
            if stype != "git_repository":
                report.error(where, "acquisition_method %s requires type git_repository" % method)
            if not src.get("pinned_commit"):
                (report.error if strict else report.warn)(where, "git source has no pinned_commit (run: design-sensei sources sync %s --update --write-pins)" % sid)
            if not src.get("default_branch"):
                report.warn(where, "git source has no default_branch")
        if method == "git_sparse":
            paths = src.get("sparse_paths") or []
            if not paths:
                report.error(where, "git_sparse requires a non-empty sparse_paths list")
            for rel in paths:
                reason = catalog.unsafe_relative_path(str(rel)) or ("must not start with '-'" if str(rel).startswith("-") else None)
                if reason:
                    report.error(where, "sparse path %r %s" % (rel, reason))
        elif src.get("sparse_paths"):
            report.error(where, "sparse_paths is only allowed with acquisition_method git_sparse")
        license_file = src.get("license_file")
        if license_file is not None:
            reason = catalog.unsafe_relative_path(str(license_file))
            if reason:
                report.error(where, "license_file %r %s" % (license_file, reason))
            elif method == "reference_only":
                report.error(where, "license_file needs a downloadable source")
            elif method == "git_sparse" and not _downloaded(str(license_file), [str(p) for p in src.get("sparse_paths") or []]):
                report.error(where, "license_file %s is outside sparse_paths, so it is never downloaded" % license_file)
        _check_exceptions(report, where, src)
        if method == "reference_only" and src.get("pinned_commit") and stype != "git_repository":
            report.error(where, "pinned_commit makes no sense for a %s" % stype)
        lic, lstatus, redis = src["license"], src["license_status"], src["redistribution_status"]
        if lstatus == "verified":
            if lic == "NOASSERTION" or lic.startswith("LicenseRef-"):
                report.error(where, "license_status 'verified' needs a concrete SPDX id, not %s" % lic)
            if method == "reference_only":
                report.error(where, "license_status 'verified' is impossible for a reference-only source (no license files are inspected)")
            if lic not in policy:
                report.warn(where, "SPDX id %s is not in the policy table of licenses.yaml" % lic)
        if redis == "redistributable_with_notice":
            if lstatus != "verified":
                report.error(where, "redistribution_status redistributable_with_notice requires license_status verified (is %s)" % lstatus)
            elif lic not in policy:
                report.error(where, "license %s is not in the policy table of licenses.yaml, so it cannot be redistributable_with_notice" % lic)
            elif policy[lic].get("class") not in ("permissive", "public_domain"):
                report.error(where, "license %s has policy class %s and cannot be redistributable_with_notice" % (lic, policy[lic].get("class")))
        if lstatus == "not_found" and redis not in ("unresolved", "reference_only"):
            report.error(where, "a source with no license (not_found) must be unresolved or reference_only")
        if lstatus == "proprietary_terms" and redis != "reference_only":
            report.error(where, "proprietary_terms sources must be reference_only")
        if src.get("last_checked") and src["last_checked"] > latest:
            report.error(where, "last_checked %s is in the future" % src["last_checked"])
        if method != "reference_only":
            _check_review(report, where, src, reviews.get(sid))
    for reviewed in reviews:
        if reviewed not in index:
            report.error("licenses.yaml[%s]" % reviewed, "review refers to an unknown source")
    required = set(REQUIRED_SOURCE_URLS)
    missing = sorted(required - set(seen_urls))
    for url in missing:
        (report.error if strict else report.warn)("sources.yaml", "required upstream source missing from the catalog: %s" % url)
    return index


def validate_patterns(report: Report, layout: Layout, data: Dict[str, Any], sources: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    index = {}  # type: Dict[str, Dict[str, Any]]
    well_formed = {}  # type: Dict[str, Dict[str, Any]]
    fits = _entry_checker(layout, "patterns.schema.json", "pattern")
    unchecked = 0
    checked = 0
    for pat in _items(data, "patterns"):
        if not isinstance(pat, dict) or not isinstance(pat.get("id"), str):
            continue
        pid = pat["id"]
        where = "patterns.yaml[%s]" % pid
        if pid in index:
            report.error(where, "duplicate pattern id")
            continue
        index[pid] = pat
        if not fits(pat):
            continue
        well_formed[pid] = pat
        sids = pat["source_ids"]
        for sid in sids:
            if sid not in sources:
                report.error(where, "unknown source id %r" % sid)
        if pat.get("provenance") in ("upstream", "mixed") and not sids:
            report.error(where, "provenance %s needs at least one source_ids entry" % pat["provenance"])
        if pat.get("provenance") == "original" and sids:
            report.warn(where, "provenance 'original' lists sources; use 'mixed' if the pattern is informed by them")
        for ref in pat.get("source_paths") or []:
            sid, rel = catalog.split_source_path(ref)
            if sid not in sids:
                report.error(where, "source_paths entry %r uses source %r which is not in source_ids" % (ref, sid))
                continue
            state, detail = check_path_reference(report, layout, sources, sid, rel)
            if state in ("invalid", "missing"):
                report.error(where, "source_paths entry %r: %s" % (ref, detail))
            elif state == "unchecked":
                unchecked += 1
            else:
                checked += 1
        derived = catalog.derive_license_status(sids, sources)
        if "license_status" in pat and pat["license_status"] != derived and all(sid in sources for sid in sids):
            report.error(where, "license_status %s does not match the status derived from its sources (%s)" % (pat["license_status"], derived))
        status = pat.get("implementation_status")
        for field in ("knowledge_doc", "recipe"):
            target = pat.get(field)
            if target:
                if catalog.unsafe_relative_path(target) or not target.startswith("knowledge/"):
                    report.error(where, "%s %r must be a path under knowledge/" % (field, target))
                elif not (layout.root / target).is_file():
                    report.error(where, "%s %r does not exist" % (field, target))
        if status in ("recipe_available", "verified_example") and not pat.get("recipe"):
            report.error(where, "implementation_status %s requires a recipe path" % status)
        access = pat["accessibility"]
        if access.get("motion") in ("moderate", "intense") and not access.get("reduced_motion_alternative"):
            report.warn(where, "%s motion without a reduced-motion alternative" % access.get("motion"))
        perf = pat["performance"]
        if perf.get("gpu_intensity") in ("medium", "high") and not perf.get("fallback_required"):
            report.warn(where, "gpu_intensity %s but fallback_required is false" % perf.get("gpu_intensity"))
    for pid, pat in well_formed.items():
        for rel in pat.get("related") or []:
            if rel == pid:
                report.error("patterns.yaml[%s]" % pid, "related lists the pattern itself")
            elif rel not in index:
                report.error("patterns.yaml[%s]" % pid, "related pattern %r does not exist" % rel)
    report.note("%d pattern(s); %d source file reference(s) verified, %d not checkable (source not present or not at its pin, or outside sparse checkout)" % (len(index), checked, unchecked))
    return index


class _Markdown(object):
    """One pass over the toolkit's Markdown: links and anchors, [[pattern-id]]s and `source:path` citations."""

    def __init__(self, report: Report, layout: Layout, sources: Dict[str, Dict[str, Any]], patterns: Dict[str, Dict[str, Any]]):
        self.report, self.layout, self.sources, self.patterns = report, layout, sources, patterns
        self.verified = 0
        self.unchecked = 0
        self.anchors = {}  # type: Dict[str, Set[str]]
        self.texts = {}  # type: Dict[str, str]

    def check(self, path: Path, rel: str, text: str) -> List[str]:
        """Report what does not resolve in one file; return the source ids it cites."""
        self.texts[rel] = text
        problems = mdcheck.broken_links(self.layout, path, text, self.anchors)
        body = mdcheck.strip_fences(text)
        if self.patterns:
            used = re.findall(r"\[\[([a-z0-9-]+)\]\]", mdcheck.prose(text))  # in a code span it only shows the syntax
            problems.extend("[[%s]] is not a pattern id" % pid for pid in used if pid not in self.patterns)
        cited = []  # type: List[str]
        for citation in knowledge.citations(body) if self.sources else []:
            problem = self._citation(citation, cited)
            if problem:
                problems.append(problem)
        for problem in dict.fromkeys(problems):
            self.report.error(rel, problem)
        return list(dict.fromkeys(cited))

    def _citation(self, citation: knowledge.Citation, cited: List[str]) -> Optional[str]:
        sid, ref, last_line = citation
        if sid not in self.sources:
            meant = mdcheck.looks_like_citation(sid, ref, self.sources)
            return "citation `%s:%s` names no source in the catalog" % (sid, ref) if meant else None
        cited.append(sid)
        state, detail = check_path_reference(self.report, self.layout, self.sources, sid, ref)
        if state in ("invalid", "missing"):
            return "citation `%s:%s`: %s" % (sid, ref, detail)
        if state == "unchecked":
            self.unchecked += 1
            return None
        self.verified += 1
        if last_line:
            root = str(self.layout.source_path(self.sources[sid]))
            enough, count = mdcheck.has_lines(os.path.join(root, ref), root, last_line)
            if not enough:
                return "citation `%s:%s` points at line %d, but the file has %d" % (sid, ref, last_line, count)
        return None


def validate_docs(markdown: _Markdown) -> List[knowledge.Doc]:
    """Front matter of the knowledge notes, and what patterns say about them."""
    report, layout, sources, patterns = markdown.report, markdown.layout, markdown.sources, markdown.patterns
    schema = catalog.load_json(layout.schemas_dir / "knowledge-doc.schema.json")
    docs = knowledge.iter_docs(layout)
    for doc in docs:
        where = doc.rel
        if doc.error:
            report.error(where, doc.error)
            continue
        for problem in validate(doc.meta, schema):
            report.error(where, problem)
        meta = doc.meta or {}
        listed = _strings(meta.get("source_ids"))
        for sid in listed:
            if sid not in sources:
                report.error(where, "front matter source_ids has unknown source %r" % sid)
        for pid in _strings(meta.get("pattern_ids")):
            if pid not in patterns:
                report.error(where, "front matter pattern_ids has unknown pattern %r" % pid)
        if meta.get("kind") not in ("guide", "index") and not (meta.get("source_ids") or meta.get("pattern_ids")):
            report.warn(where, "note links to no sources or patterns")
        for sid in markdown.check(doc.path, doc.rel, doc.body):
            if sid not in listed:
                report.warn(where, "cites source %r that is not in its front matter source_ids" % sid)
    by_rel = {d.rel: d for d in docs}
    for pid, pat in patterns.items():
        where = "patterns.yaml[%s]" % pid
        linked = by_rel.get(str(pat.get("knowledge_doc")))
        if linked is not None and linked.meta and pid not in _strings(linked.meta.get("pattern_ids")):
            report.warn(where, "knowledge_doc %s does not list this pattern in its pattern_ids" % linked.rel)
        recipe = by_rel.get(str(pat.get("recipe")))
        # a short recipe may be folded into the pattern's own knowledge note; any other note is a wrong link
        if recipe is not None and recipe is not linked and recipe.meta and recipe.meta.get("kind") != "recipe":
            report.error(where, "recipe %s is neither a note of kind 'recipe' nor the pattern's knowledge_doc" % recipe.rel)
    report.note("%d knowledge note(s); %d file citation(s) verified, %d not checkable" % (len(docs), markdown.verified, markdown.unchecked))
    return docs


def validate_other_markdown(markdown: _Markdown, docs: List[knowledge.Doc]) -> None:
    """The rest of the toolkit's Markdown (skill, commands, agents, docs, indexes), and recipes nothing points at."""
    verified, unchecked, count = markdown.verified, markdown.unchecked, 0
    notes = {d.path for d in docs}
    for path, rel in mdcheck.markdown_files(markdown.layout):
        if path in notes:
            continue
        count += 1
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            markdown.report.error(rel, "cannot read as UTF-8 text: %s" % exc)
            continue
        markdown.check(path, rel, text)
    named = {str(p.get("recipe")) for p in markdown.patterns.values()}
    for doc in docs:
        if doc.rel.startswith("knowledge/implementation-recipes/") and doc.rel not in named:
            if not any(doc.path.name in text for rel, text in markdown.texts.items() if rel != doc.rel):
                markdown.report.warn(doc.rel, "no pattern names this recipe and no other Markdown mentions it")
    markdown.report.note("%d other Markdown file(s) checked for links, pattern ids and citations; %d citation(s) verified, %d not checkable"
                         % (count, markdown.verified - verified, markdown.unchecked - unchecked))


def check_coverage(report: Report, sources: Dict[str, Dict[str, Any]], patterns: Dict[str, Dict[str, Any]], layout: Layout, strict: bool) -> None:
    used: Set[str] = set()
    for pat in patterns.values():
        used.update(_strings(pat.get("source_ids")))
    for doc in knowledge.iter_docs(layout):
        if doc.meta:
            used.update(_strings(doc.meta.get("source_ids")))
    for sid in sources:
        if sid not in used:
            (report.error if strict else report.warn)("sources.yaml[%s]" % sid, "no pattern or knowledge note references this source")


def _check_checkouts(report: Report, layout: Layout, sources: Dict[str, Dict[str, Any]]) -> None:
    """What source entries say about their own files, against the downloads that are present and at their pin."""
    for sid, src in sources.items():
        if sid in report.malformed or src["acquisition_method"] == "reference_only":
            continue
        if catalog.unsafe_relative_path(str(src.get("local_path", sid))):
            continue
        root = layout.source_path(src)
        if not report.check_files or sid in report.stale or not root.is_dir():
            continue
        where = "sources.yaml[%s]" % sid
        for rel in src.get("sparse_paths") or []:
            if not catalog.unsafe_relative_path(rel) and not (root / rel).is_dir():
                report.error(where, "sparse path %r is not a folder in the checkout: a typo or a file name downloads nothing, "
                             "and a checkout older than the catalog needs `design-sensei sources sync %s`" % (rel, sid))
        declared = [("license_file", src["license_file"], Path.is_file)] if src.get("license_file") else []
        declared += [("license_exceptions path", item["path"], Path.exists) for item in src.get("license_exceptions") or []]
        for field, rel, present in declared:
            # Taken literally: a pattern such as "src/*" would pass here and then cover nothing.
            if not catalog.unsafe_relative_path(rel) and (rel.strip("./") == "" or not present(root / rel)):
                report.error(where, "%s: %s does not exist in %s at the checked-out commit" % (field, rel, sid))


def run_validation(layout: Layout, strict: bool = False, check_docs: bool = True, require_sources: bool = False, check_files: bool = True) -> Report:
    report = Report()
    report.check_files = check_files
    report.require_sources = require_sources
    sources_data = _load(report, layout, layout.sources_yaml, "sources.schema.json")
    pattern_files = layout.pattern_files()
    if not pattern_files:
        report.error("patterns.yaml", "missing file: %s" % layout.patterns_yaml)
    merged = {"patterns": []}  # type: Dict[str, Any]
    for path in pattern_files:
        merged["patterns"].extend(_items(_load(report, layout, path, "patterns.schema.json"), "patterns"))
    _load(report, layout, layout.licenses_yaml, "licenses.schema.json")
    sources = validate_sources(report, layout, sources_data, strict) if isinstance(sources_data, dict) else {}
    well_formed = {sid: src for sid, src in sources.items() if sid not in report.malformed}
    if check_files:
        report.stale = stale_checkouts(layout, well_formed)
    _check_checkouts(report, layout, sources)
    patterns = validate_patterns(report, layout, merged, sources) if merged["patterns"] else {}
    if check_docs and sources:
        markdown = _Markdown(report, layout, sources, patterns)
        validate_other_markdown(markdown, validate_docs(markdown))
    if sources and patterns:
        check_coverage(report, sources, patterns, layout, strict)
    for sid, message in report.stale.items():  # one line per source instead of one per file it lacks
        (report.error if require_sources else report.warn)("sources.yaml[%s]" % sid, message)
    if require_sources:
        for sid, src in well_formed.items():
            if src["acquisition_method"] != "reference_only" and not layout.source_path(src).is_dir():
                report.error("sources.yaml[%s]" % sid, "source is not present in the local library (required by --require-sources)")
    report.note("%d source(s)" % len(sources))
    return report


def cmd_validate(layout: Layout, args: argparse.Namespace) -> int:
    report = run_validation(layout, strict=args.strict, check_docs=not args.no_docs, require_sources=args.require_sources)
    failed = bool(report.errors) or (args.strict and bool(report.warnings))
    if args.json:
        print_json({"ok": not failed, "errors": report.errors, "warnings": report.warnings, "notes": report.notes})
    else:
        for line in report.errors:
            print("ERROR   %s" % line)
        for line in report.warnings:
            print("WARNING %s" % line)
        for line in report.notes:
            print("note    %s" % line)
        print("\n%s: %d error(s), %d warning(s)" % ("FAILED" if failed else "OK", len(report.errors), len(report.warnings)))
    return EXIT_FAILURE if failed else EXIT_OK


def add_subcommands(subparsers: "argparse._SubParsersAction") -> None:
    p = subparsers.add_parser("validate", help="validate catalog files and knowledge notes", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--strict", action="store_true", help="treat warnings as errors and require pins, review entries and full source coverage (used by CI)")
    p.add_argument("--no-docs", action="store_true", help="skip knowledge/ note validation")
    p.add_argument("--require-sources", action="store_true", help="fail when a downloadable source is not present locally, so every file reference is verified")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_validate))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="validate_catalog.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True
    add_subcommands(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
