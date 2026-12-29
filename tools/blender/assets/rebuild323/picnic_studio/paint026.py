"""Bake directional larch grain, weathering and brushed snow into one shared atlas."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART,BOARDS

out=Path.home()/'ssd/tmp/picnic_studio'
out.mkdir(exist_ok=True,parents=True)
def sat(x):return np.clip(x,0,1)
def rgb(c,t):return np.float32(c)+t[...,None]
def mix(a,b,t):return a+(b-a)*sat(t)[...,None]

def paint(tag,w,h):
    rng=np.random.default_rng(221237+sum(ord(c)*(i+7) for i,c in enumerate(tag)))
    y,x=np.mgrid[:h,:w].astype('f')
    u,v=(x-3.5)/(w-8),(y-3.5)/(h-8)
    def n(a,b=None):
        g=rng.standard_normal((max(2,int(h/(b or a))),max(2,int(w/a))),dtype='f')
        return np.asarray(Image.fromarray(g).resize((w,h),Image.Resampling.BICUBIC))
    sand=n(1)
    speck=sand*.63+n(2)*.72
    ice=n(4)*.64+n(7)*.35+speck*.48
    cloud=n(13)*.65+n(32)*.62+n(73)*.44
    coarse=cloud*.48+speck*.55+ice*.49
    edge=np.minimum.reduce([u,v,1-u,1-v])
    relief=n(3)*1.8+n(8)*5+n(23)*10
    slope=np.gradient(relief,axis=0)-np.gradient(relief,axis=1)
    powder=rgb((222,228,243),sand*6+speck*4+np.clip(slope*7,-35,24)+cloud*7)
    if tag=='snow':return powder+np.clip(cloud*13+ice*6+slope*5,-49,14)[...,None]
    zinc=rgb((117,112,105),speck*11+cloud*8+ice*5)
    def stud(c,dx,dy):
        d=np.hypot(dx,dy);light=dy-dx
        c=mix(c,rgb((37,28,22),speck*5),sat((1.28-d)*11))
        c=mix(c,zinc+(-22*light)[...,None],sat((1.127-d)*22))
        c=mix(c,zinc-73,sat((.9-d)*42))
        return mix(c,zinc+(41*light+18*(1-d))[...,None],sat((.755-d)*27))
    if tag=='pin':return stud(zinc-35,(u-.5)/.393,(v-.5)/.393)
    if tag in ('cap','end','dark'):
        dx=u-(.462 if tag=='end' else .61)
        dy=(v-(.261 if tag=='end' else .53))*.604
        r=np.hypot(dx,dy)+ice*.005+cloud*.016
        phi=np.arctan2(dy,dx)
        bark=np.sin(r*230+np.sin(r*29)*1.5+np.sin(phi*3)*2)
        c=rgb((137,98,55) if tag!='dark' else (74,52,39),coarse*15+cloud*7+speck*12+bark*21)
        for a in (-2.51,-1.389,.724,1.4,2.64):
            crack=abs(np.sin(a-phi)*r+coarse*.003)
            cut=sat((.009-crack)*92)*sat((r*np.cos(phi-a)-rng.uniform(.034,.216))*17)
            c*=1-.861*cut[...,None]
        c-=sat((.064-edge)*12)[...,None]*32
        return mix(c,powder,sat((v-.929+coarse*.047+(speck>1.24)*.168)*23)*.80)
    # Grain lines bend around individual knots. The washed, sun-facing strip along
    # each edge has a different response from the damp, checked heartwood.
    curve=v+.025*n(170,36)+.009*n(70,12)+speck*.002
    knots=np.zeros_like(v)
    for j in range(4 if w>1000 else 2):
        dx=(u-rng.uniform(.07,.93))*w/h
        dy=v-rng.uniform(.105,.87)
        r=np.hypot(.63*dx,dy)
        curve+=dy*np.exp(-r*r*21)*.876
        knots+=sat((.091-r)*42)*58+np.exp(-r*r*79)*np.cos(r*179)*25
    a=curve*h*1.14+n(27,3)*.435
    rings=np.sin(a)*8+np.cos(a*2.65)*4
    fibre=n(66,2)*9+n(22,1)*11+n(129,6)*10
    checks=sat((n(118,1)-1.47)*4.5)*44
    d=cloud*8+fibre+speck*8+sand*8+rings-knots-checks
    d-=sat((.041-np.minimum(v,1-v))*38)*24
    polish=sat((n(32,8)+cloud+1.6*sat((.07-np.minimum(v,1-v))*21)-1.44)*.9)
    base={'leg':(80,64,49),'brace':(59,43,31),'bearer':(91,68,47),
          'alt':(96,67,39),'edge':(106,77,42)}.get(tag,(125,85,51))
    wood=rgb(base,d)
    wood=mix(wood,rgb((145,123,99),d*.85),polish*(.41 if tag in ('leg','brace') else .63))
    if tag=='leg':
        wood-=sat((.215-u)*4)[...,None]*15
        return mix(wood,powder,sat((.049-u+.022*ice+.016*cloud+(.056*(speck>1.37)))*52))
    if tag=='bearer':
        return mix(wood,powder,sat((v-.922+cloud*.063+ice*.03)*15)*.84)
    if tag in ('edge','alt'):
        mask=sat((v-.95+.04*cloud+ice*.038+.064*(speck>1.56))*19)
        return mix(wood,powder,mask*.55)
    if not tag.startswith('top'):return wood
    i=int(tag[3:])
    y,drifts=BOARDS[i]
    seat=i>=5
    X=(u-.5)*2.16;Y=(v-.5)*(.146 if seat else .13)
    mask=np.full_like(u,-1)
    # Break the rim into small, partly compressed deposits and directional streaks.
    fine=n(16,2)*.102+n(51,4)*.108+speck*.06
    worn=n(73,1)*.059
    for cx,rx,cy,ry,d in drifts:
        qx=(X-cx)/rx
        qy=(Y-cy)/ry
        dist=np.hypot(qx,qy)
        mask=np.maximum(mask,.955-dist+.22*cloud+.137*ice+fine*.68)
        for j in range(11):
            theta=j*2*np.pi/11
            x=cx+rx*np.sin(theta)*rng.uniform(.77,1.17)
            y=cy+ry*np.cos(theta)*rng.uniform(.68,1.12)
            rx2=rng.uniform(.024,.125)
            ry2=rng.uniform(.004,.025)
            mask=np.maximum(mask,.687-np.hypot((X-x)/rx2,(Y-y)/ry2)*.65+fine+ice*.08)
    mask-=.044
    if seat:
        smear=(.112+.64*(abs(v-.5)-.323)+.083*np.sin(8*u+i)
               +.12*np.cos(16*u+3.4*i)+fine+worn+.098*cloud-.155)
        mask=np.maximum(mask,smear)
    else:
        rim=.029-np.minimum(v,1-v)
        mask=np.maximum(mask,rim+.35*fine+.065*cloud+.041*ice-.091+.054*np.sin(u*21+i))
    for j in range(6 if seat else 3):
        x0=rng.uniform(-1.05,1.06)
        centre=rng.uniform(-.058,.058)
        wipe=.51-np.hypot((X-x0)/rng.uniform(.102,.46),(Y-centre)/rng.uniform(.004,.018))
        mask=np.maximum(mask,wipe+fine+worn)
    # Local damp zone follows the edge of the snow and both drainage arrises.
    moisture=sat((mask+.12)*7)+sat((.13-np.minimum(v,1-v))*8)*.58
    wood-=(moisture*24)[...,None]
    for sign in (-1,1):
        wood=stud(wood,(X-sign*.78)/.009,Y/.009)
    cover=sat(mask*10)
    residual=sat((mask+.073)*13)*sat((speck-1.08)*3)
    return mix(wood,powder,np.maximum(cover,residual))

atlas=Image.new('RGB',(SIZE,SIZE))
for tag,(x,y,w,h) in CHART.items():
    atlas.paste(Image.fromarray(paint(tag,w,h).clip(0,255).astype('uint8')),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(out/'picnic026.jpg',quality=94,optimize=True,subsampling=0)
