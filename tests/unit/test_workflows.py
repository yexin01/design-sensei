"""The shell step of the weekly drift workflow, run against a stand-in for the command line."""

import os
import re
import shutil
import subprocess
import textwrap
import unittest

from tests import helpers

import sync_sources as ss

WORKFLOW = helpers.ROOT / ".github" / "workflows" / "drift.yml"
BASH = shutil.which("bash")


def report(*upstreams):
    """The real report for sources in these states, so a reworded report breaks the workflow's test, not the workflow."""
    return ss.drift_summary([{"id": "source-%d" % i, "method": "git_shallow", "upstream": state, "compare_url": None, "pinned": "a" * 40,
                              "commit": None, "upstream_commit": "b" * 40} for i, state in enumerate(upstreams)])


@unittest.skipUnless(BASH and os.name != "nt", "needs bash")
class DriftStepTests(helpers.TempDirTest):
    def step(self, code, text):
        """(exit code, state) of the step when the command prints ``text`` and exits with ``code``."""
        block = re.search(r"id: report\n.*?run: \|\n(.*?)\n\n", WORKFLOW.read_text(encoding="utf-8"), re.S)
        script = textwrap.dedent(block.group(1))
        cli = self.tmp / "bin" / "design-sensei"
        cli.parent.mkdir(exist_ok=True)
        (self.tmp / "printed").write_text(text, encoding="utf-8")
        cli.write_text("#!/bin/sh\ncat printed\nexit %d\n" % code, encoding="utf-8")
        cli.chmod(0o755)
        output = self.tmp / "output"
        output.write_text("", encoding="utf-8")
        env = dict(os.environ, RUNNER_TEMP=str(self.tmp), GITHUB_STEP_SUMMARY=str(self.tmp / "summary"), GITHUB_OUTPUT=str(output))
        run = subprocess.run([BASH, "-eo", "pipefail", "-c", script], cwd=str(self.tmp), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        state = re.search(r"^state=(.*)$", output.read_text(encoding="utf-8"), re.M)
        return run.returncode, state.group(1) if state else None

    def test_only_a_report_that_names_drift_opens_an_issue(self):
        for code, text, expected in (
                (0, report("same_as_pin"), (0, "current")),
                (1, report("same_as_pin", "ahead_of_pin"), (0, "drift")),
                (1, report("same_as_pin", "branch_missing"), (0, "drift")),
                (3, report("same_as_pin", "unreachable"), (0, "unknown")),
                (4, report("unreachable"), (0, "unknown")),
                (1, "", (1, None)),  # a catalog that cannot be read
                (1, report("same_as_pin"), (1, None)),  # a download in an unusable state
                (2, "", (2, None))):
            with self.subTest(code=code, text=text):
                self.assertEqual(self.step(code, text), expected)


if __name__ == "__main__":
    unittest.main()
