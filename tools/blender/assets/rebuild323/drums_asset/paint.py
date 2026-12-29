from pathlib import Path
import os
import numpy as np
from PIL import Image
rng=np.random.default_rng(202653)
def canvas(w,h=None):
    global W,H,x,y
    W,H=w,h or w
    y,x=np.mgrid[0:H,0:W].astype('f')
    x/=W;y/=H
def noise(w,h=None):
    a=rng.standard_normal((h or w,w),dtype=np.float32)
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def sat(a):return np.clip(a,0,1)
def color(rgb,f):return np.float32(rgb)*f[...,None]
def blend(a,b,f):return a+(np.float32(b)-a)*sat(f)[...,None]
def bell(a):return np.exp(-a*a)
def save(name,rgb):
    Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(D/(name+'.jpg'),quality=93,subsampling=0)

D=Path(os.environ['TMPDIR'])/'bas-054-asset';D.mkdir(exist_ok=True)
def barrel(name,c,idx):
    canvas(1152,544)
    z=1.02-.87*y
    n=noise(68,7)*.021+noise(8,5)*.037+noise(395,185)*.022+noise(990,495)*.025
    seam=(x-.081-.172*idx)
    steel=1+n-.09*bell(seam/.0017)+.067*bell((seam-.0024)/.0018)
    drip=np.zeros_like(x)
    for j in range(37):
        u=rng.uniform(.01,.99);v=rng.choice((.032,.355,.671))+rng.uniform(-.013,.013)
        reach=rng.uniform(.018,.294)
        du=x-u-np.sin(y*31+j)*.00086-.00043*np.sin(y*217+.65*j)
        streak=bell(du/rng.uniform(.00035,.00125))*sat((v+reach-y)/reach)*sat(230*(y-v))
        drip=np.maximum(drip,streak)
    steel-=drip*.267
    scale=noise(192,99)*.65+noise(811,397)*.59+noise(534,261)*.31
    mask=sat((noise(54,25)+.6*noise(318,141)-.83)*2.44)
    wear=.47*drip
    # Specular rolls and short contact shadows align exactly with the
    # pressed hoops. Oxidation follows isolated chips at the folded lip.
    for height in (.432,.716):
        q=z-height
        steel+=.28*bell((q-.004)/.009)+.13*bell((q-.014)/.012)-.429*bell((q+.009)/.007)-.15*bell((q+.019)/.01)
        wear+=1.21*bell(q/.011)
    for height in (.156,1.012):
        q=z-height
        steel+=.29*bell((q-.003)/.004)-.36*bell((q+.008)/.004)
        wear+=2.35*bell(q/.012)
        steel-=.22*bell((q+.003)/.006)
    # Four separately scattered paint chips and oxide beads.
    damage=scale+wear*mask+sat((noise(114,38)+scale-1.87)*.85)
    rgb=color(c,steel)
    rgb=blend(rgb,color((105,58,26),1+n),sat((damage-1.91)*1.92)*sat(mask+.27*wear))
    rgb=blend(rgb,color((189,171,143),1+n),sat((damage-2.42)*2.5)*sat(mask+.47*wear))
    scuffs=noise(383,181)+.47*noise(148,94)
    rgb=blend(rgb,color((181,164,143),1+n),sat((scuffs-2.38)*2.9)*.71)
    # Ease both ends of the wrap into the same strip, including the chimes.
    shared=(rgb[:,:19].mean(axis=1)+rgb[:,-19:].mean(axis=1))*.5
    edge=bell(np.minimum(x,1-x)/.012)
    rgb=blend(rgb,shared[:,None,:],edge)
    save(name,rgb)
    canvas(384)
    r=np.hypot(x-.5,y-.5)
    light=1+noise(12)*.055+noise(186)*.04+noise(380)*.035
    light+=-.38*bell((r-.494)/.024)-.127*bell((r-.434)/.009)+.10*bell((r-.425)/.007)
    lid=color(c,light)
    lid=blend(lid,(103,68,43),sat((noise(270)+.76*noise(48)-2.27)*1.74)*sat((r-.381)*11))
    save(name+' lid',lid)
for i,(name,c) in enumerate([('Red',(121,59,47)),('Ochre',(206,137,0)),('Slate',(69,92,112)),('Putty',(121,119,109))]):
    barrel(name,c,i)
canvas(256)
r=np.hypot(x-.5,y-.5)
a=np.arctan2(y-.5,x-.5)
hexr=r*np.cos((a+np.pi/6)%(np.pi/3)-np.pi/6)
light=1+noise(220)*.096+noise(25)*.087-.51*bell((hexr-.268)/.021)+.31*bell((r-.344)/.024)
light*=1-.66*sat((.082-np.abs(y-.5))*109)*sat((.194-np.abs(x-.5))*144)
save('Zinc',color((128,122,113),light))
canvas(1344,864)
# A board-wide wood chart with knots, diverted growth rings, and nail rows.
u=(x*7)%1
board=(x*7).astype(int)
warp=x+.0017*noise(16,7)+.00048*noise(79,20)
eye=0.
for i in range(22):
    dx=(x-rng.uniform(.02,.98))/rng.uniform(.004,.011)
    dy=(y-rng.uniform(.01,.99))/rng.uniform(.008,.033)
    d=dx*dx+dy*dy
    warp+=dx*.005*bell(d/8.)
    eye=eye-bell(d*.79)*(.54+.21*np.sin(8*np.sqrt(d)))
grain=1+.043*np.sin(2311*warp+noise(18,7))+.044*np.sin(5530*warp)+.067*noise(436,26)+.069*noise(824,88)+.045*noise(989,482)+.048*noise(126,18)+.057*noise(973,13)+eye
grain*=rng.uniform(.91,1.09,7)[board]
grain*=1-.27*bell(np.minimum(u,1-u)/.012)+.15*bell((np.minimum(u,1-u)-.027)/.016)
wood=blend(color((153,113,75),grain),color((144,128,108),grain),.41+.17*noise(68,16)+.14*noise(556,98))
for a in (.121,.879):
    for b in (.068,.499,.928):
        r=np.hypot((u-a)*.29,y-b)
        wood*=1-.48*bell(r/.0098)[...,None]
        wood=blend(wood,(70,65,56),sat((.0065-r)*910))
        wood=blend(wood,(147,142,127),sat((.0046-r)*870))
save('Deck',wood)
canvas(768,384)
u=x+.0051*noise(15,5)
fib=1+.09*noise(191,14)+.073*noise(326,61)+.069*noise(744,315)+.054*np.cos(u*964)+.12*noise(29,8)
save('Rough',color((109,85,62),fib))
r=np.sqrt(((x-.376)*.88)**2+((y-.682)*.635)**2)
rings=1+.14*np.sin(r*476+noise(34)*2)+.13*noise(263,242)+.08*noise(749,286)+.163*noise(22)
save('End',color((140,104,72),rings))

