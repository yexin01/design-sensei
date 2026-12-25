#!/usr/bin/env python3
"""Acquire, pin and inspect the upstream sources of the local library.

Commands (also available as ``design-sensei sources <command>``):

  list    show every source in the catalog
  sync    download or update sources (pinned commits, non-destructive)
  status  compare local checkouts with the catalog pins (and optionally upstream)
  show    everything known about one source

Safety rules enforced here:
  * nothing is downloaded unless sources are named or --all is given
  * only https URLs are cloned (file:// only with --allow-local-urls, for tests)
  * pins, branch names and sparse paths are validated before git sees them
  * a checkout with local modifications, an unrelated directory or a different
    remote is reported and never touched
  * downloads happen in a temporary directory and are renamed into place only on
    success, so an interrupted sync never leaves a half-initialized source behind
  * no script from an upstream repository is ever executed
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import re
import shutil
import signal
import stat
import sys
import threading
import time
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, TypeVar

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import (EXIT_ENVIRONMENT, EXIT_FAILURE, EXIT_OK, EXIT_PARTIAL, EXIT_USAGE)
from dslib import catalog, filelock, gitops
from dslib.cli import (add_global_options, eprint, fail, format_table, print_json, printable, run_with_layout, short)
from dslib.config import effective_config
from dslib.paths import Layout

T = TypeVar("T")
R = TypeVar("R")

ACQUIRED = "acquired"
UPDATED = "updated"
UP_TO_DATE = "up_to_date"
REFERENCE_ONLY = "reference_only"
SKIPPED_OFFLINE = "skipped_offline"
BLOCKED = "blocked"
FAILED = "failed"
WOULD_ACQUIRE = "would_acquire"
WOULD_UPDATE = "would_update"

OK_STATUSES = (ACQUIRED, UPDATED, UP_TO_DATE, REFERENCE_ONLY, WOULD_ACQUIRE, WOULD_UPDATE)
PROBLEM_STATUSES = (BLOCKED, FAILED)


class SyncOptions(object):
    def __init__(
        self,
        update: bool = False,
        offline: bool = False,
        dry_run: bool = False,
        allow_local_urls: bool = False,
        min_free_mb: int = 1024,
        retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.update = update
        self.offline = offline
        self.dry_run = dry_run
        self.allow_local_urls = allow_local_urls
        self.min_free_mb = min_free_mb
        self.retries = retries
        self.sleep = sleep


class SyncResult(object):
    def __init__(self, source_id: str, status: str, message: str, commit: Optional[str] = None, kind: Optional[str] = None, path: Optional[Path] = None):
        self.id = source_id
        self.status = status
        self.message = message
        self.commit = commit
        self.kind = kind  # failure kind: network | not_found | auth | timeout | disk | missing_git | git_error | policy
        self.path = path

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "status": self.status, "message": self.message, "commit": self.commit, "kind": self.kind, "path": str(self.path) if self.path else None}


# ---------------------------------------------------------------------------
# lock file (local state; never committed)
# ---------------------------------------------------------------------------

def read_lock(layout: Layout) -> Dict[str, Any]:
    try:
        with open(str(layout.lock_path), encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict) and isinstance(data.get("sources"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"version": 1, "sources": {}}


def write_lock(layout: Layout, lock: Dict[str, Any]) -> None:
    filelock.replace_text(layout.lock_path, json.dumps(lock, indent=2, sort_keys=True) + "\n")


def record_lock(layout: Layout, src: Dict[str, Any], result: SyncResult) -> None:
    with filelock.locked(layout.state_dir / "lock.json.lock"):  # another run may be recording its own source
        lock = read_lock(layout)
        lock["sources"][src["id"]] = {
            "commit": result.commit,
            "url": src["url"],
            "method": src["acquisition_method"],
            "sparse_paths": sorted(src.get("sparse_paths") or []),
            "synced_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        write_lock(layout, lock)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def free_mb(path: Path) -> float:
    probe = path
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    return shutil.disk_usage(str(probe)).free / (1024.0 * 1024.0)


def _policy_problem(src: Dict[str, Any], opts: SyncOptions) -> Optional[str]:
    """Why this catalog entry must not be handed to git, else None."""
    local = str(src.get("local_path") or src["id"])
    reason = catalog.unsafe_relative_path(local) or ("must name a directory" if local.strip("./") == "" else None)
    if reason:
        return "local_path %r %s" % (local, reason)
    problem = gitops.url_problem(str(src["url"]), opts.allow_local_urls)
    if problem:
        return "refusing to clone: %s; only https URLs are allowed (file:// needs --allow-local-urls)" % problem
    pin = src.get("pinned_commit")
    if pin is not None and not gitops.is_commit_id(str(pin)):
        return "pinned_commit %r is not a full commit id" % pin
    branch = src.get("default_branch")
    if branch is not None and gitops.ref_problem(str(branch)):
        return "default_branch: %s" % gitops.ref_problem(str(branch))
    for rel in _sparse_paths(src):
        reason = catalog.unsafe_relative_path(rel) or ("must not start with '-'" if rel.startswith("-") else None)
        if reason:
            return "invalid sparse path %r: %s" % (rel, reason)
    return None


def _rmtree(path: str) -> None:
    """Best-effort removal, including the read-only object files git leaves on Windows."""
    def retry(func: Callable[[str], None], target: str, _info: Any) -> None:
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def _sparse_paths(src: Dict[str, Any]) -> List[str]:
    if src.get("acquisition_method") != "git_sparse":
        return []
    return list(src.get("sparse_paths") or [])


def _fetch(tmp_or_dest: str, src: Dict[str, Any], ref: str, opts: SyncOptions, depth: int = 1) -> None:
    sparse = bool(_sparse_paths(src))
    args = ["fetch", "-q", "--depth", str(depth)]
    if sparse:
        args.append("--filter=blob:none")
    args += ["--", "origin", ref]
    gitops.with_retries(lambda: gitops.run_git(args, cwd=tmp_or_dest, allow_local=opts.allow_local_urls), attempts=opts.retries, sleep=opts.sleep)


def _fetch_commit(path: str, src: Dict[str, Any], sha: str, opts: SyncOptions) -> None:
    """Make ``sha`` available locally: fetch it by hash, fall back to the branch history."""
    try:
        _fetch(path, src, sha, opts)
        return
    except gitops.GitError as exc:
        if exc.kind in ("network", "timeout", "auth", "missing_git", "interrupted"):
            raise
    branch = src.get("default_branch") or "HEAD"
    _fetch(path, src, branch, opts, depth=1)
    if gitops.has_commit(path, sha):
        return
    _fetch(path, src, branch, opts, depth=400)
    if not gitops.has_commit(path, sha):
        raise gitops.GitError(
            "pinned commit %s is not reachable from %s; it may have been rewritten upstream. Run with --update to move the pin." % (short(sha), branch),
            1, "", "not_found",
        )


def resolve_target(src: Dict[str, Any], opts: SyncOptions) -> str:
    """Commit to check out: the pin, or (with --update / no pin) the tip of the default branch."""
    pin = src.get("pinned_commit")
    if pin and not opts.update:
        return str(pin)
    branch = src.get("default_branch")
    ref = "refs/heads/%s" % branch if branch else "HEAD"
    sha = gitops.ls_remote(src["url"], ref, attempts=opts.retries)
    if not sha and branch:
        sha = gitops.ls_remote(src["url"], "HEAD", attempts=opts.retries)
    if not sha:
        raise gitops.GitError("could not resolve %s on %s" % (ref, src["url"]), 1, "", "not_found")
    return sha


def _apply_sparse(path: str, src: Dict[str, Any], opts: SyncOptions) -> None:
    paths = _sparse_paths(src)
    if paths:  # a partial clone fetches missing blobs here, hence the transport option
        gitops.run_git(["sparse-checkout", "init", "--cone"], cwd=path, allow_local=opts.allow_local_urls)
        gitops.run_git(["sparse-checkout", "set", "--cone", "--"] + paths, cwd=path, allow_local=opts.allow_local_urls)


def _checkout(path: str, sha: str, opts: SyncOptions) -> None:
    gitops.run_git(["checkout", "-q", "--detach", sha, "--"], cwd=path, allow_local=opts.allow_local_urls)


# ---------------------------------------------------------------------------
# core: sync one source
# ---------------------------------------------------------------------------

def sync_one(layout: Layout, src: Dict[str, Any], opts: SyncOptions) -> SyncResult:
    sid = src["id"]
    method = src["acquisition_method"]
    dest = layout.source_path(src)
    if method == "reference_only":
        return SyncResult(sid, REFERENCE_ONLY, "reference-only source: nothing is downloaded (%s)" % src["url"])
    refused = _policy_problem(src, opts)
    if refused:
        return SyncResult(sid, FAILED, refused, kind="policy")
    try:
        if gitops.git_executable() is None and not (opts.offline and not dest.exists()):
            return SyncResult(sid, FAILED, "git is not installed or not on PATH", kind="missing_git")
        changes = not (opts.dry_run or opts.offline)
        lock = layout.state_dir / "locks" / ("%s.lock" % re.sub(r"[^\w.-]", "_", sid))
        with filelock.locked(lock, gitops.stop_if_cancelled) if changes else contextlib.nullcontext():  # one run per source at a time
            if dest.exists() or dest.is_symlink():
                return _sync_existing(layout, src, dest, opts)
            return _acquire_fresh(layout, src, dest, opts)
    except gitops.GitError as exc:
        return SyncResult(sid, FAILED, str(exc), kind=exc.kind, path=dest)
    except OSError as exc:
        return SyncResult(sid, FAILED, "filesystem error: %s" % exc, kind="git_error", path=dest)


def _acquire_fresh(layout: Layout, src: Dict[str, Any], dest: Path, opts: SyncOptions) -> SyncResult:
    sid = src["id"]
    if opts.offline:
        return SyncResult(sid, SKIPPED_OFFLINE, "not present locally and offline mode is on", kind="offline", path=dest)
    if opts.dry_run:
        return SyncResult(sid, WOULD_ACQUIRE, "would clone %s at %s" % (src["url"], short(src.get("pinned_commit")) if src.get("pinned_commit") else "default branch tip"), path=dest)
    free = free_mb(dest.parent)
    if free < opts.min_free_mb:
        return SyncResult(sid, FAILED, "only %d MB free in %s (need %d MB); free space or lower --min-free-mb" % (free, dest.parent, opts.min_free_mb), kind="disk", path=dest)
    sha = resolve_target(src, opts)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / (".%s.partial-%d" % (dest.name, os.getpid()))
    if tmp.is_symlink():  # never initialise a repository through a link someone left here
        tmp.unlink()
    elif tmp.exists():
        _rmtree(str(tmp))
    if os.path.lexists(str(tmp)):
        return SyncResult(sid, FAILED, "%s is in the way; remove it" % tmp, kind="policy", path=dest)
    try:
        gitops.run_git(["init", "-q", str(tmp)])
        # Keep upstream bytes as committed, so licence checksums match on every platform.
        gitops.run_git(["config", "core.autocrlf", "false"], cwd=str(tmp))
        gitops.run_git(["config", "core.eol", "lf"], cwd=str(tmp))
        gitops.run_git(["remote", "add", "--", "origin", src["url"]], cwd=str(tmp))
        _apply_sparse(str(tmp), src, opts)
        _fetch_commit(str(tmp), src, sha, opts)
        _checkout(str(tmp), sha, opts)
        head = gitops.head_commit(str(tmp))
        if head != sha:
            raise gitops.GitError("checked out %s but expected %s" % (short(head), short(sha)), 1, "", "git_error")
        os.rename(str(tmp), str(dest))
    except BaseException:
        _rmtree(str(tmp))
        raise
    note = "sparse: %s" % ", ".join(_sparse_paths(src)) if _sparse_paths(src) else "shallow clone"
    return SyncResult(sid, ACQUIRED, "%s at %s (%s)" % (src["url"], short(sha), note), commit=sha, path=dest)


def _sync_existing(layout: Layout, src: Dict[str, Any], dest: Path, opts: SyncOptions) -> SyncResult:
    sid = src["id"]
    if not dest.is_dir() or not gitops.is_repo(str(dest)):
        return SyncResult(sid, BLOCKED, "%s exists but is not a git checkout; move it away or change local_path (left untouched)" % dest, kind="policy", path=dest)
    problem = gitops.checkout_problem(str(dest))  # before any git command: the settings in there could run one of theirs
    if problem:
        message = "%s: %s, so git is not run there; move it away and sync again (left untouched)" % (dest, problem)
        return SyncResult(sid, BLOCKED, message, kind="policy", path=dest)
    remote = gitops.remote_url(str(dest))
    if remote is None or gitops.normalize_url(remote) != gitops.normalize_url(src["url"]):
        return SyncResult(sid, BLOCKED, "%s has remote %s, expected %s (left untouched)" % (dest, remote or "<none>", src["url"]), kind="policy", path=dest)
    changes = gitops.tracked_changes(str(dest))
    head = gitops.head_commit(str(dest))
    if changes:
        return SyncResult(sid, BLOCKED, "%d locally modified file(s) in %s; commit or discard them yourself (left untouched)" % (len(changes), dest), commit=head, kind="policy", path=dest)
    wanted_pin = src.get("pinned_commit")
    if opts.offline:
        if wanted_pin and head != wanted_pin:
            return SyncResult(sid, SKIPPED_OFFLINE, "local checkout is at %s, pin is %s; offline mode so not updated" % (short(head), short(wanted_pin)), commit=head, kind="offline", path=dest)
        return SyncResult(sid, UP_TO_DATE, "present at %s (offline, not checked against upstream)" % short(head), commit=head, path=dest)
    sha = resolve_target(src, opts)
    sparse_ok = sorted(_sparse_paths(src)) == gitops.sparse_list(str(dest))
    if head == sha and sparse_ok:
        return SyncResult(sid, UP_TO_DATE, "already at %s" % short(sha), commit=sha, path=dest)
    if opts.dry_run:
        return SyncResult(sid, WOULD_UPDATE, "would move %s -> %s" % (short(head), short(sha)), commit=head, path=dest)
    if not sparse_ok:
        if _sparse_paths(src):
            _apply_sparse(str(dest), src, opts)
        else:
            gitops.run_git(["sparse-checkout", "disable"], cwd=str(dest), check=False, allow_local=opts.allow_local_urls)
    if head != sha:
        _fetch_commit(str(dest), src, sha, opts)
        _checkout(str(dest), sha, opts)
    new_head = gitops.head_commit(str(dest))
    if new_head != sha:
        raise gitops.GitError("checked out %s but expected %s" % (short(new_head), short(sha)), 1, "", "git_error")
    return SyncResult(sid, UPDATED, "%s -> %s" % (short(head), short(sha)), commit=sha, path=dest)


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

def source_status(layout: Layout, src: Dict[str, Any], check_upstream: bool = False, retries: int = 2) -> Dict[str, Any]:
    dest = layout.source_path(src)
    lock = read_lock(layout)["sources"].get(src["id"], {})
    info = {
        "id": src["id"], "method": src["acquisition_method"], "path": str(dest), "pinned": src.get("pinned_commit"),
        "url": src["url"], "default_branch": src.get("default_branch"), "compare_url": None,
        "commit": None, "state": "missing", "dirty_files": 0, "upstream_commit": None, "upstream": None,
        "synced_at": lock.get("synced_at"),
    }  # type: Dict[str, Any]
    if src["acquisition_method"] == "reference_only":
        info["state"] = "reference_only"
        return info
    if dest.exists():
        if not gitops.is_repo(str(dest)):
            info["state"] = "not_git"
            return info
        problem = gitops.checkout_problem(str(dest))
        if problem:
            info["problem"] = problem
            if problem == ".git is not a folder":  # nothing is read through it
                info["state"] = "not_git"
                return info
        head = gitops.checked_out_commit(str(dest))
        info["commit"] = head
        try:
            info["dirty_files"] = len(gitops.tracked_changes(str(dest)))
        except gitops.GitError:
            info["dirty_files"] = -1
        if info["dirty_files"]:
            info["state"] = "dirty"
        elif not src.get("pinned_commit"):
            info["state"] = "unpinned"
        elif head == src.get("pinned_commit"):
            info["state"] = "at_pin"
        else:
            info["state"] = "off_pin"
        remote = gitops.remote_url(str(dest))
        if remote and gitops.normalize_url(remote) != gitops.normalize_url(src["url"]):
            info["state"] = "remote_mismatch"
        if problem:  # sync will not touch it
            info["state"] = "custom_config"
    if check_upstream and gitops.git_executable():
        branch = src.get("default_branch")
        try:
            upstream = gitops.ls_remote(src["url"], "refs/heads/%s" % branch if branch else "HEAD", attempts=retries)
        except gitops.GitError:
            upstream = None
            info["upstream"] = "unreachable"
        reference = src.get("pinned_commit") or info["commit"]
        if upstream is None:
            info["upstream"] = info["upstream"] or "branch_missing"  # the remote answered without that branch
        else:
            info["upstream_commit"] = upstream
            if reference is None:
                info["upstream"] = "no_baseline"  # unpinned and not downloaded: nothing to compare with
            else:
                info["upstream"] = "same_as_pin" if reference == upstream else "ahead_of_pin"
                if reference != upstream:
                    info["compare_url"] = compare_url(str(src["url"]), reference, upstream)
    return info


def compare_url(url: str, old: Optional[str], new: str) -> Optional[str]:
    """Web page showing what changed between two commits (GitHub only)."""
    match = re.match(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?\Z", url)
    if not match or not old:
        return None
    return "https://github.com/%s/%s/compare/%s...%s" % (match.group(1), match.group(2), old, new)


def drift_summary(infos: Sequence[Dict[str, Any]]) -> str:
    """Markdown report of an upstream check (used as a CI job summary and tracking issue)."""
    checked = [i for i in infos if i["method"] != "reference_only"]
    moved = [i for i in checked if i["upstream"] == "ahead_of_pin"]
    gone = [i["id"] for i in checked if i["upstream"] == "branch_missing"]
    unknown = [i["id"] for i in checked if i["upstream"] in (None, "unreachable")]
    lines = ["## Upstream drift", ""]
    if moved:
        lines += ["%d of %d downloadable sources moved past their pin." % (len(moved), len(checked)), "",
                  "| Source | Pinned | Upstream | Changes |", "| --- | --- | --- | --- |"]
        for i in moved:
            link = "[compare](%s)" % i["compare_url"] if i["compare_url"] else "-"
            lines.append("| %s | `%s` | `%s` | %s |" % (i["id"], short(i["pinned"] or i["commit"]), short(i["upstream_commit"]), link))
    elif not unknown and not gone:
        lines.append("All %d downloadable sources are at their pinned commit." % len(checked))
    else:
        lines.append("No commit drift among the %d sources that answered." % (len(checked) - len(unknown)))
    if gone:
        lines += ["", "Default branch no longer exists upstream: %s" % ", ".join(gone)]
    if unknown:
        lines += ["", "Unreachable: %s" % ", ".join(unknown)]
    return "\n".join(lines) + "\n"


def drift_exit_code(infos: Sequence[Dict[str, Any]]) -> int:
    """0 nothing moved, 1 a commit or branch moved, 3 some and 4 all upstreams unreachable."""
    checked = [i for i in infos if i["method"] != "reference_only"]
    if any(i["upstream"] in ("ahead_of_pin", "branch_missing") for i in checked):
        return EXIT_FAILURE
    unknown = [i for i in checked if i["upstream"] in (None, "unreachable")]
    if not unknown:
        return EXIT_OK
    return EXIT_ENVIRONMENT if len(unknown) == len(checked) else EXIT_PARTIAL


# ---------------------------------------------------------------------------
# selection and exit codes
# ---------------------------------------------------------------------------

def select_sources(all_sources: List[Dict[str, Any]], ids: Sequence[str], select_all: bool) -> List[Dict[str, Any]]:
    if select_all or not ids:
        return list(all_sources)
    index = catalog.by_id(all_sources)  # type: ignore[arg-type]  # by_id only reads the list
    unknown = [i for i in ids if i not in index]
    if unknown:
        raise KeyError("unknown source id(s): %s (see: design-sensei sources list)" % ", ".join(unknown))
    return [index[i] for i in ids]  # type: ignore[misc]


def exit_code_for(results: Sequence[SyncResult]) -> int:
    ok = [r for r in results if r.status in OK_STATUSES]
    problems = [r for r in results if r.status in PROBLEM_STATUSES]
    offline = [r for r in results if r.status == SKIPPED_OFFLINE]
    if not problems and not offline:
        return EXIT_OK
    if not problems and offline:
        return EXIT_PARTIAL if ok else EXIT_ENVIRONMENT
    if all(r.kind in ("missing_git",) for r in problems) and not ok:
        return EXIT_ENVIRONMENT
    return EXIT_PARTIAL if ok else EXIT_FAILURE


def _run_parallel(fn: Callable[[T], R], items: Sequence[T], jobs: int) -> List[R]:
    """``[fn(item) for item in items]`` on ``jobs`` threads; Ctrl-C stops them all, then raises KeyboardInterrupt.

    Ctrl-C is only noted until the threads have finished. Raised inside concurrent.futures.wait() it can leave a
    future locked, so that its worker blocks for good; raised while joining the threads it lets them carry on."""
    asked = []  # type: List[float]
    previous = None  # type: Any

    def note(_number: int, _frame: Any) -> None:
        asked.append(time.monotonic())
        if asked[-1] - asked[0] > 1:  # pressed again, not just a double tap: something has not stopped
            gitops.kill_running()

    if threading.current_thread() is threading.main_thread() and signal.getsignal(signal.SIGINT) is signal.default_int_handler:
        previous = signal.signal(signal.SIGINT, note)
    try:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = []  # type: List[Any]
            try:
                for item in items:
                    futures.append(pool.submit(fn, item))
                pending = set(futures)
                while pending and not asked:  # the timeout also lets Ctrl-C through on Windows
                    done, pending = wait(pending, timeout=0.2, return_when=FIRST_EXCEPTION)
                    for future in done:
                        future.result()  # a failure in any worker surfaces at once
                if asked:
                    raise KeyboardInterrupt
            except BaseException:  # start nothing new, neither downloads nor git commands
                gitops.cancel()
                for future in futures:
                    future.cancel()
                raise
        if asked:  # pressed just as the last one finished
            raise KeyboardInterrupt
        return [future.result() for future in futures]
    finally:  # reached after the workers have stopped
        if previous is not None:
            signal.signal(signal.SIGINT, previous)
        gitops.CANCELLED.clear()


def sync_many(layout: Layout, sources: List[Dict[str, Any]], opts: SyncOptions, jobs: int = 4, record: bool = True) -> List[SyncResult]:
    jobs = max(1, min(jobs, len(sources) or 1))
    if jobs > 1:
        results = _run_parallel(lambda s: sync_one(layout, s, opts), sources, jobs)
    else:
        try:
            results = [sync_one(layout, s, opts) for s in sources]
        finally:
            gitops.CANCELLED.clear()
    if record and not opts.dry_run:
        by_source = catalog.by_id(sources)  # type: ignore[arg-type]  # by_id only reads the list
        for res in results:
            if res.status in (ACQUIRED, UPDATED, UP_TO_DATE) and res.commit:
                record_lock(layout, by_source[res.id], res)  # type: ignore[arg-type]
    return results


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def _offline_requested(layout: Layout, args: argparse.Namespace) -> bool:
    if getattr(args, "online", False):
        return False
    if getattr(args, "offline", False) or os.environ.get("DESIGN_SENSEI_OFFLINE") == "1":
        return True
    try:
        values, _, _ = effective_config(layout)
    except Exception:  # config problems must not block syncing
        return False
    return values.get("source_acquisition_mode") == "offline"


def cmd_list(layout: Layout, args: argparse.Namespace) -> int:
    sources = catalog.load_sources(layout)
    cited = {}  # type: Dict[str, int]
    if args.json:
        for pattern in catalog.load_patterns(layout):
            for sid in set(pattern.get("source_ids") or []):
                cited[sid] = cited.get(sid, 0) + 1
    rows = []
    out = []
    for s in sources:
        if args.category and s["category"] != args.category:
            continue
        if args.method and s["acquisition_method"] != args.method:
            continue
        status = source_status(layout, s)
        present = "-" if status["state"] == "reference_only" else ("yes" if status["commit"] else "no")
        if args.present and present != "yes":
            continue
        if args.missing and present != "no":
            continue
        out.append(dict(s, local_state=status["state"], local_commit=status["commit"], pattern_count=cited.get(s["id"], 0)))
        rows.append([s["id"], s["category"], s["acquisition_method"], s["license"], s["license_status"], s["redistribution_status"], present, s["name"]])
    if args.json:
        print_json(out)
    else:
        print(format_table(rows, ["ID", "CATEGORY", "METHOD", "LICENSE", "LICENSE STATUS", "REDISTRIBUTION", "LOCAL", "NAME"]))
        print("\n%d source(s). Library: %s" % (len(rows), layout.sources_dir))
    return EXIT_OK


def refresh_index(layout: Layout, changed: Sequence[str]) -> None:
    """Keep an existing file index in step with the sources a sync changed (no index yet: `setup` or `index build` makes it)."""
    import index_sources  # local import: only needed after a sync changed something

    if not changed or index_sources.load_index(layout) is None:
        return
    try:
        with filelock.locked(layout.state_dir / "source-index.json.lock"):  # read, merge and write as one step
            index_sources.write_index(layout, index_sources.update_index(layout, changed))
    except OSError as exc:
        eprint("the file index could not be refreshed (%s): run design-sensei index build" % exc)


def cmd_sync(layout: Layout, args: argparse.Namespace) -> int:
    if args.all and args.ids:
        return fail("give source ids or --all, not both", EXIT_USAGE)
    if not args.all and not args.ids:
        return fail("name the sources to sync, or pass --all to download every one (about 0.9 GB)\n"
                    "  design-sensei sources list              ids and what is present\n"
                    "  design-sensei sources sync lenis gsap\n"
                    "  design-sensei sources sync --all", EXIT_USAGE)
    if args.retries < 1:
        return fail("--retries must be at least 1", EXIT_USAGE)
    all_sources = catalog.load_sources(layout)
    try:
        selected = select_sources(all_sources, args.ids, args.all)
    except KeyError as exc:
        return fail(str(exc.args[0]), EXIT_USAGE)
    if args.update and args.offline:
        return fail("--update needs the network; drop --offline", EXIT_USAGE)
    opts = SyncOptions(
        update=args.update, offline=_offline_requested(layout, args), dry_run=args.dry_run,
        allow_local_urls=args.allow_local_urls, min_free_mb=args.min_free_mb, retries=args.retries,
    )
    if opts.offline:
        eprint("offline mode: the network will not be used")
    results = sync_many(layout, selected, opts, jobs=args.jobs)
    refresh_index(layout, [r.id for r in results if r.status in (ACQUIRED, UPDATED)])
    pins_written = []  # type: List[str]
    if args.write_pins and not args.dry_run:
        today = datetime.date.today().isoformat()
        by_source = catalog.by_id(selected)  # type: ignore[arg-type]  # by_id only reads the list
        for res in results:
            src = by_source[res.id]
            if res.status in (ACQUIRED, UPDATED, UP_TO_DATE) and res.commit and src.get("pinned_commit") != res.commit:
                catalog.update_source_fields(layout.sources_yaml, res.id, {"pinned_commit": res.commit, "last_checked": today})
                pins_written.append(res.id)
    if args.json:
        print_json({"results": [r.as_dict() for r in results], "pins_written": pins_written})
    else:
        rows = [[r.id, r.status, short(r.commit), r.message] for r in results]
        print(format_table(rows, ["ID", "RESULT", "COMMIT", "DETAIL"]))
        counts = {}  # type: Dict[str, int]
        for r in results:
            counts[r.status] = counts.get(r.status, 0) + 1
        print("\n" + ", ".join("%d %s" % (n, s.replace("_", " ")) for s, n in sorted(counts.items())))
        if pins_written:
            print("pins written to %s: %s" % (layout.sources_yaml.name, ", ".join(pins_written)))
        for r in results:
            if r.status in PROBLEM_STATUSES or r.status == SKIPPED_OFFLINE:
                eprint("%s: %s" % (r.id, r.message))
    return exit_code_for(results)


def cmd_status(layout: Layout, args: argparse.Namespace) -> int:
    sources = catalog.load_sources(layout)
    try:
        selected = select_sources(sources, args.ids, False)
    except KeyError as exc:
        return fail(str(exc.args[0]), EXIT_USAGE)
    wants_upstream = args.check_upstream or args.fail_on_drift or args.markdown
    check = wants_upstream and not _offline_requested(layout, args)
    infos = _run_parallel(lambda s: source_status(layout, s, check_upstream=check), selected, 4)
    if args.json:
        print_json(infos)
    elif args.markdown:
        sys.stdout.write(drift_summary(infos) if check else "## Upstream drift\n\nNot checked (offline).\n")
    else:
        rows = []
        for i in infos:
            detail = i["state"]
            if i["dirty_files"]:
                detail += " (%d modified)" % i["dirty_files"] if i["dirty_files"] > 0 else " (changes could not be read)"
            if i.get("problem"):
                detail += " (%s)" % printable(i["problem"])
            if i["upstream"]:
                detail += "; upstream " + i["upstream"].replace("_", " ")
                if i["upstream"] == "ahead_of_pin":
                    detail += " (%s)" % short(i["upstream_commit"])
            rows.append([i["id"], i["method"], short(i["commit"]), short(i["pinned"]), detail])
        print(format_table(rows, ["ID", "METHOD", "LOCAL", "PIN", "STATE"]))
        present = sum(1 for i in infos if i["commit"])
        clonable = sum(1 for i in infos if i["method"] != "reference_only")
        print("\n%d of %d downloadable source(s) present in %s" % (present, clonable, layout.sources_dir))
        if not check and wants_upstream:
            print("(offline: upstream not checked)")
    bad = [i for i in infos if i["state"] in ("not_git", "remote_mismatch", "custom_config")]
    if bad:
        return EXIT_FAILURE
    return drift_exit_code(infos) if args.fail_on_drift else EXIT_OK


def cmd_show(layout: Layout, args: argparse.Namespace) -> int:
    sources = catalog.load_sources(layout)
    index = catalog.by_id(sources)  # type: ignore[arg-type]  # by_id only reads the list
    src = index.get(args.id)
    if src is None:
        return fail("unknown source id %r (see: design-sensei sources list)" % args.id, EXIT_USAGE)
    status = source_status(layout, src, check_upstream=False)  # type: ignore[arg-type]
    review = None
    try:
        for r in catalog.load_licenses(layout).get("reviews", []):
            if r.get("source_id") == args.id:
                review = r
    except catalog.CatalogError:
        pass
    patterns = [p["id"] for p in catalog.load_patterns(layout) if args.id in (p.get("source_ids") or [])]
    reuse = catalog.reuse_for(str(src["redistribution_status"]))
    if args.json:
        print_json({"source": src, "local": status, "license_review": review, "pattern_ids": patterns, "reuse": {"class": reuse[0], "guidance": reuse[1]}})
        return EXIT_OK
    print("%s  (%s)" % (src["name"], src["id"]))
    print("  url:            %s" % src["url"])
    print("  type/category:  %s / %s" % (src["type"], src["category"]))
    print("  acquisition:    %s%s" % (src["acquisition_method"], " -> " + ", ".join(src.get("sparse_paths") or []) if src.get("sparse_paths") else ""))
    print("  pinned commit:  %s (branch %s, last checked %s)" % (src.get("pinned_commit") or "-", src.get("default_branch") or "-", src.get("last_checked") or "-"))
    if src.get("license_file"):
        print("  license file:   %s (inside the repository)" % src["license_file"])
    print("  license:        %s [%s]" % (src["license"], src["license_status"]))
    print("  redistribution: %s" % src["redistribution_status"])
    print("  reuse:          %s - %s" % reuse)
    print("  attribution:    %s" % src["attribution"])
    print("  inspection:     %s" % src["inspection_status"])
    print("  frameworks:     %s" % (", ".join(src["frameworks"]) or "-"))
    print("  tags:           %s" % (", ".join(src["tags"]) or "-"))
    print("  local:          %s (%s)" % (status["state"], status["path"]))
    if status.get("problem"):
        print("  local problem:  %s" % printable(status["problem"]))
    if status["commit"]:
        print("  local commit:   %s" % status["commit"])
    if review:
        print("  license files:  %s" % (", ".join(f["path"] for f in review.get("license_files", [])) or "-"))
        print("  review:         %s (detected %s)" % (review.get("review_status"), review.get("spdx_detected")))
        for line in review.get("copyright", []):
            print("  copyright:      %s" % line)
        for line in review.get("restrictions", []):
            print("  restriction:    %s" % line)
    print("  patterns:       %s" % (", ".join(patterns) or "-"))
    print("  notes:          %s" % " ".join(str(src["notes"]).split()))
    return EXIT_OK


# ---------------------------------------------------------------------------
# argparse wiring
# ---------------------------------------------------------------------------

def add_subcommands(subparsers: "argparse._SubParsersAction") -> None:
    p = subparsers.add_parser("list", help="list catalog sources", description="List every source in catalog/sources.yaml with its local state.")
    p.add_argument("--category", choices=["design_intelligence", "ui_components", "graphics_3d", "animation"])
    p.add_argument("--method", choices=["git_shallow", "git_sparse", "reference_only"])
    group = p.add_mutually_exclusive_group()
    group.add_argument("--present", action="store_true", help="only sources present locally")
    group.add_argument("--missing", action="store_true", help="only downloadable sources not yet present")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_list))

    p = subparsers.add_parser(
        "sync", help="download or update sources",
        description="Download (or update) sources into the local library at the commits pinned in catalog/sources.yaml. "
                    "Existing checkouts with local changes are never modified.",
    )
    p.add_argument("ids", nargs="*", metavar="ID", help="source ids to sync (or use --all)")
    p.add_argument("--all", action="store_true", help="sync every source (about 0.9 GB)")
    p.add_argument("--update", action="store_true", help="move to the tip of the upstream default branch instead of the pin")
    p.add_argument("--write-pins", action="store_true", help="write the resolved commit and today's date back to catalog/sources.yaml")
    p.add_argument("--offline", action="store_true", help="never use the network; only report what is present")
    p.add_argument("--online", action="store_true", help="override source_acquisition_mode: offline from the config")
    p.add_argument("--dry-run", action="store_true", help="show what would happen without changing anything")
    p.add_argument("--jobs", type=int, default=4, metavar="N", help="parallel downloads (default 4)")
    p.add_argument("--retries", type=int, default=3, metavar="N", help="attempts for transient network failures (default 3)")
    p.add_argument("--min-free-mb", type=int, default=1024, metavar="MB", help="refuse to download below this much free disk space (default 1024)")
    p.add_argument("--allow-local-urls", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--json", action="store_true", help="machine-readable output")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_sync))

    p = subparsers.add_parser("status", help="show local state of sources", description="Compare local checkouts with the catalog pins.")
    p.add_argument("ids", nargs="*", metavar="ID")
    p.add_argument("--check-upstream", action="store_true", help="also ask the remote whether the default branch moved past the pin")
    p.add_argument("--fail-on-drift", action="store_true", help="with the upstream check: exit 1 if a source moved, 3/4 if some/all are unreachable")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="machine-readable output")
    fmt.add_argument("--markdown", action="store_true", help="print a Markdown drift report; implies --check-upstream")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--online", action="store_true", help=argparse.SUPPRESS)
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_status))

    p = subparsers.add_parser("show", help="show everything known about one source")
    p.add_argument("id", metavar="ID")
    p.add_argument("--json", action="store_true")
    add_global_options(p)
    p.set_defaults(func=lambda a: run_with_layout(a, cmd_show))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="sync_sources.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True
    add_subcommands(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
