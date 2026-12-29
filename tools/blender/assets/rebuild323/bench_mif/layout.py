"""Shared stations for the bent straps, slats and hand-cleared banks."""
from pathlib import Path
TEMP=Path('/home/siduck/ssd/tmp/bench_mif')
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
# x, y, semi axes, height, skew, waviness phase. Front edge is south.
BANKS=[(-.680,-.075,.260,.215,.065,.044,1.13),
       (-.149,.108,.496,.056,.038,-.048,3.13),
       (.710,-.228,.147,.046,.020,-.03,5.35),
       (.938,.038,.183,.204,.134,.028,4.17)]
SEAT=(-.24999,-.06999,.11001)
BACK=(.631,.787,.943)
FIX=(-.76,.76)
def rear(z):
    return .178+(z-.58)*.208
def strap(z):
    return rear(z)+.0275*1.0214
