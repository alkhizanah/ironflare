"""Cast cement surfaces, annular rebates and square-cut timber dunnage."""
from PIL import Image
import numpy as np
R=np.random.default_rng(69216)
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
    plank=noise(6,2)
    saw=noise(1,5)
    if name=='end':
        flow=np.hypot((x+.21)*1.18,y-.03)+.008*stain
        bands=np.sin(80*flow+.4*plank)
        q=-15*g((bands+.56)/.25)+7*bands+5*stain-6
        seam=x-.62-.21*np.sin(y*2)-.018*stain
        q-=61*g(seam/.015)*sat((y-.43)*3)
    else:
        grain=noise(56,1.7)
        flow=y+.042*noise(143,29)+.01*noise(50,8)
        knot=np.hypot((x-.382)*9.2,(y-.64)*2.1)
        flow+=.18*g(knot)*(y-.64)
        bands=np.cos(124*flow+grain*.6)
        q=8*grain-17*g((bands+.76)/.21)+6*stain-33*g(knot/.31)
        q-=19*g(np.minimum(y,1-y)/.07)
    q+=9*fibre+5*saw+8*plank+4*noise(4)
    tone={'end':[88,65,35],'chock':[139,104,64],'grain':[186,145,100]}[name]
    return np.array(tone,dtype='f')+q[...,None]


def concrete(name,w,h):
    x,y,noise=field(w,h)
    grit=noise(1)
    sand=noise(2.25)
    grit2=noise(3.5)
    film=noise(12)
    tide=noise(40)
    q=15*grit+8*sand+5*grit2+3*film+4*tide
    pores=sat((.76*grit+.47*grit2+.6*sand-.31*film-1.87)*2.2)
    q+=32*np.roll(pores,1,axis=0)-117*pores
    pits=sat((.57*sand+.79*grit2+.23*film-2.12)*2.4)
    q+=37*np.roll(pits,2,axis=0)-68*pits
    tone=np.array([154,147,138],dtype='f')
    if name=='bore':
        # The tube is genuinely open. A baked recess gradient adds the
        # diffuse falloff in the deep centre without obscuring the exit.
        edge=np.minimum(y,1-y)
        q+=-59*sat(edge*5.4)+11*g(edge/.09)
        tone=np.array([141,128,105],dtype='f')
    elif name=='shell':
        j=(y-.457)*h+.25*grit2+.28*film+.31*grit
        q+=-51*g(j/2.1)+21*g((j-3.2)/1.7)-19*g((j-7.2)/1.4)
        q+=11*g((y-.894)/.005)-17*g((y-.859)/.007)
        q+=1.7*noise(14,1)+2*noise(113,3)+5*noise(136)
        q-=60*sat((-np.sin((x%.5-.02)*2*np.pi/.46)+.03)/1.03)**1.05
    elif name=='rim':
        tone=np.array([171,162,148],dtype='f')
        q+=10*g((y-.82)/.057)-6*g((y-.19)/.08)
        q+=4*grit2+4*grit-24*pores
    elif name=='socket':
        q-=40*g((y-.775)/.041)+14*g((y-.4)/.35)
    result=tone+q[...,None]
    stain=sat((.28*grit+.31*sand+.37*grit2+.32*film+.32*tide-1.15)*1.6)
    return mix(result,[134,92,52],.56*stain)


def generate(work):
    layout={'shell':(0,0,2048,884),'bore':(0,884,2048,542),'rim':(0,1426,2048,139),
            'socket':(0,1565,2048,114),'grain':(0,1679,2048,118),
            'chock':(0,1797,1436,251),'end':(1436,1797,612,251)}
    im=Image.new('RGB',(2048,2048))
    charts={}
    for name,(x,y,w,h) in layout.items():
        make=timber if name in ('grain','chock','end') else concrete
        tile=make(name,w-10,h-10)
        tile=np.pad(np.uint8(np.clip(tile,0,255)),((5,5),(5,5),(0,0)),mode='edge')
        im.paste(Image.fromarray(tile),(x,y))
        charts[name]=(x+5,y+5,w-10,h-10)
    im.save(work/'069.jpg',quality=91,subsampling=1)
    return charts
