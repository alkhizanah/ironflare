import struct
import sys
import types
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / 'tools'), str(R / 'tools/tracks')]
import assetdeps
assetdeps.ensure()
import etcpak
import sky
FINER = (
    ("n = ridged(t[2 + o], wu", "n = ridged(t[(2 + o) % 10], wu"),
    ('        total += n * amp\n        amp *= 0.5', '        total += n * amp\n        amp *= 0.52'),
    ("        m = np.clip(massif(t, u, v, period, 5), 0, 1.2)", "        m = np.clip(massif(t, u, v, period, 8), 0, 1.2)"),
    ("du = 0.02\n", "du = 0.007\n"),
    ("dv = 0.02\n", "dv = 0.007\n"),
)
source = (R / 'tools/tracks/skyline.py').read_text()

for coarse, fine in FINER:
    assert source.count(coarse) == 1, coarse
    source = source.replace(coarse, fine)

skyline = types.ModuleType('skyline')
skyline.__file__ = str(R / 'tools/tracks/skyline.py')
exec(compile(source, skyline.__file__, 'exec'), skyline.__dict__)

P = Path(sys.argv[2])
im = Image.open(sys.argv[1]).convert('RGB')
a = (np.asarray(im, np.float32) / 255)
spec = skyline.PAINT['forest_range']
spec.update(angle=((9.0, 2.0), (20.0, 8.0), (45.0, 17.0), (80.0, 20.0), (120.0, 21.0)), haze=170.0, haze_cap=0.46, tint=(0.46, 0.80, 1.30), rough=0.16, line=0.30, snow=0.40, seed=61)
spec.update(sectors=((0.0, 60.0, 0.1), (180.0, 60.0, 0.1)))

def colour(p, t, s, alt, detail, gully, n, u, v, period, sun, amb, lit):
    vn, smooth, ridged = skyline.vn, skyline.smooth, skyline.ridged
    up = n[..., 1]
    ndl = np.clip(n @ sun, 0, 1)[..., None]
    grain = vn(t[6], u * 40, v * 16 + alt * 60, period * 40) - 0.5
    crack = smooth(0.80, 0.97, ridged(t[9], u * 22 + alt * 9, v * 14 + alt * 34, period * 22))
    rock = np.array((0.155, 0.155, 0.16), np.float32) * ((1 + 0.5 * grain) * (1 - 0.5 * crack))[..., None]
    line = p["line"] + 0.10 * (vn(t[5], u * 2, v * 2, period * 2) - 0.5)
    wood = smooth(line + 0.05, line - 0.04, alt)
    clump = 0.8 + 0.9 * (vn(t[4], u * 90, v * 50 + alt * 90, period * 90) - 0.2)
    base = rock * (1 - wood[..., None]) + np.array((0.026, 0.05, 0.026), np.float32) * (clump * wood)[..., None]
    wander = 0.14 * (vn(t[3], u * 3, v * 3, period * 3) - 0.5) + 0.08 * (vn(t[2], u * 17, v * 11 + alt * 12, period * 17) - 0.5)
    high = smooth(p["snow"] - 0.02, p["snow"] + 0.12, alt + wander)
    hold = smooth(0.20, 0.42, up + 0.20 * (alt - 0.6) + 0.10 * grain)
    chute = smooth(0.50, 0.74, up) * smooth(p["snow"] - 0.16, p["snow"] + 0.02, alt + wander)
    snow = np.clip(np.maximum(high * hold, chute * 0.9), 0, 1)
    base = base * (1 - snow[..., None]) + np.array((0.92, 0.94, 0.97), np.float32) * snow[..., None]

    return base * (amb * (0.36 + 0.3 * up)[..., None] + lit * ndl)


skyline.colour = colour
hdr = (a ** 2.2).astype(np.float32)
out = skyline.paint('forest_range', hdr, 0.5951, 0.8353)
o = np.clip(out, 0, 1) ** (1 / 2.2)
moved = np.abs(o - a).max(-1) > 0.004
lum = o @ np.array([.2126, .7152, .0722])
def blur(s):
    e = int(4 * s)
    q = np.pad(lum, ((e, e), (0, 0)), mode='edge')
    fy, fx = np.fft.fftfreq(q.shape[0])[:, None], np.fft.rfftfreq(q.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(q) * np.exp(-2 * (np.pi * s) ** 2 * (fx * fx + fy * fy)), q.shape)[e:-e]
m = lum + ((lum - blur(3)) * 0.35 + (lum - blur(14)) * 0.2) * moved
o = np.clip(o * (np.clip(m, 0, 1) / np.maximum(lum, 1e-3))[..., None], 0, 1)
hi, lo = o.max(-1), o.min(-1)
sat = (hi - lo) / np.maximum(hi, 1e-3)
clear = np.clip((sat - 0.10) / 0.30, 0, 1) * (o[..., 2] > o[..., 0]) * ~moved
rise = np.clip(1 - np.arange(o.shape[0]) / (0.70 * o.shape[0]), 0, 1)[:, None]
grey = o @ np.array([.2126, .7152, .0722])
pale = grey[..., None] + (o - grey[..., None]) * (0.46 + 0.16 * rise)[..., None]
pale = pale * (1 + (0.24 - 0.12 * rise) * 1.0)[..., None]
o = np.clip(o * (1 - clear[..., None]) + pale * clear[..., None], 0, 1)
g = o @ np.array([.2126, .7152, .0722])
o = np.where(moved[..., None], np.clip(g[..., None] + (o - g[..., None]) * 0.62, 0, 1), o)
g = o @ np.array([.2126, .7152, .0722])
veil = (0.40 * (1 - np.clip((g - 0.45) / 0.3, 0, 1)) * moved)[..., None]
o = np.clip(o * (1 - veil) + np.array([.47, .56, .66]) * veil, 0, 1)
im = Image.fromarray((o * 255 + .5).astype(np.uint8))
im.save(P / 'forest_range.jpg', quality=88, subsampling=0)
w, h = im.size
chain, lv = [], im
while lv.size[0] >= 4 and lv.size[1] >= 4:
    chain.append(etcpak.compress_etc2_rgb(lv.convert('RGBA').tobytes(), *lv.size))
    lv = lv.resize((lv.size[0] // 2, lv.size[1] // 2), Image.BOX)
b = bytearray(b'DFE2') + struct.pack('<HHBB', w, h, len(chain), 0)
for x in chain: b += struct.pack('<I', len(x)) + x
(P / 'forest_range.etc').write_bytes(b)
