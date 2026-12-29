"""Original reusable steel, ply and concrete textures. Noise fields are sampled in chart space."""
from PIL import Image,ImageDraw
import numpy as np
def g(x,s):return np.exp(-(x/s)**2)
def sat(x):return np.clip(x,0.,1.)
def tint(rgb,v):return np.array(rgb,dtype='f')+v[:,:,None]
def mix(a,b,f):return a+(np.asarray(b,dtype='f')-a)*sat(f)[:,:,None]

class Material:
    def __init__(self,name,w,h,seed):
        self.name,self.w,self.h=name,w,h
        self.R=np.random.default_rng(seed)
        yy,xx=np.indices((h,w),dtype='f')
        self.x=x=(xx-4)/(w-8)
        self.y=y=(yy-4)/(h-8)
        self.e=np.minimum(np.minimum(x,1-x)*(w-8),np.minimum(y,1-y)*(h-8))
        self.d=self.R.standard_normal((h,w),dtype='f')
        self.b=self.noise(79)
        self.m=self.noise(22)
        self.f=self.noise(5)
        self.stain=self.f*.69+self.m*.45+self.b*.18+self.noise(2)*.53+.23*self.d
        self.grain=4*self.b+4*self.m+3*self.f+6*self.d
    def noise(self,a,b=None):
        w,h=self.w,self.h
        z=self.R.standard_normal((max(3,int(h/(b or a))),max(3,int(w/a))),dtype='f')
        return np.asarray(Image.fromarray(z).resize((w,h),Image.Resampling.BICUBIC))
    def metal(self,rgb,weather=.9,sharp=1.):
        e=self.e
        line=self.noise(39,2.3)
        surface=self.grain+line*3+sharp*(19*g(e-3,1.5)-32*g(e,.95))
        primer=tint(rgb,surface)
        defect=self.stain+.67*g(e,6)+.33*g(e,2.3)
        scuff=sat((defect-(2.61-weather)) *3.7)
        col=mix(primer,tint([151,134,114],self.grain+10*self.d),scuff*.9)
        return mix(col,tint([69,53,44],self.grain*1.4+10*self.d),sat((defect-(2.87-weather))*4))
    def bolt(self,col,x,y,r,iron=1.):
        dx=(self.x-x)*(self.w-8)/r
        dy=(self.y-y)*(self.h-8)/r
        radius=np.hypot(dx,dy)
        a=np.arctan2(dy,dx)
        q=radius*np.cos((a+np.pi/6)%(np.pi/3)-np.pi/6)
        col=mix(col,tint([39,25,18],self.grain),sat((1.48-np.hypot(dx-.13,dy-.2))*4)*.74)
        for s,dd,h,l in [(1.28,radius,53,0),(1.16,radius,117,31),(.95,q,48,0),(.86,q,162,49),(.70,q,102,5),(.52,radius,44,0),(.44,radius,156,35),(.33,radius,125,5)]:
            v=h*iron-l*np.sin(a)
            col=mix(col,tint([9,4,0],v+self.grain*1.16),sat((s-dd)*r))
        return col
    def wood(self,rgb):
        x,y=self.x,self.y
        p=self.noise(28,70)
        bend=3*self.noise(37,103)+self.noise(19,58)
        grain=(x*self.w+5*p+bend)*1.25
        for _ in range(7):
            cx,cy=self.R.uniform(.02,.98,2)
            u=(x-cx)*self.w
            v=(y-cy)*self.h
            grain+=9*np.sin(u*.084)*g(u,29)*g(v,48)
        figure=5*np.sin(grain)+2*np.sin(grain*2.1)+4*np.cos(grain*.27)+2*np.cos(grain*.57)
        return tint(rgb,4*self.b+3*self.f+5*self.d+6*self.noise(3,67)+figure+3*self.noise(2,21))
class Atlas:
    def __init__(self,n,settings,seed):
        self.n,self.settings,self.seed=n,settings,seed
        self.rects={}
        self.roles={}
    def add(self,k,x,y,w,h,role):
        assert x+w<=self.n and y+h<=self.n
        for i,j,s,t in self.rects.values():assert x+w<=i or y+h<=j or x>=i+s or y>=j+t
        self.rects[k]=(x,y,w,h)
        self.roles[k]=role
    def uv(self,k,u,v):
        x,y,w,h=self.rects[k]
        return ((x+4+u*(w-8))/self.n,1-(y+4+(1-v)*(h-8))/self.n)
    def write(self,path):
        im=Image.new('RGB',(self.n,self.n))
        for j,(k,(x,y,w,h)) in enumerate(self.rects.items()):
            p=Material(k,w,h,self.seed+j*127)
            result=self.paint(p)
            assert np.isfinite(result).all(),k
            im.paste(Image.fromarray(np.clip(result,3,248).astype('B')),(x,y))
        im.save(path,quality=91,subsampling=1,optimize=True)
