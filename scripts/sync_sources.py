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
    success; an update is a new download, so one that is stopped changes nothing
  * a folder that an update replaces is deleted only if everything in it came from
    upstream; with anything else in it, it is kept under another name
  * no script from an upstream repository is ever executed
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import itertools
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
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple, TypeVar

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import (EXIT_ENVIRONMENT, EXIT_FAILURE, EXIT_OK, EXIT_PARTIAL, EXIT_USAGE)
from dslib import catalog, filelock, gitops
from dslib.cli import (add_global_options, add_network_options, eprint, fail, format_table, print_json, print_progress, printable, run_with_layout, short, table_row)
from dslib.config import offline_mode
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
        self.kind = kind  # one of those of a GitError, or "offline"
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
            return {"version": 1, "sources": {sid: entry for sid, entry in data["sources"].items() if isinstance(entry, dict)}}
    except (OSError, ValueError, RecursionError):
        pass
    return {"version": 1, "sources": {}}


def write_lock(layout: Layout, lock: Dict[str, Any]) -> None:
    filelock.replace_text(layout.lock_path, json.dumps(lock, indent=2, sort_keys=True) + "\n")


def record_lock(layout: Layout, src: Dict[str, Any], result: SyncResult) -> None:
    with filelock.locked(layout.state_dir / "lock.json.lock"):  # another run may be recording its own source
        lock = read_lock(layout)
        lock["sources"][src["id"]] = {
            "commit": result.commit,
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
    for rel in src.get("sparse_paths") or []:
        reason = catalog.unsafe_relative_path(rel) or ("must not start with '-'" if rel.startswith("-") else None)
        if reason:
            return "invalid sparse path %r: %s" % (rel, reason)
    return None


def _remove(path: str) -> None:
    """Best-effort removal of a folder that is nobody's work. Of a link only the link goes."""
    if os.path.islink(path):
        os.unlink(path)
        return
    shutil.rmtree(path, ignore_errors=True)
    if not os.path.isdir(path):
        return

    def unprotect(name: str) -> None:
        with contextlib.suppress(OSError):
            if not os.path.islink(name):
                os.chmod(name, stat.S_IRWXU)

    unprotect(path)  # Windows does not delete git's read-only files, other systems nothing from a read-only folder
    for folder, inner, files in os.walk(path):
        for name in inner + files:
            unprotect(os.path.join(folder, name))
    shutil.rmtree(path, ignore_errors=True)


def resolve_target(src: Dict[str, Any], opts: SyncOptions) -> str:
    """Commit to check out: the pin, or (with --update / no pin) the tip of the default branch."""
    pin = src.get("pinned_commit")
    if pin and not opts.update:
        return str(pin)
    branch = src.get("default_branch")
    ref = "refs/heads/%s" % branch if branch else "HEAD"
    sha = gitops.ls_remote(src["url"], ref, attempts=opts.retries)
    if not sha:  # taking the remote's present default branch instead could switch to unrelated code unnoticed
        hint = "; correct default_branch in catalog/sources.yaml" if branch else ""
        raise gitops.GitError("%s has no %s%s" % (src["url"], ref, hint), 1, "", "not_found")
    return sha


def _download(tmp: str, src: Dict[str, Any], sha: str, opts: SyncOptions) -> None:
    """Make ``tmp`` a checkout of the source at ``sha``."""
    def git(*args: str, stdin: str = "") -> None:
        gitops.run_git(args, cwd=tmp, allow_local=opts.allow_local_urls, stdin=stdin)

    if os.path.lexists(tmp):
        _remove(tmp)  # what an attempt that failed has left: this one starts from nothing
    gitops.run_git(["init", "-q", "--template=", tmp])  # nothing from the user's own template folder
    os.mkdir(os.path.join(tmp, ".git", "info"))  # git before 2.36 expects it for a sparse checkout
    # Every file as upstream committed it, whatever upstream's own attributes ask for: licence checksums then match on every
    # platform, and none looks changed because it was converted. Without filters there is no LFS download either, and no
    # program that the user's settings have under a name upstream uses.
    with open(os.path.join(tmp, ".git", "info", "attributes"), "w", encoding="utf-8") as attributes:
        attributes.write("* -text -ident -filter !working-tree-encoding\n")
    if "symlinks" not in gitops.core_settings(tmp):  # `init` has tried it: links work here, whatever the user's settings say
        git("config", "core.symlinks", "true")
    git("config", "core.autocrlf", "false")
    git("config", "core.eol", "lf")
    git("remote", "add", "--", "origin", src["url"])
    folders, only_listed = catalog.sparse_folders(src), []  # type: Tuple[List[str], List[str]]
    if folders:
        for name, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                            ("remote.origin.promisor", "true"), ("remote.origin.partialclonefilter", "blob:none")):
            git("config", name, value)  # what `fetch --filter` writes; git before 2.27 wants it to be there already
        git("sparse-checkout", "init", "--cone")
        # On the command line git refuses names such as "[slug]", and before 2.35 it takes a "--cone" here for a folder.
        git("sparse-checkout", "set", "--stdin", stdin="".join(name + "\n" for name in folders))
        only_listed = ["--filter=blob:none"]  # the checkout then fetches the files of these folders
    try:
        git("fetch", "-q", "--depth", "1", *only_listed, "--", "origin", sha)
    except gitops.GitError as exc:
        if exc.kind != "not_found" or sha not in exc.stderr:
            raise
        raise gitops.GitError("commit %s is no longer in %s; it may have been rewritten upstream. Run with --update to move the pin."
                              % (short(sha), src["url"]), exc.returncode, exc.stderr, exc.kind) from exc
    _checkout(tmp, sha, opts)
    head = gitops.head_commit(tmp)
    if head != sha:
        raise gitops.GitError("checked out %s but expected %s" % (short(head), short(sha)), 1, "", "git_error")


def _checkout(path: str, sha: str, opts: SyncOptions) -> None:
    gitops.run_git(["checkout", "-q", "--detach", sha, "--"], cwd=path, allow_local=opts.allow_local_urls)


_REPLACED = "-old"  # ends the name of a folder that a download is about to take the place of
_TEMPORARY_RE = re.compile(r"\.(?P<name>.+)\.partial-\d+(?P<replaced>%s)?\Z" % _REPLACED, re.DOTALL)


def _temporary(dest: Path) -> str:
    """How the names of the folders begin that a sync of ``dest`` works in, beside it."""
    return ".%s.partial-" % dest.name


def temporary_folder(name: str) -> Optional[Tuple[str, bool]]:
    """(name of the download, whether this is the folder that was there before) for a folder in which a sync works or has
    been stopped; None for any other name."""
    match = _TEMPORARY_RE.match(name)
    return (match.group("name"), match.group("replaced") is not None) if match else None


def _left_over(dest: Path) -> List[str]:
    """The folders beside ``dest`` that a sync of it works in, or that one which was stopped has left."""
    names = os.listdir(str(dest.parent)) if dest.parent.is_dir() else []
    return sorted(name for name in names if name.startswith(_temporary(dest)))  # "x-7" comes before "x-7-old"


def _tidy_up(dest: Path) -> None:
    """Undo or finish what syncs that were killed have left. The caller holds this source's lock: nobody is using it."""
    for name in _left_over(dest):
        left = dest.parent / name
        if not name.endswith(_REPLACED):
            _remove(str(left))
        elif not os.path.lexists(str(dest)) and gitops.head_commit(str(left)):  # stopped before the new one was in place
            os.rename(str(left), str(dest))
        else:
            note = _retire(left, dest)
            if note:
                eprint("%s: %s" % (dest.name, note))


def _waiting(sid: str) -> Callable[[], None]:
    """What to do while another run holds the lock of a source: say so once, and give up on Ctrl-C."""
    said = []  # type: List[bool]

    def check() -> None:
        gitops.stop_if_cancelled()
        if not said:
            said.append(True)
            eprint("%s: another design-sensei run is at work on it, waiting" % sid)
    return check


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
    if catalog.checkout_dir(layout, src) is None:
        return SyncResult(sid, BLOCKED, "%s is reached through a link that leaves the library, so nothing would read it; "
                                        "remove the link, or set DESIGN_SENSEI_HOME to the real library" % dest, kind="policy", path=dest)
    try:
        if gitops.git_executable() is None and not (opts.offline and not dest.exists()):
            return SyncResult(sid, FAILED, "git is not installed or not on PATH", kind="missing_git")
        changes = not opts.dry_run and bool(not opts.offline or _left_over(dest))  # those are put right without the network too
        lock = layout.state_dir / "locks" / ("%s.lock" % re.sub(r"[^\w.-]", "_", sid))
        with filelock.locked(lock, _waiting(sid)) if changes else contextlib.nullcontext(False) as alone:  # one run per source at a time
            if alone:
                _tidy_up(dest)
            return (_sync_existing if os.path.lexists(str(dest)) else _sync_missing)(src, dest, opts)
    except gitops.GitError as exc:
        return SyncResult(sid, FAILED, str(exc), kind=exc.kind, path=dest)
    except OSError as exc:
        return SyncResult(sid, FAILED, "filesystem error: %s" % exc, kind="git_error", path=dest)


def _acquire(src: Dict[str, Any], dest: Path, sha: str, opts: SyncOptions) -> str:
    """Download the source at ``sha`` and put it in the place of ``dest``. Until that is complete, nothing there changes.
    Returns what became of the folder that was there, if that needs saying."""
    free = free_mb(dest.parent)
    if free < opts.min_free_mb:
        raise gitops.GitError("only %d MB free in %s (need %d MB); free space or lower --min-free-mb" % (free, dest.parent, opts.min_free_mb), 1, "", "disk")
    tmp = dest.with_name(_temporary(dest) + str(os.getpid()))
    if os.path.lexists(str(tmp)):  # never work in, or through a link to, something that is there
        raise gitops.GitError("%s is in the way; remove it" % tmp, 1, "", "policy")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        gitops.with_retries(lambda: _download(str(tmp), src, sha, opts), attempts=opts.retries, sleep=opts.sleep)
        return _put_in_place(tmp, dest)
    except BaseException:
        if os.path.lexists(str(tmp)):
            _remove(str(tmp))
        raise


def _put_in_place(tmp: Path, dest: Path) -> str:
    """Move a complete download to where it belongs. Returns what became of the folder that was there, if that needs
    saying. A stop at any point leaves the one or the other, see :func:`_tidy_up`."""
    old = tmp.with_name(tmp.name + _REPLACED)
    try:
        if os.path.lexists(str(dest)):
            filelock.patiently(lambda: os.rename(str(dest), str(old)))
        filelock.patiently(lambda: os.rename(str(tmp), str(dest)))
    except BaseException as exc:
        moved = os.path.lexists(str(old))
        if moved and not os.path.lexists(str(dest)):
            os.rename(str(old), str(dest))
        if isinstance(exc, OSError) and not moved:
            raise gitops.GitError("cannot replace %s (%s); close the programs that use it and sync again" % (dest, exc.strerror or exc), 1, "", "policy") from exc
        raise
    return _retire(old, dest) if os.path.lexists(str(old)) else ""


def _retire(old: Path, dest: Path) -> str:
    """Delete a folder that a download has replaced, or keep it under a name that says so and return why.

    Nothing else deletes a folder that was in use. It is looked at after it was moved, when nobody adds to it any more."""
    later = "the old folder is still there as %s (%s); the next sync tries again"
    try:
        more = gitops.additions(str(old))
        why = "holds more than upstream's files (%s)" % _some(more) if more else ""
    except (gitops.GitError, OSError) as exc:
        if isinstance(exc, gitops.GitError) and exc.kind == "interrupted":  # the new one is in place all the same
            return later % (old, exc)
        why = "cannot be read (%s)" % exc
    try:
        if why:
            name, number = "%s.old-%s" % (dest.name, time.strftime("%Y%m%d-%H%M%S")), itertools.count(2)
            kept = dest.with_name(name)
            while os.path.lexists(str(kept)):  # another of the same second
                kept = dest.with_name("%s-%d" % (name, next(number)))
            filelock.patiently(lambda: os.rename(str(old), str(kept)))
            return "the old folder %s and is now %s: delete it if you do not need it" % (why, kept)
        garbage = str(old)[:-len(_REPLACED)]
        filelock.patiently(lambda: os.rename(str(old), garbage))  # from here on no stop can make it look like anything else
        _remove(garbage)
        return ""
    except OSError as exc:
        return later % (old, exc.strerror or exc)


@contextlib.contextmanager
def _reading(dest: Path) -> Iterator[None]:
    """A download that cannot be read is best replaced by a new one, but it may hold something of the user's."""
    try:
        yield
    except gitops.GitError as exc:
        if exc.kind != "git_error":
            raise
        raise gitops.GitError("%s; move %s away and sync again" % (exc, dest), exc.returncode, exc.stderr, exc.kind) from exc


def _some(names: Sequence[str]) -> str:
    shown = [name.encode("utf-8", "replace").decode("utf-8") for name in names[:3]]  # a name need not be text
    return ", ".join(shown) + (" and %d more" % (len(names) - 3) if len(names) > 3 else "")


def _not_ours(src: Dict[str, Any], path: str) -> Optional[Tuple[str, str]]:
    """(state, reason) when what is at ``path`` was not made by sync for this source. Git is not run in it then: its
    settings could run a command of theirs."""
    if not os.path.isdir(path) or not gitops.is_repo(path):
        return "not_git", "it is not a git checkout"
    problem = gitops.checkout_problem(path)
    if problem:  # nothing is read through a .git that is not a folder
        return "not_git" if problem == gitops.NO_GIT_FOLDER else "custom_config", problem
    remote = gitops.remote_url(path)
    if remote is None or gitops.normalize_url(remote) != gitops.normalize_url(src["url"]):
        return "remote_mismatch", "its remote is %s, the catalog has %s" % (remote or "missing", src["url"])
    return None


def _sync_missing(src: Dict[str, Any], dest: Path, opts: SyncOptions) -> SyncResult:
    sid, pin = src["id"], src.get("pinned_commit")
    if opts.offline:
        return SyncResult(sid, SKIPPED_OFFLINE, "not present locally and offline mode is on", kind="offline", path=dest)
    if opts.dry_run:
        return SyncResult(sid, WOULD_ACQUIRE, "would clone %s at %s" % (src["url"], short(pin) if pin else "default branch tip"), path=dest)
    sha, folders = resolve_target(src, opts), catalog.sparse_folders(src)
    note = _acquire(src, dest, sha, opts)
    what = "%s at %s (%s)" % (src["url"], short(sha), "sparse: %s" % ", ".join(folders) if folders else "shallow clone")
    return SyncResult(sid, ACQUIRED, "%s; %s" % (what, note) if note else what, commit=sha, path=dest)


def _sync_existing(src: Dict[str, Any], dest: Path, opts: SyncOptions) -> SyncResult:
    sid, path = src["id"], str(dest)

    def blocked(reason: str) -> SyncResult:
        return SyncResult(sid, BLOCKED, "%s (left untouched)" % reason, commit=gitops.head_commit(path), kind="policy", path=dest)

    foreign = _not_ours(src, path)
    if foreign:
        return blocked("%s was not made by sync: %s; move it away and sync again" % (dest, foreign[1]))
    with _reading(dest):
        changes = gitops.tracked_changes(path)
    if changes:
        return blocked("%d locally modified file(s) in %s: %s; save what you need elsewhere, then discard the changes or delete the folder, and sync again" % (len(changes), dest, _some(changes)))
    head, folders = gitops.head_commit(path), catalog.sparse_folders(src)
    wanted_pin = src.get("pinned_commit")
    same_folders = folders == gitops.sparse_list(path)
    if opts.offline:
        if (wanted_pin and head != wanted_pin) or not same_folders:
            what = "local checkout is at %s, pin is %s" % (short(head), short(wanted_pin)) if wanted_pin and head != wanted_pin else "the catalog lists other folders of it now"
            return SyncResult(sid, SKIPPED_OFFLINE, "%s; offline mode so not updated" % what, commit=head, kind="offline", path=dest)
        return SyncResult(sid, UP_TO_DATE, "present at %s (offline, not checked against upstream)" % short(head), commit=head, path=dest)
    sha = resolve_target(src, opts)
    if head == sha and same_folders:
        return SyncResult(sid, UP_TO_DATE, "already at %s" % short(sha), commit=sha, path=dest)
    linked = gitops.linked_worktrees(path)
    if linked:
        return blocked("%s has linked worktrees that an update would break (%s); remove them with git worktree remove, and sync again" % (dest, _some(linked)))
    change = "%s -> %s" % (short(head), short(sha)) if head != sha else "folders: %s" % (", ".join(folders) or "all")
    if opts.dry_run:
        return SyncResult(sid, WOULD_UPDATE, "would update, " + change, commit=head, path=dest)
    note = _acquire(src, dest, sha, opts)
    return SyncResult(sid, UPDATED, "%s; %s" % (change, note) if note else change, commit=sha, path=dest)


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

def _local_state(src: Dict[str, Any], path: str) -> Dict[str, Any]:
    """``commit``, ``state``, ``dirty_files`` and ``problem`` of an existing download. Nothing in it is run or changed."""
    foreign = _not_ours(src, path)
    out = {"commit": gitops.head_commit(path)}  # type: Dict[str, Any]
    if foreign:
        return dict(out, state=foreign[0], problem=foreign[1])
    if out["commit"] is None:
        return dict(out, state="unreadable", problem="cannot read the checked-out commit of %s" % path)
    if gitops.git_executable():  # without git the commit is still known, only not whether files were changed
        try:
            out["dirty_files"] = len(gitops.tracked_changes(path))
        except gitops.GitError as exc:
            return dict(out, state="unreadable", problem=str(exc))
        if out["dirty_files"]:
            return dict(out, state="dirty")
    pin = src.get("pinned_commit")
    if not pin:
        return dict(out, state="unpinned")
    if out["commit"] != pin:
        return dict(out, state="off_pin")
    return dict(out, state="at_pin" if gitops.sparse_list(path) == catalog.sparse_folders(src) else "other_folders")


def _present(layout: Layout, src: Dict[str, Any], dest: Path) -> Dict[str, Any]:
    """The state of what is at ``dest``, looked at again if a sync has put a new download there in the meantime."""
    def there() -> Optional[os.stat_result]:
        with contextlib.suppress(OSError):
            return os.stat(str(dest))
        return None

    before = there()
    while before:
        linked = catalog.checkout_dir(layout, src) is None
        found = {"state": "not_git", "problem": "reached through a link that leaves the library"} if linked else _local_state(src, str(dest))
        after = there()
        if after is None:  # the old one has been moved away: the new one follows at once
            time.sleep(0.1)
            after = there()
        if after and os.path.samestat(before, after):
            return found
        before = after
    return {"state": "missing"}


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
    info.update(_present(layout, src, dest))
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
    return [index[i] for i in dict.fromkeys(ids)]  # type: ignore[misc]


def exit_code_for(results: Sequence[SyncResult]) -> int:
    undone = [r for r in results if r.status not in OK_STATUSES]
    if not undone:
        return EXIT_OK
    if len(undone) < sum(1 for r in results if r.status != REFERENCE_ONLY):  # there was nothing to do for those
        return EXIT_PARTIAL
    return EXIT_ENVIRONMENT if all(r.kind in ("missing_git", "network", "certificate", "timeout", "offline") for r in undone) else EXIT_FAILURE


def run_parallel(fn: Callable[[T], R], items: Sequence[T], jobs: int, report: Optional[Callable[[R], None]] = None) -> List[R]:
    """``[fn(item) for item in items]`` on ``jobs`` threads; ``report`` gets each result as soon as it is there.

    Ctrl-C (or a SIGTERM or SIGHUP) stops all of them, then raises KeyboardInterrupt. It is only noted until
    the threads have finished. Raised inside concurrent.futures.wait() it can leave a future locked, so that its worker
    blocks for good; raised while joining the threads it lets them carry on."""
    asked = []  # type: List[float]
    previous: Dict[signal.Signals, Any] = {}

    def note(_number: int, _frame: Any) -> None:
        asked.append(time.monotonic())
        if asked[-1] - asked[0] > 1:  # pressed again, not just a double tap: something has not stopped
            gitops.kill_running()

    if threading.current_thread() is threading.main_thread():
        hangup = [(signal.SIGHUP, signal.SIG_DFL)] if hasattr(signal, "SIGHUP") else []  # the terminal was closed
        for asking, default in [(signal.SIGINT, signal.default_int_handler), (signal.SIGTERM, signal.SIG_DFL)] + hangup:
            if signal.getsignal(asking) == default:
                previous[asking] = signal.signal(asking, note)
    try:
        with ThreadPoolExecutor(max_workers=max(1, min(jobs, len(items)))) as pool:
            futures = []  # type: List[Any]
            try:
                for item in items:
                    futures.append(pool.submit(fn, item))
                pending = set(futures)
                while pending and not asked:  # the timeout also lets Ctrl-C through on Windows
                    done, pending = wait(pending, timeout=0.2, return_when=FIRST_EXCEPTION)
                    for future in done:
                        result = future.result()  # a failure in any worker surfaces at once
                        if report is not None:
                            report(result)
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
        for asking, handler in previous.items():
            signal.signal(asking, handler)
        gitops.CANCELLED.clear()


def sync_many(layout: Layout, sources: List[Dict[str, Any]], opts: SyncOptions, jobs: int = 4,
              report: Optional[Callable[[SyncResult], None]] = None) -> List[SyncResult]:
    def one(src: Dict[str, Any]) -> SyncResult:
        result = sync_one(layout, src, opts)
        if result.status in (ACQUIRED, UPDATED, UP_TO_DATE) and result.commit and not (opts.dry_run or opts.offline):
            with contextlib.suppress(OSError):  # the record only informs
                record_lock(layout, src, result)
        return result

    return run_parallel(one, sources, jobs, report)


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def cmd_list(layout: Layout, args: argparse.Namespace) -> int:
    chosen = [s for s in catalog.load_sources(layout)
              if args.category in (None, s["category"]) and args.method in (None, s["acquisition_method"])]
    present = {s["id"]: catalog.checkout_dir(layout, s) is not None and gitops.head_commit(str(layout.source_path(s))) is not None
               for s in chosen if s["acquisition_method"] != "reference_only"}
    if args.present or args.missing:
        chosen = [s for s in chosen if present.get(s["id"]) is bool(args.present)]
    if args.json:
        cited = {}  # type: Dict[str, int]
        for pattern in catalog.load_patterns(layout):
            for sid in set(pattern.get("source_ids") or []):
                cited[sid] = cited.get(sid, 0) + 1
        infos = run_parallel(lambda s: source_status(layout, s), chosen, 4)
        print_json([dict(s, local_state=info["state"], local_commit=info["commit"], pattern_count=cited.get(s["id"], 0)) for s, info in zip(chosen, infos)])
        return EXIT_OK
    rows = [[s["id"], s["category"], s["acquisition_method"], s["license"], s["license_status"], s["redistribution_status"],
             {True: "yes", False: "no", None: "-"}[present.get(s["id"])], s["name"]] for s in chosen]
    print(format_table(rows, ["ID", "CATEGORY", "METHOD", "LICENSE", "LICENSE STATUS", "REDISTRIBUTION", "LOCAL", "NAME"]))
    print("\n%d source(s). Library: %s" % (len(rows), layout.sources_dir))
    return EXIT_OK


def refresh_index(layout: Layout) -> None:
    """Bring the file index in step with the downloads, those of an earlier run that was stopped included."""
    import index_sources  # local import: only needed after a sync

    try:
        index_sources.refresh(layout)
    except OSError as exc:
        eprint("the file index could not be refreshed (%s): run design-sensei index build" % exc)


def result_table(sources: Sequence[Dict[str, Any]]) -> Callable[[SyncResult], None]:
    """Print the head of a table for these sources; returns what prints the row of one result. A long sync shows what
    is done, and what was done stays on the screen when it is stopped."""
    widths = (max([len(s["id"]) for s in sources] + [2]), len(SKIPPED_OFFLINE), 7, 0)

    def show(*cells: Any) -> None:
        print_progress(table_row(cells, widths))

    show("ID", "RESULT", "COMMIT", "DETAIL")
    return lambda result: show(result.id, result.status, short(result.commit), result.message)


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
        update=args.update, offline=offline_mode(layout, args.offline, args.online), dry_run=args.dry_run,
        allow_local_urls=args.allow_local_urls, min_free_mb=args.min_free_mb, retries=args.retries,
    )
    if opts.offline:
        eprint("offline mode: the network will not be used")
    results = sync_many(layout, selected, opts, jobs=args.jobs, report=None if args.json else result_table(selected))
    pins_written = []  # type: List[str]
    if args.write_pins and not args.dry_run:
        today = datetime.date.today().isoformat()
        by_source = catalog.by_id(selected)  # type: ignore[arg-type]  # by_id only reads the list
        for res in results:
            src = by_source[res.id]
            if res.status in (ACQUIRED, UPDATED, UP_TO_DATE) and res.commit and src.get("pinned_commit") != res.commit:
                catalog.update_source_fields(layout.sources_yaml, res.id, {"pinned_commit": res.commit, "last_checked": today})
                pins_written.append(res.id)
    if not (opts.dry_run or opts.offline):
        refresh_index(layout)
    if args.json:
        print_json({"results": [r.as_dict() for r in results], "pins_written": pins_written})
    else:
        counts = {}  # type: Dict[str, int]
        for r in results:
            counts[r.status] = counts.get(r.status, 0) + 1
        print("\n" + ", ".join("%d %s" % (n, s.replace("_", " ")) for s, n in sorted(counts.items())))
        if pins_written:
            print("pins written to %s: %s" % (layout.sources_yaml.name, ", ".join(pins_written)))
        for r in results:
            if r.status not in OK_STATUSES:
                eprint("%s: %s" % (r.id, r.message))
    return exit_code_for(results)


def cmd_status(layout: Layout, args: argparse.Namespace) -> int:
    sources = catalog.load_sources(layout)
    try:
        selected = select_sources(sources, args.ids, False)
    except KeyError as exc:
        return fail(str(exc.args[0]), EXIT_USAGE)
    wants_upstream = args.check_upstream or args.fail_on_drift or args.markdown
    check = wants_upstream and not offline_mode(layout, args.offline, args.online)
    infos = run_parallel(lambda s: source_status(layout, s, check_upstream=check), selected, 4)
    if args.json:
        print_json(infos)
    elif args.markdown:
        sys.stdout.write(drift_summary(infos) if check else "## Upstream drift\n\nNot checked (offline).\n")
    else:
        rows = []
        for i in infos:
            detail = i["state"]
            if i["dirty_files"]:
                detail += " (%d modified)" % i["dirty_files"]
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
    bad = [i for i in infos if i["state"] in ("not_git", "remote_mismatch", "custom_config", "unreadable")]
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
    for line in catalog.license_exceptions([args.id], {args.id: src}):
        print("  other terms:    %s" % line)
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
    add_network_options(p, "never use the network; only report what is present")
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
    add_network_options(p, "do not check upstream, whatever else is asked")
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
