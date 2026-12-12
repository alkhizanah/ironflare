COLORS = {
    "white": "#d9d4c8", "white_lt": "#e5e0d4", "white_dk": "#bab3a6",
    "teal": "#67a5a6", "teal_lt": "#7fb8b6", "teal_dk": "#44797a", "teal_deep": "#325b5e",
    "rust": "#a4633f", "rust_dk": "#7c4a31", "orange": "#cf7a36", "gold": "#cba96a", "mustard": "#c4a66c",
    "sign": "#262124", "steel_lt": "#bdbfbc", "steel": "#9a9c9c", "steel_dk": "#6f6e6b",
    "iron_lt": "#5c5f63", "iron": "#45474c", "iron_dk": "#303136", "black": "#222226",
    "glass": "#222a33", "glass_lt": "#35434f", "glass_sky": "#4d6674", "void": "#2a292e", "navy": "#33424f",
    "brick": "#80452f", "brick_lt": "#935339", "brick_dk": "#5c2f22", "brick_deep": "#5e3527",
    "stone": "#cdbaa6", "stone_dk": "#a8968a", "tile": "#8b4a32", "mortar": "#b49a86",
    "tar": "#332e2b", "tar_lt": "#423b36", "tar_dk": "#26221f",
    "char": "#857a6e", "char_lt": "#9a8f82", "char_dk": "#685f55", "char_trim": "#9b9084",
    "shutter": "#4b484c", "shutter_lt": "#5d5a5d",
    "siding": "#776d57", "siding_lt": "#877c63", "siding_dk": "#5f5745",
    "shingle": "#3a2c20", "shingle_lt": "#4c3a27", "wood_trim": "#a98355", "ranch_red": "#8c3b2e", "ranch_red_dk": "#6b2b22",
    "wood": "#6b5343", "wood_lt": "#8d705b", "wood_dk": "#463730", "plank": "#9a7b62", "timber": "#57493a",
    "tan": "#c3a47c", "tan_dk": "#a2865f", "awn_rust": "#9b543c", "canvas": "#dcd6cb",
    "awn_red": "#ad3a32", "awn_blue": "#585d90", "awn_green": "#5f8a3e",
    "red": "#bf3a2c", "red_dk": "#8a2a21", "off_white": "#e8e2d6",
    "seat": "#1e599b", "seat_dk": "#163f70", "cam_blue": "#174679", "cam_blue_dk": "#10335a",
    "rubber": "#35343a", "rubber_lt": "#46454c", "rubber_dk": "#222126", "dust_rubber": "#8f7d6a",
    "conc": "#bfbaaf", "conc_lt": "#cdc8bd", "conc_dk": "#99948b", "footing": "#9d948a",
    "paver": "#cbb997", "paver_lt": "#cfbd9a", "paver_dk": "#c4b08e", "joint": "#8e8070",
    "rock": "#a96b42", "rock_lt": "#bd7e4c", "rock_dk": "#895536", "rock_deep": "#6e432b", "rock_band": "#bf9c74", "rock_sand": "#bc8a55", "rock_cap": "#9a5c39",
    "cactus": "#66755a", "cactus_lt": "#7b8a6c", "cactus_dk": "#4f5c45",
    "leaf": "#5f7a3e", "leaf_lt": "#7b9450", "leaf_dk": "#46602f", "josh": "#6c7f4c", "josh_lt": "#889a5c", "josh_dk": "#526340", "dry": "#9a8a68",
    "bark": "#7d6452", "bark_lt": "#927863", "bark_dk": "#5b4a3f", "bloom": "#d09a5c",
    "pole": "#d6c8ac", "pole_dk": "#a99b82", "lamp_teal": "#55a9a3", "lamp_glass": "#e4dfd2",
    "pump": "#954b36", "pump_dk": "#6f3627", "soda": "#9c4e37", "soda_dk": "#6d3526",
    "phone": "#a6382f", "phone_lt": "#b9463a", "phone_dk": "#662019",
    "drum": "#486d89", "drum_dk": "#355166", "drum_band": "#b86a2a",
    "lens_red": "#9c2f28", "lens_amber": "#b57a24", "lens_green": "#2d6e54",
}

DUST = (0.70, 0.61, 0.50)
WEATHER = {
    "brick": 0.5, "brick_lt": 0.48, "brick_dk": 0.5, "brick_deep": 0.48, "tile": 0.5, "rust": 0.52, "rust_dk": 0.5,
    "rock": 0.58, "rock_lt": 0.56, "rock_dk": 0.58, "rock_deep": 0.56, "rock_sand": 0.52, "rock_cap": 0.58, "rock_band": 0.42,
    "wood_trim": 0.42, "shingle": 0.38, "shingle_lt": 0.4, "ranch_red": 0.56, "ranch_red_dk": 0.56, "wood": 0.32, "wood_lt": 0.3, "plank": 0.32,
    "pump": 0.55, "pump_dk": 0.55, "soda": 0.56, "soda_dk": 0.56, "awn_rust": 0.52, "tan": 0.32, "tan_dk": 0.36,
}
PAINT = {
    "red": 0.68, "red_dk": 0.68, "seat": 0.52, "seat_dk": 0.54, "cam_blue": 0.62, "cam_blue_dk": 0.62, "orange": 0.64, "drum_band": 0.64,
    "phone": 0.64, "phone_lt": 0.62, "phone_dk": 0.66, "awn_red": 0.64, "awn_green": 0.48, "lens_amber": 0.72, "lens_red": 0.7,
}


def _settle():
    import colorsys

    for name, cap in list(WEATHER.items()) + list(PAINT.items()):
        h = COLORS[name].lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        amount = 0.08 if name in WEATHER else 0.03
        r, g, b = (v + (d - v) * amount for v, d in zip((r, g, b), DUST))
        hue, sat, val = colorsys.rgb_to_hsv(r, g, b)
        _, _, val0 = colorsys.rgb_to_hsv(*(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)))
        r, g, b = colorsys.hsv_to_rgb(hue, min(sat, cap), val0)
        COLORS[name] = "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in (r, g, b))


_settle()
