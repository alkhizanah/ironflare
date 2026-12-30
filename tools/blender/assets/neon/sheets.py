import os
import sys
from multiprocessing.pool import ThreadPool

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image

import layers
import pictures

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.expanduser(os.environ.get("WORK", "~/ssd/tmp/neon/kit"))
WORK = os.environ.get("WORK", os.path.expanduser("~/ssd/tmp/neon/kit/layers"))
ALL = layers.TILING + pictures.PICTURES


def reduce(a):
    f = a.astype(float)

    return np.uint8(f.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 4).mean((1, 3)) + 0.5)


def run(only):
    os.makedirs(WORK, exist_ok=True)

    def go(i):
        a, b = ALL[i]()
        np.save(f"{WORK}/{i:02d}.npy", np.stack([a, b]))

        return i

    with ThreadPool(3) as p:
        for i in p.imap_unordered(go, only):
            print("layer", i, flush=True)

    stack = [np.load(f"{WORK}/{i:02d}.npy", mmap_mode="r") for i in range(len(ALL))]
    hd = np.concatenate([s[0] for s in stack])
    Image.fromarray(hd, "RGBA").save(f"{OUT}/layers.hd.png", compress_level=6)
    Image.fromarray(reduce(hd), "RGBA").save(f"{OUT}/layers.png", compress_level=9)
    Image.fromarray(np.concatenate([s[1] for s in stack]), "RGBA").save(f"{OUT}/layers.relief.hd.png", compress_level=6)


run([int(a) for a in sys.argv[1:]] or range(len(ALL)))
