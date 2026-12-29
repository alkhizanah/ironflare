"""Folded, creased kraft, woven tension straps and weathered timber by local coordinates."""
from pathlib import Path
from PIL import Image
import numpy as np
rng=np.random.default_rng(6606)
dest=Path.home()/'ssd/tmp/ironflare-mif-066'
dest.mkdir(exist_ok=True,parents=True)
def noise(w,h):
    return np.array(Image.fromarray(rng.standard_normal((h,w)).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
def start(w,h,rgb):
    global W,H,x,y,img,fine,mid,soft,d,u,v
    W,H=w,h
    y,x=np.indices((h,w),'f');x=(x+.5)/W;y=1-(y+.5)/H
    img=np.broadcast_to(np.array(rgb,'f'),(H,W,3)).copy()
    fine=noise(W,H);mid=noise(W//3,H//3);soft=noise(W//13,H//13)
    u=np.minimum(x,1-x);v=np.minimum(y,1-y);d=np.minimum(u*W,v*H)
def add(f):img[:]+=f[:,:,None]
def wash(f,rgb):img[:]+=(np.array(rgb)-img)*np.clip(f,0,1)[:,:,None]
def g(a,w):return np.exp(-(a/w)**2)
def save(m):
    Image.fromarray(np.uint8(np.clip(img,1,254))).save(dest/(m+'.jpg'),quality=93,subsampling=0,optimize=True)
def line(ax,ay,bx,by,a,w,t):
    dx,dy=bx-ax,by-ay
    k=((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)
    q=((y-ay)*dx-(x-ax)*dy)/np.hypot(dx,dy)
    q+=t*(soft*.0013+noise(21,16)*.0028)
    mask=(k>0)*(k<1)
    add(a*mask*(.61*g(q-w,w*.91)-g(q,w*.58)))
for i,m in enumerate(('Kraft_A','Kraft_B','Kraft_C','Flap_A','Flap_B','Flap_C')):
    short=i>2
    start(320 if short else 704,216,[(170,98,51),(167,95,48),(177,104,55)][i%3])
    add(5*fine+3.1*mid+3.6*soft+noise(10,7)*4+noise(W//4,15)*1.6)
    # Paper fibre, crushed edges, slight scuffing, highlights on the broken folds.
    add(-32*g(d,6)-10*g(d,17)+10*g(d-9,5)-11*g(y,.158)+7*g(1-y,.104))
    wash(np.maximum(0,mid+.66*soft+.51*fine-1.74)*.17,[233,180,132])
    for j in range(28):
        a=rng.choice([0.,1.]);b=rng.choice([0.,1.])
        sx,sy=1-2*a,1-2*b
        tx=(.38 if short else .13)
        px=a+sx*tx*rng.random();py=b+sy*.19*rng.random()
        line(px,py,px+sx*tx*rng.random(),py+sy*.28*rng.random(),rng.uniform(-18,19),rng.uniform(.002,.013),1.7)
    if short:
        for a in [0,1]:
            b=.24 if a==0 else .76
            for edge in [0,1]:
                line(a,edge,b,.5,20 if i==4 else 45,.006,.86)
            line(a,.5,b,.5,8,.012,1)
        # A small fan of creases just beneath each crimp on the outer packages.
        for cx in (.308,.692):
            for j in [-1,1]:
                line(cx,1,cx+j*.13,.811,22,.006,1.8)
                line(cx,1,cx+j*.177,.91,16,.008,1.2)
        if i==5:line(.015,.043,.983,.93,31,.009,1.3)
        if i==3:line(.08,.12,.08,.86,-22,.009,1.6)
    else:
        add(g(y-.47-.064*noise(6,4),.12)*noise(3,4)*4)
        for j in [0,1]:
            line(.013,j,.986,j+(1-2*j)*.049,14,.013,1.8)
    save(m)
for m,rgb in [('Deck',(173,131,91)),('Block',(140,103,64)),('Growth',(156,118,84))]:
    start(488 if m=='Deck' else 192,117,rgb)
    if m=='Deck':
        stripe=y*93+noise(24,11)*.85
        layer=noise(11,74)
        add(11*layer+9*noise(48,107)+6*np.sin(stripe)+4*np.sin(stripe*3))
        for a in [.074,.927]:
            for b in [.21,.78]:
                r=np.hypot((x-a)*W,(y-b)*H)
                add(-78*g(r,3)+29*g(r-2.7,.8))
    elif m=='Block':
        add(12*noise(33,14)+10*noise(30,53))
    else:
        r=np.hypot((x-.26)*1.7,y+.25)+noise(15,6)*.015
        add(9*np.sin(61*r)+7*noise(65,33))
    add(14*fine+8*mid+5*soft-33*g(d,5)+14*g(d-5,3))
    wash((mid+soft*.66+fine*.48-1.15)*.53,[114,84,52])
    save(m)
start(128,640,(50,49,50))
add(5*fine+4*soft+4*mid+6*np.cos(x*194)*np.sin(y*524)+13*g(u-.037,.021)-25*g(u,.02))
save('Web')
start(136,72,(148,143,138))
add(18*fine+12*mid+38*g(v-.201,.072)-57*g(v,.13)-34*g(u,.09)-27*g(v-.34,.031))
save('Buckle')
