"""UV chart extents, measured lift registration and common staging paths."""
from pathlib import Path
STAGE=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
WORK=Path('/home/siduck/ssd/tmp/chair_dfkit')
SIZE=1024
GRIP=(.466,-.010,3.84)
CHART={
    'fir':(0,0,512,256), 'pad':(512,0,512,144), 'inset':(512,144,256,112),
    'snow':(768,144,256,112), 'iron':(0,256,256,256),'alloy':(256,256,256,256),
    'braid':(512,256,256,120), 'strand':(768,256,128,128), 'pin':(896,256,128,128),
    'strap':(512,384,64,256),'clamp':(576,384,256,128),'sleeve':(832,384,192,128),
    'black':(576,512,256,128),'foot':(832,512,192,128),
    'socket':(0,512,256,128),'hinge':(256,512,128,128),'bracket':(384,512,128,128),
    **{'board'+str(j):(0,640+j*96,1024,96) for j in range(4)}
}
