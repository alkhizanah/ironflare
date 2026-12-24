"""Hand-authored layout and kit-specific starter sets."""

# Landmark, two outbuildings, low cover, large vegetation or rock, small dressing.
KIT_ASSETS = {
    "alpine": ("chalet", "refuge", "starthut", "cordwood", "rowan", "dwarf"),
    "construction": ("crane", "cabins", "box_blue", "precast", "spoil", "gravel"),
    "desert": ("watertower", "house_3", "house_8", "crate", "deadtree", "sage"),
    "forest": ("lookout", "logcabin", "ranger", "firewood", "oak", "fern"),
    "islands": ("windmill", "cube1", "dome1", "barrel", "lemon", "bougain"),
    "japan": ("corner", "shop3", "barhut", "planter", "maple", "potted"),
}


def prop(asset, at, yaw=0, **extra):
    return {"asset": asset, "at": at, **({"yaw": yaw} if yaw else {}), **extra}


def starter(tag, kit):
    landmark, main, small, cover, tall, dressing = KIT_ASSETS[kit]
    building = {"collision": "box"} if kit == "islands" else {}
    sapling = "young" if kit == "forest" else tall
    orchard_yaw = 0 if kit == "construction" else 60
    # North and south approaches share a visible central landmark, with lateral routes around it.
    return {
        "schema": 1,
        "id": tag,
        "name": tag.replace("_", " ").title(),
        "note": "A central landmark links two outposts and a pair of flanking routes",
        "kit": kit,
        "terrain": {"shape": "rolling", "play_half": 150, "rim": 25, "facet": 2.5},
        "lanes": [
            {"name": "West approach", "width": 9, "points": [[-104, -118], [-68, -56], [-54, 6], [-74, 64], [-116, 110]]},
            {"name": "East approach", "width": 9, "points": [[100, -116], [71, -55], [56, 3], [76, 62], [105, 119]]},
            {"name": "Southern crossing", "width": 7, "points": [[-68, -56], [-19, -43], [33, -43], [71, -55]]},
            {"name": "Northern crossing", "width": 7, "points": [[-74, 64], [-21, 48], [31, 45], [76, 62]]},
            {"name": "Lookout trail", "width": 5, "points": [[-19, -43], [-15, -19], [-15, 19], [-21, 48]]},
        ],
        "props": [
            prop(landmark, [17, 3], 90, **building),
            prop(small, [33, -14], 180, **building),
            prop(cover, [39, -20]),
            prop(cover, [-29, -18], 90),
            prop(tall, [-40, 24]),
            prop(tall, [10, 30], 90),
            prop(tall, [33, 24], 180),
            prop(dressing, [38, 23], 45),
            prop(dressing, [48, 28], 135),
            prop(dressing, [-44, 24]),
        ],
        "prefabs": {
            "outpost": [
                prop(main, [0, 0], **building),
                prop(small, [4, -12], 90, **building),
                prop(cover, [-8, -2], 90),
                prop(cover, [-8, -5], 90),
                prop(cover, [5, -7]),
                prop(tall, [12, -6], 90),
                prop(tall, [10, 4], 270),
                prop(dressing, [7, -3]),
            ],
            "shelter_belt": [
                prop(tall, [0, 0]),
                prop(sapling, [6, 3], orchard_yaw, scale=0.8),
                prop(tall, [-5, 4], orchard_yaw * 2, scale=0.9),
                prop(sapling, [10, 8], orchard_yaw * 3, scale=0.7),
                prop(dressing, [-3, -4], 40),
                prop(dressing, [6, 8], 200, scale=1.1),
                prop(dressing, [-9, 6], 320, scale=1.2),
            ],
        },
        "instances": [
            {"prefab": "outpost", "at": [-58, -83], "yaw": 90},
            {"prefab": "outpost", "at": [58, 90], "yaw": 270},
            *[{"prefab": "shelter_belt", "at": at, "yaw": round(yaw / 90) * 90 if kit == "construction" else yaw}
              for at, yaw in [
                ([-121, -94], 28), ([-106, -52], 154), ([-117, -12], 214),
                ([-107, 30], 300), ([-125, 66], 264), ([-118, 128], 124),
                ([-56, 116], 27), ([-23, 95], 86), ([12, 117], 48),
                ([60, 127], 124), ([113, 92], 226), ([122, 51], 320),
                ([104, 15], 19), ([127, -30], 300), ([115, -72], 242),
                ([70, -102], 127), ([26, -121], 66), ([-16, -102], 300),
            ]],
        ],
        "spots": {
            "spawns": [
                {"at": [-78, -105], "yaw": 18}, {"at": [-47, -63], "yaw": 35},
                {"at": [43, -86], "yaw": 315}, {"at": [78, 100], "yaw": 201},
                {"at": [52, 65], "yaw": 202}, {"at": [-51, 87], "yaw": 135},
            ],
            "loot": [{"at": point} for point in [[-36, -75], [-31, -18], [36, -18], [37, 69], [10, 20], [73, -16]]],
            "vehicles": [{"at": [-43, -90], "yaw": 90}, {"at": [45, 99], "yaw": 270}],
        },
    }
