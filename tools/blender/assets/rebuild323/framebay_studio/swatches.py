"""Dedicated charts for rolled, press-formed and cast parts."""
W,H=1536,1536
charts={'column':(0,0,1536,152),'web':(0,152,1536,136),'edge':(0,288,1536,116),
        'dark':(0,404,1536,104),'deck':(0,508,1536,399),'rib':(0,907,1536,99),
        'gusset':(0,1006,530,530),'cleat':(530,1006,265,530),
        'sole':(795,1006,369,368),'cap':(1164,1006,372,368),
        'nut':(795,1374,162,162),'stud':(957,1374,162,162),
        'pad':(1119,1374,417,162)}
def uv(kind,u,v):
    x,y,w,h=charts[kind]
    return (x+5+(w-10)*u)/W,1-(y+h-5-(h-10)*v)/H
