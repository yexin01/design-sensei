import importlib.util
import random
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (sets sys.path)
from dslib import yamlite
from dslib.yamlite import YamlError


class ParseTests(unittest.TestCase):
    def test_scalars(self):
        doc = yamlite.loads("a: 1\nb: 1.5\nc: true\nd: null\ne: ~\nf: text here\ng: \"q: x\"\nh: 'it''s'\ni:\n")
        self.assertEqual(doc, {"a": 1, "b": 1.5, "c": True, "d": None, "e": None, "f": "text here", "g": "q: x", "h": "it's", "i": None})

    def test_versions_and_urls_stay_strings(self):
        doc = yamlite.loads("v: 1.2.3\nu: https://example.com/a?b=c\nh: 0123abc\n")
        self.assertEqual(doc, {"v": "1.2.3", "u": "https://example.com/a?b=c", "h": "0123abc"})

    def test_comments(self):
        doc = yamlite.loads("# top\na: 1  # trailing\nb: \"x # not a comment\"\nc: x#y\n")
        self.assertEqual(doc, {"a": 1, "b": "x # not a comment", "c": "x#y"})

    def test_nested_mapping_and_sequences(self):
        text = "root:\n  items:\n    - one\n    - two: 2\n      three: 3\n    - - nested\n      - list\n  empty: []\n  none:\nsame:\n- a\n- b\n"
        self.assertEqual(yamlite.loads(text), {
            "root": {"items": ["one", {"two": 2, "three": 3}, ["nested", "list"]], "empty": [], "none": None},
            "same": ["a", "b"],
        })

    def test_sequence_of_mappings_at_top_level(self):
        self.assertEqual(yamlite.loads("- id: a\n  v: 1\n- id: b\n  v: 2\n"), [{"id": "a", "v": 1}, {"id": "b", "v": 2}])

    def test_flow_collections(self):
        doc = yamlite.loads("a: [x, 'y z', \"w\", 3]\nb: {k: v, n: 2}\nc: []\nd: {}\ne: [[1, 2], {a: b}]\n")
        self.assertEqual(doc, {"a": ["x", "y z", "w", 3], "b": {"k": "v", "n": 2}, "c": [], "d": {}, "e": [[1, 2], {"a": "b"}]})

    def test_block_scalars(self):
        text = "lit: |\n  line1\n    indented\n  line3\nfold: >\n  a\n  b\n\n  c\nstrip: |-\n  x\nkeep: |+\n  y\n\nnext: 1\n"
        doc = yamlite.loads(text)
        self.assertEqual(doc["lit"], "line1\n  indented\nline3\n")
        self.assertEqual(doc["fold"], "a b\nc\n")
        self.assertEqual(doc["strip"], "x")
        self.assertEqual(doc["keep"], "y\n\n")
        self.assertEqual(doc["next"], 1)

    def test_block_scalar_in_sequence_item(self):
        self.assertEqual(yamlite.loads("- |\n  text\n- b\n"), ["text\n", "b"])

    def test_document_start_marker(self):
        self.assertEqual(yamlite.loads("---\na: 1\n"), {"a": 1})

    def test_quoted_keys_and_escapes(self):
        self.assertEqual(yamlite.loads('"a b": 1\n"t\\tab": "x\\ny\\u00e9"\n'), {"a b": 1, "t\tab": "x\nyé"})

    def test_empty_document(self):
        self.assertIsNone(yamlite.loads(""))
        self.assertIsNone(yamlite.loads("# only a comment\n"))

    def test_crlf_and_bom(self):
        self.assertEqual(yamlite.loads("\ufeffa: 1\r\nb:\r\n  - x\r\n"), {"a": 1, "b": ["x"]})

    def test_unicode_and_spaces(self):
        self.assertEqual(yamlite.loads("name: Café déjà vu\n"), {"name": "Café déjà vu"})


class RejectTests(unittest.TestCase):
    CASES = {
        "yaml 1.1 boolean": "a: yes\n",
        "yaml 1.1 off": "a: Off\n",
        "date": "a: 2026-10-09\n",
        "octal-looking": "a: 0123\n",
        "exponent only": "a: 1e3\n",
        "sexagesimal": "a: 1:30\n",
        "colon in plain value": "a: b: c\n",
        "anchor": "a: &x 1\n",
        "alias": "a: *x\n",
        "tag": "a: !!str 1\n",
        "duplicate key": "a: 1\na: 2\n",
        "tab indentation": "a:\n\tb: 1\n",
        "unterminated quote": "a: 'oops\n",
        "multiline flow": "a: [1,\n 2]\n",
        "unterminated flow": "a: [1, 2\n",
        "multiple documents": "a: 1\n---\nb: 2\n",
        "non-string key": "1: x\n",
        "bool key": "true: x\n",
        "bad indentation": "a:\n  b: 1\n c: 2\n",
        "complex key": "? a\n: b\n",
        "indentation indicator": "a: |2\n  x\n",
        "no colon": "a: 1\nplain text\n",
    }

    def test_each_is_rejected(self):
        for name, text in self.CASES.items():
            with self.subTest(name):
                with self.assertRaises(YamlError):
                    yamlite.loads(text)

    def test_error_carries_line_and_source(self):
        with self.assertRaises(YamlError) as ctx:
            yamlite.loads("a: 1\nb: yes\n", source="file.yaml")
        self.assertEqual(ctx.exception.line, 2)
        self.assertIn("file.yaml:2", str(ctx.exception))


class DumpTests(unittest.TestCase):
    SAMPLES = [
        {"a": 1, "b": [1, 2, {"c": "d"}], "e": {"f": None, "g": True}},
        {"s": "needs: quoting", "t": "yes", "u": "2026-10-09", "v": "0123", "w": "# hash", "x": " lead", "y": "", "z": "multi\nline\n"},
        {"list": [], "map": {}, "nested": [[1, 2], [3]], "uni": "Café — ok"},
        [{"id": "a", "tags": ["x", "y"]}, {"id": "b", "tags": []}],
        {"quote\"d key": 1, "yes": 2, "1.5": 3},
        {"long": "a" * 300, "path": "src/app/page.tsx", "url": "https://x.dev/a#b"},
    ]

    def test_round_trip(self):
        for sample in self.SAMPLES:
            with self.subTest(sample=str(sample)[:40]):
                self.assertEqual(yamlite.loads(yamlite.dumps(sample)), sample)

    def test_dumps_is_deterministic(self):
        self.assertEqual(yamlite.dumps(self.SAMPLES[0]), yamlite.dumps(self.SAMPLES[0]))

    def test_unsupported_type(self):
        with self.assertRaises(TypeError):
            yamlite.dumps({"a": object()})


class CompatibilityTests(unittest.TestCase):
    """Everything yamlite accepts must load identically with PyYAML (checked when installed)."""

    def test_repo_yaml_files_match_pyyaml(self):
        try:
            import yaml  # type: ignore
        except ImportError:
            self.skipTest("PyYAML not installed")
        root = helpers.ROOT
        files = list((root / "catalog").glob("*.yaml")) + list((root / "catalog" / "patterns.d").glob("*.yaml")) + \
            list((root / "skills" / "design-sensei" / "config").glob("*.yaml"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.name):
                self.assertEqual(yamlite.load(path), yaml.safe_load(path.read_text(encoding="utf-8")))


class SilentMisParseTests(unittest.TestCase):
    """Inputs that used to load as something PyYAML (the reference) would not produce."""

    def assert_rejected(self, text, line=None):
        with self.assertRaises(YamlError) as ctx:
            yamlite.loads(text)
        if line is not None:
            self.assertEqual(ctx.exception.line, line, str(ctx.exception))

    def test_block_scalar_line_less_indented_than_the_content_is_an_error(self):
        self.assert_rejected("a: |\n    deep\n  shallow\n", line=3)  # used to give 'deep\nallow\n'

    def test_leading_blank_line_wider_than_the_block_content_is_an_error(self):
        self.assert_rejected("a: |\n      \n  x\n")

    def test_less_indented_comment_ends_a_block_scalar(self):
        self.assertEqual(yamlite.loads("a: |\n    x\n  # c\nb: 1\n"), {"a": "x\n", "b": 1})

    def test_whitespace_only_lines_inside_a_block_scalar_keep_their_extra_spaces(self):
        self.assertEqual(yamlite.loads("a: |\n  x\n      \n  y\n"), {"a": "x\n    \ny\n"})

    def test_folded_scalar_keeps_leading_blank_lines(self):
        self.assertEqual(yamlite.loads("a: >\n\n  x\n  y\n"), {"a": "\nx y\n"})

    def test_block_scalar_without_a_final_newline(self):
        self.assertEqual(yamlite.loads("a: |\n  x"), {"a": "x"})

    def test_keep_chomping_counts_only_real_blank_lines(self):
        self.assertEqual(yamlite.loads("a: |+\n  y\n"), {"a": "y\n"})
        self.assertEqual(yamlite.loads("a: |+\n  y\n\n"), {"a": "y\n\n"})

    def test_unterminated_last_line_adds_no_line_break(self):
        self.assertEqual(yamlite.loads("a: |+\n\n  "), {"a": "\n"})
        self.assertEqual(yamlite.loads("a: >+\n "), {"a": ""})

    def test_top_level_block_scalar_content_must_be_indented(self):
        self.assert_rejected("|\nfoo\n")
        self.assertEqual(yamlite.loads("|\n  foo\n"), "foo\n")

    def test_block_header_on_its_own_line_is_indented_against_the_parent_key(self):
        self.assertEqual(yamlite.loads("a:\n    |\n   # c\nb: 1\n"), {"a": "# c\n", "b": 1})

    def test_tabs_are_content_inside_a_block_scalar(self):
        self.assertEqual(yamlite.loads("a: |\n  \tx\n  y\tz\n"), {"a": "\tx\ny\tz\n"})

    def test_flow_collections_in_block_position_are_not_read_as_mappings(self):
        self.assertEqual(yamlite.loads("- {a: b}\n"), [{"a": "b"}])  # used to give [{'{a': 'b}'}]
        self.assertEqual(yamlite.loads('{"a": 1}'), {"a": 1})
        self.assertEqual(yamlite.loads("a:\n  {b: 1}\n"), {"a": {"b": 1}})
        self.assertEqual(yamlite.loads("- [1, 2]\n- {}\n"), [[1, 2], {}])

    def test_loudly_rejected(self):
        cases = {
            "flow key line": "x: 1\n{y}: 2\n",
            "flow sequence as key": "[a]: 1\n",
            "flow mapping int key": "a: {1: x}\n",
            "flow mapping bool key": "a: {true: x}\n",
            "flow mapping empty key": "a: {: x}\n",
            "flow plain containing brace": "a: [b{c]\n",
            "stray closing brace": "a: }\n",
            "value indicator": "a: =\n",
            "merge indicator": "a: <<\n",
            "unsigned exponent": "a: 1.5e3\n",
            "quoted key without space": "a: 1\n\"b\":c\n",
            "marker with content": "--- a: 1\n",
            "end marker": "...\n",
            "tab in plain scalar": "a: b\tc\n",
            "trailing tab": "a: b\t\n",
            "tab before comment": "a: 1\t# c\n",
            "question mark in flow": "- [a?, b]\n",
            "comment sign starting a flow item": "- [#a, b]\n",
            "control character": "a: b\x01c\n",
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.assert_rejected(text)

    def test_numbers_that_yaml_1_2_reads_differently_are_rejected_and_quoted(self):
        for scalar in ("-.5", "+.5", "0o17", "-0o17", "0o_7"):
            with self.subTest(scalar):
                self.assert_rejected("a: %s\n" % scalar)
                self.assertEqual(yamlite.loads(yamlite.dumps({"a": scalar})), {"a": scalar})
                self.assertNotIn("a: %s\n" % scalar, yamlite.dumps({"a": scalar}))
        for text in ("v-.5", "..5", "0oz", "-.inf2"):
            with self.subTest(text):
                self.assertEqual(yamlite.loads("a: %s\n" % text), {"a": text})

    def test_apostrophes_in_plain_scalars_do_not_hide_comments(self):
        self.assertEqual(yamlite.loads("a: it - 's # c\n"), {"a": "it - 's"})
        self.assertEqual(yamlite.loads("a: hello, 'w # c\n"), {"a": "hello, 'w"})
        self.assertEqual(yamlite.loads("a: ['x # y', \"# z\"] # c\n"), {"a": ["x # y", "# z"]})
        self.assertEqual(yamlite.loads("- - 'x # y' # c\n"), [["x # y"]])

    def test_non_breaking_space_is_part_of_the_value(self):
        self.assertEqual(yamlite.loads("a: x\u00a0\n"), {"a": "x\u00a0"})

    def test_canonical_exponent_and_special_floats(self):
        doc = yamlite.loads("a: 1.0e+20\nb: -2.5E-3\nc: .inf\nd: -.Inf\ne: .nan\n")
        self.assertEqual((doc["a"], doc["b"], doc["c"], doc["d"]), (1e20, -0.0025, float("inf"), float("-inf")))
        self.assertNotEqual(doc["e"], doc["e"])


class HostileInputTests(unittest.TestCase):
    """Malformed input must raise YamlError with a location, never another exception."""

    def assert_yaml_error(self, text, line=None):
        with self.assertRaises(YamlError) as ctx:
            yamlite.loads(text, source="bad.yaml")
        self.assertIn("bad.yaml", str(ctx.exception))
        if line is not None:
            self.assertEqual(ctx.exception.line, line, str(ctx.exception))
        return str(ctx.exception)

    def test_escape_outside_unicode_range(self):
        self.assert_yaml_error('a: 1\nb: "\\U00110000"\n', line=2)  # used to raise ValueError from chr()

    def test_lone_surrogate_escape(self):
        self.assert_yaml_error('a: "\\ud800"\n', line=1)

    def test_deep_nesting_is_an_error_not_a_recursion_crash(self):
        for name, text in (("flow", "a: " + "[" * 5000 + "]" * 5000), ("block map", "".join(" " * i + "k:\n" for i in range(2000))),
                           ("block seq", "- " * 3000 + "x\n"), ("flow map", "a: " + "{a: " * 5000 + "}" * 5000)):
            with self.subTest(name):
                self.assertIn("nest", self.assert_yaml_error(text))

    def test_reasonable_nesting_is_still_accepted(self):
        self.assertEqual(yamlite.loads("a: " + "[" * 40 + "]" * 40)["a"][0][0], yamlite.loads("[" * 38 + "]" * 38))

    def test_huge_integer(self):
        self.assert_yaml_error("a: " + "1" * 5000, line=1)

    def test_non_utf8_file(self):
        with tempfile.TemporaryDirectory(prefix="ds test ") as tmp:
            path = Path(tmp) / "latin1.yaml"
            path.write_bytes(b"a: 1\nb: \xe9\n")
            with self.assertRaises(YamlError) as ctx:
                yamlite.load(path)
            self.assertIn("UTF-8", str(ctx.exception))
            self.assertIn("latin1.yaml", str(ctx.exception))

    def test_random_garbage_only_raises_yaml_error(self):
        rng = random.Random(1234)
        alphabet = ["a", "b", ":", " ", "  ", "-", "[", "]", "{", "}", ",", "|", ">", "+", "'", '"', "#", "\n", "\n", "\t", "\\", "U0", "1", ".", "e",
                    "&", "*", "!", "?", "%", "@", "~", "yes", "---", "...", "\r", "\u00a0", "\u2028", "\x00", "\ud800"]
        for case in range(6000):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 30)))
            try:
                yamlite.loads(text)
            except YamlError:
                pass
            except Exception as exc:  # pragma: no cover - the failure message
                self.fail("case %d %r raised %r" % (case, text, exc))


def _random_string(rng):
    pieces = ["a", "B", "é", "日本", " ", "  ", "\n", "\n", "\r\n", "\r", "\t", ":", ": ", " #", "#", "-", "- ", "?", "[", "]", "{", "}", ",", "&", "*", "!",
              "|", ">", "'", '"', "\\", "%", "@", "`", "~", "=", "<<", "yes", "no", "on", "null", "true", "1", "0", ".", "e", "+", "inf", ".inf",
              "---", "...", "2026-01-02", "1:30", "\x00", "\x1b", "\x7f", "\x85", "\u2028", "\u2029", "\ufeff", "\u00a0", "😀"]
    return "".join(rng.choice(pieces) for _ in range(rng.choice((0, 1, 1, 2, 2, 3, 5, 8, 12))))


def _random_value(rng, depth=0):
    kinds = ["str"] * 6 + ["int", "float", "bool", "none"]
    if depth < 3:
        kinds += ["dict", "dict", "list", "list"]
    kind = rng.choice(kinds)
    if kind == "str":
        return _random_string(rng)
    if kind == "int":
        return rng.choice((0, 1, -1, 10 ** 30, -12345, rng.randint(-10 ** 9, 10 ** 9)))
    if kind == "float":
        return rng.choice((0.0, -0.0, 1.5, 1e20, -1e20, 1e-7, 1.7976931348623157e308, 5e-324, float("inf"), float("-inf"), float("nan"),
                           rng.uniform(-1e6, 1e6), rng.random() * 10 ** rng.randint(-30, 30)))
    if kind == "bool":
        return rng.random() < 0.5
    if kind == "none":
        return None
    if kind == "list":
        return [_random_value(rng, depth + 1) for _ in range(rng.randint(0, 4))]
    return {_random_string(rng): _random_value(rng, depth + 1) for _ in range(rng.randint(0, 4))}


def _canonical(value):
    """Comparable form that distinguishes types (1 / 1.0 / True) and treats NaN as equal to NaN."""
    if isinstance(value, dict):
        return ("dict", [(k, _canonical(v)) for k, v in value.items()])
    if isinstance(value, list):
        return ("list", [_canonical(v) for v in value])
    return (type(value).__name__, repr(value))


class PropertyRoundTripTests(unittest.TestCase):
    """Seeded and deterministic: loads(dumps(x)) == x for arbitrary JSON-like data."""

    EDGE = [1e20, float("inf"), float("-inf"), float("nan"), 1e-7, "a\r\nb", "a\rb", "a\r\n", "x\n\n", "a\n\n\n", "\tx\ny", "x\n\tb\n",
            "---", "...", "--- a", "... b", "=", "<<", ",x", "]x", "}x", "a\tb", "a\x85b", "a\u2028b", "\x7f", {}, [], {"a\n": 1}, {"": []}, "  x\ny\n",
            "x\n  \n", "\n x", "x \n", "- a\nb", "# c\nd", "a: b\nc", "\ufeffa"]

    def check(self, value):
        text = yamlite.dumps(value)
        self.assertEqual(_canonical(yamlite.loads(text)), _canonical(value), "dumped as %r" % text)
        return text

    def test_edge_values(self):
        for value in self.EDGE:
            with self.subTest(value=value):
                self.check(value)
                self.check({"k": value})
                self.check([value, 1])
                self.check({"k": [{"j": value}]})

    def test_random_values(self):
        rng = random.Random(20260101)
        for case in range(1500):
            value = _random_value(rng)
            with self.subTest(case=case):
                self.check(value)

    def test_unserialisable_values_raise_clearly(self):
        for value in ({1: "a"}, {"a": "\ud800"}, {"a": (1,)}):
            with self.subTest(value=repr(value)):
                self.assertRaises((TypeError, ValueError), yamlite.dumps, value)
        loop = []
        loop.append(loop)
        self.assertRaises(ValueError, yamlite.dumps, loop)


@unittest.skipUnless(importlib.util.find_spec("yaml"), "PyYAML not installed (optional differential tests)")
class DifferentialTests(unittest.TestCase):
    def test_pyyaml_loads_what_we_dump(self):
        import yaml

        rng = random.Random(7)
        for case in range(1500):
            value = _random_value(rng)
            text = yamlite.dumps(value)
            with self.subTest(case=case, text=text):
                self.assertEqual(_canonical(yaml.safe_load(text)), _canonical(value))

    def test_everything_we_accept_loads_identically_in_pyyaml(self):
        import yaml

        rng = random.Random(99)
        pieces = ["a", "b", "k", ": ", ": ", ":", " ", "  ", "- ", "-", "[", "]", "{", "}", ", ", ",", "|", ">", "-", "+", "'", '"', "#", " #", "\n", "\n",
                  "\n", "\n  ", "\n  ", "\n    ", "\t", "\\", "\\n", "1", "0", ".", "e", "E", "?", "~", "=", "<", "&", "*", "!", "%", "@", "`", "yes",
                  "null", "true", "---", "...", "\u00a0", ".inf", "+1", "_"]
        accepted = 0
        for case in range(60000):
            text = "".join(rng.choice(pieces) for _ in range(rng.randint(1, 14)))
            try:
                ours = yamlite.loads(text)
            except YamlError:
                continue
            accepted += 1
            try:
                theirs = yaml.safe_load(text)
            except Exception as exc:
                self.fail("case %d: %r -> %r, but PyYAML rejects it: %s" % (case, text, ours, str(exc).split("\n")[0]))
            self.assertEqual(_canonical(ours), _canonical(theirs), "case %d: %r" % (case, text))
        self.assertGreater(accepted, 2000)


if __name__ == "__main__":
    unittest.main()
