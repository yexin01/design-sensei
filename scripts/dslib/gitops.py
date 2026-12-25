"""Thin, defensive wrappers around the ``git`` command line.

Safety properties relied on by the sync tool:
  * never prompts for credentials (``GIT_TERMINAL_PROMPT=0``), never smudges LFS
  * never runs hooks (``core.hooksPath=/dev/null``) or a file system monitor
  * never initializes submodules and never runs any script from a downloaded repository
  * only https (and ssh, reachable solely through the user's own ``url.insteadOf``)
    transports; ``file`` only when the caller asks for it; never ``ext::``
  * URLs, refs and commit ids are validated and passed after ``--``, so a value from
    the catalog can never be read as an option
  * ``GIT_DIR`` and friends of the calling process are ignored and git never looks
    for a repository above the directory it was given
  * every network operation can be retried on transient failures
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Callable, Dict, List, Optional, Sequence, TypeVar

T = TypeVar("T")

_timeout = os.environ.get("DESIGN_SENSEI_GIT_TIMEOUT", "").strip()
DEFAULT_TIMEOUT = int(_timeout) if _timeout.isdigit() and int(_timeout) > 0 else 900

_COMMIT_RE = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
# A conservative reading of `git check-ref-format`; a leading "-" would be an option.
_BAD_REF_RE = re.compile(r"^-|\.\.|@\{|[\x00-\x20\x7f~^:?*\[\\]")
_BAD_URL_RE = re.compile(r"[\x00-\x20\x7f]")
_PROTOCOLS = ("https", "ssh")
_SAFE_CONFIG = (
    "core.hooksPath=/dev/null", "core.fsmonitor=false", "advice.detachedHead=false", "gc.auto=0",
    "submodule.recurse=false", "fetch.recurseSubmodules=false", "protocol.ext.allow=never",
    "filter.lfs.smudge=", "filter.lfs.process=", "filter.lfs.required=false",
)
# Variables that would point git at another repository than the one it was given.
_REPOSITORY_ENV = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_PREFIX",
)

_TRANSIENT_MARKERS = (
    "could not resolve host",
    "connection reset",
    "connection timed out",
    "operation timed out",
    "timed out",
    "early eof",
    "rpc failed",
    "the remote end hung up",
    "unable to access",
    "tls",
    "ssl",
    "http 500",
    "http 502",
    "http 503",
    "http 504",
    "returned error: 5",
    "temporary failure",
    "network is unreachable",
    "failed to connect",
)
_NOT_FOUND_MARKERS = ("repository not found", "not found", "does not appear to be a git repository", "could not read from remote")
_AUTH_MARKERS = ("authentication failed", "terminal prompts disabled", "permission denied", "could not read username")


# Set once work is interrupted: no further git command may start (after Ctrl-C has killed the running
# ones, a fallback fetch would otherwise start a new download).
CANCELLED = threading.Event()
_RUNNING = set()  # type: set  # git processes under way, so that cancel() can stop the ones no signal reached
_RUNNING_LOCK = threading.RLock()
# git ended by SIGINT or SIGTERM (negative on POSIX, 128+n through a shell wrapper, STATUS_CONTROL_C_EXIT on Windows)
_INTERRUPTED_CODES = frozenset([-2, -15, 130, 143, 0xC000013A])


def stop_if_cancelled() -> None:
    """For a worker that is waiting: raise the "interrupted" error once Ctrl-C has happened."""
    if CANCELLED.is_set():
        raise _interrupted()


def cancel() -> None:
    """Start no further git command and stop the running ones."""
    CANCELLED.set()
    with _RUNNING_LOCK:
        for proc in _RUNNING:
            try:
                proc.terminate()
            except OSError:  # already gone
                pass


def _interrupted() -> "GitError":
    return GitError("interrupted", 130, "", "interrupted")


class GitError(RuntimeError):
    def __init__(self, message: str, returncode: int = 1, stderr: str = "", kind: str = "git_error"):
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr
        self.kind = kind  # network | not_found | auth | timeout | git_error | missing_git | policy | interrupted


def git_executable() -> Optional[str]:
    return shutil.which("git")


def git_version() -> Optional[str]:
    exe = git_executable()
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def classify_error(stderr: str) -> str:
    low = stderr.lower()
    if any(m in low for m in _AUTH_MARKERS):
        return "auth"
    if any(m in low for m in _TRANSIENT_MARKERS):
        return "network"
    if any(m in low for m in _NOT_FOUND_MARKERS):
        return "not_found"
    return "git_error"


def is_commit_id(value: str) -> bool:
    """A full (SHA-1 or SHA-256) commit id."""
    return bool(_COMMIT_RE.match(value))


def ref_problem(ref: str) -> Optional[str]:
    if ref == "" or _BAD_REF_RE.search(ref):
        return "%r is not a safe git ref name" % ref
    return None


def url_problem(url: str, allow_local: bool = False) -> Optional[str]:
    if _BAD_URL_RE.search(url):
        return "%r contains spaces or control characters" % url
    if url.startswith("https://") or (allow_local and url.startswith("file://")):
        return None
    return "%r is not an https URL" % url


def _env(cwd: Optional[str], allow_local: bool) -> Dict[str, str]:
    env = dict(os.environ)
    for name in _REPOSITORY_ENV:
        env.pop(name, None)
    allowed = list(_PROTOCOLS) + (["file"] if allow_local else [])
    if "GIT_ALLOW_PROTOCOL" in env:  # the user may narrow the list, never widen it
        allowed = [p for p in allowed if p in env["GIT_ALLOW_PROTOCOL"].split(":")]
    env["GIT_ALLOW_PROTOCOL"] = ":".join(allowed)
    if cwd:
        env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(os.path.realpath(cwd))
    env.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_LFS_SKIP_SMUDGE": "1",
        "GIT_ASKPASS": "true",
        "GCM_INTERACTIVE": "never",
        "LC_ALL": "C",
    })
    return env


def run_git(args: Sequence[str], cwd: Optional[str] = None, timeout: Optional[int] = None, check: bool = True,
            allow_local: bool = False) -> "subprocess.CompletedProcess[str]":
    """Run ``git`` with safe defaults. Raises GitError on failure when ``check`` is true, and always when interrupted."""
    if CANCELLED.is_set():
        raise _interrupted()
    exe = git_executable()
    if not exe:
        raise GitError("git is not installed or not on PATH", 127, "", "missing_git")
    cmd = [exe]
    for setting in _SAFE_CONFIG + (("core.longpaths=true",) if os.name == "nt" else ()):
        cmd += ["-c", setting]
    cmd += list(args)
    env = _env(cwd, allow_local)
    try:
        with _RUNNING_LOCK:  # either cancel() sees this process or this sees CANCELLED
            if CANCELLED.is_set():
                raise _interrupted()
            child = subprocess.Popen(
                cmd,
                cwd=cwd,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                encoding="utf-8",  # what git writes, whatever the platform's locale
                errors="replace",
            )
            _RUNNING.add(child)
        try:
            with child:
                try:
                    out, err = child.communicate(timeout=timeout or DEFAULT_TIMEOUT)
                except BaseException:
                    child.kill()
                    raise
        finally:
            with _RUNNING_LOCK:
                _RUNNING.discard(child)
    except subprocess.TimeoutExpired as exc:
        raise GitError("git %s timed out after %ss" % (args[0], exc.timeout), 124, "", "timeout") from exc
    except OSError as exc:
        raise GitError("could not run git: %s" % exc, 127, "", "missing_git") from exc
    proc = subprocess.CompletedProcess(cmd, child.returncode, out, err)
    if proc.returncode in _INTERRUPTED_CODES or (proc.returncode != 0 and CANCELLED.is_set()):
        cancel()
        raise _interrupted()
    if check and proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        raise GitError("git %s failed: %s" % (args[0], stderr.splitlines()[-1] if stderr else "exit %d" % proc.returncode), proc.returncode, stderr, classify_error(stderr))
    return proc


def with_retries(fn: Callable[[], T], attempts: int = 3, base_delay: float = 1.5, sleep: Callable[[float], None] = time.sleep) -> T:
    """Retry ``fn`` on transient network ``GitError`` values with exponential back-off."""
    last = None  # type: Optional[GitError]
    attempts = max(1, attempts)
    for attempt in range(attempts):
        try:
            return fn()
        except GitError as exc:
            last = exc
            if exc.kind not in ("network", "timeout") or attempt == attempts - 1:
                raise
            sleep(base_delay * (2 ** attempt))
    assert last is not None
    raise last


def ls_remote(url: str, ref: str = "HEAD", attempts: int = 3) -> Optional[str]:
    """Resolve ``ref`` on the remote to a commit hash (None when the ref does not exist)."""
    problem = url_problem(url, allow_local=True) or ref_problem(ref)  # listing refs of a local repository runs nothing
    if problem:
        raise GitError("refusing to contact the remote: %s" % problem, 2, "", "policy")

    def op() -> Optional[str]:
        # An empty directory, so the configuration of whatever repository the user is in plays no part.
        with tempfile.TemporaryDirectory(prefix="ds-ls-remote-") as neutral:
            out = run_git(["ls-remote", "--", url, ref], cwd=neutral, timeout=120, allow_local=url.startswith("file://")).stdout
        for line in out.splitlines():
            sha, _, name = line.partition("\t")
            if re.match(r"^[0-9a-f]{40}$", sha):
                return sha
        return None
    return with_retries(op, attempts=attempts)


def is_repo(path: str) -> bool:
    return os.path.exists(os.path.join(path, ".git"))


def head_commit(path: str) -> Optional[str]:
    try:
        out = run_git(["rev-parse", "HEAD"], cwd=path, timeout=60).stdout.strip()
    except GitError:
        return None
    return out if re.match(r"^[0-9a-f]{40}$", out) else None


def checked_out_commit(path: str) -> Optional[str]:
    """`head_commit` without starting git when HEAD is detached, which is how sync leaves every checkout."""
    try:
        with open(os.path.join(path, ".git", "HEAD"), encoding="ascii") as handle:
            text = handle.read(100).strip()
    except (OSError, UnicodeDecodeError):
        text = ""
    return text if re.match(r"^[0-9a-f]{40}$", text) else head_commit(path)


def remote_url(path: str) -> Optional[str]:
    try:
        return run_git(["config", "--get", "remote.origin.url"], cwd=path, timeout=60).stdout.strip() or None
    except GitError:
        return None


def tracked_changes(path: str) -> List[str]:
    """Modified/deleted/staged tracked files (untracked files are never a problem for sync)."""
    out = run_git(["status", "--porcelain", "--untracked-files=no"], cwd=path, timeout=300).stdout
    return [line for line in out.splitlines() if line.strip()]


def has_commit(path: str, sha: str) -> bool:
    proc = run_git(["cat-file", "-e", "%s^{commit}" % sha], cwd=path, timeout=60, check=False)
    return proc.returncode == 0


def sparse_list(path: str) -> List[str]:
    proc = run_git(["sparse-checkout", "list"], cwd=path, timeout=60, check=False)
    return sorted(line.strip() for line in proc.stdout.splitlines() if line.strip()) if proc.returncode == 0 else []


def normalize_url(url: str) -> str:
    """Compare-friendly form of a git URL (case-insensitive host/path, no .git, no trailing slash)."""
    u = url.strip().lower().rstrip("/")
    if u.endswith(".git"):
        u = u[:-4]
    return u.rstrip("/")
