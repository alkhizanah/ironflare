from pathlib import Path
import os
TMP=Path(os.environ['TMPDIR'])/'mast_asset'
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
PATCH={
 'leg':(0,0,160,1024),'brace':(160,0,96,512),'wire':(160,512,96,512),
 'panel':(256,0,256,352),'back':(512,0,256,352),'box':(768,0,256,352),
 'clamp':(256,352,256,96),'alloy':(512,352,256,96),'iron':(768,352,256,96),
 'ceramic':(256,448,512,112),'vane':(768,448,256,112),
 'wood':(256,560,512,144),'anchor':(768,560,256,256),
 'snow':(256,704,384,320),'stake':(640,704,64,320),'sleeve':(704,704,64,320),
 'cup':(768,816,128,208),'dark':(896,816,128,80),'sole':(896,896,128,128)}
