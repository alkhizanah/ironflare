"""Mineral grains, freshly sheared edges and a cutout of scattered quarry fines."""
from pathlib import Path
from PIL import Image, ImageDraw
import os
import numpy as np

out = Path(os.environ["TMPDIR"]) / "gravel_studio"
out.mkdir(exist_ok=True)
r = np.random.default_rng(3360)
def canvas(n):
    global w,x,y
    w=n
    y,x=np.mgrid[:n,:n].astype('f')/n
def noise(n,m=None):
    a = r.standard_normal((m or n,n)).astype('f')
    return np.array(Image.fromarray(a).resize((w,w),Image.Resampling.BICUBIC))

# A flaking schist and two softer buff aggregates. Narrow cross fractures
# separate the felsic chips from their older, darker exterior.
canvas(384)
for key,col in [('Flint',(78,71,65)),('Quartz',(117,101,88)),('Shale',(98,89,81)),('Fracture',(108,96,87))]:
    rough=noise(57)
    cloud=noise(7)*.104+noise(17)*.102
    grit=noise(w)
    mineral=.14*noise(135)+.086*grit+.11*rough
    fissure=np.abs(noise(4,8)+.1*noise(28)+.036*noise(97))
    t=(x*.395+y+.013*noise(11)+.006*rough)
    mica=.81*np.maximum(0,noise(81)+.4*grit-1.15)
    patina=1+cloud+mineral+mica+.076*np.sin(t*252)+.064*noise(13,106)
    patina+=.33*np.exp(-fissure*15)-.38*np.exp(-np.abs(fissure-.115)*60)
    if key=='Fracture':
        patina+=.14*np.exp(-y*10)-.53*np.exp(-(1-y)*3.8)
    rgb=patina[:,:,None]*np.float32(col)
    rgb+=np.float32([6,3,1])*noise(9)[:,:,None]
    # Two halves share the same physical veins. Newly split, large quarry
    # fragments are paler and more neutral than weathered loose fragments.
    if key in ('Flint','Quartz'):
        fresh=np.float32((103,98,92) if key=='Flint' else (138,124,112))
        matrix=patina+.21*(noise(121)>1.03)+.29*np.exp(-fissure*23)
        rgb=np.concatenate((rgb,fresh*matrix[:,:,None]),axis=1)
    Image.fromarray(np.clip(rgb,15,245).astype('uint8')).save(out/(key+'.png'))

canvas(512)
grit=noise(w)
grain=noise(128)
base=np.hypot((x-.502)*2.22,(y-.501)*2.53)
strength=(.63-base+.076*noise(14)+.094*noise(48)+grain*.068)
density=(strength*1.68>.64+grit*.46)
rgb=np.float32([124,100,79])*(1+grain*.14+grit*.12+.132*noise(23))[:,:,None]
film=Image.fromarray(np.dstack([np.clip(rgb,0,255),density*255]).astype('uint8'))
draw=ImageDraw.Draw(film)
for _ in range(1040):
    u,v=r.normal(.5,.187,2)
    if not (.04<u<.96 and .045<v<.955):continue
    a,b=r.uniform(.72,1.6),r.uniform(.55,1.29)
    s=1.2+r.exponential(2.8)
    if s>12:continue
    c=int(r.uniform(66,183))
    pts=[(int(u*w+np.cos(ang)*s*a),int(v*w+np.sin(ang)*s*b)) for ang in np.sort(r.random(6)*np.pi*2)]
    draw.polygon(pts,(c+12,c,c-12,255))
    if s>4:draw.line((pts[0],pts[1]),(c//2,c//2,c//2,255),width=2)
film.save(out/'Fines.png')
