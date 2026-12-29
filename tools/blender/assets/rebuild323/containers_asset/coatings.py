"""Three original coatings for the shared pressings, seals and forged hardware."""
from pathlib import Path
import os,sys,random,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont

D=Path(os.environ.get('TMPDIR','/home/siduck/ssd/tmp'))/'containers_asset323'
N=2048
IDS={'047':'IFLU 687230 3','048':'IFLU 263934 1','049':'IFLU 142805 6'}
RECT={'front':(0,0,1472,584),'rear':(0,584,1472,584),'fixed':(0,1168,736,792),
      'door':(736,1168,736,792),'sill':(0,1960,1472,88),
      'roof':(1472,0,576,1300),'rail':(1472,1300,576,72),'post':(1472,1372,576,65),
      'zinc':(1472,1437,576,64),'gasket':(1472,1501,576,40),
      'socket':(1472,1541,156,128),'topslot':(1628,1541,174,128),'vent':(1802,1541,156,128),
      'edge':(1958,1541,90,128),'plate':(1472,1669,268,293),'saddle':(1740,1669,182,126),
      'cam':(1740,1795,182,101),'pin':(1922,1669,126,126),'hinge':(1922,1795,126,148),
      'latch':(1740,1896,182,136),'pocket':(1472,1962,268,86),'strap':(1922,1943,126,105)}
COLORS={
 '047':((44,71,95),(45,69,93),(61,84,111),(88,117,146),(38,57,80)),
 '048':((40,77,44),(39,74,45),(54,91,55),(115,153,121),(40,69,43)),
 '049':((124,50,43),(108,46,39),(131,60,52),(199,119,103),(106,48,41)),
}
def grid(key):
    global x,y,w,h
    _,_,w,h=RECT[key]
    y,x=np.mgrid[0:h,0:w].astype('f')
    x/=w
    y/=h

def noise(nx,ny=None):
    a=rng.normal(size=(ny or nx,nx)).astype('f')
    return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))

def rgb(c,f):return np.float32(c)*np.asarray(f)[:,:,None]
def mix(a,b,t):return a+(np.float32(b)-a)*np.clip(t,0,1)[:,:,None]
def hill(d):return np.exp(-d*d)
def put(key,a):
    tile=Image.fromarray(np.clip(a,0,255).astype('uint8'))
    atlas.paste(tile,RECT[key][:2])

def line(mask,points,t=145,r=1):
    ImageDraw.Draw(mask).line(points,fill=t,width=r)
def stencil(a,box,text):
    f=ImageFont.truetype('/usr/share/fonts/noto/NotoSans-Condensed.ttf',96)
    tmp=Image.new('L',(980,160))
    ImageDraw.Draw(tmp).text((4,0),text,fill=255,font=f,stroke_width=0)
    tmp=tmp.crop(tmp.getbbox())
    for i in range(12,tmp.width,39):
        line(tmp,[(i,0),(i,tmp.height)],0,2)
    mask=Image.new('L',(w,h))
    l,t,ww,hh=box
    mask.paste(tmp.resize((ww,hh),Image.Resampling.LANCZOS),(l,t))
    alpha=np.asarray(mask,dtype='f')/255
    return mix(a,rgb((214,207,183),1+.046*noise(w,h)),alpha**1.5*np.clip(.943+.121*noise(107,65)+.13*noise(w,h),0,1))

def patina(a,rate,where):
    # Irregular undercut islands with a thin pale primer rim and runoff below.
    scuffs=Image.new('L',(w,h));ox=Image.new('L',(w,h));runs=Image.new('L',(w,h))
    brush=ImageDraw.Draw(ox)
    for i in range(int(rate*w*h/7800)):
        u,v=pr.uniform(0,w),pr.uniform(0,h)
        if i%3==0:v=h*pr.uniform(.894,.996)
        elif where=='door' and i%2:v=pr.choice([h*.048,h*.947])+pr.uniform(-14,14)
        size=pr.uniform(.64,3.31)*(1.31 if where in ("front","rear") and unit=="047" else 1)
        pts=[]
        for j in range(11):
            t=j*math.tau/11
            r=pr.uniform(.49,1.58)*size
            pts.append((u+r*math.cos(t),v+1.29*r*math.sin(t)))
        brush.polygon(pts,fill=pr.randint(148,255))
        if i%3==0:
            line(runs,[(u,v),(u+1,v+size*pr.uniform(3,19))],pr.randint(54,166),pr.choice([1,2,3]))
    for i in range(int(rate*w*h/2700)+10):
        u,v=pr.uniform(0,w),pr.uniform(0,h)
        dx,dy=pr.uniform(2,28),pr.uniform(-7,7)
        if i%2:dx,dy=dy/3,dx*1.63
        line(scuffs,[(u,v),(u+dx*.5+pr.uniform(-2,2),v+dy*.5),(u+dx,v+dy)],pr.randint(37,195))
    scratch=np.asarray(scuffs,dtype='f')/255.
    rust=np.asarray(ox,dtype='f')/255.
    run=np.asarray(runs,dtype='f')/255.
    grain=noise(w,h)
    wear=np.maximum(rust,.72*scratch)*(1+.27*grain)
    a=mix(a,(133,75,37),run*(.61+.19*grain))
    a=mix(a,(187,165,131),np.maximum(np.roll(rust,-1,0)*.84,scratch))
    a=mix(a,rgb((80,48,33),1+.27*grain+.12*noise(167,67)),wear*1.45)
    return a

def body(key):
    grid(key)
    long=key in ('front','rear')
    fixed=key=='fixed'
    roof=key=='roof'
    c=COLORS[unit][0 if long else 1 if fixed else 3 if roof else 2]
    # Weathering grows under the crown rails, sill welds and exposed folds.
    cloud=.024*noise(11,6)+.021*noise(54,19)+.021*noise(182,72)
    streak=.024*noise(264,6)+.018*noise(490,19)
    if roof:streak=.055*noise(9,309)
    d=np.minimum(x,1-x)
    f=1+cloud+streak+.055*noise(w,h)
    f*=1-.39*hill(y/.043)-.27*hill((y-.993)/.065)-.19*hill(d/.03)
    if key!='door':
        count=13 if long else 5 if fixed else 11
        s=((y if roof else x)*count)%1
        folds=np.minimum(abs(s-.5),.5)
        f*=1-.194*hill(folds/.246)+.134*hill((folds-.349)/.027)
        f+=.085*hill((folds-.202)/.017)*(1+.5*noise(w,h))
        # Welded corrugation lips and a soft falloff on the sloping returns.
        f*=1-.138*hill((s-.32)/.095)+.093*hill((s-.777)/.119)+.06*hill((s-.968)/.175)
        if roof:f*=1-.083*hill(folds/.202)+.067*hill((folds-.349)/.022)
        if roof and unit=='049':f*=1.028-.075*hill(folds/.219)
    else:
        # Baked contact under each hinge, reinforcement and cam saddle.
        for u in (.167,.39,.61,.833):
            f*=1-.38*hill((x-u-.014)/.024)
        for v in (.301,.752):
            f*=1-.41*hill((y-v-.012)/.027)
        f*=1-.38*hill((x-.5)/.042)-.09*hill((d-.025)/.013)
        f+=.069*hill((d-.041)/.002)
    a=rgb(c,f)
    if key!='door':
        rim=hill((s-.848)/.009)*(.22+.12*noise(201,57)+.14*noise(w,h))
        a=mix(a,(212,186,151),rim)
        if roof:
            a=mix(a,(231,195,168),hill((s-.15)/.009)*.62)
    if not roof:
        a=mix(a,rgb((98,79,59),1+.13*noise(w,h)),np.clip((y-.835)*1.36,0,1)*(.93+.44*noise(83,36)))
    rate={'047':1.09,'048':.47,'049':.42}[unit]
    if key=='door':rate*=2.1 if unit=='049' else 1.22
    a=patina(a,rate,key)
    if not roof:
        l,t,ww,hh=((868,48,342,44) if long else (396,48,284,42) if fixed else (472,62,226,30))
        a=stencil(a,(l,t,ww,hh),IDS[unit])
        a=stencil(a,(l+int(.757*ww),t+hh+14,int(.263*ww),int(.72*hh)),'22G1')
    put(key,a)

def fittings(key):
    grid(key)
    c=COLORS[unit][4]
    dx,dy=x-.5,y-.5
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    grain=noise(w,h)
    f=1+.068*noise(28,11)+.095*grain+.049*noise(7,4)
    f*=1-.34*hill(edge/.029)+.26*hill((edge-.043)/.019)
    a=rgb(c,f)
    zinc=rgb({'047':(195,184,165),'048':(176,170,155),'049':(174,157,142)}[unit],f)
    if key in ('sill','rail','post','strap','edge'):
        a=patina(a,2.5 if unit=='049' else 1.75,key)
        a=mix(a,(191,151,109),hill((np.abs(dy)-.443)/.014)*np.clip(.5+.41*noise(144,6),0,1))
    if key in ('socket','topslot'):
        a=patina(a,4.45,key)
        r=(abs(dx/(.349 if key=='topslot' else .217))**2.69+abs(dy/(.25 if key=='topslot' else .333))**2.69)**(1/2.69)
        a=mix(a,(162,132,98),hill((r-1.074)/.08)*(.87+.17*grain))
        a=mix(a,rgb((11,14,16),.83+.22*grain+.59*hill((r-.933)/.091)),np.clip((1.07-r)*17,0,1))
    if key=='vent':
        louver=(y*4.36)%1.
        a=rgb(c, f*(.34+.97*hill((louver-.36)/.157)+.37*hill((louver-.527)/.178)))
        a*=np.clip(.4+edge*8,.36,1)[:,:,None]
    if key=='gasket':
        a=rgb((23,23,25),f*(.55+.76*hill(dy/.24)))
    if key=='pocket':
        a=mix(rgb((14,14,16),f),rgb((141,115,91),f),np.maximum(abs(dx)>.48,abs(dy)>.42))
    if key in ('zinc','saddle','cam','pin','latch','hinge','plate'):
        a=mix(zinc,(95,59,37),np.maximum(0,noise(69,27)+.51*grain-1.43)*.67)
        def bolt(u,v,rx,ry):
            nonlocal a
            r=np.hypot((x-u)/rx,(y-v)/ry)
            a*=1-.67*hill(r/1.23)[:,:,None]
            a=mix(a,rgb((106,73,45),f+.45*hill((y-v+.56*ry)/(.26*ry))),r<1.)
            a=mix(a,rgb((57,42,31),f),r<.53)
        if key in ('saddle','cam'):
            for u in (.137,.863):bolt(u,.5,.088,.14)
            a*= (.68-.26*hill((abs(dx)-.242)/.027)+.43*hill((dx+.034)/.193)+.13*hill((dx+.11)/.061))[:,:,None]
            a*= (1-.21*hill((abs(dy)-.42)/.061)+.22*hill((dy+.361)/.026))[:,:,None]
        if key=='pin':
            bolt(.5,.5,.208,.203)
            a*= (1-.36*hill((abs(dx)-.429)/.037)+.122*hill((dy+.385)/.064))[:,:,None]
        if key=='latch':
            bolt(.5,.23,.17,.15)
            bolt(.5,.77,.17,.15)
        if key=='hinge':
            a=mix(a,rgb(c,f),abs(dx)>.138)
            for u in (.15,.85):bolt(u,.5,.062,.063)
        if key=='plate':
            a*=.92
            a*=1-.55*hill((edge-.052)/.007)[:,:,None]
            for u in (.076,.924):
                for v in (.075,.925):bolt(u,v,.036,.036)
            for j in range(3,23):
                y0=j*.039+.021
                a*=1-.53*((abs(y-y0)<.003)&(abs(dx)<.411))[:,:,None]
                for i in range(3):
                    u=.12+.263*i
                    a*=1-.62*((abs(y-y0+.019)<.007)&(x>u)&(x<u+pr.uniform(.113,.23))&(grain>-.91))[:,:,None]
    put(key,a)

def make(n):
    global rng,pr,unit,atlas
    unit=n
    rng=np.random.default_rng(46803+int(unit))
    pr=random.Random(6760+int(unit))
    atlas=Image.new('RGB',(N,N))
    for k in RECT:
        if k in ('front','rear','door','fixed','roof'):body(k)
        else:fittings(k)
    D.mkdir(exist_ok=True)
    atlas.save(D/(n+'.jpg'),quality=92,subsampling=0)

if __name__=='__main__':
    for n in sorted(set(x[:3] for x in sys.argv[1:])):
        make(n)
