import os
import re

import palette

KIT = "src/client/assets/props/coast"
TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "shared", "maps", "coast_kit.zig")
GROUP = dict(re.findall(r'"coast/(\w+)\.glb".*?\.group = \.(\w+)', open(TABLE).read()))
LIFT = {"building": 1.08, "ground": 0.94}
UV_SCALE = 64

DETAIL = 0
PLASTER = 1
METAL = 3
WOOD = 4
CONCRETE = 5
FABRIC = 7
GLASS = 10
WOODGRAIN = 11
ENDGRAIN = 12
PRECAST = 13
STONE = 14
PAINT = 15
BRICK = 16
PLANKS = 17
LEAF = 32
SHINGLE = 22
CANVAS = 23
ROCK = 24
BARREL = 28
STUCCO_L = 30

ROLES = {
    "stucco": (STUCCO_L, 2.0, False),
    "render": (PLASTER, 1.25, False),
    "clapboard": (WOOD, 0.9, False),
    "timber": (WOODGRAIN, 1.2, "u"),
    "boards": (WOODGRAIN, 1.2, "u"),
    "endgrain": (ENDGRAIN, 1.6, False),
    "precast": (PRECAST, 2.4, False),
    "trim": (PAINT, 1.0, False),
    "paint": (PAINT, 0.8, False),
    "roof": (BARREL, 1.0, False),
    "slate": (SHINGLE, 1.4, False),
    "brick": (BRICK, 1.0, False),
    "flatroof": (CONCRETE, 2.0, False),
    "stone": (STONE, 1.0, False),
    "rock": (ROCK, 1.6, False),
    "paving": (STONE, 1.6, False),
    "canvas": (CANVAS, 1.5, False),
    "cloth": (FABRIC, 0.6, False),
    "metal": (METAL, 1.0, False),
    "glass": (GLASS, 0.0, False),
    "grain": (DETAIL, 1.2, False),
    "ice": (PLASTER, 0.6, False),
    "planks": (PLANKS, 1.2, False),
    "void": (DETAIL, 0.8, False),
    "leaf": (LEAF, 0.8, False),
    "leaf_s": (LEAF, 0.45, False),
}

STUCCO = {"terrace_a", "terrace_c", "toilets", "arcade"}
RENDER = {"corner", "hotel", "clock"}
BOARDED = {"terrace_b", "terrace_d", "kiosk", "shed", "tower", "cubicles", "tavern"}
FABRICS = {"awning", "parasol", "bunting", "windbreak", "deckchair", "flag", "lounger"}
CONCRETES = {"groyne", "slipway"}
SKIP = {"leaf", "pine", "tam", "trunk", "bloom", "void", "foam", "ripple"}
DIRECT = {"glass": "glass", "soil": "grain", "rock": "rock", "steel": "metal", "brick": "brick", "rope": "canvas"}
NONE = {"tree", "pine", "shrub", "tamarisk", "marram", "foam", "ripple", "line"}
WALLS = ("cream", "sage", "coral", "ochre", "blue", "teal")
LUMBER = ("wood", "pier", "drift")
WEATHERBOARD = {"hut", "hmhut"}
GREENS = ("leaf", "pine", "tam")
ICED = {"fishcrate"}
TREES = {"tree", "pine", "shrub", "tamarisk"}
PLANTED = {"planter"}
SMALL = {"shrub"}
VBOARDS = {"shed"}


def _rgb(h):
    h = h.lstrip("#")

    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


PAL = {n: _rgb(h) for n, h in palette.COLORS.items()}
_seen = {}


def ident(col):
    got = _seen.get(col)

    if got:
        return got

    best = None

    for name, p in PAL.items():
        pp = sum(v * v for v in p)
        s = sum(col[i] * p[i] for i in range(3)) / max(pp, 1e-6)
        s = min(max(s, 0.45), 1.15)
        err = sum((col[i] - p[i] * s) ** 2 for i in range(3)) + 0.004 * (1 - min(s, 1.0)) ** 2

        if best is None or err < best[0]:
            best = (err, name)

    _seen[col] = best[1]

    return best[1]


def family(name):
    return name.split("_")[0]


def role(model, name, n, z=0.0):
    fam = family(name)
    slope = 0.18 < n.z < 0.93

    if name == "glass_warm":
        return "glass"

    if model in WEATHERBOARD and fam in GREENS + ("ripple",) and abs(n.z) < 0.18:
        return "boards"

    if fam == "ripple":
        return "paint"

    if fam in GREENS + ("bloom",):
        return "leaf_s" if model in PLANTED else "grain"

    if fam == "foam" and model in ICED:
        return "ice"

    if fam == "void" and model not in NONE:
        return "void"

    if fam in SKIP:
        return None

    if model == "boatshed" and abs(n.z) < 0.18 and fam in ("stone", "rock") and z > 0.3:
        return "planks"

    if model in VBOARDS and fam in WALLS and abs(n.z) < 0.18:
        return "planks"

    if model == "boatshed" and fam in ("slate", "wood", "iron") and abs(n.z) < 0.18:
        return "boards"

    if model in WEATHERBOARD and fam in WALLS + ("trim",) and abs(n.z) < 0.18:
        return "boards"

    if slope and GROUP.get(model) == "building" and fam not in LUMBER + ("glass", "stone", "brick", "tile"):
        return "slate"

    if fam in DIRECT:
        return DIRECT[fam]

    if fam in ("pave", "walk", "grout"):
        return "paving" if fam != "grout" else "grain"

    if fam in ("slate", "tile"):
        if n.z >= 0.93 and fam == "slate":
            return "flatroof"

        if not slope:
            return "paint"

        return "slate" if fam == "slate" else "roof"

    if fam == "stone":
        return "precast" if model in CONCRETES else "rock" if model == "revet" else "stone"

    if fam in LUMBER:
        return "timber"

    if fam == "canvas" or (fam in ("red", "gold", "teal", "navy") and model in FABRICS):
        return "cloth" if model == "bunting" else "canvas"

    if fam in WALLS and not slope:
        if model in STUCCO:
            return "stucco"

        if model in RENDER:
            return "render"

        if model in BOARDED:
            return "clapboard"

    return "paint"


def make(model):
    if model in TREES:
        def canopy(f, n, c, lo, hi):
            fam = family(ident(f.col))

            if fam in GREENS + ("bloom",):
                layer, tile, along = ROLES["leaf_s" if model in SMALL else "leaf"]
            elif fam == "trunk":
                layer, tile, along = ROLES["timber"]
            else:
                layer, tile, along = ROLES["leaf_s" if model in SMALL else "leaf"]

            return layer, tile, 1.0, along

        return canopy

    if model in NONE:
        return None

    lift = LIFT.get(GROUP.get(model), 1.0)

    def assign(f, n, c, lo, hi):
        name = ident(f.col)
        r = role(model, name, n, c.z)

        if r is None:
            return None

        if r == "timber" and n.z > 0.85 and max((p - c).length for p in f.pts) < 0.25:
            r = "endgrain"

        layer, tile, along = ROLES[r]

        if r == "void":
            return layer, tile, lift * 1.6, along

        return layer, tile, lift, along

    return assign
