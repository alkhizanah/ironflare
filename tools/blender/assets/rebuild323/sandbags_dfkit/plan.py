from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
TMP=Path.home()/'ssd/tmp/sandbags_dfkit'
ID='073'
ASSET='Five courses of earth-filled canvas'
MAT='Flax and dusty cotton | hand-stitched hems'
ROWS=[(0,6),(6,7),(13,6),(19,7),(26,6)]
PATCH={74:(1920,896,128,128),**{i:(256*(i%8),112*(i//8),256,112) for i in range(64)},
       **{64+i:(192*i,896,192,128) for i in range(10)}}
