"""Seamless, layered granite bake. One geological strip per major rock.
The V coordinate measures height along the fracture, including the bevels.
"""
from functools import cache
import bpy
import numpy as np

# Strip resolution, base stone in sRGB, number of repeats around the shoulder.
STRATA = [
    (216, (95, 89, 82), 2), (244, (91, 84, 78), 2),
    (142, (126, 118, 110), 2), (110, (94, 85, 75), 1),
    (212, (88, 83, 77), 2), (116, (95, 89, 83), 1),
    (112, (90, 80, 69), 1),
    (384, (90, 80, 69), 1),  # planar patch on the capstone
    (512, (89, 82, 75), 1),   # two bearing surfaces, lighter bridge on right
]
HEIGHT = sum(s[0] for s in STRATA)
WIDTH = 1024


def v_band(i, t):
    return (sum(s[0] for s in STRATA[:i])+4+(STRATA[i][0]-8)*t)/HEIGHT


def bake(index):
    snow = index == -1
    h, rgb, _ = (256, (222, 231, 244), 1) if snow else STRATA[index]
    w = 256 if snow else WIDTH
    rng = np.random.default_rng(71+index)
    grain = rng.standard_normal((h, w), dtype='f')
    y, x = np.indices((h, w), dtype='f')
    x, y = (x+.5)/w, (y+.5)/h

    def noise(size, dx=0., dy=0., stretch=1.):
        a, b = max(2, round(w/size)), max(2, round(h/(size*stretch)))
        grid = rng.standard_normal((b, a), dtype='f')
        u, v = (x+dx)*a%a, (y+dy)*b%b
        i, j = u.astype('i')%a, v.astype('i')%b
        k, l = (i+1)%a, (j+1)%b
        u, v = u-i, v-j
        return ((1-u)*(1-v)*grid[j, i]+u*(1-v)*grid[j, k]+
                (1-u)*v*grid[l, i]+u*v*grid[l, k]).astype('f')

    def mix(col, target, f):
        return col+np.clip(f, 0, 1)[:, :, None]*(np.array(target, dtype='f')-col)

    if snow:
        return np.array(rgb, dtype='f')+(6*noise(7)+6*grain+8*noise(2))[:, :, None]
    coarse, fine, grit = noise(24), noise(5), noise(2)
    dx = (coarse*3+fine*1.6+grit*.75)/w
    dy = (noise(31)*4+noise(6)*2.1+grit*.9)/h
    deep = noise(67, dx, dy, 1.45)
    matrix = noise(14, dx, dy)
    iron = noise(44, dx, dy, 1.5)+.32*matrix+.21*grit
    # Broken pale feldspar ribbons and graphite seams on different scales.
    vein = abs(noise(85, dx, dy, .6)+matrix*.06+fine*.04)
    fissure = abs(noise(103, dx*.45, dy*.45, 1.5)+fine*.02)
    relief = 12*coarse+19*matrix+14*fine+21*grit
    slope = relief-.52*np.roll(relief, 1, 0)-.48*np.roll(relief, 1, 1)
    light = 10*deep+relief*.63+slope*1.29+23*grain-14
    light += np.maximum(0, 1-vein*7)*28
    light -= np.maximum(0, 1-fissure*22)*59
    light += (grit+.63*fine+.55*grain > 1.21)*46
    light -= (grit-.7*grain < -1.02)*26
    # Damp contact zone along the bearing edge. Add an exposed chipped arris.
    light += 11*np.exp(-((y-.70+fine*.032)/.082)**2)
    if index < 7: light -= 29*np.clip(1-y*4.6+.12*fine, 0, 1)
    def exposure_patch(u, width):
        # Soft variations in the matrix along one ledge.
        return np.exp(-(((x-u+.5)%1-.5)/width)**2)
    if index == 3:
        light += 11*exposure_patch(.875,.128)-12*exposure_patch(.704,.094)
    if index == 5:
        light += 16*exposure_patch(.245,.155)-19*exposure_patch(.737,.152)
    if index == 6:
        light += 11*exposure_patch(.252,.119)-11*exposure_patch(.604,.119)
    col = np.array(rgb, dtype='f')+light[:, :, None]
    col += np.clip(iron-.22, 0, 1)[:, :, None]*np.array((26, 9, -7), 'f')
    lichen = noise(11)+.46*grit+.27*grain
    col = mix(col, (143, 139, 101), (lichen-1.88)*1.6)
    if index == 8:
        # No cylindrical exposure bands on the broad split faces.
        return col + 34*(x>.5)[:,:,None]
    if index == 7:
        # Connect the sheltered rim to the snow mound, leaving the scoured
        # side of the top plane open. Coordinates correspond to slab()'s UVs.
        px, py = (x-.5)/.78, (y-.5)/2.18
        scoured = .036+.104*np.exp(-((py-.076)/.068)**2)
        flow = scoured-px+.009*coarse+.005*fine+.003*grain
        return mix(col, np.array((209,219,237),'f')+(7*grit+6*grain+6*matrix)[:,:,None],flow*105+.5)
    # Local drifts sit along the lip, with grain scattered beyond the wet edge.
    # (centre along the ledge, half width, depth down the side)
    deposits = [
        [(.49,.126,.14),(.91,.085,.15)], [(.39,.132,.17),(.83,.095,.15)],
        [(.285,.12,.19),(.71,.07,.15)], [(.794,.13,.311)],
        [(.083,.123,.148),(.72,.077,.099)], [(.68,.096,.14)],
        [(.964,.203,.61),(.094,.102,.465),(.75,.18,.38),(.54,.09,.19)],
    ]
    edge = np.zeros_like(x)
    for u,r,d in deposits[index]:
        delta = abs((x-u+.5)%1-.5)/r
        edge = np.maximum(edge,d*np.sqrt(np.maximum(0,1-delta*delta)))
    rim = y-1.025+edge+.034*coarse+.02*fine+.027*grit+.016*grain
    weight = np.clip(rim*40+.4,0,1)*np.clip(edge*23,0,1)
    if index == 0:
        # Short frost tongues follow the stone up out of each foot drift.
        edge = .286*exposure_patch(.116,.086)+.145*exposure_patch(.236,.047)
        edge += .221*exposure_patch(.556,.086)+.103*exposure_patch(.638,.045)
        frost = edge-y+.035*coarse+.031*grit+.018*grain+.022*matrix
        weight = np.maximum(weight,np.clip(32*frost,0,1)*np.clip(23*edge,0,1))
    col = mix(col, np.array((209,219,237),'f')+(8*grit+7*grain+6*matrix)[:,:,None],weight)
    return col


@cache
def atlas(name):
    data = np.vstack([bake(i) for i in range(len(STRATA))]) if name == 'granite' else bake(-1)
    rgba = np.ones((*data.shape[:2], 4), dtype='f')
    rgba[:, :, :3] = np.clip(data, 6, 251)/255
    return rgba


def material(name):
    pixels = atlas(name)
    h, w = pixels.shape[:2]
    image = bpy.data.images.new('Trail · '+name, w, h, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Cairn '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510, 250)
    mat.node_tree.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = .88 if name == 'granite' else .79
    return mat
