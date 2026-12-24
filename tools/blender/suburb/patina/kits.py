BUILDINGS = {"apartment", "barhut", "corner", "konbini", "parlour", "shop2", "shop3", "tower", "wide", "shed", "toolshed"}
COMMON = {"size": 1.0, "reach": 0.9, "ground": 0.35, "floor": 0.0, "grounded": True, "streak": 1.0, "splash": 1.0, "rust": 0.0, "ao": 0.45, "board": 0.18, "fade": 0.5, "squash": 0.3, "cull": True, "rich": 1.0, "slat": 0.0, "pale": False, "edge": 1.0, "dust": 0.35, "marks": 3, "spend": 0.75, "area": 0.12, "loose": 0.02, "cell": 0.05, "limit": 220, "layers": {2, 4, 10, 26, 8, 34, 12, 38}}
SMALL = {"slat": 0.45, "dust": 0.0, "size": 0.4, "reach": 0.35, "area": 0.012, "loose": 0.003, "cell": 0.012, "rust": 1.0, "layers": {2, 4, 6, 8, 10, 12, 14, 22, 26, 28, 30, 34, 38, 46}}


HUNG = {"lantern", "awning", "kanji", "noren", "laundry", "signal", "mirror"}
OWN = {
    "signal": {"rust": 0.9, "splash": 1.1, "edge": 0.0},
    "ramen": {"fade": 0.3, "splash": 1.0, "slat": 0.55},
    "rock": {"splash": 1.4},
    "planter": {"splash": 1.2},
    "barrow": {"rust": 1.2, "splash": 1.2, "pale": True},
    "wheelie": {"rust": 0.0, "splash": 1.1, "pale": True},
    "olive": {"rust": 0.0, "splash": 1.0, "layers": set()},
    "potted": {"rust": 0.0, "splash": 1.1, "pale": True, "layers": set()},
    "crate": {"fade": 0.4, "splash": 0.8, "slat": 0.6, "layers": set()},
    "guardrail": {"rust": 0.9, "splash": 1.0, "layers": set()},
    "greenhouse": {"rust": 0.15, "splash": 0.8},
    "cone": {"rust": 0.0, "splash": 0.5, "rich": 1.7, "layers": set()},
    "ac": {"fade": 0.4, "rust": 0.9, "splash": 0.8},
    "bench": {"fade": 0.16, "splash": 0.6},
    "bed": {"fade": 0.3},
    "pole": {"size": 0.7, "cell": 0.03, "fade": 0.0, "edge": 0.0},
    "bin": {"rust": 0.35, "edge": 0.0},
    "drum": {"edge": 0.0},
    "blockwall": {"size": 0.8, "cell": 0.02, "rust": 0.0, "splash": 0.8},
    "stonefence": {"size": 0.7, "cell": 0.02, "rust": 0.0, "splash": 0.45, "ao": 0.3},
    "meter": {"rust": 0.6},
    "lamp": {"rust": 0.7, "edge": 0.0},
    "mirror": {"rust": 0.5, "edge": 0.0, "rich": 1.35},
    "postbox": {"edge": 0.0, "rust": 0.55, "rich": 1.9},
    "firewood": {"fade": 0.35},
}


def conf(name):
    if name in BUILDINGS:
        return {**COMMON, "splash": 1.2, "ao": 0.36}

    return {**COMMON, **SMALL, "grounded": name not in HUNG, **OWN.get(name, {})}
