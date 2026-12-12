import struct
import zlib

import numpy as np


def paeth_row(raw, prev, bpp):
    out = raw.tolist()
    up = prev.tolist()

    for i in range(len(out)):
        a = out[i - bpp] if i >= bpp else 0
        b = up[i]
        c = up[i - bpp] if i >= bpp else 0
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
        out[i] = (out[i] + pred) & 255

    return np.array(out, np.uint8)


def average_row(raw, prev, bpp):
    out = raw.tolist()
    up = prev.tolist()

    for i in range(len(out)):
        a = out[i - bpp] if i >= bpp else 0
        out[i] = (out[i] + (a + up[i]) // 2) & 255

    return np.array(out, np.uint8)


def sub_row(raw, bpp):
    lanes = raw.reshape(-1, bpp).astype(np.int64)

    return (np.cumsum(lanes, axis=0) & 255).astype(np.uint8).reshape(-1)


def decode(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    off = 8
    idat = b""
    palette = None
    alpha = None

    while off < len(data):
        size, kind = struct.unpack_from(">I4s", data, off)
        body = data[off + 8 : off + 8 + size]

        if kind == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = np.frombuffer(body, np.uint8).reshape(-1, 3)
        elif kind == b"tRNS":
            alpha = np.frombuffer(body, np.uint8)
        elif kind == b"IDAT":
            idat += body

        off += 12 + size

    assert depth == 8 and interlace == 0
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    stride = w * channels
    rows = np.frombuffer(zlib.decompress(idat), np.uint8).reshape(h, stride + 1)
    out = np.zeros((h, stride), np.uint8)
    prev = np.zeros(stride, np.uint8)

    for y in range(h):
        kind, raw = rows[y, 0], rows[y, 1:]

        if kind == 0:
            line = raw.copy()
        elif kind == 1:
            line = sub_row(raw, channels)
        elif kind == 2:
            line = ((raw.astype(np.int32) + prev) & 255).astype(np.uint8)
        elif kind == 3:
            line = average_row(raw, prev, channels)
        else:
            line = paeth_row(raw, prev, channels)

        out[y] = line
        prev = line

    pixels = out.reshape(h, w, channels)

    if color == 3:
        table = np.full((len(palette), 4), 255, np.uint8)
        table[:, :3] = palette

        if alpha is not None:
            table[: len(alpha), 3] = alpha

        return table[pixels[:, :, 0]]

    if color == 0:
        return np.dstack([pixels] * 3 + [np.full((h, w, 1), 255, np.uint8)])

    if color == 4:
        return np.dstack([pixels[:, :, :1]] * 3 + [pixels[:, :, 1:]])

    if color == 2:
        return np.dstack([pixels, np.full((h, w, 1), 255, np.uint8)])

    return pixels
