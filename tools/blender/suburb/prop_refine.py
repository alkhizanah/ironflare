"""Finish the Suburb GLB exports in local metres, including independent LODs.

Run after kit/settlement_finish.py, passing distinct input and output japan/
directories. Reuses the existing paint, atlas charts, topology, AO vertex order
and quantisation. The small close-camera fittings are in suburbdetail.zig.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kit"))
from settlement_finish import Mesh, accessor, maximum, sat, unit
from harbour import components

SHOPS = {"corner", "konbini", "parlour", "shop2", "shop3", "wide", "barhut"}
BLOCKS = {"apartment", "tower"}
GARDEN = {"bed", "planter", "bush", "tree", "cherry", "maple", "olive", "potted"}
FABRIC = {"awning", "lantern", "noren", "laundry", "ramen"}
STREET = {"ac", "barrow", "bench", "bikerack", "bin", "blockwall", "board", "compost", "cone",
          "crate", "drop", "drum", "firewood", "greenhouse", "grill", "guardrail", "kanji", "lamp",
          "longspan", "meter", "mirror", "pole", "postbox", "rock", "shutter", "signal", "span",
          "stairs", "stonefence", "toolshed", "vending", "wheelie"}


class Part(Mesh):
    def __init__(self, path, data, doc, offset, node, part, index):
        self.name = path.name.split(".")[0]
        self.pc = ".pc." in path.name
        self.lod = ".lod" in path.name
        self.index = index
        self.scale = np.array(node.get("scale", [1, 1, 1]))
        self.shift = np.array(node.get("translation", [0, 0, 0]))

        def stream(attr):
            return accessor(doc, data, offset, part["attributes"][attr])

        self.tri = accessor(doc, data, offset, part["indices"]).reshape(-1, 3)
        self.place, self.normal, self.paint = map(stream, ("POSITION", "NORMAL", "COLOR_0"))
        self.base = self.place.astype(float) * self.scale + self.shift
        self.p = self.base.copy()
        _, self.weld = np.unique(self.base, axis=0, return_inverse=True)
        self.weld = self.weld.ravel()
        self.n = unit(self.normal.astype(float))
        self.rgb = self.paint[:, :3].astype(float) * (255 / maximum(self.paint))
        self.layer = np.rint(self.paint[:, 3].astype(float) * (64 / maximum(self.paint))).astype(int)
        uv = stream("TEXCOORD_0") if "TEXCOORD_0" in part["attributes"] else np.zeros((len(self.p), 2))
        self.uv = uv / maximum(uv)
        # Connected pieces discriminate overlapping faces and avoid splitting
        # paint seams or moving components on the far side of the cabinet.
        count = int(self.weld.max()) + 1
        group = np.empty(count, dtype=int)
        for i, island in enumerate(components(self.weld[self.tri], count)):
            group[island] = i
        ids = group[self.weld]
        lo = np.full_like(self.base, np.inf)
        hi = -lo
        np.minimum.at(lo, ids, self.base)
        np.maximum.at(hi, ids, self.base)
        self.mid = (lo[ids] + hi[ids]) * .5
        self.span = hi[ids] - lo[ids]

    def finish(self):
        # Keep one complete welded corner on each original extreme when
        # pulling a rim or a spray inward. The GLB accessor ranges stay exact.
        for axis in range(3):
            for pick in (np.argmin, np.argmax):
                old = self.base[:, axis]
                limit = old[pick(old)]
                near = np.flatnonzero(old == limit)
                i = near[np.argmin(abs(self.p[near, axis] - limit))]
                self.p[self.weld == self.weld[i], axis] = limit
        count = self.model()
        change = np.linalg.norm(self.n - unit(self.normal.astype(float)), axis=1) > .005
        self.normal[change] = np.rint(self.n[change] * 127) * (maximum(self.normal) / 127)
        paint = np.rint(np.clip(self.rgb, 0, 255) * maximum(self.paint) / 255)
        varied = np.any(paint != self.paint[:, :3], axis=1)
        self.paint[:, :3] = paint
        return np.array([count, change.sum(), varied.sum(), len(self.tri)])

    def round(self, mask, weight):
        seams = np.zeros_like(self.n)
        np.add.at(seams, self.weld, self.n)
        mean = unit(seams[self.weld])
        mask = mask & ((mean * self.n).sum(1) > .28)
        self.n[mask] = unit((1 - weight) * self.n[mask] + weight * mean[mask])

    def shade(self, mask, value):
        self.rgb[mask] *= np.broadcast_to(value, len(mask))[mask, None]


def garden(m):
    name = m.name
    x, h, z = m.base.T
    a, b, c = m.mid.T
    l = m.layer
    if name in {"bed", "planter", "olive", "potted"} and m.index == 0:
        if name in {"bed", "planter"}:
            soil = l == 48
            if name == "planter":
                # The coping is a single closed slab running under the fill.
                # Spread the existing outer bevel to form a high rolled edge
                # while its flat centre sits just below the earth.
                rim = (l == 26) & (h > .354)
                ledge = rim & (h < .377) & (h > .371)
                # Distant slabs have no remaining bevel loops and only a
                # few millimetres between their top plane and the soil.
                if not m.lod:
                    m.p[ledge, 1] = h.max()
                    m.p[rim & (h >= .377), 1] -= .011
                    m.p[soil, 1] -= .012
                m.round(rim, .31)
            else:
                m.p[soil, 1] -= .013
            m.rgb[soil] *= [1.21, 1.11, .96]
            m.shade(~soil, .84 + .2 * sat(h / .32))
        else:
            t = .5 if name == "olive" else .482
            earth = (abs(h - t) < .01) & (m.n[:, 1] > .75) & (l != 22)
            m.rgb[earth] = [77, 56, 36]
            stem = (l == 22) & (h > t)
            bend = sat((h - t) / .46)
            m.p[stem, 0] += (.045 if name == "potted" else -.024) * np.sin(3.8 * bend[stem])
            m.shade(stem, 1.18 - .22 * bend)
            m.shade(l == 30, .87 + .28 * sat(h / t))
            if name == "potted" and not m.lod:
                # The exported pot is open. Turn the outer lip towards the
                # fill, where the dirt fan overlaps its inner edge.
                lip = (l == 30) & (h > .485)
                m.p[lip, 0] *= .932
                m.p[lip, 2] = .0244 + (z[lip] - .0244) * .932
                m.p[lip, 1] = .4865
                m.shade(lip, 1.10)
        return

    if name in {"tree", "cherry", "maple"}:
        # Bark occupies the left half of these three mixed sheets.
        leaf = m.uv[:, 0] >= .5
        bark = ~leaf
        t = sat((h - b) / np.maximum(.05, m.span[:, 1]) + .5)
        branch = bark & (b > 2.2) & (m.span[:, 1] < 2.6)
        m.p[branch, 0] += ((x - a) * .06 * t)[branch]
        m.p[branch, 2] += ((z - c) * .06 * t)[branch]
        m.shade(bark, .82 + .15 * t if name == "cherry" else .98 + .15 * t)
    else:
        leaf = np.ones(len(x), dtype=bool)
    noise = np.sin(17.4 * a + 21.3 * c + b * 9.4)
    r = np.hypot(a, c)
    if name in {"bed", "planter"}:
        # Keep card roots close to the soil and pull flowers into loose drifts.
        base = .263 if name == "bed" else .375
        tip = sat((h - base) / .085)
        wave = np.sin(14 * a - 4.2 * c)
        m.p[:, 0] -= .029 * wave
        m.p[:, 2] += (.053 * np.sin(8 * c + a * 4.3) if name == "bed" else -.015 * np.sin(c * 23))
        if name == "bed":
            m.p[:, 2] += .053 * tip * sat((c - .185) / .18)
        m.p[:, 1] += (.027 * wave + .017 * noise) * tip - .021 * (1 - tip)
        m.rgb *= (1.0 + .08 * noise + .13 * tip - .15 * (1 - tip))[:, None]
        m.rgb[:, 0] *= 1.04 + .1 * wave
        m.rgb[:, 2] *= .99 - .09 * wave
        return
    if name == "bush":
        scale = .9 + .105 * noise
        m.p[:, 1] += .06 * np.sin(9 * a + 6 * c) + .06 * sat((.32 - b) / .24)
        m.p[:, 0] += .036 * np.sin(8 * c)
        m.shade(leaf, .7 + .49 * sat(h / .65) + .09 * noise)
    elif name in {"olive", "potted"}:
        # The atlas also contains the soil disk in the second primitive.
        leaf &= b > .62
        scale = .91 + .078 * noise
        m.p[leaf, 0] += (.033 if name == "olive" else .024) * np.sin(7 * a[leaf])
        m.p[leaf, 1] += .039 * np.cos(11 * a[leaf] + 3 * c[leaf]) + .032 * sat((.26 - r[leaf]) / .2)
        m.shade(leaf, .96 + .12 * noise + .07 * sat((h - 1) / .6))
        m.shade(~leaf, 1.19 if name == "olive" else .91)
        if name == "potted":
            # The pot is offset 24 mm from the original soil pivot. Fit
            # the polygon inradius, including coarser distance meshes.
            radius = .974 if m.lod else .902
            m.p[~leaf, 0] *= radius
            m.p[~leaf, 2] = .0244 + z[~leaf] * radius
    elif name == "cherry":
        scale = .795 + .094 * noise
        m.p[leaf, 1] += (.065 * np.sin(6 * a + 2 * c))[leaf]
        m.shade(leaf, .97 + .08 * noise + .1 * sat(h / 5.6))
    elif name == "maple":
        scale = .88 + .083 * noise
        m.rgb[leaf] *= [1.24, 1.16, 1.14]
        m.shade(leaf, 1.03 + .09 * noise + .1 * sat(r / 1.7))
    else:
        scale = 1.038 + .087 * noise
        m.p[leaf, 1] += (.11 * np.sin(3.2 * a - 1.6 * c))[leaf]
        m.shade(leaf, 1 + .1 * noise + .1 * sat((h - 4) / 2.7))
    m.p[leaf] += (m.base - m.mid)[leaf] * (scale[leaf, None] - 1)


def buildings(m):
    x, h, z = m.base.T
    a, b, c = m.mid.T
    dx, dy, dz = m.span.T
    n = m.name
    l = m.layer
    top = m.n[:, 1]
    glass = np.isin(l, [18, 20, 37]) & (abs(top) < .16)
    # Leave daylight between the front pane and its closely spaced backer.
    # The glazing extends across split chart edges. Pull all panes back in
    # their wall direction so the original stiles and masonry form reveals.
    side = abs(m.n[:, 0]) > .9
    for axis, mask in ((0, side), (2, ~side)):
        sel = glass & mask
        m.p[sel, axis] -= .012 * np.sign(m.base[sel, axis])
    m.shade(glass, .99 + .26 * sat(h % 2.8 / 2.3) + .09 * np.sin(1.5 * np.round(2 * a)))
    if n in BLOCKS:
        tread = (c > 1.05) & (abs(dx - .28) < .08) & (abs(dz - .9) < .12) & (dy < .09)
        m.shade(tread, 1.47 + .18 * top)
        m.p[tread, 2] += .018
        solid = (abs(c - 1.66) < .1) & (dy > .42) & (dy < .65) & (dx > 8)
        m.p[solid, 1] -= (.12 * sat((h - b + .28) / .55))[solid]
        slab = (l == 10) & (abs(z) > 1.35)
        m.shade(slab, 1.04 + .22 * top)
        m.shade((l == 30) & (abs(z) > 1.52), 1.46)
        m.shade((l == 12) & (abs(z) > 1.48), 1.11)
        return
    row = m.uv[:, 1] * 2048 % 496
    shop = (l == 62) & (row < 341)
    cloth = (l == 62) & (row >= 416)
    right = (n == "corner") & (x > 1.7) & (z < 1.3)
    m.p[shop & right, 0] -= .008
    recess = .023 if n in {"parlour", "konbini"} else .011
    m.p[shop & ~right, 2] -= recess
    m.shade(shop, .94 + .21 * sat(h / 2.35))
    m.shade(cloth, .98 + .085 * np.cos(x * 11))
    m.p[cloth, 1] -= (.036 * np.sin(2.7 * x) ** 2 * sat((row - 416) / 75))[cloth]
    if n in {"shop2", "wide", "barhut"}:
        tile = ((l == 26) | (l == 3)) & (h > (1.95 if n == "barhut" else 2.65))
        m.rgb[tile] = .68 * m.rgb[tile] + [20, 22, 23]
        m.shade(tile, 1 + .09 * top)
        m.shade((l == 9) & (h > 1.65), 1.22)
        lip = tile & (z > 1.4) & (h < 3.35)
        m.p[lip, 2] += (.024 * np.cos(3.1 * x) + .025)[lip]
        if n == "barhut":
            curtain = (l == 4) & (abs(x) < 1.11) & (h > 1.22) & (h < 2.025) & (z > 1.49)
            m.p[curtain, 2] += .043 + .031 * np.sin(9.3 * x[curtain])
            m.shade(curtain, .88 + .11 * np.sin(8.4 * x))
        elif n == "wide":
            shutter = (x < -.28) & (z > 1.1) & (h < 2.47) & np.isin(l, [30, 12, 16])
            m.rgb[shutter] = m.rgb[shutter] * 1.14 + [22, 25, 29]
            if m.pc:
                # The legacy PC export has continuous welded window walls.
                # Preserve their mitres and apply the new surface treatment.
                m.p[:] = m.base
    elif n == "parlour":
        panel = (abs(b - 6.016) < .07) & (abs(c - 1.462) < .09) & (dx > 7)
        m.p[panel, 2] -= .061 * sat((z[panel] - 1.366) / .16)
        m.rgb[panel] *= [.86, .97, 1.18]
        m.shade(panel, .85 + .21 * sat((h - 3.72) / 4.58))
    elif n == "corner":
        crown = (h > 9.3) & (h < 9.55) & (l == 12)
        m.shade(crown, 1.36)
        m.shade((l == 30) & (h > 3.4) & (h < 4.05) & (x < -.94), 1.5)
    elif n == "shop3":
        # The long side wall is double-skinned. Several coincident triangles
        # on its inner skin face inward. Set their exterior normals as a
        # group and separate the two skins by a small physical reveal.
        wall = (l == 4) & (abs(m.n[:, 0]) > .985) & (abs(x) > 1.7) & (h < 8.73)
        overlap = wall & (abs(x - 1.77) < .011) & (h < 3.13)
        m.p[overlap, 0] += .009 * m.n[overlap, 0]
        for sign in (-1, 1):
            sel = wall & (x * sign > 0)
            if sel.any():
                m.n[sel] = [sign, 0, 0]
                plaster = sel & (h > .18)
                m.rgb[plaster] = .23 * m.rgb[plaster] + .77 * np.median(m.rgb[sel], axis=0)
    elif n == "konbini":
        fascia = (h > 2.76) & (h < 3.34) & (l == 4)
        m.shade(fascia, .88 + .17 * top)


def canvas(m):
    x, h, z = m.base.T
    a, b, c = m.mid.T
    dx, dy, dz = m.span.T
    # The last baked LOD folds several islands together. Keep the broad
    # highlights and hem shadow even when a particular loop is simplified.
    m.shade(h >= 0, .935 + .095 * sat(h / max(.1, h.max())))
    if m.name == "awning":
        hem = (z > .47) & (h < (.33 if m.pc else .692)) & (dy > .12)
        fall = sat(((.31 if m.pc else .68) - h) / .24)
        m.p[hem, 2] = .55 + .48 * (z[hem] - .55) + .016 * np.sin(9.4 * x[hem]) * fall[hem]
        m.p[hem, 1] += (.056 * fall * (.6 + np.sin(4.63 * x)))[hem]
        skin = (h > .62) & (z > -.48) & (dy > .28)
        m.p[skin, 1] -= (.032 * np.cos(x * 1.9) ** 2 * sat((z + .48) / .95))[skin]
        # One intermediate crease in the simplified top surface protrudes
        # through its neighbour if it moves in isolation.
        middle = (abs(x) < .15) & (h > .9) & (h < 1.1) & (abs(z) < .18)
        m.p[middle, 1] = 1.002 - .548 * (z[middle] + .054)
        # Keep the roller and support bows on the same curved seam.
        bows = (z > .47) & (h > .62) & (h < .716) & ~skin
        m.p[bows, 1] -= (.032 * np.cos(x * 1.9) ** 2)[bows]
        m.shade(hem | skin, .96 + .12 * np.cos(9.3 * x + 3.2 * z))
    elif m.name == "noren":
        panel = (dy > .48) & (dx < .38)
        free = sat((.665 - h) / .65)
        m.p[panel, 0] += (free * (.013 * np.sin(a * 10.2) - .12 * (x - a)))[panel]
        m.p[panel, 1] += (.033 * free * (1 + np.cos(a * 9.2 + x * 4.1)))[panel]
        m.p[panel, 2] += (.018 * free * np.sin(8.5 * x))[panel]
        loop = (dx < .066) & (abs(b - .73) < .018)
        m.p[loop, 1] -= .056 * (h[loop] < b[loop])
        m.shade(loop, .71)
        m.shade(panel, .98 + .15 * np.sin(11.1 * x + h))
    elif m.name == "lantern":
        paper = (h > .045) & (h < .432) & (dx > .28)
        pull = sat((abs(h - .239) - .09) / .106)
        rib = np.cos((h - .05) * np.pi / .0475)
        m.p[paper, 0] *= 1 - .083 * pull[paper] + .014 * rib[paper]
        m.p[paper, 2] += ((z + .006) * (-.083 * pull + .014 * rib))[paper]
        m.shade(paper, 1.1 + .105 * rib - .16 * pull)
        label = (abs(b - .24) < .01) & (abs(c - .156) < .012)
        m.p[label, 0] *= .82
        m.p[label, 2] -= .006
        m.n[label] = unit(m.n[label] + np.stack([x, h - .24, z * 0], axis=1)[label] * 3.4)
        m.rgb[label] *= [.96, .91, .84]
    elif m.name == "laundry":
        garment = (abs(a) < 1.75) & (dx < .9) & (b > .38)
        loose = sat((1.126 - h) / .5)
        ripple = np.sin(11.5 * x + 3.6 * z)
        m.p[garment, 1] += (loose * (.05 * ripple - .018 * np.cos(5.2 * a)))[garment]
        m.p[garment, 2] += (.051 * loose * np.sin(8.2 * x + 3.4 * h))[garment]
        m.p[garment, 0] += (.022 * loose * np.cos(5 * a + 14 * h))[garment]
        m.shade(garment, .97 + .16 * ripple * loose + .075 * np.sin(a * 4))
    elif m.name == "ramen":
        roof = m.layer == 16
        cloth = m.layer == 46
        m.p[roof, 1] -= (.055 * sat(1 - (x / .94) ** 2) * sat(abs(z) / .59))[roof]
        m.shade(roof, .96 + .16 * np.abs(x) + .08 * m.n[:, 1])
        free = sat((1.74 - h) / .31)
        m.p[cloth, 0] -= (.11 * (x - a) * free)[cloth]
        m.p[cloth, 2] += (.038 * np.sin(12 * x + h) * free)[cloth]
        m.p[cloth, 1] += (.026 * np.cos(9.4 * x) * free)[cloth]
        m.shade(cloth, .92 + .13 * np.cos(10 * x))
        m.shade((m.layer == 22) & (abs(x) > .78) & (h < .48), 1.27)


def crate(m):
    # Reuse the decorative black boxes as real timber slats and stiles.
    # The final LOD often welds the slats into the body. For those versions
    # keep the continuous side and lift the old dark inserts to the wood tone.
    x, h, z = m.base.T
    a, b, c = m.mid.T
    dx, dy, dz = m.span.T
    m.shade((h > .3), 1.13)
    m.round(h > .3, .34)
    m.rgb[(m.rgb[:, 0] < 46) & (h < .31)] = [89, 71, 52]
    for s in (-1, 1):
        face = (c * s > .185) & (abs(dx - .1) < .008) & (dy < .1)
        wall = (abs(c - s * .185) < .01) & (dx > .4) & (abs(dy - .31) < .015)
        if len(np.unique(m.mid[face], axis=0)) == 6 and wall.any():
            m.p[wall, 1] = h[wall] * .26
            m.rgb[face] = [125, 100, 73]
            lower = face & (b < .15)
            shift = np.sign(a) * (abs(a) > .06)
            m.p[lower, 0] = (.14 * shift + (x - a) * 1.4)[lower]
            m.p[lower, 1] = (.163 + (h - b) * .87)[lower]
            m.p[lower, 2] = (.194 * s + (z - c) * 2.28)[lower]
            uprights = face & ~lower
            m.p[uprights, 0] = (.185 * shift + (x - a) * .45)[uprights]
            m.p[uprights, 1] = (.187 + (h - b) * 3.18)[uprights]
            m.p[uprights, 2] = (.191 * s + (z - c) * 2.64)[uprights]
        end = (a * s > .211) & (abs(b - .11) < .012) & (dz > .08)
        wall = (abs(a - s * .2) < .008) & (abs(dy - .31) < .015)
        grip = (a * s > .21) & (abs(b - .255) < .01) & (dz > .15)
        if len(np.unique(m.mid[end], axis=0)) == 2 and wall.any() and grip.any():
            m.p[wall, 1] = h[wall] * .33
            m.p[end, 2] = (.13 * np.sign(c) + (z - c) * .92)[end]
            m.p[end, 1] = (.203 + (h - b) * 2.22)[end]
            m.p[end, 0] = (s * .205 + (x - a) * 2.75)[end]
            m.p[grip, 1] -= .062
            m.p[grip, 2] *= 1.24
            m.p[grip, 0] = (s * .205 + (x - a) * 2.76)[grip]
            m.rgb[end | grip] = [121, 95, 69]
            m.round(grip, .44)


def street(m):
    x, h, z = m.base.T
    a, b, c = m.mid.T
    dx, dy, dz = m.span.T
    l = m.layer
    up = m.n[:, 1]
    n = m.name
    if n == "ac":
        blades = (abs(c - .167) < .003) & (abs(a + .14) < .03) & (dy > .15)
        guard = (c > .177) & (a < 0) & (dz < .032)
        m.p[blades, 2] -= .008
        m.rgb[blades] = [49, 56, 59]
        m.p[guard, 1] -= (.57 * (h - b) * (dy < .03))[guard]
        m.p[guard, 0] -= (.62 * (x - a) * (dx < .03))[guard]
        m.shade(guard, 1.17)
        m.shade(h < .068, .65)
        m.round((abs(x) > .39) & (h > .075), .28)
    elif n == "barrow":
        tray = (b > .55) & (l == 30)
        taper = sat((z + .28) / .7)
        m.p[tray, 0] *= (1 - .26 * taper)[tray]
        m.p[tray, 1] += (.013 * taper * sat((h - .45) / .27))[tray]
        m.shade(tray, .99 + .21 * up + .2 * (h > .7))
        m.round(tray & (h > .7), .52)
    elif n == "bench":
        seat = (l == 22) & (b < .52)
        m.round(l == 22, .45)
        m.p[seat, 1] -= (.006 * sat((abs(x) - .74) / .055))[seat]
        m.shade(l == 22, 1.04 + .10 * up + .07 * np.sin(29 * c))
        m.shade(l == 30, 1.38)
    elif n == "bikerack":
        bend = (h > .396) & (abs(z) > .17)
        m.p[bend, 2] -= (.012 * np.sign(z) * sat((h - .415) / .045))[bend]
        m.round(bend, .62)
        m.shade(h < .061, 1.45)
        m.shade(bend, 1.12 + .12 * up)
    elif n == "bin":
        mouth = (abs(b - .64) < .02) & (c > .25)
        opening = mouth & (dy < .14)
        m.rgb[opening] = [19, 24, 26]
        m.shade(mouth & ~opening, .63)
        m.p[opening, 2] -= .003
        m.p[mouth & ~opening, 2] -= .004
        foot = h < .075
        m.p[foot, 0] *= .925
        m.p[foot, 2] *= .925
        m.shade(foot, .68)
        m.shade(h > .78, .8 + .15 * up)
    elif n == "blockwall":
        screen = (abs(b - 1.036) < .016) & (abs(a) < .8) & (dy < .11)
        panel = (abs(b - 1.036) < .016) & (abs(a) < .8) & (dz < .018)
        m.p[screen, 2] *= .89
        m.p[panel, 2] *= .92
        m.shade(screen, .48)
        m.shade(l == 50, 1 + .062 * np.cos(8 * a + 17 * b))
        m.shade(h > 1.528, .94 + .13 * up)
    elif n == "board":
        art = (dx < .59) & (dy > .12) & (abs(c) > .04)
        m.p[art, 2] -= .006 * np.sign(c[art])
        m.shade(art & (b < .23), .75)
        m.shade(abs(a) > .27, 1.18)
        m.round(abs(x) > .285, .31)
    elif n == "compost":
        heap = l == 48
        m.p[heap, 1] *= (.864 + .081 * np.sin(x * 22 + 18 * z))[heap]
        m.p[heap, 2] *= .88
        m.shade(heap, 1.15 + .34 * up + .15 * np.sin(x * 31))
        m.shade(~heap, .67 + .46 * sat(h / .61))
    elif n == "cone":
        band = (abs(b - .29) < .016) | (abs(b - .46) < .015)
        m.p[band, 0] *= 1.026
        m.p[band, 2] *= 1.026
        m.rgb[band] = [215, 219, 209]
        m.shade(h < .071, .63 + .17 * up)
        cap = (h > .665) & (up > .65)
        m.rgb[cap] = [36, 29, 23]
        m.round((h < .071) | (h > .62), .42)
        edge = (h < .012) & (abs(x) > .2) & (abs(z) > .2)
        m.p[edge, 0] *= .963
        m.p[edge, 2] *= .963
    elif n == "crate":
        crate(m)
    elif n in {"span", "longspan", "drop"}:
        # Poles share the same socket elevations at both ends. Only shape
        # the free span. The low service feed must stay below the HV runs.
        t = sat(1 - (z / max(abs(z).max(), .01)) ** 2)
        if n == "drop":
            m.p[:, 1] -= .017 * t ** 2
            m.shade(h < 1, 1.27 + .44 * t)
        else:
            m.p[:, 1] += (.077 * np.cos(8.4 * a) + .045 * np.sin(6 * b)) * t
            m.p[:, 0] += .031 * t * np.sin(13 * a)
            m.rgb[:] = np.maximum(m.rgb, [31, 34, 35])
            m.shade(h < 5.2, 1.15)
    elif n == "drum":
        hoop = (abs(b - .305) < .016) | (abs(b - .605) < .016)
        m.p[hoop, 1] -= .33 * (h[hoop] - b[hoop])
        m.rgb += [18, 21, 23] * sat((.62 - h) / .52)[:, None]
        m.shade(hoop, 1.25 + .29 * up + .14 * np.sign(h - b))
        m.round(hoop, .41)
    elif n == "firewood":
        log = (dx < .2) & (dy < .2) & (dz > .43) & (dz < .65) & (b < .97) & (abs(a) < .9)
        grain = np.sin(24 * a + 28 * b + 7 * c)
        turn = grain * .27
        m.p[log, 2] += (.052 * grain - .046 * np.sign(z))[log]
        m.p[log, 0] += ((h - b) * turn + (x - a) * .09 * grain)[log]
        m.p[log, 1] -= ((x - a) * turn + .015 * (z - c) * grain)[log]
        m.shade(log, .86 + .23 * grain + .22 * (l == 22))
        m.shade((h > .94) & ~log, 1.12)
    elif n == "greenhouse":
        glass = l == 41
        vent = glass & (b > 4) & (c > 1) & (c < 2)
        m.p[vent, 1] += (.19 * sat((x - .04) / .93))[vent]
        m.rgb[glass] *= [.83, .98, 1.1]
        m.shade(glass, .84 + .17 * sat(h / 3.9) + .05 * np.sin(4.9 * c))
        m.shade(l == 30, 1.14)
        m.shade(l == 1, .77 + .24 * up)
    elif n == "grill":
        hood = (b > .95) & (dy > .19)
        m.shade(hood, 1.35 + .22 * up)
        m.p[hood, 1] += .009 * sat((z[hood] + .29) / .5)
        m.shade((b > .89) & (b < .955) & (l != 22), 1.53)
        m.rgb[l == 22] *= [1.10, 1.06, .97]
    elif n == "guardrail":
        rail = (dx > 3.8) & (h > .51) & (h < .89)
        trough = sat(1 - abs(h - .70) / .065)
        m.p[rail, 2] -= (.018 * trough)[rail]
        m.shade(rail, .95 - .2 * trough + .19 * up)
        bolt = (dz < .024) & (c > .09)
        m.p[bolt, 2] -= .013
        m.p[bolt, 1] -= .35 * (b[bolt] - .70)
        m.shade(bolt, .46)
    elif n == "kanji":
        sign = (dy > 2.1) & (dx > .36)
        m.p[sign, 2] *= .91
        m.shade(sign, 1.18)
        m.shade(a > .2, 1.38)
        m.shade((dx < .07) & (dy > 2), .83)
    elif n == "lamp":
        shaft = (dy > 3.6) & (dx < .24)
        m.p[shaft, 0] += .14 * (x[shaft] - a[shaft])
        m.p[shaft, 2] += .14 * (z[shaft] - c[shaft])
        m.shade(shaft, .74)
        m.shade((b > 4.77) & (c > .3), .73 + .52 * (dy < .04))
        m.shade(l == 14, 1.2)
    elif n == "meter":
        glass = (abs(b - .42) < .012) & (abs(dx - .22) < .014)
        lip = (abs(b - .42) < .012) & (abs(dx - .26) < .014)
        m.p[glass, 2] -= .004
        m.p[lip, 2] -= .003
        m.rgb[glass] = [72, 105, 117]
        m.shade(lip | ((c > .1) & (dx > .393) & (dx < .41)), .46)
        m.shade((a < -.185) & (dy < .09), 1.38)
    elif n == "mirror":
        face = l == 0
        shine = (abs(a + .13) < .02) & (abs(b - 2.105) < .02)
        m.p[shine, 2] -= .075
        mix = sat(.47 + 2.1 * (h - 1.97) + m.n[:, 1] * .28)
        m.rgb[face] = ([93, 95, 94] + mix[:, None] * [66, 102, 123])[face]
        m.shade((l == 30) & (h > 1.5) & (z < .16), .81)
    elif n == "pole":
        arm = (dx > .9) & (b > 6.5)
        m.p[arm, 1] += .19 * (h[arm] - b[arm])
        m.shade(arm, .68)
        m.shade((l == 30) & (b > 6.7) & (dx < .15), 1.54)
        saddle = (abs(a - .15) < .015) & (abs(b - 4.91) < .02) & (dz < .12)
        m.p[saddle & (z > 0), 2] = .795
        m.p[saddle & (z > 0), 0] += .05
        m.shade((b < 5) & (c > .68), .70)
        m.shade(l == 26, .85 + .18 * sat(h / 5))
    elif n == "postbox":
        slot = (abs(b - .995) < .014) & (dx < .19)
        plate = (abs(b - .793) < .018) & (abs(dx - .18) < .01)
        m.rgb[slot] = [24, 17, 16]
        m.p[slot | plate, 2] -= .003
        m.shade((h > 1.155) & (b > 1.22), 1.24 + .15 * up)
        m.shade((b > 1.02) & (b < 1.155), .72)
        m.shade(plate, 1.17)
    elif n == "rock":
        wet = sat((.21 - h + .046 * np.sin(17 * x + z * 7)) / .18)
        m.p[:, 1] -= np.maximum(0, .56 * x + .35 * z + h - .54) * .76
        m.p[:, 1] -= .033 * wet
        m.rgb *= [1.05, 1.04, 1.02] + wet[:, None] * [-.29, .1, -.35]
        m.shade(h > .24, 1.02 + .13 * up)
    elif n == "shutter":
        slat = (b > .11) & (b < 2.15) & (dy < .1) & (dx > 3.56)
        m.p[slat, 2] += .009 * np.sign(h[slat] - b[slat])
        m.rgb[slat] = .76 * m.rgb[slat] + [33, 36, 37]
        m.shade(slat, 1 + .13 * up + .08 * np.sign(h - b))
        m.shade(abs(a) > 1.86, 1.12)
        m.shade((b < .16) & (b > .03), .59)
    elif n == "signal":
        head = (a > .39) & (b > 4.27)
        lens = head & (abs(dx - .20) < .012) & (dz < .034)
        ring = head & (abs(dx - .24) < .012) & (dz < .033)
        m.rgb[ring] = [35, 43, 44]
        for center, colour in ((.675, [56, 155, 118]), (1.025, [196, 126, 47]), (1.375, [168, 49, 37])):
            m.rgb[lens & (abs(a - center) < .03)] = colour
        m.shade(head & ~lens & ~ring, .46 + .17 * np.maximum(up, 0))
        m.p[head & (dz > .22) & (dx < .05), 1] -= .023 * sat((z[head & (dz > .22) & (dx < .05)] - .08) / .24)
        m.shade((dx > 1.8) & (b > 4), .72)
    elif n == "stairs":
        nose = l == 2
        m.p[nose, 0] += .022 * sat((5.96 - x[nose]) / .3)
        m.shade(nose, 1.61 + .23 * up)
        m.shade((l == 26) & (abs(z) > 1.22), .8 + .18 * up)
        m.shade(l == 10, .88 + .25 * up)
    elif n == "stonefence":
        beam = (dx > 3.75) & (b > .5)
        m.p[beam, 2] *= .88
        m.shade(beam, .87 + .16 * up)
        m.shade((h > .87), 1.12 + .11 * up)
        m.shade((h < .33), .82 + .13 * np.cos(6.9 * x) + .14 * sat(h / .28))
    elif n == "toolshed":
        front = (z > .84) & (h < 2.16) & (abs(x) < .95)
        m.rgb[:] = m.rgb * .85 + [25, 29, 33]
        m.shade(front, 1.25 + .08 * np.cos(21 * x))
        m.shade((h > 2.16) & (h < 2.31), .75)
        m.p[front, 2] += .017 * np.sin(31 * x[front])
        m.shade((h > 2.36), 1 + .14 * up)
    elif n == "vending":
        product = (c > .36) & (dx < .11) & (b > .86)
        shelf = (c > .36) & (dx > .83) & (dy < .035)
        dispenser = (abs(b - .183) < .014) & (abs(dx - .64) < .024)
        m.p[product, 2] -= .007
        m.p[dispenser, 2] -= .009
        m.shade(product, .95 + .1 * np.sin(28 * a))
        m.shade(shelf, .78)
        m.shade(h > 1.79, .76)
        m.shade((abs(b - .558) < .03) & (a < 0), 1.29)
        m.shade(dispenser, .64)
    elif n == "wheelie":
        lid = (b > 1.01) & (dz > .5)
        m.p[lid, 1] += .021 * sat((z[lid] + .31) / .62)
        m.shade(lid, 1.2 + .16 * up)
        m.shade((b > .94) & (b < 1.01), .66)
        hub = (abs(b - .1) < .03) & (dy < .12)
        m.shade(hub, 2.18)
        m.shade((b < .15) & ~hub, .82)


def bake(path):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    total = np.zeros(4, dtype=int)
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for index, part in enumerate(doc["meshes"][node["mesh"]]["primitives"]):
            mesh = Part(path, data, doc, size + 28, node, part, index)
            if ".impostor." in path.name:
                # Crossed distant sheets must stay flat and retain their
                # original projected coverage when the LODs cross-fade.
                scale = {"bush": .98, "tree": 1.03, "maple": 1.15, "cherry": 1.02}
                mesh.rgb *= scale[mesh.name]
            elif mesh.name in GARDEN:
                garden(mesh)
            elif mesh.name in SHOPS | BLOCKS:
                buildings(mesh)
            elif mesh.name in FABRIC:
                canvas(mesh)
            else:
                street(mesh)
            total += mesh.finish()
    return data, total


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--only", nargs="+")
    cli.add_argument("--check", action="store_true", help="compare with a prior bake without writing")
    args = cli.parse_args()
    if args.output.resolve() == args.source.resolve():
        cli.error("retain a separate pre-finish export directory")
    args.output.mkdir(parents=True, exist_ok=True)
    names = SHOPS | BLOCKS | FABRIC | GARDEN | STREET
    for name in sorted(names if not args.only else names.intersection(args.only)):
        for path in sorted(args.source.glob(name + ".*glb")):
            try:
                data, counts = bake(path)
            except Exception as error:
                raise RuntimeError(path) from error
            out = args.output / path.name
            if args.check:
                assert out.read_bytes() == data, out
            elif not out.exists() or out.read_bytes() != data:
                tmp = out.with_suffix(".refining")
                tmp.write_bytes(data)
                tmp.replace(out)
            print(path.name, *counts)


if __name__ == "__main__":
    main()
