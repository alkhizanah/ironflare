#!/usr/bin/env python3
"""Bake Ironflare fight guides into SWC1. Requires NumPy, game assets and the extracted reference/ directory.

python3 tools/sword/retarget.py <kit>/reference [--base original-swordclips.bin]
All targets are consumed offline. Uses the tracked pre-retarget SWC1 object by
default so rebuilding never compounds the retarget offsets.
"""

import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / "src/client"
BASE = "2af7971246b23609659e61a15e4639a16cbf35b0"
BONES = ["hips", "spine.001", "spine.002", "spine.003", "neck", "head"]
for side in "LR":
    BONES += [
        n + "." + side for n in ("shoulder", "upper_arm", "forearm", "hand", "thigh", "shin", "foot", "toe")
    ]
PARENT = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 0, 10, 11, 12, 3, 14, 15, 16, 0, 18, 19, 20]
X, Y, Z = np.eye(3)
STRIDE = 140


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def matrix(q):
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def rotation(axis, angle):
    return matrix([*(axis * math.sin(angle / 2)), math.cos(angle / 2)])


def swing(a, b, weight, limit=1.5):
    a, b = unit(a), unit(b)
    cross = np.cross(a, b)
    n = np.linalg.norm(cross)
    if n < 1e-7:
        return np.eye(3)
    # Fade ambiguous, nearly opposite guides instead of flipping the joint roll.
    k = smooth((1 + a @ b) / 0.08)
    return rotation(cross / n, weight * min(limit, math.atan2(n, a @ b)) * k)


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def unpack(data):
    v = int.from_bytes(data, "little")
    xyz = np.array([((v >> (15 * k) & 32767) / 32767 - 0.5) * math.sqrt(2) for k in range(3)])
    return np.insert(xyz, v >> 45 & 3, math.sqrt(max(0, 1 - xyz @ xyz)))


def quat(r):
    # Largest-diagonal conversion stays well-conditioned through full turns.
    x, y, z = r.diagonal()
    a, b, c = r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]
    d, e, f = r[0, 1] + r[1, 0], r[0, 2] + r[2, 0], r[1, 2] + r[2, 1]
    m = np.array(
        [
            [1 + x - y - z, d, e, a],
            [d, 1 - x + y - z, f, b],
            [e, f, 1 - x - y + z, c],
            [a, b, c, 1 + x + y + z],
        ]
    )
    return unit(m[np.argmax(m.diagonal())])


def pack(q):
    i = int(np.argmax(np.abs(q)))
    opts = np.delete(q * np.sign(q[i]), i)
    bits = np.rint((opts / math.sqrt(2) + 0.5) * 32767).astype(int)
    return ((i << 45) | sum(int(x) << (15 * k) for k, x in enumerate(bits))).to_bytes(6, "little")


def skeleton():
    raw = (CLIENT / "assets/characters/abyss.glb").read_bytes()
    nodes = json.loads(raw[20 : 20 + struct.unpack_from("<I", raw, 12)[0]])["nodes"]
    local = {n["name"]: np.array(n["translation"]) for n in nodes if "translation" in n}
    links = [local["DEF-" + n] for n in BONES]
    thumb = unit(local["DEF-f_index.01.R"] - local["DEF-f_pinky.01.R"])
    finger = local["DEF-f_middle.01.R"]
    return links, thumb, finger * 0.78 + np.cross(thumb, unit(finger)) * 0.035


def fk(hip, local, links):
    pts, world = [hip], [local[0]]
    for j, p in enumerate(PARENT[1:], 1):
        world.append(world[p] @ local[j])
        pts.append(pts[p] + world[p] @ links[j])
    return np.array(pts), np.array(world)


def guides(folder):
    full = json.loads((folder / "full-fight.json").read_text())
    frames = {}
    for clip in full["clips"]:
        raw = json.loads((folder / clip["file"]).read_text())
        assert raw["fps"] == 60
        for f in raw["frames"]:
            idx = f["frame"]
            if idx in frames:
                assert frames[idx] == f
            frames[idx] = f
    assert len(full["clips"]) == 8 and len(frames) == 391
    keys = [
        f
        for i, f in sorted(frames.items())
        if not i or f["simulation_tick"] != frames[i - 1]["simulation_tick"]
    ]
    assert len(keys) == 384
    for contact in full["blade_contacts"]:
        pair = frames[contact["frame"]]
        points = []
        for role in ("attacker", "defender"):
            a = np.array(pair[role]["edge_start"])
            points.append(a + (pair[role]["tip"] - a) * contact[role + "_fraction"])
        assert np.linalg.norm(points[0] - points[1]) < 0.0001
    tracks = []
    for role, hand in (("attacker", 1), ("defender", -1)):
        # Z-up to Y-up, then align each fighter's forward with model +Z.
        target = {}
        for key in keys[0][role]:
            x, y, z = np.array([f[role][key] for f in keys]).T
            target[key] = np.array([hand * y, z, hand * x]).T
        for axis in ("hip", "shoulder"):
            vec = target["left_" + axis] - target["right_" + axis]
            target[axis + "_yaw"] = np.unwrap(np.arctan2(-vec[:, 2], vec[:, 0]))
        lean = target["neck"] - target["pelvis"]
        target["pitch"] = np.unwrap(np.arctan2(lean[:, 2], lean[:, 1]))
        tracks.append(target)
    return np.array([f["frame"] for f in keys]), tracks


# Clip id: actor (0 = dark), reference frames in normalized gameplay time,
# strength, and original authoritative contact time in seconds, if any.
# The second kit has the same moves authored on its own slower timing.
CURVES = {
    1: (0, [(0, 4), (0.13, 15), (0.25, 22), (0.39, 32), (0.68, 42), (1, 48)], 1.0, 0.24),
    2: (0, [(0, 52), (0.17, 63), (0.35, 69), (0.56, 80), (1, 90)], 0.98, 0.21),
    3: (0, [(0, 158), (0.12, 175), (0.18, 181), (0.28, 189), (0.36, 194), (0.76, 201), (1, 204)], 1.0, 0.235),
    4: (0, [(0, 194), (0.41, 226), (0.7, 235), (1, 241)], 1.0, 0.35),
    5: (0, [(0, 154), (0.11, 163), (0.25, 171), (0.47, 176), (0.7, 179), (0.9, 182), (1, 184)], 1.0, None),
    6: (0, [(0, 177), (0.08, 183), (0.24, 194), (0.55, 201), (1, 205)], 1.0, 0.18),
    7: (1, [(0, 141), (0.36, 154), (0.76, 164), (1, 170)], 0.55, 0.26),
    8: (1, [(0, 72), (0.28, 84), (0.53, 92), (0.74, 96), (1, 101)], 0.75, 0.2),
    9: (0, [(0, 70), (0.5, 91), (1, 95)], 0.66, None),
    10: (0, [(0, 154), (0.29, 171), (0.48, 176), (0.65, 181), (1, 194)], 1.0, None),
    11: (0, [(0, 79), (0.55, 93), (1, 97)], 0.65, None),
    12: (1, [(0, 107), (0.5, 117), (1, 129)], 0.63, None),
    13: (1, [(0, 12), (0.09, 32), (0.24, 41), (1, 42)], 0.42, None),
    14: (1, [(0, 29), (0.48, 32), (1, 40)], 0.70, None),
    15: (1, [(0, 114), (0.34, 129), (1, 134)], 0.45, 0.21),
    16: (0, [(0, 114), (0.23, 134), (0.54, 145), (1, 154)], 0.75, 0.15),
    17: (1, [(0, 194), (0.38, 203), (1, 214)], 0.72, None),
    18: (1, [(0, 226), (0.47, 238), (1, 246)], 0.66, None),
    19: (1, [(0, 312), (0.4, 327), (1, 351)], 0.76, None),
    20: (1, [(0, 312), (0.33, 342), (1, 390)], 0.62, None),
    21: (
        0,
        [(0, 228), (0.07, 241), (0.32, 281), (0.39, 287), (0.54, 300), (0.68, 312), (1, 370)],
        0.78,
        None,
    ),
    22: (1, [(0, 228), (0.39, 268), (0.68, 312), (1, 358)], 0.54, None),
    27: (0, [(0, 0), (0.65, 21), (1, 26)], 0.46, None),
    28: (1, [(0, 0), (0.65, 21), (1, 24)], 0.5, None),
    29: (1, [(0, 8), (0.66, 26), (1, 32)], 0.42, None),
    32: (1, [(0, 226), (0.42, 234), (1, 241)], 0.65, None),
    33: (1, [(0, 312), (0.4, 320), (1, 332)], 0.70, None),
}


def aim_chain(i, start, end, hint, points, world, out):
    """Analytic two-bone reach retaining the rig's axial roll and bone lengths."""
    u = points[i + 1] - points[i]
    v = points[i + 2] - points[i + 1]
    a, b = np.linalg.norm(u), np.linalg.norm(v)
    axis = unit(end - start)
    reach = np.clip(np.linalg.norm(end - start), abs(a - b) + 0.0001, a + b - 0.0001)
    bend = hint - axis * (axis @ hint)
    if np.linalg.norm(bend) < 0.01:
        bend = u - axis * (axis @ u)
    d = (reach * reach + a * a - b * b) / (2 * reach)
    joint = d * axis + math.sqrt(max(0, a * a - d * d)) * unit(bend)
    out[i] = swing(u, joint, 1, math.pi) @ world[i]
    out[i + 1] = swing(v, reach * axis - joint, 1, math.pi) @ world[i + 1]


def solve(hip, local, ref, weight, flags, second, kit, rig):
    links, thumb, grip = rig
    p, w = fk(hip, local, links)
    out = w.copy()
    # Stagger the pelvis, ribs and head. Use the source hip drop, never its
    # horizontal translation. Collision and foot-lock still own root motion.
    hip = hip.copy()
    hip[1] += weight * np.clip(0.88 + (ref["pelvis"][1] - 0.78) * 0.95 - hip[1], -0.26, 0.045)
    side = p[7] - p[15]
    hips = math.sin(ref["hip_yaw"] - math.atan2(-w[0, 2, 0], w[0, 0, 0])) * 0.52
    chest = math.sin(ref["shoulder_yaw"] - math.atan2(-side[2], side[0])) * 0.72
    for i in range(6):
        f = min(i / 3, 1)
        turn = rotation(Y, (hips + (chest - hips) * f) * weight)
        lean = swing(
            turn @ (p[4] - p[0]),
            ref["neck"] - ref["pelvis"],
            weight * ((0.41 + 0.8 * f) if weight >= 0.98 else (0.14 + 0.79 * f)),
            1.48,
        )
        out[i] = lean @ turn @ w[i]
    out[5] = swing(p[5] - p[4], ref["head"] - ref["neck"], weight * 0.54) @ w[5]
    spine = hip + sum((out[j] @ links[j + 1] for j in range(3)))
    for side, arm, leg in (("left_", 7, 10), ("right_", 15, 18)):
        shoulder = arm - 1
        hand = arm + 2
        out[shoulder] = out[3] @ local[shoulder]
        start = spine + out[3] @ links[shoulder] + out[shoulder] @ links[arm]
        if arm == 15:
            out[hand] = swing(w[hand] @ thumb, ref["tip"] - ref["grip"], 0.76 * weight, 1.86) @ w[hand]
            # Aim with the palm socket, not the forearm joint.
            old = p[hand] + w[hand] @ grip
            goal = hip + (ref["grip"] - ref["pelvis"]) * 1.05
            end = old + (goal - old) * (0.64 * weight) - out[hand] @ grip
        else:
            # Shield must still cover the torso. A two-handed grip is restored
            # by the game's final support-hand pass after blade deflection.
            gain = (0.64 if kit else 0.29) * (1 - second * 0.91)
            goal = hip + ref["left_wrist"] - ref["pelvis"]
            end = p[hand] + gain * weight * (goal - p[hand])
        pole = p[arm + 1] - p[arm]
        pole += 0.51 * weight * (ref[side + "elbow"] - ref[side + "shoulder"] - pole)
        aim_chain(arm, start, end, pole, p, w, out)
        start = hip + out[0] @ links[leg]
        end = p[leg + 2].copy()
        if not flags & (1 if leg == 10 else 2):
            goal = hip + ref[side + "ankle"] - ref["pelvis"]
            end += np.clip(goal - end, -0.22, 0.22) * weight * 0.55
            end[1] = max(end[1], p[leg + 2, 1])
        pole = p[leg + 1] - p[leg]
        pole += weight * 0.38 * (ref[side + "knee"] - ref[side + "hip"] - pole)
        aim_chain(leg, start, end, pole, p, w, out)
    return hip, np.array([out[0]] + [out[j].T @ out[i] for i, j in enumerate(PARENT) if i])


# The old steel path remains the gameplay contract. Pin the wrist separately
# so the rest of the body keeps moving during a chained contact.
WINDOWS = {
    1: (0.2, 0.29),
    2: (0.17, 0.26),
    3: (0.19, 0.29),
    4: (0.3, 0.41),
    6: (0.13, 0.24),
    7: (0.21, 0.33),
    8: (0.12, 0.30),
    15: (0.17, 0.26),
    16: (0.11, 0.20),
}


def steel_free(i, kit, j):
    t = j / 60 / (1.12 if kit else 1)
    a, b = WINDOWS[i]
    return smooth((max(a - t, t - b) - 1 / 60) / 0.077)


CHAIN = {1, 2, 3, 4, 6}


def weight_at(i, kit, j, n):
    weight = smooth(j / (7 if i == 3 else 5 if i in CHAIN else 6)) * smooth((n - 1 - j) / 7)
    if i == 13:
        # At one second the guard starts looping its second half.
        weight *= smooth((54 - j) / 18)
    if i in WINDOWS and i not in CHAIN:
        t = j / 60 / (1.12 if kit else 1)
        a, b = WINDOWS[i]
        weight *= smooth((max(a - t, t - b) - 1 / 60) / 0.105)
    if i in (21, 22):
        weight *= smooth((min(abs(j / 60 - 0.66), abs(j / 60 - 1.15)) - 0.034) / 0.087)
    return weight


def clearance(hip, local, rig, kit):
    """Finite pommel-to-tip segment against the wearer's torso and helmet."""
    links, thumb, grip = rig
    p, w = fk(hip, local, links)
    hilt = p[17] + w[17] @ grip
    axis = w[17] @ thumb
    centers = p[[0, 1, 2, 3, 4, 5]].copy()
    centers[-1] += (p[5] - p[4]) * 0.85
    rel = centers - hilt
    nearest = np.clip(rel @ axis, -0.19, (1.35 if kit else 0.95) / 0.95)
    gaps = np.linalg.norm(rel - nearest[:, None] * axis, axis=1)
    return np.min(gaps - [0.20, 0.20, 0.22, 0.223, 0.164, 0.20])


def arm_weights(bases, offsets, weights, rig, kit):
    # Arm IK can find an otherwise valid solution on the wrong side of
    # clothing, particularly when the body turns under a long axe. Reduce
    # only that additional reach and preserve the authored shoulder roll.
    gains = np.ones(len(bases))
    for j, (hip, local) in enumerate(bases):
        if not weights[j]:
            continue
        delta = offsets[j, 1:].reshape(-1, 4) * weights[j]
        delta[:, 3] += 1 - weights[j]
        pose = np.array([matrix(unit(q)) for q in delta]) @ local
        if clearance(hip, pose, rig, kit) >= 0:
            continue
        for step in range(7, -1, -1):
            gain = step / 8
            arm = delta[14:18] * gain
            arm[:, 3] += 1 - gain
            pose[14:18] = np.array([matrix(unit(q)) for q in arm]) @ local[14:18]
            if clearance(hip, pose, rig, kit) >= 0:
                break
        # Keep the neighboring corrections continuous through the near miss.
        for k in range(max(0, j - 6), min(len(gains), j + 7)):
            gains[k] = min(gains[k], gain + (1 - gain) * smooth(abs(j - k) / 7))
    return gains


def pin_wrist(h0, base, hip, local, free, rig):
    # Recover the original world-space blade pose as a separate constraint.
    # Move the clavicle first so the elbow never has to hyperextend.
    links, _, _ = rig
    p, w = fk(h0, base, links)
    q, r = fk(hip, local, links)
    goal = p[17] + (q[17] - p[17]) * free
    end = q[15]
    dist = np.linalg.norm(links[16]) + np.linalg.norm(links[17])
    for _ in range(4):
        need = np.linalg.norm(goal - end) - dist
        if need <= 0:
            break
        r[14] = swing(end - q[14], end - q[14] + unit(goal - end) * (need + 0.001), 1, 0.18) @ r[14]
        end = q[14] + r[14] @ links[15]
    pole = (p[16] - p[15]) * (1 - free) + (q[16] - q[15]) * free
    # Preserve the original elbow roll near full extension to avoid a
    # discontinuity when the guide elbow crosses the shoulder-wrist line.
    arm_frames = r.copy()
    for bone in (15, 16):
        d = quat(r[bone] @ w[bone].T)
        d *= 1 if d[-1] >= 0 else -1
        arm_frames[bone] = matrix(unit(d * free + np.array([0, 0, 0, 1 - free]))) @ w[bone]
    source = q.copy()
    source[16] = source[15] + arm_frames[15] @ links[16]
    source[17] = source[16] + arm_frames[16] @ links[17]
    aim_chain(15, end, goal, pole, source, arm_frames, r)
    # Interpolate in model space so the hand orientation is independent of
    # any additional shoulder or elbow correction.
    d = quat(r[17] @ w[17].T)
    d *= 1 if d[-1] >= 0 else -1
    r[17] = matrix(unit(d * free + np.array([0, 0, 0, 1 - free]))) @ w[17]
    for bone in range(14, 18):
        local[bone] = r[PARENT[bone]].T @ r[bone]
    return np.linalg.norm(goal - end) - dist


def bake_clip(data, i, kit, n, at, frames, tracks, rig):
    role, curve, power, _ = CURVES[i]
    track = tracks[role]
    # Convert knots first, so duplicate hit-stop ticks take no authored time.
    times, samples = zip(*curve)
    ticks = np.arange(len(frames))
    samples = np.interp(samples, frames, ticks)
    offsets, bases, weights, flips = [], [], [], []
    for j in range(n):
        a = at + j * STRIDE
        hip = np.array(struct.unpack_from("<hhh", data, a)) / 8000
        local = np.array([matrix(unpack(data[x : x + 6])) for x in range(a + 6, a + 138, 6)])
        f = np.interp(j / (n - 1), times, samples)
        src = np.interp(f, ticks, frames)
        left = min(int(f), len(frames) - 2)
        ref = {k: v[left] + (f - left) * (v[left + 1] - v[left]) for k, v in track.items()}
        flip = 0
        if i == 21 and 241 < src < 281:
            # Unwind before solving the two chains; apply the somersault as a
            # single root rotation. Never wrap pitch when crossing upside-down.
            begin, end = np.interp([241, 281], frames, track["pitch"])
            flip = -math.tau * np.clip((ref["pitch"] - begin) / (end - begin), 0, 1)
            upright = rotation(X, -flip)
            for k, v in ref.items():
                if v.ndim:
                    ref[k] = ref["pelvis"] + upright @ (v - ref["pelvis"])
        h, pose = solve(hip, local, ref, power, data[a + 138], data[a + 139] / 255, kit, rig)
        delta = np.array([quat(r) for r in pose @ local.transpose(0, 2, 1)])
        delta[delta[:, 3] < 0] *= -1
        # Limit additional local twist near a fully extended IK chain.
        delta[:, :3] *= np.minimum(1, 0.54 / np.maximum(1e-7, np.linalg.norm(delta[:, :3], axis=1)))[:, None]
        delta[:, 3] = np.sqrt(1 - (delta[:, :3] ** 2).sum(axis=1))
        offsets.append(np.r_[h[1] - hip[1], delta.flatten()])
        bases.append((hip, local))
        weights.append(weight_at(i, kit, j, n))
        flips.append((flip, ref["pelvis"][1]))
    # Smooth just the additive offsets. The native steel's fast acceleration
    # and the planted contact keys are untouched by this low-pass filter.
    pad = np.pad(offsets, ((2, 2), (0, 0)), mode="edge")
    smooth_offsets = sum(k * pad[j : j + n] for j, k in enumerate([1, 4, 6, 4, 1])) / 16
    if i in CHAIN or i in (5, 10):
        # The source evasion changes direction sharply at the bottom.
        # Spread that change across neighbouring torso poses.
        wide = np.pad(smooth_offsets, ((3, 3), (0, 0)), mode="edge")
        smooth_offsets[:, :25] = (
            sum(k * wide[j : j + n, :25] for j, k in enumerate([1, 2, 3, 4, 3, 2, 1])) / 16
        )
    gains = arm_weights(bases, smooth_offsets, weights, rig, kit)
    if i in CHAIN:
        # Reserve sufficient reach before the steel is constrained. Ease the
        # correction on either side of the contact, avoiding one-frame pops.
        limits = np.ones(n)
        for j, (hip, base) in enumerate(bases):
            free = steel_free(i, kit, j)
            if free >= 1:
                continue
            off = smooth_offsets[j]
            for k in range(8, -1, -1):
                f = free + (1 - free) * k / 8
                delta = off[1:].reshape(-1, 4) * weights[j] * f
                delta[:, 3] += 1 - weights[j] * f
                local = np.array([matrix(unit(q)) for q in delta]) @ base
                h = hip.copy()
                h[1] += off[0] * weights[j] * f
                if pin_wrist(hip, base, h, local, free, rig) < 0.005:
                    break
            for m in range(max(0, j - 4), min(n, j + 5)):
                limits[m] = min(limits[m], f + (1 - f) * smooth(abs(m - j) / 5))
        weights = limits * weights
    for j, (hip, local) in enumerate(bases):
        weight = weights[j]
        if weight == 0:
            continue
        a = at + j * STRIDE
        off = smooth_offsets[j]
        h0 = hip.copy()
        base = local
        hip[1] += off[0] * weight
        delta = off[1:].reshape(-1, 4) * weight
        delta[:, 3] += 1 - weight
        delta[14:18] *= gains[j]
        delta[14:18, 3] += 1 - gains[j]
        local = np.array([matrix(unit(q)) for q in delta]) @ local
        if i in CHAIN and steel_free(i, kit, j) < 1:
            free = steel_free(i, kit, j)
            pin_wrist(h0, base, hip, local, free, rig)
        flip, height = flips[j]
        if -math.tau < flip < 0:
            local[0] = rotation(X, flip) @ local[0]
            hip[1] += max(0.0, height - 0.71) * 1.05
            if height > 0.72:
                data[a + 138] = 0
        struct.pack_into("<h", data, a + 2, round(hip[1] * 8000))
        data[a + 6 : a + 138] = b"".join(pack(quat(r)) for r in local)


def verify_load(data, i, at, rig):
    # Inspect the part a player can actually see before the next queued
    # strike replaces the recovery. Measure neck displacement from the hips.
    frame = {1: 5, 2: 7, 3: 7, 5: 24, 10: 10}[i]
    a = at + STRIDE * frame
    local = np.array([matrix(unpack(data[x : x + 6])) for x in range(a + 6, a + 138, 6)])
    p, _ = fk(np.zeros(3), local, rig[0])
    if i in {5, 10}:
        assert p[4, 2] < -0.35, "rear load lost"
    elif i == 3:
        assert p[4, 0] < -0.35, "low evasion lost"
    elif i == 2:
        assert p[4, 0] > 0.16, "return swing lost"
    else:
        assert p[4, 0] < -0.12, "opening load lost"


def verify_sweep(base, data, i, kit, n, at, rig):
    # Check both bracketing keys at contact in compressed rig space.
    links, thumb, grip = rig
    for j in range(n):
        if steel_free(i, kit, j) > 0:
            continue
        a = at + STRIDE * j
        points = []
        for source in (base, data):
            hip = np.array(struct.unpack_from("<hhh", source, a)) / 8000
            local = np.array([matrix(unpack(source[x : x + 6])) for x in range(a + 6, a + 138, 6)])
            p, w = fk(hip, local, links)
            h = p[17] + w[17] @ grip
            points.append(np.array([h, h + (1.35 if kit else 0.95) / 0.95 * (w[17] @ thumb)]))
        drift = np.max(np.linalg.norm(points[0] - points[1], axis=1))
        assert drift < 0.007, f"steel shifted by {drift:.4f} m in {i}, kit {kit}, frame {j}"


def verify_flip(data, at, rig, kit):
    # Include half keys, matching 120 Hz shortest-arc nlerp on the client.
    links, thumb, grip = rig
    previous = None
    for j in range(7, 37):
        a = at + STRIDE * j
        hip = np.array(struct.unpack_from("<hhh", data, a)) / 8000
        q = np.array([unpack(data[x : x + 6]) for x in range(a + 6, a + 138, 6)])
        if previous is not None:
            old_h, old_q = previous
            q[np.sum(q * old_q, axis=1) < 0] *= -1
            for h, turns in ((old_h, old_q), ((hip + old_h) / 2, (q + old_q) / 2)):
                local = np.array([matrix(unit(x)) for x in turns])
                p, w = fk(h, local, links)
                tip = p[17] + w[17] @ (grip + thumb * ((1.35 if kit else 0.95) / 0.95))
                assert clearance(h, local, rig, kit) >= 0, f"shaft crosses body, kit {kit}, frame {j}"
                assert tip[1] > 0.12 and p[5, 1] > 0.5, f"insufficient floor clearance, kit {kit}, frame {j}"
        previous = hip, q


def verify_contacts(data, folder, frames, tracks, rig):
    # Pin the guide's hip centre in the horizontal plane. Re-solve the contact
    # on each rig using its actual arm, grip socket and finite blade dimensions.
    # Does not impose demo spacing on live players or predict combat outcomes.
    links, thumb, grip = rig
    worst = 0.0
    table = {
        struct.unpack_from("<BB", data, 8 + 8 * i): struct.unpack_from("<HI", data, 10 + 8 * i)
        for i in range(68)
    }
    pairs = [(1, 13), (13, 2), (3, 13), (11, 12), (16, 13), (13, 7)]
    contacts = json.loads((folder / "full-fight.json").read_text())["blade_contacts"]
    for kit, length in enumerate((0.95, 1.35)):
        for c, pair in zip(contacts, pairs):
            meet = []
            for role, i in enumerate(pair):
                fr = c["frame"]
                hand = 1 if role == 0 else -1
                tgt = {k: v[np.searchsorted(frames, fr)] for k, v in tracks[role].items()}
                n, at = table[i, kit]
                _, _, _, aim = CURVES[i]
                j = round(aim * (1.12 if kit else 1) * 60 if aim else (n - 1) * 0.25)
                a = at + j * STRIDE
                hip = np.array(struct.unpack_from("<hhh", data, a)) / 8000
                local = np.array([matrix(unpack(data[x : x + 6])) for x in range(a + 6, a + 138, 6)])
                p, w = fk(hip, local, links)
                sign = np.array([hand, 1, hand])
                origin = (tgt["pelvis"] - hip * 0.95) * [1, 0, 1]
                point = (np.array(c["point"])[[1, 2, 0]] * sign - origin) / 0.95
                target = (tgt["grip"] - origin) / 0.95
                pole = tgt["right_elbow"] - tgt["right_shoulder"]
                result = w.copy()
                turn = swing(w[17] @ thumb, tgt["tip"] - tgt["grip"], 1, math.pi) @ w[17]
                for _ in range(6):
                    aim_chain(15, p[15], target - turn @ grip, pole, p, w, result)
                    result[17] = turn
                    adjusted = local.copy()
                    for b in (15, 16, 17):
                        adjusted[b] = matrix(unpack(pack(quat(result[b - 1].T @ result[b]))))
                    posed, bones = fk(hip, adjusted, links)
                    hilt = posed[17] + bones[17] @ grip
                    axis = bones[17] @ thumb
                    correction = swing(axis, point - hilt, 1, math.pi)
                    turn = correction @ turn
                dist = np.clip((point - hilt) @ axis, 0.135 / 0.95, length / 0.95)
                meet.append((origin + 0.95 * (hilt + axis * dist)) * sign)
                assert np.max(np.abs(posed[[13, 21]] - p[[13, 21]])) < 1e-6
            worst = max(worst, np.linalg.norm(meet[0] - meet[1]))
    assert worst < 0.001, f"offline blade separation {worst * 1000:.3f} mm"
    print(f"Rig contact fixture, both kits, worst gap {worst * 1000:.3f} mm")


def bake(base, folder):
    data = bytearray(base)
    assert base[:4] == b"SWC1" and struct.unpack_from("<H", base, 4)[0] == 68
    frames, tracks = guides(folder)
    rig = skeleton()
    changed = 0
    for e in range(68):
        i, kit, n, at = struct.unpack_from("<BBHI", base, 8 + 8 * e)
        if i not in CURVES:
            continue
        bake_clip(data, i, kit, n, at, frames, tracks, rig)
        if i in {1, 2, 3, 5, 10}:
            verify_load(data, i, at, rig)
        if i in CHAIN:
            verify_sweep(base, data, i, kit, n, at, rig)
        if i == 21:
            verify_flip(data, at, rig, kit)
        for j in range(n):
            p = at + STRIDE * j
            b, d = base[p : p + STRIDE], data[p : p + STRIDE]
            assert len(d) == STRIDE and b[:2] == d[:2] and b[4:6] == d[4:6] and b[-1] == d[-1]
            if not weight_at(i, kit, j, n):
                assert b == d
            changed += b != d
    verify_contacts(data, folder, frames, tracks, rig)
    assert len(data) == len(base)
    print(f"8 clips, {len(frames)} unique ticks, 6 blade contacts, {changed} changed keys, {len(data)} bytes")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--out", type=Path, default=CLIENT / "swordclips.bin")
    args = parser.parse_args()
    base = (
        args.base.read_bytes()
        if args.base
        else subprocess.check_output(["git", "cat-file", "blob", BASE], cwd=ROOT)
    )
    args.out.write_bytes(bake(base, args.reference))
