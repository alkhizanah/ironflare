"""Paint worn ash running surfaces, oxide, rivets, harness leather and snow."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART

out=Path.home()/'ssd/tmp/skis_studio'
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
    powder=rgb((213,220,238),sand*6+speck*4+np.clip(slope*7,-35,24)+cloud*7)
    if tag=='snow':return powder+np.clip(cloud*13+ice*6+slope*5,-49,14)[...,None]
    zinc=rgb((117,112,105),speck*11+cloud*8+ice*5)
    def stud(c,dx,dy):
        d=np.hypot(dx,dy);light=dy-dx
        c=mix(c,rgb((37,28,22),speck*5),sat((1.28-d)*11))
        c=mix(c,zinc+(-22*light)[...,None],sat((1.127-d)*22))
        c=mix(c,zinc-73,sat((.9-d)*42))
        return mix(c,zinc+(41*light+18*(1-d))[...,None],sat((.755-d)*27))
    if tag.startswith('ash') or tag=='edge':
        i=int(tag[-1]) if tag!='edge' else 0
        back=i>=6
        pair=(i-6 if back else i//2)
        base=[(142,97,42),(201,123,36),(187,118,41)][pair]
        if tag=='edge':base=(104,62,34)
        # Long, wandering growth rings and intermittent checks along the grain.
        g=x+2.2*n(58,105)+.7*n(30,44)+.1*speck
        knots=0
        for _ in range(4):
            dx=x-rng.uniform(5,w-5)
            dy=(y-rng.uniform(18,h-18))*.22
            r=np.hypot(dx,dy)
            g+=dx*np.exp(-r*r/120)*1.3
            knots+=sat((5-r)*.81)*46+np.cos(r*2.2)*np.exp(-r*r/95)*22
        rings=np.sin(g*1.18)*9+np.sin(g*2.31)*6+np.sin(g*.44)*8
        fibre=n(2,130)*10+n(1,22)*13+n(5,90)*8+n(2,9)*7
        d=fibre+rings+speck*9+sand*6+cloud*5-knots-sat((n(1,48)-1.35)*4)*47
        d+=20*np.sin((v-.41)*4.5)-46*sat((v-.94)*17)
        side=np.minimum(u,1-u)
        d-=sat((.078-side+.012*ice)*58)*77
        d+=sat((.014-abs(side-.076))*100)*40
        d-=30*sat((.064-v)*22)
        c=rgb(base,d)
        if tag!='edge':
            c-=sat((v-.56)*10)[...,None]*np.float32([(19,29,26),(-5,5,19),(0,6,16)][pair])
            c+=sat((v-.84)*18)[...,None]*np.float32([16,9,4])
        if back:
            c-=sat((.028-abs(u-.5))*100)[...,None]*94
            c+=sat((.009-abs(u-.535))*100)[...,None]*49
        elif tag!='edge':
            z=v*1.679
            # A planted steel rail and recessed fasteners sit under the harness.
            foot=sat((.228-abs(u-.5))*41)*sat((.164-abs(z-.724))*222)
            c=mix(c,zinc-47+((u-.5)*95)[...,None],foot)
            c-=sat((.17-abs(z-.775))*13)[...,None]*22
            for f in (.662,.793):c=stud(c,(u-.5)/.052,(z-f)/.006)
        scuff=(.43*cloud+.45*n(9)+.51*speck+.36*sand+
            .77*sat((.13-side)*10)+.48*sat((.1-abs(v-.816))*20)+
            .94*sat((.067-abs(v-.542))*23)+1.55*sat((v-.985)*112))
        return mix(c,powder,sat((scuff-(2.92 if back else 2.13))*3))
    if tag in ('heel','toe','mount'):
        c=rgb((73,57,46),speck*9+cloud*8+ice*5+(u-.5)*32+sat((.036-edge)*50)*62)
        for a,b in ([(.25,.49),(.75,.49)] if tag=='heel' else [(.5,.83),(.5,.42)]):
            c=stud(c,(u-a)/.103,(v-b)/(.146 if tag=='heel' else .038))
        return mix(c,powder,sat((v-.94+coarse*.087)*21))
    if tag in ('shaft','cap','ring','buckle'):
        c=zinc+{'shaft':9,'cap':26,'ring':-62,'buckle':46}[tag]+(n(3,22)*10)[...,None]
        return mix(c,rgb((88,52,32),coarse*20),sat((coarse-1)*4))
    if tag in ('wrist','grip'):return rgb((54,38,29) if tag=='wrist' else (54,46,40),coarse*9+speck*8+sat((.04-edge)*45)*33)
    if tag=='belt':
        c=rgb((78,46,28),coarse*10+speck*9+8*cloud+sat((.06-edge)*25)*43)
        c+=sat((.021-abs(edge-.112))*80)[...,None]*sat(np.sin(u*108)*3)[...,None]*65
        for a in (.147,.853):c=stud(c,(u-a)/.024,(v-.5)/.075)
        mask=sat((.018-abs(abs(u-.221)-.042))*100)*sat((.403-abs(v-.5))*35)
        mask+=sat((.056-abs(abs(v-.5)-.35))*43)*sat((.05-abs(u-.221))*141)
        c=mix(c,zinc+43,mask)
        return mix(c,powder,sat((v-.968+ice*.036)*20))
    raise KeyError(tag)
atlas=Image.new('RGB',(SIZE,SIZE),(78,65,53))
for tag,(x,y,w,h) in CHART.items():
    pixels=np.clip(paint(tag,w,h),0,255).astype('uint8')
    atlas.paste(Image.fromarray(pixels[::-1]),(x,SIZE-y-h))
atlas.save(out/'skis034.jpg',quality=94,subsampling=0)
