"""Hostile catalog values, hostile upstream repositories and hostile environments, against real local git."""

import json
import os
import shlex
import shutil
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
    def fake_git(self, on_verb, verb="fetch"):
        """A git on PATH that runs ``on_verb`` when asked to ``verb`` and is the real git otherwise."""
        fake = self.tmp / "bin" / "git"
        fake.parent.mkdir()
        fake.write_text("#!/bin/sh\nfor a in \"$@\"; do [ \"$a\" = %s ] && { %s; }; done\nexec %s \"$@\"\n" % (verb, on_verb, shlex.quote(GIT)),
                        encoding="utf-8")
        fake.chmod(0o755)
        sources = [make_source("s%d" % i, url=self.up.url, pinned_commit=self.c1) for i in range(4)]
        self.layout = helpers.make_toolkit(self.tmp, sources=sources)
        env = dict(os.environ, PATH=str(fake.parent) + os.pathsep + os.environ["PATH"])
        argv = [sys.executable, str(helpers.SCRIPTS / "design_sensei.py"), "sources", "sync", "--all", "--allow-local-urls", "--min-free-mb", "1",
                "--root", str(self.layout.root), "--home", str(self.layout.home)]
        return argv, env

    def interrupt(self, send, hang="exec sleep 25", extra_env=None, command=None, verb="fetch"):
        started = self.tmp / "fetch started"
        # a git whose fetch hangs stands in for a slow download
        argv, env = self.fake_git(": > %s; %s" % (shlex.quote(str(started)), hang), verb)
        env.update(extra_env or {})
        argv = argv[:2] + command + argv[-4:] if command else argv + ["--jobs", "2"]  # [-4:]: --root and --home
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True,
                                preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))  # as started from a terminal
        try:
            deadline = time.time() + 30
            while not started.exists() and time.time() < deadline:
                time.sleep(0.05)
            self.assertTrue(started.exists(), "the download never started")
            send(proc.pid)
            _, err = proc.communicate(timeout=15)
        finally:
            stuck = proc.poll() is None
            try:
                os.killpg(proc.pid, signal.SIGKILL)  # the group this test started, with whatever outlived it
            except ProcessLookupError:
                pass
            if stuck:
                proc.communicate()
        self.assertEqual(proc.returncode, 130, err)
        left = self.layout.sources_dir
        self.assertEqual([p.name for p in left.iterdir()] if left.is_dir() else [], [])

    def test_ctrl_c_during_parallel_downloads_exits_promptly_and_leaves_nothing(self):
        self.interrupt(lambda pid: os.killpg(pid, signal.SIGINT))  # what a terminal does

    def test_workers_are_stopped_when_a_thread_cannot_start(self):
        real, calls = ss.ThreadPoolExecutor.submit, []

        def submit(pool, fn, *args):
            calls.append(None)
            if len(calls) > 1:
                raise RuntimeError("can't start new thread")
            return real(pool, fn, *args)

        with mock.patch.object(ss.ThreadPoolExecutor, "submit", submit), mock.patch.object(gitops, "cancel") as cancel:
            with self.assertRaises(RuntimeError):
                ss._run_parallel(str, [1, 2], 2)
        cancel.assert_called_once_with()

    def test_ctrl_c_stops_an_upstream_check(self):
        self.interrupt(lambda pid: os.kill(pid, signal.SIGINT), command=["sources", "status", "--check-upstream"], verb="ls-remote")

    def test_ctrl_c_stops_downloads_that_did_not_receive_the_signal(self):
        # a git started just after the terminal sent SIGINT never sees it; only the tool itself does
        self.interrupt(lambda pid: os.kill(pid, signal.SIGINT))

    def test_ctrl_c_while_waiting_on_the_pool_cannot_leave_a_future_locked(self):
        # concurrent.futures.wait() takes each future's lock in turn. A KeyboardInterrupt raised between taking and
        # releasing them leaves them held, and the workers, then the program, never finish. So the tool is made to
        # send itself SIGINT exactly there, once a download is under way.
        hook, ran = self.tmp / "hook", self.tmp / "hook ran"
        hook.mkdir()
        (hook / "sitecustomize.py").write_text(
            "import os, signal, time\nimport concurrent.futures._base as base\n"
            "def enter(self):\n"
            "    for future in self.futures:\n        future._condition.acquire()\n"
            "    if os.path.exists(%r) and not os.path.exists(%r):\n"
            "        open(%r, 'w').close()\n        os.kill(os.getpid(), signal.SIGINT)\n        time.sleep(0.05)\n"
            "base._AcquireFutures.__enter__ = enter\n" % (str(self.tmp / "fetch started"), str(ran), str(ran)), encoding="utf-8")
        self.interrupt(lambda pid: None, extra_env={"PYTHONPATH": str(hook)})
        self.assertTrue(ran.exists(), "SIGINT was never sent from inside wait()")

    def test_a_second_ctrl_c_kills_a_git_that_would_not_stop(self):
        def twice(pid):
            os.kill(pid, signal.SIGINT)
            time.sleep(1.5)  # longer than a double tap
            os.kill(pid, signal.SIGINT)

        self.interrupt(twice, hang="trap '' TERM; exec sleep 25")

    def test_ctrl_c_is_not_held_up_by_a_helper_that_outlives_git(self):
        # git-remote-https keeps running, holding git's output open, after git itself has been stopped
        self.interrupt(lambda pid: os.kill(pid, signal.SIGINT), hang="sleep 25; exit 1")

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


@NEEDS_GIT
class HostileCheckoutTests(SyncBase):
    """A library that came with someone else's project: ``--home`` can point at it, and its checkouts' git settings
    must never run anything."""

    def setUp(self):
        super().setUp()
        clean = tempfile.TemporaryDirectory(prefix="dsmarker")  # no spaces, so an injected command line can use it
        self.addCleanup(clean.cleanup)
        self.marks = Path(clean.name)
        self.src = self.make()
        self.assertEqual(ss.sync_one(self.layout, self.src, self.opts).status, ss.ACQUIRED)
        # nothing of the developer's own configuration takes part
        patch = mock.patch.dict(os.environ, {"HOME": str(self.marks), "XDG_CONFIG_HOME": str(self.marks), "GIT_CONFIG_NOSYSTEM": "1"})
        patch.start()
        self.addCleanup(patch.stop)

    def touch(self, name):
        return 'touch "%s"; cat' % (self.marks / name).as_posix()

    def ran(self):
        return sorted(p.name for p in self.marks.iterdir())

    def config(self, text, checkout=None):
        with open(str((checkout or self.dest()) / ".git" / "config"), "a", encoding="utf-8") as handle:
            handle.write(text)

    def stale_stat(self, *names):
        """Make git compare the content again, which is when it would run a clean filter."""
        for name in names or ("README.md",):
            os.utime(str(self.dest() / name), (1, 1))

    def set_filter(self, checkout=None):
        self.config('[filter "x"]\n\tclean = %s\n\tsmudge = %s\n\trequired = true\n' % (self.quoted("clean"), self.quoted("smudge")), checkout)
        ((checkout or self.dest()) / ".git" / "info").mkdir(exist_ok=True)
        ((checkout or self.dest()) / ".git" / "info" / "attributes").write_text("* filter=x\n", encoding="utf-8")

    def quoted(self, name):
        return '"%s"' % self.touch(name).replace("\\", "\\\\").replace('"', '\\"')

    def read_only_commands(self):
        out = []
        for argv in (["status"], ["status", "alpha", "--json"], ["list"], ["show", "alpha"]):
            code, stdout, stderr = helpers.call_main(ss.main, argv + ["--root", str(self.layout.root), "--home", str(self.layout.home)])
            self.assertNotIn("Traceback", stderr)
            out.append((argv, code, stdout + stderr))
        return out

    def assert_nothing_runs(self):
        results = self.read_only_commands()
        self.assertEqual(self.ran(), [], "a read-only command ran a configured command")
        for opts in (self.opts, ss.SyncOptions(allow_local_urls=True, min_free_mb=1, retries=1, update=True)):
            ss.sync_one(self.layout, self.src, opts)
            self.assertEqual(self.ran(), [], "sync ran a command configured in the checkout")
        return results

    def assert_blocked(self):
        results = self.assert_nothing_runs()
        res = ss.sync_one(self.layout, dict(self.src, pinned_commit=self.c2), self.opts)
        self.assertEqual(res.status, ss.BLOCKED, res.message)
        self.assertEqual(self.ran(), [])
        state = json.loads(results[1][2])[0]["state"]
        self.assertIn(state, ("custom_config", "not_git"), results[1][2])
        return res

    def test_clean_and_smudge_filters(self):
        self.set_filter()
        self.stale_stat()
        res = self.assert_blocked()
        self.assertIn("filter", res.message)

    def test_fsmonitor_ssh_command_credential_helper_and_friends(self):
        for name, text in (("fsmonitor", "[core]\n\tfsmonitor = %s\n"), ("ssh", "[core]\n\tsshCommand = %s\n"),
                           ("helper", '[credential]\n\thelper = "!%s"\n'), ("pack", '[remote "origin"]\n\tuploadpack = %s\n'),
                           ("proxy", "[core]\n\tgitProxy = %s\n"), ("oneline", "[core] fsmonitor = %s\n"),
                           ("continued", "[core]\n\tbare = false \\\n# %s\n")):
            with self.subTest(name=name):
                original = (self.dest() / ".git" / "config").read_bytes()
                self.config(text % (self.marks / name).as_posix())
                self.stale_stat()
                self.assert_blocked()
                (self.dest() / ".git" / "config").write_bytes(original)

    def test_included_files(self):
        other = self.tmp / "included"
        other.write_text('[filter "x"]\n\tclean = %s\n' % self.quoted("included"), encoding="utf-8")
        self.config("[include]\n\tpath = %s\n" % other.as_posix())
        (self.dest() / ".git" / "info").mkdir(exist_ok=True)
        (self.dest() / ".git" / "info" / "attributes").write_text("* filter=x\n", encoding="utf-8")
        self.stale_stat()
        self.assert_blocked()

    def test_another_work_tree_config_and_common_dir(self):
        (self.dest() / ".git" / "config.worktree").write_text('[filter "x"]\n\tclean = %s\n' % self.quoted("wt"), encoding="utf-8")
        self.config("[extensions]\n\tworktreeConfig = true\n")
        self.stale_stat()
        self.assert_blocked()
        (self.dest() / ".git" / "config.worktree").unlink()
        evil = self.tmp / "common"
        shutil.copytree(str(self.dest() / ".git"), str(evil))
        with open(str(evil / "config"), "a", encoding="utf-8") as handle:
            handle.write("[core]\n\tfsmonitor = %s\n" % (self.marks / "common").as_posix())
        (self.dest() / ".git" / "commondir").write_text(str(evil) + "\n", encoding="utf-8")
        self.assert_blocked()

    def test_git_folder_that_is_a_file_or_a_link(self):
        elsewhere = self.tmp / "elsewhere"
        shutil.move(str(self.dest() / ".git"), str(elsewhere))
        with open(str(elsewhere / "config"), "a", encoding="utf-8") as handle:
            handle.write("[core]\n\tfsmonitor = %s\n" % (self.marks / "gitfile").as_posix())
        (self.dest() / ".git").write_text("gitdir: %s\n" % elsewhere, encoding="utf-8")
        results = self.assert_nothing_runs()
        info = json.loads(results[1][2])[0]
        self.assertEqual((info["state"], info["commit"]), ("not_git", None), "another repository was read through .git")

    def test_a_checkout_that_is_really_a_bare_repository(self):
        helpers.rmtree(self.dest() / ".git")
        git("init", "-q", "--bare", str(self.dest()))
        (self.dest() / ".git").mkdir()
        self.config_text = "[core]\n\tbare = false\n\tworktree = %s\n\tfsmonitor = %s\n" % (self.dest().as_posix(), (self.marks / "bare").as_posix())
        with open(str(self.dest() / "config"), "a", encoding="utf-8") as handle:
            handle.write(self.config_text)
        self.assert_nothing_runs()

    def test_a_submodule_with_its_own_settings(self):
        inner = self.dest() / "vendor"
        git("init", "-q", "-b", "main", str(inner))
        (inner / "f.txt").write_text("f\n", encoding="utf-8")
        git("add", "f.txt", cwd=str(inner))
        git("commit", "-q", "-m", "inner", cwd=str(inner))
        git("-c", "advice.addEmbeddedRepo=false", "add", "vendor", cwd=str(self.dest()))
        git("commit", "-q", "-m", "with a gitlink", cwd=str(self.dest()))
        self.set_filter(inner)
        os.utime(str(inner / "f.txt"), (1, 1))
        self.assert_nothing_runs()

    def test_status_still_sees_local_changes_without_writing_to_the_checkout(self):
        def info():
            code, out, err = helpers.call_main(ss.main, ["status", "--json", "--root", str(self.layout.root), "--home", str(self.layout.home)])
            self.assertEqual(code, 0, out + err)
            return json.loads(out)[0]

        index = self.dest() / ".git" / "index"
        before = (index.read_bytes(), index.stat().st_mtime_ns)
        self.stale_stat("README.md", "src/a.js")  # touched, content unchanged
        self.assertEqual((info()["state"], info()["dirty_files"], info()["commit"]), ("at_pin", 0, self.c1))
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns), before)
        (self.dest() / "src" / "a.js").write_text("changed", encoding="utf-8")
        (self.dest() / "README.md").unlink()
        self.assertEqual((info()["state"], info()["dirty_files"]), ("dirty", 2))
        git("add", "-A", cwd=str(self.dest()))  # staged only
        self.assertEqual((info()["state"], info()["dirty_files"]), ("dirty", 2))

    def test_a_branch_checked_out_by_hand_is_read_without_git(self):
        git("checkout", "-q", "-b", "mine", cwd=str(self.dest()))
        with mock.patch.object(gitops, "run_git", side_effect=AssertionError("git was started")):
            self.assertEqual(gitops.head_commit(str(self.dest())), self.c1)
        git("pack-refs", "--all", cwd=str(self.dest()))
        self.assertEqual(gitops.checked_out_commit(str(self.dest())), self.c1)
