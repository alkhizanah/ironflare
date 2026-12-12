"""Rest topology for the first-person tactical glove, in wrist-local metres."""

import math
from dataclasses import dataclass

import numpy as np

import vmhandgeo as geo


@dataclass(frozen=True)
class Digit:
    mcp: tuple
    lengths: tuple
    width: float
    splay: float
    rest_curl: tuple


DIGITS = {
    "index": Digit((-.030, .096, .001), (.038, .022, .016), .0095, .067, (.09, .22, .12)),
    "middle": Digit((-.010, .100, .002), (.042, .025, .018), .0100, .015, (.13, .23, .13)),
    "ring": Digit((.010, .096, .000), (.040, .023, .017), .0094, -.063, (.20, .30, .17)),
    "pinky": Digit((.028, .084, -.003), (.032, .018, .015), .0082, -.145, (.27, .36, .20)),
}

# Length, radial edge, ulnar edge, dorsal depth, and palmar depth.
PALM_SECTIONS = (
    (-.006, -.028, .032, .0205, .0205),
    (.010, -.032, .033, .0180, .0200),
    (.027, -.038, .036, .0165, .0220),
    (.044, -.043, .037, .0160, .0225),
    (.061, -.045, .038, .0155, .0205),
    (.076, -.044, .038, .0150, .0170),
)
THUMB_BASE = (-.023, .029, -.008)
THUMB_LENGTHS = (.039, .026, .020)
THUMB_AZIMUTH = .63
THUMB_CURL = (.29, .13, .24)
PALM_SIDES = geo.N_PALM
DIGIT_SIDES = geo.N_THUMB

# Each finger supplies splay and three flexion angles. Thumb additionally
# supplies axial roll at the base, before flexion at each of its joints.
FOREGRIP_POSES = {
    "guard_liner": {
        "index": (.262, -.143, 1.250, .807),
        "middle": (.196, .517, 1.345, .827),
        "ring": (-.241, 1.183, 1.035, .625),
        "pinky": (-.343, 1.342, .878, .517),
        "thumb": (.560, .444, .243, .037, .370),
    },
    "guard_l": {
        "index": (-.127, .104, 1.242, .672),
        "middle": (-.155, .979, 1.003, .562),
        "ring": (-.105, 1.324, .665, .411),
        "pinky": (-.090, 1.399, .381, .236),
        "thumb": (.691, -.085, -.083, .605, .738),
    },
}


def bones(base, lengths, frame, curl):
    positions = [np.array(base, dtype=float)]
    frames = []
    for length, flexion in zip(lengths, curl):
        frame = frame @ geo.rx(-flexion)
        frames.append(frame)
        positions.append(positions[-1] + frame[:, 1] * length)
    return positions, frames


def digit_loft(mesh, name, chain, width, thumb=False):
    joints, frames = chain
    stations = [(joints[0], frames[0], width, width)]
    centers = []

    def add(p, f, w, dorsal, depression, joint, weight):
        stations.append((p, f, width * w, width * dorsal))
        centers.append((joint, weight, depression))

    for j, frame in enumerate(frames):
        a, b = joints[j:j + 2]
        # Joint loops keep the dorsal fabric full while the palm side folds.
        if j > 0:
            mid = geo.slerp_rot(frames[j - 1], frame, .5)
            rounding = .0018 * (frame[:, 1] - frames[j - 1][:, 1])
            add(a + rounding, mid, 1.01 - j * .080, .99 - j * .12, .0013, j, .5)
        radial = (1.08, .92, .82)[j] if thumb else (1.02, .88, .77)[j]
        if j == 0 and not thumb:
            add(a + (b - a) * .08, frame, radial * 1.01, .98, 0, 0, .20)
        for t, narrowing in ((.18, 1.0), (.64, .98), (.88, .95)) if j < 2 else ((.27, 1.0), (.77, .96)):
            weight = min(1.0, t / .30)
            z_shift = .0015 if thumb and j == 0 else .0007
            add(a + (b - a) * t - z_shift * frame[:, 2], frame,
                radial * narrowing, radial * .9, 0, j, weight)
    add(joints[-1] - frames[-1][:, 1] * .0038, frames[-1], .65, .57, 0, 2, 1)
    add(joints[-1] - frames[-1][:, 1] * .0011, frames[-1], .32, .30, 0, 2, 1)
    loft = mesh.tube(name, stations, DIGIT_SIDES, power=2.6)
    stride = DIGIT_SIDES + 1
    for k, (joint, weight, flatten) in enumerate(centers, start=1):
        for i in range(stride):
            v = loft["first"] + k * stride + i
            c = math.cos(math.tau * i / DIGIT_SIDES)
            mesh.v[v] += stations[k][1][:, 2] * (max(0, -c) * flatten)
            mesh.skin[v] = (name, joint, weight)
    for v in range(loft["first"] + stride * len(stations), loft["last"]):
        mesh.skin[v] = (name, 2, 1.0)
    return loft


def palm_shell(mesh):
    sections = [
        (np.array(((radial + ulnar) / 2, y, (dorsal - volar) / 2)), np.eye(3),
         (ulnar - radial) / 2, (dorsal + volar) / 2)
        for y, radial, ulnar, dorsal, volar in PALM_SECTIONS
    ]
    palm = mesh.tube("palm", sections, PALM_SIDES, cap_end=False, power=2.7)
    for i in range(1, len(sections)):
        y = sections[i][0][1]
        for j in range(PALM_SIDES + 1):
            v = palm["first"] + i * (PALM_SIDES + 1) + j
            x, _, z = mesh.v[v]
            if z >= 0:
                continue
            # The thenar and hypothenar pads flank the shallower center.
            near_thumb = math.exp(-((x + .026) / .016) ** 2 - ((y - .037) / .026) ** 2)
            heel = math.exp(-((x - .023) / .018) ** 2 - ((y - .032) / .033) ** 2)
            trough = math.exp(-(x / .018) ** 2 - ((y - .053) / .033) ** 2)
            mesh.v[v][2] += (z / .020) * (.005 * near_thumb + .004 * heel - .005 * trough)
    return palm


def web(mesh, palm, fingers):
    # The three shared side loops form the interdigital webs. The outer
    # edges continue the palm outline and the tops form the knuckle ridge.
    sides = [
        [(x, y + shift, z) for shift, z in zip((0, -.003, -.003, .001), np.linspace(up, down, 4))]
        for x, y, up, down in (
            (-.041, .090, .008, -.008), (-.021, .089, .012, -.012),
            (.000, .092, .013, -.012), (.020, .085, .011, -.012),
            (.038, .082, .006, -.009),
        )
    ]
    tops, bottoms = [], []
    for spec in DIGITS.values():
        x, y, z = spec.mcp
        tops.append((x, y + .002, z + .014))
        bottoms.append((x, y - .002, z - .012))

    for top, bottom, left, right, finger in zip(tops, bottoms, sides, sides[1:], fingers):
        rim = [top, *right, bottom, *reversed(left)]
        for i, co in enumerate(rim + rim[:1]):
            mesh.v[finger["first"] + i] = np.array(co)

    outline = [sides[2][0], tops[2], sides[3][0], tops[3], *sides[4],
               bottoms[3], sides[3][-1], bottoms[2], sides[2][-1],
               bottoms[1], sides[1][-1], bottoms[0], *reversed(sides[0]),
               tops[0], sides[1][0], tops[1]]
    outer = len(mesh.v)
    for k in range(palm["first"], palm["last"]):
        u, v = mesh.uv[k]
        mesh.uv[k] = (u, .76 * v)
    for k, co in enumerate(outline + outline[:1]):
        mesh.v.append(np.array(co))
        mesh.uv.append((k / len(outline), .83 + min(.17, (co[1] - .076) / .14)))
    mesh.islands.append({**palm, "first": outer, "last": len(mesh.v)})
    inner = palm["first"] + (len(PALM_SECTIONS) - 1) * (PALM_SIDES + 1)
    i = j = 0
    while i < PALM_SIDES or j < len(outline):
        if (i + 1) * len(outline) <= (j + 1) * PALM_SIDES:
            mesh.f.append((inner + i, inner + i + 1, outer + j))
            i += 1
        else:
            mesh.f.append((inner + i, outer + j + 1, outer + j))
            j += 1
        mesh.part.append("palm")


def knuckle_panels(mesh):
    dorsal = []
    for face, part in zip(mesh.f, mesh.part):
        if part == "palm":
            for k in range(1, len(face) - 1):
                tri = np.array([mesh.v[face[j]] for j in (0, k, k + 1)])
                edges = (tri[1:, :2] - tri[0, :2]).T
                if tri[:, 2].max() > 0 and abs(np.linalg.det(edges)) > 1e-9:
                    dorsal.append((tri, np.linalg.inv(edges)))

    def height(xy):
        hits = []
        for tri, inverse in dorsal:
            u, v = inverse @ (xy - tri[0, :2])
            if min(u, v, 1 - u - v) >= -1e-4:
                hits.append(tri[0, 2] * (1 - u - v) + tri[1, 2] * u + tri[2, 2] * v)
        return max(hits, default=.010)

    outline = np.array([(-.57, -1), (.52, -1), (1, -.57), (.91, .57),
                        (.50, 1), (-.53, 1), (-.95, .60), (-1, -.53)])
    for i, spec in enumerate(DIGITS.values()):
        x, y, _ = spec.mcp
        center = np.array([x, y - .014])
        base = len(mesh.v)
        for inset, lift in ((1, -.0012), (.82, .0032)):
            for p in outline:
                xy = center + p * (spec.width * .82, .009) * inset
                mesh.v.append(np.array([*xy, height(xy) + lift]))
                mesh.uv.append(((p[0] * inset + 1) / 2, (i + (p[1] * inset + 1) / 2) / len(DIGITS)))
        n = len(outline)
        for k in range(n):
            j = (k + 1) % n
            mesh.f.append((base + k, base + j, base + n + j, base + n + k))
            mesh.part.append("pad")
        mesh.f.append(tuple(range(base + n, base + 2 * n)))
        mesh.part.append("pad")
        mesh.islands.append({"name": "pad", "first": base, "last": len(mesh.v)})


def rest_surface(mesh):
    mesh.skin = {}
    mesh.weld = True
    palm = palm_shell(mesh)
    fingers = []
    skeleton = {}
    for name, spec in DIGITS.items():
        chain = bones(spec.mcp, spec.lengths, geo.rz(spec.splay), spec.rest_curl)
        skeleton[name] = chain
        fingers.append(digit_loft(mesh, name, chain, spec.width))
    thumb_chain = bones(THUMB_BASE, THUMB_LENGTHS,
                        geo.rz(THUMB_AZIMUTH) @ geo.ry(.53), THUMB_CURL)
    skeleton["thumb"] = thumb_chain
    thumb = digit_loft(mesh, "thumb", thumb_chain, .0115, thumb=True)
    geo.join_thumb(mesh, palm, thumb)
    web(mesh, palm, fingers)
    knuckle_panels(mesh)
    return skeleton


def articulate(mesh, rest, target):
    for vertex, (name, joint, blend) in mesh.skin.items():
        rest_points, rest_axes = rest[name]
        target_points, target_axes = target[name]
        p = mesh.v[vertex]
        current = target_axes[joint] @ rest_axes[joint].T @ (p - rest_points[joint]) + target_points[joint]
        previous = p
        if joint > 0:
            parent = joint - 1
            previous = target_axes[parent] @ rest_axes[parent].T @ (p - rest_points[parent]) + target_points[parent]
        mesh.v[vertex] = previous * (1 - blend) + current * blend


def foregrip_surface(mesh, pose):
    rest = rest_surface(mesh)
    angles = FOREGRIP_POSES[pose.name]
    target = {
        name: bones(digit.mcp, digit.lengths, geo.rz(angles[name][0]), angles[name][1:])
        for name, digit in DIGITS.items()
    }
    yaw, roll, *curl = angles["thumb"]
    target["thumb"] = bones(THUMB_BASE, THUMB_LENGTHS, geo.rz(yaw) @ geo.ry(roll), curl)
    articulate(mesh, rest, target)
    mesh.v = [pose.to_world(p) for p in mesh.v]
