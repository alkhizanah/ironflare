"""Bake the island kit's shared surface atlas and four terrain relief channels.

Pass the original material-layer export as --input. Outputs keep its accessor order, normals,
vertex order and count. The old parapet decals are omitted from its indices.
Static AO sidecars still address exactly the same vertices.
"""

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from surface_relief import shade as surface_relief
sys.path.insert(0, str(Path.home() / ".cache/battle/pylib"))
import etcpak

SIZE = 512
ATLAS_SIZE = (4 * SIZE, 2 * SIZE + SIZE // 2)
TILES = {
    "pave": (0, 0),
    "wall": (1, 0),
    "stone": (2, 0),
    "timber": (3, 0),
    "dado": (0, 1),
    "fresh_lime": (1, 1),
    "canvas": (2, 1),
    "trim": (3, 1),
    "olive": (0, 2),
    "needle": (1, 2),
    "bark": (2, 2),
    "crag": (3, 2),
    "clay": (0, 3),
    "sail": (1, 3),
    "millwall": (2, 3),
    "lane": (3, 3),
}
PLANTS = {"olive", "pine", "cypress", "bush", "rbush", "shrub", "basil", "geranium", "bougain", "lemon"}
COUNTRY = PLANTS | {"outcrop", "rock", "pot", "jar", "sack", "barrel", "chair", "kafe", "taverna"}
PARTS = (
    "quay",
    "swall",
    "stair",
    "block",
    "parapet",
    "boathouse",
    "cave1",
    "arch",
    "windmill",
    "parasol",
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
) + tuple(sorted(COUNTRY))


def raster(data):
    return Image.fromarray(np.clip(data, 0, 255).astype(np.uint8))


def chart(name):
    column, row = TILES[name]
    if row < 2:
        return column * SIZE, row * SIZE, SIZE, 6
    # Pots, leaves and sailcloth are smaller on screen than a whole facade.
    side = SIZE // 2
    return ((row - 2) * 4 + column) * side, 2 * SIZE, side, 3


def tile_crop(image, x, y):
    half = image.width // 2
    return image.crop(
        (x * half + 4, y * half + 4, (x + 1) * half - 4, (y + 1) * half - 4)
    ).resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def quilt_edge(texture, overlap):
    # Wrap a single photographic patch without a mirrored rosette in the centre.
    # Join the two borders along the path of least color error through the stones.
    source = np.asarray(texture, dtype=float)
    width = source.shape[1] - overlap
    left, right = source[:, :overlap], source[:, width:]
    error = ((left - right) ** 2).mean(axis=2)
    error[:, :3] = error[:, -3:] = 1e8
    accumulated = error[0].copy()
    previous = np.zeros(error.shape, dtype=int)
    for y in range(1, len(error)):
        costs = np.stack(
            [
                np.r_[np.inf, accumulated[:-1]],
                accumulated,
                np.r_[accumulated[1:], np.inf],
            ]
        )
        steps = costs.argmin(axis=0)
        previous[y] = np.arange(overlap) + steps - 1
        accumulated = error[y] + np.min(costs, axis=0)
    seam = np.empty(len(error), dtype=int)
    seam[-1] = np.argmin(accumulated)
    for y in range(len(error) - 1, 0, -1):
        seam[y - 1] = previous[y, seam[y]]
    weight = np.clip((seam[:, None] + 1.5 - np.arange(overlap)) / 3.0, 0, 1)[:, :, None]
    output = source[:, :width].copy()
    output[:, :overlap] = left * (1 - weight) + right * weight
    return output


def min_cut(error):
    total = error.copy()
    for y in range(1, len(total)):
        left = np.r_[np.inf, total[y - 1, :-1]]
        right = np.r_[total[y - 1, 1:], np.inf]
        total[y] += np.minimum(np.minimum(left, total[y - 1]), right)
    path = np.empty(len(total), dtype=int)
    path[-1] = np.argmin(total[-1])
    for y in range(len(total) - 2, -1, -1):
        x = path[y + 1]
        lo, hi = max(x - 1, 0), min(x + 2, total.shape[1])
        path[y] = lo + np.argmin(total[y, lo:hi])
    return (np.arange(total.shape[1])[None, :] >= path[:, None]).astype(float)


def synthesize(source, size, block, overlap, seed):
    rng = np.random.default_rng(seed)
    src = np.asarray(source, float)
    variants = [src, np.rot90(src, 1), np.rot90(src, 2), np.rot90(src, 3)]
    step = block - overlap
    count = (size - overlap + step - 1) // step
    side = count * step + overlap
    out = np.zeros((side, side, 3))
    for row in range(count):
        for col in range(count):
            y, x = row * step, col * step
            best = None
            for _ in range(160):
                v = variants[rng.integers(4)]
                sy = rng.integers(0, v.shape[0] - block)
                sx = rng.integers(0, v.shape[1] - block)
                patch = v[sy : sy + block, sx : sx + block]
                cost = 0.0
                if col:
                    cost += ((patch[:, :overlap] - out[y : y + block, x : x + overlap]) ** 2).mean()
                if row:
                    cost += ((patch[:overlap] - out[y : y + overlap, x : x + block]) ** 2).mean()
                if best is None or cost < best[0]:
                    best = (cost, patch)
            patch = best[1]
            mask = np.ones((block, block))
            if col:
                err = ((patch[:, :overlap] - out[y : y + block, x : x + overlap]) ** 2).sum(axis=2)
                mask[:, :overlap] *= min_cut(err)
            if row:
                err = ((patch[:overlap] - out[y : y + overlap, x : x + block]) ** 2).sum(axis=2)
                mask[:overlap] *= min_cut(err.T).T
            region = out[y : y + block, x : x + block]
            out[y : y + block, x : x + block] = region * (1 - mask[..., None]) + patch * mask[..., None]
    return out[:size, :size]


def limestone_slabs(pave, seed=23):
    small = pave.resize((318, 318), Image.Resampling.LANCZOS)
    field = synthesize(small, 600, 150, 34, seed)
    field = quilt_edge(field, 44)
    field = quilt_edge(field.transpose(1, 0, 2), 44).transpose(1, 0, 2)
    field = np.asarray(raster(field).resize((SIZE, SIZE), Image.Resampling.LANCZOS), float)
    grey = field.mean(axis=2, keepdims=True)
    field = grey + (field - grey) * 0.5
    field = (field - field.mean(axis=(0, 1))) * 1.02 + [167, 161, 150]
    return raster(field)


def lime_white(texture, tint=(0.995, 0.995, 0.985), chroma=0.32):
    rgb = np.asarray(texture, float)
    luma = (rgb @ np.array([0.3, 0.59, 0.11]))[..., None]
    hi = rgb.max(axis=2)
    lo = rgb.min(axis=2)
    sat = ((hi - lo) / np.maximum(hi, 1))[..., None]
    keep = np.clip((sat - 0.2) / 0.25, 0, 1) * 0.16 + chroma
    out = luma * np.array(tint) + (rgb - luma) * keep
    return raster(out)


def painted(base, pigment):
    texture = np.asarray(base, float)
    luminance = texture.mean(axis=2)
    return raster(np.array(pigment) * (luminance / np.median(luminance))[:, :, None])


def periodic(tile):
    strip = quilt_edge(tile, 52)
    return raster(quilt_edge(strip.transpose(1, 0, 2), 52).transpose(1, 0, 2))


def ground_atlas(out, meadow, path, rock):
    # The terrain shader already blends grass, soil, sand and rock at each pixel.
    # Encode the local Mediterranean equivalents in those same four channels.
    def relief(tile, gain, knee=None):
        image = periodic(tile).resize((384, 384), Image.Resampling.LANCZOS).convert("L")
        luma = np.asarray(image, float)
        offset = (luma - luma.mean()) * gain
        if knee is not None:
            offset = knee * np.tanh(offset / knee)
        return raster(128 + offset)

    grass, soil, stone = relief(meadow, 1.5, 34), relief(path, 2.35), relief(rock, 1.9)
    # Sandier tracks still expose pale inclusions in the packed earth.
    sand = Image.blend(soil, stone, 0.2)
    packed = Image.merge("RGBA", (grass, soil, sand, stone))
    packed.save(out / "islands_ground.png", optimize=True)
    etc_mips(out / "islands_ground.etc", packed, True)


def etc_mips(path, packed, alpha=False):
    levels = []
    mip = packed
    compress = etcpak.compress_etc2_rgba if alpha else etcpak.compress_etc2_rgb
    while min(mip.size) >= 4:
        # ETC2 stores complete 4x4 blocks even at a partial image edge.
        # The DFE2 header retains the real GL dimensions of each mip.
        rgba = np.asarray(mip.convert("RGBA"))
        blocks = np.pad(rgba, ((0, -mip.height % 4), (0, -mip.width % 4), (0, 0)), mode="edge")
        levels.append(compress(blocks.tobytes(), blocks.shape[1], blocks.shape[0]))
        mip = mip.resize((mip.width // 2, mip.height // 2), Image.Resampling.BOX)
    with path.open("wb") as f:
        f.write(b"DFE2" + struct.pack("<HHBB", *packed.size, len(levels), int(alpha)))
        for level in levels:
            f.write(struct.pack("<I", len(level)) + level)


def opening_charts(trim, louver):
    # Spare rectangles of the coping tile, outside the stair returns, the
    # boat shed vault and the flower chart. Keep a gutter at every mip.
    sky = HERE.parents[2] / "src/client/assets/sky/islands_cumulus.jpg"
    with Image.open(sky) as source:
        reflected = source.crop((2990, 462, 3350, 920)).resize((128, 224), Image.Resampling.LANCZOS)
    y, x = np.mgrid[:224, :128]
    sky_light = np.asarray(reflected, float) - [114, 144, 192]
    # The sky is reflected above a dark interior. Recess shade wraps around
    # the sash, with a thin line of light catching the bottom of the pane.
    fade = np.clip((194 - y + 0.19 * x) / 89, 0, 1)
    glass = [35, 53, 64] + fade[:, :, None] * ([29, 48, 61] + sky_light * 0.44)
    edge = np.minimum.reduce([x, 127 - x, y * 0.5, 223 - y])
    glass *= 1 - 0.48 * np.exp(-edge[:, :, None] / 5)
    glass[219:221] += [22, 30, 32]
    # A neutral louvre carries olive, teal and ochre paint from the mesh.
    slats = louver.resize((88, 160), Image.Resampling.LANCZOS).convert("L")
    shade = np.asarray(slats, float)
    shade = raster(184 + 77 * np.tanh((shade - shade.mean()) / 41))
    for image, x, y in ((raster(glass), 348, 174), (shade.transpose(Image.Transpose.ROTATE_90), 160, 400)):
        border = np.pad(np.asarray(image.convert("RGB")), ((8, 8), (8, 8), (0, 0)), mode="edge")
        trim.paste(Image.fromarray(border), (x - 8, y - 8))


def vein_chart():
    """Leaf and bougainvillea pigment in the old olive swatch.

    The crease and lateral veins follow the mesh's root-to-tip UV axis.
    Both halves keep eight pixels of clearance before the first mip.
    """
    y, x = np.mgrid[:256, :128]
    t = np.clip((y - 12) / 230, 0, 1)
    mid = (x - 64) / 54 + 0.03 * np.sin(t * 7)
    d = abs(mid)
    line = np.exp(-np.square(mid * (27 + 18 * t)))
    arc = (t - d * 0.27 - 0.08 * d * d + 0.035 * np.sin(mid * 4)) * 6
    veins = np.exp(-np.square((arc - np.rint(arc)) * 11)) * np.clip(1 - 0.76 * d, 0, 1)
    fibre = np.sin(mid * 76 + 5 * np.sin(t * 8 + mid)) + np.sin(arc * 37 + 5 * mid)
    grain = np.random.default_rng(106).normal(0, 2.0, t.shape)
    relief = 0.86 + 0.16 * t + 0.047 * np.cos(arc * 6.283) + 0.014 * fibre
    leaf = relief[:, :, None] * [89, 127, 64] + grain[:, :, None]
    leaf += (line * (1 - t * 0.68) + veins * 0.38)[:, :, None] * [57, 53, 28]
    bract = relief[:, :, None] * [239, 54, 126] + grain[:, :, None]
    bract += (line * 0.52 + veins * 0.36 + t * 0.38)[:, :, None] * [45, 69, 71]
    for a, b in ((61, 44), (68, 50), (62, 53)):
        dist = np.hypot(x - a, (y - b) * 0.66)
        bract[dist < 3.3] = [249, 234, 194]
        bract[dist < 1.2] = [255, 186, 74]
    return raster(np.concatenate((leaf, bract), axis=1))


def atlas(out, *, ground=True, receiver=None):
    sheet = Image.open(HERE / "harbour_surfaces.jpg").convert("RGB")
    pave, lime, stone, wood = (
        tile_crop(sheet, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))
    )
    # Broad cool slabs and irregular pale joints survive the mip levels on the A21s.
    pavement = limestone_slabs(pave)
    wall = lime_white(lime)
    detail_sheet = Image.open(HERE / "harbour_details.jpg").convert("RGB")
    door, louver, fresh_lime, vine = (
        tile_crop(detail_sheet, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))
    )
    fresh_lime = lime_white(fresh_lime)
    dado = wall.copy()
    pigment = painted(wall, (65, 111, 135))
    # The protective wash stops at a hand-painted line near the foundation.
    dado.paste(pigment.crop((0, 453, 512, 512)), (0, 453))
    craft = Image.open(HERE / "craft.jpg").convert("RGB")
    needle, bark, clay, sail = (
        tile_crop(craft, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))
    )
    canvas = painted(sail, (213, 200, 169))
    little = Image.new("RGB", (512, 512))
    for sub, at in [
        (door, (0, 0)),
        (louver, (256, 0)),
        (vine if receiver is None else receiver, (0, 256)),
        (canvas, (256, 256)),
    ]:
        cut = sub.resize((246, 246), Image.Resampling.LANCZOS)
        if at in ((0, 0), (256, 0)):
            cut = Image.fromarray(surface_relief(cut, depth=18, radius=6))
        little.paste(
            Image.fromarray(
                np.pad(np.asarray(cut), ((5, 5), (5, 5), (0, 0)), mode="edge")
            ),
            at,
        )
    canvas = little
    trim = painted(lime, (214, 208, 194))
    # Pack the folds of a small flowering cluster in the unused middle of the
    # coping chart. Its brightness modulates each vine's own vertex pigment.
    petals = np.asarray(vine.crop((4, 4, 164, 164)).convert("L"), float)
    folds = np.clip(212 + 1.95 * (petals - np.mean(petals)), 65, 255)
    trim.paste(raster(folds).convert("RGB"), (160, 218))
    if receiver is not None:
        # A cropped spray, with no plaster behind it. The full-colour chart
        # is sampled by the 3D bracts. It replaces their old grey modulation.
        bracts = np.asarray(vine.crop((5, 5, 166, 125)).resize((160, 160), Image.Resampling.LANCZOS), float)
        # Fill gaps in the harvest with another fold from this same crop.
        fill = np.clip((bracts[:, :, 1] - bracts[:, :, 0] + 42) / 52, 0, .74)[:, :, None]
        bracts = bracts * (1 - fill) + bracts[::-1, ::-1] * fill
        trim.paste(raster(bracts * [1.16, 1.23, 1.20] + [16, 15, 18]), (160, 218))
    opening_charts(trim, louver)
    # Reserve a white texel patch for the kit's existing vertex pigments.
    trim.paste((255, 255, 255), (472, 472, 512, 512))
    landscape = Image.open(HERE / "landscape.jpg").convert("RGB")
    meadow, path, olive, crag = (
        tile_crop(landscape, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))
    )
    # Exposed stone follows the foot of the old mill's cylindrical drum.
    millwall = wall.copy()
    exposed = np.asarray(crag.resize((512, 170), Image.Resampling.LANCZOS), float)
    y, x = np.mgrid[:170, :512]
    lip = 82 + 9 * np.sin(x * 0.034) + 14 * np.sin(x * 0.010 + 1)
    blend = np.clip((y - lip) / 13 + (exposed.mean(axis=2) - 145) / 105, 0, 1)
    plaster = np.asarray(wall, float)[-170:]
    mask = blend[:, :, None]
    millwall.paste(raster(exposed * mask + plaster * (1 - mask)), (0, 342))
    # Keep the bordered lane chart for earlier prop exports.
    lane = raster(np.asarray(pavement.resize((512, 512)), float) * [1.05, 1.02, 0.94])
    chalk = painted(crag, (189, 183, 163))
    for x in (0, 486):
        lane.paste(chalk.crop((x, 0, x + 26, 512)), (x, 0))
    # Keep a little reflected sky in the silver olive leaves and lift the
    # black recesses of the cypress photograph for the game's lit canopy.
    olive_color = np.asarray(periodic(olive), float)
    olive_patch = raster((olive_color - olive_color.mean(axis=(0, 1))) * 0.75 + [105, 119, 87])
    olive_patch = olive_patch.resize((256, 256), Image.Resampling.LANCZOS)
    olive = Image.fromarray(np.tile(np.asarray(olive_patch), (2, 2, 1))) if receiver is None else vein_chart()
    needle = np.asarray(needle, float)
    needle_grey = needle.mean(axis=2, keepdims=True)
    needle = raster((needle_grey + (needle - needle_grey) * 0.78) * 0.81 + [24, 26, 19])
    bark = raster(np.asarray(bark, float) * 0.82 + [20, 24, 22])
    sail = raster(np.asarray(sail, float) * 0.73 + [62, 66, 70])
    tiles = dict(
        pave=pavement,
        wall=wall,
        stone=stone,
        timber=wood,
        dado=dado,
        fresh_lime=fresh_lime,
        canvas=canvas,
        trim=trim,
        olive=olive, needle=needle, bark=bark, crag=crag, clay=clay, sail=sail,
        millwall=millwall, lane=lane,
    )
    packed = Image.new("RGB", ATLAS_SIZE)
    for name, tile in tiles.items():
        x, y, side, pad = chart(name)
        # Extend each edge, protecting the chart's mip chain from unrelated material colors.
        clean = tile.resize((side - 2 * pad, side - 2 * pad), Image.Resampling.LANCZOS)
        if name in {"pave", "stone", "timber", "clay", "bark", "crag", "millwall", "lane"}:
            clean = Image.fromarray(surface_relief(clean, depth=22, radius=7))
        elif name in {"wall", "fresh_lime", "dado"}:
            clean = Image.fromarray(surface_relief(clean, depth=9, radius=4, strength=0.48))
        padded = Image.fromarray(
            np.pad(np.asarray(clean), ((pad, pad), (pad, pad), (0, 0)), mode="edge")
        )
        packed.paste(padded, (x, y))
    out.mkdir(parents=True, exist_ok=True)
    packed.save(out / "islands_harbour.jpg", quality=94, subsampling=0, optimize=True)
    etc_mips(out / "islands_harbour.etc", packed)
    if ground:
        ground_atlas(out, meadow, path, crag)


def water_tile(destination):
    # Periodic crossing wave trains. Bake the signed slope once, then sample the
    # slope at two moving scales for grazing reflection and shallow caustics.
    y, x = np.mgrid[0:256, 0:256] * (2.0 * np.pi / 256)
    # Bend short wind ripples around broad crossing swells. Integer wave
    # numbers keep both edges continuous on the 20 m repeat. The older three
    # straight crests repeated every few metres across the entire bay.
    swell = 1.15 * np.sin(2 * x + y) + 0.82 * np.cos(x - 2 * y + 1.1)
    cross = 0.95 * np.sin(x + 3 * y + 2.4) + 0.55 * np.cos(3 * x - y)
    slope = (
        0.31 * np.cos(12 * x + 6 * y + 3.1 * swell + 1.4 * cross)
        + 0.22 * np.cos(8 * x + 11 * y + 2.0 * cross)
        + 0.16 * np.cos(17 * x + 8 * y - 2.3 * swell)
        + 0.12 * np.cos(10 * x - 15 * y + 1.7 * cross)
        + 0.11 * np.cos(6 * x + 4 * y + 1.4 * swell)
        + 0.08 * np.cos(22 * x + 13 * y - 0.9 * cross)
    )
    slope = np.tanh(slope * 1.65)
    destination.write_bytes(
        np.rint(127.5 + 127.5 * np.clip(slope, -1, 1)).astype(np.uint8).tobytes()
    )


def components(indices, count):
    parents = list(range(count))

    def root(a):
        while parents[a] != a:
            parents[a] = parents[parents[a]]
            a = parents[a]
        return a

    for a, b, c in indices.astype(int).reshape(-1, 3).tolist():
        parents[root(b)] = root(a)
        parents[root(c)] = root(a)
    groups = {}
    for i in range(count):
        groups.setdefault(root(i), []).append(i)
    return [np.asarray(g) for g in groups.values()]


def accessor(doc, data, offset, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    dtype = np.dtype(
        {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[
            a["componentType"]
        ]
    )
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    return np.ndarray(
        (a["count"], width),
        dtype=dtype,
        buffer=data,
        offset=offset + v.get("byteOffset", 0) + a.get("byteOffset", 0),
        strides=(v.get("byteStride", width * dtype.itemsize), dtype.itemsize),
    )


def surface(name, pts, n, color, layer):
    flat = abs(n[1]) > 0.74
    # Above this roof the cube1p recipe builds only the timber pergola and
    # its bougainvillea. Its lavender bracts used the same layer as plaster.
    if name == "cube1p" and pts[:, 1].min() > 3.7:
        if color[0] > color[1] * 1.18 and color[2] > color[1] * 1.06:
            return "petals"
        if color[1] > max(color[0] * 1.06, color[2] * 1.10):
            return "olive"
        return "neutral"
    if name in PLANTS:
        if layer == 18:
            return "clay"
        flower = name in ("bougain", "geranium") and color[0] > color[1] * 1.18
        if flower:
            return "petals"
        if layer == 64:
            return "neutral"
        if layer == 11:
            return "bark"
        return "needle" if name in ("cypress", "pine") else "olive"
    if name in ("rock", "outcrop"):
        return "crag" if layer == 24 else "neutral"
    if name in ("pot", "jar"):
        return "clay" if layer == 18 else "neutral"
    if name == "sack":
        return "sail"
    if name in ("kafe", "taverna", "chair", "barrel", "crates"):
        if layer == 4:
            return "bark" if name == "barrel" else "timber"
        return "sail" if name != "barrel" and layer == 3 and min(color) > 150 else "neutral"
    if name == "windmill":
        if pts[:, 2].mean() > 3.0 and layer == 30:
            return "sail"
        if layer == 30 and not flat and color.mean() > 120 and pts[:, 1].mean() < 7:
            return "millwall"
        if layer == 4:
            return "bark"
    if name == "quay":
        if flat and pts[:, 1].max() > -0.04 and n[1] > 0:
            return "pave"
        return "stone" if layer != 4 else "neutral"
    if name == "block" and n[1] > 0.74 and pts[:, 1].max() > -0.04:
        return "pave"
    if name == "stair":
        if layer in (4, 14):
            return "neutral"
        if n[1] > 0.74:
            if pts[:, 1].min() > 4.18:
                return "trim"
            if np.ptp(pts[:, 0]) > 2.4 and np.ptp(pts[:, 2]) < 0.6:
                return "pave"
        return "stone"
    if name in ("block", "swall") and not flat:
        return "stone"
    if name == "parasol":
        return "canvas" if abs(n[1]) > 0.18 and pts[:, 1].mean() > 0.7 else "neutral"
    if flat and layer in (14, 30) and n[1] > 0:
        return "trim"
    if color[2] > color[0] * 1.19 and color[2] > color[1] * 1.02:
        if not flat and np.ptp(pts[:, 1]) > 1.43 and pts[:, 1].min() < 0.5:
            return "door"
        if not flat and 0.4 < np.ptp(pts[:, 1]) < 1.6 and max(color) > 78:
            return "louver"
        return "timber" if max(color) > 74 else "neutral"
    if layer in (24, 14) and name != "cave1":
        return "stone"
    if layer == 30 and np.mean(color) > 90 and not flat:
        if name in ("cube1p", "cube2c") and (n[2] < -0.7 or n[0] > 0.7):
            return "vine"
        if (name == "boathouse" and abs(n[2]) > 0.8) or (
            name == "cube1b" and n[0] < -0.7
        ):
            return "fresh_lime"
        return (
            "dado"
            if name in ("cube1", "cube2b", "cave1", "cube1p", "boathouse")
            else "wall"
        )
    return "neutral"


def patch_uv(projected, metres):
    # Fit even the largest LOD facet within its chart. For smaller pieces take
    # a metre-scaled patch, distributing origins over the image.
    span = np.ptp(projected)
    width = max(metres, span)
    origin = (projected.mean() / metres) % 1
    return (projected - projected.min()) / width + origin * (1 - span / width)


def paint_mesh(src, dst, name):
    data = bytearray(src.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + length])
    mesh = doc["meshes"][0]["primitives"][0]
    a = mesh["attributes"]
    offset = 28 + length

    def att(key):
        return accessor(doc, data, offset, a[key])

    pos = att("POSITION").astype(float)
    node = doc["nodes"][0]
    if doc["accessors"][a["POSITION"]].get("normalized"):
        pos /= np.iinfo(att("POSITION").dtype).max
    pos = pos * np.array(node.get("scale", [1, 1, 1])) + np.array(
        node.get("translation", [0, 0, 0])
    )
    normals = att("NORMAL").astype(float)
    rgb, uv = att("COLOR_0"), att("TEXCOORD_0")
    tris = accessor(doc, data, offset, mesh["indices"])
    for group in components(tris, len(pos)):
        pts = pos[group]
        inp = rgb[group, :3].astype(float)
        c = inp.mean(axis=0)
        n = normals[group].mean(0)
        n /= max(np.linalg.norm(n), 1e-6)
        encoded = round(float(np.median(rgb[group, 3])) * 64 / 255)
        layer = encoded // 2 if not encoded % 2 else 32 + encoded // 2
        mat = surface(name, pts, n, c, layer)
        axis = 0 if abs(n[2]) >= abs(n[0]) else 2
        side = pts[:, axis]
        tile = mat
        if mat == "neutral":
            tile = "trim"
            u = np.full(len(pts), 0.975)
            v = u
        elif mat == "petals":
            tile = "trim"
            horizontal = pts[:, 0] if abs(n[1]) > 0.75 else side
            vertical = pts[:, 2] if abs(n[1]) > 0.75 else pts[:, 1]
            u = (165 + 150 * patch_uv(horizontal, 0.25)) / SIZE
            v = (223 + 150 * patch_uv(vertical, 0.25)) / SIZE
        elif mat == "pave" and name == "stair":
            # Cover the whole flight including the overhanging tread noses.
            u = pts[:, 0] / 4.5 + 0.5
            v = (pts[:, 2] + 0.05) / 4.5
        elif mat == "pave":
            u = (pts[:, 0] + 2.20) / 4.40
            v = (pts[:, 2] + 2.20) / 4.40
        elif name == "stair" and mat == "stone":
            # Project the inner walls and risers continuously across the
            # flight. Depth starts at the foot instead of the kit origin.
            u = (side + (2.26 if axis == 0 else 0.05)) / 4.52
            v = (4.32 - pts[:, 1]) / 5.32
        elif mat == "millwall":
            # A mirrored longitude is continuous even on the single connected
            # ring at the lowest LOD, without a UV split or a stretched seam.
            radius = np.maximum(np.hypot(pts[:, 0], pts[:, 2]), 0.001)
            u = np.arccos(np.clip(pts[:, 0] / radius, -1, 1)) / np.pi
            v = 1 - (pts[:, 1] - 0.2) / 6.7
        elif mat == "clay":
            u = patch_uv(side, 0.65)
            height = pos[:, 1].max() if name in ("pot", "jar") else 0.45
            v = 1 - pts[:, 1] / max(0.4, height)
        elif mat in ("olive", "needle", "bark", "sail", "crag"):
            metres = {"olive": 1.2, "needle": 1.1, "bark": 1.15, "sail": 2.4, "crag": 2.6}[mat]
            if mat in ("olive", "needle"):
                # The kit's projection is already split at its steep sides.
                # Preserve those charts so lower branches do not stretch.
                authored = uv[group].astype(float) * (64.0 / 65535)
                horizontal, vertical = authored.T * (0.8 if mat == "olive" else 0.5)
            else:
                vertical = pts[:, 2 if abs(n[1]) > 0.78 else 1]
                horizontal = pts[:, 0] if abs(n[1]) > 0.78 else side
            u = patch_uv(horizontal, metres)
            v = 1 - patch_uv(vertical, metres)
        elif mat == "canvas":
            u = pts[:, 0] / 3 + 0.5
            v = pts[:, 2] / 3 + 0.5
        elif mat == "trim" and name == "stair":
            # Keep an even scale along the coping and across its narrow top.
            u = 0.04 + (np.abs(pts[:, 0]) - 1.25) / 4.5
            v = (pts[:, 2] + 0.05) / 4.5
        elif mat == "trim":
            u = pts[:, 0] / 4.5 + 0.5
            v = pts[:, 2] / 4.5 + 0.5
            # Sample the cut stone along the top of the coping.
            v = v * 0.16 + 0.04
        elif mat in ("door", "louver"):
            u = (side - side.min()) / max(0.12, np.ptp(side))
            v = 1 - (pts[:, 1] - pts[:, 1].min()) / max(0.18, np.ptp(pts[:, 1]))
        elif mat == "timber":
            u = (side - side.min()) / max(0.6, np.ptp(side))
            v = 1 - (pts[:, 1] - pts[:, 1].min()) / max(2.3, np.ptp(pts[:, 1]))
        else:
            width = 8.8 if name == "boathouse" and axis == 2 else 4.5
            u = side / width + 0.5
            if mat == "stone":
                lo = -1.92 if name == "quay" else min(0, pts[:, 1].min())
                v = 1 - (pts[:, 1] - lo) / max(1.92, pts[:, 1].max() - lo)
            else:
                # This vault reaches the ridge; the house chart stops below
                # its rooftop fixtures. Stretching the final texel up the
                # rounded gable left a streak across the new lime plaster.
                height = float(pos[:, 1].max())
                v = 1 - pts[:, 1] / max(3.3, height if name == "boathouse" else height - 0.9)
        if mat in ("door", "louver", "vine", "canvas"):
            cx, cy = {
                "door": (0, 0),
                "louver": (1, 0),
                "vine": (0, 1),
                "canvas": (1, 1),
            }[mat]
            tile = "canvas"
            u = (cx + 0.022 + 0.956 * np.clip(u, 0, 1)) * 0.5
            v = (cy + 0.022 + 0.956 * np.clip(v, 0, 1)) * 0.5
        x, y, side, pad = chart(tile)
        span = side - 2 * pad - 1
        uv[group, 0] = np.round(
            (x + pad + 0.5 + np.clip(u, 0, 1) * span) / ATLAS_SIZE[0] * 65535
        )
        uv[group, 1] = np.round(
            (y + pad + 0.5 + np.clip(v, 0, 1) * span) / ATLAS_SIZE[1] * 65535
        )
        if mat not in ("neutral", "petals"):
            # Carry the source's local occlusion through the painted material instead of its old pigment.
            reference = {
                "pave": 181,
                "stone": 178,
                "timber": 128,
                "trim": 218,
                "dado": 224,
                "wall": 224,
                "fresh_lime": 224,
                "canvas": 180,
                "vine": 224,
                "louver": 128,
                "door": 120,
                "olive": 91, "needle": 90, "bark": 106, "crag": 136,
                "clay": 122, "sail": 185, "millwall": 224,
            }[mat]
            lum = inp @ np.array([0.22, 0.61, 0.17])
            brightness = np.clip(0.67 + 0.33 * lum / reference, 0.54, 1)
            rgb[group, :3] = np.round(255 * brightness[:, None]).astype(np.uint8)
            if mat in ("olive", "needle"):
                # Preserve the low-poly artist's crown shading and leaf pigments;
                # the old near-black paint would double the new leaf shadows.
                tint = np.clip(inp / reference, 0.38, 1.35)
                rgb[group, :3] = np.rint(255 * np.clip(0.54 + 0.40 * tint, 0.50, 1))
        rgb[group, 3] = 255
    if name == "parapet":
        # Old material-layer exports carry eight triangular wall decals. Keep
        # all vertex slots for their baked AO, but omit those faces from draws.
        faces = tris.reshape(-1, 3)
        heights = pos[faces, 1]
        decals = np.isclose(heights.min(axis=1), 0.38, atol=0.0001) & np.isclose(
            heights.max(axis=1), 0.62, atol=0.0001
        )
        if decals.any():
            keep = faces[~decals].ravel()
            tris[:len(keep), 0] = keep
            doc["accessors"][mesh["indices"]]["count"] = len(keep)
            header = json.dumps(doc, separators=(",", ":")).encode()
            header += b" " * (-len(header) % 4)
            body = data[20 + length:]
            total = 20 + len(header) + len(body)
            data = struct.pack("<4sIII4s", b"glTF", 2, total, len(header), b"JSON") + header + body
    dst.write_bytes(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--textures", type=Path, required=True)
    opts = ap.parse_args()
    if opts.input.resolve() == opts.output.resolve():
        ap.error(
            "Use distinct input and output directories to retain the source material data."
        )
    opts.output.mkdir(parents=True, exist_ok=True)
    atlas(opts.textures)
    water_tile(HERE.parents[2] / "src/client/baked/harbour_water.r8")
    for name in PARTS:
        for f in sorted(opts.input.glob(name + ".*.glb")) + [
            opts.input / (name + ".glb")
        ]:
            if f.is_file():
                paint_mesh(f, opts.output / f.name, name)


if __name__ == "__main__":
    main()
