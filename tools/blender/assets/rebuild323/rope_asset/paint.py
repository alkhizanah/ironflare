from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/rope_asset_032")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(2339)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 0.99999 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=91, subsampling=0
    )


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


# One full pitch, eight large lays. Fine filaments run at a slightly
# steeper pitch. The contact crowns are buffed and the grooves hold grease.
canvas(256, 512)
angle = np.pi * 2 * 8 * (x + y)
ridge = np.sin(angle)
tarnish = noise(24, 34)
f = (
    0.96
    + 0.25 * ridge
    - 0.53 * exp((ridge + 1) / 0.23)
    + 0.48 * exp((ridge - 0.62) / 0.32) * (np.cos(angle) > 0)
)
f += 0.083 * np.cos(5 * angle + y * np.pi * 4) + 0.037 * tarnish + 0.05 * noise(W, H)
f += 0.18 * np.cos(np.pi * 2 * (x - 0.67))
photo("iron", tone((107, 103, 97), f))

canvas(256, 256)
v = (y - 0.349) / 0.646
edge = np.minimum(v, 1 - v)
f = 1 + 0.10 * noise(27) + 0.06 * noise(W, H) + 0.028 * noise(4, 44)
f -= 0.43 * exp((edge - 0.02) / 0.037) + 0.17 * exp((edge - 0.112) / 0.019)
f += 0.55 * exp((edge - 0.058) / 0.024) + 0.21 * exp((edge - 0.088) / 0.019)
f += 0.22 * exp((x - 0.716) / 0.074)
a = tone((61, 56, 50), f)
# Visible bare cut ends. The individual wire cores have rubbed bright rims.
section = tone((32, 30, 28), 1 + 0.1 * noise(W, H))
for i in range(7):
    t = i * np.pi / 3
    r = 0.088 if i else 0
    d = np.hypot(x - 0.5 - r * np.cos(t), y - 0.166 - r * np.sin(t))
    q = 1 + 0.12 * noise(47) + 0.06 * noise(W, H) + 0.6 * exp((d - 0.037) / 0.004)
    section = mix(section, tone((101, 98, 91), q), (0.044 - d) * 400)
photo("black", np.where((y < 0.338)[:, :, None], section, a))
