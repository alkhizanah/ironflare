import argparse
import copy
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "blender", "carlab"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import hall
import studioenv

W, H = 1024, 512
LEVELS = 8
OUT = os.path.join(HERE, "..", "src", "client", "assets", "cars")
PARAMS = os.path.join(HERE, "blender", "carlab", "studio.json")
ENV_DIR = os.path.join(OUT, "env")


def directions(w, h, sub=1):
    u = (np.arange(w * sub) + 0.5) / (w * sub)
    v = (np.arange(h * sub) + 0.5) / (h * sub)
    az = (u - 0.5) * 2 * np.pi
    el = (0.5 - v) * np.pi
    az, el = np.meshgrid(az, el)

    return np.cos(el) * np.cos(az), np.sin(el), np.cos(el) * np.sin(az), el


def read_hdr(path):
    with open(path, "rb") as f:
        data = f.read()

    end = data.index(b"\n\n") + 2
    line_end = data.index(b"\n", end)
    parts = data[end:line_end].split()
    h, w = int(parts[1]), int(parts[3])
    pos = line_end + 1
    out = np.zeros((h, w, 4), np.uint8)

    if not (data[pos] == 2 and data[pos + 1] == 2 and (data[pos + 2] << 8 | data[pos + 3]) == w):
        out[:] = np.frombuffer(data, np.uint8, h * w * 4, pos).reshape(h, w, 4)
        h = 0

    for row in range(h):
        if data[pos] != 2 or data[pos + 1] != 2 or (data[pos + 2] << 8 | data[pos + 3]) != w:
            raise SystemExit("unsupported hdr encoding")

        pos += 4

        for ch in range(4):
            x = 0

            while x < w:
                n = data[pos]
                pos += 1

                if n > 128:
                    n -= 128
                    out[row, x:x + n, ch] = data[pos]
                    pos += 1
                else:
                    out[row, x:x + n, ch] = np.frombuffer(data, np.uint8, n, pos)
                    pos += n

                x += n

    e = out[..., 3].astype(np.float64)
    scale = np.where(e > 0, np.ldexp(1.0, (e - 136).astype(int)), 0.0)

    return out[..., :3].astype(np.float64) * scale[..., None]


class Hdri:
    def __init__(self, path, gain, rot):
        self.img = read_hdr(path) * gain
        self.rot = np.radians(rot)

    def luminance(self):
        return self.img @ np.array([0.2126, 0.7152, 0.0722])

    def align(self, az_deg):
        lum = self.luminance()
        h, w = lum.shape
        kh, kw = h // 16, w // 32
        small = lum[: kh * 16, : kw * 32].reshape(16, kh, 32, kw).mean(axis=(1, 3))
        row = np.arange(16)
        el = (0.5 - (row + 0.5) / 16) * np.pi
        small = small * np.cos(el)[:, None]
        col = np.unravel_index(np.argmax(small), small.shape)[1]
        found = ((col + 0.5) / 32 - 0.5) * 2 * np.pi
        a = np.radians(az_deg)
        want = np.arctan2(np.cos(a), np.sin(a))
        self.rot = want - found

    def sample(self, x, y, z):
        h, w, _ = self.img.shape
        az = np.arctan2(z, x) - self.rot
        u = (az / (2 * np.pi) + 0.5) % 1.0 * w - 0.5
        v = (0.5 - np.arcsin(np.clip(y, -1, 1)) / np.pi) * h - 0.5
        x0 = np.floor(u).astype(int)
        y0 = np.floor(v).astype(int)
        fx = (u - x0)[..., None]
        fy = (v - y0)[..., None]
        xa, xb = x0 % w, (x0 + 1) % w
        ya, yb = np.clip(y0, 0, h - 1), np.clip(y0 + 1, 0, h - 1)
        top = self.img[ya, xa] * (1 - fx) + self.img[ya, xb] * fx
        bot = self.img[yb, xa] * (1 - fx) + self.img[yb, xb] * fx

        return top * (1 - fy) + bot * fy


ROOM = (-0.757, 13.219, 0.717, 31.713, 28.305, 28.591)
ROOM_LIGHT = (0.418, 16.199, 0.300, 5.0, 28.0)
OCCLUDERS = [
    (-10.906, 2.009, 1.846, -0.195, 2.328, 7.905, 4.651),
    (-5.607, -0.754, -0.758, 0.994, 1.970, 1.534, 3.955),
    (6.167, 0.857, 7.803, 0.561, 3.927, 6.285, 3.687),
    (-2.017, 0.018, 6.124, 0.333, 2.002, 4.566, 2.064),
    (2.291, -0.756, -2.621, -0.286, 1.546, 1.552, 1.496),
    (-2.193, -0.369, -5.547, 0.516, 3.875, 3.487, 2.986),
]
EMITTERS = [
    (-16.116, 14.37, 8.208, 0.1, 2.428, 2.739, 50.0),
    (-16.109, 18.021, -8.207, 0.1, 2.425, 2.751, 50.0),
    (14.904, 12.198, -1.832, 0.15, 4.265, 6.331, 17.0),
    (-0.462, 8.89, 14.520, 4.38, 5.441, 0.088, 43.0),
    (3.235, 11.486, -12.541, 2.5, 2.0, 0.1, 20.0),
    (0.0, 20.0, 0.0, 1.0, 0.1, 1.0, 100.0),
]


class Room:
    def __init__(self, gain, rot, occluder_grey=0.04):
        self.gain = gain
        self.rot = np.radians(rot)
        self.grey = occluder_grey

    @staticmethod
    def slab(d, centre, half, rot_y):
        c, s = np.cos(rot_y), np.sin(rot_y)
        o = -np.array(centre)
        ol = np.array([c * o[0] - s * o[2], o[1], s * o[0] + c * o[2]])
        dl = np.stack([c * d[:, 0] - s * d[:, 2], d[:, 1], s * d[:, 0] + c * d[:, 2]], 1)
        safe = np.where(np.abs(dl) < 1e-12, 1e-12, dl)
        t0 = (-np.array(half) - ol) / safe
        t1 = (np.array(half) - ol) / safe
        tn = np.minimum(t0, t1).max(1)
        tf = np.maximum(t0, t1).min(1)

        return tn, tf

    def trace(self, d):
        n = len(d)
        best = np.full(n, np.inf)
        out = np.zeros((n, 3))
        rx, rz = np.cos(self.rot), np.sin(self.rot)
        d = np.stack([rx * d[:, 0] + rz * d[:, 2], d[:, 1], -rz * d[:, 0] + rx * d[:, 2]], 1)
        rc = ROOM[:3]
        half = np.array(ROOM[3:]) / 2
        tn, tf = self.slab(d, rc, half, 0.0)
        hit = tf
        p = d * hit[:, None]
        nrm = np.zeros_like(p)
        local = p - np.array(rc)
        axis = np.argmax(np.abs(local) / half, 1)
        nrm[np.arange(n), axis] = -np.sign(local[np.arange(n), axis])
        lp = np.array(ROOM_LIGHT[:3])
        to = lp - p
        dist = np.linalg.norm(to, axis=1)
        cos = np.clip((to * nrm).sum(1) / dist, 0, None)
        fall = np.clip(1 - (dist / ROOM_LIGHT[4]) ** 4, 0, 1) ** 2 / np.maximum(dist * dist, 0.01)
        wall = ROOM_LIGHT[3] * cos * fall / np.pi
        out[:] = wall[:, None]
        best[:] = hit

        for x, y, z, ry, sx, sy, sz in OCCLUDERS:
            tn, tf = self.slab(d, (x, y, z), (sx / 2, sy / 2, sz / 2), ry)
            ok = (tf > np.maximum(tn, 0)) & (tn > 0) & (tn < best)
            out[ok] = self.grey
            best[ok] = tn[ok]

        for x, y, z, sx, sy, sz, k in EMITTERS:
            tn, tf = self.slab(d, (x, y, z), (sx / 2, sy / 2, sz / 2), 0.0)
            ok = (tf > np.maximum(tn, 0)) & (tn > 0) & (tn < best)
            out[ok] = k
            best[ok] = tn[ok]

        return out * self.gain

    def sample(self, x, y, z):
        shape = x.shape
        d = np.stack([x.reshape(-1), y.reshape(-1), z.reshape(-1)], 1)
        out = np.zeros((len(d), 3))

        for i in range(0, len(d), 262144):
            out[i:i + 262144] = self.trace(d[i:i + 262144])

        return out.reshape(shape + (3,))


class Babylon:
    def __init__(self, path, gain, rot):
        import io

        data = open(path, "rb").read()
        end = data.index(b"\0")
        info = json.loads(data[8:end])
        base = end + 1
        faces = []

        for m in info["specular"]["mipmaps"][:6]:
            im = np.asarray(Image.open(io.BytesIO(data[base + m["position"]: base + m["position"] + m["length"]])).convert("RGBA"), np.float64) / 255
            rgb = np.where(im[..., :3] <= 0.04045, im[..., :3] / 12.92, ((im[..., :3] + 0.055) / 1.055) ** 2.4)
            faces.append(rgb / np.maximum(im[..., 3:4], 1e-4))

        self.faces = np.stack(faces)
        self.size = self.faces.shape[1]
        self.gain = gain
        self.rot = np.radians(rot)

    def sample(self, x, y, z):
        c, s = np.cos(self.rot), np.sin(self.rot)
        rx = c * x + s * z
        rz = -s * x + c * z
        ry = y
        ax, ay, az = np.abs(rx), np.abs(ry), np.abs(rz)
        face = np.zeros(x.shape, int)
        sc = np.zeros(x.shape)
        tc = np.zeros(x.shape)
        ma = np.ones(x.shape)
        mx = (ax >= ay) & (ax >= az)
        my = (~mx) & (ay >= az)
        mz = ~(mx | my)

        for mask, pos, neg, a_pos, a_neg, ma_v in (
            (mx, 0, 1, (-rz, -ry), (rz, -ry), ax),
            (my, 2, 3, (rx, rz), (rx, -rz), ay),
            (mz, 4, 5, (rx, -ry), (-rx, -ry), az),
        ):
            ispos = {0: rx, 2: ry, 4: rz}[pos] > 0
            face = np.where(mask, np.where(ispos, pos, neg), face)
            sc = np.where(mask, np.where(ispos, a_pos[0], a_neg[0]), sc)
            tc = np.where(mask, np.where(ispos, a_pos[1], a_neg[1]), tc)
            ma = np.where(mask, ma_v, ma)

        n = self.size
        u = np.clip((sc / ma + 1) / 2 * n - 0.5, 0, n - 1.001)
        v = np.clip((tc / ma + 1) / 2 * n - 0.5, 0, n - 1.001)
        u0 = np.floor(u).astype(int)
        v0 = np.floor(v).astype(int)
        fu = (u - u0)[..., None]
        fv = (v - v0)[..., None]
        f = self.faces
        top = f[face, v0, u0] * (1 - fu) + f[face, v0, u0 + 1] * fu
        bot = f[face, v0 + 1, u0] * (1 - fu) + f[face, v0 + 1, u0 + 1] * fu

        return (top * (1 - fv) + bot * fv) * self.gain


class Painted(Hdri):
    def __init__(self, img):
        self.img = img
        self.rot = 0


def radiance(params, w, h, sub=1):
    x, y, z, _ = directions(w, h, sub)

    if isinstance(params, (Hdri, Room, Babylon)):
        img = params.sample(x, y, z)
    else:
        img = studioenv.radiance(params, x, y, z)

    if sub > 1:
        img = img.reshape(h, sub, w, sub, 3).mean(axis=(1, 3))

    return img


def prefilter(params, w, h, rough):
    sw, sh = 256, 128
    src = radiance(params, sw, sh, 2).reshape(-1, 3)
    x, y, z, el = directions(sw, sh)
    sdir = np.stack([x, y, z], -1).reshape(-1, 3)
    solid = (np.cos(el) * (2 * np.pi / sw) * (np.pi / sh)).reshape(-1)
    ox, oy, oz, _ = directions(w, h)
    odir = np.stack([ox, oy, oz], -1).reshape(-1, 3)
    a2 = max(rough * rough, 1e-4) ** 2
    out = np.zeros((len(odir), 3))

    for i in range(0, len(odir), 256):
        c = np.clip(odir[i:i + 256] @ sdir.T, -1.0, 1.0)
        nh2 = (1 + c) / 2
        d = a2 / (np.pi * (nh2 * (a2 - 1) + 1) ** 2)
        wgt = d * np.maximum(c, 0.0) * solid
        out[i:i + 256] = (wgt @ src) / np.maximum(wgt.sum(1, keepdims=True), 1e-12)

    return out.reshape(h, w, 3)


def chain(params):
    levels = []

    for k in range(LEVELS):
        w, h = W >> k, H >> k
        rough = (k / (LEVELS - 1)) ** 2

        if k < 3:
            img = radiance(params, w, h, 4 if k == 0 else 2)
        else:
            img = prefilter(params, w, h, rough)

        levels.append(img)

    return levels


def irradiance_sh(params):
    w, h = 256, 128
    lin = radiance(params, w, h, 2)
    x, y, z, el = directions(w, h)
    solid = np.cos(el) * (2 * np.pi / w) * (np.pi / h)
    basis = [np.full_like(x, 0.282095), 0.488603 * y, 0.488603 * z, 0.488603 * x, 1.092548 * x * y, 1.092548 * y * z, 0.315392 * (3 * z * z - 1), 1.092548 * x * z, 0.546274 * (x * x - y * y)]
    norm = [0.282095, 0.488603, 0.488603, 0.488603, 1.092548, 1.092548, 0.315392, 1.092548, 0.546274]
    band = [np.pi] + [2 * np.pi / 3] * 3 + [np.pi / 4] * 5
    out = []

    for b, k, a in zip(basis, norm, band):
        coeff = (lin * (b * solid)[..., None]).sum(axis=(0, 1))
        out.append(coeff * a * k / np.pi)

    return out


def encode(lin, rng):
    return (np.sqrt(np.clip(lin / rng, 0, 1)) * 255 + 0.5).astype(np.uint8)


def write_set(params, name, folder, cap=None):
    os.makedirs(folder, exist_ok=True)
    levels = chain(params)
    rng = float(max(1.0, np.percentile(levels[0], 99.95) * 1.02))

    if cap:
        rng = min(rng, cap)

    coeffs = irradiance_sh(params)
    write_levels(levels, rng, name, folder)
    return coeffs, rng


def write_levels(levels, rng, name, folder):
    enc = [encode(l, rng) for l in levels]
    Image.fromarray(enc[0], "RGB").save(os.path.join(folder, name + ".png"))

    flat = np.concatenate([np.concatenate([e, np.full(e.shape[:2] + (1,), 255, np.uint8)], 2).reshape(-1) for e in enc])
    rows = -(-len(flat) // (W * 4))
    pad = np.zeros(rows * W * 4, np.uint8)
    pad[:len(flat)] = flat
    Image.fromarray(pad.reshape(rows, W, 4), "RGBA").save(os.path.join(folder, name + ".mip.png"))

    try:
        import etcpak

        out = bytearray(b"DFE2")
        out += struct.pack("<HHBB", W, H, len(enc), 0)

        for e in enc:
            data = etcpak.compress_etc2_rgb(Image.fromarray(e, "RGB").convert("RGBA").tobytes(), e.shape[1], e.shape[0])
            out += struct.pack("<I", len(data)) + data

        open(os.path.join(folder, name + ".etc"), "wb").write(out)
    except ImportError:
        print("etcpak missing, .etc not written")


HALL_GAIN = 1.0


def fleet_studio():
    x, y, z, _ = directions(2048, 1024)
    room = Painted(hall.radiance(x, y, z, HALL_GAIN))
    grey = room.img @ np.array([0.2126, 0.7152, 0.0722])
    room.img = grey[..., None] + 0.33 * (room.img - grey[..., None])
    room.img = room.img / (1 + room.img / 17) + 0.035

    x, y, z, elevation = directions(W, H)
    azimuth = np.arctan2(z, x) - np.radians(100)

    def panel(az, el, width, height):
        horizontal = np.angle(np.exp(1j * (azimuth - np.radians(az))))
        vertical = elevation - np.radians(el)
        return np.exp(-0.5 * ((horizontal / np.radians(width)) ** 4 + (vertical / np.radians(height)) ** 4))

    # A dark floor and broad studio panels shape chrome without the room's fluorescent strips.
    white = 0.036 + 0.25 * np.maximum(y, 0) + 4.9 * panel(28, 54, 70, 28)
    white += 1.3 * panel(-128, 22, 40, 19) + 0.8 * panel(132, 8, 21, 12)
    studio = copy.copy(room)
    studio.img = np.repeat(white[..., None], 3, axis=2)

    levels = []
    for k in range(LEVELS):
        w, h = W >> k, (H // 2) >> k
        bands = []
        for environment in (room, studio):
            rough = (min(k, 5) / 5) ** 2
            pixels = radiance(environment, w, h, 2) if k < 2 else prefilter(environment, w, h, rough)
            # The shader samples the central seven eighths of each band. At the
            # coarsest sampled level this leaves half a texel at either pole.
            rows = np.clip(((np.arange(h) + 0.5) / h - 1 / 16) * (8 / 7) * h - 0.5, 0, h - 1)
            lo = rows.astype(int)
            fraction = (rows - lo)[:, None, None]
            bands.append(pixels[lo] * (1 - fraction) + pixels[np.minimum(lo + 1, h - 1)] * fraction)
        levels.append(np.concatenate(bands))
    write_levels(levels, 16, "studio", OUT)
    coeffs = irradiance_sh(room)
    values = ", ".join(f"{v:.5f}" for c in coeffs for v in c)
    with open(os.path.join(HERE, "..", "src", "client", "carstudio.zig"), "w") as f:
        f.write(f"pub const atlas = true;\npub const sh = [27]f32{{ {values} }};\npub const range: f32 = 16.0000;\npub const levels: c_int = {LEVELS};\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fleet", action="store_true", help="bake the two-band gameplay reflection atlas")
    ap.add_argument("--hdri")
    ap.add_argument("--room", action="store_true")
    ap.add_argument("--babylon")
    ap.add_argument("--range", type=float, default=16.0)
    ap.add_argument("--gain", type=float, default=1.0)
    ap.add_argument("--rot", type=float, default=0.0)
    ap.add_argument("--align", action="store_true")
    ap.add_argument("--name")
    ap.add_argument("--as-studio", action="store_true")
    ap.add_argument("--desat", type=float, default=0.0)
    args = ap.parse_args()

    if args.fleet:
        fleet_studio()
        return

    if args.room or args.babylon:
        src = Room(args.gain, args.rot) if args.room else Babylon(args.babylon, args.gain, args.rot)
        name = args.name or ("room" if args.room else "babylon")
        coeffs, rng = write_set(src, name, ENV_DIR, args.range)
        values = " ".join(f"{v:.5f}" for c in coeffs for v in c)

        with open(os.path.join(ENV_DIR, name + ".sh"), "w") as f:
            f.write(f"{rng:.4f} {values}\n")

        print(name, "range", round(rng, 3))

        return

    if not args.hdri:
        params = json.load(open(PARAMS))
        coeffs, rng = write_set(params, "studio", OUT)
        values = ", ".join(f"{v:.5f}" for c in coeffs for v in c)

        with open(os.path.join(HERE, "..", "src", "client", "carstudio.zig"), "w") as f:
            f.write(f"pub const sh = [27]f32{{ {values} }};\npub const range: f32 = {rng:.4f};\npub const levels: c_int = {LEVELS};\n")

        print("studio", W, H, LEVELS, "range", round(rng, 3))

        return

    src = Hdri(args.hdri, args.gain, args.rot)

    if args.desat:
        grey = src.img @ np.array([0.2126, 0.7152, 0.0722])
        src.img = grey[..., None] + (src.img - grey[..., None]) * (1 - args.desat)

    if args.align:
        src.align(json.load(open(PARAMS)).get("key_az", 200.0))

    if args.as_studio:
        coeffs, rng = write_set(src, "studio", OUT, args.range)
        values = ", ".join(f"{v:.5f}" for c in coeffs for v in c)

        with open(os.path.join(HERE, "..", "src", "client", "carstudio.zig"), "w") as f:
            f.write(f"pub const sh = [27]f32{{ {values} }};\npub const range: f32 = {rng:.4f};\npub const levels: c_int = {LEVELS};\n")

        print("studio", W, H, LEVELS, "range", round(rng, 3))

        return

    name = args.name or os.path.splitext(os.path.basename(args.hdri))[0]
    coeffs, rng = write_set(src, name, ENV_DIR, args.range)
    values = " ".join(f"{v:.5f}" for c in coeffs for v in c)

    with open(os.path.join(ENV_DIR, name + ".sh"), "w") as f:
        f.write(f"{rng:.4f} {values}\n")

    print(name, W, H, LEVELS, "range", round(rng, 3), "rot", round(np.degrees(src.rot), 1))


if __name__ == "__main__":
    main()
