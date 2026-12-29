"""Last, non-destructive kit pass after forest_finish, fine_growth and the LOD bake.

Run with a frozen input assets tree (containing props/forest and textures):
  python tools/blender/midkit/forest_fieldwork.py ORIGINAL_ASSETS src/client/assets
Provide optional stems to restrict a bake. Use 'atlas' for the camp surface sheet.
This is an offline pose and surface pass. No game-side geometry, extra layers or
texture fetches. Keep triangle and vertex budgets, AO order, packed types and LOD slots.
Refresh active ETC recipe digests after publishing (including the far cards).
"""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / "foliage"))
from woodland import accessor, components, etcgen, save, footprint
from fine_growth import publish, replace_images, smooth
from forest_surfaces import CELLS

TREES = "birch bush dead maple oak pine pines young".split()
NATURE = "boulder rock spire roots stump fallen firepit lily fern flower toadstool".split()
HUTS = "aframe logcabin porch ranger hiproof washhouse outhouse leanto lookout woodshed".split()
GEAR = ("barrel bench bridge cooler cordwood dock dome fence firewood kiosk lantern lights "
        "rack sign table tent tripod walltent well").split()


def unit(v):
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def cross(p, t):
    a, b, c = p[t].transpose(1, 0, 2)
    return np.cross(b-a, c-a)


def welded(p, tri):
    """An exported board has separate vertices on each face, joined in space."""
    _, key = np.unique(p.round(4), axis=0, return_inverse=True)
    key = key.ravel()
    lut = np.empty(key.max()+1, int)
    for j, g in enumerate(components(key[tri], len(lut))):
        lut[g] = j
    order = np.argsort(lut[key])
    return np.split(order, np.flatnonzero(np.diff(lut[key][order])) + 1)


class Part:
    def __init__(self, doc, blob, prim):
        attr = prim["attributes"]
        self.a = doc["accessors"][attr["POSITION"]]
        self.raw, self.norm, self.c = (
            accessor(doc, blob, 0, attr[k]) for k in ("POSITION", "NORMAL", "COLOR_0"))
        self.tc = (accessor(doc, blob, 0, attr["TEXCOORD_0"]) if "TEXCOORD_0" in attr
                   else np.zeros((len(self.raw), 2)))
        self.t = accessor(doc, blob, 0, prim["indices"]).reshape(-1, 3)
        self.scale = np.array(doc["nodes"][0].get("scale", (1., 1., 1.)))
        self.p = self.raw.astype(float) * self.scale
        self.o = self.p.copy()
        self.n = self.norm.astype(float) / (127 if self.norm.dtype == np.int8 else 1)
        self.rgb = self.c[:, :3].astype(float)
        self.uv = self.tc.astype(float) / (65535 if self.tc.dtype == np.uint16 else 1)
        self.groups = components(self.t, len(self.p))
        self.custom = False
        self.fittings = []

    def chart(self, *keys):
        u, v = (self.uv * [1024, 512]).T
        m = np.zeros(len(u), bool)
        for k in keys:
            x, y, w, h = CELLS[k]
            m |= (u >= x) & (u < x+w) & (v >= y) & (v < y+h)
        return m

    def project(self, ids, key, uv, pad=5):
        x, y, w, h = CELLS[key]
        self.uv[ids] = ([x+pad, y+pad] + np.clip(uv, 0, 1) * [w-2*pad, h-2*pad]) / [1024, 512]

    def keep_winding(self):
        # Deflect the narrowest tip triangles back toward their original normal
        # if a bend would roll them inside out. Share the correction at duplicated
        # seam vertices, and leave the explicitly rebuilt strips alone.
        fixed = np.zeros(len(self.p),bool)
        for g,_ in self.fittings:
            fixed[g] = True
        t = self.t[~fixed[self.t].any(1)]
        a = cross(self.o,t)
        direction = unit(a)
        area = np.linalg.norm(a,axis=1)
        ids = None
        for _ in range(18):
            current = (cross(self.p,t)*direction).sum(1)
            bad = np.flatnonzero((current<.035*area)&(area>1e-10))
            if not len(bad):
                return
            if ids is None:
                _,ids = np.unique(self.o,axis=0,return_inverse=True)
                ids = ids.ravel()
            for i in bad:
                f = t[i]
                a,b,c = self.p[f]
                d = direction[i]
                grad = np.cross([b-c,c-a,a-b],d)
                step = (.146*area[i]-np.dot(np.cross(b-a,c-a),d))/max(1e-12,(grad*grad).sum())
                for j,v in zip(f,grad):
                    self.p[ids==ids[j]] += step*v

    def finish(self):
        if not self.custom:
            self.keep_winding()
        q = self.p / self.scale
        if self.raw.dtype == np.int16:
            q = np.rint(q)
            assert np.abs(q).max() <= 32767
        self.raw[:] = q
        self.a.update(min=self.raw.min(0).tolist(), max=self.raw.max(0).tolist())
        # Rotate the original custom normals with the surface, preserving soft
        # lobes, hard board seams and deliberately sky-facing foliage normals.
        def surface(p):
            v = np.zeros_like(p)
            f = cross(p, self.t)
            for idx in self.t.T:
                np.add.at(v, idx, f)
            return unit(v)
        if not self.custom:
            a, b = surface(self.o), surface(self.raw.astype(float)*self.scale)
            axis = np.cross(a, b)
            dn = np.cross(axis, self.n)
            self.n += dn + np.cross(axis, dn) / np.maximum(1+(a*b).sum(1, keepdims=True), .01)
        for g, normal in self.fittings:
            self.n[g] = normal
        self.norm[:] = np.rint(127*unit(self.n)) if self.norm.dtype == np.int8 else unit(self.n)
        self.c[:, :3] = np.rint(self.rgb.clip(0, 255))
        self.tc[:] = np.rint(65535*self.uv.clip(0, 1)) if self.tc.dtype == np.uint16 else self.uv
        assert np.all(np.isfinite(self.p)) and self.t.max() < len(self.p)


def canopy(name, parts, height):
    """Warp both branch and leaf attachment points through the same growth field."""
    for i, part in enumerate(parts):
        p, n, rgb = part.p, part.n, part.rgb
        x, y, z = part.o.T
        h = y / height
        a = np.arctan2(z, x)
        r = np.hypot(x, z)
        outer = smooth(r / (height * (.35 if name == 'bush' else .22)))
        wave = np.sin(3*a + h*3.6)
        f = smooth(h/.38)
        reach, lift, twist = 1, 0, 0
        if name == 'birch':
            # Fan out the hanging streamers to reveal light between the two forks.
            reach = 1 + f*(.40 + .15*wave - .13*outer)
            lift = f*outer*(.045+.037*np.sin(4*a+.8)) + .085*outer*(1-smooth(h/.5))
            twist = .18*f*np.sin(h*5)
        elif name == 'oak':
            reach = 1 + f*(.24 + .17*wave - .15*outer)
            lift = f*outer*(.047*np.sin(3*a) - .042)
            twist = -.18*f*outer
        elif name == 'maple':
            reach = 1 + f*(.25+.14*np.cos(2*a-.9) + .11*wave)
            lift = f*outer*(.036*wave-.024)
            twist = .12*f
        elif name == 'bush':
            reach = 1 + smooth(h/.18)*(.31-.21*outer+.12*wave)
            lift = .085*outer*(1-smooth(h/.88))+.058*outer*wave
            twist = .22*f
        elif name == 'young':
            reach = 1 + f*(.38 + .18*wave-.20*outer)
            lift = f*outer*(.07+.04*wave-.10*np.cos(a+.59)*(1-smooth(h/.52)))
            twist = -.16*f
        elif name == 'pine':
            low = smooth((h-.22)/.13)*(1-smooth((h-.48)/.18))
            reach = 1 + low*(.31+.19*np.cos(2*a-.3)) + .06*wave*f
            lift = low*outer*(.03*wave-.026)
        elif name == 'pines':
            # Stagger whole whorls above and below an oblique shaft of daylight.
            slit = h - .335 - .048*np.cos(a-.85)
            lift = f*outer*.061*np.tanh(slit*20)*np.exp(-(slit/.19)**2)
            reach = 1+f*(.13+.083*wave-.17*np.exp(-(slit/.055)**2))
            twist = .15*f*np.sin(9*h)
        elif name == 'dead':
            # Broken snags originate from the bole, not from a pivot at the tip.
            tip = smooth((r-.10)/.49)*smooth((h-.06)/.24)
            reach = 1-tip*(.24+.18*np.cos(3.1*y+a))
            lift = .044*tip*np.sin(4.3*y+2*a)
        p[:, 0] = reach*(x*np.cos(twist)-z*np.sin(twist))
        p[:, 2] = reach*(z*np.cos(twist)+x*np.sin(twist))
        p[:, 1] = y + height*lift*smooth(h/.065)
        if not i:
            # Keep split seam vertices together. The short radial dilation carries
            # the support far enough into a spray to remain visible at distance.
            width = dict(oak=.029, pine=.016, pines=.009, maple=.011, birch=.007,
                         young=.006, bush=.006, dead=.005)[name]
            _, ids = np.unique(part.o.round(5), axis=0, return_inverse=True)
            ids = ids.ravel()
            outward = np.zeros_like(p)
            np.add.at(outward, ids, n)
            thick = width * smooth(h/.21) * (1-.74*outer) * (1-.64*smooth((h-.53)/.4))
            if name == 'dead':
                thick *= 1-1.3*smooth(r/.44)
                scar = (np.cos(a-1.7-.26*np.sin(y*5)) > .88) & (r < .22) & (h > .27)
                rgb[scar] = .39*rgb[scar]+[112, 88, 63]
                rgb += (smooth((r-.24)/.32)*29)[:, None]
            p += thick[:, None]*unit(outward[ids])
            rgb *= dict(birch=1.16, oak=1.17, bush=1.33, young=1.14, pine=1.11).get(name, 1.04)
            continue
        for j,g in enumerate(part.groups):
            # Shorten from the attachment, keeping the near silhouette airy.
            root = g[np.argmin(r[g]+.18*y[g])]
            small = dict(birch=.79, maple=.85, bush=.78, young=.86,
                         pine=.93, pines=.89, oak=.95)[name]
            scale = small+.053*np.sin(j*2.39)
            p[g] = p[root] + scale*(p[g]-p[root])
            light = .5+.5*np.sin(6.7*wave[g].mean()+.079*j)
            skylight = .30*light+.47*outer[g].mean()+.23*h[g].mean()
            if name == "maple":
                rgb[g] *= [.84, .70, .71]+np.array([.18,.23,.19])*skylight
            else:
                gain = dict(birch=1.20, oak=1.13, pine=1.11, pines=1.16, young=1.08, bush=1.14)[name]
                rgb[g] = (rgb[g]*gain + [9, 10, 7])*(.87+.33*skylight)
                n[g] = unit(.91*n[g]+[0,.14,0])
    # Hold the bole at the origin and keep the original per-LOD cull extents.
    p, old = [np.vstack([getattr(q, k) for q in parts]) for k in ('p','o')]
    down = old.min(0)/np.minimum(-1e-7, p.min(0))
    down[1] = 1
    up = old.max(0)/np.maximum(1e-7, p.max(0))
    for q in parts:
        scale = np.where(q.p<0, down, up)
        if name == "dead":
            scale[:, [0,2]] = np.minimum(1., scale[:, [0,2]])
        q.p *= scale
        q.p[:,1] = np.maximum(q.p[:,1], old[:,1].min())


def birch_bark(src):
    # Thin lenticels catch the light on the peeled lower lip.
    bark = etcgen.glb_image(src, 0).convert("RGB")
    w,h = bark.size
    draw = ImageDraw.Draw(bark)
    rng = np.random.default_rng(1937)
    for _ in range(62):
        x,y = rng.integers(0, [w,h])
        length = int(w*rng.uniform(.02,.156))
        for xp in (x, x-w):
            draw.line((xp,y+1,xp+length,y+1),fill=(237,230,214))
            draw.line((xp,y,xp+length,y),fill=(90,80,68),width=1+(length>w*.12))
            draw.point((xp+1,y-1),fill=(105,100,94))
    return bark


def process(src, dst, name, height):
    doc, data = etcgen.read_glb(src)
    blob = bytearray(data)
    parts = [Part(doc, blob, prim) for prim in doc['meshes'][0]['primitives']]
    if not height:
        height = max(p.p[:,1].max() for p in parts)
    if name in TREES:
        canopy(name, parts, height)
        if len(parts)>1 and '.lod' in src.name:
            # A sparse LOD can expose slightly more card area after a twist.
            # Fit each cutout around its branch attachment to retain the
            # original projected-area ceiling from all 312 viewing directions.
            leaves = parts[1]
            before = footprint(leaves.o, leaves.t)
            peak = np.max(footprint(leaves.p, leaves.t)/np.maximum(before,1e-8))
            if peak>1:
                for g in leaves.groups:
                    root = g[np.argmin(np.linalg.norm(leaves.p[g][:,[0,2]],axis=1))]
                    leaves.p[g] = leaves.p[root]+(leaves.p[g]-leaves.p[root])*(.998/np.sqrt(peak))
    else:
        from forest_details import finish
        finish(name, parts[0])
    for part in parts:
        part.finish()
    if name=='birch' and src.stem == name:
        blob = replace_images(doc, blob, {0:birch_bark(src)})
    tmp = dst.with_suffix('.fieldwork')
    save(tmp, doc, blob)
    os.replace(tmp, dst)
    return height


def snag_card(source, target, model):
    # Solid wood has a much harder alpha distribution than antialiased
    # needles. Quantile thresholding could discard the entire opaque bole.
    from camp_canopy import leaf_cards
    cards, doc, images = leaf_cards.load(source)
    card = cards[0]
    result = np.zeros_like(images[0])
    h,w = result.shape[0], result.shape[1]//2
    mesh = leaf_cards.load(model)[0]
    for i,(r,f) in enumerate([((1,0,0),(0,0,1)), ((0,0,-1),(1,0,0))]):
        side = slice(i*10,i*10+10)
        dx,x0 = np.polyfit(card['uv'][side,0]*2-i,card['p'][side]@r,1)
        dy,y0 = np.polyfit(card['uv'][side,1],card['p'][side,1],1)
        rgb,alpha,_ = leaf_cards.view(mesh,r,f,(x0,x0+dx,y0+dy,y0),w,h,
                                      dict(depth=.36,up=.08,grain=0))
        result[:,i*w:(i+1)*w] = np.dstack([rgb,alpha])
    image = etcgen.dilate(Image.fromarray(np.uint8(np.clip(result*255+.5,0,255))))
    from forest_canopy import with_mask
    rgba = np.asarray(image)
    image = with_mask(np.rint(rgba[:,:,:3].astype(float)/4)*4,rgba,2)
    save(target, doc, etcgen.read_glb(source)[1], image)


def run(source, target, names, manifest):
    origin, dest = [r / 'props/forest' for r in (source, target)]
    dest.mkdir(parents=True, exist_ok=True)
    entries = json.loads(manifest.read_text())['entries']
    for name in names:
        if name == 'atlas':
            from forest_details import atlas
            atlas(source/'textures', target/'textures')
            continue
        height = None
        for src in [origin/(name+'.glb'), *sorted(origin.glob(name+'.lod*.glb'))]:
            height = process(src, dest/src.name, name, height)
        if name in TREES:
            from camp_canopy import impostor
            imp = dest/(name+'.impostor.glb')
            staging = imp.with_suffix('.fieldwork')
            if name == "dead":
                # A bare snag has no alpha-tested leaf primitive.
                snag_card(origin/imp.name, staging, dest/(name+".glb"))
            else:
                impostor(name, origin, dest, output=staging)
            assert np.asarray(etcgen.glb_image(staging, 0).convert("RGBA"))[:,:,3].max() > 114
            os.replace(staging, imp)
            for path in (imp, dest/(name+'.glb')):
                old = etcgen.sha((origin/path.name).read_bytes())
                now = etcgen.sha(path.read_bytes())
                recipes = [e for e in entries if e['src'][0] == 'props/forest/'+path.name
                           and e['s'] in (old,now)]
                assert recipes, path
                for e in recipes:
                    if path==imp or (name=='birch' and e['src'][1]==0):
                        publish(target/e['p'], etcgen.encode(e,target))
        print(name, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('names', nargs='*')
    parser.add_argument('--recipes', type=Path, default=TOOLS/'etcgen.json')
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error('original and output must be distinct')
    recipes = TREES+NATURE+HUTS+GEAR+['atlas']
    if set(args.names)-set(recipes):
        parser.error('unknown prop name')
    run(args.source, args.target, args.names or recipes, args.recipes)
