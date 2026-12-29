"""The original 011 modules use grade z=0 on top of a buried one-metre skirt."""
from pathlib import Path
WORK=Path('/home/siduck/ssd/tmp/chalet_dfkit')
STAGE=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
W,D=5.4,4.2
SILL=(1.16,4.776)
HEIGHT=(1.488,1.542)
TOP=6.665
POSTS=(-5.10,-2.55,0,2.55,5.10)
TILES={
    'grain':(0,0,1024,120),'oiled':(0,120,1024,120),
    'boards':(0,240,1024,512),'snow':(0,752,1024,784),
    'leaf':(1024,0,192,448),'door':(1216,0,320,536),
    'pin':(1024,448,192,88),'metal':(1024,536,256,112),
    'end':(1280,536,256,256),'post':(1024,648,128,504),
    'pierced':(1152,648,128,504),'ashlar':(1280,792,256,360),
    'pane':(1024,1152,256,384),'other':(1280,1152,256,384)
}
def apertures(side):
    holes=[]
    for floor in [0,1]:
        x=2.005 if side%2 else (3.06 if side==0 else 2.88)
        centers=[-x,0.,x] if floor and side==0 else [-x,x]
        for c in centers:
            holes.append(('win',c,SILL[floor],1.372,HEIGHT[floor]))
    if side==0:holes.append(('door',0.,.065,1.695,2.681))
    return holes
