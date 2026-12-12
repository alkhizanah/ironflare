"""Bake the Forest Camp racing valley pigment against the shipped elevation and road masks."""
from pathlib import Path
import struct

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
MAP = ROOT / "src/shared/maps"
SIZE = 512


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t[..., None]


def terrain_paint():
    source = (MAP / "forest_race_field.bin").read_bytes()
    _, n, half, _ = struct.unpack_from("<4sIff", source)
    field = np.frombuffer(source, "<f4", count=2 * n * n, offset=16).reshape(2, n, n)
    axis = np.linspace(-half, half, SIZE)
    x, z = np.meshgrid(axis, axis)
    height, edge = [np.asarray(Image.fromarray(f).resize((SIZE, SIZE), Image.Resampling.BILINEAR))
                    for f in field]
    gz, gx = np.gradient(height, axis[1] - axis[0])
    slope = np.hypot(gx, gz)
    rng = np.random.default_rng(731)
    def noise(size):
        grid = Image.fromarray(rng.uniform(-1, 1, (size, size)).astype('float32'))
        return np.asarray(grid.resize((SIZE, SIZE), Image.Resampling.BICUBIC))
    broad, roll, fine = noise(12), noise(30), noise(85)
    s = Image.open(Path(__file__).with_name("forest_ground_materials.jpg")).convert("RGB")
    w, h = s.size
    def surface(col, row, repeat, tint, angle):
        crop = s.crop((col * w // 2 + 2, row * h // 2 + 2, (col + 1) * w // 2 - 2,
                       (row + 1) * h // 2 - 2))
        # Overlap the ends of the swatch to preserve the strike of bedrock
        # across repeats. Sample a footprint-sized mip to suppress aliasing.
        crop = crop.resize((int(repeat), int(repeat)), Image.Resampling.LANCZOS)
        tile = np.asarray(crop, dtype=float)
        band = max(3, len(tile) // 6)
        ramp = np.linspace(0, 1, band)[None, :, None]
        for axis in (0, 1):
            wrapped = np.swapaxes(tile, axis, 1)
            start = wrapped[:, -band:] * (1 - ramp) + wrapped[:, :band] * ramp
            tile = np.swapaxes(np.concatenate([start, wrapped[:, band:-band]], axis=1), axis, 1)
        tile += np.asarray(tint) - tile.mean(axis=(0, 1))
        tx = (x * np.cos(angle) + z * np.sin(angle) + 3.1 * roll + .32 * height) / repeat
        tz = (z * np.cos(angle) - x * np.sin(angle) + 2.4 * broad - .70 * height) / repeat
        tu, tv = [(np.mod(t, 1) * len(tile)).astype(int) for t in (tx, tz)]
        return tile[tv, tu]
    moss = surface(1, 0, 27, [66, 86, 56], .33)
    meadow = surface(0, 1, 39, [117, 128, 76], -.59)
    granite = surface(0, 0, 57, [121, 127, 117], .14)
    shingle = surface(1, 1, 25, [115, 113, 97], -.28)
    # The left side of the crest enters a granite cutting. A second outcrop
    # wraps the lookout headland, and a shorter one follows the far lake bank.
    def ellipse(cx, cz, rx, rz):
        return 1 - smooth(.52, 1, ((x - cx) / rx)**2 + ((z - cz) / rz)**2)
    crest = ellipse(216, 41, 87, 145)
    cape = ellipse(-159, 139, 82, 81)
    far_bank = ellipse(8, 36, 103, 80)
    deposit = np.maximum.reduce([crest, cape, far_bank * .78])
    bedding = np.sin(height * .22 + x * .047 - z * .027 + .5 * broad)
    ledge = smooth(.22, .57, slope + .26 * deposit + .10 * bedding + .065 * roll)
    ledge *= .66 + .34 * deposit
    granite += (8 * bedding + 4 * roll)[..., None]
    # Broad dry shoulders, and moss on the shaded, incised sides of the valley.
    flood = ellipse(-68, -143, 128, 53)
    meadow_mask = smooth(-.14, .64, .49 * broad + .33 * roll + .24 - slope * .29)
    meadow_mask = np.maximum(meadow_mask * .80, flood * smooth(.85, .08, slope))
    floor = mix(moss, meadow, meadow_mask)
    bracken = ellipse(-223, -12, 77, 146) * smooth(-.22, .49, .5 * roll + .38 * broad)
    floor += bracken[..., None] * [22, 5, -6]
    floor = mix(floor, granite, ledge)
    shore = (1 - smooth(.0, 1.65, height + .40 * fine)) * smooth(-.85, .0, height)
    floor = mix(floor, shingle * .79, shore * .88)
    # The two paths to the start terraces follow the dry banks of the raised streams.
    station = -143.4 - .075 * (x + 92.8)
    terrace = np.minimum(abs(z - station - 32 + 2.4 * np.sin(x / 20)),
                         abs(z - station + 29 + 2.0 * np.cos(x / 16)))
    trail = (1 - smooth(.72, 2.0, terrace + .34 * fine)) * ellipse(-62, -144, 71, 78)
    service = abs(x + 220 - 10.7 * np.sin((z + 63) / 27))
    trail = np.maximum(trail, (1 - smooth(.72, 2.2, service + .35 * fine)) *
                       ellipse(-218, -52, 45, 26) * smooth(8, 12, edge))
    floor = mix(floor, shingle * [1.08, .99, .82], trail * .69)
    verge = 1 - smooth(.75, 3.15 + roll * .69, edge)
    floor = mix(floor, shingle * [.91, .89, .84], verge)
    floor = mix(floor, np.full_like(floor, [74, 77, 76]), 1 - smooth(-1.25, .51, edge))
    image = Image.fromarray(np.uint8(np.clip(floor, 0, 255)))
    # A single indexed pigment field keeps the half-kilometre landscape small.
    indexed = image.quantize(colors=256, dither=Image.Dither.NONE)
    (MAP / "forest_race_ground.idx").write_bytes(b"FGP\0" + bytes(indexed.getpalette()) + indexed.tobytes())


if __name__ == "__main__":
    terrain_paint()
