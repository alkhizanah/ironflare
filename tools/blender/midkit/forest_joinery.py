"""Finish Forest timber on the existing kit atlas after forest_finish.py.

Input and output are separate props/forest directories. All variants retain their
own indices, shading normals, material slots and AO order.
"""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image


def deck_strips(atlas, sheet):
    # The neutral island only has a constant UV at (320,448). Leave its middle
    # 16 rows white. Use the two outer 48-row bands, with 4px edge gutters, to
    # give the long porch surface two timbers with different post positions.
    rng = np.random.default_rng(712)
    y, x = np.mgrid[:40,:120]
    for offset, width, posts in [(384, 8.56, (4, 8.6/6)), (464, 7.36, (3.45, 2.9))]:
        pixels = np.empty((40,120,3))
        for i in range(10):
            sx, sy = rng.integers(10, 63), rng.integers(16, 218)
            plank = sheet.crop((sx,sy,sx+174,sy+13)).resize((120,4), Image.Resampling.LANCZOS)
            grain = np.array(plank, dtype=float) @ [.26,.63,.11]
            finish = np.array([165,125,91]) + rng.uniform(-13,13)
            wood = finish + (grain-grain.mean())[:,:,None]*.66
            wood[0] *= .69
            wood[1] *= 1.07
            seam = rng.integers(27,92)
            wood[:,seam] *= .76
            wood[:,seam-1] *= 1.06
            pixels[i*4:i*4+4] = wood
        # Back wall and post bases sit on the same horizontal deck in both LODs.
        distance = np.abs((x/119-.5)*width)
        contact = 1 - .33*np.exp(-y/3.4)
        for post in posts:
            contact -= .45*np.exp(-((distance-post)/.21)**2 - ((y-36.6)/2.8)**2)
        surface = np.uint8(np.clip(pixels*contact[...,None],0,255))
        atlas.paste(Image.fromarray(np.pad(surface, ((4,4),(4,4),(0,0)), mode='edge')), (256,offset))

    # A single grain run with the post end contact baked into its length.
    # The centre at y=448 stays white for the existing constant-coordinate props.
    strip = np.asarray(sheet.crop((21,59,218,79)).resize((120,8)),dtype=float)
    along = np.arange(120)
    light = 1 - .37*np.exp(-along/5) - .30*np.exp(-(119-along)/6)
    strip = np.uint8(np.clip(strip * light[None,:,None],0,255))
    atlas.paste(Image.fromarray(np.pad(strip, ((4,4),(4,4),(0,0)), mode='edge')), (256,432))



def end_grain(atlas):
    # The original dense annual rings merge under minification. Larger bands
    # and a narrow bark rim remain visible on a 20-pixel log end.
    y,x = np.mgrid[-59.5:60,-59.5:60]
    angle = np.arctan2(y,x)
    r = np.hypot(x,y)
    grain = np.asarray(atlas.crop((388,4,508,124)), float)
    lum = grain @ [.26,.63,.11]
    wave = np.hypot(x+3,y-2) + .8*np.sin(angle*3+r*.09) + .48*np.sin(angle*8)
    late = (wave/9.4 + .07*np.sin(wave*.33)) % 1
    band = -27*np.exp(-((late-.77)/.13)**2) + 10*np.sin(late*6.28)
    light = .90 + .13*np.clip((r-17)/19,0,1)
    for direction, start in ((.72,26),(-1.53,16),(2.96,32)):
        split = angle - direction - .026*np.sin(r/3)
        light -= .48*np.exp(-(split*r/1.05)**2)*np.clip((r-start)/9,0,1)
    edge = np.clip((r + 1.2*np.sin(angle*6)-44)/5,0,1)
    wood = [192,154,111] + (.48*(lum-lum.mean()) + band)[...,None]
    bark = [113,79,54] + (lum-lum.mean())[...,None]*.64
    tone = (1-edge[...,None])*wood + edge[...,None]*bark
    patch = np.uint8(np.clip(tone*light[...,None],0,255))
    atlas.paste(Image.fromarray(np.pad(patch,((4,4),(4,4),(0,0)), mode='edge')), (384,0))


def log_ends(name, pos, nrm, tex, shade, groups):
    end = (tex[:,0] > 384) & (tex[:,0] < 512) & (tex[:,1] < 128)
    bark = (tex[:,0] > 256) & (tex[:,0] < 384) & (tex[:,1] < 128)
    shade[bark] *= [.91,.95,1.0]
    if name == 'stump':
        # The outer lip, heartwood and middle growth ring have their own
        # geometry. Project the three caps together so the rings line up.
        points = pos[end][:,[0,2]]
        center = points[np.argsort(pos[end,1])[-8:]].mean(0)
        tex[end] = [448,64] + np.clip((points-center)*108,-59,59)
        shade[end] *= [.94,.95,1.]
        return
    for g in groups:
        if not end[g].all() or len(g)<3:
            continue
        if name == 'fallen':
            # Some bark facets on the upper side of the downed tree were
            # assigned to the cut face tile by the original normal classifier.
            if abs(nrm[g,0].mean()) < .66:
                x,y,z = pos[g].T
                tex[g,0] = 319 + (x-x.mean())*58
                tex[g,1] = 64 + (z-z.mean())*60 + 20*np.sin(x.mean()*4)
                shade[g] *= [.94,.96,.97]
            continue
        if abs(nrm[g,2].mean()) < .94:
            continue
        # The cap can be split along a diagonal. Its circumcentre is the
        # same for each fragment, unlike a triangle's bounding-box centre.
        xy = pos[g,:2].astype(float)
        fit = np.column_stack([2*xy,np.ones(len(g))])
        center = np.linalg.lstsq(fit,(xy*xy).sum(1),rcond=None)[0][:2]
        rel = xy-center
        radius = np.linalg.norm(rel,axis=1).mean()
        if not .10 < radius < .17:
            continue
        angle = center @ [16.5, 9.17]
        c,s = np.cos(angle), np.sin(angle)
        tex[g] = [448,64] + (rel @ [[c,s],[-s,c]]) * (56/radius)
        shade[g] *= (.89+.11*np.cos(angle*1.74))*np.array([1.,1.,1.07])


def finish(source, output):
    from forest_finish import accessor, components, ATLAS_SIZE

    name = source.name.split('.')[0]
    data = bytearray(source.read_bytes())
    size = struct.unpack_from('<I',data,12)[0]
    doc = json.loads(data[20:20+size])
    prim = doc['meshes'][0]['primitives'][0]
    attrs = prim['attributes']
    pos, nrm, uv, col = (accessor(doc,data,28+size,attrs[k]) for k in ('POSITION','NORMAL','TEXCOORD_0','COLOR_0'))
    indices = accessor(doc,data,28+size,prim['indices'])
    tex = uv.astype(float) / 65535 * ATLAS_SIZE
    shade = np.ones_like(pos)
    x,y,z = pos.T
    timber = (tex[:,0] < 256) & (tex[:,1] < 128)
    groups = components(indices, len(pos))
    if name in ('cordwood','firewood','stump','fallen'):
        log_ends(name, pos, nrm, tex, shade, groups)
        groups = []
    for g in groups:
        if not timber[g].all():
            continue
        dx,dy,dz = np.ptp(pos[g],axis=0)
        cx,cy,cz = pos[g].mean(0)
        ny = nrm[g,1].mean()
        if name == 'bridge':
            # The deck is built from individual 2.9m boards, each with its own
            # bevels. Keep a single grain run between them, with no cross-joint.
            if dz > 2.5 and dx > .32 and ny > .9 and .46 < cy < .54:
                board = round((cx-.01)/.46)
                along = (z[g]-cz)/2.90
                tex[g,0] = 448 + along*(107 if board%2 else -107)
                tex[g,1] = 403 + (board*3%4)*30 + (x[g]-cx)*47
                shade[g] *= np.array([.94,.95,.99]) * (.95+.055*np.cos(board*2.35))
            elif dy > .8 and dx < .18 and dz < .18:
                # Vertical cedar piers have a darker foot at the deck.
                tex[g,0] = 260.5 + 119*np.clip((y[g]-.50)/1.0,0,1)
                tex[g,1] = 440 + np.clip((x[g]+z[g]-cx-cz)*49,-3.5,3.5)
                shade[g] *= [.88,.90,.92]
            elif ny < -.6 or cy < .43:
                shade[g] *= [.77,.81,.86]
        elif dx > 6 and dz > 2 and .28 < cy < .36 and ny > .92:
            tex[g,0] = 320 + (x[g]-cx)/dx*119
            tex[g,1] = (408 if name=='porch' else 488) + (z[g]-cz)/dz*39
            shade[g] *= [1.06,1.09,1.12]
        elif dy > 2.6 and cz > 2.2 and dx < .22 and dz < .22:
            # Put a short dark contact band at the heel and head of each post.
            # Run the grain from the deck all the way up to the roof framing.
            tex[g,0] = 260.5 + np.clip((y[g]-.32)/(y[g].max()-.32),0,1)*119
            tex[g,1] = 440 + np.clip((x[g]+z[g]-cx-cz)*45,-3.5,3.5)
            shade[g] *= [1.01,1.04,1.07]
        elif abs(ny) > .70 and ny < 0 and cy > 1.10:
            shade[g] *= [.79,.83,.88]
        elif 2.65 < cy < 3.42 and dy < .55:
            shade[g] *= [.88,.90,.94]
        elif cy < .35:
            shade[g] *= [.81,.84,.88]
    if name == 'fern':
        # Existing fern fronds are brightest at their raised edges.
        exposed = np.clip(.85*y + .43*np.hypot(x,z),0,1)
        shade *= (.58+.57*exposed[:,None])*[.90,1.,1.05]
    col[:,:3] = np.uint8(np.clip(col[:,:3]*shade+.5,0,255))
    assert np.all(tex >= 0) and np.all(tex < ATLAS_SIZE), source
    uv[:] = np.rint(tex*65535/np.array(ATLAS_SIZE))
    output.write_bytes(data)


if __name__ == '__main__':
    from forest_finish import build_atlas
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('source','output','textures'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    if args.source.resolve()==args.output.resolve():
        parser.error('Choose a separate output directory')
    args.output.mkdir(parents=True,exist_ok=True)
    args.textures.mkdir(parents=True,exist_ok=True)
    build_atlas(args.textures)
    for name in ('bridge', 'porch', 'logcabin', 'ranger', 'fern', 'cordwood', 'firewood', 'stump', 'fallen'):
        for path in args.source.glob(name+'.*glb'):
            finish(path,args.output/path.name)
