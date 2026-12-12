KIT = "racing"
UV_SCALE = 64

GAIN = {"building": 1.35}
GAIN_MODEL = {"stand": 0.92, "roof": 1.1, "billboard": 1.15, "tower": 1.2, "diner": 1.8, "mesa": 1.22}

LAYER = {
    "detail": 0,
    "woodgrain": 11,
    "precast": 13,
    "metal": 3,
    "wood": 4,
    "concrete": 5,
    "shutter": 6,
    "fabric": 7,
    "glass": 10,
    "paint": 15,
    "brick": 16,
    "planks": 17,
    "corrugated": 19,
    "strata": 20,
    "shingle": 22,
    "canvas": 23,
    "rock": 24,
    "rustplate": 27,
    "barrel": 28,
    "stucco": 30,
    "flagstone": 31,
    "rubber": 0,
    "leaf": 32,
}

TILE = {
    "detail": 1.2,
    "woodgrain": 1.2,
    "precast": 2.4,
    "metal": 1.0,
    "wood": 0.9,
    "concrete": 1.6,
    "shutter": 2.4,
    "fabric": 0.6,
    "glass": 0.0,
    "paint": 1.0,
    "brick": 1.0,
    "planks": 1.2,
    "corrugated": 1.0,
    "strata": 4.0,
    "shingle": 1.0,
    "canvas": 1.5,
    "rock": 3.0,
    "rustplate": 2.0,
    "barrel": 1.0,
    "stucco": 2.0,
    "flagstone": 2.0,
    "rubber": 0.5,
    "leaf": 0.8,
}

ROLE = {}


def assign(role, *names):
    for n in names:
        ROLE[n] = role


assign("stucco", "white", "white_lt", "white_dk", "tan", "tan_dk", "char", "char_lt", "char_dk")
assign("concrete", "conc", "conc_lt", "conc_dk", "footing", "paver", "paver_lt", "paver_dk", "joint", "stone", "stone_dk", "mortar", "char_trim")
assign("brick", "brick", "brick_lt", "brick_dk", "brick_deep")
assign("barrel", "tile")
assign("detail", "tar", "tar_lt", "tar_dk", "black", "sign", "void")
assign("shingle", "shingle", "shingle_lt")
assign("metal", "steel_lt", "steel", "steel_dk")
assign("rustplate", "rust", "rust_dk")
assign("paint", "iron_lt", "iron", "iron_dk", "teal", "teal_lt", "teal_dk", "teal_deep", "orange", "gold", "mustard", "navy", "red", "red_dk", "off_white", "seat", "seat_dk", "cam_blue", "cam_blue_dk", "pole", "pole_dk", "lamp_teal", "pump", "pump_dk", "soda", "soda_dk", "phone", "phone_lt", "phone_dk", "drum", "drum_dk", "drum_band")
assign("shutter", "shutter", "shutter_lt")
assign("wood", "siding", "siding_lt", "siding_dk", "wood_trim")
assign("planks", "ranch_red", "ranch_red_dk")
assign("woodgrain", "wood", "wood_lt", "wood_dk", "plank", "timber")
assign("fabric", "awn_rust", "awn_red", "awn_blue", "awn_green")
assign("canvas", "canvas")
assign("leaf", "leaf", "leaf_lt", "leaf_dk", "josh", "josh_lt", "josh_dk", "dry")
assign("detail", "cactus", "cactus_lt", "cactus_dk")
assign("woodgrain", "bark", "bark_lt", "bark_dk")
assign("rubber", "rubber", "rubber_lt", "rubber_dk", "dust_rubber")
assign("strata", "rock", "rock_lt", "rock_dk", "rock_deep", "rock_band", "rock_sand", "rock_cap")
assign("glass", "glass", "glass_lt", "glass_sky")

SKIP = {"bloom", "lamp_glass", "lens_red", "lens_amber", "lens_green"}

MODEL = {
    "jersey": {"conc": "precast", "conc_lt": "precast", "conc_dk": "precast"},
    "line": {"off_white": "detail"},
    "start": {"off_white": "detail", "black": "detail"},
}

OFF = set()


def role_of(model, name):
    if model in OFF or name is None or name in SKIP:
        return None

    return MODEL.get(model, {}).get(name) or ROLE.get(name)
