"""Updates, git settings that get in the way and links, against real local git."""

import json
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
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


class UpdateTests(Base):
    """An update is a new download that takes the place of the old one once it is complete."""

    def folders(self):
        return sorted(p.name for p in self.dest().parent.iterdir())

    def old_folder(self):
        old, = [p for p in self.dest().parent.iterdir() if p.name.startswith("alpha.old-")]
        return old

    def assert_whole(self, commit):
        self.assertEqual((gitops.head_commit(str(self.dest())), gitops.tracked_changes(str(self.dest()))), (commit, []))

    def test_one_that_stops_anywhere_leaves_the_old_download_as_it_was(self):
        src = self.make()
        self.sync(src)
        newer, before = dict(src, pinned_commit=self.c2), self.files()
        run_git, rename = gitops.run_git, os.rename

        def failing(verb, error):
            def run(args, *rest, **options):
                if args[0] == verb and options.get("cwd") not in (None, str(self.dest())) and "isolated" not in options:
                    raise error
                return run_git(args, *rest, **options)
            return mock.patch.object(gitops, "run_git", run)

        def renaming(number, error):
            calls = []

            def move(old, new):
                calls.append(old)
                if len(calls) == number:
                    raise error
                rename(old, new)
            return mock.patch.object(ss.os, "rename", move)

        network, killed = gitops.GitError("reset", 1, "", "network"), gitops.GitError("git fetch failed: exit -9", -9, "", "git_error")
        full = OSError(28, "No space left on device")
        cases = [failing(verb, error) for verb in ("config", "fetch", "checkout") for error in (network, killed, full, KeyboardInterrupt())]
        cases += [renaming(number, error) for number in (1, 2) for error in (full, KeyboardInterrupt())]
        for number, stop in enumerate(cases):
            with self.subTest(number), stop:
                try:
                    res = self.sync(newer)
                    self.assertEqual(res.status, ss.FAILED)
                    self.assertNotIn("delete", res.message)  # nothing is wrong with what is there
                except KeyboardInterrupt:
                    pass
            self.assertEqual((self.files(), self.state(src), self.folders()), (before, "at_pin", ["alpha"]))
        self.assertEqual(self.sync(newer).status, ss.UPDATED)
        self.assert_whole(self.c2)
        self.assertEqual(self.folders(), ["alpha"])

    def test_what_a_new_download_would_not_have_is_kept_in_the_old_folder(self):
        def new_file(path):
            (path / "my notes.txt").write_text("mine", encoding="utf-8")

        def ignored_folder(path):
            (path / ".git" / "info" / "exclude").write_text("node_modules/\n", encoding="utf-8")
            (path / "node_modules" / "x").mkdir(parents=True)
            (path / "node_modules" / "x" / "index.js").write_text("installed", encoding="utf-8")

        def file_the_new_commit_brings_too(path):
            (path / "extra.txt").write_text("mine", encoding="utf-8")

        def branch(path):
            git("commit", "-q", "--allow-empty", "-m", "mine", cwd=str(path))
            git("branch", "keep", cwd=str(path))

        def stash(path):
            (path / "README.md").write_text("mine", encoding="utf-8")
            git("stash", "-q", cwd=str(path))

        def commit_on_no_branch(path):
            (path / "README.md").write_text("mine", encoding="utf-8")
            git("commit", "-qam", "mine", cwd=str(path))

        def commit_without_a_log(path):
            git("-c", "core.logAllRefUpdates=false", "commit", "-q", "--allow-empty", "-m", "mine", cwd=str(path))
            os.unlink(str(path / ".git" / "logs" / "HEAD"))

        def amended_commit(path):  # as shallow as what sync fetched, it has no parents
            git("commit", "-q", "--amend", "-m", "mine", cwd=str(path))

        def commit_left_behind(path):
            git("commit", "-q", "--allow-empty", "-m", "mine", cwd=str(path))
            git("checkout", "-q", "--detach", self.c1, cwd=str(path))

        def commit_left_behind_with_a_message_in_latin_1(path):
            commit_left_behind(path)
            log = path / ".git" / "logs" / "HEAD"
            log.write_bytes(log.read_bytes().replace(b"mine", b"m\xefne") + b"\t\tcheckout: filler\n" * 60000)  # more than 1 MiB

        def linked_worktree_of_which_the_folder_is_gone(path):
            git("worktree", "add", "-q", "--detach", str(self.tmp / "linked"), cwd=str(path))
            git("commit", "-q", "--allow-empty", "-m", "mine", cwd=str(self.tmp / "linked"))
            helpers.rmtree(self.tmp / "linked")

        def repository_in_a_folder_of_upstream(path):
            git("init", "-q", str(path / "src"))

        def change_that_git_was_told_to_overlook(path):
            git("update-index", "--assume-unchanged", "README.md", cwd=str(path))
            (path / "README.md").write_text("mine", encoding="utf-8")

        def hook(path):
            (path / ".git" / "hooks").mkdir()
            (path / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")

        def script_among_compiled_ones(path):
            (path / "src" / "__pycache__").mkdir()
            (path / "src" / "__pycache__" / "mine.py").write_text("mine", encoding="utf-8")

        named = {new_file: "my notes.txt", ignored_folder: "node_modules/", file_the_new_commit_brings_too: "extra.txt",
                 branch: "refs/heads/keep", stash: "refs/stash", commit_on_no_branch: "commits", commit_without_a_log: "commits",
                 amended_commit: "commits", commit_left_behind: "commits", commit_left_behind_with_a_message_in_latin_1: "commits",
                 linked_worktree_of_which_the_folder_is_gone: ".git/worktrees", repository_in_a_folder_of_upstream: "src/.git/",
                 change_that_git_was_told_to_overlook: "README.md", hook: "hooks", script_among_compiled_ones: "src/__pycache__/"}
        for change, name in named.items():
            with self.subTest(change.__name__):
                src = self.make()
                self.sync(src)
                self.assertEqual(gitops.additions(str(self.dest())), [])
                change(self.dest())
                before, head = self.files(), gitops.head_commit(str(self.dest()))
                res = self.sync(dict(src, pinned_commit=self.c2))
                self.assertEqual((res.status, res.commit), (ss.UPDATED, self.c2), res.message)
                self.assert_whole(self.c2)
                old = self.old_folder()
                self.assertEqual((self.files(old), gitops.head_commit(str(old))), (before, head))
                self.assertIn("the old folder holds more than upstream's files", res.message)
                self.assertIn(name, res.message)
                self.assertIn("is now %s: delete it if you do not need it" % old, res.message)
                self.assertIn(old.name, " ".join(check.message for check in doctor.check_sources(self.layout)[0]))
                self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UP_TO_DATE)
                self.assertEqual(self.folders(), ["alpha", old.name])
                helpers.rmtree(old)
                helpers.rmtree(self.dest())

    def test_what_upstreams_gitignore_names_is_noticed(self):
        src = dict(self.make(), pinned_commit=self.up.commit({".gitignore": "node_modules/\n"}))
        self.sync(src)
        (self.dest() / "node_modules").mkdir()
        (self.dest() / "node_modules" / "mine.js").write_text("mine", encoding="utf-8")
        self.assertIn("(node_modules/)", self.sync(dict(src, pinned_commit=self.c2)).message)
        self.assertTrue((self.old_folder() / "node_modules" / "mine.js").is_file())

    def test_files_outside_the_folders_of_a_sparse_checkout_are_noticed(self):  # git status says nothing about them
        src = self.make(acquisition_method="git_sparse", sparse_paths=["src"])
        self.sync(src)
        (self.dest() / "docs").mkdir()
        (self.dest() / "docs" / "guide.md").write_text("mine", encoding="utf-8")
        self.assertIn("(docs/)", self.sync(dict(src, pinned_commit=self.c2)).message)
        self.assertEqual((self.old_folder() / "docs" / "guide.md").read_text(encoding="utf-8"), "mine")

    def test_so_are_files_in_the_empty_folder_of_a_submodule(self):
        git("update-index", "--add", "--cacheinfo", "160000,%s,vendor/lib" % self.c1, cwd=str(self.up.path))
        git("commit", "-q", "-m", "submodule", cwd=str(self.up.path))
        src = self.make()
        src["pinned_commit"] = git("rev-parse", "HEAD", cwd=str(self.up.path))
        self.sync(src)
        older = dict(src, pinned_commit=self.c1)
        self.assertEqual(gitops.additions(str(self.dest())), [])
        (self.dest() / "vendor" / "lib" / "mine.js").write_text("mine", encoding="utf-8")
        self.assertIn("(vendor/)", self.sync(older).message)

    @unittest.skipUnless(os.name == "posix" and os.geteuid(), "root may read everything")
    def test_a_folder_that_cannot_be_looked_into_is_kept(self):
        src = self.make()
        self.sync(src)
        (self.dest() / "private").mkdir()
        (self.dest() / "private" / "mine.txt").write_text("mine", encoding="utf-8")
        os.chmod(str(self.dest() / "private"), 0)
        self.addCleanup(lambda: [os.chmod(str(p / "private"), 0o700) for p in self.dest().parent.iterdir() if (p / "private").exists()])
        self.assertIn("(private)", self.sync(dict(src, pinned_commit=self.c2)).message)
        os.chmod(str(self.old_folder() / "private"), 0o700)
        self.assertEqual((self.old_folder() / "private" / "mine.txt").read_text(encoding="utf-8"), "mine")

    def test_so_is_one_that_git_cannot_read(self):
        src = self.make()
        self.sync(src)
        with mock.patch.object(gitops, "additions", side_effect=PermissionError(13, "Permission denied")):
            res = self.sync(dict(src, pinned_commit=self.c2))
        self.assertEqual(res.status, ss.UPDATED)
        self.assertIn("the old folder cannot be read ([Errno 13] Permission denied) and is now %s" % self.old_folder(), res.message)

    def test_names_with_other_letters_are_upstreams_too(self):
        names = ["Über uns.txt", "e\u0301t\u00e9/a.txt", "\u30c6\u30b9\u30c8/\U0001f3a8.txt"]
        src = dict(self.make(), pinned_commit=self.up.commit({name: "x" for name in names}))
        self.sync(src)
        self.assertEqual(gitops.additions(str(self.dest())), [])

    @unittest.skipIf(os.name == "nt" or sys.platform == "darwin", "file names are Unicode there")
    def test_so_are_names_that_are_no_text(self):
        os.makedirs(os.fsencode(str(self.up.path)) + b"/caf\xe9")
        for name in (b"/caf\xe9/men\xfc.txt", b"/Icon\r"):
            with open(os.fsencode(str(self.up.path)) + name, "wb") as handle:
                handle.write(b"x")
        src = dict(self.make(), pinned_commit=self.up.commit({}))
        self.sync(src)
        self.assertEqual(gitops.additions(str(self.dest())), [])
        mine = b"/caf\xe9/men\xe9.txt"  # looks the same as upstream's where neither can be shown
        with open(os.fsencode(str(self.dest())) + mine, "wb") as handle:
            handle.write(b"mine")
        res = self.sync(dict(src, pinned_commit=self.c2))
        self.assertIn("(caf?/men?.txt)", res.message)
        self.assertTrue(os.path.isfile(os.fsencode(str(self.old_folder())) + mine))

    def test_the_same_name_in_the_file_systems_spelling_is_upstreams(self):  # as on Windows and macOS
        self.sync(self.make())
        os.rename(str(self.dest() / "docs"), str(self.dest() / "other"))
        os.rename(str(self.dest() / "other"), str(self.dest() / "Docs"))
        with mock.patch.object(gitops, "_status", return_value=[]):
            expected = [] if gitops.core_settings(str(self.dest())).get("ignorecase") == "true" else ["Docs/"]
            self.assertEqual(gitops.additions(str(self.dest())), expected)
            git("config", "core.ignorecase", "true", cwd=str(self.dest()))
            self.assertEqual(gitops.additions(str(self.dest())), [])

    def test_a_folder_with_nothing_but_upstreams_files_goes(self):
        src = self.make()
        self.sync(src)
        (self.dest() / ".DS_Store").write_bytes(b"somebody looked into it")
        (self.dest() / "src" / "__pycache__").mkdir()
        (self.dest() / "src" / "__pycache__" / "x.pyc").write_bytes(b"")
        (self.dest() / "docs" / "empty").mkdir()
        git("fetch", "-q", "origin", cwd=str(self.dest()))  # as editors do by themselves
        git("status", cwd=str(self.dest()))
        (self.dest() / "src" / "a.js").unlink()  # nothing is lost with it
        self.assertEqual(gitops.additions(str(self.dest())), [])
        git("checkout", "-q", "HEAD", "--", "src/a.js", cwd=str(self.dest()))
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).message, "%s -> %s" % (self.c1[:7], self.c2[:7]))
        self.assertEqual(self.folders(), ["alpha"])

    def test_a_download_with_linked_worktrees_stays_where_they_expect_it(self):
        src = self.make()
        self.sync(src)
        linked = self.tmp / "linked"
        git("worktree", "add", "-q", "--detach", str(linked), cwd=str(self.dest()))
        newer = dict(src, pinned_commit=self.c2)
        res = self.sync(newer)
        self.assertEqual((res.status, self.folders()), (ss.BLOCKED, ["alpha"]))
        self.assertIn(linked.name, res.message)
        self.assertEqual(git("rev-parse", "HEAD", cwd=str(linked)), self.c1)  # it still works
        self.assertEqual(self.sync(newer, dry_run=True).status, ss.BLOCKED)
        git("worktree", "remove", str(linked), cwd=str(self.dest()))
        self.assertEqual((self.sync(newer).status, self.folders()), (ss.UPDATED, ["alpha"]))

    def test_a_file_edited_during_the_download_is_not_lost(self):
        src = self.make()
        self.sync(src)
        checkout = ss._checkout

        def meanwhile(*args):
            (self.dest() / "README.md").write_text("mine", encoding="utf-8")
            checkout(*args)

        with mock.patch.object(ss, "_checkout", meanwhile):
            self.assertIn("(README.md)", self.sync(dict(src, pinned_commit=self.c2)).message)
        self.assertEqual((self.old_folder() / "README.md").read_text(encoding="utf-8"), "mine")
        self.assert_whole(self.c2)

    def test_it_needs_the_free_space_of_a_download(self):
        src = self.make()
        self.sync(src)
        for newer in (dict(src, pinned_commit=self.c2), dict(src, acquisition_method="git_sparse", sparse_paths=["src"])):
            res = ss.sync_one(self.layout, newer, ss.SyncOptions(allow_local_urls=True, min_free_mb=10 ** 9))
            self.assertEqual((res.status, res.kind, self.state(src)), (ss.FAILED, "disk", "at_pin"))

    def test_a_folder_in_use_is_named(self):  # Windows does not rename one with an open file in it
        src = self.make()
        self.sync(src)
        with mock.patch.object(ss.os, "rename", side_effect=PermissionError(13, "Access is denied")), mock.patch.object(filelock.time, "sleep"):
            res = self.sync(dict(src, pinned_commit=self.c2))
        self.assertEqual(res.status, ss.FAILED)
        self.assertIn("cannot replace %s (Access is denied); close the programs that use it" % self.dest(), res.message)
        self.assertEqual((self.state(src), self.folders()), ("at_pin", ["alpha"]))

    def test_a_link_inside_the_library_goes_and_what_it_leads_to_stays(self):
        src = self.make()
        self.sync(src)
        elsewhere = self.dest().with_name("elsewhere")
        os.rename(str(self.dest()), str(elsewhere))
        try:
            os.symlink(str(elsewhere), str(self.dest()), target_is_directory=True)
        except OSError:
            self.skipTest("links cannot be made here")
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UPDATED)
        self.assertFalse(self.dest().is_symlink())
        self.assert_whole(self.c2)
        self.assertEqual(self.folders(), ["alpha", "elsewhere"])
        self.assertEqual((elsewhere / "README.md").read_bytes(), b"# one\n")

    def test_where_files_cannot_be_locked_downloads_work_and_no_other_run_is_disturbed(self):
        src = self.make()
        with mock.patch.object(filelock, "_try_lock", side_effect=OSError(95, "not supported")):
            self.sync(src)
            theirs = self.dest().with_name(".alpha.partial-1")
            theirs.mkdir()
            self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UPDATED)
        self.assert_whole(self.c2)
        self.assertEqual(self.folders(), [".alpha.partial-1", "alpha"])

    def test_a_stop_between_the_two_renames_is_undone_by_the_next_sync(self):
        src = self.make()
        self.sync(src)
        os.rename(str(self.dest()), str(self.dest().with_name(".alpha.partial-7-old")))
        self.dest().with_name(".alpha.partial-7").mkdir()
        self.assertEqual(self.sync(src, dry_run=True).status, ss.WOULD_ACQUIRE)  # and changes nothing
        self.assertEqual(self.folders(), [".alpha.partial-7", ".alpha.partial-7-old"])
        self.assertEqual(self.sync(src, offline=True).status, ss.UP_TO_DATE)  # it needs no network
        self.assertEqual((self.state(src), self.folders()), ("at_pin", ["alpha"]))
        os.rename(str(self.dest()), str(self.dest().with_name(".alpha.partial-7-old")))
        helpers.rmtree(self.up.path)  # nothing can be downloaded
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.FAILED)
        self.assertEqual((self.state(src), self.folders()), ("at_pin", ["alpha"]))

    def test_a_stop_after_them_loses_nothing(self):
        src = self.make()
        for mine in (False, True):
            with self.subTest(mine=mine):
                self.sync(src)
                if mine:
                    (self.dest() / "mine.txt").write_text("mine", encoding="utf-8")
                with mock.patch.object(ss, "_retire", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                    self.sync(dict(src, pinned_commit=self.c2))
                self.assertEqual(self.folders(), [".alpha.partial-%d-old" % os.getpid(), "alpha"])
                self.assert_whole(self.c2)
                with mock.patch.object(ss, "eprint") as said:
                    self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UP_TO_DATE)
                if mine:
                    self.assertIn("(mine.txt) and is now %s" % self.old_folder(), said.call_args[0][0])
                    self.assertEqual((self.old_folder() / "mine.txt").read_text(encoding="utf-8"), "mine")
                else:
                    self.assertEqual((self.folders(), said.called), (["alpha"], False))
                    helpers.rmtree(self.dest())

    def test_two_folders_that_are_kept_in_the_same_second_are_both_there(self):
        src = self.make()
        self.sync(src)
        (self.dest() / "mine.txt").write_text("first", encoding="utf-8")
        with mock.patch.object(ss, "_retire", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.sync(dict(src, pinned_commit=self.c2))
        (self.dest() / "mine.txt").write_text("second", encoding="utf-8")
        with mock.patch.object(ss.time, "strftime", return_value="20260102-030405"), mock.patch.object(ss, "eprint"):
            self.assertEqual(self.sync(src).status, ss.UPDATED)
        self.assertEqual(self.folders(), ["alpha", "alpha.old-20260102-030405", "alpha.old-20260102-030405-2"])
        kept = [self.dest().with_name("alpha.old-20260102-030405" + n) / "mine.txt" for n in ("", "-2")]
        self.assertEqual([path.read_text(encoding="utf-8") for path in kept], ["first", "second"])

    def test_an_old_folder_that_is_still_in_use_goes_with_the_next_sync(self):
        src = self.make()
        self.sync(src)
        rename = os.rename

        def in_use(old, new):
            if old.endswith("-old"):
                raise PermissionError(13, "Access is denied")
            rename(old, new)

        with mock.patch.object(ss.os, "rename", in_use), mock.patch.object(filelock.time, "sleep"):
            res = self.sync(dict(src, pinned_commit=self.c2))
        self.assertEqual(res.status, ss.UPDATED)
        self.assertIn("the old folder is still there as %s" % self.dest().with_name(".alpha.partial-%d-old" % os.getpid()), res.message)
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).status, ss.UP_TO_DATE)
        self.assertEqual(self.folders(), ["alpha"])

    @unittest.skipUnless(os.name == "posix", "folders have permissions")
    def test_what_is_deleted_goes_whole_and_nothing_that_a_link_leads_to_is_touched(self):
        precious = self.tmp / "precious"
        precious.write_text("x", encoding="utf-8")
        os.chmod(str(precious), 0o400)
        garbage = self.tmp / "garbage"
        (garbage / "closed" / "deeper").mkdir(parents=True)
        (garbage / "closed" / "deeper" / "file").write_text("x", encoding="utf-8")
        os.symlink(str(precious), str(garbage / "closed" / "link"))
        for folder in ("closed/deeper", "closed", ""):
            os.chmod(str(garbage / folder), 0o500 if folder else 0)
        ss._remove(str(garbage))
        self.assertFalse(garbage.exists())
        self.assertEqual(precious.stat().st_mode & 0o777, 0o400)

    def test_leftovers_of_killed_syncs_are_removed(self):
        src = self.make()
        parent = self.dest().parent
        parent.mkdir(parents=True)
        for name in (".alpha.partial-1/.git", ".alpha.partial-3/.git", ".alphabet.partial-1"):
            (parent / name).mkdir(parents=True)
        precious = self.tmp / "precious"
        precious.mkdir()
        (precious / "keep").write_text("x", encoding="utf-8")
        if os.name == "posix":
            os.symlink(str(precious), str(parent / ".alpha.partial-2"))
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assertEqual(self.folders(), [".alphabet.partial-1", "alpha"])
        self.assertTrue((precious / "keep").exists())


class RetryTests(Base):
    def test_a_connection_lost_in_any_step_starts_the_download_again(self):
        # the files of a sparse source are downloaded by the checkout
        src = self.make(acquisition_method="git_sparse", sparse_paths=["src"])
        real = gitops.run_git
        for verb in ("fetch", "checkout"):
            calls = []

            def flaky(args, *rest, verb=verb, calls=calls, **options):
                if args[0] == verb and "isolated" not in options:
                    calls.append(args)
                    if len(calls) == 1:
                        (Path(options["cwd"]) / ".git" / "index.lock").write_bytes(b"")  # git was killed
                        raise gitops.GitError("lost", 1, "", "network")
                return real(args, *rest, **options)

            with self.subTest(verb), mock.patch.object(gitops, "run_git", flaky):
                res = ss.sync_one(self.layout, src, ss.SyncOptions(allow_local_urls=True, min_free_mb=1, retries=2, sleep=lambda s: None))
            self.assertEqual((res.status, len(calls), self.state(src)), (ss.ACQUIRED, 2, "at_pin"), res.message)
            helpers.rmtree(self.dest())

    def test_a_commit_that_upstream_no_longer_has_is_said_to_be_gone(self):
        res = self.sync(dict(self.make(), pinned_commit="f" * 40))
        self.assertEqual((res.status, res.kind), (ss.FAILED, "not_found"))
        self.assertIn("commit fffffff is no longer in", res.message)
        self.assertIn("--update", res.message)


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
            self.assertEqual(gitops.head_commit(str(self.dest("s0"))), self.c1 if commit == self.c2 else None)
            done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60, env=helpers.cli_env(self.layout.root))
            self.assertEqual(done.returncode, 0, done.stdout)
            self.assertEqual(gitops.head_commit(str(self.dest("s0"))), commit)
            self.assertEqual([p.name for p in self.layout.sources_dir.iterdir()], ["s0"])

    def test_ctrl_c_once_an_update_is_in_place_leaves_a_folder_that_doctor_and_the_next_sync_know(self):
        started = self.tmp / "started"
        argv, env = self.fake_git(": > %s; exec sleep 25" % shlex.quote(str(started)), "for-each-ref")  # which looks into the old folder
        argv = argv[:4] + ["s0"] + argv[5:]  # instead of --all
        real_git = helpers.cli_env(self.layout.root)
        self.assertEqual(subprocess.run(argv, stdout=subprocess.DEVNULL, timeout=60, env=real_git).returncode, 0)
        (self.dest("s0") / "notes.txt").write_text("mine", encoding="utf-8")
        helpers.make_toolkit(self.tmp, sources=[make_source("s0", url=self.up.url, pinned_commit=self.c2)])
        proc = self.start(argv, env)
        self.until(started, proc)
        os.killpg(proc.pid, signal.SIGINT)
        _, err = proc.communicate(timeout=20)
        self.assertEqual((proc.returncode, err), (130, b"interrupted\n"))
        self.assertEqual(ss.read_lock(self.layout)["sources"]["s0"]["commit"], self.c2)
        old = ".s0.partial-%d-old" % proc.pid
        self.assertEqual(sorted(p.name for p in self.layout.sources_dir.iterdir()), [old, "s0"])
        _, stopped = doctor.check_sources(self.layout)[0]
        self.assertEqual((stopped.level, old in stopped.message, "sources sync s0" in stopped.hint), (doctor.WARN, True, True))
        done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, env=real_git)
        self.assertEqual(done.returncode, 0)
        kept, = [p for p in self.layout.sources_dir.iterdir() if p.name != "s0"]
        self.assertIn(str(kept).encode(), done.stderr)
        self.assertEqual((kept / "notes.txt").read_text(encoding="utf-8"), "mine")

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
            ("[core]\n\tsymlinks = false\n\tignoreStat = true\n", {}),
            ("[init]\n\tdefaultObjectFormat = sha256\n\tdefaultRefFormat = reftable\n", {"GIT_DEFAULT_HASH": "sha256", "GIT_DEFAULT_REF_FORMAT": "reftable"}),
        ]
        blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], input=b"src/a.js", stdout=subprocess.PIPE, cwd=str(self.up.path), check=True).stdout.decode().strip()
        git("update-index", "--add", "--cacheinfo", "120000,%s,link.js" % blob, cwd=str(self.up.path))
        git("commit", "-q", "-m", "a link", cwd=str(self.up.path))
        pin, newer = git("rev-parse", "HEAD", cwd=str(self.up.path)), self.up.commit({"new.txt": "x"})
        for number, (text, env) in enumerate(cases):
            with self.subTest(text=text), self.with_config(text, env):
                src = dict(self.make(local_path="copy%d" % number), pinned_commit=pin)
                self.assertEqual(self.sync(src).status, ss.ACQUIRED)
                self.assertEqual((self.dest("copy%d" % number) / "README.md").read_bytes(), b"# one\n")
                self.assertEqual(self.state(src), "at_pin")
                src["pinned_commit"] = newer
                res = self.sync(src)
                self.assertEqual((res.status, res.message.count("old folder")), (ss.UPDATED, 0), res.message)
                self.assertEqual(self.state(src), "at_pin")

    def test_files_are_as_upstream_committed_them_whatever_its_attributes_ask_for(self):
        contents = {"run.bat": b"one\r\ntwo\r\n", "unix.bat": b"one\ntwo\n", "a.wide": b"plain\n", "id.md": b"$Id: 1 $\n"}
        attributes = "*.bat text eol=crlf\n*.wide working-tree-encoding=UTF-16LE\n*.md ident\n"
        self.up.commit({".gitattributes": attributes})
        for name, content in contents.items():  # as a web editor or another program commits them, unconverted
            blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], input=content, stdout=subprocess.PIPE, cwd=str(self.up.path), check=True).stdout.decode().strip()
            git("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, name), cwd=str(self.up.path))
        git("commit", "-q", "-m", "files", cwd=str(self.up.path))
        src = dict(self.make(), pinned_commit=git("rev-parse", "HEAD", cwd=str(self.up.path)))
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assertEqual({name: self.files()[name] for name in contents}, contents)
        self.assertEqual((self.state(src), gitops.additions(str(self.dest()))), ("at_pin", []))
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).message.count("old folder"), 0)

    def test_a_download_of_version_020_is_judged_by_the_attributes_it_was_made_with(self):
        src = dict(self.make(), pinned_commit=self.up.commit({".gitattributes": "*.bat text eol=crlf\n", "run.bat": "one\ntwo\n"}))
        self.sync(src)
        (self.dest() / ".git" / "info" / "attributes").write_text("* -filter\n", encoding="utf-8")
        (self.dest() / "run.bat").unlink()
        git("checkout", "-q", "HEAD", "--", "run.bat", cwd=str(self.dest()))
        self.assertEqual((self.dest() / "run.bat").read_bytes(), b"one\r\ntwo\r\n")
        self.assertEqual((self.state(src), gitops.additions(str(self.dest()))), ("at_pin", []))
        self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).message.count("old folder"), 0)
        self.assertNotIn("alpha.old", " ".join(p.name for p in self.dest().parent.iterdir()))

    def test_a_filter_of_the_user_under_a_name_that_upstream_uses_changes_nothing(self):
        config = '[filter "upper"]\n\tsmudge = tr a-z A-Z\n\tclean = tr A-Z a-z\n\trequired = true\n'
        pin = self.up.commit({".gitattributes": "*.md filter=upper\n[attr]big filter=upper\n*.bin big\n", "a.bin": "small"})
        for overrides in ({}, {"acquisition_method": "git_sparse", "sparse_paths": ["docs"]}):
            with self.subTest(overrides), self.with_config(config):
                src = dict(self.make(**overrides), pinned_commit=pin)
                self.assertEqual(self.sync(src).status, ss.ACQUIRED)
                self.assertEqual((self.files()["docs/guide.md"], self.files()["a.bin"]), (b"g", b"small"))
                self.assertEqual((self.state(src), gitops.additions(str(self.dest()))), ("at_pin", []))
                self.assertEqual(git("status", "--porcelain", cwd=str(self.dest())), "")  # the user's git says the same
                self.assertEqual(self.sync(dict(src, pinned_commit=self.c2)).message.count("old folder"), 0)
                helpers.rmtree(self.dest())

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
    def test_the_message_names_the_files_that_were_changed(self):
        src = self.make()
        self.sync(src)
        for name in ("README.md", "docs/guide.md", "src/a.js", "my dir/file name.txt"):
            (self.dest() / name).write_text("changed", encoding="utf-8")
        self.assertIn("4 locally modified file(s) in %s: README.md, docs/guide.md, my dir/file name.txt and 1 more;" % self.dest(), self.sync(src).message)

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
        self.assertIn((self.dest() / ".git" / "index").as_posix(), problem.replace("\\", "/"))  # not a temporary copy
        res = self.sync(src)
        self.assertEqual(res.status, ss.FAILED)
        self.assertIn("move %s away and sync again" % self.dest(), res.message)  # it may hold something of the user's

    def test_status_looks_again_when_a_sync_replaces_what_it_reads(self):
        src = self.make()
        self.sync(src)
        look = ss._local_state
        moments = {"unreadable": lambda: None,  # no sync at all
                   "missing": lambda: helpers.rmtree(self.dest()),
                   "off_pin": lambda: self.sync(dict(src, pinned_commit=self.c2))}
        for expected, happens in moments.items():
            seen = []

            def meanwhile(*args, seen=seen, happens=happens):
                seen.append(1)
                if len(seen) == 1:
                    happens()
                    return {"state": "unreadable", "problem": "half of the one, half of the other"}
                return look(*args)

            with self.subTest(expected), mock.patch.object(ss, "_local_state", meanwhile):
                self.assertEqual(self.state(src), expected)
            self.sync(src)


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

    def test_the_folders_are_read_as_git_writes_them(self):
        names = ["a b", "deep/er/still", "deep/other", "[slug]", "ümlaut"] + (["a*b", "wh?t"] if os.name == "posix" else [])
        src = dict(self.sparse(*names), pinned_commit=self.up.commit({"%s/file.txt" % name: "x" for name in names}))
        self.assertEqual(self.sync(src).status, ss.ACQUIRED)
        self.assertEqual(gitops.sparse_list(str(self.dest())), sorted(names))
        self.assertEqual({p for p in self.files() if "/" in p}, {"%s/file.txt" % name for name in names})
        self.assertEqual(self.sync(src).status, ss.UP_TO_DATE)

    def test_another_choice_of_folders_reaches_the_index_and_the_checks(self):
        src = self.sparse("src")
        self.sync(src)
        self.assertEqual([f["path"] for f in ix.refresh(self.layout)["sources"]["alpha"]["files"]], ["README.md", "src/a.js"])
        self.assertIsNone(catalog.stale_checkout(self.dest(), src))
        src = self.sparse("docs")
        self.assertIn("other folders", catalog.stale_checkout(self.dest(), src))
        self.assertEqual(ix.out_of_step(self.layout, [src], ix.load_index(self.layout)), [])  # it describes what is there
        self.sync(src)
        self.assertIsNone(catalog.stale_checkout(self.dest(), src))
        self.assertEqual([f["path"] for f in ix.refresh(self.layout)["sources"]["alpha"]["files"]], ["README.md", "docs/guide.md"])

    def test_the_repository_says_itself_that_it_is_a_partial_clone(self):
        self.sync(self.sparse("src"))  # git before 2.27 refuses "fetch --filter" otherwise
        with mock.patch.object(ss, "_checkout", side_effect=KeyboardInterrupt), mock.patch.object(ss, "_remove"), self.assertRaises(KeyboardInterrupt):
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
        head = self.dest() / ".git" / "HEAD"
        commit = head.read_bytes()
        head.write_bytes(b"ref: refs/heads/gone\n")
        for there in (True, False):
            with mock.patch.object(gitops, "git_executable", gitops.git_executable if there else lambda: None):
                (level, message, hint), = said()
                self.assertEqual((level, "cannot be read: cannot read the checked-out commit" in message), (doctor.FAIL, True))
        head.write_bytes(commit)
        for name in ("left-behind", ".other.partial-1"):
            (self.layout.sources_dir / name).mkdir()
        self.assertEqual([(level, "left-behind" in message, ".other.partial-1" in message) for level, message, _ in said()], [(doctor.INFO, True, True)])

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
