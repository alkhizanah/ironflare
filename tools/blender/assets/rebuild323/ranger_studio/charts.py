SIZE=2048
TIMBER=('pine','cedar','larch','smoke','red')
CHART={t:(0,i*116,1376,116) for i,t in enumerate(TIMBER)}
CHART.update(flag=(1376,0,672,416),end=(1376,416,164,164),iron=(1540,416,164,164),
             snow=(1704,416,344,164),slate=(0,580,2048,720),stone=(0,1300,1140,216),
             wall=(0,1516,900,532),vertical=(900,1516,356,532),door=(1256,1516,218,532),glass=(1474,1516,574,266),
             shutter=(1474,1782,574,266),rock=(1140,1300,288,216),zinc=(1428,1300,620,216))
