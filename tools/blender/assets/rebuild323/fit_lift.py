"""Offline five-span fit of the actual Mif GLBs. Nothing in the game is changed.

From the repository root, export TMPDIR=/home/siduck/ssd/tmp and run
python tools/blender/assets/rebuild323/fit_lift.py
python tools/blender/assets/rebuild323/check_lift.py --fit
IF_HIP=1 flock "$TMPDIR/ironflare-rebuild323-hip.lock" nice -n 13 blender -b -t 4 \
  --factory-startup --python-exit-code 1 -P tools/blender/assets/rebuild323/fit_lift.py -- render
python tools/blender/assets/rebuild323/fit_lift.py --compare
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_lift import (
    CHAIRS,
    FIT,
    LINE_X,
    Mesh,
    ROLLER,
    ROOT,
    STATIONS,
    TIERS,
    WIDTH,
    Z,
    path_for,
    transform,
)


def centerline(i, hand):
    """Nine existing rope sections. Reserve two short level runs around the chair
    and a level tangent over the two rollers at the pylon end of each half-span.
    """
    mid = Z[i : i + 2].mean()
    grip = CHAIRS[i] + 3.84
    line = []
    for direction, station in [(-1, i), (1, i + 1)]:
        edge = Z[station]
        start = STATIONS[station]
        # Preserve the existing overlap and slope at the two terminal buildings.
        if station in (0, 5):
            extra = (Z[i + 1] - Z[i]) * 0.01526 / 12.0
            edge += direction * extra
            start += direction * (STATIONS[i + 1] - STATIONS[i]) * 0.01526 / 12.0
        # Leave the tangent just outside the outer crest. The steepest line
        # needs 32 mm beyond the crest to clear the 16-sided wheel's next facet.
        first = Z[station] - direction * (0.72 * 1.3 + 0.048)
        y = start
        last = mid + direction * 0.245
        if station in (0, 5):
            u = (first - edge) / (last - edge)
            y = start + u * (grip - start) - 0.05
        # Use one additional station on each free length for the sag.
        half = (first + last) / 2
        sag = min(0.082, 0.011 * abs(last - first))
        run = [(edge, start), (first, y), (half, (y + grip) / 2 - sag), (last, grip)]
        if direction < 0:
            line.extend(run + [(mid, grip)])
        else:
            line.extend(reversed(run))
    z, h = np.array(line).T
    if hand != (-1 if i in (0, 4) else 1):
        # Without a clamped carrier this line has no midspan flat. A parabola
        # through the same midpoint removes the otherwise visible pair of bends.
        t = np.linspace(0.0, 1.0, 7)
        z[1:8] = np.linspace(z[1], z[7], 7)
        sag = (h[1] + h[7]) / 2 - grip
        h[1:8] = h[1] * (1 - t) + h[7] * t - 4 * sag * t * (1 - t)
    assert (np.diff(z) > 0.1).all()
    return z, h


def refit(i, tier):
    mesh = Mesh(ROOT / "mif" / f"032{tier}.glb")
    canonical = mesh.xyz.astype(float)
    matrix = transform(i)
    p = canonical @ matrix[:3, :3].T + matrix[:3, 3]
    # Use the original placement orientation, including reversed X and Z on
    # the short descending span. The Mif ferrules are independent closed skins.
    sign = np.sign(matrix[2, 2])
    z = sign * canonical[:, 2]
    sleeve = abs(abs(z) - 5.195) < 0.2
    knots = np.unique(z[~sleeve])
    assert len(knots) == 9
    paths = {hand: centerline(i, hand) for hand in (-1, 1)}
    sides = (4, 6, 8)[TIERS.index(tier)]
    for key, x in enumerate(knots):
        mask = z == x
        if (i == 0 and key == 0) or (i == 4 and key == 8):
            continue
        for hand, (station, elevation) in paths.items():
            ix = mask & (np.sign(p[:, 0] - LINE_X) == hand)
            pts = canonical[ix]
            q = pts[:, :2] - (pts[:, :2].max(0) + pts[:, :2].min(0)) / 2
            angle = np.arctan2(
                q[:, 1] / (0.02818 / np.sin(np.pi * 2 * np.arange(sides) / sides).max()),
                sign * q[:, 0] / 0.03139,
            )
            angle = np.round(angle * sides / (2 * np.pi)) * 2 * np.pi / sides
            # A six-sided ring starts on a flat. Rotate it half a facet to
            # give each tier a bottom contact vertex at the groove floor.
            if sides == 6:
                angle += np.pi / 6
            width = 0.03139 * WIDTH / 1.799
            dx = width * np.cos(angle) / np.max(np.abs(np.cos(angle)))
            dy = 0.04466 * np.sin(angle)
            # Conform the lower shoulders to the V groove without moving
            # the center or enlarging the installed lateral envelope.
            dy = np.maximum(dy, -0.04466 + 0.80 * np.abs(dx))
            p[ix] = np.column_stack(
                (LINE_X + hand * WIDTH + dx, elevation[key] + dy, np.full(len(dx), station[key]))
            )
    for sign_z in (-1, 1):
        # Place both sleeve ends on the same straight run, clear of moving
        # wheels and the transition knot. Preserve the Mif sleeve length.
        first = 1 if sign_z < 0 else 7
        near = paths[1][0][first] - sign_z * 0.20
        for s0, x in enumerate(sorted(np.unique(z[sleeve & (sign_z * z > 0)]), reverse=sign_z > 0)):
            znew = near - sign_z * s0 * 0.36
            for hand, (station, elevation) in paths.items():
                assert (
                    min(station[first], station[first - sign_z])
                    < znew
                    < max(station[first], station[first - sign_z])
                )
                ix = (z == x) & (np.sign(p[:, 0] - LINE_X) == hand)
                pts = canonical[ix]
                # Odd-sided swages are oriented with one vertex at the seam.
                cx = hand * sign * 1.799
                cy = (pts[:, 1].min() + pts[:, 1].max()) / 2
                yy = (pts[:, 1] - cy) / (0.042 / np.cos(np.pi / (2 * (sides + 1))))
                theta = np.arctan2(yy, sign * (pts[:, 0] - cx) / 0.04466)
                p[ix] = np.column_stack(
                    (
                        LINE_X + hand * WIDTH + 0.0587 * np.cos(theta),
                        np.interp(znew, station, elevation) + 0.0587 * np.sin(theta),
                        np.full(len(pts), znew),
                    )
                )
    # Re-space the original helical lay in metres. Keep cap and ferrule islands.
    strip = (~sleeve) & (abs(mesh.normals[:, 2]) < 0.9)
    for hand, (station, elevation) in paths.items():
        ix = strip & (np.sign(p[:, 0] - LINE_X) == hand)
        distance = np.r_[0, np.cumsum(np.hypot(np.diff(station), np.diff(elevation)))]
        # Continue strand pitch and phase across adjacent span boundaries.
        phase = sum(np.hypot(*np.diff(centerline(j, hand), axis=1)).sum() for j in range(i))
        mesh.uv[ix, 0] = (phase + np.interp(z[ix], knots, distance)) * sign / 0.502
    # Rebuild angle-weighted smooth normals, welding UV seams and preserving
    # the hard cap boundaries identified by the original axial normals.
    mesh.xyz[:] = p
    cap = abs(mesh.normals[:, 2]) > 0.9
    _, groups = np.unique(np.column_stack((mesh.xyz, cap)), axis=0, return_inverse=True)
    groups = groups.reshape(-1)
    sums = np.zeros((groups.max() + 1, 3))
    for f in mesh.faces:
        for a, b, c in (f, np.roll(f, 1), np.roll(f, 2)):
            u, v = p[b] - p[a], p[c] - p[a]
            n = np.cross(u, v)
            length = np.linalg.norm(n)
            sums[groups[a]] += n * (np.arctan2(length, u @ v) / length)
    mesh.normals[:] = (sums / np.linalg.norm(sums, axis=1)[:, None])[groups]
    mesh.save(path_for(i, tier))


def build():
    FIT.mkdir(parents=True, exist_ok=True)
    for tier in TIERS:
        for i in range(5):
            refit(i, tier)


def preview():
    import bpy
    from mathutils import Matrix, Vector

    # Use the review lighting and HIP device under the common lock. Suppress
    # render.py's optional per-prop loop since the preview is one assembly.
    sys.argv[sys.argv.index("--") + 1 :] = ["lift-fit"]
    import render

    p = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))

    def load(path, name):
        bpy.ops.object.select_all(action="DESELECT")
        bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True)
        (ob,) = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
        ob.name = name
        return ob

    def clone(ob, name):
        item = ob.copy()
        item.name = name
        bpy.context.scene.collection.objects.link(item)
        return item

    def place(ob, matrix):
        ob.matrix_world = p @ Matrix(matrix.tolist()) @ p.transposed()

    for tier in TIERS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        scene = bpy.context.scene
        cam = render.setup(scene, "029")
        assert scene.cycles.device == "GPU"
        cam.data.type = "ORTHO"
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 640
        # A broad bounce off the snow gives readable tread/flange separation.
        lamp = bpy.data.objects.new("Lift inspection bounce", bpy.data.lights.new("Ice", "SUN"))
        scene.collection.objects.link(lamp)
        lamp.data.energy = 1.7
        lamp.data.angle = 0.47
        lamp.rotation_euler = Vector((-0.85, 0.4, 0.19)).to_track_quat("-Z", "Y").to_euler()
        for i in range(1, 5):
            if i == 1:
                tower = load(ROOT / "mif" / f"029{tier}.glb", "Tower 1")
            item = tower if i == 1 else clone(tower, f"Tower {i}")
            mat = np.diag([1.3, 1.3, 1.3, 1.0])
            mat[:3, 3] = [LINE_X, STATIONS[i] - ROLLER, Z[i]]
            place(item, mat)
        for i in range(5):
            if i == 0:
                chair = load(ROOT / "mif" / f"010{tier}.glb", "Chair 1")
            item = chair if i == 0 else clone(chair, f"Chair {i + 1}")
            side = -1 if i in (0, 4) else 1
            mat = np.diag([side, 1, side, 1.0])
            mat[:3, 3] = [LINE_X + side * 1.9, CHAIRS[i], Z[i : i + 2].mean()]
            place(item, mat)
        origin = load(ROOT / "mif" / f"032{tier}.glb", "Unmodified wire")
        origin.hide_render = origin.hide_viewport = True
        old = []
        new = []
        for i in range(5):
            ob = clone(origin, f"Affine span {i + 1}")
            ob.data = origin.data.copy()
            # An object TRS decomposition loses the slope shear. Bake the
            # full transform into the preview copy of the source mesh.
            ob.data.transform(p @ Matrix(transform(i).tolist()) @ p.transposed())
            old.append(ob)
            new.append(load(path_for(i, tier), f"Fitted span {i + 1}"))

        def shot(label, ctr, view, w, aspect=0.5):
            center = Vector(ctr)
            direction = Vector(view).normalized()
            cam.location = center + max(7.0, w * 1.82) * direction
            cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
            cam.data.ortho_scale = w
            scene.render.resolution_y = round(scene.render.resolution_x * aspect)
            scene.render.filepath = str(FIT / f"{label}{tier}-{mode}.png")
            bpy.ops.render.render(write_still=True)

        for mode in ("before", "after"):
            for ob in old:
                ob.hide_render = ob.hide_viewport = mode != "before"
            for ob in new:
                ob.hide_render = ob.hide_viewport = mode != "after"
            for k in range(1, 5) if tier == "-high" else (1,):
                shot(f"bank-{k}", (LINE_X + WIDTH, -Z[k], STATIONS[k] - 0.07), (1, 0, 0.0015), 3.65)
            if tier == "-high":
                shot(
                    "bearing",
                    (LINE_X + WIDTH, -Z[1] + 0.86, STATIONS[1] - 0.051),
                    (1, 0.35, 0.024),
                    1.56,
                    0.62,
                )
                for i in (0, 4):
                    shot(
                        f"jaw-{i + 1}",
                        (LINE_X - WIDTH, -Z[i : i + 2].mean(), CHAIRS[i] + 3.77),
                        (-1, -0.22, 0.09),
                        1.58,
                        0.58,
                    )
                shot("all", (LINE_X, -24.0, 8.45), (1, -0.32, 0.19), 70, 0.38)
                shot("span-1", (LINE_X, -Z[:2].mean(), 9.92), (-1, -0.34, 0.145), 15.9, 0.58)
        # For further inspection each tier contains both sets, fitted visible.
        bpy.ops.wm.save_as_mainfile(filepath=str(FIT / f"lift{tier}.blend"), compress=True)


def compare_renders():
    """Pair corresponding HIP renders after loading the signed contact report."""
    from PIL import Image, ImageDraw, ImageFont
    import json

    root = FIT
    font = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Bold.ttf", 25)
    small = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Regular.ttf", 22)
    rows = json.loads((root / "contacts.json").read_text())

    def compare(name, spec, w):
        y = 68
        scaled = []
        for stem, label in spec:
            pair = []
            for side in ("before", "after"):
                f = root / f"{stem}-{side}.png"
                with Image.open(f) as im:
                    assert im.width == 1280
                    pair.append(
                        im.convert("RGB").resize(
                            (w, round(im.height * w / im.width)), Image.Resampling.LANCZOS
                        )
                    )
            scaled.append((label, pair))
            y += pair[0].height + 50
        sheet = Image.new("RGB", (2 * w + 12, y), "#17232b")
        draw = ImageDraw.Draw(sheet)
        draw.text((22, 15), "Before   /   Game transform", font=font, fill="#e6ecf0")
        draw.text((w + 34, 15), "After   /   Fitted cable", font=font, fill="#98e7d6")
        y = 68
        for label, pair in scaled:
            draw.text((22, y + 6), label, font=small, fill="#d2dee4")
            y += 45
            for j, image in enumerate(pair):
                sheet.paste(image, ((w + 12) * j, y))
            y += pair[0].height + 5
        sheet.save(root / (name + ".png"))

    banks = []
    for k in range(1, 5):
        old = [r["before_mm"] for r in rows if r["tier"] == "high" and r["station"] == k]
        label = f"Pylon {k}    /    Worst original overlap {abs(min(old)):.1f} mm"
        if max(old) > 0:
            label += f"    /    Largest original gap {max(old):.1f} mm"
        banks.append((f"bank-{k}-high", label))
    compare("roller-banks", banks, 848)
    compare(
        "lift-overview",
        [
            ("all-high", "Five spans with four supports and five chairs"),
            ("span-1-high", "First span and carrier"),
            ("bearing-high", "First support, outer roller"),
            ("jaw-1-high", "First carrier clamp"),
            ("jaw-5-high", "Last carrier clamp"),
        ],
        816,
    )
    compare(
        "bank-tiers", [("bank-1", "Low"), ("bank-1-medium", "Medium"), ("bank-1-high", "High")], 816
    )


if __name__ == "__main__":
    if "render" in sys.argv:
        preview()
    elif "--compare" in sys.argv:
        compare_renders()
    else:
        build()
