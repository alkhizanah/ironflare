"""Paint an unfolded, shared weathering atlas for all three rock meshes."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from formation import SIZE, RECTS, BLOCKS, XS, YS, HEIGHT

rng=np.random.default_rng(7638)
sheet=Image.new('RGB',(SIZE,SIZE))

def sat(x):
    return np.clip(x,0,1)

def tile(i,width,height):
    # S,V are azimuth and distance over a stone. Folds in the top of the
    # cylindrical projection shrink with the radius to avoid radial streaks.
    w,h=width-12,height-12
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
    powder=222+4.7*cloud+8*frost+4*grain+3*noise(w/40,h/4)
    powder=np.clip(powder,161,242)[:,:,None]+[-9,-2,7]
    if i==10:
        # Cold shadow in the drift against the embedded rock feet. The shelf
        # heights come from the same wind profile used by the geometry.
        x,y=(s-.5)*2.64,(v-.5)*1.86
        rows=np.array([np.interp(x[0],XS,row) for row in HEIGHT])
        z=np.array([np.interp(y[:,0],YS,line) for line in rows.T]).T
        shade=np.zeros_like(x)
        grit_snow=cloud+frost
        for cx,cy,w,d,H,lx,ly,dx,dy,bearing,e in BLOCKS:
            t=sat(z/H)
            u=x-cx-t*lx
            q=y-cy-t*ly
            scale=1.01-.136*t-.19*t**8
            gap=(((np.abs(u)/w)**(2/e)+(np.abs(q)/d)**(2/e))**(.5*e)-scale)*min(w,d)
            shade=np.maximum(shade,np.exp(-abs(gap+.008+.009*grit_snow)*14)*sat(2-(z/H)**3))
        powder+=((.23*cloud+.23*frost)*16)[:,:,None]
        powder-=shade[:,:,None]*[43,36,22]
        return powder
    medium=noise(w/24)
    grit=noise(w/5)
    fleck=noise(w/2.31)
    mica=noise(w/12)*.6+fleck*.26+grain*.25
    warp=noise(w/58)*.7+medium*.33+grit*.103+fleck*.047
    # Granite cleavage. Intersect inclined feldspar seams with darker cross-joints.
    ridges=1.25*noise(w/23,h/57)+grit*.44+grain*.179
    plane=.6*cloud+.3*warp+.17*ridges+.13*grit
    value=96+7*cloud+5.8*medium+10*grit+12*fleck+14*grain+6*mica
    value+=18*sat((mica-.45)*2)-24*sat((-mica-.73)*2)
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
    value+=32*vein+26*quartz+9*oxide
    gy,gx=np.gradient(relief)
    value+=np.clip((gy-gx)*31,-22,22)
    tint=3.7*plane+4*oxide-2.5*quartz
    rgb=np.stack([value+5+tint+13*oxide,value+1+3*oxide,value-4-.6*tint-9*oxide],axis=-1)
    # Angular spalls, cold water staining at the bed, and rust in exposed joints.
    rgb*=np.clip(.73+.33*sat(v*2.51)+.021*cloud,.56,1.11)[:,:,None]
    # Feathered wind-scour: a leeward dusting with only small snow tongues reaching
    # down the exposed face. Small detached stones remain entirely bare.
    if i<7:
        a=s*np.pi*2+1.19+.73*i+BLOCKS[i][8]
        lee=np.cos(a)*.51+np.sin(a)*.75
        coverage=(v-[.757,.818,.808,.696,.76,.818,.933][i]+lee*.104
                  +.029*cloud+.039*frost+.013*grain)
        blend=sat(.47+coverage*12.1)
        # Blue wet zone immediately beneath the granular edge.
        wet=np.exp(-abs(coverage+.064)*22)
        rgb=rgb*(1-.12*wet[:,:,None])
        rgb+=wet[:,:,None]*[-2,2,11]
        rgb=rgb*(1-blend[:,:,None])+powder*blend[:,:,None]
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

for i,(x,y,width,height) in enumerate(RECTS):
    rgb=tile(i,width,height)
    px=np.clip(rgb[::-1],0,255).astype(np.uint8)
    sheet.paste(Image.fromarray(np.pad(px,((6,6),(6,6),(0,0)),mode='edge')),(x,y))
sheet.save(Path(sys.argv[1])/'outcrop.jpg',quality=93,subsampling=1)
