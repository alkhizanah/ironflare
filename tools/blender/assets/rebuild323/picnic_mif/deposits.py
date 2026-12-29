"""Shared survey of powder islands in the table's metre-space coordinates."""
from math import pi,sin,cos

# Centre, horizontal radii, crest height, edge character. Lobes follow
# separate boards and overlap just enough to bridge some drainage slots.
PATCHES=[
    (-.46,.024,.277,.219,.06126,1),
    (-.609,-.154,.197,.121,.038,3),
    (-.447,.221,.216,.126,.045,4),
    (-.205,.074,.225,.082,.029,7),
    (-.540,-.263,.117,.094,.026,8),
    (.769,.192,.183,.101,.046,11),
    (.718,.041,.108,.139,.028,12),
    (.837,.284,.091,.057,.018,13),
    (-.781,-.716,.204,.095,.043,18),
    (-.63,-.754,.184,.058,.021,23),
    (.178,.683,.232,.113,.033,31),
    (.376,.743,.164,.059,.021,36)
]
SEATS=[(-.78,.16),(-.60,.16),(-.32,.144),(-.16,.144),(0.,.144),(.16,.144),(.32,.144),(.60,.16),(.78,.16)]
def drift_radius(t,seed,s=sin,c=cos):
    return 1+.106*s(3*t+seed)+.087*c(5*t-.7*seed)+.055*s(7*t+.3*seed)
