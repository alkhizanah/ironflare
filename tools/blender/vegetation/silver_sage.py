"""Bake three branching silver sage sprays and the fallen wood under their crown.

Run with an output directory. The taller two sprays are also downsampled for
the shared plants atlas by plant_sheet.py. Dimensions are in fractions of a
single spray, not the atlas. All colour and opacity come from the drawn plant.
"""
from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def rgb(c):
    return tuple(int(v) for v in np.clip(c, 0, 255)) + (255,)


def spray(seed, size=(256, 320)):
    rng = np.random.default_rng(seed)
    scale = 4
    w,h = (x * scale for x in size)
    im = Image.new('RGBA', (w,h))
    pen = ImageDraw.Draw(im)
    def ribbon(points, widths, shade, ridge):
        tangent = np.gradient(points, axis=0)
        normal = tangent[:, ::-1]*[1,-1] / np.maximum(.01, np.linalg.norm(tangent,axis=1)[:,None])
        edge = normal * np.array(widths)[:,None]
        for sign, k in ((-1,.75),(1,1.08)):
            outline = np.vstack((points-.35*normal*sign,(points+sign*edge)[::-1]))
            pen.polygon([tuple(p) for p in outline],rgb(shade*k))
        pen.line([tuple(p) for p in points+edge*.72],rgb(shade*ridge),width=max(1,int(max(widths)*.21)))
    def limb(root,tip,bow,diam,value):
        t = np.linspace(0,1,15)[:,None]
        pts = root+(tip-root)*t
        pts[:,0] += np.sin(t[:,0]*np.pi)*bow + np.sin(t[:,0]*np.pi*3)*rng.uniform(-.012,.012)*w
        pts[:,1] += np.sin(t[:,0]*np.pi*2)*rng.uniform(-.014,.014)*h
        ribbon(pts,diam*w*(1-.78*t[:,0]), np.array((132,106,85))*value,1.42)
        return pts
    def leaf(root,angle,length,fat,pigment):
        t = np.linspace(0,1,10)
        axis = np.column_stack((np.sin(angle+t*.21),-np.cos(angle+t*.21)))
        pts = root + axis*(length*t[:,None])
        ribbon(pts, fat*np.sin(np.pi*t**1.36)**.74, pigment,1.48)
    def bud(line,i,dir_,tint):
        p=line[i]
        a = line[i]-line[max(0,i-2)]
        yaw = np.arctan2(a[0],-a[1])
        for j in (-1,1,0):
            turn=yaw+j*rng.uniform(.29,.74)+dir_*.22
            length=rng.uniform(.037,.079)*h
            colour=np.array((175.,184.,153.))*tint*rng.uniform(.78,1.12)
            if j==0:colour+=np.array((21.,20.,21.))
            leaf(p,turn,length,length*rng.uniform(.084,.132),colour)
    # A short gnarled trunk separates into old scaffold branches. Upright
    # shoots only carry the dense, pale new growth on their last few nodes.
    trunk = limb(np.array((.50*w,.993*h)),np.array((.486*w,.76*h)),.014*w,.0248,.84)
    for i in range(12,15):
        pen.line([(.476*w,.97*h),tuple(trunk[i])],rgb(np.array((115,91,68))),width=2*scale)
    tips = ((.11,.43),(.79,.29),(.32,.19),(.92,.51),(.54,.095),(.20,.32),(.67,.21))
    if seed==59:tips=((.88,.36),(.14,.39),(.52,.24),(.75,.15),(.28,.13),(.46,.09))
    if size[0]>size[1]:tips=((.11,.39),(.91,.48),(.24,.25),(.74,.28),(.40,.12),(.62,.14))
    branches=[]
    for j,(x,y) in enumerate(tips):
        anchor=trunk[int(rng.integers(6,15))]
        top=np.array((x*w, y*h))+rng.uniform(-.018,.018,2)*[w,h]
        line=limb(anchor,top,rng.uniform(-.11,.11)*w,rng.uniform(.012,.020),rng.uniform(.70,1.13))
        branches.append((line,6,j))
        for k in range(4):
            p=line[3+2*k]
            sign=1 if (k+j)%2 else -1
            delta=np.array([sign*rng.uniform(.041,.136)*w,-rng.uniform(.13,.28)*h])
            tip=np.clip(p+delta,[.092*w,.118*h],[.91*w,.70*h])
            twig=limb(p,tip,rng.uniform(-.028,.028)*w,.0065,rng.uniform(.79,1.22))
            if k>0 or rng.random()<.46:branches.append((twig,7,k))
    for line,first,k in branches:
        for j in range(first,15,2):
            bud(line,j,(-1)**(j//2+k),.73+.29*j/14)
    # Preserve a margin at every mip boundary.
    return im.crop((0,0,w,h)).resize((size[0]-6,size[1]-6),Image.Resampling.LANCZOS)


def cell(seed,size):
    page=Image.new('RGBA',size)
    page.paste(spray(seed,size),(3,3))
    return page


def sheet():
    import etcgen
    page=Image.new('RGBA',(512,512))
    page.paste(cell(7,(256,320)),(0,0))
    page.paste(cell(59,(256,320)),(256,0))
    page.paste(cell(25,(320,192)),(0,320))
    rng=np.random.default_rng(517)
    mat=Image.new('RGBA',(768,768))
    pen=ImageDraw.Draw(mat)
    for j in range(172):
        pos=np.array((384.,384.))+rng.normal(0,99,2)
        a=rng.uniform(0,2*np.pi)
        r=rng.uniform(35,218)
        pts=[pos]
        for q in range(5):
            a+=rng.normal(0,.32)
            pts.append(pts[-1]+np.array((np.cos(a),np.sin(a)))*r/5)
        pts=[tuple(384+(p-384)*min(1,350/np.linalg.norm(p-384))) for p in pts]
        c=np.array([94,70,52])*rng.uniform(.47,1.19)
        pen.line(pts,rgb(c),width=int(rng.integers(3,12)))
        pen.line(pts,rgb(c*1.4),width=2)
    page.paste(mat.resize((192,192),Image.Resampling.LANCZOS),(320,320))
    return etcgen.dilate(page)


if __name__=='__main__':
    import etcgen
    dest=Path(sys.argv[1])
    dest.mkdir(exist_ok=True,parents=True)
    out=dest/'frontier_sage.png'
    image=sheet()
    image.save(out,optimize=True)
    data=etcgen.encode_chain(etcgen.mip_chain(image,7,'F'),True,1)
    (dest/'frontier_sage.etc').write_bytes(data)
    print(json.dumps(dict(p='textures/frontier_sage.etc',src=['textures/frontier_sage.png'],w=512,h=512,n=7,flag=1,rgba=True,rf='-',mf='F',s=etcgen.sha(out.read_bytes()),o=etcgen.sha(data)),separators=(',',':')))
