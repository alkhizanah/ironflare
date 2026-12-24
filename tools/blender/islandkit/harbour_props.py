"""Even texel density, straight grain and true materials for the solid harbour props.

python3 tools/blender/islandkit/harbour_props.py --input KIT --before ATLAS_JPG --after ATLAS_JPG --output OUT

KIT is the committed kit, --before the sheet its colours were made for and --after the
sheet written by harbour_plates.py. Faces and positions never change.
"""

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import weathered as kitwork
import weathered_atlas as charts
from weathered_mesh import SHEET, Model, fetch

IRON = (1539, 1027, 250, 250)
BLUE = (1542, 432, 500, 74)
CAP = (1542, 518, 500, 134)
CLOTH = (1285, 773, 246, 246)
CRAG = (771, 1027, 250, 250)
BLUE_CELLS = (1536, 300, 512, 212)
WHITEWOOD = (1600, 300, 200, 128)
METAL_CELL = (1800, 248, 248, 176)
WALLS = ((512, 0, 512, 512), (0, 512, 512, 512), (512, 512, 512, 512))
STONES = (1024, 0, 512, 512)
TRIM = (1536, 512, 512, 145)
CREAM = (1536, 512, 512, 512)
BEFORE = None
AFTER = None


class Part(Model):
    def __init__(self, path):
        data = path.read_bytes()
        size = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20 : 20 + size])
        self.extra = []
        sidecar = path.with_suffix(".ao").read_bytes()
        count = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]["count"]
        total = sum(doc["accessors"][p["attributes"]["POSITION"]]["count"] for p in doc["meshes"][0]["primitives"])
        if len(sidecar) != total + 1:
            raise ValueError(path)
        at = 1 + count
        for primitive in doc["meshes"][0]["primitives"][1:]:
            streams = {k: fetch(doc, data, 28 + size, i) for k, i in primitive["attributes"].items()}
            for key in ("POSITION", "NORMAL"):
                streams[key] = np.pad(streams[key][:, :3], ((0, 0), (0, 1)))
            indices = fetch(doc, data, 28 + size, primitive["indices"])
            n = len(streams["POSITION"])
            self.extra.append((streams, indices, sidecar[at : at + n]))
            at += n
        self.load(doc, data, size, sidecar[1 : 1 + count])

    def load(self, doc, data, size, ao):
        self.doc = doc
        primitive = doc["meshes"][0]["primitives"][0]
        node = doc["nodes"][0]
        self.scale = np.array(node.get("scale", [1, 1, 1]), float)
        self.shift = np.array(node.get("translation", [0, 0, 0]), float)
        raw = {k: fetch(doc, data, 28 + size, i) for k, i in primitive["attributes"].items()}
        faces = fetch(doc, data, 28 + size, primitive["indices"]).reshape(-1, 3).astype(int)
        self.source_faces = len(faces)
        self.p = (raw["POSITION"][faces][:, :, :3] * self.scale + self.shift).astype(float)
        self.n = raw["NORMAL"][faces][:, :, :3] / 127.0
        self.uv = raw["TEXCOORD_0"][faces] / 65535.0 * SHEET
        self.rgb = raw["COLOR_0"][faces][:, :, :3].astype(float)
        self.alpha = raw["COLOR_0"][faces][:, :, 3]
        self.ao = np.frombuffer(ao, "u1")[faces].astype(int)
        self.box = self.p.min((0, 1)), self.p.max((0, 1))
        self.weld = self.pieces(faces, len(raw["POSITION"]))

    def save(self, path):
        doc = json.loads(json.dumps(self.doc))
        parts = [self.stream(self.p, self.n, self.uv / SHEET, self.rgb, self.alpha, self.ao)] + self.extra
        binary = bytearray()
        for primitive, (streams, indices, _) in zip(doc["meshes"][0]["primitives"], parts):
            for index, stream in [(primitive["attributes"][k], v) for k, v in streams.items()] + [(primitive["indices"], indices)]:
                accessor = doc["accessors"][index]
                accessor["count"] = len(stream)
                accessor.pop("byteOffset", None)
                view = doc["bufferViews"][accessor["bufferView"]]
                view.update(byteOffset=len(binary), byteLength=stream.nbytes)
                if "byteStride" in view:
                    view["byteStride"] = stream.strides[0]
                binary += stream.tobytes()
                binary += b"\0" * (-len(binary) % 4)
            box = doc["accessors"][primitive["attributes"]["POSITION"]]
            place = streams["POSITION"][:, :3]
            box["min"], box["max"] = place.min(0).tolist(), place.max(0).tolist()
        doc["buffers"][0]["byteLength"] = len(binary)
        header = json.dumps(doc, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        path.write_bytes(
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(binary), len(header), b"JSON")
            + header
            + struct.pack("<I4s", len(binary), b"BIN\0")
            + bytes(binary)
        )
        path.with_suffix(".ao").write_bytes(bytes([2]) + b"".join(ao for _, _, ao in parts))


def inside(m, *boxes):
    found = np.zeros(len(m.p), bool)
    for box in boxes:
        found |= m.within(*box)
    return found


def seen(m, rows, sheet):
    spots = np.array([[0.6, 0.2, 0.2], [0.2, 0.6, 0.2], [0.2, 0.2, 0.6], [1 / 3] * 3])
    at = np.einsum("kv,tvc->tkc", spots, m.uv[rows]).reshape(-1, 2).astype(int)
    texel = sheet[np.clip(at[:, 1], 0, sheet.shape[0] - 1), np.clip(at[:, 0], 0, sheet.shape[1] - 1)]
    return texel.mean(0)


def dress(m, rows, chart, metres, *, grain=None, name="", tone=None, keep=1.0, inset=2):
    if not len(rows):
        return
    if tone is None:
        tone = seen(m, rows, BEFORE)
    else:
        grey = m.rgb[rows].mean(2, keepdims=True)
        m.rgb[rows] = 255 * grey / grey.mean()
    for part in kitwork.split_faces(m, rows):
        kitwork.wrap(m, part, chart, metres, seed=(name, int(part[0])), grain=grain, inset=inset)
    x, y, w, h = chart
    texels = AFTER[y : y + h, x : x + w].reshape(-1, 3)
    base = np.median(texels, 0) if chart == IRON else texels.mean(0)
    m.rgb[rows] = np.clip(m.rgb[rows] * (tone / base) ** keep, 0, 255)


def pieces(m, mask):
    for piece in m.groups(mask):
        yield piece


def shaded(m, rows, floor=0.62):
    grey = m.rgb[rows].mean(2, keepdims=True)
    m.rgb[rows] = grey + (m.rgb[rows] - grey) * 0.4
    m.rgb[rows] = np.maximum(m.rgb[rows], floor * m.rgb[rows].max())


def chair(m, name):
    for piece in pieces(m, inside(m, BLUE_CELLS)):
        dress(m, piece, BLUE, 1.15, grain="u", name=name)


def crates(m, name):
    normal, _ = m.geometry()
    for piece in pieces(m, inside(m, (1536, 0, 264, 300)) & (normal[:, 1] > 0.7)):
        flat = m.p[piece][:, :, [0, 2]]
        edges = np.concatenate((flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 1], flat[:, 0] - flat[:, 2]))
        lengths = np.hypot(*edges.T)
        square = [e for e, l in zip(edges, lengths) if any(abs(e @ f) < 0.02 * l * k for f, k in zip(edges, lengths) if k > 0.05)]
        along = max(square or list(edges), key=lambda e: e @ e)
        along = along / np.hypot(*along)
        u, v = flat @ along, flat @ np.array([-along[1], along[0]])
        x, y, w, h = (1546, 154, 244, 136)
        m.uv[piece] = np.stack((x + (u - u.min()) / np.ptp(u) * w, y + (v - v.min()) / np.ptp(v) * h), -1)
    ring = np.flatnonzero(inside(m, (1280, 768, 256, 256)))
    if len(ring):
        middle = m.p[ring].reshape(-1, 3)
        centre = (middle.min(0) + middle.max(0)) / 2
        tone = seen(m, ring, BEFORE)
        kitwork.MEANS[charts.ROPE] = tone / 255
        kitwork.coil(m, ring, (centre[0], centre[2]))
        x, y, w, h = charts.ROPE
        m.rgb[ring] = np.clip(m.rgb[ring] * tone / AFTER[y : y + h, x : x + w].mean((0, 1)) * 0.8, 0, 255)


def awning(m, name):
    metal = inside(m, METAL_CELL)
    blue = inside(m, BLUE_CELLS)
    teal = inside(m, (1280, 768, 256, 256)) & (m.rgb.mean(1)[:, 2] > m.rgb.mean(1)[:, 0] * 1.12)
    cream = ~metal & ~blue & ~teal
    for mask, tone in ((blue | teal, np.array([46, 92, 138.0])), (cream, None)):
        for piece in pieces(m, mask):
            dress(m, piece, CLOTH, 1.25, name=name, tone=tone)
    for piece in pieces(m, metal):
        dress(m, piece, charts.METAL, 0.9, grain="u", name=name)


def iron(m, rows, metres, name, tone):
    if not len(rows):
        return
    grey = m.rgb[rows].mean(2, keepdims=True)
    m.rgb[rows] = grey
    spread = np.clip(grey.mean((1, 2)) / grey.mean(), 0.6, 1.35)
    m.rgb[rows] = grey / grey.mean((1, 2), keepdims=True) * spread[:, None, None] * 160
    for piece in pieces(m, np.isin(np.arange(len(m.p)), rows)):
        level = m.rgb[piece].mean() / 160
        dress(m, piece, IRON, metres, name=name, tone=np.asarray(tone, float) * level)


def footing(m, rows, metres, name, tone=(176, 166, 147)):
    dress(m, rows, CAP, metres, name=name, tone=np.asarray(tone, float))


def bollard(m, name):
    iron(m, np.flatnonzero(inside(m, METAL_CELL)), 0.85, name, (58, 60, 61))
    footing(m, np.flatnonzero(inside(m, *WALLS)), 1.6, name)


def lamp(m, name):
    glass = inside(m, (512, 512, 512, 512))
    iron(m, np.flatnonzero(inside(m, METAL_CELL)), 1.1, name, (52, 58, 57))
    footing(m, np.flatnonzero(inside(m, *WALLS) & ~glass), 1.8, name)


def light(m, name):
    blue = inside(m, WHITEWOOD, BLUE_CELLS)
    middle = m.p.mean(1)
    reach = np.hypot(middle[:, 0], middle[:, 2])
    normal, _ = m.geometry()
    top = m.box[1][1]
    band = blue & (middle[:, 1] > 1.6) & (middle[:, 1] < 0.62 * top) & (np.abs(normal[:, 1]) < 0.4) & (reach > 0.8)
    for piece in pieces(m, band):
        dress(m, piece, (524, 640, 488, 250), 4.4, name=name, tone=np.array([36, 82, 146.0]))
    for piece in pieces(m, blue & ~band & (middle[:, 1] > 1.6)):
        rail = m.p[piece][:, :, 1].mean() < 5.05 or np.hypot(*m.p[piece].mean((0, 1))[[0, 2]]) > 0.95
        dress(m, piece, charts.METAL, 1.5, name=name, tone=np.array([30, 50, 78.0] if rail else [28, 70, 134.0]))
    shaft = inside(m, (512, 512, 512, 512)) & (np.abs(normal[:, 1]) < 0.35) & (middle[:, 1] > 0.95) & (middle[:, 1] < 4) & (reach > 0.6)
    for face in np.flatnonzero(shaft):
        angle, _ = kitwork.around(m, np.array([face]))
        slot = np.floor((angle.mean() % (2 * np.pi)) / (np.pi / 4) + 0.5)
        turn = (angle[0] - slot * np.pi / 4 + np.pi) % (2 * np.pi) - np.pi
        side = np.tan(np.clip(turn, -0.6, 0.6)) * reach[face]
        start = 524 + 122 * (1 + slot % 3)
        m.uv[face] = np.stack((np.clip(start + side * 110, 520, 1016), 1008 - (m.p[face][:, 1] - 0.9) * 110), -1)
    paint = inside(m, (512, 512, 512, 512)) & ~band & (middle[:, 1] > 0.6) & (reach > 0.5)
    m.rgb[paint] = np.clip(m.rgb[paint].mean(-1, keepdims=True) * 1.40, 0, 255) * [0.97, 0.99, 1.0]
    plinth = inside(m, METAL_CELL, WALLS[2]) & (m.p[:, :, 1].max(1) < 0.75) & (m.p[:, :, 1].min(1) > 0.15) & (reach < 1.6)
    footing(m, np.flatnonzero(plinth), 3.6, name, tone=(150, 143, 128))
    iron(m, np.flatnonzero(inside(m, METAL_CELL) & ~blue & ~plinth & (middle[:, 1] > 1.9)), 1.2, name, (92, 86, 74))
    floor = inside(m, (512, 0, 512, 512))
    slab = floor & (middle[:, 1] < 0.21) & (np.abs(m.p).max((1, 2)) > 2)
    dress(m, np.flatnonzero(slab), (1030, 40, 500, 360), 4.2, name=name, tone=np.array([150, 139, 122.0]))
    footing(m, np.flatnonzero(floor & ~slab), 3.6, name, tone=(190, 181, 163))
    low, high = m.p.min(1), m.p.max(1)
    door = (np.abs(m.p[:, :, 0]).max(1) < 0.39) & (low[:, 2] > 1.34) & (high[:, 2] < 1.376) & (low[:, 1] > 0.21) & (high[:, 1] < 1.86)
    door &= (m.rgb.mean((1, 2)) < 125) & (normal[:, 2] > 0.8)
    dress(m, np.flatnonzero(door), kitwork.LANE, 1.3, grain="v", name=name, tone=np.array([34, 68, 112.0]))


def stones(m, name):
    joint = inside(m, kitwork.WHITE)
    for piece in pieces(m, ~joint):
        rng = np.random.default_rng(kitwork.seeded(name.split(".")[0], *np.rint(m.p[piece].mean((0, 1)) * 10).astype(int).tolist()))
        tone = np.array([171, 159, 140.0]) * rng.uniform(0.80, 1.12) * [1, rng.uniform(0.97, 1.01), rng.uniform(0.90, 1.05)]
        shaded(m, piece, 0.55)
        dress(m, piece, CRAG, 1.25, name=(name, int(piece[0])), tone=tone)


def rocks(m, name):
    for piece in pieces(m, inside(m, (768, 1024, 256, 256))):
        dress(m, piece, CRAG, 1.7, name=(name, int(piece[0])))


def windmill(m, name):
    drum = np.flatnonzero(inside(m, (1536, 1024, 256, 256)))
    facets, folds = {"windmill": (18, 3), "windmill.lod1": (11, 2)}.get(name, (8, 1))
    tone = seen(m, drum, BEFORE)
    angle, _ = kitwork.around(m, drum)
    step = 2 * np.pi / facets
    facet = np.floor(angle.mean(1) / step + 1e-3).astype(int)
    fold = np.floor_divide(facet, folds)
    u = np.clip((angle - fold[:, None] * folds * step) / (folds * step), 0, 1)
    u = np.where(fold[:, None] % 2 == 1, 1 - u, u)
    y = m.p[drum][:, :, 1]
    high, ring, foot = y.max(), 3.6, 0.42
    split = ((y > ring - 0.1).all(1) | (y < ring + 0.1).all(1)).all()
    upper = y.mean(1) > ring if split else np.ones(len(drum), bool)
    v = np.where(upper[:, None], (high - y) / (high - ring if split else high - foot), (ring - y) / (ring - foot))
    m.uv[drum] = np.stack((524 + u * 488, np.where(upper[:, None] & split, 524, 12) + np.clip(v, 0, 1) * 488), -1)
    m.rgb[drum] = np.clip(m.rgb[drum] * tone * [1.0, 0.966, 0.935] / AFTER[524:1012, 524:1012].mean((0, 1)), 0, 255)

    normal, _ = m.geometry()
    middle = m.p.mean(1)
    reach = np.maximum(np.hypot(middle[:, 0], middle[:, 2]), 1e-6)
    outward = (normal[:, 0] * middle[:, 0] + normal[:, 2] * middle[:, 2]) / reach
    cover = inside(m, CREAM, (512, 0, 512, 512), (512, 1024, 256, 256), kitwork.LANE)
    cover &= (middle[:, 1] > 7.02) & (middle[:, 1] < 9.3) & (reach < 2.65)
    top = cover & (outward > 0.25) & (normal[:, 1] > 0.25)
    under = cover & (normal[:, 1] < -0.7)
    for mask, level in ((top, 1.0), (under, 0.45)):
        rows = np.flatnonzero(mask)
        if not len(rows):
            continue
        angle, _ = kitwork.around(m, rows)
        kitwork.tile(m, rows, charts.STRAW, 1.7, angle * 1.9, high + 4 - m.p[rows][:, :, 1], (0.5, 0.3))
        grey = m.rgb[rows].mean(2, keepdims=True)
        x, y, w, h = charts.STRAW
        m.rgb[rows] = np.clip(grey / grey.mean() * level * 255 * np.array([148, 135, 112.0]) / AFTER[y : y + h, x : x + w].mean((0, 1)), 0, 255)

    for piece in pieces(m, inside(m, (512, 1024, 256, 256), kitwork.LANE) & ~top & ~under):
        dress(m, piece, charts.PAINTWOOD, 1.0, grain="u", name=name, tone=np.array([104, 86, 66.0]))


def parapet(m, name):
    for piece in pieces(m, inside(m, TRIM)):
        dress(m, piece, CAP, 4.6, grain="u", name=name)


def table(m, name):
    top = inside(m, (1280, 1024, 256, 256))
    if name.startswith("kafe"):
        for piece in pieces(m, top):
            dress(m, piece, charts.PAINTWOOD, 0.8, grain="u", name=name)
        return
    middle = np.abs(m.p.mean(1))
    draped = (middle[:, 0] < 0.46) & (middle[:, 2] < 0.42) & (middle[:, 1] > 0.6) & (middle[:, 1] < 0.79)
    draped &= inside(m, CREAM, METAL_CELL, (512, 0, 512, 512)) & ~inside(m, kitwork.WHITE)
    cloth = inside(m, (1280, 768, 256, 256))
    seat = cloth & ((middle[:, 2] > 0.43) | (middle[:, 0] > 0.47))
    for piece in pieces(m, seat):
        dress(m, piece, charts.PAINTWOOD, 1.0, grain="u", name=name)
    for piece in pieces(m, top | draped | (cloth & ~seat)):
        dress(m, piece, CLOTH, 1.1, name=name)
    for piece in pieces(m, inside(m, BLUE_CELLS) & ~inside(m, WHITEWOOD)):
        dress(m, piece, BLUE, 1.15, grain="u", name=name)


def barrel(m, name):
    iron(m, np.flatnonzero(inside(m, METAL_CELL)), 0.7, name, (66, 61, 57))


def tank(m, name):
    for piece in pieces(m, inside(m, WHITEWOOD)):
        dress(m, piece, charts.METAL, 1.6, name=name)


def arch(m, name):
    x, y, z = np.moveaxis(m.p, -1, 0)
    normal, _ = m.geometry()
    middle = m.p.mean(1)
    spring, span = 1.5, 1.37
    ring = np.hypot(x, y - spring)
    lining = np.where(y <= spring + 0.01, np.abs(np.abs(x) - 1.36) < 0.03, np.abs(ring - span) < 0.045).all(1)
    inward = normal[:, 0] * -middle[:, 0] + normal[:, 1] * np.minimum(spring - middle[:, 1], 0) > 0
    rows = np.flatnonzero(lining & inward & (np.abs(normal[:, 2]) < 0.3) & ~inside(m, kitwork.LANE))
    if not len(rows):
        return
    bend = np.arctan2(np.maximum(y[rows] - spring, 0), np.abs(x[rows]))
    run = np.where(y[rows] <= spring, np.maximum(y[rows], 0), spring + bend * span)
    whole = spring + np.pi / 2 * span
    side = np.where(middle[rows, 0] < 0, -1, 1)[:, None]
    m.uv[rows] = np.stack((1042 + (side * z[rows] + 2.2) / 4.4 * 474, 504 - run / whole * 378), -1)
    level = 228 - 48 * np.clip((run - 1.2) / (whole - 1.2), 0, 1)
    m.rgb[rows] = level[..., None] * [1, 0.972, 0.926]


def patch(data, doc, start, key, vertex, form, *values):
    accessor = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"][key]]
    view = doc["bufferViews"][accessor["bufferView"]]
    at = start + view.get("byteOffset", 0) + accessor.get("byteOffset", 0) + view.get("byteStride", 4) * int(vertex)
    struct.pack_into(form, data, at, *(int(round(v)) for v in values))


def nosing(data, doc, start, faces, place, normal):
    corner = place[faces]
    wide = np.ptp(corner[:, :, 0], axis=1) > 2
    walk = np.abs(corner[:, :, 0]).max(1) < 1.31
    lip = wide & walk & (normal[:, 1] > 0.3) & (normal[:, 1] < 0.95) & (np.ptp(corner[:, :, 1], axis=1) < 0.1)
    tread = wide & walk & (normal[:, 1] > 0.95) & (np.ptp(corner[:, :, 2], axis=1) > 0.3)
    for mask, tone, offset in ((lip, (255, 247, 233), 6), (tread, (214, 204, 187), 30)):
        rows = np.unique(faces[mask])
        rows = np.setdiff1d(rows, np.unique(faces[~mask]))
        level = np.rint(place[rows, 1] / 0.275).astype(int)
        for vertex, step in zip(rows, level):
            x, y, z = place[vertex]
            u = CAP[0] + 12 + (x + 1.3) * 180
            if mask is tread:
                v = CAP[1] + offset + (step * 23) % 46 + (z - 0.367 * step) * 100 + 37
            else:
                v = CAP[1] + offset + (step * 31) % 100 + (y - 0.275 * step) * 110 + 8
            patch(data, doc, start, "TEXCOORD_0", vertex, "<2H", u / SHEET[0] * 65535, v / SHEET[1] * 65535)
            patch(data, doc, start, "COLOR_0", vertex, "<3B", *tone)


def rims(path, target):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    primitive = doc["meshes"][0]["primitives"][0]
    streams = {k: fetch(doc, bytes(data), 28 + size, i) for k, i in primitive["attributes"].items()}
    faces = fetch(doc, bytes(data), 28 + size, primitive["indices"]).reshape(-1, 3).astype(int)
    node = doc["nodes"][0]
    place = streams["POSITION"][:, :3] * np.array(node.get("scale", [1, 1, 1])) + np.array(node.get("translation", [0, 0, 0]))
    uv = streams["TEXCOORD_0"].astype(float) / 65535 * SHEET
    normal = np.abs(streams["NORMAL"][faces][:, 0, :3] / 127.0)
    thin = np.ptp(uv[faces], axis=1).min(1) < 1.5
    slanted = (normal[:, 1] > 0.5) & (normal[:, 1] < 0.9)
    stone = ((uv[faces] >= [1030, 6]) & (uv[faces] <= [1530, 506])).all((1, 2))
    chosen = thin & slanted & stone
    used = np.setdiff1d(np.unique(faces[chosen]), np.unique(faces[~chosen]))
    accessor = doc["accessors"][primitive["attributes"]["TEXCOORD_0"]]
    view = doc["bufferViews"][accessor["bufferView"]]
    start = 28 + size + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", 4)
    top = {}
    for face in faces[chosen]:
        for vertex in face:
            top[vertex] = place[face][:, 1].max()
    for vertex in used:
        v = uv[vertex, 1] + (top[vertex] - place[vertex, 1]) * 140
        struct.pack_into("<H", data, start + stride * int(vertex) + 2, int(round(v / SHEET[1] * 65535)))
    if path.stem.startswith("stair"):
        nosing(data, doc, 28 + size, faces, place, normal)
    target.write_bytes(bytes(data))
    target.with_suffix(".ao").write_bytes(path.with_suffix(".ao").read_bytes())


TREATMENTS = {
    "arch": arch, "barrel": barrel, "tank": tank,
    "chair": chair, "crates": crates, "awning": awning, "bollard": bollard, "lamp": lamp, "light": light,
    "swall": stones, "rock": rocks, "outcrop": rocks, "windmill": windmill, "parapet": parapet, "kafe": table, "taverna": table,
}


def main():
    global BEFORE, AFTER
    parser = argparse.ArgumentParser()
    for key in ("input", "before", "after", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        raise SystemExit("input and output must differ")
    args.output.mkdir(parents=True, exist_ok=True)
    BEFORE, AFTER = (np.asarray(Image.open(p).convert("RGB"), float) for p in (args.before, args.after))
    for kind, treat in TREATMENTS.items():
        if args.only and kind not in args.only:
            continue
        for path in sorted(args.input.glob(f"{kind}.glb")) + sorted(args.input.glob(f"{kind}.lod?.glb")):
            m = Part(path)
            treat(m, path.stem)
            m.save(args.output / path.name)
    for kind in ("quay", "block", "stair"):
        for path in sorted(args.input.glob(f"{kind}.glb")) + sorted(args.input.glob(f"{kind}.lod?.glb")):
            rims(path, args.output / path.name)


if __name__ == "__main__":
    main()
