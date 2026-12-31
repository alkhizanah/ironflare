"""Build the car and bike kit: paired_launcher.py OUTPUT MAVERICK.glb.

Use the downloadable glTF binary of Wilbruh's AGM Maverick, CC BY 4.0.
https://sketchfab.com/3d-models/agm-maverick-f68e897f7f5b45c2860f52313b9598a9
The source stays outside the game. Only the reduced, re-atlased kit is shipped.
"""

import io
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

steel, black, brass, rim, soot, clamp, rail, glass_cap = range(8)


def maverick(path):
    # Sketchfab GLB export, with the fuselage along local +Z. Sample the
    # painted cylinder at its original UV seam before reducing the ring count.
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    if "f68e897f7f5b45c2860f52313b9598a9" not in doc["asset"]["extras"]["source"]:
        raise ValueError("Expected the AGM Maverick GLB cited above")

    def view(index):
        v = doc["bufferViews"][index]
        at = 28 + size + v.get("byteOffset", 0)
        return data[at:at + v["byteLength"]]

    def attribute(mesh, key, width):
        a = doc["accessors"][mesh["attributes"][key]]
        assert a["componentType"] == 5126
        return np.frombuffer(view(a["bufferView"]), "<f4", offset=a.get("byteOffset", 0),
                             count=width * a["count"]).reshape(-1, width)

    def texture(i):
        src = doc["textures"][i]["source"]
        return Image.open(io.BytesIO(view(doc["images"][src]["bufferView"]))).convert("RGB")

    meshes = {m["name"]: m["primitives"][0] for m in doc["meshes"]}
    body = meshes["agm67_agm_maverick_0"]
    pos = attribute(body, "POSITION", 3)
    uv = attribute(body, "TEXCOORD_0", 2)
    r = np.linalg.norm(pos[:, :2], axis=1)
    # Retain the three principal rings. Exclude the cap island at the
    # exhaust and collapse duplicate UVs at the split shoulder normals.
    rings = []
    for z, radius in [(-1.034, 0.1451), (1.034, 0.1451), (1.233, 0.1032)]:
        mask = (abs(pos[:, 2] - z) < 0.001) & (abs(r - radius) < 0.001)
        if z < 0:
            mask &= uv[:, 1] > 0.074
        coords = np.unique(uv[mask], axis=0)
        assert len(coords) == 33
        rings.append(coords[coords[:, 0].argsort()])
    # Supersample before filtering to the shared 512-wide sheet. The
    # angular padding repeats the seam instead of dragging it into the fins.
    y, x = np.mgrid[:768, :2048] / 4 + 0.125
    # Align the longitudinal strakes with the diagonal fins.
    t = (((y - 8) / 176 + 0.875) % 1) * 32
    charts = [np.stack([np.interp(t, np.arange(33), a) for a in ring.T], -1) for ring in rings]
    k = np.clip((x - 6) / 452, 0, 1)[..., None]
    uv = charts[0] * (1 - k) + charts[1] * k
    k = np.clip((x - 458) / 48, 0, 1)[..., None]
    uv = uv * (1 - k) + charts[2] * k

    def sample(i):
        im = texture(i)
        u, v = (uv * im.size).astype(int).transpose(2, 0, 1)
        raw = np.asarray(im)[v, u]
        return np.asarray(Image.fromarray(raw).resize((512, 192), Image.Resampling.LANCZOS), dtype=float)

    paint, orm, normal = [sample(i) for i in range(3)]
    # Swap tangent axes after unwrapping the fuselage lengthwise.
    normal = normal[:, :, [1, 0, 2]]
    normal[:, :, :2] = 255 - normal[:, :, :2]
    paint = np.clip((paint - 210) * 1.15 + [151, 159, 166], 8, 236)
    orm[:, :, 1] = np.clip(orm[:, :, 1] * 0.58 + 45, 76, 175)
    orm[:, :, 2] *= doc["materials"][0]["pbrMetallicRoughness"]["metallicFactor"]
    # Bake the blue optic in the source lens sheet under smoked glass.
    # The original amber iris needs a separate transmission pass.
    glass = texture(3)
    bounds = np.array([0.099, 0.147, 0.453, 0.501]) * np.tile(glass.size, 2)
    optic = glass.crop(tuple(bounds.round().astype(int))).resize((52, 52), Image.Resampling.LANCZOS)
    return paint, orm, normal, optic


def atlas(directory, source):
    # Shared shell and lens chart above the original mounting hardware.
    paint, masks, bump, optic = maverick(source)
    color = Image.new("RGB", (512, 256))
    finish = Image.new("RGB", color.size)
    height = Image.new("L", color.size, 128)
    c, f, h = [ImageDraw.Draw(im) for im in (color, finish, height)]

    def plate(box, paint, rough, metal, level=128, ao=255):
        c.rectangle(box, paint)
        f.rectangle(box, (ao, rough, metal))
        h.rectangle(box, level)

    def screw(x, y):
        c.ellipse((x - 2, y - 2, x + 2, y + 2), "#111822")
        f.ellipse((x - 2, y - 2, x + 2, y + 2), (148, 140, 100))
        h.ellipse((x - 2, y - 2, x + 2, y + 2), 84)
        plate((x - 1, y - 1, x + 1, y + 1), "#979da1", 78, 231, 142)

    color.paste(Image.fromarray(paint.astype(np.uint8)), (0, 0))
    finish.paste(Image.fromarray(masks.astype(np.uint8)), (0, 0))
    # The game rack has a wider open exhaust than the reference. Keep a
    # heat-darkened steel collar and a visible gap behind the first fin.
    for x0, x1, coat, rough, metal, level in (
        (0, 11, "#333943", 109, 210, 115), (12, 15, "#a5a6a3", 77, 230, 147),
        (16, 22, "#49474b", 135, 189, 127), (23, 24, "#262326", 140, 98, 93),
        (480, 484, "#30343e", 98, 202, 109), (485, 491, "#ad8550", 83, 195, 138),
        (492, 511, "#1f2630", 68, 190, 110),
    ):
        plate((x0, 0, x1, 191), coat, rough, metal, level)

    # Dielectric black paint, brushed alloy, anodised rails and plated fasteners.
    for i, spec in enumerate([
        ("#636b74", 86, 213), ("#292e37", 136, 36), ("#be803f", 79, 218),
        ("#92999f", 77, 228), ("#101217", 196, 16), ("#505965", 91, 201),
        ("#414957", 109, 136), ("#757d84", 89, 218),
    ]):
        x = i * 64
        plate((x, 192, x + 63, 255), *spec)
        if i == glass_cap:
            # One opaque optical cap. No transparent draw or extra material.
            color.paste(optic, (x + 6, 198))
            f.rectangle((x, 192, x + 63, 255), (233, 45, 121))
            continue
        if i in (soot, rim):
            # Polar mapping keeps the edge concentric even when both ring
            # endpoints have exactly the same longitudinal coordinate.
            rings = ((23, "#313033", 164, 102, 107), (21, "#111318", 109, 112, 82),
                     (19, "#484347", 132, 151, 113), (17, "#12141a", 177, 65, 85),
                     (11, "#07090c", 207, 9, 62)) if i == soot else (
                        (24, "#a3a7aa", 61, 242, 157), (23, "#585f68", 103, 213, 125),
                        (21, "#94979a", 77, 228, 138), (19, "#414046", 126, 184, 99))
            for r, paint, rough, metal, level in rings:
                box = (x + 32 - r, 224 - r, x + 32 + r, 224 + r)
                c.ellipse(box, paint)
                f.ellipse(box, (max(75, r * 9) if i == soot else 252, rough, metal))
                h.ellipse(box, level)
            continue
        for a, b, material in [(6, 57, ("#87919a", 78, 218, 143)),
                               (8, 55, ("#181d25", 146, 85, 98, 147)), (10, 53, spec)]:
            plate((x + a, 192 + a, x + b, 192 + b), *material)
        if i in (clamp, rail, black):
            for row in range(215, 235, 5):
                plate((x + 16, row, x + 47, row + 1), "#1b222b", 137, 89, 106, 184)
        for a in (13, 50):
            for b in (205, 242):
                screw(x + a, b)

    # Subtle grain in the coating and brushed bands. Keep the normal sheet
    # smooth between seams so highlights move continuously on curved faces.
    rng = np.random.default_rng(22)
    base = np.asarray(color, dtype=np.float32)
    orm = np.asarray(finish).copy()
    grain = rng.normal(0, 1.2, (256, 512)) + rng.normal(0, 0.9, (256, 1))
    orm[:, :, 1] = np.clip(orm[:, :, 1] + np.rint(grain / 2) * 3, 0, 255)
    dy, dx = np.gradient(np.asarray(height, dtype=np.float32))
    normal = np.dstack((-dx, -dy, np.full_like(dx, 94)))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    normal = 127.5 + normal * 127.5
    normal[:192, 25:480] = bump[:, 25:480]
    Image.fromarray(np.rint(normal).astype(np.uint8)).save(directory / "relief.png")
    Image.fromarray(orm).save(directory / "finish.png")
    buf = io.BytesIO()
    Image.fromarray(np.clip(base + grain[:, :, None], 0, 255).astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


def unit(v):
    return v / np.linalg.norm(v)


def write(path, doc, binary):
    doc["buffers"] = [{"byteLength": len(binary)}]
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    binary += bytes(-len(binary) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(binary), len(meta), b"JSON")
        + meta
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


class Mesh:
    def __init__(self):
        self.vertices, self.faces = [], []

    def face(self, pts, color, normals=None, uv=None):
        if normals is None:
            normal = unit(np.cross(pts[1] - pts[0], pts[2] - pts[0]))
            normals = [normal] * len(pts)
        if uv is None:
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)][: len(pts)]
        start = len(self.vertices)
        for pt, n, (u, v) in zip(pts, normals, uv, strict=True):
            if color is None:
                px = (6 + 500 * u, 8 + 176 * v)
            else:
                px = (64 * color + 5 + 54 * u, 197 + 54 * v)
            self.vertices.append((*pt, *n, px[0] / 512, px[1] / 256))
        for i in range(2, len(pts)):
            self.faces.append((start, start + i - 1, start + i))

    def beam(self, a, b, width, depth, color, sides=4, cap=False):
        a, b = np.array(a), np.array(b)
        axis = unit(b - a)
        ref = (0, 0, 1) if abs(axis[2]) < 0.95 else (0, 1, 0)
        x = unit(np.cross(axis, ref))
        y = np.cross(axis, x)
        scale = 0.5 / math.cos(math.pi / sides)
        points = [
            scale * (x * width * math.cos(t) + y * depth * math.sin(t))
            for t in [(i + 0.5) * math.tau / sides for i in range(sides)]
        ]
        for i, p in enumerate(points):
            q = points[(i + 1) % sides]
            self.face([a + p, a + q, b + q, b + p], color)
        if cap:
            for center, sign in ((a, -1), (b, 1)):
                ring = [center + p for p in points[::sign]]
                self.face(
                    ring,
                    color,
                    uv=[
                        (0.5 + 0.42 * math.cos(i * math.tau / sides), 0.5 + 0.42 * math.sin(i * math.tau / sides))
                        for i in range(sides)
                    ],
                )

    def profile(self, x, y, rings, sides):
        # (z, radius, finish, axial UV, normal slope). Smooth the shoulder
        # into the body, but keep the nozzle lip and glass as sharp seams.
        for first, last in zip(rings, rings[1:]):
            z, radius, _, _, _ = first
            end, r, color, _, _ = last
            for i in range(sides):
                pts, ns, uv = [], [], []
                for corner, (k, ring) in enumerate(((i, first), (i + 1, first), (i + 1, last), (i, last))):
                    d, rad, _, u, slope = ring
                    if (not radius and corner == 1) or (not r and corner == 3):
                        continue
                    t = k * math.tau / sides
                    a, b = math.cos(t), math.sin(t)
                    pts.append(np.array((x + rad * a, y + rad * b, d)))
                    if color is None:
                        ns.append(unit(np.array((a, b, slope))))
                        uv.append((u, k / sides))
                    else:
                        if color == glass_cap:
                            ns.append(unit(np.array((a, b, 0.85))) if rad else (0, 0, 1))
                        else:
                            ns.append(unit(np.array((a * (end - z), b * (end - z), radius - r))))
                        scale = 0.46 * rad / max(radius, r)
                        uv.append((0.5 + a * scale, 0.5 + b * scale))
                self.face(pts, color, ns, uv)

    def export(self, path, skin=None):
        verts, idx = np.unique(np.array(self.vertices, dtype="<f4"), axis=0, return_inverse=True)
        idx = idx.ravel()[np.array(self.faces)].astype("<u2").ravel()
        arrays = [verts[:, :3], verts[:, 3:6], verts[:, 6:], idx]
        buf = bytearray()
        views, accessors = [], []
        for a, kind in zip(arrays, ["VEC3", "VEC3", "VEC2", "SCALAR"]):
            accessors.append(
                dict(bufferView=len(views), componentType=5123 if kind == "SCALAR" else 5126, count=len(a), type=kind)
            )
            views.append(dict(buffer=0, byteOffset=len(buf), byteLength=a.nbytes))
            buf.extend(a.tobytes())
            buf.extend(bytes(-len(buf) % 4))
        accessors[0].update(min=arrays[0].min(axis=0).tolist(), max=arrays[0].max(axis=0).tolist())
        pbr = dict(roughnessFactor=0.39 if path.stem == "pair" else 0.48, metallicFactor=0.49)
        doc = dict(
            asset={"version": "2.0"},
            scene=0,
            scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0, name=path.stem)],
            meshes=[
                dict(primitives=[dict(material=0, indices=3, attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2))])
            ],
            materials=[dict(pbrMetallicRoughness=pbr)],
            accessors=accessors,
            bufferViews=views,
        )
        if skin:
            doc.update(images=[dict(bufferView=len(views), mimeType="image/png")], textures=[dict(source=0)])
            pbr.update(baseColorTexture=dict(index=0))
            views.append(dict(buffer=0, byteOffset=len(buf), byteLength=len(skin)))
            buf.extend(skin)
        write(path, doc, buf)


def rocket(m, x, y, bike=False, low=False):
    tail, tip = (-0.596, 0.66) if bike else (-0.47, 0.505)
    radius = 0.078 if bike else 0.074
    length = tip - tail
    shoulder = tail + length * 0.865
    if low:
        m.profile(x, y, [(tail, 0, soot, 0, 0), (tail, radius, soot, 0, 0),
                         (shoulder, radius, None, 0.904, 0), (tip, 0, None, 1, 0.8)], 4 if bike else 7)
        return
    count = len(m.faces)
    m.profile(x, y, [
        (tail + 0.045, 0, soot, 0, 0),
        (tail, radius * 0.67, soot, 0, 0),
        (tail, radius, rim, 0, 0),
        (shoulder, radius, None, 0.904, 0.035),
        (tip - length * 0.022, radius * 0.73, None, 1, 0.43),
        (tip, 0, glass_cap, 1, 0),
    ], 8 if bike else 12)
    # The two sets of swept fins fit diagonally between adjacent rounds.
    # Draw both faces so the back remains visible with normal culling.
    for i in range(4):
        angle = (i + 0.5) * math.pi / 2
        dx, dy = math.cos(angle), math.sin(angle)
        reach = 0.122 if bike else 0.116
        for outline in (
            ((0.043, radius * 0.96), (0.055, reach), (0.117, reach), (0.133, radius * 0.96)),
            ((0.147, radius * 0.96), (0.149, reach), (0.675, radius * 0.96)),
        ):
            pts = [np.array([x + dx * r, y + dy * r, tail + length * z]) for z, r in outline]
            m.face(pts, steel)
            m.face(pts[::-1], steel)
    assert len(m.faces) - count <= (184 if bike else 120)


# Local +Z points down the rail. These pivots match src/client/rails.zig.
def attach(dst, src, at=(0, 0, 0), angle=0):
    c, s = math.cos(angle), math.sin(angle)
    rotate = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    start = len(dst.vertices)
    for v in src.vertices:
        dst.vertices.append((*(rotate @ v[:3] + at), *(rotate @ v[3:6]), *v[6:]))
    dst.faces.extend(tuple(start + i for i in f) for f in src.faces)


def rails(directory, source):
    # The two independent shoes leave the entire rear window clear.
    seat, bridge, post, head, roll, pair, dart = [Mesh() for _ in range(7)]
    for x in (-0.69, 0.69):
        seat.beam((x, -0.024, -0.33), (x, -0.024, 0.28), 0.28, 0.115, black, 8, True)
        seat.beam((x, 0.019, -0.215), (x, 0.019, 0.188), 0.225, 0.044, steel, cap=True)
    # A fixed trunnion and two braces anchor each rack to the axle shoe.
    post.beam((0, 0, 0), (0, 1, 0), 0.136, 0.158, steel, 6)
    post.beam((0, 0, 0), (0, 0.56, 0), 0.185, 0.228, black, cap=True)
    for sign in (-1, 1):
        post.beam((0, 0, sign * 0.24), (0, 0.81, sign * 0.058), 0.087, 0.044, rail)
    bridge.beam((-0.78, -0.033, 0), (0.78, -0.033, 0), 0.098, 0.215, black, 6, True)
    head.beam((0, -0.105, 0), (0, 0, 0), 0.161, 0.183, black, 6, True)
    rocket(dart, 0, 0)
    small = Mesh()
    rocket(small, 0, 0, low=True)
    for side in (-1, 1):
        y = side * 0.095
        roll.beam((-0.158, y, -0.147), (0.158, y, -0.147), 0.028, 0.104, clamp, cap=True)
        roll.beam((-0.116, y * 1.16, -0.147), (0.116, y * 1.16, -0.147), 0.006, 0.038, brass)
        attach(pair, dart, (side * 0.095, 0, 0))
    roll.beam((0, -0.096, -0.147), (0, 0.096, -0.147), 0.013, 0.10, black)
    roll.beam((0, 0, -0.15), (0, 0, 0.18), 0.012, 0.012, steel)
    attach(pair, roll)
    for sign, suffix in ((-1, "left"), (1, "right")):
        loaded, far, bracket = Mesh(), Mesh(), Mesh()
        attach(loaded, head)
        a = -0.275 * sign
        for x, y, z in ((-0.17, 0.085, -0.078), (0.17, -0.085, 0.078)):
            center = (sign * x, y, z)
            attach(loaded, pair, center, a)
            bracket.beam((0, -0.045, 0), center, 0.04, 0.045, black)
            for dx in (-0.095, 0.095):
                attach(far, small, (center[0] + dx * math.cos(a), y + dx * math.sin(a), z), a)
        attach(loaded, bracket)
        attach(far, bracket)
        attach(bracket, head)
        for key, part in (("loaded", loaded), ("far", far), ("bracket", bracket)):
            part.export(directory / f"{key}_{suffix}.glb")
    for key, obj in (("seat", seat), ("yoke", bridge), ("foot", post), ("head", head),
                     ("rail_roll", roll), ("rail_pair", pair), ("rail_round", dart)):
        obj.export(directory / (key + ".glb"), atlas(directory, source) if obj is head else None)
    near = len(seat.faces) + len(bridge.faces) + 2 * (len(loaded.faces) + len(post.faces))
    distant = len(bridge.faces) + 2 * (len(far.faces) + len(post.faces))
    print("staggered rails", near, "far", distant)
    assert near <= 1436 and distant <= 356


def saddle(arm, rack, low):
    arm.beam((-0.382, -0.018, 0), (0.382, -0.018, 0), 0.056, 0.076, black, 6, True)
    for s in (-1, 1):
        x = s * 0.48
        if not low:
            arm.beam((s * 0.115, -0.138, 0), (s * 0.332, -0.024, 0), 0.035, 0.05, steel)
            arm.beam((s * 0.12, -0.04, -0.144), (s * 0.12, -0.04, 0.148), 0.051, 0.08, rail, cap=True)
        rack.beam((x, -0.066, -0.338), (x, -0.066, 0.312), 0.085, 0.023, black, cap=True)
        rack.beam((s * 0.35, -0.025, 0), (x, -0.066, 0), 0.084, 0.037, steel)
        if low:
            rocket(rack, x, 0.025, bike=True, low=True)
            rocket(rack, x, 0.235, bike=True, low=True)
            continue
        arm.beam((s * 0.27, -0.045, 0), (s * 0.365, -0.045, 0), 0.083, 0.083, brass, 4, True)
        for z in (-0.172, 0.178):
            rack.beam((s * 0.347, -0.022, 0), (x, -0.061, z), 0.032, 0.032, rail)
            rack.beam((s * 0.382, -0.065, z), (s * 0.538, -0.065, z), 0.051, 0.035, steel, cap=True)
            rack.beam((s * 0.382, -0.07, z), (s * 0.382, 0.256, z), 0.029, 0.036, black, cap=True)
            rack.beam((s * 0.382, 0.13, z), (s * 0.526, 0.13, z), 0.036, 0.03, brass, 4)


def bike_rack(directory):
    directory.mkdir(parents=True, exist_ok=True)
    arm, rack, tube = Mesh(), Mesh(), Mesh()
    saddle(arm, rack, False)
    saddle(tube, tube, True)
    pair = Mesh()
    single = Mesh()
    rocket(single, 0, 0, bike=True)
    single.export(directory / "round.glb")
    for x in (-0.48, 0.48):
        rocket(pair, x, 0, bike=True)
    print("bike", len(arm.faces) + len(rack.faces) + 2 * len(pair.faces), "far", len(tube.faces))
    assert len(arm.faces) + len(rack.faces) + 2 * len(pair.faces) <= 636 and len(tube.faces) <= 148
    for key, obj in (("arm", arm), ("single", rack), ("tube", tube), ("pair", pair)):
        obj.export(directory / (key + ".glb"))


def build(directory, source):
    bike_rack(directory)
    rails(directory, source)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
