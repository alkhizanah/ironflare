#!/usr/bin/env python3
"""Compare release APK sizes and snapshot exported map geometry."""

import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

from visual_ledger import ROOT, decompress, glb_metadata


MAP_GROUPS = ("props", "tracks")
TRIANGLE_FIELDS = ("triangles", "node_triangles")
SNAPSHOT_VERSION = 1


def write_json(value, destination):
    document = json.dumps(value, indent=2, sort_keys=True) + "\n"
    if destination == "-":
        sys.stdout.write(document)
    else:
        Path(destination).write_text(document)


def snapshot_geometry(assets):
    models = {}
    for group in MAP_GROUPS:
        for path in sorted((assets / group).rglob("*")):
            if not path.is_file() or not path.name.endswith((".glb", ".glb.zst")):
                continue
            name = path.relative_to(assets).as_posix().removesuffix(".zst")
            if name in models:
                raise ValueError(f"duplicate map model {name}")
            try:
                data = path.read_bytes()
                if path.suffix == ".zst":
                    data = decompress(data)
                metadata = glb_metadata(data, name)
            except (OSError, ValueError, struct.error, IndexError, KeyError,
                    TypeError, subprocess.CalledProcessError) as exc:
                raise ValueError(f"cannot read geometry from {path}: {exc}") from exc
            models[name] = {field: metadata[field] for field in TRIANGLE_FIELDS}

    if not models:
        raise ValueError(f"no map GLBs in {assets}")
    return {"version": SNAPSHOT_VERSION, "models": models}


def read_snapshot(path):
    snapshot = json.loads(path.read_text())
    if not isinstance(snapshot, dict) or snapshot.get("version") != SNAPSHOT_VERSION:
        raise ValueError(f"unsupported geometry snapshot version in {path}")
    models = snapshot.get("models")
    if not isinstance(models, dict) or not models:
        raise ValueError(f"no map models in {path}")
    for name, model in models.items():
        if not isinstance(model, dict) or any(
            type(model.get(field)) is not int or model[field] < 0
            for field in TRIANGLE_FIELDS
        ):
            raise ValueError(f"invalid triangle counts for {name} in {path}")
    return models


def geometry_summary(models):
    return {
        "models": len(models),
        **{field: sum(model[field] for model in models.values()) for field in TRIANGLE_FIELDS},
    }


def compare_geometry(before, after):
    baseline = read_snapshot(before)
    candidate = read_snapshot(after)
    old_totals = geometry_summary(baseline)
    new_totals = geometry_summary(candidate)
    delta = {field: new_totals[field] - old_totals[field] for field in old_totals}
    changes = []
    increased = []
    empty_counts = dict.fromkeys(TRIANGLE_FIELDS, 0)

    for name in sorted(baseline.keys() | candidate.keys()):
        old = baseline.get(name)
        new = candidate.get(name)
        if old == new:
            continue
        old_counts = old if old is not None else empty_counts
        new_counts = new if new is not None else empty_counts
        change = {field: new_counts[field] - old_counts[field] for field in TRIANGLE_FIELDS}
        changes.append({"model": name, "baseline": old, "candidate": new, "delta": change})
        if old is not None and new is not None and any(value > 0 for value in change.values()):
            increased.append(name)

    return {
        "check": "geometry",
        "scope": "Map GLBs under props/ and tracks/, including LODs and impostors",
        "pass": not increased and all(delta[field] <= 0 for field in TRIANGLE_FIELDS),
        "baseline": old_totals,
        "candidate": new_totals,
        "delta": delta,
        "increased_existing_models": increased,
        "changes": changes,
    }


def apk_inventory(path):
    entries = {}
    with zipfile.ZipFile(path) as apk:
        for entry in apk.infolist():
            if entry.is_dir():
                continue
            if entry.filename in entries:
                raise ValueError(f"duplicate APK entry {entry.filename} in {path}")
            entries[entry.filename] = {
                "compressed_bytes": entry.compress_size,
                "uncompressed_bytes": entry.file_size,
                "crc32": f"{entry.CRC:08x}",
                "compression_type": entry.compress_type,
            }

    if "AndroidManifest.xml" not in entries:
        raise ValueError(f"AndroidManifest.xml missing in {path}")
    apk_bytes = path.stat().st_size
    compressed = sum(entry["compressed_bytes"] for entry in entries.values())
    return entries, {
        "bytes": apk_bytes,
        "entries": len(entries),
        "compressed_bytes": compressed,
        "uncompressed_bytes": sum(entry["uncompressed_bytes"] for entry in entries.values()),
        "archive_overhead_bytes": apk_bytes - compressed,
    }


def compare_apks(before, after, limit):
    baseline, old_totals = apk_inventory(before)
    candidate, new_totals = apk_inventory(after)
    delta = {field: new_totals[field] - old_totals[field] for field in old_totals}
    changes = []

    for name in baseline.keys() | candidate.keys():
        old = baseline.get(name)
        new = candidate.get(name)
        if old == new:
            continue
        previous_size = old["compressed_bytes"] if old is not None else 0
        current_size = new["compressed_bytes"] if new is not None else 0
        changes.append({
            "entry": name,
            "baseline": old,
            "candidate": new,
            "compressed_bytes_delta": current_size - previous_size,
        })

    changes.sort(key=lambda row: (-abs(row["compressed_bytes_delta"]), row["entry"]))
    return {
        "check": "apk",
        "pass": delta["bytes"] <= limit,
        "growth_limit_bytes": limit,
        "baseline": old_totals,
        "candidate": new_totals,
        "delta": delta,
        "changes": changes,
    }


def report_summary(report, stream):
    status = "PASS" if report["pass"] else "FAIL"
    delta = report["delta"]
    if report["check"] == "apk":
        before = report["baseline"]["bytes"]
        after = report["candidate"]["bytes"]
        print(
            f"{status} APK size {before:,} → {after:,} bytes "
            f"({delta['bytes']:+,}, limit +{report['growth_limit_bytes']:,}). "
            f"{len(report['changes']):,} changed file entries ({delta['entries']:+,} net).",
            file=stream,
        )
        return

    before = report["baseline"]["triangles"]
    after = report["candidate"]["triangles"]
    increased = report["increased_existing_models"]
    print(
        f"{status} map GLBs {before:,} → {after:,} exported triangles "
        f"({delta['triangles']:+,}), {delta['node_triangles']:+,} loaded node triangles, "
        f"{len(increased):,} existing models with growth.",
        file=stream,
    )
    for name in increased[:5]:
        print(f"  {name}", file=stream)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser(
        "snapshot", help="count exported and loaded triangles for map GLBs, including LODs",
    )
    snapshot.add_argument("--assets", type=Path, default=ROOT / "src/client/assets",
                          help="asset directory containing props/ and tracks/")
    snapshot.add_argument("--out", required=True, help="write the snapshot JSON, or - for stdout")

    geometry = commands.add_parser(
        "geometry", help="require zero triangle growth in totals and in existing GLBs",
    )
    apk = commands.add_parser("apk", help="compare APK sizes and ZIP file entries")
    apk.add_argument("--max-growth-bytes", type=int, default=0,
                     help="permitted growth in full APK file size (default: 0)")
    for command in (geometry, apk):
        command.add_argument("baseline", type=Path)
        command.add_argument("candidate", type=Path)
        command.add_argument("--json", metavar="PATH", help="write JSON, or - for stdout")

    args = parser.parse_args(argv)
    if args.command == "apk" and args.max_growth_bytes < 0:
        parser.error("--max-growth-bytes must be nonnegative")

    try:
        if args.command == "snapshot":
            result = snapshot_geometry(args.assets)
            write_json(result, args.out)
            totals = geometry_summary(result["models"])
            print(
                f"Captured {totals['models']:,} map GLBs with "
                f"{totals['triangles']:,} exported triangles.",
                file=sys.stderr if args.out == "-" else sys.stdout,
            )
            return 0

        if args.command == "apk":
            report = compare_apks(args.baseline, args.candidate, args.max_growth_bytes)
        else:
            report = compare_geometry(args.baseline, args.candidate)
        if args.json:
            write_json(report, args.json)
        report_summary(report, sys.stderr if args.json == "-" else sys.stdout)
        return 0 if report["pass"] else 1
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"mapforge_budget: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
