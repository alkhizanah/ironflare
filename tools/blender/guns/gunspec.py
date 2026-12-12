def rule(obj=None, mat=None, box=None, tris=None, below=None):
    return {"obj": obj, "mat": mat, "box": box, "tris": tris, "below": below}


ALL = (0.0, 1.0)


def box(x=ALL, y=ALL, z=ALL):
    return rule(box=(x, y, z))


GUNS = {
    "G3": {"file": "Mid_Nine", "face": "-Y", "keep": [rule(box=((0.3, 0.7), (0.36, 0.8), (0.15, 1.0)))], "keep_raw": True, "mag": [rule(box=((0.44, 0.56), (0.57, 0.76), (0.2, 0.92)), tris=(700, 900))]},
    "G6": {"file": "Mid_HandCannon", "face": "-Y", "level": "slide", "mag": [rule(obj="mag_low"), rule(obj="bullet_low")], "bolt": [rule(obj="slide_low")], "paint": [("A", (0.425, 0.59), (0.80, 0.91)), ("B", (0.43, 0.57), (0.808, 0.858)), ("B", (0.365, 0.675), (0.718, 0.808)), ("A", (0.37, 0.475), (0.515, 0.675)), ("B", (0.375, 0.465), (0.515, 0.675))]},
    "G8": {"file": "Mid_Nagant", "face": "+X", "drop": [rule(obj="Chain")], "paint": [("A", (0.025, 0.175), (0.13, 0.47), "wood"), ("B", (0.025, 0.175), (0.12, 0.47), "wood")]},
    "G9": {"file": "Mid_Buzz", "face": "+Y", "mag": [rule(mat="Mag", box=((0.58, 0.76), ALL, (0.0, 0.45)))]},
    "G11": {"file": "Mid_Whip", "face": "-Y", "mag": [rule(obj="mag_low")], "bolt": [rule(obj="slider_low"), rule(obj="handle_low")], "paint": [("A", (0.835, 0.945), (0.78, 0.84)), ("A", (0.595, 0.685), (0.55, 0.69)), ("B", (0.835, 0.945), (0.765, 0.835)), ("B", (0.59, 0.68), (0.55, 0.70)), ("B", (0.465, 0.57), (0.78, 0.84))]},
    "G13": {"file": "Mid_Hornet", "face": "-X", "drop": [rule(obj="UZI Bullet")], "mag": [rule(obj="Object_42")]},
    "G15": {"file": "Mid_TriShot", "face": "+Y", "mag": [rule(obj="MAGAZINE")], "bolt": [rule(obj="BOLT CARRIER"), rule(obj="CHANRIGN")], "paint": [("B", (0.01, 0.065), (0.33, 0.64)), ("B", (0.482, 0.528), (0.02, 0.21)), ("A", (0.498, 0.548), (0.35, 0.58)), ("A", (0.405, 0.455), (0.50, 0.60))]},
    "G16": {"file": "Mid_Liner", "face": "-X", "drop": [box(y=(0.0, 0.7))], "mag": [box(x=(0.42, 0.58), y=(0.7, 1.0), z=(0.0, 0.5))], "paint": [("A", (0.445, 0.545), (0.74, 0.81)), ("A", (0.478, 0.528), (0.462, 0.515)), ("A", (0.48, 0.525), (0.588, 0.635))]},
    "G19": {"file": "Mid_Brick", "face": "+Y", "drop": [rule(mat="bayonet"), rule(tris=(20000, 99999))], "mag": [rule(mat="magazine")], "paint": [("B", (0.452, 0.482), (0.66, 0.75))]},
    "G21": {"file": "Mid_Sturm", "face": "+Y", "level": "Barrel", "roll": "Recievers", "drop": [rule(obj="Belt")], "mag": [rule(obj="Magazine_")], "bolt": [rule(obj="Body_Bolt")], "paint": [("A", (0.515, 0.568), (0.07, 0.18)), ("B", (0.515, 0.568), (0.07, 0.18)), ("A", (0.335, 0.375), (0.815, 0.875))]},
    "G23": {"file": "Mid_Marksman", "face": "-Y", "mag": [box(x=(0.29, 0.39), z=(0.0, 0.5))]},
    "G25": {"file": "Mid_Tapper", "face": "+Y", "tint": 0.65, "mag": [box(x=(0.27, 0.43), z=(0.0, 0.45))]},
    "G28": {"file": "Mid_Hush", "face": "-Y", "drop": [rule(mat="3x39"), rule(mat="Springs")], "mag": [rule(mat="Mag_tex")]},
    "G29": {"file": "Mid_Ranger", "face": "+X", "drop": [rule(mat="sticker"), box(x=(0.18, 0.66), z=(0.74, 1.0))]},
    "G30": {"file": "Mid_Longshot", "face": "+Y", "drop": [rule(obj="Icosphere"), rule(mat="Glass"), rule(obj="Plane."), box(x=(0.18, 0.75), z=(0.66, 1.0))], "mag": [box(x=(0.38, 0.5), z=(0.0, 0.34))], "paint": [("A", (0.32, 0.38), (0.715, 0.865)), ("A", (0.405, 0.475), (0.465, 0.575)), ("A", (0.07, 0.145), (0.35, 0.45)), ("B", (0.40, 0.468), (0.47, 0.585)), ("B", (0.085, 0.15), (0.355, 0.465))]},
    "G35": {"file": "Mid_Scatter", "face": "+X"},
    "G36": {"file": "Mid_Breacher", "face": "+Y", "bolt": [rule(obj="bolt_TTI")], "paint": [("A", (0.33, 0.56), (0.60, 0.80)), ("B", (0.34, 0.452), (0.62, 0.80)), ("B", (0.455, 0.505), (0.60, 0.69))]},
    "G40": {"file": "Mid_BarrelRoll", "face": "+X", "drop": [rule(obj="skope"), rule(obj="kronshteyn")], "mag": [rule(obj="skore1")], "paint": [("A", (0.65, 0.76), (0.865, 0.955)), ("A", (0.775, 0.815), (0.61, 0.70)), ("B", (0.65, 0.76), (0.84, 0.96)), ("B", (0.555, 0.598), (0.17, 0.29)), ("B", (0.05, 0.075), (0.62, 0.70))]},
    "G41": {"file": "Mid_Anchor", "face": "-X", "drop": [box(x=(0.76, 0.97), z=(0.0, 0.42)), rule(box=((0.27, 0.39), (0.56, 1.0), (0.8, 1.0)), tris=(1, 250))], "mag": [box(x=(0.25, 0.45), y=(0.55, 1.0), z=(0.2, 0.7))]},
    "G42": {"file": "Mid_Chatter", "face": "-Y", "drop": [rule(obj="handle_minimi")], "mag": [rule(obj="mag_"), rule(obj="bullet")], "bolt": [rule(obj="bolt_")]},
    "G47": {"file": "Mid_Spinner", "face": "-Y", "paint": [("A", (0.0, 0.065), (0.9, 1.01)), ("B", (0.0, 0.065), (0.9, 1.01))]},
    "V98": {"file": "Mid_Static", "face": "-Y", "drop": [rule(obj="belt")], "paint": [("A", (0.29, 0.45), (0.895, 0.952)), ("B", (0.29, 0.45), (0.895, 0.952))]},
    "G51": {"file": "Mid_Boomer", "face": "-Y", "mag": [rule(mat="RPG7Rocket")]},
    "F01": {"file": "Mid_Farsight", "face": "-X", "drop": [rule(obj="scope"), rule(obj="lenses")], "mag": [rule(obj="mag_")], "bolt": [rule(obj="bolt_lambert"), rule(obj="bolt_handle")]},
    "B01": {"file": "Mid_Bruiser", "face": "-Y", "mag": [rule(mat="Clip")]},
    "H01": {"file": "Mid_Hunter", "face": "-Y"},
    "S01": {"file": "Mid_ScoutCarbine", "face": "-Y", "drop": [rule(obj="Object_2")]},
}
