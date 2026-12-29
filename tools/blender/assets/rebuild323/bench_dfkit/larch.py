"""Procedural UV bake for 005. Run once before bench.py. No external image input."""
import math
import numpy as np
from PIL import Image
from bench_layout import SIDE,RECT,PANELS,SHELVES,RAILS,WORK

rng=np.random.default_rng(81773)
def domain(w,h):
    global W,H,U,V
    W,H=w,h
    V,U=np.indices((h,w),dtype='f')
    U=U/(w-1);V=V/(h-1)

def noise(w,h=None):
    a=rng.normal(0,1,(h or w,w)).astype('f')
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))

def rgb(c,v):
    return np.array(c,dtype='f')+v[:,:,None]

def blend(a,b,t):
    return a+(b-a)*np.clip(t,0,1)[:,:,None]

def frost(wood,x,y,j):
    grit=noise(W,H)
    crumbs=.56*noise(332,39)+.59*grit+.43*noise(109,26)
    field=np.full_like(x,8.)
    for a,b,rx,ry,h,tilt in SHELVES:
        dx=x-a;dy=y-b-tilt*dx
        d=(np.hypot(dx/rx,dy/ry)-1)*min(rx,ry)
        field=np.minimum(field,d)
    # Sweeping fingers leave curved streaks which thin across the middle boards.
    fleck=noise(89,73)*.56+noise(26,29)*.53
    track=y+.085+.07*(x-.32)**2+.002*fleck
    sweep=np.exp(-((x+.287)/.48)**2)*(np.exp(-((track+.056)/.006)**2)+
                 .77*np.exp(-((track-.102)/.007)**2)+.54*np.exp(-((track+.098)/.004)**2))
    seam=np.exp(-(np.minimum(V,1-V)/.078)**2)
    seam*=.23+.85*np.exp(-((x+.245)/.55)**2)+.59*np.exp(-((x-.53)/.32)**2)
    wet=np.exp(-np.maximum(0,field-.024)/.064)*.31+.084*seam+.12*sweep
    wood=wood*(1-wet[:,:,None])
    rough=field-.010*crumbs-.005*noise(42,6)-.004
    dust=np.maximum(0,crumbs+1.08*sweep+1.5*seam+np.maximum(0,1.32-9*abs(field))-2.43)
    powder=rgb((221,231,241),grit*7+noise(111,18)*3)
    t=np.maximum(np.clip(.61-rough*144,0,1),dust*2.2)
    return blend(wood,powder,t)

def lumber(j,edge):
    back=j>2
    length=1.94 if back else 1.98
    span=(.055 if back else .07) if edge else (.11 if back else .16)
    x=(U-.5)*length;y=(V-.5)*span
    grain=noise(28,7)*.00146+noise(100,29)*.00037+y
    light=noise(15,7)*6+noise(6,4)*5
    pith=np.zeros_like(V)
    # The fibres split and flow around knots rather than running through them.
    for n in range(5 if not edge else 3):
        a,b=rng.uniform(-.92,.92),rng.uniform(-span*.48,span*.48)
        dx=x-a;dy=y-b
        rr=rng.uniform(.005,.014)
        r=np.hypot(dx*(.58+.24*math.cos(7*b+31*a)),dy+.00145*np.sin(190*dx))+.00052*noise(132,35)
        grain+=dy*np.exp(-(np.hypot(dx*.19,dy)/(rr*1.85))**2)*1.54
        light+=np.cos(r*1050)*23*np.exp(-(r/(rr*1.38))**2)-62*np.exp(-(r/(rr*.64))**2)
        pith+=33*np.exp(-((r-rr)*600)**2)+20*np.exp(-((r/rr)**2))
    annual=np.sin(grain*1388+4*np.sin(grain*102)+1.4*noise(16,7))
    fibers=noise(26,H)*10+noise(89,H)*7+noise(W,H)*9
    streak=np.maximum(0,noise(34,81)*.91+noise(9,155)*.65-1.45)
    light+=fibers-58*streak+annual*6-22*np.exp(-((annual+.972)*6)**2)-pith
    # Checks parallel to the grain from cut ends.
    for s in (-1,1):
        for _ in range(4):
            line=rng.uniform(-span/2,span/2)
            depth=rng.uniform(.039,.27)
            a=length/2-x*s
            dy=abs(grain-line-.0035*np.sin(x*22))
            light-=np.maximum(0,1-a/depth)*85*np.exp(-(dy/.00153)**2)
    tone=[(165,116,69),(155,107,65),(163,115,70),(150,101,56),(164,115,67),(160,112,62)][j]
    # Uneven pre-winter oil and exposed silver fibres at rubbed edges.
    grainwear=np.clip(.45*noise(17,14)+noise(9,23)*.83-.43,0,1)
    light+=noise(9,29)*6+noise(9,5)*7-23*grainwear
    light-=26*np.exp(-np.minimum(V,1-V)*16)
    light-=17*np.exp(-np.minimum(U,1-U)*31)
    board=rgb(np.asarray(tone)*(.875,.889,.891),light)
    wear=noise(65,9)*.135+noise(54,H)*.116+.3*np.exp(-np.minimum(V,1-V)*11)
    board=blend(board,rgb((185,165,136),light),wear)
    if not edge:
        # Recessed coach bolts, rust halos and drips. The back slats receive
        # separate domed fasteners in the mesh. Seat heads are countersunk flush.
        d=np.hypot(abs(x)-.76,y)
        z=noise(W,H)
        halo=np.exp(-(d/.036)**2)
        board*=1-.38*halo[:,:,None]
        board=blend(board,rgb((48,41,36),z*4),np.clip((.022-d)*710,0,1))
        if not back:
            shine=29*y/.013-11*(abs(x)-.76)/.013
            board=blend(board,rgb((131,134,133),shine+z*10),np.clip((.014-d)*950,0,1))
            board=frost(board,x,y+PANELS[j],j)
        elif j==5:
            rim=1-V+.020*noise(261,H)+.014*noise(71,6)
            board=blend(board,rgb((228,235,242),z*6),rim<.074)
    return board

def cap(j):
    x=(U-.5)*(.16 if j<3 else .055)
    y=(V-.5)*(.07 if j<3 else .11)
    dx=x-rng.uniform(-.042,.042)
    dy=y-rng.uniform(-.079,.079)
    d=np.hypot(dx,dy)+noise(10)*.00058+noise(56)*.00016
    early=np.sin(d*1424+1.53*np.cos(d*220))
    v=early*13-22*(early<-.7)+noise(W,H)*10+noise(13)*5
    a=np.arctan2(dy,dx)
    for _ in range(4):
        v-=rng.uniform(24,75)*np.exp(-((a-rng.uniform(-math.pi,math.pi))/.023)**2)
    return rgb((143,96,56),v)

def casting(role):
    scum=noise(14,14)*.77+noise(44,53)*.51+noise(W,H)*.51
    grit=noise(W,H)
    if role=='snow':
        return rgb((224,232,242),noise(7)*3+noise(49)*3+grit*7)
    if role=='stone':
        quartz=noise(64)*.54+noise(135)*.83+noise(314)*.62
        v=8*scum+11*grit+noise(23)*6+13*(quartz>1.1)+28*(quartz>1.72)-18*(quartz<-.98)
        p=rgb((81,76,70),.75*v)
        p=blend(p,rgb((122,117,107),v),np.maximum(0,scum-1.52)*.5)
        return p*(.97-.27*np.exp(-V*9)-.43*np.exp(-(1-V)*16))[:,:,None]
    if role=='bolt':
        return rgb((160,161,159),noise(W,H)*13+noise(12)*6+V*41-20)
    steel=rgb((60,60,59),grit*10+scum*7+noise(31,7)*6)
    steel=blend(steel,rgb((130,73,40),grit*9),np.maximum(0,scum-1.02)*.46)
    if role=='strap':
        x=(U-.5)*.085
        z=.295+V*.697
        steel+=np.exp(-np.minimum(U,1-U)*26)[:,:,None]*39
        for b in (*RAILS,.348):
            d=np.hypot(x,z-b)
            steel*=1-.68*np.exp(-(d/.026)**2)[:,:,None]
            steel=blend(steel,rgb((146,149,150),grit*10+26*(z-b)/.013),np.clip((.014-d)*720,0,1))
    return steel

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    atlas=np.full((SIDE,SIDE,3),115,dtype='f')
    for role,(a,b,w,h) in RECT.items():
        domain(w,h)
        if role.startswith('end'):v=cap(int(role[-1]))
        elif role[-1].isdigit():v=lumber(int(role[-1]),role.startswith('edge'))
        else:v=casting(role)
        atlas[b:b+h,a:a+w]=v
    Image.fromarray(np.clip(atlas[::-1],0,255).astype('uint8')).save(WORK/'larch.jpg',quality=91,subsampling=0)
