"""Shared four-bay washhouse, high eave at -Y. Dimensions are metres above grade."""
TIMBER,FOOT,ROOF,GLASS,SHADE='Joined larch','Trodden snow','Zinc seams','Sage glass','Vent recess'
palette.update({WOOD:('755235','timber'),OLD:('4d3524','timber'),ZINC:('747779','iron'),METAL:('362b26','iron'),
 TIMBER:('775034','timber'),FOOT:('cfd5dd','snow'),ROOF:('505658','iron'),GLASS:('86a496','pool'),SHADE:('181512','iron')})
palette[WOOD]=('60432e','timber')
SEAT='Worn bench'
palette[SEAT]=('84644c','timber')
base_texture=texture
def texture(key):
    if key not in [TIMBER,FOOT,ROOF]:return base_texture(key)
    w,h={TIMBER:(1280,1024),FOOT:(1536,128),ROOF:(1024,512)}[key]
    r=np.random.default_rng(9071)
    v,u=np.mgrid[:h,:w];v=v/h;u=u/w
    def noise(x,y):
        from PIL import Image
        return np.asarray(Image.fromarray(r.standard_normal((y,x)).astype('f')).resize((w,h),Image.Resampling.BILINEAR))
    grain=noise(w,h)
    c=noise(11,7)*.43+noise(26,22)*.31+noise(78,49)*.245+noise(182,117)*.146
    if key==TIMBER:
        # Sixteen long boards. Knots displace the grain around decayed pith.
        row=np.floor(v*16).astype(int);s=v*16-row
        d=s+.038*noise(4,73)+.019*noise(16,103)+.012*noise(43,213)
        tone=.967+.142*grain+.257*c+.139*noise(16,738)+.116*noise(52,523)
        for j in range(16):
            z=slice(j*64,(j+1)*64)
            for i in range(6):
                a,b=r.uniform(.04,.96,2)
                dy=s[z]-b
                p=np.hypot((u[z]-a)*14,dy*1.3)
                size=r.uniform(.086,.241)
                d[z]+=dy*.905*np.exp(-p*p*11)
                tone[z]-=(.42+.226*np.sin(72*p))*np.exp(-(p/size)**2)
            for i in range(14):
                a,b=r.uniform(.004,.986,2)
                mark=np.abs(d[z]-b)/.024+abs(u[z]-a)/r.uniform(.023,.105)
                tone[z]-=.53*np.clip((1-mark)*3,0,1)
        tone*=r.uniform(.835,1.19,16)[row]
        tone+=.107*np.sin(48*d)+.083*np.sin(121*d)
        tone-=.349*(s<.041)+.394*(s>.962)+.347*np.exp(-u*7)
        tone+=.128*(s>.93)*(s<.96)
        for x in (.054,.493,.963):
            nail=np.hypot((u-x)*16,abs(s-.5)-.284)
            tone-=.42*(nail<.042)+.129*np.exp(-nail*10)
        tone*=np.where(row<6,.836,1.065)
        rgb=tone[:,:,None]*[.477,.328,.208]
        rgb+=np.clip(.1+.18*noise(9,302)+.108*grain+.23*np.exp(-u*6),0,.64)[:,:,None]*[.104,.143,.18]
    elif key==FOOT:
        # Alternating tread patterns leave occluded sidewalls in tamped powder.
        tread=np.zeros_like(u)
        for i in range(34):
            a=(i+.4)/34
            x=(u-a)*8.97;y=(v-r.uniform(.19,.83))*.52
            angle=r.uniform(-.44,.44)+pi/2*(i%4==3)
            m=x*cos(angle)-y*sin(angle);n=x*sin(angle)+y*cos(angle)
            boot=(m/.187)**2+(n/.087)**2+.077*c
            groove=np.cos((m-.48*abs(n))*214)
            shoe=(boot<1)*(.43+.28*(groove>-.5)+.14*(boot>.68))*(abs(m+.049)>.024)
            tread=np.maximum(tread,shoe)
        shade=1-.77*tread+.075*grain+.106*c+.065*noise(151,35)
        wet=(v>.706+.133*c)&(np.cos(8*pi*u)<.46)
        shade-=.5*wet
        rgb=shade[:,:,None]*[.854,.88,.936]
    else:
        dust=.37*noise(26,9)+.164*grain+.32*c
        snow=np.clip((np.sin(v*pi)-.429+.35*dust)*6,0,1)
        steel=(1+.12*c+.118*grain)[:,:,None]*[.254,.284,.321]
        rgb=steel*(1-snow[:,:,None])+snow[:,:,None]*(1+.027*c+.023*grain)[:,:,None]*[.906,.936,.991]
    rgba=np.ones((h,w,4),'f');rgba[:,:,:3]=rgb
    return painted(key,rgba)

def board(a,b,z,h1,h2,j,door=False):
    v=V(b)-V(a);k=(j*5+3)%6 if door else 6+(j*7+3)%10
    edge=[(0,.01),(.047,.03),(.95,.03),(1,.01)] if tier or j%12==1 else [(0,.01),(1,.01)]
    depth=v.cross(Z).normalized()
    last=None
    for t,q in edge:
        corner=V(a)+v*t+depth*q
        column=[corner+Z*z,corner+Z*(h1+(h2-h1)*t)]
        b=(k+.004+t*.992)/16
        if last:
            face([last[0],column[0],column[1],last[1]],TIMBER,uv=[(.005,up),(.005,b),(.995,b),(.995,up)])
        last=column;up=b
def roof(z):return 3.39-.158*(z+2.12)

def bay(x,j):
    rng.seed(419+j)
    # Recessed door opening and narrow vertical edge shadows.
    face([(x-1.05,-2.004,.152),(x+1.05,-2.004,.152),(x+1.05,-2.004,3.288),(x-1.05,-2.004,3.288)],SHADE,Z)
    for k in range(5):
        q=x-.59+k*.236
        board((q,-2.02,0),(q+.235,-2.02,0),.184,2.616,2.616,5*j+k,True)
    for s in (-1,1):
        lo=x+(.698 if s>0 else -.968)
        for k in range(15):
            l=.17+.162*k
            face([(lo,-2.107,l),(lo+.27,-2.107,l),(lo+.27,-2.107,l+.157),(lo,-2.107,l+.157)],OLD,X)
        box((x+s*.646,-2.091,1.417),(.096,.227,2.493),WOOD,Z,skip=(2,-1,-2))
        if tier:box((x+s*.69,-2.16,1.412),(.046,.099,2.496),OLD,Z,skip=(2,-1,-2))
    box((x,-2.124,2.696),(1.391,.198,.151),WOOD,X)
    box((x,-2.077,.178),(1.257,.233,.042),OLD,X,skip=(-1,))
    # The two vent sizes are distinct on this building.
    for k in range(3):
        box((x,-2.125,2.865+.133*k),(1.905,.114,.057),WOOD,X,skip=(2,1,3))
        box((x,-2.077,2.01+.103*k),(.448,.065,.047),METAL,X,skip=(2,))
    face([(x-.205,-2.056,1.965),(x+.205,-2.056,1.965),(x+.205,-2.056,2.262),(x-.205,-2.056,2.262)],SHADE,X)
    # Left strap and pin lie on the doors, right hand plate stands clear of the reveal.
    for h in (.502,2.267):
        box((x-.468,-2.081,h),(.395,.089,.093),METAL,X)
        pipe((x-.62,-2.15,h-.114),(x-.62,-2.15,h+.114),.033,METAL,(4,6,8)[tier])
        for off in (-.512,-.327):
            stud(V((x+off,-2.128,h)),-Y,.019,ZINC,.011)
    box((x+.426,-2.077,1.374),(.131,.084,.333),ZINC,Z)
    box((x+.426,-2.141,1.371),(.042,.071,.142),METAL,Z,skip=(2,))
    if tier:
        for h in (1.248,1.493):
            stud(V((x+.426,-2.12,h)),-Y,.012,METAL)
    if tier==2:
        box((x+.427,-2.181,1.38),(.06,.035,.119),ZINC,Z)
        for s in (-1,1):box((x+s*.217,-2.081,2.114),(.029,.061,.259),METAL,Z)

def create():
    box((0,.012,-.466),(8.48,4.015,1.068),OLD,X)
    box((0,-.081,.088),(8.88,4.394,.176),OLD,X)
    for j in range(4):bay(-3.15+j*2.1,j)
    for i in range(5):
        x=2.1*i-4.2
        prism((x,-2.128,1.752),X,Y,Z,octagon(.105,.128,.015),3.218,WOOD)
    for i in range(37):
        a=4.19-i*8.38/37
        board((a,2.021,0),(a-8.38/37,2.021,0),.155,2.76,2.76,i)
    for s in (-1,1):
        rng.seed(777+s)
        for j in range(18):
            a=(j/18-.5)*4.044*s;b=a+4.044/18*s
            board((4.228*s,a,0),(4.228*s,b,0),.163,roof(a),roof(b),j+2*s)
        box((s*4.254,1.997,1.452),(.155,.161,2.615),WOOD,Z)
        box((s*4.292,-.015,1.49),(.127,4.097,.147),WOOD,Y)
        for y in (-1.89,1.89):stud(V((s*4.357,y,1.49)),s*X,.03,METAL,.017)
    rng.seed(454)
    box((4.804,.328,.57),(.712,2.11,.106),SEAT,Y)
    box((4.376,.328,1.025),(.114,2.11,.257),SEAT,Y)
    for y in (-.559,1.215):
        box((4.631,y,.478),(.722,.115,.108),OLD,X,skip=(2,))
        box((4.956,y,.28),(.127,.13,.56),OLD,Z)
        bar((4.255,y,1.02),(4.415,y,1.02),.111,.162,OLD)
        for h in (.971,1.079):stud(V((4.435,y,h)),X,.02,ZINC)
    # Single lantern on the central post.
    box((0,-2.32,2.286),(.114,.225,.057),METAL)
    m=(6,8,10)[tier]
    for a,b,r,mat in ((1.955,2.011,.117,METAL),(2.011,2.257,.102,GLASS),(2.257,2.338,.141,METAL)):
        pipe((0,-2.391,a),(0,-2.391,b),r,mat,m)
    if tier:
        for s in (-1,1):box((s*.071,-2.462,2.129),(.017,.017,.279),METAL)
    rng.seed(441)
    # Roof is physically pitched and carries seams, eave caps and rafter tails.
    for s in (-1,1):
        y=2.41*s
        box((0,y,roof(y)-.014),(9.611,.137,.119),WOOD,X)
        bar((4.731*s,-2.434,roof(-2.434)),(4.731*s,2.466,roof(2.466)),.135,.142,WOOD)
    if tier:
        for s in (-1,1):
            for y in (-1.856,-.916,.025,.965,1.91):
                box((s*4.487,y,roof(y)-.128),(.473,.172,.159),WOOD,X,skip=(2,))
    for i in range(9):
        x=-4.204+1.051*i
        for s in (-1,1):
            y=s*2.247
            box((x,y,roof(y)-.097),(.173,.493,.136),OLD,Y,skip=(2 if s<0 else 0,-2))
    a=-2.463;b=2.496
    for z in (.067,-.013):
        p=[V((x,y,roof(y)+z)) for x,y in ((-4.81,a),(4.81,a),(4.81,b),(-4.81,b))]
        if z>0:
            face(p,ROOF,uv=[(0,0),(1,0),(1,1),(0,1)])
            top=p
        else:face(p[::-1],OLD,X);skin(p,top,METAL)
    for i in range(17):
        x=-4.767+.595875*i
        bar((x,a,roof(a)+.075),(x,b,roof(b)+.075),.04,.049,METAL,skip=(0,))
    # Snow bridges the seams over a wind-packed central band. Both margins
    # feather onto the zinc, so individual seam tips remain exposed.
    rng.seed(418)
    prev=None
    stations=(12,22,32)[tier]
    for i in range(stations+1):
        t=i/stations;x=-4.788+9.576*t
        first=-1.859+.156*sin(13*t)+rand(-.091,.134)
        last=1.773+.146*sin(18*t)+rand(-.119,.111)
        row=[V((x,y,roof(y)+z)) for y,z in ((first-.196,.0674),(first,.129+rand(.011,.034)),(last,.146+rand(-.014,.021)),(last+.23,.0674))]
        if prev:
            for k in range(3):
                face([prev[k],row[k],row[k+1],prev[k+1]],SNOW,soft=True)
        if i==0:face(row,SNOW)
        if i==stations:face(row[::-1],SNOW)
        prev=row
    rng.seed(410)
    # A compressed strip of tracked snow follows the four thresholds.
    last=None
    steps=(23,35,58)[tier]
    for i in range(steps+1):
        t=i/steps;x=-4.54+t*9.08
        near=abs(sin(pi*(x+4.2)/2.1))
        rise=.164*(1-near)**2
        row=[(x,-2.556+rand(-.13,.148),.004),(x,-2.38,.053+.48*rise),(x,-2.244,.023+rise)]
        if last:
            for k in (0,1):
                face([last[k],row[k],row[k+1],last[k+1]],FOOT,uv=[(u,k*.5),(t,k*.5),(t,k*.5+.5),(u,k*.5+.5)],soft=True)
        last=row;u=t
    for i in range(5):
        drift((i*2.1-4.2,-2.242,.007),rand(.27,.418),rand(.177,.296),rand(.193,.293),(5,7,11)[tier])
    last=None
    for i in range(steps+1):
        t=i/steps;x=-3.968+7.972*t
        h=(.35+.049*sin(15*t)+.038*sin(29*t)+rand(-.018,.027))*min(1,sin(t*pi)*3.8+.02)
        row=[(x,2.024,h),(x,2.198,.79*h),(x,2.395+rand(-.048,.095),.004)]
        if last:
            for k in (0,1):face([last[k],row[k],row[k+1],last[k+1]],SNOW,soft=True)
        last=row
    if tier==2:
        # Separate antislip wear strips and exposed fasteners.
        for j in range(4):
            x=-3.15+j*2.1
            box((x,-2.253,.181),(1.082,.031,.026),ZINC,X,skip=(2,-1))
            for side in (-1,1):
                for z in (.297,2.571):
                    stud(V((x+side*.645,-2.208,z)),-Y,.016,METAL,.009)
    fit()
