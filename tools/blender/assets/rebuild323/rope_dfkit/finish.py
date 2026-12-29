"""Deterministic weathered coatings and fittings for rope."""
from functools import cache
import numpy as np
import bpy

# sRGB, roughness, metallic response, texture size
PALETTE={
    'haul': ((85,83,79),.67,.71,192,384),
    'swage': ((85,83,80),.61,.58,160,256),
    'ends': ((79,76,72),.73,.35,128,128),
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
    if name=='haul':
        # Six strands around a steel centre. One full turn of lay per 347 mm.
        phase=(6*(x+y))%1
        ribs=38*np.sin(phase*np.pi)-102*spot(phase-.023,.061)-43*spot(phase-.963,.043)
        ribs+=36*spot(phase-.36,.123)+10*np.sin(2*np.pi*(42*x+30*y))
        # The outward-facing lower wires are oiled. Keep a burnished upper track.
        crown=28*np.cos((x-.728)*np.pi*2)-23
        rgb+=(ribs*1.22+4*grit+crown)[:,:,None]
    elif name=='swage':
        ring=np.minimum(y,1-y)
        rgb+=(48*spot(ring-.025,.013)-33*spot(ring-.056,.015)+8*noise(19,5))[:,:,None]
    else:
        # Bundle cross-section on the four cut faces.
        circles=[(.5,.5)]+[(.5+.297*np.cos(a*np.pi/3),.5+.297*np.sin(a*np.pi/3)) for a in range(6)]
        r=np.minimum.reduce([np.hypot(x-a,y-b) for a,b in circles])
        rgb+=(37*spot(r,.132)-45*spot(r-.15,.019)+21*spot(r-.111,.01))[:,:,None]
    pixels = np.ones((h,w,4),dtype='f')
    pixels[:,:,:3] = np.clip(rgb,4,252)/255
    return pixels


def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('rope · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Rope '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = PALETTE[name][1:3]
    return mat
