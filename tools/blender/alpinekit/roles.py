import palette

KIT = "alpine"
UV_SCALE = 64

DETAIL = 0
PLASTER = 1
TILE = 2
METAL = 3
WOOD = 4
CONCRETE = 5
SHUTTER = 6
FABRIC = 7
GLASS = 10
STONE = 14
PAINT = 15
WOODGRAIN = 11
ENDGRAIN = 12
SNOW = 21
SHINGLE = 22
CANVAS = 23
ROCK = 24
LEAF = 32
NEEDLE = 36

ROLES = {
    "snow": (SNOW, 3.0, 1.0, False),
    "packed": (SNOW, 1.2, 1.0, False),
    "ice": (PLASTER, 1.6, 1.0, True),
    "timber": (WOODGRAIN, 1.2, 1.32, True),
    "log": (WOODGRAIN, 1.5, 1.28, True),
    "bark": (WOODGRAIN, 0.8, 1.2, True),
    "endgrain": (ENDGRAIN, 0.6, 1.0, False),
    "shingle": (SHINGLE, 1.0, 1.22, False),
    "slate": (TILE, 0.6, 1.0, False),
    "tin": (METAL, 2.0, 1.1, False),
    "plaster": (PLASTER, 2.0, 1.16, False),
    "stone": (STONE, 1.0, 1.16, False),
    "rock": (ROCK, 2.0, 1.0, False),
    "moss": (DETAIL, 0.8, 1.0, False),
    "steel": (PAINT, 1.0, 1.0, False),
    "paint": (PAINT, 0.8, 1.0, False),
    "louvre": (SHUTTER, 1.2, 1.12, False),
    "canvas": (CANVAS, 1.5, 1.0, True),
    "glass": (GLASS, 0.0, 1.0, False),
    "leaf": (LEAF, 0.8, 1.2, False),
    "leaf_s": (LEAF, 0.45, 1.2, False),
    "needle": (NEEDLE, 0.5, 1.2, False),
    "needle_s": (NEEDLE, 0.35, 1.2, False),
}

SMALL = {"dwarf"}
CONIFERS = {"spruce", "pine", "pines", "dwarf"}
NONE = {"spruce", "larch", "rowan", "pine", "pines", "dwarf"}
LOGS = {"logcabin", "cabin", "logs", "cordwood", "lookout"}
SNOWBLOCK = {"fort"}


def _rgb(h):
    h = h.lstrip("#")

    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


PAL = {n: _rgb(h) for n, h in palette.COLORS.items()}
_seen = {}


def ident(col):
    col = tuple(col)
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


def role(model, name):
    fam = family(name)

    if fam in ("lamp", "flame"):
        return None

    if fam == "snow":
        return "packed" if model in SNOWBLOCK else "snow"

    if fam == "ice":
        return "ice"

    if fam == "shutter":
        return "louvre"

    if fam == "wood":
        return "log" if model in LOGS else "timber"

    if fam == "bark":
        return "bark"

    if fam in ("end", "split"):
        return "endgrain"

    if fam == "shingle":
        return "shingle"

    if fam == "slate":
        return "slate"

    if fam in ("tin", "roofg"):
        return "tin"

    if fam == "plaster":
        return "plaster"

    if fam == "stone":
        return "stone"

    if fam == "rock":
        return "rock"

    if fam in ("moss", "green") and model in ("slab",):
        return "moss"

    if fam in ("steel", "black"):
        return "steel"

    if fam == "glass":
        return "glass"

    if fam == "canvas":
        return "canvas"

    return "paint"


def tree_role(name):
    fam = family(name)

    if fam in ("pine", "green", "moss"):
        return "leaf"

    if fam == "snow":
        return "snow"

    if fam in ("bark", "wood", "end"):
        return "bark"

    if fam in ("rock", "stone"):
        return "rock"

    return None


def make(model):
    if model in NONE:
        def canopy(f, n, c, lo, hi):
            r = tree_role(ident(f.col))

            if r == "leaf" and model in CONIFERS:
                r = "needle"

            if r in ("leaf", "needle") and model in SMALL:
                r = r + "_s"

            return ROLES[r] if r else None

        return canopy

    def assign(f, n, c, lo, hi):
        r = role(model, ident(f.col))

        return ROLES[r] if r else None

    return assign
