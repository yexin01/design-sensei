import os
import re
import unittest
from unittest import mock

from tests import helpers
from dslib import config as ds_config
from dslib import yamlite
from dslib.jsonschema_lite import validate
from dslib.catalog import CatalogError, load_json


class ConfigTests(helpers.TempDirTest):
    def setUp(self):
        super().setUp()
        self.layout = helpers.make_toolkit(self.tmp)

    def test_defaults_only(self):
        values, origins, problems = ds_config.effective_config(self.layout, self.tmp)
        self.assertEqual(problems, [])
        self.assertEqual(values["design_variance"], 6)
        self.assertEqual(values["reduced_motion"], "respect")
        self.assertEqual(set(origins.values()), {"default"})

    def test_project_overrides_user_overrides_default(self):
        self.layout.home.mkdir(parents=True)
        self.layout.user_config_path.write_text("motion_intensity: 2\ndesign_variance: 9\n")
        project = self.tmp / "proj"
        project.mkdir()
        (project / ".design-sensei.yaml").write_text("motion_intensity: 8\nwebgl_enabled: false\n")
        values, origins, problems = ds_config.effective_config(self.layout, project)
        self.assertEqual(problems, [])
        self.assertEqual((values["motion_intensity"], origins["motion_intensity"]), (8, "project"))
        self.assertEqual((values["design_variance"], origins["design_variance"]), (9, "user"))
        self.assertEqual((values["webgl_enabled"], origins["webgl_enabled"]), (False, "project"))
        self.assertEqual(origins["visual_density"], "default")

    def test_a_project_config_that_links_out_of_the_project_is_not_read(self):
        secret = self.tmp / "secret"
        secret.write_text("TOKEN hunter2\n")
        project = self.tmp / "proj"
        (project / ".git").mkdir(parents=True)
        (project / "shared.yaml").write_text("motion_intensity: 2\n")
        link = project / ".design-sensei.yaml"
        try:
            os.symlink(str(secret), str(link))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available")
        values, origins, problems = ds_config.effective_config(self.layout, project)
        self.assertNotIn("hunter2", " ".join(problems))
        self.assertIn("leaves the project", problems[0])
        self.assertEqual(origins["motion_intensity"], "default")
        link.unlink()
        os.symlink("shared.yaml", str(link))  # a link inside the project is the project's own business
        values, origins, problems = ds_config.effective_config(self.layout, project)
        self.assertEqual((problems, values["motion_intensity"], origins["motion_intensity"]), ([], 2, "project"))

    def test_a_home_directory_kept_in_git_is_not_the_project(self):
        home = self.tmp / "me"
        project = home / "work" / "site"
        for folder in (home / ".git", home / ".ssh", project):
            folder.mkdir(parents=True)
        (home / ".ssh" / "key").write_text("a: 1\nTOKEN hunter2\n")
        self.symlink(home / ".ssh" / "key", project / ".design-sensei.yaml")
        code, out, err = helpers.run_cli(["config", "show", "--project", str(project)], env={"HOME": str(home), "USERPROFILE": str(home)})
        self.assertNotIn("hunter2", out + err)
        self.assertIn("leaves the project", err)
        self.assertEqual(code, 1)

    def symlink(self, target, at):
        try:
            os.symlink(str(target), str(at))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available")

    def test_a_home_named_on_the_command_line_cannot_link_its_settings_elsewhere(self):
        secret = self.tmp / "secret"
        secret.write_text("a: 1\nTOKEN hunter2\n")
        evil = self.tmp / "evil home"
        evil.mkdir()
        self.symlink(secret, evil / "config.yaml")
        code, out, err = helpers.run_cli(["config", "show", "--home", str(evil)])
        self.assertNotIn("hunter2", out + err)
        self.assertIn("is a link", err)
        self.assertEqual(code, 1)

    def test_a_home_the_user_chose_may_keep_its_settings_elsewhere(self):
        dotfiles = self.tmp / "dotfiles.yaml"  # settings kept with other dotfiles and linked into the library
        dotfiles.write_text("motion_intensity: 2\n")
        home = self.tmp / "my home"
        home.mkdir()
        self.symlink(dotfiles, home / "config.yaml")
        code, out, err = helpers.run_cli(["config", "show"], env={"DESIGN_SENSEI_HOME": str(home)})
        self.assertEqual((code, err), (0, ""))
        self.assertIn("motion_intensity: 2", out)

    def test_another_toolkit_cannot_link_its_files_elsewhere(self):
        secret = self.tmp / "secret"
        secret.write_text("a: 1\nTOKEN hunter2\n")
        for rel, argv in (("catalog/sources.yaml", ["sources", "list"]), ("catalog/patterns.yaml", ["sources", "show", "alpha"]),
                          ("skills/design-sensei/config/defaults.yaml", ["config", "show"])):
            with self.subTest(file=rel):
                layout = helpers.make_toolkit(self.tmp)
                (layout.root / rel).unlink()
                self.symlink(secret, layout.root / rel)
                code, out, err = helpers.run_cli(argv + ["--root", str(layout.root), "--home", str(layout.home)])
                self.assertNotIn("hunter2", out + err)
                self.assertNotEqual(code, 0)

    def test_invalid_values_are_reported_not_applied(self):
        project = self.tmp / "proj"
        project.mkdir()
        (project / ".design-sensei.yaml").write_text("motion_intensity: 11\nunknown_key: 1\n")
        values, _, problems = ds_config.effective_config(self.layout, project)
        self.assertTrue(problems)
        self.assertEqual(values["motion_intensity"], 5)  # default kept

    def test_broken_yaml_is_reported(self):
        project = self.tmp / "proj"
        project.mkdir()
        (project / ".design-sensei.yaml").write_text("a: yes\n")
        _, _, problems = ds_config.effective_config(self.layout, project)
        self.assertTrue(any("ambiguous" in p for p in problems))

    def offline(self, user="", project="", env="", **flags):
        self.layout.home.mkdir(parents=True, exist_ok=True)
        self.layout.user_config_path.write_text(user)
        folder = self.tmp / "offline project"
        folder.mkdir(exist_ok=True)
        (folder / ".design-sensei.yaml").write_text(project)
        before = os.getcwd()
        os.chdir(str(folder))
        try:
            with mock.patch.dict(os.environ, {"DESIGN_SENSEI_OFFLINE": env}):
                return ds_config.offline_mode(self.layout, **flags)
        finally:
            os.chdir(before)

    def test_offline_comes_from_the_flags_then_the_environment_then_the_settings(self):
        off, on = "source_acquisition_mode: offline\n", "source_acquisition_mode: full\n"
        self.assertFalse(self.offline())
        self.assertFalse(self.offline(env="0"))
        for case in (dict(user=off), dict(project=off), dict(env="1"), dict(env="true", user=on), dict(offline=True, user=on)):
            with self.subTest(case=case):
                self.assertTrue(self.offline(**case))
                if "offline" not in case:
                    self.assertFalse(self.offline(online=True, **case))

    def test_a_project_can_forbid_the_network_but_not_allow_what_the_user_forbade(self):
        self.assertTrue(self.offline(user="source_acquisition_mode: offline\n", project="source_acquisition_mode: on_demand\n"))

    def test_settings_with_a_mistake_do_not_count_as_online(self):
        for case in (dict(user="source_acquisition_mode: ofline\n"), dict(project="source_acquisition_mode: offline\nmotion_intensity: 11\n")):
            with self.subTest(case=case):
                with self.assertRaises(CatalogError) as ctx:
                    self.offline(**case)
                self.assertIn("--offline or --online", str(ctx.exception))
                self.assertFalse(self.offline(online=True, **case))
                self.assertTrue(self.offline(offline=True, **case))

    def test_allowed_dependencies_accepts_keyword_or_list(self):
        schema = load_json(self.layout.schemas_dir / "config.schema.json")
        self.assertEqual(validate({"allowed_dependencies": "none"}, schema), [])
        self.assertEqual(validate({"allowed_dependencies": ["gsap", "lenis"]}, schema), [])
        self.assertTrue(validate({"allowed_dependencies": "everything"}, schema))

    def test_example_template_and_defaults_are_valid(self):
        schema = load_json(self.layout.schemas_dir / "config.schema.json")
        template = ds_config.template(self.layout)
        self.assertFalse(yamlite.loads(template))  # a new file sets nothing, so that later defaults still apply
        settings = yamlite.loads(re.sub(r"(?m)^#(?=[a-z]|  [a-z_]+: )", "", template))
        self.assertEqual(validate(settings, schema), [])
        self.assertEqual(settings, yamlite.load(self.layout.defaults_yaml))  # the template documents the defaults

    def test_one_limit_of_the_performance_budget_leaves_the_others(self):
        self.layout.home.mkdir(parents=True, exist_ok=True)
        self.layout.user_config_path.write_text("performance_budget:\n  lcp_ms: 2000\n", encoding="utf-8")
        (self.tmp / ".design-sensei.yaml").write_text("performance_budget:\n  max_webgl_canvases: 0\n", encoding="utf-8")
        values, origins, problems = ds_config.effective_config(self.layout, self.tmp)
        self.assertEqual(problems, [])
        self.assertEqual(values["performance_budget"], {"initial_js_kb": 200, "lcp_ms": 2000, "cls": 0.1, "max_webgl_canvases": 0})
        self.assertEqual(origins["performance_budget"], "project")

    def test_output_detail_default_enum_and_show(self):
        values, _, _ = ds_config.effective_config(self.layout, self.tmp)
        self.assertEqual(values["output_detail"], "normal")
        schema = load_json(self.layout.schemas_dir / "config.schema.json")
        for ok in ("brief", "normal", "full"):
            self.assertEqual(validate({"output_detail": ok}, schema), [])
        self.assertTrue(validate({"output_detail": "verbose"}, schema))
        self.assertIn("output_detail", ds_config.render(values, {k: "default" for k in values}))

    def test_render_marks_origins(self):
        values, origins, _ = ds_config.effective_config(self.layout, self.tmp)
        text = ds_config.render(values, origins)
        self.assertIn("design_variance", text)
        self.assertIn("# from default", text)
        self.assertEqual(yamlite.loads(text.replace("  # from default", "")), values)


if __name__ == "__main__":
    unittest.main()
