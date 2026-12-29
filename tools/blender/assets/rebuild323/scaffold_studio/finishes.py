"""Offline sRGB textures for hand-worn tools and worksite fittings."""
from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

class Surface:
    def __init__(self, name, seed):
        self.out=Path(os.environ["TMPDIR"])/(name+"_studio")
        self.out.mkdir(exist_ok=True)
        self.r=np.random.default_rng(seed)

    def canvas(self,w,h):
        self.w,self.h=w,h
        self.y,self.x=np.mgrid[:h,:w].astype("f")
        self.y/=h
        self.x/=w
        self.grit=self.r.standard_normal((h,w)).astype("f")
        return self.x,self.y,self.grit,self.noise

    def noise(self,w,h=None):
        a=self.r.standard_normal((h or w,w)).astype('f')
        return np.array(Image.fromarray(a).resize((self.w,self.h),Image.Resampling.BICUBIC))

    def save(self,k,c):
        image(c).save(self.out/(k+'.png'))

    def timber(self,name,col,seed_knots=8):
        x,y,grit,noise=self.canvas(1024,240)
        t=y+.007*noise(11,9)+.003*noise(37,22)
        scale=1+.065*grit+.081*noise(6,8)+.061*noise(27,61)+.082*noise(22,145)
        for _ in range(seed_knots):
            u,v=self.r.uniform(.05,.95,2)
            a=(x-u)*3.3
            b=y-v
            d=np.hypot(a,b+.009*noise(19,7))
            t+=b*np.exp(-d*d*55)
            scale-=.53*np.exp(-d*d*438)+.145*np.exp(-d*d*108)*np.sin(d*278)
        phase=t*147+2.68*noise(6,8)
        scale+=.078*np.sin(phase)+.064*np.sin(phase*2.1)-.105*(np.sin(phase*1.58)>.92)
        scale-=.32*((abs(noise(7,74))<.092)&(noise(6,19)>1.1))
        c=tint(col,scale)
        dust=noise(212,57)+.35*noise(42,16)+.43*grit
        c=mix(c,tint((187,171,146),1+.15*grit),np.maximum(0,dust-1.77))
        self.save(name,c)

    def steel(self,k,col,rust=.09):
        x,y,grit,noise=self.canvas(640,176)
        s=1+.048*noise(7,3)+.07*noise(51,11)+.078*noise(108,34)+.094*grit
        c=tint(col,s+.062*noise(11,81))
        age=noise(110,33)+.49*noise(54,12)+.51*grit
        c=mix(c,tint((115,69,38),1+.18*grit),(age-2.55+rust)*2.15)
        c=mix(c,tint((218,209,192),1+.11*grit),(-age-2.25)*1.35)
        self.save(k,c)

def tint(color,values):
    return np.float32(color)*values[:,:,None]

def mix(c,d,weight):
    return c+(np.float32(d)-c)*np.clip(weight,0,1)[:,:,None]

def image(c):
    return Image.fromarray(np.clip(c,0,255).astype('uint8'))

