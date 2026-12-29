"""Surface studies for #017. Procedural aged zinc, frost, reflector and fluted lens."""
from PIL import Image
import numpy as np

rng=np.random.default_rng(710017)
atlas=Image.new('RGB',(1536,1536),(62,62,64))
charts={}

def field(w,h):
    global W,H,U,V
    W,H=w,h
    U,V=np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(1,0,h,dtype='f'))

def noise(w,h):
    raw=rng.standard_normal((h,w),dtype='f')
    return np.asarray(Image.fromarray(raw).resize((W,H),Image.Resampling.BICUBIC))

def color(base,g):
    return np.asarray(base,dtype='f')+g[...,None]

def paint(name,x,y,col):
    tile=np.clip(col,2,255).astype('uint8')
    charts[name]=(x+1,y+1,W-2,H-2)
    atlas.paste(Image.fromarray(np.pad(tile,((5,5),(5,5),(0,0)),'edge')),(x-5,y-5))

def squared(r=.15):
    x,y=abs(U-.5)-.5+r,abs(V-.5)-.5+r
    return r-np.hypot(np.maximum(x,0),np.maximum(y,0))-np.minimum(np.maximum(x,y),0)

def gauss(d,w):
    return np.exp(-(d/w)**2)

def zinc(base,strength=1):
    g=noise(W,H)*15+noise(W//2,H//2)*10+noise(W//5,H//5)*10+noise(W//14,H//14)*7+noise(W//30,H//30)*6
    pitting=noise(29,90)+noise(W,H)+noise(121,152)*.39
    g+=np.clip(pitting-2.,0,1)*40-np.clip(-pitting-2.,0,1)*35
    g+=noise(30,5)*3
    rust=np.clip(noise(24,82)*.84+noise(92,154)*.53+noise(W,H)*.27-1.97,0,1)
    return color(base,g*strength)+rust[...,None]*[86,27,-12]

def stud(c,x,y,w,h):
    a,b=(U-x)/w,(V-y)/h
    d=np.hypot(a,b)
    c-=gauss(d,1.55)[...,None]*48
    c+=gauss(a,.75)[...,None]*np.exp(-abs(b[...,None])*.31)*(b<0)[...,None]*[35,4,-7]
    relief=94+33*b-21*a+84*gauss(d-.85,.1)-46*gauss(d-.60,.12)+75*gauss(d,.38)
    c[:]=np.where((d<1)[...,None],color((9,1,-6),relief+noise(W,H)*11),c)

def flange(c,offset=.038):
    d=squared(.128)-offset
    g=58*gauss(d+.016,.008)-64*gauss(d,.013)+30*gauss(d-.024,.008)
    c+=g[...,None]
    for x in (.091,.909):
        for y in (.106,.894):stud(c,x,y,.029,.034)

def lens():
    # A faceted parabolic reflector behind vertical flutes. Only the inner area
    # maps to the optical disc, while the outside annulus wraps over real metal.
    x,y=2*U-1,2*V-1
    d,phi=np.hypot(x,y),np.arctan2(y,x)
    f=(phi*23/np.pi)%1
    sector=np.sin(4*phi+d*2.1)+.4*np.cos(3*phi)
    shade=158+29*sector+15*gauss(f-.22,.15)-8*gauss(f-.85,.12)
    shade+=30*np.sin(d*15+y*2)-28*gauss(d-.31,.039)
    shade+=58*gauss(d-.657,.024)-68*gauss(d-.749,.031)
    shade+=-45*gauss(d-.157,.025)+62*gauss(d,.123)
    shade-=52*np.clip(y+.15,0,.75)
    prism=(U*58+np.sin(2*y)*.07)%1
    shade+=35*gauss(prism-.28,.16)-38*gauss(prism-.75,.15)+np.sin(184*d)*6
    shade+=147*gauss(x+.336,.132)*gauss(y+.175,.084)+107*gauss(x-.36,.097)*gauss(y+.173,.067)
    shade+=noise(34,19)*7+noise(W,H)*8
    face=color((2,4,12),shade)
    shine=131+38*np.cos(2*phi+.44)+19*np.sin(phi-1.1)+noise(W,H)*10
    shine+=58*gauss(d-.892,.012)-53*gauss(d-.955,.013)+40*gauss(d-.973,.014)
    rim=color((2,2,1),shine)
    gasket=color((22,22,23),noise(W,H)*7+55*gauss(d-.798,.013))
    out=np.where((d<.777)[...,None],face,np.where(((d>.851)&(d<.985))[...,None],rim,gasket))
    for i in range(6):
        t=i*np.pi/3
        stud(out,.5+.46*np.cos(t),.5+.46*np.sin(t),.017,.017)
    return out

def generate(path):
    field(333,1520)
    m=zinc((56,54,56),.634)
    m+=(noise(61,23)*2+noise(12,78)*3)[...,None]
    for y in (.428,.83):
        m-=gauss(V-y,.019)[...,None]*31
    m+=np.clip(noise(65,301)-1.22,0,1)[...,None]*17
    m-=np.exp(-V*31)[...,None]*39
    paint('mast',7,8,m)
    field(512,512)
    paint('optic',354,7,lens())
    field(638,509)
    face=zinc((26,25,27),.47)
    flange(face)
    face-=(np.clip(V-.65,0,1)*55+37*gauss(np.hypot((U-.5)*1.17,V-.5)-.411,.03))[...,None]
    paint('fascia',880,7,face)
    field(526,441)
    cast=zinc((52,49,48),.66)
    flange(cast)
    strips=U*9+.5
    run=np.clip(np.minimum(V-.095,.90-V)*15,0,1)
    ribs=90*gauss(strips%1-.342,.073)+25*gauss(strips%1-.43,.16)-35*gauss(strips%1-.65,.123)
    cast+=(ribs*run*np.clip(np.minimum(U-.09,.91-U)*25,0,1))[...,None]
    stud(cast,.5,.173,.089,.105)
    paint('radiator',355,533,cast)
    field(309,308)
    door=zinc((115,114,113),1.03)
    d=squared(.023)
    door+=(-72*gauss(d-.056,.010)+36*gauss(d-.07,.009)+15*gauss(d-.027,.01))[...,None]
    for x in (.09,.91):
        for y in (.092,.901):stud(door,x,y,.024,.024)
    door-=np.exp(-V*12)[...,None]*[20,30,39]
    paint('door',895,532,door)
    bars=((abs(V-.54)<.051)&(abs(U-.808)<.14))|((abs(U-.847)<.032)&(abs(V-.51)<.111))
    d=np.minimum(.051-abs(V-.54),.14-abs(U-.808))
    latch=zinc((155,147,139),.95)+(-67*gauss(d,.013)+42*gauss(V-.578,.01))[...,None]
    door=np.where(bars[...,None],latch,door)
    stud(door,.716,.54,.021,.021)
    stud(door,.847,.54,.034,.034)
    paint('latch',1217,532,door)
    field(622,124)
    clamp=zinc((146,146,150),1.)
    d=np.minimum(V,1-V)
    clamp+=(-64*gauss(d,.06)+52*gauss(d-.097,.027))[...,None]
    for i in range(6):stud(clamp,(i+.5)/6,.5,.03,.165)
    paint('clamp',895,854,clamp)
    field(405,388)
    gravel=noise(W,H)*26+noise(182,177)*18+noise(80,73)*16+noise(19,18)*9+noise(5,6)*7
    mix=zinc((62,54,40),.68)+gravel[...,None]*.76
    grit=noise(33,32)+noise(150,151)*.65+noise(W,H)*.4
    mix+=np.clip(grit-1.59,0,1)[...,None]*77
    seam=np.minimum.reduce([U,V,1-U,1-V])
    mix+=gauss(seam-.012,.014)[...,None]*36
    paint('concrete',354,993,mix)
    field(371,388)
    ice=noise(W,H)*14+noise(166,151)*10+noise(48,44)*12+noise(13,13)*7
    paint('snow',772,993,color((246,250,260),ice))
    field(366,388)
    side=zinc((50,49,49),.87)
    d=squared(.025)
    side+=(-22*gauss(d,.032)+41*gauss(d-.032,.019)-27*gauss(U-.88,.016)+56*gauss(U-.916,.011))[...,None]
    paint('shell',1157,993,side)
    field(191,128)
    for j,(name,rgb) in enumerate([('feed',(13,13,13)),('iron',(38,37,37)),('zinc',(155,154,151)),('bar',(50,49,48))]):
        c=zinc(rgb,.23 if not j else .76)
        c+=(gauss(V-.939,.029)*35-gauss(V-.1,.043)*24)[...,None]
        paint(name,354+204*j,1395,c)
    field(107,129)
    fin=zinc((105,103,104),.62)
    fin+=(-42*gauss(V,.34)+48*gauss(V-.94,.112))[...,None]
    paint('rib',1178,1394,fin)
    field(207,118)
    x,y=U*2-1,V*2-1
    d=np.hypot(x,y)
    metal=112+42*y-18*x+noise(W,H)*12+47*gauss(d-.76,.056)-66*gauss(d-.66,.079)+45*gauss(d,.27)
    paint('pivot',1306,1396,color((6,0,-3),metal))
    atlas.save(path,quality=90,subsampling=1)
    return charts
