"""Weathered zinc and timber atlas. Only the thin sawn cross-sections use a mask."""
N=1024
EXT='.png'
MATS=[('Zinc poles',.53,.48),('Pole mouths',.51,.48),('Sawn timber',0,.82),('Cradle',.41,.67)]
RECT={f'zinc{i}':(0,80*i,1024,80) for i in range(4)}
for i in range(5):RECT['timber'+str(i)]=(0,320+i*73,1024,73)
RECT.update({'liner':(0,685,1024,48),'rim':(0,733,288,288),'rack':(288,733,447,90),
             'leg':(735,733,289,90),'buckle':(288,823,96,72),'strap':(384,823,640,72)})
for i in range(3):RECT['end'+str(i)]=(288+245*i,895,245,129)
def role(key):
    if key.startswith(('zinc','liner')):return 0
    if key=='rim':return 1
    if key.startswith(('end','timber')):return 2
    return 3
SAMPLES=[('zinc', (231, 219, 532, 229), 'entry', (224, 275, 595, 289)), ('pipe back', (992, 225, 1182, 236), 'back', (216, 307, 529, 318)), ('wood', (172, 274, 539, 284), 'entry', (204, 344, 559, 359)), ('end grain', (459, 757, 534, 780), 'left', (459, 333, 542, 360)), ('strap', (119, 225, 130, 299), 'entry', (133, 266, 144, 367)), ('socket', (120, 318, 131, 329), 'entry', (132, 384, 146, 395)), ('cradle', (125, 893, 519, 918), 'left', (160, 465, 670, 484)), ('bore', (126, 708, 136, 727), 'left', (120, 269, 143, 284)), ('rim', (95, 718, 100, 725), 'left', (104, 277, 108, 284))]
def paint():
    import surface as s
    from surface import hill,mix,noise,rgb
    import numpy as np
    s.init(70175,N)
    for k,rect in RECT.items():
        if role(k)==2:
            s.timber(k,rect,(161+int(k[-1])*3,115+int(k[-1])*2,68),end=k.startswith('end'))
            w,h=rect[2:]
            a=np.array(s.atlas.crop((rect[0],rect[1],rect[0]+w,rect[1]+h)))[:,:,:3].astype('f')
            x,y=s.x,s.y
            if k.startswith('end'):
                d=np.minimum(x,1-x)
                trim=d<.132
                r=np.hypot((d-.065)*w,(np.minimum(y,1-y)-.22)*h)
                a*=(1-.48*hill((d-.133)/.019))[:,:,None]
                metal=rgb((147,139,128),1+.21*noise(w,h)+.082*noise(15,9)-.35*hill(d/.019)-.55*hill((r-5)/1.4)+.35*hill((r-3)/1.5))
            else:
                d=np.minimum(x,1-x)
                trim=d<.028
                metal=rgb((154,150,141),1+.21*noise(w,h)+.11*noise(20,18)-.4*hill((d-.027)/.0016)-.29*hill(np.minimum(y,1-y)/.077))
            a*=(1-.43*hill(np.minimum(y,1-y)/.055))[:,:,None]
            s.put(rect,mix(a,metal,trim))
            continue
        color=(135,132,127) if k.startswith('zinc') else (119,110,94) if k=='rim' else (82,81,80) if k=='rack' else (73,71,70) if k=='leg' else (44,42,40) if k=='strap' else (94,88,77)
        a=s.alloy(k,rect,color,.28)
        x,y,w,h=s.x,s.y,s.w,s.h
        salt=noise(w,h)
        if k=='rim':
            r=np.hypot(x-.5,y-.5)
            f=1+.36*hill((r-.442)/.013)-.32*hill((r-.402)/.009)-.18*hill((r-.467)/.006)
            a*=f[:,:,None]
            # Round, through-open edge. The dark bore behind it is a separate
            # inward-facing cylinder along the entire length, never a plug.
            alpha=(r<.464)&(r>.392)
            image=s.Image.fromarray(np.clip(np.dstack([a,alpha*255]),0,255).astype('uint8'))
            s.atlas.paste(image,rect[:2])
            continue
        if k=='liner':
            d=np.minimum(x,1-x)
            a=rgb((18,13,10),1+.27*salt+3.3*hill(d/.013)+.64*hill(d/.093))
        if k.startswith('zinc'):
            pits=noise(119,12)+.39*salt
            a*=(1+.14*noise(22,42)+.13*noise(137,65)+.2*hill((y-.17)/.034)-.135*hill((y-.47)/.063))[:,:,None]
            a=mix(a,(105,71,46),np.clip(pits-1.65,0,1))
            a*=(1+.082*noise(12,41)-.18*hill(np.minimum(x,1-x)/.008))[:,:,None]
        if role(k)==3:
            d=np.minimum(w*np.minimum(x,1-x),h*np.minimum(y,1-y))
            a*=(1-.46*hill(d/3)+.64*hill((d-5)/2.9))[:,:,None]
            a=mix(a,(155,99,56),np.clip(noise(42,17)+.21*salt-.96,0,1)*hill(d/8))
            if k=='buckle':
                r=np.hypot((x-.5)*w,(y-.5)*h)
                a*=(1-.71*hill((r-22)/3.8)+.61*hill((r-19)/2.4)-.47*hill((x+y-1)/.067))[:,:,None]
        s.put(rect,a)
    s.save('075'+EXT)
if __name__=='__main__':paint()
