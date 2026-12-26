#!/usr/bin/env python3
"""Search the Design Sensei catalog: patterns, knowledge notes and source files.

Deterministic local search (no embeddings, no network): tokens are matched against
weighted fields (title, tags, use cases, summary ...) with inverse-document-frequency
weighting, a small synonym table and optional filters. Results always carry the source
ids, licence status, reuse guidance and absolute file paths so an agent can open the
real implementation.

A query made only of punctuation, one-letter or grammatical words matches nothing (the
whole catalog is listed only when filters are given without any query words). The catalog
is written in English; words in other scripts are matched literally. With ``--content``
up to half of ``--limit`` is kept for matches inside downloaded source files.

Examples
  design-sensei search "liquid glass button"
  design-sensei search scroll --framework react --max-gpu low --reduced-motion-safe
  design-sensei search shader --category background-shader --source react-bits
  design-sensei search "text reveal" --scope all --limit 5 --json
  design-sensei search --facets
"""

from __future__ import annotations

import argparse
import difflib
import os
import shlex
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import EXIT_OK, EXIT_USAGE
from dslib import catalog, compact, frameworks, retrieval
from dslib.cli import add_global_options, csv_list, fail, print_json, printable, run_with_layout
from dslib.paths import Layout
from dslib.textutil import content_tokens, fold, has_non_ascii_word, tokenize, truncate, unique

LITERAL_SCORE = 1.0  # a literal (non-English) match; there is nothing to rank by
CONTENT_PER_SOURCE = 8
MAX_QUERY_WORDS = 32  # distinct words ranked; a pasted page of text is not a better query
IMPLEMENTATION_STATUSES = ("reference_only", "recipe_available", "verified_example")  # the schema's values; a test keeps them in step
# filters that only patterns have: notes and source files carry no such field
PATTERN_ONLY_FILTERS = (("category", "--category"), ("tag", "--tag"), ("framework", "--framework"), ("dependency", "--dependency"), ("use_case", "--use-case"),
                        ("status", "--status"), ("max_gpu", "--max-gpu"), ("reduced_motion_safe", "--reduced-motion-safe"), ("webgl", "--webgl/--no-webgl"))


def _filter_notes(args: argparse.Namespace, patterns: Sequence[Mapping[str, Any]], source_ids: Iterable[str], scopes: Sequence[str]) -> List[str]:
    """Why a filter did less than it looks: it does not reach notes or files, or no pattern (of the whole catalog) has that value."""
    notes = []  # type: List[str]
    skipped = [flag for name, flag in PATTERN_ONLY_FILTERS if getattr(args, name) not in (None, False, [], "")]
    if skipped and (set(scopes) - {"patterns"} or args.content):
        notes.append("%s filter%s patterns only; notes and source files are not filtered by %s" % (
            ", ".join(skipped), "s" if len(skipped) == 1 else "", "it" if len(skipped) == 1 else "them"))
    for flag, wanted, field in (("--category", args.category, "category"), ("--tag", args.tag, "tags"), ("--source", args.source, "source_ids"),
                                ("--dependency", args.dependency, "dependencies")):
        have = set(source_ids) if flag == "--source" and set(scopes) - {"patterns"} else set()  # notes and files name sources without a pattern
        for p in patterns if wanted else ():
            value = p.get(field) or []
            have.update(str(v).lower() for v in (value if isinstance(value, list) else [value]))
        unknown = [w for w in wanted if w.lower() not in have]
        if unknown:
            close = [match for w in unknown for match in difflib.get_close_matches(w.lower(), sorted(have), 1, 0.7)]
            notes.append("no pattern has %s %s (%s)" % (flag, ", ".join(unknown), "did you mean %s?" % ", ".join(close) if close else "see --facets"))
    notes += ["unknown --framework %s" % name for name in frameworks.unknown(args.framework, [f for p in patterns for f in p.get("frameworks") or []])]
    return notes


def format_result(rank: int, r: Dict[str, Any], detail: str = "full", root: Optional[Path] = None, home: Optional[Path] = None) -> str:
    """One result. ``full`` is the verbose legacy layout; ``normal``/``brief`` print paths relative to ``root`` (see `render_results`)."""
    if detail != "full" and root is not None:
        return _format_compact(rank, r, detail, root, None, home)
    return _format_full(rank, r)


def _hit_or_score(r: Mapping[str, Any]) -> str:
    """A content match has no ranking score; where in the file it is matters (`read <id> --lines`)."""
    return str(r["title"]) if r["kind"] == "content-match" else "score %.1f" % r["score"]


def _deps_gpu_line(r: Dict[str, Any]) -> str:
    perf = r.get("performance") or {}
    acc = r.get("accessibility") or {}
    reduced = acc.get("reduced_motion_alternative")
    return "gpu %s | motion %s%s | deps %s | fw %s | %s" % (
        perf.get("gpu_intensity", "?"), acc.get("motion", "?"), " +reduced-motion alt" if reduced else " (no reduced-motion alt)",
        compact.capped(r.get("dependencies", []), compact.MAX_DEPENDENCIES) or "-", compact.capped(r.get("frameworks", []), compact.MAX_FRAMEWORKS) or "-",
        r.get("implementation_status"))


def _format_compact(rank: int, r: Dict[str, Any], detail: str, root: Path, seen: Optional[Dict[str, int]] = None, home: Optional[Path] = None) -> str:
    seen = {} if seen is None else seen
    rel = lambda path: compact.rel_path(path, root, home)  # noqa: E731
    brief = detail == "brief"
    if r["type"] == "pattern":
        head = "%d. %s [%s] %.1f - %s" % (rank, r["id"], r["category"], r["score"], r["title"])
        perf = r.get("performance") or {}
        if brief:
            deps = ", ".join(r.get("dependencies", [])) or "-"
            return "%s | reuse %s | gpu %s | deps %s" % (head, retrieval.reuse_text(r), perf.get("gpu_intensity", "?"), deps)
        lines = [head, "   " + compact.clip(r.get("summary", ""), compact.RESULT_SUMMARY_LIMIT)]
        src = ", ".join("%s %s" % (s["id"], s["license"]) for s in r["sources"]) or "original"
        status = "" if r.get("license_status") == "verified" else " | license %s" % r.get("license_status")
        lines.append("   %s | reuse: %s%s%s | %s" % (src, retrieval.reuse_text(r), " (`sources show`)" if r["stricter_files"] else "", status, _deps_gpu_line(r)))
        docs = []  # type: List[str]
        for field, label in (("knowledge_doc_path", "doc"), ("recipe_path", "recipe")):
            if r.get(field):
                docs.append("%s: %s" % (label, "same as #%d" % seen[r[field]] if r[field] in seen else rel(r[field])))
                seen.setdefault(r[field], rank)
        files = r.get("files", [])
        if files:
            shown = files[: compact.MAX_FILES]
            prefix, names = compact.split_common_dir([rel(f["path"] or f["ref"]) for f in shown])
            missing = sum(1 for f in shown if not f["present"])
            tag = " (not downloaded)" if missing == len(names) else (" (%d not downloaded)" % missing if missing else "")
            docs.append("files%s in %s: %s%s" % (tag, prefix or "./", ", ".join(names), compact.more(len(files), compact.MAX_FILES)))
        if docs:
            lines.append("   " + " | ".join(docs))
        return "\n".join(lines)
    if r["type"] == "doc":
        head = "%d. [note] %s (%s) %.1f - %s" % (rank, r["title"], r["kind"], r["score"], rel(r["path"]))
        if brief:
            return head
        lines = [head, "   " + compact.clip(r.get("summary") or "")]
        if r.get("pattern_ids"):
            lines.append("   patterns: %s" % ", ".join(r["pattern_ids"][:8]))
        return "\n".join(lines)
    head = "%d. [file] %s (%s, %s)" % (rank, r["id"], r["kind"], _hit_or_score(r))
    if brief:
        return head
    own = "%s, this file only: %s" % (r["license"], r["license_note"]) if r.get("license_note") else "status %s" % r["license_status"]
    return "%s\n   %s | licence %s | reuse %s" % (head, rel(r["path"]), own, r["reuse"])


def _next_hint(results: Sequence[Dict[str, Any]], root: Path) -> str:
    styles = [r for r in results if r["type"] == "pattern" and r.get("category") == "design-style"]
    others = [r for r in results if r["type"] == "pattern" and r.get("category") != "design-style"]
    parts = []  # type: List[str]
    if styles:
        parts.append(compact.read_style(compact.style_slug_of(styles[0]["id"])))
    if others:
        parts.append(compact.read_pattern(others[0]["id"]))
    if not parts:  # only notes or files matched: name one of those
        first = results[0]
        parts.append("`design-sensei read %s`" % ("%s --toc" % shlex.quote(compact.rel_path(first["path"], root)) if first["type"] == "doc"
                                                   else "%s --lines 1:80" % shlex.quote(first["id"])))
    return "NEXT: read cheaply: " + " | ".join(parts)


def render_results(results: Sequence[Dict[str, Any]], notes: Sequence[str], detail: str, root: Path, home: Optional[Path] = None) -> str:
    """Text output of a search at the given detail level (``full`` keeps the legacy blank-line separated layout)."""
    out = []  # type: List[str]
    if not results:
        out.append("no matches. Try fewer filters, other words, or `design-sensei search --facets` to see the vocabulary.")
    if detail == "full":
        for i, r in enumerate(results, start=1):
            out.append(_format_full(i, r))
            out.append("")
    else:
        if results and detail == "normal":
            out.append(compact.root_header(root, home))
        seen = {}  # type: Dict[str, int]
        for i, r in enumerate(results, start=1):
            out.append(_format_compact(i, r, detail, root, seen, home))
        missing = sorted({sid for r in results for sid in (r.get("missing_sources") or [])})
        if missing and detail == "normal":
            out.append("download: design-sensei sources sync %s" % " ".join(missing))
        if results:
            out.append(_next_hint(results, root))
    out.extend("note: %s" % n for n in notes)
    return "\n".join(out) + "\n"


def _format_full(rank: int, r: Dict[str, Any]) -> str:
    lines = []
    if r["type"] == "pattern":
        lines.append("%d. %s  [%s]  score %.1f" % (rank, r["id"], r["category"], r["score"]))
        lines.append("   %s" % r["title"])
        lines.append("   " + truncate(r.get("summary", ""), 220))
        src = ", ".join("%s (%s, %s)" % (s["id"], s["license"], s["license_status"]) for s in r["sources"]) or "none (original guidance)"
        lines.append("   sources: %s | reuse: %s" % (src, r["reuse"]))
        lines += ["   stricter terms: %s" % line for line in r["stricter_files"]]
        perf = r.get("performance") or {}
        acc = r.get("accessibility") or {}
        lines.append("   frameworks: %s | deps: %s | gpu: %s | motion: %s (reduced-motion alt: %s) | status: %s" % (
            ", ".join(r.get("frameworks", [])) or "-", ", ".join(r.get("dependencies", [])) or "-", perf.get("gpu_intensity", "?"),
            acc.get("motion", "?"), "yes" if acc.get("reduced_motion_alternative") else "no", r.get("implementation_status")))
        for field, label in (("knowledge_doc_path", "doc"), ("recipe_path", "recipe")):
            if r.get(field):
                lines.append("   %s: %s" % (label, r[field]))
        for f in r.get("files", [])[:5]:
            lines.append("   file: %s%s" % (f["path"] or f["ref"], "" if f["present"] else "  (not downloaded)"))
        if r.get("missing_sources"):
            lines.append("   download: design-sensei sources sync %s" % " ".join(r["missing_sources"]))
    elif r["type"] == "doc":
        lines.append("%d. [note] %s  (%s)  score %.1f" % (rank, r["title"], r["kind"], r["score"]))
        lines.append("   " + truncate(r.get("summary") or "", 220))
        lines.append("   path: %s" % r["path"])
        if r.get("pattern_ids"):
            lines.append("   patterns: %s" % ", ".join(r["pattern_ids"][:8]))
    else:
        lines.append("%d. [file] %s  (%s, %s)  %s" % (rank, r["id"], r["kind"], r["license"], _hit_or_score(r)))
        lines.append("   path: %s" % r["path"])
        lines.append("   source: %s | licence status: %s | reuse: %s" % (r["source_id"], r["license_status"], r["reuse"]))
        if r.get("license_note"):
            lines.append("   other terms, this file only: %s" % r["license_note"])
    return "\n".join(lines)


def query_text(query: Any) -> str:
    """The query as one string: the command line gives a list of words, other callers may set a string."""
    return query if isinstance(query, str) else " ".join(query or [])


def run_search(layout: Layout, args: argparse.Namespace) -> Tuple[List[Dict[str, Any]], List[str]]:
    args.query = query_text(args.query)
    sources = catalog.by_id(catalog.load_sources(layout))
    notes = []  # type: List[str]
    entries = []  # type: List[retrieval.Entry]
    scopes = ["patterns", "docs", "files"] if args.scope == "all" else [args.scope]
    if "patterns" in scopes:
        entries.extend(retrieval.pattern_entries(layout, sources))
    if "docs" in scopes:
        entries.extend(retrieval.doc_entries(layout, sources))
    if "files" in scopes:
        from index_sources import load_index, out_of_step  # local import: only needed for file search
        index = load_index(layout)
        if index is None or not index["sources"]:
            notes.append("no source index yet: run `design-sensei index build` after syncing sources to search files")
        else:
            behind = out_of_step(layout, sources.values(), index)
            if behind:
                notes.append("the file index does not match the download of %s: run `design-sensei index build`" % compact.capped(behind, 5))
            entries.extend(retrieval.file_entries(layout, sources, index, behind))
    query = args.query or ""
    words = query.strip()
    qtokens = unique(content_tokens(query))[:MAX_QUERY_WORDS]
    literal = []  # type: List[str]
    if words and has_non_ascii_word(words):
        if qtokens:
            notes.append("only the English words were searched; the catalog is written in English")
        else:
            literal = unique(fold(words).casefold().split())[:MAX_QUERY_WORDS]
    expansions = {}  # type: Dict[str, List[str]]
    for t in qtokens:
        for syn in retrieval.SYNONYMS.get(t, []):
            for st in tokenize(syn):
                if st not in qtokens and st not in expansions.setdefault(t, []):
                    expansions[t].append(st)
    phrase = " ".join(qtokens)
    wmap = {"pattern": retrieval.PATTERN_WEIGHTS, "doc": retrieval.DOC_WEIGHTS, "file": retrieval.FILE_WEIGHTS}
    idf_by_kind = {k: retrieval.build_idf([e for e in entries if e.kind == k]) for k in wmap}
    results = []  # type: List[Dict[str, Any]]
    for e in entries:
        if not retrieval.passes_filters(e.payload, args):
            continue
        if not words:
            s = 0.0  # no query at all: list everything that passes the filters
        elif qtokens:
            s = retrieval.score_entry(e, qtokens, expansions, idf_by_kind[e.kind], wmap[e.kind], phrase)
        else:
            s = LITERAL_SCORE if literal and _literal_match(e, literal) else 0.0
        if words and s <= 0:
            continue
        item = retrieval.decorate(layout, sources, e.payload)
        item["score"] = round(s, 3)
        results.append(item)
    exact = words.casefold()
    # among equals, and in a list without a query, what is made for the wanted framework stands before what merely works with it
    results.sort(key=lambda r: (exact not in (r["id"].casefold(), str(r.get("title")).casefold()), -r["score"],
                                bool(args.framework) and not frameworks.fit(r.get("frameworks") or [], args.framework)[1], r["id"]))
    notes.extend(_filter_notes(args, catalog.load_patterns(layout), sources, scopes))
    if words and not qtokens and not results:
        if has_non_ascii_word(words):
            notes.append("no literal match; the catalog is written in English, so try English words (for example premium, calm, playful)")
        else:
            notes.append("no searchable words in the query: use words of two or more letters, not only punctuation or filler words")
    if args.content and (qtokens or literal):
        results = _merge_content_hits(results, _content_hits(layout, sources, args, notes), args.limit, notes)
    return results[: args.limit], notes


def _literal_match(entry: retrieval.Entry, words: Sequence[str]) -> bool:
    """Every word occurs in the entry text (used only for words the tokenizer cannot handle)."""
    p = entry.payload
    parts = [entry.phrase_text] + [str(p.get(k) or "") for k in ("title", "summary", "notes")]
    path = p.get("path")
    if entry.kind == "doc" and path:
        try:
            parts.append(Path(path).read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    text = fold(" ".join(parts)).casefold()
    return all(w in text for w in words)


def _merge_content_hits(results: List[Dict[str, Any]], hits: List[Dict[str, Any]], limit: int, notes: List[str]) -> List[Dict[str, Any]]:
    """Share ``limit`` between ranked results and file hits: hits get up to half of it, plus whatever the results leave free."""
    have = {r["id"] for r in results}
    hits = [h for h in hits if h["id"] not in have]
    if not hits:
        return results
    reserved = min(len(hits), limit // 2)  # with room for one result only, the ranked one wins
    kept = results[: max(limit - reserved, 0)]
    shown = hits[: limit - len(kept)]
    if len(hits) > len(shown):
        notes.append("%d more file match(es) not shown; raise --limit to see them" % (len(hits) - len(shown)))
    return kept + shown


def _content_hits(layout: Layout, sources: Mapping[str, Mapping[str, Any]], args: argparse.Namespace, notes: List[str]) -> List[Dict[str, Any]]:
    """Plain substring search over downloaded source files (bounded, no regex from user input); sources take turns in the output."""
    needle = args.query.strip().lower()
    per_source = []  # type: List[List[Dict[str, Any]]]
    linked = []  # type: List[str]
    parts_of = catalog.part_finder(layout, sources)
    for sid, src in sorted(sources.items()):
        if args.source and sid not in args.source:
            continue
        root = layout.source_path(src)
        if src["acquisition_method"] == "reference_only" or not root.is_dir():
            continue
        if catalog.checkout_dir(layout, src) is None:  # search runs without a prompt: read nothing outside the library
            linked.append(sid)
            continue
        info = retrieval.license_info([sid], sources)
        hits = []  # type: List[Dict[str, Any]]
        for dirpath, dirnames, filenames in os.walk(str(root), followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if d.isprintable() and d not in (".git", "node_modules", "dist", "build", ".next"))
            for name in sorted(filenames):
                full = Path(dirpath) / name
                if not name.isprintable() or full.is_symlink() or full.suffix.lower() in (".png", ".jpg", ".gif", ".webp", ".mp4", ".woff", ".woff2", ".map", ".glb", ".lock"):
                    continue
                try:
                    if full.stat().st_size > 400000:
                        continue
                    text = full.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                idx = text.lower().find(needle)
                if idx < 0:
                    continue
                line_no = text.count("\n", 0, idx) + 1
                rel = full.relative_to(root).as_posix()
                item = {"type": "file", "id": "%s:%s" % (sid, rel), "source_id": sid, "path": str(full), "kind": "content-match",
                        "title": "line %d" % line_no, "tags": [], "score": 0.0, "size": None}
                item.update(retrieval.file_license_info(info, src, parts_of(sid, rel)))
                if retrieval.passes_filters(item, args):
                    hits.append(item)
                if len(hits) >= CONTENT_PER_SOURCE:
                    break
            if len(hits) >= CONTENT_PER_SOURCE:
                break
        if hits:
            per_source.append(hits)
    out = []  # type: List[Dict[str, Any]]
    for turn in range(CONTENT_PER_SOURCE):
        out.extend(hits[turn] for hits in per_source if turn < len(hits))
    if linked:
        notes.append("not searched, the source folder is a link that leaves the library: %s" % ", ".join(linked))
    return out


def facets(layout: Layout, args: argparse.Namespace) -> Tuple[Dict[str, Dict[str, int]], List[str]]:
    """How often each category, tag, framework and source occurs among the patterns that this search finds, and the notes of the search."""
    found, notes = run_search(layout, argparse.Namespace(**dict(vars(args), scope="patterns", content=False, limit=sys.maxsize)))
    if args.scope in ("docs", "files") or args.content:
        notes.append("facets count patterns only; notes and source files are not in these numbers")
    out = {"categories": {}, "tags": {}, "frameworks": {}, "sources": {}}  # type: Dict[str, Dict[str, int]]
    for p in found:
        out["categories"][p["category"]] = out["categories"].get(p["category"], 0) + 1
        for key, field in (("tags", "tags"), ("frameworks", "frameworks"), ("sources", "source_ids")):
            for v in p.get(field, []):
                out[key][v] = out[key].get(v, 0) + 1
    return {k: dict(sorted(v.items(), key=lambda kv: (-kv[1], kv[0]))) for k, v in out.items()}, notes


def cmd_search(layout: Layout, args: argparse.Namespace) -> int:
    args.query = query_text(args.query).strip()
    if args.limit < 1:
        return fail("--limit must be at least 1", EXIT_USAGE)
    if args.facets:
        counts, notes = facets(layout, args)
        if args.json:
            print_json(dict(counts, notes=notes))
        else:
            for name, values in counts.items():
                print("%s (%d): %s" % (name, len(values), compact.capped(["%s(%d)" % kv for kv in values.items()], 60)))
            for note in notes:
                print("note: %s" % printable(note))
        return EXIT_OK
    has_filter = any([args.category, args.tag, args.framework, args.source, args.dependency, args.use_case, args.status, args.license_status,
                      args.redistribution, args.max_gpu, args.reduced_motion_safe, args.webgl is not None])
    if not args.query and not has_filter:
        return fail("give a query or at least one filter (see --help, --facets lists the vocabulary)", EXIT_USAGE)
    results, notes = run_search(layout, args)
    if args.json:
        print_json({"query": args.query, "count": len(results), "results": results, "notes": notes})
        return EXIT_OK
    detail = compact.resolve_detail(args.detail, layout)
    sys.stdout.write(printable(render_results(results, notes, detail, layout.root, layout.home)))
    return EXIT_OK


def csv_of(allowed: Sequence[str]) -> Callable[[str], List[str]]:
    """Like ``csv_list``, for an option with a fixed set of values (all lowercase): anything else is a mistake to report, not a filter that matches nothing."""
    def parse(value: str) -> List[str]:
        given = csv_list(value.lower())
        wrong = [v for v in given if v not in allowed]
        if wrong:
            raise argparse.ArgumentTypeError("invalid choice: %s (choose from %s)" % (", ".join(wrong), ", ".join(allowed)))
        return given
    return parse


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("query", nargs="*", default=[], help="words to search for (natural language is fine; quotes are optional)")
    parser.add_argument("--scope", choices=["patterns", "docs", "files", "all"], default="patterns", help="what to search (default: patterns)")
    parser.add_argument("--category", type=csv_list, default=[], metavar="LIST", help="comma-separated pattern categories")
    parser.add_argument("--tag", action="append", default=[], metavar="TAG", help="require this tag (repeatable)")
    parser.add_argument("--framework", type=csv_list, default=[], metavar="LIST",
                        help="patterns that work with any of these; framework-free ones (css, gsap, three ...) work with every UI framework")
    parser.add_argument("--source", type=csv_list, default=[], metavar="LIST", help="restrict to these source ids")
    parser.add_argument("--dependency", type=csv_list, default=[], metavar="LIST", help="patterns that depend on any of these packages")
    parser.add_argument("--use-case", metavar="TEXT", help="substring of a use case")
    for flag, values, what in (("--status", IMPLEMENTATION_STATUSES, "implementation status"), ("--license-status", catalog.LICENSE_STATUS_ORDER, "licence status"),
                               ("--redistribution", catalog.REDISTRIBUTION_ORDER, "redistribution status")):
        parser.add_argument(flag, type=csv_of(values), default=[], metavar="LIST", help="%s: any of %s" % (what, ", ".join(values)))
    parser.add_argument("--max-gpu", choices=["none", "low", "medium", "high"], help="exclude patterns above this GPU intensity (unknown counts as medium)")
    parser.add_argument("--reduced-motion-safe", action="store_true", help="only patterns without motion or with a defined reduced-motion alternative")
    webgl = parser.add_mutually_exclusive_group()
    webgl.add_argument("--webgl", dest="webgl", action="store_true", default=None, help="only WebGL/3D patterns")
    webgl.add_argument("--no-webgl", dest="webgl", action="store_false", help="exclude WebGL/3D patterns")
    parser.add_argument("--content", action="store_true", help="also grep downloaded source files for the query text (slower)")
    parser.add_argument("--facets", action="store_true", help="count the categories, tags, frameworks and sources of the patterns (of those found, with words or filters)")
    parser.add_argument("--limit", type=int, default=10, metavar="N")
    compact.add_detail_option(parser)
    parser.add_argument("--json", action="store_true")
    add_global_options(parser)
    parser.set_defaults(func=lambda a: run_with_layout(a, cmd_search))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="search_patterns.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(parser)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
