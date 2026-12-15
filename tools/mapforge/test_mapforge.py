"""Mapforge CLI regression tests. Set TMPDIR to the Ironflare SSD scratch directory."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from mapforge.catalog import ROOT, THEMES, ForgeError, selected_bytes
from mapforge.inspect_maps import DEFAULT_VIEWS, MAPS, read_views, reference_images, review_html, select_views
from mapforge.recipe import GENERATED_HEADER, map_id

CLI = ROOT / "tools/mapforge.py"
SCRATCH = Path(os.environ.get("TMPDIR", Path.home() / "ssd/tmp"))


class MapforgeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="mapforge-tests-", dir=SCRATCH)
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)

    def cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), *map(str, args)],
            cwd=self.workspace,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout, result.stderr

    def recipe(self, name="draft.json", **overrides):
        data = {
            "schema": 1,
            "id": "mapforge_test_draft",
            "name": 'Boulder & "Pines"',
            "note": "A small authoring test",
            "kit": "forest",
            "props": [{"asset": "oak", "at": [0, 0]}],
            **overrides,
        }
        path = self.workspace / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_each_shipped_kit_has_a_valid_starter(self):
        for kit in THEMES:
            with self.subTest(kit=kit):
                recipe = self.workspace / f"{kit}.json"
                out = self.workspace / kit
                self.cli("new", "mapforge_test_draft", recipe, "--kit", kit)

                report = json.loads(self.cli("validate", recipe, "--json")[0])
                self.assertEqual(report["errors"], [])
                self.assertGreater(report["totals"]["placements"], 100)
                self.assertGreater(report["totals"]["collision_pieces"], 0)
                self.assertGreater(report["totals"]["lane_segments"], 0)
                self.assertEqual(report["additional_prop_asset_bytes"], 0)
                for metric, limit in report["limits"].items():
                    self.assertLessEqual(report["totals"][metric], limit)

                self.cli("build", recipe, "--out", out)
                self.assertEqual({path.name for path in out.iterdir()},
                                 {"mapforge_test_draft.zig", "layout.svg", "report.json"})
                zig = (out / "mapforge_test_draft.zig").read_text()
                self.assertIn(".ready = false", zig)
                self.assertIn(f'@import("{kit}_kit.zig")', zig)
                self.assertEqual(json.loads((out / "report.json").read_text()), report)
                self.assertEqual(ET.parse(out / "layout.svg").getroot().tag, "{http://www.w3.org/2000/svg}svg")

    def test_preview_escapes_titles_and_retains_recipe(self):
        recipe = self.recipe()
        before = recipe.read_bytes()
        out = self.workspace / "preview.svg"
        self.cli("preview", recipe, "--out", out)
        svg = ET.parse(out).getroot()
        self.assertEqual(svg.find("{http://www.w3.org/2000/svg}title").text, 'Boulder & "Pines" layout')
        self.assertEqual(recipe.read_bytes(), before)

    def test_malformed_recipe_points_to_the_problem(self):
        cases = [
            ({"schema": 2}, "expected version 1"),
            ({"props": [{"asset": "missing", "at": [0, 0]}]}, "Run catalog forest"),
            ({"props": [{"asset": "oak", "at": [175, 175]}]}, "extends beyond terrain"),
            ({"props": [{"asset": "ranger", "at": [0, 0], "yaw": 45}]}, "require 90° rotations"),
            ({"instances": [{"prefab": "missing", "at": [0, 0]}]}, "unknown prefab"),
            ({"spots": {"spawns": [{"at": [0, 0]}]}}, "expected 3 to 96 entries"),
            ({"unexpected": True}, "unknown field(s) unexpected"),
        ]
        for changes, message in cases:
            with self.subTest(changes=changes):
                _, error = self.cli("validate", self.recipe(**changes), status=1)
                self.assertIn(message, error)
        bad_json = self.workspace / "bad.json"
        bad_json.write_text('{"schema":1,"schema":1}')
        self.assertIn("duplicate JSON key", self.cli("validate", bad_json, status=1)[1])

    def test_generated_texture_cost_is_independent_of_local_cache(self):
        props = self.workspace / "props"
        props.mkdir()
        source = props / "oak.glb"
        source.write_bytes(b"tree")
        texture = props / "oak.m1.etc"
        entry = {"src": ["props/oak.glb", 0], "p": "props/oak.m1.etc",
                 "s": hashlib.sha256(source.read_bytes()).hexdigest(),
                 "w": 8, "h": 8, "n": 2, "rgba": True}
        (self.workspace / "tools").mkdir()
        (self.workspace / "tools/etcgen.json").write_text(json.dumps({
            "entries": [dict(entry, s="old", w=16), entry],
        }))
        with patch("mapforge.catalog.ROOT", self.workspace), patch("mapforge.catalog.PROPS", props):
            self.assertEqual(selected_bytes({source}), 4 + 98)
            texture.write_bytes(bytes(98))
            self.assertEqual(selected_bytes({source, texture}), 4 + 98)

    def test_over_budget_recipe_never_stages_zig(self):
        recipe = self.recipe(props=[
            {"asset": "forest/oak", "at": [0, 0]},
            {"asset": "forest/young", "at": [10, 0]},
            {"asset": "alpine/pine", "at": [20, 0]},
        ])
        report = json.loads(self.cli("validate", recipe, "--json", status=1)[0])
        self.assertGreater(report["totals"]["selected_prop_bytes"], report["limits"]["selected_prop_bytes"])
        self.assertTrue(any("selected prop bytes" in error for error in report["errors"]))
        out = self.workspace / "over-budget"
        self.assertIn("correct the recipe errors", self.cli("build", recipe, "--out", out, status=1)[1])
        self.assertFalse(out.exists())

    def test_outputs_protect_sources_and_explicitly_require_overwrite(self):
        recipe = self.recipe()
        out = self.workspace / "staged"
        self.cli("build", recipe, "--out", out)
        source = out / "mapforge_test_draft.zig"
        source_before = source.read_bytes()
        self.assertIn("already exists", self.cli("build", recipe, "--out", out, status=1)[1])
        self.cli("build", recipe, "--out", out, "--force")
        self.assertEqual(source.read_bytes(), source_before)
        self.assertIn("protected repository", self.cli("new", "mapforge_test_draft", ROOT / "src", "--force", status=1)[1])

        input_in_stage = self.recipe(name="staged/report.json")
        before = input_in_stage.read_bytes()
        self.assertIn("overwrite the input recipe",
                      self.cli("build", input_in_stage, "--out", out, "--force", status=1)[1])
        self.assertEqual(input_in_stage.read_bytes(), before)

        link = self.workspace / "linked.svg"
        link.symlink_to(source)
        self.assertIn("protected repository", self.cli("preview", recipe, "--out", link, "--force", status=1)[1])
        self.assertEqual(source.read_bytes(), source_before)
        link.unlink()
        link.hardlink_to(recipe)
        self.assertIn("hard link", self.cli("preview", recipe, "--out", link, "--force", status=1)[1])

    def test_map_names_conflict_with_zig_and_existing_maps(self):
        for value in ("../escape", "CamelCase", "forest", "town", "registry", "test", "u8", "void"):
            with self.subTest(value=value):
                target = self.workspace / "new.json"
                self.cli("new", value, target, status=1)
                self.assertFalse(target.exists())
                self.cli("validate", self.recipe(id=value), status=1)

    def test_integrated_mapforge_source_allows_recipe_iteration(self):
        maps = self.workspace / "maps"
        maps.mkdir()
        (self.workspace / "terrain.zig").write_text("pub const Map = enum { draft, };")
        with patch("mapforge.recipe.MAPS", maps):
            with self.assertRaisesRegex(ForgeError, "registered map"):
                map_id("draft")
            (maps / "draft.zig").write_text(GENERATED_HEADER + "\npub const def = undefined;\n")
            self.assertEqual(map_id("draft"), "draft")
            with self.assertRaisesRegex(ForgeError, "registered map"):
                map_id("draft", new=True)

    def test_inspect_list_and_camera_settings(self):
        views = read_views(DEFAULT_VIEWS)
        self.assertEqual(len(views), 28)
        self.assertEqual({view.map for view in views.values()}, set(MAPS))
        selected, _ = self.cli("inspect", "--map", "forest_race", "--view", "forest_race-grid", "--list")
        self.assertEqual(selected, "forest_race-grid grid\n")
        self.assertIn("unknown view", self.cli("inspect", "--view", "missing", "--list", status=1)[1])
        for view in views.values():
            env = view.environment()
            self.assertEqual(env["DF_WIN"], "1600x900")
            self.assertEqual(env["DF_TEST_SEED"], "1831")
        grid = views["forest_race-grid"].environment()
        self.assertEqual(grid["DF_SHOTRUN"], "13")
        self.assertNotIn("DF_CAM", grid)
        static = views["forest-cabin"].environment()
        self.assertEqual(static["DF_SHOTAT"], "8")
        self.assertEqual(static["DF_CAM"], "51.5,4.2,-0.5,1.893,0.05")

    def test_inspect_rejects_unsafe_and_malformed_view_files(self):
        path = self.workspace / "views"
        for line in ("forest-../bad 0,0,0,0,0", "forest-good 1,2,3,4", "forest-good 0,NaN,0,0,0", "forest-good grid"):
            with self.subTest(line=line):
                path.write_text(line + "\n")
                self.assertIn(f"{path}:1:", self.cli("inspect", "--views", path, "--list", status=1)[1])

    def test_inspect_review_links_matching_and_named_pngs(self):
        views = select_views(read_views(DEFAULT_VIEWS), None, ["forest-cabin", "forest-porch"])
        folder = self.workspace / "reference"
        folder.mkdir()
        named = folder / "Cabin with & shadows.png"
        named.touch()
        (folder / "forest-porch.png").touch()
        matches = reference_images(folder, ["forest-cabin=" + named.name], views)
        self.assertEqual(set(matches), {"forest-porch", "forest-cabin"})
        page = review_html(self.workspace / "frames", views, matches)
        self.assertIn("../reference/Cabin%20with%20%26%20shadows.png", page)
        self.assertIn('src="forest-porch.png"', page)
        self.assertIn('href="#forest-cabin"', page)


if __name__ == "__main__":
    unittest.main()
