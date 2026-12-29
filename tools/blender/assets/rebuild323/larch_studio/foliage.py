"""Paint original branchlets and bark in UV space. The needles are true alpha cutouts."""
from PIL import Image, ImageDraw
palette={'Scaly bark':('845e46','bark'),'Larch rosettes':('72813d','spray')}
BARK,LEAF=palette
PW,PH=384,192
NX,NY=2,4

def feather(index):
    random=Random(7413+index*349)
    uniform=random.uniform
    # The atlas is drawn at twice the target resolution, with soft tip coverage.
    image=Image.new('RGBA',(PW*2,PH*2),(56,68,36,0))
    paint=ImageDraw.Draw(image)
    def rgb(c,m=1):
        return tuple(int(max(1,min(252,v*m))) for v in c)+(255,)
    def stroke(a,b,color,r):
        paint.line((a.real*2,a.imag*2,b.real*2,b.imag*2),color,width=max(1,round(r*2)))
    def tuft(p,angle,length,light):
        # Needle rosettes are brightest toward the outside and on new growth.
        size=uniform(.86,1.25)*length
        for j in range(15):
            phi=angle+uniform(-2.0,2.0)
            vec=complex(cos(phi),sin(phi))*size*uniform(.57,1.21)
            fresh=uniform(.74,1.26)*light
            base=(105,122,82) if index<4 else (132,149,84)
            stem=rgb(base,fresh*.77)
            tip=rgb((base[0]+13,base[1]+12,base[2]+6),fresh)
            mid=p+.54*vec
            stroke(p,mid,stem,uniform(1.25,2.1))
            stroke(mid,p+vec,tip,uniform(.72,1.63))
    def frond(a,b,tone):
        d=b-a;curve=d*complex(.0,uniform(-.21,.21))
        old=a
        for j in range(1,9):
            t=j/8;p=a+d*t+curve*sin(t*pi)
            stroke(old,p,rgb((92,65,39),tone),2.2-1.1*t)
            tangent=p-old
            if j>1:
                tuft(p,atan2(tangent.imag,tangent.real),uniform(10,15),tone*(.79+.35*t))
            old=p
    phase=uniform(0,pi)
    def midline(t):
        return complex(1+355*t,PH*.5+sin(pi*t)*sin(7*t+phase)*7)
    stem=midline(0)
    for i in range(1,28):
        t=i/27;p=midline(t)
        stroke(stem,p,rgb((102,71,45),uniform(.74,1.2)),4.4-3.2*t)
        stem=p
    count=13+index%3
    for j in range(count):
        t=.084+.793*(j+uniform(0,.5))/count
        root=midline(t)
        side=1 if j%2==0 else -1
        wide=(.68+.26*sin(4*t))*uniform(.63,1.23)
        end=root+complex(uniform(38,76),side*uniform(39,72)*wide)
        end=complex(min(end.real,360),min(168,max(24,end.imag)))
        frond(root,end,uniform(.8,1.16))
        if j%3!=1:
            at=root*.52+end*.48
            frond(at,at+complex(uniform(17,41),side*uniform(-13,24)),uniform(.72,1))
    for j in range(24):
        t=.092+.908*j/23
        tuft(midline(t),uniform(-.5,.5),uniform(11.5,16),.81+.32*t)
    return image.resize((PW,PH),Image.Resampling.LANCZOS)

def cutouts():
    atlas=Image.new('RGBA',(PW*NX,PH*NY))
    for index in range(NX*NY):
        atlas.paste(feather(index),(index%NX*PW,index//NX*PH))
    rgba=np.array(atlas,dtype=np.float32)/255
    a=rgba[:,:,3]
    rgb=rgba[:,:,:3]
    # Colour dilation keeps transparent edges green after mip filtering.
    for i in range(3):
        valid=rgb.max(axis=2)>.02
        for axis in (0,1):
            for k in (-1,1):
                blank=(~valid)&np.roll(valid,k,axis=axis)
                rgb[blank]=np.roll(rgb,k,axis=axis)[blank]
    rgb[rgb.max(axis=2)<.02]=[.24,.29,.119]
    return rgba

def lenticels():
    """Split scaly cambium with grey faces, irregular russet underbark and fine checking."""
    width,height=384,768
    v,u=np.mgrid[:height,:width]
    u=u/width;v=v/height
    rng=np.random.default_rng(241)
    def noise(w,h):
        g=rng.standard_normal((h,w))
        x=u*w;y=v*h;i=x.astype(int);j=y.astype(int)
        x-=i;y-=j
        return ((1-x)*g[j,i]+x*g[j,(i+1)%w])*(1-y)+((1-x)*g[(j+1)%h,i]+x*g[(j+1)%h,(i+1)%w])*y
    grit=rng.standard_normal(u.shape)
    coarse=noise(5,6)*.47+noise(14,15)*.38+noise(46,53)*.26+noise(118,163)*.17
    # Irregular cell boundaries describe overlapping bark plates.
    def cracks(du,dv):
        x=du*(u+.022*coarse+.009*noise(49,86))
        y=dv*(v+.008*coarse+.003*noise(62,89))
        i=np.floor(x).astype(int);j=np.floor(y).astype(int)
        seed=rng.uniform(.06,.94,(dv,du,3))
        first=np.ones_like(u)*100;second=first.copy();tone=np.zeros_like(u)
        for di in (-1,0,1):
            for dj in (-1,0,1):
                a=i+di;b=j+dj
                off=seed[b%dv,a%du]
                dist=(x-a-off[:,:,0])**2+(y-b-off[:,:,1])**2
                tone=np.where(dist<first,off[:,:,2],tone)
                second=np.minimum(second,np.maximum(first,dist))
                first=np.minimum(dist,first)
        return np.sqrt(second)-np.sqrt(first),tone
    d,t=cracks(13,11);fine,_=cracks(36,28)
    k=.99+.22*coarse+.12*grit+.22*(t-.5)+.113*noise(87,39)
    rgb=k[:,:,None]*[.445,.390,.327]
    def blend(col,mask):
        a=np.clip(mask,0,1)[:,:,None]
        rgb[:]=rgb*(1-a)+a*col
    blend([.511,.294,.153],np.clip(.68-t,0,.7)*1.33)
    blend([.555,.523,.475],(grit+coarse>.27)*.49)
    blend([.831,.711,.588],np.exp(-((d-.128)/.038)**2)*.45)
    blend([.15,.092,.058],np.clip((.159-d)*8,0,.89))
    blend([.201,.18,.169],(fine<.044)*.39)
    rgba=np.ones((height,width,4),np.float32)
    rgba[:,:,:3]=np.clip(rgb,0,1)
    return rgba

def texture(key):
    leaves=key==LEAF
    pixels=cutouts() if leaves else lenticels()
    height,width=pixels.shape[:2]
    image=bpy.data.images.new(key,width,height,alpha=leaves)
    image.alpha_mode='STRAIGHT'
    image.pixels.foreach_set(pixels.ravel());image.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True;mat.use_backface_culling=False
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    bs=nodes.get('Principled BSDF')
    tex=nodes.new('ShaderNodeTexImage');tex.image=image;tex.location=(-590,190)
    links.new(tex.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=.89
    if leaves:
        clip=nodes.new('ShaderNodeMath');clip.operation='GREATER_THAN'
        clip.inputs[1].default_value=.43
        clip.location=(-288,-171)
        links.new(tex.outputs[1],clip.inputs[0]);links.new(clip.outputs[0],bs.inputs['Alpha'])
        bs.inputs['Specular IOR Level'].default_value=.115
    return mat
