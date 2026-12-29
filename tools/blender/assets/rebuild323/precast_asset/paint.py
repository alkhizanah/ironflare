"""Uniform formed concrete and a separate saw-cut atlas with physical core masks."""
from PIL import Image
import numpy as np

R=np.random.default_rng(70112)
sat=lambda v:np.clip(v,0,1)
g=lambda v:np.exp(-v*v)


def mix(a,b,t):
    return a+(np.asarray(b)-a)*sat(t)[...,None]


def field(w,h):
    v,u=np.mgrid[:h,:w].astype('f')
    def noise(s,t=None):
        img=R.standard_normal((max(2,int(h/(t or s))),max(2,int(w/s))),dtype='f')
        return np.asarray(Image.fromarray(img).resize((w,h),Image.Resampling.BICUBIC))
    return (u+.5)/w,1-(v+.5)/h,noise


def timber(name,w,h):
    x,y,noise=field(w,h)
    fibre=noise(1.2)
    stain=noise(17)
    saw=noise(1,5)
    if name=='end':
        flow=np.hypot((x+.13)*2.8,y+.04)+.008*stain
        bands=np.sin(70*flow+.4*saw)
        q=-12*g((bands+.56)/.25)+8*bands+6*stain
        q-=37*g((x-.64-.043*np.sin(y*2)-.008*stain)/.006)*sat((y-.43)*3)
    else:
        grain=noise(61,1.5)
        flow=y+.039*noise(121,29)+.01*noise(50,8)
        q=7*grain-14*g((np.cos(130*flow+grain*.6)+.76)/.21)+6*stain
    q+=9*fibre+4*saw+7*noise(5,1)-24*g(np.minimum(y,1-y)/.09)
    tone=[130,90,48] if name=='end' else [144,106,64]
    return np.array(tone,dtype='f')+q[...,None]


def cut_face(w,h,i):
    x,y,noise=field(w,h)
    sand=noise(1)
    pore=noise(2)
    grain=noise(5.5)
    fieldstone=noise(9)
    band=noise(21)
    # Jagged, closely graded inclusions are confined to sawn end grain.
    chips=sat((.4*pore+.66*grain+.36*fieldstone+.14*sand-.58)*4)
    shade=14*sand+7*pore+8*grain+4*band+6*noise(1,40)
    mat=np.array([135,123,105] if i<2 else [181,163,143],dtype='f')+shade[...,None]
    gravel=np.array([74,58,44],dtype='f')+(42*fieldstone+32*pore+11*sand)[...,None]
    mat=mix(mat,gravel,chips)
    mat=mix(mat,[219,206,183],sat((-grain-.51*fieldstone-1.69)*3))
    mat-=70*sat((.89*sand+.51*pore-2.21)*2)[...,None]
    radius=np.minimum.reduce([np.hypot((x-.5)*.72-c,(y-.5)*.18) for c in (-.21,0,.21)])
    radius+=.00023*grain+.00008*sand
    mat+=(21*g((radius-.061)/.002)-20*g((radius-.0578)/.0017))[...,None]
    # A thin, rough chamfer catches light around the cut bore. The mask
    # is the open centre. All depth behind it comes from real inner walls.
    edge=sat((.059-radius)*240)
    fall=46+36*sat((.5-y)*4)+12*sand+7*fieldstone
    mat=mix(mat,np.array([1,.88,.73])*fall[...,None],edge)
    return np.dstack((mat,255*sat((radius-.0515)*1900+.5)))


def surface(name,w,h):
    x,y,noise=field(w,h)
    fleck=noise(1)
    grit=noise(2)
    mineral=noise(4)
    patch=noise(12)
    cloud=noise(55)
    q=10*fleck+5*grit+3*mineral+3*patch+3*cloud
    void=sat((.72*grit+.56*fleck+.55*mineral-2.12)*2.25)
    q+=29*np.roll(void,1,axis=0)-83*void
    q+=2*noise(28,2)+2*noise(110,6)
    tone={'face':(167,155,141),'topA':(189,178,164),'topB':(190,179,166),
          'underside':(126,117,102),'bore':(187,166,141),'pocket':(112,98,81),'eye':(93,75,57)}[name]
    if name=='bore':
        edge=np.minimum(x,1-x)
        q-=37*sat(edge*8)
    elif name=='eye':
        q=17*fleck+11*mineral+16*patch+8*cloud
    elif name=='face':
        q-=17*g(np.minimum(x,1-x)/.007)
        strip=np.minimum(5,(6*y).astype(int))
        q+=np.array([3,-6,18,19,16,39])[strip]
        q+=6*grit+4*mineral+3*patch
        q-=74*sat((.53*grit+.76*mineral+.35*patch-2.09)*2.4)
        q-=17*g(((y*6)%1-.5)/.47)*sat((.71*grit+.44*mineral+.62*patch-1.46)*2)
    elif name in ('topA','topB'):
        q-=11*g(np.minimum(y,1-y)/.029)
    return np.array(tone,dtype='f')+q[...,None]


def generate(work):
    layout={'topA':(0,0,2048,398),'topB':(0,398,2048,398),
            'face':(0,796,2048,407),'underside':(0,1203,2048,248),
            'bore':(0,1451,2048,196),'grain':(0,1647,2048,153),
            'end':(0,1800,782,248),'pocket':(782,1800,584,248),'eye':(1366,1800,682,248)}
    im=Image.new('RGB',(2048,2048))
    charts={}
    for name,(x,y,w,h) in layout.items():
        make=timber if name in ('grain','end') else surface
        tile=make(name,w-10,h-10)
        tile=np.pad(np.uint8(np.clip(tile,0,255)),((5,5),(5,5),(0,0)),mode='edge')
        im.paste(Image.fromarray(tile),(x,y))
        charts[name]=(x+5,y+5,w-10,h-10)
    im.save(work/'070.jpg',quality=91,subsampling=1)
    mask=Image.new('RGBA',(1024,1024))
    for i in range(4):
        tile=cut_face(1016,248,i)
        tile=np.pad(np.uint8(np.clip(tile,0,255)),((4,4),(4,4),(0,0)),mode='edge')
        mask.paste(Image.fromarray(tile),(0,i*256))
        charts['cut'+str(i)]=(8,512*i+8,2032,496)
    mask.save(work/'cores.png')
    return charts
