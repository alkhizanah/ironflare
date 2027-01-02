import ctypes
import io
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

import lodchain as L

SIZE = 512
VIEWS = [(y * np.pi / 3 + 0.35 + p, p) for p in (0.1, 0.55) for y in range(6)]
FP = L.F32P


def raster():
    source = Path(__file__).with_name("raster.c")
    built = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / f"ironflare-raster-{int(source.stat().st_mtime)}.so"

    if not built.exists():
        fresh = built.with_suffix(f".{os.getpid()}")
        subprocess.run(["cc", "-O3", "-ffast-math", "-shared", "-fPIC", "-o", fresh, source, "-lm"], check=True)
        fresh.rename(built)

    return ctypes.CDLL(str(built))


def solid(a):
    return np.ascontiguousarray(a, np.float32)


def load(path, coats=None):
    doc, blob = L.read(path)

    if doc.get("images"):
        coats = []

        for m in doc.get("materials", []):
            at = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")

            if at is None or at["index"] >= len(doc.get("textures", [])):
                coats.append(None)
                continue

            view = doc["bufferViews"][doc["images"][doc["textures"][at["index"]]["source"]]["bufferView"]]
            start = view.get("byteOffset", 0)
            picture = Image.open(io.BytesIO(blob[start:start + view["byteLength"]])).convert("RGBA")
            coats.append((np.ascontiguousarray(picture), 0.4 if m.get("alphaMode") == "MASK" else 0))

    parts = []

    for m in doc["meshes"]:
        for p in m["primitives"]:
            at = p["attributes"]
            pos = solid(L.accessor(doc, blob, at["POSITION"]))
            uv = solid(L.accessor(doc, blob, at["TEXCOORD_0"])) if "TEXCOORD_0" in at else np.zeros((len(pos), 2), np.float32)
            idx = np.ascontiguousarray(L.accessor(doc, blob, p["indices"]).ravel(), np.uint32)
            parts.append((pos, solid(L.accessor(doc, blob, at["NORMAL"])), uv, solid(np.ones((len(pos), 4))), idx, coats[p.get("material", 0)] if coats else None))

    return parts, coats


def camera(low, high, yaw, pitch):
    at = (low + high) / 2
    way = np.array([np.cos(pitch) * np.sin(yaw), np.sin(pitch), np.cos(pitch) * np.cos(yaw)])
    far = np.linalg.norm(high - low) / 2 / np.sin(np.radians(20))
    eye = at + way * far
    side = np.cross(-way, [0, 1, 0])
    side /= np.linalg.norm(side)
    up = np.cross(side, -way)
    k = 1 / np.tan(np.radians(20))
    out = np.zeros((4, 4))
    out[0] = [*side * k, -side @ eye * k]
    out[1] = [*up * k, -up @ eye * k]
    out[2] = out[3] = [*-way, way @ eye]

    return solid(out), far


def draw(lib, parts, view):
    depth = np.full(SIZE * SIZE, 1e9, np.float32)
    colour = np.tile(np.array((150, 175, 200), np.uint8), (SIZE * SIZE, 1)).copy()
    light = np.zeros(3, np.float32)

    for pos, nrm, uv, tint, idx, coat in parts:
        if len(idx):
            lib.draw(pos.ctypes.data_as(FP), nrm.ctypes.data_as(FP), uv.ctypes.data_as(FP), tint.ctypes.data_as(FP), idx.ctypes.data_as(L.U32P), len(idx) // 3, coat[0].ctypes.data_as(ctypes.c_void_p) if coat else None, coat[0].shape[1] if coat else 0, coat[0].shape[0] if coat else 0, view.ctypes.data_as(FP), SIZE, SIZE, 1, ctypes.c_float(coat[1] if coat else 0), depth.ctypes.data_as(FP), colour.ctypes.data_as(ctypes.c_void_p), light.ctypes.data_as(FP))

    return depth.reshape(SIZE, SIZE), colour.reshape(SIZE, SIZE, 3)


def soft(a, k=2):
    for axis in (0, 1):
        total = np.cumsum(np.pad(a.astype(np.float32), [(k + 1, k) if i == axis else (0, 0) for i in range(3)], mode="edge"), axis)
        a = (np.take(total, range(2 * k + 1, total.shape[axis]), axis) - np.take(total, range(total.shape[axis] - 2 * k - 1), axis)) / (2 * k + 1)

    return a


def inner(a):
    return a & np.roll(a, 1, 0) & np.roll(a, -1, 0) & np.roll(a, 1, 1) & np.roll(a, -1, 1)


def judge(full, steps):
    lib = raster()
    whole, coats = load(full)
    points = np.concatenate([p[0][np.unique(p[4])] for p in whole])
    low, high = points.min(0).astype(float), points.max(0).astype(float)
    ready = [load(s, coats)[0] for s in steps]
    score = np.zeros((len(steps), len(VIEWS)))

    for v, (yaw, pitch) in enumerate(VIEWS):
        view, far = camera(low, high, yaw, pitch)
        depth, colour = draw(lib, whole, view)
        on = depth < 1e8
        gap = max(0.05, 3 * far * 2 * np.tan(np.radians(20)) / SIZE)
        smooth = soft(colour)

        for k, parts in enumerate(ready):
            d, c = draw(lib, parts, view)
            off = d >= 1e8
            hole = inner(on & off).sum()
            sunk = inner(on & ~off & (np.abs(d - depth) > gap)).sum()
            gap_colour = np.abs(soft(c) - smooth).max(-1)[on & ~off]
            wrong = (gap_colour > 24).sum() + 2 * (gap_colour > 60).sum()
            score[k, v] = (3 * hole + 2 * sunk + wrong) / max(on.sum(), 1)

    return score.mean(1) + score.max(1) * 0.5
