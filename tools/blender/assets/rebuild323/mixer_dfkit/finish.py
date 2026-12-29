"""Compact, padded finish atlases. Each layer has its own physical scale."""
import bpy
import numpy as np
from functools import cache
from PIL import Image

layout={
 'enamel':{'paint':(768,352),'plate':(154,154),'vent':(174,174),'bearing':(92,92),'case':(96,96)},
 'metal':{'gear':(768,48),'rim':(510,36),'inside':(384,128),'leg':(68,268),'iron':(128,68),'blade':(76,124),'hub':(92,92)},
 'tires':{'tire':(364,64),'rubber':(84,68),'sidewall':(188,188),'hubcap':(188,188)}}
group={k:g for g,d in layout.items() for k in d}


def bell(t):
    return np.exp(-t*t)


def surface(key,w,h):
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    rng=np.random.default_rng(sum((j+1)*ord(a) for j,a in enumerate(key)))
    def n(a,b):
        return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
    grit=n(w,h)
    rough=n(w//2,h//2)
    wide=n(11,7)
    pits=grit*.58+rough*.72+n(48,22)*.43
    edges=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    r=np.hypot(x-.5,y-.5)
    a=np.arctan2(y-.5,x-.5)
    def rivets(r0,count,size):
        d=np.hypot((r-r0),r0*((a+np.pi/count)%(2*np.pi/count)-np.pi/count))
        return 100*bell((d/size)**3)-65*bell((d/(size*1.45))**4)+51*bell((d-size*.74)/(.21*size))
    def tint(base,f):
        return np.float32(base)+f[:,:,None]
    f=14*grit+10*rough+9*wide
    if group[key]=='enamel':
        base=(255,179,19)
        f=8*grit+6*rough+6*wide
        wear=.8*bell(edges/.031)
        if key=='paint':
            base=(242,154,16)
            wear=bell((y-1)/.093)+.55*bell((y-.49)/.059)+.33*bell(y/.043)
            f-=19*bell((y-.483)/.094)+24*bell((y-.43)/.020)+14*bell((y-.55)/.019)
            # Drips follow gravity from the rolled lip and around the gear.
            for i in range(73):
                t=rng.random()
                length=rng.uniform(.016,.116)
                seam=x-t+.004*np.cos(2*np.pi*t)*(1-y)+.00093*n(1,16)
                run=bell(seam/rng.uniform(.0009,.0036))*np.exp(-(1-y)/length)
                f-=run*rng.uniform(28,73)
                wear+=1.72*run
            f-=21*bell((y-.117)/.009)
            f+=12*bell((y-.126)/.008)
        elif key=='vent':
            for i in range(5):
                t=y-.26-i*.12
                d=np.hypot(np.maximum(0,abs(x-.5)-.274),t)
                f+=52*bell((d-.045)/.012)-38*bell((d-.032)/.01)-105*bell((d/.031)**3)
                f+=27*bell((t-.040)/.014)*(abs(x-.5)<.255)
            for i in [.128,.872]:
                for j in [.115,.885]:
                    d=np.hypot(x-i,y-j)
                    f+=93*bell(d/.017)-100*bell(d/.029)
        elif key in ('plate','bearing'):
            f+=rivets(.39,8 if key=='plate' else 4,.034 if key=='plate' else .055)
            f+=24*bell((r-.479)/.013)-47*bell((r-.452)/.012)
            if key=='bearing':f+=34*bell((r-.289)/.024)-46*bell((r-.312)/.023)
        rgb=tint(base,f)
        rgb[:,:,2]=np.minimum(rgb[:,:,2],24)
        if key=='paint':
            # Cool shade from the drive hoop across the front of the lower bowl.
            near=.5-.5*np.sin(x*2*np.pi)
            rgb+=(y<.51)[:,:,None]*((1-near[:,:,None])*np.float32((25,29,24))-near[:,:,None]**2*np.float32((55,38,10)))
        damage=pits>2.10-1.20*wear
        rgb[damage]=np.float32((121,104,83))+grit[damage,None]*17
        dark=pits<-2.52+wear
        rgb[dark]=np.float32((79,55,34))+grit[dark,None]*8
        if key in ('plate','bearing','vent'):
            if key=='vent':
                d=np.hypot(np.minimum(x,1-x)-.128,np.minimum(y,1-y)-.115)/.030
            else:
                count=8 if key=='plate' else 4
                size=.044 if count==8 else .06
                d=np.hypot(r-.39,.39*((a+np.pi/count)%(2*np.pi/count)-np.pi/count))/size
            bolt=tint((135,126,111),19*grit+58*bell((d-.57)/.175)-84*bell((d-.93)/.24))
            rgb=np.where((d<1.17)[:,:,None],bolt,rgb)
            if key=='plate':rgb-=59*bell((r-.47)/.014)[:,:,None]
    elif key=='tire':
        v=abs(y-.5)
        grooves=abs(((26*x+1.4*v)%1)-.5)
        f-=32*bell(grooves/.116)+25*bell((v-.167)/.031)
        f+=33*bell((grooves-.14)/.072)+24*bell((v-.192)/.025)
        rgb=tint((56,50,46),f*.74)
    elif key in ('sidewall','hubcap'):
        f+=19*np.sin(143*r)*bell((r-.403)/.058)+27*bell((r-.305)/.009)
        tire=tint((64,57,51),f*.66)
        f+=53*bell((r-.242)/.011)-41*bell((r-.211)/.022)+34*bell((r-.139)/.008)
        f+=rivets(.121,5,.016)+76*bell((r-.061)/.008)-37*bell((r-.075)/.009)+39*bell((r/.053)**3)
        rgb=np.where((r<.278)[:,:,None],tint((88,76,61),f*.78),tire)
    elif key in ('inside','blade'):
        rgb=tint((143,127,108) if key=="inside" else (156,139,109),f*1.23+13*y+17*n(39,9))
    elif key in ('gear','rim'):
        f+=43*bell((y-.855)/.046)-40*bell((y-.156)/.077)
        if key=='gear':
            d=np.hypot(19*x%1-.5, .57*(y-.5))
            f+=54*bell((d-.029)/.019)-51*bell((d-.058)/.015)
        rgb=tint((122,102,86) if key=='gear' else (131,116,96),f*.78)
    else:
        f+=32*bell((edges-.052)/.03)
        if key=='hub':
            f+=71*bell((r-.31)/.036)-48*bell((r-.36)/.033)
        rgb=tint({'leg':(48,42,39),'iron':(62,54,46),'hub':(106,92,77),'rubber':(48,44,41)}[key],f*.63)
        stain=pits>1.86
        rgb[stain]=np.float32((136,108,77))+grit[stain,None]*12
    return np.clip(rgb,2,255)/255


@cache
def atlas(name):
    gutter=5
    width=max(w for w,h in layout[name].values())+gutter*2
    regions={}
    x=y=row=0
    for key,(w,h) in layout[name].items():
        if x+w+2*gutter>width:
            y+=row
            row=x=0
        regions[key]=(x+gutter,y+gutter,w,h)
        x+=w+2*gutter
        row=max(row,h+2*gutter)
    rgba=np.ones((y+row,width,4),'f')
    for key,(x,y,w,h) in regions.items():
        layer=surface(key,w,h)
        rgba[y-gutter:y+h+gutter,x-gutter:x+w+gutter,:3]=np.pad(layer,((gutter,gutter),(gutter,gutter),(0,0)),'edge')
    return rgba,regions


def atlas_uv(key,uv):
    pixels,regions=atlas(group[key])
    a,b,w,h=regions[key]
    u,v=uv
    return ((a+.5+u*(w-1))/pixels.shape[1],(b+.5+v*(h-1))/pixels.shape[0])


def material(name):
    pixels=atlas(name)[0]
    h,w=pixels.shape[:2]
    image=bpy.data.images.new('Mixer · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat=bpy.data.materials.new('Mixer '+name)
    nodes=mat.node_tree.nodes
    bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value={'enamel':.012,'metal':.22,'tires':.085}[name]
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value={'enamel':(.67,.19),'metal':(.77,.28),'tires':(.91,.01)}[name]
    return mat
