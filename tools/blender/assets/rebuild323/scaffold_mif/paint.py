from materials import Bake,np

b=Bake('074')
x,y=b.tile(992,144)
b.save('Yellow',b.metal([255,190,9],True))
b.save('Galvanized',b.metal([172,166,157]))
b.save('Boards',np.vstack([b.wood(tint) for tint in ([150,102,50],[161,111,58],[156,108,62],[143,98,56])]))
x,y=b.tile(248,112)
b.save('Ends',b.wood([150,100,43],True))
b.save('Feet',b.metal([97,80,56]))
b.save('Lip',b.metal([150,105,58]))
# A cast split socket with rolled rims, mould line and battered bolt face.
x,y=b.tile(224,288)
rim=np.minimum(x,1-x)
shade=-54*np.exp(-rim*80)+45*np.exp(-((rim-.08)/.03)**2)-54*np.exp(-((rim-.133)/.025)**2)
shade-=57*np.exp(-((y-.49)/.011)**2)
for t in (.16,.42,.68,.92):
    r=np.hypot((x-.53)*.52,y-t)
    shade+=96*np.exp(-((r-.066)/.013)**2)-64*np.exp(-((r-.082)/.009)**2)-37*(r<.062)
b.save('Coupler',b.metal([145,142,138])+shade[:,:,None])
x,y=b.tile(96,80)
b.save('Bolt',b.metal([105,89,67])+(np.sin(54*x)*21)[:,:,None])
