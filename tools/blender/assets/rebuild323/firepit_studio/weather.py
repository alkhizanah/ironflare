"""Offline paintings in surface space. Coherent mineral veins, melted lips,
heat-checked bark, ash flakes, the smoldering bed and the captured fire palette.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

from layout import RECTS, COURSE, FROST
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

rng=np.random.default_rng(281160)
sat=lambda t:np.clip(t,0,1)
def mix(a,b,w):
    return a+(b-a)*w[...,None]

def cut(t,f):
    return np.exp(-np.abs(t)*f)

def grain(r,g,b):
    return np.stack((r,g,b),axis=-1)

def tile(i,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    x=(x+.5)/w
    y=(y+.5)/h
    def noise(s,t=None):
        rows=max(2,round(h/(t or s)))
        cols=max(2,round(w/s))
        a=rng.standard_normal((rows,cols),dtype=np.float32)
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    fines=noise(1)
    grit=noise(2.1)
    coarse=noise(5)
    fleck=noise(11)
    cast=noise(26)
    wash=noise(67)
    n=.55*cast+.31*fleck+.23*coarse+.105*grit+.046*fines
    if i<12:
        # Weathered gneiss, rusty pockets and porphyritic granite.
        tint=COURSE[i][-1]
        layer=np.cos(65*y+(.5-i%2)*76*x+n*5+wash*8)
        value=94+5*wash+8*cast+8*fleck+10*coarse+15*grit+24*fines+3*layer
        mica=.49*coarse+.43*grit+.37*fines
        value+=sat((-mica-.58)*3)*-31+sat((mica-.69)*4)*41
        oxide=sat((.72*noise(14)+.47*cast+.31*coarse+.19*fines+tint*.55-.31)*1.4)
        lichen=sat((.65*noise(10)+.54*noise(6)+.38*grit+.33*fines+.32*wash-1.41)*4)
        # Opposing dislocations. Break a fault where it meets a harder inclusion.
        for count,lean in ((3.42,-2.6),(6.5,1.7),(1.92,1.33)):
            edge=(count*x+lean*y+i*.745+count*.39+.134*n+.5)%1-.5
            gate=sat(.45+noise(40)*.62+fleck*.31)
            value+=gate*(-90*cut(edge,51)+45*cut(edge-.029,33)-12*cut(edge,7))
        value+=13*oxide+5*tint
        rgb=grain(value+7+20*oxide+7*tint,value-.6*oxide,value-6-20*oxide-7*tint)
        rgb=mix(rgb,grain(144+16*fines,137+16*fines,76+12*fines),lichen*.68)
        # A single broad milky quartz seam on the large stone left of the entrance.
        if i in (9,5,1,11):
            j=0 if i==9 else 1
            d=x-(.584 if i==9 else .535)+(.18 if i==9 else -.29)*(y-.07)+.006*n+.0019*fines
            f=sat(.5+((.019 if i==9 else .004)-abs(d))*357)
            rgb*=1-.25*cut(np.abs(d)-.017,123)[...,None]
            rgb=mix(rgb,grain(186+value*.24,163+value*.25,136+value*.29),f*(.88-.36*j))
        # Smoke at the interior, wet faces exposed by thaw and splash at the foot.
        inner=sat((abs(x-.5)-.235+.027*cast+.035*fleck)*7)*sat((1-y)*3)
        damp=sat(.76-y*3.6+n*.12)
        rgb*=(1-.47*inner-.43*damp)[...,None]
        rgb*= (.913 if i==9 else (.66 if i in (2,10) else .73))
        rgb+=inner[...,None]*[5,-2,-3]
        if i in FROST:
            a,b,c,d=FROST[i]
            border=1-np.hypot((x-a)/c,(y-b)/d)+.22*n+.091*fines+.076*grit
            rgb*=(1-.28*cut(border+.2,1.9))[...,None]
            powder=195+7*fleck+13*grit+15*fines
            rgb=mix(rgb,grain(powder-8,powder-2,powder+8),sat((border+.19)*5))
        # Broken wet slush just above the snow banks on adjacent outward toes.
        for joint in (1,3,4,6,8,9,11):
            if joint not in (i,(i+1)%12):
                continue
            mid=.344 if joint==i else .657
            frost=sat((1-np.hypot((x-mid)/.075,y/.142)+.25*n+.12*grit+.11*fines)*2)
            rgb=mix(rgb,grain(170+16*fines,173+16*fines,183+15*fines),frost)
        fade=sat((y-.951)*21)
        return mix(rgb,rgb[-5:].mean(axis=(0,1)),fade)
    if i in (12,13,14):
        # The near/outside end of the log is at x=0. Inner cambium is peeled
        # toward the sunny side. Longitudinal grain flexes around compact knots.
        u=x
        v=y+.015*noise(122,30)+.0035*noise(37,11)
        for a,b in ((.21+i*.017,.31),(.08,.71),(.46,.83)):
            ring=np.hypot((u-a)*.77,(v-b)*1.56)
            v+=(v-b)*1.37*cut(ring,32)
        fiber=noise(40,1.53)+.34*noise(76,5)
        ridge=np.sin(159*v+1.3*noise(95,16))
        timber=127+34*fiber+13*noise(77,11)+10*ridge+11*grit+10*fines
        split=cut((v*22+.5)%1-.5,10)*sat(.44+noise(71,14)*.78)
        timber-=84*split
        heart=grain(timber+32,timber-7,timber-39)
        bark=grain(timber*.79+8,timber*.67-2,timber*.55-9)
        chip=sat((.112-abs(y-.48-.064*wash-.044*cast)+.022*fiber)*22)
        wood=mix(bark,heart,chip)*.80
        # Burnt bark breaks into little rectangular plaques. Glow comes through
        # the checks along the underside, where the timber rests on the coals.
        vv=v*11+.094*noise(26,27)+.02*grit
        kk=np.floor(vv)
        uu=u*13+.43*kk+.102*noise(16,26)+.033*grit
        dist=np.minimum(abs((vv+.5)%1-.5),abs((uu+.5)%1-.5))
        char=74+13*cast+7*fleck+8*fiber+10*grit+7*fines-48*cut(dist,11)+18*cut(dist-.09,29)
        ash=grain(char+6,char,char-1)
        hot=sat(.4+cast+fleck*.39)*sat((u-.28)*2.31)*cut(dist,24)
        ash=mix(ash,np.array([255,91,17]),hot)
        front=.175+.34*chip+.056*wash+.031*fleck+.018*fiber+.134*np.cos(6.28*(y-.48))
        burned=sat((u-front+.046)*11)
        rgb=mix(wood,ash,burned)
        return rgb+sat((u-.41)*1.69)[...,None]*[21,7,3]
    if i==15:
        # Broad trampled ash bed, with lighter carbonized chips on the periphery.
        r=np.hypot(x-.5,y-.5)
        fire=sat((.25-r+.018*n)*6.7)
        gray=88+15*wash+21*cast+15*coarse+16*grit+12*fines
        gray+=47*sat((grit*.66+coarse*.55+fleck*.32-.96)*3)
        gray*=.48+.52*sat((.49-r)*10)
        gray*=1-.58*fire
        rgb=grain(gray+6,gray+1,gray-1)
        ember=cut(noise(13)+.29*coarse+.09*grit,4.8)*fire
        return rgb+fire[...,None]*[81,9,-8]+ember[...,None]*[201,80,10]
    if i==16 or i==20:
        q=(47 if i==16 else 57)+10*cast+6*fleck+8*coarse+11*grit+10*fines
        clink=cut(noise(33)+.2*coarse+.057*fines,9)
        q-=clink*32
        rgb=grain(q+5,q,q+2)*(.67+.41*sat(y*2.6))[...,None]
        if i==20:
            rgb+=sat(.69-y+.32*cast+.22*grit)[...,None]*[118,27,1]
            rgb+=clink[...,None]*[119,46,17]
        return rgb
    if i in (17,18):
        a,b=x-.49,y-.46
        r=np.hypot(a,b*1.035)+.007*cast+.002*grit
        th=np.arctan2(b,a)
        rings=(r*14+.09*np.sin(6*th)+.04*noise(6))%1
        value=134-51*cut(rings-.78,17)+12*grit+8*fines+9*cast
        for angle in (.8,-2.3,-1.16,2.4):
            value-=95*cut(th-angle+.026*cast,47)*sat((r-.156)*7)
        value-=54*sat((r-.37+.015*coarse)*17)
        return grain(value+14,value-17,value-44)*(.37 if i==18 else 1)
    z=203+8*cast+8*fleck+14*grit+16*fines+9*y
    return grain(z-9,z-3,z+11)

work=Path(sys.argv[1])
atlas=Image.new('RGB',(2048,1024))
for i,(x,y,w,h) in enumerate(RECTS):
    rgb=np.clip(tile(i,w-12,h-12)[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(rgb,((6,6),(6,6),(0,0)),mode='edge')),(x,y))
atlas.save(work/'winter.jpg',quality=94,subsampling=1)

# Flame colors are barycentrically interpolated from the captured original.
# Shared coordinates drive the wisps so the flame stays continuous across faces.
fire=Image.new('RGB',(640,576))
y,x=np.mgrid[:64,:64].astype(np.float32)
b,c=sat((x-9)/45),sat((y-9)/45)
weights=np.stack([sat(1-b-c),b,c],axis=-1)
weights/=weights.sum(axis=2,keepdims=True)
for i,face in enumerate(flame()):
    pts,colors=zip(*face)
    p=weights@np.array(pts)
    orange=weights@np.array(colors)
    u,v,t=np.moveaxis(p,-1,0)
    k=np.sin(49*u+38*v+1.5*np.sin(8*t+12*v)+2.4*t)+.35*np.sin(86*u-22*v-13*t)
    strand=np.exp(-abs(k)*2.48)
    # Leave each captured corner texel exact for mesh verification.
    orange+=strand[...,None]*[21,54,19]*sat((1-weights.max(axis=2))*7)[...,None]
    fire.paste(Image.fromarray(np.clip(np.rint(orange),0,255).astype(np.uint8)),((i%10)*64,(i//10)*64))
fire.save(work/'fire.png')
