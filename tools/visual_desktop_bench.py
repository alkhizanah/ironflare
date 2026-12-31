#!/usr/bin/env python3
"""Run Ironflare's deterministic desktop benchmark with VSync on and off."""

import argparse
import csv
from hashlib import file_digest
import json
import math
from pathlib import Path
import re
import shutil
from statistics import fmean
import time

from visual_capture import OUTPUT, ROOT, SETTINGS, game_env, run


DEFAULT_MAPS = ("islands", "forest_race")
DEFAULT_GPU = "0"  # Mesa's default adapter, the integrated GPU on the test PC.
SCREEN = (1920, 1080)
PHASES = {"run": (120, 1020), "full_match": (1140, 1590)}
FRAME = re.compile(r"bench (?:tick|slow) frame (\d+) (.+)")
FIELDS = {
    "dt": "engine_frame_ms", "cpu": "engine_cpu_ms", "tris": "triangles_thousands",
    "draws": "draw_calls", "sim": "engine_sim_ms",
}


def write_csv(path, rows):
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_frames(log):
    frames = {}
    for line in log.read_text(errors="replace").splitlines():
        match = FRAME.search(line)
        if match is None:
            continue
        frame = int(match[1])
        words = match[2].split()
        values = dict(zip(words[::2], words[1::2]))
        frames[frame] = {"frame": frame, **{label: float(values[key].removesuffix("k"))
                                           for key, label in FIELDS.items()}}
    if set(frames) != {i for start, end in PHASES.values() for i in range(start, end)}:
        raise ValueError(f"unexpected set of sampled frames in {log}")
    return frames


def summarize(frames, stats):
    times = sorted(frame["engine_frame_ms"] for frame in frames)
    percentiles = {
        f"p{percentile:g}_ms": times[math.ceil(len(times) * percentile / 100) - 1]
        for percentile in (50, 95, 99, 99.9)
    }
    return {
        "frames": len(times),
        "duration_s": round(sum(times) / 1000, 3),
        "engine_avg_fps": stats["avg_fps"],
        "engine_low_1pct_fps": stats["low1_fps"],
        "engine_low_0_1pct_fps": round(1000 / fmean(times[-math.ceil(len(times) / 1000):]), 2),
        **percentiles,
        "engine_cpu_ms": stats["cpu_ms"],
        "engine_sim_ms": stats["sim_ms"],
        "gpu_ms": stats["gpu_ms"],
        "triangles": stats["triangles"],
        "draw_calls": stats["draws"],
        "bots": stats["bots"],
    }


def completed_run(destination, map_name, vsync):
    report = destination / "results.json"
    result = json.loads(report.read_text())
    if tuple(result["screen"]) != SCREEN or result["render_scale"] != 1:
        raise ValueError(f"expected native 1920x1080 in {report}")
    if not result.get("gpu"):
        raise ValueError(f"missing OpenGL renderer in {report}")
    if [row["map"] for row in result["maps"]] != [map_name]:
        raise ValueError(f"wrong map in {report}")
    source = result["maps"][0]
    frames = read_frames(destination / "run.log")
    return [
        {
            "map": map_name,
            "phase": phase,
            "vsync": vsync,
            "gpu": result["gpu"],
            "resolution": "%dx%d" % SCREEN,
            "refresh_hz": result["refresh_hz"],
            "scale": result["render_scale"],
            "load_s": source["load_s"],
            **summarize([frames[i] for i in range(start, end)], source[phase]),
        }
        for phase, (start, end) in PHASES.items()
    ]


def benchmark(binary, build_hash, destination, map_name, vsync, dri_prime=DEFAULT_GPU):
    destination.mkdir(parents=True, exist_ok=False)
    # Keep persisted diagnostic outputs apart from transient game settings.
    report = destination / "results.json"
    settings = SETTINGS.replace("vsync=1", f"vsync={int(vsync)}")
    overrides = {
        "DRI_PRIME": dri_prime,
        "DF_WIN": "%dx%d" % SCREEN,
        "DF_BENCH_SCALE": "1",
        "DF_BENCH": f"visual-desktop:{map_name}",
        "DF_BENCH_DIR": str(destination),
        "DF_BENCH_LOGALL": "1",
        "vblank_mode": "3" if vsync else "0",
    }
    env = game_env(destination, settings, overrides)
    log = destination / "run.log"
    command = ["nice", "-n", "19", str(ROOT / "tools/gamelock.sh"), str(binary)]
    deadline = time.monotonic() + 300
    with run(command, log, env) as process:
        while not report.is_file() or "benchmark results " not in log.read_text(errors="replace")[-2048:]:
            if process.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError(f"benchmark did not finish; see {log}")
            time.sleep(0.25)
    frames = read_frames(log)
    write_csv(destination / "frames.csv", list(frames.values()))
    (destination / "setup.json").write_text(json.dumps({
        "binary": str(binary),
        "sha256": build_hash,
        "vsync": vsync,
        "settings": settings,
        "overrides": overrides,
        "capture": "Hidden-window raylib frame intervals rounded to 0.1 ms in per-frame logs.",
        "percentiles": "Nearest rank. 0.1% low is inverse mean of slowest ceil(0.001 × frames).",
        "limitations": "No displayed-present timing or desktop GPU timer. Frame logging adds overhead.",
    }, indent=2) + "\n")
    shutil.rmtree(destination / "config")
    print(report, flush=True)
    return completed_run(destination, map_name, vsync)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, default=OUTPUT / "rebuilt-original")
    parser.add_argument("--after", type=Path, default=ROOT / "zig-out")
    parser.add_argument("--output", type=Path, default=OUTPUT / "desktop-diagnostics" / "matched")
    parser.add_argument("--map", action="append", dest="maps")
    parser.add_argument("--repetitions", default=2, type=int)
    parser.add_argument("--resume", action="store_true", help="reuse completed runs with matching binary hashes")
    parser.add_argument("--vsync-only", action="store_true", help="skip uncapped runs")
    parser.add_argument("--before-only", action="store_true", help="collect the baseline before the new build is available")
    parser.add_argument("--dri-prime", default=DEFAULT_GPU, help="Mesa GPU selector (default 0, the system's default GPU)")
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be positive")
    builds = {}
    prefixes = {"before": args.before}
    if not args.before_only:
        prefixes["after"] = args.after
    for name, prefix in prefixes.items():
        binary = (prefix / "bin/ironflare").resolve()
        if not binary.is_file() or not (prefix / "share/ironflare").is_dir():
            parser.error(f"expected an installed game under {prefix}")
        with binary.open("rb") as file:
            builds[name] = (binary, file_digest(file, "sha256").hexdigest())
    output = args.output.resolve()
    if output.exists() and not args.resume:
        parser.error(f"use --resume or choose a fresh directory: {output}")

    summary = []
    modes = (True,) if args.vsync_only else (True, False)
    for map_name in args.maps or DEFAULT_MAPS:
        for vsync in modes:
            mode = "vsync" if vsync else "uncapped"
            for repeat in range(1, args.repetitions + 1):
                order = tuple(builds) if repeat % 2 else tuple(reversed(builds))
                for side in order:
                    binary, build_hash = builds[side]
                    destination = output / map_name / mode / f"{repeat}-{side}"
                    setup = destination / "setup.json"
                    if setup.is_file():
                        metadata = json.loads(setup.read_text())
                        if (
                            metadata["sha256"] != build_hash
                            or metadata["vsync"] != vsync
                            or metadata["overrides"].get("DRI_PRIME") != args.dri_prime
                        ):
                            raise ValueError(f"build, VSync or GPU differs in {setup}")
                        rows = completed_run(destination, map_name, vsync)
                    else:
                        if destination.exists():
                            suffix = time.strftime("%Y%m%d-%H%M%S")
                            destination.rename(destination.with_name(f"{destination.name}-interrupted-{suffix}"))
                        rows = benchmark(binary, build_hash, destination, map_name, vsync, args.dri_prime)
                    if summary and rows[0]["gpu"] != summary[0]["gpu"]:
                        raise ValueError(f"OpenGL renderer changed in {destination}")
                    if not summary:
                        print(f"Renderer {rows[0]['gpu']} at {rows[0]['resolution']}", flush=True)
                    summary.extend({"build": side, "repeat": repeat, **row} for row in rows)
                    write_csv(output / "summary.csv", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
