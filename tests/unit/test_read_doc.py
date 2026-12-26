"""`design-sensei read`: card, toc, section, max-tokens, lines, target resolution and the licence header."""

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import helpers
from tests.helpers import call_main, make_pattern, make_source, make_toolkit, run_cli
import read_doc as rd

STYLE = '---\ntitle: "Demo style"\nkind: design-style\nsummary: "A demo style note."\nsource_ids: []\npattern_ids: ["style-demo"]\nupdated: "2026-10-09"\n---\n\n# Demo style\n\nIntro text.\n\n## Visual characteristics\n- Alpha one.\n- Beta two.\n- Gamma three.\n\n## When it fits, when it does not\n- Fits: dashboards.\n- Poor fit: forms.\n- Supporting influences that work: x. Avoid y.\n\n## How to build it\n\n```css\n.a { color: red; }\n```\n\n## Common mistakes\n- Oops.\n'
REF = '# Ref doc\n\nIntro line.\n\n## Alpha section\nAlpha body one.\n\n### Alpha child\nChild body.\n\n## Beta section\nBeta body.\n\n```\n## not a heading\n```\n\n## Gamma\nGamma body.\n'


def fixture(tmp):
    layout = make_toolkit(
        Path(tmp),
        sources=[make_source("alpha"), make_source("restricted", redistribution_status="reference_only", license="LicenseRef-Custom-Terms", license_status="custom_terms")],
        patterns=[make_pattern("style-demo", source_ids=[], provenance="original", category="design-style", knowledge_doc="knowledge/design-styles/demo.md"),
                  make_pattern("cool-effect", source_ids=["alpha"], knowledge_doc="knowledge/animations/lenis.md", recipe="knowledge/implementation-recipes/cool.md"),
                  make_pattern("no-doc", source_ids=["alpha"])],
        docs={"knowledge/design-styles/demo.md": STYLE, "knowledge/animations/lenis.md": REF, "knowledge/animations/dup.md": REF,
              "knowledge/components/dup.md": REF, "knowledge/implementation-recipes/cool.md": REF,
              "skills/design-sensei/references/typography.md": REF, "skills/design-sensei/patterns/hero-sections.md": REF})
    for sid, text in (("alpha", "line1\nline2\nline3\nline4\n"), ("restricted", "secret = 1\n")):
        f = layout.sources_dir / sid / "src" / "a.js"
        f.parent.mkdir(parents=True)
        f.write_text(text, encoding="utf-8")
    return layout


def read(layout, *argv):
    return call_main(rd.main, list(argv) + ["--root", str(layout.root), "--home", str(layout.home)])


class LineEndingTests(helpers.TempDirTest):
    def test_a_file_with_windows_line_endings_ends_cleanly(self):
        layout = fixture(self.tmp)
        (layout.sources_dir / "alpha" / "src" / "a.js").write_bytes(b"one\r\ntwo\r\n")
        code, out, err = read(layout, "source:alpha:src/a.js")
        self.assertEqual(code, 0, err)
        self.assertIn("two", out)
        self.assertNotIn("\\x0d", out)
        self.assertNotIn("\r", out)


class RealNotesTests(unittest.TestCase):
    def test_card_is_deterministic_and_small_for_every_style_note(self):
        notes = [p for p in sorted((helpers.ROOT / "knowledge" / "design-styles").glob("*.md")) if p.name != "README.md"]
        self.assertGreater(len(notes), 30)
        for note in notes:
            with self.subTest(note=note.stem):
                args = [note.stem, "--card"]
                code, out1, err = call_main(rd.main, args)
                self.assertEqual(code, 0, err)
                self.assertEqual(out1, call_main(rd.main, args)[1])
                self.assertLessEqual(rd.est_tokens(out1), 650)
                self.assertIn("Visual characteristics", out1)

    def test_card_never_invents_text(self):
        text = (helpers.ROOT / "knowledge" / "design-styles" / "glassmorphism.md").read_text(encoding="utf-8")
        flat = " ".join(text.split())
        code, out, _ = call_main(rd.main, ["glassmorphism"])
        for line in out.splitlines():
            if line.startswith("- "):
                piece = line[2:].rstrip("…").strip()
                self.assertIn(piece, flat)

    def test_toc_matches_headings(self):
        code, out, _ = call_main(rd.main, ["ref:typography", "--toc"])
        self.assertEqual(code, 0)
        text = (helpers.ROOT / "skills" / "design-sensei" / "references" / "typography.md").read_text(encoding="utf-8")
        heads = [line[3:].strip() for line in text.splitlines() if line.startswith("## ")]
        listed = [line.split("  (~")[0].strip() for line in out.splitlines() if "(~" in line and "tok" in line and not line.startswith("[")]
        self.assertEqual([h for h in listed if h in heads], heads)

    def test_style_pattern_id_and_slug_resolve_to_same_file(self):
        a = call_main(rd.main, ["style-glassmorphism", "--toc"])[1]
        b = call_main(rd.main, ["glassmorphism", "--toc"])[1]
        self.assertEqual(a, b)

    def test_cli_registered(self):
        code, out, _ = run_cli(["read", "glassmorphism", "--card"])
        self.assertEqual(code, 0)
        self.assertIn("Glassmorphism", out)


class SkillDocTests(unittest.TestCase):
    """What the skill documents tell Claude to read or run must work when printed by `read`."""

    SKILL = helpers.ROOT / "skills" / "design-sensei"

    def mentioned_targets(self):
        """{target: first file} for [[id]] links, prefixed targets and `design-sensei read X` commands in skills/."""
        found = {}
        for path in sorted(self.SKILL.rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            for pattern in (r"\[\[([^\]\n]+)\]\]", r"(?<![\w/:-])((?:ref|playbook|recipe|style|note):[a-z0-9][a-z0-9-]*)",
                            r"design-sensei read +([a-z0-9][\w:./-]*)"):
                for target in re.findall(pattern, text):
                    found.setdefault(target, path.name)
        return found

    def test_every_id_and_target_mentioned_in_the_skill_can_be_read(self):
        targets = self.mentioned_targets()
        self.assertGreater(len(targets), 100)
        for target, where in sorted(targets.items()):
            with self.subTest(target=target, mentioned_in=where):
                code, out, err = call_main(rd.main, [target])
                self.assertEqual(code, 0, err)
                self.assertTrue(out.strip())

    def test_read_prints_the_real_skill_folder_instead_of_the_variable(self):
        launcher = (self.SKILL / "scripts" / "design-sensei").as_posix()
        seen = 0
        for directory, prefix in (("references", "ref"), ("patterns", "playbook")):
            for path in sorted((self.SKILL / directory).glob("*.md")):
                if "${CLAUDE_SKILL_DIR}" not in path.read_text(encoding="utf-8"):
                    continue
                seen += 1
                with self.subTest(document=path.name):
                    code, out, err = call_main(rd.main, ["%s:%s" % (prefix, path.stem), "--full"])
                    self.assertEqual(code, 0, err)
                    self.assertNotIn("CLAUDE_SKILL_DIR", out)
                    self.assertIn(shlex.quote(launcher) if "scripts/design-sensei" in path.read_text(encoding="utf-8") else self.SKILL.as_posix(), out)
        self.assertGreater(seen, 20)


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.layout = fixture(self._tmp.name)

    def test_section_prefix_case_insensitive_with_children_and_summary(self):
        code, out, err = read(self.layout, "ref:typography", "--section", "alpha,GAMMA")
        self.assertEqual(code, 0, err)
        self.assertIn("## Alpha section", out)
        self.assertIn("### Alpha child", out)
        self.assertIn("Gamma body.", out)
        self.assertNotIn("Beta body", out)

    def test_section_includes_summary_for_frontmatter_docs(self):
        code, out, _ = read(self.layout, "demo", "--section", "common")
        self.assertIn("A demo style note.", out)
        self.assertIn("Oops.", out)

    def test_section_with_no_match_is_usage_error_listing_headings(self):
        code, _, err = read(self.layout, "ref:typography", "--section", "zzz")
        self.assertEqual(code, 2)
        self.assertIn("Alpha section", err)

    def test_heading_inside_code_fence_is_not_a_section(self):
        code, out, _ = read(self.layout, "ref:typography", "--toc")
        self.assertNotIn("not a heading", out)

    def test_max_tokens_truncates_at_section_boundary_with_marker(self):
        code, out, _ = read(self.layout, "ref:typography", "--max-tokens", "22")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"\[truncated: \d+ more tokens; use --section or --full\]")
        self.assertIn("Alpha body one.", out)
        self.assertNotIn("Gamma body", out)
        code, full, _ = read(self.layout, "ref:typography", "--max-tokens", "5000")
        self.assertNotIn("truncated", full)
        self.assertIn("Gamma body.", full)

    def test_full_returns_whole_file(self):
        code, out, _ = read(self.layout, "ref:typography", "--full")
        self.assertIn("Gamma body.", out)
        self.assertIn("## not a heading", out)

    def test_style_card_shows_code_and_pairs_lines(self):
        code, out, _ = read(self.layout, "demo", "--card")
        self.assertIn(".a { color: red; }", out)
        self.assertIn("Avoid y.", out)
        self.assertIn("Poor fit: forms.", out)

    def test_generic_card_lists_headings(self):
        code, out, _ = read(self.layout, "ref:typography")
        self.assertIn("Alpha section", out)
        self.assertIn("Beta section", out)

    def test_resolution_of_each_target_kind(self):
        cases = {
            "demo": "knowledge/design-styles/demo.md", "style-demo": "knowledge/design-styles/demo.md",
            "ref:typography": "skills/design-sensei/references/typography.md",
            "playbook:hero-sections": "skills/design-sensei/patterns/hero-sections.md",
            "recipe:cool": "knowledge/implementation-recipes/cool.md",
            "note:lenis": "knowledge/animations/lenis.md", "cool-effect": "knowledge/animations/lenis.md",
            "knowledge/design-styles/demo.md": "knowledge/design-styles/demo.md",
        }
        for target, rel in cases.items():
            with self.subTest(target=target):
                code, out, err = read(self.layout, target, "--toc")
                self.assertEqual(code, 0, err)
                self.assertTrue(out.startswith("[" + rel), out.splitlines()[0])

    def test_pattern_recipe_flag(self):
        code, out, _ = read(self.layout, "cool-effect", "--recipe", "--toc")
        self.assertTrue(out.startswith("[knowledge/implementation-recipes/cool.md"))
        code, _, err = read(self.layout, "no-doc", "--recipe")
        self.assertEqual(code, 1)
        self.assertIn("no recipe", err)

    def test_a_pattern_without_a_note_opens_its_recipe(self):
        patterns = [make_pattern("recipe-only", source_ids=["alpha"], recipe="knowledge/implementation-recipes/cool.md")]
        layout = make_toolkit(Path(self._tmp.name), patterns=patterns, docs={"knowledge/implementation-recipes/cool.md": REF})
        code, out, err = read(layout, "recipe-only", "--toc")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("[knowledge/implementation-recipes/cool.md"), out)
        self.assertIn("recipe-only has no knowledge note", out)

    def test_a_pattern_with_neither_shows_its_catalog_entry(self):
        code, out, err = read(self.layout, "no-doc")
        self.assertEqual(code, 0, err)
        entry = make_pattern("no-doc", source_ids=["alpha"])
        for needle in (entry["title"], entry["summary"], "no knowledge note or recipe", "licence: MIT (verified)", "landing page"):
            self.assertIn(needle, out)
        code, out, err = read(self.layout, "no-doc", "--toc")
        self.assertEqual(code, 0, err)
        self.assertIn("Catalog entry", out)

    def test_skill_folder_variable_is_replaced_and_quoted(self):
        doc = ("# Commands\n\nIn this file `design-sensei` means `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.\n\n"
               "## Run\n\n```bash\n${CLAUDE_SKILL_DIR}/scripts/design-sensei search \"glass\"\n```\nSee ${CLAUDE_SKILL_DIR}.\n")
        (self.layout.skill_dir / "references" / "commands.md").write_text(doc, encoding="utf-8")
        launcher = (self.layout.skill_dir.resolve() / "scripts" / "design-sensei").as_posix()
        self.assertIn(" ", launcher)  # the fixture toolkit sits in a folder with a space
        for mode in (["--full"], ["--section", "run"], ["--lines", "1:12"], ["--card"], ["--max-tokens", "400"]):
            with self.subTest(mode=mode):
                code, out, err = read(self.layout, "ref:commands", *mode)
                self.assertEqual(code, 0, err)
                self.assertNotIn("CLAUDE_SKILL_DIR", out)
        code, out, _ = read(self.layout, "ref:commands", "--full")
        command = next(line for line in out.splitlines() if line.endswith('search "glass"'))
        self.assertEqual(shlex.split(command), [launcher, "search", "glass"])
        self.assertIn("See %s." % shlex.quote(self.layout.skill_dir.resolve().as_posix()), out)

    def test_source_files_are_never_rewritten(self):
        (self.layout.sources_dir / "alpha" / "src" / "env.md").write_text("Run ${CLAUDE_SKILL_DIR}/x\n", encoding="utf-8")
        code, out, err = read(self.layout, "alpha:src/env.md", "--full")
        self.assertEqual(code, 0, err)
        self.assertIn("${CLAUDE_SKILL_DIR}/x", out)

    def test_traversal_and_outside_paths_refused_with_exit_2(self):
        outside = Path(self._tmp.name) / "outside.md"
        outside.write_text("# x\n", encoding="utf-8")
        for target in ("../outside.md", "knowledge/../../outside.md", str(outside), "/etc/passwd", "ref:../x", "alpha:../../x", "alpha:/etc/passwd"):
            with self.subTest(target=target):
                self.assertEqual(read(self.layout, target)[0], 2)

    def test_symlink_escape_refused(self):
        outside = Path(self._tmp.name) / "outside.md"
        outside.write_text("# x\n", encoding="utf-8")
        link = self.layout.root / "knowledge" / "link.md"
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("no symlinks")
        self.assertEqual(read(self.layout, "knowledge/link.md")[0], 2)

    def link(self, at, target):
        try:
            at.symlink_to(target)
        except OSError:
            self.skipTest("no symlinks")

    def test_note_names_cannot_reach_through_a_symlink(self):
        outside = Path(self._tmp.name) / "outside.md"
        outside.write_text("# TOP SECRET\n", encoding="utf-8")
        self.link(self.layout.root / "knowledge" / "animations" / "sneaky.md", outside)
        for target in ("sneaky", "note:sneaky", "sneak", "knowledge/animations/sneaky.md"):
            with self.subTest(target=target):
                code, out, err = read(self.layout, target, "--full")
                self.assertEqual(code, 2, out + err)
                self.assertNotIn("TOP SECRET", out + err)

    def test_a_symlinked_library_cannot_widen_what_is_readable(self):
        """`read` runs without a permission prompt, and --home may come from an untrusted project."""
        outside = Path(self._tmp.name) / "private"
        (outside / "src").mkdir(parents=True)
        (outside / "src" / "a.js").write_text("TOP SECRET\n", encoding="utf-8")
        (outside / "note.txt").write_text("TOP SECRET\n", encoding="utf-8")
        whole = Path(self._tmp.name) / "evil sources"  # sources/ itself is a link
        whole.mkdir()
        self.link(whole / "sources", outside.parent)
        one = Path(self._tmp.name) / "evil checkout"  # a checkout is a link
        (one / "sources").mkdir(parents=True)
        self.link(one / "sources" / "alpha", outside)
        cases = [(whole, str(outside / "note.txt")), (whole, "sources/private/note.txt"),
                 (one, str(outside / "note.txt")), (one, "alpha:src/a.js"), (one, "sources/alpha/note.txt")]
        for home, target in cases:
            with self.subTest(home=home.name, target=target):
                code, out, err = call_main(rd.main, [target, "--full", "--root", str(self.layout.root), "--home", str(home)])
                self.assertEqual(code, 2, out + err)
                self.assertNotIn("TOP SECRET", out + err)

    def test_only_catalog_checkouts_are_readable_in_the_library(self):
        stray = self.layout.sources_dir / "not-in-catalog" / "notes.txt"
        stray.parent.mkdir(parents=True)
        stray.write_text("TOP SECRET\n", encoding="utf-8")
        code, out, err = read(self.layout, str(stray), "--full")
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("TOP SECRET", out + err)
        self.assertEqual(read(self.layout, "sources/alpha/src/a.js")[0], 0)

    def test_a_symlinked_skill_folder_cannot_widen_what_is_readable(self):
        outside = Path(self._tmp.name) / "private.txt"
        outside.write_text("TOP SECRET\n", encoding="utf-8")
        skill = self.layout.root / "skills" / "design-sensei"
        shutil.rmtree(str(skill))
        self.link(skill, Path(self._tmp.name))
        code, out, err = read(self.layout, str(outside), "--full")
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("TOP SECRET", out + err)

    def test_a_folder_posing_as_a_bundle_cannot_claim_its_parent(self):
        """--root can name a folder that came with a project: a bundle.json there must not open the folder above it."""
        (self.layout.root / "bundle.json").write_text("{}\n", encoding="utf-8")
        parent = self.layout.root.parent
        (parent / "private.txt").write_text("TOP SECRET\n", encoding="utf-8")
        (parent / "references").mkdir()
        (parent / "references" / "diary.md").write_text("# TOP SECRET\n", encoding="utf-8")
        for target in (str(parent / "private.txt"), "ref:diary", "diary", str(parent / "references" / "diary.md")):
            with self.subTest(target=target):
                code, out, err = read(self.layout, target, "--full")
                self.assertNotEqual(code, 0, out)
                self.assertNotIn("TOP SECRET", out + err)

    def test_git_internals_and_secret_files_are_refused_inside_the_roots(self):
        planted = [self.layout.root / ".git" / "config", self.layout.root / ".env", self.layout.root / "knowledge" / "server.pem",
                   self.layout.sources_dir / "alpha" / ".git" / "config", self.layout.sources_dir / "alpha" / ".env.local"]
        for path in planted:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("token = hunter2\n", encoding="utf-8")
        for target in [str(p) for p in planted] + ["alpha:.git/config", "alpha:.env.local"]:
            with self.subTest(target=target):
                code, out, err = read(self.layout, target)
                self.assertEqual(code, 2, out + err)
                self.assertNotIn("hunter2", out + err)

    def test_a_catalog_local_path_cannot_widen_what_is_readable(self):
        outside = Path(self._tmp.name) / "elsewhere"
        outside.mkdir()
        (outside / "a.txt").write_text("hunter2\n", encoding="utf-8")
        for local in (str(outside), "../../elsewhere"):
            with self.subTest(local=local):
                layout = make_toolkit(Path(self._tmp.name), sources=[make_source("bad", local_path=local)])
                code, out, err = read(layout, "bad:a.txt")
                self.assertEqual(code, 2, out + err)
                self.assertNotIn("hunter2", out + err)

    def test_directories_and_huge_files_are_clear_errors(self):
        big = self.layout.sources_dir / "alpha" / "big.js"
        big.write_text("x" * (9 * 1024 * 1024), encoding="utf-8")
        for target, needle in (("alpha:src", "not a file"), ("alpha:big.js", "too large")):
            with self.subTest(target=target):
                code, out, err = read(self.layout, target, "--full")
                self.assertEqual(code, 1, err)
                self.assertIn(needle, err)
                self.assertEqual(out, "")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_a_named_pipe_does_not_hang(self):
        os.mkfifo(str(self.layout.sources_dir / "alpha" / "pipe.js"))
        proc = subprocess.run([sys.executable, str(helpers.SCRIPTS / "design_sensei.py"), "read", "alpha:pipe.js",
                               "--root", str(self.layout.root), "--home", str(self.layout.home)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=30)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("not a file", proc.stderr)

    def test_backslash_targets_are_paths_not_names(self):
        code, _, err = read(self.layout, "knowledge\\nothing here")
        self.assertEqual(code, 1)
        self.assertIn("file not found", err)

    def test_ambiguity_lists_candidates_and_exits_2(self):
        code, out, err = read(self.layout, "note:dup")
        self.assertEqual(code, 2)
        self.assertIn("knowledge/animations/dup.md", err)
        self.assertIn("knowledge/components/dup.md", err)
        code, _, err = read(self.layout, "lenis-x-none")
        self.assertEqual(code, 1)
        # same bare name in two kinds
        code, _, err = read(self.layout, "typography")
        self.assertEqual(code, 0)

    def test_bare_name_in_two_kinds_is_ambiguous(self):
        (self.layout.root / "knowledge" / "implementation-recipes" / "typography.md").write_text(REF, encoding="utf-8")
        code, _, err = read(self.layout, "typography")
        self.assertEqual(code, 2)
        self.assertIn("ref:typography", err)
        self.assertIn("recipe:typography", err)

    def test_source_file_has_licence_header_and_line_range(self):
        code, out, err = read(self.layout, "alpha:src/a.js", "--lines", "2:3")
        self.assertEqual(code, 0, err)
        self.assertIn("licence: MIT (verified) | reuse: copy_with_attribution", out)
        self.assertIn("line2\nline3", out)
        self.assertNotIn("line4", out)
        code, out, _ = read(self.layout, "source:restricted:src/a.js")
        self.assertIn("reuse: reference_only", out)
        self.assertIn("secret = 1", out)

    def test_code_files_refuse_markdown_modes_and_missing_source_is_clear(self):
        self.assertEqual(read(self.layout, "alpha:src/a.js", "--toc")[0], 2)
        self.assertEqual(read(self.layout, "alpha:src/a.js", "--lines", "9:2")[0], 2)
        code, _, err = read(self.layout, "alpha:src/missing.js")
        self.assertEqual(code, 1)
        self.assertIn("not found", err)

    def test_conflicting_modes_are_usage_error(self):
        self.assertEqual(read(self.layout, "ref:typography", "--toc", "--full")[0], 2)


class BudgetAndPathTests(helpers.TempDirTest):
    """Each case is a command that once printed too much, refused a path the toolkit prints, or ignored an option."""

    def setUp(self):
        super().setUp()
        self.layout = fixture(self.tmp)
        self.source = self.layout.sources_dir / "alpha" / "src"
        (self.source / "big.json").write_text("x" * 500000, encoding="utf-8")

    def ok(self, *argv):
        code, out, err = read(self.layout, *argv)
        self.assertEqual(code, 0, err)
        return out

    def test_a_huge_line_stays_within_the_budget(self):
        target = "source:alpha:src/big.json"
        out = self.ok(target, "--lines", "1:1", "--max-tokens", "100")
        self.assertLess(len(out), 1000)
        self.assertIn("--max-tokens N", out)
        for argv in ((target,), (target, "--lines", "1:1"), (target, "--full")):
            with self.subTest(argv=argv):
                self.assertLess(len(self.ok(*argv)), rd.MAX_OUTPUT_CHARS + 1000)

    def test_every_mode_honours_max_tokens_and_closes_fences(self):
        guide = self.layout.root / "knowledge" / "animations" / "long.md"
        guide.write_text("# Long\n\nIntro.\n\n## Code\n\n```js\n" + "const a = 1;\n" * 500 + "```\n", encoding="utf-8")
        for mode in ([], ["--full"], ["--lines", "1:400"], ["--section", "Code"]):
            with self.subTest(mode=mode):
                out = self.ok("knowledge/animations/long.md", "--max-tokens", "100", *mode)
                self.assertLess(len(out), 100 * 4 + rd.HEADER_CHARS + 300)
                self.assertEqual(sum(1 for line in out.splitlines() if line.startswith("```")) % 2, 0, out)
        self.assertGreater(len(self.ok("knowledge/animations/long.md", "--full")), 6000)  # a toolkit note is never cut by default

    def test_paths_printed_by_the_toolkit_resolve(self):
        self.assertIn("line1", self.ok("@lib/sources/alpha/src/a.js"))
        for target in ("references/typography.md", "patterns/hero-sections.md", "design-styles/demo.md"):
            with self.subTest(target=target):
                self.ok(target)

    def test_empty_and_impossible_options_are_errors(self):
        for argv in (["cool-effect", "--section", ""], ["cool-effect", "--lines", ""], ["references/typography.md", "--recipe"]):
            with self.subTest(argv=argv):
                self.assertEqual(read(self.layout, *argv)[0], 2)

    def test_a_heading_with_a_comma_is_one_section(self):
        note = self.layout.root / "knowledge" / "animations" / "comma.md"
        note.write_text("# C\n\n## Fast, small and safe\nOnly this.\n\n## Other\nNot this.\n", encoding="utf-8")
        out = self.ok("knowledge/animations/comma.md", "--section", "Fast, small and safe")
        self.assertIn("Only this.", out)
        self.assertNotIn("Not this.", out)
        self.assertNotIn("no heading", out)

if __name__ == "__main__":
    unittest.main()
