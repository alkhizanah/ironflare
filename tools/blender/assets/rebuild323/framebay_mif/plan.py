from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/framebay_mif'
ID='058'
ASSET='Partial deck shoring bay'
MAT='Single bay | red oxide and galvanized deck'
PATCH={**{s:(0,68*i,1024,68) for i,s in enumerate(('lip','web','post','under','strap','metal','shaft'))},
       'deck':(0,480,512,544),'splice':(512,480,144,240),'bolt':(656,480,112,240),
       'base':(768,480,256,240),'pad':(512,720,256,304),'head':(768,720,256,304)}
