"""Bake Boardwalk's dunes, cliff strata, planted gardens and terrace lanes."""
from pathlib import Path
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
CIRCUITS = ROOT / 'src/shared/maps/circuits'


def smooth(a, b, field):
    f = np.clip((field - a) / (b - a), 0, 1)
    return f * f * (3 - 2 * f)


def mix(a, b, amount):
    a = np.asarray(a)
    return a + (np.asarray(b) - a) * np.clip(amount, 0, 1)[..., None]


def noise(x, z, spacing, seed):
    rng = np.random.default_rng(seed)
    lattice = rng.random((128, 128))
    u, v = x / spacing, z / spacing
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    u, v = smooth(0, 1, u - i), smooth(0, 1, v - j)
    def row(j):
        return lattice[j % 128, i % 128] * (1 - u) + lattice[j % 128, (i + 1) % 128] * u
    return row(j) * (1 - v) + row(j + 1) * v


def main():
    data = (CIRCUITS / 'coast_field.bin').read_bytes()
    _, count, half, step = struct.unpack_from('<4sIff', data)
    fields = np.frombuffer(data, '<f4', 2 * count * count, 16).reshape(2, count, count)
    h, road = fields
    axis = np.arange(count) * step - half
    x, z = np.meshgrid(axis, axis)
    patch = noise(x, z, 24, 12)
    grain = noise(x, z, 7, 17)
    streak = noise(x * 0.45 + z * 0.30, z * 1.7, 13, 23)
    dune = mix([152, 151, 102], [111, 128, 92], smooth(.20, .72, patch * .6 + grain * .4))
    sand = mix([177, 160, 128], [216, 201, 162], streak * .73 + grain * .27)
    beach = 1 - smooth(-178, -135, z + 8 * patch)
    land = mix(dune, sand, beach * (.45 + .55 * streak))
    tideline = 1 - smooth(-1, 2.8, h + (grain - .5) * .8)
    land = mix(land, [148, 141, 120], tideline * beach)
    parks = smooth(-10, 82, z)
    lawn = mix([107, 132, 93], [136, 148, 103], .18 + .42 * patch + .32 * streak)
    land = mix(land, lawn, parks)
    # Sedimentary chalk and flint emerge from the eastern and northern scarps.
    slope = np.hypot(*np.gradient(h, step))
    headland = np.maximum(smooth(125, 180, x), smooth(118, 164, z))
    strata = (np.sin(h * 2.1 + z * .047 + patch * 2.2) + 1) * .5
    chalk = mix([148, 143, 129], [213, 207, 177], .24 + .65 * strata)
    land = mix(land, chalk, headland * smooth(.12, .48, slope + .12 * (grain - .5)))
    # Gravel walks and service aprons between the curving drive and terraces.
    district = np.maximum((1 - smooth(34, 64, np.abs(z + 111))) * (1 - smooth(71, 112, np.abs(x))),
                          (1 - smooth(19, 49, np.abs(x + 137))) * (1 - smooth(46, 86, np.abs(z + 4))))
    apron = mix([154, 147, 129], [188, 179, 158], grain)
    footpath = 1 - smooth(1.6, 4.8, np.abs(road - 11.5 - patch * 5.4))
    land = mix(land, apron, district * (.28 + .72 * footpath))
    shoulder = (1 - smooth(1, 6 + 3 * patch, road))
    land = mix(land, mix([147, 138, 119], [185, 172, 143], grain), shoulder)
    land *= (.95 + .08 * grain)[..., None]
    (CIRCUITS / 'coast_ground.rgb').write_bytes(np.clip(np.rint(land), 0, 255).astype('u1').tobytes())


if __name__ == '__main__':
    main()
