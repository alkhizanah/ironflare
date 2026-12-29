"""Rebuild Atlas 023's open fire tower in metres. Run with
blender -b -t 2 --factory-startup --python-exit-code 1 -P forest_lookout.py -- OUT
OUT receives both LODs and matching AO. Pass --preview after OUT to render the
prior mesh, isolated replacement, close-up and reverse side and save a .blend.
Pass --mif ADDONS_DIR to create both replacement objects and UVs through MifBlender.
Use --refit for the second, measured Atlas 023 joinery and material pass.
The model uses the existing forest_camp atlas. No reference images are loaded.
"""

import bpy
import json
import math
from pathlib import Path
import random
import struct
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = Path(sys.argv[sys.argv.index("--") + 1])
OUT.mkdir(exist_ok=True, parents=True)
# The platform soffit, parapet and eave sit at 64%, 74% and 86% of the
# silhouette in the source photograph. Preserve existing foot and pivot axes.
REFIT = "--refit" in sys.argv
BAYS = (1.52, 5.24, 8.42) if REFIT else (1.16, 4.79, 8.42)
RAIL, EAVE, RIDGE = 10.21, 11.94, 13.748
SIGNS = (-1, 1)
Y = Vector((0, 1, 0))
BOARDS = (201, 216, 232, 246)  # centre rows of the four silvered boards


def radius(y):
    return 2.75 - 1.2 * y / 8.7


def side(i, x, y, depth):
    return Vector(((x, y, depth), (depth, y, -x), (-x, y, -depth), (-depth, y, x))[i])


class Frame:
    def __init__(self, distant):
        self.far = distant
        self.vertices, self.normals, self.uv, self.colors, self.indices = (
            [],
            [],
            [],
            [],
            [],
        )
        self.rng = random.Random(117)

    def face(self, pts, uv, color):
        a, b, c = pts[:3]
        n = (b - a).cross(c - a).normalized()
        assert n.length > 0.99
        start = len(self.vertices)
        for p, tc in zip(pts, uv, strict=True):
            self.vertices.append(tuple(p))
            self.uv.append((tc[0] / 1024, tc[1] / 512))
            self.colors.append(tuple(min(255, round(v)) for v in color) + (255,))
            self.normals.append(tuple(n))
        for i in range(1, len(pts) - 1):
            self.indices.append((start, start + i, start + i + 1))

    def beam(
        self,
        a,
        b,
        w,
        d=None,
        *,
        tone=1.0,
        bevel=0.0,
        caps=False,
        stone=False,
        axis=None,
    ):
        # Cross section follows the raked posts, with flat faces and narrow
        # chamfers. Each long face runs along one board, never across a seam.
        a, b = Vector(a), Vector(b)
        t = (b - a).normalized()
        if axis is None:
            axis = (0, 0, -1) if abs(t.y) > 0.96 else (0, 1, 0)
        u = Vector(axis).cross(t).normalized()
        v = t.cross(u)
        half, deep = w / 2, (d or w) / 2
        r = 0.0 if self.far else bevel
        section = [(-half, -deep), (half, -deep), (half, deep), (-half, deep)]
        if r:
            section = [
                (-half + r, -deep),
                (half - r, -deep),
                (half, -deep + r),
                (half, deep - r),
                (half - r, deep),
                (-half + r, deep),
                (-half, deep - r),
                (-half, -deep + r),
            ]
        ring = [u * x + v * y for x, y in section]
        value = tone * self.rng.uniform(0.94, 1.05)
        tint = (255, 252, 244) if stone else (255, 241, 220)
        if REFIT:
            if stone:
                tint = (225, 229, 239)
            elif w >= 0.36:
                tint = (242, 233, 221)
            elif max(a.y, b.y) < 8.6 or min(a.y, b.y) > 10.55:
                tint = (200, 192, 185)
            elif min(a.y, b.y) < 8.8:
                tint = (219, 208, 190)
        color = [x * value for x in tint]
        length = min(240, (b - a).length * 106)
        for j, s in enumerate(ring):
            end = ring[(j + 1) % len(ring)]
            if stone:
                u0, u1, v0, v1 = (89, 120, 393, 431) if REFIT else (399, 488, 135, 206)
            else:
                u0 = self.rng.uniform(7, 249 - length)
                u1 = u0 + length
                # The splits in rows 1 and 3 belong on boards, not every
                # slender baluster or short joist end.
                clean = REFIT and (w < 0.13 or (b - a).length < 1.5)
                center = self.rng.choice((216, 246) if clean else BOARDS)
                v0, v1 = center - 5, center + 5
            if REFIT and stone:
                # Put the lighter area of the swatch on the exposed footing.
                u0, u1 = u1, u0
            self.face(
                (a + s, a + end, b + end, b + s),
                ((u0, v0), (u0, v1), (u1, v1), (u1, v0)),
                color,
            )
        if caps:
            for p, order in [(a, ring[::-1]), (b, ring)]:
                cx, cy = (447, 189) if stone else (444, 448)
                if REFIT and stone:
                    cx, cy = 105, 412
                patch = (14 if REFIT else 47) if stone else 19
                self.face(
                    [p + s for s in order],
                    [
                        (
                            cx + patch * s.dot(u) / half,
                            cy + patch * s.dot(v) / deep,
                        )
                        for s in order
                    ],
                    [k * (1.03 if stone else 0.88) for k in color],
                )

    def build(self):
        beam = self.beam
        for x in SIGNS:
            for z in SIGNS:
                base = Vector((2.75 * x, 0, 2.75 * z))
                beam(
                    base - Y,
                    base + (0.55 if REFIT else 0.39) * Y,
                    0.70,
                    stone=True,
                    bevel=0.045,
                    caps=True,
                )
                beam(
                    base + 0.32 * Y,
                    Vector((1.55 * x, 8.73, 1.55 * z)),
                    0.413,
                    bevel=0.023,
                )
                beam(
                    (1.78 * x, 8.90, 1.78 * z),
                    (1.78 * x, 11.77, 1.78 * z),
                    0.239,
                    bevel=0.016,
                    tone=0.86,
                )
        for i in range(4):

            def at(x, y, z):
                return side(i, x, y, z)

            for y in BAYS:
                h = radius(y)
                beam(at(-h, y, h), at(h, y, h), 0.25, 0.248)
                if REFIT and not self.far and y != BAYS[-1]:
                    # The reference shows a lighter face board over the girders.
                    beam(
                        at(-h - 0.164, y, h + 0.169),
                        at(h + 0.164, y, h + 0.169),
                        0.088,
                        0.236,
                        caps=True,
                        tone=1.12,
                    )
            for low, high in zip(BAYS, BAYS[1:]):
                # Stagger in depth by a board thickness so crossed timbers
                # meet without coplanar faces. Each end seats in the post.
                for k in SIGNS:

                    def seat(sign, y):
                        return at(sign * (radius(y) - 0.085), y, radius(y) + k * 0.068)

                    beam(
                        seat(k, low + 0.09),
                        seat(-k, high - 0.09),
                        0.131,
                        0.223,
                        tone=0.98,
                    )
            beam(
                at(-2.61, 8.68, 1.71),
                at(2.61, 8.68, 1.71),
                0.21,
                0.25,
                tone=0.78,
                caps=True,
            )
            beam(
                at(-2.64, 8.81, 2.58),
                at(2.64, 8.81, 2.58),
                0.137,
                0.238,
                tone=0.94,
                caps=REFIT and not self.far,
            )
            beam(
                at(-1.97, 11.67, 1.78),
                at(1.97, 11.67, 1.78),
                0.237,
                0.23,
                tone=0.85,
                caps=True,
            )
            # One opening above the ladder. Four main corner stanchions.
            beam(at(-2.52, 8.84, 2.52), at(-2.52, RAIL, 2.52), 0.177, bevel=0.012)
            intervals = [(-2.52, 2.52)] if i != 2 else [(-2.52, -0.526), (0.526, 2.52)]
            for left, right in intervals:
                for y, width, height in [(9.066, 0.123, 0.125), (RAIL, 0.197, 0.131)]:
                    beam(
                        at(left - 0.045, y, 2.52),
                        at(right + 0.045, y, 2.52),
                        width,
                        height,
                        caps=i == 2,
                    )
                count = round((right - left) / (0.438 if self.far else 0.274))
                for j in range(1, count):
                    x = left + (right - left) * j / count
                    if REFIT and not self.far and abs(abs(x) - 1.4) < 0.121:
                        continue  # replaced by a full post below
                    beam(
                        at(x, 9.119, 2.52),
                        at(x, 10.17, 2.52),
                        0.113 if self.far else 0.096,
                        0.089,
                    )
            if REFIT and not self.far:
                # Additional rail posts and a rim joist below the platform.
                for x in (-1.4, 1.4):
                    beam(at(x, 8.835, 2.537), at(x, 10.168, 2.537), 0.137, 0.139)
                beam(
                    at(-2.656, 8.585, 2.55),
                    at(2.656, 8.585, 2.55),
                    0.119,
                    0.111,
                    caps=True,
                    tone=0.90,
                )
                # The through-braces disappear in shadow, below the wall plate.
                for k in SIGNS:
                    beam(
                        at(1.78 * k, 10.87, 1.78),
                        at(0.91 * k, 11.655, 1.78),
                        0.141,
                        0.157,
                        tone=0.84,
                    )
            # Shingle courses run parallel to the eaves on all four pitches.
            a, b = at(-3.010, EAVE, 3.010), at(3.010, EAVE, 3.010)
            peak = Vector((0, RIDGE, 0))
            self.face(
                [a, b, peak], [(521, 151), (1015, 151), (768, 5)], (144, 172, 205)
            )
            self.face(
                [b - Y * 0.102, a - Y * 0.102, peak - Y * 0.102],
                [(5, 253), (246, 253), (121, 196)],
                (140, 144, 151),
            )
            beam(a - Y * 0.051, b - Y * 0.051, 0.135, 0.165, tone=0.85, caps=True)
            beam(a, peak, 0.162, 0.125, tone=0.92, caps=True)
            beam(a - 0.19 * Y, peak - 0.19 * Y, 0.171, 0.202, tone=0.82)
            if not self.far:
                # Carry the floor beyond the perimeter support at each bay.
                for x in (-1.2, -0.6, 0.0, 0.6, 1.2):
                    beam(
                        at(x, 8.706, 1.68),
                        at(x, 8.706, 2.70),
                        0.113,
                        0.154,
                        caps=True,
                        tone=0.90,
                    )
            for x in (-1.78, 1.78):
                beam(
                    at(x, 11.685, 1.68),
                    at(x, 11.835, 3.073),
                    0.131,
                    0.125,
                    caps=not self.far,
                    tone=0.87,
                )
            # Under-eave corner corbels support the wall plate on Low too.
            for k in SIGNS:
                beam(
                    at(k * 1.78, 11.10, 1.78),
                    at(k * 1.78, 11.72, 2.34),
                    0.124,
                    0.13,
                    tone=0.92,
                    caps=False,
                )
        # Actual treads between inclined stiles, well clear of both X bays.
        for k in SIGNS:
            beam(
                (k * 0.522 + (0.61 if REFIT else 0), 0.01, -3.29),
                (k * 0.522, 10.26, -2.469),
                0.122,
                0.14,
                bevel=0.009,
                caps=True,
            )
        for j in range(22):
            y = 0.29 + 0.402 * j
            z = -3.29 + y * 0.08
            offset = 0.61 * (10.26 - y) / 10.25 if REFIT else 0.0
            beam(
                (offset - 0.519, y, z), (offset + 0.519, y, z), 0.177, 0.088, tone=0.93
            )
        for k in SIGNS:
            beam(
                (k * 2.515, 8.55, -2.62),
                (k * 2.515, 8.55, 2.62),
                0.142,
                0.192,
                tone=0.8,
                caps=True,
            )
        # Deck boards, aligned with the stair entry. Leave their tiny edge
        # gaps in the texture for the distant model.
        count = 3 if self.far else 16
        for i in range(count):
            z = (i + 0.5) * 5.12 / count - 2.56
            beam(
                (-2.56, 8.888, z),
                (2.56, 8.888, z),
                5.12 / count - 0.003,
                0.108,
                tone=0.91,
            )
        print(
            "frame",
            self.far,
            len(self.indices),
            "triangles",
            len(self.vertices),
            "vertices",
            flush=True,
        )

    def bake(self):
        tree = BVHTree.FromPolygons(self.vertices, self.indices, all_triangles=True)
        values = bytearray([2])
        for vertex, normal in zip(self.vertices, self.normals):
            p, n = Vector(vertex), Vector(normal)
            a = n.orthogonal().normalized()
            b = n.cross(a)
            occ = 0
            for i in range(32):
                t = i * 2.399963
                r = math.sqrt((i + 0.5) / 32)
                direction = n * math.sqrt(1 - r * r) + r * (
                    math.cos(t) * a + math.sin(t) * b
                )
                dist = tree.ray_cast(p + 0.017 * n, direction, 1.25)[3]
                if dist is not None and dist > 0.026:
                    occ += 1 - dist / 1.25
            values.append(
                (15 - round(occ * 0.29)) << 4 | round(max(0, 1 - p.y / 0.62) * 9)
                if p.y >= 0
                else 0xB9
            )
        self.visibility = values

    def write(self, path):
        data = bytearray()
        views, acc = [], []

        def add(array, kind, layout, dtype, normalized=False):
            raw = np.asarray(array, dtype=dtype).tobytes()
            acc.append(
                dict(
                    bufferView=len(views),
                    componentType=kind,
                    type=layout,
                    count=len(array),
                )
            )
            if normalized:
                acc[-1]["normalized"] = True
            views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(raw)))
            data.extend(raw)
            data.extend(b"\0" * (-len(data) % 4))

        add(self.vertices, 5126, "VEC3", "<f4")
        acc[0].update(
            min=np.min(self.vertices, axis=0).tolist(),
            max=np.max(self.vertices, axis=0).tolist(),
        )
        add(self.normals, 5126, "VEC3", "<f4")
        add(np.rint(np.array(self.uv) * 65535), 5123, "VEC2", "<u2", True)
        add(self.colors, 5121, "VEC4", "u1", True)
        add(np.ravel(self.indices), 5123, "SCALAR", "<u2")
        prim = dict(
            attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2, COLOR_0=3),
            indices=4,
            material=0,
        )
        doc = dict(
            asset=dict(version="2.0"),
            scene=0,
            scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0)],
            meshes=[dict(primitives=[prim])],
            materials=[
                dict(
                    name="kit",
                    pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=1),
                )
            ],
            buffers=[dict(byteLength=len(data))],
            bufferViews=views,
            accessors=acc,
        )
        header = json.dumps(doc, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        payload = (
            struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(data))
            + struct.pack("<I4s", len(header), b"JSON")
            + header
        )
        payload += struct.pack("<I4s", len(data), b"BIN\0") + data
        path.write_bytes(payload)
        path.with_suffix(".ao").write_bytes(self.visibility)


def preview(out):
    source = Path(__file__).resolve().parents[3] / "src/client/assets"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 12
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 3
    s.render.resolution_percentage = 100
    s.render.resolution_x = 660
    s.render.resolution_y = 900
    s.render.image_settings.file_format = "PNG"
    s.render.film_transparent = False
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("Daylight")
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.44, 0.535, 0.62, 1)
    bg.inputs[1].default_value = 0.73
    sun = bpy.data.lights.new("Day", "SUN")
    sun.energy = 3.65
    sun.angle = 0.14
    sun.color = (1, 0.946, 0.871)
    obj = bpy.data.objects.new("Sun", sun)
    s.collection.objects.link(obj)
    obj.rotation_euler = (
        Vector((0.69, -0.59, -0.87)).to_track_quat("-Z", "Y").to_euler()
    )
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Study"))
    s.collection.objects.link(cam)
    s.camera = cam
    mat = bpy.data.materials.new("Silvered timber and cedar shake")
    mat.use_nodes = True
    ns = mat.node_tree.nodes
    links = mat.node_tree.links
    tex = ns.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(source / "textures/forest_camp.jpg"))
    tex.image.pack()
    mix = ns.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    attr = ns.new("ShaderNodeVertexColor")
    attr.layer_name = "Timber"
    links.new(tex.outputs["Color"], mix.inputs[1])
    links.new(attr.outputs["Color"], mix.inputs[2])
    shader = ns.get("Principled BSDF")
    links.new(mix.outputs[0], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = 0.84

    def load(path, name):
        raw = path.read_bytes()
        n = struct.unpack_from("<I", raw, 12)[0]
        d = json.loads(raw[20 : 20 + n])

        def get(index):
            ac = d["accessors"][index]
            view = d["bufferViews"][ac["bufferView"]]
            return np.frombuffer(
                raw,
                offset=28 + n + view.get("byteOffset", 0),
                dtype={5123: "<u2", 5126: "f4", 5121: "u1"}[ac["componentType"]],
                count=view["byteLength"]
                // {5123: 2, 5126: 4, 5121: 1}[ac["componentType"]],
            ).reshape(ac["count"], -1)

        pos, normal, uv, col, idx = map(get, range(5))
        uv = uv / 65535
        uv[:, 1] = 1 - uv[:, 1]
        verts = [(float(x), float(-z), float(y)) for x, y, z in pos]
        triangles = idx.reshape(-1, 3)
        corners = uv[triangles].astype("f")
        if "--mif" in sys.argv and name != "Prior tower":
            from MifBlender.ops_create import op_create_mesh

            result = op_create_mesh(
                dict(
                    name=name,
                    vertices=verts,
                    faces=triangles.tolist(),
                    uvs={"Atlas": corners.tolist()},
                    smooth=False,
                )
            )
            obj = bpy.data.objects[result["name"]]
            mesh = obj.data
            assert len(mesh.polygons) == len(triangles)
            assert not result.get("zeroAreaFaces"), result
            loaded = np.empty(corners.size, dtype="f")
            mesh.uv_layers["Atlas"].data.foreach_get("uv", loaded)
            assert np.array_equal(loaded.reshape(corners.shape), corners)
            print(
                "MifBlender create_mesh",
                name,
                len(mesh.vertices),
                len(mesh.polygons),
                flush=True,
            )
        else:
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts, [], triangles.tolist())
            mesh.update()
            data = mesh.uv_layers.new(name="Atlas")
            data.data.foreach_set("uv", corners.ravel())
            obj = bpy.data.objects.new(name, mesh)
            s.collection.objects.link(obj)
        if name != "Prior tower":
            assert not mesh.validate(verbose=True)
        co = mesh.color_attributes.new(
            name="Timber", type="FLOAT_COLOR", domain="POINT"
        )
        co.data.foreach_set("color", np.float32((col / 255) ** 2.2).ravel())
        obj.data.materials.append(mat)
        obj.hide_render = True
        obj.hide_viewport = True
        return obj

    bpy.ops.mesh.primitive_plane_add(size=240, location=(0, 0, 0))
    plane = bpy.context.object
    base = bpy.data.materials.new("Neutral ground")
    base.diffuse_color = (0.29, 0.275, 0.255, 1)
    plane.data.materials.append(base)
    orig = load(source / "props/forest/lookout.glb", "Prior tower")
    new = load(out / "lookout.glb", "Open fire tower")
    far = load(out / "lookout.lod1.glb", "Distant tower")

    def view(o, name, az=-1.15, h=1.55, dist=37, mid=6.80, lens=82):
        o.hide_render = False
        o.hide_viewport = False
        cam.location = (dist * math.sin(az), dist * math.cos(az), h)
        cam.rotation_euler = (
            (Vector((0, 0, mid)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        )
        cam.data.lens = lens
        s.render.filepath = str(out / (name + ".png"))
        bpy.ops.render.render(write_still=True)
        o.hide_render = True
        o.hide_viewport = True

    view(orig, "before")
    view(new, "rebuild")
    front_pose = cam.matrix_world.copy()
    view(new, "detail", -1.16, 8, 12, 10.32, 51)
    view(new, "rear", 3.86, 14.7, 27, 6.9, 55)
    view(far, "far")
    new.hide_render = False
    new.hide_viewport = False
    cam.matrix_world = front_pose
    cam.data.lens = 82
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "lookout.blend"))


if __name__ == "__main__":
    for far in (False, True):
        frame = Frame(far)
        frame.build()
        positions = np.array(frame.vertices)
        print("Bounds", positions.min(axis=0), positions.max(axis=0))
        assert (positions.min(axis=0) >= [-3.10001, -1.0, -3.38]).all()
        assert (positions.max(axis=0) <= [3.10001, 13.807, 3.10001]).all()
        assert len(frame.indices) <= (1466 if far else 2588)
        frame.bake()
        frame.write(OUT / ("lookout.lod1.glb" if far else "lookout.glb"))
    if "--mif" in sys.argv:
        sys.path.insert(0, sys.argv[sys.argv.index("--mif") + 1])
    if "--preview" in sys.argv:
        preview(OUT)
