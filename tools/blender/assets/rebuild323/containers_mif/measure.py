"""Compare midtone sRGB samples, excluding the label and the contact shadows.

The roof is compared in the red elevation, where it is visible with the
same 12-degree camera tilt. On the other sheets it is almost edge-on.
"""
import numpy as np
from pathlib import Path
from PIL import Image
from layout import UNITS, OUT

REFERENCE = Path(__file__).resolve().parents[5] / "zig-out/environment-review/rebuild323/references"


def colour(picture, box):
    return np.median(np.asarray(picture.crop(box))[:,:,:3], axis=(0,1)).astype(int)


def compare(key):
    red = key=="049"
    source = Image.open(REFERENCE / (key+'-box-'+UNITS[key][0]+'.png'))
    areas = {
        'side': ('entry',(100,180,690,350),(113,263,665,404)),
        'sill': ('entry',(80,394,190,405) if red else (75,385,189,398),
                 (112,482,199,493) if red else (112,464,199,476)),
        'fixed': ('left',(258,711,528,819),(234,311,548,425)),
        'door': ('right',(1030,711,1073,755),(294,310,330,362)),
        'zinc': ('right',(1019,604,1027,725) if red else (1007,653,1015,755),(266,237,274,382)),
    }
    if red:
        areas['roof']=('entry',(130,66,532,92),(156,163,633,201))
    print(key,"reference  low  medium  high")
    for name,(angle,photo,render) in areas.items():
        values = [colour(source,photo)]
        for tier in ('','-medium','-high'):
            with Image.open(OUT/(key+tier+'-'+angle+'.png')) as im:
                values.append(colour(im,render))
        print(name, *values)


def metal_samples(picture, ref=None):
    """Four rod centres, avoiding straps, plus all eight cams and saddles.

    The sample masks stop short of the silhouette to avoid mixing door
    enamel with the metal. Compare the shadow, median and lit quantiles.
    """
    if ref is None:
        columns=(270,354,446,530)
        shaft=((210,365),(426,528))
        cams=(147,588)
        guides=(182,555)
        rw,cw,ch,gw,gh=5,11,5,13,9
    elif ref=='049':
        columns=(1023,1103,1181,1264)
        shaft=((586,736),(783,892))
        cams=(535,947)
        guides=(562,916)
        rw,cw,ch,gw,gh=5,10,4,12,10
    else:
        columns=(1011,1097,1181,1273)
        shaft=((632,775),(820,907))
        cams=(587,961)
        guides=(611,933)
        rw,cw,ch,gw,gh=6,10,4,13,9
    def sample(boxes):
        rgb=np.concatenate([np.asarray(picture.crop(box))[:,:,:3].reshape(-1,3) for box in boxes])
        return np.percentile(rgb,[15,50,85],axis=0).round().astype(int)
    return {
        'rods': sample([(x-rw,a,x+rw,b) for x in columns for a,b in shaft]),
        'keepers': sample([(x-cw,y-ch,x+cw,y+ch) for x in columns for y in cams]),
        'saddles': sample([(x-gw,y-gh,x+gw,y+gh) for x in columns for y in guides]),
    }


def compare_hardware(key, tiers=('', '-medium', '-high')):
    with Image.open(REFERENCE/(key+'-box-'+UNITS[key][0]+'.png')) as im:
        target=metal_samples(im,key)
    print(key,'shadow / median / light, sRGB')
    for tier in ['reference',*tiers]:
        if tier=='reference':
            values=target
        else:
            with Image.open(OUT/(key+tier+'-right.png')) as im:
                values=metal_samples(im)
        print(tier or 'low',*(k+str(v.tolist()) for k,v in values.items()))


if __name__ == '__main__':
    for key in UNITS:
        compare(key)
        compare_hardware(key)
