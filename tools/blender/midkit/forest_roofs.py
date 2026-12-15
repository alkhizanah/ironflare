"""Bake split cedar and standing-seam steel at the physical scale of the Forest kit."""

import numpy as np
from PIL import Image

METAL = {'porch', 'ranger', 'hiproof', 'washhouse', 'aframe'}
CEDAR = {'logcabin', 'outhouse', 'woodshed', 'leanto', 'lookout', 'kiosk', 'well'}
WIDTH, HEIGHT, GUTTER = 512, 256, 6
ATLAS_SIZE = (2 * WIDTH, 2 * HEIGHT)
Y, X = np.mgrid[0:HEIGHT-2*GUTTER, 0:WIDTH-2*GUTTER]


def relief(image):
    data = np.asarray(image).astype(float)
    value = data @ [.28, .59, .13]
    return value - np.median(value)


def shakes(sheet, rng):
    # Grain follows the fall of each split, independently of the adjoining shake.
    grain = relief(sheet.crop((267, 10, 502, 246)).rotate(90))
    pixels = np.zeros((*X.shape, 3))
    top = -10
    while top < pixels.shape[0]:
        exposure = rng.integers(12, 19)
        x = -int(rng.integers(4, 23))
        while x < pixels.shape[1]:
            width = int(rng.integers(13, 27))
            height = exposure + 3
            wobble = rng.uniform(-.07, .07)
            xx = X - x
            yy = Y - top
            lip = exposure + np.floor(xx * wobble)
            mask = (xx >= 0) & (xx < width) & (yy >= 0) & (yy < height)
            age = rng.uniform(-1, 1)
            tone = np.array([143, 123, 101]) + age*np.array([18, 21, 24])
            sx, sy = rng.integers(0, grain.shape[0], size=2)
            wood = grain[(sy+yy) % grain.shape[0], (sx+xx) % grain.shape[1]] * .36
            # Recess under the upper course, a warm exposed lower edge and
            # narrow open side joints. The lower course starts under this lip.
            lighting = 1 - .20*np.exp(-yy.clip(0)/2.6)
            lighting = lighting + .085*(yy == lip-1) - .31*(yy >= lip)
            lighting = lighting - .36*(xx == 0) - .12*(xx == 1)
            if rng.random() < .28:
                crack = width*rng.uniform(.32,.77) + (lip-yy)*rng.uniform(-.12,.12)
                lighting -= .18*((np.abs(xx-crack)<.60) & (yy > exposure*.6))
            pixels[mask] = (tone + wood[mask,None]) * lighting[mask,None]
            x += width
        top += exposure
    return pixels


def standing_seams(sheet, rng):
    # Each sheet is one bay. The fold, cast shade and narrow rebound highlight
    # occupy several texels, so that the raised rib survives into the mip chain.
    raw = sheet.crop((263, 262, 501, 502)).resize((500,244))
    panel = 27
    lane = X % panel
    bay = X // panel
    fade = rng.uniform(-6, 7, int(bay.max())+1)[bay]
    raised = -36*np.exp(-((lane-3.1)/2.2)**2) + 42*np.exp(-((lane-.7)/1.2)**2)
    bend = 5.5*np.cos((lane+2)*np.pi/panel)
    patina = relief(raw) * .20 + 3*np.sin(Y/68 + bay*1.7)
    variation = np.round(patina/5)*5 + raised + bend + fade
    return np.array([107, 141, 126]) + variation[:,:,None]*[.88, 1, .92]


def add_roofs(atlas, sheet):
    image = Image.new('RGB', ATLAS_SIZE)
    image.paste(atlas)
    rng = np.random.default_rng(1941)
    for y, paint in [(0, shakes), (HEIGHT, standing_seams)]:
        surface = np.uint8(np.clip(paint(sheet, rng),0,255))
        padded = np.pad(surface, ((GUTTER,GUTTER),(GUTTER,GUTTER),(0,0)), mode='edge')
        image.paste(Image.fromarray(padded), (WIDTH, y))
    return image


def roof_material(name, layer, pts, n):
    if name in METAL and layer == 3:
        return 'roof_metal'
    if name not in CEDAR:
        return None
    if layer == 22:
        return 'roof_cedar'
    if name in ('kiosk', 'well') and layer == 11:
        eaves = 2.15 if name == 'kiosk' else 1.8
        if np.min(pts[:,1]) >= eaves and n[1] > .28:
            return 'roof_cedar'
    return None


def roof_uv(name, tile, pts, n):
    x, h, z = pts.T
    # Keep one coordinate system for the whole roof including disconnected
    # mesh panels. The same origin and density are used by every LOD.
    cross_x = name == 'aframe' or (name in ('hiproof','lookout') and abs(n[0]) > abs(n[2]))
    along, across = (z, x) if cross_x else (x, z)
    u = (WIDTH - 2 * GUTTER) / 2 + along * 45
    if name in ('woodshed','leanto'):
        v = 100 + z * 46
    elif name == 'aframe':
        v = 10 + (9.2 - h) * 25
    else:
        pitch = {'lookout':1.14,'hiproof':1.37,'well':1.17,'kiosk':1.26}.get(name,1.17)
        v = 8 + abs(across) * min(45, 218 / (5.0*pitch)) * pitch
    yoff = HEIGHT if tile == 'roof_metal' else 0
    if u.min() < 0 or u.max() >= WIDTH - 2 * GUTTER or v.min() < 0 or v.max() >= HEIGHT - 2 * GUTTER:
        raise ValueError(f'{name} roof UVs fall outside the {tile} tile')
    return np.column_stack((WIDTH + GUTTER + .5 + u, yoff + GUTTER + .5 + v))
