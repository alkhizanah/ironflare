"""Median sRGB checks on the shutter front, back and jack."""
import numpy as np
from pathlib import Path
from PIL import Image
def compare(num,rois):
    refs=Path('zig-out/environment-review/rebuild323/references')
    out=Path.home()/'ssd/ironflare/rebuild323/dfkit'
    def read(path):return np.asarray(Image.open(path))[:,:,:3]
    ref=read(next(refs.glob(num+'-*.png')))
    def med(im,box):
        x,y,X,Y=box
        return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)
    for tier in ('','-medium','-high'):
        print(num+tier)
        for name,view,source,sample in rois:
            path=out/(num+tier+'-'+view+'.png')
            if path.exists():print(name,'study',*med(ref,source),'studio',*med(read(path),sample))
if __name__=='__main__':
    compare('056',[('ply','entry',(70,238,149,316),(124,266,215,347)),('upright','entry',(50,245,56,403),(107,275,114,421)),
      ('backing','back',(831,252,921,284),(279,274,369,305)),('waler','back',(808,444,863,458),(274,490,307,504)),
      ('jack','entry',(149,466,155,518),(230,487,236,535)),('plank','back',(885,150,980,167),(342,164,434,188))])
