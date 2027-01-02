import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "../../.."))
sys.path.insert(0, TOOLS)

import assetdeps

assetdeps.ensure()

import numpy as np
from PIL import Image

import etcgen

OUT = os.path.normpath(os.path.join(TOOLS, "../src/client/assets/props/neon"))
WORK = os.path.expanduser(os.environ.get("WORK", "~/ssd/tmp/neon/kit"))
Image.MAX_IMAGE_PIXELS = None


def main():
    hd = Image.open(f"{WORK}/layers.hd.png")
    relief = Image.open(f"{WORK}/layers.relief.hd.png")
    phone = Image.open(f"{WORK}/layers.png").convert("RGBA")
    hd.convert("RGB").save(f"{OUT}/layers.hd.jpg", quality=86, subsampling=0, optimize=True)
    hd.getchannel("A").save(f"{OUT}/layers.glow.png", optimize=True)
    relief.convert("RGB").save(f"{OUT}/layers.relief.hd.jpg", quality=82, subsampling=0, optimize=True)
    chain = [phone]

    while chain[-1].size[0] > 4:
        chain.append(Image.merge(chain[-1].mode, [c.reduce(2) for c in chain[-1].split()]))

    open(f"{OUT}/layers.etc", "wb").write(etcgen.encode_chain(chain, True, 0))

    for f in ("layers.hd.jpg", "layers.glow.png", "layers.relief.hd.jpg", "layers.etc"):
        print(f, os.path.getsize(f"{OUT}/{f}") // 1024, "KB")


main()
