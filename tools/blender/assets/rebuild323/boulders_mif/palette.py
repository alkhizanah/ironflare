"""Atlas coordinates in pixels, origin at the bottom left.
Each rock owns an unbroken strip from the heel over the crest. The two large
buttresses have deliberately different fracture directions and snow limits.
"""
CHARTS = [
    (0,0,1152,728), (0,728,1152,642),
    (1152,0,896,532), (1152,532,896,472),
    (1152,1004,896,352), (0,1370,404,374),
    (404,1370,384,374), (0,1744,253,304),
    (253,1744,258,304), (511,1744,277,304),
    (1202,1356,846,692), (788,1370,414,498), (788,1868,414,180),
]
SIZE = 2048
BORDER = 5
