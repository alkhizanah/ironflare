import json
import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image

TERRAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "client", "assets", "textures", "terrain")


def levels(im):
    out = [im]

    while min(out[-1].size) > 4:
        w, h = out[-1].size
        out.append(out[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

    return out


def write_etc(path, im):
    chain = levels(im.convert("RGBA"))
    w, h = im.size
    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        data = etcpak.compress_etc2_rgb(level.tobytes(), level.size[0], level.size[1])
        out += struct.pack("<I", len(data)) + data

    open(path, "wb").write(out)


def wrap_blur(a, radius):
    f = np.fft.fftfreq(a.shape[0])
    g = np.exp(-2 * (np.pi * radius) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))

    return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)


def build(src, out, seed):
    """Weather a quarry scan with discontinuous, pitched beds in cliff UV space.

    The side projection uses U down the face and V across it. All resampling
    wraps, including the gradient stencil used for the two tangent channels.
    """
    rng = np.random.default_rng(seed)

    def scan(name, channel):
        path = os.path.join(TERRAIN, f"{name}_{channel}.jpg")
        return np.asarray(Image.open(path).convert("RGB"), np.float32) / 255

    base = scan(src, "a")
    n = len(base)
    y, x = np.indices((n, n), np.float32)

    def field(radius):
        values = wrap_blur(rng.standard_normal((n, n)).astype(np.float32), radius)
        return values / values.std()

    # Bend lamination around the large weathered faces. Integer changes of
    # phase across a period avoid both seams and the old full-height joints.
    broad, grit, fissure = field(62), field(12), field(3)
    phase = (5 * x - 2 * y) / n + broad * .19 + grit * .035 + fissure * .009
    split = np.abs(phase - np.rint(phase))
    shelf = np.exp(-np.square(split / .056)) * np.clip(.36 + field(32) * .45, 0, 1)
    u = (y + broad * 24 + grit * 2).round().astype(int) % n
    v = (x + field(44) * 19 + grit * 3).round().astype(int) % n
    weight = np.clip(.42 + field(72) * .25, .04, .84)[..., None]
    mineral = scan("rock_mossy", "a")[u, v]
    albedo = base[u, v] * (1 - weight) + mineral * weight * .83
    packed = scan(src, "n")[u, v] * (1 - weight) + scan("rock_mossy", "n")[u, v] * weight
    relief = wrap_blur(broad * 4 + grit * .45 - shelf * 3.4, 1.5)
    gx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) * .5
    gy = (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) * .5
    # Both scans retain their row and column axes through the warp.
    nx = .5 + (packed[..., 0] - .5) * .88 - gx * .32
    ny = .5 + (packed[..., 1] - .5) * .88 + gy * .32
    cavity = np.clip((wrap_blur(relief, 10) - relief) * .095, 0, .23)
    ao = packed[..., 2] * (1 - cavity)
    shade = .89 + .045 * broad + .027 * grit - .15 * shelf - .4 * cavity
    color = albedo * shade[..., None] * [.96, .994, 1.02]
    out_a = Image.fromarray(np.clip(color * 255 + .5, 0, 255).astype(np.uint8))
    out_n = Image.fromarray(np.clip(np.stack([nx, ny, ao], -1) * 255 + .5, 0, 255).astype(np.uint8))
    out_a.save(os.path.join(TERRAIN, f"{out}_a.jpg"), quality=93)
    out_n.save(os.path.join(TERRAIN, f"{out}_n.jpg"), quality=95)
    write_etc(os.path.join(TERRAIN, f"{out}_a.etc"), out_a)
    write_etc(os.path.join(TERRAIN, f"{out}_n.etc"), out_n)
    small = np.asarray(out_a.resize((64, 64), Image.BOX), dtype=np.float64).reshape(-1, 3) / 255

    return [round(float(v), 4) for v in small.mean(0)]


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "rock_quarry"
    out = sys.argv[2] if len(sys.argv) > 2 else "rock_cliff"
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    mean = build(src, out, seed)
    means_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "terrainpack_means.json")
    means = json.load(open(means_path)) if os.path.exists(means_path) else {}
    means[out] = mean
    json.dump(means, open(means_path, "w"), indent=1, sort_keys=True)
    print(out, mean)


if __name__ == "__main__":
    main()
