"""Matched UV coverage and physical aperture dimensions for islands/cube1."""
from plan import CHART

CHART.update(vent=(448,448,64,64),lamp=(512,448,64,64))


def bays(side):
    if side==3:
        return []
    if side==1:
        return [('win',0,1.088,.89,1.295)]
    sign=1 if side==0 else -1
    return [('entry',-.925*sign,.155,1.063,2.349),
            ('win',1.044*sign,1.088,.89,1.295)]
