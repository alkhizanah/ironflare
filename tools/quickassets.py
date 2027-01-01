#!/usr/bin/env python3
"""Install the desktop assets for a local build, touching only folders that changed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/client/assets"
CACHE = ROOT / "lighting-cache"
LEAN = ROOT / "tools/leanmodels.py"


def walk(folder):
    for here, names, files in os.walk(folder):
        names.sort()

        for name in sorted(files):
            yield Path(here, name)


def stamp(path):
    info = path.stat()

    return f"{info.st_size}:{info.st_mtime_ns}"


def group(rel):
    parts = rel.parts

    return "/".join(parts[:2]) if parts[0] in ("props", "cars", "air") and len(parts) > 2 else parts[0]


def gather(folders, skipped):
    found = {}

    for name in folders:
        for path in walk(ASSETS / name):
            rel = path.relative_to(ASSETS)

            if not rel.as_posix().endswith(skipped):
                found[rel] = path

    found[Path("air/CREDITS.txt")] = ASSETS / "air/CREDITS.txt"

    for name in sorted(p.name for p in CACHE.glob("*") if p.is_dir()):
        for part in ("textures", "tracks"):
            for path in walk(CACHE / name / part):
                found[path.relative_to(CACHE / name)] = path

    return found


def link(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)

    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def old_light(record):
    inputs = [*walk(ROOT / "src/shared/maps"), *(ROOT / "src/client").glob("*.zig"), *(ROOT / "src/shared").glob("*.zig"),
              *walk(CACHE), *walk(ASSETS / "props"), *walk(ASSETS / "textures"), *walk(ASSETS / "sky"), *walk(ASSETS / "tracks")]
    now = hashlib.sha256("".join(f"{p}{stamp(p)}" for p in inputs).encode()).hexdigest()

    if record.get("light") != now:
        sys.path.insert(0, str(ROOT / "tools"))
        import lighting

        os.chdir(ROOT)
        record["light"] = now
        record["stale"] = [name for name, key in lighting.keys(lighting.MAPS) if not lighting.valid(name, key)]

    return record["stale"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--folder", action="append", required=True)
    parser.add_argument("--skip", action="append", default=[])
    args = parser.parse_args()
    args.tool = args.tool.resolve()
    args.output = args.output.resolve()
    ledger = args.output / ".quick.json"

    try:
        record = json.loads(ledger.read_text())
    except (OSError, ValueError):
        record = {}

    found = gather(args.folder, tuple(args.skip))
    recipe = hashlib.sha256(args.tool.read_bytes() + Path(__file__).read_bytes() + (LEAN.read_bytes() if LEAN.is_file() else b"")).hexdigest()
    members = {}

    for rel, path in found.items():
        members.setdefault(group(rel), []).append((rel, path))

    wanted = {name: hashlib.sha256((recipe + "".join(f"{rel}{stamp(path)}" for rel, path in files)).encode()).hexdigest()
              for name, files in members.items()}
    before = record.get("groups", {})
    known = {name: entry for name, entry in before.items() if name in wanted and all((args.output / rel).is_file() for rel in entry["files"])}
    changed = [name for name in wanted if known.get(name, {}).get("key") != wanted[name]]

    if not before and args.output.exists():
        shutil.rmtree(args.output)

    args.output.mkdir(parents=True, exist_ok=True)

    if changed or len(known) != len(before):
        ledger.unlink(missing_ok=True)

    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix=".assets-") as tmp:
        stage, lean, out = (Path(tmp, name) for name in ("stage", "lean", "out"))
        stage.mkdir()

        for name in changed:
            for rel, path in members[name]:
                link(path, stage / rel)

        if changed:
            if LEAN.is_file():
                subprocess.run([sys.executable, str(LEAN), str(stage), str(lean)], check=True)

                for path in walk(lean):
                    link(path, stage / path.relative_to(lean))

            subprocess.run([str(args.tool), "desktop", str(stage), str(out), "loose"], check=True)

        for name, entry in before.items():
            if known.get(name, {}).get("key") != wanted.get(name):
                for rel in entry["files"]:
                    (args.output / rel).unlink(missing_ok=True)

        groups = {name: entry for name, entry in known.items() if name not in changed}

        for name in changed:
            groups[name] = {"key": wanted[name], "files": []}

        for path in walk(out):
            rel = path.relative_to(out)
            target = args.output / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)
            groups[group(rel)]["files"].append(rel.as_posix())

    stale = old_light(record)
    record["groups"] = groups
    ledger.write_text(json.dumps(record))

    if changed:
        print(f"assets: {len(changed)} of {len(wanted)} folders updated", file=sys.stderr)

    if stale:
        print(f"assets: old baked light on {', '.join(stale)}. Refresh it with: zig build lighting", file=sys.stderr)


if __name__ == "__main__":
    main()
