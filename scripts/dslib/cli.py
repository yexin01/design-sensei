"""Small helpers shared by every command: global options, layout, output."""

from __future__ import annotations

import argparse
import codecs
import contextlib
import errno
import json
import os
import re
import sys
from typing import Any, Callable, List, Mapping, Optional, Sequence

from . import EXIT_BUG, EXIT_FAILURE, EXIT_USAGE
from .catalog import CatalogError
from .gitops import GitError
from .jsonschema_lite import SchemaError
from .paths import Layout, LayoutError, resolve_layout
from .yamlite import YamlError

DEBUG_ENV = "DESIGN_SENSEI_DEBUG"
# Failures with a message that already explains itself to the user.
_USER_ERRORS = (CatalogError, GitError, LayoutError, SchemaError, YamlError)
# Readable stand-ins for the punctuation Design Sensei prints, on terminals that cannot show it.
_FALLBACKS = {
    "\u00a0": " ", "\u00d7": "x", "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2022": "*", "\u2026": "...", "\u2192": "->", "\u2264": "<=", "\u2265": ">=",
}
_ENCODING_ERRORS = "design_sensei_replace"


def _replace_unencodable(error: UnicodeError) -> Any:
    chunk = error.object[error.start:error.end]  # type: ignore[attr-defined]
    return "".join(_FALLBACKS.get(ch, "?") for ch in chunk), error.end  # type: ignore[attr-defined]


codecs.register_error(_ENCODING_ERRORS, _replace_unencodable)


def configure_output() -> None:
    """Never let a character the terminal cannot encode (ASCII or cp1252 pipes) crash a command.

    Only the error handler changes, not the encoding. stderr already uses
    ``backslashreplace`` and is left alone.
    """
    reconfigure = getattr(sys.stdout, "reconfigure", None)  # absent on replaced streams (tests, IDEs)
    if reconfigure is not None and getattr(sys.stdout, "errors", None) != _ENCODING_ERRORS:
        try:
            reconfigure(errors=_ENCODING_ERRORS)
        except (OSError, ValueError):
            pass


# C0 (but tab and newline), DEL and C1: what starts a terminal escape sequence or overwrites a line. And the characters that
# turn the reading direction round, which can make a path or a licence line show something else than it says.
_BIDI = r"\u202a-\u202e\u2066-\u2069"
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f%s]" % _BIDI)
_UNESCAPED = re.compile(r"[\x7f-\x9f%s]" % _BIDI)  # of these, json escapes only C0


def _spelled_out(match: "re.Match[str]") -> str:
    code = ord(match.group())
    return "\\x%02x" % code if code < 256 else "\\u%04x" % code


def printable(text: str) -> str:
    """``text`` with control characters spelled out. Use it on anything that came from a project, a download or a
    configuration file before printing it."""
    return _CONTROL.sub(_spelled_out, text.replace("\r\n", "\n"))


def add_network_options(parser: argparse.ArgumentParser, offline_help: str) -> None:
    """--offline and --online, for :func:`dslib.config.offline_mode`."""
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true", help=offline_help)
    group.add_argument("--online", action="store_true", help="use the network even if the settings or DESIGN_SENSEI_OFFLINE say offline")


def add_global_options(parser: argparse.ArgumentParser) -> None:
    """Options accepted by every command (kept after the sub-command so they can be used anywhere)."""
    group = parser.add_argument_group("global options")
    group.add_argument("--home", metavar="DIR", default=None, help="library home holding sources/ and .state/ (default: see docs/installation.md)")
    group.add_argument("--debug", action="store_true", help="show the Python traceback when a command fails (also: %s=1)" % DEBUG_ENV)


def layout_from_args(args: argparse.Namespace) -> Layout:
    return resolve_layout(home=getattr(args, "home", None))


def print_json(data: Any) -> None:
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
    try:
        text.encode(getattr(sys.stdout, "encoding", None) or "utf-8")
    except (LookupError, UnicodeError):
        text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True)  # \uXXXX escapes lose nothing
    text = _UNESCAPED.sub(lambda m: "\\u%04x" % ord(m.group()), text)
    sys.stdout.write(text + "\n")


def eprint(*parts: Any) -> None:
    print(*(printable(str(part)) for part in parts), file=sys.stderr)


def fail(message: str, code: int = EXIT_FAILURE) -> int:
    eprint("error: %s" % message)
    return code


def debug_requested(args: Optional[argparse.Namespace] = None, env: Optional[Mapping[str, str]] = None) -> bool:
    env = os.environ if env is None else env
    return bool(getattr(args, "debug", False)) or env.get(DEBUG_ENV, "") not in ("", "0")


def _reader_gone(exc: OSError) -> bool:
    """``| head`` has seen enough and closed the pipe; Windows calls that an invalid argument."""
    return isinstance(exc, BrokenPipeError) or (os.name == "nt" and exc.errno == errno.EINVAL and exc.filename is None)


def _silence_stdout() -> None:
    """Let what is still printed, the interpreter's final flush included, go nowhere."""
    with contextlib.suppress(AttributeError, OSError, ValueError):
        nowhere = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nowhere, sys.stdout.fileno())
        os.close(nowhere)


def print_progress(text: str) -> None:
    """Print a line about work that is under way. The work goes on when nobody reads any more."""
    try:
        print(text, flush=True)
    except OSError as exc:
        if not _reader_gone(exc):
            raise
        _silence_stdout()


def guard(fn: Callable[[], int], debug: bool = False) -> int:
    """Run a command; every failure becomes a one-line message and an exit code (traceback with ``debug``)."""
    try:
        code = fn()
        sys.stdout.flush()  # surface a broken pipe here rather than at interpreter exit
        return code
    except KeyboardInterrupt:
        eprint("interrupted")
        return 130
    except OSError as exc:
        if _reader_gone(exc):
            _silence_stdout()
            return 141  # as a program that SIGPIPE ended, also when only the last words were lost: nobody has read the result
        if debug:
            raise
        return fail("%s: %s" % (exc.strerror or exc, exc.filename) if exc.filename else str(exc))
    except UnicodeDecodeError as exc:
        if debug:
            raise
        return fail("a file is not valid UTF-8 (%s at byte %d); run again with --debug to find it" % (exc.reason, exc.start))
    except Exception as exc:
        if debug:
            raise
        if isinstance(exc, _USER_ERRORS):
            return fail(str(exc))
        return fail("unexpected %s: %s (please report it; --debug shows the traceback)" % (type(exc).__name__, " ".join(str(exc).split())[:300]), EXIT_BUG)


def _argument_problem(args: argparse.Namespace) -> Optional[str]:
    """Directory options that would otherwise be ignored silently."""
    for name in ("home", "project"):
        if getattr(args, name, None) == "":
            return "--%s needs a directory, not an empty string" % name
    project = getattr(args, "project", None)
    if project is not None and not os.path.isdir(project):
        return "--project %s is not an existing directory" % project
    return None


def run_with_layout(args: argparse.Namespace, fn) -> int:
    """Resolve the layout and call ``fn(layout, args)``; bad options and failures become clean errors."""
    configure_output()

    def run() -> int:
        problem = _argument_problem(args)
        if problem:
            return fail(problem, EXIT_USAGE)
        layout = layout_from_args(args)
        broken_home = layout.home_problem()
        if broken_home and not getattr(args, "accepts_broken_home", False):  # doctor reports it itself
            return fail(broken_home, EXIT_USAGE)
        return fn(layout, args)

    return guard(run, debug_requested(args))


def _cell(value: Any) -> str:
    """Table cells often quote files and remotes nobody vetted."""
    return printable(str(value)).replace("\n", "\\n")


def table_row(cells: Sequence[Any], widths: Sequence[int]) -> str:
    return "  ".join(_cell(cell).ljust(width) for cell, width in zip(cells, widths)).rstrip()


def format_table(rows: Sequence[Sequence[str]], headers: Sequence[str] = ()) -> str:
    """Left-aligned fixed-width table (no colors, safe for logs)."""
    table = [[_cell(cell) for cell in r] for r in rows]
    if headers:
        table.insert(0, list(headers))
    if not table:
        return ""
    widths = [max(len(r[i]) for r in table) for i in range(len(table[0]))]
    lines = []
    for idx, row in enumerate(table):
        lines.append(table_row(row, widths))
        if headers and idx == 0:
            lines.append("  ".join("-" * w for w in widths).rstrip())
    return "\n".join(lines)


def short(sha: Any) -> str:
    return str(sha)[:7] if sha else "-"


def csv_list(value: str) -> List[str]:
    return [v.strip() for v in value.split(",") if v.strip()]
