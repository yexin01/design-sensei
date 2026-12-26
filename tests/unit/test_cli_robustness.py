"""No command may print a Python traceback for a user error, on any terminal encoding."""

import io
import json
import os
import re
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tests import helpers
import design_sensei
from dslib import cli, yamlite

ENTRY = str(helpers.SCRIPTS / "design_sensei.py")


def run_bytes(argv, encoding=None, env=None):
    """Run the real CLI and return (exit code, stdout bytes, stderr text)."""
    full = dict(os.environ)
    for key in ("DESIGN_SENSEI_HOME", "DESIGN_SENSEI_ROOT", "DESIGN_SENSEI_DEBUG", "PYTHONIOENCODING", "PYTHONUTF8"):
        full.pop(key, None)
    if encoding:
        full["PYTHONIOENCODING"] = encoding
    full.update(env or {})
    proc = subprocess.run([sys.executable, ENTRY] + list(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=full, cwd=str(helpers.ROOT))
    return proc.returncode, proc.stdout, proc.stderr.decode("utf-8", "replace")


class EncodingTests(helpers.TempDirTest):
    COMMANDS = (
        ["read", "japanese-minimalism"],
        ["read", "japanese-minimalism", "--full"],
        ["search", "liquid glass"],
        ["search", "japanese minimalism", "--json"],
        ["recommend", "liquid glass hero for a fintech — café"],
        ["sources", "list"],
        ["sources", "show", "lenis"],
        ["--help"],
        ["recommend", "--help"],
        ["read", "--help"],
    )

    def test_legacy_encodings_never_crash(self):
        env = {"DESIGN_SENSEI_HOME": str(self.tmp / "lib")}
        cases = [(encoding, argv) for encoding in ("ascii", "cp1252", "cp437") for argv in self.COMMANDS]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = pool.map(lambda case: run_bytes(case[1], case[0], env), cases)
            for (encoding, argv), (code, out, err) in zip(cases, results):
                with self.subTest(encoding=encoding, argv=argv):
                    self.assertEqual(code, 0, err)
                    self.assertNotIn("Traceback", err)
                    out.decode(encoding)  # valid in the declared encoding

    def test_ascii_output_keeps_common_punctuation_readable(self):
        code, out, err = run_bytes(["search", "liquid glass"], "ascii", {"DESIGN_SENSEI_HOME": str(self.tmp / "lib")})
        self.assertEqual(code, 0, err)
        self.assertNotIn(b"?...", out)
        self.assertIn(b"...", out)

    def test_json_output_loses_nothing_on_an_ascii_terminal(self):
        env = {"DESIGN_SENSEI_HOME": str(self.tmp / "lib")}
        for argv in (["sources", "show", "lenis", "--json"], ["search", "café ma 間 glass", "--json"]):
            with self.subTest(argv=argv):
                decoded = []
                for encoding in ("utf-8", "ascii"):
                    code, out, err = run_bytes(argv, encoding, env)
                    self.assertEqual(code, 0, err)
                    decoded.append(json.loads(out.decode(encoding)))
                self.assertEqual(decoded[0], decoded[1])


class UserErrorTests(helpers.TempDirTest):
    def env(self):
        return {"DESIGN_SENSEI_HOME": str(self.tmp / "lib")}

    def assert_clean(self, argv, code, needle, env=None):
        got, out, err = run_bytes(argv, env=env or self.env())
        text = out.decode("utf-8", "replace") + err
        self.assertEqual(got, code, text)
        self.assertNotIn("Traceback", text)
        self.assertIn(needle, text)
        return text

    def project_with(self, data):
        project = self.tmp / "my project"
        project.mkdir(exist_ok=True)
        (project / ".design-sensei.yaml").write_bytes(data)
        return str(project)

    def test_non_utf8_project_config(self):
        project = self.project_with(b"\xff\xfebad: \xe9\n")
        self.assert_clean(["config", "show", "--project", project], 1, "UTF-8")
        self.assert_clean(["recommend", "liquid glass hero", "--project", project], 0, "UTF-8")

    def test_out_of_range_escape_in_config(self):
        project = self.project_with(b'preferred_styles: ["\\U00110000"]\n')
        self.assert_clean(["config", "show", "--project", project], 1, ".design-sensei.yaml:1")

    def test_deeply_nested_config(self):
        project = self.project_with(b"preferred_styles: " + b"[" * 5000 + b"]" * 5000 + b"\n")
        self.assert_clean(["config", "show", "--project", project], 1, "nesting")

    def test_non_utf8_catalog_and_knowledge_note(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[helpers.make_pattern()])
        (layout.root / "knowledge" / "bad.md").write_bytes(b"---\ntitle: \xe9\n---\n")
        env = dict(self.env(), DESIGN_SENSEI_ROOT=str(layout.root))
        self.assert_clean(["catalog", "validate"], 1, "knowledge/bad.md", env)
        (layout.root / "catalog" / "sources.yaml").write_bytes(b"sources: \xe9\n")
        self.assert_clean(["sources", "list"], 1, "UTF-8", env)

    def test_project_must_be_an_existing_directory(self):
        a_file = self.tmp / "file.txt"
        a_file.write_text("x")
        for value in (str(self.tmp / "nonexistent"), str(a_file), ""):
            for argv in (["config", "show"], ["config", "init"], ["recommend", "liquid glass hero"]):
                with self.subTest(value=value, argv=argv):
                    self.assert_clean(argv + ["--project", value], 2, "--project")

    def test_a_file_as_library_home_fails_doctor(self):
        a_file = self.tmp / "file.txt"
        a_file.write_text("x")
        for home in (str(a_file), str(a_file / "below")):
            with self.subTest(home=home):
                text = self.assert_clean(["doctor", "--home", home], 1, "not a directory", {})
                self.assertIn("[fail]", text)
                got, out, _ = run_bytes(["doctor", "--json", "--home", home])
                self.assertEqual(got, 1)
                self.assertGreater(json.loads(out.decode("utf-8"))["summary"]["failures"], 0)

    def test_a_file_as_library_home_is_a_usage_error_elsewhere(self):
        a_file = self.tmp / "file.txt"
        a_file.write_text("x")
        for argv in (["search", "glass"], ["sources", "list"], ["index", "build"], ["setup"]):
            with self.subTest(argv=argv):
                self.assert_clean(argv + ["--home", str(a_file)], 2, "not a directory", {})
        self.assert_clean(["sources", "list"], 2, "not a directory", {"DESIGN_SENSEI_HOME": str(a_file)})
        self.assert_clean(["sources", "list", "--home", ""], 2, "--home")

    def test_doctor_reports_an_inaccessible_home_instead_of_stopping(self):
        locked = self.tmp / "locked"
        locked.mkdir()
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)
        if os.access(str(locked), os.W_OK):
            self.skipTest("permissions are not enforced for this user")
        got, out, err = run_bytes(["doctor", "--home", str(locked / "lib")])
        self.assertNotIn("Traceback", err)
        self.assertEqual(got, 1, err)
        self.assertIn("[fail] library", out.decode("utf-8"))

    def test_output_to_a_directory_is_an_error_message(self):
        self.assert_clean(["licenses", "report", "--output", str(self.tmp)], 1, "error:")
        self.assert_clean(["licenses", "report", "--output", str(self.tmp / "no" / "such" / "dir" / "A.md")], 1, "error:")

    def test_very_long_and_odd_arguments(self):
        for argv, code in ((["read", "x/" + "a" * 5000], 1), (["read", "a" * 5000], 1), (["sources", "show", "../../etc"], 2),
                           (["search", "x" * 20000], 0), (["search", "--", "--upload-pack=x"], 0), (["read", "\udcff"], 1)):
            with self.subTest(argv=str(argv)[:60]):
                got, out, err = run_bytes(argv, env=self.env())
                self.assertEqual(got, code, err[-500:])
                self.assertNotIn("Traceback", err)

    def test_config_init_does_not_write_through_a_symlink(self):
        project = self.tmp / "proj"
        project.mkdir()
        victim = self.tmp / "victim.txt"
        victim.write_text("keep me")
        try:
            os.symlink(str(victim), str(project / ".design-sensei.yaml"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available")
        for extra in ([], ["--force"]):
            self.assert_clean(["config", "init", "--project", str(project)] + extra, 1, "symbolic link")
        self.assertEqual(victim.read_text(), "keep me")


class ConfigInitTests(helpers.TempDirTest):
    def init(self, cwd, *extra):
        home = self.tmp / "home"
        home.mkdir(exist_ok=True)
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), DESIGN_SENSEI_HOME=str(self.tmp / "lib"))
        proc = subprocess.run([sys.executable, ENTRY, "config", "init"] + list(extra), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=str(cwd))
        return proc.returncode, proc.stderr.decode("utf-8", "replace")

    def test_without_a_named_directory_it_writes_only_into_a_project(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        code, err = self.init(plain)
        self.assertEqual(code, 2, err)
        self.assertIn("--project", err)
        self.assertFalse((plain / ".design-sensei.yaml").exists())
        (plain / "package.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.init(plain)[0], 0)
        repo = self.tmp / "repo"
        (repo / "src").mkdir(parents=True)
        (repo / ".git").mkdir()
        self.assertEqual(self.init(repo / "src")[0], 0)

    def test_a_marker_in_the_home_directory_does_not_make_everything_a_project(self):
        downloads = self.tmp / "home" / "downloads"
        downloads.mkdir(parents=True)
        (self.tmp / "home" / "package.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.init(downloads)[0], 2)

    def test_the_home_directory_needs_force(self):
        home = self.tmp / "home"
        home.mkdir()
        for cwd, extra in ((home, []), (self.tmp, ["--project", str(home)])):
            code, err = self.init(cwd, *extra)
            self.assertEqual(code, 2, err)
            self.assertIn("home directory", err)
            self.assertFalse((home / ".design-sensei.yaml").exists())
        self.assertEqual(self.init(self.tmp, "--project", str(home), "--force")[0], 0)

    def test_the_file_system_root_is_refused(self):
        # asked of the function: a failing command must never be able to write to "/"
        root = Path(self.tmp.anchor)
        for explicit in (True, False):
            self.assertIn("file system root", design_sensei.config_init_problem(root, explicit))


class BrokenPipeTests(helpers.TempDirTest):
    def test_closing_the_pipe_early_is_silent(self):
        env = dict(os.environ, DESIGN_SENSEI_HOME=str(self.tmp / "lib"), PYTHONUNBUFFERED="")
        for argv in (["read", "ref:typography", "--full"], ["sources", "list"], ["search", "scroll", "--json"], ["--help"], ["search", "--help"]):
            with self.subTest(argv=argv):
                proc = subprocess.Popen([sys.executable, ENTRY] + argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=str(helpers.ROOT))
                proc.stdout.close()  # the reader is gone before anything is written
                err = proc.stderr.read().decode("utf-8", "replace")
                proc.stderr.close()
                self.assertIn(proc.wait(), (0, 141), err)  # done before anybody noticed, or ended there
                self.assertEqual(err, "")

    def test_findings_nobody_read_to_the_end_are_no_success(self):
        for number in range(400):  # more than fits into a pipe, but not more than the buffer that Python 3.14 has
            (self.tmp / ("page%d.html" % number)).write_text('<html lang="en"><img src="a.png"></html>', encoding="utf-8")
        argv = [sys.executable, ENTRY, "eval", str(self.tmp)]
        # unbuffered: from Python 3.14 on, reading one line would take in more than the report has
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(helpers.ROOT), bufsize=0)
        proc.stdout.readline()
        proc.stdout.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        proc.stderr.close()
        self.assertIn(proc.wait(), (1, 141))  # what it found, or that it was still writing when the reader left
        self.assertEqual(err, "")


class GuardTests(unittest.TestCase):
    def call(self, fn, debug=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.guard(fn, debug=debug)
        return code, err.getvalue()

    def raising(self, exc):
        def fn():
            raise exc
        return fn

    def test_exit_codes_and_one_line_messages(self):
        cases = ((KeyboardInterrupt(), 130, "interrupted"), (yamlite.YamlError("boom", 3, "f.yaml"), 1, "f.yaml:3: boom"),
                 (PermissionError(13, "Permission denied", "/x/y"), 1, "Permission denied: /x/y"), (BrokenPipeError(), 141, ""),
                 (ValueError("odd"), 5, "ValueError: odd"), (RecursionError("deep"), 5, "--debug"))
        for exc, code, needle in cases:
            with self.subTest(exc=type(exc).__name__):
                got, err = self.call(self.raising(exc))
                self.assertEqual(got, code, err)
                self.assertIn(needle, err)
                self.assertLessEqual(err.count("\n"), 1, err)

    def test_a_result_that_nobody_received_is_neither_success_nor_findings(self):
        class Closed(io.StringIO):  # all of a JSON report can still be in the buffer when the command returns
            def flush(self):
                raise BrokenPipeError()

        for code in (0, 1):
            with redirect_stdout(Closed()):
                self.assertEqual(cli.guard(lambda code=code: code), 141)

    def test_debug_shows_the_traceback(self):
        with self.assertRaises(ValueError):
            self.call(self.raising(ValueError("odd")), debug=True)

    def test_debug_switch_and_environment_variable(self):
        parser = __import__("argparse").ArgumentParser()
        cli.add_global_options(parser)
        self.assertTrue(cli.debug_requested(parser.parse_args(["--debug"]), {}))
        self.assertTrue(cli.debug_requested(parser.parse_args([]), {"DESIGN_SENSEI_DEBUG": "1"}))
        self.assertFalse(cli.debug_requested(parser.parse_args([]), {"DESIGN_SENSEI_DEBUG": "0"}))
        self.assertFalse(cli.debug_requested(parser.parse_args([]), {}))


class ControlCharacterTests(helpers.TempDirTest):
    """Text from a project or a downloaded file must not drive the terminal it is printed on."""

    HOSTILE = "\x1b]0;PWNED\x07\x1b[2J\x9b31m\x7f\u202etxt.exe\u2069"
    UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")

    def assert_clean(self, *texts):
        for text in texts:
            self.assertIsNone(self.UNSAFE.search(text), repr(text[:400]))

    def test_eval_text_and_annotations(self):
        (self.tmp / "a.css").write_text(".x%s:focus{outline:none}" % self.HOSTILE, encoding="utf-8")
        for extra in ((), ("--format", "github")):
            with self.subTest(extra):
                code, out, err = helpers.run_cli(["eval", str(self.tmp)] + list(extra))
                self.assertEqual(code, 0, err)  # a warning
                self.assertIn("PWNED", out)  # shown, but inert
                self.assert_clean(out, err)

    def test_json_keeps_the_text_as_escapes(self):
        (self.tmp / "a.css").write_text(".x%s:focus{outline:none}" % self.HOSTILE, encoding="utf-8")
        code, out, err = helpers.run_cli(["eval", str(self.tmp), "--json"])
        self.assert_clean(out, err)
        self.assertIn("\x1b[2J", "".join(f["message"] for f in json.loads(out)["findings"]))  # nothing is lost

    def test_read_and_search_of_toolkit_text(self):
        note = "# Demo %s\r\n\nText %s\rmore\r\n" % (self.HOSTILE, self.HOSTILE)
        layout = helpers.make_toolkit(self.tmp, docs={"knowledge/animations/demo.md": note})
        base = ["--home", str(layout.home)]
        for mode in ((), ("--full",), ("--toc",), ("--lines", "1:3")):
            with self.subTest(mode=mode):
                code, out, err = helpers.run_cli(["read", "note:demo"] + list(mode) + base, root=layout.root)
                self.assertEqual(code, 0, err)
                self.assert_clean(out.replace("\r\n", "\n"), err)

    def test_error_messages_that_quote_a_file(self):
        (self.tmp / ".git").mkdir()
        (self.tmp / ".design-sensei.yaml").write_text("motion_intensity: 3\n%s not yaml\n" % self.HOSTILE, encoding="utf-8")
        code, out, err = helpers.run_cli(["config", "show", "--project", str(self.tmp)])
        self.assertNotEqual(code, 0)
        self.assert_clean(out, err)


if __name__ == "__main__":
    unittest.main()
