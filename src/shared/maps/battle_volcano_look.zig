const api = @import("api.zig");

pub const paint = struct {
    pub const cinder = [3]f32{ 80, 74, 71 };
    pub const basalt = [3]f32{ 54, 54, 59 };
    pub const ash = [3]f32{ 104, 98, 92 };
    pub const rust = [3]f32{ 74, 54, 48 };
    pub const ochre = [3]f32{ 126, 98, 70 };
    pub const moss = [3]f32{ 90, 100, 44 };
    pub const lush = [3]f32{ 66, 88, 38 };
    pub const wood = [3]f32{ 40, 58, 26 };
    pub const soil = [3]f32{ 82, 62, 48 };
    pub const tea = [3]f32{ 82, 112, 44 };
    pub const furrow = [3]f32{ 54, 80, 28 };
    pub const bank = [3]f32{ 122, 114, 92 };
    pub const sand = [3]f32{ 37, 37, 41 };
    pub const drift = [3]f32{ 58, 57, 60 };
    pub const wet = [3]f32{ 17, 20, 27 };
    pub const strata = [_][3]f32{ .{ 58, 56, 59 }, .{ 84, 68, 61 }, .{ 51, 52, 58 }, .{ 92, 87, 83 }, .{ 64, 60, 60 }, .{ 79, 69, 64 } };
    pub const sulphur = [3]f32{ 206, 178, 58 };
    pub const lemon = [3]f32{ 222, 208, 120 };
    pub const sinter = [3]f32{ 212, 206, 193 };
    pub const rind = [3]f32{ 196, 116, 46 };
    pub const clay = [3]f32{ 158, 134, 112 };
    pub const track = [3]f32{ 84, 73, 66 };
    pub const asphalt = [3]f32{ 104, 103, 101 };
    pub const worn = [3]f32{ 122, 120, 116 };
    pub const paving = [3]f32{ 122, 121, 121 };
    pub const yard = [3]f32{ 98, 99, 102 };
    pub const line = [3]f32{ 198, 196, 188 };
    pub const ember = [3]f32{ 214, 84, 22 };
    pub const shoal = [3]f32{ 14, 96, 100 };
    pub const reef = [3]f32{ 10, 70, 86 };
    pub const deep = [3]f32{ 4, 44, 80 };
    pub const lagoon = [3]f32{ 26, 158, 156 };
    pub const basin = [3]f32{ 6, 96, 124 };
    pub const eye = [3]f32{ 10, 92, 158 };
    pub const halo = [3]f32{ 52, 178, 168 };
    pub const algae = [3]f32{ 208, 160, 46 };
    pub const rusty = [3]f32{ 120, 92, 50 };
};

pub const palette: api.Palette = .{
    .sun_dir = .{ -0.560, 0.640, 0.526 },
    .sun_elevation = 0.69,
    .sun_tint = .{ 1.10, 1.02, 0.92 },
    .grade_tint = .{ 1, 1, 1 },
    .grade_sat = 1.08,
    .fog = 0.00042,
    .fog_color = .{ 0.61, 0.76, 0.87 },
    .amb_sky = .{ 0.86, 0.98, 1.13 },
    .amb_ground = .{ 0.78, 0.76, 0.65 },
    .shade_tint = .{ 0.92, 0.97, 1.04 },
    .zenith = .{ 0.12, 0.33, 0.58 },
    .sun_light = .{ 1.07, 0.95, 0.79 },
    .sky_fill = .{ 0.54, 0.63, 0.74 },
    .ground_fill = .{ 0.60, 0.59, 0.55 },
    .haze = 0.36,
    .sun_disk = 0.82,
    .fog_start = 120,
    .cloud_horizon = 0.20,
    .sky = "harbour_noon",
    .sky_sun = 0.60,
    .sky_blend = 0.61,
};

pub const backdrop: api.Rgb = .{ 26, 92, 130 };
pub const scatter: api.Scatter = .{ .enabled = false, .flowers = 0.3, .litter = 0.4, .pebbles = 0.5 };
pub const kit: []const api.Info = &@import("battle_volcano_plants.zig").table;

const Wall = @import("battle_parts.zig").Wall;

pub const walls = [_]Wall{
    .{ .mat = .plaster, .color = .{ 214, 212, 204 } },
    .{ .mat = .plaster, .color = .{ 206, 206, 202 } },
    .{ .mat = .stucco, .color = .{ 82, 98, 116 } },
    .{ .mat = .plaster, .color = .{ 218, 214, 202 } },
    .{ .mat = .stone, .color = .{ 84, 84, 90 } },
    .{ .mat = .stucco, .color = .{ 100, 116, 130 } },
    .{ .mat = .plaster, .color = .{ 210, 208, 198 } },
};

pub const tiles = [_][3]f32{ .{ 62, 74, 90 }, .{ 72, 82, 96 }, .{ 54, 64, 80 }, .{ 78, 84, 92 } };
pub const shutters = [_][3]f32{ .{ 46, 74, 104 }, .{ 58, 88, 112 }, .{ 64, 70, 78 }, .{ 40, 64, 88 } };
pub const floors = [_][3]f32{ .{ 150, 124, 96 }, .{ 138, 136, 132 }, .{ 122, 96, 72 } };
pub const cloth = [_][3]f32{ .{ 158, 152, 140 }, .{ 84, 102, 118 }, .{ 150, 96, 62 } };
pub const plinth = [3]f32{ 80, 78, 80 };
pub const trim = [3]f32{ 198, 196, 188 };
pub const timber = [3]f32{ 98, 74, 52 };
pub const iron = [3]f32{ 56, 58, 62 };
pub const unit = [3]f32{ 178, 180, 178 };
pub const screed = [3]f32{ 176, 174, 166 };
pub const hollow = [3]f32{ 58, 60, 66 };
pub const crate = [3]f32{ 142, 112, 78 };
pub const pole = [3]f32{ 84, 70, 56 };
pub const slab = [3]f32{ 138, 137, 133 };
pub const footing = [3]f32{ 104, 103, 101 };
pub const panel = [3]f32{ 150, 148, 142 };
pub const quay = [3]f32{ 92, 91, 92 };
pub const pier = [3]f32{ 118, 96, 72 };
pub const shed = [3]f32{ 96, 118, 116 };
pub const depot = [3]f32{ 200, 196, 184 };
pub const tin = [3]f32{ 122, 130, 134 };
pub const rust = [3]f32{ 128, 82, 62 };
pub const hangar = [3]f32{ 126, 138, 142 };
pub const hangar_roof = [3]f32{ 90, 102, 110 };
pub const girder = [3]f32{ 90, 94, 96 };
pub const crane = [3]f32{ 124, 90, 70 };
pub const hazard = [3]f32{ 204, 160, 50 };
pub const sack = [3]f32{ 140, 128, 106 };
pub const tent = [3]f32{ 150, 140, 104 };
pub const boxes = [_][3]f32{ .{ 60, 96, 122 }, .{ 176, 100, 44 }, .{ 128, 132, 132 }, .{ 138, 66, 50 }, .{ 176, 172, 158 } };
pub const gloom = [3]f32{ 36, 37, 40 };
pub const basalt = [_][3]f32{ .{ 50, 52, 59 }, .{ 44, 46, 52 }, .{ 57, 56, 60 }, .{ 48, 47, 51 } };
pub const cedar = [3]f32{ 122, 86, 58 };
pub const bleached = [3]f32{ 158, 150, 136 };
pub const pipe = [3]f32{ 176, 178, 176 };
pub const dome = [3]f32{ 208, 210, 206 };
