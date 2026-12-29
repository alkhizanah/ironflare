"""Alpine chalet, elevations in metres. Facades are measured looking inward."""
from pathlib import Path
TEMP=Path('/home/siduck/ssd/tmp/chalet_mif')
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
# U and V are mapped with a two pixel gutter inside each swatch.
ATLAS={
    'masonry':(0,0,1024,768),'siding':(0,768,1024,512),'snow':(0,1280,1024,416),'shade':(0,1696,1024,224),
    'cornice':(0,1920,1024,128),'oak':(1024,0,1024,128),'larch':(1024,128,1024,128),
    'dark':(1024,256,1024,128),'fascia':(1024,384,1024,128),
    **{f'glass{i}':(1024+i%3*170,512+i//3*256,170,256) for i in range(6)},
    'shutter':(1536,512,224,512),'door':(1760,512,288,512),
    'gable':(1024,1024,1024,384),'quoin':(1024,1408,384,256),'end':(1408,1408,256,256),
    'iron':(1664,1408,192,256),'post':(1856,1408,192,256),
    'carve0':(1024,1664,128,384),'carve1':(1152,1664,128,384),
    'carve2':(1280,1664,128,384),'carve3':(1408,1664,128,384),
    'reveal':(1536,1664,256,384),'green':(1792,1664,256,384)}
def fenestration(side,storey):
    if storey:
        if not side:xs=(-3.17,0,3.17)
        elif side==2:xs=(-3.17,3.17)
        else:xs=(-2.04,2.04)
        return [(x,4.39 if side%2 else 4.736,1.30,1.56 if side%2 else 1.635) for x in xs]
    xs=(-3.3,3.3) if not side%2 else (-2.04,2.04)
    return [(x,1.186,1.282,1.544) for x in xs]
