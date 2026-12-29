"""Paint and wear bakes built in memory. All tiers use the same packed images."""
import bpy
import numpy as np
from functools import cache

PALETTE = {
    'steel': ((67, 66, 66), 128, 1024, .62, .44),
    'leather': ((96, 60, 40), 112, 512, .7, 0),
    'heel': ((42, 40, 39), 256, 320, .61, .09),
    'rubber': ((36, 35, 37), 256, 256, .56, .04),
    'chrome': ((174, 169, 158), 128, 256, .39, .67),
    'ratchet': ((155, 149, 143), 128, 256, .43, .48),
    'maple': ((189, 134, 77), 96, 512, .62, .04),
    'powder': ((223, 231, 242), 256, 512, .88, 0),
    'topside': ((0, 0, 0), 768, 1024, .45, .055),
    'running': ((0, 0, 0), 768, 1024, .55, .025),
}

@cache
def image_pixels(mat):
    color, w, h, _, _ = PALETTE[mat]
    rng = np.random.default_rng(612+sum(map(ord, mat)))
    y, x = np.indices((h, w), dtype='f')
    x = (x+.5)/w
    y = (y+.5)/h

    def noise(a, b):
        field = rng.standard_normal((b, a), dtype='f')
        u, v = x*a, y*b
        i, j = u.astype('i'), v.astype('i')
        k, l = (i+1)%a, (j+1)%b
        u -= i
        v -= j
        return ((1-u)*(1-v)*field[j, i]+u*(1-v)*field[j, k]+
                (1-u)*v*field[l, i]+u*v*field[l, k])
    def spot(d, r):
        return np.exp(-(d/r)**2)
    def mix(rgb, c, t):
        t = np.clip(t, 0, 1)[:, :, None]
        return rgb*(1-t)+t*np.array(c, 'f')

    grain = rng.standard_normal((h, w), dtype='f')
    fine = noise(w//3, h//3)
    broad = noise(6, 25)
    d = np.minimum(x, 1-x)
    value = 6*grain+6*fine+4*broad
    rgb = np.array(color, dtype='f')+value[:, :, None]
    if mat in ('topside', 'running'):
        u = x*3%1
        edge = np.minimum(u, 1-u)
        tone = np.array([(73, 161, 185), (200, 66, 43), (48, 105, 154)], 'f')[(x*3).astype(int)]
        mask = noise(45, 52)*.23+noise(162, 238)*.37+grain*.25
        weather = 10*noise(10, 13)+9*noise(174, 21)+7*fine+9*grain
        weather -= np.maximum(0, noise(502, 28)-1.5)*25
        rgb = tone+weather[:, :, None]
        if mat == 'topside':
            stripe = (abs(y-.49-.132*(u-.5)) < .029)&(edge > .117)
            rgb = mix(rgb, np.array((225, 223, 218), 'f')+value[:, :, None], stripe)
            # Soft contact pigment under the rubber foot pads.
            for level in (.258, .675):
                shade = spot((u-.5)**2, .163)*spot(y-level, .045)
                rgb *= 1-.30*shade[:, :, None]
        else:
            rgb *= .89
        rim = spot(edge, .033)+spot(1-y, .029)+spot(y, .018)
        dents = np.clip((mask+.77*rim-.939)*3, 0, 1)
        rgb = mix(rgb, (172, 111, 57), dents)
        rgb = mix(rgb, (210, 162, 96), np.maximum(edge < .015, (rim+mask*.22-1.04)*7))
        salt = .69*noise(166, 271)+.43*grain+.22*noise(36, 51)
        pack = .46*spot(1-y, .14)+.30*spot(y, .18)+.17*rim
        rgb = mix(rgb, (228, 235, 239), np.clip((salt+pack-1.44)*3, 0, 1))
    elif mat == 'steel':
        scale = noise(36, 182)
        corrosion = scale*.66+grain*.53+.33*broad+.67*spot(d, .11)
        rgb += ((38*spot(d-.031, .019)-26*spot(d, .022))+
              7*noise(32, 21)+8*noise(96, 41))[:, :, None]
        rgb = mix(rgb, (141, 101, 71), (corrosion-.91)*1.39)
        rgb = mix(rgb, (183, 171, 152), (corrosion-1.66)*2)
    elif mat == 'leather':
        rgb += (8*noise(33, 94)+6*noise(19, 103)-25*spot(d, .066)+34*spot(d-.08, .035))[:, :, None]
        rgb = mix(rgb, (176, 137, 90), spot(d-.139, .017)*(np.sin(y*151) > .05))
    elif mat == 'maple':
        rgb += (np.sin(x*106+broad*.9)*17+10*noise(24, 14))[:, :, None]
        rgb = mix(rgb, (88, 82, 75), d < .13)
        rgb = mix(rgb, (190, 182, 165), d < .061)
    elif mat == 'heel':
        # Embossed relief, recessed vents and corner fasteners on the highback.
        rgb += (7*noise(26, 32)+4*np.sin(110*x))[:, :, None]
        for xx in (.42, .69):
            r = np.hypot((x-xx)-.25*(y-.71), np.maximum(abs(y-.71)-.054, 0)*1.25)
            rgb += (19*spot(r-.056, .012)-29*(r < .047))[:, :, None]
        for xx in (.26, .81):
            r = np.hypot(x-xx, (y-.414)*1.2)
            rgb = mix(rgb, (22, 21, 20), r < .057)
            rgb = mix(rgb, (157, 144, 126), r < .041)
            rgb = mix(rgb, (66, 55, 49), r < .027)
        rgb += 28*spot(y-.94, .012)[:, :, None]
    elif mat == 'rubber':
        rgb += (16*spot(d-.04, .038)+np.sin(x*104)*3)[:, :, None]
    elif mat == 'ratchet':
        rgb += (-95*spot(y*11%1-.33, .11)+53*spot(y*11%1-.58, .135)-46*spot(d, .15))[:, :, None]
    elif mat == 'powder':
        rgb += (8*noise(24, 58)+3*grain+3*broad)[:, :, None]
    return np.clip(rgb, 5, 250)/255


def material(name):
    _, w, h, rough, metal = PALETTE[name]
    rgba = np.ones((h, w, 4), dtype='f')
    rgba[:, :, :3] = image_pixels(name)
    image = bpy.data.images.new('Ski room · '+name, w, h, alpha=False)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    mat = bpy.data.materials.new('Boards '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510, 250)
    mat.node_tree.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    return mat
