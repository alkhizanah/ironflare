"""Eight independent plywood veneers and cut sawn stock, grit and cast concrete."""
N=2048
EXT='.jpg'
RECT={f'ply{i}':(i%4*392,i//4*775,392,775) for i in range(8)}
RECT.update({'toe':(0,1550,1568,154),'cap':(0,1704,1568,80),'cut':(0,1784,210,264),
             'end':(210,1784,286,264),'dirt':(496,1784,256,264),'iron':(752,1784,144,154),
             'shadow':(752,1938,144,110),'brace':(896,1784,672,130),'tie':(896,1914,672,134)})
for i in range(4):RECT['post'+str(i)]=(1568+i*120,0,120,988)
RECT['castnose']=RECT.pop('cut')
RECT['cut']=RECT.pop('post3')
for i in range(3):RECT['cast'+str(i)]=(1568,988+i*353,480,353)
MATS=[('Softwood',0,.83),('Cast concrete',0,.94),('Fixings',.44,.64)]
def role(k):return 2 if k=='iron' else 1 if k.startswith('cast') or k=='dirt' else 0
SAMPLES=[('nose',(82,441,131,448),'entry',(133,525,189,532)),('rear plywood',(890,105,964,198),'back',(110,165,184,261)),('end grain',(373,540,400,562),'left',(381,112,404,124)),('birch',(103,125,195,215),'entry',(111,173,197,289)),('blue',(105,252,189,305),'entry',(125,347,199,399)),
 ('stripe',(90,236,181,244),'entry',(100,320,200,328)),('toe',(191,402,323,426),'entry',(232,503,318,522)),
 ('foot',(81,417,135,442),'entry',(138,495,191,517)),('cap',(162,55,344,66),'entry',(137,111,329,120)),
 ('post',(1030,107,1040,183),'back',(275,140,287,261)),('brace',(994,357,1002,398),'back',(246,403,254,419))]
def paint():
    import surface as s
    from surface import hill,mix,rgb,noise
    import numpy as np
    s.init(113061,N)
    for k,rect in RECT.items():
        x,y,w,h=s.grid(rect)
        pr=s.pr
        grain=noise(w,h)
        d=np.minimum(w*np.minimum(x,1-x),h*np.minimum(y,1-y))
        if role(k)==1 or k in ('iron','shadow'):
            c=(114,98,82) if k=="castnose" else (151,133,116) if k.startswith('cast') else (112,88,67) if k=='dirt' else (125,111,96) if k=='iron' else (33,22,14)
            f=1+.108*noise(51,39)+.094*noise(152,125)+.04*noise(8,7)+.182*grain
            f*=1-.202*hill(d/7)+.24*hill((d-9)/3)
            pits=noise(114,93)+.37*grain
            if k=='castnose':f*=1-.29*hill((y-.987)/.12)+.26*hill((y-.644)/.018)
            a=rgb(c,f)
            a=mix(a,(44,34,22),np.clip(pits-1.01,0,1))
            a=mix(a,(201,185,163),np.clip(-pits-1.16,0,1))
            if k=='iron':
                r=np.hypot(x-.5,y-.5)
                a*= (1-.53*hill((r-.44)/.027)+.36*hill((r-.406)/.029)-.55*hill(r/.174))[:,:,None]
            s.put(rect,a)
            continue
        isply=k.startswith('ply')
        vert=isply or k.startswith('post') or k=='cut'
        u,v=(x,y) if vert else (y,x)
        n,m=(w,h) if vert else (h,w)
        def stri(a,b):return noise(a,b) if vert else noise(b,a)
        flow=u+.016*stri(7,4)+.003*stri(21,6)
        knots=np.zeros_like(x)
        for j in range(8 if isply else 4):
            cx=pr.uniform(.044,.956)
            cy=pr.uniform(.074,.938)
            r=pr.uniform(5,17) if isply else pr.uniform(3,11)
            du=(u-cx)*n/r;dv=(v-cy)*m/r
            rad=np.hypot(du,dv*.78)
            flow+=du*.054*hill(rad/2.41)
            knots+=.42*hill(rad/.61)+.27*hill((rad-.95)/.093)+.13*hill((rad-1.28)/.087)+.12*hill((rad-1.66)/.063)
        freq=65 if isply else 26
        lines=(np.sin(flow*freq*6.28+stri(34,11)*1.4)+1)/2
        f=1+.061*stri(18,4)+.057*stri(90,7)+.041*stri(n//2,21)+.048*stri(113,174)+.085*grain-.12*lines**8-knots
        f*=1-.25*hill(d/5)+.12*hill((d-5)/2.5)
        if k=='end':
            r=np.hypot((x-.33),(y-.96)*.73)+.009*noise(14,9)
            f*=1-.58*(.5+.5*np.sin(r*81))**3
            f*=1-.51*hill((x-.44+y*.1+.008*noise(7,11))/.005)*(y>.57)
        c=(154,108,68) if isply or k=='cut' else (139,108,80) if k=='toe' else (164,125,88) if k=='cap' else (242,200,156) if k=='brace' else (207,166,124)
        if isply and int(k[-1])>=4:c=(169,126,89)
        if isply:f*=pr.uniform(.96,1.057)
        a=rgb(c,f)
        if isply or k=='cut':
            i=int(k[-1]) if isply else 0
            edge=.52+(.0037,-.0031,.0019,-.002)[i%4]+.00086*noise(27,7)+.0008*grain
            a*=1-.22*hill(y/.033)[:,:,None]
            pale=rgb((155,143,129),.63*f+.37)
            blue=rgb((30,51,79),f+.032*grain)
            paint=mix(pale,blue,y>edge+.041)
            a=mix(a,paint,((y>edge)&(d>1.2+1.67*grain+noise(51,67))).astype('f'))
            a=mix(a,(89,66,48),np.clip((y-.824)*1.43,0,1))
            # Local muddy splashes follow individual brush edges.
            spots=s.Image.new('L',(w,h))
            draw=s.ImageDraw.Draw(spots)
            for j in range(900 if i<4 and isply else 102):
                u=pr.uniform(0,w);v=h*(1-.442*pr.random()**2.39)
                if pr.random()>.47+.38*np.sin(u/57+i*3.21):continue
                r=pr.uniform(.22,2.89)*(.67+.51*pr.random())*(1.23 if i<4 else .74)
                if j%29==0:r*=1.91
                pts=[(u+r*pr.uniform(.67,1.36)*np.cos(a),v+r*pr.uniform(.68,1.4)*np.sin(a)) for a in np.arange(0,6.28,.64)]
                draw.polygon(pts,pr.randint(87,245))
            a=mix(a,rgb((179,137,98),1+.21*grain),np.float32(spots)/255)
            if isply:
                for u in (.071,.926):
                    for v in (.052,.458,.585,.943):
                        r=np.hypot((x-u)*w,(y-v)*h)
                        a*=1-.81*hill(r/5.9)[:,:,None]
                        a=mix(a,rgb((137,126,109),1+.15*grain+.35*hill(((y-v)*h+1.7)/.62)),r<3.2)
        if k in ('toe','cap'):
            if k=='toe':a*=1-.4*hill((1-y)/.21)[:,:,None]
            for i in range(19):
                r=np.hypot((x-(i+.54)/19)*w,(y-pr.choice([.213,.729]))*h)
                a*=1-.78*hill(r/4.25)[:,:,None]
                a=mix(a,(134,123,106),r<1.89)
        s.put(rect,a)
    s.save('061'+EXT)
if __name__=='__main__':paint()
