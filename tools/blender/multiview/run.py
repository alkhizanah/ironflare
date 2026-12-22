import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")

import numpy as np

import align
import core
import glb
import images
import mesh
import review
import shape
import texture

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPARE = Path.home() / "ssd" / "tmp" / "ironflare-image-to-3d" / "blender-5.0.1-linux-x64" / "blender"


def find_blender():
    env = {"PATH": "/usr/bin:/bin", "HOME": str(Path.home())}

    for path in (os.environ.get("BLENDER_BIN"), "/usr/bin/blender", str(SPARE)):
        if path and Path(path).exists() and subprocess.run([path, "-b", "--version"], env=env, capture_output=True).returncode == 0:
            return path

    raise SystemExit("no working Blender found: set BLENDER_BIN")


def blender(binary, *args):
    tmp = os.environ.get("TMPDIR", str(Path.home() / "ssd" / "tmp"))
    command = [str(ROOT / "tools" / "blenderlock.sh"), "env", "PATH=/usr/bin:/bin", f"TMPDIR={tmp}", binary, "-b", "--factory-startup", "-t", "3", "--python-exit-code", "3", "--python", str(HERE / "unwrap.py"), "--", *map(str, args)]
    done = subprocess.run(command, capture_output=True, text=True, env={**os.environ, "TMPDIR": tmp, "NEED_MB": os.environ.get("NEED_MB", "1500")})

    if done.returncode:
        raise SystemExit(f"Blender failed:\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")

    return done.stdout


def arguments():
    p = argparse.ArgumentParser(description="Build a textured game model from pictures of one object taken from known sides.")
    p.add_argument("folder", help="front.png back.png left.png right.png top.png bottom.png, extra views as az45_el20.png")
    real = p.add_mutually_exclusive_group(required=True)
    real.add_argument("--height", type=float, help="real height in metres")
    real.add_argument("--width", type=float, help="real size left to right in the front view, metres")
    real.add_argument("--depth", type=float, help="real size front to back, metres")
    p.add_argument("--out", help="output folder, default zig-out/multiview/<name>")
    p.add_argument("--name")
    p.add_argument("--triangles", type=int, default=5000)
    p.add_argument("--texture", type=int, default=1024)
    p.add_argument("--edges", choices=("auto", "hard", "soft"), default="auto", help="corners no view proves. auto: decided from how straight the outlines are, hard: boxes, buildings, vehicles. soft: characters, plants, bags")
    p.add_argument("--symmetry", choices=("none", "x", "y"), default="none", help="x: left and right are mirror images, y: front and back are")
    p.add_argument("--cells", type=int, default=224)
    p.add_argument("--no-blend", action="store_true", help="skip the .blend file")

    return p.parse_args()


def mirror(views, axis):
    pairs = {"x": ("left", "right"), "y": ("front", "back")}[axis]
    have = {v.name: v for v in views}

    if (pairs[0] in have) != (pairs[1] in have):
        source = have.get(pairs[0]) or have[pairs[1]]
        name = pairs[1] if pairs[0] in have else pairs[0]
        twin = images.View(name, *images.NAMED[name])
        twin.zoom, twin.crop, twin.size = source.zoom, source.crop, source.size
        twin.prepare(source.rgb[:, ::-1].copy(), source.alpha[:, ::-1].copy())
        twin.notes.append(f"made by mirroring the {source.name} view")
        views.append(twin)

    return views


def main():
    args = arguments()
    clock = time.time()
    folder = Path(args.folder)
    name = args.name or folder.resolve().name
    out = Path(args.out) if args.out else ROOT / "zig-out" / "multiview" / name
    out.mkdir(parents=True, exist_ok=True)
    binary = find_blender()
    views = images.folder(folder)

    if not views:
        raise SystemExit("no usable images: name them front.png, back.png, left.png, right.png, top.png, bottom.png or az45_el20.png")

    if args.symmetry != "none":
        views = mirror(views, args.symmetry)

    known = ("Z", args.height) if args.height else ("X", args.width) if args.width else ("Y", args.depth)
    size, notes = align.run(views, known)
    straight = shape.straight_share(views)
    edges = "soft" if args.edges == "auto" and straight < 0.15 else args.edges
    grid, packed, field, active, base = shape.build(views, size, args.cells, edges)

    if args.symmetry != "none":
        axis = 2 if args.symmetry == "x" else 1
        field = np.maximum(field, np.flip(field, axis))
        active[:] = 255

    v, f = core.contour(field, active, packed, grid)
    v, f = mesh.drop_crumbs(v, f)
    v = core.smooth_faces(v, f, 12, 12, 0.35, 0.8 * grid.h)
    keep, _ = mesh.simplify(v, f, args.triangles)
    lv, lf, _ = mesh.compact(v, keep)
    work = out / "work"
    work.mkdir(exist_ok=True)
    flat, chart = mesh.flatten(lv, lf, mesh.charts(lv, lf))
    np.savez(work / "low.npz", v=lv, f=lf, margin=2.5 / args.texture, chart=chart, uv=flat)
    blender(binary, "unwrap", work / "low.npz", work / "uv.npz")
    wrapped = np.load(work / "uv.npz")
    lf, uv = wrapped["f"], wrapped["uv"]
    normal = mesh.corner_normals(lv, lf, 40)
    low = mesh.weld(lv, lf, normal, uv)
    low = (*low[:3], mesh.cache_order(low[3], len(low[0])))
    big = max(size.values())
    maps, unseen, _ = texture.bake(low, (v, f), views, big, grid.h, args.texture)
    texture.write(maps["colour"], out / f"{name}_colour.png")
    texture.write(maps["normal"], out / f"{name}_normal.png")
    texture.write(maps["ao"], out / f"{name}_ao.png")
    texture.write(maps["colour"], work / "colour.jpg", quality=92, subsampling=0)
    picture = (work / "colour.jpg").read_bytes()
    files, counts = [], []

    for level, share in enumerate((1.0, 0.45, 0.18)):
        if level:
            attributes = np.column_stack([low[1], low[2] * 4])
            part, _ = mesh.simplify(low[0], low[3], len(low[3]) * share, 0.08, attributes, (0.3, 0.3, 0.3, 0.5, 0.5))
            lod_v, part, used = mesh.compact(low[0], part)
            data = (lod_v, low[1][used], low[2][used], mesh.cache_order(part, len(lod_v)))
        else:
            data = low

        path = out / (f"{name}.glb" if level == 0 else f"{name}.lod{level}.glb")
        glb.write(path, name, *data, picture)
        files.append(path)
        counts.append(len(data[3]))

    model = review.Model(*low, maps["colour"])
    table = review.sheets(model, views, size, out / "sheets", name)

    for view in views:
        table[view.name] |= {
            "scale_px_per_m": [round(view.sx / view.zoom, 2), round(view.sy / view.zoom, 2)],
            "roll_deg": round(view.roll, 2),
            "azimuth_fix_deg": round(view.daz, 2),
            "elevation_fix_deg": round(view.del_, 2),
            "outline_conflict_p95": round(view.miss, 4),
            "warnings": view.notes,
        }

    report = {
        "name": name,
        "size_m": {"width": round(size["X"], 4), "depth": round(size["Y"], 4), "height": round(size["Z"], 4)},
        "edges": edges,
        "straight_outline_share": round(straight, 3),
        "triangles": counts,
        "vertices": len(low[0]),
        "texture": args.texture,
        "surface_seen_by_no_view": round(unseen, 4),
        "views": table,
        "notes": notes,
        "seconds": round(time.time() - clock, 1),
    }

    if not args.no_blend:
        blender(binary, "save", out.resolve(), name, *[p.resolve() for p in files])

    (out / f"{name}_report.json").write_text(json.dumps(report, indent=1))

    for note in notes:
        print("note:", note)

    for view in views:
        row = table[view.name]
        print(f"{view.name:12} overlap {row['silhouette_overlap']:.3f}  colour error {row['colour_error_0_255']:.1f}")

        for note in view.notes:
            print(f"{'':12} warning: {note}")

    print(f"{files[0]}  {counts[0]} triangles, LODs {counts[1:]}, {edges} edges, {unseen:.0%} of the surface not seen, {time.time() - clock:.0f} s")


if __name__ == "__main__":
    main()
