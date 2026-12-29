"""Formwork bleed, shutter grain, paste and laitance in metres, unique to each pour."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
dest=Path.home()/'ssd/tmp/ironflare-mif-052'
dest.mkdir(exist_ok=True,parents=True)
rng=np.random.default_rng(120452)
def noise(w,h):
    return np.array(Image.fromarray(rng.normal(size=(h,w)).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
def setup(w,h,col):
    global W,H,x,z,img
    W,H=w,h
    z,x=np.indices((h,w),'f')
    x=4*(x+.5)/w-2;z=6.4*(1-(z+.5)/h)
    img=np.broadcast_to(np.array(col,'f'),(H,W,3)).copy()
def save(name):
    Image.fromarray(np.uint8(np.clip(img,0,255))).save(dest/(name+'.jpg'),quality=89,subsampling=0,optimize=True)
def g(x,w):return np.exp(-(x/w)**2)
def add(a):img[:]+=a[:,:,None]
def stain(a,col):img[:]+=(np.array(col)-img)*np.clip(a,0,1)[:,:,None]
def pores():
    # Cement air pockets and small chips with a light-catching lower arris.
    layer=Image.new('L',(W,H),128)
    pen=ImageDraw.Draw(layer)
    for i in range(2640):
        a=rng.integers(W).item();b=rng.integers(H).item()
        r=min(2.9,rng.exponential(.58)+.32)
        if i%3==0:a=(round(a/(W/4))*W/4+rng.normal(0,9))%W
        if r<.8:pen.point((a,b),rng.integers(55,99).item())
        else:
            pen.ellipse((a-r,b-r+1,a+r,b+r+1),fill=rng.integers(143,177).item())
            pen.ellipse((a-r,b-r,a+r,b+r),fill=rng.integers(38,109).item())
    add((np.asarray(layer).astype('f')-128)*.76)
for front in [True,False]:
    setup(768,1228,[164,159,139] if front else [175,170,160])
    sand=noise(W,H);char=noise(280,389);fine=noise(570,616)
    add(sand*10+fine*6+char*4+noise(85,126)*4+noise(21,34)*3+noise(8,11)*2)
    add(noise(251,10)*2.3+noise(709,16)*2.1+noise(35,8)*2)
    # Variations in batching and form-release residue at each shutter.
    for j in range(2):
        for k in range(4):
            m=(x>=k-2)&(x<k-1)&((z>3.28)==j)
            img[m]+=rng.normal(0,1.2,3)+rng.uniform(-4.4,4.4)
    d=x-np.round(x)+noise(125,258)*.004+fine*.0015
    add(-18*g(d,.042)-31*g(d,.010)+28*g(d-.012,.006)+11*g(d+.014,.007))
    c=z-3.28+noise(150,15)*.0036+char*.002
    add(-17*g(c,.042)-34*g(c,.009)+27*g(c-.011,.006))
    add(-20*g(6.4-z,.041)-13*g(2-abs(x),.034))
    add(-12*g((x+.25)%.5-.25+char*.002,.004))
    # Mineral marks below each starter and along the slab's soil line.
    for k in range(-4,5):
        center=.4543*k
        stain(g(x-center-.004*char,.012+.005*(k%2))*np.exp((z-6.4)*rng.uniform(5,13))*(.76+.22*char),[118,73,29])
        stain(g(x-center,.049)*np.exp((z-6.4)*11)*.42,[156,106,51])
    stain(np.exp(-z*8)*(.79+.17*char+.14*noise(72,22)+.34*sand),[100,78,54])
    add(-24*np.exp(-z*45)+np.exp(-z*8)*(15*char+15*sand))
    for a in [-1.498,0,1.498]:
        stain(g(np.maximum(0,abs(x-a)-.136),.021)*g(z-3.106,.118)*(.40+.18*char),[121,80,47])
    pores()
    # Discolored lip of each tie socket. Geometry supplies the actual depth.
    for col in range(4):
        for j,h in enumerate([.7,2.4,4.01,5.71]):
            dx=x-(col-1.75+(j%2)*.5);dz=z-h
            d=np.hypot(dx,dz)+.002*char
            add(-23*g(d-.055,.023)+22*g(d-.063,.008)-12*g(dx,.014)*g(dz+.067,.081))
    save('Face_paste' if front else 'Back_paste')
setup(128,128,[135,130,120])
r=np.hypot(x/2,(z-3.2)/3.2)
add(noise(W,H)*10+noise(24,24)*7-32*g(r,.48)+39*g(r-.96,.15)-33*(z-3.2)/3.2)
save('Tie_socket')
setup(144,94,[175,129,80])
add(noise(11,12)*6+noise(W,H)*11+noise(66,4)*6)
d=np.minimum(2-abs(x),3.2-abs(z-3.2))
stain(g(d,.16)*(.93+noise(W,H)*.28),[132,74,37])
add(18*g(d-.20,.05))
save('Ochre_insert')
setup(112,192,[119,77,53])
rib=(z*1.94+x*.17) % 1
add(31*g(rib-.32,.116)-37*g(rib-.58,.159)+noise(14,25)*15+noise(W,H)*17)
save('Starter_steel')
