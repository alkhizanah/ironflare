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
    color=tone(base,field+.086*noise(113,28))
    if role in ('Enamel','Hatch'):
        color=tone(base,1+.018*coarse+.024*mid+.03*fine+.041*grit)
        rub=.74*grit+.7*mid+.66*fine+.39*noise(48,11)
        color=mix(color,(97,70,43),(rub-2.50)*1.4)
        if role=='Hatch':
            color=mix(color,(143,73,26),(.17+.26*grit+.33*mid)*spot(v,.094))
            color*=(1-.84*spot(edge,.019)+.33*spot(edge-.032,.007))[:,:,None]
    if role=='Fins':
        t=(u*12+.5)%1-.5
        color=tone(base,.66+.29*grit+1.27*spot(t,.094)+.53*spot(t-.115,.078))
    if role=='Reflector':
        cell=np.floor(4*v)
        v=(4*v)%1
        edge=np.minimum.reduce((u,v,1-u,1-v))
        grooved=np.sin(u*174+v*1.4)
        band=np.array((.67,1.19,.77,.47),dtype='f')[cell.astype(int)]
        color=tone(base,band+.045*grit+.23*grooved+.075*mid+.265*np.sin(u*7.3-v*2.9)+.42*spot(u-.5,.072))
        color+=tone((100,106,109),spot(u-.08,.024)+spot(u-.905,.04))
        color*= (1-.36*spot(v,.058)-.34*spot(v-1,.093)+.56*spot(edge,.038))[:,:,None]
    if role=='Emitter':
        color=tone(base,.37+.23*spot(v-.46,.33)+.17*mid+.37*spot(edge,.091))
        color=mix(color,(241,228,200),spot(v-.5,.148)*spot(u-.5,.43)*2.2)
    if role in ('Zinc','Skid','Lock','Steel','Collar','Bezel','Black'):
        color+=tone((43,21,8),np.clip(.52*coarse+.64*grit+.46*fine+.54*mid-1.39,0,1))
        if role in ('Collar','Bezel'):
            color*=(1-.56*spot(edge,.031)+.87*spot(edge-.034,.012))[:,:,None]
            for x in ((.185,.815) if role=='Collar' else (.067,.933)):
                for y in ((.5,) if role=='Collar' else (.08,.92)):
                    r=np.hypot((u-x)*(2.3 if role=='Collar' else 1.32),v-y)
                    if role=='Bezel':r*=5
                    color=mix(color,(32,30,29),(.233-r)*76)
                    color=mix(color,tone((167,167,161),1+.23*grit+.46*np.sin(np.arctan2(v-y,u-x))),(.152-r)*61)
                    color+=tone((67,66,59),spot(r-.162,.023))
    return color


def mat(name,tint,pixels=256,rough=.75,spec=.22,metal=0):
    return (lambda: bake(name,tint,pixels),rough,spec,metal)


maps = {
    'Enamel':mat('Enamel',(249,154,0),256,.66,.022,.08),
    'Hatch':mat('Hatch',(245,157,0),384,.67,.024,.08),
    'Skid':mat('Skid',(62,58,53),256,.63,.25,.36),
    'Zinc':mat('Zinc',(127,126,123),384,.63,.31,.41),
    'Lock':mat('Lock',(89,86,82),192,.58,.28,.37),
    'Steel':mat('Steel',(113,105,96),256,.62,.29,.43),
    'Collar':mat('Collar',(121,114,103),192,.62,.27,.42),
    'Black':mat('Black',(29,27,25),128,.71),
    'Bezel':mat('Bezel',(32,30,28),192,.55,.13,.27),
    'Fins':mat('Fins',(43,41,39),192,.59,.34,.42),
    'Reflector':mat('Reflector',(209,206,202),256,.32,.34,.35),
    'Emitter':mat('Emitter',(198,198,196),128,.27,.36,.18),
}
