"""Sample matched crop regions along the whorls in the two broad elevations.
Selection uses the same masks to suppress gray studio and antialiased edge pixels.
"""
from pathlib import Path
from PIL import Image
import numpy as np
import sys

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/036-spruce.png')
def sample(im,box,kind):
    a=np.asarray(im.crop(box),dtype='f')[:,:,:3]
    r,g,b=a.transpose(2,0,1)
    if kind=='stem':
        return a.mean((0,1))
    if kind=='frost':
        retain=(r>123)&(b>r+7)&(g>r+1)&(g<209)
    else:
        retain=(g>=r*.91)&(g<99)&(b<g+4)&(g>9)
    assert retain.sum()>30,(kind,box,retain.sum())
    return np.median(a[retain],axis=0)

def fmt(t):return '/'.join(str(round(x)) for x in t)
def reports(tags):
    regions=[
        ('stem', 'entry',(266,708,281,724),(399,584,409,592)),
        ('lower', 'entry',(64,535,428,685),(242,447,540,564)),
        ('middle','entry',(139,297,395,472),(303,261,512,397)),
        ('crown','entry',(170,145,371,280),(326,130,488,248)),
        ('frost','entry',(59,316,433,674),(259,265,544,555)),
        ('lower','back',(572,496,988,698),(239,431,552,570)),
        ('middle','back',(622,297,900,477),(272,262,501,391)),
        ('frost','back',(572,295,977,692),(223,276,523,566)),
    ]
    ims=[{name:Image.open(root/('before' if not tag else 'dfkit')/((tag or '036')+'-'+name+'.png')) for name in ('entry','back')} for tag in [None,*tags]]
    print('Region / study / original /',*tags)
    error=[]
    for key,view,a,b in regions:
        ref=sample(sheet,a,key)
        actual=np.array([sample(item[view],b,key) for item in ims])
        print(view,key,fmt(ref),*(fmt(x) for x in actual))
        error.append(abs(actual-ref))
    print('Patch MAE:',np.mean(error,axis=(0,2)).round(2))
if __name__=='__main__':
    reports(sys.argv[1:] or ['036','036-medium','036-high'])
