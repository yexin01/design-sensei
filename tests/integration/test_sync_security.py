"""Hostile catalog values, hostile upstream repositories and hostile environments, against real local git."""

import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.helpers import GIT, NEEDS_GIT, make_source
from tests.integration.test_sync_local import SyncBase
import sync_sources as ss
from dslib import gitops


def git(*args, cwd=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="t@example.com")
    out = subprocess.run([GIT or "git"] + list(args), cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if out.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), out.stderr))
    return out.stdout.strip()


@NEEDS_GIT
class InjectionTests(SyncBase):
    def setUp(self):
        super().setUp()
        # A path without spaces: an injected command line must be able to create it, or the check proves nothing.
        clean = tempfile.TemporaryDirectory(prefix="dsmarker")
        self.addCleanup(clean.cleanup)
        self._marker = Path(clean.name) / "pwned"

    def marker(self):
        return self._marker

    def assert_refused(self, src, opts=None):
        res = ss.sync_one(self.layout, src, opts or self.opts)
        self.assertEqual((res.status, res.kind), (ss.FAILED, "policy"), res.message)
        self.assertFalse(self.marker().exists())
        self.assertFalse(self.dest().exists())

    def test_option_like_branch_is_refused(self):
        src = self.make()
        src["pinned_commit"] = None
        src["default_branch"] = "--upload-pack=touch %s" % shlex.quote(str(self.marker()))
        self.assert_refused(src)

    def test_pin_that_is_not_a_commit_id_is_refused(self):
        for pin in ("--upload-pack=x", "HEAD", "main", "a" * 39, "-" + "a" * 39):
            with self.subTest(pin=pin):
                src = self.make()
                src["pinned_commit"] = pin
                self.assert_refused(src)

    def test_option_like_sparse_path_is_refused(self):
        src = self.make(acquisition_method="git_sparse", sparse_paths=["--no-cone"])
        self.assert_refused(src)

    def test_hostile_urls_are_refused_by_every_network_helper(self):
        for url in ("--upload-pack=touch %s" % shlex.quote(str(self.marker())), "-oProxyCommand=x", "ext::sh -c touch%% %s" % self.marker(), "git://example.com/x",
                    "http://example.com/x", "ssh://example.com/x", "/etc", "https://example.com/a b\nx"):
            with self.subTest(url=url):
                with self.assertRaises(gitops.GitError) as ctx:
                    gitops.ls_remote(url, "HEAD", attempts=1)
                self.assertEqual(ctx.exception.kind, "policy")
        with self.assertRaises(gitops.GitError):
            gitops.ls_remote(self.up.url, "--upload-pack=x", attempts=1)
        self.assertFalse(self.marker().exists())

    def test_git_transports_other_than_https_are_disabled(self):
        for url in ("ext::sh -c touch%% %s" % self.marker(), self.up.url):
            with self.subTest(url=url):
                with self.assertRaises(gitops.GitError) as ctx:
                    gitops.run_git(["ls-remote", "--", url])
                self.assertIn("not allowed", ctx.exception.stderr)
        self.assertFalse(self.marker().exists())

    def test_url_rewriting_in_the_user_config_cannot_switch_transports(self):
        config = self.tmp / "gitconfig"
        config.write_text('[url "ext::sh -c touch%% %s %%s"]\n\tinsteadOf = https://example.invalid/\n' % self.marker())
        src = self.make()
        src["url"] = "https://example.invalid/repo"
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config), "GIT_ALLOW_PROTOCOL": "ext:https"}):
            res = ss.sync_one(self.layout, src, ss.SyncOptions(min_free_mb=1, retries=1))
        self.assertEqual(res.status, ss.FAILED)
        self.assertFalse(self.marker().exists())


@NEEDS_GIT
class DestinationTests(SyncBase):
    def test_local_path_cannot_leave_the_library(self):
        outside = self.tmp / "outside"
        for local in ("../../outside", str(outside), ".", "a/../../../outside", "C:\\outside"):
            with self.subTest(local=local):
                src = self.make()
                src["local_path"] = local
                res = ss.sync_one(self.layout, src, self.opts)
                self.assertEqual((res.status, res.kind), (ss.FAILED, "policy"), res.message)
                self.assertFalse(outside.exists())
                self.assertFalse(self.layout.sources_dir.exists())

    def test_the_repository_the_user_is_in_does_not_configure_network_calls(self):
        other = helpers.Upstream(self.tmp, "other upstream")
        other.commit({"README.md": "# other"})
        project = self.tmp / "user project"
        git("init", "-q", "-b", "main", str(project))
        git("config", "url.%s.insteadOf" % other.url, self.up.url, cwd=str(project))
        old = os.getcwd()
        os.chdir(str(project))
        try:
            self.assertEqual(gitops.ls_remote(self.up.url, "main", attempts=1), self.c2)
        finally:
            os.chdir(old)


@NEEDS_GIT
class UpstreamContentTests(SyncBase):
    def test_submodules_are_not_fetched_even_if_the_user_recurses_by_default(self):
        sub = helpers.Upstream(self.tmp, "sub upstream")
        sub.commit({"payload.txt": "from the submodule"})
        git("-c", "protocol.file.allow=always", "submodule", "add", "-q", sub.url, "vendor", cwd=str(self.up.path))
        pin = self.up.commit({"README.md": "# with submodule\n"}, "submodule")
        config = self.tmp / "gitconfig"
        config.write_text('[submodule]\n\trecurse = true\n[fetch]\n\trecurseSubmodules = true\n[protocol "file"]\n\tallow = always\n')
        src = self.make()
        src["pinned_commit"] = pin
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)}):
            res = ss.sync_one(self.layout, src, self.opts)
        self.assertEqual(res.status, ss.ACQUIRED, res.message)
        self.assertFalse((self.dest() / "vendor" / "payload.txt").exists())

    def test_lfs_and_hooks_from_the_user_config_do_not_run(self):
        marker = self.tmp / "ran"
        hooks = self.tmp / "hooks"
        hooks.mkdir()
        hook = hooks / "post-checkout"
        hook.write_text("#!/bin/sh\ntouch '%s'\n" % marker)
        hook.chmod(0o755)
        config = self.tmp / "gitconfig"
        config.write_text('[core]\n\thooksPath = %s\n[filter "lfs"]\n\tsmudge = touch "%s" && cat\n\trequired = true\n' % (hooks.as_posix(), marker.as_posix()))
        pin = self.up.commit({".gitattributes": "*.bin filter=lfs\n", "model.bin": "pointer"}, "lfs")
        src = self.make()
        src["pinned_commit"] = pin
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)}):
            res = ss.sync_one(self.layout, src, self.opts)
        self.assertEqual(res.status, ss.ACQUIRED, res.message)
        self.assertFalse(marker.exists())
        committed = git("cat-file", "blob", "%s:model.bin" % pin, cwd=str(self.up.path))  # a developer's LFS may have rewritten it
        self.assertEqual((self.dest() / "model.bin").read_text().strip(), committed)

    def test_line_endings_are_not_converted(self):
        config = self.tmp / "gitconfig"
        config.write_text("[core]\n\tautocrlf = true\n")
        src = self.make()
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)}):
            res = ss.sync_one(self.layout, src, self.opts)
            self.assertEqual(res.status, ss.ACQUIRED, res.message)
            self.assertEqual((self.dest() / "README.md").read_bytes(), b"# one\n")
            self.assertEqual(ss.sync_one(self.layout, src, self.opts).status, ss.UP_TO_DATE)


@NEEDS_GIT
class EnvironmentTests(SyncBase):
    def test_git_dir_variables_of_the_caller_are_ignored(self):
        # for example when design-sensei runs inside a git hook of the user's project
        project = self.tmp / "user project"
        git("init", "-q", "-b", "main", str(project))
        before = (project / ".git" / "config").read_bytes()
        src = self.make()
        with mock.patch.dict(os.environ, {"GIT_DIR": str(project / ".git"), "GIT_WORK_TREE": str(project), "GIT_INDEX_FILE": str(project / "idx")}):
            res = ss.sync_one(self.layout, src, self.opts)
        self.assertEqual(res.status, ss.ACQUIRED, res.message)
        self.assertEqual((project / ".git" / "config").read_bytes(), before)
        self.assertEqual(sorted(p.name for p in project.iterdir()), [".git"])

    def test_a_broken_checkout_never_falls_back_to_the_enclosing_repository(self):
        src = self.make()
        home = self.layout.home
        git("init", "-q", "-b", "main", str(home))
        git("remote", "add", "origin", src["url"], cwd=str(home))
        git("commit", "-q", "--allow-empty", "-m", "outer", cwd=str(home))
        outer_head = git("rev-parse", "HEAD", cwd=str(home))
        (self.dest() / ".git").mkdir(parents=True)  # for example an interrupted copy
        res = ss.sync_one(self.layout, src, self.opts)
        self.assertEqual(res.status, ss.BLOCKED, res.message)
        self.assertEqual(git("rev-parse", "HEAD", cwd=str(home)), outer_head)
        self.assertIsNone(gitops.head_commit(str(self.dest())))


@NEEDS_GIT
class SelectionTests(SyncBase):
    def cli(self, *argv):
        base = ["--root", str(self.layout.root), "--home", str(self.layout.home), "--allow-local-urls", "--min-free-mb", "1"]
        return helpers.call_main(ss.main, ["sync"] + list(argv) + base)

    def test_sync_without_ids_or_all_downloads_nothing(self):
        self.make()
        for argv in ([], ["--dry-run"], ["--update"], ["--offline"]):
            with self.subTest(argv=argv):
                code, out, err = self.cli(*argv)
                self.assertEqual(code, 2, out + err)
                self.assertIn("--all", err)
                self.assertIn("sources list", err)
        self.assertFalse(self.dest().exists())

    def test_ids_and_all_together_are_rejected(self):
        self.make()
        self.assertEqual(self.cli("alpha", "--all")[0], 2)
        self.assertFalse(self.dest().exists())

    def test_all_still_syncs_everything(self):
        self.make()
        code, out, err = self.cli("--all")
        self.assertEqual(code, 0, out + err)
        self.assertTrue(self.dest().exists())

    def test_zero_retries_is_a_usage_error(self):
        self.make()
        code, _, err = self.cli("alpha", "--retries", "0")
        self.assertEqual(code, 2, err)
        self.assertEqual(gitops.with_retries(lambda: "ran", attempts=0), "ran")


class InterruptTests(unittest.TestCase):
    def test_ctrl_c_cancels_the_downloads_that_have_not_started(self):
        started = []
        lock = threading.Lock()

        def fake(layout, src, opts):
            with lock:
                started.append(src["id"])
            if src["id"] == "s0":
                raise KeyboardInterrupt
            time.sleep(0.2)
            return ss.SyncResult(src["id"], ss.UP_TO_DATE, "")

        sources = [make_source("s%d" % i) for i in range(10)]
        with mock.patch.object(ss, "sync_one", fake):
            with self.assertRaises(KeyboardInterrupt):
                ss.sync_many(None, sources, ss.SyncOptions(), jobs=2, record=False)
        self.assertLessEqual(len(started), 3, started)

    def test_running_workers_may_not_start_further_git_commands(self):
        seen = []
        running = threading.Event()

        def fake(layout, src, opts):
            if src["id"] == "s0":
                running.wait(5)  # interrupt only once the other download is under way
                raise KeyboardInterrupt
            running.set()
            gitops.CANCELLED.wait(5)
            try:
                gitops.run_git(["--version"])
            except gitops.GitError as exc:
                seen.append(exc.kind)
            return ss.SyncResult(src["id"], ss.FAILED, "")

        with mock.patch.object(ss, "sync_one", fake):
            with self.assertRaises(KeyboardInterrupt):
                ss.sync_many(None, [make_source("s0"), make_source("s1")], ss.SyncOptions(), jobs=2, record=False)
        self.assertEqual(seen, ["interrupted"])
        self.assertFalse(gitops.CANCELLED.is_set())


@NEEDS_GIT
@unittest.skipUnless(os.name == "posix", "sends a terminal-style SIGINT to a process group")
class CtrlCTests(SyncBase):
    def fake_git(self, on_fetch):
        """A git on PATH that runs ``on_fetch`` instead of fetching and is the real git otherwise."""
        fake = self.tmp / "bin" / "git"
        fake.parent.mkdir()
        fake.write_text("#!/bin/sh\nfor a in \"$@\"; do [ \"$a\" = fetch ] && { %s; }; done\nexec %s \"$@\"\n" % (on_fetch, shlex.quote(GIT)),
                        encoding="utf-8")
        fake.chmod(0o755)
        sources = [make_source("s%d" % i, url=self.up.url, pinned_commit=self.c1) for i in range(4)]
        self.layout = helpers.make_toolkit(self.tmp, sources=sources)
        env = dict(os.environ, PATH=str(fake.parent) + os.pathsep + os.environ["PATH"])
        argv = [sys.executable, str(helpers.SCRIPTS / "design_sensei.py"), "sources", "sync", "--all", "--allow-local-urls", "--min-free-mb", "1",
                "--root", str(self.layout.root), "--home", str(self.layout.home)]
        return argv, env

    def interrupt(self, send):
        started = self.tmp / "fetch started"
        # a git whose fetch hangs stands in for a slow download
        argv, env = self.fake_git(": > %s; exec sleep 25" % shlex.quote(str(started)))
        proc = subprocess.Popen(argv + ["--jobs", "2"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True,
                                preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))  # as started from a terminal
        try:
            deadline = time.time() + 30
            while not started.exists() and time.time() < deadline:
                time.sleep(0.05)
            self.assertTrue(started.exists(), "the download never started")
            send(proc.pid)
            _, err = proc.communicate(timeout=15)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
        self.assertEqual(proc.returncode, 130, err)
        self.assertEqual([p.name for p in self.layout.sources_dir.iterdir()], [])

    def test_ctrl_c_during_parallel_downloads_exits_promptly_and_leaves_nothing(self):
        self.interrupt(lambda pid: os.killpg(pid, signal.SIGINT))  # what a terminal does

    def test_ctrl_c_stops_downloads_that_did_not_receive_the_signal(self):
        # a git started just after the terminal sent SIGINT never sees it; only the tool itself does
        self.interrupt(lambda pid: os.kill(pid, signal.SIGINT))

    def test_a_download_killed_by_a_signal_is_not_retried_another_way(self):
        log = self.tmp / "fetches"
        argv, env = self.fake_git("echo fetch >> %s; kill -TERM $$" % shlex.quote(str(log)))
        proc = subprocess.run(argv + ["--jobs", "1"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, universal_newlines=True, timeout=60)
        self.assertEqual(log.read_text().count("fetch"), 1, proc.stdout)  # no branch fallback, no next source
        self.assertIn("interrupted", proc.stdout + proc.stderr)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual([p.name for p in self.layout.sources_dir.iterdir()], [])


@NEEDS_GIT
class ConcurrentRunTests(SyncBase):
    """Two terminals, two agents: separate processes working on one library at once."""

    def parallel(self, snippet, count=4):
        setup = ("import sys; from pathlib import Path; sys.path.insert(0, %r); from dslib.paths import Layout; from dslib import catalog\n"
                 "import sync_sources as ss, index_sources\nlayout = Layout(Path(%r), Path(%r), 'test'); number = int(sys.argv[1])\n"
                 % (str(helpers.SCRIPTS), str(self.layout.root), str(self.layout.home)))
        running = [subprocess.Popen([sys.executable, "-B", "-c", setup + snippet, str(i)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                   for i in range(count)]
        out = []
        for process in running:
            stdout, stderr = process.communicate(timeout=120)
            self.assertEqual(process.returncode, 0, stderr[-1500:])
            out.append(stdout.strip())
        return out

    def test_parallel_syncs_of_one_source_all_succeed(self):
        self.make()
        out = self.parallel("opts = ss.SyncOptions(allow_local_urls=True, min_free_mb=1)\n"
                            "res = ss.sync_many(layout, catalog.load_sources(layout), opts)[0]\nprint(res.status, res.message)")
        self.assertEqual(sorted(line.split()[0] for line in out), sorted([ss.ACQUIRED] + [ss.UP_TO_DATE] * 3), out)
        self.assertEqual(gitops.head_commit(str(self.dest())), self.c1)

    def test_parallel_writers_of_the_lock_file_and_index_lose_nothing(self):
        self.make()
        self.parallel("for turn in range(25):\n"
                      "    ss.record_lock(layout, {'id': 's%d-%d' % (number, turn), 'url': 'u', 'acquisition_method': 'git'}, ss.SyncResult('x', 'acquired', '', commit='c'))\n"
                      "    index_sources.write_index(layout, {'version': index_sources.INDEX_VERSION, 'sources': {}})")
        self.assertEqual(len(ss.read_lock(self.layout)["sources"]), 100)
        self.assertEqual([p.name for p in self.layout.state_dir.iterdir() if p.name.endswith(".tmp")], [])


@NEEDS_GIT
class DriftReportTests(SyncBase):
    def status(self, *argv):
        base = ["--root", str(self.layout.root), "--home", str(self.layout.home)]
        return helpers.call_main(ss.main, ["status", "--check-upstream"] + list(argv) + base)

    def test_json_names_what_moved_and_fail_on_drift_sets_the_exit_code(self):
        self.make()
        code, out, err = self.status("--json")
        self.assertEqual(code, 0, err)  # informational by default
        info = json.loads(out)[0]
        self.assertEqual((info["upstream"], info["upstream_commit"], info["pinned"]), ("ahead_of_pin", self.c2, self.c1))
        self.assertEqual(info["url"], self.up.url)
        self.assertEqual(self.status("--fail-on-drift")[0], 1)
        self.make()
        src = make_source("alpha", url=self.up.url, pinned_commit=self.c2)
        self.layout = helpers.make_toolkit(self.tmp, sources=[src])
        self.assertEqual(self.status("--fail-on-drift")[0], 0)

    def test_markdown_report_has_a_table(self):
        self.make()
        code, text, err = self.status("--markdown")
        self.assertEqual(code, 0, err)
        self.assertTrue(text.startswith("## Upstream drift\n"), text)
        self.assertIn("1 of 1 ", text)
        self.assertIn("| alpha | `%s` | `%s` |" % (self.c1[:7], self.c2[:7]), text)

    def test_unreachable_upstream_is_reported_not_counted_as_current(self):
        src = make_source("alpha", url=(self.tmp / "gone").as_uri(), pinned_commit="a" * 40)
        self.layout = helpers.make_toolkit(self.tmp, sources=[src])
        code, text, _ = self.status("--markdown", "--fail-on-drift")
        self.assertEqual(code, 4)
        self.assertIn("Unreachable: alpha", text)
        self.assertNotIn("at their pinned commit", text)

    def test_status_is_read_only(self):
        # the skill pre-approves "sources status *", so it must not offer a way to write files
        self.make()
        code, _, err = self.status("--summary", str(self.tmp / "x.md"))
        self.assertEqual(code, 2, err)
        self.assertFalse((self.tmp / "x.md").exists())

    def test_a_vanished_branch_is_drift_and_an_unpinned_source_is_not(self):
        src = make_source("alpha", url=self.up.url, pinned_commit=self.c2, default_branch="renamed")
        self.layout = helpers.make_toolkit(self.tmp, sources=[src])
        code, out, _ = self.status("--json", "--fail-on-drift")
        self.assertEqual((code, json.loads(out)[0]["upstream"]), (1, "branch_missing"))
        self.layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha", url=self.up.url, pinned_commit=None)])
        code, out, _ = self.status("--json", "--fail-on-drift")
        self.assertEqual((code, json.loads(out)[0]["upstream"]), (0, "no_baseline"))

    def test_compare_links_are_only_built_for_github(self):
        src = {"url": "https://github.com/o/r.git"}
        self.assertEqual(ss.compare_url(src["url"], "a" * 40, "b" * 40), "https://github.com/o/r/compare/%s...%s" % ("a" * 40, "b" * 40))
        self.assertIsNone(ss.compare_url("https://example.com/o/r", "a" * 40, "b" * 40))
        self.assertIsNone(ss.compare_url("https://github.com/o/r", None, "b" * 40))


if __name__ == "__main__":
    unittest.main()
