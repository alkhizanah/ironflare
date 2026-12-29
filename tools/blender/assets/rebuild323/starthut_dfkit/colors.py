"""Generate the Race start atlas from local surface coordinates."""
import numpy as np
from PIL import Image
from layout037 import CHART,SIZE,WORK

def make(w,h):
    global x,y,W,H
    W,H=w,h
    y,x=np.indices((h,w),dtype='f')
    x/=w-1;y/=h-1

def grain(a,b=None):
    ar=rng.normal(0,1,(b or a,a)).astype('f')
    return np.asarray(Image.fromarray(ar).resize((W,H),Image.Resampling.BICUBIC))

def tone(c,t):
    return np.asarray(c,dtype='f')+t[:,:,None]

def mix(a,b,t):
    return a+(b-a)*np.clip(t,0,1)[:,:,None]

def stud(src,u,v,r,aspect=1.,color=(163,169,172)):
    dx=(x-u)*aspect;dy=y-v
    d=np.hypot(dx,dy)/r
    shade=12*grain(W,H)+23*(dy-dx)/r
    shade+=41*np.exp(-((d-.77)/.11)**2)-55*(d>.88)
    src=src*(1-.64*np.exp(-(d/1.54)**2))[:,:,None]
    return mix(src,tone(color,shade),(1-d)*13)

def bake(k):
    from PIL import ImageDraw,ImageFilter
    grit=grain(W,H);fine=grain(W//3,H//3)
    fleck=grain(48,26)*.5+grain(94,61)*.54+grit*.53+fine*.46
    grog=10*grit+fine*5+grain(29,15)*4+grain(9,6)*4
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    if k=='stone':
        joint=np.minimum((y*4)%1,1-(y*4)%1)
        return tone((83,72,59),grog*1.6+12*fleck-np.exp(-(joint/.04)**2)*28)
    if k=='linen':
        weave=((np.arange(W)[None,:]//3+np.arange(H)[:,None]//2)%2)*18
        return tone((118,106,83),weave+grog-38*np.exp(-(edge/.056)**2))
    if k=='snow':
        wind=grain(7,11)*.54+grain(58,23)*.38+grain(131,70)*.28
        return tone((242,246,252),grog*.65+wind*8+fleck*5)
    if k=='clock':
        u=x-.5;v=y-.5;r=np.hypot(u,v)
        turn=(np.arctan2(u,v)/np.pi*6)%1
        src=tone((188,186,179),grog*.7-76*np.exp(-((r-.497)/.05)**2))
        ticks=(np.minimum(turn,1-turn)<.035)&(r>.38)&(r<.451)
        src[ticks]=[28,28,28]
        for a,d in [(-35,.349),(38,.289)]:
            c=np.cos(np.radians(a));s=np.sin(np.radians(a))
            line=(np.abs(u*s-v*c)<.016)&(u*c+v*s<d)&(u*c+v*s>-.059)
            src[line]=[24,26,29]
        src[r<.046]=[28,28,28]
        return src
    if k=='pane':
        mask=Image.new('L',(W,H),0);pen=ImageDraw.Draw(mask)
        for j in range(14):
            x0=rng.uniform(-18,W+18);h=rng.uniform(.41,.87)*H
            c=int(rng.integers(115,236))
            pen.line((x0,0,x0,h),fill=c,width=2)
            for y0 in range(0,int(h),6):
                a=rng.uniform(14,49)*(1-y0/h)**.66
                for s in (-1,1):pen.polygon([(x0,y0+8),(x0+s*a,y0-.57*a),(x0,y0-4)],fill=c)
        trees=np.asarray(mask.filter(ImageFilter.GaussianBlur(1.1))).astype('f')/255
        shade=grog*.4-33*trees+10*y
        src=tone((61,67,73),shade)
        frost=np.maximum(0,1-edge*9)*np.maximum(0,.51+fleck*.35)
        return mix(src,tone((162,169,179),grog),frost)
    if k in ('zinc','iron','shoe','case','hinge','lip','bronze'):
        color={'bronze':(97,65,44),'iron':(65,64,61),'shoe':(85,82,74),'lip':(114,108,101)}.get(k,(157,158,154))
        shade=grog*1.36+fleck*6+grain(12,H)*5
        if k in ('case','shoe','hinge','lip'):
            q=np.minimum(y,1-y) if k=='lip' else edge
            shade+=45*np.exp(-((q-.09)/.021)**2)-58*np.exp(-((q-.048)/.028)**2)
        src=tone(color,shade)
        src=mix(src,tone((107,76,56),grog),np.maximum(0,fleck-1.4)*.79)
        if k=='lip':
            for u in [-1.04,-.676,-.344,0,.344,.676,1.04]:src=stud(src,.5+u/2.214,.50,.263,34)
        if k in ('case','hinge'):
            for u in (.156,.844):
                for v in (.136,.864):src=stud(src,u,v,.071,W/H)
        if k=='shoe':src=stud(src,.5,.6,.123,1.5)
        return src
    if k=='amber':
        return tone((249,147,22),grog+33*y-52*np.exp(-(y/.17)**2)+13*np.exp(-((y-.27)/.016)**2))
    if k in ('lining','floor','rear'):
        a,b=(x,y) if k=='rear' else (y,x)
        t=b*(10 if k=='rear' else 13)
        j=t%1;d=np.minimum(j,1-j)
        val=grog+grain(28,71)*6-43*np.exp(-(d/.046)**2)+13*np.exp(-((j-.089)/.039)**2)
        val-=23*np.exp(-(edge/.104)**2)
        return tone((74,57,46) if k=='rear' else (52,73,77),val)
    if k=='wear':
        j=(y*9)%1
        ice=np.clip(.79+.09*grain(63,18)+.093*grain(156,10)+.13*grit,0,1)
        a=tone((104,71,45),grain(15,H)*18+grog)
        a=mix(a,tone((193,191,188),grog),ice)
        for cx in (.336,.639):
            for _ in range(24):
                mid=rng.uniform(.0,1.0)
                delta=x-(cx+rng.normal(0,.068))+rng.normal(0,.022)*y
                t=np.exp(-(delta/rng.uniform(.00038,.002))**2-((y-mid)/rng.uniform(.085,.314))**4)
                a+=rng.choice([-76,86])*t[:,:,None]
        a-=np.exp(-(np.minimum(j,1-j)/.038)**2)[:,:,None]*80
        return a
    # Curved earlywood/latewood bands deflect around each knot. The exposed lower
    # edges of the boards have lost the most of their old chestnut stain.
    warp=y+.008*grain(8,8)+.009*grain(33,4)+.016*np.sin(x*12+4*y)
    value=grit*10+fine*6+grain(19,H)*8+grain(41,9)*4+grain(14,9)*4
    aspect=W/H
    for _ in range(3):
        cx,cy=rng.uniform(.086,.914),rng.uniform(.105,.893)
        u=x-cx;v=y-cy
        d=np.hypot(aspect*u*.72,v)+.006*fleck
        warp+=v*np.exp(-(d/.233)**2)*1.06
        value+=np.cos(d*117)*np.exp(-(d/.14)**2)*25-48*np.exp(-(d/.072)**2)
    band=np.sin(warp*103+1.8*np.sin(warp*47))
    value+=8*band-19*np.exp(-((band-.81)/.109)**2)
    for _ in range(9):
        crack=warp-rng.uniform(.037,.948)
        ln=rng.uniform(.061,.33)
        value-=rng.uniform(26,61)*np.exp(-(crack/.009)**2-((x-rng.uniform(.01,.99))/ln)**6)
    paint=grain(12,36)*.61+grain(64,62)*.41+fine*.29+grit*.27
    weather=np.minimum(y,1-y)
    lost=np.clip((paint-.86)*1.67+.45*np.exp(-((weather-.066)/.066)**2),0,1)
    bright=tone((166,100,49),value+grog*.56)
    clr={'post':(79,50,33),'barge':(91,58,34),'rail':(84,49,28),'edge':(152,101,57),
         'peg':(86,49,25),'tar':(31,24,22),'red':(152,37,28),'jamb':(177,41,35),
         'header':(152,37,28),'stripe':(166,38,25),'gable':(73,51,39)}.get(k,(75,52,38))
    if k.startswith('clad'):
        value-=22*np.exp(-((1-y)/.157)**2)+19*np.exp(-(y/.034)**2)+16*np.exp(-(np.minimum(x,1-x)/.097)**2)
        value+=rng.uniform(-7,6)
    if k in ('stripe','header','red','jamb'):
        lost*=.71;bright=tone((195,138,98),value)
    if k=='gable':
        d=(y*4)%1
        value-=32*np.exp(-(d/.076)**2)
    src=mix(tone(clr,value),bright,lost)
    if k=='header':
        for u in (.068,.932):src=stud(src,u,.54,.116,12.1,(93,89,81))
    if k=='stripe':
        src=mix(src,tone((215,209,196),value),((x>.33)&(x<.61)).astype('f'))
    if k.startswith('clad'):
        for u in (.088,.91):src=stud(src,u,.29,.027,7.8,(43,38,37))
    return src

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    rng=np.random.default_rng(37)
    atlas=np.zeros((SIZE,SIZE,3),dtype='uint8')
    for k,(u,v,w,h) in CHART.items():
        make(w,h)
        atlas[v:v+h,u:u+w]=np.clip(bake(k),4,252).astype('uint8')
    Image.fromarray(atlas[::-1]).save(WORK/'starthut.jpg',quality=90,subsampling=2,optimize=True)
