"""Paint paired evergreen and snow-loaded spruce feathers in one cutout atlas."""
palette={'Pine scales':('594539','bark'),'Winter sprays':('535239','spray')}
BARK,LEAF=palette
PW,PH=512,256
NX,NY=2,4

def needle_fan(index):
    # Atlas pairs share a branch skeleton. Upper versions catch drifted snow on
    # that skeleton, leaving the tips and the downward-facing silhouettes dark.
    R=Random(53571+(index%4)*137)
    rr=R.uniform
    F=2
    im=Image.new('RGBA',(PW*F,PH*F))
    paint=ImageDraw.Draw(im)
    snow=Image.new('L',(PW*F,PH*F))
    load=ImageDraw.Draw(snow)
    heavy=index in (4,6)
    def line(a,b,w,col,brush=paint):
        brush.line((a.real*F,a.imag*F,b.real*F,b.imag*F),col,width=max(1,round(w*F)))
    def color(c,w):
        return tuple(int(min(250,v*w)) for v in c)+(255,)
    def needles(a,b,tone,scale):
        axis=b-a
        light=rr(.80,1.17)*tone
        base=[(86,90,70),(94,94,76),(102,99,73),(79,83,65)][index%4]
        bias=rr(-.32,.32)
        n=max(15,int(abs(axis)*.56))
        line(a,b,3.15*scale,color((64,46,33),light))
        for i in range(n):
            t=i/n
            p=a+t*axis
            for s in (1,-1):
                theta=atan2(axis.imag,axis.real)+bias+s*rr(.34,1.55)
                v=complex(cos(theta),sin(theta))*rr(6.2,15.35)*scale*(1-.32*t)
                hue=light*rr(.71,1.25)*(.74+.57*t)
                m=p+v*.44
                line(p,m,rr(1.86,3.18),color(base,hue*.64))
                line(m,p+v,rr(1.07,2.61),color(base,hue*1.22))
        cap=b+axis/abs(axis)*rr(2.5,6)
        line(b,cap,3.3*scale,color((139,113,59),light))
    def drift(a,b,width,amount):
        # Tapered toes of accumulated snow follow individual forks.
        v=b-a
        for i in range(23):
            t=i/23
            r=width*(1-.9*t**2)*(.83+.17*cos(13*t+amount*4))
            p=a+v*amount*t
            box=tuple((p.real+dx*r)*F if i%2==0 else (p.imag+dx*r)*F for i,dx in enumerate((-1,-1,1,1)))
            load.ellipse(box,fill=255)
    def rib(a,b,tone,s):
        line(a,b,5.2,color((77,57,38),tone))
        axis=b-a
        for i in range(5):
            t=(i+.27)/6
            p=a+t*axis
            d=axis*complex(rr(.22,.39),(-1)**i*s*rr(.11,.29))
            q=p+d
            needles(p,q,rr(.79,1.18)*tone,rr(.8,1.22))
        needles(a+axis*.48,b,tone*1.09,1.06)
        drift(a,b,rr(13,22) if heavy else rr(9,15),rr(.38,.92) if heavy else rr(.09,.65))
    phase=rr(1,6.2)
    def stem(t):
        return complex(3+t*482,128+sin(t*pi)*sin(8*t+phase)*11)
    for i in range(30):
        line(stem(i/30),stem((i+1)/30),9-6*i/30,color((81,57,39),rr(.76,1.12)))
    for i in range(18):
        t=.067+(.785*i+rr(-.27,.26))/18
        s=(-1)**i
        a=stem(t)
        length=.70+.27*sin(t*4.6+phase*.07)
        b=a+complex(rr(74,156),s*rr(74,120)*length)
        b=complex(min(478,b.real),max(24,min(232,b.imag)))
        rib(a,b,rr(.82,1.18),s)
        if t<(.74 if heavy else .45):
            drift(a,stem(t+.14),rr(19,31) if heavy else rr(10,18),1.1)
    needles(stem(.77),stem(1),1.24,1.21)
    if index>=4:
        px=np.asarray(im,dtype=np.float32).copy()
        m=np.asarray(snow,dtype=np.float32)/255
        H,W=m.shape
        gen=np.random.default_rng(index*64)
        def noise(x,y):
            return np.asarray(Image.fromarray(gen.standard_normal((y,x)).astype('f')).resize((W,H),Image.Resampling.BILINEAR))
        def diffuse(w):
            return np.asarray(snow.filter(ImageFilter.GaussianBlur(w*F)),dtype=np.float32)/255
        rim=diffuse(3.2)+.077*noise(69,29)+.053*noise(164,100)+.025*noise(539,270)
        thick=diffuse(13)
        grain=noise(650,317)
        value=.82+.23*thick+.044*noise(16,7)+.025*grain-.14*(rim<.55)
        ice=np.stack((value*239,value*245,value*254),axis=2)
        px[:,:,:3]*=1.-np.clip(rim[:,:,None]*.48,0,.48)
        # Use existing needle shape at fringe, allow supported snow to bridge tiny gaps.
        keep=((rim>.49)&(thick>.23))|((rim>.32)&(px[:,:,3]>25))
        px[keep,:3]=np.clip(ice[keep],1,255)
        px[keep,3]=255
        im=Image.fromarray(px.astype('uint8'))
    return im.resize((PW,PH),Image.Resampling.LANCZOS)
from PIL import ImageFilter

pine_base=lenticels
def lenticels():
    a=pine_base()
    # Bark in the sheltered first metre sees almost entirely diffuse light.
    # Lift the grey plate faces while retaining dark cinnamon checks.
    a[:,:,:3]=np.clip(a[:,:,:3]*[1.23,1.244,1.301],0,1)
    return a

def feather(index):
    if index<6:
        return needle_fan(index)
    # A wind-packed crest splits into lobes over the secondary branchlets.
    gen=np.random.default_rng(2173+index)
    R=Random(53+index)
    rr=R.uniform
    u,v=np.meshgrid(np.linspace(0,1,PW),np.linspace(-1,1,PH))
    def noise(x,y):
        return np.asarray(Image.fromarray(gen.standard_normal((y,x)).astype('f')).resize((PW,PH),Image.Resampling.BILINEAR))
    def mound(a,b,rx,ry,skew):
        return 1.-np.sqrt(((u-a-(v-b)*skew)/rx)**2+((v-b)/ry)**2)
    field=mound(.514,-.016,.452,.344,.02)
    for s in (-1,1):
        for j in range(8):
            x=(j+rr(.15,.71))/10+.063
            y=s*rr(.285,.475)*sin(pi*x)**.56
            rx=rr(.03,.078)
            ry=abs(y)*rr(.71,1.33)
            f=mound(x,y,rx,ry,s*rr(.08,.32))
            field=np.maximum(field,f)
            a=mound(x+.076,y*1.21,rx*.6,ry*.72,s*.27)
            field=np.maximum(field,a)
    field+=.08*noise(25,13)+.048*noise(84,42)+.031*noise(231,124)
    field=np.minimum(field,np.minimum(np.minimum(u,1-u)*36-1,(1-abs(v))*15-1))
    shade=1.02-.16*np.clip(1-field*2.4,0,1)**3-.072*abs(v)+.031*noise(41,22)+.012*noise(255,130)
    shape=np.zeros((PH,PW,4),dtype='uint8')
    shape[:,:,:3]=np.clip(shade[:,:,None]*[248,254,269],0,255).astype('uint8')
    shape[:,:,3]=np.clip((field+.023)*3550,0,255).astype('uint8')
    return Image.fromarray(shape)
