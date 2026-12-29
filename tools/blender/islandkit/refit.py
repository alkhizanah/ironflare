"""Last geometry pass for the painted Islands kit, including its distance meshes.

Run after harbour_props, climbers, scanned plants and the optional PC wall:
    python3 -B refit.py INPUT_ISLANDS_DIR EMPTY_OVERLAY_DIR
The two directories must be distinct. Install the resulting GLBs and AO files
together. The source mesh is always the pre-refit export. Preserve all vertex
addresses for the baked AO except nets, whose generator rebuilds its sidecars.
"""

import argparse
import json
import struct
from pathlib import Path

import nets
import numpy as np
from harbour import accessor, components
from harbour_finish import HOMES, HOUSES, openings
from numpy import cos, exp, hypot, pi, sin

SHEET = np.array([2048.0, 1280.0])
TREES = {"bush", "rbush", "shrub", "cypress", "olive", "pine"}
PLANTS = {"basil", "geranium", "lemon", "bougain"}


def sat(x):
    return np.clip(x, 0, 1)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def cross(p, t):
    a, b, c = p[t].transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def pack(p, q, t, step):
    # Respect UV seams. Resolve any foldovers caused by compression locally,
    # including duplicate positions on separately unwelded faces.
    _, weld = np.unique(p, axis=0, return_inverse=True)
    weld = weld.ravel()
    old = cross(p, t)
    area = (old * old).sum(1)
    gain = np.ones(weld.max() + 1)
    for _ in range(16):
        new = p + (q - p) * gain[weld, None]
        out = np.rint(new / step).clip(-32767, 32767) * step if step is not None else new.astype("f4").astype(float)
        fn = cross(out, t)
        bad = ((old * fn).sum(1) < 0.09 * area) & (area > 1e-25)
        if not bad.any():
            return out, unit(fn) - unit(old)
        gain[np.unique(weld[t[bad]])] *= 0.4
    raise ValueError("unresolved compression foldover")


def house(m):
    k, rgb, uv, p, q, n = m.k, m.rgb, m.uv, m.p, m.q, m.n
    x, y, z = p.T
    r = np.maximum(abs(x), abs(z))
    u, v = uv.copy().T
    dado = (u < 512) & (v >= 512) & (v < 1024)
    wall = (u >= 512) & (u < 1024) & (v < 1024)
    # Crop only the lower, damaged part of the ground-storey chart. Preserve
    # the door and glazed-window cells as well as the climber's baked shadow.
    if k in HOUSES:
        uv[dado, 1] = 523 + (v[dado] - 519) * (0.80 if k.endswith("b") else 0.86)
        # Limit individual repairs to the existing capillary band. The
        # lower course is a separate mesh in front of the actual facade.
        plinth = (y < 0.309) & (r > 2.14) & (u >= 1024) & (u < 1536) & (v < 512)
        uv[plinth, 1] = 551 + v[plinth] * 0.74
        uv[plinth, 0] = 519 + (u[plinth] - 1024) * 0.948
        rgb[plinth] = rgb[plinth] * 0.52 + [106, 105, 104]
        uv[wall & (v < 512), 1] *= 0.91
        plaster = dado | wall
        rgb[plaster] += (np.array([236, 234, 229]) - rgb[plaster]) * 0.22
        floors, _ = HOUSES[k]
        for f in range(1, floors):
            band = (y >= 3.3 * f - 0.081) & (y <= 3.3 * f + 0.041) & (r >= 2.129) & (r <= 2.191)
            for axis in (0, 2):
                at = band & (abs(p[:, axis]) > 2.129)
                q[at, axis] = np.sign(p[at, axis]) * (2.14 + (abs(p[at, axis]) - 2.14) * 0.13)
            rgb[band] = [235, 235, 233]
            uv[band] = [820, 805]
        for axis in (0, 2):
            a, d = p[:, 2 - axis], abs(p[:, axis])
            interior = (d < 2.14) & (d >= 1.958) & (abs(a) < 1.94) & (y < floors * 3.3)
            q[interior, axis] -= (
                np.sign(p[interior, axis]) * (2.14 - d[interior]) * (0.32 + 0.16 * (y[interior] > 3))
            )
            rgb[interior] *= np.array([0.85, 0.88, 0.91])
            for f in range(floors):
                # Extend actual bearing slabs below the doors, with a deeper
                # landing where the original door starts above street level.
                h = 3.3 * f + (0.14 if f else 0.09)
                slab = (d > 2.14) & (d < 2.221) & (abs(a) < 1.49) & (y > h - 0.115) & (y < h + 0.002)
                q[slab, axis] += np.sign(p[slab, axis]) * (d[slab] - 2.14) * (2.25 if f else 0.76)
                rgb[slab] = rgb[slab] * 0.72 + [65, 60, 49]
        if k.startswith("dome"):
            root = 3.3 * floors
            vault = (y > root + 0.69) & (abs(z) < 1.36) & (abs(x) < 1.38)
            q[vault, 2] *= 1 + 0.065 * sat((root + 1.58 - y[vault]) / 0.88)
            q[vault, 1] -= 0.105 * sat((root + 1.73 - y[vault]) / 1.03)
            deep = vault & (abs(x) >= 1.299) & (hypot(z, y - root - 1.17) < 0.196)
            q[deep, 0] -= 0.003 * np.sign(x[deep])
            rgb[deep] *= [0.64, 0.71, 0.8]
            if m.ao is not None:
                sunlit = vault & (n[:, 1] > 0.16)
                m.ao[sunlit] = (m.ao[sunlit] & 15) | 0xC0
            if k == "dome2":
                # Expose the weathered part of the lime chart only at the
                # two drains on the blank rear and the narrow elevation.
                upper = wall & (v >= 512) & (y > 3.66)
                drip = np.maximum(exp(-(((x - 0.514) / 0.24) ** 2)), exp(-(((z - 1.69) / 0.19) ** 2)))
                uv[upper, 1] = 624 + (v[upper] - 519) * 0.67 - 98 * drip[upper]
            rgb[vault & ~deep] *= [1.03, 1.11, 1.12]
            lip = (y > root + 0.54) & (y < root + 0.71) & (r < 1.46)
            rgb[lip] = rgb[lip] * 0.48 + [120, 120, 118]
        if k == "cube1p":
            foot = (y > 3.29) & (y < 3.44) & (abs(abs(x) - 1.86) < 0.126)
            q[foot, 0] += 0.25 * (x[foot] - 1.86 * np.sign(x[foot]))
            q[foot, 2] += 0.25 * (z[foot] - np.where(z[foot] > 0, 1.86, -0.20))
            q[(y > 5.61) & (y < 5.71), 1] -= 0.024
        if k == "cube3":
            coping = (y > 10.1) & (y < 10.25) & (r > 2.09)
            q[coping, 1] -= (y[coping] - 10.1) * 0.27
    # The three window axes agree with the generated panel coordinates, even
    # on rotated houses. Open one shutter a little farther than its mate.
    for side, plane, centre, sill, width, height in openings(k):
        axis = 2 if side % 2 == 0 else 0
        sign = 1 if side < 2 else -1
        along = (x, -z, -x, z)[side] - centre
        d = sign * p[:, axis] - plane
        reach = abs(along) - width * 0.5
        near = (d > 0.004) & (d < 0.104) & (y > sill - 0.035) & (y < sill + height + 0.035)
        shutters = near & (reach > 0.087) & (reach < width * 0.46 + 0.12)
        swing = (0.16 + 0.13 * (along > 0)) if k != "cube3" else (0.11 + 0.48 * (along * (-1) ** side > 0))
        q[shutters, axis] += sign * ((reach - 0.09) * swing)[shutters]
        rgb[shutters] *= [1.14, 1.08, 0.97] if k == "cube2c" else [1.04, 1.08, 1.10]
        slat = shutters & (d > 0.06)
        rgb[slat] *= np.where(n[slat, 1:2] < -0.22, 0.72, 1.06)
        sill_edge = (d > 0.01) & (d < 0.12) & (y > sill - 0.13) & (y < sill) & (reach < 0.16)
        q[sill_edge, axis] += sign * d[sill_edge] * 0.45
        if k == "cave1":
            q[sill_edge, 1] += 0.28 * (sill - y[sill_edge])
    if k == "arch":
        # Map the existing continuous threshold to the quay paving. Leave
        # the return darker where the raised reveal meets the jamb.
        floor = (abs(x) < 1.37) & (y < 0.048) & (n[:, 1] > 0.8)
        uv[floor] = np.column_stack((256 + x[floor] * 173, 256 + z[floor] * 112))
        rgb[floor] = rgb[floor] * 0.37 + [148, 145, 141]
        inner = np.zeros(len(x), dtype=bool)
        skin = (abs(x) <= 1.362) & (y < 2.90) & (abs(z) <= 2.141)
        span = (np.ptp(z[m.t], axis=1) > 0.28) & skin[m.t].all(1) & ~floor[m.t].any(1)
        inner[np.unique(m.t[span])] = True
        rgb[inner] = rgb[inner] * 0.24 + [181, 181, 180]
        uv[inner] = np.column_stack((768 + z[inner] * 103, 930 - y[inner] * 106))
        rim = (abs(z) > 2.15) & (abs(x) < 1.73) & (y < 3.125)
        q[rim, 2] += np.sign(z[rim]) * (abs(z[rim]) - 2.14) * 0.85
        rgb[rim] *= [1.04, 1.01, 0.96]
    if k in ("cave1", "boathouse"):
        top = 2.60 if k == "cave1" else 3.40
        roof = y > top
        rgb[roof] = rgb[roof] * 0.62 + [87, 87, 85]
        # Rotate the vault from porous grey rock into the upper limewash.
        shell = (np.ptp(z[m.t], axis=1) > 1.4) & roof[m.t].all(1) & (n[m.t, 1].mean(1) > 0.1)
        ix = np.unique(m.t[shell])
        uv[ix] = np.column_stack((768 + x[ix] * 110, 765 + z[ix] * (55 if k == "boathouse" else 110)))
        rgb[ix] = [238, 235, 228]
        if m.ao is not None:
            # The two shoulders had fully dark samples under the coping.
            # Across a long span this painted the entire sunlit vault grey.
            m.ao[ix] = (m.ao[ix] & 15) | 0xD0
        q[roof, 1] -= 0.057 * sat((y[roof] - top) / 0.32)
        if k == "cave1":
            rim = (z > 1.94) & (z < 2.18) & (hypot(x + 0.55, y - 1.66) < 0.577) & (y > 1.65)
            q[rim, 2] -= 0.014
            rgb[rim] *= [0.77, 0.83, 0.89]
        else:
            splash = (y < 0.51) & (abs(n[:, 1]) < 0.8)
            rgb[splash] = rgb[splash] * 0.61 + [74, 72, 64]
            # A weathered wall cell includes baked salt at its foot. Vary
            # the extent by corner instead of repeating it around the shed.
            base = dado & (y < 1.18)
            uv[base, 1] -= (39 + 18 * sin(2.6 * x[base] + 1.7 * z[base])) * sat((v[base] - 522) / 430)
            q[splash, 1] += 0.069 * sin(z[splash] * 2.6 + x[splash] * 7.3) * sat(y[splash] * 7)


def stone(m):
    k, rgb, uv, p, q, n = m.k, m.rgb, m.uv, m.p, m.q, m.n
    x, y, z = p.T
    r = np.maximum(abs(x), abs(z))
    a = np.where(abs(x) > abs(z), z, x)
    if k in ("block", "quay"):
        cap = (y >= -0.305) & (r >= 2.17)
        edge = cap & (y < -0.01)
        q[edge, 1] += 0.036 * sat((-y[edge]) / 0.05) * sat((0.30 + y[edge]) / 0.08)
        rgb[cap] *= np.where(n[cap, 1:2] > 0.56, 1.05, 0.91)
        if k == "quay":
            # Sea is at +.35, quay at +1.30. Follow the individual ashlar
            # joints and let the fenders interrupt the waterline.
            timber = (abs(abs(a) - 1.10) < 0.10) & (r > 2.215) & (y < -0.29)
            splash = np.sin(5.6 * a + r) * 0.071 + np.cos(11 * a - 1.3 * z) * 0.048
            seam = (y < -0.97) & (y > -1.05) & ~timber
            # Each joint spans several different brick lengths on either
            # side. Keep that boundary straight, vary the wet pigment only.
            q[seam, 1] += 0.068
            stone = (y < -0.30) & ~timber
            water = sat((-0.82 + splash - q[:, 1]) * 4.6)
            rgb[stone] = rgb[stone] * 0.39 + np.array([141, 136, 131]) - water[stone, None] * [72, 37, 33]
            salt = stone & (uv[:, 0] > 1024) & (uv[:, 0] < 1536) & (uv[:, 1] < 512)
            uv[salt, 1] = np.maximum(11, uv[salt, 1] - 30 + splash[salt] * 165)
            rgb[timber] *= [1.22, 1.12, 1.01]
        else:
            joint = (y < -2.615) & (y > -2.75)
            q[joint, 1] = -2.68 + (y[joint] + 2.68) * 0.55
            rgb[joint] = rgb[joint] * 0.42 + [114, 113, 109]
            # Wrap the wall chart at the corner, instead of stamping the
            # pavement down the broad vertical skirt.
            skin = (y < -0.29) & (abs(n[:, 1]) < 0.25) & (r < 2.221)
            around = np.where(abs(x) > abs(z), -z * np.sign(x), x * np.sign(z))
            uv[skin] = np.column_stack((1280 + around[skin] * 111, 12 + 486 * sat(-y[skin] / 3.65)))
    elif k == "parapet":
        edge = y > 0.79
        q[edge, 1] -= 0.027 * (1 - sat((y[edge] - 0.79) / 0.16))
        rgb[edge] = rgb[edge] * 0.55 + [106, 104, 99]
        rgb[~edge] = rgb[~edge] * 0.85 + [30, 31, 31]
    elif k == "swall":
        ridge = sat((y - 1.08) / 0.23)
        q[:, 1] -= ridge * (0.102 + 0.045 * sin(4.8 * x + 0.3))
        q[:, 0] += 0.046 * sin(5.1 * x) * sat((2.0 - abs(x)) * 3)
        q[:, 2] *= 1 + 0.13 * ridge
        rgb *= np.where((abs(z) < 0.23)[:, None], 1.17, 1.00)
        rgb += [9, 7, 5]
    elif k == "stair":
        tread = (abs(x) <= 1.301) & (y > 0.18) & (y < 3.305)
        nose = tread & ((z + 0.06) % (4.4 / 12) < 0.045)
        q[nose, 2] -= 0.028
        q[tread, 0] *= 1.007
        rgb[nose] = rgb[nose] * 0.72 + [76, 72, 66]
        rgb[tread & (n[:, 1] < 0.2) & ~nose] *= 0.87
    elif k == "outcrop":
        crest = sat((y - 1.47) / 1.5)
        q[:, 0] -= 0.155 * y
        q[:, 2] += 0.069 * y
        q[:, 1] -= (
            0.29 * crest + 0.089 * y * sin(2.4 * x + 0.43 * z) + 0.13 * np.tanh((y + 0.23 * x - 2.64) * 7) * crest
        )
        rgb *= (1 - 0.07 * cos(9 * y + 2 * x) - 0.11 * sat((0.8 - y) * 1.6))[:, None]
    elif k == "rock":
        q[:, 0] -= 0.53 * np.maximum(x + 0.35 * y - 0.69, 0)
        q[:, 1] -= 0.68 * np.maximum(y + 0.24 * x - 1.02, 0)
        q[:, 1] *= 1 - 0.31 * sat((0.57 - y) * 2.5)
        rgb *= (1 - 0.14 * sat((0.59 - y) * 2) - 0.08 * sat(x))[:, None]
        rgb += [9, 4, 0]
    else:
        raise KeyError(k)


def harbour(m):
    k, rgb, p, q, n = m.k, m.rgb, m.p, m.q, m.n
    x, y, z = p.T
    r = hypot(x, z)
    theta = np.arctan2(z, x)
    if k == "ac":
        lead = (abs(x - 0.30) < 0.021) & (z < 0.15) & (y < 2.37)
        q[lead, 2] -= 0.012
        rgb[lead] = rgb[lead] * 0.53 + [87, 86, 81]
        vent = (z > 0.347) & (z < 0.368) & (x < 0.081) & (x > -0.361) & (y > 2.419) & (y < 2.861)
        # Put the fan behind the new louvres, just clear of its painted case.
        q[vent, 2] -= 0.003
        rgb[vent] *= [0.82, 0.88, 0.93]
    elif k == "wire":
        # Isolate by topology so the service loop cannot move the lamp.
        for ix in m.welded():
            if abs(z[ix].mean() - 0.20) < 0.011 and y[ix].min() > 2.66 and np.ptp(x[ix]) > 0.30:
                q[ix, 1] += 0.145 * (1 - (x[ix] / 2.15) ** 2)
                rgb[ix] *= 1.24
        hanger = (abs(x) < 0.025) & (z > 0.134) & (z < 0.18) & (y > 2.915)
        q[hanger, 2] -= 0.038
        rgb[(abs(x) < 0.12) & (y < 2.68)] *= [1.17, 1.13, 1.0]
    elif k == "pipes":
        conduit = (abs(x - 0.47) < 0.026) & (z < 0.087)
        q[conduit, 2] -= 0.013 * sat(abs(y[conduit] - 1.37) * 3)
        rgb[conduit | ((y > 2.679) & (x > 0.45))] = [122, 121, 117]
        rgb[(abs(x) < 0.06) & (z > 0.04) & (y < 3.22)] *= [0.96, 0.965, 0.973]
    elif k == "tank":
        leg = (y < 0.63) & (abs(x) < 0.55) & (abs(z) < 0.426)
        q[leg, 0] += 0.53 * (x[leg] - np.sign(x[leg]) * (0.5 - y[leg] * 0.05 / 0.62))
        q[leg, 2] += 0.53 * (z[leg] - np.sign(z[leg]) * (0.38 - y[leg] * 0.038 / 0.62))
        rgb[leg] *= [1.37, 1.31, 1.24]
        strap = (abs(abs(x) - 0.36) < 0.031) & (y > 0.63)
        rgb[strap] *= 0.71
    elif k == "solar":
        front = (y > 0.36) & (y < 1.75) & (n[:, 1] > 0.45) & (n[:, 2] > 0.63)
        for ix in m.welded():
            if not front[ix].any() or np.ptp(y[ix]) < 1.1:
                continue
            if np.ptp(x[ix]) < 0.31:
                q[ix, 0] += 0.009 * np.sign(x[ix] - x[ix].mean())
            elif np.ptp(x[ix]) > 1.90:
                rgb[ix] *= [0.46, 0.51, 0.58]
        collar = (abs(x) > 0.878) & (y > 1.87) & (z < -0.11)
        rgb[collar] *= np.where((abs(x[collar]) > 0.965)[:, None], [0.65, 0.68, 0.72], [0.86, 0.87, 0.88])
    elif k == "light":
        glass = (r < 0.686) & (y > 4.625) & (y < 5.431)
        q[glass, 0] *= 0.985
        q[glass, 2] *= 0.985
        rgb[glass] = (rgb[glass] * 0.68 + [85, 80, 57]) * (0.92 + 0.08 * cos(4 * theta[glass, None]))
        ring = (r > 1.1) & (y > 4.29) & (y < 4.45)
        q[ring, 1] += 0.071
        roof = y > 5.48
        q[roof, 0] *= 0.91
        q[roof, 2] *= 0.91
        deck = (y < 0.22) & (n[:, 1] > 0.9)
        rgb[deck] = rgb[deck] * 0.53 + [106, 105, 105]
    elif k == "windmill":
        radius = hypot(x, y - 7.4)
        rotor = z > 3.22
        q[rotor, 2] += 0.265
        panel = rotor & (abs(n[:, 2]) > 0.85) & (radius > 1.1)
        q[panel, 2] -= 0.084 * exp(-(((radius[panel] - 3.13) / 0.45) ** 2))
        rgb[panel] *= np.where((radius[panel] < 2)[:, None], [0.87, 0.82, 0.74], [1.0, 0.97, 0.90])
        rgb[rotor & ~panel] *= [0.86, 0.78, 0.71]
    elif k == "awning":
        slack = 1 - sat(abs(x) / 0.74) ** 2
        cloth = z > 0.16
        q[cloth, 1] -= (0.094 * slack + 0.012 * sin(8 * x))[cloth] * sat(z[cloth])
        # The outer faces are offset by thickness in different directions.
        # Weld the two exposed borders along one common folded seam.
        edge = (z > 0.952) & (abs(y - 2.285) < 0.008)
        q[edge, 1] = 2.289 - 0.956 * (0.094 * slack[edge] + 0.012 * sin(8 * x[edge]))
        q[edge, 2] = 0.959
        hem = (y < 2.08) & cloth
        q[hem, 1] += 0.024 * cos(x[hem] * pi / 0.296)
        # Double-sided quads have opposite diagonals. Keep the straight
        # part of the valance planar so the backing cannot poke through.
        scallops = hem & (abs(cos(x * pi / 0.296)) > 0.92)
        q[scallops, 2] -= 0.017
        rgb[hem] *= [0.91, 0.90, 0.88]
        roller = (y > 2.59) & (z < 0.1)
        rgb[roller] = rgb[roller] * 0.6 + [102, 98, 89]
    elif k == "parasol":
        fabric = (r > 0.6) & (y > 1.81)
        scallop = fabric & (y < 1.99)
        q[scallop, 1] += 0.069 + 0.019 * cos(3 * theta[scallop])
        q[scallop, 0] *= 1.029
        q[scallop, 2] *= 1.029
        middle = fabric & (r < 0.93)
        q[middle, 1] += 0.071
        rgb[fabric] *= (0.956 + 0.044 * cos(5 * theta[fabric, None])) * [1.0, 0.99, 0.96]
    elif k == "laundry":
        line = 1.15 - 0.13 * (1 - (x / 1.92) ** 2)
        drop = sat((line - y) * 1.6) * (abs(x) < 1.87)
        q[:, 2] += drop * (0.19 + 0.071 * cos(19 * x + 1.8 * y) + 0.033 * sin(10 * x))
        q[:, 1] += drop * (0.047 * cos(14 * x) + 0.037 * sin(3.1 * x))
        q[:, 0] += drop * 0.046
        for left, right in (
            (-1.72, -1.12),
            (-1.02, -0.72),
            (-0.50, 0.34),
            (0.48, 0.66),
            (0.69, 0.87),
            (1.04, 1.34),
            (1.46, 1.74),
        ):
            for a, direction in ((left, 1), (right, -1)):
                pin = (abs(x - a) < 0.009) & (abs(y - line) < 0.025)
                q[pin, 0] += 0.034 * direction
        rgb *= 1 - 0.11 * drop[:, None] * (1 + cos(19 * x[:, None] + 1.8 * y[:, None]))
    else:
        raise KeyError(k)


def street(m):
    k, rgb, uv, p, q, n = m.k, m.rgb, m.uv, m.p, m.q, m.n
    x, y, z = p.T
    r = hypot(x, z)
    theta = np.arctan2(z, x)
    if k == "barrel":
        iron = (uv[:, 0] < 1792) & (uv[:, 1] > 1024)
        levels = np.array([0.1, 0.26, 0.64, 0.80])
        belt = levels[abs(y[:, None] - levels).argmin(1)]
        q[iron, 1] = belt[iron] + (y[iron] - belt[iron]) * 0.67
        rgb[iron] = rgb[iron] * 0.80 + [36, 38, 39]
        rgb[~iron] = rgb[~iron] * 0.75 + [49, 49, 49] + sat(n[~iron, 1:2] + 0.11) * [16, 17, 19]
        # The dark seams are on the stave texture. Crop the board edges.
        uv[~iron, 0] = 1920 + 0.91 * (uv[~iron, 0] - 1920)
        m.smooth((r > 0.344) & ~iron, 0.48)
    elif k == "bollard":
        rope = (uv[:, 0] < 256) & (uv[:, 1] > 1024)
        body = rope & (r < 0.161)
        q[body, 0] *= 0.945
        q[body, 2] *= 0.945
        q[body, 1] -= 0.016 * x[body] / 0.13
        polish = ~rope & (y > 0.25)
        rgb[polish] = rgb[polish] * 0.56 + [71, 72, 70]
        uv[polish] = [1658, 1125] + 0.14 * (uv[polish] - [1658, 1125])
        m.smooth(polish & (y > 0.36), 0.28)
    elif k == "crates":
        ring = x < -0.645
        q[ring, 0] += 0.146 - 0.28 * y[ring]
        q[ring, 1] *= 0.83
        rgb[~ring] = rgb[~ring] * 0.79 + [41, 40, 36]
        rgb[ring] *= [1.20, 1.17, 1.12]
        # Reduce the dark continuous line where the painted battens meet.
        for ix in m.welded():
            if ring[ix].all() or np.ptp(y[ix]) > 0.105 or np.ptp(x[ix]) < 0.50:
                continue
            if abs(np.ptp(y[ix]) - 0.10) < 0.005:
                q[ix, 0] += (x[ix].mean() - x[ix]) * 0.048
                rgb[ix] *= 1.13
    elif k in ("jar", "pot"):
        if k == "jar":
            handle = np.zeros(len(x), dtype=bool)
            for ix in m.welded():
                if abs(x[ix].mean()) > 0.29 and y[ix].min() > 0.48:
                    handle[ix] = True
            q[handle, 0] += np.sign(x[handle]) * 0.083 * sat((abs(x[handle]) - 0.348) * 40)
            seat = (y > 0.82) & (y < 0.95)
            q[seat, 1] -= 0.022 * sat((y[seat] - 0.82) / 0.055) * sat((0.95 - y[seat]) / 0.06)
            rgb += (1 - sat(y[:, None] / 0.49)) * [31, 27, 24]
            m.smooth(~handle, 0.63)
        else:
            lip = y > 0.858
            q[lip, 1] += 0.004 * cos(3 * theta[lip])
            # Roll the outside bead into the throat. Split the lighting
            # difference between the wall and top instead of a sharp lid.
            outer = lip & (r > 0.275) & (y > 0.93)
            q[outer, 0] *= 0.953
            q[outer, 2] *= 0.953
            n[outer] = unit(
                0.37 * n[outer] + 0.63 * unit(np.column_stack((x[outer], 0.29 * np.ones(outer.sum()), z[outer])))
            )
            inside = (r < 0.242) & (y > 0.58)
            rgb[inside] *= [0.57, 0.54, 0.52]
            stripe = (y > 0.44) & (y < 0.56)
            q[stripe, 1] += 0.011 * sin(theta[stripe] * 3 + y[stripe] * 6)
            rgb[stripe] *= 0.947 + 0.051 * cos(2 * theta[stripe, None])
            m.smooth(lip | (abs(z) > 0.038), 0.76)
    elif k == "rope":
        # One connected component per turn, plus the free end.
        for ix in m.welded():
            if np.ptp(x[ix]) > 0.45 or z[ix].min() < -0.06:
                h = (0.06, 0.14, 0.22)[int(np.argmin(abs(y[ix].mean() - np.array([0.06, 0.14, 0.22]))))]
                q[ix, 1] = (y[ix] - h) * 0.88 + 0.055 + (h - 0.06) * 1.29
                q[ix, 0] *= 1.04 if h == 0.06 else 0.986
                q[ix, 2] *= 1.057 if h == 0.06 else 0.985
            else:
                q[ix, 0] -= 0.028 * sat((z[ix] - 0.22) * 6)
                q[ix, 1] += 0.042 * sat((y[ix] - 0.08) * 7)
        rgb *= [1.09, 1.065, 1.05]
    elif k == "sack":
        fold = sin(4 * theta + y * 2)
        scale = 0.98 + 0.119 * fold * sat((y - 0.18) * 3.5) + 0.14 * sat((0.22 - y) * 5)
        q[:, 0] *= scale
        q[:, 2] *= scale * 0.90
        q[:, 1] *= 0.95
        q[:, 0] += 0.046 * sat((y - 0.595) * 8)
        rgb *= 1 + 0.13 * fold[:, None] * sat(y[:, None] * 2)
        if m.far:
            cloth = (uv[:, 0] > 1280) & (uv[:, 0] < 1536) & (uv[:, 1] > 1024)
            uv[cloth] = [1408, 1152] + 0.74 * (uv[cloth] - [1408, 1152])
        m.smooth(y < 0.55, 0.65)
    elif k == "hay":
        strap = abs(abs(x) - 0.38) < 0.054
        q[strap, 0] = 0.38 * np.sign(x[strap]) + 0.40 * (x[strap] - 0.38 * np.sign(x[strap]))
        q[strap, 1] *= 0.987
        q[strap, 2] *= 0.986
        end = abs(x) > 0.701
        q[end, 0] = np.sign(x[end]) * (0.701 + (abs(x[end]) - 0.701) * 0.23)
        rgb[strap] = rgb[strap] * 0.85 + [33, 30, 19]
        rgb[end] *= [1.18, 1.11, 0.99]
    elif k == "haystack":
        toe = y < 0.07
        q[toe, 0] *= 0.878
        q[toe, 2] *= 0.878
        q[toe, 1] += 0.19 * sat((1.15 - r[toe]) * 4) * sat(y[toe] * 80)
        tip = sat((y - 1.31) / 0.26)
        q[:, 0] += 0.082 * tip
        q[:, 1] += 0.094 * tip * sin(4 * theta)
        straw = toe & (y > 0.005)
        uv[straw] = [1405, 1178]
        rgb[toe] = rgb[toe] * 0.73 + [68, 55, 37]
        rgb[straw] = [222, 209, 169]
        rgb *= 1 + 0.079 * sin(9 * theta[:, None])
    elif k in ("kafe", "taverna", "chair"):
        if k == "chair":
            rush = (abs(x) < 0.181) & (abs(z) < 0.186) & (y > 0.479) & (y < 0.503)
            # Rotate within the seat chart without sampling adjacent cells.
            sample = uv[rush]
            if len(sample):
                center = (sample.max(0) + sample.min(0)) * 0.5
                uv[rush] = center + (sample - center) @ np.array([[0.49, 0.49], [-0.49, 0.49]])
            q[rush, 1] += 0.006 * sat((0.18 - abs(x[rush])) * 75)
            rgb[rush] *= [0.95, 0.92, 0.85]
            q[(y > 0.885), 2] -= 0.015
        elif k == "taverna":
            cloth = (abs(z) < 0.419) & (abs(x) < 0.454) & (y > 0.582) & (y < 0.77)
            corner = sat((abs(x) / 0.445 + abs(z) / 0.405 - 1.34) * 1.55)
            low = cloth * sat((0.752 - y) * 6.5)
            q[:, 1] -= low * (0.072 * corner + 0.032 * sin(16 * x + 8 * z))
            q[:, 2] += low * (0.034 * sin(19 * x + z * 7) + 0.02)
            q[:, 0] += low * (0.036 * cos(17 * z - 4 * x))
            rgb *= 1 - low[:, None] * (0.078 + 0.082 * cos(20 * x[:, None]))
        else:
            board = (y > 0.788) & (abs(x) < 0.201) & (abs(z) < 0.151)
            q[board, 1] = 0.788 + (y[board] - 0.788) * 0.64
            leg = (y < 0.721) & (abs(x) > 0.22) & (abs(z) > 0.22)
            for a in (0, 2):
                q[leg, a] += 0.36 * (p[leg, a] - np.sign(p[leg, a]) * (0.27 - 0.03 * y[leg]))
        if k != "chair":
            cups = ((0.24, -0.18), (-0.27, 0.22)) if k == "kafe" else ((-0.16, 0.12), (0.17, 0.18))
            for cx, cz in cups:
                cup = (hypot(x - cx, z - cz) < 0.038) & (y > (0.787 if k == "kafe" else 0.759))
                q[cup, 0] = cx + (x[cup] - cx) * 0.90
                q[cup, 2] = cz + (z[cup] - cz) * 0.90
                rgb[cup & (n[:, 1] > 0.89)] = [80, 60, 48]
    elif k == "lamp":
        foot = y < 0.564
        q[foot, 0] *= 0.80
        q[foot, 2] *= 0.80
        rgb[foot] = rgb[foot] * 0.75 + [51, 49, 45]
        pole = (y > 0.55) & (y < 2.85) & (r < 0.131)
        q[pole, 0] *= 1.20 - 0.075 * y[pole]
        q[pole, 2] *= 1.20 - 0.075 * y[pole]
        cage = (y > 2.41) & (y < 2.88) & (z > 0.115)
        q[cage, 0] *= 1.22
        q[cage, 2] = 0.25 + (z[cage] - 0.25) * 1.22
        rgb[cage] *= [1.16, 1.13, 1.06]
    else:
        raise KeyError(k)


def plants(m):
    k, rgb, p, q, n = m.k, m.rgb, m.p, m.q, m.n
    x, y, z = p.T
    r = hypot(x, z)
    angle = np.arctan2(z, x)
    # Apply the same trunk warp to wood and leaves. Preserve the atlas
    # cutouts, and shape whole folded leaf cards instead of tearing a seam.
    if k == "cypress":
        scale = 0.90 - 0.24 * sat((r - 0.27) * 1.5) - 0.13 * sat((y - 5) / 3)
        q[:, 0] *= scale
        q[:, 2] *= scale
        q[:, 1] += 0.24 * sat(r * 2.4) * sat(y * 0.5) - 0.84 * sat(y / 1.28) * sat((4.4 - y) / 3.1)
        q[:, 0] += 0.076 * sin(1.49 * y) * sat(y * 0.45)
    elif k in ("olive", "pine"):
        pine = k == "pine"
        top = sat(y / (4 if pine else 1.5))
        q[:, 0] += top * (0.26 * sin(1.52 * y) if pine else 0.29 * sin(2.1 * y + 0.5))
        q[:, 2] += top * 0.16 * cos(y * 2.6)
        q[:, 0] *= 1 + 0.11 * top
        q[:, 2] *= 1 + 0.065 * top
        spread = sat(r / (1.4 if pine else 1.1))
        q[:, 1] += spread * ((0.37 if pine else 0.24) * sin(angle * 3 + 0.75) + 0.13 * cos(angle * 5))
        if pine:
            q[:, 1] -= 0.63 * sat(y / 4.3) * sat((7.2 - y) / 2.5)
        else:
            q[:, 1] -= 0.29 * sat(y / 1.65) * sat((3.8 - y) / 2.22)
            rgb += sat(-n[:, 1:2]) * [22, 25, 31]
    elif k in ("bush", "rbush", "shrub"):
        forks = sat(y * 3.7)
        lean = sin(angle * 3 + 1.3) * sat(r * 3)
        q[:, 0] += 0.087 * forks * sin(3.1 * y + 6 * z)
        q[:, 2] += 0.055 * forks * sin(6.3 * y + 4 * x)
        q[:, 1] += 0.156 * lean * forks - 0.21 * sat((r - 0.22) * 2) * forks
        if k == "bush":
            q[:, 1] += 0.19 * sat(y * 4) * sat((0.97 - y) * 2.2)
        else:
            q[:, 0] *= 1.04 + 0.145 * sat((0.72 - y) * 2)
            q[:, 1] = np.maximum(q[:, 1], np.minimum(y, 0.033))
    elif k in ("basil", "geranium"):
        rim = 0.53 if k == "basil" else 0.63
        if not m.slot:
            soil = (m.uv[:, 0] < 768) & (m.uv[:, 1] > 1024)
            rgb[soil] = [73, 58, 46]
            rgb[(y > rim - 0.018) & ~soil] *= [1.13, 1.12, 1.02]
        else:
            q[:, 1] += (0.078 if k == "basil" else 0.047) * sat((rim + 0.29 - y) * 5)
    elif k == "lemon":
        height = sat((y - 0.09) * 0.6)
        q[:, 0] += height * (0.102 * sin(y * 3) + 0.19 * x)
        q[:, 2] += height * (0.085 * sin(4 * y) - 0.075 * x)
        q[:, 1] += 0.18 * sat(r) * sin(2.7 * x)
        if not m.slot:
            fruit = m.uv[:, 0] > 1600
            rgb[fruit] *= [1.27, 1.24, 1.07]
            q[fruit, 1] -= 0.056
    elif k == "bougain":
        q[:, 0] += 0.123 * sat(y * 2.6) * sin(4 * y)
        q[:, 2] += 0.035 * sat(y * 1.4) * cos(3 * y)
        rgb *= [1.04, 0.97, 1.0] if m.slot else [0.81, 0.77, 0.74]
    elif k not in ("cube1p", "cube2c"):
        raise KeyError(k)
    if not m.slot:
        return
    for ix in components(m.t, len(p)):
        centre = q[ix].mean(0)
        phase = centre @ [5.7, 8.4, 3.7]
        spray = sin(phase)
        if k in TREES:
            contract = 0.926 + 0.072 * spray
            q[ix] = centre + (q[ix] - centre) * contract
            q[ix, 1] += (0.12 if k in ("olive", "pine") else 0.046) * spray
            light = sat(0.59 + 0.21 * centre[0] - 0.13 * centre[2] + 0.10 * spray)
            rgb[ix] *= [0.83, 0.85, 0.88] + light * np.array([0.28, 0.25, 0.23])
        elif k in ("basil", "geranium"):
            # Pair broad shoots around each petiole, keeping a window
            # through the lowermost whorl onto the soil.
            offset = q[ix] - centre
            q[ix] = centre + offset * ([0.91, 0.82, 0.91] if k == "basil" else [0.81, 0.85, 0.81])
            q[ix, 1] += 0.033 * cos(phase * 2.7) + 0.025 * spray
            q[ix, 0] += 0.022 * sin(phase * 3.2)
            rgb[ix] *= [0.87, 0.90, 0.83] if k == "basil" else [1.07, 0.97, 0.98]
        else:
            q[ix] = centre + (q[ix] - centre) * (0.875 + 0.072 * spray)
            q[ix, 1] += (0.094 if k == "lemon" else 0.055) * spray
            rgb[ix] *= 1.005 + 0.085 * spray
    n[:] = unit(n + [0.05, 0.14, -0.035])


def bind_shoots(mesh, branches):
    """The reduced wood and leaf meshes were decimated independently.

    Bridge a missing fork with the inner end of a surviving folded spray.
    Move the tip less so that sparse LODs retain their canopy silhouette.
    """
    pine = mesh.k == "pine"
    for ix in components(mesh.t, len(mesh.q)):
        packet = mesh.q[ix]
        delta = branches[None, :, :] - packet[:, None, :]
        distance = (delta * delta).sum(2)
        root, branch = np.unravel_index(distance.argmin(), distance.shape)
        gap = np.sqrt(distance[root, branch])
        clearance = 0.13 if pine else 0.044
        if gap > clearance:
            offset = delta[root, branch] * (1 - clearance / gap)
            along = np.linalg.norm(packet - packet[root], axis=1)
            weight = 1 - (0.71 if pine else 0.36) * along / max(along.max(), 0.001)
            packet += weight[:, None] * offset
        centre = packet.mean(0)
        packet += (packet - centre) * (0.14 if pine else 0.119)
        mesh.q[ix] = packet


class Mesh:
    def __init__(self, key, part, streams, scale, slot, ao, far, branches):
        self.k = key
        self.ao = ao
        self.far = far
        self.slot = slot
        self.t = streams["indices"].reshape(-1, 3)
        self.p = streams["POSITION"].astype(float) * scale
        self.q = self.p.copy()
        self.n = unit(streams["NORMAL"].astype(float))
        self.rgb = streams["COLOR_0"][:, :3].astype(float)
        self.uv = streams["TEXCOORD_0"].astype(float)
        if streams["TEXCOORD_0"].dtype.kind != "f":
            self.uv *= SHEET / 65535
        original_chart = self.uv.copy()
        if slot or key in TREES | PLANTS:
            plants(self)
            if slot and far and key in ("pine", "shrub", "rbush", "cypress"):
                bind_shoots(self, branches)
        elif key in HOMES:
            house(self)
        elif key in ("quay", "block", "swall", "parapet", "stair", "rock", "outcrop"):
            stone(self)
        elif key in ("ac", "pipes", "wire", "tank", "light", "windmill", "solar", "awning", "parasol", "laundry"):
            harbour(self)
        else:
            street(self)
        if key in HOMES and not slot:
            # A plaster panel can share a vertex with a bevel. Only move a
            # chart when every corner moves together. Keep the small bevels
            # on their first chart rather than smearing across atlas cells.
            while True:
                span = np.ptp(self.uv[self.t], axis=1).max(1)
                broken = (span > 510) & (np.ptp(original_chart[self.t], axis=1).max(1) < 510)
                if not broken.any():
                    break
                edge = np.unique(self.t[broken])
                self.uv[edge] = original_chart[edge]
        pos = streams["POSITION"]
        packed = pos.dtype.kind != "f"
        final, changes = pack(self.p, self.q, self.t, scale if packed else None)
        pos[:] = np.rint(final / scale) if packed else final
        delta = np.zeros_like(self.n)
        np.add.at(delta, self.t.ravel(), np.repeat(changes, 3, axis=0))
        count = np.bincount(self.t.ravel(), minlength=len(pos)).clip(1)
        n = unit(self.n + delta / count[:, None])
        normals = streams["NORMAL"]
        normals[:] = np.rint(n * 127) if normals.dtype.kind == "i" else n
        streams["COLOR_0"][:, :3] = np.rint(self.rgb).clip(0, 255)
        if streams["TEXCOORD_0"].dtype.kind != "f":
            streams["TEXCOORD_0"][:] = np.rint(self.uv * 65535 / SHEET).clip(0, 65535)
        for kind, a in part.items():
            if "min" in a or kind == "POSITION":
                a["min"] = streams[kind].min(0).tolist()
                a["max"] = streams[kind].max(0).tolist()
        assert np.isfinite(final).all() and np.isfinite(n).all()

    def welded(self):
        xyz, ids = np.unique(self.p, axis=0, return_inverse=True)
        ids = ids.ravel()
        for ix in components(ids[self.t], len(xyz)):
            yield np.flatnonzero(np.isin(ids, ix))

    def smooth(self, mask, strength):
        # Blend only the radial side normals, leaving open lips and the
        # underside of a rolled edge intact.
        radial = self.p.copy()
        radial[:, 1] = 0
        live = mask & (abs(self.n[:, 1]) < 0.88)
        sign = np.sign((radial * self.n).sum(1))
        self.n[live] = unit(self.n[live] + strength * sign[live, None] * unit(radial[live]))


def lantern_ao(path, vertices, normals):
    """Transfer visibility and dirt from the matching middle-distance bake.

    The old near sidecar predates the final UV weld. Its addresses no longer
    correspond to the current mesh. Cross corners by position only when
    normals also agree, and interpolate the two packed channels separately.
    """
    source = path.with_name("light.lod1.glb")
    data = source.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    donor = accessor(doc, data, 28 + size, attrs["POSITION"]) * np.asarray(doc["nodes"][0]["scale"])
    axes = unit(accessor(doc, data, 28 + size, attrs["NORMAL"]).astype(float))
    old = np.frombuffer(source.with_suffix(".ao").read_bytes(), dtype="u1")
    assert old[0] == 2 and len(old) == len(donor) + 1
    channels = np.column_stack((old[1:] >> 4, old[1:] & 15))
    dst = np.zeros((len(vertices), 2))
    for start in range(0, len(vertices), 128):
        span = slice(start, start + 128)
        delta = vertices[span, None, :] - donor
        scores = np.sum(delta * delta, axis=2) + 0.07 * (1 - unit(normals[span]) @ axes.T)
        nearest = np.argpartition(scores, 3, axis=1)[:, :4]
        weight = 1 / (0.0001 + np.take_along_axis(scores, nearest, axis=1))
        dst[span] = np.sum(channels[nearest] * weight[:, :, None], axis=1) / weight.sum(axis=1)[:, None]
    vis, grime = np.rint(dst).astype("u1").T
    return bytes([2]) + ((vis << 4) | grime).tobytes()


def bake(path, out):
    key = path.name.split(".")[0]
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    scale = np.array(doc["nodes"][0].get("scale", [1.0, 1.0, 1.0]))
    parts = doc["meshes"][0]["primitives"]
    before = sum(doc["accessors"][p["indices"]]["count"] for p in parts) // 3
    if key == "nets":
        mesh = nets.make(1 if ".lod1." in path.name else 2 if ".lod2." in path.name else 0)
        assert len(mesh.i) <= before
        nets.write(mesh, out)
        out.with_suffix(".ao").write_bytes(b"\x02" + b"\xf0" * len(mesh.p))
        return
    ao = None
    if key in ("boathouse", "cave1", "dome1", "dome2"):
        ao = np.frombuffer(path.with_suffix(".ao").read_bytes(), dtype="u1").copy()
        assert len(parts) == 1 and ao[0] == 2
    branches = None
    for slot, prim in enumerate(parts):
        fields = dict(prim["attributes"], indices=prim["indices"])
        arrays = {k: accessor(doc, data, 28 + size, idx) for k, idx in fields.items()}
        metadata = {k: doc["accessors"][idx] for k, idx in fields.items()}
        if ao is not None:
            assert len(ao) == 1 + len(arrays["POSITION"])
        Mesh(key, metadata, arrays, scale, slot, None if ao is None else ao[1:], ".lod" in path.name, branches)
        if path.name == "light.glb":
            out.with_suffix(".ao").write_bytes(lantern_ao(path, arrays["POSITION"] * scale, arrays["NORMAL"]))
        if slot == 0 and key in TREES:
            branches = arrays["POSITION"] * scale
    if ao is not None:
        out.with_suffix(".ao").write_bytes(ao.tobytes())
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    body = data[20 + size :]
    out.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 20 + len(header) + len(body), len(header), b"JSON") + header + body
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("source", type=Path)
    arg.add_argument("stage", type=Path)
    args = arg.parse_args()
    args.stage.mkdir(parents=True, exist_ok=True)
    if any(args.stage.iterdir()):
        arg.error("Use an empty staging folder")
    for src in sorted(args.source.glob("*.glb")):
        if src.stem.startswith(("foam", "ripple")) or ".impostor." in src.name:
            continue
        try:
            bake(src, args.stage / src.name)
        except Exception:
            print("Error processing", src)
            raise
