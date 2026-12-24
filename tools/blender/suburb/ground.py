"""Bake Suburb's garden, gravel, footway and road relief into existing ground channels."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent

SIZE = 256
SEED = 83044


def image(data):
    return Image.fromarray(np.uint8(np.clip(data, 0, 255)))


def noise(rng, cells):
    # Wrap the control samples before interpolation to preserve the repeat.
    control = rng.normal(127, 30, (cells, cells))
    repeated = image(np.tile(control, (3, 3)))
    return np.asarray(repeated.resize((3*SIZE, 3*SIZE), Image.Resampling.BICUBIC),
                      float)[SIZE:2*SIZE, SIZE:2*SIZE] - 127


def stones(rng, bed, count, low, high, radius):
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


def binder_grain(rng):
    grain = rng.normal(0, 13, (SIZE, SIZE))
    asphalt = stones(rng, 123 + noise(rng, 6)*.24 + grain, 3000, 79, 177, (.35, 1.55))
    return asphalt, grain


def road_chain(packed, count):
    # Pillow uses premultiplied alpha for RGBA thumbnails. Filter RGB with
    # the original binder weights to preserve every non-road mip. The new
    # road relief is an independent scalar field, so box-filter it separately.
    asphalt, _ = binder_grain(np.random.default_rng(SEED))
    original = packed.copy()
    original.putalpha(asphalt)
    alpha = packed.getchannel("A")
    chain = [packed]
    while len(chain) < count:
        size = tuple(max(4, n//2) for n in original.size)
        original = original.resize(size, Image.Resampling.BOX)
        alpha = alpha.resize(size, Image.Resampling.BOX)
        level = original.copy()
        level.putalpha(alpha)
        chain.append(level)
    return chain


def bake(directory):
    rng = np.random.default_rng(SEED)
    y, x = np.indices((SIZE, SIZE))
    asphalt, grain = binder_grain(rng)
    # This tile covers 2.38 m. Reuse the highway aggregate for the fine
    # mineral faces and keep the cast gravel for uneven, recessed binder.
    # Ground alpha is a signed height channel with a 0.65 gain in the shader.
    scan = HERE.parents[2] / "src/client/assets/textures/forest_asphalt.r8"
    chip = np.fromfile(scan, np.uint8).reshape(SIZE, SIZE).astype(float) - 127
    binder = np.asarray(asphalt, float) - 126
    road = image(128 + 64*np.rint((chip*3.24 + binder*.90)/64))
    gravel = stones(rng, 121 + noise(rng, 12)*.58 + grain, 1800, 65, 194, (.8, 3.1))

    # Staggered clay paving, showing narrow recessed joints and a softly
    # rounded lip on each sunlit brick. The repeat is 2.38 metres in game.
    row = y//32
    u = (x+(row%2)*32)%64
    v = y%32
    tile = rng.uniform(-14, 14, (8,4))[row, ((x+(row%2)*32)//64)%4]
    joint = np.minimum(np.minimum(u, 64-u), np.minimum(v, 32-v))
    paver = image(131 + tile + noise(rng, 28)*.34 + grain*.65
                  - 62*np.exp(-joint*.72) + 13*(v==3))

    grass = image(124 + noise(rng, 8)*.67 + noise(rng, 26)*.37 + grain*.70)
    draw = ImageDraw.Draw(grass)
    for _ in range(1100):
        u, v = rng.integers(0, SIZE, 2)
        length = rng.integers(2, 8)
        tone = int(rng.integers(78, 171))
        drift = int(np.rint(2*np.sin(2*np.pi*u/SIZE)))
        for dx in (-SIZE, 0, SIZE):
            for dy in (-SIZE, 0, SIZE):
                draw.line((u+dx, v+dy, u+drift+dx, v-length+dy), fill=tone)
    packed = Image.merge("RGBA", (grass, gravel, paver, road))
    packed.save(directory / "japan_ground.png", optimize=True)

    sys.path.insert(0, str(HERE.parents[1]))
    from etcgen import encode_chain
    (directory / "japan_ground.etc").write_bytes(encode_chain(road_chain(packed, 7), True, 1))


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
