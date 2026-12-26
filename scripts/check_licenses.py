#!/usr/bin/env python3
"""Inspect upstream licenses, keep the review ledger and produce the attribution report.

Commands (also ``design-sensei licenses <command>``):

  check    compare catalog claims with the license files found in local clones
  scan     inspect local clones and (with --write) update catalog/licenses.yaml
  report   write the attribution / third-party notice document (ATTRIBUTION.md)

IMPORTANT: license detection here is a *heuristic text match*. It finds well-known
license texts and obvious restrictions, preserves notices and flags disagreement.
It is not legal analysis. Anything marked custom_terms / needs_human_review needs a
person to read the actual license text before code or assets are reused.
"""

from __future__ import annotations

import argparse
import codecs
import json
import os
import posixpath
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import EXIT_FAILURE, EXIT_OK, EXIT_USAGE
from dslib import catalog, filelock, gitops, yamlite
from dslib.cli import add_global_options, eprint, fail, format_table, print_json, printable, run_with_layout, short
from dslib.jsonschema_lite import validate
from dslib.paths import Layout
from dslib.spdx import CUSTOM
from dslib.spdx import detect as detect_spdx
from dslib.textutil import sha256_file

LICENSE_FILE_RE = re.compile(r"^(licen[cs]e|copying|unlicense|copyright)([-_.][\w.-]*)?$", re.IGNORECASE)
# Other files that carry licence terms: LUCIDE_LICENSE, figtree.LICENSE.txt, THIRD_PARTY_NOTICES.md, OFL.txt ...
OTHER_LICENSE_RE = re.compile(r"licen[cs]e|^third[-_ ]?party|^disclaimer|(^|[-_.])ofl$", re.IGNORECASE)
TEXT_SUFFIXES = ("", ".txt", ".md", ".markdown", ".rst")
MAX_LICENSE_BYTES = 1 << 20
# copyright-header.mjs and license.test.ts are source code about licences, not licence texts
CODE_SUFFIXES = (".js", ".cjs", ".mjs", ".ts", ".tsx", ".jsx", ".py", ".sh", ".go", ".rs", ".java", ".c", ".cpp", ".h", ".css", ".scss", ".vue", ".svelte")
# npm's "SEE LICENSE IN <file>" (and the shorter "SEE <file>")
MANIFEST_POINTER_RE = re.compile(r"^see\s+(?:licen[cs]e\s+in\s+)?(\S+)$", re.IGNORECASE)
NOTICE_FILE_RE = re.compile(r"^notice([-_.][\w.-]*)?$", re.IGNORECASE)
# A year, or (without one) "Copyright (c) Name": not a template's "<year>", "[yyyy]" or "{{author}}".
COPYRIGHT_RE = re.compile(r"^\s*(?:(?:copyright\b(?:\s*(?:\(c\)|©))?|\(c\)|©)\s*\d{4}|copyright\s*(?:\(c\)|©)\s*(?![\[<{\s])\S)", re.IGNORECASE)
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", ".turbo", "vendor", "__pycache__", ".venv"}
MAX_NESTED_DEPTH = 4
MAX_FILES_SCANNED = 100000
MAX_COPYRIGHT_LINES = 12  # per source; the root files' lines come first
# what a package.json in one of these folders describes is a sample, not part of what the source offers
SAMPLE_DIRS = frozenset(["example", "examples", "demo", "demos", "template", "templates", "test", "tests", "fixtures"])


def copyright_lines(text: str, limit: int = 4) -> List[str]:
    out = []  # type: List[str]
    for line in text.splitlines():
        if COPYRIGHT_RE.match(line):
            cleaned = printable(re.sub(r"\s+", " ", line.strip().strip("*#/ ")))
            if cleaned not in out:
                out.append(cleaned)
        if len(out) >= limit:
            break
    return out


def is_license_file(name: str) -> bool:
    return bool(LICENSE_FILE_RE.match(name)) and not name.lower().endswith(CODE_SUFFIXES)


def read_license_text(path: Path) -> Optional[str]:
    """The text of a licence file (UTF-8, or UTF-16 with its byte order mark). None when it is too large to be one."""
    with open(str(path), "rb") as handle:
        data = handle.read(MAX_LICENSE_BYTES + 1)
    if len(data) > MAX_LICENSE_BYTES:
        return None
    wide = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    return data.decode("utf-16" if wide else "utf-8-sig", "replace")


def is_license_material(name: str) -> bool:
    stem, suffix = os.path.splitext(name)
    return is_license_file(name) or (suffix.lower() in TEXT_SUFFIXES and bool(OTHER_LICENSE_RE.search(stem)))


def license_material(root: Path, primary: Sequence[Path]) -> Tuple[List[Path], bool]:
    """Every other file that looks like licence terms, at any depth and in build or vendor folders too: what is
    vendored is what brings other terms. The second value is True when the walk stopped at the file limit."""
    found = []  # type: List[Path]
    skip = set(primary)
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(str(root), followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in ("node_modules", "__pycache__") and not d.startswith("."))
        for name in sorted(filenames):
            scanned += 1
            if scanned > MAX_FILES_SCANNED:
                return found, True
            full = Path(dirpath) / name
            if is_license_material(name) and full not in skip and full.is_file() and not full.is_symlink():
                found.append(full)
    return found, False


def find_license_files(root: Path, nested: bool = False, notices: bool = False) -> List[Path]:
    """License/notice files at the top of ``root``, or with ``nested`` the license files (``notices``: and the NOTICE
    files) anywhere below it, depth-limited."""
    found = []  # type: List[Path]
    if not root.is_dir():
        return found
    if not nested:
        for entry in sorted(root.iterdir()):
            if entry.is_file() and not entry.is_symlink() and (is_license_file(entry.name) or NOTICE_FILE_RE.match(entry.name)):
                found.append(entry)
        return found
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(str(root), followlinks=False):
        rel_depth = len(Path(dirpath).relative_to(root).parts)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") and rel_depth < MAX_NESTED_DEPTH)
        for name in sorted(filenames):
            scanned += 1
            full = Path(dirpath) / name
            if rel_depth > 0 and (is_license_file(name) or (notices and NOTICE_FILE_RE.match(name))) and full.is_file() and not full.is_symlink():
                found.append(full)
        if scanned > MAX_FILES_SCANNED:
            break
    return found


def package_copyrights(root: Path) -> List[str]:
    """Copyright lines below the top that a package carries itself: in a NOTICE file, or in the license file beside a
    package.json (a licence elsewhere is usually an example's or a vendored copy's)."""
    lines = []  # type: List[str]
    own = [p for p in find_license_files(root, nested=True, notices=True)
           if (NOTICE_FILE_RE.match(p.name) or (p.parent / "package.json").is_file()) and not SAMPLE_DIRS & set(p.relative_to(root).parts[:-1])]
    for path in own[:40]:
        try:
            lines.extend(copyright_lines(read_license_text(path) or ""))
        except OSError:
            continue
    return lines


def manifest_licenses(root: Path) -> List[str]:
    """License fields declared by package.json files (root and a bounded number of nested ones)."""
    values = []  # type: List[str]
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(str(root), followlinks=False):
        rel_depth = len(Path(dirpath).relative_to(root).parts)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") and rel_depth < MAX_NESTED_DEPTH)
        manifest = Path(dirpath) / "package.json"
        if "package.json" in filenames and manifest.is_file() and not manifest.is_symlink():  # never follow links out of a clone
            scanned += 1
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError, RecursionError):
                data = None
            if isinstance(data, dict):
                lic = data.get("license")
                if isinstance(lic, dict):
                    lic = lic.get("type")
                if isinstance(lic, str) and lic.strip():
                    values.append(lic.strip())
        if scanned > 400:
            break
    return sorted(set(values))


def declared_license_file(root: Path, src: Dict[str, Any]) -> Optional[Path]:
    """The catalog's ``license_file``: the licence of the downloaded part, when it sits below the repository root."""
    rel = str(src.get("license_file") or "")
    if not rel or catalog.unsafe_relative_path(rel):
        return None
    path = root / rel
    try:
        path.resolve().relative_to(root.resolve())  # a link inside the clone must not lead out of it
    except (OSError, ValueError):
        return None
    return path if path.is_file() and not path.is_symlink() else None


def scan_source(layout: Layout, src: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Inspect one local clone. Returns None when the source is not present locally."""
    root = layout.source_path(src)
    if src["acquisition_method"] == "reference_only" or not root.is_dir():
        return None
    files = find_license_files(root)
    named = declared_license_file(root, src)
    if named is not None and named not in files:
        files.insert(0, named)  # it speaks for what is downloaded, so it is the licence that gets compared
    license_files = []  # type: List[Dict[str, str]]
    detected = []  # type: List[str]
    copyrights = []  # type: List[str]
    restrictions = []  # type: List[str]
    for path in files:
        rel = path.relative_to(root).as_posix()
        license_files.append({"path": rel, "sha256": sha256_file(str(path))})
        try:
            text = read_license_text(path)
        except OSError:
            continue
        copyrights.extend(copyright_lines(text or ""))
        if NOTICE_FILE_RE.match(path.name):
            continue  # a notice says who, not under which licence
        spdx, hints = (CUSTOM, ["a license file is over 1 MB and was not read"]) if text is None else detect_spdx(text)
        detected.append(spdx)
        for hint in hints:
            if hint not in restrictions:
                restrictions.append(hint)
    nested = []  # type: List[Dict[str, str]]
    others, truncated = license_material(root, files)
    for path in others:
        try:
            text = read_license_text(path)
            digest = sha256_file(str(path))
        except OSError:
            continue
        spdx = CUSTOM if text is None else detect_spdx(text)[0]
        nested.append({"path": path.relative_to(root).as_posix(), "spdx": spdx, "sha256": digest})
    return {
        "source_id": src["id"],
        "license_files": license_files,
        "spdx_detected": detected[0] if detected else "NONE",
        "all_detected": detected,
        "copyright": list(dict.fromkeys(copyrights + package_copyrights(root)))[:MAX_COPYRIGHT_LINES],
        "restrictions": restrictions,
        "package_manifest_licenses": manifest_licenses(root),
        "nested_license_files": nested,
        "nested_search_truncated": truncated,
        "commit": gitops.head_commit(str(root)) if gitops.is_repo(str(root)) else None,
    }


# ---------------------------------------------------------------------------
# comparison
# ---------------------------------------------------------------------------

class Finding(object):
    def __init__(self, source_id: str, level: str, code: str, message: str, reviewed: bool = False):
        self.source_id, self.level, self.code, self.message, self.reviewed = source_id, level, code, message, reviewed

    def as_dict(self) -> Dict[str, str]:
        return {"source": self.source_id, "level": self.level, "code": self.code, "message": self.message}


def _declared_matches(declared: str, detected: str) -> bool:
    return declared == detected or (declared.startswith("LicenseRef-") and detected == CUSTOM)


def _changes(review: Dict[str, Any], scan: Dict[str, Any]) -> List[str]:
    """What of the license material differs from what the ledger recorded."""
    out = []
    if {f["path"]: f["sha256"] for f in review.get("license_files", [])} != {f["path"]: f["sha256"] for f in scan["license_files"]}:
        out.append("license files")
    if sorted(review.get("package_manifest_licenses") or []) != scan["package_manifest_licenses"]:
        out.append("package manifest licenses")
    if review.get("spdx_detected") != scan["spdx_detected"]:
        out.append("detected license")
    return out


def _reviewed(review: Optional[Dict[str, Any]], scan: Dict[str, Any]) -> bool:
    """A person recorded a conclusion (``notes``) about exactly what is there now: same commit, license files (byte for
    byte), manifest fields and detected licence."""
    if not review or not str(review.get("notes") or "").strip() or _changes(review, scan):
        return False
    return not scan["commit"] or review.get("reviewed_commit") == scan["commit"]


def _points_at(value: str, paths: Sequence[str]) -> bool:
    """A manifest "license" that only names one of the license files that were read."""
    m = MANIFEST_POINTER_RE.match(value.strip())
    if not m:
        return False
    named = m.group(1)
    return any(p == named or p.endswith("/" + named) for p in paths)


def _under(path: str, parents: Sequence[str]) -> bool:
    return any(path == p or path.startswith(p + "/") for p in parents)


def check_source(layout: Layout, src: Dict[str, Any], review: Optional[Dict[str, Any]], scan: Optional[Dict[str, Any]]) -> List[Finding]:
    sid = src["id"]
    out = []  # type: List[Finding]
    for part in catalog.license_exceptions([sid], {sid: src}):
        out.append(Finding(sid, "info", "license_exception", "other terms: %s" % part))
    if src["acquisition_method"] == "reference_only":
        out.append(Finding(sid, "info", "reference_only", "reference-only source: no local license files; terms must be read at %s" % src["url"]))
        if src["license_status"] == "verified":
            out.append(Finding(sid, "error", "claims_verified", "license_status is 'verified' but the source is never downloaded"))
        return out
    if scan is None:
        out.append(Finding(sid, "info", "not_synced", "not present locally; run: design-sensei sources sync %s" % sid))
        return out
    declared = str(src["license"])
    detected = scan["spdx_detected"]
    status = src["license_status"]
    paths = [f["path"] for f in scan["license_files"]]
    # A known situation a person already wrote up is information; anything that changed since is a warning again.
    reviewed = status != "verified" and _reviewed(review, scan)
    note = " (as recorded in the review)" if reviewed else ""
    # A person may accept a text this tool does not recognise as the declared licence, but not another licence.
    accepted = bool(review) and detected == CUSTOM and not _declared_matches(declared, detected) \
        and (review or {}).get("review_status") == "human_reviewed" and not _changes(review or {}, scan)

    def known(code: str, message: str) -> None:
        out.append(Finding(sid, "info" if reviewed else "warning", code, message + note, reviewed))

    wanted = src.get("license_file")
    if wanted and wanted not in paths:
        out.append(Finding(sid, "error", "license_file_missing", "license_file %s is not in the checkout" % wanted))
    manifests = [m for m in scan["package_manifest_licenses"] if not _declared_matches(declared, m) and not _points_at(m, paths)]
    if not scan["license_files"]:
        declares = "; package manifests declare: %s" % ", ".join(scan["package_manifest_licenses"]) if scan["package_manifest_licenses"] else ""
        if status == "verified":
            out.append(Finding(sid, "error", "claims_verified", "license_status is 'verified' but there is no license file at the repository root" + declares))
        else:
            known("no_license_file", "no license file at the repository root" + declares)
        if declared != "NOASSERTION" and not declared.startswith("LicenseRef-"):
            if manifests:  # nothing but manifests speaks, and they disagree with the catalog
                out.append(Finding(sid, "warning", "manifest_differs", "catalog declares %s but package manifests declare %s" % (declared, ", ".join(manifests))))
            elif status != "verified":
                known("declared_without_file", "catalog declares %s but no license file backs it" % declared)
    elif accepted:
        out.append(Finding(sid, "info", "accepted_text", "a person accepted this text as %s" % declared, True))
    elif detected == CUSTOM and status != "verified" and not _declared_matches(declared, detected):
        known("nonstandard_text", "the license text is not the standard %s text" % declared)
    elif not _declared_matches(declared, detected):
        out.append(Finding(sid, "error", "mismatch", "catalog says %s but the license text looks like %s" % (declared, detected)))
    elif status == "pending_verification":
        out.append(Finding(sid, "warning", "ready_to_verify", "license text matches %s; update license_status once reviewed" % detected))
    elif status == "unknown":
        out.append(Finding(sid, "info", "candidate", "%s matches %s; a person can record it as verified" % (paths[0], detected)))
    if (detected == CUSTOM or scan["restrictions"]) and not accepted:
        known("needs_human_review", "custom or restrictive terms (%s); read the license text" % (", ".join(scan["restrictions"]) or "unrecognized text"))
    root_hashes = {f["sha256"] for f in scan["license_files"]}
    declared_parts = [posixpath.normpath(str(e.get("path", ""))) for e in src.get("license_exceptions") or []]
    other = [n for n in scan["nested_license_files"]
             if n.get("sha256") not in root_hashes and (n["spdx"] != detected or n["spdx"] == CUSTOM)]
    unrecorded = [n for n in other if not _under(n["path"], declared_parts)]
    if len(other) > len(unrecorded):
        out.append(Finding(sid, "info", "recorded_licenses", "%d nested license file(s) covered by license_exceptions" % (len(other) - len(unrecorded))))
    if unrecorded and scan["license_files"]:
        listed = ", ".join("%s (%s)" % (n["path"], n["spdx"]) for n in unrecorded[:3])
        out.append(Finding(sid, "warning", "nested_licenses", "nested license files with other licenses, not in license_exceptions: %s%s" % (
            listed, " +%d more (see 'scan --json')" % (len(unrecorded) - 3) if len(unrecorded) > 3 else "")))
    if scan.get("nested_search_truncated"):
        out.append(Finding(sid, "warning", "search_truncated", "only the first %d files were searched for nested licenses" % MAX_FILES_SCANNED))
    if len(set(scan["all_detected"])) > 1:
        out.append(Finding(sid, "warning", "multiple_root_licenses", "several license files with different licenses: %s" % ", ".join(sorted(set(scan["all_detected"])))))
    if manifests and scan["license_files"]:
        out.append(Finding(sid, "warning", "manifest_differs", "package manifests declare %s" % ", ".join(manifests)))
    if review is not None:
        stale = bool(scan["commit"] and review.get("reviewed_commit") and scan["commit"] != review["reviewed_commit"])
        older = bool(scan["commit"] and scan["commit"] != src.get("pinned_commit"))  # an old download says nothing about the pin
        differs = _changes(review, scan)
        if differs:
            out.append(Finding(sid, "warning" if older else "error", "license_changed",
                               "changed since the recorded review: %s (re-run: design-sensei licenses scan %s --write, then read them)" % (", ".join(differs), sid)))
        if stale:
            behind = "; run: design-sensei sources sync %s" % sid if older else ""
            out.append(Finding(sid, "warning", "stale_review", "review was done at %s but the checkout is at %s%s" % (short(review["reviewed_commit"]), short(scan["commit"]), behind)))
        if status == "verified" and review.get("review_status") == "needs_human_review" and not differs:
            out.append(Finding(sid, "warning", "review_pending", "license_status is 'verified' but the review is marked needs_human_review"))
    elif scan["license_files"]:
        out.append(Finding(sid, "warning", "no_review_entry", "no entry in catalog/licenses.yaml (run: design-sensei licenses scan %s --write)" % sid))
    return out


def run_check(layout: Layout, ids: Sequence[str]) -> Tuple[List[Finding], Dict[str, Optional[Dict[str, Any]]]]:
    sources = catalog.load_sources(layout)
    selected = [s for s in sources if not ids or s["id"] in ids]
    ledger = {r["source_id"]: r for r in catalog.load_licenses(layout).get("reviews", [])}
    findings = []  # type: List[Finding]
    scans = {}  # type: Dict[str, Optional[Dict[str, Any]]]
    for src in selected:
        scan = scan_source(layout, src)
        scans[src["id"]] = scan
        findings.extend(check_source(layout, src, ledger.get(src["id"]), scan))
    return findings, scans


# ---------------------------------------------------------------------------
# ledger writing
# ---------------------------------------------------------------------------

LEDGER_HEADER = (
    "# License policy and review ledger. Heuristic detection only - NOT legal advice.\n"
    "# `policy` is hand-written. `reviews` is maintained with:\n"
    "#   design-sensei licenses scan --write\n"
    "# which records what was found in each local clone at its pinned commit. Human fields\n"
    "# (restrictions, notes, review_status) are kept while the license material is unchanged;\n"
    "# when it changes, the entry needs a person again and the old notes move to previous_notes.\n"
)
LEDGER_FIELDS = ("source_id", "license_files", "license_url", "spdx_detected", "copyright", "package_manifest_licenses",
                 "reviewed_commit", "review_status", "restrictions", "notes", "previous_notes")


def merge_review(existing: Optional[Dict[str, Any]], scan: Dict[str, Any], src: Dict[str, Any]) -> Dict[str, Any]:
    review = dict(existing or {})
    # A changed licence file, manifest field or detection: what a person concluded was about something else.
    changed = existing is not None and bool(_changes(existing, scan))
    review["source_id"] = scan["source_id"]
    review["license_files"] = scan["license_files"]
    review["spdx_detected"] = scan["spdx_detected"]
    # a line a person added (from a file header, say) holds for as long as what was looked at is still there
    same_checkout = not changed and existing is not None and existing.get("reviewed_commit") == scan["commit"]
    added = [line for line in (existing or {}).get("copyright") or [] if line not in scan["copyright"]] if same_checkout else []
    review["copyright"] = scan["copyright"] + added
    review["package_manifest_licenses"] = scan["package_manifest_licenses"]
    review["reviewed_commit"] = scan["commit"]
    restrictions = [] if changed else list(review.get("restrictions") or [])
    review["restrictions"] = restrictions + [hint for hint in scan["restrictions"] if hint not in restrictions]
    if changed:
        # what a person wrote about the old material is kept for the next review, apart from what is current
        earlier = [str(review.pop("notes", "") or "").strip()]
        lapsed = [r for r in (existing or {}).get("restrictions") or [] if r not in review["restrictions"]]
        if lapsed:
            earlier.append("Restrictions recorded then: %s." % "; ".join(r.rstrip(".") for r in lapsed))
        if any(earlier):
            review["previous_notes"] = " ".join(part for part in earlier if part)
    needs_human = scan["spdx_detected"] == "NONE" or scan["spdx_detected"].startswith("LicenseRef-") or bool(scan["restrictions"])
    previous = (existing or {}).get("review_status")
    if changed:
        review["review_status"] = "needs_human_review"
    elif previous in ("human_reviewed", "needs_human_review"):
        review["review_status"] = previous  # only a person ends either
    else:
        review["review_status"] = "needs_human_review" if needs_human else "auto_checked"
    review.setdefault("license_url", None)
    return {key: review[key] for key in LEDGER_FIELDS if key in review}


def write_ledger(layout: Layout, scans: Dict[str, Optional[Dict[str, Any]]], sources: List[Dict[str, Any]]) -> List[str]:
    data = catalog.load_licenses(layout)
    reviews = {r["source_id"]: r for r in data.get("reviews", [])}
    index = catalog.by_id(sources)  # type: ignore[arg-type]  # by_id only reads the list
    touched = []  # type: List[str]
    for sid, scan in scans.items():
        if scan is None:
            continue
        before = reviews.get(sid) or {}
        reviews[sid] = merge_review(reviews.get(sid), scan, index[sid])  # type: ignore[arg-type]
        for field, label in (("copyright", "copyright line(s)"), ("restrictions", "restriction(s)")):
            dropped = [line for line in before.get(field) or [] if line not in reviews[sid][field]]
            if dropped:
                eprint("%s: %s no longer recorded: %s (add them again if they still apply)" % (sid, label, "; ".join(dropped)))
        touched.append(sid)
    order = [s["id"] for s in sources]
    data["reviews"] = [reviews[i] for i in order if i in reviews]
    schema = catalog.load_json(layout.schemas_dir / "licenses.schema.json")
    errors = validate(data, schema)
    if errors:
        raise catalog.CatalogError("refusing to write an invalid ledger:\n  " + "\n  ".join(errors))
    filelock.replace_text(layout.licenses_yaml, LEDGER_HEADER + yamlite.dumps(data))
    return touched


# ---------------------------------------------------------------------------
# attribution report
# ---------------------------------------------------------------------------

def render_attribution(layout: Layout) -> str:
    sources = catalog.load_sources(layout)
    ledger = {r["source_id"]: r for r in catalog.load_licenses(layout).get("reviews", [])}
    lines = [
        "# Attribution and third-party notices",
        "",
        "<!-- Generated by `design-sensei licenses report`. Do not edit by hand. -->",
        "",
        "Design Sensei's own code and documentation are MIT licensed (see `LICENSE`).",
        "Design Sensei **does not include or redistribute** any of the upstream projects",
        "below. Git-based sources are cloned on the user's own machine into a local",
        "library (`sources/` or `~/.design-sensei/sources/`), keep their own license",
        "files and copyright notices, and stay out of this repository (`.gitignore`).",
        "Websites and articles are only linked.",
        "",
        "License fields come from heuristic inspection of each project's license files at",
        "the pinned commit. They are a convenience for contributors, **not legal advice**.",
        "Items marked *needs human review* have custom or restrictive terms: read the",
        "upstream license text before copying any code or assets.",
        "*Parts under other terms* lists files that the source's own license does not cover.",
        "",
        "| Source | Type | License | Status | Redistribution | Pinned commit |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for s in sources:
        lines.append("| [%s](%s) | %s | %s | %s | %s | %s |" % (
            s["name"].replace("|", "/"), s["url"], s["type"], s["license"], s["license_status"],
            s["redistribution_status"], ("`%s`" % s["pinned_commit"][:12]) if s.get("pinned_commit") else "-"))
    lines += ["", "## Details", ""]
    for s in sources:
        review = ledger.get(s["id"])
        lines.append("### %s (`%s`)" % (s["name"], s["id"]))
        lines.append("")
        lines.append("- URL: %s" % s["url"])
        lines.append("- Attribution: %s" % s["attribution"])
        lines.append("- License: `%s` (status: %s)" % (s["license"], s["license_status"]))
        lines.append("- Redistribution: %s - %s" % (s["redistribution_status"], catalog.reuse_for(s["redistribution_status"])[1]))
        lines.append("- Acquisition: %s%s" % (s["acquisition_method"], " (sparse: %s)" % ", ".join(s["sparse_paths"]) if s.get("sparse_paths") else ""))
        if review:
            files = ", ".join("`%s`" % f["path"] for f in review.get("license_files", [])) or "none found"
            lines.append("- License files at the pinned commit: %s" % files)
            if review.get("license_url"):
                lines.append("- License terms: %s" % review["license_url"])
            for c in review.get("copyright", []):
                lines.append("- Copyright notice: %s" % c)
            for r in review.get("restrictions", []):
                lines.append("- Restriction noted: %s" % r)
            lines.append("- Review status: %s" % review.get("review_status", "unknown").replace("_", " "))
            if review.get("notes"):
                lines.append("- Review notes: %s" % " ".join(str(review["notes"]).split()))
        exceptions = catalog.license_exceptions([s["id"]], {s["id"]: s})
        if exceptions:
            lines.append("- Parts under other terms:")
            lines.extend("  - %s" % item for item in exceptions)
        lines.append("- Notes: %s" % " ".join(str(s["notes"]).split()))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def _unknown(sources: Sequence[Dict[str, Any]], ids: Sequence[str]) -> Optional[int]:
    """The exit code when ``ids`` holds one that is not in the catalog."""
    known = {s["id"] for s in sources}
    unknown = [i for i in ids if i not in known]
    return fail("unknown source id(s): %s (see: design-sensei sources list)" % ", ".join(unknown), EXIT_USAGE) if unknown else None


def cmd_check(layout: Layout, args: argparse.Namespace) -> int:
    wrong = _unknown(catalog.load_sources(layout), args.ids)
    if wrong is not None:
        return wrong
    findings, scans = run_check(layout, args.ids)
    errors = [f for f in findings if f.level == "error"]
    warnings = [f for f in findings if f.level == "warning"]
    if args.json:
        print_json({"findings": [f.as_dict() for f in findings], "scanned": sorted(k for k, v in scans.items() if v)})
    else:
        shown = [f for f in findings if f.level != "info" or args.verbose]
        if shown:
            print(format_table([[f.source_id, f.level.upper(), f.code, f.message] for f in shown], ["SOURCE", "LEVEL", "CODE", "MESSAGE"]))
        scanned = sum(1 for v in scans.values() if v)
        print("\n%d source(s) inspected locally, %d error(s), %d warning(s)." % (scanned, len(errors), len(warnings)))
        excepted = len({f.source_id for f in findings if f.code == "license_exception"})
        if excepted and not args.verbose:
            print("%d source(s) have parts under other terms than their own license (--verbose lists them)." % excepted)
        hidden = sum(1 for f in findings if f.reviewed) if not args.verbose else 0
        if hidden:
            print("%d finding(s) already covered by a review are hidden (--verbose shows them)." % hidden)
        print("Heuristic detection only: custom or restrictive licenses need a human to read the text.")
    if errors or (args.strict and warnings):
        return EXIT_FAILURE
    return EXIT_OK


def cmd_scan(layout: Layout, args: argparse.Namespace) -> int:
    sources = catalog.load_sources(layout)
    wrong = _unknown(sources, args.ids)
    if wrong is not None:
        return wrong
    selected = [s for s in sources if not args.ids or s["id"] in args.ids]
    scans = {s["id"]: scan_source(layout, s) for s in selected}
    if args.write:
        for src in selected:  # the ledger records what the catalog names, never an older download
            stale = catalog.stale_checkout(layout.source_path(src), src) if scans[src["id"]] else None
            if stale:
                eprint("%s: not recorded, %s (run: design-sensei sources sync %s)" % (src["id"], stale, src["id"]))
                scans[src["id"]] = None
        try:
            touched = write_ledger(layout, scans, sources)
        except catalog.CatalogError as exc:
            return fail(str(exc))
        print("updated %d review entr%s in %s: %s" % (len(touched), "y" if len(touched) == 1 else "ies", layout.licenses_yaml.name, ", ".join(touched) or "-"))
        return EXIT_OK
    if args.json:
        print_json({k: v for k, v in scans.items() if v})
        return EXIT_OK
    rows = []
    for sid, scan in scans.items():
        if scan is None:
            rows.append([sid, "-", "not present locally", ""])
            continue
        rows.append([sid, scan["spdx_detected"], ", ".join(f["path"] for f in scan["license_files"]) or "no license file", "; ".join(scan["copyright"][:1])])
    print(format_table(rows, ["SOURCE", "DETECTED", "LICENSE FILES", "COPYRIGHT"]))
    exceptions = catalog.license_exceptions([sid for sid, scan in scans.items() if scan], catalog.by_id(selected))  # type: ignore[arg-type]
    if exceptions:
        print("\nParts under other terms (license_exceptions in sources.yaml):")
        for line in exceptions:
            print("  %s" % printable(line))
    print("\nUse --write to record these results in catalog/licenses.yaml.")
    return EXIT_OK


def cmd_report(layout: Layout, args: argparse.Namespace) -> int:
    text = render_attribution(layout)
    out = Path(args.output) if args.output else layout.root / "ATTRIBUTION.md"
    if args.check:
        current = out.read_text(encoding="utf-8") if out.is_file() else ""
        if current != text:
            eprint("%s is out of date; regenerate it with: design-sensei licenses report" % out)
            return EXIT_FAILURE
        print("%s is up to date" % out)
        return EXIT_OK
    if args.stdout:
        sys.stdout.write(text)
        return EXIT_OK
    out.write_text(text, encoding="utf-8")
    print("wrote %s (%d sources)" % (out, len(catalog.load_sources(layout))))
    return EXIT_OK


def add_subcommands(subparsers: "argparse._SubParsersAction") -> None:
    p = subparsers.add_parser("check", help="compare catalog license claims with local license files",
                              description="Heuristically compare each source's declared license with the license files in its local clone.")
    p.add_argument("ids", nargs="*", metavar="ID")
    p.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors")
    p.add_argument("--verbose", action="store_true", help="also show informational findings")
    p.add_argument("--json", action="store_true")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_check))

    p = subparsers.add_parser("scan", help="inspect local clones; --write updates catalog/licenses.yaml")
    p.add_argument("ids", nargs="*", metavar="ID")
    p.add_argument("--write", action="store_true", help="record results in the review ledger")
    p.add_argument("--json", action="store_true")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_scan))

    p = subparsers.add_parser("report", help="generate ATTRIBUTION.md from the catalog")
    p.add_argument("--output", metavar="FILE", help="default: <repo>/ATTRIBUTION.md")
    p.add_argument("--stdout", action="store_true", help="print instead of writing a file")
    p.add_argument("--check", action="store_true", help="exit 1 if the file on disk is not up to date")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_report))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="check_licenses.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True
    add_subcommands(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
