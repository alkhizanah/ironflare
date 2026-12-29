"""Check for dropouts in both side views using the same projected coverage at reduced size.
An offline area resample tests the asset, not runtime rasterization or temporal stability.
"""
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
for tier in ('032','032-medium','032-high'):
    for view in ('left','right'):
        im=Image.open(root/'dfkit'/(tier+'-'+view+'.png')).convert('L')
        for factor in (1,2,4,8):
            img=np.asarray(im.resize((800//factor,640//factor),Image.Resampling.BOX),dtype='f')
            # Scan an individual band around each projected sagging line all the
            # way to the bare tails, skipping only fractional terminal columns.
            mins=[]
            for initial in (299,318):
                visibility=[]
                for j in range(int(44/factor)+1,int(756/factor)-1):
                    x=(j+.5)*factor
                    y=int((initial+23.64*(1-((x-400)/356.6)**2))/factor)
                    radius=max(0,5//factor)
                    sample=img[y-radius:y+radius+1,j].min()
                    visibility.append(img[240//factor,j]-sample)
                mins.append(min(visibility))
            print(tier,view,800//factor,'px minimum luma contrast:',*(round(k,1) for k in mins))
            assert min(mins)>2,(tier,view,mins)
