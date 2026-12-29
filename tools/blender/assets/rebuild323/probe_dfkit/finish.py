"""Deterministic weathered coatings and fittings for probe."""
from functools import cache
import numpy as np
import bpy

# sRGB, roughness, metallic response, texture size
PALETTE = {
    'snow': ((229,234,248),.96,0,512,512),
    'cut': ((227,233,245),.95,0,512,320),
    'rims': ((74,72,70),.42,.54,128,144),
    'black': ((43,42,41),.47,.53,128,192),
    'alloy': ((164,160,162),.42,.62,128,512),
    'blade': ((41,40,42),.57,.46,320,384),
    'grip': ((196,87,13),.69,.27,128,176),
    'shaft': ((200,93,15),.71,.31,128,400),
    'red': ((194,50,4),.55,.22,128,96),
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
    rgb=np.array(colour,'f')+value[:,:,None]
    if name in ('snow','cut'):
        # Multiscale relief of compacted clumps and loose frost.
        hmap=noise(12,13)*4+noise(28,25)*4+noise(52,55)*3+noise(106,112)*2.5+scales*2+grit*.38
        relief=6*(np.roll(hmap,4,0)-np.roll(hmap,2,1))
        shade=relief*.75+7*grit+5*stain+9*patch+np.minimum(0,hmap)*1.73
        rgb=np.array(colour,'f')+shade[:,:,None]
        if name=='cut':
            # Softly compress the excavated face and break the lip with ice clumps.
            crumb=.019*patch+.015*noise(24,12)+.011*scales
            edge=np.minimum(np.minimum(x-.298,.779-x),np.minimum((y-.208)*.72,(.681-.21*(x-.35)-y)*.68))
            shade=np.clip((edge+crumb)*10.1,0,1)
            rgb-=shade[:,:,None]*np.array((82,76,67),'f')
    elif name=='blade':
        lip=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
        lip=np.minimum(lip,np.minimum(x,1-x)-np.maximum(0,y-.762)*.79)
        rgb+=(79*spot(lip-.018,.009)-17*spot(lip-.033,.009)+5*noise(33,6))[:,:,None]
        for t in (.25,.75):
            rgb+=((54*spot(x-t,.009)-16*spot(x-t-.016,.012))*np.clip((.705-y)*19,0,1))[:,:,None]
        rgb=mix(rgb,(224,231,239),(.32+.054*noise(25,26)+.081*grit-y)*8)
        rgb=mix(rgb,(170,181,196),(grit+patch*.6+scales-2.57)*1.23)
    elif name in ('shaft','grip','red'):
        if name=='shaft':
            grooves=spot(((y*21+.5)%1)-.5,.113)*np.clip((y-.506)*29,0,1)
            rgb+=(-66*grooves+24*np.roll(grooves,4,0))[:,:,None]
        if name=='grip':
            rgb-=spot(((y*17+.5)%1)-.5,.076)[:,:,None]*24
        rgb=mix(rgb,(239,193,131),(.8*grit+scales+.7*patch-2.24)*1.28)
    else:
        rgb+=(noise(26,6)*10-32*spot(np.minimum(y,1-y),.028))[:,:,None]
        rgb=mix(rgb,(70,56,48) if name=='alloy' else (151,151,149),(patch+.76*grit+scales-1.99)*1.3)
    pixels = np.ones((h,w,4),dtype='f')
    pixels[:,:,:3] = np.clip(rgb,4,252)/255
    return pixels


def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('probe · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Probe '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = PALETTE[name][1:3]
    return mat
