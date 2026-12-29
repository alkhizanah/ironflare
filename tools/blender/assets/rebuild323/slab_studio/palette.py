"""Paint an unfolded, shared weathering atlas for all three rock meshes."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from layout import W,H,TILES,D,bands

rng=np.random.default_rng(320035)
sheet=Image.new('RGB',(W,H))

def sat(x):
    return np.clip(x,0,1)

def tile(i,width,height):
    # S,V are azimuth and distance over a stone. Folds in the top of the
    # cylindrical projection shrink with the radius to avoid radial streaks.
    w,h=width-10,height-10
    v,s=np.mgrid[:h,:w].astype(np.float32)
    v=(v+.5)/h
    s=(s+.5)/w
    def noise(nx,ny=None):
        # Wrap the azimuth. Generate coherent octave fields before adding chips.
        nx=max(2,round(nx))
        ny=max(2,round(ny if ny is not None else nx*h/w))
        a=rng.standard_normal((ny,nx+4),dtype=np.float32)
        a[:,0:2]=a[:,nx:nx+2]
        a[:,nx+2:]=a[:,2:4]
        im=Image.fromarray(a)
        return np.asarray(im.resize((w,h),Image.Resampling.BICUBIC,box=(2,0,nx+2,ny)))
    grain=rng.standard_normal((h,w),dtype=np.float32)
    cloud=noise(w/104)
    frost=noise(w/32)*.52+noise(w/13)*.31+.19*noise(w/4)+grain*.102
    # Wind-chopped snow, with dirty blue grain in the troughs and cold light on top.
    powder=240+8.1*cloud+24*frost+12*grain+4*noise(w/40,h/4)
    powder=np.clip(powder,148,251)[:,:,None]+[-10,-2,15]
    if i==6:
        return powder
    medium=noise(w/24)
    grit=noise(w/5)
    fleck=noise(w/2.31)
    mica=noise(w/12)*.6+fleck*.26+grain*.25
    warp=noise(w/58)*.7+medium*.33+grit*.103+fleck*.047
    # Granite cleavage. Intersect inclined feldspar seams with darker cross-joints.
    ridges=1.25*noise(w/23,h/57)+grit*.44+grain*.179
    plane=.6*cloud+.3*warp+.17*ridges+.13*grit
    value=107+8*cloud+8*medium+13*grit+18*fleck+22*grain+9*mica
    value+=27*sat((mica-.45)*2)-28*sat((-mica-.73)*2)
    relief=.43*medium+.24*grit+.11*grain+.28*cloud+.18*ridges
    for j,(cycles,grade,power) in enumerate(((4,3.7,.98),(2,-7.8,.91),(6,1.5,.53),(7,-2.7,.38))):
        u=cycles*s+grade*v*(h/w)+(.12 if j==0 else .06)*warp+.025*grit+i*1.737+j*2.15
        dist=(u+.5)%1-.5
        # Break lines into local fault segments, taper them into the grain.
        gate=sat((.47+noise(7,7)*.59+medium*.29)*2)
        crack=np.exp(-abs(dist)*42)*gate
        ridge=np.exp(-abs(dist-.045)*24)*gate
        value+=power*(-84*crack+34*ridge-18*gate*np.exp(-abs(dist)*7))
        relief+=power*(.55*ridge-.8*crack)
    # Narrow veins cut through warm inclusions and pockets of shadow.
    vein=np.exp(-np.abs(plane+.65)*19)*sat((medium+.5)*.9)
    quartz=sat((ridges+.5*fleck+.8*noise(w/9)-1.7)*1.5)
    oxide=sat((.8*noise(w/42)+mica+grit*.16-.78)*1.1)
    value+=35*vein+45*quartz+12*oxide
    gy,gx=np.gradient(relief)
    value+=np.clip((gy-gx)*31,-22,22)
    tint=3.7*plane+4*oxide-2.5*quartz
    rgb=np.stack([value+5+tint+13*oxide,value+1+3*oxide,value-4-.6*tint-9*oxide],axis=-1)
    # Angular spalls, cold water staining at the bed, and rust in exposed joints.
    rgb*=np.clip(.73+.33*sat(v*2.51)+.021*cloud,.56,1.11)[:,:,None]
    # Spot growths collect in damp pockets, including the prominent right-hand foot.
    yellow=sat((noise(w/13)+fleck*.47+grain*.24+medium*.52-1.96)*2)
    pale=sat((.7*warp+.4*grit+.33*grain+.32*medium+.2*fleck-(.77 if i==3 else 1.38))*2.78)
    rust=np.array([183,122,44])+grain[...,None]*20
    crust=np.array([142,151,112])+grain[...,None]*25+grit[...,None]*12
    rgb=rgb*(1-pale[...,None]*.76)+crust*pale[...,None]*.76
    rgb=rgb*(1-yellow[...,None]*.73)+rust*yellow[...,None]*.73
    if i==0:
        # One continuous incised diagonal joint. The two runoff bands cross
        # the recess at full depth before fading into darker, saturated foot stone.
        def ring(k):return np.interp(s[:1],D,bands(k)).astype('f')
        seam=v-ring(3)+.009*warp+.008*grit+.004*grain
        rgb*=1-(.53*np.exp(-abs(seam)*26))[...,None]
        rgb+=19*np.exp(-abs(v-ring(4)-.006*warp)*41)[...,None]
        water=np.zeros_like(s)
        for center,width in ((D[4]+.005,.011),(D[5]+.012,.004),(D[7]+.028,.009),
                             (D[10]+.012,.012),(D[12]+.004,.007),(.055,.005)):
            q=s-center+.0039*warp+.003*grit+.0017*grain+.003*np.sin(v*14+center*64)
            water=np.maximum(water,sat((1.22-abs(q)/width)*1.82)*sat(v*2.16+.24*cloud))
        # Damp exposed flake faces below the snow have dark mineral
        # matrices. Leave the newest fractures at the high end brighter.
        damp=.095+.164*np.exp(-((s-.206)/.121)**2)
        rgb*=1-(damp*sat((v-ring(3)+.041)*12))[...,None]
        rgb=rgb*(1-.57*water[...,None])+water[...,None]*[0,2,5]
        coverage=v-ring(5)-.006+.009*cloud+.015*frost+.005*grain-.032*water
        coverage+=.011*np.cos(9*2*np.pi*s)+.008*np.sin(19*2*np.pi*s)
        blend=sat(.52+coverage*72)
        # An irregular grey-blue undershadow makes the rolled snowy edge
        # read against the light quartz faces, even in diffuse lighting.
        rgb*=1-(.41*np.exp(-abs(coverage+.016)*39))[...,None]
        powder-=np.exp(-abs(coverage)*25)[...,None]*[53,49,40]
        rgb=rgb*(1-blend[...,None])+powder*blend[...,None]
    elif i in (1,4):
        rgb*=.811 if i==1 else .89
        coverage=v-.689+.033*cloud+.036*frost+.014*grain+.052*np.cos(6.283*s+1)
        blend=sat(.5+coverage*24)
        rgb=rgb*(1-blend[...,None])+powder*blend[...,None]
    elif i==2:
        rgb=rgb*.514+[4,6,12]
    if i==3:
        rgb=rgb*.611+[1,2,-1]
    # Centre of the folded top maps onto one point in 3D.
    avg=rgb[-5:].mean(axis=(0,1))
    fade=sat((v-.974)*41)[:,:,None]
    rgba=rgb*(1-fade)+avg*fade
    # The join sits on the outcrop's back. Ease the remaining colour drift into
    # the wrap so the UV cut does not draw a straight line through the minerals.
    n=w//20
    edge=(rgba[:,:1,:]+rgba[:,-1:,:])*.5
    taper=np.linspace(1.,0.,n,dtype=np.float32)[None,:,None]**2
    rgba[:,:n]+=taper*(edge-rgba[:,:1])
    rgba[:,-n:]+=taper[:,::-1]*(edge-rgba[:,-1:])
    return rgba

for i,(x,y,width,height) in enumerate(TILES):
    rgb=tile(i,width,height)
    px=np.clip(rgb[::-1],0,255).astype(np.uint8)
    sheet.paste(Image.fromarray(np.pad(px,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
sheet.save(Path(sys.argv[1])/'slab.jpg',quality=93,subsampling=1)
