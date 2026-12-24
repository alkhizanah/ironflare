import argparse
import json
from pathlib import Path
import shutil
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from construction_relief_rules import BUILT, CLEAN, DENSITY, KEEP_UV, LIFT, RULES, RUSTY, UNPLACED, WEAR, classes
from construction_relief_shapes import SHAPES

KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
LUM = np.array([0.3, 0.59, 0.11])
UP = np.array([0.0, 1.0, 0.0])
BLANK = np.array([448, 500]) / 512
STEEL_TUBES = {"tower", "tower2"}
TUBE = np.array([0.97, 1.0, 1.04])


def layer_of(code):
    k = int(round(code / 255 * 64))

    return k // 2 if k % 2 == 0 else 32 + k // 2


def code_of(layer):
    if layer == 127:
        return 255

    k = layer * 2 if layer < 32 else (layer - 32) * 2 + 1

    return int(round(k / 64 * 255))


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def pad(b, fill=b"\0"):
    return b + fill * (-len(b) % 4)


def read(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    blob = data[28 + size:]
    prim = doc["meshes"][0]["primitives"][0]

    def get(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        n = WIDTHS[a["type"]]
        d = np.dtype(KINDS[a["componentType"]])
        at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        step = view.get("byteStride", n * d.itemsize)

        return np.lib.stride_tricks.as_strided(np.frombuffer(blob, d, offset=at, count=1), (a["count"], n), (step, d.itemsize)).copy()

    at = prim["attributes"]
    tri = get(prim["indices"]).reshape(-1, 3).astype(int)
    pos = get(at["POSITION"]).astype(float)
    rgba = get(at["COLOR_0"])
    uv = get(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else np.zeros((len(pos), 2))

    return doc, {
        "p": pos[tri],
        "n": get(at["NORMAL"]).astype(float)[tri],
        "uv": uv[tri],
        "c": rgba[tri][..., :3].astype(float),
        "a": rgba[tri[:, 0], 3].astype(int),
        "textured": "TEXCOORD_0" in at,
    }


def write(path, doc, m, bounds):
    p = m["p"].reshape(-1, 3).astype("<f4")
    lo, hi = (np.asarray(b, "<f4") for b in bounds)
    p = np.clip(p, lo, hi)
    n = np.round(unit(m["n"].reshape(-1, 3)) * 400) / 400
    n = unit(n).astype("<f4")
    uv = (np.round(m["uv"].reshape(-1, 2) * 1024) / 1024).astype("<f4")
    rgb = np.clip(np.rint(m["c"].reshape(-1, 3) / 2) * 2, 0, 255).astype("u1")
    rgba = np.concatenate([rgb, np.repeat(m["a"], 3)[:, None].astype("u1")], 1)
    parts = [p, n] + ([uv] if m["textured"] else []) + [rgba]
    key = np.concatenate([a.copy().view("u1").reshape(len(p), -1) for a in parts], 1)
    key = key.view([("", key.dtype)] * key.shape[1]).ravel()
    _, first, inverse = np.unique(key, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    index = rank[inverse.ravel()].astype("<u2")
    keep = first[order]
    assert len(keep) < 65536

    names = ["POSITION", "NORMAL"] + (["TEXCOORD_0"] if m["textured"] else []) + ["COLOR_0"]
    shapes = {"POSITION": (5126, "VEC3"), "NORMAL": (5126, "VEC3"), "TEXCOORD_0": (5126, "VEC2"), "COLOR_0": (5121, "VEC4")}
    views, accessors, blob = [], [], b""

    for name, part in zip(names, parts):
        raw = part[keep].tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": 34962})
        entry = {"bufferView": len(accessors), "componentType": shapes[name][0], "count": len(keep), "type": shapes[name][1]}

        if name == "POSITION":
            entry.update(min=p.min(0).tolist(), max=p.max(0).tolist())

        if name == "COLOR_0":
            entry["normalized"] = True

        accessors.append(entry)
        blob += pad(raw)

    raw = index.tobytes()
    views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": 34963})
    accessors.append({"bufferView": len(accessors), "componentType": 5123, "count": len(index), "type": "SCALAR"})
    blob += pad(raw)
    prim = doc["meshes"][0]["primitives"][0]
    prim["attributes"] = {name: i for i, name in enumerate(names)}
    prim["indices"] = len(names)
    doc["bufferViews"], doc["accessors"], doc["buffers"] = views, accessors, [{"byteLength": len(blob)}]
    text = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)

    return len(keep)


def pieces(p):
    _, ids = np.unique(np.round(p.reshape(-1, 3) * 5000).astype(np.int64), axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    parent = list(range(ids.max() + 1))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for a, b, c in ids.tolist():
        ra = root(a)
        parent[root(b)] = ra
        parent[root(c)] = ra

    roots = np.array([root(a) for a in ids[:, 0].tolist()])
    _, label = np.unique(roots, return_inverse=True)

    return label.ravel(), ids


def frame(p, normal, area, ids):
    best, dirs = {}, {}

    for n, a in zip(normal, area):
        s = n if n[np.argmax(np.abs(n))] > 0 else -n
        k = tuple(np.round(s, 1))
        best[k] = best.get(k, 0) + a
        dirs.setdefault(k, s)

    face = dirs[max(best, key=best.get)]
    edges = {}

    for t in range(len(p)):
        for i in range(3):
            j = (i + 1) % 3
            k = tuple(sorted((ids[t, i], ids[t, j])))
            edges.setdefault(k, []).append((t, p[t, j] - p[t, i]))

    span, grain = 0, None

    for users in edges.values():
        if len(users) > 1 and normal[users[0][0]] @ normal[users[1][0]] > 0.999:
            continue

        d = users[0][1]
        length = np.linalg.norm(d)

        if length > span + 1e-4:
            span, grain = length, d / length

    if grain is None:
        grain = unit(p[0, 1] - p[0, 0])

    if abs(face @ grain) > 0.95:
        face = unit(np.cross(grain, UP if abs(grain[1]) < 0.9 else np.array([1.0, 0, 0])))

    return grain, face


def turned(p, normal, n, area, grain):
    if len(p) < 10 or np.einsum("tij,tj->ti", n, normal).min() < 0.985:
        return None

    middle = (p.reshape(-1, 3).min(0) + p.reshape(-1, 3).max(0)) / 2

    for axis in (grain, np.array([1.0, 0, 0]), UP, np.array([0, 0, 1.0])):
        along = normal @ axis
        side = np.abs(along) < 0.93

        if side.sum() < 10 or area[side].sum() < area.sum() * 0.25:
            continue

        spoke = unit(normal[side] - along[side, None] * axis)
        angles = np.unique(np.round(np.degrees(np.arctan2(spoke @ np.cross(axis, middle_dir(axis)), spoke @ middle_dir(axis)))) % 360)

        if len(angles) > 2 and angles[-1] - angles[0] > 357:
            angles = angles[:-1]

        gaps = np.diff(np.r_[angles, angles[0] + 360])
        gaps = gaps[gaps > 3]

        if not 6 <= len(gaps) <= 20 or gaps.max() > 62 or gaps.max() - gaps.min() > 8:
            continue

        off = p[side].mean(1) - middle
        off -= (off @ axis)[:, None] * axis
        aim = np.einsum("ij,ij->i", unit(off), spoke)

        if np.median(np.abs(aim)) < 0.97:
            continue

        return axis, middle

    return None


def middle_dir(axis):
    return unit(np.cross(axis, UP if abs(axis[1]) < 0.9 else np.array([1.0, 0, 0])))


def survey(m):
    p = m["p"]
    raw = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    size = np.linalg.norm(raw, axis=1)
    area = size / 2
    normal = np.where(size[:, None] > 1e-10, raw / np.maximum(size[:, None], 1e-12), unit(m["n"].mean(1)))
    label, ids = pieces(p)
    parts = []

    for k in range(label.max() + 1):
        t = np.flatnonzero(label == k)
        q = p[t].reshape(-1, 3)
        lo, hi = q.min(0), q.max(0)
        grain, face = frame(p[t], normal[t], area[t], ids[t])
        parts.append({"tris": t, "lo": lo, "hi": hi, "grain": grain, "face": face, "round": turned(p[t], normal[t], m["n"][t], area[t], grain)})

    return normal, area, parts


def seed(part):
    v = np.round(np.r_[part["lo"], part["hi"]] * 20).astype(np.int64)
    h = 1469598103934665603

    for x in v.tolist():
        h = ((h ^ (x & 0xFFFFFFFF)) * 1099511628211) & 0xFFFFFFFFFFFFFFFF

    return np.random.default_rng(h)


def seat(value, span, density, step, rng):
    fit = span * density / step
    count = int(round(fit)) if fit > 0.92 else 0

    if count:
        return (value / span + 0.5) * count * step

    return value * density + step * (0.5 + int(rng.integers(0, 4)))


def slim_of(part):
    g, f = part["grain"], part["face"]

    return float(np.sort(np.ptp(part["points"] @ np.stack([g, f, np.cross(g, f)]).T, axis=0))[1])


def lay(name, layer, part, p, n, rng):
    grain, face = part["grain"], part["face"]
    centre = (part["lo"] + part["hi"]) / 2
    density = DENSITY.get((name, layer), DENSITY.get(layer, 1.0))
    slim = slim_of(part)

    if layer == 15 and (name, layer) not in DENSITY:
        density *= 1.0 if slim < 0.5 else 0.72

    out = np.zeros((len(p), 3, 2))
    drift = rng.uniform(0, 1, 2)
    slot = int(rng.integers(0, 30))
    cross = np.cross(grain, face)
    corners = np.array([[a, b, c] for a in (0, 1) for b in (0, 1) for c in (0, 1)]) * (part["hi"] - part["lo"]) + part["lo"] - centre

    def reach(d):
        if abs(np.abs(d).max() - 1) < 1e-3:
            return float(np.ptp(corners @ d))

        return part["span"].get(tuple(np.round(d, 3)), float(np.ptp(part["points"] @ d)))

    for t in range(len(p)):
        nt = n[t]
        q = p[t] - centre

        if part["round"] is not None and abs(nt @ part["round"][0]) < 0.93:
            axis, middle = part["round"]
            e = middle_dir(axis)
            f = np.cross(axis, e)
            r = p[t] - middle
            angle = np.arctan2(r @ f, r @ e)
            angle = angle[0] + (angle - angle[0] + np.pi) % (2 * np.pi) - np.pi
            radius = np.hypot(r @ f, r @ e).mean()
            turns = max(1, round(2 * np.pi * radius * density))
            out[t] = np.stack([angle / (2 * np.pi) * turns, -(r @ axis) * density], 1) + drift
            continue

        if layer in (5, 13, 27, 19, 3) and abs(nt[1]) < 0.75:
            v = unit(-UP + (UP @ nt) * nt)
            u = np.cross(v, nt)
        else:
            g = grain if abs(nt @ grain) < 0.8 else (cross if abs(nt @ cross) < 0.8 else face)

            if layer in (4, 11) and abs(nt[1]) < 0.5 and abs(g[1]) > 0.8 and abs(nt @ grain) > 0.8:
                g = np.cross(nt, UP)

            u = unit(g - (g @ nt) * nt)
            v = np.cross(nt, u)

        a, b = q @ u, q @ v

        if layer in (5, 13) and slim < 0.13:
            out[t] = np.stack([0.3 + drift[0] * 0.4 + a * 0.14, 0.25 + b * 0.14 * min(1.0, 2.8 / max(reach(v), 1e-3))], 1)
        elif layer == 15 and name in CLEAN and slim < 0.16:
            wide = max(reach(v), 1e-3)
            out[t] = np.stack([0.32 + drift[0] * 0.03 + b / wide * 0.04, a * 0.5 + drift[1]], 1)
        elif layer == 13:
            out[t] = np.stack([seat(a, reach(u), density, 1.0, np.random.default_rng(slot)), seat(b, reach(v), density, 0.5, np.random.default_rng(slot + 1))], 1)
        elif layer == 5:
            out[t] = np.stack([seat(a, reach(u), density, 0.5, np.random.default_rng(slot)), seat(b, reach(v), density, 1 / 3, np.random.default_rng(slot + 1))], 1)
        elif layer == 27:
            out[t] = np.stack([seat(a, reach(u), density, 0.5, np.random.default_rng(slot)), seat(b, reach(v), density, 0.5, np.random.default_rng(slot + 1))], 1)
        elif layer in (4, 17) and reach(v) < 0.36:
            boards, start = (5, (0.0, 0.19, 0.385, 0.585, 0.785)[slot % 5]) if layer == 4 else (6, (slot % 6) / 6 + 0.005)
            w = max(reach(v), 1e-3)
            across = start + 0.02 + (b / w + 0.5) * (1 / boards - 0.045)
            along = a * density + drift[0]
            out[t] = np.stack([along, across], 1) if layer == 4 else np.stack([across, along], 1)
        elif layer == 12:
            cu, cv = ((0.42, 0.36), (0.74, 0.21), (0.68, 0.58), (0.18, 0.67))[slot % 4]
            s = 0.27 / max(reach(u), reach(v), 1e-3)
            out[t] = np.stack([cu + a * s + (drift[0] - 0.5) * 0.06, cv + b * s + (drift[1] - 0.5) * 0.06], 1)
        elif layer == 17:
            out[t] = np.stack([b * density, a * density], 1) + drift
        else:
            shift = np.round(np.abs(nt) @ [3.1, 5.3, 7.7], 1) * 0.37
            out[t] = np.stack([a, b], 1) * density + drift + shift

    return out


def strip(part, p, n, rng):
    grain, face = part["grain"], part["face"]
    centre = (part["lo"] + part["hi"]) / 2
    cross = np.cross(grain, face)
    out = np.zeros((len(p), 3, 2))
    long = max(float(np.ptp(part["points"] @ grain)), 0.05)
    scale = min(44.0, 126 / long)
    room = 126 - long * scale
    start = 377 + rng.uniform(0, 1) * room
    shift = rng.uniform(0, 5)

    for t in range(len(p)):
        nt = n[t]
        g = grain if abs(nt @ grain) < 0.8 else (cross if abs(nt @ cross) < 0.8 else face)
        u = unit(g - (g @ nt) * nt)
        v = np.cross(nt, u)
        q = p[t] - centre
        a, b = q @ u, q @ v
        reach = max(float(np.ptp(part["points"] @ v)), 1e-3)
        away = start if g is grain else 400
        along = away + (a + (long / 2 if g is grain else 0.2)) * scale
        across = 498 + b * min(60.0, 17 / reach) + (shift - 2.5) * min(1.0, 0.2 / reach)
        out[t] = np.stack([np.clip(along, 374, 506), np.clip(across, 489, 507)], 1) / 512

    return out


def smooth(part, p, n, normal):
    if part["round"] is None:
        return n

    axis, middle = part["round"]
    out = n.copy()

    for t in range(len(p)):
        along = normal[t] @ axis

        if abs(along) > 0.93:
            continue

        r = p[t] - middle
        r -= (r @ axis)[:, None] * axis
        length = np.linalg.norm(r, axis=1)

        if length.min() < 1e-4:
            continue

        side = np.sign((p[t].mean(0) - middle) @ normal[t] - ((p[t].mean(0) - middle) @ axis) * along) or 1
        out[t] = unit(r) * side * np.sqrt(1 - along * along) + along * axis

    return out


def match(part, book):
    key = np.r_[part["lo"], part["hi"]]
    d = np.abs(book["boxes"] - key).max(1)
    i = int(np.argmin(d))

    return book["parts"][i] if d[i] < 0.25 else None


def bevelled(part, normal):
    a = np.abs(np.stack([normal @ part["grain"], normal @ part["face"], normal @ np.cross(part["grain"], part["face"])]))

    return a.max(0) < 0.97


def rule_of(name, layers, kinds, normal, sheet):
    picked = np.full(len(layers), -1)

    for i, (ls, ks, colour, vary, when) in enumerate(RULES.get(name, [])):
        ok = np.ones(len(layers), bool)

        if ls:
            ok &= np.isin(layers, ls)

        if ks:
            ok &= np.isin(kinds, ks)

        if when == "under":
            ok &= normal[:, 1] < -0.5

        if when == "sheet":
            ok &= sheet

        picked[(picked < 0) & ok] = i

    return picked


def relief(name, m, book):
    normal, area, parts = survey(m)
    layers = np.array([layer_of(a) for a in m["a"]])
    kinds = classes(m["c"].mean(1))
    blank = np.abs(m["uv"] - BLANK).max((1, 2)) < 0.01
    picked = rule_of(name, layers, kinds, normal, ~blank)
    light = m["c"] @ LUM
    base = book is None

    if base:
        means = {}

        for i in np.unique(picked):
            t = picked == i
            means[i] = float(np.average(light[t].mean(1), weights=area[t] + 1e-9))

        book = {"parts": parts, "boxes": np.array([np.r_[q["lo"], q["hi"]] for q in parts]), "means": means}

    for part in parts:
        t = part["tris"]
        source = part if base else match(part, book)

        if source is not None and source is not part:
            for k in ("grain", "face", "round", "lo", "hi", "points", "span"):
                part[k] = source[k]
        else:
            part["points"] = m["p"][t].reshape(-1, 3) - (part["lo"] + part["hi"]) / 2
            part["span"] = {}

        rng = seed(part)
        tone, warmth, rust = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0, 1)
        m["n"][t] = smooth(part, m["p"][t], m["n"][t], normal[t])
        big = float(np.linalg.norm(part["hi"] - part["lo"]))

        if m["textured"]:
            for layer in np.unique(layers[t]):
                if name in KEEP_UV or layer == 10:
                    continue

                s = t[layers[t] == layer]
                m["uv"][s] = lay(name, int(layer), part, m["p"][s], normal[s], seed(part))

        if name in KEEP_UV:
            s = t[blank[t]]

            if len(s):
                m["uv"][s] = strip(part, m["p"][s], normal[s], seed(part))

        for i in np.unique(picked[t]):
            s = t[picked[t] == i]
            c = m["c"][s]

            if i >= 0:
                _, _, colour, vary, _ = RULES[name][i]
                shade = (light[s] / max(book["means"].get(i, 128.0), 1)) ** 0.85
                c = np.asarray(colour, float) * np.clip(shade, 0.3, 1.5)[..., None]
            else:
                vary = 0.05

            if name in STEEL_TUBES and i >= 0 and RULES[name][i][0] == (13,) and slim_of(part) < 0.13:
                c = c * TUBE

            c = c * (1 + tone * vary) * (1 + warmth * vary * np.array([0.25, 0.0, -0.35]))
            m["c"][s] = c

        for ls, wear in WEAR.items():
            s = t[np.isin(layers[t], ls)]

            if not len(s) or name in KEEP_UV:
                continue

            amount = RUSTY.get(name, 1.0) * wear["rust"] * max(0.0, rust - 0.45) / 0.55

            if big < 0.45:
                amount *= 1.7

            m["c"][s] += (np.array(wear["to"]) * (light[s] / 130)[..., None] ** 0.5 - m["c"][s]) * min(amount, 0.75)

            if part["round"] is None and big > 0.3:
                e = s[bevelled(part, normal[s])]
                m["c"][e] += (np.array(wear["edge"]) - m["c"][e]) * wear["worn"]

    return book


def shade_from(m, rays=28, reach=1.2):
    p = m["p"].reshape(-1, 3)
    n = unit(m["n"].reshape(-1, 3))
    a, e1, e2 = m["p"][:, 0], m["p"][:, 1] - m["p"][:, 0], m["p"][:, 2] - m["p"][:, 0]
    key, back = np.unique(np.round(np.c_[p, n * 0.2] * 500).astype(np.int64), axis=0, return_inverse=True)
    first = np.zeros(len(key), int)
    first[back.ravel()] = np.arange(len(p))
    out = np.zeros(len(key))
    i = np.arange(rays) + 0.5
    z = np.sqrt(1 - i / rays)
    r = np.sqrt(i / rays)
    phi = i * 2.39996323

    for k, v in enumerate(first):
        t = middle_dir(n[v])
        b = np.cross(n[v], t)
        d = (r * np.cos(phi))[:, None] * t + (r * np.sin(phi))[:, None] * b + z[:, None] * n[v]
        o = p[v] + n[v] * 0.012
        h = np.cross(d[:, None], e2[None])
        det = np.einsum("tj,rtj->rt", e1, h)
        inv = 1 / np.where(np.abs(det) < 1e-9, 1e9, det)
        s = o - a
        u = np.einsum("tj,rtj->rt", s, h) * inv
        q = np.cross(s, e1)
        w = np.einsum("rj,tj->rt", d, q) * inv
        far = np.einsum("tj,tj->t", e2, q)[None] * inv
        hit = np.where((u > 0) & (w > 0) & (u + w < 1) & (far > 1e-4), far, reach).min(1)
        floor = np.where(d[:, 1] < -0.02, o[1] / np.maximum(-d[:, 1], 0.02), reach)
        hit = np.minimum(np.minimum(hit, np.maximum(floor, 0) * 1.6), reach)
        out[k] = 1 - np.mean(1 - (hit / reach) ** 0.7)

    return out[back.ravel()].reshape(-1, 3)


def build(name, level, old, bounds, fit):
    made = SHAPES[name](level)
    m = {"p": made.p, "n": made.n, "uv": made.uv, "c": made.c * 255.0, "a": np.array([code_of(x) for x in made.layer]), "textured": old["textured"]}

    if old["textured"]:
        m["c"] *= (0.74 + 0.3 * shade_from(m))[..., None]

    q = m["p"].reshape(-1, 3)

    if fit is None:
        lo, hi = (np.asarray(b, float) for b in bounds)
        assert np.abs(np.r_[q.min(0) - lo, q.max(0) - hi]).max() < 0.06, (name, q.min(0), lo, q.max(0), hi)
        scale = (hi - lo) / (q.max(0) - q.min(0))
        fit = scale, lo - q.min(0) * scale

    m["p"] = m["p"] * fit[0] + fit[1]
    assert len(m["p"]) <= len(old["p"]), (name, level, len(m["p"]), len(old["p"]))

    return m, fit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    assert args.source.resolve() != args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)

    for path in sorted(args.source.glob("*.glb")):
        name = path.stem

        if ".lod" in name or args.names and name not in args.names:
            continue

        if name in UNPLACED:
            shutil.copyfile(path, args.output / path.name)
            continue

        book, fit, outer = None, None, None

        for step in [path] + sorted(args.source.glob(name + ".lod*.glb")):
            doc, m = read(step)
            bounds = m["p"].reshape(-1, 3).min(0), m["p"].reshape(-1, 3).max(0)
            count = len(m["p"])

            if name in BUILT:
                outer = bounds if outer is None else outer
                m, fit = build(name, 0 if step is path else 1, m, outer, fit)
                bounds = outer
            else:
                book = relief(name, m, book) or book

            m["c"] = m["c"] * LIFT.get(name, 1.0)
            verts = write(args.output / step.name, doc, m, bounds)
            print(step.name, count, "->", len(m["p"]), "tris", verts, "verts")


if __name__ == "__main__":
    main()
