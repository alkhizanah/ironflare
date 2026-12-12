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
    slab = 6*field(13*K, .5*K) + 6*fines + 7*grain + chips(400, 2*K)
    spoil = norm(0.6*norm(spoil, 1) + 0.8*photo(4, 0), 25)
    roadbase = norm(0.7*norm(roadbase, 1) + 0.7*photo(4, 1), 27)
    dust = norm(0.6*norm(dust, 1) + 0.8*photo(3, 2), 19)
    slab = norm(0.5*norm(slab, 1) + 0.9*photo(3, 0), 17)
    tile = Image.merge("RGBA", tuple(map(channel, (spoil, roadbase, dust, slab))))
    tile.save(out / "construction_ground.png", optimize=True)
    etc_mips(out / "construction_ground.etc", tile, True)


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
