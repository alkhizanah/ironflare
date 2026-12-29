from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/formwork_mif'
ID='056'
ASSET='Wall formwork'
MAT='Shutter | resin ply, zinc and lifting yellow'
PATCH={**{'ply'+str(i):(192*i,0,192,704) for i in range(8)},
       'right':(1536,0,512,112),'left':(1536,112,512,112),'chipped':(1536,224,512,112),
       'waler':(1536,336,512,112),'rail':(1536,448,512,112),'brace':(1536,560,512,144),
       'wood':(0,704,768,128),'wear':(0,832,768,96),'dark':(0,928,768,96),
       'zinc':(768,704,192,320),'thread':(960,704,192,320),'collar':(1152,704,192,320),
       'plate':(1344,704,192,160),'tie':(1344,864,192,160),
       'pad':(1536,704,256,256),'pin':(1792,704,128,128),'silver':(1920,704,128,128),
       'socket':(1792,832,256,192)}
