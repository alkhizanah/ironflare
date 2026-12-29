"""Hand-authored grain model for the snow fence. No external pixel data."""
from math import sin
from PIL import Image
import numpy as np

rng=np.random.default_rng(6244014)
atlas=Image.new('RGB',(2048,2048),(111,98,83))
charts={}
tops=[1.514,1.507,1.495,1.479,1.466,1.462,1.468,1.452,1.484,1.479,1.494]
stations=[(i-5)*.152 for i in range(11)]
levels=[.62,1.14]
def tack(i,j):
    return stations[i]+.003*sin(17*i+6*j),.0024*sin(22*i+3*j)

def field(w,h):
    global W,H,U,V
    W,H=w,h
    U,V=np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(1,0,h,dtype='f'))

def noise(w,h):
    tile=rng.standard_normal((h,w),dtype=np.float32)
    return np.asarray(Image.fromarray(tile).resize((W,H),Image.Resampling.BICUBIC))

def color(rgb,value):
    return np.asarray(rgb,dtype='f')+value[...,None]

def paint(name,x,y,col):
    tile=np.clip(col,3,255).astype('uint8')
    charts[name]=(x+1,y+1,W-2,H-2)
    atlas.paste(Image.fromarray(np.pad(tile,((5,5),(5,5),(0,0)),'edge')),(x-5,y-5))

def wood(hue,rail=False):
    # All boards are painted end-up. Warp the fibres around embedded knots,
    # split them near the sawcut and add occasional raised, bleached strands.
    a=U+noise(4,5)*.015+noise(7,11)*.006+noise(16,45)*.003
    warp=np.zeros_like(V)
    for _ in range(3 if rail else 2):
        x,y=rng.uniform(.08,.94,2)
        du=(U-x)*rng.uniform(7,15)
        dv=(V-y)*rng.uniform(65,159)
        r=np.hypot(du,dv)
        a+=.078*du*np.exp(-r*r*.28)
        warp+=np.exp(-r*r*.58)*(-51+np.sin(r*12+noise(12,43))*31)
    ix=np.arange(H)[:,None]
    def fibre(x,y):
        g=noise(x,y)
        return g[ix,(a*(W*.80)+W*.1).astype(int).clip(0,W-1)]
    late=fibre(56,8)
    cuts=fibre(113,21)
    grain=late*17+cuts*16+fibre(19,7)*13+fibre(91,93)*10+noise(W,H)*15
    grain+=7*np.cos(a*170+noise(7,16)*2)+warp+noise(18,68)*7
    grain-=np.clip(cuts-1.02,0,1)*42
    for k in range(14):
        v=rng.uniform(0,.98) if k>3 else k%2
        u=rng.uniform(.017,.983)
        mask=np.exp(-((V-v)/rng.uniform(.035,.224))**2)
        scar=(a-u+noise(4,52)*.0035+(V-v)*rng.uniform(-.08,.08))*rng.uniform(58,154)
        grain+=mask*(-90*np.exp(-scar**2)+34*np.exp(-(scar-1.6)**2))
    grit=noise(32,350)+noise(W,H)
    grain+=np.clip(grit-1.6,0,1)*31-np.clip(-grit-1.6,0,1)*35
    edge=np.minimum(U,1-U)
    grain+=-46*np.exp(-edge*58)+32*np.exp(-((edge-.032)*64)**2)
    grain-=25*np.exp(-np.minimum(V,1-V)*136)
    fade=np.exp(-V*13)*(.85+noise(14,22)*.17) if not rail else 0
    grain-=fade*38
    tint=noise(8,12)+fibre(35,14)
    return color(hue,grain*(.65 if rail else 1.11))+tint[...,None]*[2,-.5,-4]

def rivet(x,y,r,detailed=True):
    d=np.hypot(x,y)/r
    shadow=-51*np.exp(-(np.hypot(x-.0018,y+.003)/r)**2*.38)-17*np.exp(-d*.71)
    shadow-=16*np.exp(-((x+.0005)/(.008+r*.55))**2)*np.exp(-abs(y)*16)*(y<0)
    if not detailed:return shadow,None
    s=np.exp(-((x/r+.21)**2+(y/r-.27)**2)*3.9)
    bolt=29+109*s+40*np.exp(-((d-.79)/.108)**2)-26*np.exp(-((d-.991)/.115)**2)
    return shadow,color((8,3,-2),bolt+noise(W,H)*8)

def generate(path):
    field(115,1376)
    for i in range(15):
        if i<11:
            base=np.array([97,90,79])+[-7,5,-3,3,-4,6,-2,-5,3,-6,1][i]
        elif i<13:base=(121,114,109)
        else:base=(120,96,71)
        out=wood(base)
        if i in (11,12):out=.795*out+.205*np.asarray(base)
        if i<11:
            out+=np.clip((V-.61)*3.6,0,1)[...,None]*[10,11,12]
            out+=np.clip((noise(31,139)+noise(W,H)-.58)*.9,0,1)[...,None]*np.exp(-V*27)[...,None]*79
        if i<11:
            for j,z in enumerate(levels):
                zrel=.089+V*(tops[i]-.089)-z
                # Through-tack tips and dark wet fibres, mostly hidden on the face.
                xrel=(U-.5)*.092
                d=np.hypot(xrel,zrel)
                out-=np.exp(-((d/.009)**2))[...,None]*55
                out+=np.exp(-(((d-.003)/.002)**2))[...,None]*89
                out-=np.exp(-((zrel+.062)/.031)**2)[...,None]*9
        elif i>=13:
            out-=np.exp(-(((U-.5)*3.6)**2+((V-.939)*49)**2))[...,None]*50
        paint('board'+str(i),7+i*126,7,out)
    for j in range(2):
        field(142,2028)
        out=wood((106,68,15) if j else (112,74,21),True)
        out-=np.exp(-(1-U)*22)[...,None]*25
        for i in range(11):
            x,z=tack(i,j)
            dx=(V-.5)*2.00242-x
            dy=(U-.5)*.13-z
            shadow,bolt=rivet(dx,dy,.0109)
            out+=shadow[...,None]*.69
            out=np.where((dx*dx+dy*dy<.0109**2)[...,None],bolt,out)
        for x in [-.93,.93]:
            shadow,_=rivet((V-.5)*2.00242-x,(U-.5)*.13,.022,False)
            out+=shadow[...,None]*.87
        out=out.transpose(1,0,2)[::-1,::-1]
        field(2028,142)
        paint('rail'+str(j),9,1396+j*154,out)
    field(134,134)
    for j,rgb in enumerate([(123,108,91),(112,73,44),(93,75,59)]):
        d=np.hypot(U-.31,V-.47)+noise(7,6)*.005
        g=noise(W,H)*12+noise(12,15)*8-28*np.clip(np.sin(d*132)-.26,0,1)
        g-=41*np.exp(-((U-.42+.27*V)*83)**2)*(V>.43)
        paint('end'+str(j),1903,12+j*151,color(rgb,g))
    x,y=(U-.5)*2,(V-.5)*2
    d=np.hypot(x,y)
    ring=68+noise(W,H)*12+noise(8,13)*14+35*y-16*x
    ring+=62*np.exp(-((d-.824)*26)**2)-50*np.exp(-((d-.664)*18)**2)
    ring+=88*np.exp(-((x+.17)**2+(y-.17)**2)*7)-24*np.exp(-((d-.955)*38)**2)
    paint('washer',1903,470,color((8,2,-4),ring))
    paint('edge',1903,625,color((61,54,48),noise(44,54)*19+noise(W,H)*9))
    paint('nail',1903,780,color((66,61,53),noise(W,H)*12+106*np.exp(-((x+.21)**2+(y-.28)**2)*4.8)))
    field(2028,326)
    ice=noise(W,H)*12+noise(519,127)*7+noise(167,34)*6+noise(50,12)*12+noise(11,5)*7
    ice+=np.clip(noise(W,H)-1.21,0,1)*22
    ice-=np.clip(noise(186,48)+noise(81,26)*.52-1.43,0,1)*42
    paint('snow',9,1709,color((249,253,265),ice))
    atlas.save(path,quality=91,subsampling=1)
    return charts
