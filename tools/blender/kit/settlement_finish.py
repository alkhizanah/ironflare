"""Final modelling and material bake for the Suburb and Islands kits.

Run with an unmodified props directory and a separate output props directory.
Reads the exports after suburb/paints.py and islandkit/even_scale.py. The
original corner order, layer IDs, AO sidecars, UVs and LOD budgets are kept.
"""
import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor

SKIP = {
    "japan": {"tree", "cherry", "maple", "bush", "olive", "potted", "bed", "planter", "sunflower", "rock", "bamboo"},
    "islands": {"basil", "bougain", "bush", "cypress", "geranium", "lemon", "olive", "pine", "rbush", "shrub",
                "foam", "outcrop", "ripple", "rock", "quay", "block"},
}
SHOP = {"shop2", "shop3", "barhut", "wide", "parlour", "corner", "konbini"}
BLOCK = {"tower", "apartment"}
HOUSES = {"arch", "boathouse", "cave1", "cube1", "cube1b", "cube1c", "cube1p",
          "cube2", "cube2b", "cube2c", "cube3", "dome1", "dome2"}


def sat(x):
    return np.clip(x, 0, 1)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


def maximum(a):
    return np.iinfo(a.dtype).max if a.dtype.kind != "f" else 1


def faces(p, tri):
    a, b, c = p[tri.T]
    return np.cross(b - a, c - a)


class Mesh:
    def __init__(self, path):
        self.name = path.name.split(".")[0]
        self.pc = ".pc." in path.name
        self.data = bytearray(path.read_bytes())
        size = struct.unpack_from("<I", self.data, 12)[0]
        doc = json.loads(self.data[20:20 + size])
        node = next(n for n in doc["nodes"] if "mesh" in n)
        self.scale = np.array(node.get("scale", [1, 1, 1]))
        self.shift = np.array(node.get("translation", [0, 0, 0]))
        # Climbers are in the second primitive on cube1p and cube2c.
        part = doc["meshes"][node["mesh"]]["primitives"][0]
        attrs = part["attributes"]

        def stream(index):
            return accessor(doc, self.data, 28 + size, index)

        self.tri = stream(part["indices"]).reshape(-1, 3)
        self.place, self.normal, self.paint = (stream(attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0"))
        self.p = self.place.astype(float) * self.scale + self.shift
        self.base = self.p.copy()
        _, self.weld = np.unique(np.round(self.base, 5), axis=0, return_inverse=True)
        self.weld = self.weld.ravel()
        self.n = unit(self.normal.astype(float))
        self.rgb = self.paint[:, :3].astype(float) * (255 / maximum(self.paint))
        self.layer = np.rint(self.paint[:, 3].astype(float) * (64 / maximum(self.paint))).astype(int)
        uv = stream(attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else np.zeros((len(self.p), 2))
        self.uv = uv / maximum(uv)

    def model(self):
        # Match split vertices on the same physical corner. Carry their
        # authored normal discontinuities through each displacement.
        lo, hi = self.base.min(0), self.base.max(0)
        self.p = np.clip(self.p, lo, hi)
        for axis in range(3):
            for edge in (lo[axis], hi[axis]):
                if not np.any(self.p[:, axis] == edge):
                    self.p[self.base[:, axis] == edge, axis] = edge
        q = (self.p - self.shift) / self.scale
        if self.place.dtype.kind != "f":
            q = np.rint(q)
        q = q.astype(self.place.dtype)
        moved = (self.p != self.base).any(1)
        q[~moved] = self.place[~moved]
        old = faces(self.base, self.tri)
        # Protect fine mitres and near-degenerate triangles on simplified LODs.
        for trial in range(8):
            new = faces(q.astype(float) * self.scale + self.shift, self.tri)
            bad = np.sum(old * new, axis=1) < .23 * np.sum(old * old, axis=1)
            if not bad.any():
                break
            points = np.isin(self.weld, self.weld[self.tri[bad]])
            q[points] = self.place[points]
        else:
            raise ValueError("folded faces")
        assert np.array_equal(q.min(0), self.place.min(0)) and np.array_equal(q.max(0), self.place.max(0))
        moved = (q != self.place).any(1)
        if moved.any():
            def averaged(face):
                total = np.zeros_like(self.p)
                for index in self.tri.T:
                    np.add.at(total, index, face)
                return unit(total)

            a, b = averaged(old), averaged(new)
            spin = np.cross(a, b)
            twist = np.cross(spin, self.n)
            self.n = unit(self.n + twist + np.cross(spin, twist) / np.maximum(1 + np.sum(a * b, axis=1, keepdims=True), .1))
            self.place[:] = q
        return moved.sum()

    def finish(self):
        count = self.model()
        normal = unit(self.normal.astype(float))
        change = np.linalg.norm(self.n - normal, axis=1) > .007
        # Quantize only new normals, so repeating fittings keep identical bytes.
        levels = 128 if self.normal.dtype.kind == "f" else maximum(self.normal)
        self.normal[change] = np.rint(self.n[change] * levels) * (maximum(self.normal) / levels)
        rgb = np.clip(np.rint(self.rgb / 4) * 4, 0, 255)
        self.paint[:, :3] = np.rint(rgb * (maximum(self.paint) / 255))
        return count, change.sum()


def profile(m):
    """Roll the normals around narrow metal, ceramic and cast edges.
    Use incident faces, keeping large wall faces and hard right angles flat.
    """
    group = m.weld
    mean = np.zeros_like(m.n)
    np.add.at(mean, group, m.n)
    adjacent = unit(mean[group])
    alignment = (m.n * adjacent).sum(1)
    weight = sat((alignment - .70) / .17) * .71
    # Existing bevel loops have a short edge between an axis-aligned face
    # and the chamfer. Round those loops toward the outer tangent by up
    # to 2 mm. Stop before the neighbouring loop and never pull on a seam.
    shortest = np.full(len(mean), np.inf)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        i, j = m.tri[:, a], m.tri[:, b]
        edge = np.linalg.norm(m.base[i] - m.base[j], axis=1)
        np.minimum.at(shortest, group[i], edge)
        np.minimum.at(shortest, group[j], edge)
    limit = shortest[group]
    projected = np.minimum(.002, .09 * limit) * (limit < .075)
    crease = np.zeros(len(mean))
    np.maximum.at(crease, group, sat((alignment - .80) / .1) * sat((.998 - alignment) / .035))
    delta = np.rint(2000 * projected[:, None] * crease[group, None] * adjacent) / 2000
    m.p += delta
    m.n = unit(m.n + weight[:, None] * (adjacent - m.n))


def canvas(m, japanese):
    x, h, z = m.base.T
    # The front edge is under tension at the stripe seams. The two
    # exporters use different valance heights and lengths.
    if japanese:
        pitch, front, edge = 1 / 3, .55, .31 if m.pc else .68
        cloth = (z > .47) & (h > .01) & (h < edge + .03)
        top = (h > edge) & (m.layer == 14)
    else:
        pitch, front, edge = .296, .96, 2.27
        cloth = (z > .85) & (h < edge + .02)
        top = (h > edge) & (m.uv[:, 0] < .75)
    s = np.sin((x / pitch + (0 if japanese else .5)) * np.pi) ** 2
    fold = sat((edge - h) / .23) * cloth
    m.p[:, 2] -= (.014 + .017 * np.sin(x * 8.4)) * fold * s
    m.p[:, 1] += fold * (.027 * s - .011 * np.cos(3.7 * x))
    trough = np.sin(np.pi * sat((front - z) / (front * (2 if japanese else 1))))
    m.p[:, 1] -= (.035 + .009 * s) * trough * top
    m.rgb[cloth | top] *= [.89, .85, .80]
    m.rgb *= (1 - .14 * fold + .056 * s * (cloth | top))[:, None]


def suburb(m):
    x, h, z = m.base.T
    name, layer = m.name, m.layer
    up = m.n[:, 1]
    if name in SHOP | BLOCK:
        wall = np.isin(layer, [2, 4, 39, 44, 45, 60])
        # Cooler street grime at the foundation and a narrow occlusion
        # gradient below the balconies, clear of the sunlit facade.
        foot = sat((.68 - h) / .65)
        spill = sat((.29 - ((2.65 - h) % 2.8)) / .29) if name in BLOCK else 0
        m.rgb[wall] *= ([.95, .97, .99] - foot[:, None] * [.21, .17, .13] - np.asarray(spill)[..., None] * .11)[wall]
        glass = np.isin(layer, [18, 20, 37])
        m.rgb[glass] *= [.91, .94, .81]
        # Glazing has a slightly cooler upper pane behind the aluminium stile.
        m.rgb[glass] *= (.83 + .19 * sat((h[glass] % 2.8 - .45) / 1.8))[:, None]
        m.rgb[(layer == 10) & (up < -.6)] *= [.80, .83, .88]
        roof = (layer == 3) | ((layer == 26) & (h > 2.6))
        m.rgb[roof] *= [1.10, 1.06, .97]
        # Project the built-in shop valance away from the shop glass. Keep
        # the hinge line at the fascia and follow the existing UV chart.
        if name in SHOP:
            row = m.uv[:, 1] * 2048 % 496
            fabric = (layer == 62) & (row >= 416) & (z > .85)
            if fabric.any() and not m.pc:
                fall = sat((row[fabric] - 417.5) / 77)
                m.p[fabric, 2] += .31 * np.minimum(fall * 1.45, 1)
                m.p[fabric, 1] += .075 * fall
                m.rgb[fabric] *= (.87 - .14 * fall)[:, None]
            m.rgb[(layer == 62) & (row < 340)] *= [.81, .85, .89]
            m.rgb[(layer == 62) & (row >= 342) & (row < 416)] *= [.86, .89, .91]
    elif name == "awning":
        canvas(m, True)
    elif name == "shutter":
        ribs = (abs(x) < 1.87) & (h > .1) & (h < 2.15) & (abs(z) < .1)
        m.p[ribs, 2] *= 1.18
        m.rgb[ribs] *= ([.79, .85, .91] + .18 * up[ribs, None])
    elif name in {"span", "longspan", "drop"}:
        # Free hanging spans retain their attachment points at both ends.
        t = (z - z.min()) / np.ptp(z)
        m.p[:, 0] += .012 * np.sin(t * np.pi) * np.sin(5 * x + 3 * h)
        m.rgb[:] *= [1.15, 1.14, 1.13]
    elif name in {"laundry", "noren"}:
        free = sat((.71 - h) / .54)
        m.p[:, 2] += .028 * free * np.sin(x * 14.2 + 1.3 * h)
        m.rgb *= (1 - .13 * free + .065 * np.cos(12 * x))[:, None]
    elif name == "mirror":
        m.rgb[layer == 0] *= [.65, .76, .85]
    elif name == "postbox":
        m.rgb[:, :3] *= [.78, .86, .89]
    elif name == "toolshed":
        m.rgb *= [1.38, 1.37, 1.29]
    wood = np.isin(layer, [8, 9, 22, 24])
    m.rgb[wood] *= [.95, .94, .98] + .11 * np.maximum(up[wood, None], 0)
    if name in {"bench", "crate", "firewood", "shed", "compost", "ramen"}:
        # End grain on the cut boards, slat-to-slat seasoning and drier tops.
        grain = np.sin(28 * h + 3 * np.round(z * 9))
        edge = np.abs(m.n[:, 0]) > .91
        m.rgb[wood] *= (1 + .09 * grain - .13 * edge)[wood, None]
    if name in {"wheelie", "lamp", "meter", "ac", "bin", "drum", "grill", "guardrail", "bikerack", "barrow"}:
        m.rgb *= (.97 + .12 * up - .12 * sat(.24 - h) / .24)[:, None]
    if name in BLOCK:
        # Return the balcony slab nosing and pick out the painted rail above.
        lip = (layer == 10) & (abs(z) > 1.45)
        m.p[lip, 2] += np.sign(z[lip]) * .027 * sat((abs(z[lip]) - 1.45) / .24)
        m.rgb[lip] *= (.89 + .13 * up[lip, None])
    if name == "stairs":
        m.rgb *= (.89 + .16 * up)[:, None]
    metal = layer == 30
    m.rgb[metal] *= [.93, .96, .98] + .085 * np.maximum(up[metal, None], 0)
    if name not in SHOP | BLOCK | {"span", "longspan", "drop", "awning", "laundry", "noren"}:
        damp = sat((.21 - h) / .21)
        m.rgb *= 1 - damp[:, None] * [.19, .17, .16]


def village(m):
    x, h, z = m.base.T
    u, v = (m.uv * (2048, 1280)).T
    lime = ((u < 1024) & (v < 1024)) | ((u > 1024) & (u < 1280) & (v > 768) & (v < 1024))
    glass = (u > 1872) & (u < 2016) & (v > 680) & (v < 912)
    # Whitewash: shallow tide staining and a chalkier upper face.
    low = sat((.60 - h) / .56)
    m.rgb[lime] *= [.966, .984, 1.017] - low[lime, None] * [.065, .075, .085]
    m.rgb[glass] *= [.78, .87, .93]
    if not m.name.startswith(("cube", "dome")):
        return
    # The facade lies at 2.14 m. Deepen each opening without touching its
    # boundary. A narrow taper rolls the outside edge of each louvre.
    level = h % 3.3
    for axis, side in ((0, z), (2, x)):
        depth = abs(m.base[:, axis])
        out = np.sign(m.base[:, axis])
        face = (abs(side) < 1.95) & (level < 2.46)
        recess = face & (depth > 1.92) & (depth < 2.128)
        m.p[recess, axis] -= out[recess] * .042 * sat((2.14 - depth[recess]) / .17)
        # Slats and their parent shutter share this displacement. The
        # flared lower lip casts its own small shadow in direct sun.
        leaf = face & (depth > 2.155) & (depth < 2.215) & (level >= 1.055) & (level <= 2.155)
        louvre = leaf & (depth > 2.203)
        phase = (level - 1.16) % .178 / .178
        m.p[louvre, axis] -= out[louvre] * .010 * phase[louvre]
        m.rgb[louvre] *= (.80 + .26 * phase[louvre])[:, None]
        # Reuse the two outer raised slats on the near mesh as iron strap
        # hinges. The painted timber louvers remain on the backing chart.
        strap = leaf & (depth > 2.188) & (u > 1600) & (u < 1800) & (v > 300) & (v < 425)
        strap &= (abs(level - 1.231) < .05) | (abs(level - 1.943) < .05)
        if strap.any():
            # See village.house: three window positions, mirrored per side.
            centres = np.array([0., 1.1128, -1.1128, 1.1556, -1.1556])
            toward = np.tile([1., -1.], len(centres))
            panel = np.repeat(centres, 2) - .6402 * toward
            pos = side[strap, None]
            choice = np.argmin(abs(abs(pos - panel) - .1152), axis=1)
            along = panel[choice] + .095 * toward[choice] + .81 * (side[strap] - panel[choice])
            m.p[strap, 2 - axis] = along
            # Taper the forged plate away from the pivot at the jamb.
            pivot = (side[strap] - panel[choice]) * toward[choice] > 0
            thickness = np.where(pivot, .72, .37)
            m.p[strap, 1] -= (1 - thickness) * (level[strap] - np.where(level[strap] < 1.5, 1.231, 1.943))
            m.p[strap, axis] = m.base[strap, axis]
            m.rgb[strap] = [62, 65, 68] + 28 * m.n[strap, 1:2]
        shutter = leaf & (u > 1536) & (v > 902)
        m.rgb[shutter] *= [.94, .89, .82]
        m.rgb[recess & lime] *= [.90, .91, .94]


def windmill(m):
    x, h, z = m.base.T
    # Concentric courses of thatch are bundled unevenly. Move the eave
    # and both sides of every lip together, keeping the cap and drum fixed.
    radius = np.hypot(x, z)
    angle = np.arctan2(z, x)
    roof = (h > 6.98) & (h < 9.4) & (radius < 2.71) & (radius > .35)
    tuft = .55 * np.cos(7 * angle) + .45 * np.sin(11 * angle)
    m.p[roof, 1] += .086 * tuft[roof]
    m.rgb[roof] *= [.78, .73, .68] + .10 * tuft[roof, None]
    # Pull the sail belly away from the hub. Contract its inner trailing
    # edge, including the two thin spars which border the linen.
    r = np.hypot(x, h - 7.4)
    sails = z > 3.25
    theta = np.arctan2(x, h - 7.4)
    turn = (np.round((theta - np.pi / 8) * 4 / np.pi) + .5) * np.pi / 4
    offset = r * np.sin(theta - turn)
    pull = sat((2.35 - r) / .57) * sat((offset - .14) / .39) * sails
    m.p[:, 0] -= .29 * pull * np.cos(turn)
    m.p[:, 1] += .29 * pull * np.sin(turn)
    belly = sails & (abs(r - 3.13) < .19)
    m.p[belly, 2] -= .145
    m.rgb[belly] *= [1.06, 1.07, 1.12]
    m.rgb[sails & ~belly] *= [.94, .98, 1.03]


def islands(m):
    x, h, z = m.base.T
    name = m.name
    up = m.n[:, 1]
    if name in HOUSES:
        village(m)
    elif name == "windmill":
        windmill(m)
    elif name == "light":
        r = np.hypot(x, z)
        dome = (h > 5.56) & (h < 6.24)
        m.p[dome, 1] += .044 * sat((6.26 - h[dome]) / .37)
        blue = ((h > 2.53) & (h < 3.04)) | (h > 5.5)
        m.rgb[blue] *= [.76, .84, .92]
        lantern = (h > 4.62) & (h < 5.43) & (r < .68)
        m.rgb[lantern] *= [.81, .94, 1.08]
    elif name in {"jar", "pot", "barrel"}:
        theta = np.arctan2(z, x)
        # Hand-thrown clay and coopered staves. Keep the foot and lip
        # seated and let the belly take up a little more of the profile.
        clay = name != "barrel"
        swell = (.044 if clay else .019) * np.sin(np.pi * sat(h / .92)) ** 2
        if clay:
            swell += .013 * np.sin(3 * theta + h * 2.3)
            m.rgb *= [1.04, .93, .84] + .055 * np.sin(5 * theta)[:, None]
        else:
            hoop = (m.uv[:, 0] > .75) & (m.uv[:, 0] < .875) & (m.uv[:, 1] > .80)
            m.rgb[hoop] *= [.72, .66, .62]
            m.rgb[~hoop] *= [.93, .90, .87]
        m.p[:, (0, 2)] *= 1 + swell[:, None]
    elif name == "awning":
        canvas(m, False)
    elif name in {"tank", "solar"}:
        # The solar cylinder is mounted across X. Keep pipe joints rigid.
        metal = (h > 1.9) & (h < 2.46) & (abs(x) < .99) if name == "solar" else (h > .86) & (h < 1.91)
        m.rgb[metal] *= [.88, .87, .85] + .13 * up[metal, None]
        cells = (m.uv[:, 0] < .122) & (m.uv[:, 1] > .92)
        m.rgb[cells] *= [.74, .89, 1.07]
    elif name in {"hay", "haystack"}:
        # Compressed straw spreads between the ties. Break up the regular
        # tiers, keeping the cut bottom flat on its footprint.
        mass = sat(h / .26) * sat((h.max() - h) / .27)
        gather = np.cos(x * 8.1 + z * 3.2)
        m.p[:, 1] += .045 * mass * gather
        m.p[:, 0] *= 1 + .046 * mass * np.sin(5 * z + 7 * h)
        m.rgb *= [.94, .89, .83] + .065 * gather[:, None]
    elif name in {"laundry", "parasol", "nets", "sack"}:
        if name == "parasol":
            m.p[:, 1] -= .058 * np.hypot(x, z) ** 2 * (h > 1.68)
        elif name == "laundry":
            m.p[:, 2] += .045 * np.sin(7 * x + 2 * h) * sat((1.7 - h) / .75) * (abs(x) < 1.8)
        else:
            m.p[:, 1] += .023 * np.sin(8 * x + 3 * z) * sat(h / .3)
        m.rgb *= (.92 + .085 * np.sin(8.2 * x + 2.6 * h))[:, None]
    elif name in {"stair", "swall", "parapet"}:
        m.rgb *= [.95, .97, 1.] + .046 * np.maximum(up[:, None], 0)
    else:
        # Bronze, tarred cord, painted timber, linen and ironwork retain
        # their separate UV charts. Give the exposed tops a lighter edge.
        m.rgb *= [.94, .95, .97] + .09 * np.maximum(up[:, None], 0)
    if name not in HOUSES and name not in {"laundry", "wire", "awning", "ac"}:
        damp = sat((.23 - h) / .21)
        m.rgb *= 1 - damp[:, None] * [.17, .18, .19]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--kit", choices=SKIP)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for kit, apply in (("japan", suburb), ("islands", islands)):
        if args.kit and kit != args.kit:
            continue
        dest = args.target / kit
        paths = sorted((args.source / kit).glob("*.glb"))
        assert paths and dest.resolve() != paths[0].parent.resolve()
        stats = {}
        delta = 0
        for path in paths:
            name = path.name.split(".")[0]
            if name in SKIP[kit]:
                continue
            model = Mesh(path)
            before = bytes(model.data)
            profile(model)
            apply(model)
            changed, normals = model.finish()
            if model.data == before:
                continue
            delta += len(zlib.compress(model.data, 6)) - len(zlib.compress(before, 6))
            stats.setdefault(name, np.zeros(3, int))[:] += [1, changed, normals]
            if not args.check:
                dest.mkdir(exist_ok=True, parents=True)
                target = dest / path.name
                # Stage beside the destination to break any shared hardlinks.
                pending = target.with_suffix(".glb.new")
                pending.write_bytes(model.data)
                pending.replace(target)
        for name, counts in stats.items():
            print(kit, name, *counts)
        print(kit, "models, variants, repositioned vertices, new normals, deflate delta",
              len(stats), *sum(stats.values()), delta)


if __name__ == "__main__":
    main()
