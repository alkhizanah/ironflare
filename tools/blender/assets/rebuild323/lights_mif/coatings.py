"""Construction signal with molded prismatic glass, worn safety enamel and pneumatic tread."""
from workshop import *
MATS=[('Road yellow',.56,.12),('Post',.55,.47),('Frame',.6,.29),('Tapped cover',.63,.23),
      ('Tread',.83,0),('Wheel face',.71,.18),('Pressed hub',.54,.34),
      ('Visor',.49,.28),('Seal',.78,0),('Ruby',.38,.10),('Amber',.38,.11),('Emerald',.38,.11),('Cabinet latch',.62,.13)]
def sat(x):return np.clip(x,0,1)
def bell(x):return np.exp(-x*x)
def mix(a,b,m):return a+(b-a)*sat(m)[:,:,None]
def tint(c,t):return t[:,:,None]*np.array(c,dtype='f')
def lens(i):
    f=Paint((320,320),i+6)
    u,v=f.u,f.v
    x=u-.5;y=v-.5;r=np.hypot(x,y)
    # A matrix of tiny molded catadioptric lenses, darker under the overhang.
    grid=np.cos(tau*(x*29+y*18))*np.cos(tau*(x*29-y*18))
    a=.99+.083*f.grain+.47*grid+.077*np.cos(tau*r*61)
    a*=1-.38*sat((r-.273)*5)-.31*sat((y-.062)*4.6)
    a+=.082*bell(y/.096)
    body=tint([(182,15,17),(242,127,0),(4,115,61)][i],a)
    reflection=np.hypot((x+.035)/.304,(y+.023)/.271)
    window=sat((1-reflection)*51)*sat((y-.023+.065*x+.006*f.grain)*160)
    window*=.28+.25*bell((reflection-.79)/.145)+.33*bell((x+.202)/.067)
    body=mix(body,[205,214,238],window*.62)
    body+=tint([161,177,192],bell((x+.227)/.032)*bell((y-.055)/.029))
    return body

def hub(f):
    x=f.u-.5;y=f.v-.5;r=np.hypot(x,y);a=np.arctan2(y,x)
    g=f.grain
    unit=.86+.09*np.sin(3*a)+.06*g
    unit+=.46*bell((r-.463)/.014)+.44*bell((r-.3)/.008)-.32*bell((r-.341)/.019)
    unit+=.42*bell(np.sin(18*a)/.065)*sat((r-.42)*26)
    rubber=tint([48,46,44],unit+.152*f.layer()+.124*g)
    metal=1+.16*np.sin(a+2.3)*np.sin(62*r)+.062*g+.123*f.layer()
    metal-=.45*bell((r-.225)/.013)+.48*bell((r-.133)/.012)+.28*bell((r-.173)/.014)
    metal+=.46*bell((r-.272)/.011)+.36*bell((r-.201)/.009)+.36*bell((r-.112)/.011)
    metal*=1-.21*bell((r-.245)/.016)
    for i in range(4):
        a=tau*i/4;d=np.hypot(x-.175*cos(a),y-.175*sin(a))
        metal-=.58*bell(d/.023);metal+=.55*bell((d-.017)/.007)+.33*bell(d/.008)
    return mix(rubber,tint([146,134,121],metal),sat((.297-r)*650))

def finish(i,c,w,h):
    f=Paint((w,h),7421+i*33);u,v=f.u,f.v;g=f.grain
    d=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    dust=.5*g+f.layer()+.3*f.noise(w//5,h//5)
    if i==5:return hub(f)
    tone=1+.163*dust+.076*g
    tone+=.18*bell((d-.032)/.018)-.217*bell(d/.009)
    if i==0:
        tone=1+.018*g+.029*dust+.072*bell((d-.024)/.011)-.18*bell(d/.006)
        tone-=.17*bell(v/.088)+.042*bell((v-.983)/.01)
        tone+=.011*f.noise(w//12,3)
    if i==1:
        tone+=.18*bell((u-.3)/.076)-.15*bell((u-.82)/.087)
        tone-=.28*bell((v-1)/.113)+.31*bell(v/.064)
    if i==4:
        t=v-.5
        p=abs((u*31+.12*np.sin(12*t)+.17*np.sign(t))%1-.5)
        tone=.99+.117*g+.13*dust-.56*bell(p/.051)
        tone-=.55*bell((abs(t)-.156+.027*np.sin(195*u))/.021)
        tone+=.21*bell((p-.088)/.033)-.24*bell(d/.038)
    if i in (2,3,7):
        tone=1+.061*g+.069*dust
        tone+=.32*bell((d-.024)/.008)-.29*bell(d/.009)
        if i==7:tone+=.82*bell((v-.974)/.013)
    rgb=tint(c,tone)
    if i not in (4,8):
        edge=bell(d/.037)
        wear=sat((dust-1.76+.73*edge+.29*bell(v/.09)+.38*(i==0))*4)
        rgb=mix(rgb,tint(([90,72,61] if i==0 else [155,132,103]),.82+.25*g),wear*.78)
        rgb+=tint([35,33,29],sat(np.roll(wear,-1,axis=0)-wear))
    if i in (0,3):
        for s in (-1,1):
            for y in ([.041,.345,.657,.96] if i==3 else [.046,.955]):
                x=.5+s*.435
                r=np.hypot((u-x)*(w/h),v-y)
                rr=.014 if i==3 else .019
                gain=.76+.17*g+.64*bell((r-.57*rr)/(.22*rr))-.51*bell(r/(.26*rr))
                rgb*=1-.74*bell(r/(rr*1.36))[:,:,None]
                rgb=mix(rgb,tint([112,101,88],gain),sat((rr-r)*638))
    return rgb

def textures():
    palettes=[((235,149,0),544,312),((161,161,155),224,448),((83,79,74),176,130),
       ((59,58,57),260,560),((48,43,41),576,116),((55,51,49),416,416),
       ((154,143,129),144,144),((44,43,43),192,96),((18,17,16),80,80)]
    for i,params in enumerate(palettes):paint(MATS[i][0],finish(i,*params))
    for j in range(3):paint(MATS[j+9][0],lens(j))
    f=Paint((544,312),194)
    a=finish(0,*palettes[0])
    u,v=f.u,f.v
    line=sat((.009-np.minimum(np.minimum(u,1-u),np.minimum(v,1-v)))*337)
    a*=1-.74*line[:,:,None]
    for y in (.28,.78):
        x=u-.016;z=v-y
        strip=sat((.019-abs(x))*456)*sat((.072-abs(z))*352)
        a=mix(a,tint([95,81,65],1+.46*bell((x+.005)/.005)+.17*f.grain),strip)
    paint(MATS[12][0],a)
