"""Routed tubes, individual sawn faces and scanned-style zinc coupler detail."""
N=1024
EXT='.jpg'
MATS=[('Safety yellow',0,.65),('Galvanized fittings',.54,.53),('Sawn deck',0,.87)]
RECT={f'tube{i}':(0,62*i,1024,62) for i in range(4)}
RECT['brace']=(0,248,1024,56)
for i in range(4): RECT['board'+str(i)]=(0,304+i*87,1024,87)
for i in range(2): RECT['toe'+str(i)]=(0,652+i*75,1024,75)
RECT.update({'shoe':(0,802,244,222),'band':(244,802,468,138),'bolt':(712,802,178,170),
             'end':(244,940,468,84),'cap':(890,802,134,134),'lip':(890,936,134,88),'nut':(712,972,178,52)})
def role(k):
    if k.startswith('tube') or k=='cap':return 0
    if k.startswith(('board','toe')):return 2
    return 1
SAMPLES=[('toe',(207,165,455,187),'entry',(233,211,578,241)),('pole',(82,67,89,147),'entry',(56,83,65,130)),('rail',(120,108,443,112),'entry',(100,141,422,148)),('clamp',(78,188,93,211),'entry',(52,245,66,271)),('brace',(349,316,354,322),'entry',(394,396,399,400)),('plate',(72,483,98,487),'entry',(46,598,72,603)),('board',(283,732,305,748),'left',(319,229,341,254))]
def paint():
    import surface as s
    from surface import hill,mix,noise,rgb
    import numpy as np
    s.init(71074,N)
    for k,rect in RECT.items():
        if role(k)==2:
            s.timber(k,rect,(171,118,59) if k.startswith('toe') else (149+int(k[-1])*4,104,63),edge=k.startswith('toe'))
            continue
        c={'brace':(169,164,156),'shoe':(112,91,62),'bolt':(114,100,86),'band':(140,137,130),'end':(107,93,74),
           'nut':(83,64,46),'lip':(124,95,55)}.get(k,(242,178,21))
        a=s.alloy(k,rect,c,.56 if role(k)==0 else .18)
        x,y,w,h=s.x,s.y,s.w,s.h
        d=np.minimum(y,1-y)
        if k=='band':
            # Two halves of each scaffold clamp, seating lips and hinge eyes.
            f=1-.48*hill(d/.073)+.42*hill((d-.095)/.042)-.52*hill((y-.505)/.022)+.24*hill((y-.46)/.039)
            for u in [.06,.31,.56,.81]:
                f-=.49*hill((x-u)/.007)
                f+=.31*hill((x-u+.011)/.006)
                for v in [.26,.74]:
                    r=np.hypot((x-u-.05)*w,(y-v)*h)
                    f-=.59*hill(r/13)
                    f+=.56*hill((r-9)/2.6)
                    f+=.49*hill((r-4)/2.1)
            a*=f[:,:,None]
        if k in ('bolt','shoe','cap'):
            r=np.hypot(x-.5,y-.5)
            a*=(1-.5*hill((r-.36)/.036)+.48*hill((r-.41)/.025)-.41*hill(r/.16))[:,:,None]
        if k=='end':
            for u in [.07,.93]:
                r=np.hypot((x-u)*w,(y-.5)*h)
                a*=(1-.61*hill(r/14)+.68*hill((r-9)/2.5))[:,:,None]
            a*=(1-.57*hill(d/.08)+.53*hill((d-.09)/.046))[:,:,None]
        s.put(rect,a)
    s.save('074'+EXT)
if __name__=='__main__':paint()
