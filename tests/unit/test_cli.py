"""End-to-end tests of the real command line (subprocess) - help, exit codes and the main flows."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import helpers
from tests.helpers import make_pattern, run_cli
import doctor

COMMANDS = [
    [], ["setup"], ["sources"], ["sources", "list"], ["sources", "sync"], ["sources", "status"], ["sources", "show"], ["index"], ["index", "build"],
    ["search"], ["recommend"], ["read"], ["catalog"], ["catalog", "validate"], ["licenses"], ["licenses", "check"], ["licenses", "scan"], ["licenses", "report"],
    ["doctor"], ["tokens"], ["config"], ["config", "show"], ["config", "init"], ["eval"], ["contrast"], ["package-skill"],
]


class HelpTests(unittest.TestCase):
    def test_every_command_has_help_and_exits_zero(self):
        for cmd in COMMANDS:
            with self.subTest(cmd=" ".join(cmd) or "(root)"):
                code, out, err = run_cli(cmd + ["--help"])
                self.assertEqual(code, 0, err)
                self.assertIn("usage:", out)

    def test_version(self):
        code, out, _ = run_cli(["--version"])
        self.assertEqual(code, 0)
        self.assertRegex(out, r"design-sensei \d+\.\d+\.\d+")

    def test_usage_errors_exit_2(self):
        for argv in (["nonsense"], ["sources", "nonsense"], ["search", "--max-gpu", "huge"], ["sources", "sync", "--jobs", "x"]):
            with self.subTest(argv=argv):
                self.assertEqual(run_cli(argv)[0], 2)

    def test_no_arguments_prints_usage_and_fails_with_usage_code(self):
        code, _, err = run_cli([])
        self.assertEqual(code, 2)

    def test_readme_documents_only_real_commands(self):
        readme = (helpers.ROOT / "README.md")
        if not readme.exists():
            self.skipTest("README.md not written yet")
        import re
        text = readme.read_text(encoding="utf-8")
        known = {" ".join(c) for c in COMMANDS if c}
        for line in re.findall(r"^\s*(?:\$ )?(?:\./bin/)?design-sensei ((?:[a-z]+(?:-[a-z]+)?)(?: (?:list|sync|status|show|build|validate|check|scan|report|init))?)", text, re.MULTILINE):
            self.assertIn(line.strip(), known, "README mentions an unknown command: %s" % line)


class FlowTests(helpers.TempDirTest):
    def env(self):
        return {"DESIGN_SENSEI_HOME": str(self.tmp / "lib home")}

    def test_doctor_json_and_exit_code(self):
        code, out, err = run_cli(["doctor", "--json"], self.env())
        data = json.loads(out)
        self.assertIn("summary", data)
        self.assertEqual(code, 1 if data["summary"]["failures"] else 0, err)

    def test_setup_light_creates_library_and_does_not_download(self):
        code, out, err = run_cli(["setup"], self.env())
        self.assertEqual(code, 0, out + err)
        self.assertTrue((self.tmp / "lib home" / "sources").is_dir())
        self.assertEqual(list((self.tmp / "lib home" / "sources").iterdir()), [])
        self.assertIn("light setup", out)
        self.assertIn("design-sensei doctor", out)

    def test_setup_rejects_unknown_sources_and_offline_full_reports_environment_problem(self):
        self.assertEqual(run_cli(["setup", "--sources", "nope"], self.env())[0], 2)
        code, out, _ = run_cli(["setup", "--sources", "lenis", "--offline"], self.env())
        self.assertEqual(code, 4)
        self.assertIn("skipped_offline", out)

    def test_setup_stays_off_the_network_when_the_settings_or_the_environment_say_so(self):
        setup = ["setup", "--sources", "lenis"]
        code, out, _ = run_cli(setup, dict(self.env(), DESIGN_SENSEI_OFFLINE="1"))
        self.assertEqual((code, "skipped_offline" in out), (4, True), out)
        (self.tmp / "lib home" / "config.yaml").write_text("source_acquisition_mode: offline\n", encoding="utf-8")
        code, out, _ = run_cli(setup, self.env())
        self.assertEqual((code, "skipped_offline" in out), (4, True), out)

    def test_setup_stops_at_an_invalid_catalog_and_creates_nothing(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern("one", source_ids=["ghost"])])
        code, out, err = run_cli(["setup"], self.env(), root=layout.root)
        self.assertEqual(code, 1, out)
        self.assertIn("the catalog is invalid", err)
        self.assertFalse((self.tmp / "lib home").exists())

    @unittest.skipUnless(os.name == "posix", "needs an executable bit")
    def test_doctor_reports_a_launcher_that_cannot_run(self):
        layout = helpers.make_toolkit(self.tmp)
        (layout.root / "bundle.json").write_text("{}\n", encoding="utf-8")
        launcher = layout.skill_dir / "scripts" / "design-sensei"
        launcher.parent.mkdir()
        launcher.write_text("#!/bin/sh\n", encoding="utf-8")
        for mode, reported in ((0o644, True), (0o755, False)):
            launcher.chmod(mode)
            with self.subTest(oct(mode)):
                self.assertEqual("not executable" in " ".join(c.message for c in doctor.check_bundle(layout)), reported)

    def test_doctor_reports_broken_settings(self):
        layout = helpers.make_toolkit(self.tmp)
        layout.home.mkdir()
        for text, level in (("motion_intensity: 99\n", doctor.FAIL), ("motion_intensity: 9\n", doctor.OK)):
            layout.user_config_path.write_text(text, encoding="utf-8")
            self.assertEqual([c.level for c in doctor.check_config(layout)], [level])

    def test_setup_usage_errors(self):
        for extra in (["--sources", ""], ["--sources", " , "], ["--full", "--offline", "--online"]):
            with self.subTest(extra=extra):
                self.assertEqual(run_cli(["setup"] + extra, self.env())[0], 2)

    def test_search_finds_real_catalog_content(self):
        code, out, _ = run_cli(["search", "smooth scroll", "--json", "--limit", "3"], self.env())
        self.assertEqual(code, 0)
        data = json.loads(out)
        if data["count"] == 0:
            self.skipTest("pattern catalog is still empty")
        self.assertTrue(all("reuse" in r for r in data["results"]))

    def test_sources_list_counts_the_patterns_citing_each_source(self):
        code, out, err = run_cli(["sources", "list", "--json"])
        self.assertEqual(code, 0, err)
        counts = {s["id"]: s["pattern_count"] for s in json.loads(out)}
        self.assertGreater(max(counts.values()), 1)
        for sid in (max(counts, key=counts.get), min(counts, key=counts.get)):
            shown = json.loads(run_cli(["sources", "show", sid, "--json"])[1])
            self.assertEqual(counts[sid], len(shown["pattern_ids"]), sid)

    def test_config_init_and_show(self):
        project = self.tmp / "my project"
        project.mkdir()
        code, out, _ = run_cli(["config", "init", "--project", str(project)], self.env())
        self.assertEqual(code, 0)
        self.assertTrue((project / ".design-sensei.yaml").is_file())
        self.assertEqual(run_cli(["config", "init", "--project", str(project)], self.env())[0], 1)  # refuses to overwrite
        (project / ".design-sensei.yaml").write_text("motion_intensity: 2\n")
        code, out, _ = run_cli(["config", "show", "--project", str(project), "--json"], self.env())
        data = json.loads(out)
        self.assertEqual((data["config"]["motion_intensity"], data["origins"]["motion_intensity"]), (2, "project"))
        (project / ".design-sensei.yaml").write_text("motion_intensity: 99\n")
        self.assertEqual(run_cli(["config", "show", "--project", str(project)], self.env())[0], 1)

    def test_catalog_validate_exit_codes_on_a_broken_toolkit(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()])
        env = dict(self.env(), DESIGN_SENSEI_ROOT=str(layout.root))
        self.assertEqual(run_cli(["catalog", "validate"], env)[0], 0)
        (layout.root / "catalog" / "patterns.yaml").write_text("schema_version: 1\npatterns:\n  - id: Bad Id\n")
        code, out, _ = run_cli(["catalog", "validate"], env)
        self.assertEqual(code, 1)
        self.assertIn("ERROR", out)

    def test_missing_toolkit_is_a_clean_error(self):
        code, _, err = run_cli(["doctor"], {"DESIGN_SENSEI_ROOT": str(self.tmp)})
        self.assertEqual(code, 1)
        self.assertIn("catalog", err)
        self.assertNotIn("Traceback", err)

    def test_no_option_names_another_toolkit(self):
        """Some commands are approved in advance with any option, and a catalog says which hosts to contact."""
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()])
        for argv in (["sources", "status", "--check-upstream"], ["sources", "show", "alpha"], ["read", "demo-pattern"], ["search", "demo"], ["recommend", "demo"], ["doctor"]):
            with self.subTest(argv):
                code, _, err = run_cli(argv + ["--root", str(layout.root)], self.env())
                self.assertEqual(code, 2, err)
                self.assertIn("unrecognized arguments: --root", err)

    def test_works_from_paths_with_spaces(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()])
        code, out, err = run_cli(["search", "demo", "--home", str(layout.home)], root=layout.root)
        self.assertEqual(code, 0, err)
        self.assertIn("demo-pattern", out)


def launcher_argv(path):
    """Windows cannot execute a shebang script, so run it with the interpreter there."""
    return [sys.executable, str(path)] if os.name == "nt" else [str(path)]


class ProjectMetadataTests(unittest.TestCase):
    def test_pyproject_version_matches_the_package(self):
        text = (helpers.ROOT / "pyproject.toml").read_text(encoding="utf-8")
        from dslib import __version__
        self.assertIn('\nversion = "%s"\n' % __version__, text, "bump pyproject.toml together with dslib.__version__")


class LauncherTests(unittest.TestCase):
    def test_windows_launcher_is_next_to_the_unix_one(self):
        text = (helpers.ROOT / "bin" / "design-sensei.cmd").read_bytes()
        self.assertIn(b"\"%~dp0design-sensei\" %*", text)
        # cmd.exe looks in the current folder first: a project could ship its own py.bat
        self.assertLess(text.index(b"NoDefaultCurrentDirectoryInExePath=1"), text.index(b"where $PATH:py"))
        self.assertEqual(text.count(b"\n"), text.count(b"\r\n"), "cmd.exe needs CRLF line endings (.gitattributes)")

    @unittest.skipUnless(os.name == "nt", "cmd.exe launcher")
    def test_windows_launcher_runs(self):
        proc = subprocess.run([str(helpers.ROOT / "bin" / "design-sensei.cmd"), "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("design-sensei", proc.stdout)

    @unittest.skipUnless(os.name == "nt", "cmd.exe launcher")
    def test_windows_launcher_never_runs_programs_from_the_current_folder(self):
        system32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
        paths = {"with the py launcher": os.environ["PATH"],
                 "without it": os.pathsep.join([os.path.dirname(sys.executable), system32])}
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("py.bat", "python.bat"):
                Path(tmp, name).write_bytes(b"@echo PLANTED\r\n")
            for label, search in paths.items():
                with self.subTest(label):
                    proc = subprocess.run([str(helpers.ROOT / "bin" / "design-sensei.cmd"), "--version"], cwd=tmp,
                                          env=dict(os.environ, PATH=search), stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                    self.assertNotIn("PLANTED", proc.stdout + proc.stderr)
                    self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_launchers_are_executable_and_run(self):
        for rel in ("bin/design-sensei", "skills/design-sensei/scripts/design-sensei"):
            path = helpers.ROOT / rel
            with self.subTest(rel=rel):
                self.assertTrue(os.access(str(path), os.X_OK), "%s must be executable" % rel)
                proc = subprocess.run(launcher_argv(path) + ["--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("design-sensei", proc.stdout)

    def test_skill_launcher_follows_symlinks_to_the_toolkit(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="linked skill ") as tmp:
            link = os.path.join(tmp, "design-sensei")
            os.symlink(str(helpers.ROOT / "skills" / "design-sensei"), link)
            proc = subprocess.run(launcher_argv(os.path.join(link, "scripts", "design-sensei")) + ["--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_skill_launcher_copied_alone_explains_what_to_do(self):
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory(prefix="copied skill ") as tmp:
            dest = os.path.join(tmp, "design-sensei")
            shutil.copytree(str(helpers.ROOT / "skills" / "design-sensei"), dest)
            env = {k: v for k, v in os.environ.items() if k not in ("DESIGN_SENSEI_ROOT",)}
            env["HOME"] = env["USERPROFILE"] = tmp  # no ~/.design-sensei/toolkit
            proc = subprocess.run(launcher_argv(os.path.join(dest, "scripts", "design-sensei")) + ["doctor"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=env)
            self.assertEqual(proc.returncode, 4)
            self.assertIn("cannot find the toolkit", proc.stderr)
            self.assertIn("DESIGN_SENSEI_ROOT", proc.stderr)
            env["DESIGN_SENSEI_ROOT"] = str(helpers.ROOT)
            proc = subprocess.run(launcher_argv(os.path.join(dest, "scripts", "design-sensei")) + ["--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)


class TableTests(unittest.TestCase):
    def test_a_cell_cannot_send_terminal_escapes_or_break_the_row(self):
        from dslib.cli import format_table
        text = format_table([["alpha", "https://example.invalid/\x1b]0;pwned\x07\nnext"]], ["ID", "REMOTE"])
        self.assertNotIn("\x1b", text)
        self.assertEqual(len(text.splitlines()), 3)


if __name__ == "__main__":
    unittest.main()
