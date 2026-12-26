import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from dslib import gitops
from dslib import paths
from dslib.paths import LayoutError, find_project_config, resolve_layout


class LayoutTests(helpers.TempDirTest):
    def test_flag_beats_env_beats_dev_checkout(self):
        layout = helpers.make_toolkit(self.tmp)
        env = {"DESIGN_SENSEI_ROOT": str(layout.root), "DESIGN_SENSEI_HOME": str(self.tmp / "from env")}
        self.assertEqual(resolve_layout(home=str(self.tmp / "from flag"), env=env).home.name, "from flag")
        self.assertEqual(resolve_layout(env=env).home.name, "from env")

    def test_dev_checkout_uses_repo_as_home(self):
        layout = helpers.make_toolkit(self.tmp)
        (layout.root / ".git").mkdir()
        resolved = resolve_layout(env={"DESIGN_SENSEI_ROOT": str(layout.root)})
        self.assertEqual(resolved.home, layout.root.resolve())
        self.assertIn("development checkout", resolved.home_reason)
        self.assertEqual(resolved.sources_dir, layout.root.resolve() / "sources")

    def test_installed_plugin_uses_user_library(self):
        layout = helpers.make_toolkit(self.tmp)
        resolved = resolve_layout(env={"DESIGN_SENSEI_ROOT": str(layout.root)})
        self.assertEqual(resolved.home, Path.home() / ".design-sensei")

    def test_missing_catalog_is_a_clear_error(self):
        with self.assertRaises(LayoutError) as ctx:
            resolve_layout(env={"DESIGN_SENSEI_ROOT": str(self.tmp)})
        self.assertIn("DESIGN_SENSEI_ROOT", str(ctx.exception))

    def test_an_account_without_a_home_folder_is_told_what_to_set(self):
        env = {"DESIGN_SENSEI_ROOT": str(helpers.make_toolkit(self.tmp).root)}
        with mock.patch.object(Path, "home", side_effect=RuntimeError("no home")):
            with self.assertRaises(LayoutError) as ctx:
                resolve_layout(env=env)
            self.assertIn("DESIGN_SENSEI_HOME", str(ctx.exception))
            self.assertEqual(resolve_layout(env=dict(env, DESIGN_SENSEI_HOME=str(self.tmp / "own"))).home.name, "own")
        with self.assertRaises(LayoutError):
            resolve_layout(home="~no-such-user-here/x", env=env)

    def test_paths_with_spaces(self):
        layout = helpers.make_toolkit(self.tmp)
        self.assertIn(" ", str(layout.root))
        self.assertIn(" ", str(layout.home))
        self.assertEqual(layout.source_path({"id": "x", "local_path": "my dir"}), layout.sources_dir / "my dir")

    def test_project_config_discovery_walks_up(self):
        project = self.tmp / "proj"
        (project / "a" / "b").mkdir(parents=True)
        (project / ".git").mkdir()
        (project / ".design-sensei.yaml").write_text("motion_intensity: 3\n")
        self.assertEqual(find_project_config(project / "a" / "b"), (project / ".design-sensei.yaml").resolve())

    def test_pattern_files_include_drop_ins_sorted(self):
        layout = helpers.make_toolkit(self.tmp, pattern_files={"b.yaml": [], "a.yaml": []})
        names = [p.name for p in layout.pattern_files()]
        self.assertEqual(names, ["patterns.yaml", "a.yaml", "b.yaml"])


class ProjectBoundaryTests(helpers.TempDirTest):
    """A .design-sensei.yaml outside the project must never apply to it."""

    def config(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / ".design-sensei.yaml"
        path.write_text("motion_intensity: 3\n", encoding="utf-8")
        return path.resolve()

    def home(self, path):
        return mock.patch.object(Path, "home", return_value=path)

    def test_nothing_above_a_git_root_is_read(self):
        self.config(self.tmp / "outer")
        for kind in ("folder", "file"):  # worktrees and submodules have a .git file
            with self.subTest(git=kind):
                repo = self.tmp / "outer" / kind
                (repo / "a" / "b").mkdir(parents=True)
                if kind == "folder":
                    (repo / ".git").mkdir()
                else:
                    (repo / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
                self.assertIsNone(find_project_config(repo / "a" / "b"))
                own = self.config(repo)
                self.assertEqual(find_project_config(repo / "a" / "b"), own)
                self.assertEqual(paths.repository_root(repo / "a" / "b"), repo)

    def test_without_git_the_search_stops_at_home(self):
        self.config(self.tmp)  # above home
        home = self.tmp / "home"
        (home / "work" / "app").mkdir(parents=True)
        with self.home(home):
            self.assertIsNone(find_project_config(home / "work" / "app"))
            self.assertIsNone(paths.repository_root(home / "work" / "app"))
            own = self.config(home)
            self.assertEqual(find_project_config(home / "work" / "app"), own)

    def test_outside_home_and_git_only_the_directory_itself_is_read(self):
        self.config(self.tmp)
        (self.tmp / "sub").mkdir()
        with self.home(self.tmp / "home"):
            self.assertIsNone(find_project_config(self.tmp / "sub"))
            own = self.config(self.tmp / "sub")
            self.assertEqual(find_project_config(self.tmp / "sub"), own)

    def test_the_file_system_root_is_never_searched(self):
        root = Path(self.tmp.anchor)
        self.assertEqual(paths.project_scope(root), [])
        self.assertIsNone(paths.repository_root(root))
        for start in (self.tmp, self.tmp / "a" / "b"):
            self.assertNotIn(root, paths.project_scope(start.resolve()))


class GitOpsTests(unittest.TestCase):
    def test_git_never_asks_for_a_password(self):
        with mock.patch.dict(os.environ, {"GIT_TERMINAL_PROMPT": "1", "GIT_ASKPASS": "/usr/bin/ksshaskpass"}):
            env = gitops._env(None, False)
        self.assertEqual((env["GIT_TERMINAL_PROMPT"], env["GIT_ASKPASS"], env["GCM_INTERACTIVE"]), ("0", "true", "never"))

    def test_classify_error(self):
        self.assertEqual(gitops.classify_error("fatal: unable to access 'x': Could not resolve host: github.com"), "network")
        self.assertEqual(gitops.classify_error("fatal: unable to access 'https://github.com/a/b/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL"), "network")
        self.assertEqual(gitops.classify_error("error: RPC failed; curl 56 GnuTLS recv error (-54): Error in the pull function."), "network")
        self.assertEqual(gitops.classify_error("ssh: connect to host github.com port 22: Connection refused\nfatal: Could not read from remote repository."), "network")
        self.assertEqual(gitops.classify_error("fatal: unable to access '/etc/gitconfig': Permission denied"), "git_error")  # nothing to wait for
        self.assertEqual(gitops.classify_error("fatal: repository 'x' not found"), "not_found")
        for name in ("tls-demo", "ssl-ui", "certificates", "timed out", "early eof"):  # a name says nothing about what went wrong
            self.assertEqual(gitops.classify_error("remote: Repository not found.\nfatal: repository 'https://github.com/a/%s/' not found" % name), "not_found", name)
        self.assertEqual(gitops.classify_error("fatal: could not read Username for 'https://github.com': terminal prompts disabled"), "auth")
        self.assertEqual(gitops.classify_error("error: something odd"), "git_error")
        self.assertEqual(gitops.classify_error("fatal: unable to access 'x': SSL certificate problem: unable to get local issuer certificate"), "certificate")
        self.assertEqual(gitops.classify_error("fatal: cannot create directory at 'x': No space left on device"), "disk")
        self.assertEqual(gitops.classify_error("fetch-pack: unexpected disconnect while reading sideband packet"), "network")
        self.assertEqual(gitops.classify_error("fatal: remote error: upload-pack: not our ref " + "f" * 40), "not_found")
        for status, kind in (("403", "auth"), ("404", "not_found"), ("429", "network"), ("500", "network"), ("503", "network")):
            self.assertEqual(gitops.classify_error("fatal: unable to access 'https://github.com/a/b/': The requested URL returned error: " + status), kind, status)

    def test_an_error_message_is_the_line_that_says_what_went_wrong(self):
        self.assertEqual(gitops._reason("fatal: '/x' does not appear to be a git repository\nfatal: Could not read from remote repository.\n\n"
                                        "Please make sure you have the correct access rights\nand the repository exists."), "'/x' does not appear to be a git repository")
        self.assertEqual(gitops._reason("warning: w\nerror: unable to write file a.js\nAborting"), "unable to write file a.js")
        self.assertEqual((gitops._reason("something else"), gitops._reason("")), ("something else", ""))

    def test_a_commit_id_has_forty_digits(self):
        self.assertEqual([gitops.is_commit_id(c) for c in ("a" * 40, "a" * 39, "a" * 41, "a" * 64, "A" * 40, "a" * 40 + "\n")], [True] + [False] * 5)

    def test_retries_transient_then_succeeds(self):
        calls = []
        delays = []

        def op():
            calls.append(1)
            if len(calls) < 3:
                raise gitops.GitError("net", 1, "", "network")
            return "ok"

        self.assertEqual(gitops.with_retries(op, attempts=3, base_delay=1.0, sleep=delays.append), "ok")
        self.assertEqual(len(calls), 3)
        self.assertEqual(delays, [1.0, 2.0])

    def test_retries_stop_on_permanent_error(self):
        calls = []

        def op():
            calls.append(1)
            raise gitops.GitError("nope", 1, "", "not_found")

        with self.assertRaises(gitops.GitError):
            gitops.with_retries(op, attempts=3, sleep=lambda s: None)
        self.assertEqual(len(calls), 1)

    def test_retries_give_up_after_attempts(self):
        calls = []

        def op():
            calls.append(1)
            raise gitops.GitError("net", 1, "", "network")

        with self.assertRaises(gitops.GitError):
            gitops.with_retries(op, attempts=2, sleep=lambda s: None)
        self.assertEqual(len(calls), 2)

    def test_normalize_url(self):
        self.assertEqual(gitops.normalize_url("https://GitHub.com/A/B.git/"), "https://github.com/a/b")
        self.assertEqual(gitops.normalize_url("https://github.com/a/b"), gitops.normalize_url("https://github.com/A/B.git"))

    def test_git_is_never_taken_from_the_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            planted = Path(tmp) / ("git.exe" if os.name == "nt" else "git")
            planted.write_text("#!/bin/sh\n", encoding="utf-8")
            planted.chmod(0o755)
            before = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch.dict(os.environ, {"PATH": os.pathsep.join([".", ""])}):
                    self.assertIsNone(gitops.git_executable())
                with mock.patch.dict(os.environ, {"PATH": tmp}):
                    self.assertEqual(os.path.normcase(gitops.git_executable()), os.path.normcase(os.path.join(tmp, planted.name)))
            finally:
                os.chdir(before)

    def test_missing_git_raises_clear_error(self):
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = ""
        try:
            self.assertIsNone(gitops.git_executable())
            with self.assertRaises(gitops.GitError) as ctx:
                gitops.run_git(["--version"])
            self.assertEqual(ctx.exception.kind, "missing_git")
        finally:
            os.environ["PATH"] = old


if __name__ == "__main__":
    unittest.main()
