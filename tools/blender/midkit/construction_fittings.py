"""Fit the active Construction kit after workshop.py and stone_finish.py.

Supply the untouched post-workshop construction/ directory and a separate
destination. Only active base meshes and their distance chain are processed.
The disabled, oversized legacy *.pc exports are not the Medium/High models.
Vertex/index order is invariant so the original baked AO remains addressable.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'islandkit'))
from harbour import accessor

KIT = """bag barrier blocks box_blue box_green box_red cabins cone core crane
drums fence formwork frame framebay genset gravel hoarding ibc lamp lights
mixer pallet pedbar pilewall pipes precast rebar sand sandbags scaffold scafstack
sign silo skip spoil spool timber tower tower2 tplate vault wrap""".split()


def read(path):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + length])
    (mesh,) = doc['meshes']
    (prim,) = mesh['primitives']
    get = lambda i: accessor(doc, data, 28 + length, i)
    streams = {k: get(i) for k, i in prim['attributes'].items()}
    return data, streams, get(prim['indices']).reshape(-1, 3)


def parts(position, tri):
    # Find connected surfaces across split normals. Each piece shares one
    # transform even where its body is split into many different UV charts.
    ids = np.unique(position, axis=0, return_inverse=True)[1].ravel()
    corners = ids[tri]
    link = np.arange(ids.max() + 1)
    while True:
        old = link
        low = link[corners].min(axis=1)
        link = link.copy()
        for k in range(3):
            np.minimum.at(link, corners[:, k], low)
        link = link[link]
        if (link == old).all():
            break
    labels = np.unique(link[ids], return_inverse=True)[1].ravel()
    lo = np.full((labels.max() + 1, 3), np.inf)
    hi = -lo
    np.minimum.at(lo, labels, position)
    np.maximum.at(hi, labels, position)
    return labels, (lo + hi) / 2, hi - lo


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


def bend_normals(p, q, n, tri):
    """Rotate the original smooth normals by the deformation of each fan."""
    def fan(points):
        a, b, c = points[tri].transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        sums = np.zeros_like(p)
        for i in range(3):
            np.add.at(sums, tri[:, i], normal)
        return unit(sums)
    a, b = fan(p), fan(q)
    v = np.cross(a, b)
    return unit(n + np.cross(v, n) + np.cross(v, np.cross(v, n)) /
                np.maximum(.25, 1 + (a * b).sum(1, keepdims=True)))


def saturate(x):
    return np.clip(x, 0, 1)


def earth_charts(position, tri, source):
    """Relax the existing UV islands over the excavated surface.

    Fit a rigid transform in each face's tangent plane, then reconcile
    shared UVs by area-weighted least squares. Keep authored seam splits
    and chart handedness. These small mounds have fewer than 500 vertices.
    """
    uv = source.astype(float)
    edges = position[tri[:, 1:]] - position[tri[:, :1]]
    tangent = np.linalg.cholesky(edges @ edges.transpose(0, 2, 1))
    gradient = np.linalg.inv(tangent)
    winding = np.sign(np.linalg.det(uv[tri[:, 1:]] - uv[tri[:, :1]]))
    stencil = np.zeros((len(tri), 2, len(uv)))
    for i in range(2):
        stencil[np.arange(len(tri)), i, tri[:, 0]] = -1
        stencil[np.arange(len(tri)), i, tri[:, i + 1]] = 1
    weight = np.sqrt(np.linalg.det(tangent))[:, None, None]
    solve = np.linalg.pinv((weight * (gradient @ stencil)).reshape(-1, len(uv)))
    for _ in range(8):
        left, _, right = np.linalg.svd(gradient @ (uv[tri[:, 1:]] - uv[tri[:, :1]]))
        left[:, :, 1] *= (np.linalg.det(left @ right) * winding)[:, None]
        uv = solve @ (weight * (left @ right)).reshape(-1, 2)
    jac = gradient @ (uv[tri[:, 1:]] - uv[tri[:, :1]])
    assert (np.linalg.det(jac) * winding > 0).all() and np.linalg.cond(jac).max() < 1.4
    return uv


def fit(name, streams, tri, far):
    p = streams['POSITION'].astype(float)
    n = streams['NORMAL'].astype(float)
    uv = streams['TEXCOORD_0']
    tint = streams['COLOR_0']
    code = tint[:, 3]
    rgb = tint[:, :3].astype(float)
    q = p.copy()
    ids, centres, sizes = parts(p, tri)
    center, size = centres[ids], sizes[ids]
    cx, cy, cz = center.T
    dx, dy, dz = size.T
    x, y, z = p.T
    nx, ny, nz = n.T
    ax, az = abs(x), abs(z)
    v = p - center
    grain = np.sin(11.4 * x + 8.6 * z - 3.6 * y) * np.cos(13.3 * z + 6.1 * y)
    key = np.sin(cx * 13.27 + cy * 17.8 + cz * 41.1)
    lum = rgb @ [.27, .59, .14]

    def coat(mask, colour, weight):
        w = np.broadcast_to(weight, lum.shape)[mask, None]
        target = np.broadcast_to(colour, rgb.shape)[mask]
        rgb[mask] += (target - rgb[mask]) * w

    def tone(mask, gain):
        rgb[mask] *= np.broadcast_to(gain, lum.shape)[mask, None]

    def stretch(mask, gain):
        q[mask] += v[mask] * (np.broadcast_to(gain, q.shape)[mask] - 1)

    if name == 'bag':
        # Raise the load-bearing corners and drop the throat between them.
        body = (dx > .6) & (dz > .6)
        top = body & (y > .91) & (np.hypot(x, z) < .2)
        throat = body & (y > .68) & ~top
        corner = saturate((np.minimum(ax, az) - .12) / .22)
        q[throat, 1] += ((corner * .123 - .066) * saturate((y - .66) * 6))[throat]
        q[top, 1] = .777
        q[top, 0] += .092
        q[top, 2] -= .051
        folds = (corner * .078 - .024) * np.cos(8 * y + 2 * x)
        q[body, 0] += (x * folds)[body]
        q[body, 2] -= (z * folds)[body]
        loop = ~body
        # Weld the two ribbon ends to the bridge in each loaded corner.
        # LOD1 has just the two legs, so they return to a common apex.
        for k in np.unique(ids[loop]):
            members = ids == k
            foot = members & (y < .93)
            leg = foot.any()
            for along_x in (False, True):
                section = members & ~foot & ((ax > az) == along_x)
                if not section.any():
                    continue
                values = (ax - az if along_x else az - ax) if leg else y
                side = np.sign(values[section] - values[section].mean())
                if far:
                    outer = inner = .339 + .009 * side
                else:
                    outer, inner = .408 + .024 * side, .251 - .023 * side
                q[section, 0] = np.sign(x[section]) * (outer if along_x else inner)
                q[section, 2] = np.sign(z[section]) * (inner if along_x else outer)
                q[section, 1] = 1.103 + .037 * side + .005 * np.sign(x[section] * z[section])
            if leg:
                large = ax[foot] > az[foot]
                side = np.sign(abs(ax[foot] - az[foot]) - abs(ax[foot] - az[foot]).mean())
                outer, inner = .433 + .021 * side, .307 - .022 * side
                q[foot, 0] = np.sign(x[foot]) * np.where(large, outer, inner)
                q[foot, 2] = np.sign(z[foot]) * np.where(large, inner, outer)
                q[foot, 1] = .665 + .009 * side
        coat(loop, [94, 81, 57], .74)
        coat(body, [211, 205, 188], .22 + .14 * grain)
        tone(throat, .83 + .21 * corner)
        coat(top, [158, 125, 78], .86)
    elif name == 'barrier':
        shell = (dy > .85) & (dx > .8)
        # Move the plastic moulding back with its reflector, leaving the
        # reflective face just proud of the recessed sloping land.
        band = (dx > .68) & (dy < .26) & (cy > .5)
        q[shell, 2] -= (np.sign(z) * .011 * saturate((y - .2) * 6))[shell]
        q[band, 2] -= (np.sign(z) * .012)[band]
        n[shell, 0] += (.32 * np.sign(v[:, 0]) * (1 - abs(nx)))[shell]
        tone(shell, .92 + .09 * ny + .07 * grain)
        tone(band, .94 + .06 * (y > .7))
        coat((y < .12) & (code != 0), [105, 83, 61], .28 + .13 * grain)
    elif name == 'blocks':
        aperture = (code == 0) & (az > .39)
        stud = (dx < .4) & (dz > .2)
        q[aperture, 2] = np.sign(z[aperture]) * (.4 + (az[aperture] - .4) * .38)
        coat(aperture, [45, 39, 33], .7)
        tone(~aperture, .94 + .084 * grain + .051 * key)
        tone(stud, .89 + .08 * key + .13 * ny)
        uv[code == 104] *= .76
        n[~aperture, 0] += .052 * grain[~aperture]
    elif name.startswith('box_'):
        rib = (dx > 5.5) & (dy > 2)
        post = (dx < .22) & (dy > 2) & (az > 1.02)
        seal = (x > 2.94) & (az < .06) & (y > .15) & (y < 2.45)
        roof = (y >= 2.5) & (ax < 2.94) & (az < 1.14)
        rod = (cx > 3.03) & (dy > 2)
        # Trapezoidal presses: broaden the flats and put the return in shade.
        phase = np.mod((x + 2.87) * (13 / 5.74) + .01, 1) - .01
        q[rib, 0] += (.021 * np.sin(np.pi * 5 * phase) * ((phase > .15) & (phase < .9)))[rib]
        valley = saturate((1.2 - az) / .042)
        q[rib, 2] -= (.026 * np.sign(z) * valley)[rib]
        tone(rib, 1.04 - .084 * valley + .03 * grain)
        tone(post, .73)
        tone(seal, .42)
        q[seal, 0] -= .016
        coat(rod, [121, 126, 123], .72 if name == 'box_blue' else .51)
        if name == 'box_red':
            coat(roof & (code == 255), [178, 118, 96], .38 + .12 * grain)
            coat((x > 2.84) & (az > 1.02) & (y < 1.35), [133, 112, 89], .22 + .21 * grain)
        else:
            tone(roof, .92 + .04 * key)
    elif name == 'cabins':
        glazing = code == 80
        q[glazing, 2] -= np.sign(z[glazing] + 1) * .004
        coat(glazing, [63, 87, 104], .42)
        deck = (y > 3.23) & (y < 3.41) & (z >= 2)
        tone(deck, .80 + .23 * ny + .053 * key)
        tone((code == 151) & (y < 2), .88 + .08 * key)
    elif name == 'cone':
        sleeve = (code == 8) & (rgb[:, 2] > 130)
        lip = (y > .73)
        q[lip, 0] *= 1.11
        q[lip, 2] *= 1.11
        coat(lip & (ny > .74), [54, 29, 22], .85)
        coat(sleeve, [241, 236, 219], .66)
        # A fine coated sleeve over the dirtier matte plastic.
        code[sleeve] = 120
        uv[sleeve] *= 2.2
        n[lip, 1] += .34
        n[y < .056, 1] += .27 * (y[y < .056] > .025)
        tone(y < .055, .77 + .22 * grain)
    elif name == 'core':
        slab = (code == 128) & (dx > .9)
        holes = (dx < .13) & (code == 128)
        # Use form-cast stone on the pour, not the green wall-panel layer.
        code[slab] = 40
        uv[slab, 0] = x[slab] * .52 + .09 * key[slab]
        uv[slab, 1] = -y[slab] * .47
        coat(slab, [172, 166, 155], .61)
        tone(slab, .99 + .055 * grain + .043 * key)
        q[holes, 2] = np.sign(z[holes]) * .1515
        coat(holes, [55, 50, 47], .94)
        q[slab, 0] += (np.sign(v[:, 0]) * .003)[slab]
    elif name == 'crane':
        # Thicken the lattice perpendicular to each bar's principal axis.
        # The mesh optimizer may merge parts in LOD1, so skip large groups.
        for k, span in enumerate(sizes):
            if max(span) < 1.1 or max(span) > 4.6 or sorted(span)[1] < .62:
                continue
            mask = ids == k
            points = v[mask]
            axis = np.linalg.svd(points, full_matrices=False)[2][0]
            radial = points - (points @ axis)[:, None] * axis
            if np.max(np.linalg.norm(radial, axis=1)) < .16:
                q[mask] += radial * (.36 if far else .23)
                coat(mask, [212, 147, 41], .29)
        tone((y > 42) & (x < -1), 1.08 + .05 * key)
    elif name == 'drums':
        drum = (y > .149) & (code != 88)
        slot = (x > 0).astype(int) + 2 * (z > 0)
        base = np.array([[56, 89, 118], [121, 129, 123], [156, 76, 51], [206, 148, 42]])[slot]
        rust = saturate((.41 + .07 * np.sin(12 * x + 7 * z) - y) * 4)
        coat(drum & (code != 0), base, .54)
        coat(drum & (code != 0), [116, 72, 47], rust * (.23 + .19 * grain))
        bead = drum & ((abs(y - .46) < .02) | (abs(y - .74) < .02))
        tone(bead, 1.19)
        bungs = drum & (code == 0) & (dy < .04)
        angle = (slot + 1) * 1.34
        a, b = x - np.sign(x) * .52, z - np.sign(z) * .5
        q[bungs, 0] += (a * (np.cos(angle) - 1) - b * np.sin(angle))[bungs]
        q[bungs, 2] += (a * np.sin(angle) + b * (np.cos(angle) - 1))[bungs]
    elif name == 'fence':
        vertical = (dy > 1.4) & (dx < .032)
        horizontal = (dx > 1.4) & (dy < .033)
        shrink = .43 if far else .62
        stretch(vertical, [shrink, 1, shrink])
        stretch(horizontal, [1, shrink, shrink])
        coat(vertical | horizontal, [98, 106, 104], .78 if far else .54)
        tone((dy > 1.8) & ~vertical, 1.1)
    elif name == 'formwork':
        board = (dy > 2.7) & (dx > .55)
        q[board, 2] -= .016
        coat(board, [136, 91, 47], .42 + .13 * key)
        tone((code == 120) & ~board, .89 + .085 * key)
        coat((y < .12) & (az > .6), [83, 75, 64], .57)
    elif name in ('frame', 'framebay'):
        column = (dy > 2.1) & (dx < .35) & (dz < .35)
        deck = (ny > .75) & (dy < .13) & (dx > 1)
        coat(column, [120, 67, 50], .52)
        tone(ny < -.68, .72)
        tone(deck, .93 + .09 * key)
        if name == 'frame':
            uv[code == 151, 0] *= 1.55
        else:
            coat((y < .14), [85, 78, 69], .5)
    elif name == 'genset':
        slat = (dx > .5) & (dx < .61) & (dy < .08) & (cx < -.5)
        q[slat, 2] -= (np.sign(z) * (y - cy) * .42)[slat]
        coat(slat, [181, 126, 38], .74)
        vent = (cx < -.5) & (dy > .67) & (dy < .75)
        coat(vent, [38, 34, 32], .89)
        coat((cx > .42) & (cy > .94) & (cy < 1.25) & (cz > .48), [60, 65, 62], .27)
    elif name == 'gravel':
        # Small crushed flakes settle beside larger angular chips.
        size_order = np.argsort(sizes[:, 0])
        large = size_order[16:]
        for k in size_order[:16]:
            distance = np.linalg.norm(centres[k] - centres[large], axis=1)
            anchor = centres[large[distance.argmin()]]
            gap = centres[k] - anchor
            target = anchor + gap * min(1, .25 / max(.01, distance.min()))
            mask = ids == k
            q[mask, 0] += target[0] - centres[k, 0]
            q[mask, 2] += target[2] - centres[k, 2]
        small = saturate((.244 - dx) * 9)
        q[:, 1] *= (1 - small * .54) * (1 + .2 * grain)
        q[:, 0] += v[:, 2] * key * .46
        q[:, 2] -= v[:, 2] * (.22 + .26 * small)
        coat(y < .019, [102, 80, 57], .74)
        tone(y > .018, .95 + .17 * grain + .08 * key)
    elif name == 'hoarding':
        board = (dx > .92) & (dx < 1.05)
        q[board, 1] += (.015 * np.sin(cx * 5.3) * saturate(1 - abs(y - 1.12)))[board]
        tone(board, .94 + .085 * key - .19 * (abs(nx) > .3))
        foot = (y < .222) & (z > .055)
        coat(foot, [123, 117, 103], .65 + .15 * grain)
        tone(foot, .74 + 1.38 * y)
        coat((y > 2.29) & (ax > 1.94), [139, 99, 66], .56)
    elif name == 'ibc':
        cage = (code == 24) & (cy > .19)
        tank = (dy > .85) & (dx > 1)
        coat(cage, [120, 127, 126], .71)
        coat(tank, [211, 209, 187], .63)
        tone(tank, .94 + .055 * grain + .05 * y)
        tone(y < .179, .67 + .25 * ny)
        valve = (z > .42) & (abs(x - .3) < .08) & (abs(y - .28) < .08)
        q[valve, 2] -= .013
        coat(valve, [149, 68, 43], .65)
    elif name == 'lamp':
        face = (y > 7.9) & (z > .242)
        reflector = (cy > 7.94) & (cz > .08)
        tone(reflector & ~face, .67 + .26 * ny)
        coat(face, [238, 231, 197], .53)
        q[face, 2] -= .003
        tone((y > 1.46) & (y < 7.6), .91 + .08 * grain)
        coat((y > 1.5) & (dy < .2) & (dx < .48), [90, 95, 94], .66)
    elif name == 'lights':
        lamp = y > 1.47
        hood = lamp & (z > .175)
        # Bias the return upward; the lower half of the old cylindrical
        # shade was masking the lenses from a player's eye height.
        local = y - (2.17 - .27 * np.round((2.17 - y) / .27))
        q[hood, 2] += (.016 + .78 * local)[hood]
        coat(hood, [46, 50, 49], .87)
        lens = lamp & (abs(z - .155) < .003)
        for height, colour in ((2.17, [180, 49, 30]), (1.9, [237, 157, 30]), (1.63, [49, 137, 86])):
            coat(lens & (abs(y - height) < .101), colour, .76)
        tone((cy < .84) & (cy > .69), .58)
    elif name == 'mixer':
        axis = unit(np.array([[0., .72, .62]]))[0]
        t = (p - [0, .82, 0]) @ axis
        spoke = p - [0, .82, 0] - t[:, None] * axis
        r = np.linalg.norm(spoke, axis=1)
        rim = (t > .30) & (r > .26) & (r < .295)
        inset = (t > .31) & (r < .245)
        q[rim] -= (.008 if far else .045) * spoke[rim]
        # The dark back plate closes the opening. Leave enough cover for
        # grazing views and support the deeper lip with a near-view collar.
        q[inset & (t > .36)] += (.006 if far else .043) * spoke[inset & (t > .36)]
        coat(inset, [31, 28, 26], .79)
        coat(rim, [128, 111, 87], .62)
        n[rim] += unit(spoke)[rim] * .37
        tone((ax > .428) & (y > .58), .78)
    elif name == 'pallet':
        load = (code == 199)
        belt = (code == 120) & (y > .14)
        q[load, 1] += (.006 * key - .006 * saturate(1 - abs(ax - .3) * 6))[load]
        q[belt, 2] *= .969
        tone(load, .91 + .064 * key + .068 * grain - .19 * (ny < -.25))
        tone(y < .146, .83 + .17 * ny)
        coat(belt, [60, 66, 66], .72)
    elif name == 'pedbar':
        # Shift the reflector and its graphic as one behind the post face.
        board = (dy > .32) & (dy < .42)
        q[board, 2] -= .009
        tone(board, .94 + .035 * grain)
        foot = y < .26
        coat(foot, [94, 85, 73], .17 + .26 * (.5 + .5 * grain))
        tone((dx < .04) & (cy < .61), .83)
    elif name == 'pilewall':
        web = (dy > 6) & (z < .215)
        channel = np.round((x + 4) * 13 / 8 - .66)
        patina = np.sin(4 * channel + 1.8 * np.sin(y + channel))
        # Leave the flanges bearing against the continuous front waler.
        q[web & (z > .17), 0] += (.035 * np.cos(channel * np.pi))[web & (z > .17)]
        coat(web, [88, 84, 76], .23 + .14 * patina)
        tone(web, .78 + .17 * (z > .16) + .088 * patina)
        coat(y < -3.6, [101, 65, 40], saturate((-y - 3.2) / 4) * (.38 + .22 * grain))
    elif name == 'pipes':
        # Roll the front arris with radial normals, leaving the support
        # diameter and exact pipe centres alone.
        for cx0, cy0 in ((-1.13, .66), (0, .66), (1.13, .66), (-.565, 1.63), (.565, 1.63)):
            radial = np.column_stack([x - cx0, y - cy0, z * 0])
            r = np.linalg.norm(radial, axis=1)
            ring = (code == 104) & (r < .562) & (az > 1)
            bore = ring & (r < .46)
            roll = unit(radial) * np.where(bore, -.52, .34)[:, None]
            n[ring & (abs(nz) > .6)] += roll[ring & (abs(nz) > .6)]
            tone(bore & (abs(nz) < .5), .66 + .12 * grain + .08 * nz)
            tone(ring & (abs(nz) > .6), .87 + .046 * grain)
        chock = (code == 88) & (ax > 1.44) & (y > .12)
        q[chock, 0] -= np.sign(x[chock]) * .123
        coat(code == 88, [134, 92, 52], .56)
    elif name == 'precast':
        spacer = (dx < .28) & (dz > 1)
        tone(spacer, .89 + .18 * grain)
        coat(spacer, [127, 88, 55], .67)
        beam = (code == 104) & (dx > 1.8)
        cut = beam & (abs(nx) > .74)
        tone(beam, .91 + .06 * key + .086 * ny)
        tone(cut, .9 + .12 * grain)
        uv[cut] *= .51
        tone((code == 104) & (dx < .13), .43)
        eye = (code == 215) & (cy > .737)
        q[eye, 1] -= .012
    elif name == 'rebar':
        stirrup = (cy > .21) & (cz < 0) & (dy < .06)
        q[stirrup, 1] = (cy + .62 * (y - cy))[stirrup]
        narrow_x = stirrup & (dx < .06)
        narrow_z = stirrup & (dz < .06)
        q[narrow_x, 0] = (cx + .7 * (x - cx))[narrow_x]
        q[narrow_z, 2] = (cz + .7 * (z - cz))[narrow_z]
        coat(stirrup, [100, 85, 70], .5)
        tone((dy > 1), 1.13 + .08 * grain)
    elif name in ('sand', 'spoil'):
        sand = name == 'sand'
        h = saturate(y / (1.62 if sand else 1.58))
        angle = np.arctan2(z, x)
        scar = saturate((np.cos(angle - (1.03 if sand else 2.26)) - .48) / .5)
        sweep = np.sin(h * np.pi)
        # A cut into one flank, a slumped berm below the bucket and an
        # off-centre crown. Keep the buried ring fixed at the terrain join.
        cut = scar * sweep * (.34 if sand else .43)
        q[:, 0] += (.36 if sand else -.27) * h ** 1.6 - cut * x
        q[:, 2] -= .18 * h ** 1.4 + cut * z
        q[:, 1] -= sweep * (.17 if sand else .29) * (.66 + .34 * np.sin(3 * angle + h * 5))
        low = (y > -.1) & (y < .45)
        q[low, 1] *= .68 if sand else .76
        q[:, 1] += sweep * grain * (.035 if sand else .073)
        tone(y > 0, .97 + grain * (.063 if sand else .14) - .095 * scar + .06 * h)
        coat(low, [117, 93, 71], (.48 if sand else .33) * (1 - h))
    elif name == 'sandbags':
        # Lower courses compact under load. Opposite corners are pinched
        # along the stitch line, with a different bias for every sack.
        h = y / 1.2
        twist = key * (.038 + saturate((cy - .8) * 4) * .076)
        q[:, 1] -= .071 * np.sin(np.pi * h)
        q[:, 1] += .018 * grain * np.sin(np.pi * h)
        q[:, 2] += twist * v[:, 0] + v[:, 2] * (.023 + .085 * abs(v[:, 0]))
        q[:, 0] -= twist * v[:, 2]
        tone(y >= 0, 1.08 + .094 * key - .095 * saturate(abs(v[:, 0]) * 4.5))
        uv[:, 1] += .094 * key + twist * x
    elif name == 'scaffold':
        brace = (dx > 3.5) & (dy > 1.2)
        toe = (dx > 3.5) & (cy > 2) & (cy < 2.2)
        coat(brace, [95, 106, 110], .86)
        coat((dx < .33) & (cx > 1.55) & (cz > .58), [158, 131, 78], .55)
        tone(toe, .76 + .13 * ny)
        tone((dy > 2.9), 1.15)
    elif name == 'scafstack':
        tube = (dx > 3.1) & (dz < .16) & (cz < 0)
        q[tube, 0] += (.055 * key)[tube]
        cap = tube & (abs(nx) > .8)
        coat(cap, [37, 42, 45], .97)
        tone(tube & ~cap, .8 + .1 * key + .1 * ny)
        tone(code == 88, .88 + .09 * key)
    elif name == 'sign':
        panel = (dx > 1.95) & (dy > 1.34)
        tone(panel & (nz < .6), .66 + .15 * ny)
        q[panel & (z < 0), 2] -= .022
        tone((cx != 0) & (cy < .26), .82 + .14 * grain)
    elif name == 'silo':
        body = (y > 4.48) & (np.hypot(x, z) < 1.66) & (y < 13.68)
        white = body & (rgb[:, 2] > .65 * rgb[:, 0])
        tone(white, .95 + .053 * np.sin(np.arctan2(z, x) * 5 + np.floor(y / 3)) + .034 * grain)
        coat((y > 1.93) & (y < 2.4), [111, 97, 80], .33)
        tone((y > 4.4) & (y < 4.65), .76)
    elif name == 'skip':
        rail = (y > 1.18) & ((az > .71) | (ax > 1.59))
        inner = rail & ((nz * z < -.29) | (nx * x < -.66) | (ny > .74))
        coat(inner, [136, 129, 113], .61 + .19 * grain)
        tone(rail, .95 + .1 * grain)
        n[rail, 1] += .29 * np.sign(y[rail] - 1.25)
        pin = (abs(cx) > 1.4) & (abs(cy - .78) < .03)
        q[pin, 2] -= .017 * np.sign(z[pin])
        coat(pin, [63, 54, 43], .77)
        broken = (code == 104) & (az < .71) & (ax < 1.45)
        q[broken, 1] += (.106 + .047 * key)[broken]
        tone(broken, 1.13 + .16 * grain)
    elif name == 'spool':
        chock = (y < .31) & (dx > .9) & (az > .4)
        q[chock, 0] *= 1.37
        q[chock, 2] *= .93
        cord = (code == 0) & (ax < .58)
        radius = np.hypot(y - .85, z)
        tone(cord, 1.16 + .32 * np.sin(37.84 * x + .72 * np.arctan2(y - .85, z)))
        q[cord, 0] += (.029 * np.sin(np.arctan2(y - .85, z)) * saturate((.56 - ax) * 10))[cord]
        tone((ax > .695) & (radius < .246), .69)
    elif name == 'timber':
        wood = (code == 88) | (code == 96)
        row = np.floor((cy - .1) / .165)
        board = np.floor((cz + 1.01) / .253)
        offset = np.sin(2.1 * row + 3.8 * board)
        tip = wood & (ax > 1.78)
        q[tip, 0] += (.063 * offset)[tip]
        coat(wood, [155, 121, 85], .32 + .19 * offset)
        end = wood & (abs(nx) > .78)
        tone(end, .91 + .125 * grain)
        uv[end, 1] += .36 * offset[end]
        belt = (code == 120) & (y > .89)
        q[belt, 1] -= .006
    elif name in ('tower', 'tower2'):
        underside = (ny < -.61) & (dx > .4) & (dz > .4)
        tread = (dx > 1.9) & (dy < .11) & (dz > .65) & (dz < .78)
        stringer = (dx < .39) & (dy > 3.2) & (dz > 8.5)
        tone(underside, .66)
        tone(tread & ~underside, .92 + .19 * ny + .04 * key)
        coat(stringer, [74, 72, 67], .7)
        q[tread, 1] += (.26 * (y - cy))[tread]
        tone((dy < .39) & (dx < .9) & (dz > 1.3), .9 + .17 * ny)
        coat((code == 120) & (dy < .1) & (y > 1.1), [160, 128, 60], .22)
    elif name == 'tplate':
        tread = (dx < .22) & (dy < .033) & (dz > .11) & (cz != 0) & (code != 0)
        q[tread, 1] = .102 + (y[tread] - cy[tread]) * .37
        q[tread, 0] = cx[tread] + v[tread, 0] * .81
        q[tread, 2] = cz[tread] + v[tread, 2] * .81
        q[code == 0, 1] -= .005
        tone(tread, .88 + .18 * ny + .04 * key)
        coat((ax > 1.11) | (az > .62), [128, 124, 118], .42 + .18 * grain)
    elif name == 'vault':
        lid = (y > 1.185)
        coat(lid, [104, 116, 96], .41)
        tone(lid & (y < 1.29), .73)
        grip = (ax > .96) & (abs(y - .895) < .085) & (az < .23)
        q[grip, 0] -= np.sign(x[grip]) * .009
        coat(grip, [75, 75, 66], .59)
    elif name == 'wrap':
        sheet = (dx > .8) & (dy > .29) & (y > .14)
        crease = saturate((np.minimum(ax, az) - .22) * 6) * grain
        q[sheet, 1] += (.012 * crease)[sheet]
        q[sheet, 2] += (.009 * np.sign(z) * grain)[sheet]
        n[sheet, 1] += (.2 * crease)[sheet]
        coat(sheet, [202, 206, 198], .38)
        tone(sheet, .99 + .09 * crease + .046 * key)
        coat((cy > .2) & (dy < .035) & (dz < .026), [130, 143, 142], .58)
        tone(y < .145, .78)
    else:
        raise ValueError(name)

    # Preserve the registered envelope and all index/AO associations. Avoid
    # clipping individual vertices at the outer limits, which flattens folds.
    if not np.array_equal(q, p):
        q = p.min(0) + (q - q.min(0)) * np.ptp(p, axis=0) / np.ptp(q, axis=0)
        n = bend_normals(p, q, n, tri)
    if name in ('sand', 'spoil'):
        uv[:] = earth_charts(q, tri, uv) * (1.07 if sand else 1.51)
    streams['POSITION'][:] = q
    streams['NORMAL'][:] = unit(n)
    tint[:, :3] = np.clip(np.rint(rgb), 0, 255)
    assert all(np.isfinite(a).all() for a in streams.values())
    assert np.array_equal(streams['POSITION'].min(0), p.min(0))
    assert np.array_equal(streams['POSITION'].max(0), p.max(0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error('Supply a separate input directory')
    args.output.mkdir(parents=True, exist_ok=True)
    for name in KIT:
        src = args.input / (name + '.glb')
        for path in [src, *sorted(args.input.glob(name + '.lod*.glb'))]:
            data, streams, tri = read(path)
            ao = path.with_suffix('.ao')
            if ao.exists():
                assert ao.stat().st_size == len(streams['POSITION']) + 1, path
            fit(name, streams, tri, path != src)
            target = args.output / path.name
            stage = target.with_suffix('.glb.new')
            stage.write_bytes(data)
            stage.replace(target)
            print(path.name, len(tri), len(streams['POSITION']), len(data))


if __name__ == '__main__':
    main()
