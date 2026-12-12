import math
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

WORK = os.path.expanduser(os.environ.get("OUT", "~/.cache/df-patches/hands/work"))
DEST = os.path.expanduser(os.environ.get("DEST", "~/projects/ironflare/src/client/assets/characters"))
LOOKS = ["swat"]
FINGERS = ("index", "middle", "ring", "pinky", "thumb")
GLOVE = ("palm", "index", "middle", "ring", "pinky", "thumb", "cuff")


def load(name):
    return np.asarray(Image.open(f"{WORK}/{name}").convert("RGB"), np.float32) / 255.0


class Canvas:
    def __init__(self, img, rects):
        self.img = img
        self.h, self.w = img.shape[:2]
        self.rects = rects

    def box(self, part):
        x, y, w, h = self.rects[part]
        x0 = int(round(x * self.w))
        x1 = int(round((x + w) * self.w))
        y0 = int(round((1 - y - h) * self.h))
        y1 = int(round((1 - y) * self.h))

        return x0, y0, x1, y1

    def grid(self, part):
        x0, y0, x1, y1 = self.box(part)
        ys, xs = np.mgrid[y0:y1, x0:x1]
        u = (xs - x0 + 0.5) / max(1, x1 - x0)
        v = 1 - (ys - y0 + 0.5) / max(1, y1 - y0)

        return (slice(y0, y1), slice(x0, x1)), u, v, (x1 - x0, y1 - y0)

    def mul(self, part, k):
        sl, _, _, _ = self.grid(part)
        self.img[sl] *= k[..., None] if np.ndim(k) == 2 else k


def band(d, width):
    return np.clip(1 - np.abs(d) / width, 0, 1)


def seam(c, part, u, v, at_u=None, at_v=None, vr=(0.0, 1.0), ur=(0.0, 1.0), groove=0.55, stitch=1.45, side=1):
    sl, uu, vv, (pw, ph) = c.grid(part)
    k = np.ones(uu.shape, np.float32)

    if at_u is not None:
        du = (uu - at_u + 0.5) % 1.0 - 0.5
        inside = (vv >= vr[0]) & (vv <= vr[1])
        g = band(du * pw, 1.3) * inside
        k *= 1 - (1 - groove) * g
        off = du * pw - side * 3.2
        dash = ((vv * ph) % 7.0) < 4.0
        st = band(off, 0.9) * dash * inside
        k *= 1 + (stitch - 1) * st

    if at_v is not None:
        dv = (vv - at_v) * ph
        inside = (uu >= ur[0]) & (uu <= ur[1])
        g = band(dv, 1.3) * inside
        k *= 1 - (1 - groove) * g
        off = dv - side * 3.2
        dash = ((uu * pw) % 7.0) < 4.0
        st = band(off, 0.9) * dash * inside
        k *= 1 + (stitch - 1) * st

    c.img[sl] *= k[..., None]


def rounded_rect(u, v, u0, u1, v0, v1, r):
    cu = np.clip(u, u0 + r, u1 - r)
    cv = np.clip(v, v0 + r, v1 - r)

    return np.hypot(u - cu, v - cv) - r


def outline(c, part, d, scale, groove=0.6, stitch=1.4):
    sl, _, _, _ = c.grid(part)
    g = band(d * scale, 1.2)
    st = band(d * scale + 3.0, 0.8)
    k = (1 - (1 - groove) * g) * (1 + (stitch - 1) * st)
    c.img[sl] *= k[..., None]


def wrap_u(u, centre):
    return (u - centre + 0.5) % 1.0 - 0.5


def grip_dots(c, part, mask):
    sl, u, v, (pw, ph) = c.grid(part)
    gx = (u * pw) % 5.0 - 2.5
    gy = (v * ph + np.floor(u * pw / 5.0) * 2.5) % 5.0 - 2.5
    dot = band(np.hypot(gx, gy), 1.4)
    k = 1 - 0.22 * dot * mask
    c.img[sl] *= k[..., None]


def noise(shape, seed, blur):
    rng = np.random.default_rng(seed)
    n = rng.random(shape).astype(np.float32)
    im = Image.fromarray((n * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))

    return np.asarray(im, np.float32) / 255.0


def glove_detail(c):
    for f in FINGERS:
        sl, u, v, (pw, ph) = c.grid(f)
        tip = 0.8 if f != "thumb" else 0.76
        back = np.abs(wrap_u(u, 0.0))
        pad = rounded_rect(wrap_u(u, 0.0), v, -0.13, 0.13, 0.14, 0.4, 0.05)
        lift = np.clip(-pad * pw, 0, 1)
        c.img[sl] *= (1 + 0.16 * lift)[..., None]
        outline(c, f, pad, pw)
        tipmask = np.clip((v - tip) * ph / 3.0, 0, 1) * (np.abs(wrap_u(u, 0.5)) < 0.3)
        c.img[sl] *= (1 + 0.1 * tipmask)[..., None]
        seam(c, f, u, v, at_u=0.25, vr=(0.1, 0.97))
        seam(c, f, u, v, at_u=0.75, vr=(0.1, 0.97), side=-1)
        seam(c, f, u, v, at_v=tip, ur=(0.27, 0.73))
        palm_side = (np.abs(wrap_u(u, 0.5)) < 0.22).astype(np.float32)
        grip_dots(c, f, palm_side * (v > 0.12))
        crease = sum(band((v - jv) * ph, 1.6) for jv in (0.45, 0.68)) * (back < 0.2)
        c.img[sl] *= (1 - 0.25 * crease)[..., None]
        _ = back

    sl, u, v, (pw, ph) = c.grid("palm")
    seam(c, "palm", u, v, at_u=0.25, vr=(0.0, 0.92))
    seam(c, "palm", u, v, at_u=0.75, vr=(0.0, 0.92), side=-1)
    patch = rounded_rect(wrap_u(u, 0.5), v, -0.18, 0.18, 0.12, 0.86, 0.06)
    outline(c, "palm", patch, pw * 0.55)
    grip_dots(c, "palm", (patch < 0).astype(np.float32))
    vent = rounded_rect(wrap_u(u, 0.0), v, -0.11, 0.11, 0.2, 0.55, 0.05)
    outline(c, "palm", vent, pw * 0.55, 0.7, 1.3)

    sl, u, v, (pw, ph) = c.grid("cuff")
    seam(c, "cuff", u, v, at_v=0.88)
    seam(c, "cuff", u, v, at_v=0.12, side=-1)
    seam(c, "cuff", u, v, at_u=0.5, vr=(0.12, 1.0))

    sl, u, v, (pw, ph) = c.grid("strap")
    hook = noise(u.shape, 3, 0.6)
    c.img[sl] *= (0.92 + 0.16 * hook)[..., None]
    seam(c, "strap", u, v, at_v=0.18, groove=0.7, stitch=1.5)
    seam(c, "strap", u, v, at_v=0.82, groove=0.7, stitch=1.5, side=-1)

    sl, u, v, (pw, ph) = c.grid("tab")
    edge = rounded_rect(u, v, 0.08, 0.92, 0.1, 0.9, 0.05)
    outline(c, "tab", edge, min(pw, ph), 0.75, 1.45)

    sl, u, v, (pw, ph) = c.grid("pad")
    grooves = sum(band((v - g) * ph, 1.4) for g in (0.27, 0.5, 0.73))
    top = np.abs(wrap_u(u, 0.0)) < 0.3
    c.img[sl] *= (1 - 0.45 * grooves * top)[..., None]
    c.img[sl] *= (1 + 0.12 * top)[..., None]


def sleeve_detail(c):
    sl, u, v, (pw, ph) = c.grid("sleeve")
    seam(c, "sleeve", u, v, at_v=0.047, groove=0.6, stitch=1.25)
    seam(c, "sleeve", u, v, at_v=0.038, groove=0.8, stitch=1.2, side=-1)
    seam(c, "sleeve", u, v, at_u=0.0, vr=(0.047, 1.0), groove=0.65, stitch=1.2)
    folds = noise((ph // 6 + 1, pw // 3 + 1), 11, 1.2)
    folds = np.asarray(Image.fromarray((folds * 255).astype(np.uint8)).resize((pw, ph), Image.BILINEAR), np.float32) / 255.0
    folds = 0.5 * (folds + folds[:, ::-1])
    c.img[sl] *= (0.74 + 0.48 * folds)[..., None]

    for k, vf in enumerate((0.1, 0.15, 0.2, 0.26, 0.33, 0.41, 0.52, 0.66)):
        bend = 0.006 * np.sin(u * math.tau + k * 1.7)
        crease = band((v - vf - bend) * ph, 9.0 + k)
        lift = band((v - vf - bend + 0.02) * ph, 10.0)
        c.img[sl] *= (1 - 0.24 * crease + 0.12 * lift)[..., None]
    rim = band((v - 0.03) * ph, 6.0)
    c.img[sl] *= (1 + 0.08 * rim)[..., None]


def compose(look, rects):
    flat = load(f"{look}_flat.png")
    hang = load(f"{look}_hang.png")
    ao = load("ao.png")[..., :1]
    img = flat.copy()
    c = Canvas(img, rects)

    for part in ("sleeve",):
        sl, _, _, _ = c.grid(part)
        img[sl] = hang[sl]

    glove_k = (0.55 + 0.45 * ao) * 1.9
    img *= glove_k
    sl, _, _, _ = c.grid("sleeve")
    img[sl] = img[sl] / np.maximum(glove_k[sl], 1e-3) * (0.62 + 0.38 * ao[sl])
    glove_detail(c)
    sleeve_detail(c)

    return np.clip(img, 0, 1)


def etc(path, im):
    import etcpak

    w, h = im.size
    chain = [im]

    while min(chain[-1].size) > 4:
        cw, ch = chain[-1].size
        chain.append(chain[-1].resize((max(4, cw // 2), max(4, ch // 2)), Image.LANCZOS))

    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        data = etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), level.size[0], level.size[1])
        out += struct.pack("<I", len(data)) + data

    open(path, "wb").write(out)


def main():
    rects = json.load(open(f"{WORK}/rects.json"))
    os.makedirs(DEST, exist_ok=True)

    for look in LOOKS:
        img = compose(look, rects)
        im = Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB")
        im.save(f"{WORK}/vmhands_{look}.png")
        im.save(f"{DEST}/vmhands_{look}.jpg", quality=90)

        if os.environ.get("ETC", "1") == "1":
            etc(f"{DEST}/vmhands_{look}.etc", im)

        print("TEX", look)


if __name__ == "__main__":
    main()
