from pathlib import Path
STAGE=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
WORK=Path('/home/siduck/ssd/tmp/skirack_dfkit')
SIZE=1536
CHART={'beam':(0,0,1536,180),'railFalse':(0,180,1536,124),'railTrue':(0,304,1536,124),
       **{'leg'+str(i):(0,428+144*i,1536,144) for i in range(4)},
       'heart':(0,1004,320,240),'snow':(0,1244,520,292),'peg':(320,1004,640,128),
       'tie':(320,1132,640,112),'across':(520,1244,640,116),'edge':(520,1360,640,88),
       'shade':(520,1448,640,88),'strap':(960,1004,200,200),'zinc':(960,1204,200,40),
       'iron':(1160,1004,376,156),**{'cut'+str(i):(1160+i%2*188,1160+i//2*188,188,188) for i in range(4)}}
