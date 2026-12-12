#!/usr/bin/env python3
"""Bake coachwork inserts and mechanical surface finishes into the stock GLB colour streams.

Use the cars directory from f42414d7 as stock and a separate output directory.
Coordinates are vehicle-local metres,
with +Z at the nose. The small byte palette keeps the colour attributes compressible.
"""

import argparse
from io import BytesIO
from pathlib import Path
import os
import struct
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))
import etcpak

TOOLS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS / "cars"))
from faithful import accessor, parts
from trevita_finish import extend, fragments
from glbtint import read, write


def ramp(lo, hi, t):
    t = np.clip((t - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def within(value, lo, hi, feather=0.04):
    return ramp(lo - feather, lo, value) * (1 - ramp(hi, hi + feather, value))


# Each mask describes a particular physical part. Existing lights, cabin and decals
# are preserved by limiting these finishes to the stock material slots listed here.
def coachwork(name, slot, p, normal):
    x, y, z = p.T
    x = abs(x)
    side, up, end = abs(normal).T
    dark = (0.27, 0.31, 0.34)
    warm = (0.76, 0.60, 0.43)
    if name == "chiron" and slot in (3, 4):
        # Satin Atlantic-blue rear clamshell beyond the horseshoe door aperture.
        return ramp(0.26, -0.18, z + 1.05 - 0.42 * (y - 0.57) ** 2) * ramp(0.35, 0.5, y), (0.51, 0.65, 0.82)
    if name == "veyron" and slot in (5, 6):
        return ramp(-1.77, -1.97, z) * ramp(0.63, 0.67, y), (0.94, 0.085, 0.075)
    if name == "p918" and slot in (1, 3):
        # Two hot exhaust shields above the motor and the low rear diffuser.
        shield = within(x, 0.23, 0.60) * within(z, -1.66, -0.62) * ramp(0.68, 0.81, y) * up
        diffuser = ramp(-1.61, -1.94, z) * ramp(0.56, 0.33, y)
        return np.maximum(shield, diffuser), dark
    if name == "vayanne" and slot in (0, 4, 6):
        # Swept lower door scallop, dropping into the entry of the rear duct.
        sill = (
            within(y, 0.20, 0.39 + 0.16 * ramp(0.6, -0.9, z)) * within(z, -1.57, 1.48) * ramp(0.66, 0.86, x)
        )
        return sill, (0.43, 0.49, 0.53)
    if name == "one77" and slot in (0, 1):
        # Brushed longitudinal side strakes and recess just behind the front wheel.
        return within(z, -0.96, 1.24) * within(y, 0.23, 0.45 + 0.11 * ramp(-0.35, 1.22, z)) * ramp(
            0.72, 0.91, x
        ), (0.57, 0.66, 0.71)
    if name == "supercargt" and slot in (0, 3, 5):
        # Recess the cooling openings flanking the GT's existing twin stripes.
        return within(z, -1.85, -0.70) * within(x, 0.27, 0.60) * ramp(0.58, 0.72, y) * up, dark
    if name == "zerouno" and slot in (2, 3):
        # Graphite returns beneath the side intakes, keeping the tricolour roof free.
        return within(z, -1.64, -0.32) * ramp(0.67, 0.89, x) * within(
            y, 0.20, 0.52 + 0.15 * ramp(-0.32, -1.30, z)
        ), dark
    if name == "f488" and slot in (0, 2, 3):
        # Dark endplates and a bronze heat shield in the Challenge rear valance.
        return np.maximum(
            ramp(-1.72, -2.02, z) * within(y, 0.19, 0.36),
            within(z, -2.30, -1.85) * ramp(0.77, 0.92, x) * ramp(0.83, 1.0, y),
        ), warm
    if name == "veneno" and slot in (0, 2):
        # Deepen the outer diffuser channels between the vertical blades.
        return ramp(-1.63, -2.13, z) * ramp(0.71, 0.40, y) * ramp(0.15, 0.43, x), (0.32, 0.33, 0.35)
    if name == "zonda" and slot in (0, 4, 5):
        # The R carries a large graphic along each flank; only finish the engine cover.
        return within(x, 0.15, 0.56) * within(z, -1.67, -0.40) * ramp(0.76, 0.92, y) * up, (0.52, 0.55, 0.58)
    if name == "huayra" and slot in (2, 3, 7):
        # Individual rear airbrake flaps bracket the central carbon spine.
        return within(x, 0.47, 0.87) * within(z, -2.15, -1.25) * ramp(0.56, 0.72, y) * up, (0.55, 0.70, 0.76)
    if name == "nevera" and slot in (1, 6, 21):
        # Boomerang lower-side inlet starts forward then opens under the rear shoulder.
        return within(z, -1.63, 0.95) * within(y, 0.24, 0.38 + 0.26 * ramp(0.83, -1.12, z)) * ramp(
            0.65, 0.85, x
        ), (0.34, 0.42, 0.52)
    if name == "cslhommage" and slot in (3, 4):
        # A graphite splitter and lower sill echo the car's longitudinal belt line.
        return np.maximum(within(z, -1.47, 1.33) * ramp(0.71, 0.86, x), ramp(1.55, 1.95, z)) * within(
            y, 0.13, 0.32
        ), dark
    if name == "evox" and slot in (0, 3, 4):
        # Leave the rally graphic unbroken. Shade the wing pedestals and rocker guards.
        guard = within(z, -1.42, 1.33) * ramp(0.67, 0.81, x) * within(y, 0.16, 0.29)
        pedestal = within(z, -2.05, -1.48) * within(x, 0.45, 0.74) * within(y, 0.85, 1.12)
        return np.maximum(guard, pedestal), (0.49, 0.49, 0.51)
    if name == "w1" and slot in (0, 1, 2):
        # Step between the orange outer pod and the long black side intake.
        return within(z, -1.71, 0.77) * ramp(0.71, 0.92, x) * within(
            y, 0.19, 0.43 + 0.14 * ramp(0.5, -1.2, z)
        ), (0.42, 0.37, 0.32)
    if name == "venomf5" and slot in (4, 5, 6):
        # Recess the rear vents around the roadster's raised central spine.
        return within(z, -1.96, -0.56) * within(x, 0.18, 0.54) * ramp(0.64, 0.81, y) * up, (0.43, 0.54, 0.59)
    if name == "carry" and slot in (0, 1, 2):
        # Dark zinc inside the bed, burnished rails and road dirt at the lower tailgate.
        bed = within(z, -1.61, 0.24) * within(x, 0, 0.66) * within(y, 0.42, 0.68) * up
        tail = ramp(-1.46, -1.62, z) * within(y, 0.42, 0.55) * end
        return np.maximum(bed, tail), (0.64, 0.64, 0.58)
    if name == "gsxr" and slot in (0, 2):
        # A sweeping graphite belly panel below the bright fairing.
        return within(z, -0.35, 0.72) * ramp(0.09, 0.18, x) * within(
            y, 0.16, 0.47 + 0.18 * ramp(-0.35, 0.55, z)
        ), (0.35, 0.39, 0.42)
    if name == "gsxr750" and slot in (1, 3):
        # Ink-blue side cowl under the white tank, lifting towards the front intake.
        return within(z, -0.35, 0.70) * ramp(0.11, 0.20, x) * within(
            y, 0.29, 0.52 + 0.17 * ramp(-0.1, 0.65, z)
        ), (0.31, 0.44, 0.63)
    if name == "xdiavel" and slot in (0, 2):
        # Centre tank insert with a tapered nose, clear of the stitched saddle.
        return within(z, -0.19, 0.46) * within(x, 0, 0.085 + 0.056 * ramp(0.4, -0.1, z)) * ramp(
            0.76, 0.86, y
        ) * up, (0.39, 0.44, 0.47)
    if name == "iron883" and slot in (2, 6):
        # Scalloped lower half of the peanut tank and suede at the saddle sides.
        if slot == 6:
            return ramp(0.08, 0.14, x) * ramp(0.80, 0.69, y), warm
        return within(z, -0.22, 0.48) * within(y, 0.68, 0.81 + 0.09 * ramp(-0.2, 0.44, z)) * side, (
            0.52,
            0.62,
            0.68,
        )
    if name == "motocompo" and slot == 0:
        # Painted service rail around the compact folding frame, below the seat.
        return within(z, -0.54, 0.42) * within(y, 0.32, 0.42) * ramp(0.11, 0.15, x) * side, (0.42, 0.47, 0.49)
    if name == "dt125" and slot in (2, 3, 6):
        # Enduro side plates backed with dark trim, clear of the tank graphics.
        return within(z, -0.76, -0.23) * within(y, 0.54, 0.73 + 0.08 * ramp(-0.23, -0.76, z)) * side, (
            0.59,
            0.64,
            0.63,
        )
    if name == "fatboy" and slot == 0:
        # Warm nickel along the broad exposed twin pipes under the floorboard.
        return within(z, -0.94, 0.36) * within(y, 0.19, 0.42) * ramp(0.10, 0.18, x), (0.84, 0.72, 0.57)
    if name == "sx125" and slot in (0, 2):
        # Dark tip to the forward mudguard and reinforced lower radiator shrouds.
        return np.maximum(
            ramp(0.73, 0.96, z) * within(y, 0.66, 0.97), within(z, 0.02, 0.48) * within(y, 0.51, 0.75) * side
        ), (0.51, 0.44, 0.35)
    if name == "fz16" and slot in (0, 3, 10, 18):
        # The lower tank scoop widens towards the front and sits above the motor.
        return within(z, -0.21, 0.50) * ramp(0.07, 0.14, x) * within(
            y, 0.57, 0.71 + 0.10 * ramp(-0.19, 0.4, z)
        ), (0.44, 0.58, 0.66)
    if name == "nightrod" and slot in (0, 1, 3):
        # Dark ceramic exhaust sleeves on the long low pipes, with bright end collars.
        return within(z, -1.02, 0.29) * within(y, 0.17, 0.39) * ramp(0.11, 0.18, x), (0.49, 0.45, 0.42)
    return None


def wheel(p, n, radius, offroad):
    x, y, z = p.T
    r = np.hypot(y, z) / radius
    face = abs(n[:, 0])
    # Casting pockets sit behind the machined outer spoke face, then the bead,
    # raised sidewall rib and scrubbed tread shoulder follow in radial order.
    pocket = within(r, 0.22, 0.77) * (1 - ramp(0.35, 0.91, face))
    bead = within(r, 0.77, 0.84, 0.015) * face
    shoulder = within(r, 0.89, 0.98, 0.02) * (1 - 0.65 * face)
    groove = 0.5 + 0.5 * np.cos(np.arctan2(y, z) * (22 if offroad else 34) + abs(x) / radius * 17)
    reduction = 0.27 * pocket + 0.26 * bead + shoulder * (0.08 + (0.20 if offroad else 0.10) * groove)
    return 1 - reduction[:, None] * np.array([0.99, 0.97, 0.94])


def connected_panels(pos, indices):
    # Weld coincident UV splits before identifying complete mechanical components.
    points, index = np.unique(pos.round(5), axis=0, return_inverse=True)
    parent = np.arange(len(points))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in index[indices.ravel()].reshape(-1, 3):
        a, b, c = root(a), root(b), root(c)
        parent[a] = c
        parent[b] = c
    groups = np.array([root(i) for i in index])
    for k in np.unique(groups):
        selected = groups == k
        yield selected, pos[selected]


def veyron_panels(pos, indices):
    gain = np.ones_like(pos)
    for selected, panel in connected_panels(pos, indices):
        lo, hi = panel.min(0), panel.max(0)
        span = hi - lo
        door = np.min(abs(panel[:, 0])) > 0.72 and span[2] > 1.1 and span[1] > 0.44
        mirror = np.min(abs(panel[:, 0])) > 0.80 and lo[1] > 0.78 and span[2] > 0.14
        spoiler = hi[2] < -1.55 and lo[1] > 0.78 and span[0] > 0.95
        handle = np.min(abs(panel[:, 0])) > 0.85 and within(lo[1], 0.62, 0.68) > 0.9 and span[2] > 0.17
        if door or handle:
            gain[selected] = [0.63, 0.70, 0.75]
        if mirror or spoiler:
            gain[selected] = [0.44, 0.52, 0.58]
    return gain


def lamp_glass(name, pos):
    x, y, z = pos.T
    if name == "veyron":
        return within(abs(x), 0.31, 0.64, 0.008) * within(y, 0.665, 0.81, 0.004) * ramp(-1.98, -2.01, z)
    # Two ribbon-shaped glass components across the 918 tail, above the intakes.
    return within(abs(x), 0.41, 0.85, 0.008) * within(y, 0.645, 0.756, 0.004) * ramp(-1.88, -1.92, z)


# Smooth coincident vertices only within an existing paint material. A max
# deviation of eight degrees from the common normal keeps the hard creases,
# air-intake returns, window cuts and mirrored underside vertices separate.
PAINT = {
    "chiron": (3, 4),
    "veyron": (3,),
    "p918": (1,),
    "vayanne": (6,),
    "one77": (0,),
    "supercargt": (0,),
    "zerouno": (2,),
    "f488": (2,),
    "veneno": (2,),
    "zonda": (4,),
    "huayra": (3,),
    "nevera": (6,),
    "cslhommage": (4,),
    "evox": (3, 4),
    "w1": (0,),
    "venomf5": (5,),
    "carry": (0, 2),
    "gsxr": (2,),
    "gsxr750": (1,),
    "xdiavel": (2,),
    "iron883": (2,),
    "motocompo": (0,),
    "dt125": (3,),
    "fatboy": (0,),
    "sx125": (0,),
    "fz16": (0,),
    "nightrod": (1,),
}


def paint_normals(doc, blob, index, pos, norm):
    acc = doc["accessors"][index]
    if acc["componentType"] != 5126 or acc["type"] != "VEC3":
        raise ValueError("Expected source float normals")
    _, index_at, groups = np.unique(pos.round(5), axis=0, return_index=True, return_inverse=True)
    mean = np.zeros((len(index_at), 3))
    np.add.at(mean, groups, norm)
    mean /= np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-9)
    dot = np.einsum("ij,ij->i", norm, mean[groups])
    alignment = np.ones(len(index_at))
    np.minimum.at(alignment, groups, dot)
    keep = (alignment[groups] > np.cos(np.deg2rad(8))) & (alignment[groups] < 0.999985)
    if not keep.any():
        return
    view = doc["bufferViews"][acc["bufferView"]]
    normals = np.ndarray(
        (acc["count"], 3),
        "<f4",
        blob,
        offset=view.get("byteOffset", 0) + acc.get("byteOffset", 0),
        strides=(view.get("byteStride", 12), 4),
    )
    normals[keep] = mean[groups[keep]]
    if "min" in acc:
        acc["min"] = normals.min(0).tolist()
    if "max" in acc:
        acc["max"] = normals.max(0).tolist()


def bake(source, output):
    doc, blob = read(source)
    primitives = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    geometry = [
        (p, accessor(doc, blob, p["attributes"]["POSITION"]), accessor(doc, blob, p["attributes"]["NORMAL"]))
        for p in primitives
    ]
    is_wheel = source.name.startswith("wheel")
    if is_wheel:
        radius = max(np.hypot(p[:, 1], p[:, 2]).max() for _, p, _ in geometry)
    seen = set()
    for prim, pos, norm in geometry:
        attr = prim["attributes"]
        if source.name.startswith("body") and prim["material"] in PAINT.get(source.parent.name, ()):
            paint_normals(doc, blob, attr["NORMAL"], pos, norm)
        if "COLOR_0" not in attr:
            continue
        key = attr["COLOR_0"]
        if key in seen:
            raise ValueError(f"Unexpected shared colour accessor in {source}")
        seen.add(key)
        if source.name == "glass.glb":
            lens = lamp_glass(source.parent.name, pos)
            if source.parent.name == "veyron":
                dx = np.minimum(abs(abs(pos[:, 0]) - 0.391), abs(abs(pos[:, 0]) - 0.552)) / 0.072
                radial = np.hypot(dx, (pos[:, 1] - 0.737) / 0.065)
                ring = within(radial, 0.52, 0.83, 0.15)
                colour = np.column_stack((0.44 + 0.54 * ring, 0.045 + 0.11 * ring, 0.055 + 0.095 * ring))
            else:
                colour = np.array([1, 0.13, 0.16])
            gain = 1 - lens[:, None] * (1 - colour)
        elif source.parent.name == "veyron" and source.name.startswith("body") and prim["material"] == 3:
            gain = veyron_panels(pos, accessor(doc, blob, prim["indices"]))
        elif is_wheel:
            gain = wheel(pos, norm, radius, source.parent.name in ("dt125", "sx125"))
        else:
            stamp = coachwork(source.parent.name, prim["material"], pos, norm)
            if stamp is None:
                continue
            mask, colour = stamp
            gain = 1 - mask[:, None] * (1 - np.array(colour))
            if source.parent.name == "p918" and prim["material"] == 1:
                # Four reflector strips behind the two rear lens covers.
                for selected, panel in connected_panels(pos, accessor(doc, blob, prim["indices"])):
                    lo, hi = panel.min(0), panel.max(0)
                    if (
                        hi[2] < -1.85
                        and lo[1] > 0.675
                        and hi[1] < 0.746
                        and np.min(abs(panel[:, 0])) > 0.40
                        and hi[0] - lo[0] > 0.12
                    ):
                        gain[selected] = [1, 0.095, 0.12]
        # Quantize to 32 levels before baking, as adjacent samples then compress together.
        gain = np.round(gain * 31) / 31
        acc = doc["accessors"][key]
        if acc["componentType"] != 5121 or acc["type"] != "VEC4":
            raise ValueError(f"Unexpected vertex colour format in {source}")
        view = doc["bufferViews"][acc["bufferView"]]
        colors = np.ndarray(
            (acc["count"], 4),
            np.uint8,
            blob,
            view.get("byteOffset", 0) + acc.get("byteOffset", 0),
            strides=(view.get("byteStride", 4), 1),
        )
        colors[:, :3] = np.rint(colors[:, :3] * gain).astype(np.uint8)
        if source.name == "glass.glb":
            colors[:, 3] = np.rint(colors[:, 3] * (1 - lens) + 249 * lens).astype(np.uint8)
        if "min" in acc:
            acc["min"] = colors.min(0).tolist()
        if "max" in acc:
            acc["max"] = colors.max(0).tolist()
    write(output, doc, blob)


# Sidewall moulds on the existing unwrapped tyre sheets. The centres and radii
# refer to actual atlas islands. Radius is expressed in units of texture width.
QUAD_TYRE = [(x, y, 0.228) for x in (0.242, 0.749) for y in (0.245, 0.752)]
MOTO_TYRE = [(0.5, 0.5, 0.481)]
TYRE_ATLAS = {
    "chiron": (1, QUAD_TYRE),
    "cslhommage": (1, QUAD_TYRE),
    "evox": (1, QUAD_TYRE),
    "venomf5": (3, QUAD_TYRE),
    "vayanne": (7, QUAD_TYRE),
    "zonda": (1, QUAD_TYRE),
    "gsxr": (1, MOTO_TYRE),
    "gsxr750": (0, MOTO_TYRE),
    "xdiavel": (1, MOTO_TYRE),
    "veneno": (1, [(0.25, 0.246, 0.217), (0.752, 0.243, 0.23), (0.751, 0.755, 0.229)]),
    "huayra": (11, [(0.505, 0.51, 0.482)]),
    "veyron": (10, [(0.50, 0.508, 0.475)]),
    "w1": (23, [(0.50, 0.50, 0.484)]),
    "sx125": (2, [(0.243, 0.49, 0.234), (0.748, 0.49, 0.234)]),
    "carry": (
        3,
        [
            (x, y, 0.077)
            for x, y in [
                (0.096, 0.088),
                (0.274, 0.088),
                (0.450, 0.088),
                (0.096, 0.251),
                (0.274, 0.251),
                (0.450, 0.251),
                (0.096, 0.421),
                (0.274, 0.421),
            ]
        ],
    ),
}


def mould(image, circles):
    width, height = image.size
    base = np.asarray(image.convert("RGBA")).copy()
    for cx, cy, r in circles:
        rad = r * width
        left = max(0, int(cx * width - rad) - 2)
        top = max(0, int(cy * height - rad) - 2)
        right = min(width, int(cx * width + rad) + 3)
        bottom = min(height, int(cy * height + rad) + 3)
        py, px = np.mgrid[top:bottom, left:right]
        dx = (px + 0.5 - cx * width) / rad
        dy = (py + 0.5 - cy * height) / rad
        radius = np.hypot(dx, dy)
        theta = np.arctan2(dy, dx)
        # The shadow and highlight on each raised moulding lip are a texel apart.
        aa = max(0.0035, 0.65 / rad)

        def bead(at):
            return np.exp(-(((radius - at) / aa) ** 2))

        rib = 12 * bead(0.919) - 9 * bead(0.919 + 1.55 * aa) + 7 * bead(0.973) - 7 * bead(0.973 + 1.55 * aa)
        # Short diagonal shoulder sipes and three groups of wear-indicator ribs.
        shoulder = within(radius, 0.929, 0.966, 0.004)
        phase = (theta / (2 * np.pi) * 78 + radius * 4.5) % 1
        sipes = shoulder * (6 * within(phase, 0.07, 0.19, 0.045) - 8 * within(phase, 0.23, 0.39, 0.055))
        marks = within(radius, 0.847, 0.892, 0.009) * within((theta / (2 * np.pi) * 3) % 1, 0.05, 0.19, 0.01)
        mould_line = (
            rib + sipes + marks * (10 * within(phase, 0.02, 0.25, 0.04) - 6 * within(phase, 0.28, 0.5, 0.04))
        )
        region = base[top:bottom, left:right, :3]
        # Preserve bright alloy and existing printed text on combined wheel sheets.
        ink = 1 - ramp(74, 140, region.max(2).astype(float))
        region[:] = np.clip(np.rint(region + mould_line[:, :, None] * ink[:, :, None]), 0, 255)
    return Image.fromarray(base)


# Constant packed (roughness, metalness, ambient visibility) maps for independently
# authored material slots. Large spatially-varying masks keep their original details.
MATERIALS = {
    "chiron": {1: (222, 0, 255)},
    "cslhommage": {1: (222, 0, 255)},
    "evox": {1: (229, 0, 255)},
    "veneno": {1: (225, 0, 255)},
    "venomf5": {3: (223, 0, 255)},
    "zonda": {1: (223, 0, 255)},
    "vayanne": {7: (218, 0, 255), 3: (62, 174, 255), 5: (105, 18, 255)},
    "supercargt": {9: (229, 0, 255), 8: (70, 158, 255), 4: (55, 178, 255)},
    "huayra": {10: (225, 0, 255), 11: (148, 42, 255), 12: (148, 42, 255), 5: (139, 54, 228)},
    "veyron": {
        9: (228, 0, 255),
        10: (199, 9, 255),
        11: (59, 179, 255),
        5: (46, 22, 255),
        6: (46, 22, 255),
    },
    "one77": {16: (222, 0, 255), 15: (62, 173, 255), 3: (82, 143, 244)},
    "f488": {1: (218, 8, 255), 8: (65, 185, 255)},
    "nevera": {3: (223, 0, 255), 0: (85, 162, 255)},
    "zerouno": {8: (223, 0, 255), 9: (53, 24, 255)},
    "w1": {22: (225, 0, 255), 23: (213, 0, 255)},
    "gsxr": {1: (215, 0, 255)},
    "gsxr750": {0: (215, 0, 255)},
    "xdiavel": {1: (219, 0, 255)},
    "dt125": {5: (232, 0, 255), 4: (98, 147, 255), 1: (63, 18, 255)},
    "iron883": {3: (224, 0, 255), 6: (166, 0, 255), 4: (111, 137, 255), 1: (67, 179, 255)},
    "fz16": {12: (225, 0, 255), 2: (159, 0, 255), 1: (60, 173, 255), 7: (48, 14, 255), 8: (51, 12, 255)},
    "nightrod": {2: (223, 0, 255), 0: (58, 172, 255), 3: (85, 140, 255)},
}


def etc_image(image, reference, output):
    data = reference.read_bytes()
    w, h, levels, alpha = struct.unpack_from("<HHBB", data, 4)
    image = image.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    result = bytearray(data[:10])
    encode = etcpak.compress_etc2_rgba if alpha else etcpak.compress_etc2_rgb
    for level in range(levels):
        w, h = image.size
        mip = encode(image.tobytes(), w, h)
        result.extend(struct.pack("<I", len(mip)))
        result.extend(mip)
        if level + 1 < levels:
            image = image.resize((max(4, w // 2), max(4, h // 2)), Image.Resampling.LANCZOS)
    output.write_bytes(result)


DETAIL_SLOT = {
    "carry": 1,
    "chiron": 4,
    "cslhommage": 4,
    "gsxr": 2,
    "gsxr750": 1,
    "fatboy": 0,
    "venomf5": 5,
    "zerouno": 2,
    "f488": 2,
}


def surface_mark(name, point):
    x, y, z = point.T
    x = abs(x)
    if name == "carry":
        # Longitudinal pressed ribs and a transverse lap joint inside the pickup bed.
        area = within(z, -1.56, 0.24, 0.025) * within(x, 0, 0.64, 0.018) * within(y, 0.48, 0.66, 0.02)
        phase = (x / 0.082) % 1
        stamp = area * (0.29 * within(phase, 0.08, 0.21, 0.04) + 0.33 * within(z, -0.79, -0.775, 0.006))
        return stamp, (49, 55, 60)
    if name == "chiron":
        # Mesh insert frames the two engine banks, with alternating louvers.
        area = within(z, -1.47, -0.56, 0.025) * within(x, 0.21, 0.42, 0.014) * ramp(0.78, 0.88, y)
        louver = within(((z + 1.47) / 0.110) % 1, 0.16, 0.52, 0.085)
        return area * (0.36 + 0.38 * louver), (35, 45, 51)
    if name == "cslhommage":
        # Slim double coachline follows the rising side of the long coupe.
        line = y - (0.573 + 0.022 * z + 0.025 * z * z)
        strip = within(line, -0.018, 0.011, 0.004) + 0.8 * within(line, 0.033, 0.043, 0.003)
        return 0.83 * strip * within(z, -1.58, 1.39, 0.075) * ramp(0.72, 0.81, x), (38, 49, 50)
    if name == "gsxr":
        # Two forward-cut bands on the yellow fairing, above the dark belly pan.
        line = y - 0.548 - 0.27 * z
        shape = within(line, -0.044, 0.012, 0.005) + 0.82 * within(line, 0.031, 0.046, 0.004)
        return 0.91 * shape * within(z, -0.22, 0.59, 0.04) * ramp(0.12, 0.18, x), (44, 49, 53)
    if name == "gsxr750":
        # Ribbed knee grips, clipped below the crease of the white fuel tank.
        ellipse = ((z - 0.085) / 0.27) ** 2 + ((y - 0.82 - 0.18 * z) / 0.12) ** 2
        grip = ramp(1.03, 0.83, ellipse) * ramp(0.116, 0.155, x)
        rib = within(((y - 0.17 * z) / 0.025) % 1, 0.19, 0.42, 0.065)
        return grip * (0.76 + 0.18 * rib), (48, 53, 61)
    if name == "fatboy":
        # Narrow welt around the leather saddle, rising towards the pillion.
        edge = 0.142 + 0.024 * np.cos((z + 0.31) * 8)
        stitch = (
            within(x, edge - 0.008, edge + 0.004, 0.003)
            * within(z, -0.69, -0.15, 0.015)
            * within(y, 0.63, 0.82, 0.015)
        )
        return 0.53 * stitch * (0.45 + 0.55 * within((z / 0.022) % 1, 0.12, 0.70, 0.06)), (137, 103, 74)
    if name == "venomf5":
        # Satin ceramic lip and small transverse slots on the roadster's engine cover.
        area = within(x, 0.25, 0.47, 0.016) * within(z, -1.68, -0.76, 0.024) * ramp(0.67, 0.79, y)
        slit = within(((z + 0.75) / 0.145) % 1, 0.10, 0.33, 0.06)
        return area * (0.27 + 0.49 * slit), (34, 44, 48)
    if name == "zerouno":
        # Fine guards on the diagonal blade aft of each side inlet.
        t = y - 0.44 + 0.19 * (z + 0.81)
        rib = within(t, -0.022, 0.013, 0.005) + 0.78 * within(t, 0.044, 0.061, 0.005)
        return 0.73 * rib * within(z, -1.37, -0.46, 0.04) * ramp(0.77, 0.89, x), (58, 64, 65)
    # Ferrari Challenge aero scuff strips follow the outside of the splitter.
    area = within(y, 0.13, 0.27, 0.012) * ramp(0.68, 0.86, x) * within(z, 0.48, 1.93, 0.07)
    return area * (0.29 + 0.34 * within(y, 0.176, 0.193, 0.005)), (39, 41, 43)


def print_detail(doc, blob, image, slot, name):
    # Resolve UV conflicts before painting. Seam padding only fills blank pixels.
    # Fifty-centimetre panels are drawn at over a hundred texels on the target atlases.
    w, h = image.size
    scale = min(1, 768 / max(w, h))
    shape = (round(h * scale), round(w * scale))
    field = np.zeros(shape, np.float32)
    covered = np.zeros(shape, bool)
    clear = np.zeros(shape, bool)
    tex = doc["materials"][slot]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    for mesh in parts(doc, blob):
        material = doc["materials"][mesh["material"]]["pbrMetallicRoughness"]
        if material.get("baseColorTexture", {}).get("index") != tex:
            continue
        # The Carry UV has one edge 0.0026 outside the sheet. Clamp that padded edge only.
        if mesh["uv"].min() < -0.003 or mesh["uv"].max() > 1.002:
            raise ValueError(f"Repeated UV in {name} detail slot")
        mesh["uv"] = np.clip(mesh["uv"], 0, 1)
        for iy, ix, point in fragments(mesh, shape):
            mark, colour = surface_mark(name, point)
            covered[iy, ix] = True
            clear[iy, ix] |= mark < 0.005
            field[iy, ix] = np.maximum(field[iy, ix], mark)
    field[clear] = 0
    extend(field, covered, 3)
    mask = Image.fromarray(np.rint(255 * np.clip(field, 0, 1)).astype(np.uint8))
    mask = mask.resize(image.size, Image.Resampling.BILINEAR)
    print(f"{name}: {np.count_nonzero(field > 0.06)} printed atlas texels", flush=True)
    rgba = image.convert("RGBA")
    result = Image.composite(Image.new("RGBA", image.size, (*colour, 255)), rgba, mask)
    result.putalpha(rgba.getchannel("A"))
    return result


def finish_materials(car, out):
    for slot, value in MATERIALS.get(car.name, {}).items():
        path = car / f"body.k{slot + 1}.png"
        old = Image.open(path).convert("RGB")
        if old.size != (4, 4) or old.getextrema()[0][0] != old.getextrema()[0][1]:
            continue
        mask = Image.new("RGB", old.size, value)
        mask.save(out / path.name, optimize=True)
        etc_image(mask, path.with_suffix(".etc"), out / path.with_suffix(".etc").name)
    edits = {}
    if car.name in TYRE_ATLAS:
        slot, circles = TYRE_ATLAS[car.name]
        edits[slot] = lambda doc, blob, image: mould(image, circles)
    if car.name in DETAIL_SLOT:
        detail = DETAIL_SLOT[car.name]
        edits[detail] = lambda doc, blob, image: print_detail(doc, blob, image, detail, car.name)
    for slot, edit in edits.items():
        bake_texture(car, out, slot, edit)


def bake_texture(car, out, slot, edit):
    path = out / "body.glb"
    doc, blob = read(path)
    materials = doc["materials"]
    texture = materials[slot]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    source = doc["textures"][texture]["source"]
    ref = doc["images"][source]
    target = ref["bufferView"]
    view = doc["bufferViews"][target]
    offset = view.get("byteOffset", 0)
    old = Image.open(BytesIO(blob[offset : offset + view["byteLength"]]))
    result = edit(doc, blob, old)
    encoded = BytesIO()
    if ref["mimeType"] == "image/jpeg":
        result.convert("RGB").save(encoded, "JPEG", quality=94, subsampling=0, optimize=True)
    else:
        result = result.convert("RGB") if old.mode == "RGB" else result
        result.save(encoded, "PNG", optimize=True)
    replacement = encoded.getvalue()
    padded = (view["byteLength"] + 3) & ~3
    encoded_length = (len(replacement) + 3) & ~3
    blob[offset : offset + padded] = replacement + b"\0" * (encoded_length - len(replacement))
    view["byteLength"] = len(replacement)
    for other in doc["bufferViews"]:
        if other.get("byteOffset", 0) > offset:
            other["byteOffset"] += encoded_length - padded
    write(path, doc, blob)
    for i, mat in enumerate(materials):
        info = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture", {})
        if "index" in info and doc["textures"][info["index"]]["source"] == source:
            etc = car / f"body.m{i + 1}.etc"
            if etc.exists():
                etc_image(result, etc, out / etc.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.stock.resolve() == args.out.resolve():
        parser.error("Stock source and output must be separate")
    for body in sorted(args.stock.glob("*/body.glb")):
        car = body.parent
        out = args.out / car.name
        out.mkdir(parents=True, exist_ok=True)
        bodies = [] if car.name == "trevita" else sorted(car.glob("body*.glb"))
        if car.name in ("p918", "veyron"):
            bodies.append(car / "glass.glb")
        for part in [*bodies, *sorted(car.glob("wheel*.glb"))]:
            bake(part, out / part.name)
        finish_materials(car, out)


if __name__ == "__main__":
    main()
