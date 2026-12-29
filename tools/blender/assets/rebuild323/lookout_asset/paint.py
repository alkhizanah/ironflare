"""Age-graded chestnut, smoke glass, structural saddles and a wind-scoured roof for #022."""
from pathlib import Path
from random import Random
from PIL import Image
import numpy as np

rand = Random(526)
rng = np.random.default_rng(152030)


def field(w,h):
    global U,V,W,H
    W,H=w,h
    U,V=np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(1,0,h,dtype='f'))


def noise(x,y=None):
    n=rng.standard_normal((y or x,x),dtype=np.float32)
    return np.asarray(Image.fromarray(n).resize((W,H),Image.Resampling.BICUBIC))


def rgb(color,delta):
    return np.asarray(color,dtype='f')+delta[...,None]


def blend(a,b,alpha):
    t=np.clip(alpha,0,1)[...,None]
    return a*(1-t)+b*t


def paint(name,x,y,col):
    tile=np.clip(col,3,253).astype('uint8')
    charts[name]=(x+1,y+1,W-2,H-2)
    atlas.paste(Image.fromarray(np.pad(tile,((5,5),(5,5),(0,0)),'edge')),(x-5,y-5))


def g(q,w):return np.exp(-(q/w)**2)


def stud(c,x,y,rx,ry):
    a,b=(U-x)/rx,(V-y)/ry
    d=np.hypot(a,b)
    c-=g(np.hypot(a-.14,b+.14),1.11)[...,None]*57
    c+=np.exp(-abs(b[...,None])*.27)*g(a,.62)[...,None]*(b<0)[...,None]*[41,11,-7]
    w=67+27*b-18*a+46*g(d-.87,.059)-42*g(d-.58,.07)+noise(W,H)*8
    hexagon=np.maximum(abs(b),np.maximum(abs(a*.866+b*.5),abs(a*.866-b*.5)))
    w=np.where(hexagon<.448,128+30*b+44*g(hexagon-.39,.046)+noise(50,68)*9,w)
    c[:]=np.where((d<1)[...,None],rgb([7,2,-2],w),c)


def timber(base,boards=0):
    # U follows the long fibres. Warp latewood around knots, then split the
    # latewood into checks with rubbed light-coloured edges and raised grain.
    v=V+noise(6,9)*.015+noise(15,16)*.004
    relief=np.zeros_like(V)
    for _ in range(23 if boards else 6):
        x,y=rand.uniform(.01,.99),rand.uniform(.03,.97)
        dx=(U-x)*rand.uniform(42,104)
        dy=(V-y)*rand.uniform(7,12)*(4 if boards else 1)
        d=np.hypot(dx,dy)
        v+=dy*g(d,1.54)*(.011 if boards else .056)
        relief+=(-58+25*np.sin(d*18))*g(d,.94)
    raw=(v*H*.84+H*.08).astype(int).clip(0,H-1)
    def fib(x,y):return noise(x,y)[raw,np.arange(W)[None,:]]
    grain=fib(24,H)*13+fib(9,H//2)*12+fib(4,18)*10+fib(83,H)*9
    grain+=noise(W,H)*16+noise(44,56)*8+relief+6*np.sin(v*H*1.04+noise(14,21)*3)
    grain-=np.clip(fib(10,H)-1.21,0,1)*51
    grain+=np.clip(noise(148,90)+noise(W,H)-1.89,0,1)*46
    grain-=np.clip(noise(23,36)+noise(W,H)-1.78,0,1)*44
    if boards:
        v=(V+noise(14,18)*.00124)*boards
        t=v%1
        grain+=rng.uniform(-18,14,boards)[np.floor(v).astype(int)%boards]
        grain+=-79*np.exp(-np.minimum(t,1-t)*25)+33*g(t-.065,.034)
    else:
        grain+=-41*g(np.minimum(V,1-V),.035)+27*g(V-.952,.028)
        for _ in range(15):
            pos=rand.uniform(.025,.958)
            m=U-rand.uniform(.02,.98)
            check=v-pos+m*rand.uniform(-.07,.07)+noise(72,3)*.006
            grain+=(-81*g(check,.009)+23*g(check+.011,.008))*g(m,.106)
    weather=(fib(23,37)*.5+noise(10,14)*.41+noise(W,H)*.24-.42)*.43
    return blend(rgb(base,grain),rgb((149,132,115),grain*.81),weather)


def generate(folder):
    global atlas,charts
    charts={}
    atlas=Image.new('RGB',(2048,2048),(93,61,41))
    field(2024,130)
    for i,(name,base) in enumerate([('leg0',(105,59,27)),('leg1',(115,65,31)),('girt',(102,60,30)),
            ('tie',(85,45,23)),('carrier',(108,64,36)),('fir',(132,86,49)),('deck',(120,82,47))]):
        c=timber(base)
        if name.startswith('leg'):
            c+=(np.clip((U-.54)*4,-1,1))[...,None]*[22,19,18]
            c+=np.clip((V-.5)*2,-1,1)[...,None]*[25,14,7]
            c*=(1-.36*np.exp(-U*29)-.47*np.exp(-(1-U)*16))[...,None]
            for x in (.366,.679):c-=(g(U-x,.028)*18)[...,None]
        if name in ('girt','deck'):
            for x in (.055,.286,.5,.714,.945):stud(c,x,.5,.009,.19)
        paint(name,9,7+142*i,c)
    field(1026,811)
    vertical=timber((109,73,44),21)
    vertical*= (1-.34*np.exp(-U*17)-.53*np.exp(-(1-U)*14))[...,None]
    vertical-=g(U-.384,.062)[...,None]*16
    field(811,1026)
    paint('siding',9,1008,vertical.transpose(1,0,2)[::-1,::-1])
    # Keep the rest of the trim sheets invariant when adjusting reflected light.
    basis=rng.bit_generator.state
    for w,h in [(6,1),(52,1),(77,25),(5,9),(23,19),(382,559),(14,3),(43,32),(127,9),(382,559)]:
        rng.standard_normal((h,w),dtype=np.float32)
    resume=rng.bit_generator.state
    rng.bit_generator.state=basis
    field(118,559)
    for j in range(3):
        hill=.227+.017*noise(6,1)+.027*noise(37,1)+noise(61,21)*.011+.028*np.cos(U*4+j)
        sky=rgb((70,75,82),noise(5,9)*3+noise(23,19)*2+noise(W,H)*6)
        bank=rgb((111,120,127),noise(14,3)*10+noise(43,32)*7)
        panes=blend(sky,bank,(hill-V)*13+.34)
        panes+=np.clip((V-.398)*5,0,1)[...,None]*[6,8,8]
        panes+=(g(U-.312,.106)*g(V-.205,.101)*11+noise(87,9)*2)[...,None]
        edge=np.minimum(np.minimum(U,1-U),np.minimum(V,1-V))
        panes*= (1-.42*np.exp(-edge*19)-.22*np.exp(-(1-V)*9))[...,None]
        bar=np.minimum(abs(U-.5),abs(V-.5)*1.5)
        panes-=g(bar-.028,.012)[...,None]*27
        panes=blend(panes,rgb((116,81,53),noise(W,H)*11+19*g(bar-.012,.005)),(.021-bar)*610)
        paint('glass'+str(j),835+130*j,1008,panes)
    rng.bit_generator.state=resume
    field(447,382)
    planks=timber((105,80,57),6)
    field(382,447)
    planks=planks.transpose(1,0,2)[::-1,::-1]
    planks-=np.exp(-np.minimum(U,1-U)*24)[...,None]*36
    for v in (.167,.502,.824):
        for u in (.065,.94):stud(planks,u,v,.039,.021)
    paint('door',835,1581,planks)
    field(195,250)
    for i,name in enumerate(['shoe','fishplate']):
        steel=rgb((42,40,39),noise(5,8)*5+noise(53,42)*6+noise(W,H)*10)
        rust=noise(12,19)+noise(W,H)*.41
        d=np.minimum(np.minimum(U,1-U),np.minimum(V,1-V))
        steel+=np.clip(rust-1.06,0,1)[...,None]*[69,23,4]
        steel+=(-31*g(d,.017)+50*g(d-.027,.011))[...,None]
        if not i:
            for x in (.237,.763):
                for y in (.183,.808):stud(steel,x,y,.135,.095)
        else:stud(steel,.5,.5,.365,.368)
        paint(name,1230+211*i,1008,steel)
    field(380,322)
    grit=noise(W,H)*26+noise(97,134)*29+noise(32,41)*18+noise(9,11)*16
    clay=rgb((109,88,64),grit)-np.exp(-V*8)[...,None]*30
    clay+=np.clip(noise(31,19)*.5+noise(76,112)*.86+noise(W,H)*.53-1.12,0,1)[...,None]*67
    clay+=g(V-.948,.033)[...,None]*58
    paint('stone',1656,1008,clay)
    field(404,64)
    metal=rgb((68,42,30),noise(59,42)*13+noise(W,H)*9+noise(14,3)*7)
    metal+=np.clip(noise(32,7)+noise(W,H)*.31-.84,0,1)[...,None]*[82,35,9]
    paint('oxide',1231,1270,metal)
    field(804,520)
    drift=noise(5,6)*7+noise(25,16)*9+noise(97,59)*7+noise(W,H)*13
    c=rgb((252,255,265),drift)
    seams=np.minimum((U*12)%1,1-(U*12)%1)
    ice=noise(18,21)+noise(105,54)*.49+noise(W,H)*.27
    score=V+.041*ice-.032*g(seams,.035)
    reveal=np.minimum(abs(V-.258+.013*ice),abs(V-.575+.018*ice))
    c-=(np.clip(ice+.64,0,1)*g(reveal,.018))[...,None]*[112,113,110]
    c-=np.clip((ice-.69)*.65,0,1)[...,None]*[25,23,20]
    under=rgb((77,62,53),noise(37,4)*11+noise(W,H)*17-28*g(seams,.037))
    shadow=48*g(score-.035,.023)+np.clip(ice-1.,0,1)*28
    c-=shadow[...,None]
    c=blend(under,c,(score-.027)*45)
    paint('snow',1230,1347,c)
    field(206,150)
    d=np.hypot((U-.151)*.9,V-.632)+noise(7,4)*.016
    cut=rgb((121,83,58),noise(W,H)*15+9*np.sin(157*d)-54*g(U+.12*V-.51,.008))
    paint('end',1230,1883,cut)
    field(397,150)
    paint('iron',1452,1883,rgb((39,37,34),noise(12,13)*6+noise(W,H)*9))
    field(164,150)
    r=np.hypot(U-.5,V-.5)
    paint('bolt',1869,1883,rgb((125,123,116),noise(W,H)*11+51*V-46*U+37*g(r-.385,.036)))
    atlas.save(folder/'022.jpg',quality=91,subsampling=1)
    return charts
