from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/palm_mif'
ID='043'
ASSET='Cocos nucifera'
MAT='Coconut palm | silver trunk and pinnate fronds'
PATCH={'bark':(0,0,512,1024),**{i:(512+768*(i%2),256*(i//2),768,256) for i in range(8)}}
