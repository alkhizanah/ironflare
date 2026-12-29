from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/frame_mif'
ID='057'
ASSET='Two storey structural frame'
MAT='Erection steel | red oxide and galvanized deck'
PATCH={**{s:(0,96*i,1024,96) for i,s in enumerate(('lip','web','post','under','strap','stair','yellow','guard','shaft'))},
       'metal':(0,864,1024,160),'deck':(1024,0,704,352),'lower':(1024,352,704,352),'riser':(1728,0,320,224),
       'splice':(1728,224,160,160),'bolt':(1888,224,160,160),'base':(1728,384,320,320),
       'pad':(1024,704,320,320),'tread':(1344,704,384,320),'head':(1728,704,320,320)}
