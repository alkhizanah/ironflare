"""007 Outcrop. All dimensions in metres, Z up, the wind arrives from -X/-Y."""
from math import cos, sin, pi, tau, copysign
from random import Random

# Centre/half-extents, elevation, lean vector, crown slope, bearing, squareness.
# The rear granite pair lean away from the sheltered saddle. The lower wedge
# follows the joint plane, the shoulder and three foreground blocks step down.
BLOCKS = (
    (-.402,.221,.443,.398,1.277,-.061,.033, -.061,.011, -.11,.71),
    ( .292,.312,.403,.356,1.563, .153,.041, -.049,.034, -.20,.69),
    ( .691,-.044,.326,.351,.862, .001,.037, .076,.001, -.33,.76),
    (-.144,-.142,.289,.245,.678, .065,.017, .042,.027, .22,.67),
    ( .162,-.461,.399,.264,.425, .054,.014, .017,.011, .11,.69),
    (-.690,-.248,.237,.222,.447, .025,.008, -.042,.011, -.33,.84),
    (-.423,-.549,.175,.177,.334, .009,.012, .017,.002, .42,.83),
    (-.992,-.265,.112,.100,.196, .020,.001, .022,.016, -.43,.81),
    ( .707,-.528,.112,.105,.144,-.017,.006, -.012,.004, .50,.74),
    ( .978,.284,.119,.123,.215,-.029,.001, .021,.001, -.08,.87),
)
# Unfolded per-block strips. Each starts at its own bed and folds over the crest.
SIZE = 1536
RECTS = (
    (0,0,832,461), (0,461,832,516), (832,0,704,342),
    (832,342,704,275), (832,617,704,252), (0,977,525,256),
    (0,1233,525,303), (525,977,298,171), (525,1148,298,178),
    (525,1326,298,210), (832,869,704,667)
)

def uv(i,s,t):
    x,y,w,h=RECTS[i]
    return ((x+6+(w-12)*s)/SIZE, 1-(y+h-6-(h-12)*t)/SIZE)

def signed(k,e):
    return copysign(abs(k)**e,k)

def strata(i):
    # Parametric arc along the face from sole to top. Cut shoulders are not
    # concentric. Upper profiles recede quickly on the projecting windward edge.
    return (
        [(0,.0,1.03),(.30,.40,1.00),(.59,.757,.934),(.77,.910,.738),(.91,.976,.51),(1,1,0)],
        [(0,.0,1.05),(.35,.466,.971),(.618,.787,.897),(.77,.932,.77),(.91,.985,.51),(1,1,0)],
        [(0,.0,1.07),(.3,.407,.954),(.60,.75,.83),(.76,.89,.69),(.9,.96,.51),(1,1,0)],
        [(0,.0,.94),(.38,.538,1.03),(.67,.875,.936),(.88,.961,.67),(1,1,0)],
        [(0,.0,1.05),(.39,.574,.979),(.67,.887,.823),(.87,.987,.53),(1,1,0)],
        [(0,.0,1.04),(.37,.514,.988),(.67,.86,.811),(.90,.985,.46),(1,1,0)],
        [(0,.0,1.04),(.32,.456,.968),(.65,.805,.781),(.86,.946,.47),(1,1,0)],
    )[i] if i<7 else [(0,0,1.04),(.45,.643,.88),(.77,.901,.55),(1,1,0)]

def side_samples(i,tier):
    n=(11,11,10,8,9,8,7,5,5,5)[i]
    # Higher budgets split original ridges instead of rotating the layout.
    extra=(0,(n+1)//3,n//2)[tier]
    midpoints={round((j+.25)*n/extra)%n for j in range(extra)}
    return sorted([k/n for k in range(n)]+[(k+.5)/n for k in midpoints])

def samples(i,tier):
    rows=strata(i)
    if tier>0 and (tier==2 or i<7):
        j=1 if i<3 else len(rows)-3
        a,b=rows[j],rows[j+1]
        v,z,r=[u*.56+v*.44 for u,v in zip(a,b)]
        rows.insert(j+1,(v,z,r+cos(i*2.43)*.04))
    if tier>1 and i<7:
        a,b=rows[-3:-1]
        v,z,r=[(u+v)*.5 for u,v in zip(a,b)]
        rows.insert(-2,(v,z,r+.035))
    return rows

def point(i,s,row):
    x,y,w,d,h,lx,ly,dx,dy,az,expo=BLOCKS[i]
    t,z,r=row
    a=s*tau+1.19+.73*i
    # Battered joint faces. Azimuth is slowly sheared between the two sides
    # of each fracture rather than scaling each loop of vertices in parallel.
    a+=.08*sin(4*a+2*i)+.042*cos(3*a+z*5)+.081*sin(6*z+i)
    u,v=signed(cos(a),expo),signed(sin(a),expo)
    scuff=.09*sin(3*a+i)+.058*cos(5*a+4*z)+.055*sin(9*a-9*z+7*i)
    notch=max(0,cos(2*a+1.41*i+z*.91))**16
    scale=r*(1+scuff-.12*notch*(.33+.67*sin(z*pi)))
    u*=scale
    v*=scale
    X,Y=w*u*cos(az)-d*v*sin(az),w*u*sin(az)+d*v*cos(az)
    fall=min(1,z*3)
    tilt=dx*u+dy*v
    wear=min(w,h)*(.091*sin(3*a+z*4+i)+.063*sin(7*a-7*z)-.036*notch)
    return (x+lx*z+X+.037*w*sin(10*z+i), y+ly*z+Y+.033*d*sin(z*7.),
            h*z+fall*(tilt+r*wear))

# Snow surface elevations, drifting from the protected rear V down to the apron.
# The differences across rows describe wind-scoured flanks and a wide gully.
XS=(-1.17,-.99,-.73,-.44,-.215,-.055,.159,.365,.648,.91,1.177)
YS=(-.85,-.674,-.486,-.327,-.142,.041,.242,.42,.618,.832)
HEIGHT=(
    (0,0,0,0,0,0,0,0,0,0,0),
    (0,.021,.054,.049,.092,.07,.047,.091,.051,.019,0),
    (0,.041,.105,.153,.143,.167,.137,.188,.092,.051,0),
    (0,.092,.131,.306,.264,.365,.396,.394,.239,.084,0),
    (0,.073,.252,.428,.583,.637,.636,.524,.359,.128,0),
    (0,.105,.37,.627,.828,.886,.831,.753,.472,.138,0),
    (0,.109,.489,.92,1.017,.998,1.115,.926,.364,.096,0),
    (0,.079,.327,.875,1.091,1.047,1.137,.77,.297,.061,0),
    (0,.048,.096,.194,.355,.384,.432,.258,.131,.049,0),
    (0,0,0,0,0,0,0,0,0,0,0)
)

def snow_point(j,k):
    x,y,z=XS[j],YS[k],HEIGHT[k][j]
    rng=Random(77+11*k+j)
    under=abs(y)/.85
    # Cut back the corners and break the boundary where the snow feathers out.
    X=x*(1-.28*under**4)+rng.uniform(-.039,.038)
    Y=y*(1-.23*abs(x/1.18)**4)+rng.uniform(-.026,.027)
    if z>0:
        z+=rng.uniform(-.012,.012)
    return (X,Y,z)
