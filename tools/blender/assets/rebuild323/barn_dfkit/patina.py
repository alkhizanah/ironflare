"""Baked timber courses, radial grain, fitted frost-cracked rubble and winter finishes."""
from pathlib import Path
import sys
import bpy
import numpy as np
from functools import cache
sys.path.append(str(Path(__file__).resolve().parents[1]/'alpine_dfkit'))
import surface

@cache
def bake(name, n):
    # Use the established alpine glazing and forged-metal recipes.
    if name in ('window', 'iron', 'snow', 'pine', 'oak'):
        return surface.pixels(name, n)*[.859, .908, .988]*255 if name == 'pine' else surface.pixels(name, n)*255
    rng = np.random.default_rng(940+sum(map(ord, name)))
    y, x = np.indices((n, n), dtype='f')/n
    def noise(w, h=None):
        h = h or w
        field = rng.standard_normal((h, w), dtype='f')
        tx = x*w
        ty = y*h
        ix = tx.astype('i')
        iy = ty.astype('i')
        u = tx-ix
        v = ty-iy
        return (((1-u)*field[iy, ix]+u*field[iy, (ix+1)%w])*(1-v)+
                ((1-u)*field[(iy+1)%h, ix]+u*field[(iy+1)%h, (ix+1)%w])*v).astype('f')
    def spot(t, s):
        return np.exp(-(t/s)**2)
    grain = rng.standard_normal(x.shape, dtype='f')
    def rgb(c, s):
        return np.array(c, 'f')+s[:, :, None]
    if name == 'bark':
        v = (y*8)%1
        course = (y*8).astype(int)
        t = y+.0026*noise(6, 11)+.00065*noise(33, 100)
        shade = 10*grain + 10*noise(25, 88)+8*noise(88, 388)+8*noise(160)
        shade += rng.uniform(-16, 12, 8)[course]+9*noise(5, 22)+8*noise(5, 133)
        for i in range(8):
            for j in range(3):
                dx = x-rng.uniform(.06, .94)
                dy = y-(i+rng.uniform(.24, .76))/8
                r = np.hypot(dx*1.66, dy*.79)
                t += dy*spot(r, .026)*1.4
                shade += spot(r, .02)*(21*np.cos(r*1335+noise(6, 9)) - 34)-60*spot(r, .007)
            for j in range(6):
                d = y-(i+rng.uniform(.13, .87))/8+.0015*noise(14, 4)+.0006*noise(93, 8)
                loc = spot(x-rng.random(), rng.uniform(.035, .22))
                shade += loc*(42*spot(d-.0014, .0013)-97*spot(d, .001))
        shade += np.sin(t*1048)*6+11*np.sin(t*1790+noise(6, 29))
        shade -= 49*np.maximum(0, noise(16, 407)-1.12)
        shade -= 50*spot(np.minimum(v, 1-v), .238)
        shade += 17*spot(v-.62, .22)
        return rgb((115, 86, 65), shade)
    if name == 'cut':
        xx = x-.48
        yy = y-.53
        rad = np.hypot(xx, yy)+.008*noise(7)+.0015*noise(27)
        shade = 12*grain+7*noise(67)+7*noise(13)+9*np.sin(rad*474)+7*np.sin(rad*281)
        shade -= 34*spot(rad, .041)+40*spot(rad-.472, .022)
        a = np.arctan2(yy, xx)
        for j in range(6):
            ang = (a-j*1.05+.05*noise(8)+.012*noise(71)+3.14)%6.28-3.14
            shade -= spot(ang*rad, .007)*104*np.clip((rad-rng.uniform(.04, .37))*50, 0, 1)
        return rgb((132, 99, 70), shade)
    if name == 'masonry':
        # Periodic warped Voronoi. The distance to a joint controls the worn arris.
        u = x*7+.068*noise(14)+.023*noise(48)
        v = y*9+.071*noise(12)+.024*noise(63)
        ix = np.floor(u).astype(int)
        iy = np.floor(v).astype(int)
        r = np.full_like(x, 100)
        second = r.copy()
        idx = ix.copy()
        px = rng.uniform(.14, .86, 63)
        py = rng.uniform(.12, .88, 63)
        for i in range(-1, 2):
            for j in range(-1, 2):
                k = (ix+i)%7+7*((iy+j)%9)
                d = np.hypot(u-(ix+i+px[k]), v-(iy+j+py[k]))
                second = np.minimum(second, np.maximum(r, d))
                idx = np.where(d < r, k, idx)
                r = np.minimum(r, d)
        gap = (second-r).astype('f')
        relief = np.minimum(1, gap/.25)
        shade = 13*grain+9*noise(92)+7*noise(39)+9*noise(12)+rng.uniform(-18, 20, 63)[idx]
        shade += np.clip(-np.gradient(relief, axis=0)*742, -36, 37)
        shade += 13*spot(gap-.159, .069)-43*spot(gap, .061)-7*r
        base = rgb((124, 115, 105), shade)
        base[:, :, 2] += rng.uniform(-5, 8, 63)[idx]
        return base
    if name == 'step':
        return rgb((115, 107, 100), grain*14+noise(51)*10+noise(12)*11+noise(4)*8)
    if name == 'ice':
        return rgb((179, 198, 219), noise(66, 3)*16+grain*5)


def material(key, cache):
    if key in cache:
        return cache[key]
    size = {'bark':1024, 'cut':256, 'masonry':768, 'iron':128, 'ice':128, 'snow':512}.get(key, 384)
    pixels = bake(key, size)
    rgba = np.ones((size, size, 4), dtype='f')
    rgba[:, :, :3] = np.clip(pixels, 5, 252)/255
    im = bpy.data.images.new('Barn '+key, size, size, alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    m = bpy.data.materials.new('Barn '+key)
    nodes = m.node_tree.nodes
    bs = nodes.get('Principled BSDF')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = im
    tex.location = (-510, 250)
    m.node_tree.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = {'window':.23, 'ice':.28, 'iron':.51}.get(key, .83)
    if key == 'iron':
        bs.inputs['Metallic'].default_value = .52
    cache[key] = m
    return m
