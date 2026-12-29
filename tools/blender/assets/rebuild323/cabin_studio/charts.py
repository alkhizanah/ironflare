"""Pixel boundaries within the vertically stacked cabin texture atlas."""
SIZE=2048
CHART={}
for i, name in enumerate(['pine','cedar','larch','smoke','batten','shutter']):
    CHART[name]=(0,128*i,1536,128)
for i,name in enumerate(['end','glass','metal','ice']):
    CHART[name]=(1536+(i%2)*256,(i//2)*384,256,384)
CHART.update(snow=(0,768,1024,768),stone=(1024,768,1024,768),
             boards=(0,1536,768,512), shingle=(768,1536,768,512),
             soot=(1536,1536,512,128),shadow=(1536,1664,512,128),
             latch=(1536,1792,512,128),pale=(1536,1920,512,128))
