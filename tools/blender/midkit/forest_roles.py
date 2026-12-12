import json
import os
import struct

import numpy as np

WOOD = 11
END = 12
DETAIL = 0
METAL = 3
GLASS = 10
STONE = 14
PAINT = 15
SHINGLE = 22
CANVAS = 23
ROCK = 24
FLAG = 31
LEAF = 32
NEEDLE = 36
PLASTER = 1

KIT = "forest"
PROPS = [
    "logcabin", "ranger", "porch", "hiproof", "washhouse", "woodshed", "outhouse", "leanto", "aframe", "lookout",
    "dock", "bridge", "tent", "walltent", "dome", "firewood", "cordwood", "fallen", "stump", "roots",
    "rock", "boulder", "spire", "stone", "sign", "kiosk", "table", "bench", "barrel", "well",
    "lantern", "fence", "cooler", "rack", "lights", "firepit", "tripod",
    "oak", "maple", "birch", "pine", "young", "pines", "dead", "bush", "fern", "lily", "toadstool",
]
TREES = {"oak", "maple", "birch", "pine", "young", "pines", "dead", "bush", "fern", "lily"}
CONIFERS = {"pine", "young", "pines"}
EAVE = {"logcabin": 3.3, "porch": 3.2, "ranger": 3.2, "hiproof": 3.2, "washhouse": 3.1, "woodshed": 2.8, "outhouse": 2.6, "leanto": 2.1, "lookout": 11.2}
ROCKS = {"rock", "boulder", "spire"}
STONY = {"firepit", "well", "stone"}
TILE = {0: 1.0, 32: 0.8, 24: 2.0, 36: 0.5}
UV_SCALE = 64
PANES = {8, 9, 10}
DEBUG = os.environ.get("ROLES_DEBUG") == "1"
ROOT = os.environ.get("PROPS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "client", "assets", "props", "forest"))

PAL = {
    "wood": ["#8a6a47", "#a98a62", "#5a4331", "#8c5a3c", "#6d452f", "#b89b6c", "#9a7c52"],
    "gray": ["#8f8573"],
    "log": ["#7b5b3e", "#96744d", "#5b4230", "#5f4a3a", "#7a6250", "#42332a", "#47372c"],
    "stone": ["#8e8e84", "#a6a597", "#67665f", "#787870"],
    "moss": ["#60744a", "#79895d"],
    "roof": ["#566b60", "#415248", "#6e8576"],
    "canvas": ["#bdb18f", "#9d9170", "#d3c9aa", "#e0d8c2", "#a79770"],
    "tent": ["#6d7c5e", "#566349", "#869577"],
    "metal": ["#7f8483", "#4a4e4e", "#a5aaa6"],
    "glass": ["#4a6169", "#7c969c"],
    "char": ["#46413c", "#2d2926", "#1f1a17"],
    "red": ["#a9553c", "#a86c46", "#8c4e32"],
}
NAMES = []
CHROMA = []

for key, hexs in PAL.items():
    for h in hexs:
        rgb = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        NAMES.append(key)
        CHROMA.append(np.append(rgb / rgb.sum(), rgb.sum() / 3))

CHROMA = np.array(CHROMA)
DEBUG_RGB = {0: (0.2, 0.2, 0.2), 3: (0.2, 0.6, 1.0), 11: (0.6, 0.3, 0.1), 12: (1.0, 0.9, 0.2), 10: (0.1, 0.1, 0.9), 14: (0.6, 0.6, 0.65), 15: (1.0, 0.1, 0.5), 22: (1.0, 0.1, 0.1), 23: (1.0, 1.0, 0.85), 24: (0.3, 0.3, 0.3), 31: (0.0, 0.8, 0.8)}
CAPS = {}


def family(rgb):
    s = rgb.sum()

    if s < 0.1:
        return "char"

    v = np.append(rgb / s, s / 3)
    d = np.abs(CHROMA[:, :3] - v[:3]).sum(1) * 6 + np.maximum(v[3] - CHROMA[:, 3], 0) * 0.6

    return NAMES[int(np.argmin(d))]


def mesh(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    at = 20 + size
    blob = data[at + 8:]
    prim = doc["meshes"][0]["primitives"][0]

    def get(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        kind = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}[a["componentType"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]

        return np.frombuffer(blob, dtype=kind, count=a["count"] * width, offset=v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(a["count"], width)

    return get(prim["attributes"]["POSITION"]).astype(np.float32), get(prim["indices"]).ravel().astype(np.int64).reshape(-1, 3)


def caps_of(path):
    pos, tri = mesh(path)
    key = np.round(pos * 2000).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel()
    t = vid[tri]
    p = pos[tri]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    n = n / np.maximum(area[:, None] * 2, 1e-12)
    parent = np.arange(len(t))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    edges = {}

    for f, (a, b, c) in enumerate(t):
        for e in ((a, b), (b, c), (c, a)):
            edges.setdefault((min(e), max(e)), []).append(f)

    for fs in edges.values():
        for i in range(len(fs) - 1):
            a, b = fs[i], fs[i + 1]

            if np.dot(n[a], n[b]) > 0.999:
                ra, rb = find(a), find(b)

                if ra != rb:
                    parent[ra] = rb

    groups = {}

    for f in range(len(t)):
        groups.setdefault(find(f), []).append(f)

    out = set()

    for fs in groups.values():
        verts = np.unique(t[fs].ravel())

        if len(verts) < 5 or len(verts) > 14:
            continue

        a = area[fs].sum()

        if a > 0.35 or a < 0.003:
            continue

        pts = p[fs].reshape(-1, 3)
        ctr = pts.mean(0)
        r = np.linalg.norm(pts - ctr, axis=1)
        r = r[r > 1e-4]

        if len(r) == 0 or r.min() < r.max() * 0.7:
            continue

        for f in fs:
            out.add(ckey(p[f].mean(0)))

    return out


def ckey(c):
    return tuple(int(round(float(x) * 200)) for x in c)


def caps(name):
    if name not in CAPS:
        s = set()

        for suffix in (".glb", ".lod1.glb", ".lod2.glb"):
            path = os.path.join(ROOT, name + suffix)

            if os.path.exists(path):
                s |= caps_of(path)

        CAPS[name] = s

    return CAPS[name]


def classify(name, rgb, normal, centre):
    if name in TREES:
        r, g, b = rgb

        if name == "dead" or (g <= r and b > r * 0.58):
            return WOOD

        return NEEDLE if name in CONIFERS else LEAF

    if name == "toadstool":
        return PLASTER

    f = family(np.asarray(rgb, np.float64))
    up = normal[1]
    warm = f in ("wood", "gray", "log")

    if name in ROCKS:
        return ROCK

    if (name in EAVE or name == "aframe") and abs(up) < 0.3 and max(rgb) < 0.085:
        return GLASS

    if f == "char":
        return DETAIL

    if name in STONY and f in ("stone", "moss", "canvas", "gray"):
        return FLAG if up > 0.9 else STONE

    if f == "glass":
        return GLASS

    if f in ("canvas", "tent"):
        return PAINT if name in ("rack", "kiosk", "cooler", "lantern") else CANVAS

    if f == "metal":
        return METAL

    if f == "red":
        return PAINT

    if f in ("stone", "moss"):
        return STONE if name not in ("fallen", "stump", "roots") else DETAIL

    if f == "roof":
        return METAL

    if warm and name in EAVE and centre[1] > EAVE[name] and 0.2 < abs(up) < 0.995:
        return SHINGLE

    if warm and name in ("stump", "fallen", "roots") and up > 0.85:
        return END

    if warm and ckey(centre) in caps(name):
        return END

    return WOOD


def recolour(name, rgb, layer, normal):
    if DEBUG:
        return np.tile(DEBUG_RGB.get(layer, (1, 1, 1)), (3, 1))

    f = family(np.asarray(rgb, np.float64).mean(0))

    if layer == GLASS and np.asarray(rgb).max() < 0.085:
        return np.tile(PANE, (3, 1))

    sat, gain, tint = look(name, layer, f)
    lum = (rgb * [0.3, 0.59, 0.11]).sum(1, keepdims=True)

    return (lum + (rgb - lum) * sat) * gain * np.asarray(tint)


PANE = (0.3, 0.35, 0.37)
WEATHERED = {"dock", "bridge", "fence", "bench", "table", "sign", "kiosk", "lights", "rack", "lantern", "tripod"}
SILVER = (0.98, 1.0, 1.03)
WARM = (1.03, 1.0, 0.95)


def look(name, layer, f):
    building = name in EAVE or name == "aframe"

    if layer in (LEAF, NEEDLE):
        return 1.0, 1.0, (1.0, 1.0, 1.0)

    if name in TREES or name == "toadstool":
        return 0.95, 1.0, (1.0, 1.0, 1.0)

    if name in ROCKS:
        return (0.6, 0.8, (1.0, 1.0, 1.0)) if f == "moss" else (0.7, 0.68, (1.0, 0.99, 0.96))

    if layer == SHINGLE:
        return 0.75, 1.05, SILVER

    if layer == METAL:
        return (0.85, 1.05, (1.0, 1.0, 1.0)) if building else (0.8, 1.0, (1.0, 1.0, 1.0))

    if layer in (STONE, FLAG):
        return 0.8, 1.1 if building else 1.0, WARM

    if layer == CANVAS:
        return 0.9, 1.04, (1.0, 1.0, 1.0)

    if layer == GLASS:
        return 0.9, 2.6, (0.97, 1.0, 1.04)

    if layer == PAINT:
        return 1.0, 1.0, (1.0, 1.0, 1.0)

    if f == "char":
        return 0.8, 1.0, (1.0, 1.0, 1.0)

    if f == "moss":
        return 0.6, 0.95, (1.0, 1.0, 1.0)

    if layer == END:
        return 0.95, 1.15 if building else 0.97, WARM

    if name in WEATHERED:
        return 0.74, 0.96, SILVER

    if building:
        return 0.95, 1.17, WARM

    return 0.9, 1.02, (1.0, 1.0, 1.0)
