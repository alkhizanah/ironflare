"""Regression test for the offline prop review register."""

import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image


CLI = Path(__file__).with_name("prop_review.py")
SCRATCH = Path(os.environ.get("TMPDIR", Path.home() / "ssd/tmp"))


class PropReviewTest(unittest.TestCase):
    def test_counts_and_reviews_keep_the_placed_lod_separate(self):
        with tempfile.TemporaryDirectory(prefix="prop-review-", dir=SCRATCH) as tmp:
            workspace = Path(tmp)
            counts = workspace / "counts"
            counts.mkdir()
            header = "class,prop_file,instances\n"
            base = "frontier_bend/rock.glb"
            lod = "frontier_bend/rock.lod1.glb"
            (counts / "desert_race-counts.csv").write_text(
                header + f"placement,{base},2\nscenery,{base},3\nscenery,{lod},7\n",
                encoding="utf-8",
            )
            (counts / "desert-counts.csv").write_text(header + f"placement,{base},4\n", encoding="utf-8")
            images = workspace / "images"
            refshot = images / "desert_race" / "rock"
            refshot.mkdir(parents=True)
            Image.new("RGB", (64, 32)).save(refshot / "game.png")

            first = workspace / "first.csv"
            second = workspace / "second.csv"
            first.write_text(f"path,finding,action\n{base},Clean edges,Keep\n", encoding="utf-8")
            second.write_text(f"path,finding,action\n{base},Low relief,Review material\n", encoding="utf-8")
            out = workspace / "register"
            result = subprocess.run(
                [sys.executable, "-B", str(CLI.resolve()), "--counts", str(counts), "--images", str(images),
                 "--out", str(out), "--review", str(first), "--review", str(second), "--require-complete"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("2 unique GLBs · 3 map/GLB pairs", result.stdout)
            with (out / "prop-review.csv").open(newline="", encoding="utf-8") as ledger:
                rows = {row["path"]: row for row in csv.DictReader(ledger)}
            self.assertEqual(set(rows), {base, lod})
            self.assertEqual(rows[base]["instances"], "9")
            self.assertEqual(rows[base]["uses"], "desert/placement=4 | desert_race/placement=2 | desert_race/scenery=3")
            self.assertEqual(rows[base]["image"], str(refshot / "game.png"))
            self.assertEqual(rows[base]["review_status"], "reviewed")
            self.assertEqual(rows[base]["finding"], "Clean edges\nLow relief")
            self.assertEqual(rows[base]["action"], "Keep\nReview material")
            self.assertEqual(rows[lod]["image_status"], "missing")
            self.assertEqual(rows[lod]["review_status"], "pending")
            with Image.open(out / rows[lod]["sheet"]) as sheet:
                sheet.verify()


if __name__ == "__main__":
    unittest.main()
