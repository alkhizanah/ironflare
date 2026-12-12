import sys
import numpy as np
from PIL import Image, ImageFilter

src, out, wheel_out = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(np.float32) / 255

x0, x1, y0, y1 = 434, 470, 469, 501
top = a[y0 - 1, x0:x1]
bot = a[y1, x0:x1]
left = a[y0:y1, x0 - 1]
right = a[y0:y1, x1]
h, w = y1 - y0, x1 - x0
ty = np.linspace(0, 1, h)[:, None, None]
tx = np.linspace(0, 1, w)[None, :, None]
fill = (top[None] * (1 - ty) + bot[None] * ty + left[:, None] * (1 - tx) + right[:, None] * tx) / 2
rng = np.random.default_rng(3)
fill += rng.normal(0, 0.006, fill.shape)
a[y0:y1, x0:x1] = fill

hsv = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).convert("HSV")).astype(np.float32) / 255
hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
pink = np.clip(1 - np.minimum(np.abs(hue - 0.9), 1 - np.abs(hue - 0.9)) / 0.12, 0, 1)
pink *= np.clip((sat - 0.04) / 0.05, 0, 1) * np.clip((0.5 - sat) / 0.1, 0, 1)
pink *= np.clip((val - 0.2) / 0.06, 0, 1)
mask = np.asarray(Image.fromarray((pink * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255

lum = a @ np.array([0.3, 0.55, 0.15], np.float32)
glass = np.stack([lum * 0.36, lum * 0.43, lum * 0.55], -1)
grain = rng.normal(0, 0.008, lum.shape)[..., None]
glass = glass + grain
a = a * (1 - mask[..., None]) + glass * mask[..., None]

mx = a.max(2)
mn = a.min(2)
neon = np.clip(((mx - mn) / np.maximum(mx, 1e-3) - 0.55) / 0.2, 0, 1) * np.clip((mx - 0.3) / 0.2, 0, 1)
lift = np.power(np.clip(a, 0, 1), 0.88) * 1.1
a = a * neon[..., None] + lift * (1 - neon[..., None])
Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out)

S = 512
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
t = np.zeros((S, S, 3), np.float32)
noise = rng.normal(0, 1, (S, S)).astype(np.float32)
soft = np.asarray(Image.fromarray(((noise * 0.15 + 0.5) * 255).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255 - 0.5

v = (S / 2 - yy) / (S / 2)
rub = 0.085 + 0.02 * np.cos(v * np.pi * 7) * (np.abs(v - 0.5) < 0.3) + soft * 0.05
wall = np.abs(v - 0.5) > 0.3
rub = np.where(wall, 0.1 + soft * 0.04 + 0.015 * np.sin(xx / S * np.pi * 40), rub)
tread = (np.abs(v - 0.5) < 0.28) & ((xx.astype(int) // 8) % 4 == 0)
rub = np.where(tread, rub * 0.6, rub)
for c, k in enumerate((1.0, 1.0, 1.06)):
    t[: S // 2, :, c] = (rub * k)[: S // 2]

cx, cy, R = S * 0.25, S * 0.75, S * 0.25
dx, dy = xx - cx, yy - cy
r = np.sqrt(dx * dx + dy * dy) / R
ang = np.arctan2(dy, dx)
spokes = 5
phase = (ang * spokes / (2 * np.pi)) % 1
fork = np.minimum(np.abs(phase - 0.5) * 2, 1)
width = np.where(r < 0.55, 0.32, 0.32 + (r - 0.55) * 0.5)
split = (r > 0.55) & (np.abs(phase - 0.5) < 0.05 + (r - 0.55) * 0.12)
spoke = (np.abs(phase - 0.5) < width) & ~split
metal = 0.2 + 0.06 * np.cos(ang * 2 + 0.6) + soft * 0.05
edge = (np.abs(np.abs(phase - 0.5) - width) < 0.03) & (r > 0.3)
base = np.where(spoke, metal, 0.035 + soft * 0.02)
base = np.where(edge & spoke, metal * 1.35, base)
base = np.where(r < 0.26, 0.17 + soft * 0.05, base)
base = np.where(r < 0.12, 0.26, base)
base = np.where((r > 0.88), 0.24 + 0.05 * np.cos(ang * 2 + 0.6), base)
base = np.where((r > 0.95), 0.12, base)
nuts = np.zeros_like(r, bool)
for k in range(5):
    q = k / 5 * 2 * np.pi + np.pi / 5
    nuts |= (dx - np.cos(q) * R * 0.19) ** 2 + (dy - np.sin(q) * R * 0.19) ** 2 < (R * 0.035) ** 2
base = np.where(nuts, 0.33, base)
cal = (r > 0.62) & (r < 0.86) & (ang > -2.6) & (ang < -1.5) & ~spoke
base3 = np.stack([base, base, base * 1.07], -1)
base3[cal] = np.array([0.06, 0.42, 0.52])
reg = (yy >= S // 2) & (xx < S // 2)
t[reg] = base3[reg]
t[S // 2 :, S // 2 :] = 0.05
Image.fromarray((np.clip(t, 0, 1) * 255 + 0.5).astype(np.uint8)).save(wheel_out)
