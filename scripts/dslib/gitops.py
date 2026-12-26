"""Thin, defensive wrappers around the ``git`` command line.

Safety properties relied on by the sync tool:
  * never prompts for credentials (``GIT_TERMINAL_PROMPT=0``)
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

import contextlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import unicodedata
from typing import Callable, Dict, Iterator, List, Optional, Sequence, Tuple, TypeVar

T = TypeVar("T")

_timeout = os.environ.get("DESIGN_SENSEI_GIT_TIMEOUT", "").strip()
DEFAULT_TIMEOUT = int(_timeout) if _timeout.isdigit() and int(_timeout) > 0 else 900

_COMMIT_RE = re.compile(r"^[0-9a-f]{40}\Z")
# A conservative reading of `git check-ref-format`; a leading "-" would be an option.
_BAD_REF_RE = re.compile(r"^-|\.\.|@\{|[\x00-\x20\x7f~^:?*\[\\]")
_BAD_URL_RE = re.compile(r"[\x00-\x20\x7f]")
_PROTOCOLS = ("https", "ssh")
_SAFE_CONFIG = (
    "core.hooksPath=/dev/null", "core.fsmonitor=false", "advice.detachedHead=false", "gc.auto=0", "maintenance.auto=false",
    "protocol.version=2",  # with it every server hands out a commit by its hash; git before 2.26 has to be told
    "submodule.recurse=false", "fetch.recurseSubmodules=false", "protocol.ext.allow=never",
    # preferences of the user that would give a download another content or layout than everybody else's
    "core.attributesFile=/dev/null", "core.sharedRepository=false", "core.splitIndex=false", "core.quotePath=false",
    "core.ignoreStat=false",
)
# Variables that would point git at another repository than the one it was given.
_REPOSITORY_ENV = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",
)

# "The requested URL returned error: 403": says more than the "unable to access" in front of it
_HTTP_ERROR_RE = re.compile(r"returned error: (\d{3})")
_HTTP_KINDS = {"401": "auth", "403": "auth", "407": "auth", "404": "not_found", "410": "not_found", "451": "not_found"}
_TRANSIENT_MARKERS = (
    "unable to access <url>",  # what git says in front of everything curl reports; of a file it says the same with a path
    "rpc failed",  # the same once the transfer has begun
    "could not resolve host",
    "connection reset",
    "connection refused",
    "timed out",
    "early eof",
    "the remote end hung up",
    "unexpected disconnect",
    "temporary failure",
    "network is unreachable",
    "failed to connect",
)
_NOT_FOUND_MARKERS = ("repository not found", "not found", "does not appear to be a git repository", "could not read from remote", "not our ref")
_URL_RE = re.compile(r"'[a-z][a-z+.-]{1,15}://[^']*'|\b[a-z][a-z+.-]{1,15}://\S+")
_QUOTED_RE = re.compile(r"'[^'\s]+'")
_AUTH_MARKERS = ("authentication failed", "terminal prompts disabled", "permission denied (", "could not read username")


# Set once work is interrupted: no further git command may start (after Ctrl-C has killed the running
# ones, a fallback fetch would otherwise start a new download).
CANCELLED = threading.Event()
_RUNNING = set()  # type: set  # git processes under way, so that cancel() can stop the ones no signal reached
_RUNNING_LOCK = threading.RLock()
# git ended by SIGINT or SIGTERM (negative on POSIX, 128+n through a shell wrapper, STATUS_CONTROL_C_EXIT on Windows)
_INTERRUPTED_CODES = frozenset([-2, -15, 130, 143, 0xC000013A])


def _written(stream, errors: str = "surrogateescape") -> str:
    """What git wrote to ``stream``: UTF-8 whatever the platform's locale. A file name can hold any byte, line ends
    included, and two that differ must not read the same: a byte that is no UTF-8 becomes a surrogate of its own."""
    stream.seek(0)
    return stream.read().decode("utf-8", errors)


def file_name(path: str) -> str:
    """A path from the file system as git writes it, see :func:`_written`."""
    return os.fsencode(path).decode("utf-8", "surrogateescape").replace(os.sep, "/")


def stop_if_cancelled() -> None:
    """For a worker that is waiting: raise the "interrupted" error once Ctrl-C has happened."""
    if CANCELLED.is_set():
        raise _interrupted()


def cancel() -> None:
    """Start no further git command and stop the running ones."""
    CANCELLED.set()
    _end_running(subprocess.Popen.terminate)


def kill_running() -> None:
    """Kill the git processes that cancel() could only ask to stop. Safe to call from a signal handler."""
    _end_running(subprocess.Popen.kill)


def _end_running(how: "Callable[[subprocess.Popen[bytes]], None]") -> None:
    with _RUNNING_LOCK:
        for proc in _RUNNING:
            with contextlib.suppress(OSError):  # already gone
                how(proc)


def _stop(child: "subprocess.Popen[bytes]") -> None:
    """End one git process: asked first, so that it can remove its lock files, then killed."""
    child.terminate()
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()


def _interrupted() -> "GitError":
    return GitError("interrupted", 130, "", "interrupted")


class GitError(RuntimeError):
    def __init__(self, message: str, returncode: int = 1, stderr: str = "", kind: str = "git_error"):
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr
        # network | certificate | not_found | auth | timeout | disk | git_error | missing_git | policy | interrupted
        self.kind = kind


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
    # what a message is about can have any name: "tls-demo not found" is no trouble with TLS
    low = _QUOTED_RE.sub("<name>", _URL_RE.sub("<url>", stderr.lower()))
    if "no space left on device" in low:
        return "disk"
    if "certificate" in low:  # trying again will not change it
        return "certificate"
    status = _HTTP_ERROR_RE.search(low)
    if status and status.group(1)[0] == "4" and status.group(1) not in ("408", "429"):
        return _HTTP_KINDS.get(status.group(1), "git_error")
    if any(m in low for m in _AUTH_MARKERS):
        return "auth"
    if any(m in low for m in _TRANSIENT_MARKERS):
        return "network"
    if any(m in low for m in _NOT_FOUND_MARKERS):
        return "not_found"
    return "git_error"


def _reason(stderr: str) -> str:
    """The line in which git says what went wrong. The last one is often advice ("and the repository exists.")."""
    lines = stderr.splitlines()
    return next((line.partition(": ")[2] for line in lines if line.startswith(("fatal: ", "error: "))), lines[-1] if lines else "")


def is_commit_id(value: str) -> bool:
    """A full commit id."""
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
        "GIT_ASKPASS": "true",
        "GCM_INTERACTIVE": "never",
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_DEFAULT_HASH": "sha1",  # the upstreams' format, whatever this user or a later git prefers for new repositories
        "GIT_DEFAULT_REF_FORMAT": "files",
        "LC_ALL": "C",
    })
    return env


# ---------------------------------------------------------------------------
# what may be said about a checkout without starting git in it
# ---------------------------------------------------------------------------

NO_GIT_FOLDER = ".git is not a folder"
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


def core_settings(path: str) -> Dict[str, str]:
    """The ``core`` settings of the checkout at ``path``; none when its configuration is not one that git writes itself."""
    try:
        return {key: value for section, _, key, value in _config_settings(os.path.join(path, ".git"), "config") if section == "core"}
    except ValueError:
        return {}


def checkout_problem(path: str) -> Optional[str]:
    """Why git must not be run inside the checkout at ``path``, else None (what sync itself creates)."""
    git = _git_dir(path)
    if git is None:
        return NO_GIT_FOLDER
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


def run_git(args: Sequence[str], cwd: Optional[str] = None, timeout: Optional[int] = None, allow_local: bool = False,
            isolated: Optional[Dict[str, str]] = None, stdin: str = "") -> "subprocess.CompletedProcess[str]":
    """Run ``git`` with safe defaults. Raises GitError when it fails or is interrupted.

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
        with tempfile.TemporaryFile() as in_file, tempfile.TemporaryFile() as out_file, tempfile.TemporaryFile() as err_file:
            in_file.write(stdin.encode("utf-8"))
            in_file.seek(0)
            with _RUNNING_LOCK:  # either cancel() sees this process or this sees CANCELLED
                if CANCELLED.is_set():
                    raise _interrupted()
                child = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=in_file, stdout=out_file, stderr=err_file)
                _RUNNING.add(child)
            try:
                with child:
                    try:
                        child.wait(timeout=timeout or DEFAULT_TIMEOUT)
                    except BaseException:
                        _stop(child)
                        raise
            finally:
                with _RUNNING_LOCK:
                    _RUNNING.discard(child)
            out, err = _written(out_file), "\n".join(_written(err_file, "replace").splitlines())
    except subprocess.TimeoutExpired as exc:
        raise GitError("git %s timed out after %ss" % (args[0], exc.timeout), 124, "", "timeout") from exc
    except OSError as exc:
        raise GitError("could not run git: %s" % exc, 127, "", "missing_git") from exc
    proc = subprocess.CompletedProcess(cmd, child.returncode, out, err)
    if proc.returncode in _INTERRUPTED_CODES or (proc.returncode != 0 and CANCELLED.is_set()):
        cancel()
        raise _interrupted()
    if proc.returncode != 0:
        stderr = err.strip()
        raise GitError("git %s failed: %s" % (args[0], _reason(stderr) or "exit %d" % proc.returncode), proc.returncode, stderr, classify_error(stderr))
    return proc


def with_retries(fn: Callable[[], T], attempts: int = 3, base_delay: float = 1.5, sleep: Callable[[float], None] = time.sleep) -> T:
    """Retry ``fn`` on transient network ``GitError`` values with exponential back-off."""
    for attempt in range(attempts - 1):
        try:
            return fn()
        except GitError as exc:
            if exc.kind not in ("network", "timeout"):
                raise
        sleep(base_delay * (2 ** attempt))
    return fn()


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
            sha = line.partition("\t")[0]
            if is_commit_id(sha):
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


@contextlib.contextmanager
def _beside(path: str, commit: str) -> Iterator[Callable[[Sequence[str]], str]]:
    """Run git on the checkout at ``path`` without its settings: yields a function that runs one command.

    ``git status`` in the checkout would run the filters and monitors its settings name, and could fetch what a partial
    clone lacks. So git gets a repository made here, with ``commit`` checked out: the checkout's objects and files, and
    settings and an index of our own. Submodules are not entered and nothing in the checkout is written.
    """
    git = _git_dir(path)
    objects = os.path.join(git or "", "objects")
    if git is None or os.path.islink(objects):
        raise GitError("cannot read the objects of %s" % path, 128, "", "git_error")
    theirs = core_settings(path)
    # Sync turns the conversion of line ends off in every checkout it makes; those of version 0.1.0 followed the user's
    # settings. "input" sees no difference between a line end and its converted form.
    core = ["repositoryformatversion = 0", "bare = false", "eol = lf",
            "autocrlf = %s" % ("false" if theirs.get("autocrlf") == "false" else "input")]
    core += ["%s = %s" % (key, theirs[key]) for key in ("filemode", "symlinks", "ignorecase", "precomposeunicode")
             if theirs.get(key) in ("true", "false")]  # what the file system holding the checkout can do
    with tempfile.TemporaryDirectory(prefix="ds-status-") as tmp:
        ours = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(ours, "refs"))
        os.mkdir(os.path.join(ours, "info"))
        attributes = _read_git_file(os.path.join(git, "info", "attributes")) or ""  # how its files were written; no program runs for them here
        for name, text in (("HEAD", commit + "\n"), ("config", "[core]\n" + "".join("\t%s\n" % line for line in core)),
                           (os.path.join("info", "attributes"), attributes)):
            with open(os.path.join(ours, name), "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
        for name in os.listdir(git):  # an index can be split over more than one file
            source = os.path.join(git, name)
            if (name in ("index", "shallow") or name.startswith("sharedindex.")) and os.path.isfile(source) and not os.path.islink(source):
                shutil.copy2(source, os.path.join(ours, name))  # keeping its time: git trusts file times relative to it
        isolated = {
            "GIT_DIR": ours, "GIT_WORK_TREE": os.path.abspath(path), "GIT_OBJECT_DIRECTORY": os.path.abspath(objects),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "HOME": tmp, "XDG_CONFIG_HOME": tmp,  # git before 2.32 has no GIT_CONFIG_GLOBAL
        }

        def run(args: Sequence[str]) -> str:
            try:
                return run_git(args, cwd=tmp, timeout=300, isolated=isolated).stdout
            except GitError as exc:  # name the checkout's file, not our copy of it
                raise GitError(str(exc).replace(ours, git), exc.returncode, exc.stderr, exc.kind) from exc

        yield run


def _status(path: str, *options: str) -> List[Tuple[str, str]]:
    """(two-letter state, name) of what ``git status`` lists."""
    git, head = _git_dir(path), head_commit(path)
    if git is None or head is None:
        raise GitError("cannot read the checked-out commit of %s" % path, 128, "", "git_error")
    index = os.path.join(git, "index")
    if os.path.islink(index) or not os.path.isfile(index):
        raise GitError("cannot read the index of %s" % path, 128, "", "git_error")
    with _beside(path, head) as run:
        listed = run(("status", "--porcelain", "-z", "--ignore-submodules=all", "--no-renames") + options)
    return [(entry[:2], entry[3:]) for entry in listed.split("\0") if entry]


def tracked_changes(path: str) -> List[str]:
    """Modified, deleted and staged tracked files."""
    return [name for _, name in _status(path, "--untracked-files=no")]


# What systems and Python leave behind in folders that somebody only looked into.
_TRACES = (".DS_Store", "Thumbs.db", "desktop.ini")
# What git keeps in .git for a download made by sync and for somebody who only looks at it. Anything else there is part
# of work that was done in it: linked worktrees, submodules, a rebase that is under way, files of other programs.
_KEPT_BY_GIT_RE = re.compile(
    r"(?:HEAD|FETCH_HEAD|ORIG_HEAD|config(?:\.worktree)?|description|branches|hooks|index|info|logs|objects|packed-refs|refs"
    r"|shallow|gc\.log|COMMIT_EDITMSG|sharedindex\..*|fsmonitor--daemon.*)\Z", re.DOTALL)


def _files_other_than(path: str, upstreams: Sequence[str]) -> List[str]:
    """What is in the folder and not among the files ``upstreams``; a folder with none of these in it is one name, and
    ``.git`` is left out. A folder that cannot be listed is named too: nobody can say what is in it."""
    core = core_settings(path)

    def comparable(name: str) -> str:  # where the file system takes two spellings for one name, git may know the other
        if core.get("precomposeunicode") == "true":
            name = unicodedata.normalize("NFC", name)
        return name.lower() if core.get("ignorecase") == "true" else name

    known = {comparable(name) for name in upstreams}
    folders = {name[:at] for name in known for at, char in enumerate(name) if char == "/"}
    found = {}  # type: Dict[str, None]  # each name once, in order

    def look_at(full: str) -> None:
        name = file_name(os.path.relpath(full, path))
        if comparable(name) not in known:
            parts, keys = name.split("/"), comparable(name).split("/")
            depth = next((n for n in range(1, len(keys)) if "/".join(keys[:n]) not in folders), 0)
            found["/".join(parts[:depth]) + "/" if depth else name] = None

    for folder, inner, files in os.walk(path, onerror=lambda exc: look_at(str(exc.filename))):
        if folder == path and ".git" in inner:
            inner.remove(".git")
        compiled = os.path.basename(folder) == "__pycache__"
        for name in files + [name for name in inner if os.path.islink(os.path.join(folder, name))]:
            if name not in _TRACES and not (compiled and name.endswith(".pyc")):
                look_at(os.path.join(folder, name))
    return list(found)


def additions(path: str) -> List[str]:
    """What the checkout holds that a new download would not: changed files, files that are not upstream's (ignored ones
    included), commits, branches, tags, stashes, hooks, and whatever else in ``.git`` neither sync nor looking makes.

    Upstream's is only what the index and the disk agree on: what git itself overlooks counts as the user's. For a
    checkout without a :func:`checkout_problem`; GitError or OSError when it cannot be read.
    """
    git, head = os.path.join(path, ".git"), head_commit(path) or ""
    found = [name for state, name in _status(path, "--untracked-files=no") if state not in (" D", "D ")]
    with _beside(path, head) as run:  # "H 100644 <hash> 0<tab>name"
        entries = [entry.partition("\t") for entry in run(("ls-files", "-z", "-s", "-v")).split("\0") if entry]
    # A small letter: git was told to assume that the file is unchanged. "S": it belongs to a folder that was not asked
    # for. 160000: a submodule, of which a download has an empty folder.
    found += [name for details, _, name in entries if details[0].islower()]
    found += _files_other_than(path, [name for details, _, name in entries if details[0] in "Hh" and details[2:8] != "160000"])
    log = os.path.join(git, "logs", "HEAD")
    moves = []  # type: List[bytes]
    if os.path.isfile(log):
        with open(log, "rb") as handle:
            moves = [line.partition(b"\t")[2] for line in handle if line.strip()]
    fetched = [_read_git_file(os.path.join(git, name)) or "" for name in ("shallow", "FETCH_HEAD")]
    # sync moves HEAD by checkouts only, and to a commit that it has fetched
    if not all(move.startswith((b"checkout:", b"clone:")) for move in moves) or not any(head in text for text in fetched):
        found.append("commits")
    hooks = os.path.join(git, "hooks")
    found += ["hooks"] if os.path.isdir(hooks) and not all(name.endswith(".sample") for name in os.listdir(hooks)) else []
    found += [".git/" + name for name in sorted(os.listdir(git)) if not _KEPT_BY_GIT_RE.match(name) and name not in _TRACES]
    refs = run_git(["for-each-ref", "--format=%(refname)"], cwd=path, timeout=60).stdout.splitlines()
    return found + [ref for ref in refs if not ref.startswith("refs/remotes/")]


def linked_worktrees(path: str) -> List[str]:
    """The folders that ``git worktree add`` made from the checkout at ``path``, as far as they still exist: they need it
    to stay what and where it is."""
    entries = os.path.join(path, ".git", "worktrees")
    found = []  # type: List[str]
    for name in sorted(os.listdir(entries)) if os.path.isdir(entries) else []:
        link = (_read_git_file(os.path.join(entries, name, "gitdir")) or "").strip()  # to the ".git" file in that folder
        if link and os.path.lexists(os.path.join(entries, name, link)):
            found.append(os.path.dirname(link))
    return found


def sparse_list(path: str) -> List[str]:
    """The folders a sparse checkout is limited to, read from ``.git`` without starting git; empty for a full one."""
    git = _git_dir(path)
    try:
        settings = [setting for name in ("config", "config.worktree") for setting in _config_settings(git, name)] if git else []
    except ValueError:
        settings = []
    if git is None or [value for section, _, key, value in settings if (section, key) == ("core", "sparsecheckout")][-1:] != ["true"]:
        return []
    # The "cone" patterns of `git help sparse-checkout`: "/a/" is the folder a, "!/a/*/" takes the folders in it out again.
    named, shallow = set(), set()
    for line in (_read_git_file(os.path.join(git, "info", "sparse-checkout")) or "").splitlines():
        if line.startswith("!/") and line.endswith("/*/"):
            shallow.add(line[2:-3])
        elif line.startswith("/") and line.endswith("/"):
            named.add(line[1:-1])
    return sorted(re.sub(r"\\(.)", r"\1", name) for name in named - shallow) or ["."]  # limited to the files of the top folder


def normalize_url(url: str) -> str:
    """Compare-friendly form of a git URL (case-insensitive host/path, no .git, no trailing slash)."""
    u = url.strip().lower().rstrip("/")
    if u.endswith(".git"):
        u = u[:-4]
    return u.rstrip("/")
