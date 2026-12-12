"""Blender recipe. ATLAS points to atlas.py output. OUT selects the GLB directory."""

import math
import os
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent.parent / "kit"))
import dfkit as kit
import bpy

out = Path(
    os.environ.get("OUT", here.parents[3] / "src/client/assets/props/night_market")
)
atlas = Path(os.environ["ATLAS"])
panel = (2, 2, 254, 254)
windows = (258, 2, 510, 254)
front_inset = (3, 259, 321, 395)
side_inset = (329, 259, 508, 395)
floor = (3, 404, 251, 509)
dark, steel, rim, neon, accent, warm, silver, void = [
    (261 + 32 * i, 409, 281 + 32 * i, 501) for i in range(8)
]


class Part:
    def __init__(self):
        self.v = []
        self.faces = []
        self.uv = []

    def quad(self, points, tile):
        start = len(self.v)
        self.v.extend(points)
        self.faces.append(tuple(range(start, start + 4)))
        l, t, r, b = tile
        self.uv.extend(
            [
                (l / 512, 1 - b / 512),
                (r / 512, 1 - b / 512),
                (r / 512, 1 - t / 512),
                (l / 512, 1 - t / 512),
            ]
        )

    def box(self, x, y, z, w, d, h, wall, top=None):
        a, b = x - w / 2, x + w / 2
        c, e = y - d / 2, y + d / 2
        f = z + h
        q = self.quad
        q([(a, c, z), (b, c, z), (b, c, f), (a, c, f)], wall)
        q([(b, c, z), (b, e, z), (b, e, f), (b, c, f)], wall)
        q([(b, e, z), (a, e, z), (a, e, f), (b, e, f)], wall)
        q([(a, e, z), (a, c, z), (a, c, f), (a, e, f)], wall)
        q([(a, c, f), (b, c, f), (b, e, f), (a, e, f)], top or wall)
        q([(a, e, z), (b, e, z), (b, c, z), (a, c, z)], dark)

    def export(self, name, texture, colors=None):
        kit.reset()
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.faces)
        mesh.update()
        uv = mesh.uv_layers.new(name="Atlas")
        for loop, coord in zip(uv.data, self.uv):
            loop.uv = coord
        if colors is not None:
            tint = mesh.color_attributes.new("BakedLight", "FLOAT_COLOR", "POINT")
            for item, rgba in zip(tint.data, colors):
                item.color = rgba
            mesh.color_attributes.active_color = tint
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(ob)
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(atlas / (texture + ".jpg")))
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.8
        mesh.materials.append(mat)
        kit.export(ob, str(out / (name + ".glb")))
        print("BUILT", name, len(self.faces) * 2, "triangles")


def tower(name, width, depth, height, levels):
    m = Part()
    # Stepped podiums give the street an inhabited edge beneath the upper apartments.
    m.box(0, 0, 0, width, depth, 4.6, panel)
    for x in (-width * 0.32, 0, width * 0.32):
        m.box(x, -depth / 2 - 0.12, 0.35, width * 0.28, 0.24, 3.5, windows)
    m.box(0, 0, 4.55, width + 0.75, depth + 0.7, 0.45, steel)
    m.box(0, -depth / 2 - 0.38, 4.64, width * 0.92, 0.18, 0.13, accent)
    rise = (height - 5) / levels
    for i in range(levels):
        z = 5 + i * rise
        w = width - (1.3 if i >= levels - 1 else 0.5)
        d = depth - (1.6 if i >= levels - 1 else 0.6)
        m.box(0, 0, z, w, d, rise - 0.36, windows if i % 3 != 1 else panel)
        m.box(0, 0, z + rise - 0.36, w + 0.55, d + 0.55, 0.36, rim if i == 0 else steel)
        for side in (-1, 1):
            m.box(
                side * (w / 2 - 0.28), -d / 2 - 0.07, z, 0.32, 0.24, rise - 0.34, steel
            )
    # Recessed facade bays project beyond the glazing, with a steel side return.
    w = width * 0.76
    z = 6 if name != "relay" else 9
    m.box(-width * 0.05, -depth / 2 - 0.3, z, w, 0.7, w * 0.39, dark)
    y = -depth / 2 - 0.661
    m.quad(
        [
            (-width * 0.05 - w / 2, y, z),
            (-width * 0.05 + w / 2, y, z),
            (-width * 0.05 + w / 2, y, z + w * 0.39),
            (-width * 0.05 - w / 2, y, z + w * 0.39),
        ],
        front_inset,
    )
    m.box(width / 2 + 0.37, 0, z + 3, 0.76, depth * 0.64, depth * 0.46, dark)
    x = width / 2 + 0.756
    m.quad(
        [
            (x, -depth * 0.32, z + 3),
            (x, depth * 0.32, z + 3),
            (x, depth * 0.32, z + 3 + depth * 0.46),
            (x, -depth * 0.32, z + 3 + depth * 0.46),
        ],
        side_inset,
    )
    for side in (-1, 1):
        m.box(side * width * 0.35, 0, height, 1.7, 2, 0.9, panel)
    m.box(-width * 0.22, depth * 0.14, height, width * 0.31, depth * 0.4, 2.2, panel)
    m.box(
        -width * 0.22,
        depth * 0.14,
        height + 2.2,
        width * 0.32,
        depth * 0.42,
        0.18,
        steel,
    )
    # Service risers and a projecting equipment bay break up the window wall.
    for side in (-1, 1):
        x = side * (width / 2 + 0.14)
        m.box(x, depth * 0.25, 0.2, 0.32, 0.46, height * 0.68, steel)
        for zf in (2, height * 0.28, height * 0.52):
            m.box(x, depth * 0.25, zf, 0.48, 0.58, 0.19, silver)
    x = -width * 0.37
    if name != "arcade":
        m.box(x, -depth / 2 - 0.65, z + 4, 1.15, 0.95, 4.1, dark)
        for i in range(3):
            y = -depth / 2 - 1.14
            zz = z + 4.22 + i * 1.23
            m.quad(
                [
                    (x - 0.46, y, zz),
                    (x + 0.46, y, zz),
                    (x + 0.46, y, zz + 1),
                    (x - 0.46, y, zz + 1),
                ],
                side_inset,
            )
    if name == "market":
        m.box(0, -depth / 2 - 0.62, 3.35, width * 0.82, 1.65, 0.27, rim)
        m.box(0, -depth / 2 - 1.43, 3.39, width * 0.8, 0.1, 0.09, accent)
    if name == "relay":
        m.box(width * 0.23, depth * 0.12, height, 3.3, 3.2, 4.2, panel)
        m.box(width * 0.23, depth * 0.12, height + 4.2, 2.55, 2.55, 1.1, steel)
        m.box(width * 0.23, depth * 0.12, height + 5.3, 0.17, 0.17, 3.2, silver)
        m.box(width * 0.23, depth * 0.12, height + 8.48, 0.21, 0.21, 0.22, accent)
    m.export(name, name)


def viaduct(name, rise):
    m = Part()

    # The axis runs along Blender Y, which is negative Z in world coordinates.
    def beam(x, w, z, h, mat, top, y0=-6, y1=6):
        a, b = x - w / 2, x + w / 2
        low = [(a, y0, z), (b, y0, z), (b, y1, z + rise), (a, y1, z + rise)]
        high = [(p[0], p[1], p[2] + h) for p in low]
        if w == 4.8:
            for i in range(6):
                t = i / 6
                u = (i + 1) / 6
                m.quad(
                    [
                        (a, y0 + (y1 - y0) * t, z + h + rise * t),
                        (b, y0 + (y1 - y0) * t, z + h + rise * t),
                        (b, y0 + (y1 - y0) * u, z + h + rise * u),
                        (a, y0 + (y1 - y0) * u, z + h + rise * u),
                    ],
                    top,
                )
        else:
            m.quad(high, top)
        m.quad(low[::-1], steel)
        for j in range(4):
            k = (j + 1) % 4
            m.quad([low[j], low[k], high[k], high[j]], mat)

    beam(0, 4.8, -0.32, 0.32, panel, floor)
    for s in (-1, 1):
        x = s * 2.32
        beam(x, 0.16, -0.2, 0.11, neon, neon)
        end = 6 if rise else 3.5
        beam(x, 0.09, 0.95, 0.09, rim, silver, -end, end)
        beam(x, 0.06, 0.46, 0.07, steel, steel, -end, end)
        for y in (-end + 0.08, -1.9, 1.9, end - 0.08):
            m.box(x, y, rise * (y + 6) / 12, 0.13, 0.15, 1, steel)
    for y in (-5, -3, -1, 1, 3, 5):
        for s in (-1, 1):
            m.box(s * 2.02, y, rise * (y + 6) / 12 + 0.02, 0.13, 0.6, 0.018, neon)
    m.export(name, "arcade")


def crown():
    m = Part()
    metal_tile = steel
    for inner, outer, z, h, side, top in [
        (10.4, 13.2, 0, 1.1, panel, steel),
        (10.1, 13.45, 0.16, 0.2, rim, rim),
        (10.2, 13.35, 0.84, 0.16, silver, steel),
        (11.15, 12.4, -0.45, 0.48, void, panel),
        (10.04, 10.20, 0.41, 0.16, (234, 408, 239, 418), (234, 408, 239, 418)),
        (13.34, 13.52, 0.49, 0.18, (245, 408, 250, 418), (245, 408, 250, 418)),
        (10.42, 11.16, -0.28, 0.29, rim, metal_tile),
        (12.3, 13.25, -0.26, 0.28, steel, panel),
    ]:
        for i in range(32):
            a = i * math.tau / 32
            b = (i + 1) * math.tau / 32

            def p(r, t, y):
                return (r * math.cos(t), r * math.sin(t), y)

            lo = [p(inner, a, z), p(outer, a, z), p(outer, b, z), p(inner, b, z)]
            hi = [(u, v, y + h) for u, v, y in lo]
            m.quad(hi, top)
            lens = (234, 408, 239, 418) if i % 8 in (0, 1) else (245, 408, 250, 418)
            inset = z < 0 and inner > 10.4 and inner < 11 and i % 4 != 3
            m.quad(lo[::-1], lens if inset else steel)
            for j in (1, 3):
                k = (j + 1) % 4
                m.quad([lo[j], lo[k], hi[k], hi[j]], side)
    for i in (0, 2, 3):
        a = i * math.tau / 4
        x, y = math.cos(a), math.sin(a)
        m.box(
            17 * x,
            17 * y,
            0.05,
            11.5 if x * x > 0.5 else 1.1,
            11.5 if y * y > 0.5 else 1.1,
            0.72,
            panel,
        )
        m.box(11.8 * x, 11.8 * y, -0.95, 2.4, 2.4, 0.56, panel)
        m.box(11.8 * x, 11.8 * y, -1.02, 1.4, 1.4, 0.1, (234, 408, 239, 418))
    # Ribbed hanging carriage around the annular chassis.
    for i in range(16):
        a = i * math.tau / 16
        dx, dy = math.cos(a), math.sin(a)

        def section(r, s, z):
            return (r * dx - s * dy, r * dy + s * dx, z)

        p = [
            section(10.3, -0.17, -0.48),
            section(13.25, -0.27, -0.22),
            section(13.25, 0.27, -0.22),
            section(10.3, 0.17, -0.48),
        ]
        hi = [(x, y, z + 0.18) for x, y, z in p]
        m.quad(p[::-1], rim)
        for j in range(4):
            k = (j + 1) % 4
            m.quad([p[j], p[k], hi[k], hi[j]], steel)
    for i in range(3):
        a = (i / 3 + 0.08) * math.tau
        dx, dy = math.cos(a), math.sin(a)

        def point(r, s, z):
            return (r * dx - s * dy, r * dy + s * dx, z)

        lo = [
            point(1, -0.26, -0.5),
            point(10.5, -0.55, 0),
            point(10.5, 0.55, 0),
            point(1, 0.26, -0.5),
        ]
        hi = [(x, y, z + 0.42) for x, y, z in lo]
        m.quad(hi, panel)
        m.quad(lo[::-1], steel)
        for j in range(4):
            k = (j + 1) % 4
            m.quad([lo[j], lo[k], hi[k], hi[j]], rim)
    m.box(0, 0, -0.65, 2.3, 2.3, 0.7, panel)
    m.box(0, 0, -0.7, 1.65, 1.65, 0.06, warm)
    m.export("crown", "market")


tower("arcade", 12, 10, 22, 3)
tower("market", 10, 9, 14, 2)
tower("relay", 11, 10, 35, 5)
viaduct("deck", 0)
viaduct("incline", 4)
crown()
sys.path.insert(0, str(here))
import pavement

pavement.build(Part)


def kiosk():
    m = Part()
    m.box(0, 0, 0, 5, 3.4, 0.25, steel)
    m.box(0, 0, 0.25, 4.8, 3.2, 2.35, panel)
    m.box(0, -1.62, 0.87, 4.4, 0.13, 1.35, windows)
    m.box(0, -1.79, 0.86, 4.8, 0.48, 0.15, rim)
    m.box(0, 0, 2.58, 5.8, 4.2, 0.25, dark)
    m.box(0, -2.09, 2.65, 5.65, 0.16, 0.08, accent)
    m.box(-0.55, -0.9, 2.82, 3.7, 0.33, 1.52, dark)
    m.quad(
        [
            (-2.4, -1.07, 2.83),
            (1.3, -1.07, 2.83),
            (1.3, -1.07, 4.32),
            (-2.4, -1.07, 4.32),
        ],
        front_inset,
    )
    m.box(1.86, 0, 2.82, 0.8, 1.6, 0.78, panel)
    m.box(-1.65, 1.2, 0, 0.65, 0.7, 3.05, steel)
    m.export("kiosk", "market")


kiosk()

sys.path.insert(0, str(here))
import shops

for make in (
    shops.exchange,
    shops.landing,
    shops.retail,
    shops.wayfinding,
    shops.service_cart,
    shops.freight,
):
    make(Part)

# Individual powder-coated legs replace undecorated world cuboids under the gallery.
pier = Part()
pier.box(0, 0, 0, 0.42, 0.48, 0.16, (14, 424, 440, 492))
pier.box(0, 0, 0.16, 0.38, 0.44, 3.33, (4, 4, 508, 402))
pier.box(0, 0, 3.49, 0.42, 0.48, 0.19, (14, 424, 440, 492))
pier.export("pier", "pier")
