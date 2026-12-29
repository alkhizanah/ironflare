"""Deterministic weathered coatings and fittings for the alpine station."""
from functools import cache
import numpy as np
import bpy

# sRGB, roughness, metallic response, texture size
PALETTE = {
    'graphite': ((52,54,54),.48,.62,128,512),
    'stay': ((42,40,39),.48,.50,64,256),
    'brace': ((50,62,53),.61,.36,64,256),
    'tie': ((112,114,113),.42,.62,72,256),
    'anchor': ((71,70,68),.71,.38,128,128),
    'white': ((251,245,233),.34,.05,256,128),
    'cup': ((31,33,35),.42,.28,96,96),
    'vane': ((200,87,5),.73,.54,160,160),
    'snow': ((246,247,254),.92,0,256,256),
    'sleeper': ((60,53,46),.81,0,384,112),
    'stake': ((66,90,66),.78,.06,64,384),
    'cabinet': ((138,141,142),.43,.34,176,256),
    'panel': ((101,156,197),.51,.13,256,320),
}


@cache
def texture(name):
    colour,_,_,w,h = PALETTE[name]
    y,x = np.indices((h,w),dtype='f')
    x,y = (x+.5)/w,(y+.5)/h
    rng = np.random.default_rng(56000+sum(ord(c) for c in name))

    def noise(a,b):
        grid = rng.standard_normal((b,a),dtype='f')
        u,v = x*a,y*b
        i,j = u.astype('i'),v.astype('i')
        u,v = u-i,v-j
        return ((1-u)*(1-v)*grid[j,i]+u*(1-v)*grid[j,(i+1)%a]+
                (1-u)*v*grid[(j+1)%b,i]+u*v*grid[(j+1)%b,(i+1)%a]).astype('f')

    def spot(d,s):
        return np.exp(-(d/s)**2)

    def mix(rgb,c,f):
        return rgb+(np.array(c,'f')-rgb)*np.clip(f,0,1)[:,:,None]

    grit = rng.standard_normal((h,w),dtype='f')
    scales = noise(w//3,h//3)
    patch = noise(13,24)
    stain = noise(5,8)
    edge = np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    value = 8*grit+9*scales+6*stain+8*patch
    if name in ('white','cup','vane','snow'):
        value *= .49
    rgb = np.array(colour,'f')+value[:,:,None]
    if name=='snow':
        rgb += (5*noise(34,36)+5*grit)[:,:,None]
    elif name=='sleeper':
        seam = np.minimum(abs(y-.49),abs(y-.46))
        wood = noise(13,54)*11+noise(6,85)*14+noise(4,19)*9
        wood -= 44*spot(seam,.013)+49*spot(x-.47,.007)+29*spot(edge,.031)
        wood += 21*spot(y-.526,.016)+24*spot(x-.48,.005)
        rgb += wood[:,:,None]
        rgb = mix(rgb,(204,214,228),(y-.967+.037*patch+.022*grit)*47)
    elif name=='stake':
        band = ((y>.5/1.3)&(y<.68/1.3))|((y>.9/1.3)&(y<1.08/1.3))
        rgb = mix(rgb,np.array((22,24,25),'f')+.4*value[:,:,None],band)
        rgb += (6*noise(17,6)+7*spot(y-.984,.007))[:,:,None]
    elif name=='stay':
        rgb += (8*np.sin((x*6+y*24)*6.283)+3*noise(15,74))[:,:,None]
    elif name in ('panel','cabinet'):
        # Paint loss concentrates on folded edges, screw sockets and drain holes.
        d = edge
        scratches = noise(73,48)+.5*grit+.43*patch
        rgb = mix(rgb,(77,64,52),(scratches+.93*spot(d,.11)-2.2)*3.8)
        rgb += (-62*spot(d-.012,.014)+21*spot(d-.033,.007))[:,:,None]
        for a in (.068,.932):
            for b in (.051,.949):
                r = np.hypot((x-a)*.755,y-b)
                rgb -= (69*spot(r,.025))[:,:,None]
                rgb = mix(rgb,(31,34,34),(.019-r)*370)
                rgb = mix(rgb,(173,171,161),(.014-r)*360)
                rgb += (56*spot(np.hypot((x-a+.005)*.755,y-b-.005),.006))[:,:,None]
        if name=='cabinet':
            for c in (.81,.68,.55):
                mask = np.minimum(np.minimum(x-.105,.895-x),.042-abs(y-c))
                rgb = mix(rgb,(28,31,33),mask*225)
                rgb += ((54*spot(y-c-.045,.016)-37*spot(y-c+.065,.023))*(x>.093)*(x<.907))[:,:,None]
    elif name=='anchor':
        rgb += (-19*spot(edge,.054)+9*noise(19,23))[:,:,None]
        rgb = mix(rgb,(215,223,232),(y-.924+.037*patch+.009*grit)*34)
    elif name=='white':
        rgb -= (181*spot(y-.066,.118)+16*spot(y-.82,.04))[:,:,None]
        rgb = mix(rgb,(130,115,96),(patch+.68*grit+.55*scales-1.61)*.87)
    elif name=='vane':
        rgb -= (47*spot(edge,.038))[:,:,None]
    elif name in ('tie','graphite','brace'):
        rgb += (9*noise(13,5)+11*np.maximum(0,scales+patch-.63))[:,:,None]
        if name=='tie':
            for t in (.093,.907):
                r = np.hypot((y-t)*9,x-.5)
                rgb += (-92*spot(r,.31)+86*spot(r,.17)+34*spot(r-.24,.047))[:,:,None]
        else:
            rgb = mix(rgb,(106,79,53),(patch+.54*grit+scales-2.14)*.57)
    pixels = np.ones((h,w,4),dtype='f')
    pixels[:,:,:3] = np.clip(rgb,4,252)/255
    return pixels


def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('Anemometer · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Mast '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = PALETTE[name][1:3]
    return mat
