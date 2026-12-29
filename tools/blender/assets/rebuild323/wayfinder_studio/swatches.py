"""Use one packed albedo at every distance. Units in metres and pixels."""
boards=[(-.355,.501,1.58),(-.62998,.54322,1.94),(-.419,.534,2.30)]
W,H=1536,1280
charts={**{f'face{i}':(0,192*i,840,192) for i in range(3)},
        **{f'back{i}':(840,192*i,696,192) for i in range(3)},
        'shaft':(0,576,1536,154),'shaft2':(0,730,1536,154),
        'edge':(0,884,784,88),'end':(784,884,100,396),
        'shoe':(0,972,308,308),'iron':(308,972,180,154),
        'rear':(488,972,148,154),'washer':(636,972,148,154),
        'bolt':(308,1126,178,154),'plate':(486,1126,298,154),
        'snow':(884,884,652,396)}

def uv(name,u,v):
    x,y,w,h=charts[name]
    return ((x+5+(w-10)*u)/W,1-(y+h-5-(h-10)*v)/H)
