"""Advisory file locks and replace-in-one-step writes, so concurrent runs share one library safely."""

from __future__ import annotations

import contextlib
import errno
import os
import sys
import threading
import time
from pathlib import Path
from typing import IO, Callable, Iterator, Optional

_BUSY = (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK)


def _try_lock(handle: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle: IO[bytes]) -> None:
    if sys.platform == "win32":  # elsewhere closing the file releases the lock at once
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


@contextlib.contextmanager
def locked(path: Path, check: Optional[Callable[[], None]] = None) -> Iterator[bool]:
    """Hold the lock file at ``path`` while the block runs; other processes and threads wait.

    The system releases the lock when its holder dies, so none is ever left behind. ``check`` runs
    while waiting and may raise to give up. A file system without locking is used unlocked: the value
    is then False.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "a+b") as handle:
        held = False
        while not held:
            try:
                _try_lock(handle)
                held = True
            except OSError as exc:
                if exc.errno not in _BUSY:
                    break
                if check is not None:
                    check()
                time.sleep(0.05)
        try:
            yield held
        finally:
            if held:
                _unlock(handle)


def patiently(rename: Callable[[], None]) -> None:
    """Run ``rename``, again for up to 2.5 seconds while it is not permitted: on Windows a reader, the search index or a
    virus scanner can have a file open for a moment."""
    for _ in range(49):
        try:
            return rename()
        except PermissionError:
            time.sleep(0.05)
    return rename()


def replace_text(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` in one step; the temporary file is this writer's own."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("%s.%d.%d.tmp" % (path.name, os.getpid(), threading.get_ident()))
    try:
        tmp.write_text(text, encoding="utf-8")
        patiently(lambda: os.replace(str(tmp), str(path)))
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink()
