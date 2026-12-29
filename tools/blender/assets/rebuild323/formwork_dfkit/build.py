"""056. Four reusable shutters, jack props and a single boarded rear walkway."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sections import *
from surface import Atlas,Material,tint,mix,sat,g,np,Image,ImageDraw
class Shutter(Atlas):
    def __init__(self):
        super().__init__(2048,{'Resin ply':(.72,.01),'Frame enamel':(.73,.16),'Zinc and iron':(.58,.29),'Sawn spruce':(.87,0)},6124)
        for i in range(8):self.add('ply'+str(i),256*i,0,256,1024,'Resin ply')
        for i,k in enumerate(['edge0','edge1','edge2','edge3','rail','waler','rib','boarding']):
            self.add(k,0,1024+i*128,1408,128,'Sawn spruce' if k=='boarding' else 'Frame enamel')
        for j,k in enumerate(['ram','collar','strut','thread']):
            self.add(k,1408,1024+j*128,640,128,'Frame enamel' if k=='collar' else 'Zinc and iron')
        for j,k in enumerate(['iron','head','pair','shoe','pin','ear','washer','hex']):
            self.add(k,1408+j%4*160,1536+j//4*256,160,256,'Zinc and iron')
    def paint(self,p):
        k,x,y,e,d=p.name,p.x,p.y,p.e,p.d
        if k.startswith('ply'):
            rear=int(k[-1])>=4
            rgb=([78,61,49] if rear else [81,54,41])
            v=p.wood(np.array(rgb)+p.R.uniform(-4,4))
            dirt=(.91*g(1-y,.088)+.36*g(y,.061)+.76*g(e,6)+.19*g(e,24))
            chalk=sat((p.stain+.72*p.b+.32*p.m+1.32*dirt-2.72)*2.5)
            v=mix(v,tint([158,153,141],p.grain*1.45),chalk*.57)
            v+=(-23*g(e,4)-9*g(e,16)-17*g(y-.511,.015))[:,:,None]
            if rear:
                for z in (.335,.695,1.043,1.52,1.88,2.39):
                    v-=18*g(y-(2.995-z)/2.93,.025)[:,:,None]
            else:
                for a in (-.214,.214):
                    for z in (.945,2.45):
                        dx=(x-.5)*.88-a
                        dz=(1-y)*2.93+.065-z
                        r=np.hypot(dx,dz)
                        v=mix(v,tint([27,22,19],p.grain*.7),g(np.hypot(dx-.015,dz+.015),.082)*.91)
                        v=mix(v,tint([49,43,40],p.grain+.5*d-22*g(r-.073,.003)+42*g(r-.067,.003)+23*dz/.07),sat((.074-r)*530))
                        v=mix(v,tint([83,75,66],p.grain-22*g(r-.053,.004)),sat((.054-r)*530))
            scratches=Image.new('L',(p.w,p.h))
            draw=ImageDraw.Draw(scratches)
            R=p.R.uniform
            for _ in range(115):
                u,w=R(0,251),R(0,1015)
                a,b=R(-20,20),R(-35,35)
                draw.line((u,w,u+a*.4+1,w+b*.4,u+a,w+b),fill=int(R(31,133)))
            return mix(v,[204,179,150],np.asarray(scratches,'f')/255*sat(.54+.36*d))
        if k=='boarding':
            return np.transpose(Material(k,p.h,p.w,911).wood([180,149,116]),(1,0,2))-(27*g(e,3))[:,:,None]
        if k in ('waler','rail','rib') or k.startswith('edge'):
            rgb=[240,177,11] if k=='waler' else [219,148,6] if k!='rib' else [160,132,79]
            v=p.metal(rgb,1.34 if k!='rail' else 1.14)
            if k=='waler':
                v+=(-41*g(y-.52,.049)+23*g(y-.58,.026)-27*g(y-.09,.031)+17*g(y-.90,.013))[:,:,None]
            if k=='rib':v+=(-27*g(y-.44,.33)+19*g(y-.78,.045))[:,:,None]
            if k.startswith('edge'):
                v+=(15*g(y-.14,.025)-27*g(y-.11,.013)-26*g(x,.049))[:,:,None]
                for u in (.036,.149,.453,.53,.811,.954):v=p.bolt(v,u,.51,4,.64)
            return v
        if k in ('ram','collar','thread','strut'):
            v=p.metal([240,165,19] if k=='collar' else [184,178,171] if k=='ram' else [126,120,112],.97)
            if k in ('collar','ram','thread'):
                v+=(16*np.sin(tau*3*y)-38*g(x,.037)-32*g(1-x,.034))[:,:,None]
            if k in ('ram','thread'):
                v+=(sat((x-.52)*90)*sat((.70-x)*90)*(29*np.sin(x*tau*115)-39))[:,:,None]
                for u in (.46,.711,.722,.947):v+=(-45*g(x-u,.004)+27*g(x-u-.006,.003))[:,:,None]
                for u in (.78,.81,.84,.87,.9):
                    for yy in (.25,.75):v-=(91*g(x-u,.005)*g(y-yy,.049))[:,:,None]
            if k=='collar':
                v+=(-58*g(x-.041,.023)-52*g(x-.957,.027)+25*g(x-.079,.018)+18*g(x-.909,.017))[:,:,None]
            return v
        rgb={'iron':[106,96,85],'head':[163,154,142],'washer':[62,55,48],'ear':[124,110,88],'pin':[173,160,142],
             'pair':[123,114,100],'shoe':[119,108,98],'hex':[136,124,109]}[k]
        v=p.metal(rgb,.93)
        if k=='ear':v+=(-42*g(y-.095,.031)-42*g(y-.917,.031)+22*g(y-.16,.028)+22*g(y-.87,.028))[:,:,None]
        if k=='pair':
            for u in (.27,.73):v=p.bolt(v,u,.5,25)
        if k in ('ear','head','hex'):v=p.bolt(v,.5,.5,51 if k=='ear' else 58,1.1)
        if k=='shoe':
            for u in (.13,.87):
                for vv in (.13,.87):v=p.bolt(v,u,vv,13)
        return v

def formwork(m):
    B=m.box
    t=m.t
    for i in range(4):
        x=i-1.5
        for side in (-1,1):
            a=x+side*.466
            B('edge'+str((i+int(side>0))%4),a-.03,a+.03,-.091,.071,0,3.06,'d')
        for z in (0,1.492,2.995):
            B('edge'+str(i),x-.438,x+.438,-.088,.067,z,z+.065,'lrd' if z==0 else 'lr')
        B('iron',x-.44,x+.44,-.057,.012,.065,2.995,'lrdu',{'f':'ply'+str(i),'b':'ply'+str(i+4)},grain=0)
        for z in (.335,1.043,1.88):
            B('rib',x-.439,x+.439,.009,.060,z-.022,z+.022,'lrf')
        for z in (.945,2.45):
            for a in (x-.214,x+.214):
                if t:
                    m.shaft('washer',(a,-.056,z),(a,-.079,z),.073,8 if t==1 else 10,'b',smooth=False)
                m.shaft('pin',(a,-.057,z),(a,-.138,z),.034,6,'b',end='hex',smooth=False)
                if t==2:m.shaft('thread',(a,-.136,z),(a,-.179,z),.016,5,'b',end='pin')
        for z in (.695,2.39):
            B('iron',x-.091,x+.091,.188,.227,z-.089,z+.089,'f',{'b':'pair'},grain=0)
            if t:
                for a in (x-.043,x+.043):
                    m.shaft('pin',(a,.224,z),(a,.251,z),.023,6,'b',end='head',smooth=False)
    for x in (-1,0,1):B('iron',x-.009,x+.009,-.065,.049,.008,3.048,'lr')
    for z in (.695,2.39):
        B('waler',-2,2,.059,.195,z-.073,z+.073)
    for x in (-1.90,-.65,.65,1.90):
        B('strut',x-.033,x+.033,.051,.859,2.745,2.812,'f')
        m.bar('strut',(x,.171,2.399),(x,.681,2.766),.045,.055)
        B('rail',x-.024,x+.024,.809,.857,2.778,3.775,'ud')
    for j in range(3):
        y=.111+j*.233
        B('boarding',-1.98,1.98,y,y+.223,2.812,2.872)
    B('boarding',-1.956,1.956,.775,.809,2.871,2.995,'d')
    for z in (3.316,3.726):B('rail',-1.925,1.925,.8075,.8585,z,z+.049)
    print('panels and catwalk',m.count())
    for s in (-1,1):
        for sign in (-1,1):
            rear=s>0
            x=(1.45 if rear else 1.)*sign
            foot=x+sign*(.041 if rear else .156)
            cy=.852 if rear else -.85
            z=2.39 if rear else 2.713
            y=.257 if rear else -.159
            a=V((foot,cy,.139))
            b=V((x,y,z))
            B('iron',foot-.15,foot+.15,cy-(.152 if rear else .15),cy+(.152 if rear else .15),0,.059,'d',{'u':'shoe'})
            B('iron',foot-.079,foot+.079,cy-.062,cy+.062,.058,.176,'d',{'l':'ear','r':'ear','f':'ear','b':'ear'},grain=1)
            B('edge2',x-.079,x+.079,*sorted((.187 if rear else -.079,y+s*.065)),z-.074,z+.068,'f' if rear else 'b',{'l':'ear','r':'ear','f':'ear','b':'ear'},grain=1)
            for pivot in (a,b):
                m.shaft('iron',pivot-X*.103,pivot+X*.103,.031,6,'ab',end='head',smooth=False)
            m.shaft('ram',a,b,.043,(7,8,10)[t])
            m.shaft('collar',a.lerp(b,.388),a.lerp(b,.526),.063,(6,8,10)[t],'ab',end='iron')
            if rear:
                m.shaft('strut',(foot,.756,.059),(x,.207,.695),.031,(5,6,8)[t])
                if t:B('iron',foot-.044,foot+.044,.716,.798,.057,.116,'d',{'l':'ear','r':'ear'})
            if t==2:
                for dx in (-.107,.107):
                    for dy in (-.109,.109):
                        pin=V((foot+dx,cy+dy,.058))
                        m.shaft('pin',pin,pin+.027*Z,.021,5,'b',end='head',smooth=False)
                m.shaft('pin',a.lerp(b,.702),a.lerp(b,.721),.052,8,'ab',end='iron')
if __name__=='__main__':build('056',(1304,1956,2608),formwork,Shutter())
