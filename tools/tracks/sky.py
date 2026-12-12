import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image

import skyline

Image.MAX_IMAGE_PIXELS = None
REACH = 0.5556
WIDTH = 4096
HEIGHT = 1024
RING = 32
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src/client/assets/sky"
TABLE = ROOT / "src/client/skies.zig"
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)

SKIES = [
    ("islands_cumulus", "kloofendal_48d_partly_cloudy_puresky", 0.5, ["islands"]),
    ("desert_mesa", "kloofendal_48d_partly_cloudy_puresky", 0.5, ["desert"]),
    ("alpine_crisp", "pizzo_pernice_puresky", 0.26, ["alpine"]),
    ("alpine_eagle", "pizzo_pernice_puresky", 0.26, ["alpine_race"]),
    ("humid_cirrus", "kloofendal_38d_partly_cloudy_puresky", 0.30, ["japan"]),
    ("lab_partly", "sunflowers_puresky", 0.32, ["lab", "construction"]),
    ("forest_range", "sunflowers_puresky", 0.32, ["forest"]),
]

PEAKS = {}
SUN_ELEVATION = {"alpine_crisp": 0.49}
WIDE = {"alpine_eagle": 8192}


def rle(data, pos, w):
    out = np.empty((w, 4), np.uint8)

    for c in range(4):
        x = 0

        while x < w:
            n = data[pos]
            pos += 1

            if n > 128:
                n -= 128
                out[x : x + n, c] = data[pos]
                pos += 1
            else:
                out[x : x + n, c] = np.frombuffer(data, np.uint8, n, pos)
                pos += n

            x += n

    return out, pos


def read_hdr(path):
    data = Path(path).read_bytes()
    pos = 0

    while True:
        end = data.index(b"\n", pos)
        line = data[pos:end]
        pos = end + 1

        if line[:2] in (b"-Y", b"+Y"):
            parts = line.split()
            h, w = int(parts[1]), int(parts[3])
            break

    rgbe = np.empty((h, w, 4), np.uint8)

    for y in range(h):
        if data[pos] == 2 and data[pos + 1] == 2:
            rgbe[y], pos = rle(data, pos + 4, w)
        else:
            rgbe[y] = np.frombuffer(data, np.uint8, w * 4, pos).reshape(w, 4)
            pos += w * 4

    e = rgbe[..., 3].astype(np.int32)
    scale = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0).astype(np.float32)

    return rgbe[..., :3].astype(np.float32) * scale[..., None]


def aces(x):
    return np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)


def neutral(c):
    c = np.maximum(c, 0)
    lo = c.min(-1, keepdims=True)
    c = c - np.where(lo < 0.08, lo - 6.25 * lo * lo, 0.04)
    peak = c.max(-1, keepdims=True)
    top = 1 - 0.0576 / np.maximum(peak - 0.52, 1e-4)
    squeezed = c * top / np.maximum(peak, 1e-6)
    g = 1 - 1 / (0.15 * (peak - top) + 1)

    return np.where(peak < 0.76, c, squeezed * (1 - g) + top * g)


def shoulder(x):
    return np.where(x <= 1, x, 1 + np.log2(np.maximum(x, 1)) * 0.25)


def resize(a, w, h):
    channels = [Image.fromarray(a[..., c]).resize((w, h), Image.LANCZOS) for c in range(3)]

    return np.stack([np.asarray(c, np.float32) for c in channels], -1)


def lattice(seed):
    return np.random.default_rng(seed).random((256, 256)).astype(np.float32)


def vnoise(table, x, y):
    xi = np.floor(x).astype(np.int64)
    yi = np.floor(y).astype(np.int64)
    fx = x - xi
    fy = y - yi
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = table[xi & 255, yi & 255]
    b = table[(xi + 1) & 255, yi & 255]
    c = table[xi & 255, (yi + 1) & 255]
    d = table[(xi + 1) & 255, (yi + 1) & 255]

    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def massif(tables, x, y):
    wx = x + 1.6 * (vnoise(tables[0], x * 0.06, y * 0.06) - 0.5) * 16
    wy = y + 1.6 * (vnoise(tables[1], x * 0.06 + 7, y * 0.06) - 0.5) * 16
    total = np.zeros_like(x)
    amp = 1.0
    weight = np.ones_like(x)
    freq = 0.05

    for k in range(5):
        n = 1 - np.abs(2 * vnoise(tables[2 + k], wx * freq, wy * freq) - 1)
        n = n * n * weight
        weight = np.clip(n * 1.6, 0, 1)
        total += n * amp
        amp *= 0.5
        freq *= 2.1

    return total


def peaks(mapped, sun_u, seed):
    h, w, _ = mapped.shape
    tables = [lattice(seed * 31 + k) for k in range(10)]
    px = h / (REACH * 180)
    haze_row = int(round((90 - 1.5) / (REACH * 180) * h))
    haze = mapped[haze_row - 2 : haze_row + 3].mean(0)
    haze = np.stack([np.convolve(np.concatenate([haze[-64:, c], haze[:, c], haze[:64, c]]), np.ones(129) / 129, "valid") for c in range(3)], -1)
    wide = w * 2
    phi = ((np.arange(wide) + 0.5) / wide - 0.5) * 2 * np.pi
    sun_phi = (sun_u - 0.5) * 2 * np.pi
    sun = np.array([np.cos(sun_phi) * np.cos(0.49), np.sin(0.49), np.sin(sun_phi) * np.cos(0.49)], np.float32)
    dist = np.geomspace(3.5, 90, 2000).astype(np.float32)
    X = np.cos(phi)[:, None] * dist[None, :]
    Z = np.sin(phi)[:, None] * dist[None, :]
    rise = np.clip((dist - 9) / 16, 0, 1) ** 1.7

    def height(x, z):
        m = massif(tables, x, z)
        fine = 1 - np.abs(2 * vnoise(tables[7], x * 1.9, z * 1.9) - 1)

        return (m * m * 2.1 + fine * fine * 0.22 * np.clip(m, 0, 1)) * rise[None, :] - 0.12

    H = height(X, Z)
    e = 0.02
    hx = (height(X + e, Z) - H) / e
    hz = (height(X, Z + e) - H) / e
    n = np.stack([-hx, np.ones_like(H), -hz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    ndl = np.clip(n @ sun, 0, 1)
    slope = n[..., 1]
    angle = np.degrees(np.arctan2(H, dist[None, :]))
    reach = np.maximum.accumulate(angle, 1)
    snow_line = 0.55 + 0.35 * (vnoise(tables[9], X * 0.7, Z * 0.7) - 0.5)
    snow = np.clip((slope - 0.64 - 0.14 * (vnoise(tables[8], X * 3.1, Z * 3.1) - 0.5)) * 9, 0, 1) * np.clip((H - snow_line * 0.45) * 5, 0, 1)
    light = (0.2 + 1.1 * ndl ** 0.8)[..., None]
    rock = np.array([0.21, 0.2, 0.195], np.float32)
    ice = np.array([0.86, 0.88, 0.91], np.float32)
    strata = 0.65 + 0.7 * vnoise(tables[6], X * 4.3 + H * 9, Z * 4.3)
    col = (rock * strata[..., None] + (ice - rock * strata[..., None]) * snow[..., None]) * light
    elev = 90 - (np.arange(h) + 0.5) / h * REACH * 180
    rows = np.where((elev > 0.5) & (elev < 30))[0]
    band = np.repeat(mapped[rows], 2, axis=1)
    hz = np.repeat(haze, 2, axis=0)

    for c in range(wide):
        m = reach[c]
        er = elev[rows]
        idx = np.searchsorted(m, er)
        seen = idx < m.size
        k = np.minimum(idx, m.size - 1)
        fog = 1 - np.exp(-dist[k] / 75)
        fog = np.clip(fog * 0.9 + 0.04, 0, 0.85)[:, None]
        pix = col[c, k] * (1 - fog) + hz[c] * fog
        cover = np.clip((m[-1] - er) * px, 0, 1)[:, None] * seen[:, None]
        band[:, c] = band[:, c] * (1 - cover) + pix * cover

    out = mapped.copy()
    out[rows] = band.reshape(rows.size, w, 2, 3).mean(2)

    return out


def bake(name, source, key, write=True):
    hdr = read_hdr(source)
    h, w, _ = hdr.shape
    lum = hdr @ LUMA
    upper = lum[: h // 2]
    sy, sx = np.unravel_index(np.argmax(upper), upper.shape)
    sun_u = (sx + 0.5) / w
    sun_elev = np.pi / 2 - (sy + 0.5) / h * np.pi
    disk = upper > upper.max() * 0.3
    sun = hdr[: h // 2][disk].sum(0)
    sun_tint = np.clip(1 + (sun / sun.mean() - 1) * 0.5, 0.92, 1.08)
    rows = np.arange(h // 2)
    zenith_angle = (rows + 0.5) / h * 180
    sky_rows = upper[zenith_angle < 85]
    exposure = key / max(float(np.median(sky_rows)), 1e-5)
    crop = np.minimum(hdr[: int(round(h * REACH))], 64 / exposure)
    width = WIDE.get(name, WIDTH)
    strip = resize(np.ascontiguousarray(crop), width, HEIGHT)
    mapped = neutral(strip * exposure)
    clear = mapped

    if name in PEAKS:
        mapped = peaks(mapped, sun_u, PEAKS[name])

    if write and name in skyline.PAINT:
        mapped = skyline.paint(name, clear, sun_u, SUN_ELEVATION.get(name, sun_elev))

    size = 0

    if write:
        rgb = np.clip(mapped ** (1 / 2.2) * 255 + 0.5, 0, 255).astype(np.uint8)
        image = Image.fromarray(rgb)
        image.save(OUT / f"{name}.jpg", quality=92, subsampling=0)
        chain = []
        level = image

        while level.size[0] >= 4 and level.size[1] >= 4:
            chain.append(etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), level.size[0], level.size[1]))
            level = level.resize((level.size[0] // 2, level.size[1] // 2), Image.BOX)

        blob = bytearray(b"DFE2") + struct.pack("<HHBB", width, HEIGHT, len(chain), 0)

        for c in chain:
            blob += struct.pack("<I", len(c)) + c

        (OUT / f"{name}.etc").write_bytes(blob)
        size = len(blob)

    lin = np.clip(clear, 0, 1)
    row = lambda deg: int(round(deg / (REACH * 180) * HEIGHT))
    band = lin[row(86.5) : row(89.0)]
    ring = band.reshape(band.shape[0], RING, width // RING, 3).mean((0, 2))
    top = lin[: row(20)].reshape(-1, 3).mean(0)
    print(f"{name}: {source.name} sun u {sun_u:.4f} elevation {np.degrees(sun_elev):.1f} tint {np.round(sun_tint, 3).tolist()} exposure {exposure:.4f} size {size}")

    return dict(name=name, sun_u=sun_u, sun_elev=sun_elev, tint=sun_tint, ring=ring, zenith=top)


def vec(v):
    return ".{ " + ", ".join(f"{float(x):.4f}" for x in v) + " }"


def table(entries):
    lines = [
        "pub const Sky = struct {",
        "    name: []const u8,",
        "    sun_u: f32,",
        "    sun_elevation: f32,",
        "    sun_tint: [3]f32,",
        "    zenith: [3]f32,",
        f"    horizon: [{RING}][3]f32,",
        "};",
        "",
    ]

    for e in entries:
        lines.append(f"pub const {e['name']}: Sky = .{{")
        lines.append(f"    .name = \"{e['name']}\",")
        lines.append(f"    .sun_u = {e['sun_u']:.4f},")
        lines.append(f"    .sun_elevation = {e['sun_elev']:.4f},")
        lines.append(f"    .sun_tint = {vec(e['tint'])},")
        lines.append(f"    .zenith = {vec(e['zenith'])},")
        lines.append("    .horizon = .{")

        for c in e["ring"]:
            lines.append(f"        {vec(c)},")

        lines.append("    },")
        lines.append("};")
        lines.append("")

    lines.append("pub fn forMap(tag: []const u8) ?*const Sky {")
    lines.append("    const base = if (std.mem.endsWith(u8, tag, \"_race\")) tag[0 .. tag.len - 5] else tag;")
    lines.append("")

    for e in entries:
        for m in e["maps"]:
            if m.endswith("_race"):
                lines.append(f"    if (std.mem.eql(u8, tag, \"{m}\")) return &{e['name']};")

    for e in entries:
        for m in e["maps"]:
            if not m.endswith("_race"):
                lines.append(f"    if (std.mem.eql(u8, base, \"{m}\")) return &{e['name']};")

    lines.append("")
    lines.append("    return null;")
    lines.append("}")

    TABLE.write_text("const std = @import(\"std\");\n\n" + "\n".join(lines) + "\n")


def main(src, only):
    entries = []

    for name, hdri, key, maps in SKIES:
        e = bake(name, Path(src) / f"{hdri}.hdr", key, not only or name in only)
        e["maps"] = maps
        entries.append(e)

    table(entries)


if __name__ == "__main__":
    main(sys.argv[1], set(sys.argv[2:]))
