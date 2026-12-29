"""Wood fern in front elevation, -Y. Each row defines one distinctive frond.

Tip xyz, peak lift, half-width, roll, lateral bow, age texture, Low segments.
The long outer cohort shelters last season's two small, low basal fronds.
"""
HABIT=[
    (-.93,-.10,.010,.269,.174,-.80,-.081,0,5),
    ( .735,.07,.016,.238,.171,-.89, .072,3,5),
    (-.440,.59,.085,.296,.154,-.44,-.09,3,4),
    ( .165,-.60,.063,.257,.163, .56, .067,0,4),
    (-.515,-.409,.094,.223,.152,-.67, .062,3,4),
    ( .415,.479,.134,.222,.159, .64, .047,0,4),
    (-.733,.252,.474,.219,.145,-.69, .072,1,4),
    ( .678,-.331,.269,.213,.156, .77,-.055,1,3),
    (-.283,-.431,.307,.206,.161, .29,-.051,0,3),
    ( .102,.521,.335,.204,.148, .48, .086,3,3),
    ( .586,.174,.445,.205,.127,-.69, .065,1,3),
    (-.512,.135,.733,.097,.117, .88, .028,1,4),
    ( .293,-.113,.572,.127,.124,-.59, .025,0,3),
    (-.095,.299,.566,.133,.114,-.34, .054,1,3),
    ( .159,-.153,.715,.079,.125,-.55,-.026,2,3),
    (-.351,-.115,.069,.124,.076, .96,-.035,3,3),
    ( .239,-.156,.017,.092,.071,-.89, .017,0,3),
]

def arch(recipe,index):
    x,y,z,rise,girth,roll,sweep,key,segments=recipe
    axial=P(x,y,0)
    out=axial.normalized()
    side=Z.cross(out)
    # The pinnae separate horizontally near the shoulder, then roll under at
    # the tip. Older stipes sweep forward more quickly as they take weight.
    count=segments+tier*(1 if index>=15 else 2)
    rows=[]
    for i in range(count+1):
        u=i/count
        t=u+.03*sin(tau*u)
        bow=t*(1-t)
        lean=.13 if index<6 or index>=15 else .46
        bias=-.115 if index<2 else .18*sin(index*2.67)
        # A cubic counterbend and a broad, early peak avoid identical spokes.
        height=z*t+.01*(1-t)+4*rise*bow*(1+bias*(t-.5))
        dz=z-.01+4*rise*((1-2*t)*(1+bias*(t-.5))+bow*bias)
        A=out*(.009*(1-t))+axial*(t-lean*bow)+Z*height+side*(4*sweep*bow)
        tangent=axial*(1-lean*(1-2*t))+Z*dz+side*(4*sweep*(1-2*t))
        angle=roll*(.59+.55*sin(2.69*t))+.205*sin(5*t+index)
        if key==2:
            # The young blade opens along its length as it unfurls.
            angle=-.83+.61*t*t
        if index==0:
            # Turn the hanging edge toward the front three-quarter view.
            # A reverse roll keeps the attenuated tip broad in projection.
            angle=-.81+.19*cos(4*t+.31)
        if index==2:
            angle=-.52+.17*sin(3*t)
        W=(Quaternion(tangent.normalized(),angle)@side)*girth
        if index<2:
            # Present the longer, downturned side of the mature fronds below
            # their midribs. A changing roll catches light along the shoulders.
            W*=1.04
            W=-W
        span=.118 if t==1 else (.48 if t==0 else min(1,.14+4.7*(1-u)))
        W.z=max(-A.z*.97/span,min(A.z*.97/span,W.z))
        rows.append((A,W*span,u,span))
    for (A,U,u,a),(B,W,v,b) in zip(rows,rows[1:]):
        leaves.face([A+U,A-U,B-W,B+W],'fern'+str(key),
                    [(.5+.5*a,u),(.5-.5*a,u),(.5-.5*b,v),(.5+.5*b,v)],True)

def scales():
    for i in range(3):
        a=i*2.39996+.23
        U=D(a+.5*pi)*.088
        A=D(a)*.002
        B=D(a)*.029+Z*.078
        leaves.face([A-U,A+U,B+U,B-U],'crown'+str(i))

spec['cap']=int(spec['cap']*(1+.5*tier))
for index,recipe in enumerate(HABIT):
    arch(recipe,index)
scales()
finish()
