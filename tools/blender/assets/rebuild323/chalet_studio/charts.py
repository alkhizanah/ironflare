"""Shared chart dimensions in pixels, increasing V from the bottom."""
SIZE=2048
CHART={tag:(0,120*i,1536,120) for i,tag in enumerate(('pine','cedar','larch','smoke','batten','shutter'))}
CHART.update(end=(1536,0,256,256), glass=(1536,256,256,464), metal=(1792,0,256,128),
             louver=(1792,128,256,592),snow=(0,720,768,768),stone=(768,720,1280,768),
             boards=(0,1488,896,560),clapboard=(896,1488,896,560),
             soot=(1792,1488,256,112),shadow=(1792,1600,256,112),
             latch=(1792,1712,256,112),pale=(1792,1824,256,112),block=(1792,1936,256,112))
