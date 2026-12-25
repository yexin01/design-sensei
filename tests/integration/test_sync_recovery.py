"""Updates that were stopped half-way, git settings that get in the way and links, against real local git."""

import json
import os
import shlex
import signal
import subprocess
import threading
import time
import unittest
from unittest import mock

from tests import helpers
from tests.helpers import NEEDS_GIT, make_source
from tests.integration.test_sync_local import SyncBase
from tests.integration.test_sync_security import FakeGitBase, git
import doctor
import index_sources as ix
import sync_sources as ss
from dslib import filelock, gitops


class Base(SyncBase):
    def sync(self, src, **options):
        return ss.sync_one(self.layout, src, ss.SyncOptions(allow_local_urls=True, min_free_mb=1, retries=1, sleep=lambda s: None, **options))

    def state(self, src):
        return ss.source_status(self.layout, src)["state"]

    def files(self):
        return {p.relative_to(self.dest()).as_posix(): p.read_bytes() for p in self.dest().rglob("*") if p.is_file() and ".git" not in p.parts}

    @property
    def note(self):
        return self.dest() / ".git" / "design-sensei-updating"


class StoppedUpdateTests(Base):
    """A killed update leaves files of both commits. The next sync finishes it and never takes an edit for one of them."""

    def stopped(self, fetched=True):
        src = self.make()
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        src["pinned_commit"] = self.c2
        if fetched:
            gitops.run_git(["fetch", "-q", "--depth", "1", "--", "origin", self.c2], cwd=str(self.dest()), allow_local=True)
            (self.dest() / "src" / "a.js").write_bytes(b"a2")  # written already
            (self.dest() / "extra.txt").write_bytes(b"")  # created, not written
        (self.dest() / "docs" / "guide.md").unlink()  # removed to be written again
        (self.dest() / ".git" / "index.lock").write_bytes(b"half an index")
        (self.dest() / ".git" / "objects" / "pack" / "tmp_pack_x").write_bytes(b"half a pack")
        self.note.write_text("%s %s\n" % (self.c1, self.c2), encoding="utf-8")
        return src

    def assert_whole(self, src, commit):
        self.assertEqual(gitops.head_commit(str(self.dest())), commit)
        self.assertEqual(gitops.tracked_changes(str(self.dest())), [])
        left = [p.name for p in (self.dest() / ".git").rglob("*") if p.name.endswith(".lock") or p.name.startswith("tmp_") or p == self.note]
        self.assertEqual(left, [])

    def test_the_next_sync_finishes_it(self):
        src = self.stopped()
        before = self.files()
        self.assertEqual(self.state(src), "interrupted")
        self.assertEqual(self.sync(src, offline=True).status, ss.SKIPPED_OFFLINE)
        self.assertEqual(self.sync(src, dry_run=True).status, ss.WOULD_UPDATE)
        self.assertEqual(self.files(), before)
        res = self.sync(src)
        self.assertEqual((res.status, res.commit), (ss.UPDATED, self.c2), res.message)
        self.assert_whole(src, self.c2)
        self.assertEqual(self.state(src), "at_pin")
        self.assertEqual(self.sync(src).status, ss.UP_TO_DATE)

    def test_it_goes_back_when_the_new_commit_never_arrived(self):
        src = self.stopped(fetched=False)
        helpers.rmtree(self.up.path)
        res = self.sync(src)
        self.assertEqual(res.status, ss.FAILED, res.message)
        self.assert_whole(src, self.c1)
        self.assertEqual(self.state(src), "off_pin")

    def test_an_edit_made_since_is_kept_and_named(self):
        src = self.stopped()
        (self.dest() / "README.md").write_text("mine", encoding="utf-8")
        before = self.files()
        res = self.sync(src)
        self.assertEqual(res.status, ss.BLOCKED)
        self.assertIn("README.md changed since", res.message)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.state(src), "interrupted")

    def test_a_commit_made_since_is_kept(self):
        src = self.stopped()
        (self.dest() / ".git" / "index.lock").unlink()
        git("commit", "-q", "--allow-empty", "-m", "mine", cwd=str(self.dest()))
        mine = gitops.head_commit(str(self.dest()))
        self.assertEqual(self.sync(src).status, ss.BLOCKED)
        self.assertEqual(gitops.head_commit(str(self.dest())), mine)

    def test_an_update_git_refused_before_it_began_leaves_no_note(self):
        src = self.make()
        self.sync(src)
        for kind in ("network", "timeout"):
            def fail(*_, kind=kind):
                (self.dest() / ".git" / "shallow.lock").write_bytes(b"")
                raise gitops.GitError("no", 1, "", kind)

            with self.subTest(kind=kind), mock.patch.object(ss, "_fetch_commit", fail):
                self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).kind, kind)
                self.assertFalse(self.note.exists())
                # only a git that was killed leaves its locks behind; any other lock belongs to a git that is still running
                self.assertEqual((self.dest() / ".git" / "shallow.lock").exists(), kind != "timeout")

    def test_an_update_stopped_while_files_are_written_leaves_the_note(self):
        src = self.make()
        self.sync(src)
        real = ss._checkout

        def stopped(path, sha, opts):
            (self.dest() / "src" / "a.js").write_bytes(b"a2")
            raise KeyboardInterrupt

        with mock.patch.object(ss, "_checkout", stopped), self.assertRaises(KeyboardInterrupt):
            self.sync(dict(src, pinned_commit=self.c2))
        self.assertEqual(self.state(src), "interrupted")
        self.assertIs(ss._checkout, real)
        self.assertEqual(self.sync(src).status, ss.UPDATED)  # the pin went back in the meantime
        self.assert_whole(src, self.c1)

    def test_where_files_cannot_be_locked_a_stopped_update_is_left_alone(self):
        src = self.stopped()
        with mock.patch.object(filelock, "_try_lock", side_effect=OSError(95, "not supported")):
            res = self.sync(src)
            self.assertEqual(res.status, ss.BLOCKED)
            self.assertIn("another run", res.message)
            helpers.rmtree(self.dest())
            self.assertEqual(self.sync(src).status, ss.ACQUIRED)

    def test_leftovers_of_killed_downloads_are_removed(self):
        src = self.make()
        parent = self.dest().parent
        parent.mkdir(parents=True)
        (parent / ".alpha.partial-1" / ".git").mkdir(parents=True)
        (parent / ".alphabet.partial-1").mkdir()
        precious = self.tmp / "precious"
        precious.mkdir()
        (precious / "keep").write_text("x", encoding="utf-8")
        if os.name == "posix":
            os.symlink(str(precious), str(parent / ".alpha.partial-2"))
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assertEqual(sorted(p.name for p in parent.iterdir()), [".alphabet.partial-1", "alpha"])
        self.assertTrue((precious / "keep").exists())


@NEEDS_GIT
@unittest.skipUnless(os.name == "posix", "kills a process group")
class KilledTests(FakeGitBase):
    """The tool and its git are really killed."""

    def start(self, argv, env):
        return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)

    def until(self, path, proc):
        deadline = time.time() + 30
        while not path.exists() and time.time() < deadline:
            time.sleep(0.02)
        self.assertTrue(path.exists(), "git never got there")

    def test_a_download_and_an_update_that_were_killed_are_finished_by_the_next_sync(self):
        started = self.tmp / "started"
        argv, env = self.fake_git(": > %s; exec sleep 25" % shlex.quote(str(started)), "checkout")
        argv = argv[:4] + ["s0"] + argv[5:]  # instead of --all
        for commit in (self.c1, self.c2):  # the download, then an update of it
            helpers.make_toolkit(self.tmp, sources=[make_source("s0", url=self.up.url, pinned_commit=commit)])
            proc = self.start(argv, env)
            self.until(started, proc)
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            started.unlink()
            done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stdout)
            self.assertEqual(gitops.head_commit(str(self.dest("s0"))), commit)
            self.assertEqual([p.name for p in self.layout.sources_dir.iterdir()], ["s0"])

    def test_what_was_downloaded_before_ctrl_c_is_recorded_and_indexed_later(self):
        started = self.tmp / "started"
        # the fourth download hangs
        argv, env = self.fake_git("echo x >> %s; [ $(wc -l < %s) -lt 4 ] || exec sleep 25" % ((shlex.quote(str(self.tmp / "count")),) * 2), "fetch")
        proc = self.start(argv + ["--jobs", "1"], env)
        self.until(self.dest("s2"), proc)
        os.killpg(proc.pid, signal.SIGINT)
        out, _ = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 130)
        self.assertEqual(sorted(ss.read_lock(self.layout)["sources"]), ["s0", "s1", "s2"], out)
        self.assertIn(b"s0  acquired", out)  # each row is printed when its source is done
        self.assertFalse(started.exists())
        code, _, _ = helpers.run_cli(["sources", "sync", "s0", "--allow-local-urls", "--min-free-mb", "1"] + argv[-4:])
        self.assertEqual((code, sorted(ix.load_index(self.layout)["sources"])), (0, ["s0", "s1", "s2"]))

    def test_a_termination_request_is_handled_like_ctrl_c(self):
        self.interrupt(lambda pid: os.kill(pid, signal.SIGTERM))  # what `timeout` and a closing session send


class GitSettingsTests(Base):
    """A download is the same whatever the user prefers for their own repositories."""

    def with_config(self, text, env=None):
        config = self.tmp / ".gitconfig"
        config.write_text(text, encoding="utf-8")
        return mock.patch.dict(os.environ, dict(env or {}, GIT_CONFIG_GLOBAL=str(config), HOME=str(self.tmp), XDG_CONFIG_HOME=str(self.tmp)))  # HOME: git before 2.32

    def test_preferences_do_not_change_what_is_downloaded_or_stop_the_next_sync(self):
        template = self.tmp / "template"
        (template / "info").mkdir(parents=True)
        (template / "config").write_text('[filter "x"]\n\tclean = cat\n', encoding="utf-8")
        (template / "info" / "attributes").write_text("* text eol=crlf\n", encoding="utf-8")
        attributes = self.tmp / "attributes"
        attributes.write_text("* text eol=crlf\n", encoding="utf-8")
        cases = [
            ("[core]\n\tsplitIndex = true\n", {}),
            ("[core]\n\tsharedRepository = group\n\tuntrackedCache = true\n[feature]\n\tmanyFiles = true\n[fetch]\n\twriteCommitGraph = true\n", {}),
            ("[init]\n\ttemplateDir = %s\n[core]\n\tattributesFile = %s\n\tautocrlf = true\n" % (template.as_posix(), attributes.as_posix()), {}),
            ("[init]\n\tdefaultObjectFormat = sha256\n\tdefaultRefFormat = reftable\n", {"GIT_DEFAULT_HASH": "sha256", "GIT_DEFAULT_REF_FORMAT": "reftable"}),
        ]
        for number, (text, env) in enumerate(cases):
            with self.subTest(text=text), self.with_config(text, env):
                src = self.make(local_path="copy%d" % number)
                self.assertEqual(self.sync(src).status, ss.ACQUIRED)
                self.assertEqual((self.dest("copy%d" % number) / "README.md").read_bytes(), b"# one\n")
                self.assertEqual(self.state(src), "at_pin")
                src["pinned_commit"] = self.c2
                self.assertEqual(self.sync(src).status, ss.UPDATED)
                self.assertEqual(self.state(src), "at_pin")

    def test_a_download_of_version_010_with_converted_line_ends_can_be_updated(self):
        # that version cloned with the user's settings; Git for Windows installs with core.autocrlf=true
        src = self.make()
        self.dest().parent.mkdir(parents=True)
        with self.with_config("[core]\n\tautocrlf = true\n"):
            git("clone", "-q", "--depth", "1", self.up.url, str(self.dest()))
            self.assertEqual((self.dest() / "README.md").read_bytes(), b"# one\r\n")
            self.assertEqual(self.state(dict(src, pinned_commit=self.c2)), "at_pin")
            self.assertEqual(self.sync(src).status, ss.UPDATED)
            self.assertEqual(self.state(src), "at_pin")
            (self.dest() / "README.md").write_bytes(b"# mine\r\n")
            self.assertEqual(self.state(src), "dirty")


class RefusalTests(Base):
    def test_commits_on_no_branch_are_never_left_behind(self):
        src = self.make()
        self.sync(src)
        (self.dest() / "README.md").write_text("mine", encoding="utf-8")
        git("commit", "-qam", "mine", cwd=str(self.dest()))
        mine = gitops.head_commit(str(self.dest()))
        res = self.sync(src)
        self.assertEqual(res.status, ss.BLOCKED)
        self.assertIn("git branch NAME", res.message)
        self.assertEqual(gitops.head_commit(str(self.dest())), mine)
        git("branch", "keep", cwd=str(self.dest()))
        self.assertEqual(self.sync(src).status, ss.UPDATED)
        self.assertEqual(git("rev-parse", "keep", cwd=str(self.dest())), mine)

    def test_messages_name_the_files_in_the_way(self):
        src = self.make()
        self.sync(src)
        (self.dest() / "extra.txt").write_text("mine, not tracked", encoding="utf-8")  # the next commit brings one of that name
        res = self.sync(dict(src, pinned_commit=self.c2))
        self.assertEqual(res.status, ss.FAILED)
        self.assertIn("would be overwritten by checkout: extra.txt", res.message)
        self.assertEqual((self.dest() / "extra.txt").read_text(encoding="utf-8"), "mine, not tracked")
        self.assertEqual(self.state(src), "at_pin")  # untouched, no note left
        (self.dest() / "README.md").write_text("changed", encoding="utf-8")
        self.assertIn("1 locally modified file(s) in %s: README.md;" % self.dest(), self.sync(src).message)

    def test_a_default_branch_that_is_gone_is_not_replaced_by_another(self):
        src = dict(self.make(default_branch="gone"), pinned_commit=None)
        res = self.sync(src)
        self.assertEqual((res.status, res.kind), (ss.FAILED, "not_found"))
        self.assertIn("refs/heads/gone", res.message)
        self.assertFalse(self.dest().exists())

    def test_a_damaged_download_says_how_to_get_a_new_one(self):
        src = self.make()
        self.sync(src)
        (self.dest() / ".git" / "index").write_bytes(b"not an index")
        self.assertEqual(self.state(src), "unreadable")
        res = self.sync(src)
        self.assertEqual(res.status, ss.FAILED)
        self.assertIn("delete %s (it is a cache) and sync again" % self.dest(), res.message)


class SparseTests(Base):
    def sparse(self, *paths):
        return self.make(acquisition_method="git_sparse", sparse_paths=list(paths))

    def test_the_folders_settle_whatever_way_they_are_written(self):
        src = self.sparse("src/", "./docs", "src", "docs/deeper")
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assertEqual(gitops.sparse_list(str(self.dest())), ["docs", "src"])
        self.assertEqual(self.state(src), "at_pin")
        self.assertEqual(self.sync(src).status, ss.UP_TO_DATE)

    def test_another_choice_of_folders_is_seen_by_status_and_applied_by_sync(self):
        self.assertEqual(self.sync(self.sparse("src")).status, ss.ACQUIRED)
        for src, there in ((self.sparse("docs"), ["docs/guide.md"]), (self.make(), ["docs/guide.md", "my dir/file name.txt", "src/a.js"])):
            with self.subTest(there=there):
                self.assertEqual(self.state(src), "other_folders")
                self.assertEqual(self.sync(src, offline=True).status, ss.SKIPPED_OFFLINE)
                res = self.sync(src)
                self.assertEqual((res.status, res.message), (ss.UPDATED, "folders: %s" % (", ".join(src.get("sparse_paths", ["all"])))))
                self.assertEqual(self.state(src), "at_pin")
                self.assertEqual(sorted(self.files()), sorted(["README.md"] + there))

    def test_a_full_checkout_that_cannot_be_completed_is_a_failure(self):
        self.up._git("config", "uploadpack.allowFilter", "true")  # as GitHub does: only the contents of the folders arrive
        self.sync(self.sparse("src"))
        helpers.rmtree(self.up.path)
        res = self.sync(self.make())
        self.assertEqual(res.status, ss.FAILED, res.message)
        self.assertNotEqual(self.state(self.make()), "at_pin")


class TwoRunsTests(Base):
    def test_the_second_run_says_that_it_waits(self):
        src = self.make()
        said, results = [], []
        with mock.patch.object(ss, "eprint", said.append):
            with filelock.locked(self.layout.state_dir / "locks" / "alpha.lock"):
                waiting = threading.Thread(target=lambda: results.append(self.sync(src)))
                waiting.start()
                deadline = time.time() + 20
                while not said and time.time() < deadline:
                    time.sleep(0.02)
                time.sleep(0.2)
            waiting.join(30)
        self.assertEqual([r.status for r in results], [ss.ACQUIRED])
        self.assertEqual(said, ["alpha: another design-sensei run is at work on it, waiting"])

    def test_every_result_is_reported_as_soon_as_it_is_there(self):
        first = threading.Event()

        def work(item):
            if item == "slow":
                self.assertTrue(first.wait(20), "the finished item was held back")
            return item

        self.assertEqual(ss.run_parallel(work, ["slow", "quick"], 2, report=lambda item: first.set()), ["slow", "quick"])

    def test_a_source_named_twice_is_synced_once(self):
        self.assertEqual([s["id"] for s in ss.select_sources([make_source("a"), make_source("b")], ["b", "a", "b"], False)], ["b", "a"])


@unittest.skipUnless(os.name == "posix", "needs symbolic links")
class LinkedLibraryTests(Base):
    def cli(self, *argv, home=None):
        env = {} if home else {"DESIGN_SENSEI_HOME": str(self.layout.home)}
        return helpers.run_cli(list(argv) + ["--root", str(self.layout.root)] + (["--home", str(home)] if home else []), env=env)

    def test_downloads_may_live_on_another_disk_but_not_behind_a_home_from_the_command_line(self):
        self.make()
        other = self.tmp / "big disk"
        other.mkdir()
        self.layout.home.mkdir()
        os.symlink(str(other), str(self.layout.sources_dir))
        sync = ("sources", "sync", "alpha", "--allow-local-urls", "--min-free-mb", "1")
        self.assertEqual(self.cli(*sync)[0], 0)
        code, out, err = self.cli("read", "alpha:README.md")
        self.assertEqual(code, 0, err)
        self.assertIn("# one", out)
        self.assertEqual(list(ix.load_index(self.layout)["sources"]), ["alpha"])
        for argv, wanted in ((sync, 1), (("read", "alpha:README.md"), 2), (("sources", "status"), 1)):
            code, out, err = self.cli(*argv, home=self.layout.home)
            self.assertEqual(code, wanted, out + err)
            self.assertIn("link", out + err)

    def test_one_linked_checkout_is_left_alone_and_reported(self):
        src = self.make()
        theirs = self.tmp / "their clone"
        git("clone", "-q", self.up.url, str(theirs))
        self.layout.sources_dir.mkdir(parents=True)
        os.symlink(str(theirs), str(self.dest()))
        self.assertEqual(self.sync(src).status, ss.BLOCKED)
        self.assertEqual(gitops.head_commit(str(theirs)), self.c2)
        self.assertEqual(self.state(src), "not_git")
        checks, _, _ = doctor.check_sources(self.layout)
        self.assertIn("link that leaves the library", checks[1].message)


class DoctorTests(Base):
    def test_each_state_that_needs_attention_is_named_with_the_way_out(self):
        src = self.make()
        self.sync(src)

        def said():
            checks, _, _ = doctor.check_sources(self.layout)
            return [(c.level, c.message, c.hint) for c in checks[1:]]

        self.assertEqual(said(), [])
        config = self.dest() / ".git" / "config"
        original = config.read_bytes()
        config.write_bytes(original + b"[core]\n\tfsmonitor = x\n")
        (level, message, hint), = said()
        self.assertEqual(level, doctor.FAIL)
        self.assertIn("core.fsmonitor", message)
        self.assertIn("sources sync alpha", hint)
        config.write_bytes(original)
        self.note.write_text("%s %s\n" % (self.c1, self.c2), encoding="utf-8")
        self.assertEqual(said(), [(doctor.WARN, "an update was stopped half-way", "design-sensei sources sync alpha")])
        self.note.unlink()
        (self.layout.sources_dir / "left-behind").mkdir()
        self.assertIn("left-behind", said()[0][1])
        self.assertEqual(said()[0][0], doctor.INFO)

    def test_a_missing_download_is_a_warning_only_when_the_settings_expect_all_of_them(self):
        self.make()
        self.assertEqual(doctor.check_sources(self.layout)[0][0].level, doctor.INFO)
        self.layout.home.mkdir()
        self.layout.user_config_path.write_text("source_acquisition_mode: full\n", encoding="utf-8")
        self.assertEqual(doctor.check_sources(self.layout)[0][0].level, doctor.WARN)

    def test_the_index_is_reported_when_a_download_is_missing_from_it(self):
        self.sync(self.make())
        self.assertIn("not built", doctor.check_index(self.layout, 1)[0].message)
        ix.update_index(self.layout)
        self.assertEqual(doctor.check_index(self.layout, 1)[0].level, doctor.OK)
        index = json.loads(self.layout.source_index_path.read_text(encoding="utf-8"))
        self.layout.source_index_path.write_text(json.dumps(dict(index, sources={})), encoding="utf-8")
        self.assertIn("alpha", doctor.check_index(self.layout, 1)[0].message)


if __name__ == "__main__":
    unittest.main()
