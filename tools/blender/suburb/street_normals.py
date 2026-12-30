"""Offline relief for Japan street props shipped with albedo-only HD atlases.

Run python3 street_normals.py CLEAN_DIR OUTPUT_DIR on unbaked HD assets. Keep
the original GLB data and append one RGB normal texture per asset. Model space
here is the 1024-unit unwrap. Centered tangents are integrated over each cell
of a 512-square output map. No geometry, alpha, AO, or base color is replaced.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from fixture_relief import bevel, box, rim

NAMES = [
    "barrow",
    "bikerack",
    "bin",
    "board",
    "compost",
    "cone",
    "drop",
    "drum",
    "firewood",
    "grill",
    "laundry",
    "noren",
    "lantern",
    "mirror",
    "wheelie",
]


def relief(name, albedo):
    image = albedo.convert("L").resize((1024, 1024), Image.Resampling.LANCZOS)
    lum = np.asarray(image, dtype="f")
    surface = np.zeros_like(lum)

    def stamp(l, t, r, b, profile):
        x = np.arange(l, r, dtype="f")[None, :] + 0.5
        y = np.arange(t, b, dtype="f")[:, None] + 0.5
        z = profile(x, y)
        falloff = np.clip(np.minimum(x - l, r - x) / 3, 0, 1) * np.clip(
            np.minimum(y - t, b - y) / 3, 0, 1
        )
        surface[t:b, l:r] += z * falloff

    def frame(l, t, r, b, rounding, depth):
        def press(x, y):
            d = box(x, y, l, t, r, b, rounding)
            return depth * (bevel(d, 3) - 0.27 * rim(d - 4, 2.1))

        stamp(l - 7, t - 7, r + 7, b + 7, press)

    def screw(x, y, size):
        def washer(u, v):
            a, b = abs(u - x), abs(v - y)
            d = np.hypot(a, b)
            return (
                0.74 * rim(d - size, 2)
                + 1.02 * bevel(np.maximum(a, 0.5 * a + 0.866 * b) - size * 0.65, 1.8)
                - 0.66 * bevel(d - 1, 1.6)
            )

        pad = size + 5
        stamp(x - pad, y - pad, x + pad, y + pad, washer)

    def ring(x, y, r, w, h):
        p = r + w + 5
        stamp(x - p, y - p, x + p, y + p, lambda u, v: h * rim(np.hypot(u - x, v - y) - r, w))

    def score(l, t, r, b, depth, blur=3):
        # Incise only existing local changes in the named surface, e.g. exposed
        # end grain, checked boards or the molded tread, never the entire atlas.
        local = image.crop((l, t, r, b)).filter(ImageFilter.GaussianBlur(blur))
        relief = np.clip((lum[t:b, l:r] - np.asarray(local, dtype="f")) / 51, -1, 1)
        stamp(l, t, r, b, lambda x, y: depth * relief)

    if name == "barrow":
        # Rolled rim on both sides of the tray. Sidewall molding and axle hub.
        for x, y in [(844, 183), (866, 469)]:
            ring(x, y, 65, 4, 0.98)
            ring(x, y, 57, 2, 0.56)
            score(x - 83, y - 84, x + 83, y + 84, 1.36)
        for r in (25, 40):
            ring(356, 137, r, 3, 0.97)
        # Match the facing tray's tapered side, avoiding the top lip.
        for x in (104, 201, 283):
            frame(x - 7, 459, x + 7, 526, 6, 1.23)
        for x in (116, 303):
            stamp(x - 8, 810, x + 8, 873, lambda u, v, x=x: 1.3 * rim(u - x, 5))
        for x, y in [(87, 787), (308, 787), (373, 369), (549, 369)]:
            screw(x, y, 7)
        score(27, 677, 399, 752, 0.86)
        for y in (950, 993):
            stamp(9, y, 513, y + 26, lambda u, v, y=y: 0.6 * rim(v - y - 8, 3))
    elif name == "bikerack":
        # Transverse welds around the collars where each hoop meets its rail.
        for l, r, start, pitch in [(5, 79, 203, 161), (317, 380, 152, 142)]:
            for y in range(start, 1015, pitch):
                stamp(
                    l,
                    y - 16,
                    r,
                    min(1024, y + 16),
                    lambda u, v, y=y: 1.1 * rim(v - y, 6) + 0.46 * rim(abs(v - y) - 9, 2.4),
                )
        for l, r in (
            (175, 204),
            (210, 240),
            (246, 275),
            (281, 310),
            (387, 424),
            (430, 467),
            (473, 511),
            (517, 554),
        ):
            stamp(l, 177, r, 1017, lambda u, v, l=l, r=r: 0.83 * rim(np.minimum(u - l, r - u) - 5, 3))
        for x, y in ((961, 664), (914, 901), (585, 146), (645, 146)):
            screw(x, y, 11)
        for y in (398, 711):
            score(673, y, 888, y + 305, 0.48)
    elif name == "bin":
        # This earlier wheelie bin reuses one body UV on all four faces and
        # another for the blue hood. Keep the central label unobstructed.
        frame(63, 63, 449, 447, 25, -1.7)
        for x in (88, 424):
            frame(x - 7, 100, x + 7, 408, 7, 1.45)
        for x in (580, 947):
            frame(x - 12, 65, x + 12, 448, 10, 1.9)
        frame(637, 117, 899, 394, 23, -1.18)
        ring(768, 768, 183, 6, 1.35)
        ring(768, 768, 122, 5, 1.2)
    elif name == "board":
        for t in (329, 679):
            frame(515, t + 10, 776, t + 327, 6, 0.86)
            # Raised enamel icons, using the decal silhouette as the die.
            mask = bevel(113 - lum[t + 17 : t + 320, 524:769], 18)
            stamp(524, t + 17, 769, t + 320, lambda u, v, mask=mask: 0.66 * mask)
        for x in (6, 131, 256, 380):
            score(x + 2, 500, x + 111, 996, 0.81)
            for y in (533, 958):
                screw(x + 54, y, 6)
        for y in (281, 309):
            for x in (808, 870, 935):
                screw(x, y, 6)
    elif name == "compost":
        # Splits and countersinks in the planks, pressed soil relief below.
        score(3, 794, 210, 1021, 1.05)
        for l, t, r, b in [(134, 355, 646, 562), (4, 570, 851, 789), (216, 805, 844, 1018)]:
            score(l, t, r, b, 0.97, 5)
        for x in (545, 566, 611, 631):
            for y in (366, 553):
                screw(x, y, 4)
        for x in (270, 311, 545, 565, 607, 631):
            for y in (580, 779):
                screw(x, y, 4)
    elif name == "cone":
        ring(194, 310, 159, 5, 1.48)
        ring(194, 310, 170, 3, 0.91)
        for x in (34, 354):
            for y in (150, 469):
                ring(x, y, 12, 3, 0.82)
        # Recessed drainage channels on the square rubber foot.
        for x in range(488, 817, 30):
            stamp(x - 9, 211, x + 9, 566, lambda u, v, x=x: -1.25 * rim(u - x, 5))
        for l, t, r, b in [
            (6, 510, 446, 576),
            (6, 685, 667, 777),
            (6, 789, 892, 963),
            (458, 67, 797, 174),
        ]:
            stamp(l, t, r, b, lambda u, v, t=t, b=b: 0.72 * rim(np.minimum(v - t, b - v) - 6, 2.9))
        score(12, 880, 883, 955, 0.32)
    elif name == "drop":
        for l, t, r, b, phase in [(6, 6, 350, 1018, -1.706), (362, 8, 706, 1018, 3.082)]:

            def braid(x, y, l=l, t=t, phase=phase):
                a = -(x - l) * 6 / 344 + (y - t) * 13 / 1010 + phase / (2 * np.pi)
                return 3.2 * rim(a - np.rint(a), 0.51) + 0.53 * rim(3 * a - np.rint(3 * a), 0.51)

            stamp(l, t, r, b, braid)
        for y in (445, 526, 737):
            for x in (731, 810) if y == 737 else (732, 786):
                for v in (y - 18, y + 18) if y != 737 else (698, 776):
                    screw(x, v, 9)
        ring(771, 737, 32, 4, 1.18)
    elif name == "drum":
        # Round depressions behind the steel cage on the molded tank faces.
        for x in (105, 403):
            stamp(x - 16, 25, x + 16, 486, lambda u, v, x=x: -2.1 * rim(u - x, 10))
        for y in (154, 272, 388):
            stamp(18, y - 16, 494, y + 16, lambda u, v, y=y: -1.12 * rim(v - y, 11))
        for x in (46, 461):
            for top in (95, 179, 299):
                frame(x - 8, top, x + 8, top + 44, 7, 1.35)
        for radius in (104, 155, 201):
            ring(256, 768, radius, 6, 1.15)
        score(15, 519, 502, 1011, 0.52)
    elif name == "firewood":
        # Cleft end grain, checks and bark relief use the scanned cuts as dies.
        score(3, 23, 1019, 169, 0.79)
        score(853, 169, 1019, 1022, 0.82)
        score(3, 171, 637, 343, 0.87)
        score(126, 658, 478, 1019, 0.65)
        for x in (143, 170, 196, 223, 249, 276, 302, 329, 355, 382, 409, 435, 461):
            stamp(x - 9, 667, x + 9, 1013, lambda u, v, x=x: 0.68 * rim(abs(u - x) - 7, 2.2))
        for y in range(680, 1009, 45):
            stamp(129, y - 10, 313, y + 10, lambda u, v, y=y: 0.91 * rim(v - y, 5))
    elif name == "grill":
        for l, t, r, b in [
            (3, 790, 171, 1021),
            (297, 557, 458, 778),
            (458, 799, 619, 1021),
            (464, 361, 606, 567),
        ]:
            score(l, t, r, b, 0.61)
            frame(l + 12, t + 12, r - 12, b - 12, 6, 0.74)
        for l, t, r, b in [
            (74, 361, 158, 569),
            (217, 569, 288, 778),
            (74, 575, 145, 784),
            (464, 573, 606, 778),
        ]:
            frame(l + 11, t + 11, r - 11, b - 11, 5, 0.97)
            for y in (t + 22, b - 22):
                screw((l + r) // 2, y, 6)
        score(273, 353, 456, 554, 0.66)
        for y in (670, 721, 772):
            ring(246, y, 8, 2, 0.72)
    elif name == "lantern":
        for x, y, r in [(102, 175, 83), (306, 175, 83), (545, 204, 75), (861, 342, 75)]:
            ring(x, y, r, 4, 1.17)
            ring(x, y, r - 9, 3, 0.61)
        # Bamboo coils carry the paper shade. The central bottom chart spans
        # eight ribs, whereas the short taper strips each cover two or three.
        for t, b, r, n in [
            (442, 475, 734, 2),
            (487, 522, 759, 2),
            (534, 567, 842, 2),
            (579, 611, 871, 2),
            (623, 653, 920, 2),
            (665, 695, 947, 2),
            (707, 743, 979, 3),
            (755, 795, 995, 3),
            (807, 845, 997, 3),
            (857, 901, 999, 3),
            (913, 1018, 1018, 8),
        ]:
            stamp(
                6, t, r, b, lambda x, y, t=t, b=b, n=n: 0.56 * np.cos(2 * np.pi * (y - t) * n / (b - t))
            )
        frame(660, 216, 756, 424, 3, 0.48)
    elif name in ("laundry", "noren"):
        # Local V runs from hanging edge to hem except on the rotated curtains.
        if name == "laundry":
            panels = [
                (203, 854, 386, 1018, 0),
                (203, 679, 386, 842, 0),
                (51, 554, 159, 719, 0),
                (398, 854, 506, 1018, 0),
                (326, 524, 437, 667, 0),
                (203, 524, 314, 667, 0),
                (449, 527, 554, 667, 0),
                (398, 702, 503, 842, 0),
                (611, 733, 721, 842, 0),
                (613, 910, 724, 1018, 0),
                (515, 704, 599, 842, 0),
                (518, 881, 601, 1018, 0),
            ]
        else:
            panels = [
                (285, 655, 456, 1018, 0),
                (100, 655, 271, 1018, 0),
                (468, 660, 633, 1018, 2),
                (100, 476, 458, 641, 3),
                (701, 315, 871, 658, 0),
                (649, 673, 819, 1016, 0),
                (520, 299, 686, 647, 0),
                (101, 298, 449, 464, 1),
            ]
        for left, top, right, bottom, turn in panels:

            def cloth(x, y, l=left, t=top, r=right, b=bottom, turn=turn):
                u, v, width, height = (
                    (x - l, y - t, r - l, b - t),
                    (y - t, x - l, b - t, r - l),
                    (x - l, b - y, r - l, b - t),
                    (y - t, r - x, b - t, r - l),
                )[turn]
                # Different pin spacing and sag for each panel, with a sewn
                # fold on the sides and a second line at the bottom hem.
                phase = 0.036 * l + 0.017 * t
                a = u / width
                h = v / height
                fold = (1.08 - 0.54 * h) * np.cos(7 * np.pi * a + phase + 0.8 * np.sin(4 * h + phase))
                fold += 0.38 * np.sin(13 * np.pi * a + 0.014 * v + phase) * np.exp(-1.5 * h)
                hem = 0.49 * rim(height - v - 10 - 2 * np.cos(6 * a), 2.4) + 0.33 * rim(
                    np.minimum(u, width - u) - 6, 2
                )
                return (
                    fold
                    * bevel(7 - v, 8)
                    * bevel(v - height + 8, 9)
                    * bevel(7 - np.minimum(u, width - u), 8)
                    + hem
                )

            stamp(left, top, right, bottom, cloth)
        if name == "laundry":
            for x in (83, 159):
                for y in (752, 996):
                    screw(x, y, 7)
        else:
            for x in (23, 57):
                ring(x, 34, 13, 3, 0.76)
    elif name == "mirror":
        # Keep both optical face charts smooth. Rolled lip, gasket and fasteners
        # belong to the orange rear casing.
        ring(156, 702, 140, 4, 1.24)
        ring(156, 702, 82, 4, 0.94)
        for a in np.linspace(0, 2 * np.pi, 8, endpoint=False):
            screw(round(156 + 118 * np.cos(a)), round(702 + 118 * np.sin(a)), 6)
        for x in (364, 468, 571):
            frame(x - 35, 642, x + 35, 834, 8, 0.75)
        for y in (993, 1010):
            stamp(10, y - 6, 1014, y + 6, lambda u, v, y=y: 0.71 * rim(v - y, 3))
    elif name == "wheelie":
        for top in (394, 661):
            frame(679, top + 10, 896, top + 225, 17, -1.46)
            for x in (696, 879):
                for y in (top + 25, top + 210):
                    screw(x, y, 5)
        frame(382, 57, 517, 180, 12, 1.29)
        frame(417, 76, 482, 156, 5, -1.16)
        # The body panels rotate around the four sides in this unwrap.
        for l, r in ((284, 373), (400, 469), (499, 563)):
            frame(l, 446, r, 571, 10, -1.37)
        for l, r in ((33, 113), (140, 209), (236, 307)):
            frame(l, 835, r, 965, 10, -1.28)
        for x in (140, 232):
            frame(x - 5, 624, x + 5, 775, 4, 0.89)
        for y in (793, 889):
            frame(379, y - 5, 515, y + 5, 4, 0.93)
        for x in (386, 483):
            frame(x - 5, 444, x + 5, 571, 4, 0.95)
        for x in (126, 222):
            frame(x - 5, 825, x + 5, 974, 4, 0.88)
    else:
        raise ValueError(name)
    return surface


def bake(src, dst):
    data = src.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + length])
    raw = data[28 + length :]
    if len(doc["materials"]) != 1 or len(doc["textures"]) != 1 or "normalTexture" in doc["materials"][0]:
        raise ValueError(f"{src} must be an albedo-only source")
    color = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = color.get("byteOffset", 0)
    image = Image.open(io.BytesIO(raw[start : start + color["byteLength"]]))
    z = relief(src.name.split(".")[0], image)
    dy, dx = np.gradient(z)
    # UV V increases down the texture in Ironflare's derivative basis.
    normal = np.stack((-dx, -dy, np.ones_like(z)), axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    normal = normal.reshape(512, 2, 512, 2, 3).mean((1, 3))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    tex = Image.fromarray((normal * 127.5 + 128).clip(0, 255).astype(np.uint8))
    out = io.BytesIO()
    tex.save(out, "JPEG", quality=89, optimize=True, subsampling=0)
    doc["materials"][0]["normalTexture"] = {"index": len(doc["textures"])}
    doc["textures"].append({"source": len(doc["images"])})
    doc["images"].append({"bufferView": len(doc["bufferViews"]), "mimeType": "image/jpeg"})
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(raw), "byteLength": out.tell()})
    body = raw + out.getvalue()
    doc["buffers"][0]["byteLength"] = len(body)
    body += bytes(-len(body) % 4)
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    size = 28 + len(header) + len(body)
    dst.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, size, len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(body), b"BIN\0")
        + body
    )
    print(src.name, size - len(data), round(float(np.max(abs(normal[:, :, :2]))), 3))


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    if source.resolve() == target.resolve():
        raise ValueError("Keep original inputs separate")
    target.mkdir(parents=True, exist_ok=True)
    for stem in NAMES:
        filename = stem + ".hd.glb"
        bake(source / filename, target / filename)
