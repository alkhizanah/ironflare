"""Prismatic sign film, pressed zinc frame and dusty weighted feet."""
N=1536
EXT='.jpg'
RECT={'film':(0,0,1272,896),'back':(0,896,928,640),
      'post':(1272,0,119,896),'fold':(1391,0,145,896),
      'strap':(928,896,338,146),'flange':(1266,896,270,146),
      'mass':(928,1042,608,181),'top':(928,1223,370,313),
      'nut':(1298,1223,238,156),'socket':(1298,1379,238,157)}
MATS=[('Safety yellow',0,.64),('Galvanized steel',.54,.55),('Rubber ballast',0,.86)]
def role(k):
    return 0 if k=='film' else 2 if k in ('mass','top','socket') else 1
SAMPLES=[('yellow', (103, 109, 200, 154), 'entry', (194, 119, 251, 158)), ('chevron', (203, 209, 235, 232), 'entry', (301, 199, 332, 229)), ('back', (861, 114, 1019, 218), 'back', (326, 95, 463, 236)), ('post', (135, 415, 150, 479), 'entry', (198, 429, 212, 479)), ('base', (114, 565, 169, 579), 'entry', (175, 590, 227, 602)), ('saddle', (765, 299, 784, 317), 'back', (194, 295, 214, 312)), ('return', (312, 736, 322, 868), 'left', (396, 140, 406, 195)), ('head', (86, 65, 92, 71), 'entry', (158, 51, 164, 57))]
def paint():
    import surface as s
    import numpy as np
    from surface import rgb,mix,hill,noise
    s.init(33076,N)
    for key,rect in RECT.items():
        x,y,w,h=s.grid(rect)
        salt=noise(w,h)
        d=np.minimum(w*np.minimum(x,1-x),h*np.minimum(y,1-y))
        if key=='film':
            cells=(np.sin(2.2*x*w+1.2*y*h)+np.sin(2.46*y*h)+np.sin(2.2*x*w-1.2*y*h))*.012
            f=1+.015*noise(18,12)+.031*salt+cells-.23*hill(d/5.5)+.14*hill((d-5.7)/2)
            a=rgb((245,172,0),f)
            # Generate the original six-corner left chevron analytically.
            dy=np.abs(2*y-1)
            start=.151+.429*dy/.918
            coverage=np.clip(np.minimum(np.minimum(x-start,start+.258-x)*w,(.918-dy)*h*.5)+.5,0,1)
            a=mix(a,rgb((29,29,30),1+.079*salt+.046*noise(83,78)),coverage)
            dust=np.clip(.9*noise(225,166)+.32*salt-1.16,0,1)*hill((y-1)/.092)
            a=mix(a,(115,72,29),dust*hill((x-.081)/.174))
            a=mix(a,(250,220,126),.92*hill((x+.77*y-1.598)/.0011)*hill((y-.788)/.098))
            for u in (.024,.976):
                for v in (.034,.966):
                    r=np.hypot((x-u)*w,(y-v)*h)
                    a*=(1-.62*hill(r/12))[:,:,None]
                    a=mix(a,rgb((153,138,119),1+.47*hill(((y-v)*h+4)/2)-.41*hill((r-8)/1.9)+.065*salt),r<10)
        else:
            c={'back':(125,123,120),'post':(86,86,84),'fold':(137,131,124),'strap':(202,195,186),'flange':(146,129,113),
               'nut':(144,137,127),'socket':(61,59,57),'mass':(49,48,50),'top':(64,63,64)}[key]
            small=noise(74,63)
            f=1+.034*noise(19,12)+.066*small+.102*salt
            f*=1-.39*hill(d/4.2)+.39*hill((d-5)/2.3)
            a=rgb(c,f)
            if key=='back':
                stain=noise(88,47)+.3*salt
                a=mix(a,(174,169,160),np.clip(stain-1.52,0,1)*.49)
                for j in range(12):
                    u,v=s.pr.uniform(.04,.96),s.pr.random()
                    a+=22*(hill((y-v+.031*x)/.0014)*hill((x-u)/.09))[:,:,None]
                a*=(1-.45*hill((np.abs(x-.5)-.388)/.036)*np.clip((y-.46)*23,0,1))[:,:,None]
            if key in ('post','mass'):
                spread=.31 if key=='mass' else .145
                a=mix(a,(166,128,86),np.clip(1.1*noise(w//6,h//5)+.53*salt-.6,0,1)*hill((y-1)/spread))
            if key in ('flange','nut'):
                r=np.hypot((x-.5)*103,(y-.5)*151)
                f=1-.65*hill((r-35)/4)+.47*hill((r-30)/4)-.4*hill((r-23)/5)+.42*hill((r-18)/3)
                a*=f[:,:,None]
            if key=='post':a*= (1-.36*hill((y-.091)/.004)+.52*hill((y-.081)/.003))[:,:,None]
            if key=='top':
                dist=np.maximum(np.abs(x-.5)*1.9,np.abs(y-.62)*2.8)
                a*= (1-.68*hill(dist/.28)+.39*hill((dist-.39)/.027))[:,:,None]
        s.put(rect,a)
    s.save('076'+EXT)
if __name__=='__main__':paint()
