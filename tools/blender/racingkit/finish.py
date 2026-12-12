"""Bake the roadside kit's surface exposure and glazing onto exported vertex colours."""

import json
from pathlib import Path
import struct

import numpy as np


def finish(path):
    path = Path(path)
    name = path.name.split(".")[0]
    data = bytearray(path.read_bytes())
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:end])

    def stream(index, dtype, width):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        item = np.dtype(dtype).itemsize
        return np.ndarray(
            (accessor["count"], width),
            dtype,
            buffer=data,
            offset=end + 8 + view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
            strides=(view.get("byteStride", item * width), item),
        )

    for node in doc["nodes"]:
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            a = primitive["attributes"]
            pos = stream(a["POSITION"], "<i2", 3) * np.array(node["scale"])
            x, y, z = pos.T
            normal = stream(a["NORMAL"], "i1", 3) / 127
            colors = stream(a["COLOR_0"], "u1", 4)
            col = colors[:, :3].astype(float)
            code = np.rint(colors[:, 3].astype(float) * 64 / 255).astype(int)
            layer = np.where(code % 2, 32 + code // 2, code // 2)
            high = np.clip(y / max(0.4, y.max()), 0, 1)
            low = np.exp(-np.maximum(y, 0) * 1.35)
            grain = np.sin(x * 1.3 + z * 0.74) * np.cos(z * 0.73 - y * 0.29)
            metal = np.isin(layer, [3, 6, 15, 19, 27])
            wall = np.isin(layer, [4, 5, 11, 13, 16, 17, 22, 23, 28, 30])
            rock = np.isin(layer, [20, 24])
            plant = layer == 32
            # Warm deposits climb from grade, while exposed siding, roofs and
            # painted metal receive cooler sun bleaching.
            for mask, dust, fading in (
                (metal, 0.15, 0.10),
                (wall, 0.25, 0.13),
                (rock, 0.17, 0.04),
                (plant, 0.16, 0.02),
            ):
                pigment = col[mask]
                t = (low[mask] * dust * (0.84 + 0.16 * grain[mask]))[:, None]
                pigment += (np.array([157, 130, 98]) - pigment) * t
                t = (high[mask] * fading * (0.76 + 0.24 * grain[mask]))[:, None]
                pigment += (np.array([192, 185, 160]) - pigment) * t
                col[mask] = pigment
            # Glass reflects a muted sky above a low warm horizon.
            glass = layer == 10
            window = np.clip((high[glass] - 0.3) * 1.7 + normal[glass, 1] * 0.45, 0, 1)[:, None]
            glaze = np.array([54, 67, 66]) + window * np.array([49, 66, 75])
            col[glass] = col[glass] * 0.42 + glaze * 0.58
            if name in {"line", "kerb", "start"}:
                coverage = (0.18 + 0.10 * grain)[:, None]
                col += (np.array([116, 112, 100]) - col) * coverage
            if name in {"mesa", "spire", "butte"}:
                beds = np.sin(y * 3.2 + 0.16 * x + np.sin(0.31 * z)) * 0.065
                col[rock] *= 1 + beds[rock, None]
            if name in {"joshua", "creosote", "saguaro", "weed"}:
                col[plant] *= (0.84 + 0.16 * high[plant, None]) * np.array([0.94, 1.03, 0.93])
            colors[:, :3] = np.clip(np.rint(col), 0, 255)
    path.write_bytes(data)
