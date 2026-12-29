"""Aegean architecture. Distances are metres in individual façade frames."""
from math import pi, sin, cos

# Floors, entrance orientation, oil paint, construction.
BLUE = (57, 108, 154)
GREEN = (67, 105, 76)
HOUSES = {
    213: (1, 0, BLUE, 'house'),
    214: (1, 1, GREEN, 'house'),
    215: (1, 2, (171, 65, 49), 'house'),
    216: (1, 1, (42, 87, 129), 'trellis'),
    217: (2, 0, BLUE, 'house'),
    218: (2, 1, GREEN, 'house'),
    219: (2, 2, (197, 139, 48), 'vine'),
    220: (3, 3, (30, 126, 134), 'house'),
    222: (1, 0, BLUE, 'cupola'),
    223: (2, 0, BLUE, 'cupola'),
    206: (1, 0, (43, 87, 139), 'boat'),
    210: (1, 0, BLUE, 'cave'),
}
ATLAS = 1792
NAMES = ['wash', 'limestone', 'reveal', 'roof', 'glass', 'door', 'leaf', 'fluted',
         'paint', 'dark', 'light', 'iron', 'brass', 'amber', 'soot', 'oak',
         'sea', 'terracotta', 'plant', 'flower', 'shadow', 'vault', 'tiles', 'lid']

def charts(key):
    height = {206: 576, 210: 384}.get(key, HOUSES[key][0] * 328 + 48)
    layout = {i: (i*448, 0, 448, height) for i in range(4)}
    for i, name in enumerate(NAMES):
        layout[name] = ((i % 8)*224, height + [0, 384, 544][i//8],
                        224, 384 if i<8 else 160)
    return height + 704, layout

def dimensions(key, side):
    if key == 206:
        return ((4.32, 2.12, 5.63) if side%2 else (2.12, 4.32, 5.63))
    if key == 210:
        return (2.14, 2.14, 3.22)
    return (2.14, 2.14, HOUSES[key][0]*3.3+.20)

def openings(key, side):
    """Centre, sill, width, rectangular height, type, fanlight rise."""
    if key == 213:
        return [[(-.855,.147,1.015,2.37,'door',0),(1.065,1.08,.86,1.293,'open',0)],
                [(0.,1.08,.86,1.293,'open',0)],
                [(-1.065,1.08,.86,1.293,'open',0),(.855,.147,1.015,2.37,'door',0)],[]][side]
    if key == 206:
        return [[(0,.07,2.5,2.28,'boat',1.05)],
                [(x,1.65,.63,.77,'glass',0) for x in (-1.728,1.728)],
                [(0,1.7,.79,.95,'open',0)],
                [(x,1.65,.63,.77,'glass',0) for x in (-1.728,1.728)]][side]
    if key == 210:
        return [[(-.55,.09,1.14,1.57,'door',.57),(1.28,1.05,.6,.62,'glass',.30)],
                [(-.94,1.1,.55,.65,'glass',.27)],[],[]][side]
    floors, spin, _, _ = HOUSES[key]
    parts = []
    for floor in range(floors):
        level = floor*3.3
        face = (side-spin-floor)%4
        if face == 3:
            continue
        if face in (0,2):
            x = (-1 if face == 0 else 1)*.8132
            parts.append((x, .09 if not floor else level+.39, 1.04,
                          2.13 if not floor else 1.78, 'door' if not floor else 'french', 0))
        closed = key==220 and ((floor==1 and face==0) or (floor==2 and face==1))
        parts.append(((1.11,0,-1.14)[face], level+1.04, .83, 1.18, 'closed' if closed else 'open', 0))
    return parts

