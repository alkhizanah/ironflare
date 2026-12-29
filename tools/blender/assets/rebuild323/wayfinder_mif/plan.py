from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/wayfinder_mif'
ID='042'
ASSET='Wayfinder'
MAT='Wayfinder | oiled fir, zinc and snow'
PATCH={**{'board'+str(i):(0,i*100,1024,100) for i in range(6)},
       **{'post'+str(i):(0,600+i*64,1024,64) for i in range(4)},
       'end':(0,856,88,168),'socket':(88,856,168,168),'nut':(256,856,128,168),
       'strap':(384,856,320,84),'rim':(384,940,160,84),'head':(544,940,160,84),
       'snow':(704,856,320,168)}
# Existing extents in metres, lower to upper.
PLANKS=((-0.36,0.48,1.58,1),(-0.629978,0.51,1.94,-1),(-0.415,0.535,2.30,1))
