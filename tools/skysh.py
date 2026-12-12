import glob
import math
import os
import sys

import numpy as np
from PIL import Image

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sky_dir = os.path.join(root, "src/client/assets/sky")
out_path = os.path.join(root, "src/client/skysh.zig")


def project(path):
    img = Image.open(path).convert("RGB")
    img = img.resize((512, 128), Image.BILINEAR)
    lin = (np.asarray(img).astype(np.float64) / 255.0) ** 2.2
    h, w, _ = lin.shape
    theta = (np.arange(h) + 0.5) / h / 0.572916
    phi = ((np.arange(w) + 0.5) / w - 0.5) * 2 * math.pi
    keep = theta <= math.pi / 2
    theta = theta[keep]
    lin = lin[keep]
    d_theta = 1.0 / h / 0.572916
    d_phi = 2 * math.pi / w
    solid = (np.sin(theta) * d_theta * d_phi)[:, None]
    x = np.sin(theta)[:, None] * np.cos(phi)[None, :]
    y = np.cos(theta)[:, None] * np.ones_like(phi)[None, :]
    z = np.sin(theta)[:, None] * np.sin(phi)[None, :]
    basis = [
        0.282095 * np.ones_like(x),
        0.488603 * x,
        0.488603 * y,
        0.488603 * z,
        1.092548 * x * z,
        1.092548 * x * y,
        1.092548 * y * z,
        0.315392 * (3 * y * y - 1),
        0.546274 * (x * x - z * z),
    ]
    return [(lin * (b * solid)[:, :, None]).sum((0, 1)) for b in basis]


def fmt(v):
    return ".{ " + ", ".join(f"{x:.5f}" for x in v) + " }"


rows = []
for path in sorted(glob.glob(os.path.join(sky_dir, "*.jpg"))):
    name = os.path.splitext(os.path.basename(path))[0]
    sh = project(path)
    rows.append((name, sh))
    print(name, (sh[0] * 0.282095 + sh[2] * 0.488603 * 2 / 3 + sh[7] * 0.315392 * 0.5).round(3), file=sys.stderr)

lines = [
    "pub const Sky = struct {",
    "    name: []const u8,",
    "    sh: [9][3]f32,",
    "};",
    "",
    "pub const table = [_]Sky{",
]
for name, sh in rows:
    lines.append(f'    .{{ .name = "{name}", .sh = .{{ ' + ", ".join(fmt(c) for c in sh) + " } },")
lines += [
    "};",
    "",
    "pub fn find(name: []const u8) ?*const Sky {",
    "    for (&table) |*m| if (@import(\"std\").mem.eql(u8, m.name, name)) return m;",
    "",
    "    return null;",
    "}",
    "",
]
open(out_path, "w").write("\n".join(lines))
