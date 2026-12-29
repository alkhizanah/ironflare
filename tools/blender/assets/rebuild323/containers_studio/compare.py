"""Measure matched colour regions at full resolution, independently for each unit."""
import sys
from pathlib import Path
from PIL import Image
import numpy as np
from charts import UNITS

folder=Path.home()/'ssd/ironflare/rebuild323/studio'
def rgb(path):
    with Image.open(path) as image:
        return np.float32(image.convert('RGB'))
def stats(image,rect):
    x,y,X,Y=rect
    return np.rint(np.median(image[y:Y,x:X],axis=(0,1))).astype(int)
for unit,(name,stencil) in UNITS.items():
    ref=rgb('zig-out/environment-review/rebuild323/references/'+unit+'-box-'+name+'.png')
    red=unit=='049'
    samples=[
        ('wall','entry',(131,187,606,334),(140,275,601,420)),
        ('post','entry',(36,140,52,345),(49,248,60,409)),
        ('rail','entry',(146,108 if red else 96,626,115 if red else 105),(141,204 if red else 182,655,216 if red else 191)),
        ('door','right',(1040,701,1080,747) if red else (1040,727,1080,779),(281,310,325,372)),
        ('jamb','right',(1333,621,1351,681) if red else (1335,664,1354,726),(599,227,619,320)),
        ('bar','right',(1019,595,1027,711) if red else (1007,643,1016,770),(257,212,266,358)),
        ('gasket','right',(1138,604,1145,697) if red else (1135,643,1142,738),(397,222,404,334)),
        ('end','left',(277,647,432,804),(247,287,407,456))]
    if red:samples.append(('roof','entry',(127,68,640,93),(110,162,680,192)))
    for suffix in (['-high'] if '--sample' in sys.argv else ['','-medium','-high']):
        views={}
        print(unit+suffix,'  reference       rendered           delta')
        for label,view,a,b in samples:
            if view=='left' and '--sample' in sys.argv:continue
            if view not in views:views[view]=rgb(folder/f'{unit}{suffix}-{view}.png')
            src=stats(ref,a);dst=stats(views[view],b)
            print(f'{label:8s}',src,dst,dst-src)
