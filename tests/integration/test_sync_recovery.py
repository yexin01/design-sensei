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
from dslib import catalog, filelock, gitops


class Base(SyncBase):
    def sync(self, src, **options):
        return ss.sync_one(self.layout, src, ss.SyncOptions(allow_local_urls=True, min_free_mb=1, retries=1, sleep=lambda s: None, **options))

    def state(self, src):
        return ss.source_status(self.layout, src)["state"]

    def files(self, folder=None):
        folder = folder or self.dest()
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file() and ".git" not in p.parts}

    @property
    def note(self):
        return self.dest() / ".git" / "design-sensei-updating"


class StoppedUpdateTests(Base):
    """A killed update leaves files of two commits. Which of them git wrote and which somebody edited since cannot be
    told for certain, so the next sync downloads the source again and keeps the old folder."""

    def stopped(self):
        src = self.make()
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        gitops.run_git(["fetch", "-q", "--depth", "1", "--", "origin", self.c2], cwd=str(self.dest()), allow_local=True)
        (self.dest() / "src" / "a.js").write_bytes(b"a2")  # written already
        (self.dest() / "extra.txt").write_bytes(b"")  # created, not written
        (self.dest() / "docs" / "guide.md").unlink()  # removed to be written again
        self.leave_traces()
        return dict(src, pinned_commit=self.c2)

    def leave_traces(self):
        (self.dest() / ".git" / "index.lock").write_bytes(b"half an index")
        (self.dest() / ".git" / "objects" / "pack" / "tmp_pack_x").write_bytes(b"half a pack")
        self.note.write_text("", encoding="utf-8")

    def assert_whole(self, commit):
        self.assertEqual(gitops.head_commit(str(self.dest())), commit)
        self.assertEqual(gitops.tracked_changes(str(self.dest())), [])
        left = [p.name for p in (self.dest() / ".git").rglob("*") if p.name.endswith(".lock") or p.name.startswith("tmp_") or p == self.note]
        self.assertEqual(left, [])

    def old_folders(self):
        return [p for p in self.dest().parent.iterdir() if p.name.startswith("alpha.stopped-")]

    def test_the_next_sync_downloads_it_again_and_keeps_the_old_folder(self):
        src = self.stopped()
        before = self.files()
        self.assertEqual(self.state(src), "interrupted")
        self.assertEqual(self.sync(src, offline=True).status, ss.SKIPPED_OFFLINE)
        self.assertEqual(self.sync(src, dry_run=True).status, ss.WOULD_UPDATE)
        self.assertEqual((self.files(), self.old_folders()), (before, []))
        res = self.sync(src)
        self.assertEqual((res.status, res.commit), (ss.ACQUIRED, self.c2), res.message)
        self.assert_whole(self.c2)
        self.assertEqual(self.state(src), "at_pin")
        old, = self.old_folders()
        self.assertIn("The old folder is now %s: delete it if nothing in it is yours" % old, res.message)
        self.assertEqual(self.files(old), before)
        self.assertIn(old.name, " ".join(check.message for check in doctor.check_sources(self.layout)[0]))
        self.assertEqual(self.sync(src).status, ss.UP_TO_DATE)
        self.assertEqual(self.old_folders(), [old])

    def test_nothing_that_was_done_in_it_since_is_lost(self):
        def edit(path):
            (path / "README.md").write_text("mine", encoding="utf-8")

        def stage(path):
            (path / "mine.txt").write_text("mine", encoding="utf-8")
            git("add", "mine.txt", cwd=str(path))

        def rename(path):
            git("mv", "README.md", "MINE.md", cwd=str(path))
            (path / "MINE.md").write_text("mine", encoding="utf-8")

        def folder_in_the_place_of_a_file(path):
            (path / "extra.txt").unlink()
            (path / "extra.txt").mkdir()
            (path / "extra.txt" / "mine").write_text("mine", encoding="utf-8")

        def file_in_the_place_of_a_folder(path):
            helpers.rmtree(path / "src")
            (path / "src").write_text("mine", encoding="utf-8")

        def commit(path):
            git("commit", "-q", "--allow-empty", "-m", "mine", cwd=str(path))

        for change in (edit, stage, rename, folder_in_the_place_of_a_file, file_in_the_place_of_a_folder, commit):
            with self.subTest(change.__name__):
                src = self.stopped()
                (self.dest() / ".git" / "index.lock").unlink()
                change(self.dest())
                before, head = self.files(), gitops.head_commit(str(self.dest()))
                self.assertEqual(self.sync(src).status, ss.ACQUIRED)
                self.assert_whole(self.c2)
                old, = self.old_folders()
                self.assertEqual((self.files(old), gitops.head_commit(str(old))), (before, head))
                helpers.rmtree(old)
                helpers.rmtree(self.dest())

    def test_a_stop_before_any_file_changed_needs_no_new_download(self):
        src = self.make()
        self.sync(src)
        self.leave_traces()
        (self.dest() / "mine.txt").write_text("mine", encoding="utf-8")
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UPDATED)
        self.assert_whole(self.c2)
        self.assertEqual((self.dest() / "mine.txt").read_text(encoding="utf-8"), "mine")
        self.leave_traces()  # and one after the last file
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UP_TO_DATE)
        self.assert_whole(self.c2)
        self.assertEqual(self.old_folders(), [])

    def test_a_failed_new_download_leaves_everything_in_place(self):
        src = self.stopped()
        before = self.files()
        helpers.rmtree(self.up.path)
        self.assertEqual(self.sync(src).status, ss.FAILED)
        self.assertEqual((self.files(), self.state(src), self.old_folders()), (before, "interrupted", []))

    def test_a_stop_while_the_folders_change_places_loses_nothing(self):
        src = self.stopped()
        before, rename, done = self.files(), os.rename, []

        def once(old, new):
            if done:
                raise KeyboardInterrupt
            done.append(new)
            rename(old, new)

        with mock.patch.object(ss.os, "rename", once), self.assertRaises(KeyboardInterrupt):
            self.sync(src)
        old, = self.old_folders()
        self.assertEqual(self.files(old), before)
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assert_whole(self.c2)

    def test_an_unreadable_index_is_as_good_as_half_an_update(self):
        src = self.stopped()
        (self.dest() / ".git" / "index").write_bytes(b"not an index")
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assert_whole(self.c2)
        self.assertEqual(len(self.old_folders()), 1)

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

        def stopped(path, sha, opts):
            (self.dest() / "src" / "a.js").write_bytes(b"a2")
            raise KeyboardInterrupt

        with mock.patch.object(ss, "_checkout", stopped), self.assertRaises(KeyboardInterrupt):
            self.sync(dict(src, pinned_commit=self.c2))
        self.assertEqual(self.state(src), "interrupted")
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)  # the pin went back in the meantime
        self.assert_whole(self.c1)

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
            done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60, env=helpers.cli_env(self.layout.root))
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
        code, _, _ = helpers.run_cli(["sources", "sync", "s0", "--allow-local-urls", "--min-free-mb", "1", "--home", str(self.layout.home)], root=self.layout.root)
        self.assertEqual((code, sorted(ix.load_index(self.layout)["sources"])), (0, ["s0", "s1", "s2"]))

    def test_a_termination_request_is_handled_like_ctrl_c(self):
        self.interrupt(lambda pid: os.kill(pid, signal.SIGTERM))  # what `timeout` sends

    def test_so_is_a_terminal_that_was_closed(self):
        self.interrupt(lambda pid: os.kill(pid, signal.SIGHUP))

    def test_a_reader_that_goes_away_does_not_stop_the_downloads(self):
        argv, env = self.fake_git(":", "never")
        proc = self.start(argv + ["--jobs", "1"], env)
        proc.stdout.close()  # `| head` has seen enough
        err = proc.stderr.read().decode("utf-8")
        proc.stderr.close()
        self.assertEqual((proc.wait(), err), (0, ""))
        self.assertEqual(sorted(p.name for p in self.layout.sources_dir.iterdir()), sorted(s["id"] for s in catalog.load_sources(self.layout)))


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

    def test_neither_is_an_amended_commit(self):  # as shallow as what sync fetched, it has no parents
        src = self.make()
        self.sync(src)
        git("commit", "-q", "--amend", "-m", "mine", cwd=str(self.dest()))
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.BLOCKED)
        git("checkout", "-q", "--detach", self.c1, cwd=str(self.dest()))  # left behind by the user, not by sync
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UPDATED)

    def test_messages_name_the_files_in_the_way(self):
        src = self.make()
        self.sync(src)
        (self.dest() / "extra.txt").write_text("mine, not tracked", encoding="utf-8")  # the next commit brings one of that name
        for ignored in (False, True):
            with self.subTest(ignored=ignored):
                if ignored:
                    (self.dest() / ".git" / "info" / "exclude").write_text("extra.txt\n", encoding="utf-8")
                res = self.sync(dict(src, pinned_commit=self.c2))
                self.assertEqual(res.status, ss.BLOCKED)
                self.assertIn("would be overwritten by checkout: extra.txt; move what is yours out of", res.message)
                self.assertNotIn("delete", res.message)
                self.assertEqual((self.dest() / "extra.txt").read_text(encoding="utf-8"), "mine, not tracked")
                self.assertEqual(self.state(src), "at_pin")  # untouched, no note left
        (self.dest() / "extra.txt").unlink()
        (self.dest() / "extra.txt").mkdir()
        (self.dest() / "extra.txt" / "mine").write_text("mine", encoding="utf-8")
        self.assertIn("move what is yours out of", self.sync(dict(src, pinned_commit=self.c2)).message)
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
        problem = ss.source_status(self.layout, src)["problem"]
        self.assertIn(str(self.dest() / ".git" / "index"), problem)  # not a temporary copy
        res = self.sync(src)
        self.assertEqual(res.status, ss.FAILED)
        self.assertIn("delete %s (it is a cache) and sync again" % self.dest(), res.message)


class SparseTests(Base):
    def sparse(self, *paths, **overrides):
        return self.make(acquisition_method="git_sparse", sparse_paths=list(paths), **overrides)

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

    def test_only_the_top_folder_is_not_everything(self):
        # what `sparse-checkout init` leaves when the folders are never set, here because the download was stopped there
        src = self.make()
        self.sync(src)
        git("sparse-checkout", "init", "--cone", cwd=str(self.dest()))
        self.assertEqual(sorted(self.files()), ["README.md"])
        self.assertEqual(self.state(src), "other_folders")
        self.assertEqual(self.sync(src).status, ss.UPDATED)
        self.assertEqual(sorted(self.files()), ["README.md", "docs/guide.md", "my dir/file name.txt", "src/a.js"])

    def test_the_repository_says_itself_that_it_is_a_partial_clone(self):
        self.sync(self.sparse("src"))  # git before 2.27 refuses "fetch --filter" otherwise
        with mock.patch.object(ss, "_fetch_commit", side_effect=KeyboardInterrupt), mock.patch.object(ss, "_rmtree"), self.assertRaises(KeyboardInterrupt):
            self.sync(self.sparse("src", local_path="beta"))
        partial, = [p for p in self.layout.sources_dir.iterdir() if p.name.startswith(".beta.partial-")]
        self.assertEqual(git("config", "extensions.partialClone", cwd=str(partial)), "origin")
        self.assertIsNone(gitops.checkout_problem(str(partial)))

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

    def test_a_full_index_build_does_not_undo_what_a_sync_indexed_meanwhile(self):
        src = self.make()
        self.sync(src)
        build, moved = ix.build_index, []

        def slow(layout, ids=()):
            index = build(layout, ids)
            if not moved:  # the other run comes and goes while this one has read the old files and not yet written them
                moved.append(self.sync(dict(src, pinned_commit=self.c2)).status)
                ix.update_index(layout, ["alpha"])
            return index

        with mock.patch.object(ix, "build_index", slow):
            index = ix.update_index(self.layout)
        self.assertEqual((moved, index["sources"]["alpha"]["commit"]), ([ss.UPDATED], self.c2))
        self.assertEqual(ix.load_index(self.layout), index)

    def test_a_source_named_twice_is_synced_once(self):
        self.assertEqual([s["id"] for s in ss.select_sources([make_source("a"), make_source("b")], ["b", "a", "b"], False)], ["b", "a"])


@unittest.skipUnless(os.name == "posix", "needs symbolic links")
class LinkedLibraryTests(Base):
    def cli(self, *argv, home=None):
        env = {} if home else {"DESIGN_SENSEI_HOME": str(self.layout.home)}
        return helpers.run_cli(list(argv) + (["--home", str(home)] if home else []), env=env, root=self.layout.root)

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
        (other / "payroll").mkdir()
        self.assertIn("payroll", self.cli("doctor")[1])
        self.assertNotIn("payroll", self.cli("doctor", home=self.layout.home)[1])
        self.assertIn("1 source(s)", self.cli("sources", "list", "--present")[1])
        self.assertIn("0 source(s)", self.cli("sources", "list", "--present", home=self.layout.home)[1])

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
        self.note.write_text("", encoding="utf-8")
        self.assertEqual(said(), [(doctor.WARN, "an update was stopped half-way, or is running now", "design-sensei sources sync alpha")])
        self.note.unlink()
        head = self.dest() / ".git" / "HEAD"
        commit = head.read_bytes()
        head.write_bytes(b"ref: refs/heads/gone\n")
        for there in (True, False):
            with mock.patch.object(gitops, "git_executable", gitops.git_executable if there else lambda: None):
                (level, message, hint), = said()
                self.assertEqual((level, "cannot be read: cannot read the checked-out commit" in message), (doctor.FAIL, True))
        head.write_bytes(commit)
        (self.layout.sources_dir / "left-behind").mkdir()
        self.assertIn("left-behind", said()[0][1])
        self.assertEqual(said()[0][0], doctor.INFO)

    def test_a_git_without_sparse_checkouts_is_named(self):
        for version, level in (("git version 2.24.4 (Apple Git-1)", doctor.WARN), ("git version 2.25.0.windows.1", doctor.OK), ("git version 3.0.1", doctor.OK)):
            with self.subTest(version), mock.patch.object(gitops, "git_version", lambda version=version: version):
                self.assertEqual(doctor.check_git(False)[0].level, level)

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
