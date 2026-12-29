"""Padded grain-aligned atlas rectangles for the shelter."""
W,H=2048,1536
PAL={
    'pine':(0,0,1024,680),'board':(0,680,1024,508),'beam':(0,1188,1024,176),
    'light':(0,1364,1024,172),'glass':(1024,0,340,340),'end':(1364,0,340,340),
    'iron':(1704,0,344,170),'zinc':(1704,170,344,170),
    'snow':(1024,340,1024,568),'rock':(1024,908,1024,628),
}
ROWS={'pine':10,'board':8,'beam':3,'light':3}
def uv(name,u,v):
    x,y,w,h=PAL[name]
    return ((x+5+(w-10)*u)/W,1-(y+h-5-(h-10)*v)/H)
