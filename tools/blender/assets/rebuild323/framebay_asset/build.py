"""Staged Construction framebay in metres. Forward is negative Y."""

import os
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-framebay058-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frame_asset"))
from rolled import pad, section  # noqa: E402


def plate(p, d):
    # The end plate bridges the two rolled flanges and the thin column web.
    side = Z.cross(d)
    q = p + d * 0.143 + Z * 2.908
    outline = [
        q + side * (a * 0.197) + Z * (b * 0.255)
        for a, b in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
    ]
    face(outline, "joint", d, FULL)
    for j in range(4):
        a, b = outline[j - 1], outline[j]
        face([a, b, b - d * 0.059, a - d * 0.059], "iron", a + b - 2 * q)
    if tier:
        for s in (-1, 1):
            c = q + Z * 0.0586 * s
            tube(c, c + d * 0.016, 0.017, "iron", 4, caps=(False, True), smooth=False)


def wedge(c, u, v, w, h, thick, m):
    d = u.cross(v)
    for sign in (1, -1):
        p = c + d * sign * thick * 0.5
        face([p, p + u * w, p + v * h], m, d * sign, [(0.004, 0.004), (0.996, 0.004), (0.004, 0.996)])
    a = c + u * w
    b = c + v * h
    d *= thick * 0.5
    face([a - d, a + d, b + d, b - d], "edge", u + v)
    if tier:
        face([c - d, c + d, a + d, a - d], "fillet", -v)
        face([c - d, c + d, b + d, b - d], "fillet", -u)


def knee(p, d):
    c = p + Z * 2.847
    seat = 0.009 if d == X else 0.102
    a = c + d * seat - Z * 0.6
    b = c + d * 0.700
    beam(a, b, 0.095, 0.091, "primer", skip="ab")
    wedge(c + d * seat, d, -Z, 0.679 - seat, 0.58, 0.086, "gusset")
    if tier:
        # Short return lip along the lower angle. Additional high-tier bolt heads.
        beam(a - Z * 0.043, b - Z * 0.043, 0.119, 0.014, "edge", skip="ab")
        if tier == 2:
            for k, h in ((0.225, 0.18), (0.62, 0.16), (0.225, 0.59)):
                v = Z.cross(d)
                sign = 1 if v.dot(p) > 0 else -1
                foot = c + d * (seat + k * (0.679 - seat)) - Z * (h * 0.58) + v * 0.043 * sign
                tube(foot, foot + v * 0.026 * sign, 0.019, "iron", 6, caps=(False, True), smooth=False)


def framebay():
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = V((sx * 1.84, sy * 1.84, 0))
            pad(p.x, p.y, 0.32, 0.069, 0.295, 0.024, (4, 6, 6)[tier])
            start = len(kit.attrs)
            section(p + Z * 0.093, p + Z * 3.07, 0.19, 0.213, Y)
            # A less oxidised coat survives inside the sheltered column webs.
            for k in range(start, len(kit.attrs)):
                if kit.attrs[k][0] == kit.mats["web"]:
                    kit.attrs[k] = (kit.mat("post"), False)
            box(p.x, p.y, 3.0825, 0.28, 0.28, 0.025, "primer", Z)
            plate(p, X * sx)
            plate(p, Y * sy)
            for side in (-1, 1):
                wedge(p + Y * (0.102 * side) + Z * 0.093, Y * side, Z, 0.044, 0.107, 0.018, "primer")
            if tier == 2:
                for u in (-1, 1):
                    for v in (-1, 1):
                        a = p + X * u * 0.11741 + Y * v * 0.11741 + Z * 0.094
                        tube(a, a + Z * 0.023, 0.025, "iron", 5, caps=(False, True), smooth=False)
    for sign in (-1, 1):
        y = sign * 1.84
        section((-1.831, y, 2.955), (1.831, y, 2.955), 0.166, 0.23)
        section((y, -1.734, 2.955), (y, 1.734, 2.955), 0.166, 0.23)
        knee(V((-1.84, y, 0)), X)
        knee(V((y, -1.84, 0)), Y)
    for x in (-0.62, 0.62):
        section((x, -1.831, 2.975), (x, 1.831, 2.975), 0.10, 0.16)
        if tier:
            for y in (-1.78, 1.78):
                box(x, y, 2.977, 0.115, 0.094, 0.165, "web", Y, skip="ab")
    # Sheet bottom bears on both joists. Seven folds, an open right-hand
    # run over the full bay depth, and end strips above the supporting webs.
    prof = [(-1.74, 3.055)]
    for j in range(7):
        x = -1.64 + j * 0.32
        prof.extend([(x, 3.055), (x + 0.029, 3.095), (x + 0.107, 3.095), (x + 0.136, 3.055)])
    prof.append((0.62, 3.055))
    for (x, z), (a, b) in zip(prof, prof[1:]):
        mat = "return" if z != b else "ridge" if z > 3.08 else "deck"
        face([(x, -1.764, z), (a, -1.764, b), (a, 1.764, b), (x, 1.764, z)], mat, Z, ax=Y, scale=0.94)
    for y in (-1.764, 1.764):
        for j in range(7):
            face([(x, y, z) for x, z in prof[1 + j * 4 : 5 + j * 4]], "deck", Y * y)


def save(key):
    global tier
    tier = ["058", "058-medium", "058-high"].index(key)
    spec = kit.SPEC["058"]
    cap = [778, 1167, 1556][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("framebay")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    framebay()
    for keyname in ("primer", "post", "web", "fillet", "edge", "joint", "gusset"):
        kit.mesh.materials.get(keyname).node_tree.nodes.get("Principled BSDF").inputs[
            "Specular IOR Level"
        ].default_value = 0.15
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
    ob = bpy.data.objects.new("framebay", mesh)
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
