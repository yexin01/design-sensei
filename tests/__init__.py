"""The test environment is sealed: no file outside the repository and temporary directories may affect a test.

Importing the package (which unittest does before any test module) gives the process and every
subprocess an empty home directory, ignores the machine's git configuration and drops the
variables that would point the toolkit or git somewhere else or change how Python writes.
"""

import atexit
import os
import shutil
import sys
import tempfile

_HOME = tempfile.mkdtemp(prefix="ds-test-home-")
atexit.register(shutil.rmtree, _HOME, ignore_errors=True)
# The repository may belong to another user (containers); that is the one setting the tests need.
with open(os.path.join(_HOME, ".gitconfig"), "w", encoding="utf-8") as _handle:
    _handle.write("[safe]\n\tdirectory = *\n")

if os.name != "nt":  # Playwright looks for its browsers below the home directory, except on Windows
    _CACHE = "~/Library/Caches" if sys.platform == "darwin" else os.environ.get("XDG_CACHE_HOME") or "~/.cache"
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.join(os.path.expanduser(_CACHE), "ms-playwright"))
os.environ["HOME"] = os.environ["USERPROFILE"] = _HOME
os.environ["XDG_CONFIG_HOME"] = os.path.join(_HOME, ".config")
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
for _name in [n for n in os.environ if n.upper().startswith("DESIGN_SENSEI_") and n != "DESIGN_SENSEI_NETWORK_TESTS"] + [
        "GIT_CONFIG_GLOBAL", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_ALLOW_PROTOCOL",
        "PYTHONUNBUFFERED", "PYTHONIOENCODING", "PYTHONUTF8"]:
    os.environ.pop(_name, None)
