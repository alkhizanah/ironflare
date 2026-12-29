"""Alpine larch seat. All extents are in metres, in the game's unshifted bench pivot."""
from pathlib import Path
from math import radians
WORK=Path('/home/siduck/ssd/tmp/bench_dfkit')
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
PANELS=(-.25,-.07,.11)
STILES=(-.76,.76)
RAILS=(.635,.795,.955)
LEAN=radians(-11.2)
# Compressed snow footprints on the wood. The outer few millimetres are in
# albedo, so the geometric lip can feather out into sharp granular fragments.
SHELVES=[
    (-.692,-.071,.263,.203,.054,-.13),
    (-.406,.128,.369,.049,.027,-.025),
    (.056,.098,.286,.049,.021,-.094),
    (.707,-.224,.134,.039,.016,.046),
]
SIDE=1536
RECT={'stone':(0,960,512,576),'snow':(512,960,416,576),
      'strap':(928,960,96,576),'bolt':(1024,960,128,176),'iron':(1024,1136,128,400)}
for j in range(6):
    RECT['b%d'%j]=(0,j*128,1536,128) if j<3 else (0,384+(j-3)*96,1536,96)
    RECT['edge%d'%j]=(0,672+j*48,1536,48)
    RECT['end%d'%j]=(1152+(j%2)*192,960+(j//2)*192,192,192)
