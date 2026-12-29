"""Crushed ore faces and sparse binary-coverage scatter of fines, all drawn locally."""
N=1024
EXT='.png'
RECT={f'face{i}':(i%4*256,i//4*256,256,256) for i in range(8)}
RECT.update({f'dust{i}':(i%4*256,512+i//4*256,256,256) for i in range(8)})
MATS=[('Fines',0,.91)]
def role(k):return 0
SAMPLES=[('buff',(81,321,132,334),'entry',(82,368,123,395)),('gray',(136,289,166,303),'entry',(129,330,151,343)),('brown',(538,315,553,320),'entry',(559,376,578,388))]
def paint():
    import surface as s
    import numpy as np
    from surface import hill,mix,rgb,noise
    s.init(323060,N)
    colors=[(158,145,130),(118,114,108),(81,75,70),(115,100,89),(109,100,91),(95,88,76),(141,127,106),(128,121,113)]
    for i in range(8):
        key='face'+str(i);x,y,w,h=s.grid(RECT[key])
        u=x-.5;v=y-.5
        # Uneven mineral fracture bands. Offset facets receive different
        # atlas regions in the mesh, keeping large veins from lining up.
        f=1+.115*noise(10,9)+.074*noise(43,39)+.113*noise(121,135)+.163*noise(w,h)
        a=rgb(colors[i],f)
        for j in range(4):
            d=u+(j-1.6)*v+s.pr.uniform(-.42,.42)+.016*noise(6,8)+.004*noise(44,35)
            a=mix(a,(202,197,182),hill(d/.009)*(.33+.22*noise(w,h)))
            a=mix(a,(61,51,47),hill((d+.013)/.007)*.41)
        a=mix(a,(202,182,161),np.clip(noise(102,112)+.83*noise(w,h)-1.42,0,1))
        a=mix(a,(54,43,35),np.clip(noise(94,81)-1.07,0,1))
        # Mineral powder clings to the upper edge of each freshly broken
        # flank and the lower edge sits in the contact shadow of the chip.
        edge=hill((y-.637)/.021)
        a*=np.where(y>.595,.83-.21*np.clip((y-.63)/.32,0,1)+.056*noise(8,4),1)[:,:,None]
        a=mix(a,rgb((211,195,172),1+.13*noise(w,h)),edge*(.57+.21*noise(84,7)))
        s.put(RECT[key],a)
        key='dust'+str(i);x,y,w,h=s.grid(RECT[key])
        radius=np.hypot((x-.5)*2.16,(y-.5)*2.21)
        salt=noise(w,h)
        patina=1+.19*salt+.11*noise(53,31)+.074*noise(8,6)
        a=rgb((99,83,69),patina)
        alpha=(.53-radius+.091*noise(7,6)+.081*noise(28,31)+.145*salt>0)
        alpha&=radius<.981
        tile=s.Image.fromarray(np.clip(np.dstack([a,alpha*255]),0,255).astype('uint8'))
        draw=s.ImageDraw.Draw(tile)
        for j in range(360):
            theta=s.pr.uniform(0,6.283)
            rr=s.pr.random()**.66
            cx=128+np.cos(theta)*rr*118;cy=128+np.sin(theta)*rr*119
            r=s.pr.uniform(.6,3.4)*(1.33-rr*.62)
            pts=[(cx+r*np.cos(theta+e),cy+r*.79*np.sin(theta+e)) for e in (0,1.5,3.4,4.1,5.45)]
            b=s.pr.randint(77,153)
            draw.polygon(pts,(b+11,b,b-12,255))
            draw.line(pts[:3],(b+51,b+39,b+18,255),1)
        s.atlas.paste(tile,RECT[key][:2])
    s.save('060'+EXT)
if __name__=='__main__':paint()
