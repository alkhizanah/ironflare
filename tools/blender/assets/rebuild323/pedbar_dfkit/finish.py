"""Compact, padded finish atlases. Each layer has its own physical scale."""
import bpy
import numpy as np
from functools import cache
from PIL import Image

def bell(t):
    return np.exp(-t*t)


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
    image=bpy.data.images.new('Pedbar · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat=bpy.data.materials.new('Pedbar '+name)
    nodes=mat.node_tree.nodes
    bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value={'frame':.18,'board':.05,'iron':.21}[name]
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value={'frame':(.73,.07),'board':(.61,.025),'iron':(.78,.20)}[name]
    return mat

layout={'frame':{'rail':(668,26),'bottom':(668,26),'post0':(27,368),'post1':(27,368),
                 'picket':(18,146),'through':(18,203),'hem':(242,16)},
        'board':{'stripes':(960,182)},
        'iron':{'bolt':(80,64),'zinc':(64,48),'leg':(48,110),'fastener':(48,48),'pad0':(132,58),'pad1':(132,58)}}
group={k:g for g,d in layout.items() for k in d}


def surface(key,w,h):
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    rng=np.random.default_rng(sum((j+1)*ord(a) for j,a in enumerate(key)))
    def n(a,b):
        return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
    grit=n(w,h)
    rough=n(w//2,h//2)
    wide=n(max(3,w//18),max(3,h//18))
    u=np.minimum(x,1-x)
    v=np.minimum(y,1-y)
    edge=np.minimum(u,v)
    noise=grit*.5+rough*.75+.58*wide
    def tint(c,f):
        return np.float32(c)+f[:,:,None]
    if key=='stripes':
        # Each repeat is 38 cm wide. Mapping in world X makes the back
        # a true reversed pattern with the same endpoints and abrasions.
        q=(5*x-.42*y+.005)%1
        f=4*grit+3*rough+3*wide+3*np.cos(2*np.pi*(150*x+17*y)% (2*np.pi))
        f+=14*bell((v-.023)/.009)-43*bell(v/.013)
        orange=tint([212,52,2],f)
        white=tint([211,199,184],f)
        rgb=np.where((q<.513)[:,:,None],orange,white)
        p=3.30-1.28*bell(y/.284)
        # Tire rubs and irregular dried earth collect by the lower hem.
        for i in range(12):
            r=np.hypot((x-rng.uniform(.02,.99))*5.22,y-rng.uniform(.002,.31))
            p-=2.18*bell(r/rng.uniform(.035,.141))
        stain=noise>p
        rgb[stain]=rgb[stain]*.45+np.float32([121,81,51])*.55
    elif group[key]=='frame':
        f=6*grit+3*rough+3*wide+21*bell((edge-.085)/.043)-36*bell(edge/.046)
        p=3.25
        if key=='bottom':
            p-=.56+1.40*bell(u/.174)+1.11*bell(y/.124)
            for i in range(11):
                r=np.hypot(35*(x-.5)+i*2.91-14.55,1-y)
                f-=30*bell(r/.195)
            f-=49*bell((u-.085)/.022)*bell((y-.38)/.55)
        if key.startswith('post'):
            p-=2.39*bell(y/(.23 if key=='post0' else .139))
            f-=35*bell((y-.082)/.052)+31*bell((y-.959)/.014)
            f-=20*bell((y-.564)/.036)+21*bell((y-.84)/.036)
        if key in ('picket','through'):
            f-=30*bell(v/.045)
            p+=.43
        if key in ('picket','through'):
            f-=79*bell(u/.169)
        if key in ('rail','bottom'):
            f-=84*bell(v/.105)
        if key.startswith('post'):
            f-=65*bell(u/.115)
        rgb=tint([247,234,215] if key!="bottom" else [234,215,190],f)
        if key=='through':
            rgb[y<.227]=tint([88,76,63],f*1.5)[y<.227]
        rgb[noise>p]=np.float32([103,71,42])+grit[noise>p,None]*11
        rgb[noise<-p-.2]=np.float32([140,112,84])+grit[noise<-p-.2,None]*9
    else:
        r=np.hypot((x-.5)*1.25,y-.5)
        a=np.arctan2(y-.5,(x-.5)*1.25)
        f=14*grit+13*rough+9*wide
        if key.startswith('pad'):
            f=f*.45+16*bell((v-.12)/.068)+19*bell((u-.052)/.03)-14*bell(v/.035)
            rgb=tint([52,48,46],f)
            t=2.47-1.44*bell(y/.27)-.47*bell(u/.26)-.26*wide
            rgb[noise>t]=np.float32([124,94,67])+grit[noise>t,None]*12
        elif key=='leg':
            f+=24*bell((u-.12)/.064)-34*bell(edge/.073)
            rgb=tint([106,95,82],f)
        else:
            f+=24*bell((edge-.061)/.024)-43*bell(edge/.052)
            if key=='bolt':
                q=r*np.cos((a+np.pi/6)%(np.pi/3)-np.pi/6)
                f+=42*bell((r-.323)/.027)-61*bell((r-.376)/.032)
                f+=63*bell((q-.218)/.031)-72*bell((q-.267)/.024)+35*(q<.215)
            if key=='fastener':f+=52*bell((r-.386)/.04)
            rgb=tint([125,120,114],f)
    return np.clip(rgb,2,255)/255
