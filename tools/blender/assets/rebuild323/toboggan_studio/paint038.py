"""Hand-mapped grain, exposed end rings, hardware, laid hemp and residual powder."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART

out=Path.home()/'ssd/tmp/toboggan_studio'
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
    if tag=='iron':return zinc+10+(n(85,2)*12)[...,None]
    if tag in ('hemp','wrap'):
        # Three-strand S lay with lighter glints on the crest of each twist.
        f=(u*61 if tag=='hemp' else u*6)-v*.77+speck*.018
        tint=24*np.cos(f*2*np.pi)+12*np.sin(f*4*np.pi)+np.sin(f*8*np.pi)*6
        return rgb((155,110,65),coarse*9+speck*11+tint-58*sat((.066-edge)*15)-25*sat((.14-np.minimum(u,1-u))*12))
    if tag in ('end','butt'):
        dx=u-rng.uniform(.2,.83);dy=.52*(v+.46)
        r=np.hypot(dx,dy)+ice*.005+cloud*.009
        bark=np.sin(r*148+np.sin(r*17)+np.sin(np.arctan2(dx,dy)*5))
        tint=bark*24+speck*13+coarse*9-36*sat((.071-edge)*21)+26*sat((.026-abs(edge-.055))*34)
        return rgb((116,62,24) if tag=='end' else (84,44,23),tint)
    # The dominant long fibres continue around the bend. Offset ring lines at
    # pin knots, vary the earlywood band width, then add abrasion and checks.
    g=y+2.9*n(147,46)+.76*n(54,24)+ice*.2
    knots=0
    for j in range(2 if w>580 else 1):
        dx=(x-rng.uniform(20,w-20))*.27
        dy=y-rng.uniform(5,h-5)
        r=np.hypot(dx,dy)
        g+=dy*np.exp(-r*r/144)*1.36
        knots+=sat((4.7-r)*1.3)*52+np.exp(-r*r/89)*np.cos(r*1.7)*28
    rings=np.sin(g*1.11)*8+np.sin(g*2.3)*5+np.sin(g*.399)*6
    fibres=n(48,1)*11+n(20,2)*7+n(91,6)*9
    edgewear=sat((.052-edge+.018*coarse)*39)
    wear=sat((n(23,1)+n(7,2)*.59+speck*.57+edgewear*.7-2.13)*4)
    tint=rings+fibres+cloud*6+speck*11+sand*6-knots-53*sat((n(52,1)-1.7)*4)
    tint+=40*edgewear+47*wear-23*sat((.12-edge)*13)
    if tag.startswith('ash'):
        i=int(tag[-1])
        base=(162+4*(i%3),79+(i%4)*3,11+i)
        for z in (.09,.808):
            tint-=57*sat((.068-abs(u-z))*26)
    else:
        base={'runner':(75,40,18),'cheek':(71,44,24),'rail':(75,41,20),
              'railTop':(75,42,19),'batten':(123,66,35),'bar':(116,68,26),
              'post':(89,41,12),'side':(120,61,28)}[tag]
    if tag in ('cheek','runner'):
        tint+=19*sat((u-.66)*3.5)
        tint-=28*sat((.49-u)*3.6)
    if tag=='post':tint-=47*sat((.16-np.minimum(u,1-u))*8)
    if tag=='runner':tint=tint*.71+11*np.sin(v*34)-13*sat((u-.88)*12)
    c=rgb(base,tint)
    if tag in ('cheek','runner'):
        c+=np.float32((17,8,-2))*sat((u-.706)*5)[...,None]
    if tag=='cheek':
        c=mix(c,zinc-65,sat((.139-v)*57)*sat((.771-u)*36))
        c=mix(c,zinc+26,sat((.096-v)*71)*sat((.771-u)*36))
    if tag=='batten':
        for a in (-.201,-.146,-.073,0,.073,.146,.201):
            c=stud(c,(u-.5-a/.448)/.012,(v-.5)/.137)
    if tag=='rail':
        for a in (.15,.861):
            c=stud(c,(u-a)/.0068,(v-.48)/.146)
    if tag in ('railTop','ash0','ash4','batten'):
        where={'railTop':[(.026,.44,.027,.36),(.376,.76,.047,.17),(.727,.15,.024,.17)],
            'ash0':[(.023,.89,.02,.18)],'ash4':[(.733,.96,.035,.17)],
            'batten':[(.961,.68,.016,.22)]}[tag]
        for a,b,r,s in where:
            dist=np.hypot((u-a)/r,(v-b)/s)
            c=mix(c,powder,sat((.98-dist+coarse*.34+speck*.22)*8))
    return c
atlas=Image.new('RGB',(SIZE,SIZE),(88,52,26))
for tag,(x,y,w,h) in CHART.items():
    pixels=np.clip(paint(tag,w,h),0,255).astype('uint8')
    atlas.paste(Image.fromarray(pixels[::-1]),(x,SIZE-y-h))
atlas.save(out/'toboggan038.jpg',quality=93,subsampling=0)
