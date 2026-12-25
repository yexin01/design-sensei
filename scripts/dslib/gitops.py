"""Thin, defensive wrappers around the ``git`` command line.

Safety properties relied on by the sync tool:
  * never prompts for credentials (``GIT_TERMINAL_PROMPT=0``), never smudges LFS
  * never runs hooks (``core.hooksPath=/dev/null``) or a file system monitor
  * a checkout's own settings never run anything: the library can come from anywhere (``--home``), so
    commits and remote URLs are read without git, changes are listed by a git that sees none of those
    settings, and git works inside a checkout only when its settings are the ones sync writes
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
import stat
import subprocess
import tempfile
import threading
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple, TypeVar

T = TypeVar("T")

_timeout = os.environ.get("DESIGN_SENSEI_GIT_TIMEOUT", "").strip()
DEFAULT_TIMEOUT = int(_timeout) if _timeout.isdigit() and int(_timeout) > 0 else 900

_COMMIT_RE = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
# A conservative reading of `git check-ref-format`; a leading "-" would be an option.
_BAD_REF_RE = re.compile(r"^-|\.\.|@\{|[\x00-\x20\x7f~^:?*\[\\]")
_BAD_URL_RE = re.compile(r"[\x00-\x20\x7f]")
_PROTOCOLS = ("https", "ssh")
_SAFE_CONFIG = (
    "core.hooksPath=/dev/null", "core.fsmonitor=false", "advice.detachedHead=false", "gc.auto=0", "init.defaultRefFormat=files",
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


def _written(stream) -> str:
    """What git wrote to ``stream``: UTF-8 whatever the platform's locale, with plain line ends."""
    stream.seek(0)
    return stream.read().decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")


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


def kill_running() -> None:
    """Kill the git processes that cancel() could only ask to stop. Safe to call from a signal handler."""
    with _RUNNING_LOCK:
        for proc in _RUNNING:
            try:
                proc.kill()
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
    """The git found through an absolute PATH entry.

    shutil.which also looks in the current folder on Windows, so a git.exe shipped inside a project
    would run during `sources status`, which the skill pre-approves."""
    names = ("git.exe", "git.cmd", "git.bat") if os.name == "nt" else ("git",)
    for entry in os.environ.get("PATH", os.defpath).split(os.pathsep):
        entry = entry.strip('"')
        if not os.path.isabs(entry):
            continue
        for name in names:
            candidate = os.path.join(entry, name)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None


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


# ---------------------------------------------------------------------------
# what may be said about a checkout without starting git in it
# ---------------------------------------------------------------------------

_MAX_GIT_FILE = 1 << 20
# What `git init`, `remote add`, `fetch` and `sparse-checkout` write in a checkout made by sync, plus the author's
# name. Everything else (filters, fsmonitor, ssh, proxy and credential commands, includes, url rewriting, another
# work tree) could run a command or reach another folder.
_WRITTEN_BY_SYNC = {
    "core": ("repositoryformatversion", "filemode", "bare", "logallrefupdates", "ignorecase", "precomposeunicode",
             "symlinks", "autocrlf", "eol", "longpaths", "hidedotfiles", "protectntfs", "protecthfs",
             "sparsecheckout", "sparsecheckoutcone"),
    "remote": ("url", "fetch", "promisor", "partialclonefilter", "tagopt"),  # "origin" only
    "branch": ("remote", "merge"),  # one subsection per branch
    "extensions": ("partialclone", "worktreeconfig"),
    "index": ("sparse",),
    "user": ("name", "email"),
}
# The strict subset of git's configuration syntax that git itself writes; anything else is refused, never guessed at.
_SECTION_RE = re.compile(r'^[ \t]*\[([A-Za-z0-9.-]+)(?:[ \t]+"((?:[^"\\]|\\["\\])*)")?\][ \t]*(?:[#;].*)?\Z', re.DOTALL)
_VARIABLE_RE = re.compile(r"^[ \t]*([A-Za-z][A-Za-z0-9-]*)[ \t]*(?:=(.*))?\Z", re.DOTALL)
_BLANK_RE = re.compile(r"^[ \t]*(?:[#;].*)?\Z", re.DOTALL)
_ESCAPES = {"\\": "\\", '"': '"', "n": "\n", "t": "\t", "b": "\b"}


def _read_git_file(path: str, limit: int = _MAX_GIT_FILE) -> Optional[str]:
    """The text of a regular file inside ``.git``; None when missing, a link, a pipe, too large or not UTF-8."""
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None
        with open(path, "rb") as handle:
            data = handle.read(limit + 1)
        return data.decode("utf-8") if len(data) <= limit else None
    except (OSError, UnicodeDecodeError):
        return None


def _git_dir(path: str) -> Optional[str]:
    """``path``/.git when it is a real folder: a link or a ``gitdir:`` file would lead to another repository."""
    git = os.path.join(path, ".git")
    return git if os.path.isdir(git) and not os.path.islink(git) else None


def _config_value(raw: Optional[str]) -> str:
    if raw is None:
        return "true"
    text = raw.strip(" \t")
    out = []  # type: List[str]
    gap, quoted, i = "", False, 0
    while i < len(text):
        char = text[i]
        if char == "\\":
            if text[i + 1:i + 2] not in _ESCAPES:
                raise ValueError("has a value git would not write")
            out.append(gap + _ESCAPES[text[i + 1]])
            gap, i = "", i + 2
            continue
        if char == '"':
            quoted = not quoted
        elif not quoted and char in "#;":
            break
        elif not quoted and char in " \t":
            gap += char
        else:
            out.append(gap + char)
            gap = ""
        i += 1
    if quoted:
        raise ValueError("has an unterminated quote")
    return "".join(out)


def parse_config(text: str) -> List[Tuple[str, str, str, str]]:
    """(section, subsection, key, value) of every setting; ValueError for anything git does not write itself."""
    if "\0" in text:
        raise ValueError("holds a NUL byte")
    out = []  # type: List[Tuple[str, str, str, str]]
    section, subsection = "", ""
    for number, line in enumerate(text.lstrip("\ufeff").split("\n"), 1):  # git breaks lines at "\n" only
        line = line[:-1] if line.endswith("\r") else line
        if line.endswith("\\"):
            raise ValueError("continues line %d with a backslash" % number)
        if _BLANK_RE.match(line):
            continue
        header = _SECTION_RE.match(line)
        if header:
            section, quoted_name = header.group(1).lower(), header.group(2)
            if quoted_name is None:
                section, _, subsection = section.partition(".")
            else:
                subsection = re.sub(r"\\(.)", r"\1", quoted_name)
            continue
        variable = _VARIABLE_RE.match(line)
        if not variable or not section:
            raise ValueError("has a line git does not write (line %d)" % number)
        out.append((section, subsection, variable.group(1).lower(), _config_value(variable.group(2))))
    return out


def _config_settings(git: str, name: str) -> List[Tuple[str, str, str, str]]:
    path = os.path.join(git, name)
    if not os.path.lexists(path):
        return []
    text = _read_git_file(path, 1 << 16)
    if text is None:
        raise ValueError("is not a small text file")
    return parse_config(text)


def checkout_problem(path: str) -> Optional[str]:
    """Why git must not be run inside the checkout at ``path``, else None (what sync itself creates)."""
    git = _git_dir(path)
    if git is None:
        return ".git is not a folder"
    for name in ("commondir", "gitdir"):
        if os.path.lexists(os.path.join(git, name)):
            return ".git/%s points git somewhere else" % name
    count = 0
    for folder, folders, files in os.walk(git):
        if folder == git and "hooks" in folders:
            folders.remove("hooks")  # never run: core.hooksPath
        count += len(folders) + len(files)
        if count > 100000:
            return ".git holds too many files to check"
        for name in folders + files:
            if os.path.islink(os.path.join(folder, name)):
                return "%s is a link" % os.path.relpath(os.path.join(folder, name), path)
    head = _read_git_file(os.path.join(git, "HEAD"))
    if head is None or not all(os.path.isdir(os.path.join(git, name)) for name in ("objects", "refs")):
        return ".git is incomplete"  # git would then take the folder itself, or a parent, for the repository
    urls = 0
    for name in ("config", "config.worktree"):
        try:
            settings = _config_settings(git, name)
        except ValueError as exc:
            return ".git/%s %s" % (name, exc)
        for section, subsection, key, _ in settings:
            wanted = subsection == "origin" if section == "remote" else bool(subsection) == (section == "branch")
            if key not in _WRITTEN_BY_SYNC.get(section, ()) or not wanted:
                dotted = ".".join(part for part in (section, subsection, key) if part)
                return ".git/%s sets %s, which sync does not write" % (name, dotted[:80])
            urls += (section, key) == ("remote", "url")
    return ".git/config has more than one remote URL" if urls > 1 else None


def run_git(args: Sequence[str], cwd: Optional[str] = None, timeout: Optional[int] = None, check: bool = True,
            allow_local: bool = False, isolated: Optional[Dict[str, str]] = None) -> "subprocess.CompletedProcess[str]":
    """Run ``git`` with safe defaults. Raises GitError on failure when ``check`` is true, and always when interrupted.

    A ``cwd`` that is a checkout must pass :func:`checkout_problem`; git is then pointed at exactly that repository.
    ``isolated`` adds environment variables that keep git away from every checkout's and the user's settings.
    """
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
    if isolated is not None:
        for name in ("GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_ATTR_SOURCE"):
            env.pop(name, None)
        env.update(isolated)
    elif cwd and os.path.lexists(os.path.join(cwd, ".git")):
        problem = checkout_problem(cwd)
        if problem:
            raise GitError("git is not run in %s: %s" % (cwd, problem), 2, "", "policy")
        env.update({"GIT_DIR": os.path.join(os.path.abspath(cwd), ".git"), "GIT_WORK_TREE": os.path.abspath(cwd)})
    try:
        # Files, not pipes: a transport helper git started (git-remote-https) outlives a stopped or timed-out git with
        # its output still open, and reading a pipe would wait for the helper.
        with tempfile.TemporaryFile() as out_file, tempfile.TemporaryFile() as err_file:
            with _RUNNING_LOCK:  # either cancel() sees this process or this sees CANCELLED
                if CANCELLED.is_set():
                    raise _interrupted()
                child = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=out_file, stderr=err_file)
                _RUNNING.add(child)
            try:
                with child:
                    try:
                        child.wait(timeout=timeout or DEFAULT_TIMEOUT)
                    except BaseException:
                        child.kill()
                        raise
            finally:
                with _RUNNING_LOCK:
                    _RUNNING.discard(child)
            out, err = _written(out_file), _written(err_file)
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
    """The commit checked out at ``path``, read from ``.git`` without starting git."""
    git = _git_dir(path)
    if git is None:
        return None
    value = (_read_git_file(os.path.join(git, "HEAD")) or "").strip()
    if value.startswith("ref:"):
        ref = value[4:].strip()
        if not ref.startswith("refs/") or ref_problem(ref):
            return None
        value = (_read_git_file(os.path.join(git, *ref.split("/"))) or "").strip()
        if not value:
            packed = (_read_git_file(os.path.join(git, "packed-refs"), 16 << 20) or "").split("\n")
            value = next((line.split(" ")[0] for line in packed if line.partition(" ")[2] == ref), "")
    return value if is_commit_id(value) else None


checked_out_commit = head_commit


def remote_url(path: str) -> Optional[str]:
    git = _git_dir(path)
    if git is None:
        return None
    try:
        settings = _config_settings(git, "config")
    except ValueError:
        return None
    urls = [value for section, subsection, key, value in settings if (section, subsection, key) == ("remote", "origin", "url")]
    return (urls[-1].strip() or None) if urls else None


def tracked_changes(path: str) -> List[str]:
    """Modified/deleted/staged tracked files (untracked files are never a problem for sync).

    ``git status`` in the checkout would run the filters and monitors its settings name, so git gets a repository
    made here instead: the checkout's objects, a copy of its index and settings of our own. Submodules are not
    entered and the checkout's index is not rewritten.
    """
    git, head = _git_dir(path), head_commit(path)
    if git is None or head is None:
        raise GitError("cannot read the checked-out commit of %s" % path, 128, "", "git_error")
    index, objects = os.path.join(git, "index"), os.path.join(git, "objects")
    if os.path.islink(index) or not os.path.isfile(index) or os.path.islink(objects):
        raise GitError("cannot read the index of %s" % path, 128, "", "git_error")
    try:
        theirs = {key: value for section, _, key, value in _config_settings(git, "config") if section == "core"}
    except ValueError:
        theirs = {}
    core = ["repositoryformatversion = %d" % (len(head) == 64), "bare = false", "autocrlf = false", "eol = lf"]
    core += ["%s = %s" % (key, theirs[key]) for key in ("filemode", "symlinks", "ignorecase", "precomposeunicode")
             if theirs.get(key) in ("true", "false")]  # what the file system holding the checkout can do
    config = "[core]\n" + "".join("\t%s\n" % line for line in core)
    if len(head) == 64:
        config += "[extensions]\n\tobjectformat = sha256\n"
    with tempfile.TemporaryDirectory(prefix="ds-status-") as tmp:
        ours = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(ours, "refs"))
        for name, text in (("HEAD", head + "\n"), ("config", config)):
            with open(os.path.join(ours, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        shutil.copy2(index, os.path.join(ours, "index"))  # keeping its time: git trusts file times relative to it
        shallow = os.path.join(git, "shallow")
        if os.path.isfile(shallow) and not os.path.islink(shallow):
            shutil.copy(shallow, os.path.join(ours, "shallow"))
        isolated = {
            "GIT_DIR": ours, "GIT_WORK_TREE": os.path.abspath(path), "GIT_OBJECT_DIRECTORY": os.path.abspath(objects),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1",
            "HOME": tmp, "XDG_CONFIG_HOME": tmp,  # git before 2.32 has no GIT_CONFIG_GLOBAL
        }
        out = run_git(["status", "--porcelain", "--untracked-files=no", "--ignore-submodules=all", "--no-renames"],
                      cwd=tmp, timeout=300, isolated=isolated).stdout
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
