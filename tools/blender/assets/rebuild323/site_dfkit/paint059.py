"""Individual powder coat chips, perforated backing and die-cast hardware."""
N=1536
EXT='.jpg'
RECT={f'door{i}':(i*384,0,384,532) for i in range(4)}
RECT.update({'shell':(0,532,944,460),'end':(944,532,592,460),'roof':(0,992,768,316),'mesh':(768,992,432,316),
             'iron':(1200,992,336,316),'sill':(0,1308,854,92),'skid':(0,1400,854,72),'lip':(0,1472,412,64),'slat':(412,1472,442,64),
             'panel':(854,1308,244,173),'seal':(854,1481,244,55),'screen':(1098,1308,193,66),'zinc':(1098,1374,193,85),'filler':(1098,1459,193,77),
             'hinge':(1291,1308,140,118),'lock':(1431,1308,105,118),'amber':(1291,1426,81,110),'green':(1372,1426,82,110),'ivory':(1454,1426,82,110)})
MATS=[('Golden enamel',.025,.63),('Mild steel',.23,.71),('Galvanized',.34,.58),('Control glass',.08,.31)]
def role(k):
    if k in ('iron','skid','seal','mesh','panel'):return 1
    if k in ('hinge','zinc','lock','slat','filler'):return 2
    if k in ('screen','amber','green','ivory'):return 3
    return 0
SAMPLES=[('amber',(521,203,533,214),'entry',(575,238,585,250)),('green',(554,203,565,214),'entry',(607,238,619,250)),('ivory',(589,203,598,214),'entry',(643,238,657,250)),('hinge',(301,190,313,205),'entry',(325,231,346,247)),('panel',(508,219,599,225),'entry',(559,261,629,266)),('handle',(344,70,443,78),'entry',(332,103,462,109)),('filler',(564,101,598,109),'entry',(596,136,634,145)),('mesh',(115,212,252,221),'entry',(130,263,257,269)),('door',(320,218,412,346),'entry',(354,247,449,373)),('end',(279,688,444,711),'left',(322,231,458,252)),
('slat',(312,746,412,755),'left',(348,275,451,284)),('louver',(123,194,228,203),'entry',(150,243,265,253)),
('screen',(526,236,589,247),'entry',(584,278,644,286)),('skid',(100,485,542,499),'entry',(188,565,570,584)),
('exhaust',(159,68,198,103),'entry',(166,101,205,144)),('plinth',(105,420,580,447),'entry',(125,489,625,516))]
def paint():
    import surface as s
    import numpy as np
    from surface import hill,mix,rgb,noise
    s.init(7959,N)
    cols={'shell':(250,177,0),'end':(237,165,0),'roof':(243,167,8),'mesh':(34,28,24),'iron':(61,60,58),'sill':(248,168,0),'skid':(68,61,55),'lip':(246,167,0),'slat':(178,168,157),'panel':(106,103,96),'seal':(21,16,13),'screen':(69,79,84),'zinc':(140,131,120),'filler':(125,111,97),'hinge':(130,116,105),'lock':(128,118,100),'amber':(231,116,1),'green':(75,89,76),'ivory':(209,184,150)}
    for k,rect in RECT.items():
        x,y,w,h=s.grid(rect);dx=np.minimum(x,1-x);dy=np.minimum(y,1-y)
        d=np.minimum(dx*w,dy*h)
        grain=noise(w,h);noise2=noise(w//3,h//3)
        f=1+.027*grain+.012*noise(32,25)+.011*noise(9,8)
        f*=1-.34*hill(d/2.8)+.139*hill((d-4.3)/1.65)
        if role(k) in (1,2):f*=1+.104*grain+.05*noise(90,39)+.066*noise(13,7)
        if k.startswith('door'):
            f*=1-.069*hill((y-.97)/.066)-.076*hill(y/.04)
            if k=='door1':
                f*=1-.19*hill((y-.432)/.026)*hill((x-.5)/.316)
        if k in ('shell','end'):f*=1-.21*hill(y/.046)-.13*hill((y-.98)/.058)
        if k in ('sill','skid'):f*=1-.21*hill((y-.958)/.085)
        if k in ('lip','slat'):f*=1-.24*hill(y/.256)+.2*hill((y-.878)/.038)
        if k=='mesh':
            pitch=10
            row=y*h/pitch
            r=np.hypot((x*w/pitch+.5*(row.astype(int)%2))%1-.5,row%1-.5)
            f*=.21+1.92*np.clip((r-.31)*9,0,1)*(.66+.23*grain)
            f*=1-.75*hill(d/21)
        if k=='screen':
            f*=1-.43*hill(d/8)+.26*hill((d-4)/1.5)+.22*hill((x+y*.35-.39)/.123)
        if k in ('hinge','lock'):f*=.89+.39*hill((x-.396)/.124)-.34*hill((dx-.38)/.022)
        if k in ('amber','green','ivory'):f*=1+.32*hill((y-.078)/.035)-.19*hill((y-.888)/.08)
        a=rgb(cols.get(k,(252,179,0)),f)
        # Small knocked chips grow from corners outward through the primer.
        if k not in ('mesh','seal','screen','amber','green','ivory'):
            wear=.76 if k=='sill' else .32 if k in ('skid','roof','lip','slat') else .33
            pits=noise(w//4,h//4)+.4*noise2+.23*grain+1.02*hill(d/13)+wear
            if k=='skid':pits+=.22*hill((y-.923)/.071)
            mask=np.clip((pits-2.72)*2.46,0,1)
            a=mix(a,(235,198,155),(.23 if role(k)==1 else .62)*np.roll(mask,-1,0))
            a=mix(a,rgb((84,61,39) if not role(k) else (110,71,43),1+.27*grain),mask)
        if k in ('hinge','panel','lock'):
            for u in (.13,.87) if k=='hinge' else (.062,.938) if k=='panel' else (.5,):
                for v in (.17,.83) if k!='panel' else (.083,.917):
                    r=np.hypot((x-u)*w,(y-v)*h)
                    a*=1-.68*hill(r/9)[:,:,None]
                    a=mix(a,rgb((183,172,154),f*.86+.41*hill(((y-v)*h+3)/1.6)),r<5.8)
                    a=mix(a,(64,49,33),r<2.8)
        s.put(rect,a)
    s.save('059'+EXT)
if __name__=='__main__':paint()
