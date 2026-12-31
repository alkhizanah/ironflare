import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import assetdeps
import lighting


class AssetToolsTest(unittest.TestCase):
    def test_existing_interpreter_needs_no_install(self):
        with patch("assetdeps.importlib.util.find_spec", return_value=object()), \
                patch("assetdeps.subprocess.run") as run, patch.dict(os.environ, {}, clear=True):
            assetdeps.ensure()
            run.assert_not_called()
            self.assertNotIn("PYTHONPATH", os.environ)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux asset builder")
    def test_missing_tools_are_local_and_reusable(self):
        def install(command):
            target = Path(command[command.index("--target") + 1])
            self.assertTrue(target.is_relative_to(cache))
            target.mkdir(parents=True, exist_ok=True)
            for module in assetdeps.MODULES:
                (target / f"{module}.py").touch()
            return subprocess.CompletedProcess(command, 0)

        with tempfile.TemporaryDirectory() as tmp, patch.object(sys, "path", sys.path.copy()), \
                patch.dict(os.environ, {"ZIG_LOCAL_CACHE_DIR": tmp, "PYTHONPATH": "existing"}, clear=True), \
                patch("assetdeps.importlib.util.find_spec", return_value=None), \
                patch("assetdeps.subprocess.run", side_effect=install) as run:
            cache = Path(tmp).resolve()
            assetdeps.ensure()
            target = Path(sys.path[0])
            self.assertEqual(os.environ["PYTHONPATH"], str(target) + os.pathsep + "existing")
            assetdeps.ensure()
            run.assert_called_once()
            (target / "etcpak.py").unlink()
            assetdeps.ensure()
            self.assertEqual(run.call_count, 2)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux asset builder")
    def test_failed_install_can_retry(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"ZIG_LOCAL_CACHE_DIR": tmp}, clear=True), \
                patch("assetdeps.importlib.util.find_spec", side_effect=lambda m: None if m == "etcpak" else object()), \
                patch("assetdeps.subprocess.run", return_value=subprocess.CompletedProcess([], 1)) as run:
            for _ in range(2):
                with self.assertRaisesRegex(SystemExit, "Missing etcpak"):
                    assetdeps.ensure()
            self.assertEqual(run.call_count, 2)
            self.assertNotIn("PYTHONPATH", os.environ)


class LightingCacheTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        paths = patch.multiple(lighting, ROOT=self.root, CACHE=self.root / "cache")
        paths.start()
        self.addCleanup(paths.stop)

    def write(self, rel, data="fixture"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
        return path

    def test_map_and_shared_inputs(self):
        maps = ("japan", "forest", "forest_race")
        for name in maps:
            self.write(f"src/shared/maps/{name}.zig")
        original = dict(lighting.keys(maps))
        for rel in ("hud.zig", "main.zig", "settings.zig", "soldier.zig", "baked/aurora.jpg",
                    "assets/pvs/forest.bin"):
            self.write(f"src/client/{rel}")
        self.write("build.zig")
        self.write("src/client/assets/props/forest/pine.m1.etc")
        self.assertEqual(original, dict(lighting.keys(maps)))

        self.write("src/shared/maps/forest.zig", "changed")
        changed = dict(lighting.keys(maps))
        self.assertEqual(original["japan"], changed["japan"])
        self.assertNotEqual(original["forest"], changed["forest"])
        self.assertNotEqual(original["forest_race"], changed["forest_race"])

        # All three modules contribute to static scene rendering.
        for module in ("render", "gfx", "lightbake"):
            before = dict(lighting.keys(maps))
            self.write(f"src/client/{module}.zig")
            for name, key in lighting.keys(maps):
                self.assertNotEqual(before[name], key, module)

        raised = dict(lighting.keys(maps))
        with patch.object(lighting, "VERSION", lighting.VERSION + 1):
            for name, key in lighting.keys(maps):
                self.assertNotEqual(raised[name], key)

    def test_prop_change_only_touches_maps_that_use_it(self):
        maps = ("japan", "forest", "forest_race")
        self.write("src/shared/maps/registry.zig", '@import("japan.zig") @import("forest.zig")')
        self.write("src/shared/maps/api.zig", '@import("registry.zig")')
        self.write("src/shared/maps/japan_kit.zig", '"japan/gate.glb"')
        self.write("src/shared/maps/forest_kit.zig", '"forest/oak.glb"')
        self.write("src/shared/maps/japan.zig", '@import("api.zig") @import("japan_kit.zig")')
        self.write("src/shared/maps/forest.zig", '@import("api.zig") @import("forest_kit.zig")')
        self.write("src/shared/maps/forest_race.zig", '@import("forest.zig")')
        for rel in ("japan/gate.glb", "forest/oak.glb", "loose/rock.glb"):
            self.write(f"src/client/assets/props/{rel}")
        with patch.object(lighting, "MAPS", list(maps)):
            original = dict(lighting.keys(maps))
            self.assertEqual(original["forest"], dict(lighting.keys(["forest"]))["forest"])

            self.write("src/client/assets/props/forest/oak.glb", "changed")
            changed = dict(lighting.keys(maps))
            self.assertEqual(original["japan"], changed["japan"])
            self.assertNotEqual(original["forest"], changed["forest"])
            self.assertNotEqual(original["forest_race"], changed["forest_race"])

            self.write("src/client/assets/props/loose/rock.glb", "changed")
            for name, key in lighting.keys(maps):
                self.assertNotEqual(changed[name], key)

    def test_missing_stale_and_corrupt_outputs(self):
        name = "forest_race"
        folder = lighting.CACHE / name
        self.write(folder / "tracks/forest_race.probes", "1 2 3\n4 5 6\n")
        for rel in lighting.files(folder, name):
            if not rel.endswith(".probes"):
                self.write(folder / rel)
        manifest = {"key": "original", "files": lighting.checksums(folder, name)}
        self.write(folder / "manifest.json", json.dumps(manifest))
        self.assertTrue(lighting.valid(name, "original"))
        self.assertFalse(lighting.valid(name, "changed"))
        with patch.object(lighting, "SAME_BAKE", {"original": "renamed"}):
            self.assertTrue(lighting.valid(name, "renamed"))
            self.assertFalse(lighting.valid(name, "original"))
        for rel in ("tracks/forest_race.probe1.jpg", "textures/forest_race_road_lit.bin.zst",
                    "textures/forest_race_lit.etc"):
            path = folder / rel
            path.unlink()
            self.assertFalse(lighting.valid(name, "original"))
            self.write(path, "corrupt")
            self.assertFalse(lighting.valid(name, "original"))
            self.write(path)
        self.assertTrue(lighting.valid(name, "original"))


if __name__ == "__main__":
    unittest.main()
