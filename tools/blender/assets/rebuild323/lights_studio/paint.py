from math import tau
import numpy as np


def bake(role,tint,n):
    rng = np.random.default_rng(1702+sum(map(ord,role)))
    v,u = (np.indices((n,n),dtype='f')+.5)/n
    def noise(a,b=None):
        b = b or a
        grid = rng.normal(size=(b,a)).astype('f')
        x,y = u*a,v*b
        i,j = x.astype('i'),y.astype('i')
        h,k = (i+1)%a,(j+1)%b
        p,q = x-i,y-j
        return ((grid[j,i]*(1-p)+grid[j,h]*p)*(1-q)+(grid[k,i]*(1-p)+grid[k,h]*p)*q).astype('f')
    def spot(x,r):
        return np.exp(-np.square(x/r))
    def tone(c,a):
        return np.float32(c)*a[:,:,None]
    def mix(a,b,q):
        return a+(np.float32(b)-a)*np.clip(q,0,1)[:,:,None]
    grit = rng.normal(size=u.shape).astype('f')
    coarse,mid,fine = noise(8),noise(32),noise(109)
    base = np.float32(tint)
    field = 1 + .053*coarse+.061*mid+.097*fine+.119*grit
    edge = np.minimum.reduce((u,v,1-u,1-v))
    # Each map below is evaluated once, then embedded in every tier.
    color=tone(base,field+.06*noise(44,12))
    if role in ('Yellow','Fold','Hatch'):
        color=tone(base,1+.032*mid+.036*fine+.027*grit+.018*coarse)
        scuff=.38*grit+.37*noise(42)+.47*fine+.34*noise(222)+.21*mid
        flake=scuff+.81*spot(edge,.037)+.3*spot(v,.14)
        color=mix(color,(114,69,31),(flake-1.37)*1.8)
        color=mix(color,(94,87,80),(flake-1.55)*1.92)
        if role!='Fold':
            color*=(1-.67*spot(edge,.011)+.17*spot(edge-.016,.005))[:,:,None]
            color=mix(color,(95,58,33),(.21+.32*mid+.31*fine+.42*grit)*spot(v,.049))
    if role in ('Panel','Lever','Black','Zinc','Hood','Lock'):
        if role=='Panel':
            color=tone(base,1+.032*coarse+.026*mid+.031*fine+.067*grit)
        abrasion=.67*grit+.48*mid+.54*fine+.34*coarse
        color=mix(color,(133,101,70),(abrasion-(2.29 if role=='Panel' else 1.67))*.86)
        color+=tone((44,44,42),np.maximum(0,.61*grit+.52*fine+.57*mid-(1.94 if role=='Panel' else 1.18)))
        if role=='Panel':
            color*=(1-.39*spot(edge,.012)+.23*spot(edge-.02,.01))[:,:,None]
            color=mix(color,(186,177,164),(.65*grit+.4*mid+.52*fine+.84*spot(edge,.014)-1.37)*2.2)
        if role=='Hood':
            color*=((1-.32*spot(v,.082)+1.94*spot(v-.975,.022)))[:,:,None]
    if role in ('Panel','Hatch','Yellow'):
        for x in ((.071,.929) if role=='Panel' else (.026,.974)):
            for y in ((.047,.332,.668,.953) if role=='Panel' else (.048,.957)):
                d=np.hypot((u-x)*(.39 if role=='Panel' else 2.3),v-y)
                d*=1 if role=='Panel' else .65
                color=mix(color,(26,23,22),(.021-d)*260)
                color+=tone((152,147,131),spot(d-.013,.0035)+.55*spot(d,.008))
    if role=='Tread':
        groove=(v*4+.12*np.sin(u*tau*13))%1-.5
        tile=(u*29+np.floor(v*4)*.4+.07*mid+.27*groove)%1-.5
        color=tone(base,field+.17*fine+.15*grit)
        color*=(1-.69*spot(tile,.066)-.45*spot(groove,.068)+.34*spot(tile-.114,.053)+.32*spot(groove-.122,.07))[:,:,None]
    if role=='Wheel':
        x,y=u-.5,v-.5
        r=np.hypot(x,y)
        a=np.arctan2(y,x)
        color=tone(base,field+.074*grit+.11*mid-.51*spot(np.sin(16*a),.143)*spot(r-.483,.043))
        disc=tone((149,136,121),.926+.047*mid+.068*fine+.072*grit+.09*np.sin(a))
        disc*=(1-.55*spot(r-.303,.009)+.41*spot(r-.281,.01)-.47*spot(r-.262,.012)
               +.23*spot(r-.241,.01)-.53*spot(r-.141,.009)+.29*spot(r-.128,.012))[:,:,None]
        for i in range(4):
            d=np.hypot(x-.201*np.cos(i*np.pi*.5),y-.201*np.sin(i*np.pi*.5))
            disc*=(1-.76*spot(d-.028,.008)+.38*spot(d,.017))[:,:,None]
        color=mix(color,disc,(.318-r)*182)
    if role in ('Green','Amber','Red'):
        x,y=u-.5,v-.5
        r=np.hypot(x,y)
        gridx=(u*23+(np.floor(v*26)%2)*.5)%1-.5
        gridy=v*26%1-.5
        bead=np.hypot(gridx,gridy)
        color=tone(base,1.15-.62*r+.087*grit+.05*mid+.25*spot(bead,.24)-.43*spot(bead-.458,.07))
        color*=(1-.36*spot(r-.49,.058)-.25*spot(v-.96,.18))[:,:,None]
        cap=np.hypot(x+.052,(y+.014)*1.14)
        color=mix(color,(205,223,233),np.clip((.337-cap)*81,0,1)*np.clip((v-.511)*63,0,1)*(.22+.062*fine))
        color+=tone((99,112,114),spot(v-.612-.56*x,.015)*spot(x+.082,.069))
    return color


def mat(name,tint,pixels=256,rough=.75,spec=.22,metal=0):
    return (lambda: bake(name,tint,pixels),rough,spec,metal)


maps = {
    'Yellow':mat('Yellow',(242,151,0),384,.65,.014,.074),
    'Fold':mat('Fold',(230,145,4),256,.68,.05,.18),
    'Hatch':mat('Hatch',(243,154,0),384,.65,.014,.074),
    'Panel':mat('Panel',(61,59,59),384,.58,.25,.18),
    'Black':mat('Black',(55,53,50),192,.64,.22,.28),
    'Zinc':mat('Zinc',(148,145,140),256,.62,.35,.39),
    'Lever':mat('Lever',(89,82,71),192,.58,.31,.4),
    'Lock':mat('Lock',(152,137,119),96,.59,.3,.29),
    'Wheel':mat('Wheel',(43,40,37),384,.73,.2),
    'Tread':mat('Tread',(48,45,42),384,.82,.17),
    'Hood':mat('Hood',(48,46,45),192,.6,.18,.18),
    'Seal':mat('Seal',(24,20,20),96,.61,.13),
    'Red':mat('Red',(208,33,35),192,.32,.21),
    'Amber':mat('Amber',(252,138,1),192,.35,.19),
    'Green':mat('Green',(6,133,76),192,.34,.2),
}
