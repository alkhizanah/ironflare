"""Atlas charts separated by five pixels of flood padding."""
W,H=2048,1536
PAL={'panel':(0,0,1152,682),'light':(0,682,1152,253),'beam':(0,935,1152,190),
     'floor':(0,1125,1152,411),'snow':(1152,0,896,495),
     'iron':(1152,495,896,106),'zinc':(1152,601,896,89),'blue':(1152,690,896,124),
     'green':(1152,814,896,105),'rope':(1152,919,896,62),'yellow':(1152,981,896,94),
     'glass':(1152,1075,423,461),'concrete':(1575,1075,473,195),
     'ramp':(1575,1270,473,166),'case':(1575,1436,473,100)}
ROWS={'panel':14,'light':4,'beam':3,'floor':12}
def uv(name,u,v):
    x,y,w,h=PAL[name]
    return ((x+5+(w-10)*u)/W,1-(y+h-5-(h-10)*v)/H)
