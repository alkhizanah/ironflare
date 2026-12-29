"""Specular cups, serrated cooling blocks and scuffed generator enamel."""
from workshop import *

MATS=[('Golden enamel',.78,.37),('Skid steel',.61,.37),('Galvanized sections',.47,.55),
      ('Plated locks',.38,.61),('Lamp case',.57,.295),('Reflector',.36,.27),
      ('Cast fins',.69,.32),('Cable',.81,0),('Air louver',.56,.32),('Panel gap',.78,.35)]
def sat(m):return np.clip(m,0,1)
def bell(p):return np.exp(-p*p)
def tint(c,m):return np.array(c,'f')*m[:,:,None]
def mix(a,b,m):return a+(b-a)*sat(m)[:,:,None]

def cup():
    f=Paint((480,360),641)
    u,v=f.u,f.v
    x,y=u-.5,v-.5;w,h=abs(x),abs(y)
    r=np.maximum(w,h)
    edge=abs(w-h)
    # Trapezoidal flutes and mirror folds converge on the central burner.
    side=w>h
    l=np.where(side,(y/np.maximum(.055,w)),(x/np.maximum(.055,h)))
    glow=.92+.25*np.cos(16*l)+.116*np.sin(114*l)+.058*f.grain
    glow+=.16*np.sin(49*r)+.12*np.cos(71*r)
    glow+=.51*bell((edge-.017)/.013)-.29*bell((edge-.045)/.014)
    glow-=.18*bell((r-.436)/.034)
    glow+=.34*bell((r-.486)/.013)
    glow+=.065*np.sign(x*y)
    glow*=1-.33*sat((.171-r)*89)
    glow+=.53*bell((r-.17)/.01)+.65*bell(y/.025)*sat((.29-w)*87)
    glow+=.19*bell((x-y-.25)/.054)
    return tint([162,161,155],glow)

def metal(i,c,size):
    f=Paint(size,63*31+i);u,v=f.u,f.v;g=f.grain
    b=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    n=f.layer()+.35*g+.33*f.noise(64,51)
    t=1+.086*g+.145*n+.022*f.noise(19,2)
    t+=.24*bell((b-.014)/.011)-.35*bell(b/.007)
    if i==0:
        t=1+.019*g+.024*n+.054*bell((b-.023)/.01)-.27*bell(b/.013)
        t-=.19*bell(v/.074)+.1*bell((v-1)/.056)
        t-=.24*bell((abs(u-.5)-.456)/.0034)
    if i==2:
        t+=.16*bell((u-.067)/.022)-.31*bell((u-.94)/.043)
        t-=.29*bell(v/.057)+.29*bell((v-1)/.07)
    if i==6:
        p=abs((u*12)%1-.5)
        t*=.44+.81*sat((.155-p)*86)+1.63*bell((p-.104)/.036)
    if i==8:
        p=1-(v*7)%1
        t*=.34+.65*p+1.1*bell((p-.791)/.072)-.27*bell(p/.11)
        t+=.58*bell((b-.037)/.026)
    if i==9:
        t=.154+sat((b-.012)*176)*.855+.14*bell((b-.025)/.01)
        t+=.034*g+.025*n
    rgb=tint(c,t)
    if i not in [6,7,8]:
        patina=tint([104,70,42] if i in [0,9] else [141,119,91],.93+.165*g+.117*n)
        mask=(n-1.39+.81*bell(b/.041)+.44*bell(v/.11))
        rgb=mix(rgb,patina,sat(mask*4)*.8)
    return rgb

def textures():
    colors=[(246,158,0),(96,90,84),(122,121,118),(171,161,141),(31,29,26),None,(36,34,32),(19,17,15),(83,80,75),(243,155,0)]
    for i,c in enumerate(colors):
        paint(MATS[i][0],cup() if c is None else metal(i,c,[(512,384),(256,192),(220,512),(128,96),(160,128),None,(264,160),(64,96),(192,224),(304,352)][i]))
