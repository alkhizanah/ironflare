"""Bake the Construction site's 2.38 m repeating ground-detail tile."""
import io
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import etc_mips

N = 1024
K = N / 256
ROOT = Path(__file__).resolve().parents[3]
PHOTO = {3: "92294604686384a4b883c43b25f786e17aaa6ddf", 4: "e64407412454f291e8c27bcfcce0472ff0451715"}
rng = np.random.default_rng(435)
yy, xx = np.mgrid[:N, :N]


def field(sx, sy):
    f = np.fft.fftfreq(N) * (2*np.pi)
    kernel = np.exp(-.5 * ((f[None, :]*sx)**2 + (f[:, None]*sy)**2))
    a = np.fft.ifft2(np.fft.fft2(rng.normal(size=(N, N))) * kernel).real
    return a / a.std()


def chips(count, scale):
    # Four-sided fragments half-buried in the substrate, including wraparound
    # fragments touching the map boundary. The lower rim remains in shadow.
    im = Image.new("L", (N, N), 128)
    draw = ImageDraw.Draw(im)
    for _ in range(count):
        x, y = rng.integers(N, size=2)
        angles = np.sort(rng.uniform(0, 2*np.pi, size=5))
        length = scale*rng.uniform(.50, 1.3)
        offsets = [(int(length*np.cos(a)), int(.63*length*np.sin(a))) for a in angles]
        shade = int(rng.choice([81, 104, 151, 172, 190]))
        for dx in ({0, N} if x < length else {0, -N} if x+length >= N else {0}):
            for dy in ({0, N} if y < length else {0, -N} if y+length+1 >= N else {0}):
                points = [(x+dx+i, y+dy+j) for i, j in offsets]
                draw.polygon([(i, j+1) for i, j in points], fill=91)
                draw.polygon(points, fill=shade)
    return np.asarray(im, float)-128


def stroke(draw, points, width, tone):
    for dx in (-N, 0, N):
        for dy in (-N, 0, N):
            draw.line([(x+dx, y+dy) for x, y in points], fill=tone, width=width, joint="curve")


def fissures():
    walk = np.random.default_rng(88)
    gap, lip = Image.new("L", (N, N), 0), Image.new("L", (N, N), 0)
    cut, edge = ImageDraw.Draw(gap), ImageDraw.Draw(lip)

    def run(x, y, heading, steps, width):
        points = [(x, y)]
        bend = 0

        for _ in range(steps):
            bend = .55*bend + walk.normal(0, .30)
            x, y = x + 13*np.cos(heading+bend), y + 13*np.sin(heading+bend)
            points.append((x, y))

        for i in range(0, steps, 3):
            part = points[i:i+4]
            taper = max(2, round(width*(1 - .6*i/steps)*walk.uniform(.75, 1.2)))
            stroke(edge, [(a+3, b+3) for a, b in part], taper+4, 190)
            stroke(cut, part, taper, int(walk.uniform(190, 255)))

        return points

    trunk = run(.06*N, .31*N, .22, 58, 6)
    run(*trunk[27], 1.2, 22, 4)
    run(.66*N, .86*N, -2.2, 17, 4)

    return np.asarray(gap, float)/255, np.asarray(lip, float)/255


def joint():
    # One sawn control joint per tile, with lightly crumbled arrises.
    left, right = (3.4 + 1.1*np.clip(field(1.5*K, 1.5*K), -1.4, 2.2) for _ in range(2))
    offset = xx - .5*N
    cut = np.clip(np.minimum(offset + left, right - offset), 0, 1.5)/1.5
    arris = np.clip(1 - np.abs(np.abs(offset) - 8)/4, 0, 1)

    return cut, arris


def photo(sheet, band):
    blob = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", PHOTO[sheet]], capture_output=True, check=True).stdout
    a = np.asarray(Image.open(io.BytesIO(blob)).getchannel(band).resize((N, N), Image.Resampling.LANCZOS), float)

    return (a - a.mean()) / a.std()


def norm(v, spread):
    return (v - v.mean()) / v.std() * spread


def channel(v):
    return Image.fromarray(np.rint(np.clip(128 + v - v.mean(), 0, 255)).astype('uint8'))


def bake(out):
    grain, fines = field(.6*K, .6*K), field(3*K, 3*K)
    spoil = 13*fines + 15*grain + chips(500, 3.2*K)
    roadbase = 11*fines + 12*grain + chips(720, 4.9*K)
    dust = 12*fines + 11*grain + chips(170, 3.5*K)
    # A light broom drag interrupted by pinholes and exposed aggregate.
    slab = 5*field(13*K, .5*K) + 11*field(9*K, 7*K) + 8*field(22*K, 16*K) + 5*fines + 6*grain
    spoil = norm(0.6*norm(spoil, 1) + 0.8*photo(4, 0), 25)
    roadbase = norm(0.7*norm(roadbase, 1) + 0.7*photo(4, 1), 27)
    dust = norm(0.6*norm(dust, 1) + 0.8*photo(3, 2), 19)
    slab = norm(0.85*norm(slab, 1) + 0.5*photo(3, 0), 17)
    pores = np.clip(field(1.6*K, 1.6*K) - 1.9, 0, 1.4)
    drips = np.clip(field(5*K, 5*K) - 2.0, 0, .9)
    gap, lip = fissures()
    saw, arris = joint()
    slab = slab - 38*pores - 34*drips + 9*lip*(1-gap) + 8*arris
    slab = slab*(1 - np.maximum(gap, saw)) - np.maximum(84*gap, 100*saw)
    tile = Image.merge("RGBA", tuple(map(channel, (spoil, roadbase, dust, slab))))
    tile.save(out / "construction_ground.png", optimize=True)
    etc_mips(out / "construction_ground.etc", tile, True)


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
