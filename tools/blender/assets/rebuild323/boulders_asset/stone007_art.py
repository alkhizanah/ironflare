"""Paint ten non-repeating cylindrical granite studies with wind-scoured snow."""
import os
from pathlib import Path
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'boulders_asset323'
D.mkdir(exist_ok=True)
# Rectangles have their origins at the top left, sizes follow physical girth and height.
SIZE=2048
RECT=[
    (0,0,1280,704),(0,704,1280,578),(0,1282,1176,454),
    (1280,0,768,460),(1184,1282,864,370),(1280,460,768,388),
    (1280,848,768,328),(0,1740,512,300),(512,1740,512,300),(1024,1740,512,300),
]
def sat(x):
    return np.clip(x,0,1)

class Brush:
    def __init__(self,w,h,i):
        self.rng=np.random.default_rng(702+i*2101)
        yy,xx=np.mgrid[:h,:w].astype('f')
        self.u=(xx-6)/(w-13)
        self.v=(yy-6)/(h-13)
        self.scale=h/w
        self.w=w

    def noise(self,n,p=0,q=0):
        # Periodic around each rock. Offsets distort the fabric across mineral seams.
        x=(self.u+p)*n
        y=(self.v*self.scale+q)*n
        iy=np.floor(y).astype('i')
        ix=np.floor(x).astype('i')
        fx=x-ix.astype('f')
        fy=y-iy.astype('f')
        fx=fx*fx*(3-2*fx)
        fy=fy*fy*(3-2*fy)
        a=self.rng.standard_normal((int(n*self.scale)+90,n),dtype='f')
        def row(k):
            t=(iy+k)%a.shape[0]
            return a[t,ix%n]*(1-fx)+a[t,(ix+1)%n]*fx
        return row(0)*(1-fy)+row(1)*fy

    def granite(self,i):
        u,v=self.u,self.v
        # Summit is compressed to a point at v=0, front face at u=.75.
        warpx=self.noise(9)*.002+self.noise(24)*.0012+self.noise(60)*.0008
        warpy=self.noise(6)*.004+self.noise(18)*.0025+self.noise(85)*.00065
        strata=warpy+.09*np.sin(2*np.pi*(u-.17))*v
        big=self.noise(5)
        slab=self.noise(12,warpx,strata)
        ore=self.noise(24,warpx,strata)
        speck=self.noise(65,warpx*.4,strata*.23)
        quartz=self.noise(117,warpx*.3,warpy*.2)
        chips=self.noise(228,warpx*.3,warpy*.4)
        grain=self.noise(460)
        flake=self.rng.standard_normal(u.shape,dtype='f')
        # White feldspar, carbon inclusions, weathered iron-rich patches.
        mass=sat(.68*quartz+.47*chips+.4*speck-.43)
        mica=sat(-.82*chips-.24*ore-.28*grain-.85)
        warm=sat(.15+.34*ore+.23*speck+.28*slab+.2*chips+.11*big)
        sheen=5*big+7*slab+8*ore+8*speck+8*quartz+5*chips+10*grain+11*flake
        tone=89+.87*sheen+mass*25-mica*23
        iron=warm**2
        # Shattered faces in shallow relief. Dark, tapered joints and mineral lips
        # share their axis, while the secondary hairlines fracture across it.
        for j in range(5):
            n=[2,3,6,7,12][j]
            phase=self.rng.uniform(.01,.99)
            shear=[-.20,.32,-.28,.72,-.51][j]
            path=(u+phase+shear*v*self.scale+warpx*(1+j*.15)+warpy*.7)
            d=((path*n+.5)%1-.5)/n
            size=[.0044,.0032,.0022,.0016,.0011][j]
            weight=sat(self.noise(n+2)+.24*speck+.3*slab+(.67 if j<2 else -.3))
            tone+=weight*(23*np.exp(-abs(d-size*2)/.009)-59*np.exp(-abs(d)/size)-11*np.exp(-abs(d)/.016))
        # Dominant frost-split faces with stepped fracture offsets and detritus.
        for j in range(3):
            center=(.714,.233,.96)[j]+.031*np.sin(2.12*i+j)
            path=u-center+(.19 if i%2==0 else -.16)*(v-.46)
            path+=warpx*1.77+warpy*.49+.03*sat((v-.33)*18)-.02*sat((v-.67)*17)
            d=(path+.5)%1-.5
            visibility=sat((v-.07)*8)*sat((1-v)*6)*sat(.92+slab*.22+speck*.19)
            lip=.006*sat(.78+.31*ore+.18*speck)+.001
            dark=np.exp(-abs(d)/lip)*81+np.exp(-abs(d)/.035)*20
            light=np.exp(-abs(d-lip*2)/.011)*29
            tone+=visibility*(light-dark)*([.68,.51,.56,.45,.62,.27,.42,.24,.29,.18][i])
        for j in range(2):
            track=.42+j*.31+.065*np.sin(u*2*np.pi+i*2.21)+warpy*3.8
            gap=(v-track)*self.scale
            tone+=sat(self.noise(8)+.31)*(21*np.exp(-abs(gap+.011)/.01)-49*np.exp(-abs(gap)/.0037))
        vein=np.abs(self.noise(6,warpx*1.2,strata*.23)+self.noise(35)*.06)
        tone+=sat(.62+big*.45)*np.exp(-vein/.052)*35
        # Directional relief baked once. Larger gradients mark chipped edges,
        # with separated grains catching a very narrow light rim.
        relief=slab*4+ore*2.4+speck*1.6+quartz+chips*.65+grain*.21
        dy,dx=np.gradient(relief)
        tone+=np.clip(-dx-dy,-1.9,1.9)*12
        tone*=.66+.34*sat((1.04-v)*1.95)
        base=np.stack((tone+iron*24+10,tone+iron*8+6,tone-iron*14+2),axis=-1)
        # Wind from front left. Planed-off summits retain powder in sheltered
        # seams only, and never an even icing line around the circumference.
        lee=.5+.5*np.cos(2*np.pi*(u-.14))
        height=[.07,.152,.106,.145,.16,.123,.132,-.06,-.03,.026][i]
        edge=height+(.15 if i==0 else .115)*lee+.04*big+.023*slab+.014*ore+.009*speck+.006*grain
        if i in (7,8):
            edge-=.21
        crust=sat((edge-v)*63+mass*.24+flake*.13)
        ice=sat((edge+.035-v)*23)*.28
        base*=1-ice[:,:,None]
        snow=221+5*slab+4*ore+4*speck+6*grain+8*flake-25*ice
        snow=np.stack((snow-7,snow,snow+12),axis=-1)
        return np.clip(base*(1-crust[:,:,None])+snow*crust[:,:,None],0,255).astype('uint8')

def paint():
    atlas=Image.new('RGB',(SIZE,SIZE),(93,90,85))
    for i,(x,y,w,h) in enumerate(RECT):
        atlas.paste(Image.fromarray(Brush(w,h,i).granite(i)),(x,y))
    atlas.save(D/'Granite_007.jpg',quality=90,subsampling=2)
    field=Brush(512,512,32)
    q=field.rng.standard_normal((512,512),dtype='f')
    trail=field.noise(7)*.65+field.noise(16)*.17+field.noise(48)*.06
    grains=field.noise(190)
    wind=field.noise(39,trail*.005,trail*.003)
    val=217+trail*10+wind*6+grains*6+q*10
    val+=np.gradient(wind,axis=0)*10
    rgb=np.stack([val-7,val,val+14],axis=-1)
    Image.fromarray(np.clip(rgb,0,255).astype('uint8')).save(D/'Spindrift_007.jpg',quality=92)

if __name__=='__main__':
    paint()
