"""Offline checks for prop coverage and non-destructive source previews."""

from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import zipfile

import visual_ledger as ledger
import visual_review as review
import visual_review_render as render


class ReviewTests(unittest.TestCase):
    def test_construction_preview_follows_each_release_atlas(self):
        current = render.prop_metadata(None)
        previous = (*current[:2], set())
        for model in ("barrier", "hoarding", "pedbar"):
            lod = f"construction/{model}.lod1.glb"
            family = f"construction/{model}.glb"
            self.assertIsNone(render.atlas_for(lod, family, False, previous))
            self.assertEqual(render.atlas_for(lod, family, False, current), "cargo_steel.jpg")
        for metadata in (previous, current):
            for name, expected in (("box_blue", "cargo_steel.jpg"), ("drums", None)):
                path = f"construction/{name}.glb"
                self.assertEqual(render.atlas_for(path, path, False, metadata), expected)

    def test_mobile_geometry_restores_partial_blocks_and_padded_positions(self):
        # 512 differences of +1 followed by -3 and +256 in a short final block.
        indices = bytes([2]) * 512 + bytes(512) + bytes([5, 0, 0, 2])
        expected = struct.pack("<514H", *range(1, 513), 509, 765)
        position = b"abcdef"
        for padded in (False, True):
            magic = b"DFI2" if padded else b"DFI1"
            body = indices + (position * 128 + bytes(256) if padded else b"")
            header = struct.pack("<4sIII4s4sI4s", magic, 2, 32 + len(body), 4, b"JSON",
                                 b"{}  ", len(body), b"BIN\0")
            table = struct.pack("<II", 32, 514)
            if padded:
                table += struct.pack("<II", 32 + len(indices), 0x80000080)
            packed = header + body + table
            restored = ledger.restore_geometry(packed, "body.glb")
            self.assertEqual(restored, b"glTF" + header[4:] + expected +
                             ((position + bytes(2)) * 128 if padded else b""))
            with self.assertRaises(ValueError):
                ledger.restore_geometry(packed + table, "overlapping.glb")
            with self.assertRaises(ValueError):
                ledger.restore_geometry(packed[:-1], "truncated.glb")

    def test_explicit_variant_selection_keeps_the_whole_family(self):
        paths = ["pine_hp.grove", "pine_hp.lod3", "pine_hp", "pine_hp.impostor", "pine_hp.distant", "pine"]
        rows = []
        for name in paths:
            path = f"forest/{name}.glb"
            rows.append(dict(path=path, family=review.family(path), variant=review.classify(path),
                             maps=["forest_race"], family_source_changed="pine_hp" in path))
        groups = list(render.select_families(rows, ["*.grove.glb"], ["forest_race"], True))
        self.assertEqual(len(groups), 1)
        family, models = groups[0]
        self.assertEqual(family, "forest/pine_hp.glb")
        self.assertEqual([model["variant"] for model in models],
                         ["base", "lod3", "impostor", "distant", "grove"])

    def test_instances_and_declared_kinds_are_distinct(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            placements = folder / "islands.placements"
            placements.write_text("KIND islands/pot.glb\nKIND islands/jar.glb\n"
                                  "INSTANCE islands/pot.glb 0 0 0 0 1\n"
                                  "INSTANCE islands/pot.glb 5 0 0 0 1\n")
            scene = review.read_placements(folder)["islands"]
            self.assertEqual(scene["instances"], 2)
            self.assertEqual(scene["placed_paths"], 1)
            self.assertEqual(scene["declared_without_instances"], ["islands/jar.glb"])
            for invalid in ("KIND ../outside.glb", "INSTANCE islands/pot.glb 0 0 nan 0 1"):
                placements.write_text(invalid)
                with self.assertRaises(ValueError):
                    review.read_placements(folder)

    def test_archive_delta_is_measured_on_the_whole_kit(self):
        with TemporaryDirectory() as tmp:
            kit = "assets/props/forest.tar.zst"
            snapshots = []
            for length in (10, 14):
                path = Path(tmp) / f"{length}.apk"
                with zipfile.ZipFile(path, "w") as apk:
                    apk.writestr(kit, b"x" * length)
                snapshots.append(review.read_apk(path))
            result = review.compare_apks(*snapshots)
            self.assertEqual(result["prop_archives_by_kit"], {"forest": [kit]})
            self.assertEqual(result["prop_archives"][kit]["compressed_bytes_delta"], 4)
            self.assertIsNone(review.compare_apks(None, snapshots[1])["apk_bytes_delta"])

    def test_backface_removal_preserves_source_and_adjacent_triangles(self):
        with TemporaryDirectory() as tmp:
            # The second triangle reverses the first, the third shares one edge.
            indices = bytes([0, 1, 2, 1, 0, 2, 2, 1, 3])
            data = indices + bytes(3)
            doc = {"buffers": [{"byteLength": len(data)}],
                   "bufferViews": [{"buffer": 0, "byteLength": len(indices)}],
                   "accessors": [{"bufferView": 0, "componentType": 5121, "count": 9, "type": "SCALAR"}],
                   "meshes": [{"primitives": [{"indices": 0}]}]}
            chunks = struct.pack("<I4s", len(data), b"BIN\0") + data
            path = Path(render.write_preview_glb(Path(tmp) / "leaf.glb", doc, chunks))
            source = path.read_bytes()
            preview, removed = render.suppress_opposite_faces(path)
            self.assertEqual(removed, 1)
            self.assertEqual(source, path.read_bytes())
            result, blob = render.glb_chunks(preview)
            index = result["meshes"][0]["primitives"][0]["indices"]
            accessor = result["accessors"][index]
            start = 8 + result["bufferViews"][accessor["bufferView"]]["byteOffset"]
            self.assertEqual(accessor["count"], 6)
            self.assertEqual(blob[start:start + 6], bytes([0, 1, 2, 2, 1, 3]))


if __name__ == "__main__":
    unittest.main()
