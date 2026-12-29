"""Fixed sample masks in the generated sheet and matching studio views."""
from pathlib import Path
import numpy as np
from PIL import Image
from plan import ID,OUT,ASSET
import sys
SHEET=Path('zig-out/environment-review/rebuild323/references')/(ID+'-'+ASSET.lower()+'.png')
SAMPLES={
 'leg':('entry',(105,144,129,294),(82,181,109,352)),
 'leg2':('entry',(596,153,618,298),(678,181,706,352)),
 'beam':('entry',(375,61,411,95),(379,87,408,120)),
 'peg':('entry',(355,77,370,96),(350,102,368,129)),
 'rail':('entry',(167,326,549,343),(151,399,619,418)),
 'snow':('entry',(159,47,557,55),(117,66,644,74)),
 'strap':('left',(256,874,278,891),(279,406,301,424))}
def sample(im,box):
    x,y,u,v=box
    return im[y:v,x:u].reshape(-1,3).mean(0).round().astype(int)
def compare(path):
    load=lambda p:np.asarray(Image.open(p).convert('RGB'))
    ref=load(SHEET)
    for key,(view,source,dst) in SAMPLES.items():
        image=load(path.with_name(path.name.replace('-entry','-'+view)))
        print(key,sample(ref,source),sample(image,dst))
if __name__=='__main__':
    for stem in sys.argv[1:] or [ID+'-high']:compare(OUT/(stem+'-entry.png'))
