"""Measured, corresponding rectangles. Report mean sRGB and scalar contrast."""
from pathlib import Path
import numpy as np
from PIL import Image
import sys
from layout import ROOT
SHEET=Path('zig-out/environment-review/rebuild323/references/213-cube1.png')
SAMPLES={
 'plaster':('entry',[(92,178,288,245)],[(178,228,365,285)]),
 'blank':('left',[(116,850,489,1128)],[(183,291,588,539)]),
 'upper glass':('entry',[(408,301,430,346),(448,301,469,346)],[(480,334,507,386),(525,334,551,386)]),
 'lower glass':('entry',[(408,364,430,413),(448,364,469,413)],[(480,405,507,457),(525,405,551,457)]),
 'shutter':('entry',[(344,289,386,425)],[(417,332,456,459)]),
 'lamp':('entry',[(300,298,315,319)],[(373,336,389,357)]),
 'door':('entry',[(159,299,242,387)],[(234,334,324,412)])}
def sample(im,boxes):
    cols=np.concatenate([im[y:v,x:u].astype(float).reshape(-1,3) for x,y,u,v in boxes])
    return cols.mean(0).round().astype(int),round(cols.mean(1).std(),1)
def compare(path):
    load=lambda p:np.asarray(Image.open(p).convert('RGB'))
    ref=load(SHEET)
    for key,(view,source,dst) in SAMPLES.items():
        image=load(path.with_name(path.name.replace('-entry','-'+view)))
        print(key,*sample(ref,source),*sample(image,dst))
if __name__=='__main__':
    for stem in sys.argv[1:] or ['213-high']:compare(ROOT/'mif'/(stem+'-entry.png'))
