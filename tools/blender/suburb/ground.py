"""Bake Suburb's garden, gravel, footway and road relief into existing ground channels."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import etc_mips

SIZE = 256
rng = np.random.default_rng(83044)


def image(data):
    return Image.fromarray(np.uint8(np.clip(data, 0, 255)))


def noise(cells):
    # Wrap the control samples before interpolation to preserve the repeat.
    control = rng.normal(127, 30, (cells, cells))
    repeated = image(np.tile(control, (3, 3)))
    return np.asarray(repeated.resize((3*SIZE, 3*SIZE), Image.Resampling.BICUBIC),
                      float)[SIZE:2*SIZE, SIZE:2*SIZE] - 127


def stones(bed, count, low, high, radius):
    # A few chips have a pale broken face and a dark foot in the gravel bed.
    canvas = image(bed)
    draw = ImageDraw.Draw(canvas)
    for _ in range(count):
        x, y = rng.integers(0, SIZE, 2)
        r = rng.uniform(*radius)
        v = int(rng.integers(low, high))
        for dx in (-SIZE, 0, SIZE):
            for dy in (-SIZE, 0, SIZE):
                u, w = x+dx, y+dy
                draw.polygon([(u-r, w), (u-.4*r, w-r), (u+r, w-.3*r),
                              (u+.6*r, w+.7*r), (u, w+r)], fill=v)
                draw.line((u-r, w, u-.4*r, w-r), fill=min(237, v+20))
    return canvas


def bake(directory):
    y, x = np.indices((SIZE, SIZE))
    grain = rng.normal(0, 13, (SIZE, SIZE))
    asphalt = stones(123 + noise(6)*.24 + grain, 3000, 79, 177, (.35, 1.55))
    gravel = stones(121 + noise(12)*.58 + grain, 1800, 65, 194, (.8, 3.1))

    # Staggered clay paving, showing narrow recessed joints and a softly
    # rounded lip on each sunlit brick. The repeat is 2.38 metres in game.
    row = y//32
    u = (x+(row%2)*32)%64
    v = y%32
    tile = rng.uniform(-14, 14, (8,4))[row, ((x+(row%2)*32)//64)%4]
    joint = np.minimum(np.minimum(u, 64-u), np.minimum(v, 32-v))
    paver = image(131 + tile + noise(28)*.34 + grain*.65
                  - 62*np.exp(-joint*.72) + 13*(v==3))

    grass = image(124 + noise(8)*.67 + noise(26)*.37 + grain*.70)
    draw = ImageDraw.Draw(grass)
    for _ in range(1100):
        u, v = rng.integers(0, SIZE, 2)
        length = rng.integers(2, 8)
        tone = int(rng.integers(78, 171))
        drift = int(np.rint(2*np.sin(2*np.pi*u/SIZE)))
        for dx in (-SIZE, 0, SIZE):
            for dy in (-SIZE, 0, SIZE):
                draw.line((u+dx, v+dy, u+drift+dx, v-length+dy), fill=tone)
    packed = Image.merge("RGBA", (grass, gravel, paver, asphalt))
    packed.save(directory / "japan_ground.png", optimize=True)
    etc_mips(directory / "japan_ground.etc", packed, True)


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
