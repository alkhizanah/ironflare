"""Bake the repeatable four-metre Forest Race floor relief into one R8 material slice."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

SIZE = 256
rng = np.random.default_rng(1739)
base = np.full((SIZE, SIZE), 126.0)


def noise(cells):
    points = rng.normal(0, 1, (cells, cells)).astype('float32')
    tiled = Image.fromarray(np.tile(points, (3, 3))).resize((3 * SIZE, 3 * SIZE), Image.Resampling.BICUBIC)
    return np.asarray(tiled)[SIZE:2 * SIZE, SIZE:2 * SIZE]


base += 10 * noise(5) + 16 * noise(18) + 8 * noise(53) + rng.normal(0, 6, base.shape)
im = Image.fromarray(np.uint8(np.clip(base, 0, 255)))
draw = ImageDraw.Draw(im)


def marks(count, kind):
    for _ in range(count):
        cx, cy = rng.uniform(0, SIZE, 2)
        angle = rng.uniform(0, np.pi * 2)
        along = np.array([np.cos(angle), np.sin(angle)])
        side = np.array([-along[1], along[0]])
        if kind == 'needle':
            length = rng.uniform(3, 9)
            relief = rng.uniform(-15, 40)
        elif kind == 'leaf':
            length, width = rng.uniform(2, 5.8), rng.uniform(1, 2.3)
            relief = rng.uniform(-27, 44)
        else:
            length, width = rng.uniform(1.4, 4.1), rng.uniform(1.1, 2.4)
            relief = rng.uniform(5, 59)
        background = base[int(cy), int(cx)]
        value = int(np.clip(background + relief, 0, 235))
        # Draw across the repeat boundary using the same shape and lighting.
        for ox in ([0, SIZE] if cx < 10 else [0, -SIZE] if cx > SIZE - 10 else [0]):
            for oy in ([0, SIZE] if cy < 10 else [0, -SIZE] if cy > SIZE - 10 else [0]):
                p = np.array([cx + ox, cy + oy])
                a, b = p - along * length / 2, p + along * length / 2
                if kind == 'needle':
                    draw.line([tuple(a + side), tuple(b + side)], fill=max(20, value - 39))
                    draw.line([tuple(a), tuple(b)], fill=value)
                else:
                    c, d = p + side * width, p - side * width
                    draw.polygon([tuple(a), tuple(c), tuple(b), tuple(d)], fill=value)
                    draw.polygon([tuple(a), tuple(d), tuple(b)], fill=max(22, value - 25))


marks(1550, 'stone')
marks(1000, 'leaf')
marks(3200, 'needle')
out = Path(__file__).resolve().parents[3] / 'src/client/assets/textures/forest_floor.r8'
out.write_bytes(np.asarray(im).tobytes())
