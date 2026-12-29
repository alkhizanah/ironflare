"""Procedural fence materials."""
import bpy
import numpy as np
from functools import cache
from PIL import Image

def field(x,y,w,h,rng):
    def noise(u,v):
        a=rng.standard_normal((v,u),dtype='f')
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    return noise

def bell(t):
    return np.exp(-t*t)

props={'rubber':(.89,.02),'reflectors':(.82,.015),'post':(.59,.29),'rail':(.64,.30),'top':(.63,.27),
       'wire':(.66,.22),'cap':(.52,.35),'clamp':(.54,.27),'socket':(.68,.37)}
@cache
def texture(key):
    w,h={'rail':(60,704),'top':(60,704),'post':(64,768),'rubber':(160,192),'reflectors':(544,80),
         'clamp':(224,104),'cap':(96,96),'wire':(48,256),'socket':(128,96)}[key]
    rng=np.random.default_rng(550+sum(map(ord,key)))
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    noise=field(x,y,w,h,rng)
    grit=noise(w,h)
    if key in ('rubber','reflectors'):
        f=34+11*grit+6*noise(51,22)+3*noise(16,11)
        f+=31*(noise(w//2,h//2)+grit>2.31)
        if key=='reflectors':
            d=np.minimum(np.minimum(y,1-y),np.minimum(x,1-x)*7.)
            f+=17*bell((d-.06)/.035)
        rgb=f[:,:,None]+np.float32([3,1,0])
        if key=='reflectors':
            u=np.abs(np.abs(x-.5)-.27778)
            v=np.abs(y-.444)
            rgb[(u<.067)&(v<.107)]*=.45
            mask=(u<.059)&(v<.082)
            rgb[mask]=np.float32([144,97,29])+grit[mask,None]*14
    else:
        # Small faceted zinc spangles plus bright burnishing at arrises.
        tones={'post':157,'rail':148,'top':164,'wire':76,'cap':162,'socket':128,'clamp':158}
        f=tones[key]+15*noise(w//4,h//4)+9*noise(w//8,h//9)+15*grit+7*noise(11,17)
        if key in ('post','rail','top'):
            d=np.minimum(x,1-x)
            f+=43*bell((d-.142)/.047)-97*bell(d/.091)
            f-=41*bell(np.minimum(y,1-y)/.0088)
            if key=='post':f-=np.maximum(0,.16-y)*(75+53*noise(19,21))
        if key in ('clamp','socket','cap'):
            d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
            f+=34*bell((d-.061)/.032)-59*bell(d/.038)
        if key=='clamp':
            a=(np.abs(x-.5)-.05/.188)*2.21
            b=y-.5
            r=np.hypot(a,b)
            f-=99*bell((r-.247)/.039)
            f+=49*bell((r-.205)/.022)
            f=np.where(r<.192,136+345*(b-a)+11*grit,f)
        rgb=f[:,:,None]+np.float32([-5,-1,3])
    rgba=np.ones((h,w,4),'f')
    rgba[:,:,:3]=np.clip(rgb,2,255)/255
    return rgba

def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('construction_fence · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Fence '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value=.24 if name in ('wire','rubber','reflectors') else .44
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = props[name]
    return mat
