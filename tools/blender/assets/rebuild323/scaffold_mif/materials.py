"""Seeded zinc, chipped powder coat and weathered sawn stock."""
from pathlib import Path
from PIL import Image
import numpy as np
import os

class Bake:
    def __init__(self,id):
        self.out=Path(os.environ['TMPDIR'])/('mif-site'+id)
        self.out.mkdir(exist_ok=True)
        self.rng=np.random.default_rng(70211+int(id))

    def tile(self,w,h):
        self.w,self.h=w,h
        y,x=np.indices((h,w),dtype='f')
        self.x,self.y=(x+.5)/w,(y+.5)/h
        return self.x,self.y

    def noise(self,w,h=None):
        field=Image.fromarray(self.rng.standard_normal((h or w,w)).astype('f'))
        return np.asarray(field.resize((self.w,self.h),Image.Resampling.BICUBIC))

    def save(self,name,rgb):
        Image.fromarray(np.clip(rgb,1,255).astype('uint8')).save(self.out/(name+'.jpg'),quality=92,subsampling=0,optimize=True)

    def wood(self,base,end=False):
        n=self.noise
        x,y=self.x,self.y
        if end:
            r=np.hypot(x-.27,y*.65+.9)+n(18)*.008
            line=17*np.sin(r*176)+11*np.sin(r*270)+8*n(135,8)
            line-=62*((np.abs(x-.72-.12*y+.006*n(3,17))<.006)&(y>.46))
        else:
            t=y+.014*n(11,5)+.003*n(55,12)
            line=8*n(20,65)+8*n(170,10)
            for i in range(6):
                dx=(x-self.rng.random())*6
                dy=y-self.rng.random()
                r=np.hypot(dx,dy)
                t+=dy*.9*np.exp(-17*r)
                line-=np.exp(-16*r)*(54+27*np.sin(r*175))
            line+=9*np.sin(112*t)-10*(np.sin(309*t)>.75)+7*n(14,116)
        wear=np.minimum(np.minimum(x,1-x)*self.w,np.minimum(y,1-y)*self.h)
        line+=12*n(self.w,self.h)+9*n(9,3)+6*n(65,38)-41*np.exp(-wear/3)+18*np.exp(-((wear-4)/1.9)**2)
        return base+line[:,:,None]

    def metal(self,base,flaked=False):
        x,y=self.x,self.y
        n=self.noise
        fine=n(self.w,self.h)
        shade=8*n(17,4)+7*n(58,9)+6*n(190,7)+13*fine
        spotting=n(self.w//5,self.h//4)+.43*n(77,12)+.31*fine
        dust=np.exp(-np.minimum(x,1-x)*54)
        shade-=dust*24
        pic=base+shade[:,:,None]
        mix=np.clip((spotting+.6*dust-(1.4 if flaked else 1.99))*2.1,0,1)
        oxide=[83,68,49] if not flaked else [83,81,74]
        pic+=mix[:,:,None]*(oxide+(13*fine)[:,:,None]-pic)
        return pic
