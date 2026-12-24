"""Offline tests for the Galaxy A21s replay analyzer."""

import unittest

import a21s_frames as frames


class FrameTests(unittest.TestCase):
    def test_short_presentation_includes_last_half_window(self):
        log = [f"{i}.000 1 2 I raylib : bench tick frame {f} dt 16.7"
               for i, f in enumerate(frames.MARKS, 1)]
        log.append("8.500 1 2 I raylib : benchmark results results.json")
        stamps = [10**9 + round(i * 10**9 / 60) for i in range(451) if i != 440]
        data = ["16666667", *(f"1 {t} {t - 1}" for t in stamps)]
        report = frames.analyze(log, data, short=True)
        self.assertEqual(report["presented"]["intervals"], 449)
        self.assertEqual(report["presented"]["long_intervals"], 1)
        tail = report["windows"]["1560-1590"]
        self.assertEqual(tail["intervals"], 29)
        self.assertEqual(tail["long_intervals"], 1)
        for bad in (log[:-1], log[1:], log + log, log[:-1] + [log[-1].replace("8.500", "7.500")],
                    ["12-19 08:10:" + line for line in log]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                frames.analyze(bad, data, short=True)

    def test_overlapping_snapshots(self):
        data = ["10", "0 0 0", "1 10 8", f"2 {frames.PENDING} 18",
                "10", "1 10 8", "2 20 18", "3 40 39"]
        self.assertEqual(frames.surface(data, 5, 45), (10, [10, 20, 40], [8, 18, 39]))

    def test_unreliable_dumps(self):
        for extra in (["10", "4 40 35"], ["9", "2 20 18"], ["2 20 17"],
                      ["3 40 12"], [f"3 40 {frames.PENDING}"]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                frames.surface(["10", "1 10 8", "2 20 18", *extra], 1, 45)
        with self.assertRaises(ValueError):
            frames.surface(["10", "1 10 8", "2 20 18"], 1, 100)

    def test_window_assignment_and_partial_tail(self):
        log = [f"{i}.000 bench tick frame {f} dt 16.7" for i, f in enumerate(frames.MARKS, 1)]
        log.extend(["8.500 SOAK loop 1 seconds 7.5 fps 60.0 median 16.7", log[0]])
        data = ["16666667"]
        for i in range(451):
            t = 10**9 + round(i * 10**9 / 60)
            data.append(f"1 {t} {t - 1}")
        report = frames.analyze(log, data)
        self.assertEqual(report["loops"], 1)
        self.assertEqual(report["presented"]["fps"], 60)
        self.assertEqual(report["presented"]["long_intervals"], 0)
        self.assertEqual([w["intervals"] for w in report["windows"].values()], [60] * 7 + [30])
        with self.assertRaises(ValueError):
            frames.replay(log[1:])

    def test_counter_overlap(self):
        log = [f"12-17 13:00:0{i}.250 bench tick frame {f} dt 16.7"
               for i, f in enumerate(frames.MARKS)]
        self.assertEqual(frames.short_match(log)["1140-1200"], {"app_interval_ms": 16.667})
        with self.assertRaises(ValueError):
            frames.short_match(log, require_counters=True)
        log += [f"12-17 13:00:0{i}.000 Mali tick {i} GPUActiveCy={i * 60000000} "
                f"ExtBusRdBy=60000000 FragOverdraw=1.25 FragQueueUtil={i * 10}"
                for i in range(9)]
        windows = frames.short_match(log)
        self.assertEqual(len(windows), 7)
        first = windows["1140-1200"]
        self.assertEqual(first["approx_gpu_active_mcycles_per_frame"], 1.25)
        self.assertEqual(first["mean_fragment_queue_pct"], 12.5)
        self.assertEqual(first["approx_external_read_MB_per_frame"], 1)
        with self.assertRaises(ValueError):
            frames.short_match(log[:-1])

    def test_optional_counter_units(self):
        marks = [f"{500 + i}.250 bench tick frame {f} dt 16.7" for i, f in enumerate(frames.MARKS)]
        # Two samples per second. A quarter second at each edge
        # contributes half the respective counter delta.
        ticks = [f"{500 + i / 2:.3f} Mali tick {i} GPUActiveCy=6000000 ExtBusRdBy=3000000 "
                 f"FragOverdraw=1.2 FragQueueUtil=97 FragShadedQd={6000 * i} "
                 f"GeomTotalPrim=3000 ExtBusWrBy=15000000 GeomSampleCullRate={2 * i}"
                 for i in range(17)]
        ticks[3] += " LSUtil=42"
        first = frames.short_match(marks + ticks, require_counters=True)["1140-1200"]
        self.assertEqual(first["approx_shaded_quads_per_frame"], 400)
        self.assertEqual(first["approx_primitives_per_frame"], 100)
        self.assertEqual(first["approx_external_write_MB_per_frame"], 0.5)
        self.assertEqual(first["mean_sample_cull_pct"], 4)
        self.assertNotIn("mean_load_store_pct", first)

    def test_monotonic_hardware_log(self):
        marks = [f"  {500+i}.250 1 2 I raylib : bench tick frame {f} dt 16.7"
                 for i, f in enumerate(frames.MARKS)]
        ticks = [f"{500+i}.000 1 3 I IronflareBench : Mali tick {i} GPUActiveCy=60000000 "
                 f"ExtBusRdBy=60000000 FragOverdraw=1.25 FragQueueUtil=97 ALUUtil={i * 10}"
                 for i in range(9)]
        first = frames.short_match(marks + ticks, require_counters=True)["1140-1200"]
        self.assertEqual(first["mean_alu_pct"], 12.5)
        self.assertNotIn("mean_texture_pct", first)
        with self.assertRaisesRegex(ValueError, "Mixed clock"):
            frames.short_match(marks + ["12-17 01:03:10.000 Mali tick 0 CoreUtil=99"])


if __name__ == "__main__":
    unittest.main()
