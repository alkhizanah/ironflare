import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import lighting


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
        self.write("src/client/hud.zig")
        self.write("src/client/assets/props/forest/pine.m1.etc")
        self.assertEqual(original, dict(lighting.keys(maps)))

        self.write("src/shared/maps/forest.zig", "changed")
        changed = dict(lighting.keys(maps))
        self.assertEqual(original["japan"], changed["japan"])
        self.assertNotEqual(original["forest"], changed["forest"])
        self.assertNotEqual(original["forest_race"], changed["forest_race"])

        self.write("src/client/lightbake.zig")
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
