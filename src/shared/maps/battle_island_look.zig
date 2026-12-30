const api = @import("api.zig");

pub const Blob = struct { x: f32, z: f32, r: f32 };

pub const lands = [_]Blob{
    .{ .x = 20, .z = -90, .r = 720 },
    .{ .x = -600, .z = -520, .r = 340 },
    .{ .x = 560, .z = -470, .r = 340 },
    .{ .x = -560, .z = 480, .r = 430 },
    .{ .x = 270, .z = 520, .r = 390 },
    .{ .x = 620, .z = 100, .r = 320 },
    .{ .x = 660, .z = 560, .r = 270 },
};

pub const bays = [_]Blob{
    .{ .x = 1050, .z = 190, .r = 180 },
    .{ .x = -1130, .z = -60, .r = 330 },
    .{ .x = -10, .z = 1090, .r = 250 },
    .{ .x = 230, .z = -1030, .r = 230 },
    .{ .x = 1050, .z = -230, .r = 200 },
    .{ .x = 480, .z = 950, .r = 90 },
    .{ .x = -900, .z = -330, .r = 80 },
};

pub const inlet = [_][4]f32{
    .{ 120, 900, 74, -9 },
    .{ 86, 740, 50, -7 },
    .{ 104, 610, 38, -5.5 },
    .{ 52, 500, 30, -4 },
    .{ 30, 430, 18, -1.6 },
};

pub const Peak = struct { x: f32, z: f32, r: f32, h: f32 };

pub const peaks = [_]Peak{
    .{ .x = 40, .z = -360, .r = 430, .h = 178 },
    .{ .x = -230, .z = -250, .r = 300, .h = 92 },
    .{ .x = 330, .z = -500, .r = 290, .h = 84 },
    .{ .x = 420, .z = 640, .r = 220, .h = 46 },
    .{ .x = -720, .z = 330, .r = 200, .h = 34 },
    .{ .x = -420, .z = 200, .r = 190, .h = 58 },
    .{ .x = -130, .z = 10, .r = 150, .h = 44 },
    .{ .x = 250, .z = -40, .r = 210, .h = 62 },
    .{ .x = 330, .z = 230, .r = 150, .h = 36 },
    .{ .x = -430, .z = -330, .r = 230, .h = 74 },
    .{ .x = 480, .z = -330, .r = 190, .h = 52 },
};

pub const Paint = struct {
    lush: [3]f32,
    dry: [3]f32,
    wood: [3]f32,
    sand: [3]f32,
    wet: [3]f32,
    wet_rock: [3]f32,
    wrack: [3]f32,
    bed: [3]f32,
    deep: [3]f32,
    rock: [3]f32,
    soil: [3]f32,
    scrub: [3]f32,
    yard: [3]f32,
    straw: [3]f32,
    dust: [3]f32,
    chalk: [3]f32,
    track: [3]f32,
    asphalt: [3]f32,
    worn: [3]f32,
    setts: [3]f32,
    mown: [3]f32,
    line: [3]f32,
};

pub const paint = Paint{
    .lush = .{ 78, 94, 47 },
    .dry = .{ 92, 105, 55 },
    .wood = .{ 63, 79, 32 },
    .sand = .{ 207, 193, 173 },
    .wet = .{ 145, 128, 98 },
    .wet_rock = .{ 86, 85, 78 },
    .wrack = .{ 96, 86, 57 },
    .bed = .{ 168, 166, 132 },
    .deep = .{ 62, 84, 84 },
    .rock = .{ 126, 119, 106 },
    .soil = .{ 98, 80, 56 },
    .scrub = .{ 74, 90, 38 },
    .yard = .{ 111, 109, 104 },
    .asphalt = .{ 102, 99, 94 },
    .worn = .{ 117, 113, 106 },
    .setts = .{ 129, 132, 138 },
    .mown = .{ 94, 107, 59 },
    .line = .{ 196, 194, 186 },
    .straw = .{ 100, 114, 51 },
    .dust = .{ 190, 176, 150 },
    .chalk = .{ 158, 144, 122 },
    .track = .{ 142, 122, 97 },
};

pub const Crop = enum { stubble, green, grove };
pub const Plot = struct { x: f32, z: f32, hx: f32, hz: f32, color: [3]f32, crop: Crop };

pub const plots = [_]Plot{
    .{ .x = 130, .z = 420, .hx = 44, .hz = 60, .color = .{ 122, 127, 62 }, .crop = .stubble },
    .{ .x = 130, .z = 556, .hx = 44, .hz = 58, .color = .{ 96, 112, 48 }, .crop = .green },
    .{ .x = 380, .z = 440, .hx = 48, .hz = 44, .color = .{ 104, 86, 60 }, .crop = .grove },
    .{ .x = 380, .z = 556, .hx = 48, .hz = 52, .color = .{ 88, 104, 42 }, .crop = .green },
    .{ .x = 250, .z = 372, .hx = 60, .hz = 44, .color = .{ 104, 112, 52 }, .crop = .grove },
    .{ .x = -560, .z = 748, .hx = 64, .hz = 42, .color = .{ 126, 130, 66 }, .crop = .stubble },
    .{ .x = -418, .z = 742, .hx = 54, .hz = 46, .color = .{ 104, 118, 52 }, .crop = .grove },
    .{ .x = -676, .z = 716, .hx = 40, .hz = 44, .color = .{ 108, 90, 62 }, .crop = .grove },
    .{ .x = 706, .z = -92, .hx = 34, .hz = 40, .color = .{ 122, 126, 64 }, .crop = .stubble },
    .{ .x = 694, .z = -196, .hx = 32, .hz = 46, .color = .{ 104, 88, 60 }, .crop = .grove },
    .{ .x = -668, .z = -66, .hx = 34, .hz = 48, .color = .{ 108, 120, 54 }, .crop = .grove },
};

pub const palette: api.Palette = .{
    .sun_dir = .{ -0.528, 0.689, -0.497 },
    .sun_elevation = 0.66,
    .sun_tint = .{ 1.06, 1.02, 0.96 },
    .grade_tint = .{ 1, 1, 1 },
    .grade_sat = 1.0,
    .fog = 0.00054,
    .fog_color = .{ 0.66, 0.77, 0.85 },
    .amb_sky = .{ 0.86, 0.98, 1.13 },
    .amb_ground = .{ 0.78, 0.76, 0.65 },
    .shade_tint = .{ 0.92, 0.97, 1.04 },
    .zenith = .{ 0.12, 0.33, 0.58 },
    .sun_light = .{ 1.02, 0.95, 0.86 },
    .sky_fill = .{ 0.50, 0.62, 0.78 },
    .ground_fill = .{ 0.60, 0.59, 0.55 },
    .haze = 0.36,
    .sun_disk = 0.82,
    .fog_start = 120,
    .cloud_horizon = 0.20,
    .sky = "isle_noon",
    .sky_sun = 0.60,
    .sky_blend = 0.61,
};

pub const backdrop: api.Rgb = .{ 34, 112, 150 };
pub const scatter: api.Scatter = .{ .enabled = false, .flowers = 0.55, .litter = 0.4, .pebbles = 0.5 };
pub const kit: []const api.Info = &@import("battle_island_plants.zig").table;

const Wall = @import("battle_parts.zig").Wall;

pub const walls = [_]Wall{
    .{ .mat = .stone, .color = .{ 158, 151, 135 } },
    .{ .mat = .plaster, .color = .{ 193, 187, 172 } },
    .{ .mat = .stucco, .color = .{ 185, 155, 113 } },
    .{ .mat = .plaster, .color = .{ 209, 207, 198 } },
    .{ .mat = .stone, .color = .{ 141, 137, 124 } },
    .{ .mat = .stucco, .color = .{ 178, 132, 111 } },
    .{ .mat = .plaster, .color = .{ 145, 161, 158 } },
    .{ .mat = .plaster, .color = .{ 181, 164, 148 } },
};

pub const tiles = [_][3]f32{ .{ 149, 89, 62 }, .{ 123, 83, 67 }, .{ 166, 112, 84 }, .{ 113, 78, 65 }, .{ 143, 107, 88 } };
pub const slabs = [3]f32{ 142, 132, 113 };
pub const flags = [3]f32{ 150, 142, 126 };
pub const shutters = [_][3]f32{ .{ 65, 100, 88 }, .{ 96, 77, 60 }, .{ 62, 91, 112 }, .{ 123, 91, 67 } };
pub const floors = [_][3]f32{ .{ 168, 138, 106 }, .{ 150, 142, 128 }, .{ 138, 104, 74 } };
pub const cloth = [_][3]f32{ .{ 150, 140, 122 }, .{ 112, 118, 112 }, .{ 142, 112, 90 } };
pub const plinth = [3]f32{ 125, 120, 109 };
pub const trim = [3]f32{ 196, 190, 175 };
pub const timber = [3]f32{ 101, 76, 56 };
pub const iron = [3]f32{ 49, 53, 56 };
pub const unit = [3]f32{ 186, 184, 176 };
pub const screed = [3]f32{ 162, 153, 137 };
pub const hollow = [3]f32{ 74, 64, 54 };
pub const pane = [3]f32{ 58, 66, 70 };
pub const stalls = [_][3]f32{ .{ 206, 186, 146 }, .{ 85, 128, 123 }, .{ 162, 96, 79 } };
pub const wares = [_][3]f32{ .{ 176, 116, 58 }, .{ 128, 134, 76 }, .{ 160, 76, 60 } };
pub const earth = [3]f32{ 104, 84, 62 };
pub const crate = [3]f32{ 146, 114, 78 };
pub const pole = [3]f32{ 92, 76, 60 };
pub const slab = [3]f32{ 146, 143, 135 };
pub const patch = [3]f32{ 112, 110, 105 };
pub const footing = [3]f32{ 122, 119, 111 };
pub const panel = [3]f32{ 158, 154, 144 };
pub const quay = [3]f32{ 134, 127, 114 };
pub const pier = [3]f32{ 128, 104, 78 };
pub const shed = [3]f32{ 126, 138, 142 };
pub const depot = [3]f32{ 182, 171, 150 };
pub const tin = [3]f32{ 138, 142, 142 };
pub const rust = [3]f32{ 132, 104, 86 };
pub const hangar = [3]f32{ 134, 140, 143 };
pub const hangar_roof = [3]f32{ 112, 120, 124 };
pub const girder = [3]f32{ 96, 98, 96 };
pub const crane = [3]f32{ 160, 72, 54 };
pub const hazard = [3]f32{ 186, 150, 62 };
pub const sack = [3]f32{ 164, 146, 112 };
pub const tent = [3]f32{ 146, 140, 108 };
pub const boxes = [_][3]f32{ .{ 74, 104, 128 }, .{ 134, 138, 136 }, .{ 142, 84, 64 }, .{ 88, 106, 86 }, .{ 168, 158, 134 } };
pub const gloom = [3]f32{ 40, 40, 40 };
