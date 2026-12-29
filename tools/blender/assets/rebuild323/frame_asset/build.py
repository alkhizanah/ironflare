"""Staged Construction frame in metres. Forward is negative Y."""

import os
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-frame057-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]

sys.path.insert(0, str(Path(__file__).parent))
from rolled import joint, pad, section  # noqa: E402


# Grid indexes increase to the right and toward the front of the building.
def grid(i, j):
    return V((-2 + 4 * i, 2 - 4 * j, 0))


def support():
    for i in range(6):
        for j in range(4):
            p = grid(i, j)
            top = 3.6 if j == 3 and i in (0, 5) else 7.2
            pad(p.x, p.y, 0.6, 0.091, 0.486, 0.026, (0, 4, 6)[tier])
            section(p + 0.117 * Z, p + (top - 0.13) * Z, 0.265, 0.28, Y)
            for z in [3.6] if top < 4 else [3.6, 7.2]:
                joint(p.x, p.y, z - 0.22, 0.336, 0.336, 0.301, "splice" if z < top else "cap")
                if tier:
                    box(p.x, p.y, z - 0.366, 0.384, 0.384, 0.031, "edge", Z, skip="b")
                if tier == 2:
                    for s in (-1, 1):
                        for d in (-1, 1):
                            x = p + X * d * 0.089 + Y * s * 0.167 + Z * (z - 0.155)
                            tube(x, x + Y * 0.024 * s, 0.023, "iron", 4, caps=(False, True), smooth=False)


def spans(level):
    # Upper edge set follows the occupied footprint, even around the
    # large stair openings and unlaid deck behind the centre panel.
    beams = set()
    for i in range(5):
        for j in range(3):
            if level == 2 and j == 2 and i in (0, 4):
                continue
            beams.update(
                [
                    ((i, j), (i + 1, j)),
                    ((i, j + 1), (i + 1, j + 1)),
                    ((i, j), (i, j + 1)),
                    ((i + 1, j), (i + 1, j + 1)),
                ]
            )
    return sorted(beams)


def framebeams():
    for level in [1, 2]:
        z = 3.6 * level - 0.22
        for a, b in spans(level):
            left = grid(*a) + Z * z
            right = grid(*b) + Z * z
            d = (right - left).normalized()
            section(left + d * 0.168, right - d * 0.168, 0.228, 0.28)
            if tier:
                for p, dir in [(left, d), (right, -d)]:
                    beam(p + dir * 0.169, p + dir * 0.233, 0.191, 0.217, "web", skip="ab")

    # Two diagonals below and three above. Their positions and slopes
    # are measured from the lower and upper brace shoes in the old export.
    for x, y, z in ((2, 2, 0), (10, -10, 0), (-2, 2, 3.6), (6, -10, 3.6), (14, 2, 3.6)):
        a = V((x + 3.85, y, z + 0.134))
        b = V((x + 0.15, y, z + 3.224))
        beam(a, b, 0.092, 0.103, "yellow", skip="ab")
        for p in (a + Z * 0.107, b - Z * 0.107):
            box(*p, 0.304, 0.159, 0.31, "yellow", Z, scale=0.83)


def decks():
    n = (8, 11, 13)[tier]
    for level in (1, 2):
        # A single folded, double-sided sheet in each occupied square. The
        # low flat lands rest on an 80 mm high flange-to-crest profile.
        voids = {(0, 0)} if level == 1 else {(0, 2), (2, 1), (4, 2), (1, 0), (4, 0)}
        for i in range(5):
            for j in range(3):
                if (i, j) in voids:
                    continue
                p = grid(i, j)
                x0 = p.x + 0.018
                y0 = p.y - 3.982
                y1 = p.y - 0.018
                z = 3.6 * level
                pitch = 3.964 / n
                for k in range(n):
                    x = x0 + k * pitch
                    # Pair narrow sidewall highlights with a deep quarter-width valley.
                    prof = [
                        (x, z - 0.08),
                        (x + 0.26 * pitch, z - 0.08),
                        (x + 0.365 * pitch, z),
                        (x + 0.894 * pitch, z),
                        (x + pitch, z - 0.08),
                    ]
                    for idx, ((a, h), (b, q)) in enumerate(zip(prof, prof[1:])):
                        face(
                            [(a, y0, h), (b, y0, q), (b, y1, q), (a, y1, h)],
                            ("deck", "return", "ridge", "return")[idx],
                            Z,
                            ax=Y,
                            scale=0.759,
                        )
                    # End returns are rolled down onto the flange at exposed cuts.
                    for s, y in ((1, y1), (-1, y0)):
                        adjacent = (i, j - s)
                        if adjacent not in voids and 0 <= j - s < 3:
                            continue
                        face(
                            [(a, y, h) for a, h in prof[1:]],
                            "ribcut",
                            Y * s,
                            [(0.26, 0), (0.365, 1), (0.894, 1), (1, 0)],
                        )
                for x, d in [(x0, -1), (x0 + 3.964, 1)]:
                    beam((x, y0, z - 0.062), (x, y1, z - 0.062), 0.021, 0.084, "deck", skip="ab")


def rails():
    # The open stair landings interrupt the runs, as in the original.
    for z in (3.6, 7.2):
        lower = z < 4
        for a, b in [
            ((-2 if lower else 2, -10.05, z), (18 if lower else 14, -10.05, z)),
            ((2 if lower else -2, 2.05, z), (18, 2.05, z)),
            ((-2.05, -2 if lower else 2, z), (-2.05, -10 if lower else -6, z)),
            ((18.05, 2, z), (18.05, -10 if lower else -6, z)),
        ]:
            a, b = V(a), V(b)
            count = round((b - a).length / 2)
            for j in range(count + 1):
                p = a.lerp(b, j / count)
                beam(p - Z * 0.096, p + Z * 1.055, 0.064, 0.064, "yellow", skip="ab")
            for h, w in ((1.07, 0.06), (0.556, 0.045), (0.05, 0.076)):
                beam(a + Z * h, b + Z * h, 0.048, w, "yellow")
    for j in range(6):
        x = 1.2 + j * 0.5
        section((x, -9, 3.72), (x, -7, 3.72), 0.3, 0.24, caps=True, finish="yellow" if j % 2 else "deck")


def stairs():
    for z, x, sign in [(0, -1.8, 1), (3.6, 17.8, -1)]:
        # Twelve open risers with the exact old nosing positions and
        # landing heights. Treads enter the two sloping stringers.
        for j in range(12):
            px = x + sign * (j + 0.5) * 0.3
            h = z + (j + 1) * 0.3
            box(px, 0.95, h - 0.04, 0.299, 1.394, 0.08, "grip", Y, skip="ab")
            if tier:
                box(px - sign * 0.139, 0.95, h - 0.046, 0.022, 1.39, 0.097, "ridge", Y, skip="ab")
        # A return landing spans the gap between the last tread and
        # the main beam, so the steel flight meets the adjacent floor.
        box(x + sign * 3.716, 0.95, z + 3.55, 0.24, 1.417, 0.1, "grip", Y)
        for y in (0.21, 1.69):
            # The buried corner of the original bottom stringer is
            # 87.86 mm below the paving datum.
            beam((x, y, z + 0.02), (x + sign * 3.6, y, z + 3.5), 0.098, 0.30, "primer")
            box(x, y, z + 0.021, 0.29, 0.165, 0.042, "iron", Z, skip="a")
        for j in range(4):
            px = x + sign * j * 1.2
            a = z + j * 1.2
            box(px, 0.162, a + 0.49, 0.059, 0.069, 1.075, "yellow", Z, skip="ab")
        for h in (0.53, 1.0):
            beam((x, 0.162, z + h), (x + sign * 3.6, 0.162, z + h + 3.6), 0.058, 0.058, "yellow")
        if z > 0:
            box(16, 0.95, z - 0.107, 3.6, 1.50, 0.055, "deck", X)


def frame():
    for fn in (support, framebeams, decks, rails, stairs):
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in kit.faces), flush=True)


def save(key):
    global tier
    tier = ["057", "057-medium", "057-high"].index(key)
    spec = kit.SPEC["057"]
    cap = [7212, 11034, 14712][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("frame")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    frame()
    for name in ("primer", "cap", "yellow", "splice"):
        kit.mesh.materials.get(name).node_tree.nodes.get("Principled BSDF").inputs[
            "Specular IOR Level"
        ].default_value = 0.16
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    assert (a - lo).length < 0.001 and (b - hi).length < 0.001
    mesh = kit.mesh
    mesh.from_pydata(kit.verts, [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction")
    uv.data.foreach_set("uv", [v for p in kit.uvs for v in p])
    for p, (m, s) in zip(mesh.polygons, kit.attrs):
        p.material_index = m
        p.use_smooth = s
    mesh.update()

    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("frame", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kit.DEST / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(kit.DEST / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


if __name__ == "__main__":
    for name in sys.argv[sys.argv.index("--") + 1 :]:
        save(name)
