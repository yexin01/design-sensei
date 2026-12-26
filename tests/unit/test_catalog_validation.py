import unittest
from unittest import mock

from tests import helpers
from tests.helpers import make_pattern, make_source
import validate_catalog as vc
from dslib import catalog


def errors_for(layout, **kw):
    return vc.run_validation(layout, **kw).errors


class ValidCatalogTests(helpers.TempDirTest):
    def test_minimal_valid_catalog(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()])
        report = vc.run_validation(layout)
        self.assertEqual(report.errors, [])

    def test_real_catalog_has_no_errors(self):
        from dslib.paths import resolve_layout
        layout = resolve_layout(home=str(self.tmp / "home"))
        self.assertEqual(vc.run_validation(layout).errors, [])


class SourceRuleTests(helpers.TempDirTest):
    def validate(self, *sources, **kw):
        layout = helpers.make_toolkit(self.tmp, sources=list(sources), patterns=[])
        return vc.run_validation(layout, **kw).errors

    def assert_error(self, errors, needle):
        self.assertTrue(any(needle in e for e in errors), "expected %r in %s" % (needle, errors))

    def test_duplicate_ids_and_urls(self):
        self.assert_error(self.validate(make_source("a"), make_source("a", url="https://github.com/x/y")), "duplicate source id")
        self.assert_error(self.validate(make_source("a"), make_source("b", url="https://GitHub.com/example/a.git")), "duplicate url")

    def test_duplicate_local_path(self):
        self.assert_error(self.validate(make_source("a", local_path="same"), make_source("b", local_path="same")), "also used by")

    def test_missing_required_metadata(self):
        broken = make_source("a")
        del broken["license"]
        self.assert_error(self.validate(broken), "missing required field 'license'")

    def test_invalid_urls(self):
        for bad in ("not a url", "ftp://example.com/x", "github.com/x/y", ""):
            with self.subTest(url=bad):
                self.assertTrue(self.validate(make_source("a", url=bad)))

    def test_invalid_commit_hash(self):
        for bad in ("abc123", "G" * 40, "A" * 40, "a" * 39):
            with self.subTest(pin=bad):
                self.assert_error(self.validate(make_source("a", pinned_commit=bad)), "pinned_commit")

    def test_missing_pin_is_warning_non_strict_error_strict(self):
        layout = helpers.make_toolkit(self.tmp, sources=[make_source("a", pinned_commit=None)])
        self.assertEqual(vc.run_validation(layout).errors, [])
        self.assertTrue(any("no pinned_commit" in w for w in vc.run_validation(layout).warnings))
        self.assert_error(vc.run_validation(layout, strict=True).errors, "no pinned_commit")

    def test_sparse_rules(self):
        self.assert_error(self.validate(make_source("a", acquisition_method="git_sparse")), "non-empty sparse_paths")
        self.assert_error(self.validate(make_source("a", sparse_paths=["src"])), "only allowed with acquisition_method git_sparse")
        self.assert_error(self.validate(make_source("a", acquisition_method="git_sparse", sparse_paths=["../etc"])), "must not contain '..'")
        self.assertEqual(self.validate(make_source("a", acquisition_method="git_sparse", sparse_paths=["src", "docs/x"])), [])

    def test_website_cannot_be_cloned(self):
        self.assert_error(self.validate(make_source("a", type="website")), "must be reference_only")
        site = make_source("a", type="website", acquisition_method="reference_only", pinned_commit=None, default_branch=None,
                           license="NOASSERTION", license_status="unknown", redistribution_status="reference_only")
        self.assertEqual(self.validate(site), [])

    def test_redistributable_requires_verified_permissive_license(self):
        self.assert_error(self.validate(make_source("a", license_status="pending_verification")), "requires license_status verified")
        self.assert_error(self.validate(make_source("a", license_status="custom_terms")), "redistributable_with_notice")
        self.assert_error(self.validate(make_source("a", license="LicenseRef-Custom-Terms")), "needs a concrete SPDX id")

    def test_unlicensed_and_proprietary_rules(self):
        self.assert_error(self.validate(make_source("a", license_status="not_found", redistribution_status="license_specific", license="NOASSERTION")), "must be unresolved or reference_only")
        self.assert_error(self.validate(make_source("a", license_status="proprietary_terms", redistribution_status="unresolved", license="NOASSERTION")), "proprietary_terms sources must be reference_only")

    def test_verified_cannot_apply_to_reference_only(self):
        self.assert_error(self.validate(make_source("a", acquisition_method="reference_only", pinned_commit=None)), "impossible for a reference-only source")

    def test_future_date_rejected(self):
        self.assert_error(self.validate(make_source("a", last_checked="2999-01-01")), "in the future")

    def test_the_local_path_is_one_folder_that_every_system_can_hold(self):
        for bad in ("../escape", "/abs", ".", "a/b", "Alpha", "a b", ""):  # "." is the library itself; "Alpha" would be "alpha" on macOS and Windows
            with self.subTest(bad):
                self.assert_error(self.validate(make_source("a", local_path=bad)), "local_path")

    def test_unknown_field_rejected(self):
        self.assert_error(self.validate(make_source("a", surprise=True)), "unknown field 'surprise'")

    def test_required_upstream_sources_enforced_in_strict_mode(self):
        errors = self.validate(make_source("a"), strict=True)
        self.assert_error(errors, "required upstream source missing")

    def test_review_for_unknown_source(self):
        review = {"source_id": "ghost", "license_files": [], "spdx_detected": "MIT", "copyright": [],
                  "reviewed_commit": None, "review_status": "auto_checked"}
        layout = helpers.make_toolkit(self.tmp, reviews=[review])
        self.assert_error(vc.run_validation(layout).errors, "review refers to an unknown source")


class PatternRuleTests(helpers.TempDirTest):
    def validate(self, patterns, sources=None, **kw):
        layout = helpers.make_toolkit(self.tmp, sources=sources or [make_source("alpha")], patterns=patterns, **kw.pop("toolkit", {}))
        return vc.run_validation(layout, **kw)

    def assert_error(self, report, needle):
        self.assertTrue(any(needle in e for e in report.errors), "expected %r in %s" % (needle, report.errors))

    def test_unknown_source_and_duplicate_ids(self):
        self.assert_error(self.validate([make_pattern(source_ids=["ghost"])]), "unknown source id 'ghost'")
        self.assert_error(self.validate([make_pattern("x"), make_pattern("x")]), "duplicate pattern id")

    def test_duplicate_across_pattern_files(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern("x")], pattern_files={"more.yaml": [make_pattern("x")]})
        self.assert_error(vc.run_validation(layout), "duplicate pattern id")

    def test_pattern_files_are_merged(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern("one")], pattern_files={"more.yaml": [make_pattern("two")]})
        self.assertEqual(vc.run_validation(layout).errors, [])
        self.assertEqual([p["id"] for p in catalog.load_patterns(layout)], ["one", "two"])

    def test_upstream_pattern_needs_a_source(self):
        self.assert_error(self.validate([make_pattern(source_ids=[], provenance="upstream")]), "needs at least one source_ids")
        self.assertEqual(self.validate([make_pattern(source_ids=[], provenance="original")]).errors, [])

    def test_schema_violations(self):
        self.assert_error(self.validate([make_pattern(category="nonsense")]), "category")
        self.assert_error(self.validate([make_pattern(summary="short")]), "at least 30 characters")
        self.assert_error(self.validate([make_pattern(tags=["Not Kebab"])]), "tags")

    def test_source_paths_checked_against_local_clone(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern(source_paths=["alpha:src/a.js", "alpha:missing.txt"])])
        # source not downloaded: unchecked, no error
        self.assertEqual(vc.run_validation(layout).errors, [])
        (layout.sources_dir / "alpha" / "src").mkdir(parents=True)
        (layout.sources_dir / "alpha" / "src" / "a.js").write_text("x")
        report = vc.run_validation(layout)
        self.assertTrue(any("missing.txt" in e and "does not exist" in e for e in report.errors))
        self.assertFalse(any("src/a.js" in e for e in report.errors))

    def test_source_path_must_use_listed_source_and_be_safe(self):
        report = self.validate([make_pattern(source_paths=["other:x.js"])])
        self.assert_error(report, "not in source_ids")
        (self.tmp / "again").mkdir()
        self.assert_error(self.validate([make_pattern(source_paths=["alpha:../x"])]), "must not contain '..'")

    def test_paths_with_spaces_are_supported(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern(source_paths=["alpha:my dir/file name.js"])])
        (layout.sources_dir / "alpha" / "my dir").mkdir(parents=True)
        (layout.sources_dir / "alpha" / "my dir" / "file name.js").write_text("x")
        self.assertEqual(vc.run_validation(layout).errors, [])

    def test_reference_only_source_has_no_files(self):
        site = make_source("site", type="website", acquisition_method="reference_only", pinned_commit=None, default_branch=None,
                           license="NOASSERTION", license_status="unknown", redistribution_status="reference_only")
        self.assert_error(self.validate([make_pattern(source_ids=["site"], source_paths=["site:x"])], sources=[site]), "reference-only")

    def test_sparse_outside_checkout_is_unchecked_not_error(self):
        sparse = make_source("alpha", acquisition_method="git_sparse", sparse_paths=["src"])
        layout = helpers.make_toolkit(self.tmp, sources=[sparse], patterns=[make_pattern(source_paths=["alpha:docs/readme.md"])])
        (layout.sources_dir / "alpha" / "src").mkdir(parents=True)
        self.assertEqual(vc.run_validation(layout).errors, [])

    def test_declared_license_status_must_match_derived(self):
        bad = make_pattern(license_status="verified")
        sources = [make_source("alpha", license_status="custom_terms", redistribution_status="license_specific", license="LicenseRef-Custom-Terms")]
        self.assert_error(self.validate([bad], sources=sources), "does not match the status derived")

    def test_recipe_required_for_recipe_status_and_must_exist(self):
        self.assert_error(self.validate([make_pattern(implementation_status="recipe_available")]), "requires a recipe path")
        self.assert_error(self.validate([make_pattern(implementation_status="recipe_available", recipe="knowledge/implementation-recipes/x.md")]), "does not exist")
        self.assert_error(self.validate([make_pattern(knowledge_doc="docs/x.md")]), "path under knowledge/")

    def test_warnings_for_motion_without_alternative(self):
        report = self.validate([make_pattern(accessibility={"motion": "intense", "reduced_motion_alternative": False},
                                              performance={"gpu_intensity": "high", "fallback_required": False})])
        self.assertTrue(any("reduced-motion alternative" in w for w in report.warnings))
        self.assertTrue(any("fallback_required is false" in w for w in report.warnings))

    def test_related_must_exist(self):
        self.assert_error(self.validate([make_pattern(related=["ghost"])]), "related pattern 'ghost'")

    def test_coverage_warning_and_strict_error(self):
        layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha"), make_source("beta")], patterns=[make_pattern()])
        self.assertTrue(any("beta" in w for w in vc.run_validation(layout).warnings))
        self.assertTrue(any("beta" in e and "no pattern or knowledge note" in e for e in vc.run_validation(layout, strict=True).errors))


class KnowledgeDocTests(helpers.TempDirTest):
    def doc(self, body="Body text.", **meta):
        data = {"title": "A note", "kind": "guide", "summary": "A summary that is long enough to pass.", "source_ids": ["alpha"], "pattern_ids": [], "updated": "2026-10-09"}
        data.update(meta)
        fm = "\n".join("%s: %s" % (k, v if isinstance(v, str) and k in ("kind",) else __import__("json").dumps(v)) for k, v in data.items())
        return "---\n%s\n---\n\n%s\n" % (fm, body)

    def run_with(self, text, patterns=None):
        layout = helpers.make_toolkit(self.tmp, patterns=patterns or [make_pattern()], docs={"knowledge/guides/a.md": text})
        return layout, vc.run_validation(layout)

    def test_valid_note(self):
        _, report = self.run_with(self.doc())
        self.assertEqual(report.errors, [])

    def test_missing_front_matter(self):
        _, report = self.run_with("# no front matter\n")
        self.assertTrue(any("missing YAML front matter" in e for e in report.errors))

    def test_bad_front_matter_values(self):
        _, report = self.run_with(self.doc(kind="nonsense", source_ids=["ghost"], pattern_ids=["ghost"]))
        text = " ".join(report.errors)
        self.assertIn("kind", text)
        self.assertIn("unknown source 'ghost'", text)
        self.assertIn("unknown pattern 'ghost'", text)

    def test_citations_are_verified_when_source_present(self):
        layout, report = self.run_with(self.doc("See `alpha:src/real.js` and `alpha:src/fake.js:12`."))
        self.assertEqual(report.errors, [])  # not downloaded -> unchecked
        (layout.sources_dir / "alpha" / "src").mkdir(parents=True)
        (layout.sources_dir / "alpha" / "src" / "real.js").write_text("x")
        report = vc.run_validation(layout)
        self.assertEqual(len([e for e in report.errors if "citation" in e]), 1)
        self.assertTrue(any("fake.js" in e for e in report.errors))

    def test_citation_line_suffixes_and_non_source_ids_are_ignored(self):
        layout, _ = self.run_with(self.doc("Use `npm:install` and `alpha:src/real.js#L10-L20` and `alpha:src/real.js:42`."))
        (layout.sources_dir / "alpha" / "src").mkdir(parents=True)
        (layout.sources_dir / "alpha" / "src" / "real.js").write_text("x\n" * 42)
        self.assertEqual(vc.run_validation(layout).errors, [])

    def test_readme_files_are_skipped(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()], docs={"knowledge/guides/README.md": "# plain index\n"})
        self.assertEqual(vc.run_validation(layout).errors, [])


class CliTests(helpers.TempDirTest):
    def test_exit_codes_and_json(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()])
        code, out, _ = helpers.call_main(vc.main, ["validate", "--home", str(layout.home), "--json"], root=layout.root)
        self.assertEqual(code, 0)
        self.assertTrue(__import__("json").loads(out)["ok"])
        (layout.root / "catalog" / "sources.yaml").write_text("schema_version: 1\nsources: []\n")
        code, out, _ = helpers.call_main(vc.main, ["validate", "--home", str(layout.home)], root=layout.root)
        self.assertEqual(code, 1)
        self.assertIn("FAILED", out)

    def test_strict_turns_warnings_into_failure(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()])
        code, _, _ = helpers.call_main(vc.main, ["validate", "--strict", "--home", str(layout.home)], root=layout.root)
        self.assertEqual(code, 1)  # required upstream sources are missing in the fixture

    def test_a_warning_fails_only_with_strict(self):
        layout = helpers.make_toolkit(self.tmp)
        report = vc.Report()
        report.warn("somewhere", "something is odd")
        with mock.patch.object(vc, "run_validation", return_value=report):
            for flags, expected in (([], 0), (["--strict"], 1)):
                with self.subTest(flags):
                    self.assertEqual(helpers.call_main(vc.main, ["validate", "--home", str(layout.home)] + flags, root=layout.root)[0], expected)


class SkillDocTests(helpers.TempDirTest):
    def validate(self, text, relpath="skills/design-sensei/references/x.md", extra=None):
        docs = {relpath: text}
        docs.update(extra or {})
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern("known-pattern")], docs=docs)
        return layout, vc.run_validation(layout).errors

    def test_valid_links_pass(self):
        _, errors = self.validate("# X\n\nUse [[known-pattern]] and [note](../../../knowledge/guides/n.md).\n",
                                  extra={"knowledge/guides/n.md": "---\ntitle: \"Note\"\nkind: guide\nsummary: \"A summary that is long enough to pass.\"\nsource_ids: []\npattern_ids: []\nupdated: \"2026-10-09\"\n---\nbody\n"})
        self.assertEqual(errors, [])

    def test_unknown_pattern_id_and_broken_link_are_errors(self):
        _, errors = self.validate("# X\n\n[[ghost-pattern]] and [gone](../../../knowledge/missing.md) and [ext](https://example.com) and [anchor](#x)\n")
        self.assertTrue(any("[[ghost-pattern]]" in e for e in errors))
        self.assertTrue(any("broken relative link ../../../knowledge/missing.md" in e for e in errors))
        self.assertEqual(len(errors), 2)

    def test_citations_in_skill_docs_are_checked(self):
        layout, errors = self.validate("# X\n\nSee `alpha:src/real.js` and `alpha:src/fake.js`.\n", relpath="skills/design-sensei/patterns/p.md")
        self.assertEqual(errors, [])
        (layout.sources_dir / "alpha" / "src").mkdir(parents=True)
        (layout.sources_dir / "alpha" / "src" / "real.js").write_text("x")
        errors = vc.run_validation(layout).errors
        self.assertEqual(len(errors), 1)
        self.assertIn("fake.js", errors[0])


def review(sid="alpha", **overrides):
    data = {"source_id": sid, "license_files": [], "spdx_detected": "MIT", "copyright": [], "reviewed_commit": "a" * 40, "review_status": "auto_checked"}
    data.update(overrides)
    return data


class VerifiedNeedsItsLedgerTests(helpers.TempDirTest):
    """'verified' and 'copyable' must agree with what the licence scan recorded."""

    def run_with(self, src, reviews):
        return vc.run_validation(helpers.make_toolkit(self.tmp, sources=[src], reviews=reviews))

    def test_the_catalog_cannot_relabel_what_the_scan_found(self):
        for detected in ("NONE", "LicenseRef-MIT-Commons-Clause", "Apache-2.0"):
            with self.subTest(detected):
                errors = self.run_with(make_source("alpha"), [review(spdx_detected=detected)]).errors
                self.assertTrue(any("alpha" in e and detected in e for e in errors), errors)
        self.assertEqual(self.run_with(make_source("alpha"), [review()]).errors, [])
        errors = self.run_with(make_source("alpha"), [review(review_status="needs_human_review")]).errors
        self.assertTrue(errors)

    def test_a_person_can_accept_an_unrecognised_text_but_not_another_license(self):
        accepted = review(spdx_detected="LicenseRef-Custom", review_status="human_reviewed")
        self.assertEqual(self.run_with(make_source("alpha"), [accepted]).errors, [])
        self.assertTrue(self.run_with(make_source("alpha"), [review(spdx_detected="Apache-2.0", review_status="human_reviewed")]).errors)

    def test_missing_stale_and_duplicate_reviews_are_reported_for_unverified_sources_too(self):
        src = make_source("alpha", license_status="custom_terms", redistribution_status="license_specific")
        self.assertTrue(any("alpha" in w and "review" in w for w in self.run_with(src, []).warnings))
        self.assertTrue(any("alpha" in w for w in self.run_with(src, [review(reviewed_commit="b" * 40)]).warnings))
        self.assertTrue(any("alpha" in e for e in self.run_with(src, [review(), review()]).errors))
        self.assertEqual([w for w in self.run_with(src, [review()]).warnings if "alpha" in w], [])


class MalformedInputTests(helpers.TempDirTest):
    """A file that fails its schema is reported completely; nothing crashes."""

    def test_wrong_types_are_errors_not_tracebacks(self):
        no_method = make_source("alpha")
        del no_method["acquisition_method"]
        cases = [
            {"sources": [no_method], "patterns": [make_pattern()]},
            {"patterns": [make_pattern(source_ids=5)]},
            {"patterns": [make_pattern(accessibility="x", performance=3)]},
            {"sources": [make_source("alpha", license_exceptions="all", sparse_paths=7)], "patterns": [make_pattern()]},
            {"reviews": [5]},
            {"reviews": [review(license_files="x")]},
            {"docs": {"knowledge/guides/a.md": "---\ntitle: \"T\"\nkind: guide\nsummary: \"A summary that is long enough to pass.\"\n"
                                              "source_ids: 5\npattern_ids: 5\nupdated: \"2026-10-09\"\n---\nbody\n"}},
        ]
        for case in cases:
            with self.subTest(sorted(case)):
                self.assertTrue(vc.run_validation(helpers.make_toolkit(self.tmp, **case)).errors)

    def test_every_broken_entry_is_named(self):
        bad = make_source("alpha", license_status="nonsense")
        worse = make_source("beta", pinned_commit="zzz")
        errors = vc.run_validation(helpers.make_toolkit(self.tmp, sources=[bad, worse])).errors
        self.assertTrue(any("license_status" in e for e in errors) and any("pinned_commit" in e for e in errors), errors)


class CheckoutPathTests(helpers.TempDirTest):
    def layout(self, **overrides):
        layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha", **overrides)], reviews=[review()])
        root = layout.sources_dir / "alpha"
        (root / "docs" / "[slug]").mkdir(parents=True, exist_ok=True)
        (root / "docs" / "[slug]" / "page.tsx").write_text("x")
        (root / "docs" / "guide.md").write_text("x")
        return layout

    def test_a_bracket_in_a_folder_name_is_taken_literally(self):
        layout = self.layout()
        status = vc.check_path_reference(vc.Report(), layout, {"alpha": make_source("alpha")}, "alpha", "docs/[slug]/page.tsx")
        self.assertEqual(status[0], "ok")

    def test_every_sparse_path_must_be_a_folder(self):
        sparse = {"acquisition_method": "git_sparse"}
        self.assertEqual(vc.run_validation(self.layout(sparse_paths=["docs"], **sparse)).errors, [])
        for typo in ("doc", "docs/guide.md"):
            with self.subTest(typo):
                errors = vc.run_validation(self.layout(sparse_paths=["docs", typo], **sparse)).errors
                self.assertTrue(any("is not a folder" in e for e in errors), errors)

    def test_a_path_outside_the_sparse_set_cannot_pass_when_sources_are_required(self):
        pattern = make_pattern(source_paths=["alpha:dcos/guide.md"])
        layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha", acquisition_method="git_sparse", sparse_paths=["docs"])],
                                      patterns=[pattern], reviews=[review()])
        (layout.sources_dir / "alpha" / "docs").mkdir(parents=True)
        self.assertEqual(vc.run_validation(layout).errors, [])
        errors = vc.run_validation(layout, require_sources=True).errors
        self.assertTrue(any("cannot be verified" in e for e in errors), errors)


class LicenseExceptionTests(helpers.TempDirTest):
    PART = {"path": "src/fonts", "license": "OFL-1.1", "note": "Fonts ship their own licence."}

    def errors(self, parts, files=("src/fonts/a.ttf",), **overrides):
        src = make_source("alpha", license_exceptions=parts, **overrides)
        layout = helpers.make_toolkit(self.tmp, sources=[src], reviews=[review()])
        for rel in files:
            (layout.sources_dir / "alpha" / rel).parent.mkdir(parents=True, exist_ok=True)
            (layout.sources_dir / "alpha" / rel).write_text("x")
        return vc.run_validation(layout).errors

    def test_a_declared_part_is_accepted(self):
        self.assertEqual(self.errors([self.PART]), [])

    def test_shape_and_paths_are_checked(self):
        for bad in (dict(self.PART, path="../out"), dict(self.PART, path="/etc"), dict(self.PART, license="CC BY"),
                    dict(self.PART, note="two\nlines"), dict(self.PART, note="  "), dict(self.PART, extra="x"), {"path": "src"}):
            with self.subTest(bad):
                self.assertTrue(self.errors([bad]))

    def test_the_path_must_exist_and_be_downloaded(self):
        for missing in ("src/font", "src/*", "."):  # a pattern or "everything" would cover nothing
            with self.subTest(missing):
                self.assertTrue(any("does not exist" in e for e in self.errors([dict(self.PART, path=missing)])))
        outside = self.errors([self.PART], files=(), acquisition_method="git_sparse", sparse_paths=["docs"])
        self.assertTrue(any("license_exceptions" in e for e in outside), outside)

    def test_one_short_text_per_part(self):
        sources = {"alpha": make_source("alpha", license_exceptions=[self.PART]), "beta": make_source("beta")}
        self.assertEqual(catalog.license_exceptions(["beta", "alpha", "alpha", "ghost"], sources),
                         ["`alpha:src/fonts` (OFL-1.1): Fonts ship their own licence."])

    def test_the_source_index_shows_them(self):
        import build_index
        layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha", license_exceptions=[self.PART])])
        self.assertIn("- Parts under other terms: `alpha:src/fonts` (OFL-1.1)", build_index.generate_docs(layout)["by-source.md"])

    def test_the_committed_catalog_records_the_share_alike_data(self):
        from dslib.paths import resolve_layout
        sources = catalog.by_id(catalog.load_sources(resolve_layout(home=str(self.tmp / "h"))))
        self.assertTrue(any("CC-BY-SA-4.0" in line for line in catalog.license_exceptions(["shaders-com"], sources)))


class MostRestrictiveTests(unittest.TestCase):
    def test_an_unknown_source_or_value_counts_as_the_most_restrictive(self):
        sources = {"a": make_source("a"), "b": make_source("b", license_status="new-word", redistribution_status="new-word")}
        for ids in (["a", "ghost"], ["a", "b"]):
            with self.subTest(ids):
                self.assertEqual(catalog.derive_license_status(ids, sources), "proprietary_terms")
                self.assertEqual(catalog.derive_redistribution(ids, sources), "reference_only")
        self.assertEqual(catalog.derive_license_status(["a"], sources), "verified")


class DateTests(helpers.TempDirTest):
    def test_a_maintainer_east_of_the_ci_machine_is_not_in_the_future(self):
        import datetime
        ahead = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=14)).date()
        for day, ok in ((ahead, True), (ahead + datetime.timedelta(days=1), False)):
            with self.subTest(day):
                errors = vc.run_validation(helpers.make_toolkit(self.tmp, sources=[make_source("alpha", last_checked=day.isoformat())], reviews=[review()])).errors
                self.assertEqual(not errors, ok, errors)


class AllMarkdownTests(helpers.TempDirTest):
    NOTE = ("---\ntitle: \"%s\"\nkind: %s\nsummary: \"A summary that is long enough to pass.\"\nsource_ids: [alpha]\npattern_ids: []\n"
            "updated: \"2026-10-09\"\n---\n\n%s\n")

    def errors(self, rel, body, extra=None, patterns=None):
        text = self.NOTE % ("A note", "guide", body) if rel.startswith("knowledge/") else body
        docs = dict(extra or {}, **{rel: text})
        layout = helpers.make_toolkit(self.tmp, patterns=patterns or [make_pattern()], docs=docs, reviews=[review()])
        root = layout.sources_dir / "alpha" / "src"
        root.mkdir(parents=True, exist_ok=True)
        (root / "real.js").write_text("one\ntwo\n")
        return vc.run_validation(layout).errors

    def test_links_anchors_ids_and_citations_everywhere(self):
        body = "# Title\n\n[gone](missing.md) [nowhere](#no-such-heading) [[ghost]] `alhpa:src/real.js` `alpha:src/real.js:3`\n"
        for rel in ("knowledge/guides/a.md", "skills/design-sensei/SKILL.md", "commands/c.md", "agents/a.md", "docs/d.md", "README.md"):
            with self.subTest(rel):
                errors = " | ".join(self.errors(rel, body))
                for needle in ("missing.md", "#no-such-heading", "[[ghost]]", "alhpa", "points at line 3"):
                    self.assertIn(needle, errors)

    def test_what_only_shows_syntax_is_not_checked(self):
        body = ("# A (b) heading\n\n## Same\n\n## Same\n\n[one](#a-b-heading) [two](#same-1) [p](<pic (1).md>) [ref][r]\n\n"
                "[r]: #same\n\n`[x](missing.md)` `[[ghost]]` `npm:install` `alpha:src/real.js#L1-L2`\n\n```\n[y](missing.md) [[ghost]]\n```\n")
        self.assertEqual(self.errors("docs/d.md", body, extra={"docs/pic (1).md": "x"}), [])

    def test_a_recipe_link_must_point_at_a_recipe(self):
        note = self.NOTE % ("Note", "guide", "x")
        errors = self.errors("docs/d.md", "x", extra={"knowledge/guides/n.md": note},
                             patterns=[make_pattern(recipe="knowledge/guides/n.md")])
        self.assertTrue(any("recipe" in e for e in errors), errors)

    def test_a_recipe_may_be_folded_into_the_patterns_own_note(self):
        note = self.NOTE % ("Note", "animation", "x")
        errors = self.errors("docs/d.md", "x", extra={"knowledge/animations/n.md": note},
                             patterns=[make_pattern(recipe="knowledge/animations/n.md", knowledge_doc="knowledge/animations/n.md")])
        self.assertEqual([e for e in errors if "recipe" in e], [])

    def test_a_pattern_cannot_be_related_to_itself(self):
        errors = self.errors("docs/d.md", "x", patterns=[make_pattern("demo-pattern", related=["demo-pattern"])])
        self.assertTrue(any("itself" in e for e in errors), errors)

    def test_an_orphan_recipe_is_a_warning(self):
        layout = helpers.make_toolkit(self.tmp, patterns=[make_pattern()], docs={"knowledge/implementation-recipes/r.md": self.NOTE % ("R", "recipe", "x")})
        self.assertTrue(any("no pattern names this recipe" in w for w in vc.run_validation(layout).warnings))


class RealSkillTests(unittest.TestCase):
    def test_skill_has_all_referenced_files_and_valid_front_matter(self):
        from dslib import knowledge
        skill = helpers.ROOT / "skills" / "design-sensei" / "SKILL.md"
        meta, _, error = knowledge.parse_frontmatter(skill.read_text(encoding="utf-8"))
        self.assertIsNone(error)
        self.assertEqual(meta["name"], "design-sensei")
        self.assertLess(len(meta["description"]), 1536)
        self.assertLessEqual(len(skill.read_text(encoding="utf-8").splitlines()), 500)
        refs = sorted(p.name for p in (skill.parent / "references").glob("*.md"))
        self.assertEqual(refs, sorted(["art-direction.md", "design-principles.md", "typography.md", "color-systems.md", "layout-composition.md",
                                       "component-selection.md", "motion-design.md", "shaders-and-webgl.md", "three-dimensional-design.md",
                                       "responsive-design.md", "accessibility.md", "performance.md", "design-qa.md", "source-usage.md",
                                       "anti-slop.md", "critique-loop.md", "redesign.md", "modern-css.md"]))
        self.assertEqual(len(list((skill.parent / "patterns").glob("*.md"))), 25)


if __name__ == "__main__":
    unittest.main()
