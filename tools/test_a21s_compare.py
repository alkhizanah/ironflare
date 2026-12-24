"""Tests for the phone-free APK comparison. No external compilers required."""
import unittest
from unittest.mock import patch

import a21s_compare as compare


def row(short=1, long=4, spill=0, occupancy=100):
    return dict(shortest={"arithmetic": short}, longest={"arithmetic": long, "texture": 2},
                spill=spill, occupancy=occupancy)


class CompareTests(unittest.TestCase):
    def test_prices_both_paths_and_independent_pipelines(self):
        before = {"a": row(), "b": row(), "old": row()}
        after = {"a": row(2, 1), "b": row(1, 4, 8, 50), "new": row()}
        diff = compare.compare(before, after)
        self.assertEqual(diff["added"], ["new"])
        self.assertEqual(diff["removed"], ["old"])
        self.assertEqual(diff["lower_longest"], ["a"])
        self.assertEqual(diff["risks"]["a"], ["shortest +1.000"])
        self.assertEqual(diff["risks"]["b"], ["spill", "occupancy down"])
        self.assertEqual(compare.cost(after["a"], "longest"), 2)

    def test_missing_is_unknown(self):
        data = row()
        data["longest"] = None
        self.assertIn("longest unknown", compare.compare({"x": row()}, {"x": data})["risks"]["x"])
        self.assertIsNone(compare.masked_work({}, {}))

    def test_visible_work_is_weighted_by_mask(self):
        before = {f"clear/{k}/Main": row() for k in compare.MASK_PROGRAMS}
        after = {**before, "clear/solid-suburb-street/Main": row(1, 3)}
        views = compare.masked_work(before, after)
        self.assertEqual(views[1280]["longest"], -0.000002)
        self.assertEqual(views[1480]["longest"], -0.181246)
        self.assertEqual(views[1480]["shortest"], 0)

    @patch.object(compare.ms, "link_pair")
    @patch.object(compare.ms, "compile_shader")
    def test_reuse_tracks_tools_and_both_sources(self, compile_shader, link):
        props = dict(work_registers_used=32, thread_occupancy=100, stack_spill_bytes=0)
        compile_shader.return_value = [dict(name="Main", properties=[
            dict(name=k, value=v) for k, v in props.items()], performance={
                "pipelines": ["arithmetic"], "shortest_path_cycles": {"cycle_count": [1]},
                "longest_path_cycles": {"cycle_count": [2]}})]
        build = {"clear/wall": (b"frag", b"vert")}
        first, second = compare.screen([build, build], "compiler")
        self.assertEqual(compile_shader.call_count, 1)
        tools = {"compiler": "v1"}
        report = dict(tools=tools, reference=first, candidate=second)
        self.assertEqual(compare.from_report(report, {"compiler": "v2"}), {})
        cache = compare.from_report(report, tools)
        changed = {"clear/wall": (b"frag", b"new vert")}
        repeated, new = compare.screen([build, changed], "compiler", cache)
        self.assertEqual(first, repeated)
        self.assertNotEqual(first, new)
        self.assertEqual(link.call_count, 2)
        self.assertEqual(compile_shader.call_count, 2)


if __name__ == "__main__":
    unittest.main()
