from mathutils import Vector

from fr_kit import hash01

UV_SCALE = 64

LAYER = {
    "detail": 0,
    "grain": 11,
    "paint": 4,
    "plaster": 30,
    "sand": 30,
    "adobe": 18,
    "brick": 16,
    "planks": 17,
    "corrugated": 19,
    "shingle": 22,
    "canvas": 23,
    "glass": 10,
    "stone": 14,
    "rock": 24,
    "siding": 25,
    "shutter": 26,
    "ashlar": 27,
    "plinth": 28,
    "deck": 29,
    "endgrain": 31,
    "strata": 20,
    "iron": 15,
    "leaf": 32,
    "straw": 33,
    "stave": 34,
    "dry_grass": 35,
    "lantern": 36,
}

TILE = {
    "detail": 3.0,
    "plaster": 2.0,
    "sand": 3.0,
    "adobe": 2.0,
    "brick": 1.0,
    "corrugated": 1.1,
    "shingle": 1.1,
    "canvas": 1.5,
    "stone": 2.0,
    "rock": 3.0,
    "strata": 4.0,
    "iron": 1.0,
    "leaf": 0.8,
    "straw": 2.0,
}

BOARD_ALONG = 1.9
PLANK_ALONG = 2.4
BOARD_WIDE = 0.5

SKIP = {"saguaro", "cactus", "pear"}
STRATA = {"mesa_0": 12.0, "mesa_1": 12.0, "mesa_2": 12.0, "pillar": 4.0, "orebin": 1.6, "spoil": 2.0}
ADOBE = {"house_4"}

PLAIN = {"lamp", "ember", "void", "water", "fruit", "gold", "cact", "scrub", "dead"}
PAINT = {"cream", "red", "teal", "sage", "slate", "ochre"}
RAW = {"wood", "gray", "shingle"}


def family(col):
    return col.split("_")[0]


def resolve(model, col, tag):
    fam = family(col)

    if model == "sage":
        return "leaf" if fam == "scrub" else "straw" if fam == "straw" else "grain" if fam == "dead" else None

    if model == "tumbleweed":
        return "straw"

    if model == "deadtree":
        return "grain" if fam == "dead" else "strata" if fam == "rock" else None

    if fam == "lamp":
        return "lantern"

    if fam == "glass":
        return "glass"

    if tag in ("siding", "shutter", "ashlar", "plinth", "deck", "endgrain", "stave", "dry_grass"):
        return tag

    if tag == "mortar":
        return "ashlar"

    if fam in PLAIN:
        return None

    if tag == "shingle" and fam == "shingle":
        return "shingle"

    if tag == "tin" and fam in ("tin", "rust"):
        return "corrugated"

    if tag == "awning" and fam in PAINT:
        return "canvas"

    if tag == "brick":
        return "stone" if fam == "stone" else "brick"

    if tag == "plaster":
        if fam == "rust":
            return "brick"

        return "adobe" if model in ADOBE else "plaster"

    if fam in PAINT:
        return "paint"

    if fam in RAW:
        return "planks"

    if fam == "plas":
        return "adobe" if model in ADOBE else "plaster"

    if fam == "stone":
        return "stone"

    if fam in ("tin", "rust"):
        return "corrugated"

    if fam == "iron":
        return "iron"

    if fam in ("canvas", "straw"):
        return "canvas"

    if fam in ("rock", "ore"):
        return "strata"

    if fam == "sand":
        return "sand"

    return None


def basis(n):
    up = Vector((0, 0, 1)) if abs(n.z) < 0.95 else Vector((1, 0, 0))
    a = up.cross(n).normalized()

    return a, n.cross(a).normalized()


def plane_uv(pts, n, tile, level=False):
    a, b = basis(n)

    if level and abs(n.z) < 0.95:
        return [(p.dot(a) / tile, p.z / tile) for p in pts]

    return [(p.dot(a) / tile, p.dot(b) / tile) for p in pts]


def long_axis(pts, n):
    best = None

    for i in range(len(pts)):
        e = pts[(i + 1) % len(pts)] - pts[i]

        if best is None or e.length > best.length:
            best = e

    along = best.normalized()

    return along, n.cross(along).normalized()


def board_uv(pts, n, mid, rows, along_tile, transpose):
    along, across = long_axis(pts, n)
    s = [p.dot(along) for p in pts]
    t = [p.dot(across) for p in pts]
    lo, hi = min(t), max(t)
    width = hi - lo
    shift = hash01(mid.x, mid.y, mid.z, 3) * 7.0

    if width > BOARD_WIDE:
        out = [((u + shift) / along_tile, v / (along_tile * 0.9)) for u, v in zip(s, t)]
    else:
        row = int(hash01(mid.x, mid.y, mid.z, 5) * rows) % rows
        out = [((u + shift) / along_tile, (row + 0.12 + 0.74 * (v - lo) / max(width, 1e-5)) / rows) for u, v in zip(s, t)]

    return [(v, u) for u, v in out] if transpose else out


def face_uv(pts, n):
    a, b = basis(n)
    s = [p.dot(a) for p in pts]
    t = [p.dot(b) for p in pts]
    s0, s1, t0, t1 = min(s), max(s), min(t), max(t)

    return [((u - s0) / max(s1 - s0, 1e-5), (v - t0) / max(t1 - t0, 1e-5)) for u, v in zip(s, t)]


def surface(model, pts, n, col, tag):
    if model in SKIP:
        return None, [(0.0, 0.0)] * len(pts)

    role = resolve(model, col, tag)

    if role is None:
        return None, [(0.0, 0.0)] * len(pts)

    mid = sum(pts, Vector((0, 0, 0))) / len(pts)

    if role == "paint":
        uv = board_uv(pts, n, mid, 5, BOARD_ALONG, False)
    elif role == "planks":
        along, across = long_axis(pts, n)
        t = [p.dot(across) for p in pts]

        if max(t) - min(t) <= BOARD_WIDE:
            shift = hash01(mid.x, mid.y, mid.z, 3) * 7.0
            lift = hash01(mid.x, mid.y, mid.z, 5) * 5.0

            return LAYER["grain"], [((p.dot(along) + shift) / 1.2, (v - min(t)) / 1.2 + lift) for p, v in zip(pts, t)]

        uv = board_uv(pts, n, mid, 6, PLANK_ALONG, True)
    elif role == "grain":
        along, across = long_axis(pts, n)
        shift = hash01(mid.x, mid.y, mid.z, 3) * 7.0

        return LAYER["grain"], [((p.dot(along) + shift) / 1.2, p.dot(across) / 1.2) for p in pts]
    elif role in ("glass", "siding", "shutter", "ashlar", "plinth", "deck", "endgrain", "stave", "dry_grass", "lantern"):
        uv = face_uv(pts, n)
    elif role == "stone":
        k = hash01(mid.x, mid.y, mid.z, 7)
        uv = [(u + k * 3.1, v + k * 1.7) for u, v in plane_uv(pts, n, TILE[role])]
    elif role == "strata":
        uv = plane_uv(pts, n, TILE[role] * STRATA.get(model, 2.6) / 4.0, True)
    else:
        uv = plane_uv(pts, n, TILE[role])

    return LAYER[role], uv


GAIN = {"building": 1.18}


def lift(model, group, tris):
    gain = GAIN.get(group, 1.0)

    if model in SKIP or gain == 1.0:
        return tris

    out = []

    for p, n, cols, uv, layer in tris:
        if layer is not None:
            k = 1.0 + (gain - 1.0) * max(0.0, 1.0 - abs(n.z) / 0.7)
            cols = [tuple(min(c * k, 1.0) for c in col) for col in cols]

        out.append((p, n, cols, uv, layer))

    return out
