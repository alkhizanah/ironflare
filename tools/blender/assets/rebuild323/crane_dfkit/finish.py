"""Procedural crane materials."""
import bpy
from math import pi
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

base={'post':(204,138,5),'coat':(237,158,4),'tie':(173,100,6),'brace':(195,124,4),
      'gusset':(201,124,7),'zinc':(113,107,99),'shoe':(66,58,51),'cable':(44,40,38),
      'ballast':(163,154,138),'footing':(139,127,109),'cream':(206,195,170),'glass':(58,70,82),'vent':(116,113,108)}
props={k:(.71,.075) for k in base}
props.update(ballast=(.9,0),glass=(.23,.19),cable=(.69,.15),zinc=(.49,.41))
@cache
def texture(key):
    w,h=(96,512) if key in ('coat','brace','tie','post') else (176,176)
    rng=np.random.default_rng(821+sum(map(ord,key)))
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    noise=field(x,y,w,h,rng)
    grit=noise(w,h)
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    g=12*grit+6*noise(29,57)+7*noise(9,13)
    chips=(grit+noise(37,69)>2.41)&(edge<.105)
    g+=18*bell((edge-.039)/.025)-48*bell(edge/.021)
    if key in ('ballast','footing'):
        g+=21*grit+18*noise(25,35)+12*noise(74,23)-21*bell(edge/.077)
        g-=np.maximum(0,noise(37,8)-.43)*32*bell((1-y)/.56)
    elif key=='glass':
        g=24*y-9+8*np.sin(21*(y-.37*x))+8*noise(3,4)
        g-=32*(edge<.078)
        g+=37*bell((x-.5)/.017)
    elif key=='vent':
        g+=54*np.cos(2*pi*y*8)
    elif key=='gusset':
        for a in (.245,.755):
            for b in (.26,.74):
                r=np.hypot(x-a,y-b)
                g-=104*bell(r/.128)+46*bell((r-.122)/.022)
                g+=39*bell((r-.098)/.011)
    elif key in ('tie','brace','coat','post'):
        g-=43*bell(np.minimum(y,1-y)/.064)
        g+=11*np.sin(2*pi*x)
    rgb=np.float32(base[key])+g[:,:,None]
    if key in ('brace','coat','post','tie','gusset'):
        rgb[chips]=np.float32([112,89,70])+g[chips,None]*.53
        if key=='gusset':
            r=np.hypot(np.abs(x-.5)-.255,np.abs(y-.5)-.24)
            rgb[r<.083]=np.array([117,111,103])+g[r<.083,None]*.25

    rgba=np.ones((h,w,4),'f')
    rgba[:,:,:3]=np.clip(rgb,2,255)/255
    return rgba

def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('crane · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Crane '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value=.17
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = props[name]
    return mat
