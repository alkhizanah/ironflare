#!/usr/bin/env python3
"""Compare two Android builds offline for the Galaxy A21s.

Compile actual APK scene programs for Mali-G52, link each pair, and report
static regressions. The optional JSON contains all cycle counts and source
hashes. Screen work is a partial sensitivity test, never a frame timer.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import mali_scene as ms


# Six native A21s masks, from native7 coverage.csv and solid-coverage.csv.
# The last column uses rough nonmetal detail-5 pixels as a street proxy.
# These are visible pixels after composition, not GPU invocation counts.
MASK_PROGRAMS = ("wall-flat-hard-open", "view-packed-open", "hands-open", "solid-suburb-street")
MASKS = {
    310: (169877, 32232, 15506, 19434),
    311: (166416, 32235, 15556, 21824),
    714: (212524, 33870, 19218, 70745),
    960: (170987, 30213, 14070, 10920),
    1280: (861944, 30491, 14672, 2),
    1480: (133413, 24847, 11944, 181246),
}


def stats(variant):
    props = {p["name"]: p["value"] for p in variant["properties"]}
    result = dict(registers=props["work_registers_used"], occupancy=props["thread_occupancy"],
                  spill=props["stack_spill_bytes"])
    perf = variant["performance"]
    for path in ("shortest", "longest"):
        counts = (perf.get(path + "_path_cycles") or {}).get("cycle_count")
        if (not counts or len(counts) != len(perf["pipelines"]) or
                any(not isinstance(c, (int, float)) or not math.isfinite(c) or c < 0 for c in counts)):
            result[path] = None
        else:
            result[path] = dict(zip(perf["pipelines"], counts))
    return result


def programs(apk, modes):
    with zipfile.ZipFile(apk) as archive:
        binary = archive.read("lib/arm64-v8a/libmain.so")
    vertices = dict(ms.vertices(binary))
    sources = {"vertex/" + k: (v, None) for k, v in vertices.items()}
    for mode in modes:
        for name, source in ms.fragments(binary, mode):
            stage = ms.vertex_stage(name, source, vertices)
            sources[f"{mode}/{name}"] = (source, vertices[stage])
    return sources


def from_report(report, tools):
    # Only reuse a previous successful check for the exact same stage pair.
    if report.get("tools") != tools:
        return {}
    cache = {}
    for build in ("reference", "candidate"):
        for name, data in report[build].items():
            source = data["source"], data["vertex"]
            cache.setdefault(source, {})[name.rsplit("/", 1)[1]] = data
    return cache


def screen(builds, compiler, cache=None):
    # Compile each unique source and link each unique pair once across both APKs.
    pairs = dict.fromkeys(pair for build in builds for pair in build.values())
    cache = cache or {}
    with tempfile.TemporaryDirectory(prefix="ironflare-compare-") as folder:
        def check(item):
            i, (source, vert) = item
            key = sha256(source).hexdigest(), sha256(vert).hexdigest() if vert else None
            if key in cache:
                return cache[key]
            file = Path(folder, str(i) + (".frag" if vert else ".vert"))
            file.write_bytes(source)
            if vert:
                vertex = file.with_suffix(".vert")
                vertex.write_bytes(vert)
                ms.link_pair(vertex, file)
            variants = ms.compile_shader(compiler, "Mali-G52", file)
            if not variants:
                raise ValueError(f"Missing compiler variants for {file}")
            return {v["name"]: dict(stats(v), source=key[0], vertex=key[1])
                    for v in variants}

        with ThreadPoolExecutor(max_workers=4) as pool:
            reports = dict(zip(pairs, pool.map(check, enumerate(pairs))))
    return [{f"{name}/{variant}": data for name, pair in build.items()
             for variant, data in reports[pair].items()} for build in builds]


def cost(row, path):
    return max(row[path].values()) if row[path] else None


def compare(before, after):
    added = sorted(after.keys() - before.keys())
    removed = sorted(before.keys() - after.keys())
    risks, cheaper = {}, []
    for name in sorted(before.keys() & after.keys()):
        a, b = before[name], after[name]
        reasons = []
        if b["spill"]:
            reasons.append("spill")
        if b["occupancy"] < a["occupancy"]:
            reasons.append("occupancy down")
        for path in ("shortest", "longest"):
            x, y = cost(a, path), cost(b, path)
            if x is None or y is None:
                reasons.append(f"{path} unknown")
            elif y > x + 1e-5:
                reasons.append(f"{path} +{y-x:.3f}")
            elif path == "longest" and y < x - 1e-5:
                cheaper.append(name)
        if reasons:
            risks[name] = reasons
    for name in added:
        if after[name]["spill"]:
            risks[name] = ["spill"]
    return dict(added=added, removed=removed, risks=risks, lower_longest=cheaper)


def masked_work(before, after):
    """Candidate minus reference, in millions of modeled cycles per view."""
    keys = [f"clear/{name}/Main" for name in MASK_PROGRAMS]
    if any(k not in build for k in keys for build in (before, after)):
        return None
    views = {}
    for frame, pixels in MASKS.items():
        work = {}
        for path in ("shortest", "longest"):
            terms = []
            for k, count in zip(keys, pixels):
                x, y = cost(before[k], path), cost(after[k], path)
                if x is None or y is None:
                    return None
                terms.append(count * (y - x))
            work[path] = round(sum(terms) / 1e6, 6)
        views[frame] = work
    return views


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path, nargs="?", default=Path("zig-out/ironflare.apk"))
    parser.add_argument("--mode", choices=ms.FLAGS, help="default checks every environment")
    parser.add_argument("--json", type=Path, help="write machine-readable results")
    parser.add_argument("--reuse", type=Path, help="reuse exact linked pairs from an earlier JSON report")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 for flagged costs, unknowns or changed variant sets")
    args = parser.parse_args()
    compiler = shutil.which(os.getenv("MALIOC", "malioc"))
    if not compiler or not shutil.which("glslangValidator"):
        parser.error("Set MALIOC and put glslangValidator on PATH")
    try:
        modes = [args.mode] if args.mode else list(ms.FLAGS)
        paths = [args.reference, args.candidate]
        tools = dict(core="Mali-G52", format=1,
                     compiler=subprocess.check_output([compiler, "--version"], text=True).strip(),
                     linker=subprocess.check_output(["glslangValidator", "--version"], text=True).strip())
        cache = from_report(json.loads(args.reuse.read_text()), tools) if args.reuse else {}
        before, after = screen([programs(p, modes) for p in paths], compiler, cache)
        changes = compare(before, after)
        views = masked_work(before, after)
        if args.json:
            if args.json.resolve() in {p.resolve() for p in paths}:
                parser.error("Report path would overwrite an APK")
            args.json.write_text(json.dumps(dict(tools=tools, modes=modes,
                reference=before, candidate=after, changes=changes, visible_delta_mcycles=views),
                indent=2, allow_nan=False) + "\n")
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))

    keys = {(v["source"], v["vertex"]) for build in (before, after) for v in build.values()}
    print(f"{len(keys)} unique stage inputs, {len(keys.intersection(cache))} reused.")
    print(f"G52 static check. {len(before)} → {len(after)} compiler variants. "
          f"{len(changes['lower_longest'])} lower longest paths.")
    for group in ("added", "removed", "risks"):
        print(f"{group}: {len(changes[group])}")
        for name in changes[group]:
            desc = ", ".join(changes["risks"][name]) if group == "risks" else ""
            print(f"  {name} {desc}".rstrip())
    if views:
        print("Suburb visible work delta, Mcycles (four material classes only, no FPS estimate)")
        print("frame    shortest    longest")
        for frame, row in views.items():
            print(f"{frame:5} {row['shortest']:+11.4f} {row['longest']:+10.4f}")
    if args.strict and any(changes[k] for k in ("added", "removed", "risks")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
