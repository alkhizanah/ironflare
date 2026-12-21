#!/usr/bin/env python3
"""Inventory source prop variants for placement-based Ironflare visual review."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import zipfile

from visual_ledger import ROOT, compact, digest, dimensions, glb_metadata


PROP_ROOT = "src/client/assets/props"
APK_PROPS = "assets/props/"
GIT = [
    "git", "-c", "core.packedGitWindowSize=16m", "-c", "core.packedGitLimit=64m",
    "-c", "core.deltaBaseCacheLimit=32m",
]
VARIANT = re.compile(r"\.(lod\d*|impostor|distant|grove)(?=\.glb$)")
OVERRIDE = re.compile(r"\.m\d+n?\.etc$")
COUNTS = (
    "triangles", "vertices", "position_storage_vertices", "draw_groups",
    "node_triangles", "node_vertices", "node_draw_groups", "material_count",
)
REVIEW = (
    "baseline_captures", "candidate_captures", "issue", "fix_or_reason_to_retain",
    "batch_id", "review_verdict", "geometry_verdict", "package_verdict", "test_verdict",
)


def git(*args):
    return subprocess.check_output([*GIT, *args], cwd=ROOT)


def family(path):
    return VARIANT.sub("", path)


def classify(path):
    match = VARIANT.search(path)
    return match[1] if match else "base"


def source_metadata(path, data):
    info = {"bytes": len(data), "sha256": digest(data)}
    if path.endswith(".glb"):
        model = glb_metadata(data, path)
        for field in ("material_bindings", "unsupported_primitives", "embedded_textures"):
            model[field] = json.loads(model[field]) if model[field] else None
        info.update(model)
    elif path.endswith(".lods"):
        info["settings"] = data.decode().strip()
    elif path.endswith(".etc"):
        if data.startswith(b"DFAL"):
            info["alias"] = data[4:].decode()
        else:
            fmt, width, height, levels = dimensions(data, path)
            info.update(format=fmt, width=width, height=height, mip_levels=levels)
    return info


def git_sources(revision):
    prefix = f"{PROP_ROOT}/"
    inventory = {}
    command = [*GIT, "cat-file", "--batch"]
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as cat:
        for item in git("ls-tree", "-rz", revision, "--", PROP_ROOT).split(b"\0"):
            if not item:
                continue
            header, name = item.split(b"\t", 1)
            mode, kind, sha = header.split()
            if kind != b"blob" or mode == b"120000":
                continue
            path = name.decode().removeprefix(prefix)
            cat.stdin.write(sha + b"\n")
            cat.stdin.flush()
            reply = cat.stdout.readline().split()
            if len(reply) != 3 or reply[:2] != [sha, b"blob"]:
                raise ValueError(f"could not read baseline blob for {path}")
            size = int(reply[2])
            data = cat.stdout.read(size)
            if len(data) != size or cat.stdout.read(1) != b"\n":
                raise ValueError(f"incomplete baseline blob for {path}")
            inventory[path] = source_metadata(path, data)
        cat.stdin.close()
        if cat.wait() != 0:
            raise ValueError("git cat-file failed")
    return inventory


def current_sources():
    folder = ROOT / PROP_ROOT
    return {
        path.relative_to(folder).as_posix(): source_metadata(str(path), path.read_bytes())
        for path in sorted(folder.rglob("*")) if path.is_file() and not path.is_symlink()
    }


def untracked_generated_textures(before, after):
    ignored = git("ls-files", "-oz", "-i", "--exclude-standard", "--", PROP_ROOT)
    return {
        path for item in ignored.split(b"\0") if item
        if (path := item.decode().removeprefix(f"{PROP_ROOT}/")).endswith(".etc")
        and path in after and path not in before
    }


def stream_archive_members(apk, entry, names):
    with apk.open(entry) as source:
        if entry.endswith(".zst"):
            with subprocess.Popen(["zstd", "-dc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as decoder:
                with ThreadPoolExecutor(max_workers=1) as pump:
                    def feed():
                        with decoder.stdin:
                            shutil.copyfileobj(source, decoder.stdin)

                    pending = pump.submit(feed)
                    try:
                        yield from tar_members(decoder.stdout, names)
                        # GNU tar end markers can precede trailing padding.
                        while decoder.stdout.read(65_536):
                            pass
                        pending.result()
                        if decoder.wait() != 0:
                            raise ValueError(f"could not decompress {entry}")
                    except BaseException:
                        decoder.kill()
                        raise
        else:
            yield from tar_members(source, names)


def tar_members(source, names):
    with tarfile.open(fileobj=source, mode="r|") as archive:
        for member in archive:
            name = member.name.removeprefix("./")
            if member.isfile() and name in names:
                with archive.extractfile(member) as content:
                    yield name, content.read()


def baseline_generated_textures(path, generated, package):
    if path is None or not generated:
        return {}
    kits = defaultdict(set)
    for name in generated:
        kit, member = name.split("/", 1)
        kits[kit].add(member)
    result = {}
    with zipfile.ZipFile(path) as apk:
        for kit, names in sorted(kits.items()):
            for name in sorted(names):
                entry = f"{APK_PROPS}{kit}/{name}"
                if entry in package["entries"] and package["entries"][entry]["baseline"] is not None:
                    result[f"{kit}/{name}"] = source_metadata(name, apk.read(entry))
            for entry in package["prop_archives_by_kit"].get(kit, []):
                if package["entries"][entry]["baseline"] is None:
                    continue
                if entry.endswith(".zst") and not shutil.which("zstd"):
                    continue
                needed = {name for name in names if f"{kit}/{name}" not in result}
                if needed:
                    for name, data in stream_archive_members(apk, entry, needed):
                        result[f"{kit}/{name}"] = source_metadata(name, data)
    return result


def read_placements(folder):
    maps = {}
    for source in sorted(folder.glob("*.placements")):
        data = source.read_bytes()
        counts, kinds = Counter(), set()
        for line_num, line in enumerate(data.decode().splitlines(), 1):
            if not line.strip():
                continue
            fields = line.split()
            where = f"{source}:{line_num}"
            if (fields[0] == "INSTANCE" and len(fields) != 7
                    or fields[0] == "KIND" and len(fields) != 2
                    or fields[0] not in ("INSTANCE", "KIND")):
                raise ValueError(f"{where}: malformed placement record")
            path = PurePosixPath(fields[1])
            if path.is_absolute() or len(path.parts) < 2 or ".." in path.parts or path.suffix != ".glb":
                raise ValueError(f"{where}: expected a kit-relative GLB path")
            if fields[0] == "INSTANCE":
                if not all(math.isfinite(float(value)) for value in fields[2:]):
                    raise ValueError(f"{where}: placement transform must be finite")
                counts[path.as_posix()] += 1
            else:
                kinds.add(path.as_posix())
        maps[source.stem] = {
            "path": str(source.resolve()), "sha256": digest(data),
            "instances": sum(counts.values()), "placed_paths": len(counts),
            "prop_kinds": sorted(kinds), "counts": dict(sorted(counts.items())),
            "declared_without_instances": sorted(kinds - counts.keys()),
            "instances_without_kind": sorted(counts.keys() - kinds),
        }
    if not maps:
        raise ValueError(f"no *.placements in {folder}")
    return maps


def placement_context(maps):
    direct, families = defaultdict(dict), defaultdict(dict)
    for map_id, entry in maps.items():
        for path in sorted(set(entry["prop_kinds"]) | entry["counts"].keys()):
            count = entry["counts"].get(path, 0)
            direct[path][map_id] = count
            families[family(path)].setdefault(map_id, {})[path] = count
    return direct, families


def read_apk(path):
    if path is None:
        return None
    with zipfile.ZipFile(path) as archive:
        entries = {}
        for info in archive.infolist():
            if info.is_dir():
                continue
            if info.filename in entries:
                raise ValueError(f"{path}: duplicate APK entry {info.filename}")
            entries[info.filename] = {
                "compressed_bytes": info.compress_size, "entry_bytes": info.file_size,
                "crc32": f"{info.CRC:08x}",
            }
    with path.open("rb") as source:
        sha = hashlib.file_digest(source, "sha256").hexdigest()
    return {"path": str(path.resolve()), "apk_bytes": path.stat().st_size, "sha256": sha, "entries": entries}


def change(before, after):
    if before is None:
        return "added" if after is not None else "missing"
    if after is None:
        return "removed"
    return "unchanged" if before == after else "changed"


def compare_apks(before, after):
    archives = defaultdict(list)
    apk_entries = {}
    old_entries = before["entries"] if before else {}
    new_entries = after["entries"] if after else {}
    for name in sorted(old_entries.keys() | new_entries.keys()):
        old, new = old_entries.get(name), new_entries.get(name)
        old_size = old["compressed_bytes"] if old else 0
        new_size = new["compressed_bytes"] if new else 0
        row = {
            "entry": name, "baseline": old, "candidate": new,
            "change": change(old, new) if before and after else "pending",
            "compressed_bytes_delta": new_size - old_size if before and after else None,
        }
        apk_entries[name] = row
        if name.startswith(APK_PROPS) and name.endswith((".tar", ".tar.zst")):
            kit = name.removeprefix(APK_PROPS).removesuffix(".zst").removesuffix(".tar")
            archives[kit].append(name)
    return {
        "baseline": {key: val for key, val in before.items() if key != "entries"} if before else None,
        "candidate": {key: val for key, val in after.items() if key != "entries"} if after else None,
        "apk_bytes_delta": after["apk_bytes"] - before["apk_bytes"] if before and after else None,
        "prop_archives": {name: apk_entries[name] for names in archives.values() for name in names},
        "prop_archives_by_kit": dict(archives), "entries": apk_entries,
    }


def companion_index(inventory):
    linked = defaultdict(list)
    unassigned = []
    for path in inventory:
        if path.endswith(".glb"):
            continue
        override = OVERRIDE.search(path)
        if override:
            model = f"{path[:override.start()]}.glb"
        elif path.endswith((".ao", ".occ", ".lods")):
            model = str(PurePosixPath(path).with_suffix(".glb"))
        else:
            unassigned.append(path)
            continue
        linked[model].append(path)
    return linked, sorted(unassigned)


def model_rows(before, after, baseline_maps, candidate_maps, apk, unknown_baseline=()):
    old_direct, old_families = placement_context(baseline_maps)
    new_direct, new_families = placement_context(candidate_maps)
    old_linked, old_unassigned = companion_index(before)
    new_linked, new_unassigned = companion_index(after)
    paths = old_direct.keys() | new_direct.keys()
    paths |= {path for path in before.keys() | after.keys() if path.endswith(".glb")}
    orphan_companions = {
        path: {
            "baseline": old_linked.get(path, []), "candidate": new_linked.get(path, []),
        }
        for path in sorted((old_linked.keys() | new_linked.keys()) - paths)
    }
    changed_families = {
        family(path) for path in paths if before.get(path) != after.get(path)
    }
    incomplete_families = set()
    for path in old_linked.keys() | new_linked.keys():
        companions = set(old_linked[path]) | set(new_linked[path])
        if any(name in unknown_baseline for name in companions):
            incomplete_families.add(family(path))
        if any(before.get(name) != after.get(name) for name in companions if name not in unknown_baseline):
            changed_families.add(family(path))
    rows = []
    paired_apk = apk["baseline"] is not None and apk["candidate"] is not None
    for path in sorted(paths):
        old, new = before.get(path), after.get(path)
        companions = sorted(set(old_linked[path]) | set(new_linked[path]))
        sidecars = {
            name: {
                "baseline": before.get(name), "candidate": after.get(name),
                "change": (
                    "baseline_unavailable" if name in unknown_baseline else change(before.get(name), after.get(name))
                ),
            }
            for name in companions
        }
        model_family = family(path)
        old_context, new_context = old_families.get(model_family, {}), new_families.get(model_family, {})
        kit = path.split("/", 1)[0]
        archives = apk["prop_archives_by_kit"].get(kit, [])
        loose_name = f"{APK_PROPS}{path}"
        loose_entries = [name for name in (loose_name, f"{loose_name}.zst") if name in apk["entries"]]
        archive_delta = (
            sum(apk["entries"][name]["compressed_bytes_delta"] for name in archives)
            if paired_apk and archives else None
        )
        # A loose entry may move into a kit archive in the other APK.
        loose_delta = (
            sum(apk["entries"][name]["compressed_bytes_delta"] for name in loose_entries)
            if paired_apk and loose_entries and not archives else None
        )
        old_instances, new_instances = old_direct.get(path, {}), new_direct.get(path, {})
        rows.append({
            "path": path, "family": model_family, "kit": kit, "variant": classify(path),
            "baseline": old, "candidate": new, "source_change": change(old, new),
            "baseline_direct_instances": old_instances, "candidate_direct_instances": new_instances,
            "baseline_family_references": old_context, "candidate_family_references": new_context,
            "maps": sorted(old_context.keys() | new_context.keys()),
            "baseline_instances": sum(old_instances.values()),
            "candidate_instances": sum(new_instances.values()),
            "source_bytes_delta": (new or {}).get("bytes", 0) - (old or {}).get("bytes", 0),
            "geometry_and_material_count_deltas": {
                key: (new or {}).get(key, 0) - (old or {}).get(key, 0) for key in COUNTS
            },
            "glb_materials_or_images_changed": any(
                (old or {}).get(key) != (new or {}).get(key) for key in ("material_bindings", "embedded_textures")
            ),
            "companions": sidecars,
            "family_source_changed": model_family in changed_families,
            "family_baseline_incomplete": model_family in incomplete_families,
            "packed_kit_archives": archives,
            "packed_kit_compressed_bytes_delta": archive_delta,
            "loose_apk_entries": loose_entries,
            "compressed_bytes_delta": loose_delta,
            **{field: "pending" if field.endswith("_verdict") else None for field in REVIEW},
        })
    return rows, orphan_companions, old_unassigned, new_unassigned


def source_summary(rows, maps, snapshot):
    inventory = [row for row in rows if row[snapshot] is not None]
    direct = [row for row in rows if row[f"{snapshot}_direct_instances"]]
    families = {row["family"] for row in direct}
    return {
        "maps": sorted(maps), "instances": sum(entry["instances"] for entry in maps.values()),
        "directly_referenced_paths": len(direct), "referenced_families": len(families),
        "source_glbs": len(inventory), "source_families": len({row["family"] for row in inventory}),
        "sources_by_variant": dict(sorted(Counter(row["variant"] for row in inventory).items())),
        "missing_direct_references": [row["path"] for row in direct if row[snapshot] is None],
        "families_without_placement_references": sorted({row["family"] for row in inventory} - families),
        "variants_without_family_placement_references": [row["path"] for row in inventory if row["family"] not in families],
        "variants_without_direct_placement_references": [
            row["path"] for row in inventory if not row[f"{snapshot}_direct_instances"]
        ],
    }


def csv_cell(value):
    return compact(value) if isinstance(value, (dict, list)) else value


def write_rows(path, rows, empty_fields=()):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys() if rows else empty_fields)
        writer.writeheader()
        writer.writerows({key: csv_cell(value) for key, value in row.items()} for row in rows)


def csv_rows(rows, detail_fields):
    return [
        {
            **{key: val for key, val in row.items() if key not in ("baseline", "candidate")},
            **{
                f"{snapshot}_{field}": (row[snapshot] or {}).get(field)
                for snapshot in ("baseline", "candidate") for field in detail_fields
            },
        }
        for row in rows
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default="0092b726", help="Git revision for baseline source props")
    parser.add_argument("--placements", type=Path, required=True, help="baseline folder of *.placements")
    parser.add_argument("--candidate-placements", type=Path, help="optional candidate folder of *.placements")
    parser.add_argument("--before-apk", type=Path)
    parser.add_argument("--after-apk", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    revision = git("rev-parse", "--verify", f"{args.baseline}^{{commit}}").decode().strip()
    baseline_maps = read_placements(args.placements)
    candidate_maps = read_placements(args.candidate_placements) if args.candidate_placements else baseline_maps
    apk = compare_apks(read_apk(args.before_apk), read_apk(args.after_apk))
    before, after = git_sources(revision), current_sources()
    generated = untracked_generated_textures(before, after)
    packaged_baseline = baseline_generated_textures(args.before_apk, generated, apk)
    unknown_baseline = generated - packaged_baseline.keys()
    before.update(packaged_baseline)
    rows, orphans, old_unassigned, new_unassigned = model_rows(
        before, after, baseline_maps, candidate_maps, apk, unknown_baseline,
    )
    before_summary = source_summary(rows, baseline_maps, "baseline")
    after_summary = source_summary(rows, candidate_maps, "candidate")
    changed = [row["path"] for row in rows if row["source_change"] in ("added", "changed", "removed")]
    changed_files = [
        {"path": path, "change": change(before.get(path), after.get(path)),
         "baseline_sha256": (before.get(path) or {}).get("sha256"),
         "candidate_sha256": (after.get(path) or {}).get("sha256")}
        for path in sorted(before.keys() | after.keys())
        if path not in unknown_baseline and before.get(path) != after.get(path)
    ]
    report = {
        "baseline_revision": revision,
        "candidate_head": git("rev-parse", "HEAD").decode().strip(),
        "source_root": PROP_ROOT,
        "candidate_placements": "candidate export" if args.candidate_placements else "baseline export reused as reference",
        "notes": [
            "Direct counts come from the supplied placement exports. Family references group naming variants for review.",
            "Family references do not measure runtime LOD selection, draw calls or submitted triangles.",
            "Unreferenced paths have no placements in the supplied maps. They may be used by other asset loaders.",
            "Source geometry and material counts describe GLBs before packaging. Device geometry and texture residency require runtime evidence.",
            "Packed kit deltas are ZIP entry sizes for the whole TAR archive. Per-member compressed sizes are unavailable.",
            "Tracked baseline props come from Git. Ignored ETC2 overrides use baseline APK bytes when available for comparison.",
            "All verdicts require separate captures and testing. This inventory generates no visual or performance evidence.",
        ],
        "baseline": before_summary, "candidate": after_summary,
        "baseline_maps": baseline_maps, "candidate_maps": candidate_maps,
        "changed_glbs": changed, "changed_source_files": changed_files,
        "baseline_generated_textures_from_apk": sorted(packaged_baseline),
        "generated_textures_without_baseline": sorted(unknown_baseline),
        "companion_files_without_glb_or_placement": orphans,
        "baseline_unassigned_source_files": old_unassigned,
        "candidate_unassigned_source_files": new_unassigned,
        "apk": apk,
        "review_summary": {
            "total": len(rows), "reviewed": 0, "improved": 0, "kept": 0, "reverted": 0, "outstanding": len(rows),
        },
        "props": rows,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "prop-review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_rows(args.out / "prop-review.csv", csv_rows(rows, (*COUNTS, "bytes", "sha256")))
    apk_fields = ("compressed_bytes", "entry_bytes", "crc32")
    empty_apk_fields = ["entry", "change", "compressed_bytes_delta"] + [
        f"{snapshot}_{field}" for snapshot in ("baseline", "candidate") for field in apk_fields
    ]
    write_rows(args.out / "apk-entries.csv", csv_rows(apk["entries"].values(), apk_fields), empty_apk_fields)
    print(f"{len(candidate_maps)} maps, {after_summary['instances']} candidate-reference instances across "
          f"{after_summary['directly_referenced_paths']} placed paths")
    print(f"{after_summary['source_glbs']} candidate GLBs, {len(changed)} changed GLBs, "
          f"{len(after_summary['missing_direct_references'])} missing candidate references, "
          f"{len(rows)} review rows pending")
    print(args.out)


if __name__ == "__main__":
    main()
