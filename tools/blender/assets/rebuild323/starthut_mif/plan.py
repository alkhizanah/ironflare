from pathlib import Path
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/starthut_mif'
ID='037'
ASSET='Starthut'
MAT='Race start | charred spruce, vermilion and zinc'
PATCH={**{f'lap{i}':(0,i*88,1024,88) for i in range(8)},
    'post':(0,704,1024,104),'trim':(0,808,1024,112),'red':(0,920,1024,104),
    'run':(1024,0,600,502),'glass':(1624,0,196,328),'clock':(1820,0,228,228),
    'amber':(1820,228,120,100),'zinc':(1940,228,108,100),'case':(1624,328,180,174),
    'iron':(1804,328,124,174),'linen':(1928,328,120,174),
    'snow':(1024,502,512,330),'liner':(1536,502,512,330),
    'lip':(1024,832,1024,63),'gate':(1024,895,820,129),'grout':(1844,895,204,129)}
