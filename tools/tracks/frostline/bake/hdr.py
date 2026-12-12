import numpy as np


def read(path):
    data = open(path, "rb").read()
    pos = 0

    while True:
        end = data.index(b"\n", pos)
        line = data[pos:end]
        pos = end + 1

        if line.startswith(b"-Y") or line.startswith(b"+Y"):
            parts = line.split()
            h, w = int(parts[1]), int(parts[3])
            break

    buf = np.frombuffer(data, np.uint8, offset=pos)
    out = np.zeros((h, w, 4), np.uint8)
    p = 0

    for y in range(h):
        p += 4

        for c in range(4):
            x = 0
            row = out[y, :, c]

            while x < w:
                n = int(buf[p])
                p += 1

                if n > 128:
                    n -= 128
                    row[x : x + n] = buf[p]
                    p += 1
                else:
                    row[x : x + n] = buf[p : p + n]
                    p += n

                x += n

    e = out[..., 3].astype(np.int32)
    scale = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0)

    return out[..., :3].astype(np.float32) * scale[..., None]


def tone(rgb, exposure=1.0):
    x = rgb * exposure
    x = x / (1 + x) * 1.25

    return np.clip(x, 0, 1) ** (1 / 2.2)


def write(path, rgb):
    h, w, _ = rgb.shape
    m = rgb.max(-1)
    e = np.ceil(np.log2(np.maximum(m, 1e-32))).astype(np.int32)
    e = np.where(m < 1e-32, -128, e)
    mant = np.where(m[..., None] < 1e-32, 0, rgb / np.ldexp(1.0, e)[..., None] * 256)
    mant = np.clip(mant, 0, 255).astype(np.uint8)
    out = np.dstack([mant, np.clip(e + 128, 0, 255).astype(np.uint8)])

    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n")
        f.write(f"-Y {h} +X {w}\n".encode())
        f.write(out.tobytes())
