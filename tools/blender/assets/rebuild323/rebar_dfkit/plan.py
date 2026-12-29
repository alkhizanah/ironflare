from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
TMP=Path.home()/'ssd/tmp/rebar_dfkit'
ID='071'
ASSET='Bent reinforcement and bundled bar'
MAT='Mill scale | sawn timber and binders'
PATCH={'rib':(0,0,1024,186),'bundle':(0,186,1024,214),'rod':(0,400,1024,180),
       'wood':(0,580,1024,164),'tie':(0,744,544,130),'wire':(0,874,544,150),
       'strap':(544,744,128,280),'sawn':(672,744,176,280),'cut':(848,744,176,280)}
