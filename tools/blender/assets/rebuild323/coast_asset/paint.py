"""Offline surface painting for the Aegean kit. All coordinates are in metres or UV."""
import numpy as np
from PIL import Image
from random import Random


def rgb(x):
    return np.asarray(x, np.float32)


class Paint:
    def __init__(self, ident):
        self.ident = ident
        self.canvas = Image.new('RGB', (1536,1536), '#ddd2bc')
        self.rng = np.random.default_rng(221 * ident)
        self.R = Random(221 * ident)
        self.charts = {}
        self.accent = rgb((49,88,119))
        self.white = rgb((224,211,197))
        self.trims()

    def field(self,w,h):
        self.w,self.h = w,h
        self.u,self.v = np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(1,0,h,dtype='f'))
        return self.u,self.v

    def noise(self,k,l=None):
        l = k if l is None else l
        a = self.rng.normal(0,1,(max(2,int(self.h/l)),max(2,int(self.w/k)))).astype('f')
        return np.asarray(Image.fromarray(a).resize((self.w,self.h),Image.Resampling.BICUBIC))

    def apply(self,key,x,y,col):
        im = Image.fromarray(np.clip(col,6,249).astype('uint8'))
        w,h = im.size
        self.charts[key] = (x+1,y+1,w-2,h-2)
        self.canvas.paste(Image.fromarray(np.pad(np.array(im),((4,4),(4,4),(0,0)),'edge')),(x-4,y-4))

    def chalk(self):
        g = self.noise(3,2) + self.noise(9,6) + self.noise(23,10) * .62
        return (self.noise(44)*3.3 + self.noise(14)*2.9 + self.noise(4)*2.8 + self.noise(1)*5.6
                + 10*(g-np.roll(g,1,0)) - 15*np.maximum(0,g-2.4))

    def wall(self,i,w,h,openings,drain):
        u,v = self.field(372,876)
        x,z = (u-.5)*w,v*h
        r = self.R
        # Wall UVs have 2.87 times more samples per metre vertically.
        plaster = self.noise(3,7)+self.noise(9,18)+self.noise(22,53)*.49
        grain = (self.chalk()*.42 + self.noise(3,7)*5 + self.noise(14,30)*4 +
                 9*(plaster-np.roll(plaster,2,1)) + 7*(plaster-np.roll(plaster,4,0))
                 - 17*np.maximum(0,plaster-2.1))
        n = self.noise(7,14)*.55+self.noise(19,32)*.52+self.noise(2,5)*.33
        edge = np.minimum(u,1-u)*w
        wet = np.exp(-z*6)*(.84+.14*n)
        shade = 1-.105*wet-.117*np.exp(-(h-z)*9)+.035*np.exp(-edge*15)
        for a,b,ww,hh,kind in openings:
            if kind.endswith('win'):
                ww *= 1.91
            dist = np.maximum(0,np.abs(x-a-.04)-ww*.5)**2+np.maximum(0,np.abs(z-b-.5*hh+.059)-hh*.5)**2
            shade -= .198*np.exp(-np.sqrt(dist)*18)
            for s in (-1,1):
                d = b-z
                shade -= .105*np.exp(-np.abs(x-a-s*ww*.5-.014*n)*19)*np.exp(-abs(d)*3)*(d>0)
        if drain is not None:
            shade -= .11*np.exp(-np.abs(x-drain-.025*n)*15)*np.exp(-abs(h-z-.32)*1.3)
        # Loss of lime coat at discrete splash points. Exposed ochre aggregate and edge relief.
        alpha = 0
        for a in ([-1.85,1.77] if i==3 else [[1.74],[1.5],[-1.76]][i]):
            alpha = np.maximum(alpha, 1-((x-a)/r.uniform(.148,.269))**2-((z-.075)/r.uniform(.13,.192))**2+.62*n)
        skin = self.white+grain[...,None]
        skin -= (z<.202)[...,None]*rgb((9,10,15))
        if i in (0,2):
            # Soft roll of plaster beneath the cut lintels and lamp.
            shade -= .13*np.exp(-np.hypot(x*.85,z-3.061)*8)
            shade -= .11*np.exp(-np.hypot(x+.09 if i==0 else x-.09,z-2.25)*9)
        a = np.clip(alpha*4-.50,0,1)
        shade += .19*(np.roll(a,1,0)-a)
        skin = skin*(1-a[...,None]) + (rgb((172,149,122))+(grain*1.8+n*9)[...,None])*a[...,None]
        self.apply('wall'+str(i),6+i*382,6,skin*shade[...,None])

    def wood(self,base,amount=1):
        u,v = self.u,self.v
        grain = self.noise(1,13)*5+self.noise(4,33)*5+self.noise(2)*3+self.noise(1)*4
        wear = self.noise(3,8)+self.noise(1,4)*.45+self.noise(8,24)*.48
        wear += 1.2*np.exp(-np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))*32)
        chip = np.clip((wear-2.72)*1.9,0,1)*amount
        return (rgb(base)+grain[...,None])*(1-chip[...,None])+(rgb((188,159,118))+grain[...,None])*chip[...,None]

    def trims(self):
        accent = self.accent
        # Shutter with housed rails, two banks of angled blades and iron plate fasteners.
        u,v = self.field(156,418)
        for closed in (False,True):
            col = self.wood(accent*(.82 if closed else 1))
            d = np.minimum(np.minimum(u,1-u)-.116,np.minimum(np.minimum(v,1-v)-.059,abs(v-.49)-.029)*2.6)
            p = ((v-.057)*16.2)%1
            fac = np.where(d>0,.97+.14*np.cos((p-.17)*3.9)-.38*(p>.88)+.11*(p<.12),1.03)
            fac -= .43*np.exp(-abs(d)*42)
            fac += .19*((d<-.013)&(d>-.031))
            fac = fac*(1-.23*np.exp(-np.minimum(u,1-u)*46))
            self.apply('closed' if closed else 'shutter',174 if closed else 6,896,col*fac[...,None])
        u,v = self.field(244,488)
        col = self.wood(rgb((38,78,113)),.72)
        col += np.exp(-v*18)[...,None]*rgb((38,26,10))
        depth = np.minimum(np.minimum(abs(u-.5)-.055,.392-abs(u-.5)),np.minimum(.436-abs(v-.5),np.minimum(abs(v-.28)-.023,abs(v-.554)-.03))*2)
        # Plank panel doors with stepped rebates and chip-prone edges.
        fac = 1-.075*(depth>0)-.38*np.exp(-abs(depth)*74)+.15*np.exp(-abs(depth+.018)*105)
        fac += (.12*np.exp(-abs(depth-.051)*89)-.2*np.exp(-abs(depth-.037)*96))
        fac -= .12*((u*14%1<.043)&(depth>.05))
        self.apply('door',340,896,col*fac[...,None])
        u,v = self.field(222,274)
        n = self.noise(32)*.5+self.noise(11)*.15+self.noise(1)*.06
        town = .44+.02*np.sin(np.floor(u*4)*5.1)+.04*n
        shade = .71+.22*v+.15*n+.04*np.sin(u*19)+.03*np.cos(38*u)
        sky = rgb((60,77,88))*shade[...,None]
        sea = rgb((49,57,63))*shade[...,None]
        glass = np.where((v>town)[...,None],sky,sea)
        glass += (3*np.sin(u*24+v*2)+3*np.cos(51*u+v*1.4))[...,None]
        glass *= (1-.51*np.exp(-np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))*18))[...,None]
        self.apply('glass',596,896,glass)
        u,v = self.field(456,456)
        tile = (u*6+np.floor(6*v)*.5)%1
        d = np.minimum(np.minimum(tile,1-tile),np.minimum((v*6)%1,1-(v*6)%1))
        patina = self.chalk()*.65+4*np.sin(32*np.floor(u*6+np.floor(v*6)*.5)+np.floor(v*6)*12)
        fac = .98-.25*np.exp(-d*55)-.26*np.exp(-np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))*17)
        self.apply('pave',830,896,(rgb((213,200,179))+patina[...,None])*fac[...,None])
        # Stable trim coordinates and pigment seed order for additional island joinery.
        colors = {'accent':accent,'indigo':accent*.535,'rim':accent*1.16,'timber':(128,89,58),'jamb':(156,142,120),
                  'wall':self.white,'chalk':(232,219,202),'stone':(202,185,162),'shadow':(75,68,58),'iron':(54,47,43),
                  'bronze':(190,139,75),'lamp':(247,215,155),'leaf':(74,102,44),'floret':(192,24,89),
                  'bract':(245,57,125),'soil':(66,48,36),'clay':(181,91,61),'vault':(47,99,163),
                  'sage':(123,142,67),'oxide':(103,77,51),'whitewood':(181,183,164),'black':(26,28,30)}
        u,v = self.field(116,126)
        for i,(name,c) in enumerate(colors.items()):
            if i==12:
                u,v=self.field(102,86)
            col = self.wood(c,.50) if i<4 else rgb(c)+self.chalk()[...,None]
            px,py = (6+i*126,1397) if i<12 else (1300+(i%2)*114,896+(i-12)//2*96)
            self.apply(name,px,py,col)

        # Wrought quatrefoil grille recessed behind the small vent frame.
        u,v = self.field(102,86)
        a,b = (u*4)%1-.5,(v*4)%1-.5
        d = np.sqrt((a*b)**2+.018*(a*a+b*b))
        fac = np.clip((d-.053)*35,0,1)
        self.apply('screen',1300,896,rgb((46,39,33))+(fac*151+self.noise(2)*5)[...,None])
