"""Draw a set of dusty woven canvas panels, end gussets and folded hems."""
from pathlib import Path
import os
from PIL import Image
import numpy as np

folder=Path(os.environ['TMPDIR'])/'sandbags_mif'
folder.mkdir(exist_ok=True)
atlas=Image.new('RGB',(1024,1024))
rng=np.random.default_rng(733)
w,h=170,73
Y,X=np.indices((h,w),dtype='f')
x=(X-4)/(w-8)
y=(Y-4)/(h-8)
def noise(n,m):
    return np.array(Image.fromarray(rng.standard_normal((m,n),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
def g(a,r):
    return np.exp(-(a/r)**2)
def sat(a):
    return np.clip(a,0,1)
# Within each course there are sun-bleached flax, darker khaki and
# replacements cut from heavier canvas. The lower bags retain ground dirt.
stops=[0,6,13,19,26,32]
brightness=[127,136,115,124,131,113, 134,140,128,147,139,132,131,
            138,126,149,136,131,146, 149,136,140,155,131,153,138,
            177,136,161,129,154,149]
def make(i):
    end=32<=i<42
    top=42<=i<48
    rear=i>=48
    if end:
        row=(i-32)//2
        source=stops[row] if i%2==0 else stops[row+1]-1
    else:
        source=i-48 if rear else (i if not top else 26+(i-42)%6)
        row=next(j for j in range(5) if stops[j+1]>source)
    value=brightness[source]
    value+=[-7,-1,-8,0,6][row]
    if source in (28,30):value-=7
    if rear:value+=[26,26,28,21,19][row]
    if end:
        value+=[-3,0,-3,-10,-24][row] if i%2==0 else [31,29,15,20,22][row]
    tint=rng.uniform(-4,4)
    dye=np.array([value,value-21+tint*.3,value-(54 if row==4 else 48)+tint],dtype='f')
    f=noise(w,h)
    thread=noise(100,51)
    p=noise(29,14)
    stain=noise(7,4)
    fuzz=noise(58,34)
    # Two crossing threads with slight displacement from cloth strain.
    warp=np.sin(2.09*X+.3*stain+.06*Y)
    weft=np.sin(1.96*Y+.12*p+.07*X)
    v=7*f+4*thread+5*fuzz+3.3*p+4.7*stain+3*noise(5,3)+5.8*warp*weft+3.4*warp
    v-=sat((noise(15,6)+.55*p-1.07)*1.2)*(11+10*(row==0))
    # Folds radiate obliquely from pinched corners. Each fold has a
    # shaded trough, a rolled sunlit shoulder and a tapered termination.
    for s in (0,1):
        u=x if not s else 1-x
        root=.5+rng.uniform(-.24,.24)
        for j in range(5 if not top else 3):
            length=rng.uniform(.08,.28) if j<4 else .45
            slope=rng.uniform(.55,2.1)*(1 if j%2 else -1)
            y0=root+rng.uniform(-.08,.08)
            if j==4:y0=rng.choice([.07,.92]);slope=1.5 if y0<.3 else -1.5
            d=y-y0-slope*u-rng.uniform(-2.1,2.1)*u*u+.008*p+.009*stain
            width=rng.uniform(.018,.057)*(.65+1.9*u)
            strength=rng.uniform(.66,1.16)*g(u,length)
            v+=(23*g(d-width*1.55,width*1.44)-39*g(d,width)-7*g(d+width,width*2))*strength
        v-=24*g(u,.069)+8*g(u,.17)
        if not top:
            # The tucked triangular ear where the closing seam runs out.
            d=u-.018-.178*np.abs(y-root)+.008*stain+.004*p
            v+=(-43*g(d,.012)+22*g(d-.02,.016))*g(y-root,.38)
    for j in range(rng.integers(2,5)):
        u0=rng.uniform(.1,.9)
        y0=rng.choice([.09,.87])
        d=x-u0+rng.uniform(-.39,.39)*(y-y0)+.041*(y-y0)**2+.007*stain
        k=rng.uniform(.009,.025)
        v+=(17*g(d+k,k)-20*g(d,k))*g(y-y0,rng.uniform(.17,.58))
    # Not all closing seams face the camera. Some continue over the top,
    # while others are rolled under and only the corner stitch is visible.
    seams=[.49,.26,.56,.58,.44,.61,.37,.19,.7,.38,.67,.57,.43,.59,.33,.51,.4,.54,.63,.39,.23,.65,.26,.58,.42,.29,.52,.61,.44,.69,.31,.57]
    if top or (end and row in (1,3)) or (rear and source in (2,4,6,8,11,14,15,18,19,22,24,27,28,30)) or (not end and not rear and source in (0,3,4,7,9,10,13,16,18,20,21,23,25,26,29,31)):
        offset=(.52 if end else (1-seams[source] if rear else seams[source]))
        slope=rng.uniform(-.17,.17) if not top else [-.55,.31,.62,-.43,.19,-.79][source-26]
        d=y-offset-slope*(x-.5)+.022*stain+.007*p+.021*np.sin(7*x+i)
        v+=-47*g(d-.025,.017)+25*g(d+.006,.025)-13*g(d+.047,.034)-9*g(d+.038,.009)
        stitches=sat((np.sin(X*1.14+p*.4)+.36)*2)
        v+=(stitches*36-14)*(g(d+.005,.012)+.64*g(d+.043,.011))
    if not top:
        v-=(32+5*(4-row))*g(y-1,.164)+19*g(y,.127)
        if row==0:
            dust=sat((y-.42+.13*stain+.1*p+.052*f)*2.1)
            v-=dust*(18+6*stain+7*fuzz)
    rgb=dye+v[:,:,None]+(stain+p*.72)[:,:,None]*np.array([1.28,.14,-1.48])
    atlas.paste(Image.fromarray(np.clip(rgb,3,254).astype('B')),(i%6*w,i//6*h))
for i in range(80):make(i)
atlas.save(folder/'Field canvas.png')

