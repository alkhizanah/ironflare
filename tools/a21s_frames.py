#!/usr/bin/env python3
"""Analyze saved Ironflare SOAK logs and overlapping SurfaceFlinger --latency dumps.

Pair a monotonic SOAK log or a single --short replay with game-layer latency
dumps. A short log alone can use wall-clock or monotonic timestamps.
No device connection or GPU clock assumption.
"""

import argparse
from bisect import bisect_right
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import statistics

PENDING = (1 << 63) - 1
FIRST, STOP, STEP = 1140, 1590, 60  # Archived 450-frame combat replay
MARKS = list(range(FIRST, STOP, STEP))


def replay(lines):
    """Use completed loops only. The log can end partway through the next loop."""
    loops, marks = [], {}
    for line in lines:
        match = re.match(r"^\s*(\d+\.\d+) .*?\b(?:bench (?:tick|slow) frame (\d+) |SOAK loop (\d+) .*?fps ([\d.]+) )", line)
        if not match:
            continue
        timestamp, frame, loop, fps = match.groups()
        ns = round(float(timestamp) * 1e9)
        if frame:
            if int(frame) in MARKS:
                if int(frame) in marks:
                    raise ValueError("Repeated replay marker before loop end")
                marks[int(frame)] = ns
            continue
        if int(loop) != len(loops) + 1 or list(marks) != MARKS or float(fps) <= 0:
            raise ValueError(f"Incomplete markers for loop {loop}")
        start = loops[-1][-1] if loops else ns - round((STOP - FIRST) * 1e9 / float(fps))
        edges = [start, *list(marks.values())[1:], ns]
        if any(b <= a for a, b in zip(edges, edges[1:])):
            raise ValueError(f"Invalid monotonic timestamps for loop {loop}")
        loops.append(edges)
        marks = {}
    if not loops:
        raise ValueError("No complete SOAK loops found")
    return loops


def surface(lines, start, end):
    """Each snapshot is a rolling history. Require overlap throughout the window."""
    period, latest = None, None
    ready = {}
    snapshot = []
    for line in lines:
        fields = line.split()
        if not fields:
            continue
        if len(fields) == 1:
            if snapshot:
                latest = max(snapshot)
                snapshot = []
            if period is None:
                period = int(fields[0])
            if int(fields[0]) != period or period <= 0:
                raise ValueError("Missing or changing refresh period")
            continue
        if len(fields) != 3 or period is None:
            raise ValueError("Expected a refresh period followed by timestamp triples")
        _, present, done = map(int, fields)
        if not 0 < present < PENDING:
            continue
        if not snapshot and latest is not None and present > latest and latest < end and present > start:
            raise ValueError("Non-overlapping SurfaceFlinger snapshots in replay")
        snapshot.append(present)
        if 0 < done < PENDING:
            if ready.get(present) not in (None, done):
                raise ValueError("Conflicting ready times for the same presentation")
            ready[present] = done
        elif start <= present <= end:
            ready.setdefault(present, None)
    stamps = sorted(t for t in ready if start <= t <= end)
    if len(stamps) < 2 or stamps[0] - start > 5 * period or end - stamps[-1] > 5 * period:
        raise ValueError("Surface timestamps do not cover the replay")
    done = [ready[t] for t in stamps]
    if any(t is None for t in done) or any(b < a for a, b in zip(done, done[1:])):
        raise ValueError("Missing or out-of-order ready timestamps")
    return period, stamps, done


def intervals(stamps):
    return [b - a for a, b in zip(stamps, stamps[1:])]


def summarize(values):
    if not values or sum(values) <= 0:
        raise ValueError("No usable frame intervals in window")
    ordered = sorted(values)
    n = len(values)
    return dict(intervals=n, fps=round(n * 1e9 / sum(values), 3),
                mean_ms=round(statistics.mean(values) / 1e6, 3),
                median_ms=round(statistics.median(values) / 1e6, 3),
                p95_ms=round(ordered[math.ceil(.95 * n) - 1] / 1e6, 3),
                p99_ms=round(ordered[math.ceil(.99 * n) - 1] / 1e6, 3))


def short_replay(lines):
    """Use the results marker as the end of the final 30-frame window."""
    marks = {}
    for line in lines:
        match = re.match(
            r"^\s*(\d+\.\d+) .*?\b(?:bench (?:tick|slow) frame (\d+) |benchmark results )",
            line)
        if not match:
            continue
        timestamp, frame = match.groups()
        key = STOP if frame is None else int(frame)
        if frame is not None and key not in MARKS:
            continue
        if key in marks:
            raise ValueError("Use a log from a single short replay")
        marks[key] = round(float(timestamp) * 1e9)
    if list(marks) != [*MARKS, STOP]:
        raise ValueError("Expected monotonic match markers and benchmark results")
    edges = list(marks.values())
    if any(b <= a for a, b in zip(edges, edges[1:])):
        raise ValueError("Out-of-order short replay timestamps")
    return [edges]


def analyze(log, latency, *, short=False):
    loops = short_replay(log) if short else replay(log)
    start, end = loops[0][0], loops[-1][-1]
    period, stamps, done = surface(latency, start, end)
    shown = intervals(stamps)
    windows = defaultdict(list)
    # Assign each interval by its ending presentation. The game may queue several
    # frames ahead, so these are time windows, not exact app-to-display frame IDs.
    for loop in loops:
        for frame, a, b in zip(MARKS, loop, loop[1:]):
            first = max(0, bisect_right(stamps, a) - 1)
            last = max(0, bisect_right(stamps, b) - 1)
            windows[frame].extend(shown[first:last])

    def display(values):
        late = sum(2 * v > 3 * period for v in values)
        return dict(**summarize(values), long_intervals=late,
                    long_pct=round(100 * late / len(values), 3))
    return dict(loops=len(loops), seconds=round((end - start)/1e9, 3), period_ns=period,
                presented=display(shown), ready=summarize(intervals(done)),
                windows={f"{f}-{min(f + STEP, STOP)}": display(v) for f, v in windows.items()})


def short_match(lines, *, require_counters=False):
    """Estimate work in each 60-frame window of a separate short PMU run.

    Counter deltas span the preceding sampling interval. Split edge samples
    by time overlap. There is no exact per-frame attribution.
    """
    marks, ticks = {}, []
    clock = None
    for line in lines:
        match = re.match(r"^\s*(?:\d+-\d+ (\d+):(\d+):)?(\d+\.\d+) .*?\b(?:bench (?:tick|slow) frame (\d+) |Mali tick (\d+) )", line)
        if not match:
            continue
        hour, minute, second, frame, tick = match.groups()
        kind = "wall" if hour else "monotonic"
        if clock and kind != clock:
            raise ValueError("Mixed clock sources in short match log")
        clock = kind
        t = int(hour or 0) * 3600 + int(minute or 0) * 60 + float(second)
        if frame:
            if int(frame) in MARKS:
                if int(frame) in marks:
                    raise ValueError("Use only one match per short log")
                marks[int(frame)] = t
            continue
        values = {k: float(v) for k, v in re.findall(r"(\w+)=([\d.]+)", line)}
        if ticks and (int(tick) != ticks[-1][0] + 1 or t <= ticks[-1][1]):
            raise ValueError("Counter log has gaps or clock changes")
        ticks.append((int(tick), t, values))
    if list(marks) != MARKS or (require_counters and not ticks):
        raise ValueError("Missing match markers or required counters")
    if ticks and (ticks[0][1] > marks[FIRST]
            or ticks[-1][1] < marks[MARKS[-1]]):
        raise ValueError("Incomplete marker or counter coverage")
    # Only report optional counters when every sample supplied them.
    gauges = {"CoreUtil": "core", "NonFragQueueUtil": "non_fragment_queue",
              "ALUUtil": "alu", "TexUtil": "texture", "VarUtil": "varying",
              "ExtBusRdStallRate": "external_read_stall", "LSUtil": "load_store",
              "TilerUtil": "tiler", "GeomSampleCullRate": "sample_cull",
              "GeomVisibleRate": "visible_primitives", "FragEZSTestRate": "early_z_test",
              "FragLZSKillRate": "late_z_kill",
              "FragPartWarpRate": "partial_warp", "FragEZSKillRate": "early_z_kill"}
    deltas = {"ExtBusWrBy": ("external_write_MB", 1e6),
              "FragShadedQd": ("shaded_quads", 1), "GeomTotalPrim": ("primitives", 1)}
    optional = [key for key in (*gauges, *deltas) if ticks and all(key in v for _, _, v in ticks)]
    result = {}
    for f, g in zip(MARKS, MARKS[1:]):
        start, end = marks[f], marks[g]
        if end <= start:
            raise ValueError("Non-increasing frame timestamps")
        window = dict(app_interval_ms=round((end - start) * 1000 / (g - f), 3))
        result[f"{f}-{g}"] = window
        if not ticks:
            continue
        totals = defaultdict(float)
        for (_, a, _), (_, b, values) in zip(ticks, ticks[1:]):
            overlap = min(b, end) - max(a, start)
            if overlap <= 0:
                continue
            for key in ("GPUActiveCy", "ExtBusRdBy", "FragOverdraw", "FragQueueUtil", *optional):
                if key not in values:
                    raise ValueError(f"Missing counter {key}")
                # Split counter deltas by sample duration, average gauges over the window.
                is_delta = key in deltas or key in ("GPUActiveCy", "ExtBusRdBy")
                divisor = (b - a) if is_delta else (end - start)
                totals[key] += values[key] * overlap / divisor
        window.update(
            approx_gpu_active_mcycles_per_frame=round(totals["GPUActiveCy"] / (g - f) / 1e6, 3),
            approx_external_read_MB_per_frame=round(totals["ExtBusRdBy"] / (g - f) / 1e6, 3),
            mean_overdraw=round(totals["FragOverdraw"], 3),
            mean_fragment_queue_pct=round(totals["FragQueueUtil"], 3))
        for key in optional:
            if key in deltas:
                label, scale = deltas[key]
                window[f"approx_{label}_per_frame"] = round(totals[key] / (g - f) / scale, 3)
            else:
                window[f"mean_{gauges[key]}_pct"] = round(totals[key], 3)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="short match logcat or monotonic SOAK log")
    parser.add_argument("latency", type=Path, nargs="?", help="concatenated game-layer latency snapshots")
    parser.add_argument("--short", action="store_true",
                        help="pair a single monotonic 450-frame combat replay with latency snapshots")
    parser.add_argument("--pmu-log", type=Path, help="separate short match logcat with Mali ticks")
    args = parser.parse_args()
    if args.short and not args.latency:
        parser.error("--short requires a game-layer latency file")
    try:
        with args.log.open() as log:
            if args.latency:
                with args.latency.open() as latency:
                    report = analyze(log, latency, short=args.short)
            else:
                if args.pmu_log:
                    parser.error("--pmu-log requires a SOAK log and latency file")
                report = {"short_match_windows": short_match(log)}
        if args.pmu_log:
            with args.pmu_log.open() as pmu:
                report["separate_counter_run_estimates"] = short_match(pmu, require_counters=True)
        print(json.dumps(report, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
