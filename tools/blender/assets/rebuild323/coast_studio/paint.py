"""Paint the packed sRGB atlas on the CPU. No photographs or external images."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from layout import ATLAS, charts, dimensions, openings, HOUSES

clip = lambda a: np.clip(a, 0, 1)
def blend(a, b, mask):
    return a + (np.array(b)-a)*clip(mask)[...,None]

def plate(key, chart, width, height):
    seed = key*1000 + (chart if isinstance(chart,int) else sum(map(ord,chart)))
    rng = np.random.default_rng(seed)
    def noise(dx, dy=None):
        res = (max(2,round(height/(dy or dx))), max(2,round(width/dx)))
        a = Image.fromarray(rng.standard_normal(res, dtype=np.float32))
        return np.asarray(a.resize((width,height), Image.Resampling.BICUBIC))
    y,x = np.mgrid[0:height,0:width].astype('f')
    u,v = (x-3.5)/(width-8), (y-3.5)/(height-8)
    n1,n2,n5,n12,n30,n80 = [noise(t) for t in (1,2,5,12,30,80)]
    fine = n1*.64 + n2*.56 + n5*.32
    coarse = n12*.42 + n30*.5 + n80*.59
    grain = noise(2,55)*4 + noise(1,12)*5 + n1*3
    lime = (234,228,218) if key not in (215,219) else (236,222,200)
    paint = np.array(HOUSES[key][2])
    def fill(color, value):
        return np.array(color, dtype='f') + value[...,None]
    # Raking highlights on tiny ridges from the brush, aggregate and plaster float.
    relief = n2*.42 + n5*.86 + n12*1.18 + n30*1.9
    slope = np.gradient(relief,axis=0) - np.gradient(relief,axis=1)
    render = 15*slope + 4.7*fine + 5.3*coarse - clip((-n1-1.65)*3)*15
    if isinstance(chart,int):
        span,_,top = dimensions(key,chart)
        X,Z = (2*u-1)*span,v*top
        damp = np.exp(-Z*4)
        rough = np.clip(1.5+fine+coarse,0,3)
        salt = (coarse*.09 + fine*.024)
        wet = clip((.21+salt-Z)*4)
        stain = damp*(11+rough*4)+wet*7
        stain += 23*np.exp(-abs(top-Z)*14) if key not in (206,210) else 0
        stain += clip((.3 - np.minimum(u,1-u))*3)*coarse*2
        # Contact in whitewash underneath each real projecting lintel and sill.
        rim = np.zeros_like(X)
        for xc,b,w,h,style,rise in openings(key,chart):
            dx = abs(X-xc)
            edge = b+h+rise
            outside = np.maximum(dx-w*.5-.07, 0)
            stain += np.exp(-outside*18-abs(Z-b+.105)*13)*27
            stain += np.exp(-outside*20-abs(Z-edge)*21)*24
            if style=='open':
                stain += np.exp(-np.maximum(dx-w*.5-.476,0)*20
                              -np.maximum(abs(Z-b-h*.5+.04)-h*.5,0)*19)*38
            if b>.2:
                rim += np.exp(-abs(dx-w*.47)*18)*clip((b-Z)*15)*clip(1-(b-Z)*1.9)
        stain += rim*(11+noise(2,21)*4)
        if key not in (206,210) and (key!=213 or chart==3):
            spout = 1.67 if chart%2 else -1.78
            stain += (15+noise(2,45)*5)*np.exp(-abs(X-spout+.012*coarse)*16)*clip(1-(top-Z)*.84)
        wash = fill(lime,render-stain)
        # Broken pockets of old repair, separated by intact whitewash.
        shape = np.full_like(X, -5.)
        for _ in range(3):
            cx = rng.choice([-1,1])*rng.uniform(.72,span)
            r = rng.uniform(.11,.30)
            shape = np.maximum(shape,1-((X-cx)/r)**2-((Z-rng.uniform(.025,.14))/(r*.58))**2)
        shape += .45*coarse+.28*n5+.22*fine
        wall = blend(wash,fill([195,178,152], render*1.6-stain),clip(shape*4+.54))
        wall = blend(wall,fill([168,148,121],render*2.2-stain),clip((shape-.33)*5))
        if key in (206,210):
            # The wave-washed course picks up colour in pockets, strongest at its toes.
            high = .46 if key==206 else .18
            tide = clip((high+.067*coarse+.026*fine-Z)*80)
            wall = blend(wall,fill([74,121,144],render*1.35-stain*.65),
                         tide*clip(.84+.27*coarse+.20*fine))
            wall = blend(wall,fill([95,103,95],render*1.5),clip((high*.45-Z+.06*coarse)*20)*.88)
        return wall
    if chart=='glass':
        # Reflected islands and a fragment of a sunlit neighbouring façade.
        sky = fill([70,102,125],v*32-15+n80*14+fine*1.8)
        horizon = .47+.034*n80+.008*n12
        sea = fill([46,69,78],v*18+noise(18,2)*3)
        glass = blend(sky, sea, clip((horizon-v)*70))
        glass = blend(glass,fill([111,109,95],coarse*4), ((u<.36)&(v<.45+.14*u))*.64)
        glass = blend(glass, [34,43,46], ((abs(u-.17)<.061)&(v<.4)&(v>.21))*.93)
        glass = blend(glass, [26,38,43], ((u>.78)&(v<.56))*.72)
        return glass * (.53+.35*v-.21*clip((v-.82)*6)+.09*coarse)[...,None]
    if chart in ('leaf','fluted','door','paint','dark','light','oak','sea'):
        hue = {'oak':(133,92,59),'dark':paint*.66,'light':paint*1.23,
               'sea':(40,92,158)}.get(chart,paint)
        planks = fill(hue,grain+coarse*6+fine*3)
        edge = np.minimum.reduce([u,1-u,v,1-v])
        scratches = clip((noise(1,10)+.54*fine+.5*n12-2.1)*3)
        weather = clip((.046-edge)*22)*clip((fine+n5+.4)*1.8)
        planks = blend(planks,fill((190,161,122),fine*18),.39*weather+scratches*.39)
        if chart in ('leaf','fluted'):
            h = np.minimum(abs(v-.5),np.minimum(v,1-v))
            d = np.minimum(h-.07, np.minimum(u,1-u)*.38-.048)
            louvres = (v*14)%1 if chart=='fluted' else (u*4)%1
            slat = 4+21*(.5-louvres)-clip((louvres-.79)*7)*42+clip((.12-louvres)*14)*15
            planks = blend(planks,fill(hue,slat+fine*5+coarse*6+noise(24,2)*4),clip(d*450))
            planks -= (np.exp(-abs(d)*180)*34)[...,None]
        if chart=='door':
            for left,right in [(.092,.451),(.549,.908)]:
                for a,b in [(.061,.25),(.29,.466),(.526,.946)]:
                    t = np.minimum.reduce([u-left,right-u,(v-a)*2,(b-v)*2])
                    panel = -34*clip(t*85)+29*clip((t-.032)*81)+11*np.exp(-abs(t-.05)*110)
                    planks += panel[...,None]
            planks *= (.70+.3*clip(edge*13))[...,None]
        return planks
    if chart=='tiles':
        X,Y = u*6, v*7
        X+=.5*(np.floor(Y)%2)
        joints = np.minimum(abs(X-X.round()),abs(Y-Y.round()))
        return fill((199,181,156),render+noise(37,22)*7-clip((.035-joints)*65)*46)
    if chart=='iron':
        return blend(fill((48,46,42),fine*12+coarse*5),fill((134,80,48),fine*13),clip((coarse+fine-1.02)*1.9))
    if chart=='brass':
        return fill((193,137,60),fine*9+coarse*17+22*v)
    if chart=='flower':
        return fill((186,18,84),fine*6+coarse*13+v*28)
    if chart=='plant':
        return fill((56,90,32),fine*6+coarse*12+v*26)
    color = {'wash':lime,'limestone':(211,197,172),'reveal':(174,160,141),
             'shadow':(129,119,106),'soot':(32,32,30),'amber':(244,178,80),
             'terracotta':(176,89,57),'roof':(210,196,175),'lid':(222,214,201),
             'vault':(220,214,202)}[chart]
    return fill(color,render + 4*coarse)

def bake(key, folder):
    height, rects = charts(key)
    atlas = Image.new('RGB',(ATLAS,height))
    for tag,(x,y,w,h) in rects.items():
        atlas.paste(Image.fromarray(plate(key,tag,w,h).clip(0,255).astype('uint8')),(x,y))
    atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(folder/f'{key}.png',compress_level=2)

if __name__=='__main__':
    folder = Path('/home/siduck/ssd/tmp/coast_studio')
    folder.mkdir(exist_ok=True)
    for number in sys.argv[1:]:
        bake(int(number),folder)

