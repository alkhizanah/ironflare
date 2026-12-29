"""Procedurally paint the plant parts in local botanical coordinates.
Images are only temporary staging inputs. A copy of the atlas lives in each blend.
"""
import json
import sys
from math import sin,cos,pi,tau,hypot
from pathlib import Path
from random import seed, uniform as R, choice

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

work=Path(sys.argv[1])
seed(713)
rng=np.random.default_rng(71)
layers={}

def rgba(col,k=1):
    return tuple(max(0,min(255,round(v*k))) for v in col)+(255,)

class Art:
    def __init__(self,w,h):
        self.w=w
        self.h=h
        self.a=np.zeros((h,w,4),np.uint8)

    def put(self,name):
        layers[name]=Image.fromarray(self.a[::-1])

    def line(self,pts,width,col):
        im=Image.fromarray(self.a)
        ImageDraw.Draw(im).line(pts,fill=rgba(col),width=max(1,round(width)),joint='curve')
        self.a=np.array(im)

    def leaf(self,A,B,width,col,bend=0,kind='ovate',k=1):
        dx,dy=B[0]-A[0],B[1]-A[1]
        length=hypot(dx,dy)
        pad=int(abs(bend)+width+3)
        x0=max(0,int(min(A[0],B[0]))-pad)
        y0=max(0,int(min(A[1],B[1]))-pad)
        x1=min(self.w,int(max(A[0],B[0]))+pad)
        y1=min(self.h,int(max(A[1],B[1]))+pad)
        if x0>=x1 or y0>=y1:return
        dy0,dx0=np.mgrid[y0:y1,x0:x1].astype(np.float32)
        dx0-=A[0]
        dy0-=A[1]
        t=(dx*dx0+dy*dy0)/(length**2)
        t0=t.clip(0,1)
        side=(dx*dy0-dy*dx0)/length - bend*4*t0*(1-t0)
        phase=R(-pi,pi)
        w=np.sin(pi*t0).clip(0,1)**.68*(1.15-.42*t0)
        if kind=='fern':
            w=(1-t0)**.57*(.78+.43*np.sin(pi*t0))
            w*=1-.29*(.5+.5*np.cos(t0*tau*10-np.abs(side)/width*2.8+phase))**2
        if kind=='spoon':
            w=(np.sin(pi*t0).clip(0,1)**.48)*(.41+1.05*t0)
        if kind=='petal':
            w=(np.sin(pi*t0).clip(0,1)**.49)*(.57+.87*t0)
        if kind=='needle':
            w=.87*(1-t0**3)**.65
        p=side/width
        s=p/(w+.001)
        d=abs(s)
        take=(d<=1)&(t>=0)&(t<=1)
        if not take.any():return
        t,s,d,p=[arr[take] for arr in (t,s,d,p)]
        glint=.81+.25*t+.085*np.sign(s)+.078*np.sin(d*4.2)
        glint+=.055*np.sin(13*t+phase+d*3)+.055*(d>.923)
        glint+=rng.normal(0,.02,len(t))
        rgb=np.array(col,np.float32)*(glint*k)[:,None]
        if kind=='petal':
            rgb+=((.5+.5*np.cos(48*s*(.25+t)+phase))**3*20*t)[:,None]
            rgb+=np.array([33.,19.,4.])*(1-t[:,None])**4
        else:
            veins=t*(9 if kind=='fern' else 6)-1.43*abs(p)**.85-.12*(s<0)
            lines=np.cos(tau*veins)
            veins=((lines>.9)*.13-(lines<-.54)*.036)*(1-d)
            main=np.exp(-(p/(.018+.043*(1-t)+.35/width))**2)
            rgb+=(veins+.23*main)[:,None]*np.array([159,155,66])
            rgb+=np.array([19,10,1])*np.maximum(0,t[:,None]-.55)
        region=self.a[y0:y1,x0:x1]
        region[take,:3]=rgb.clip(0,255).astype(np.uint8)
        region[take,3]=255

def fern():
    for i,col in enumerate(((84,127,53),(99,145,53),(117,149,51),(66,115,54))):
        a=Art(280,896)
        def axis(t):
            return (140+9*sin(t*pi)*sin(i+t*4),t*889)
        for j in range(22):
            t=j/22
            a.line([axis(t),axis((j+1)/22)],10-8*t,(144+31*t,145+23*t,56))
        n=19+i
        for j in reversed(range(n)):
            for sign in (-1,1):
                f=max(0,(j+(.32 if sign==1 else 0)+R(-.08,.08))/n)
                t=.139+.802*f
                start=axis(t)
                spread=(.62+.42*sin(pi*(f**.68)))*(1-f**2.7)**.78
                w=118*spread*R(.9,1.05)
                end=(start[0]+sign*w,start[1]+w*(.19+.81*f**2)+R(-7,7))
                a.leaf(start,end,(17.2-9*f**2)*R(.85,1.16),col,
                       sign*R(-8,2)*spread,'fern',R(.86,1.08)*(.85+.29*t))
        a.leaf(axis(.932),axis(.999),8,col,1,'fern',1.17)
        for j in range(35):
            t=j/35
            a.line([axis(t),axis((j+1)/35)],5.8-4.9*t,(149+45*t,157+36*t,68))
        a.put('fern'+str(i))

def pack(name,keys,columns):
    images=[layers[k] for k in keys]
    w=max(im.width for im in images)+4
    h=max(im.height for im in images)+4
    sheet=Image.new('RGBA',(columns*w,((len(keys)+columns-1)//columns)*h))
    layout={}
    for j,(key,im) in enumerate(zip(keys,images)):
        x,y=j%columns*w+2,j//columns*h+2
        sheet.paste(im,(x,y))
        layout[key]=[(x+.5)/sheet.width,1-(y+im.height-.5)/sheet.height,
                     (im.width-1)/sheet.width,(im.height-1)/sheet.height]
    sheet.save(work/(name+'.png'))
    (work/(name+'.json')).write_text(json.dumps(layout))

if __name__ == '__main__':
    targets=set(sys.argv[2:])
    if '106' in targets:
        fern()
        pack('106',list(layers),4)
