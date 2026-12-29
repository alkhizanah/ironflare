"""Procedural finishes for the Alpine trail fingerpost. No source photography."""
import bpy
import numpy as np

# Texture width, height, sRGB, roughness and metallic response.
PALETTE={
    'Larch': (384,768,(98,67,38),.84,0),
    'Edge': (256,256,(76,60,45),.87,0),
    'Limewash': (512,640,(223,212,201),.83,0),
    'Marker': (192,128,(74,132,157),.62,.17),
    'Clamp': (192,64,(52,48,46),.6,.38),
    'Powder': (384,384,(247,253,255),.89,0)
}


def fall(x,w):
    return np.exp(-(x/w)**2)


def paint(key,w,h,tint):
    rng=np.random.default_rng(14002+sum(map(ord,key)))
    y,x=np.indices((h,w),dtype='f')
    x,y=(x+.5)/w,(y+.5)/h
    def noise(nx,ny=None):
        ny=ny or nx
        sample=rng.normal(size=(ny,nx)).astype('f')
        u,v=x*nx,y*ny
        i,j=u.astype('i'),v.astype('i')
        a,b=u-i,v-j
        k,l=(i+1)%nx,(j+1)%ny
        return ((sample[j,i]*(1-a)+sample[j,k]*a)*(1-b)+
                (sample[l,i]*(1-a)+sample[l,k]*a)*b).astype('f')
    fine=rng.normal(size=x.shape).astype('f')
    mist,patch,detail=noise(7),noise(31),noise(82)
    col=np.zeros((h,w,3),dtype='f')+np.array(tint,dtype='f')
    def shade(lum):
        col[:]+=lum[...,None]
    def mix(rgb,amount):
        col[:]+=(np.asarray(rgb)-col)*np.clip(amount,0,1)[...,None]

    if key in ('Larch','Edge'):
        # Long grain around knots, alternating silvered and resin-rich fibres.
        warp=x+.006*noise(9,5)+.0015*noise(14,21)+.001*detail
        for _ in range(17):
            dx,dy=x-rng.random(),y-rng.random()
            r=np.hypot(dx,dy*1.25)
            warp+=.95*dx*fall(r,.037)
            shade(29*fall(r,.021)*np.sin(r*880)-61*fall(r,.011))
        split=noise(92,19)+.41*noise(122,17)+.24*detail
        shade(8*mist+11*detail+13*fine+12*noise(130,24)+15*noise(58,12))
        shade(7*np.sin(773*warp+.21*patch)-18*fall(np.sin(353*warp+mist),.21))
        shade(-56*np.maximum(0,split-.9)+31*np.maximum(0,-split-1.19))
        shade(8*noise(37,3)+15*noise(175,23))
        mix((171,157,141),(.41*mist+.53*patch+.36*fine-.86)*.65)
        for _ in range(20):
            dx,dy=x-rng.random(),y-rng.random()
            line=dx+.0018*noise(2,15)+.001*noise(7,53)
            shade(-105*fall(line,.0024)*fall(dy,.072)+31*fall(line-.003,.0014)*fall(dy,.063))
    elif key=='Limewash':
        # Four independent UV islands, one per sign. The chipped edge follows
        # the clipped outer corner rather than covering the end grain in paint.
        u,v=(x-.015)/.97,((y*4)%1-.045)/.91
        edge=np.minimum.reduce([v,1-v,3.4*(1-u),3.4*u,3.4*(1-u)+(1-v)-.32])
        fibres=noise(14,255)
        grain=noise(55,81)
        shade(9*mist+11*patch+10*detail+14*fine+11*fibres)
        # Low winter light glances off the lower pair of oblique boards.
        shade(np.where(y<.25,-18,np.where(y<.5,-4,35)))
        shade(-26*fall(np.sin(552*y+mist*.3+patch*.12),.16))
        shade(-155*np.maximum(0,noise(15,60)+.38*fine-1.26))
        for _ in range(38):
            dx,dy=x-rng.random(),y-rng.random()
            shade(-119*fall(dx,.045)*fall(dy+.0009*patch,.0015))
        flake=.082*noise(15,19)+.039*detail+.025*fine+.018*fibres
        rust=3.5*np.maximum(.0,noise(14,23)*.37+.24*detail+.19*fine-.91)
        mask=(.077+.74*flake-edge)*48 + 6*rust
        mask=np.maximum(mask,(grain*.35+patch*.32+detail*.14+.28*fine-1.63)*6)
        exposed=np.array((102,74,52))+(15*grain+21*fibres+12*fine+7*mist)[...,None]
        mix(exposed,mask)
        shade(-32*fall(edge-.015,.023)+13*fall(edge-.071,.009))
    elif key=='Marker':
        shade(8*mist+12*patch+11*fine)
        rust=.52*noise(9,11)+.29*patch+.27*fine
        rim=np.minimum.reduce([x*1.6,(1-x)*1.6,y,1-y])
        mix((95,57,32),(rust+.47*fall(rim,.055)-.66)*3.2)
        for i in range(18):
            dx,dy=x-rng.random(),y-rng.random()
            peel=fall(dx,.017)*fall(dy,.037)
            mix((99,61,37),np.maximum(0,peel+.075*detail-.19)*2.1)
        shade(38*fall(y-.957,.019)-31*fall(y-.03,.023))
    elif key=='Clamp':
        shade(4*mist+5*patch+5*fine)
        mix((142,90,57),(mist*.29+patch*.22+fine*.31-.88)*.75)
        shade(30*fall(y-.958,.018)-20*fall(y-.025,.021))
        # Through bolt and the small anchor on the angle. Nearer meshes lift
        # the outer hexagon out of this same island to retain its washer.
        for u,r in [(.127,.139),(.817,.282)]:
            dx,dy=(x-u)*3.1,y-.5
            d=np.hypot(dx,dy)
            mix((18,16,16),(r*1.3-d)*65)
            mix((105,97,89),(r*1.12-d)*65)
            mix((42,38,35),(r*.96-d)*75)
            mix((153,153,149) if u>.5 else (88,74,66),(r*.82-d)*76)
            shade(fall(d,r*.71)*(157*dy-159*dx))
    elif key=='Powder':
        shade(7*mist+11*patch+11*detail+11*fine-30*np.maximum(.0,noise(32)+.48*detail-1.14))
        # Cool ridges of snow and blue cast in the pockets.
        shadow=np.maximum(0,-.75*patch-.37*detail-.28*mist-.45)
        col[:]-=shadow[...,None]*np.array([15,12,8])
    return np.clip(col,5,255)/255


def material(key):
    w,h,tint,rough,metal=PALETTE[key]
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=paint(key,w,h,tint)
    im=bpy.data.images.new('Fingerpost 015 '+key,w,h,alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.location=(-550,260)
    nt.links.new(tex.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return mat
