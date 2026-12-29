from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/skirack_mif'
ID='033'
ASSET='Skirack'
MAT='Trestle | weathered honey larch, zinc and snow'
PATCH={'shaft':(0,0,1024,134),'leg0':(0,134,1024,97),'leg1':(0,231,1024,97),
       'leg2':(0,328,1024,97),'leg3':(0,425,1024,97),
       'rail0':(0,522,1024,100),'rail1':(0,622,1024,100),
       'peg0':(0,722,512,126),'peg1':(512,722,512,126),
       'end':(0,848,196,176),'dark':(196,848,150,176),'dark2':(346,848,150,176),
       'snow':(496,848,300,176),'strap':(796,848,136,176),'zinc':(932,848,92,176)}
PEGS=[-.66+.19*i for i in range(8)]
