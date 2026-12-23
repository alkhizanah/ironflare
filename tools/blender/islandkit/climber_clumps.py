"""Gathers the bougainvillea cards into separate flower heads with leaves between them.

python3 tools/blender/islandkit/climber_clumps.py INPUT_KIT OUTPUT_KIT

Runs once, after climber_cards.py. Cards inside a head show a bloom and stand out from the
wall, all others show leaves. Triangles and vertex counts stay the same.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trim_colours
from climber_cards import islands

HEADS = 13
REACH = 0.31
PROUD = 0.11


def spots(low, high, middles, seed=23):
    rng = np.random.default_rng(seed)
    best, field = -1, None
    for _ in range(400):
        pick = [middles[rng.integers(len(middles))]]
        while len(pick) < HEADS:
            tries = middles[rng.integers(len(middles), size=24)]
            gap = np.min(np.linalg.norm((tries[:, None] - np.array(pick)[None]) * [1, 1.2], axis=-1), 1)
            pick.append(tries[gap.argmax()] if rng.random() < 0.7 else tries[0])
        pick = np.array(pick)
        away = np.linalg.norm(pick[:, None] - pick[None], axis=-1) + np.eye(HEADS) * 9
        score = away.min(1).mean()
        if score > best:
            best, field = score, pick

    return field


def gather(source, target, heads):
    blob = bytearray(source.read_bytes())
    size = struct.unpack("<I", blob[12:16])[0]
    doc = json.loads(blob[20 : 20 + size])
    base = 28 + size
    data = bytes(blob[base:])
    metre = doc["nodes"][0]["scale"][0]

    for mesh in doc["meshes"]:
        for part in mesh["primitives"]:
            if doc["materials"][part.get("material", 0)].get("name") != "climber":
                continue
            at, uv = part["attributes"]["POSITION"], part["attributes"]["TEXCOORD_0"]
            place = trim_colours.read(doc, data, at).astype(float)
            chart = trim_colours.read(doc, data, uv).astype(int)
            faces = trim_colours.read(doc, data, part["indices"]).reshape(-1, 3).astype(int)
            low, high = np.array(doc["accessors"][at]["min"]), np.array(doc["accessors"][at]["max"])
            _, weld = np.unique(place, axis=0, return_inverse=True)
            cards = [np.nonzero(np.isin(weld.ravel(), g))[0] for g in islands(weld.ravel()[faces], weld.max() + 1)]
            middles = np.array([place[c].mean(0) for c in cards]) * metre
            if heads is None:
                heads = spots(low * metre, high * metre, middles[:, :2])
            rng = np.random.default_rng(5)
            blooms = 0
            for card, middle in zip(cards, middles):
                away = np.linalg.norm((heads - middle[:2]) * [0.85, 1.15], axis=1)
                bloom = away.min() < REACH * (0.75 + 0.5 * ((away.argmin() * 7) % 5) / 4) * rng.uniform(0.92, 1.08)
                blooms += bloom
                chart[card, 0] = chart[card, 0] % 32768 + (32768 if bloom else 0)
                pull = (heads[away.argmin()] - middle[:2]) * 0.22 if bloom else np.zeros(2)
                shift = np.array([*pull, PROUD if bloom else -0.02]) / metre
                place[card] = np.clip(place[card] + shift, low, high)
            for slot, value in ((at, place), (uv, chart)):
                start, stride, kind, wide, _ = trim_colours.spans(doc, slot)
                for i, row in enumerate(value):
                    spot = base + start + i * stride
                    row = np.rint(row) if kind.kind in "ui" else row
                    blob[spot : spot + kind.itemsize * wide] = row[:wide].astype(kind).tobytes()
            print(source.name, len(cards), "cards", blooms, "blooms")
    target.write_bytes(bytes(blob))

    return heads


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    heads = None
    for name in ("bougain.glb", "bougain.lod1.glb", "bougain.lod2.glb"):
        heads = gather(source / name, target / name, heads)


if __name__ == "__main__":
    main()
