"""Baked lightboxes for Neon City. Reuse the existing sign and kiosk atlas pages."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import signs

RGB = {
    "teal": (0, 238, 236), "blue": (55, 123, 255), "warm": (255, 129, 31),
    "pink": (255, 25, 116), "yellow": (255, 203, 45), "white": (202, 242, 255),
    "red": (255, 46, 16), "green": (14, 255, 128), "lilac": (165, 79, 255),
}


class Cabinet:
    def __init__(self, w, h, seed, accent):
        self.w, self.h = w, h
        self.seed = seed
        self.k = 2
        self.rng = np.random.default_rng(seed)
        self.ink = Image.new("RGB", (w * self.k, h * self.k))
        self.case = Image.new("RGB", self.ink.size, (18, 23, 34))
        self.tubes = ImageDraw.Draw(self.ink)
        self.iron = ImageDraw.Draw(self.case)
        self.edge = accent
        self.frame()

    def rect(self, box, rgb, radius=0, metal=False):
        a = self.iron if metal else self.tubes
        a.rounded_rectangle([round(v*self.k) for v in box], radius*self.k, rgb)

    def path(self, pts, color, width, power=1):
        points = [(round(x*self.k), round(y*self.k)) for x, y in pts]
        rgb = tuple(round(c*power) for c in RGB[color])
        # Bakelite saddle, enamel reflector and a narrow luminous filament.
        self.iron.line(points, (6, 8, 15), max(1, round((width+4)*self.k)), joint="curve")
        self.tubes.line(points, rgb, max(1, round(width*self.k)), joint="curve")
        if width >= 3.5 and power > 0.5:
            col = tuple(round((c*0.54+117)*power) for c in RGB[color])
            self.tubes.line(points, col, max(1, round(width*0.32*self.k)), joint="curve")

    def arc(self, x, y, r, start, end, color, width, power=1, stretch=1):
        angle = np.linspace(math.radians(start), math.radians(end), max(5, int(abs(end-start)*r/160)))
        self.path([(x+r*math.cos(a), y+r*stretch*math.sin(a)) for a in angle], color, width, power)

    def frame(self):
        w, h, rng = self.w, self.h, self.rng
        for i, c in enumerate(((12,15,23), (40,50,63), (104,110,121), (55,63,78), (38,44,56), (13,16,26), (7,10,18), (22,29,43))):
            self.rect((i,i,w-i-1,h-i-1), c, 11-i, True)
        for y in range(12,h-10,8):
            self.rect((9,y,w-10,y+1),(12,15,24),0,True)
        for x in range(14,w-11,28):
            self.rect((x,9,x+1,h-9),(10,14,24),0,True)
        # The register holes are physically dark. Only occasional diodes are live.
        for y in range(18,h-14,12):
            for x in range(18,w-14,12):
                if rng.random()<0.065:
                    self.rect((x,y,x+2,y+2),tuple(int(c*0.48) for c in RGB[self.edge]))
                else:
                    self.rect((x,y,x+2,y+2),(41,49,61),1,True)
        for x in (10,w-11):
            for y in (10,h-11,h//2):
                self.rect((x-4,y-4,x+4,y+4),(4,6,12),4,True)
                self.rect((x-2,y-3,x+2,y+2),(124,132,144),2,True)
                self.rect((x-1,y-1,x+1,y+2),(32,34,42),1,True)

    def rail(self, x, y, count, step, color, tall=False, bright=0.82):
        for i in range(count):
            a = x if tall else x+i*step
            b = y+i*step if tall else y
            length = max(2, step-3)
            v = bright * (0.46 if (i+self.seed)%11 == 4 else 1)
            self.rect((a,b,a+(3 if tall else length),b+(length if tall else 3)), tuple(round(c*v) for c in RGB[color]),1)

    def render(self):
        dim = (self.w,self.h)
        core = self.ink.resize(dim,Image.Resampling.LANCZOS)
        as_float = lambda im: np.asarray(im,dtype=np.float32)/255
        light = as_float(core)
        body = as_float(self.case.resize(dim, Image.Resampling.LANCZOS))
        spread = sum(as_float(core.filter(ImageFilter.GaussianBlur(rad)))*k for rad,k in ((2,0.57),(6,0.42),(16,0.38),(38,0.17)))
        # The colour and radiance pages are filtered independently on the GPU.
        # Retain saturated scatter even at the darker edges of the reflector.
        a = light.max(2)
        spill = spread.max(2)
        noise = self.rng.normal(0,0.012,dim[::-1]).astype(np.float32)
        metal = np.clip(body + noise[...,None],0,1)
        rgb = metal*(1-a[...,None]) + 0.83*light + 0.65*spread
        glow = np.clip(0.048+0.53*a+0.49*spill,0.0,0.85)
        return Image.fromarray(np.uint8(np.clip(np.dstack((rgb,glow)),0,1)*255+0.5))


def blade(index):
    a,b,c = [("teal","blue","white"),("red","yellow","warm"),("pink","teal","lilac"),("yellow","red","warm")][index]
    m = Cabinet(256,512,88+index,a)
    # Thin return tracks run under the display, split by the hinge plates.
    for x,k in ((21,0),(234,1)):
        for p,q in ((37,129),(155,296),(344,467)):
            m.path([(x,p),(x,q)],a,3,0.65 if k else 0.87)
    for x in (34,176):m.rail(x,28,5,9,c)
    m.rail(40,478,16,11,b)
    if index==0:
        # A liquid column, with two distinct flows in the same conduit.
        for i in range(3):
            pts=[(54+i*13,69),(54+i*13,162),(164+i*13,258),(164+i*13,368)]
            m.path(pts,("blue","white","teal")[i],9 if i!=1 else 5)
        for y in (374,401,428):
            m.path([(46,y-14),(126,y+10),(205,y-14)],a,7)
        for y in range(67,185,12):
            m.path([(117,y),(201,y)],b,5,(0.45 if y<118 else 0.82))
    elif index==1:
        # A segmented induction coil in a high-voltage housing.
        for r,start,end,color,t in ((78,205,488,b,10),(62,78,320,a,7),(48,-10,248,c,7),(34,160,402,b,10)):
            m.arc(128,161,r,start,end,color,t)
        for y in (260,290,320,350,380,410):
            off=(y-260)//3
            m.path([(47+off,y),(180+off*0.4,y)],a if y>290 else c,13)
        m.rail(43,260,19,9,b,True,0.7)
        m.path([(59,447),(199,447)],b,5)
    elif index==2:
        # Parallel light guides folded around a cool edge.
        for i in range(3):
            x=57+i*19
            m.path([(x,66),(x,125-i*6),(133+i*18,193-i*6),(133+i*18,246-i*6),(86+i*19,289-i*6)],a if i!=1 else c,10)
            m.arc(169,104,44-i*13,205,427,b if i==1 else a,7)
        for i in range(11):
            m.rail(56,330+i*10,8+(i*5)%7,10,b if i<6 else a,False,0.99)
        m.path([(193,302),(193,260),(210,241)],b,5)
    else:
        # Warm ceramic heater bank behind a protective grille.
        for y in (83,197,311):
            for k in range(4):
                m.path([(58,y+k*18),(178,y+k*18),(201,y+13+k*18)],b if k==3 else a,9)
            m.rail(58,y+79,13,11,c)
        m.path([(48,429),(99,451),(201,451)],b,7)
    return m.render()


def marquee(index):
    a,b,c=[("teal","blue","pink"),("pink","lilac","teal"),("yellow","warm","red")][index]
    m=Cabinet(512,256,103+index,a)
    m.rail(42,24,15,9,a)
    m.rail(346,226,14,9,c)
    m.path([(31,50),(31,189),(56,214),(176,214)],a,4,0.88)
    m.path([(313,38),(446,38),(476,68),(476,182)],b,4,0.90)
    if index==0:
        # Tide plot cut into bright, staggered tracks.
        for j in range(4):
            pts=[(55+x,117+j*19+27*math.sin(x*0.024+j*0.4)) for x in range(0,401,4)]
            m.path(pts,(b,a,a,"white")[j],8 if j<3 else 4)
        for j in range(4):
            m.arc(135,105,54-11*j,200,347,c,6)
    elif index==1:
        for i in range(5):
            r=79-12*i
            m.arc(173,126,r,-128+i*27,148+i*27,a if i%2==0 else b,8,1,0.91)
        for j in range(11):
            m.rail(270,70+j*11,9+(j*7)%7,12,c if j<4 else a,False,0.95)
        m.rail(65,74,9,11,b,True)
    else:
        # Cut copper vanes facing a radiant central well.
        for i in range(23):
            phi=math.radians(192+156*i/22)
            m.path([(256+math.cos(phi)*81,156+math.sin(phi)*66),(256+math.cos(phi)*116,156+math.sin(phi)*103)],c if i%3==0 else a,7)
        for i in range(6):
            y=108+10*i
            w=math.sqrt(64**2-(y-158)**2)
            m.path([(256-w,y),(256+w,y)],b if i>2 else a,6)
        for s in [-1,1]:
            for i in range(7):
                x=256+s*(129+9*i)
                m.path([(x,90+i*6),(x,154)],b if i%2 else c,5)
        for i in range(3):
            m.path([(65,177+9*i),(167,177+9*i),(185,190+9*i),(399,190+9*i),(414,177+9*i),(450,177+9*i)],c if i else "teal",4)
    return m.render()


def small(name):
    i=list(signs.SIGNS).index(name)
    accent=signs.SIGNS[name][0][0]
    m=Cabinet(512,512,231+i,accent)
    for x,y,sx,sy in ((38,38,1,1),(474,474,-1,-1)):
        m.path([(x,y+sy*110),(x,y+sy*22),(x+sx*22,y),(x+sx*123,y)],accent,6,0.84)
    m.rail(161,41,18,11,accent,bright=0.69)
    m.rail(146,466,20,11,"white",bright=0.71)
    for x in (34,471):m.rail(x,188,13,11,accent,True,0.82)
    # Follow the same tube centre lines as the close-range physical glass.
    for c,width,pts in signs.SIGNS[name]:
        pts=[(256+250*x,256-250*y) for x,y in pts]
        if len(pts)>1:
            m.path(pts,c,max(6,width*158))
        else:
            x,y=pts[0]
            m.rect((x-12,y-12,x+12,y+12),RGB[c],3)
            m.rect((x-6,y-6,x+6,y+6),(198,235,255),2)
    return m.render()


def sheet(page):
    out=Image.new("RGBA",(1024,1024))
    for k,name in enumerate(signs.SHEETS[page]):
        out.paste(small(name),((k%2)*512,(k//2)*512))
    return out


def panels():
    return [(i*256,0,blade(i)) for i in range(4)]+[(0,768,marquee(0)),(512,768,marquee(1)),(768,512,marquee(2).resize((256,256),Image.Resampling.LANCZOS))]


def install(source, target):
    """Update four pages. Preserve JPEG coefficients and ETC blocks on every other page."""
    import os
    import subprocess
    import struct
    import tempfile
    import etcgen
    source,target = Path(source),Path(target)
    target.mkdir(parents=True,exist_ok=True)
    pages = {page: sheet(i) for i,page in enumerate((22,23,27))}
    colour=Image.open(source/"layers.hd.jpg")
    light=Image.open(source/"layers.glow.png")
    assert colour.size == light.size == (1024,31*1024)
    last=colour.crop((0,30*1024,1024,31*1024))
    last.putalpha(light.crop((0,30*1024,1024,31*1024)))
    for x,y,panel in panels():
        last.paste(panel,(x,y))
    pages[30]=last
    # Preserve the source's sampling factors and quantisation tables.
    with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"]) as temp:
        for name in ("layers.hd.jpg","layers.relief.hd.jpg"):
            inp=source/name
            tables=Image.open(inp).quantization
            for i,(page,cabinet) in enumerate(pages.items()):
                tile=Path(temp)/"tile.jpg"
                if name=="layers.hd.jpg":
                    content=cabinet.convert("RGB")
                else:
                    # Slope of the cast lip, matte glass and the raised filaments.
                    m=np.asarray(cabinet.getchannel("A"),dtype=np.float32)/255
                    y,x=np.gradient(m)
                    v=np.dstack((0.5-x*0.66,0.5+y*0.66,0.58-m*0.31))
                    content=Image.fromarray(np.uint8(np.clip(v,0,1)*255+0.5))
                    if page==30:
                        old=Image.open(source/name).crop((0,30*1024+512,768,30*1024+768))
                        content.paste(old,(0,512))
                content.save(tile,subsampling=0,qtables=tables)
                nxt=Path(temp)/f"page{i}.jpg"
                subprocess.run(["jpegtran","-copy","none","-optimize","-drop",f"+0+{page*1024}",tile,"-outfile",nxt,inp],check=True)
                if inp.parent==Path(temp):inp.unlink()
                inp=nxt
            os.replace(inp,target/name)
    for page,pic in pages.items():
        light.paste(pic.getchannel("A"),(0,page*1024))
    light.save(target/"layers.glow.png",optimize=True)
    data=bytearray((source/"layers.etc").read_bytes())
    assert struct.unpack("<4sHHBB",data[:10])==(b"DFE2",512,31*512,8,0)
    p=10
    tiles={i:Image.merge(im.mode,[c.reduce(2) for c in im.split()]) for i,im in pages.items()}
    for k in range(8):
        n=struct.unpack_from("<I",data,p)[0]
        p+=4
        for i,img in tiles.items():
            encoded=etcgen.encode_chain([img],True,0)[14:]
            assert n==31*len(encoded)
            start=p+i*len(encoded)
            data[start:start+len(encoded)]=encoded
        tiles={i:Image.merge(im.mode,[c.reduce(2) for c in im.split()]) for i,im in tiles.items()}
        p+=n
    assert p==len(data)
    (target/"layers.etc").write_bytes(data)


if __name__=="__main__":
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    import assetdeps
    assetdeps.ensure()
    install(*sys.argv[1:3])
