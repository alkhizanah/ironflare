from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/pylon_mif'
ID='029'
ASSET='Pylon'
MAT='Lift | forest enamel, zinc and granite'
PATCH={'shaft':(0,0,320,1024),'stone':(320,0,704,180),
       'dish':(320,180,256,256),'tread':(576,180,448,128),'steel':(576,308,448,128),
       'beam':(320,436,704,87),'brace':(320,523,448,96),'plate':(768,523,170,185),
       'dark':(938,523,86,185),'band':(320,619,448,89),'snow':(320,708,368,158),
       'frame':(320,866,368,158),'grate':(688,708,336,316)}
