"""Offline finishing for Islands and Construction, from the frozen pass-3 export.

Use --input and --output for separate asset roots. Overlay all generated files
together. Requires NumPy, Pillow, etcpak and libjpeg-turbo's jpegtran.
"""

import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from harbour import ATLAS_SIZE, accessor, components, etcpak
from PIL import Image, ImageDraw


def rgb(a):
    return Image.fromarray(np.rint(a).clip(0, 255).astype("uint8"))


def machinery():
    # Two related panels, with a separately projecting cooling fan.
    s = 4
    tile = Image.new("RGB", (256 * s, 256 * s), (208, 206, 196))
    draw = ImageDraw.Draw(tile)

    def box(p, color, r=1):
        draw.rounded_rectangle(tuple(int(a * s) for a in p), radius=r * s, fill=color)

    def disc(x, y, r, c):
        draw.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s), fill=c)

    def line(p, c, w=1):
        draw.line([(int(x * s), int(y * s)) for x, y in p], fill=c, width=int(w * s))

    def screw(x, y):
        disc(x, y, 2.4, "#898982")
        disc(x, y - 0.45, 1.9, "#d5d6ce")
        line([(x - 1, y + 1), (x + 1, y - 1)], "#575852", 0.75)

    box((4, 4, 151, 151), "#9b998f", 6)
    box((5, 5, 150, 150), "#353d42", 6)
    for i in range(4):
        screw(12 + 131 * (i % 2), 12 + 131 * (i // 2))
    x = y = 77
    for r, col in [(71, "#acafa9"), (69, "#5c696e"), (66, "#232b31"), (63, "#141c21")]:
        disc(x, y, r, col)
    for k in range(5):
        a = k * 2 * np.pi / 5
        pts = []
        for r, b in (
            (12, 0),
            (30, -0.19),
            (58, -0.14),
            (61, 0.18),
            (58, 0.49),
            (41, 0.34),
            (23, 0.47),
            (12, 0.8),
        ):
            pts.append(((x + r * np.cos(a + b)) * s, (y + r * np.sin(a + b)) * s))
        draw.polygon(pts, fill="#566268")
        draw.line(pts[1:4], fill="#818883", width=s)
    for a in np.arange(8) * np.pi / 4:
        line([(x, y), (x + 65 * np.cos(a), y + 65 * np.sin(a))], "#242e31", 2.6)
        line([(x, y - 1), (x + 65 * np.cos(a), y - 1 + 65 * np.sin(a))], "#909896", 0.9)
    for r in range(16, 66, 5):
        for dy, c, w in ((1, "#1e282c", 2.3), (0, "#909794", 1.3)):
            draw.ellipse(
                ((x - r) * s, (y + dy - r) * s, (x + r) * s, (y + dy + r) * s), outline=c, width=int(w * s)
            )
    disc(x, y, 15, "#242d32")
    disc(x, y - 1, 12, "#747f80")
    disc(x, y, 10, "#4c575b")
    box((160, 6, 250, 150), "#f4f1e9", 3)
    box((163, 9, 247, 147), "#434a4d", 3)
    for y in range(14, 146, 9):
        box((164, y, 246, y + 5), "#7a8285")
        line([(165, y), (245, y)], "#d4d6ce", 1.2)
    box((6, 161, 250, 250), "#f5f3ec", 3)
    box((8, 163, 248, 249), "#dadbd4", 3)
    box((9, 164, 247, 246), "#f1f0e9", 3)
    for x in (14, 242):
        for y in (169, 241):
            screw(x, y)
    line([(163, 164), (163, 247)], "#949694", 1.3)
    line([(165, 165), (165, 246)], "#ffffff")
    box((178, 182, 232, 199), "#42677a", 1)
    for i, w in enumerate((27, 39, 28, 33)):
        line([(183, 185 + i * 3), (183 + w, 185 + i * 3)], "#becbd0", 1)
    for y in range(212, 232, 4):
        box((179, y, 228, y + 2), "#767e80")
    return tile.resize((256, 256), Image.Resampling.LANCZOS)


def planks():
    # Sawn oak, with growth rings bending around elliptical knots. The neutral
    # wood can take different tinted finishes without multiple atlas copies.
    rng = np.random.default_rng(44)
    y, x = np.mgrid[:256, :256].astype(float)
    x += 2.2 * np.sin(y * 0.036 + x * 0.07) + 1.6 * np.sin(y * 0.013 + x * 0.24)
    for a, b in ((31, 169), (108, 51), (212, 98), (144, 203)):
        u, v = x - a, y - b
        x += u * 0.97 * np.exp(-((u / 11) ** 2 + (v / 26) ** 2))
    board = np.floor((np.arange(256)[None, :]) / 32)
    t = np.arange(256)[None, :] % 32
    g = 179 + np.array([8, -17, 1, -8, 16, 4, -4, 12])[board.astype(int)]
    g = (
        g
        + 10 * np.sin(x * 0.89)
        + 6 * np.sin(x * 2.19)
        + 6 * np.cos(0.11 * x + 0.07 * y)
        + rng.normal(0, 5, x.shape)
    )
    g -= 78 * np.exp(-(np.minimum(t, 32 - t) ** 2) / 1.6)
    g += 24 * np.exp(-((t - 2) ** 2) / 1.7)
    g -= 15 * np.exp(-np.minimum(y, 255 - y) / 6)
    for h in (19, 236):
        d = np.hypot(t - 16, y - h)
        g -= 95 * np.exp(-d * d / 4)
        g += 40 * np.exp(-(((d - 2.3) / 0.74) ** 2))
    return rgb(g[:, :, None] * [1.15, 0.978, 0.779])


def charts(source, out, patches=None):
    # Aligned JPEG coefficient insertion and ETC block replacement keep every
    # other chart byte-identical after decompression. Terminal shared mip blocks
    # retain the original coarse atlas average.
    out.mkdir(parents=True, exist_ok=True)
    name = "islands_harbour"
    raw = (source / (name + ".jpg")).read_bytes()
    etc = bytearray((source / (name + ".etc")).read_bytes())
    w, h, count, alpha = struct.unpack_from("<HHBB", etc, 4)
    assert (w, h, alpha) == (*ATLAS_SIZE, 0)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path = Path(tmp) / "patch.jpg"
        if patches is None:
            patches = ((256, 1024, machinery()), (1792, 1024, planks()))
        for x, y, tile in patches:
            assert tile.size == (256, 256) and x % 256 == y % 256 == 0
            tile.save(path, quality=94, subsampling=0)
            raw = subprocess.run(
                ["jpegtran", "-optimize", "-drop", f"+{x}+{y}", str(path)],
                input=raw,
                stdout=subprocess.PIPE,
                check=True,
            ).stdout
            offset = 10
            for level in range(count):
                length = struct.unpack_from("<I", etc, offset)[0]
                offset += 4
                side = 256 >> level
                if side >= 4:
                    width = w >> level
                    enc = etcpak.compress_etc2_rgb(tile.convert("RGBA").tobytes(), side, side)
                    for row in range(side // 4):
                        start = offset + 8 * ((row + (y >> level) // 4) * (width // 4) + (x >> level) // 4)
                        stride = side * 2
                        etc[start : start + stride] = enc[row * stride : (row + 1) * stride]
                    tile = tile.resize((side // 2, side // 2), Image.Resampling.BOX)
                offset += length
            assert offset == len(etc)
    (out / (name + ".jpg")).write_bytes(raw)
    (out / (name + ".etc")).write_bytes(etc)


def span(x):
    return (x - x.min()) / max(np.ptp(x), 0.0001)


def turn_normals(p, n, mask):
    """Smooth the circumference, retaining the lathe profile at lips and feet."""
    x, _, z = p[mask].T
    length = np.hypot(x, z)
    up = n[mask, 1]
    sign = np.sign(n[mask, 0] * x + n[mask, 2] * z)
    factor = sign * np.sqrt(np.maximum(0, 1 - up * up)) / np.maximum(length, 1e-6)
    n[mask, 0], n[mask, 2] = x * factor, z * factor


def fit_hoops(path, dest, p, n, c, uv, f):
    """Refit the metal to the stave profile. The old five-sided middle
    LOD bands disappeared through the eight-sided wooden body."""
    from climbers import WHITE, Mesh, read

    doc, _, _, _, _, ao, _ = read(path)
    tex = uv.astype(float) / 65535 * ATLAS_SIZE
    src = doc, p, n, tex, c[:, :3], ao, f
    mesh = Mesh(0)
    mesh.keep(src, (tex[f, 1] > 1024).all(1))
    sides = 8 if ".lod1." in path.name else 14
    phi = np.arange(sides) * 2 * np.pi / sides
    radial = np.column_stack((np.cos(phi), np.zeros(sides), np.sin(phi)))
    j = np.arange(sides)
    nxt = (j + 1) % sides
    faces = np.vstack((np.column_stack((j, j + sides, nxt)), np.column_stack((nxt, j + sides, nxt + sides))))
    for index, y in enumerate((0.10, 0.26, 0.64, 0.80)):
        # Inset edges bury the ends of the bevels in the staves. Budget
        # a top bevel on the three most visible bands at medium distance.
        profile = [(-0.035, -0.001), (-0.025, 0.013), (0.025, 0.013), (0.035, -0.001)]
        if sides == 8:
            profile = profile[1:] if index else profile[1:3]
        for (a, dr), (b, ds) in zip(profile, profile[1:]):
            h = y + np.array([a, b])
            r = np.interp(h, [0, 0.24, 0.46, 0.68, 0.9], [0.355, 0.425, 0.44, 0.425, 0.355]) + [dr, ds]
            points = np.vstack([radial * radius + [0, height, 0] for radius, height in zip(r, h)])
            normals = radial * (b - a) + [0, r[0] - r[1], 0]
            normals /= np.linalg.norm(normals, axis=1, keepdims=True)
            steel = np.array([76, 81, 82]) if dr == ds else np.array([122, 128, 128] if dr > ds else [44, 41, 39])
            grain = 0.95 + 0.07 * np.sin(3 * phi + 1.4 * index)
            pigment = np.vstack([grain[:, None] * steel * gain for gain in (0.86, 1.08)])
            mesh.add(points, np.tile(normals, (2, 1)), [WHITE] * (sides * 2), pigment,
                     [204] * sides + [236] * sides, faces)
    mesh.save(src, dest / path.name)


def paint_harbour(name, p, n, c, uv, faces):
    x, y, z = p.T
    up = n[:, 1]
    r = np.hypot(x, z)
    rgb = c[:, :3].astype(float)
    old = uv.astype(float) / 65535 * ATLAS_SIZE

    def project(mask, u, v):
        uv[mask] = np.rint(
            np.column_stack([np.broadcast_to(u, x.shape), np.broadcast_to(v, x.shape)])[mask]
            / ATLAS_SIZE
            * 65535
        )

    def panel(mask, x0, y0, w, h, u, v):
        project(mask, x0 + w * u, y0 + h * v)

    def wood(mask, u, v):
        panel(mask, 1796, 1029, 247, 244, u, v)

    neutral = (old[:, 0] > 2001) & (old[:, 1] > 978)
    if name == "ac":
        for depth, x0, w, h, chart in (
            (0.365, -0.36, 0.44, 0.44, (260, 1028, 147, 147)),
            (0.36, -0.395, 0.79, 0.51, (262, 1185, 244, 89)),
        ):
            sel = (
                (abs(z - depth) < 0.0003)
                & (n[:, 2] > 0.9)
                & (x >= x0 - 0.001)
                & (x <= x0 + w + 0.001)
                & (abs(y - 2.64) <= h / 2 + 0.001)
            )
            ids = np.unique(faces[sel[faces].all(1)])
            if len(ids) != 4:
                raise ValueError("Condenser panel export changed")
            panel(ids, *chart, (x - x0) / w, 0.5 - (y - 2.64) / h)
            rgb[ids] = 251
        side = (abs(x) > 0.419) & (abs(n[:, 0]) > 0.9) & (y > 2.37) & (y < 2.9)
        panel(side, 417, 1031, 88, 141, (z - 0.065) / 0.27, (2.895 - y) / 0.51)
        rgb[side] = 216
        rgb[(y > 2.35) & (y < 2.385)] *= [0.84, 0.88, 0.91]
    if name in ("ac", "pipes", "awning"):
        # The old occlusion planes were ochre rectangles. Align them with the
        # continuous mineral surface, retaining a faint cool drip below the duct.
        stain = (abs(z - 0.003) < 0.0003) & (n[:, 2] > 0.9)
        panel(stain, 545, 13, 449, 398, 0.5 + x / 3.5, 1 - y / 3.55)
        rgb[stain] = 229 if name == "ac" else 236
    if name == "ac":
        rgb[stain] = [244, 243, 242]
    elif name == "barrel":
        shell = old[:, 1] > 1024
        u = np.arccos(np.clip(x / np.maximum(r, 0.001), -1, 1)) / np.pi
        wood(shell, u, 1 - y / 0.93)
        top = shell & (y > 0.879) & (up > 0.6)
        wood(top, 0.5 + x / 0.8, 0.5 + z / 0.8)
        rgb[shell] = [213, 187, 155]
        rgb[shell] *= (0.87 + 0.16 * np.sin(np.pi * y[shell] / 0.92))[:, None]
        turn_normals(p, n, shell & (r > 0.30) & (abs(up) < 0.60))
        # Cooler weathering where the barrel touches the ground.
        rgb[shell & (y < 0.02)] *= [0.83, 0.87, 0.92]
    elif name == "crates":
        for group in components(faces.reshape(-1, 1), len(p)):
            mid = p[group].mean(0)
            a = mid[0]
            b = mid[1]
            tone = (
                [194, 173, 143]
                if b < 0.13
                else (
                    [233, 157, 116]
                    if a > 0.62
                    else ([103, 158, 170] if 0.36 < b < 0.61 and a < 0 else [245, 222, 184])
                )
            )
            # Align the oak grain with the long edge, including tilted
            # planks on the small crate. Select a different cut per board.
            centered = p[group] - mid
            _, _, axes = np.linalg.svd(centered, full_matrices=False)
            # Give the two projected axes a canonical grain direction.
            axes *= np.sign(axes[np.arange(len(axes)), np.argmax(abs(axes), axis=1)])[:, None]
            along, across = (centered @ axes[:2].T).T
            width = np.ptp(across)
            if a < -0.68:
                # Two coils of sun-bleached rope sit beside the pallet.
                # Take the weave between seams of the existing sail chart.
                u = 25 + 170 * span(along)
                v = 34 + 0.63 * u + 42 * span(across)
                uv[group] = np.rint(np.column_stack([1280 + u, 768 + v]) / ATLAS_SIZE * 65535)
                ridge = 0.94 + 0.09 * up[group] - 0.13 * np.exp(-y[group] / 0.08)
                rgb[group] = np.array([250, 242, 217]) * ridge[:, None]
                continue
            plank = int(abs(mid @ [13, 19, 23])) % 6 + 1
            cut = (32 * plank + 16) + (span(across) - 0.5) * np.clip(width * 170, 12, 72)
            uv[group] = np.rint(
                np.column_stack([1792 + cut.clip(5, 250), 1030 + 241 * span(along)]) / ATLAS_SIZE * 65535
            )
            tint = 0.94 + 0.09 * n[group, 1] + 0.055 * np.cos(mid[0] * 16)
            rgb[group] = np.array(tone) * (tint - 0.18 * np.exp(-y[group] / 0.12))[:, None]
    elif name in ("chair", "kafe", "taverna"):
        painted = old[:, 1] < 512
        if name == "chair":
            seat = np.zeros(len(p), bool)
            for group in components(faces, len(p)):
                if y[group].min() > 0.424 and y[group].max() < 0.51 and painted[group].all():
                    seat[group] = True
            wood(seat, 0.5 + z / 0.48, 0.5 + x / 0.52)
            rgb[seat] = [220, 195, 159]
        if name == "kafe":
            inset = painted & (y > 0.62)
            wood(inset, 0.5 + x / 0.94, 0.5 + z / 0.99)
            rgb[inset] = [208, 159, 115]
        if name == "taverna":
            rgb[(y > 0.46) & (y < 0.75) & (abs(z) < 0.39)] *= [1.0, 0.97, 0.92]
        rgb *= (1 - 0.18 * np.exp(-np.maximum(y, 0) / 0.13) + 0.055 * up)[:, None]
    elif name in ("jar", "pot", "sack"):
        if name == "sack":
            rgb *= [1.04, 0.88, 0.70]
            rgb[abs(y - 0.575) < 0.032] *= [0.66, 0.53, 0.45]
        if name in ("jar", "pot"):
            # The handles are separate sweeps. Only smooth the rings
            # turned on the wheel, preserving their horizontal mouldings.
            if name == "jar":
                height = [0, 0.04, 0.28, 0.50, 0.66, 0.76, 0.80, 0.83, 0.87, 0.88, 0.93, 0.95]
                radius = [0.19, 0.23, 0.33, 0.36, 0.33, 0.24, 0.19, 0.23, 0.23, 0.16, 0.15, 0.06]
            else:
                height = [0, 0.06, 0.09, 0.30, 0.50, 0.68, 0.78, 0.80, 0.83, 0.87, 0.95]
                radius = [0.17, 0.19, 0.17, 0.33, 0.372, 0.33, 0.24, 0.20, 0.22, 0.30, 0.295]
            body = abs(r - np.interp(y, height, radius)) < 0.001
            # Blend tangents through the belly. Keep hard edges at its
            # joints with the neck and the raised foot.
            slope = np.gradient(radius, height)
            belly = body & (y > 0.19) & (y < 0.70)
            dy = np.interp(y[belly], height, slope)
            n[belly, 1] = -dy / np.sqrt(1 + dy * dy)
            turn_normals(p, n, body)
            # Glazed outer lip only. Its two isolated rings remain on
            # the same material and use the porcelain-white atlas sample.
            lo, hi = (0.83, 0.87) if name == "jar" else (0.87, 0.95)
            lip = body & (y > lo - 0.001) & (y < hi + 0.001) & (abs(up) < 0.12)
            if np.ptp(lip[faces].astype(int), axis=1).any():
                raise ValueError("split pottery glaze")
            project(lip, 2029, 1005)
            glaze = [65, 108, 118] if name == "jar" else [142, 81, 53]
            rgb[lip] = np.array(glaze) * (0.79 + 0.42 * span(y[lip]))[:, None]
            rgb[y < 0.1] *= [0.84, 0.74, 0.67]
            rgb[(y > 0.75) & (y < 0.81)] *= [0.74, 0.71, 0.67]
        if name == "jar":
            rgb[(y > 0.779) & (y < 0.832) & ~lip] = [224, 250, 242]
            rgb[y > 0.874] *= [0.66, 0.66, 0.61]
        if name == "pot":
            rgb[(y > 0.77) & (r < 0.25)] *= 0.69
            band = (abs(y - 0.5) < 0.044) & neutral
            rgb[band] = [192, 177, 136]
            rgb[band & (up < 0)] *= [0.82, 0.72, 0.68]
        rgb *= (1 + 0.10 * up - 0.14 * np.exp(-np.maximum(y, 0) / 0.10))[:, None]
    elif name == "tank":
        body = (abs(x) > 0.712) & (abs(x) < 0.726) & (abs(y - 1.06) < 0.443)
        rgb[body] = np.array([146, 178, 190]) * (0.90 + 0.22 * up[body, None])
        rgb[(abs(abs(x) - 0.36) < 0.04) & (y > 0.62)] *= [0.8, 0.81, 0.82]
    elif name in ("wire", "pipes"):
        shell = (old[:, 1] < 512) & (abs(z - 0.003) > 0.001)
        project(shell, 2029, 1005)
        rgb[shell] = [142, 151, 156]
        if name == "pipes":
            glass = (z > 0.185) & (x > 0.39) & (x < 0.55) & (y > 1.29) & (y < 1.43)
            panel(glass, 1883, 700, 111, 150, (x - 0.4) / 0.14, (1.42 - y) / 0.12)
        else:
            rgb[(y < 2.68) & (abs(x) < 0.11)] = [255, 214, 154]
    elif name in ("awning", "parasol"):
        if name == "awning":
            cloth = ((z > 0.94) & (y > 1.97)) | (
                (y > 2.26) & (y < 2.63) & (abs(x) < 0.742) & (abs(z - 0.003) > 0.001)
            )
            ridge = np.unique(faces[(abs(y[faces] - 2.62) < 0.001).any(1) & (z[faces].max(1) > 0.94)])
            cloth[ridge] = True
            for group in components(faces, len(p)):
                if not cloth[group].all():
                    cloth[group] = False
            panel(cloth, 1289, 785, 224, 214, 0.5 + x / 1.52, np.clip((2.62 - y) / 0.65, 0, 1))
            blue = cloth & (old[:, 1] < 512)
            rgb[blue] = [53, 110, 165]
            rgb[cloth & ~blue] = [253, 245, 235]
        else:
            top = (y > 2.08) & (r > 0.05) & (up > 0.23)
            rgb[top] *= [0.79, 0.93, 0.81]
        rgb *= (1 - 0.16 * np.maximum(-up, 0))[:, None]
    elif name in ("rock", "outcrop", "swall", "stair", "quay", "block", "parapet", "windmill"):
        if name in ("block", "quay"):
            top = 0
        else:
            top = y.min()
        rgb *= (1 - 0.185 * np.exp(-np.abs(y - top) / 0.24) + 0.044 * up)[:, None]
        if name in ("quay", "block"):
            rgb[y < -0.20] *= [0.85, 0.92, 0.94]
        if name in ("rock", "outcrop"):
            rgb *= (0.95 + 0.065 * np.cos(x * 4.8 + z * 3.7))[:, None]
        if name == "stair":
            rgb[(up < 0.15) & (abs(x) < 1.41)] *= [0.86, 0.88, 0.89]
    elif name in (
        "cube1",
        "cube1b",
        "cube1c",
        "cube1p",
        "cube2",
        "cube2b",
        "cube2c",
        "cube3",
        "dome1",
        "dome2",
        "arch",
        "cave1",
        "boathouse",
    ):
        # Preserve all planted surfaces and broad plaster. Reinforce narrow
        # relief on actual sill undersides and caps, including the doorway trims.
        ledge = (
            (np.maximum(abs(x), abs(z)) > 2.141)
            & (np.maximum(abs(x), abs(z)) < 2.241)
            & (old[:, 1] < 700)
            & (y > 0.22)
        )
        rgb[ledge & (up < -0.45)] *= [0.76, 0.80, 0.86]
        rgb[ledge & (up > 0.6)] *= [1.045, 1.04, 1.012]
        rgb[ledge & (old[:, 1] < 500) & (old[:, 0] > 1528)] *= [0.98, 1.0, 1.032]
    else:
        return False
    c[:, :3] = np.rint(rgb.clip(0, 255) / 3) * 3
    return True


def marina(name, p, n, c, uv):
    x, y, z = p.T
    up = n[:, 1]
    color = c[:, :3].astype(float)
    if name in ("lamp", "bollard", "light"):
        iron = np.isin(c[:, 3], [24, 120]) & (color.mean(1) < 132)
        color[iron] *= [0.84, 1.01, 1.11]
        color[iron] *= (1 + 0.33 * np.maximum(up[iron], 0) - 0.22 * np.maximum(-up[iron], 0))[:, None]
        if name == "bollard":
            color[(y > 0.205) & (y < 0.295)] *= [1.22, 1.04, 0.83]
        if name == "light":
            blue = (color[:, 2] > 1.36 * color[:, 0]) & (color[:, 2] > 91)
            color[blue] *= [0.84, 1.04, 1.18]
        if name == "lamp":
            color[(y < 0.48)] *= [1.12, 1.08, 1.0]
    elif name in ("rope", "hay", "haystack", "nets", "laundry", "solar"):
        if name == "rope":
            color *= [1.14, 1.08, 0.96]
            color *= (1 + 0.23 * up - 0.13 * np.cos(15 * x - 9 * z))[:, None]
        elif name in ("hay", "haystack"):
            color *= [1.07, 1.0, 0.82]
            color *= (1 + 0.13 * up - 0.19 * np.exp(-y / 0.175))[:, None]
        elif name == "nets":
            floating = (color[:, 0] > 1.5 * color[:, 1]) & (color[:, 0] > 92)
            color[floating] *= [1.24, 1, 0.76]
            color[~floating] *= [1.01, 1.09, 0.98]
            color *= (1 + 0.19 * up - 0.21 * np.exp(-np.maximum(y, 0) / 0.12))[:, None]
        elif name == "laundry":
            # The upper clips and folded linen catch light differently.
            color *= (1 - 0.19 * np.abs(n[:, 0]) + 0.11 * up)[:, None]
            color[(y > 1.46) & (abs(x) < 2.1)] *= 1.09
        else:
            color[color[:, 2] > color[:, 0] * 1.15] *= [0.78, 0.97, 1.11]
            color *= (1 + 0.12 * up)[:, None]
    else:
        return
    c[:, :3] = np.rint(color.clip(0, 255) / 3) * 3


def worksite(name, p, n, c, uv, f):
    x, y, z = p.T
    up = n[:, 1]
    code = c[:, 3]
    rgb = c[:, :3].astype(float)
    red, g, blue = rgb.T.copy()
    neutral = abs(red - blue) < 27
    hot = (red > blue * 1.38) & (red > 108)
    rim = np.clip((1 - np.abs(n).max(1)) * 4, 0, 1)
    # Use measured bevel directions and the existing ground clearance. No
    # large-frequency noise is painted into interpolated colors.
    shoe = np.clip(1 - (y - y.min()) / 0.21, 0, 1)

    def gain(m, scale):
        rgb[m] *= np.asarray(scale)[m, None]

    if name in ("bag", "wrap", "sandbags"):
        if name == "bag":
            ties = blue > red * 1.16
            rgb[ties] = np.array([150, 76, 39]) * (0.9 + 0.16 * up[ties, None])
            rgb[(y > 0.62) & ~ties] *= [1.05, 1.0, 0.88]
        if name == "wrap":
            plastic = neutral & (y > 0.18)
            rgb[plastic] *= [0.74, 0.93, 1.11]
            rgb[hot] *= [1.09, 1.06, 0.91]
        if name == "sandbags":
            rgb *= [1.21, 1.12, 1.08]
            rgb *= (1 - 0.13 * np.cos(np.pi * 10 * y))[:, None]
        rgb *= (1 + 0.12 * up - 0.16 * shoe + 0.085 * rim)[:, None]
    elif name in ("barrier", "cone", "pedbar", "sign"):
        # Leave white reflective tape lighter than the body and black foot pads.
        rgb[hot] *= [1.18, 1.01, 0.77]
        rgb[neutral & (red > 122)] *= [1.09, 1.10, 1.09]
        rgb[red < 73] *= [0.88, 0.92, 0.97]
        rgb *= (1 + 0.15 * rim + 0.07 * up - 0.18 * shoe)[:, None]
        if name == "cone":
            rgb[y > 0.745] *= [0.62, 0.51, 0.40]
        if name == "sign":
            front = (z > 0.01) & (y > 0.74) & (n[:, 2] > 0.85)
            rgb[front] = [232, 191, 54]
    elif name in ("fence", "scaffold", "scafstack", "rebar", "frame", "framebay", "crane", "pilewall"):
        cool = (blue > red * 0.97) & (red > 63)
        rgb[cool] *= [0.94, 1.02, 1.055]
        rgb[hot] *= [1.09, 1.07, 0.94]
        rust = (red > blue * 1.24) & (red < 136) & (blue < 90)
        rgb[rust] *= [1.08, 0.94, 0.86]
        rgb *= (1 + 0.121 * up + 0.10 * rim - 0.15 * shoe)[:, None]
        if name == "pilewall":
            rgb *= (1 - 0.27 * np.exp(-(y - y.min()) / 1.35))[:, None]
        if name in ("scaffold", "scafstack", "fence"):
            rgb[y < 0.19] *= [0.84, 0.82, 0.78]
        if name in ("frame", "framebay"):
            rgb[up < -0.7] *= [0.82, 0.88, 0.91]
        if name == "crane":
            rgb[code == 80] *= [0.77, 1.03, 1.18]
    elif name in ("blocks", "core", "pipes", "precast", "tower", "tower2"):
        cement = np.isin(code, [40, 104])
        gain(cement, 1 + 0.095 * up + 0.112 * rim - 0.135 * shoe)
        rgb[cement & (up < -0.52)] *= [0.87, 0.89, 0.94]
        if name == "pipes":
            # Dark inner returns and exposed fresher lips on the five open sockets.
            edge = cement & (abs(n[:, 2]) > 0.8)
            rgb[edge] *= [1.06, 1.04, 0.99]
            rgb[cement & ~edge & (up < -0.35)] *= 0.91
        if name in ("precast", "blocks"):
            rgb[(code == 0) | (code == 215)] *= [0.74, 0.79, 0.81]
            rgb[cement & (up > 0.83)] *= [1.025, 1.02, 0.99]
        if name in ("tower", "tower2", "core"):
            rgb[hot] *= [1.14, 1.05, 0.82]
            rgb[cement & (up < -0.94) & (y > 2)] *= [0.94, 0.98, 0.99]
            rgb[(code == 207)] *= [1.02, 0.96, 0.87]
    elif name in ("lamp", "lights", "mixer", "genset", "skip", "silo", "vault", "ibc", "drums", "cabins"):
        steel = (code == 120) & neutral & (red < 149)
        rgb[steel] *= [0.92, 1.0, 1.07]
        rgb[hot] *= [1.055, 1.01, 0.86]
        rgb *= (1 + 0.10 * rim + 0.075 * up - 0.12 * shoe)[:, None]
        if name == "genset":
            # Five horizontal vents, two access doors, plinth, catches and gauge.
            vent = (x < -0.37) & (x > -1.04) & (y > 0.54) & (y < 1.32) & (abs(z) > 0.455)
            rgb[vent & (abs(z) < 0.483)] *= [0.55, 0.61, 0.63]
            rgb[vent & (abs(z) > 0.487)] *= [1.5, 1.69, 1.83]
            door = (x > -0.27) & (abs(z) > 0.478) & (y > 0.5) & (y < 1.34) & (red > 103)
            rgb[door] *= [0.79, 0.91, 0.97]
            rgb[(y > 1.71) & (x < -0.59)] *= [0.74, 0.67, 0.62]
            rgb[(y < 0.24)] *= [0.71, 0.79, 0.83]
            display = (z > 0.504) & (y > 1.01) & (y < 1.10)
            rgb[display] = [86, 148, 127]
        elif name == "ibc":
            # Separate the galvanized cage, indigo closure and the translucent tank.
            wall = (red > 155) & neutral
            rgb[wall] *= [1.02, 1.06, 1.04]
            rgb[(y > 0.98) & (blue > red * 1.25)] *= [0.71, 0.9, 1.18]
            rgb[steel] *= [0.75, 0.80, 0.83]
            rgb[(y < 0.18)] *= [0.81, 0.83, 0.84]
        elif name == "drums":
            body = y > 0.17
            rgb[body & (blue > red)] *= [0.84, 1.12, 1.23]
            rgb[body & hot] *= [1.13, 1.1, 0.91]
            gain(body, 1 + 0.26 * rim + 0.21 * up)
            rgb[body & (blue > red) & (x < 0)] *= [1.29, 1.09, 0.81]
        elif name == "skip":
            # Scraped upper rail and muddy lower rolled edge.
            rgb[hot & (y > 1.15)] *= [1.12, 1.15, 1.28]
            rgb[(y < 0.36) & hot] *= [0.86, 0.75, 0.71]
            rgb[(abs(n[:, 0]) > 0.58) & hot] *= [0.91, 0.91, 0.89]
        elif name in ("lamp", "lights"):
            rgb[(red > 162) & neutral] *= [1.2, 1.16, 1.06]
            rgb[(red < 68)] *= 0.81
        elif name == "silo":
            rgb[(up < -0.34)] *= [0.85, 0.86, 0.91]
            rgb[hot] *= [1.0, 0.97, 0.82]
            rgb[(y > 7) & (abs(up) < 0.25) & neutral] *= [1.05, 1.04, 0.995]
        elif name == "cabins":
            rgb[code == 80] *= [0.79, 1.01, 1.19]
            rgb[(blue > red * 1.16) & (code != 80)] *= [0.96, 1.02, 1.03]
            rgb[neutral & (red > 133)] *= 1.1
        elif name == "mixer":
            rgb[(red < 63)] *= [0.68, 0.75, 0.8]
            rgb[(hot) & (y > 1.0)] *= [1.09, 1.1, 1.18]
        elif name == "vault":
            rgb[(g > red) & (g > blue)] *= [0.94, 1.09, 1.02]
            rgb[(y > 1.28) & (up > 0.3)] *= 1.08
    elif name in ("hoarding", "formwork", "pallet", "timber", "spool"):
        joint = np.isin(code, [24, 120]) & (blue > red * 0.93)
        rgb[joint] *= [0.84, 0.96, 1.04]
        rgb[code == 96] *= [1.10, 1.13, 1.09]
        rgb *= (1 + 0.109 * up + 0.09 * rim - 0.14 * shoe)[:, None]
        if name == "hoarding":
            rgb[(code == 207) & (y < 0.86)] *= [0.91, 0.88, 0.85]
            rgb[(code == 120) & (y < 0.29)] *= [0.83, 0.87, 0.89]
        elif name == "formwork":
            rgb[(code == 207)] *= [1.07, 0.91, 0.84]
        elif name == "spool":
            rgb[(red < 64) & (code == 120)] *= [0.77, 0.84, 0.94]
            gain(hot, 1 + 0.12 * rim - 0.10 * np.maximum(-up, 0))
        elif name in ("timber", "pallet"):
            rgb[(code == 88)] *= [1.08, 1.03, 0.93]
            rgb[(code == 32)] *= [1.09, 1.08, 1.05]
    elif name in ("tplate", "spoil", "gravel"):
        rgb *= (1 + 0.14 * up + 0.10 * rim - 0.16 * shoe)[:, None]
        if name == "tplate":
            rgb[y > y.max() - 0.005] *= [1.11, 1.11, 1.16]
            rgb[code == 0] *= [0.74, 0.71, 0.67]
        else:
            rgb *= [1.06, 1.0, 0.92]
    else:
        return
    c[:, :3] = np.rint(rgb.clip(0, 255) / 4).clip(0, 63) * 4


def stripe_board(a, f):
    # Four triangles on the rear brackets lie inside the sheet metal.
    # Re-purpose those exact quads as the two halves of a reflective chevron.
    p, n, c, uv = (a[key] for key in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
    if len(f) != 144:
        return
    for row, turn in ((130, 1), (142, -1)):
        inds = f[row : row + 2]
        ids = np.unique(inds)
        if (
            len(ids) != 4
            or np.isin(np.delete(f, [row, row + 1], axis=0), ids).any()
            or np.max(abs(p[ids, 2] + 0.015)) > 0.001
        ):
            raise ValueError("unexpected sign attachment")
        base = 1.49
        corners = [(-0.68, base), (0.18, base - 0.63 * turn), (0.68, base - 0.63 * turn), (-0.18, base)]
        if turn < 0:
            corners.reverse()
        p[ids, :2] = corners
        p[ids, 2] = 0.047
        n[ids] = [0, 0, 1]
        c[ids, :3] = [42, 43, 42]
        uv[ids] = p[ids, :2] * 0.8
        inds[:] = ids[[[0, 1, 2], [0, 2, 3]]]


def finish(path, dest):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    if len(doc["meshes"][0]["primitives"]) != 1 or doc.get("images"):
        return
    prim = doc["meshes"][0]["primitives"][0]
    name = path.name.split(".")[0]

    def read(i):
        return accessor(doc, data, 28 + size, i)

    a = {k: read(i) for k, i in prim["attributes"].items()}
    p = a["POSITION"] * np.array(doc["nodes"][0].get("scale", [1, 1, 1])) + doc["nodes"][0].get(
        "translation", [0, 0, 0]
    )
    n = a["NORMAL"].astype(float) / (127 if a["NORMAL"].dtype == np.int8 else 1)
    c = a["COLOR_0"]
    uv = a.get("TEXCOORD_0")
    f = read(prim["indices"]).reshape(-1, 3)
    if path.parent.name == "islands":
        if uv is None:
            return
        if np.all(c[:, 3] == 255):
            paint_harbour(name, p, n, c, uv, f)
            if name == "barrel" and ".lod2." not in path.name:
                fit_hoops(path, dest, p, n, c, uv, f)
                return
            if name in ("pot", "jar", "barrel"):
                a["NORMAL"][:] = np.rint(n * 127).clip(-127, 127)
        else:
            marina(name, p, n, c, uv)
    else:
        worksite(name, p, n, c, uv, f)
        if name == "sign":
            stripe_board(a, f)
    if data != path.read_bytes():
        (dest / path.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Select a separate output folder")
    charts(args.input / "textures", args.output / "textures")
    for kit in ("islands", "construction"):
        dest = args.output / "props" / kit
        dest.mkdir(exist_ok=True, parents=True)
        for path in sorted((args.input / "props" / kit).glob("*.glb")):
            finish(path, dest)
