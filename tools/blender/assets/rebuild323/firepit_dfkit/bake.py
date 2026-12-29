"""Physical charts for fieldstone, split pine, ash, snow and the captured moving fire."""
from math import pi
import numpy as np
from PIL import Image

N=1536
TILES={i:(384*(i%4),288*(i//4),384,288) for i in range(12)}
TILES.update({'ash':(0,864,672,672),'char':(672,864,288,224),
              'end':(960,864,224,224),'snow':(1184,864,160,224),'ember':(1344,864,192,224)})
for i in range(4):TILES['bark'+str(i)]=(672+432*(i%2),1088+224*(i//2),432,224)

def uv(chart,s,t):
    x,y,w,h=TILES[chart]
    return ((x+5+(w-10)*s)/N,1-(y+5+(h-10)*(1-t))/N)

def clip(x):return np.clip(x,0,1)
def stripe(t,w):return np.exp(-(t/w)**2)
def shade(col,g):return np.array(col,dtype='f')+g[:,:,None]
def mix(a,b,t):return a+(np.asarray(b,dtype='f')-a)*clip(t)[:,:,None]

def bake(key,index,w,h):
    rng=np.random.default_rng(7076+index*137)
    y,x=np.indices((h,w),dtype='f')
    u=(x-5)/(w-10);v=1-(y-5)/(h-10)
    x=u-.5;y=v-.5
    radius=np.hypot(x,y)*2
    grain=rng.normal(size=x.shape).astype('f')
    def noise(a,b=None):
        b=b or max(3,round(h*a/w))
        return np.asarray(Image.fromarray(rng.normal(size=(b,a)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
    cloud=noise(6);patch=noise(15);mid=noise(41);rough=noise(109);dust=noise(205)
    fine=grain*8+rough*6+dust*5
    if isinstance(key,int):
        # Brown orthoclase, dark mica, milky quartz, occasional pyrite staining.
        tones=[(105,94,83),(102,89,76),(114,88,68),(97,89,83),(97,85,73),(78,70,64),
               (109,89,75),(91,77,67),(112,101,91),(101,92,86),(121,108,95),(98,83,71)]
        d=patch*6+mid*6+cloud*6+fine*1.18
        crystals=.45*mid+.74*rough+.54*dust+.68*grain
        d+=clip((crystals-1.07)*1.67)*46-clip((-crystals-1.04)*1.4)*31
        g=shade(np.array(tones[key])*[.86,.90,.96],d*.95)
        g=mix(g,[142,97,50],clip(cloud*.76+patch*.71+.40*dust+.36*grain-1.23)*.65)
        broken=cloud*.021+patch*.009+mid*.005+rough*.002
        # Joint direction follows the oblique cut of the front-left slab.
        for k in range(3):
            bias=rng.uniform(-.34,.34)
            a=.47+key*.61+k*1.8
            f=x*np.cos(a)+y*np.sin(a)+broken+bias
            gain=clip(.69+noise(9)*.41+.3*mid)
            g-=((30*stripe(f,.005)+15*stripe(f,.016)-19*stripe(f-.011,.006))*gain)[:,:,None]
        if key==0:
            fault=x-.65*(y-.29)+.003+broken*.44
            g=mix(g,shade([151,135,119],fine*.85+10*patch+5*mid),clip((.024-abs(fault))*155+.12*rough))
            g-=18*stripe(fault+.052,.008)[:,:,None]
        # Melt pits, soot and a damp inner edge. Only a few shoulders retain rime.
        g*= (.51+.49*clip((v+.018*patch-.105)*2.75))[:,:,None]
        g*= (1-.24*clip((abs(x)-.392)*10)-.22*clip((v-.80)*7))[:,:,None]
        if key in (0,4,8,10):
            ice=1.35*stripe(x+(.15 if key!=4 else -.09),.164)*stripe(y-.157,.062)
            g=mix(g,shade([169,172,181],fine*.65+4*patch),clip((ice+.10*cloud+.13*mid+.071*grain-.58)*5))
        return g
    if key=='snow':
        return shade([161,162,171],fine*.68+4*mid+7*cloud)
    if key=='end':
        a=np.arctan2(y,x)
        rho=np.hypot(x+.052,y-.025)*2+.025*patch+.016*mid+.031*np.sin(a*4)*radius
        g=shade([115,84,56],7*cloud+7*patch+fine*.60+10*np.cos(83*rho)-27*stripe(np.sin(53*rho),.29))
        g=mix(g,[40,24,15],clip((rho-.777+.027*mid)*10))
        for angle in (-1.47,.35,2.98):
            split=np.sin(a-angle)*radius+.01*mid
            g=mix(g,[28,19,14],stripe(split,.014)*clip((rho-.27)*4)*(np.cos(a-angle)>0))
        return g
    if key.startswith('bark'):
        # Split face, deep bark furrows, blocks of checked charcoal in the hot zone.
        fiber=noise(4,117)*9+noise(11,220)*8+fine*.52
        phase=v+.012*noise(7,13)+.005*mid
        cortex=fiber+8*noise(5,34)-36*stripe(np.sin(phase*73),.24)
        g=shade([106,80,57],cortex)
        cut=clip((.115-abs(v-.266)+.013*patch)*45)
        g=mix(g,shade([111,87,69],fiber+8*cloud-24*stripe(np.sin(phase*100),.18)),cut)
        cross=(u*9+noise(7,4)*.254+mid*.041+.5)%1-.5
        along=(phase*8+.5)%1-.5
        split=np.minimum(abs(cross)*.96,abs(along))
        cinder=shade([63,57,54],fine*.56+7*mid+10*noise(13,10)-37*stripe(split,.075)+13*stripe(split-.113,.049))
        burn=clip((u-.190+.14*noise(4,6)+.041*rough)*5)*clip((1.17-u)*6)
        burn*=1-.48*cut*(1-u)
        g=mix(g,cinder,burn)
        fire=clip((u-.26+cloud*.17)*3)*stripe(split,.021)*clip(noise(10,7)*1.11+.11)
        g=mix(g,[247,87,13],fire)
        g[:,:,0]+=34*clip(u*1.5-.43)*(.42+stripe(split,.1))
        return g
    if key=='char':
        gap=np.minimum(abs((x*4+.063*mid+.5)%1-.5),abs((y*5+.051*mid+.5)%1-.5))
        g=shade([50,43,42],fine*.63+8*patch+6*cloud-16*stripe(gap,.06))
        return mix(g,[238,72,9],stripe(gap,.021)*clip(cloud-.40)*clip(1.3-v*1.9))
    if key=='ember':
        g=shade([50,42,37],fine*.83+cloud*9)
        crack=v-.27-.14*np.sin(6.2*u)-.045*patch-.014*mid
        return mix(g,[220,66,9],stripe(crack,.029)*clip(2.1*cloud+1.15)*clip(5*u)*clip(5*(1-u)))
    # Powdery ash over clinker, brightest seams running inwards under the crossing.
    d=7*cloud+5*patch+6*mid+6*rough+fine*.92
    shards=clip((noise(143)+rough*.32+grain*.45-.56)*2.4)
    g=shade([65,60,58],d)
    g=mix(g,shade([32,28,27],fine*.4),shards*.89)
    g*= (1-.47*clip((radius-.78)*5))[:,:,None]
    glow=np.zeros_like(u)
    for angle in (.23,2.1,4.2):
        k=(x*np.cos(angle)+y*np.sin(angle))*11+.215*patch+.065*mid+.03*rough
        glow+=stripe((k+.5)%1-.5,.033)*clip(noise(15)+.19)
    hot=clip((.52-radius)*3.18)
    g=mix(g,[218,76,10],glow*hot*.47)
    g[:,:,0]+=14*hot
    return g

def hearth(path):
    sheet=Image.new('RGB',(N,N))
    for idx,(name,(x,y,w,h)) in enumerate(TILES.items()):
        pic=bake(name,idx,w,h)
        sheet.paste(Image.fromarray(np.clip(pic,6,250).astype('uint8')),(x,y))
    sheet.save(path,quality=86,subsampling=1,optimize=True)

def flame_chart(path,faces):
    """Sample each captured face without changing its corners, winding or order.
    Alpha varies continuously around each tongue and falls off toward its tip.
    """
    tex=np.zeros((576,640,4),dtype='uint8')
    uv=[]
    y,x=np.indices((64,64),dtype='f')
    u=(x-4)/55;v=(y-4)/55
    bary=np.stack((1-u-v,u,v),axis=-1)
    for i,f in enumerate(faces):
        j=i%30
        tongue=i//30
        origin=(.18,.18,.16)[tongue]
        height=(.88,.60,.44)[tongue]
        z=np.array([(p[2]-origin)/height for p,c in f],dtype='f')
        t=clip(bary@z)
        if j<24:
            a=(j%12)//2
            angles=[a,a+1,a+1] if j%2==0 else [a,a+1,a]
        else:
            a=j-24
            angles=[a,a+1,a+.5]
        theta=(bary@np.array(angles,dtype='f'))*(pi/3)
        # Vary fluting continuously even across the six triangles sharing
        # the tip. A circular basis makes both sides of the seam agree.
        if j>=24:
            theta=(a+u/np.maximum(1-v,.001))*(pi/3)
        bend=.84*np.sin(t*12+tongue*2.4)+.26*np.sin(26*t+tongue)
        swirl=theta+bend+.17*np.sin(theta*2+17*t)
        # Above the logs rotate a single wide fold around each tongue.
        # Keeping opposite sides unequal avoids two glowing cone outlines.
        shoulder=clip((t-.25)*4)
        roll=theta+1.38+1.19*np.sin(t*19+1.4*tongue-.84)+.15*np.sin(t*29+tongue)
        ribbon=2*np.sin(roll*.5)
        curl=2*np.sin((roll-1.06+.34*np.sin(23*t))*.5)
        vein=np.sin(swirl+.74*t)
        # Two thin folds near the crossing broaden into a luminous upper
        # ribbon. Feather the foot where the three volumes penetrate.
        tail=clip((t-.28)*3.4)
        licks=stripe(np.sin(swirl*2.5+6*t+.6*tongue),.19)
        root=clip((t-.099)*6)
        core=stripe(vein,.17+.052*np.sin(9*t+1.3*tongue)+.21*tail)
        veil=stripe(vein-.14,.30+.18*tail)
        wick=stripe(np.sin(swirl*1.5-t*3),.096)
        core=(1-shoulder)*core+shoulder*stripe(ribbon,.56)
        veil=(1-shoulder)*veil+shoulder*stripe(ribbon,.95)
        wick=(1-shoulder)*wick+shoulder*stripe(curl,.19)
        hot=clip(.92*core+.25*wick+.31*veil)
        thin=clip(t*12)*clip((.985-t)*5)
        drape=(.41+.16*tail)*core+.19*veil+.19*wick+.39*licks*clip(1.5-t*2)
        opacity=clip((.005+.009*tail+.12*veil+1.47*drape)*thin*(.60+.40*root))
        original=bary@np.array([c for p,c in f],dtype='f')
        rgb=mix(original,[255,49,3],np.full_like(t,.90))
        rgb=mix(rgb,[255,138,19],clip(.89*hot+.12*clip((.65-t)*2)))
        rgb=mix(rgb,[255,212,66],(.34*wick+.47*core**4)*core)
        rgba=np.concatenate((rgb,(opacity*255)[:,:,None]),axis=-1)
        tile=np.clip(rgba,0,255).astype('uint8')
        dx,dy=i%10*64,i//10*64
        corners=((4,4),(59,4),(4,59))
        for (px,py),(_,color) in zip(corners,f):
            tile[py,px,:3]=color
        tex[dy:dy+64,dx:dx+64]=tile
        uv.append([((dx+.5+a)/640,1-(dy+.5+b)/576) for a,b in corners])
    Image.fromarray(tex).save(path,compress_level=8)
    return uv
