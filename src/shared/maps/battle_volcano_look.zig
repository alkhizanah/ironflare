const api = @import("api.zig");

pub const paint = struct {
    pub const cinder = [3]f32{ 68, 66, 65 };
    pub const basalt = [3]f32{ 54, 53, 54 };
    pub const scoria = [3]f32{ 40, 40, 42 };
    pub const tuff = [3]f32{ 78, 75, 73 };
    pub const ash = [3]f32{ 80, 77, 75 };
    pub const rust = [3]f32{ 76, 60, 52 };
    pub const ochre = [3]f32{ 104, 84, 64 };
    pub const moss = [3]f32{ 84, 92, 50 };
    pub const lush = [3]f32{ 80, 98, 48 };
    pub const wood = [3]f32{ 40, 58, 26 };
    pub const soil = [3]f32{ 84, 68, 53 };
    pub const tea = [3]f32{ 82, 112, 44 };
    pub const furrow = [3]f32{ 54, 80, 28 };
    pub const bank = [3]f32{ 122, 114, 92 };
    pub const sand = [3]f32{ 50, 49, 52 };
    pub const drift = [3]f32{ 69, 67, 69 };
    pub const wet = [3]f32{ 17, 20, 27 };
    pub const strata = [_][3]f32{ .{ 66, 60, 57 }, .{ 98, 72, 58 }, .{ 58, 54, 53 }, .{ 98, 89, 80 }, .{ 70, 63, 59 }, .{ 88, 72, 62 } };
    pub const dusk = [_][3]f32{ .{ 52, 51, 53 }, .{ 66, 60, 58 }, .{ 47, 48, 51 }, .{ 70, 67, 66 }, .{ 56, 54, 55 }, .{ 62, 58, 57 } };
    pub const sulphur = [3]f32{ 172, 156, 96 };
    pub const lemon = [3]f32{ 200, 192, 142 };
    pub const sinter = [3]f32{ 212, 206, 193 };
    pub const rind = [3]f32{ 196, 116, 46 };
    pub const clay = [3]f32{ 158, 134, 112 };
    pub const track = [3]f32{ 74, 68, 62 };
    pub const asphalt = [3]f32{ 95, 93, 91 };
    pub const worn = [3]f32{ 110, 107, 105 };
    pub const paving = [3]f32{ 122, 121, 121 };
    pub const yard = [3]f32{ 90, 90, 88 };
    pub const line = [3]f32{ 198, 196, 188 };
    pub const ember = [3]f32{ 214, 84, 22 };
    pub const shoal = [3]f32{ 42, 114, 124 };
    pub const reef = [3]f32{ 30, 84, 118 };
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
    .sun_tint = .{ 1.07, 1.01, 0.95 },
    .grade_tint = .{ 1.02, 1.0, 0.97 },
    .grade_sat = 1.02,
    .fog = 0.00034,
    .fog_color = .{ 0.61, 0.76, 0.87 },
    .amb_sky = .{ 0.86, 0.98, 1.13 },
    .amb_ground = .{ 0.78, 0.76, 0.65 },
    .shade_tint = .{ 0.92, 0.97, 1.04 },
    .zenith = .{ 0.01, 0.22, 0.56 },
    .sun_light = .{ 1.02, 0.95, 0.86 },
    .sky_fill = .{ 0.59, 0.63, 0.67 },
    .ground_fill = .{ 0.60, 0.59, 0.55 },
    .haze = 0.36,
    .sun_disk = 0.82,
    .fog_start = 120,
    .cloud_horizon = 0.20,
    .sky = "harbour_noon",
    .sky_sun = 0.60,
    .sky_blend = 1.15,
};

pub const backdrop: api.Rgb = .{ 26, 92, 130 };
pub const scatter: api.Scatter = .{ .enabled = false, .flowers = 0.3, .litter = 0.4, .pebbles = 0.5 };
pub const kit: []const api.Info = &@import("battle_volcano_plants.zig").table;

const Wall = @import("battle_parts.zig").Wall;

pub const walls = [_]Wall{
    .{ .mat = .plaster, .color = .{ 201, 198, 187 } },
    .{ .mat = .plaster, .color = .{ 177, 178, 170 } },
    .{ .mat = .stucco, .color = .{ 88, 103, 112 } },
    .{ .mat = .plaster, .color = .{ 196, 177, 153 } },
    .{ .mat = .stone, .color = .{ 78, 78, 81 } },
    .{ .mat = .stucco, .color = .{ 112, 129, 131 } },
    .{ .mat = .plaster, .color = .{ 212, 207, 194 } },
};

pub const tiles = [_][3]f32{ .{ 58, 66, 78 }, .{ 88, 81, 75 }, .{ 53, 60, 70 }, .{ 77, 85, 90 } };
pub const shutters = [_][3]f32{ .{ 41, 64, 88 }, .{ 72, 99, 108 }, .{ 83, 80, 70 }, .{ 42, 77, 74 } };
pub const floors = [_][3]f32{ .{ 150, 124, 96 }, .{ 138, 136, 132 }, .{ 122, 96, 72 } };
pub const cloth = [_][3]f32{ .{ 158, 152, 140 }, .{ 84, 102, 118 }, .{ 150, 96, 62 } };
pub const plinth = [3]f32{ 68, 66, 67 };
pub const trim = [3]f32{ 193, 189, 179 };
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
// Matched across near and distant quay sections so the stone stays the same
// shade as the town switches LOD. Adjacent pours weather in broad patches.
pub fn quay(x: f32, z: f32) [3]f32 {
    const salt = api.terrain.fbm(x * 0.037, z * 0.037);

    return api.mix3(.{ 58, 62, 66 }, .{ 120, 114, 102 }, api.terrain.smooth(0.21, 0.73, salt));
}

pub fn pour(x: f32, z: f32) [3]f32 {
    return api.mix3(.{ 98, 95, 89 }, .{ 128, 124, 114 }, api.terrain.smooth(0.21, 0.73, api.terrain.fbm(x * 0.05, z * 0.05)));
}

pub const pier = [3]f32{ 118, 96, 72 };
pub const shed = [3]f32{ 82, 104, 101 };
pub const depot = [3]f32{ 178, 174, 161 };
pub const tin = [3]f32{ 113, 117, 116 };
pub const rust = [3]f32{ 126, 134, 126 };
pub const hangar = [3]f32{ 126, 138, 142 };
pub const hangar_roof = [3]f32{ 90, 102, 110 };
pub const girder = [3]f32{ 90, 94, 96 };
pub const crane = [3]f32{ 214, 106, 42 };
pub const block = [3]f32{ 162, 154, 128 };
pub const lane = [3]f32{ 206, 156, 40 };
pub const rubber = [3]f32{ 24, 24, 26 };
pub const rope = [3]f32{ 152, 136, 106 };
pub const zinc = [3]f32{ 206, 211, 213 };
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
