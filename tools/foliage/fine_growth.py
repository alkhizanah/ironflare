"""Bake fissured bark, canopy lighting and needle sprays into the existing combat trees.

python3 tools/foliage/fine_growth.py ORIGINAL_ASSETS OUTPUT_ASSETS [kit/species ...] --manifest ETCGEN_JSON

Use a frozen copy of the finished kits as input. Preserve triangle counts,
near cutout alpha and texture dimensions. Reproject posed far silhouettes.
Publish individual assets atomically to protect shared hardlinks.
"""
import argparse
import io
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from woodland import accessor, components, etcgen, save

CONIFERS = ("forest/pine", "forest/pines", "alpine/pine", "alpine/spruce", "alpine/larch")
DECIDUOUS = ("forest/oak", "forest/maple", "forest/bush", "forest/young", "forest/birch",
             "forest/dead", "islands/olive", "islands/pine", "islands/cypress",
             "islands/shrub", "islands/bush", "islands/rbush")
PARK = ("japan/cherry", "japan/maple", "japan/tree")
FLOOR = ("forest/lily", "forest/roots", "forest/toadstool", "forest/flower", "frontier/sage", "frontier/tumbleweed")


def smooth(value):
    f = np.clip(value, 0, 1)
    return f * f * (3 - 2 * f)


def field(rng, width, height, x, y):
    """Periodic bicubic noise. Keep both the relief and the colour tileable."""
    data = rng.standard_normal((height, width)).astype('f')
    grid = np.tile(data, (3, 3))
    h, w = x.shape
    im = Image.fromarray(grid).resize((3*w, 3*h), Image.Resampling.BICUBIC)
    return np.asarray(im)[h:2*h, w:2*w]


def plates(rng, nx, ny, x, y):
    """Distances to the two closest centres describe a split between peeling plates."""
    offsets = rng.uniform(0.04, 0.96, (ny, nx, 2))
    age = rng.uniform(-1, 1, (ny, nx))
    x, y = x * nx, y * ny
    bx, by = np.floor(x).astype(int), np.floor(y).astype(int)
    first, second, tone = 10, 10, 0
    for dy in range(-1, 2):
        for dx in range(-1, 2):
            ix, iy = bx + dx, by + dy
            jitter = offsets[iy % ny, ix % nx]
            d = (x - ix - jitter[..., 0])**2 + (y - iy - jitter[..., 1])**2
            tone = np.where(d < first, age[iy % ny, ix % nx], tone)
            second = np.minimum(second, np.maximum(first, d))
            first = np.minimum(first, d)
    return np.sqrt(second) - np.sqrt(first), tone


def relief(values):
    du = np.roll(values, 1, axis=1) - np.roll(values, -1, axis=1)
    dv = np.roll(values, 1, axis=0) - np.roll(values, -1, axis=0)
    return du, dv


def bark(name, image):
    w, h = image.size
    orig = np.asarray(image.convert('RGB'), float)
    rng = np.random.default_rng(774 + sum(map(ord, name)))
    y, x = np.mgrid[:h, :w] / np.array([h, w])[:, None, None]
    noise = lambda a, b: field(rng, a, b, x, y)
    grain = noise(w, h)
    fleck = noise(w // 3, h // 3)
    long = noise(23, 5)
    xw = x + .012 * noise(5, 7) + .006 * noise(14, 22) + .003 * fleck + .0014 * grain
    yw = y + .021 * noise(6, 9) + .006 * noise(24, 18) + .0014 * grain
    birch = name == "forest/birch"
    pine = name in CONIFERS
    nx, ny = (7, 32) if birch else (10, 8) if pine else (15, 7)
    crack, age = plates(rng, nx, ny, xw, yw)
    chips, peel = plates(rng, nx * 3, ny * 3, xw + .003 * fleck, yw)
    ridge = smooth(crack / .24)
    scales = smooth(chips / .19)
    knot = smooth((noise(8, 11) + .24*fleck - 1.03) * 3)
    rough = .96*ridge + .32*scales + .17*age + .09*peel + .14*long + .08*fleck + .055*grain
    if birch:
        rough = .34*rough + .2*noise(5, 74) + .46*orig[..., 0]/255
    du, dv = relief(rough)
    value = .68 + .35*ridge + .13*scales + .17*age + .08*peel + .08*long + .065*fleck + .063*grain
    value += .32*du + .17*dv - .22*(1-ridge)**2
    if pine:
        # Red inner flakes break through a cool ash-grey shell. Moss and
        # lichen settle on the margins where adjacent plates meet.
        warm = smooth((.5*age + .59*peel + .19*fleck + .21*long) * 1.8)
        pigment = np.array([109., 96., 88.]) + warm[..., None] * [24, -3, -18]
        if name in ('forest/pines', 'alpine/pine', 'alpine/spruce'):
            pigment *= [.79, .80, .81]
        # Split the outer wood into fine vertical scales. Only the oldest
        # flakes have completely detached from the underlying plate.
        checks = smooth((noise(93, 16) + .24*fleck - .62)*2.7)
        value += .08*long - .13*checks + .08*peel + .07*scales - .11
        rgb = pigment * value[..., None]
        moss = knot * .52 * (.65 + .35 * (1 - scales))
        rgb += (np.array([119, 128, 86]) * (.97 + .18 * grain[..., None]) - rgb) * moss[..., None]
    else:
        # The broadleaf kits store the wood pigment in vertex colours.
        weight = .21 if birch else .41 if w >= 128 else .30
        rgb = orig * (1 - weight) + weight * value[..., None] * orig.mean(axis=(0, 1))
        if birch:
            scar = smooth((noise(7, 86) + .26*grain - 1.08) * 3)
            rgb *= 1 - .37 * scar[..., None]
    n = np.stack([du, -dv, np.full_like(du, .85)], axis=2)
    n *= 127 / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), .001)
    return Image.fromarray(np.uint8(np.clip(rgb + .5, 0, 255))), Image.fromarray(np.uint8(128 + n))


def needles(name, image):
    src = np.asarray(image.convert("RGBA"))
    rgb = src[:, :, :3].astype('f')
    alpha = Image.fromarray(src[:, :, 3])
    coverage = lambda r: np.asarray(alpha.filter(ImageFilter.BoxBlur(r)), 'f') / 255
    # Needle tips receive light from the sky, interiors occlude one another.
    shell, core = coverage(3), coverage(19)
    y, x = np.mgrid[:image.height, :image.width]
    speck = np.sin(.17*x + .11*y) * np.cos(.08*y - .04*x)
    k = .86 + .26 * (1 - core) + .38 * (core - shell) + .12 * speck
    if name in ('forest/pine', 'alpine/larch'):
        # Overripe yellow needle clusters were indistinguishable from dry straw.
        timber = rgb[:, :, 0] > rgb[:, :, 1] * 1.045
        rgb[~timber] *= [.80, .96, .95]
    rgb *= k[..., None]
    rgb = 4 * np.rint(rgb / 4)
    rgb[shell < .012] = src[shell < .012, :3]
    return Image.fromarray(np.dstack([np.uint8(np.clip(rgb, 0, 255)), src[:, :, 3]]))


def park(name, image):
    rgba = np.asarray(image.convert("RGBA")).copy()
    rgb = rgba[:, :, :3].astype(float)
    h, w = rgb.shape[:2]
    rng = np.random.default_rng(172)
    y, x = np.mgrid[:h, :w]
    grain = field(rng, 26, 6, x, y) + .47 * field(rng, w, h, x, y)
    # The left strip wraps along the trunk. Blossom and leaf sprays have
    # their own non-repeating cells on the right.
    bark_mask = x < w * .465
    rgb[bark_mask] *= (1 + .135 * grain[bark_mask, None])
    if name == "japan/cherry":
        petals = (~bark_mask) & (rgb[:, :, 0] > 136)
        warmth = smooth(.4 + .37 * field(rng, 14, 19, x, y))
        rgb[petals] *= ((1.04, .82, .88) + warmth[..., None] * [.02, .19, .12])[petals]
    else:
        rgb[~bark_mask] *= (1 + .09*grain[~bark_mask, None])
    rgba[:, :, :3] = np.uint8(rgb.clip(0, 255))
    return Image.fromarray(rgba)


def replace_images(doc, blob, images):
    # All three views (bark, relief and the cutout) are embedded. Replace
    # only requested images and copy the untouched compressed bytes verbatim.
    old = bytes(blob)
    views = doc['bufferViews']
    packed = bytearray()
    new = {doc['images'][i]['bufferView']: (i, im) for i, im in images.items()}
    for j in sorted(range(len(views)), key=lambda j: views[j].get('byteOffset', 0)):
        view = views[j]
        start = view.get('byteOffset', 0)
        data = old[start:start + view['byteLength']]
        if j in new:
            i, im = new[j]
            out = io.BytesIO()
            if doc['images'][i]['mimeType'] == 'image/jpeg':
                im.save(out, 'JPEG', quality=88 if i == 0 else 86, optimize=True, subsampling=0)
            else:
                im.save(out, 'PNG', optimize=True)
            data = out.getvalue()
        view.update(byteOffset=len(packed), byteLength=len(data))
        packed.extend(data)
        packed.extend(b'\0' * (-len(packed) % 4))
    doc['buffers'][0]['byteLength'] = len(packed)
    return packed


CROWNS = ("forest/pine", "forest/pines", "japan/cherry")


def crown(name, doc, blob):
    """Pose the entire branch hierarchy in tree space, including the supporting wood.

    Continuous deformations preserve both sides of joined bark seams. Finite
    differences transform the normals with the inverse transpose of the bend.
    """
    if name not in CROWNS:
        return
    prims = doc['meshes'][0]['primitives']
    arrays = [[accessor(doc, blob, 0, prim['attributes'][key])
               for key in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0')] for prim in prims]
    points = np.concatenate([a[0] for a in arrays]).astype(float)
    lo, hi = points.min(0), points.max(0)
    cherry = name == "japan/cherry"
    full = name == "forest/pines"

    def wind(v):
        x, y, z = v.T
        h = y / hi[1]
        r = np.hypot(x, z)
        a = np.arctan2(z, x)
        if cherry:
            # Open the main forks and drape the oldest sprays beyond them.
            move = smooth((h - .19) / .48)
            outer = smooth(r / 2.35)
            heavy = .68 + .25*np.cos(3*a - .8) + .12*np.sin(6*a + 3*h)
            reach = 1 + move * (.29 - .21*outer + .07*np.cos(3*a + 1.2))
            twist = move * (.38 - .21*outer)
            rise = .16*move + outer * (.45 - .65*heavy) - .46*smooth((h-.79)/.21) * (1 - .84*outer)
            rise += .28*outer*np.cos(4*a + h*5)
            lean = -.21 * move * np.sin(h * 4)
        else:
            # Distinct whorls, alternating gaps and the weight of the lower
            # needles. The exposed pine leans into the light above the break.
            move = smooth((h - (.07 if full else .21)) / .47)
            outer = smooth(r / (1.84 if full else 2.15))
            curl = np.cos(3*a - 1.8*h) + .5*np.sin(5*a + 4*h)
            load = .27 + .24 * np.cos(6*y/hi[1] + 2*a)
            reach = 1 + move * ((.22 if full else .41) * (1 - .54*outer) + .13*curl)
            twist = move * (.20 * np.sin(h*6 + .4) - .14 * outer)
            rise = outer * (.22 * np.cos(3*a + 1) - load) + .11*move*np.cos(2*h)
            lean = (.11 if full else .36) * move * np.sin(4*h-1)
        c, s = np.cos(twist), np.sin(twist)
        return np.stack([lean + reach*(x*c-z*s), y+rise*move, reach*(z*c+x*s)], axis=1)

    transformed = wind(points)
    # Preserve the exact placement bounds, stem axis at ground and world height.
    up = hi / transformed.max(0)
    down = np.where(lo < 0, lo / np.minimum(-.001, transformed.min(0)), up)
    def fit(v):
        q = wind(v)
        return q * np.where(q < 0, down, up)

    posed = fit(points)
    jac = np.stack([(fit(points + e) - fit(points - e)) / .002 for e in .001*np.eye(3)], axis=-1)
    start = 0
    for i, (p, normal, uv, colour) in enumerate(arrays):
        sl = slice(start, start + len(p))
        start += len(p)
        tri = accessor(doc, blob, 0, prims[i]['indices']).reshape(-1, 3)
        n = np.linalg.solve(jac[sl].transpose(0, 2, 1), normal[..., None])[..., 0]
        n /= np.maximum(1e-7, np.linalg.norm(n, axis=1, keepdims=True))
        normal[:] = n
        p[:] = posed[sl]
        bounds = doc['accessors'][prims[i]['attributes']['POSITION']]
        bounds.update(min=p.min(0).tolist(), max=p.max(0).tolist())
        if not cherry and i == 0:
            continue
        for g in components(tri.ravel(), len(p)):
            if cherry and np.min(uv[g, 0]) < .46:
                continue
            # Respect the projected area of the original cutouts. Pin the
            # exposed tips and shorten less conspicuous shoots at their base.
            if not np.any((p[g] == p.min(0)) | (p[g] == p.max(0))):
                root = g[uv[g, 1].argmax() if cherry else uv[g, 0].argmin()]
                shorten = .90 if full else .94 if cherry else .96
                p[g] = p[root] + (p[g] - p[root]) * shorten
            x, y, z = p[g].mean(0)
            h = y / hi[1]
            soft = .5 + .5 * np.sin(3*x - 2.6*y + z) * np.cos(2.4*z + .8*y)
            exposed = np.clip((np.hypot(x,z) / 2.2 + h) * .55, 0, 1)
            if cherry:
                # Cherry blossoms are pale at the perimeter. Keep room for
                # dusky rose clusters where the older branches overlap.
                tint = np.array([.89, .74, .80]) + np.array([.18, .40, .29])*(.51*soft+.49*exposed)
            else:
                tint = np.array([.83, .88, .94]) + np.array([.39,.33,.18]) * (.58*soft+.42*exposed)
            colour[g, :3] = np.rint(np.clip(colour[g, :3] * tint, 0, 255))


def base_tone(name, doc, blob):
    # Root moisture darkens the wood locally without putting a baked-in
    # compass direction into a tree rotated randomly at placement time.
    attrs = doc['meshes'][0]['primitives'][0]['attributes']
    p, c = (accessor(doc, blob, 0, attrs[k]) for k in ('POSITION', 'COLOR_0'))
    rise = smooth((p[:, 1] - p[:, 1].min()) / max(.1, np.ptp(p[:, 1]) * .15))
    age = np.sin(p[:, 0] * 10 + p[:, 2] * 6 + .6 * p[:, 1])
    stain = np.clip((1 - rise) * (.78 + .23 * age), 0, 1)
    c[:, :3] = np.rint(c[:, :3] * (1 - stain[:, None] * [.31, .22, .33]))
    crown(name, doc, blob)
    if name == "forest/pine":
        # The source tree rests on one outer root tip. Its central bole
        # stops 28 cm above ground, leaving daylight underneath on banks.
        # Lengthen the existing bottom ring and settle the five outlying roots.
        tri = accessor(doc, blob, 0, doc['meshes'][0]['primitives'][0]['indices'])
        for group in components(tri.ravel(), len(p)):
            y = p[group, 1]
            if y.min() > .4:
                continue
            if y.max() > 2:
                p[group, 1] = np.where(y < .4, (y - y.min()) * .18, y)
            else:
                p[group, 1] = y * (.24 + .76 * smooth((y - .17) / .46))
        desc = doc['accessors'][attrs['POSITION']]
        desc['min'] = p.min(axis=0).tolist()
        desc['max'] = p.max(axis=0).tolist()


def bake(name, source, target):
    doc, data = etcgen.read_glb(source)
    blob = bytearray(data)
    if name in PARK:
        images = {0: park(name, etcgen.glb_image(source, 0))}
    else:
        color, normal = bark(name, etcgen.glb_image(source, 0))
        images = {0: color}
        if name in CONIFERS:
            images[1] = normal
            images[2] = needles(name, etcgen.glb_image(source, 2))
    base_tone(name, doc, blob)
    blob = replace_images(doc, blob, images)
    save(target, doc, blob)


def silver_sage(source, target):
    """Four old stems, eight bare forks and twenty leafy sprays, in one cutout draw."""
    from blender.vegetation import plant_cards as plants

    old = plants.read(source)
    bounds = old['p'].min((0, 1)), old['p'].max((0, 1))
    cards = plants.Cards(573, bounds)
    # Each bough has its own elbow and two diverging twigs. Positions in mm,
    # starting with the underground root, then the elbow, then each twig
    # tip with the endpoints of its two ascending shoots.
    boughs = (
        ((-10, -33, -3), (-50, 56, -26),
         ((-126, 116, -47), (-344, 271, -79), (-214, 351, 54)),
         ((-62, 151, -58), (-113, 455, -140), (-181, 349, -154))),
        ((3, -33, -4), (32, 79, -3),
         ((113, 126, 41), (277, 421, 13), (317, 279, 114)),
         ((49, 172, -22), (87, 499, 6), (178, 443, -108))),
        ((-11, -33, 8), (-28, 51, 42),
         ((-92, 93, 88), (-252, 216, 165), (-113, 341, 212)),
         ((31, 104, 81), (171, 346, 194), (236, 212, 179))),
        ((8, -33, -10), (18, 46, -44),
         ((91, 126, -86), (307, 268, -176), (177, 387, -219)),
         ((-30, 109, -110), (-175, 239, -218), (-3, 375, -194))),
    )
    quad = np.array([[0, 1, 2], [0, 2, 3]])
    # Sample the fully opaque wood at the base of the first sage chart.
    bark = np.array([[46., 251.], [50., 251.], [47., 226.]]) / 512

    def wood(a, b, width, yaw):
        # Overlap the tapered tip with the next shoot to keep each junction
        # closed, including where a branch is viewed almost edge-on.
        side = plants.unit(np.cross(b - a, plants.polar(yaw)))
        points = [a - width * side, a + width * side, b]
        normals = plants.unit(plants.polar(yaw) + .68 * plants.UP + [-side, side, .41 * side])
        rgb = np.array([188, 245, 255])[:, None] * [1., .95, 1.]
        cards.add(points, normals, bark, rgb, [192, 208, 224], quad[:1])

    def spray(root, tip, number):
        axis = tip - root
        # Face adjacent sprays in different directions, with one card
        # tilted into the crown so leaves are visible from above.
        yaw = number*plants.GOLDEN + (.91 if number == 9 else .23)
        side = plants.unit(np.cross(axis, plants.polar(yaw) + .24*plants.UP))
        side *= np.linalg.norm(axis) * cards.rng.uniform(.261, .317)
        p = np.array([root - .67 * side, root + .67 * side, tip + side, tip - side])
        normal = plants.unit(.62 * plants.UP + .75 * plants.unit(p - [0, 76, 0]) + .12 * plants.polar(yaw))
        # Centre of the woody base, at 96% chart height, overlaps the fork.
        uv = cards.texels(('sage_a', 'sage_b')[number % 2],
                          np.array([-.375, .375, .375, -.375]),
                          np.array([.961, .961, 0., 0.]), number % 4 < 2)
        value = np.array([181, 192, 255, 255]) * cards.rng.uniform(.88, 1.05)
        rgb = value[:, None] * [.96, .995, 1.0]
        cards.add(p, normal, uv, rgb, [192, 192, 240, 240], quad)

    for i, (root, joint, *twigs) in enumerate(boughs):
        root, joint = np.asarray([root, joint], float)
        yaw = i*plants.GOLDEN + .52
        wood(root, joint + .43*(joint - root), 9.5, yaw)
        for j, twig in enumerate(twigs):
            fork, left, right = np.asarray(twig, float)
            wood(joint, fork + .28*(fork - joint), 5.1, yaw + (.47 if j else -.43))
            spray(fork, left, 4*i + 2*j)
            spray(fork*.67 + joint*.33, right, 4*i + 2*j + 1)
        # Younger shoots crossing the space between the old limbs.
        tip = np.array([(-44, 322, 134), (16, 339, -87), (118, 218, 104), (-171, 215, -126)][i])
        spray(root*.51 + joint*.49, tip, 16 + i)

    cards.fill()  # Refit the measured source bounds, keeping the same root depth.
    leaves = dict(zip(('p', 'n', 'uv', 'rgb', 'ao'), map(np.asarray, cards.parts)))
    leaves['a'] = np.full_like(leaves['ao'], 255)
    assert len(leaves['p']) == len(old['p']) == 52
    tmp = target.with_name('sage.growth.glb')
    try:
        plants.write(tmp, None, leaves)
        os.replace(tmp.with_suffix('.ao'), target.with_suffix('.ao'))
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
        tmp.with_suffix('.ao').unlink(missing_ok=True)


def floor_model(name, source, target):
    if name == "frontier/sage":
        return silver_sage(source, target)
    doc, data = etcgen.read_glb(source)
    blob = bytearray(data)
    part = doc["meshes"][0]["primitives"][0]
    attrs = part["attributes"]
    position, normal, uv, c = (accessor(doc, blob, 0, attrs[k]) for k in
                                ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
    tri = accessor(doc, blob, 0, part["indices"]).reshape(-1, 3)
    # Garden cards use quantized signed-short positions and byte normals.
    # Work in float until the original range is restored.
    p = position.astype(float)
    normal_unit = 127 if normal.dtype == np.int8 else 1
    n = normal.astype(float) / normal_unit
    old = p.copy()
    lo, hi = old.min(0), old.max(0)
    x, y, z = old.T
    h = (y - lo[1]) / np.ptp(y)
    rgb = c[:, :3].astype(float)
    if name == "forest/flower":
        # The stalk and the calyx have separate UV islands. Bend them by
        # the same offset at each tip so flowers remain on their stems.
        groups = list(components(tri.ravel(), len(p)))
        for stem, head in zip(groups[4::2], groups[5::2], strict=True):
            assert len(stem) == 4 and len(head) == 5
            peak = old[head].mean(0)
            lean = np.array([.085*peak[1], -.19*abs(peak[0]), .24*peak[2]])
            p[stem] += lean * smooth(y[stem] / peak[1])[:, None]
            p[head] += lean
            rgb[head] *= [1.12, .91 + .18*peak[1]/hi[1], .8]
            rgb[stem] *= [.94, .98, .89]
        rgb *= .70 + .36*smooth(h/.55)[:, None]
    elif name == "frontier/tumbleweed":
        # Wind-scoured seed branches curl around the woody core. Keep the
        # tangled web and leave room for irregular gaps above the dry base.
        for j,g in enumerate(components(tri.ravel(), len(p))):
            turn = .38*np.sin(j*2.4)
            mid = old[g].mean(0)
            dx, dy, dz = (old[g] - mid).T
            p[g,0] = mid[0] + (dx*np.cos(turn)+dz*np.sin(turn))*(.88+.12*np.cos(j*1.8))
            p[g,2] = mid[2] + (dz*np.cos(turn)-dx*np.sin(turn))*(.89+.11*np.sin(j*1.1))
            p[g,1] += dx * turn*.56
            rgb[g] *= [1.02, .93, .85] if j%4 else [1, 1.02, 1.09]
        p[:,0] -= hi[1]*(.18*h**2 - .05*h)
        rgb *= .58 + .52*smooth(h/.75)[:, None]
    elif name == "forest/roots":
        # A tangle of tongues snaking down into damp soil. Keep all the
        # bark seams coincident by evaluating the bend in object space.
        r = np.hypot(x, z)
        twist = (.19 * np.sin(4.1*r + .36) + .1*np.cos(x*3.5 - z*2.4)) * smooth(r/.65)
        p[:, 0] = x*np.cos(twist) + z*np.sin(twist)
        p[:, 2] = z*np.cos(twist) - x*np.sin(twist)
        p[:, 1] = y * (1 - .48*smooth(r/1.3))
        wet = 1 - smooth(h*1.7)
        moss = smooth(.19 + .37*np.cos(x*5 + y*3)*np.sin(z*6-1.1) + .29*n[:,1]) * (.43 + .57*wet)
        rgb *= (1 - wet[:,None] * [.33,.26,.34]) * (1 + moss[:,None] * [-.21,.33,-.4])
    elif name == "forest/toadstool":
        # Curl one side of each cap. Pale gills are tucked under the rim.
        cap = c[:, 0] > 1.5*c[:, 1]
        p[:,0] += .038*h*np.cos(5*x + z*7)
        p[:,1] += h*(.017*np.sin(16*x + 8*z) + .012*np.sin(22*z))
        p[:,2] += .033*h*np.cos(4*x - 3*z)
        rgb[cap] *= np.array([1.0, .89, .70]) + np.sin(x[cap]*31 + z[cap]*17)[:,None] * [.1,.22,.19]
        gills = cap & (n[:,1] < -.15)
        rgb[gills] = np.array([178,143,109]) * (.77 + .21*np.sin(32*x[gills]+41*z[gills]))[:,None]
        rgb[~cap] *= (1 - (1-smooth(h[~cap]*3))[:,None] * [.23,.25,.28])
    else:
        # Replace the harsh pie-slice bands with a dark, waxy pad. A
        # rolled rim changes the reflection and lifts the flower from the pad.
        pad = uv[:,0] > 24000
        a = np.arctan2(z,x)
        edge = smooth(np.hypot(x, z) / .73)
        p[pad,1] += (.021 * edge * np.sin(4*a+.4) + .008*np.sin(9*x+3*z))[pad]
        p[pad,2] += (.031*edge*np.sin(3*a))[pad]
        up = np.clip(.62 + .38*np.abs(n[:,1]), .35, 1)
        rgb[pad] = (rgb[pad]*.22 + [82, 134, 74]) * (up[pad] * (.8 + .34*edge[pad] + .11*np.cos(7*a[pad])))[:,None]
        rgb[~pad] = np.array([255, 221, 194]) * (.6+.4*h[~pad,None])
    p[:] = lo + (p-p.min(0)) / np.ptp(p,axis=0) * (hi-lo)
    position[:] = np.rint(p) if position.dtype == np.int16 else p
    def cross(q):
        a, b, c = q[tri].transpose(1,0,2)
        return np.cross(b-a,c-a)
    before, after = cross(old), cross(position.astype(float))
    assert np.all((before * after).sum(1) >= 0), name
    # Apply the local rotation of each surface to its old smoothed normals.
    def vertex_normals(faces):
        total = np.zeros_like(old)
        for col in tri.T:
            np.add.at(total,col,faces)
        return total / np.maximum(np.linalg.norm(total,axis=1,keepdims=True), 1e-12)
    a, b = vertex_normals(before), vertex_normals(after)
    axis = np.cross(a, b)
    angle = (a*b).sum(1,keepdims=True)
    dn = np.cross(axis,n)
    posed = n + dn + np.cross(axis,dn) / np.maximum(1+angle,.01)
    posed /= np.maximum(np.linalg.norm(posed,axis=1,keepdims=True),1e-12)
    if name == "forest/lily":
        # The secondary pad and all six corollas were wound towards the bed.
        # They use a single-sided opaque material. Face them towards the sky.
        under = after[:, 1] < 0
        tri[under] = tri[under][:, [0, 2, 1]]
        posed[np.unique(tri[under])] *= -1
        assert np.all(cross(position)[:, 1] > 0)
    normal[:] = np.rint(posed*normal_unit) if normal_unit > 1 else posed
    c[:,:3] = np.uint8(np.rint(np.clip(rgb, 0, 255)))
    tmp = target.with_suffix(".growth")
    save(tmp, doc, blob)
    os.replace(tmp, target)


def publish(path, data):
    # replace() breaks hardlinks to installed and review assets.
    other = path.with_name(path.name + '.growth')
    try:
        other.write_bytes(data)
        os.replace(other, path)
    finally:
        other.unlink(missing_ok=True)


def run(source, target, names, manifest):
    updates = {}
    for name in names:
        file = "props/" + name + ".glb"
        original, dest = source / file, target / file
        dest.parent.mkdir(parents=True, exist_ok=True)
        if name in FLOOR:
            for src in original.parent.glob(original.stem + "*.glb"):
                if src.stem == original.stem or ".lod" in src.stem:
                    floor_model(name, src, dest.parent / src.name)
            continue
        tmp = dest.with_suffix('.growth')
        try:
            bake(name, original, tmp)
            before = etcgen.sha(original.read_bytes())
            after = etcgen.sha(tmp.read_bytes())
            current = etcgen.sha(dest.read_bytes()) if dest.exists() else None
            recipes = [e for e in json.loads(manifest.read_text())['entries']
                       if e['src'][0] == file and e['s'] in (before, after, current)]
            assert len(recipes) == (1 if name in PARK or name == "forest/dead" else 2), name
            os.replace(tmp, dest)
            for entry in recipes:
                data = etcgen.encode(entry, target)
                digest = etcgen.sha(data)
                if entry['o'] != digest or not (target / entry['p']).exists():
                    publish(target / entry['p'], data)
                updates[(entry['p'], entry['s'])] = (after, digest)
            for suffix in (".lod1.glb", ".lod2.glb"):
                lod = Path("props/" + name + suffix)
                if not (source / lod).exists():
                    continue
                doc, data = etcgen.read_glb(source / lod)
                blob = bytearray(data)
                base_tone(name, doc, blob)
                temp_lod = (target / lod).with_suffix('.growth')
                save(temp_lod, doc, blob)
                os.replace(temp_lod, target / lod)
            if name in CROWNS:
                from camp_canopy import impostor
                far = Path("props/" + name + ".impostor.glb")
                far_path = target / far
                old = etcgen.sha((source / far).read_bytes())
                previous = etcgen.sha(far_path.read_bytes()) if far_path.exists() else None
                # Reproject the posed mesh and retain the original card layout.
                # Use a standalone path, never truncate a shared hardlink.
                staging = far_path.with_name(far_path.name + ".growth")
                impostor(Path(name).name, original.parent, dest.parent, output=staging)
                new = etcgen.sha(staging.read_bytes())
                cards = [e for e in json.loads(manifest.read_text())["entries"]
                         if e["src"][0] == str(far) and e["s"] in (old, previous, new)]
                assert len(cards) == 1, (name, len(cards))
                os.replace(staging, far_path)
                card = cards[0]
                data = etcgen.encode(card, target)
                publish(target / card["p"], data)
                updates[(card["p"], card["s"])] = (new, etcgen.sha(data))
            print(name, dest.stat().st_size - original.stat().st_size, flush=True)
        finally:
            tmp.unlink(missing_ok=True)
    if not updates:
        return
    raw = manifest.read_text()
    doc = json.loads(raw)
    for e in doc['entries']:
        key = e['p'], e['s']
        if key in updates:
            e['s'], e['o'] = updates.pop(key)
    assert not updates, updates
    rows = (json.dumps(e, separators=(',', ':')) for e in doc['entries'])
    if raw != manifest.read_text():
        raise RuntimeError("manifest changed while writing")
    publish(manifest, ('{"entries":[\n' + ',\n'.join(rows) + '\n]}\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('names', nargs='*')
    parser.add_argument('--manifest', required=True, type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error('use the frozen pre-pass assets as input')
    run(args.source, args.target, args.names or CONIFERS + DECIDUOUS + PARK + FLOOR, args.manifest)
