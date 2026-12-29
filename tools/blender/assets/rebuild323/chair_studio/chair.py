"""Alpine three-place carrier. The actual sheave fixes the grip at x=0.466."""
def qual(a,b,c):
    return (a,b,c)[tier]

def fork_and_socket():
    # The foot of the hanger projects behind the top rail. The double bend
    # locates the offset grip over the cable while leaving the bench level.
    path=[(0,.389,1.825),(0,.462,2.03),(0,.499,2.175)]
    n=qual(5,7,10)
    for i in range(1,n+1):
        t=i/n
        f=t*t*(3-2*t)
        path.append((.466*f,.499-.509*f,2.175+1.33*t))
    path.append((.466,-.01,3.617))
    tube(path,.070,'fir',qual(7,8,10))
    box((0,.396,1.786),.372,.205,.194,'fir',qual(0,.032,.032),'joint','joint')
    tube([(0,.409,1.865),(0,.450,1.970)],(.117,.099),'zinc',qual(6,8,10),(True,True))
    tube([(.466,-.010,3.469),(.466,-.010,3.671)],(.093,.113),'iron',qual(7,8,10),(True,False))
    if tier==2:
        tube([(0,.445,1.958),(0,.456,1.988)],.108,'iron',10,(False,True))

def grip():
    # Two opposed profiled jaws close onto the haul rope. The cable stub is
    # wholly contained inside the actual carrier's front-to-back envelope.
    datum=(.466,-.010,3.840)
    lower=[(-.125,-.211),(.125,-.211),(.183,-.159),(.183,-.010),
           (.048,-.010),(.034,-.041),(-.034,-.041),(-.048,-.010),
           (-.183,-.010),(-.183,-.159)]
    upper=[(-.181,.009),(-.048,.009),(-.034,.038),(.034,.038),(.048,.009),
           (.181,.009),(.181,.068),(.137,.103),(-.137,.103),(-.181,.068)]
    stock(datum,lower,.399,'iron','jaw','jaw')
    stock(datum,upper,.406,'zinc')
    tube([(.466,-.326,3.84),(.466,.306,3.84)],.045,'wire',qual(8,8,12),(True,True),'end')
    box((.466,-.014,3.781),.402,.071,.314,'iron',qual(0,.038,.040))
    if tier>0:
        # Each transverse draw pin seats against the cheeks of both jaws.
        for y in (-.146,.118):
            tube([(.249,y,3.777),(.683,y,3.777)],.036,'zinc',6,(True,True))
    if tier==2:
        for side in (-1,1):
            box((.466+side*.184,-.013,3.807),.025,.36,.086,'iron')

def frame():
    s=.927
    if tier==0:
        half=[(-.869,-.369,.785),(-.869,.123,.785),(-s,.277,.935),
              (-s,.368,1.551),(-.851,.372,1.701),(-.721,.375,1.781)]
    else:
        half=[(-.869,-.369,.785),(-.869,.094,.785),(-.894,.212,.827),(-s,.291,.948),
              (-s,.359,1.545),(-.904,.369,1.638),(-.786,.373,1.756),(-.704,.375,1.781)]
    if tier==2:
        half.insert(3,(-.912,.263,.88))
        half.insert(-2,(-.861,.372,1.693))
    path=half+[(-x,y,z) for x,y,z in half[::-1]]
    tube(path,.046,'fir',qual(5,5,6),(True,True))
    # Curved tubular side frames support both the slats and a separate seat back.
    box((0,.294,1.278),1.731,.094,.464,'firplate',qual(0,.024,.029),'back','rear')
    for sgn in (-1,1):
        x=sgn*.498
        box((x,.355,1.151),.091,.044,.687,'fir',0,None,'strap')
        stock((x,.236,.804),rounded(.091,.247),.05,'fir',U=X,W=Y)
    for i,y in enumerate((-.337,-.166,.005,.176)):
        edge=rounded(.143,.063,qual(0,.011,.013))
        if tier==1:
            edge=[(-.0715,-.0315),(.0715,-.0315)]+edge[4:]
        stock((0,y,.857),edge,1.826,'larch'+str(i),U=Y,W=Z,plank=True)
    # An uneven bead of snow along the narrow top, leaving the emerald panel clear.
    lip=[(-.851,-.003),(.855,-.003),(.822,.026),(.408,.041),(.023,.029),(-.363,.045),(-.802,.030)]
    stock((0,.292,1.506),lip,.111,'snow')

def restraint():
    for sign in (-1,1):
        x=sign*.93
        # A steel hinge reaches the back rail. The padded arm projects ahead of it.
        stock((x,.227,1.176),rounded(.212,.133,qual(0,.019,.022)),.1219,
              'zinc','hinge','hinge',U=Y,W=Z)
        arm=[(x,.205,1.177),(x,-.343,1.195),(x,-.463,1.119),
             (x,-.531,.983),(sign*.816,-.539,.319)]
        if tier>0:arm.insert(2,(x,-.416,1.179))
        tube(arm,.028,'zinc',qual(4,5,6))
        tube([(x,.052,1.183),(x,-.297,1.194)],.046,'rubber',qual(5,6,8),(True,True))
        tube([(sign*.822,-.54,.327),(sign*.687,-.54,.044)],.029,'fir',qual(4,5,6))
    tube([(-.837,-.54,.322),(.837,-.54,.322)],.036,'fir',qual(5,6,7),(True,True))
    for x in (-.55,0,.55):
        tube([(x,-.54,.048),(x,-.54,.32)],.026,'fir',qual(4,5,6))
        shoe=rounded(.356,.061,qual(0,0,.009))
        if tier==2:
            shoe=[(-.178,-.0305),(.178,-.0305)]+shoe[4:]
        stock((x,-.54197,.02845),shoe,.11194,'rubber')
        if tier>0:box((x,-.54,.322),.066,.092,.096,'zinc')
    if tier:
        for sign in (-1,1):
            stock((sign*.815,-.54,.322),rounded(.088,.09),.074,'iron','hinge','hinge',U=Y,W=Z)

fork_and_socket()
count('Hanger')
grip()
count('Grip')
frame()
count('Frame')
restraint()
count('Restraint')
build()
