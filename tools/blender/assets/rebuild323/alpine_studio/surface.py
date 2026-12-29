"""Layered digital paint. Original masks, all baked to portable sRGB base colour."""
def finish_paint(px,kind,key,u,v,clouds,noise,grit,R):
    rgb=px[:,:,:3]
    def tint(c,mask):
        w=np.clip(mask,0,1)[:,:,None]
        rgb[:]=rgb*(1-w)+w*c
    if kind=='seam':
        # Downhill is +u. Nine standing seam panels; cool occlusion in the fold.
        phase=(v*9+.5)%1-.5
        s=np.abs(phase)
        panel=np.floor(v*9).astype(int)
        rgb*=np.clip(1+noise(2,512)*.029+noise(6,109)*.042+R.normal(0,.04,9)[panel]
                     -.36*np.exp(-s*18)+.20*(phase>0)*np.exp(-s*36),.34,1.49)[:,:,None]
        tint([.75,.77,.78],(s<.011)*.64)
        tint([.17,.19,.215],((phase>-.085)&(phase<-.049))*.64)
        # Tiny frost crystals, deeper on the cold shoulder of the folded seam.
        ash=noise(68,265)*.26+grit*.23+clouds*.19+noise(17,106)*.18
        seam=(.94-3*u+ash+.18*np.sin(120*v)-s*10+R.normal(0,.22,9)[panel])
        shelf=(.81-5.3*u+ash*1.3+noise(6,20)*.23-s*2.55+R.normal(0,.27,9)[panel])
        lower=(1-19*(1-u)+ash*.48+.21*np.sin(v*59))
        crack=(.67-s*11+ash-.53*np.sin(u*3.14))
        flecks=np.maximum.reduce([seam,shelf,lower,crack])-.31
        tint([.92,.95,1],np.clip(flecks*3.7,0,1))
        rgb*=(1-.34*np.exp(-u*22))[:,:,None]
    if kind=='glass':
        # Irregular mountain and pine silhouettes under a clouded sky.
        jitter=np.interp(u,np.linspace(0,1,118),R.uniform(-.02,.02,118))
        ridge=.38+.063*np.sin(7*u+.3)+.049*np.sin(26*u)+.035*np.sin(48*u)+jitter
        sky=.62+.87*v+.32*clouds+.06*noise(7,55)
        rgb[:]=sky[:,:,None]*np.array([.235,.289,.372])
        rock=(.153+.019*grit+.038*clouds+.08*np.maximum(0,noise(21,35)))
        rgb[v<ridge]=(rock[:,:,None]*[.83,.99,1.29])[v<ridge]
        tint([.438,.499,.55],(v<ridge)*(v>ridge-.11)*np.maximum(0,clouds+.31*grit))
        needles=(u*57)%1-.5
        tree=.224+.048*np.sin(9*u)+.047*np.sin(25*u)+(.51-np.abs(needles))*(.12+.1*noise(12,6))
        tint([.075,.089,.121],(v<tree)*.65)
        rgb*=(.71+.26*np.sin(pi*u))[:,:,None]
        if key=='sash':
            hem=.124+.19*(v-.272)**2+.011*np.sin(v*16)
            fabric=.81+.14*np.sin(u*141+np.sin(v*5))+.05*clouds
            tint(fabric[:,:,None]*[1,.96,.88],np.minimum(u,1-u)<hem)
    if kind in ('grain','boards'):
        # Uneven oxidation on older patches, fibres and narrow checks.
        patina=.22+.42*clouds+.23*noise(6,26)
        tint([.51,.48,.44],patina*.41)
        rgb*=np.clip(.96+.19*noise(5,62)+.117*noise(7,144)+.079*grit,.35,1.53)[:,:,None]
        checks=np.abs(np.sin(169*v+.38*noise(5,9)))
        rgb*=1-.48*((checks<.139)&(noise(8,29)>.24))[:,:,None]
        if key=='clad':
            rgb*=1-.30*np.exp(-((v*8)%1)*15)[:,:,None]
    if kind=='stone':
        # Thin slate courses, chipped pale top edges and staggered dark grout.
        t=v*6+.063*clouds
        r=(u*3+.42*np.floor(t)+.04*clouds)%1
        slate=(.346+.11*clouds+.028*grit+.061*np.sin(92*np.floor(t)+.051*np.floor(3*u)))
        rgb[:]=slate[:,:,None]*[1.05,1,.93]
        tint([.125,.115,.10],((r<.036)|(t%1<.084))*.87)
        tint([.74,.71,.69],((t%1>.826)&(t%1<.952))*.63)
    np.clip(rgb,.001,1,out=rgb)
