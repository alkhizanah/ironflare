"""Directional atlas regions, with a five texel duplicate border."""
W,H=1536,1536
charts={'upright':(0,0,1536,118),'oxide':(0,118,1536,117),'web':(0,235,1536,129),
        'paint':(0,364,1536,96),'edge':(0,460,1536,87),'under':(0,547,1536,257),
        'pan':(0,804,768,174),'fold':(0,978,768,98),'shaded':(768,804,768,174),'lowfold':(768,978,768,98),'dark':(0,1076,1536,87),
        'foot':(0,1163,352,373),'head':(352,1163,352,373),'washer':(704,1163,332,373),
        'tread':(1036,1163,500,127),'sill':(1036,1290,500,115),'noser':(1036,1405,500,131)}
def uv(kind,u,v):
    x,y,w,h=charts[kind]
    return (x+5+(w-10)*u)/W,1-(y+h-5-(h-10)*v)/H
