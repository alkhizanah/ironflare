"""Cylindrical PVC print, applied retroreflective sheeting and recycled rubber."""
import numpy as np
from PIL import Image,ImageDraw
from pathlib import Path
dest=Path.home()/'ssd/tmp/ironflare-mif-051'
dest.mkdir(exist_ok=True,parents=True)
rng=np.random.default_rng(383251)
def canvas(w,h,rgb):
    global width,height,x,y,img
    width,height=w,h
    y,x=np.indices((h,w),'f')
    y=1-(y+.5)/h
    x=(x+.5)/w
    img=np.broadcast_to(np.array(rgb,'f'),(h,w,3)).copy()
def noise(w,h):
    return np.array(Image.fromarray(rng.normal(size=(h,w)).astype('f')).resize((width,height),Image.Resampling.BICUBIC))
def mix(col,f):
    global img
    img+=(np.array(col)-img)*np.clip(f,0,1)[:,:,None]
def save(name):
    Image.fromarray(np.uint8(np.clip(img,1,255))).save(dest/(name+'.jpg'),quality=95,subsampling=0,optimize=True)
def scratches(count):
    a=Image.new('L',(width*2,height*2))
    draw=ImageDraw.Draw(a)
    for i in range(count):
        u,v=rng.uniform(0,width*2),rng.uniform(0,height*2)
        theta=rng.normal(-.3,.55);dx,dy=np.cos(theta),np.sin(theta)
        for _ in range(rng.integers(1,5)):
            p,q=u+rng.normal(0,3),v+rng.normal(0,4)
            length=np.clip(rng.exponential(8),1,46)
            draw.line([(p,q),(p+.42*dx*length,q+.42*dy*length+rng.normal()),(p+dx*length,q+dy*length)],int(rng.uniform(45,206)),width=int(rng.choice([1,1,2,3])))
    return np.array(a.resize((width,height),Image.Resampling.LANCZOS),'f')/255
canvas(768,768,[247,66,1])
z=.055+y*.695
fine=noise(768,768);grit=noise(289,397)
coarse=noise(39,47)
img+=(4*grit+5*fine+3*coarse)[:,:,None]
img[:,:,0]-=11*(y<.34)
img[:,:,1]-=6*(y<.34)
scuff=scratches(285)
mix([242,193,138],scuff*1.18)
mix([98,49,28],np.maximum(0,grit*.65+fine*.75+coarse*.4-2.05)*.67)
# Clumped road dust and mineral flecks, concentrated at the root.
dust=np.exp(-y*13)
mix([106,72,49],dust*(.69+.26*coarse+.43*grit+.27*fine)+.19*np.exp(-y*80))
mix([237,211,168],dust*(.27*np.maximum(0,fine+grit+.25*coarse-1.2)))
mix([130,39,14],np.exp(-((z-.055)/.006)**2)*.4)
mix([245,166,113],.28*np.exp(-((z-.064)/.0019)**2))
mix([160,51,13],.42*np.exp(-((x-.25)/.001)**2))
mix([255,164,75],.6*np.exp(-((x-.252)/.0009)**2))
# One physical UV height, so the pearl wrap lines up with its own roughness map.
sleeve=(z>=.29)&(z<=.495)
edge=np.minimum(abs(z-.29),abs(z-.495))
wrap=np.exp(-((x-.009)/.0017)**2)
bead=19*np.sin(x*763+y*478)*np.sin(y*1005-x*847)+25*fine+12*grit+2*coarse
img[sleeve]=np.array([230,226,222])+(bead-43*wrap-25*np.exp(-(edge/.0018)**2))[sleeve,None]
mix([85,58,35],sleeve*np.maximum(0,grit+.8*fine+.23*coarse-3.28)*.49)
mix([92,34,10],(~sleeve)*np.exp(-(edge/.0016)**2)*.47)
rough=np.where(sleeve,.251+.057*fine,.489+scuff*.22+.025*grit+.017*fine+dust*.22)
# The narrow sleeve requires an exact edge. One third of the print resolution
# preserves the separate finish without wasting space on subpixel roughness noise.
finish=Image.fromarray(np.uint8(np.clip(rough,0,1)*255)).resize((256,256),Image.Resampling.BOX)
Image.fromarray(np.uint8(np.minimum(255,np.rint(np.array(finish)/4)*4))).save(dest/'Bead_finish.png')
save('Signal_PVC')
canvas(512,256,[53,51,50])
fine=noise(512,256);grit=noise(171,86);cloud=noise(28,23)
edge=np.exp(-((y-.69)/.169)**2)
img+=(11*fine+9*grit+4*cloud-24*np.exp(-y*9))[:,:,None]
mix([163,147,131],edge*(.27+.23*cloud+.2*grit+.22*fine))
mix([223,199,167],scratches(164)*.68)
mix([219,191,151],np.maximum(0,fine+.5*cloud+grit*.84-2.38)*.5)
save('Crumb_edge')
canvas(320,320,[76,66,60])
r=np.hypot(x-.5,y-.5)
img+=(noise(320,320)*14+noise(100,100)*9+noise(25,25)*6-27*np.exp(-((r-.405)/.019)**2))[:,:,None]
mix([181,145,110],np.exp(-((r-.432)/.022)**2)*(.22+.18*noise(180,180)))
mix([237,209,178],scratches(56)*.8)
save('Crumb_top')
canvas(96,72,[59,25,15])
img*=np.exp(-3*(1-y))[:,:,None]
save('Hollow')
