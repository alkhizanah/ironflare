const std = @import("std");
const rl = @import("raylib");
const mips = @import("mips.zig");
const rlgl = @import("rlgl");
const rm = @import("raymath");
const shared = @import("shared");
const occlude = @import("occlude.zig");
const programcache = @import("programcache.zig");
const essl = @import("essl.zig");
const surfaceaudit = @import("surfaceaudit.zig");
const assets = @import("assets.zig");
const groundbake = @import("groundbake.zig");
const materials = @import("materials.zig");
const matlib = @import("matlib.zig");
const surfaces = @import("surfaces.zig");
const etc = @import("etc.zig");
const settings = @import("settings.zig");
const carstudio = @import("carstudio.zig");
const kick = @import("kick.zig");
const terrainlib = @import("terrainlib.zig");
const frontier = @import("frontier_circuit.zig");
const skies = @import("skies.zig");
const skysh = @import("skysh.zig");
const daysh = @import("daysh.zig");
const lightbake = @import("lightbake.zig");
const bigground = @import("bigground.zig");
const strain = @import("strain.zig");
const vram = @import("vram.zig");
const lava = @import("lava.zig");
const lavacrust = @import("lavacrust.zig");
const snowbake = @import("snowbake.zig");
const battlesea = @import("battlesea.zig");
const deepwater = @import("deepwater.zig");
const neoncity = @import("neoncity.zig");

const Vec3 = shared.math.Vec3;

pub const near_plane: f32 = 0.08;
pub var sharpen_amount: f32 = 0;
pub var vm_near: f32 = 0.02;
pub var vm_hip: f32 = 0;
pub const vm_hip_fovy_default: f32 = 54;
pub var vm_hip_fovy: f32 = vm_hip_fovy_default;
pub var vm_place: usize = 1;

const vm_places = [_][3]f64{
    .{ 1, 0, 0 },
    .{ 1, 0.1, -0.05 },
    .{ 0.9, 0.16, -0.08 },
    .{ 0.82, 0.24, -0.14 },
};

const VmFrustum = struct { tan_half: f64, size: f64, sx: f64, sy: f64 };

fn vmFrustum(aspect: f64) VmFrustum {
    const base = std.math.degreesToRadians(54.0 + (@as(f64, vm_hip_fovy) - 54.0) * std.math.clamp(vm_hip, 0, 1));
    const hfov = 2 * std.math.atan(@tan(base / 2) * (16.0 / 9.0));
    const fovy = if (aspect < 16.0 / 9.0) 2 * std.math.atan(@tan(hfov / 2) / aspect) else base;
    const wide = std.math.clamp((aspect - 16.0 / 9.0) / (20.0 / 9.0 - 16.0 / 9.0), 0, 1);
    const hip: f64 = wide * std.math.clamp(vm_hip, 0, 1);
    const place = vm_places[@min(vm_place, vm_places.len - 1)];

    return .{ .tan_half = @tan(fovy / 2), .size = 1 + (place[0] - 1) * hip, .sx = place[1] * hip, .sy = place[2] * hip };
}

fn screenAspect() f64 {
    const w: f64 = @floatFromInt(@max(1, rl.GetRenderWidth()));
    const h: f64 = @floatFromInt(@max(1, rl.GetRenderHeight()));

    return w / h;
}

pub fn vmLens() kick.Lens {
    const aspect = screenAspect();
    const f = vmFrustum(aspect);

    return .{ .kx = @floatCast(f.size / (f.tan_half * aspect)), .ky = @floatCast(f.size / f.tan_half), .sx = @floatCast(f.sx), .sy = @floatCast(f.sy) };
}

pub fn sceneLens(fovy_deg: f32) kick.Lens {
    const aspect: f32 = @floatCast(screenAspect());
    const t = @tan(fovy_deg * std.math.pi / 360);

    return .{ .kx = 1 / (t * aspect), .ky = 1 / t };
}

pub const far_plane: f32 = 800;

const shadow_slot: c_int = 13;
pub const dyn_slot: c_int = 12;
const default_dyn_res: c_int = if (assets.mobile) 1024 else 4096;
var dyn_res: c_int = default_dyn_res;
const car_res: c_int = if (assets.mobile) 512 else 1024;
const car_atlas_width: c_int = if (assets.mobile) 0 else car_res;
var atlas_w: c_int = default_dyn_res + car_atlas_width;
pub const car_span: f32 = 7;
var car_focus: Vec3 = .{};
var car_axes: [2]Vec3 = .{ .{ .x = 1 }, .{ .z = 1 } };
pub const dyn_span: f32 = if (assets.mobile) 32 else 80;
const caster_radius: f32 = 3.8;
pub var dyn_focus: Vec3 = .{};
var dyn_axes: [2]Vec3 = .{ .{ .x = 1 }, .{ .z = 1 } };

pub var fx_off: u32 = 0;

pub var light_look = [4]f32{ 0.2, 0.95, 1.0, 1.12 };
pub var tone_look = [2]f32{ 0.9, 0.7 };
pub var pbr_view: c_int = 0;
pub var pbr_sun: f32 = 1;
pub var pbr_env: f32 = 1;
pub var pbr_amb: f32 = 1;
pub var pbr_exposure: f32 = 1;
pub var ground_albedo: f32 = 1;
pub var bounce_lobe: f32 = 0.5;
pub var ao_radius: f32 = 0.6;
pub var ao_gain: f32 = 2.2;
pub var fog_k: f32 = 1;
pub var shadow_soft: f32 = 0.6;
pub var bloom_k: f32 = 1;
pub var road_gloss_k: f32 = 1;
pub var tone_desat: f32 = 0.06;
pub var rough_env: f32 = 0;
pub var vehicle_fill: f32 = 1.4;
pub var env_desat: f32 = 0.6;
pub var sky_desat: f32 = 0.22;
pub var depth_motion = false;
pub var speed_blur: f32 = 0;
pub var headlamps: [6][4]f32 = @splat(@splat(0));

fn lampColumns() [6][4]f32 {
    var out: [6][4]f32 = @splat(@splat(0));

    for (0..3) |k| {
        const lamp = headlamps[k * 2];
        const axis = headlamps[k * 2 + 1];

        out[k][3] = lamp[3];
        out[k + 3][3] = @max(axis[3], 0.1);
        out[0][k] = lamp[0] * axis[0] + lamp[2] * axis[2];
        out[1][k] = lamp[1];
        out[2][k] = lamp[0] * axis[2] - lamp[2] * axis[0];
        out[3][k] = axis[0];
        out[4][k] = axis[2];
        out[5][k] = axis[1];
    }

    return out;
}

pub var road_run: [2]f32 = .{ 0, 0 };
pub var road_anchor: [4]f32 = @splat(0);
pub var amb_shape = [4]f32{ 1.0, 0.1, 0.9, 0.5 };
const world_exposure: f32 = 0.95;
const world_amb: f32 = 1.14;
const world_ground: f32 = 1.3;
const sun_gain: f32 = 2.8;
const key_ref: f32 = 1.2;
var world_look = false;

const Environment = shared.environment;

const Exposure = struct { gain: f32 = 1, sun: f32 = 1 };

fn shotFor(map: shared.terrain.Map, id: Environment.Id) Exposure {
    if (assets.mobile) return .{};
    if (id != .midday) return .{ .gain = if (id.definition().night > 0) 1.05 else 1.2 };

    return switch (map) {
        .islands => .{ .sun = 1.1 },
        .japan => .{ .gain = 0.95, .sun = 1.1 },
        .battle_island => .{ .gain = 0.95, .sun = 1.05 },
        .alpine => .{ .gain = 1.12, .sun = 1.1 },
        .construction => .{ .gain = 1.05, .sun = 0.95 },
        .forest => .{ .gain = 1.21, .sun = 0.83 },
        .desert => .{ .gain = 1.42, .sun = 0.82 },
        .battle_volcano => .{ .gain = 1.3, .sun = 0.95 },
        .forest_race => .{ .gain = 1.25, .sun = 0.95 },
        .desert_race => .{ .gain = 1.3, .sun = 0.9 },
        else => .{ .gain = 1.2 },
    };
}

fn mapGain(map: shared.terrain.Map) f32 {
    return switch (shared.maps.battle.kin(map)) {
        .desert => 1.32,
        .desert_race => 1.5,
        .alpine => 1.2,
        .forest, .construction, .japan => 1.14,
        .forest_race => 1.07,
        .neon_race => 1.55,
        else => 1,
    };
}

fn weatherGain(map: shared.terrain.Map, id: Environment.Id) f32 {
    if (map == .desert) return switch (id) {
        .midday => 0.82,
        .overcast => 1.08,
        .dawn => 1,
        .golden_hour => 1.14,
        .rainy => 1.13,
        .moonlight => 0.62,
        .aurora => 1.12,
        .galaxy => 1.06,
    };
    if (map == .forest) return switch (id) {
        .midday => 1.55,
        .overcast => 2.15,
        .dawn => 1.82,
        .golden_hour => 2.65,
        .rainy => 2.45,
        .moonlight => 1.26,
        .aurora => 1.85,
        .galaxy => 2.06,
    };
    if (map == .battle_volcano and id == .golden_hour) return 0.95;
    if (map == .japan and id == .moonlight) return 0.95;
    if (map == .japan and id == .galaxy) return 1.54;
    if (map == .alpine and id == .aurora) return 0.88;
    if (map == .alpine and id == .moonlight) return 0.78;
    if (id == .aurora and shared.maps.battle.get(map) != null) return if (map == .battle_volcano) 1.25 else 0.78;

    return switch (shared.maps.battle.kin(map)) {
        .alpine => switch (id) {
            .midday => 1,
            .dawn => 1.07,
            .golden_hour => 1.25,
            .overcast => 1.15,
            .rainy => 0.8,
            .moonlight => 1.0,
            .aurora => 0.7,
            .galaxy => if (map == .alpine) 0.98 else 1.3,
        },
        .desert_race => switch (id) {
            .midday => 1,
            .dawn => 1,
            .golden_hour => 1.25,
            .overcast => 1.35,
            .rainy => 1.22,
            .moonlight => 0.68,
            .aurora => 1,
            .galaxy => 1.35,
        },
        .islands => switch (id) {
            .midday => 1,
            .dawn => 1.3,
            .golden_hour => 1.4,
            .overcast => 1.3,
            .rainy => 1.2,
            .moonlight => if (map == .battle_volcano) 0.95 else if (map == .islands) 0.42 else 0.63,
            .aurora => if (map == .islands) 0.62 else 0.82,
            .galaxy => 1.1,
        },
        else => switch (id) {
            .midday => switch (map) {
                .construction => 1.2,
                else => 1,
            },
            .dawn => 1.35,
            .golden_hour => switch (map) {
                .construction => 1.55,
                .japan => 1.85,
                .forest_race => 1.55,
                else => 2.1,
            },
            .overcast => if (map == .forest_race) 2.5 else 1.45,
            .rainy => if (map == .battle_volcano) 3.5 else 2.45,
            .moonlight => 1.14,
            .aurora => 1.35,
            .galaxy => 1.8,
        },
    };
}

fn weatherContrast(map: shared.terrain.Map, id: Environment.Id) [2]f32 {
    if (map == .alpine) return .{ 1, 1 };
    if (id == .midday) return switch (map) {
        .desert => .{ 1.17, 0.74 },
        .construction => .{ 1.23, 0.72 },
        .forest => .{ 1.32, 0.75 },
        .japan => .{ 1.13, 0.84 },
        .battle_island, .battle_volcano => .{ 1.4, 0.82 },
        .forest_race => .{ 1.18, 0.87 },
        .desert_race => .{ 1.16, 0.83 },
        else => .{ 1, 1 },
    };
    if (id == .golden_hour and map == .desert_race) return .{ 0.96, 0.72 };

    return switch (id) {
        .rainy => .{ 0.7, 1.04 },
        .moonlight => .{ 1.7, 0.84 },
        .aurora => .{ 1.9, 0.8 },
        .galaxy => .{ 2.3, 0.78 },
        else => .{ 1, 1 },
    };
}

const Daylight = struct { sun: f32 = 1, sky: f32 = 1, ground: f32 = 1, lobe: f32 = 1, sheen: f32 = 1, shade: [3]f32 = .{ 1, 1, 1 }, bounce: f32 = 0, open: f32 = 0, grey: f32 = 0 };

const roof_shade: f32 = 0.65;

fn wallGrain(map: shared.terrain.Map) [3]f32 {
    return switch (map) {
        .japan => .{ 0.22, 0.08, 0.76 },
        .construction => .{ 0.6, 0.22, 0 },
        .islands => .{ 0.52, 0.24, 0.3 },
        else => .{ 1.6, 1.6, 0 },
    };
}

fn attachSky(sh: rl.Shader) void {
    lightbake.attach(sh);

    if (sh.id == 0 or std.c.getenv("DF_SKYK") != null) return;

    const look = [4]f32{ roof_shade, 0.35, 0, 1.5 };

    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "skyLook"), &look, rl.SHADER_UNIFORM_VEC4);
}

fn frayedGround() bool {
    return switch (shared.terrain.current) {
        .forest, .islands, .alpine, .construction => true,
        else => bigground.active(),
    };
}

fn weatherLight(map: shared.terrain.Map, id: Environment.Id) Daylight {
    if (!combatMap()) return if (map == .forest_race and id == .dawn) .{ .sky = 1.7 } else if (map == .forest_race and id == .moonlight) .{ .sky = 1.5 } else .{};

    var day: Daylight = switch (id) {
        .midday, .overcast => .{},
        .dawn => .{ .sheen = 0.5, .grey = 0.7, .bounce = 0.4, .open = 0.1, .sky = 1.15 },
        .golden_hour => .{ .sheen = 0.5, .grey = 0.7, .bounce = 0.5, .open = 0.1 },
        .rainy => .{ .sheen = 0.7, .bounce = 0.6, .open = 0.2 },
        .moonlight, .aurora, .galaxy => switch (shared.maps.battle.kin(map)) {
            .desert => .{ .sheen = 0.3, .grey = 0.45, .bounce = 2, .open = 0.2, .sun = 0.8, .sky = 1.2 },
            .japan => .{ .sheen = 0.4, .grey = 0.5, .bounce = 0.6, .open = 0.1, .sun = 0.72, .sky = 1.1 },
            .alpine => .{ .sheen = 0.4, .grey = 0.45, .bounce = 0.9, .open = 0.1, .sun = 0.9 },
            .islands => .{ .sheen = 0.4, .grey = 0.4, .bounce = 1.5, .open = 0.2, .sun = 0.9, .sky = 1.25 },
            else => .{ .sheen = 0.4, .grey = 0.4, .bounce = 2, .open = 0.2, .sky = 1.2 },
        },
    };

    if (map == .alpine and id == .golden_hour) day = .{ .sheen = 0.5, .grey = 0.3, .bounce = 0.4, .open = 0.1, .sky = 1.12, .shade = .{ 0.98, 0.95, 1.2 } };

    if (map == .islands and id == .dawn) day.sun = 0.66;
    if (id == .aurora or id == .galaxy) day.sky *= 1.2;
    if (map == .desert and id.definition().night > 0) {
        day.bounce = 0.88;
        day.sun = 0.55;
        day.sky = 1.32;
        day.shade = .{ 1.22, 1.05, 0.83 };
    }
    if (map == .forest) switch (id) {
        .dawn, .overcast => {
            day.sky *= 1.5;
            day.bounce = 0.62;
        },
        .moonlight, .aurora, .galaxy => day.sky *= 1.23,
        else => {},
    };
    if (map == .japan and (id == .dawn or id == .golden_hour)) {
        day.sky *= if (id == .dawn) @as(f32, 1.22) else 1.72;
        day.bounce = 0.76;
    }
    if (map == .alpine and (id == .moonlight or id == .galaxy)) {
        day.shade = if (id == .galaxy) .{ 0.66, 1.0, 1.42 } else .{ 0.74, 1.0, 1.3 };
        day.sky *= if (id == .galaxy) 1.45 else 1.12;

        if (id == .galaxy) day.grey = 1;
    }
    if (map == .forest and id == .rainy) {
        day.sun = 0.4;
        day.sky = 1.12;
    }
    if (id == .aurora and (map == .alpine or map == .japan or map == .forest)) {
        day.shade = .{ 0.98, 1.10, 1.08 };
        day.ground *= 1.15;
    }

    if (id.definition().night > 0) if (shared.maps.battle.get(map)) |b| {
        day.sun *= b.look.night.sun;
        day.sky *= b.look.night.sky;
        day.ground *= b.look.night.ground;
    };

    if (map == .battle_volcano and id.definition().night > 0) {
        day.sun *= 1.35;
        day.sky *= 2.8;
        day.ground *= 1.8;
    }

    return day;
}

fn middayLight(r: *const Renderer) Daylight {
    if (!world_look) return .{};
    if (r.environment.id != .midday) return weatherLight(shared.terrain.current, r.environment.id);

    if (shared.maps.battle.current()) |b| return .{ .sun = b.look.noon.sun, .sky = b.look.noon.sky, .ground = b.look.noon.ground, .grey = b.look.noon.grey };

    return switch (shared.terrain.current) {
        .forest => .{ .sun = 3.45, .sky = 2.60, .ground = 1.64, .lobe = 1.7, .shade = .{ 0.94, 0.99, 1.08 } },
        .alpine => .{ .sun = 0.88, .sky = 1.5, .ground = 2.2, .lobe = -1.4, .sheen = 0.2, .shade = .{ 0.95, 1.0, 1.07 }, .grey = 0.5 },
        .japan => .{ .sun = 1.77, .sky = 2.47, .ground = 0.9, .lobe = 0.9, .sheen = 0.42, .grey = 0.35 },
        .desert => .{ .sun = 1.49, .sky = 1.75, .ground = 1.9, .lobe = -0.1, .sheen = 0.31, .grey = 0.48, .shade = .{ 1.05, 1.0, 0.94 } },
        .desert_race => .{ .sun = 1.51, .sky = 0.65, .ground = 3.80, .lobe = 1.6, .sheen = 0.3 },
        .forest_race => .{ .sun = 1.93, .sky = 2.10, .ground = 1.36, .lobe = 1.2 },
        .construction => .{ .sun = 1.67, .sky = 2.22, .ground = 1.37, .lobe = 0.4, .sheen = 0.45, .grey = 0.6 },
        .islands => .{ .sun = 1.12, .sky = 1.35, .ground = 0.98, .grey = 0.35 },
        .airspace => .{ .sun = 1.1, .sky = 1.45, .ground = 1.5, .grey = 0.6 },
        else => .{},
    };
}

fn mapGrade(map: shared.terrain.Map) [4]f32 {
    if (!@inComptime()) if (std.c.getenv("DF_GRADE")) |spec| {
        var out: [4]f32 = .{ 0, 1, 0, 0 };
        var parts = std.mem.splitScalar(u8, std.mem.sliceTo(spec, 0), ',');

        for (&out) |*v| v.* = std.fmt.parseFloat(f32, parts.next() orelse break) catch v.*;

        return out;
    };

    if (!assets.mobile) switch (map) {
        .islands => return .{ 0.38, 1.04, 0.030, 0.40 },
        .japan => return .{ 0.38, 1.04, 0.035, 0.50 },
        .battle_island => return .{ 0.38, 1.18, 0.025, 0.30 },
        .alpine => return .{ 0.35, 1.00, 0.030, 0.35 },
        .construction => return .{ 0.38, 1.02, 0.030, 0.45 },
        .forest => return .{ 0.34, 1.05, 0.035, 0.45 },
        .desert => return .{ 0.32, 1.02, 0.025, 0.45 },
        .battle_volcano => return .{ 0.32, 0.86, 0.022, 0.30 },
        .forest_race => return .{ 0.32, 1.00, 0.020, 0.45 },
        .desert_race => return .{ 0.36, 1.10, 0.030, 0.40 },
        else => {},
    };

    return switch (map) {
        .desert_race => .{ 0.48, 0.97, 0.030, 0.44 },
        .forest_race => .{ 0.39, 0.92, 0.022, 0.45 },
        .alpine => .{ 0.45, 0.97, 0.040, 0.35 },
        .japan => .{ 0.41, 0.99, 0.042, 0.54 },
        .construction => .{ 0.47, 0.96, 0.026, 0.48 },
        .islands => .{ 0.34, 1.02, 0.018, 0.38 },
        .forest => .{ 0.48, 0.93, 0.030, 0.5 },
        .desert => .{ 0.48, 1.03, 0.024, 0.41 },
        .battle_island => .{ 0.37, 0.96, 0.022, 0.38 },
        .battle_volcano => .{ 0.40, 1.02, 0.024, 0.30 },
        .airspace => .{ 0.33, 1.02, 0.016, 0.32 },
        .neon => .{ 0.28, 1.02, 0.009, 0.32 },
        .neon_race => .{ 0.31, 1.02, 0.012, 0.30 },
        else => .{ 0.24, 1.06, 0.012, 0.35 },
    };
}

// Current map grades only move the black point.
const static_grade_define = blk: {
    if (!assets.mobile) break :blk "";

    for (std.enums.values(shared.terrain.Map)) |map| {
        const grade = mapGrade(map);
        if (grade[0] != 0 or grade[1] != 1 or grade[2] < 0 or grade[2] >= 1 or grade[3] != 0) break :blk "";
    }
    break :blk "\n#define GRADE_BLACK_ONLY";
};

const forest_race_midday = blk: {
    var p = Environment.Id.midday.definition().*;
    p.azimuth = shared.maps.forest_race.noon_turn;
    break :blk p;
};
const forest_dawn = blk: {
    var p = Environment.Id.dawn.definition().*;
    p.angle = 0.3;
    p.azimuth = -0.5;
    p.direct = .{ 2.2, 1.62, 1.2 };
    p.fill = .{ 1.2, 1.18, 1.12 };
    p.ambient = 0.52;
    p.rim = .{ 0.79, 0.77, 0.78 };

    break :blk p;
};
const forest_golden_hour = blk: {
    var p = Environment.Id.golden_hour.definition().*;
    p.direct = .{ 1.8, 1.22, 0.84 };
    p.fill = .{ 1.0, 1.07, 1.18 };
    p.ambient = 0.48;
    break :blk p;
};
const frontier_race_dawn = blk: {
    var p = Environment.Id.dawn.definition().*;
    p.rim = .{ 0.80, 0.73, 0.74 };

    break :blk p;
};

const frontier_race_golden_hour = blk: {
    var p = Environment.Id.golden_hour.definition().*;
    p.direct = .{ 1.8, 1.3, 0.96 };
    p.fill = .{ 0.96, 1.06, 1.08 };
    break :blk p;
};
const forest_moonlight = blk: {
    var p = Environment.Id.moonlight.definition().*;
    p.direct = .{ 0.6, 0.72, 0.92 };
    p.fill = .{ 0.68, 0.78, 0.92 };
    break :blk p;
};
const forest_rainy = blk: {
    var p = Environment.Id.rainy.definition().*;
    p.direct = .{ 0.34, 0.38, 0.46 };
    p.fill = .{ 1.0, 1.03, 1.07 };
    break :blk p;
};

fn forestCamp(comptime id: Environment.Id) Environment.Preset {
    var p = id.definition().*;

    p.azimuth += if (id == .midday) 1.0 else -1.0334;

    if (id == .moonlight) {
        for (&p.fill, [_]f32{ 1.1, 1.14, 1.2 }) |*v, k| v.* *= k;
        for (&p.direct, [_]f32{ 1.04, 1.1, 1.24 }) |*v, k| v.* *= k;
    }

    if (id == .midday) {
        p.direct = .{ 1.05, 1, 0.9 };
        p.fill = .{ 1.03, 1, 0.95 };
    }

    if (id == .golden_hour) {
        p.direct = .{ 1.66, 0.98, 0.58 };
        p.fill = .{ 0.9, 1.0, 0.86 };
        p.glow = .{ 0.45, 0.34, 0.17 };
        p.ambient = 0.42;
    }

    if (id == .dawn) {
        p.direct = .{ 1.5, 1.14, 0.82 };
        p.fill = .{ 1.04, 1.12, 1.16 };
    }

    return p;
}

const forest_camp = blk: {
    const ids = std.enums.values(Environment.Id);
    var presets: [ids.len]Environment.Preset = undefined;

    for (ids, 0..) |id, k| presets[k] = forestCamp(id);

    break :blk presets;
};

const suburb_weather = blk: {
    const ids = std.enums.values(Environment.Id);
    var presets: [ids.len]Environment.Preset = undefined;

    for (ids, 0..) |id, k| {
        presets[k] = id.definition().*;
        presets[k].azimuth = if (id == .midday) 0 else presets[k].azimuth + 0.1204;

        if (id != .midday and id != .golden_hour) {
            const fill: [3]f32 = switch (id) {
                .moonlight => .{ 1.22, 1.42, 1.66 },
                .dawn => .{ 1.27, 1.38, 1.6 },
                .rainy => .{ 0.98, 1.02, 1.05 },
                .overcast => .{ 1.1, 1.08, 1.03 },
                else => .{ 1.26, 1.28, 1.2 },
            };
            const direct: [3]f32 = if (id == .moonlight) .{ 0.91, 1.08, 1.22 } else .{ 0.91, 0.91, 0.95 };

            for (&presets[k].fill, fill) |*v, gain| v.* *= gain;
            for (&presets[k].direct, direct) |*v, gain| v.* *= gain;
        }

        if (id == .midday) presets[k].fill = .{ 1.24, 1.26, 1.25 };

        if (id == .golden_hour) {
            presets[k].azimuth = 1.158;
            presets[k].direct = .{ 2.1, 1.31, 0.84 };
            presets[k].fill = .{ 0.98, 1.14, 1.1 };
            presets[k].glow = .{ 0.72, 0.45, 0.17 };
        }
    }

    break :blk presets;
};

fn frontierNight(comptime id: Environment.Id) Environment.Preset {
    var p = id.definition().*;

    for (&p.fill, [_]f32{ 1.11, 1.04, 0.99 }) |*v, k| v.* *= k;
    for (&p.direct, [_]f32{ 1.03, 0.94, 0.88 }) |*v, k| v.* *= k;

    if (id == .aurora) {
        p.direct = .{ 0.442, 0.526, 0.562 };
        p.fill = .{ 0.571, 0.705, 0.786 };
    }
    p.azimuth = 5.6;
    p.angle = 0.42;

    return p;
}

const frontier_golden_hour = blk: {
    var p = Environment.Id.golden_hour.definition().*;
    p.angle = 0.33;
    p.azimuth = 0.5;
    p.direct = .{ 1.25, 0.95, 0.66 };
    p.fill = .{ 0.76, 0.94, 0.98 };
    p.ambient = 0.58;
    break :blk p;
};

const alpine_midday = blk: {
    var p = Environment.Id.midday.definition().*;
    p.direct = .{ 1.43, 1.42, 1.37 };
    p.fill = .{ 1.11, 1.07, 1.03 };
    p.clouds = 0.2;
    break :blk p;
};

const alpine_moonlight = blk: {
    var p = Environment.Id.moonlight.definition().*;
    p.direct = .{ 0.59, 0.79, 1.0 };
    p.fill = .{ 0.67, 0.89, 1.06 };
    break :blk p;
};

const japan_golden_hour = blk: {
    var p = Environment.Id.golden_hour.definition().*;
    p.direct = .{ 1.72, 1.36, 0.98 };
    break :blk p;
};

const alpine_galaxy = blk: {
    var p = Environment.Id.galaxy.definition().*;
    p.direct = .{ 0.28, 0.38, 0.50 };
    p.fill = .{ 0.76, 0.93, 1.08 };
    break :blk p;
};

const alpine_dawn = blk: {
    var p = Environment.Id.dawn.definition().*;
    p.direct = .{ 1.5, 1.15, 0.9 };
    p.fill = .{ 1.08, 1.18, 1.25 };
    break :blk p;
};

const alpine_golden_hour = blk: {
    var p = Environment.Id.golden_hour.definition().*;
    p.angle = 0.2;
    p.direct = .{ 1.85, 1.24, 0.6 };
    p.fill = .{ 0.88, 0.92, 1.1 };
    p.glow = .{ 0.4, 0.32, 0.2 };
    p.ambient = 0.44;
    break :blk p;
};

const islands_dawn = blk: {
    var p = Environment.Id.dawn.definition().*;
    p.rim = .{ 0.802, 0.715, 0.839 };
    break :blk p;
};

const islands_golden_hour = blk: {
    var p = Environment.Id.golden_hour.definition().*;
    p.azimuth = 1.252;
    p.rim = .{ 0.694, 0.472, 0.494 };
    p.ambient = 0.55;
    break :blk p;
};

const islands_midday = blk: {
    var p = Environment.Id.midday.definition().*;
    p.azimuth = -1.6;
    p.fill = .{ 1.025, 1.015, 1.005 };
    break :blk p;
};

const islands_sky_tint = [3]f32{ 1.32, 1.39, 1.41 };

const frontier_midday = blk: {
    var p = Environment.Id.midday.definition().*;
    p.fill = .{ 1.0, 0.94, 0.86 };
    break :blk p;
};
const alpine_aurora = blk: {
    var p = Environment.Id.aurora.definition().*;
    p.direct = .{ 0.18, 0.36, 0.38 };
    p.fill = .{ 0.50, 0.80, 0.97 };
    break :blk p;
};
const frontier_moonlight = frontierNight(.moonlight);
const frontier_aurora = frontierNight(.aurora);
const frontier_galaxy = frontierNight(.galaxy);

fn neonNight(comptime from: Environment.Id, comptime label: [:0]const u8, comptime angle: f32, comptime top: [3]f32, comptime rim: [3]f32, comptime direct: [3]f32) Environment.Preset {
    var p = from.definition().*;

    p.label = label;
    p.angle = angle;
    p.azimuth = 0;
    p.top = top;
    p.rim = rim;
    p.direct = direct;
    p.lamps = 0;

    return p;
}

const skyline_dusk = blk: {
    var p = neonNight(.moonlight, "Harbour Lights", 0.95, .{ 0.034, 0.048, 0.120 }, .{ 0.300, 0.270, 0.430 }, .{ 0.88, 0.91, 1.05 });
    p.fill = .{ 0.81, 0.85, 0.94 };
    p.ambient = 0.58;
    p.night = 0.84;
    p.clouds = 0.46;
    p.glow = .{ 0.053, 0.039, 0.059 };
    break :blk p;
};

const neon_weather = std.enums.directEnumArray(Environment.Id, Environment.Preset, 0, .{
    .midday = neonNight(.moonlight, "Neon Night", 0.85, .{ 0.010, 0.022, 0.075 }, .{ 0.085, 0.115, 0.235 }, .{ 0.52, 0.62, 0.86 }),
    .golden_hour = neonNight(.golden_hour, "Evening", 0.32, .{ 0.10, 0.10, 0.26 }, .{ 0.52, 0.27, 0.34 }, .{ 1.0, 0.62, 0.46 }),
    .overcast = neonNight(.moonlight, "Cloudy Night", 0.95, .{ 0.05, 0.06, 0.11 }, .{ 0.13, 0.145, 0.22 }, .{ 0.40, 0.45, 0.60 }),
    .dawn = neonNight(.dawn, "Dawn", 0.3, .{ 0.13, 0.18, 0.36 }, .{ 0.50, 0.42, 0.52 }, .{ 0.84, 0.62, 0.6 }),
    .rainy = neonNight(.rainy, "Rain", 0.8, .{ 0.03, 0.045, 0.085 }, .{ 0.10, 0.125, 0.195 }, .{ 0.14, 0.17, 0.25 }),
    .moonlight = neonNight(.moonlight, "Late Night", 0.75, .{ 0.004, 0.012, 0.05 }, .{ 0.05, 0.08, 0.17 }, .{ 0.62, 0.72, 0.92 }),
    .aurora = neonNight(.aurora, "Aurora", 0.8, .{ 0.0, 0.02, 0.08 }, .{ 0.03, 0.10, 0.19 }, .{ 0.36, 0.56, 0.72 }),
    .galaxy = neonNight(.galaxy, "Galaxy", 0.8, .{ 0.02, 0.03, 0.09 }, .{ 0.09, 0.09, 0.22 }, .{ 0.46, 0.46, 0.74 }),
});

fn waterColor(map: shared.terrain.Map, id: Environment.Id) []const u8 {
    if (map == .japan and id == .midday) return "#define PARK_POND\n#define SEA_CALM 0.82\n" ++
        "#define SEA_A (mat2(0.16, 0.028, -0.037, 0.48) * p + t * vec2(0.021, 0.035))\n" ++
        "#define SEA_B (mat2(0.49, -0.17, 0.22, 1.26) * p + t * vec2(0.028, -0.061))\n";
    if (map == .forest and id == .midday) return "#define FOREST_LAKE\n#define SHELF 97.5\n#define SEA_CLEAR 1.9\n" ++
        "#define SEA_A (mat2(0.27, -0.24, 0.14, 0.46) * p + t * vec2(0.042, 0.009))\n" ++
        "#define SEA_B (mat2(-0.28, -0.82, 0.58, -0.39) * p + t * vec2(0.067, -0.016))\n";
    if (map == .desert and !assets.mobile) return "#define CANYON_POOL\n#define SHELF 97.5\n#define SEA_CLEAR 1.15\n#define LAKE_SHOAL vec3(0.17, 0.235, 0.155)\n#define LAKE_BASIN vec3(0.045, 0.165, 0.130)\n#define SEA_CALM 0.55\n#define SEA_A (p * vec2(0.18, 0.52) + t * vec2(0.014, -0.047))\n#define SEA_B (mat2(0.46, -0.31, 0.26, 1.14) * p + t * vec2(-0.012, 0.065))\n";
    if (map == .desert and id == .midday) return "#define LAKE_SHOAL LAKE_BASIN\n#define SEA_CALM 0.64\n#define SEA_A (p * vec2(0.18, 0.52) + t * vec2(0.014, -0.047))\n#define SEA_B (mat2(0.46, -0.31, 0.26, 1.14) * p + t * vec2(-0.012, 0.065))\n#define LAKE_BASIN (mix(vec3(0.22, 0.38, 0.30), vec3(0.025, 0.255, 0.32), smoothstep(0.15, 5.5, off)) * (1.0 + 0.13 * sa))\n#define SEA_SKY mix(vec3(0.31, 0.225, 0.18) * lit, sky, smoothstep(0.06, 0.58, r.y + 0.07 * sb))\n";
    if (shared.maps.battle.get(map)) |b| return if (id == .midday) b.look.sea.noon else b.look.sea.dim;
    if (map == .islands and (id == .dawn or id == .golden_hour)) return "#define ISLAND_SWELL\n#define SEA_GLITTER\n#define SEA_SKY mix(sky, reflectedAir.rgb, 0.30) * vec3(0.80, 0.89, 0.96)\n";
    if (map == .islands) return if (id == .midday) "#define ISLAND_SWELL\n#define OPEN_SEA\n#define FAR_SEA\n" ++
        "#define SEA_SKY mix(sky * vec3(0.62, 0.76, 0.92) * (0.9 + 0.4 * sb), vec3(0.175, 0.345, 0.485), FARSEA)\n" ++
        "#define SEA_DEEP mix(vec3(0.05, 0.27, 0.30) * (0.98 + 0.15 * sa) + vec3(0.14, 0.24, 0.20) * SEA_NET * (1.0 - smoothstep(6.0, 14.0, off)), vec3(0.045, 0.165, 0.30) * mix((vec3(0.80, 0.83, 0.86) + vec3(0.25, 0.26, 0.21) * smoothstep(-0.5, 0.6, sb + 0.4 * sa)), vec3(1.0), FARSEA), smoothstep(5.0, 16.0, off + 1.5 * sa))\n" else "#define ISLAND_SWELL\n#define SEA_GLITTER\n";

    return if (id == .midday) "" else "#define SEA_GLITTER\n";
}

pub fn mapEnvironment(own: shared.terrain.Map, id: Environment.Id) *const Environment.Preset {
    const map = shared.maps.battle.kin(own);

    if (map == .neon_race) return if (id == .midday) &skyline_dusk else &neon_weather[@backingInt(id)];
    if (map == .neon) return &neon_weather[@backingInt(id)];

    if (map == .desert) return switch (id) {
        .moonlight => &frontier_moonlight,
        .aurora => &frontier_aurora,
        .galaxy => &frontier_galaxy,
        .midday => &frontier_midday,
        .golden_hour => &frontier_golden_hour,
        else => id.definition(),
    };

    if (map == .forest) {
        for (&forest_camp) |*preset| {
            if (preset.id == id) return preset;
        }
    }

    if (map == .japan) {
        for (&suburb_weather) |*preset| {
            if (preset.id == id) return preset;
        }
    }

    if (map == .alpine and id == .midday) return &alpine_midday;
    if (map == .alpine and id == .golden_hour) return &alpine_golden_hour;
    if (map == .alpine and id == .moonlight) return &alpine_moonlight;
    if (map == .alpine and id == .dawn) return &alpine_dawn;
    if (map == .alpine and id == .aurora) return &alpine_aurora;
    if (map == .alpine and id == .galaxy) return &alpine_galaxy;
    if (map == .japan and id == .golden_hour) return &japan_golden_hour;
    if (map == .islands and id == .dawn) return &islands_dawn;
    if (map == .islands and id == .midday) return &islands_midday;
    if (map == .islands and id == .golden_hour) return &islands_golden_hour;
    if (map == .desert_race and id == .golden_hour) return &frontier_race_golden_hour;
    if (map == .desert_race and id == .dawn) return &frontier_race_dawn;
    if (map != .forest_race) return id.definition();

    return switch (id) {
        .midday => &forest_race_midday,
        .dawn => &forest_dawn,
        .moonlight => &forest_moonlight,
        .golden_hour => &forest_golden_hour,
        .rainy => &forest_rainy,
        else => id.definition(),
    };
}

// Fog density multiplier, latest onset in metres and forward-scatter gain.
fn depthLook(map: shared.terrain.Map) [3]f32 {
    return switch (map) {
        .forest_race => if (assets.mobile) .{ if (shared.maps.forest_race.noon) 0.72 else 0.8, 25, 0.095 } else if (shared.maps.forest_race.noon) .{ 1.05, 34, 0.085 } else .{ 1.08, 34, 0.15 },
        .neon_race => .{ 1.12, 42, 0.14 },
        .desert_race => if (assets.mobile) .{ 1.9, 25, 0.35 } else .{ 1.74, 38, 0.18 },
        else => if (shared.maps.battle.get(map)) |b| b.look.depth else .{ 1.2, 1e9, 0 },
    };
}

var tuned = false;
pub var bloom_threshold: f32 = 0.72;

fn envOff(name: [:0]const u8) bool {
    const v = std.c.getenv(name.ptr) orelse return false;

    return v[0] == '0';
}

fn parseInto(comptime name: [:0]const u8, out: []f32) void {
    const spec = std.c.getenv(name) orelse return;
    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');

    for (out) |*o| o.* = std.fmt.parseFloat(f32, it.next() orelse return) catch o.*;
}

fn tuneOnce() void {
    if (tuned) return;

    tuned = true;

    if (std.c.getenv("DF_VIEW") == null) {
        world_look = true;
        pbr_exposure = world_exposure;
        pbr_amb = world_amb;
        ground_albedo = world_ground;
    }

    parseInto("DF_LIGHT", &light_look);
    parseInto("DF_TONE", &tone_look);
    if (std.c.getenv("DF_PBRVIEW")) |spec| pbr_view = std.fmt.parseInt(c_int, std.mem.sliceTo(spec, 0), 10) catch 0;
    if (std.c.getenv("DF_PBRSUN")) |spec| pbr_sun = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch 1;
    if (std.c.getenv("DF_PBRENV")) |spec| pbr_env = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch 1;
    if (std.c.getenv("DF_PBRAMB")) |spec| pbr_amb = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch pbr_amb;
    if (std.c.getenv("DF_PBREXP")) |spec| pbr_exposure = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch pbr_exposure;
    if (std.c.getenv("DF_BOUNCE")) |spec| bounce_open = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch bounce_open;
    if (std.c.getenv("DF_LOBE")) |spec| bounce_lobe = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch bounce_lobe;
    if (std.c.getenv("DF_AORAD")) |spec| ao_radius = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch ao_radius;
    if (std.c.getenv("DF_AOGAIN")) |spec| ao_gain = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch ao_gain;
    if (std.c.getenv("DF_ENVDESAT")) |spec| env_desat = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch env_desat;
    if (std.c.getenv("DF_VFILL")) |spec| vehicle_fill = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch vehicle_fill;
    if (std.c.getenv("DF_ROUGHENV")) |spec| rough_env = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch rough_env;
    if (std.c.getenv("DF_SKYDESAT")) |spec| sky_desat = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch sky_desat;
    if (std.c.getenv("DF_FOGK")) |spec| fog_k = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch fog_k;
    if (std.c.getenv("DF_SHSOFT")) |spec| shadow_soft = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch shadow_soft;
    if (std.c.getenv("DF_DESAT")) |spec| tone_desat = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch tone_desat;
    if (std.c.getenv("DF_BLOOMK")) |spec| bloom_k = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch bloom_k;
    if (std.c.getenv("DF_RGLOSS")) |spec| road_gloss_k = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch road_gloss_k;
    if (std.c.getenv("DF_PBRGROUND")) |spec| ground_albedo = std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch ground_albedo;
    parseInto("DF_AMB", &amb_shape);

    if (std.c.getenv("DF_GUNALBEDO")) |spec| gun_albedo = std.fmt.parseInt(u8, std.mem.sliceTo(spec, 0), 10) catch 0;
    if (std.c.getenv("DF_FX")) |spec| fx_off = std.fmt.parseInt(u32, std.mem.sliceTo(spec, 0), 10) catch 0;
}

fn shBasis(x: f32, y: f32, z: f32) [9]f32 {
    return .{ 0.282095, 0.488603 * x, 0.488603 * y, 0.488603 * z, 1.092548 * x * z, 1.092548 * x * y, 1.092548 * y * z, 0.315392 * (3 * y * y - 1), 0.546274 * (x * x - z * z) };
}

const env_slot: c_int = 14;
const storm_slot: c_int = 19;
const sky_volume_slot: c_int = if (assets.mobile) env_slot else 30;
const cloud_slot: c_int = 11;
var cloud_tex: c_uint = 0;
pub const layer_slot: c_int = 7;
const ground_detail_slot: c_int = 5;
const matlib_slot: c_int = 4;
const streak_slot: c_int = 22;
var matlib_tex: c_uint = 0;
var frontier_contact_ready = false;
pub const one_sided_material_param = 1;
pub const unlayered_material_param = 2;
pub const sheet_layer = 0.25;
pub const sediment_material_param = 3;
var layered_loc: c_int = -2;
var uv_scale_loc: c_int = -2;
var contrast_loc: c_int = -2;
var macro_loc: c_int = -2;
const ground_map_slot: c_int = 6;
const part_slot: c_int = 3;
const terrain_slot: c_int = 1;
const probe_slot: c_int = 15;
const emission_slot: c_int = 8;
const static_res: c_int = 2048;
const static_side_glsl = if (assets.mobile) std.fmt.comptimePrint("const highp vec2 staticSize = vec2({d}.0);\n", .{static_res}) else "#define staticSize vec2(textureSize(shadowMap, 0))\n";

pub const StaticView = struct { cam: rl.Camera3D = std.mem.zeroes(rl.Camera3D), half: [2]f32 = .{ 1, 1 }, reach: f32 = 200 };
pub const StaticSet = struct { target: [2]c_uint = .{ 0, 0 }, vp: rl.Matrix = .{}, texel: f32 = 0, metres: f32 = 0, range: f32 = 399, view: StaticView = .{} };

fn staticSide() c_int {
    if (assets.mobile) return static_res;

    return switch (shared.terrain.current) {
        .alpine, .construction, .desert, .forest, .islands, .japan => static_res * 2,
        else => static_res,
    };
}

extern fn glInvalidateFramebuffer(target: c_uint, count: c_int, attachments: [*]const c_uint) callconv(.c) void;
extern fn glClear(mask: c_uint) callconv(.c) void;
extern fn glMapBufferRange(target: c_uint, offset: isize, length: isize, access: c_uint) callconv(.c) ?[*]const u8;
extern fn glUnmapBuffer(target: c_uint) callconv(.c) u8;
extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteFramebuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenRenderbuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteRenderbuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindRenderbuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glRenderbufferStorageMultisample(target: c_uint, samples: c_int, format: c_uint, w: c_int, h: c_int) callconv(.c) void;
extern fn glFramebufferRenderbuffer(target: c_uint, attachment: c_uint, rb_target: c_uint, rb: c_uint) callconv(.c) void;
extern fn glUniformMatrix4fv(location: c_int, count: c_int, transpose: u8, value: [*]const f32) callconv(.c) void;
const glBindBuffer = @import("glproc.zig").bindBuffer;
const glBufferData = @import("glproc.zig").bufferData;
extern fn glBlitFramebuffer(sx0: c_int, sy0: c_int, sx1: c_int, sy1: c_int, dx0: c_int, dy0: c_int, dx1: c_int, dy1: c_int, mask: c_uint, filt: c_uint) callconv(.c) void;
extern fn glCheckFramebufferStatus(target: c_uint) callconv(.c) c_uint;
extern fn glGetError() callconv(.c) c_uint;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, v: c_int) callconv(.c) void;
const glTexImage3D = @import("glproc.zig").texImage3D;
const glproc = @import("glproc.zig");
const jobs = @import("jobs.zig");
const glGenerateMipmap = @import("glproc.zig").generateMipmap;
extern fn glFramebufferTexture2D(target: c_uint, attachment: c_uint, tex_target: c_uint, tex: c_uint, level: c_int) callconv(.c) void;

const gl_framebuffer: c_uint = 0x8D40;
const gl_read_framebuffer: c_uint = 0x8CA8;
const gl_draw_framebuffer: c_uint = 0x8CA9;
const gl_renderbuffer: c_uint = 0x8D41;
const gl_color_attachment0: c_uint = 0x8CE0;
const gl_depth_attachment: c_uint = 0x8D00;
const gl_rgba16f: c_uint = 0x881A;
const gl_r11g11b10f: c_uint = 0x8C3A;
const gl_depth_component24: c_uint = 0x81A6;
const gl_color_buffer_bit: c_uint = 0x4000;
const gl_nearest: c_uint = 0x2600;
const gl_framebuffer_complete: c_uint = 0x8CD5;
const gl_texture_2d: c_uint = 0x0DE1;
const gl_depth_component: c_uint = 0x1902;
const gl_unsigned_int: c_uint = 0x1405;
const gl_unsigned_short: c_uint = 0x1403;
const gl_depth_component16: c_uint = 0x81A5;
const gl_linear: c_uint = 0x2601;
const gl_clamp_to_edge: c_uint = 0x812F;
const gl_texture_min_filter: c_uint = 0x2801;
const gl_texture_mag_filter: c_uint = 0x2800;
const gl_texture_wrap_s: c_uint = 0x2802;
const gl_texture_wrap_t: c_uint = 0x2803;
const gl_texture_compare_mode: c_uint = 0x884C;
const gl_texture_compare_func: c_uint = 0x884D;
const gl_compare_ref_to_texture: c_uint = 0x884E;
const gl_lequal: c_uint = 0x0203;

const gl_depth_buffer_bit: c_uint = 0x00000100;

// The view model and foliage already sample sky visibility per vertex.
// Evaluate a smooth local diffuse term there too. Only geometry containing
// an emitter or a puddle needs the lens or reflected image per pixel.
const lamp_vertex =
    \\#ifdef VERTEX_SKY
    \\uniform mediump sampler2D probeMap;
    \\out mediump float lampAt;
    \\
++ @embedFile("lamppool.glsl") ++
    \\#endif
    \\
;
const lamp_body =
    \\#ifdef VERTEX_SKY
    \\    lampAt = 0.0;
    \\    vec3 localVector;
    \\    float localKind = fixture(worldPos, localVector);
    \\    if (localKind > 0.0) lampAt = diffusePool(localVector, localKind, worldNormal);
    \\#endif
    \\
;

const lit_vs = lit_vs_head ++ lightbake.vertex_decl ++ lamp_vertex ++ held_sun_vs ++ lit_vs_main ++ lightbake.vertex_body ++ lamp_body ++ lit_vs_tail;
const lit_vs_head =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\in vec2 vertexTexCoord;
    \\#ifndef RIGID_MESH
    \\in vec4 vertexBoneWeights;
    \\#ifdef HAND_SKIN
    \\uniform mat4 boneMatrices[3];
    \\const float skinned = 1.0;
    \\#else
    \\in vec4 vertexBoneIndices;
    \\uniform mat4 boneMatrices[56];
    \\#ifdef ACTOR
    \\const float skinned = 1.0;
    \\#else
    \\uniform float skinned;
    \\#endif
    \\#endif
    \\#endif
    \\#ifdef WHEEL_BATCH
    \\uniform mat4 mvp[4];
    \\uniform mat4 matModel[4];
    \\uniform mat4 matNormal[4];
    \\flat out highp mat3 wheelNormal;
    \\#else
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 matNormal;
    \\#endif
    \\uniform highp mat4 lightVP;
    \\uniform highp vec4 shadowBias;
    \\uniform highp mat4 dynVP;
    \\uniform highp vec4 dynBias;
    \\uniform mediump vec3 sunDir;
    \\#ifdef HELD_SUN
    \\highp vec3 worldPos;
    \\uniform highp vec3 viewPos;
    \\uniform mediump float staticShadow;
    \\uniform mediump sampler2DShadow shadowMap;
    \\out mediump vec3 toEye;
    \\flat out mediump float heldSun;
    \\#ifdef RIGID_MESH
    \\in vec4 vertexTangent;
    \\in vec2 vertexTexCoord2;
    \\flat out mediump vec3 faceU;
    \\flat out mediump vec3 faceV;
    \\#endif
    \\#else
    \\out highp vec3 shadowPos;
    \\out highp vec3 dynPos;
    \\out vec3 worldPos;
    \\out vec2 propData; // height and window illumination
    \\#endif
    \\out vec3 worldNormal;
    \\centroid out vec4 tint;
    \\#ifdef ACTOR
    \\out highp vec2 uv;
    \\#else
    \\centroid out highp vec2 uv;
    \\#endif
    \\#ifdef FLAT_STRUCTURE
    \\uniform mediump vec3 irrSH[9];
    \\flat out mediump vec4 streetLight;
    \\#endif
    \\
;
const tent_shadow =
    \\float tentShadow(mediump sampler2DShadow map, highp vec3 p, highp vec2 size) {
    \\    highp vec2 texel = 1.0 / size;
    \\    highp vec2 uv = p.xy * size + 0.5;
    \\    highp vec2 cell = floor(uv);
    \\    highp vec2 st = uv - cell;
    \\    highp vec4 w = vec4(0.75 - 0.5 * st, 0.25 + 0.5 * st);
    \\    highp vec4 o = vec4(st * st - 1.0, st * (2.0 - st) + 3.0);
    \\    highp vec4 q = o * (texel.xyxy * 0.33333333) + ((cell - 0.5) * texel).xyxy;
    \\    float s = (w.x * texture(map, vec3(q.xy, p.z)) + w.z * texture(map, vec3(q.zy, p.z))) * w.y;
    \\    return s + (w.x * texture(map, vec3(q.xw, p.z)) + w.z * texture(map, vec3(q.zw, p.z))) * w.w;
    \\}
    \\
;

const held_sun_vs = "#ifdef HELD_SUN\n" ++ static_side_glsl ++ tent_shadow ++
    \\float sunOnHeld(highp vec3 sp) {
    \\    highp vec2 rim = min(sp.xy, 1.0 - sp.xy);
    \\    if (staticShadow < 0.5 || min(rim.x, rim.y) <= 0.0 || sp.z >= 1.0) return 1.0;
    \\    float lit = staticShadow > 1.5 ? tentShadow(shadowMap, sp, staticSize) : textureLod(shadowMap, sp, 0.0);
    \\    return mix(1.0, lit, smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\}
    \\#endif
    \\
;

const lit_vs_main =
    \\void main() {
    \\    vec4 p = vec4(vertexPosition, 1.0);
    \\    vec3 n = vertexNormal;
    \\#ifndef RIGID_MESH
    \\    if (skinned > 0.5) {
    \\#ifdef HAND_SKIN
    \\        mat4 s = boneMatrices[0] * vertexBoneWeights.x
    \\            + boneMatrices[1] * vertexBoneWeights.y
    \\            + boneMatrices[2] * vertexBoneWeights.z;
    \\#else
    \\        mat4 s = boneMatrices[int(vertexBoneIndices.x)] * vertexBoneWeights.x
    \\            + boneMatrices[int(vertexBoneIndices.y)] * vertexBoneWeights.y
    \\            + boneMatrices[int(vertexBoneIndices.z)] * vertexBoneWeights.z
    \\            + boneMatrices[int(vertexBoneIndices.w)] * vertexBoneWeights.w;
    \\#endif
    \\        p = s * p;
    \\        // A blend of rigid bones can still shear at a joint. The cofactor
    \\        // gives the inverse-transpose direction without an inverse or division.
    \\        mat3 b = mat3(s);
    \\        mat3 cof = mat3(cross(b[1], b[2]), cross(b[2], b[0]), cross(b[0], b[1]));
    \\        vec3 transported = cof * n;
    \\        if (dot(transported, transported) > 1e-16)
    \\            n = dot(b[0], cof[0]) < 0.0 ? -transported : transported;
    \\    }
    \\#endif
    \\    uv = vertexTexCoord;
    \\#ifndef HELD_SUN
    \\    propData = vec2(10.0, 0.0);
    \\#endif
    \\#ifdef WHEEL_BATCH
    \\    worldPos = (matModel[gl_InstanceID] * p).xyz;
    \\    wheelNormal = mat3(matNormal[gl_InstanceID]);
    \\    worldNormal = normalize(wheelNormal * n);
    \\#else
    \\    worldPos = (matModel * p).xyz;
    \\    worldNormal = normalize(mat3(matNormal) * n);
    \\#endif
    \\    vec3 sn = dot(worldNormal, sunDir) < 0.0 ? -worldNormal : worldNormal;
    \\    float slope = 1.0 - abs(dot(worldNormal, sunDir));
    \\#ifdef HELD_SUN
    \\    highp vec3 shadowPos;
    \\#endif
    \\    shadowPos = (lightVP * vec4(worldPos + sn * (shadowBias.x + shadowBias.y * slope), 1.0)).xyz * 0.5 + 0.5 - vec3(0.0, 0.0, shadowBias.z);
    \\#ifndef HELD_SUN
    \\    dynPos = (dynVP * vec4(worldPos + sn * (dynBias.x + dynBias.y * slope), 1.0)).xyz * 0.5 + 0.5 - vec3(0.0, 0.0, dynBias.z);
    \\#else
    \\    toEye = viewPos - worldPos;
    \\    heldSun = sunOnHeld(shadowPos);
    \\#ifdef RIGID_MESH
    \\    highp mat3 turn = mat3(matModel) * inversesqrt(dot(matModel[0].xyz, matModel[0].xyz));
    \\    faceU = turn * vertexTangent.xyz;
    \\    faceV = turn * vec3(vertexTangent.w, vertexTexCoord2);
    \\    vec3 acrossU = cross(worldNormal, faceU);
    \\    vec3 acrossV = cross(worldNormal, faceV);
    \\    float reach = inversesqrt(max(max(dot(acrossU, acrossU), dot(acrossV, acrossV)), 0.25));
    \\    faceU *= reach;
    \\    faceV *= reach;
    \\#endif
    \\#endif
    \\
;
const lit_vs_tail =
    \\#ifdef FLAT_STRUCTURE
    \\    // Chunk boxes and bevels have one normal per triangle. Only irradiance and
    \\    // the sun cosine are constant. Shadow comparisons and sky visibility
    \\    // still use each fragment's coordinates.
    \\    {
    \\        mediump vec3 n = normalize(worldNormal);
    \\        mediump vec3 shOdd = irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z;
    \\        mediump vec3 shEven = irrSH[0] + irrSH[4] * (n.x * n.z) + irrSH[5] * (n.x * n.y) + irrSH[6] * (n.y * n.z) + irrSH[7] * (3.0 * n.y * n.y - 1.0) + irrSH[8] * (n.x * n.x - n.z * n.z);
    \\        mediump vec3 irrN = max(shEven + shOdd, vec3(0.0));
    \\        streetLight = vec4(irrN, max(dot(n, sunDir), 0.0));
    \\    }
    \\#endif
    \\    tint = vertexColor;
    \\#ifdef WHEEL_BATCH
    \\    gl_Position = mvp[gl_InstanceID] * p;
    \\#else
    \\    gl_Position = mvp * p;
    \\#endif
    \\}
;

const lit_rigid_vs = "#version 330\n#define RIGID_MESH" ++ lit_vs["#version 330".len..];

const lit_inst_vs = lit_inst_vs_head ++ lightbake.vertex_decl ++ lamp_vertex ++ lit_inst_vs_main ++ lightbake.vertex_body ++ lamp_body ++ lit_inst_vs_tail;
const lean_leaf_vs = "#version 330\n#define LEAN_LEAF\n#define LIT_LEAF" ++ lit_inst_vs_head["#version 330".len..] ++ lean_leaf_light ++ lit_inst_vs_main ++ lit_inst_vs_tail;
const lean_leaf_light =
    \\uniform vec4 colDiffuse;
    \\uniform mediump sampler2DShadow shadowMap;
    \\uniform float staticShadow;
    \\uniform vec3 irrSH[9];
    \\uniform vec4 sunLight;
    \\uniform vec4 lightLook;
    \\uniform vec4 pbrLook;
    \\out mediump vec3 leafLight;
    \\#ifndef NO_LAMPS
    \\uniform mediump sampler2D probeMap;
    \\
++ @embedFile("lamppool.glsl") ++
    \\#endif
    \\#ifndef NO_AIR_FOG
    \\uniform float fogDensity;
    \\uniform vec3 fogColor;
    \\uniform vec4 aerial;
    \\out mediump vec4 leafAir;
    \\#endif
    \\float leafSun() {
    \\    if (staticShadow < 0.5 || shadowPos.z >= 1.0) return 1.0;
    \\    vec2 rim = min(shadowPos.xy, 1.0 - shadowPos.xy);
    \\    if (min(rim.x, rim.y) <= 0.0) return 1.0;
    \\    return mix(1.0, textureLod(shadowMap, shadowPos, 0.0), smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\}
    \\void leanLeaf() {
    \\    vec3 b = tint.rgb * colDiffuse.rgb * 0.8;
    \\    vec3 a = b * b * max(b * (0.593 - 0.213 * b) + 0.624, 0.0);
    \\    vec3 n = worldNormal;
    \\    vec3 away = worldPos - viewPos;
    \\    float dist = max(length(away), 0.001);
    \\    vec3 sky = max(irrSH[0] + 0.30 * (irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z), vec3(0.0));
    \\    float ndl = dot(n, sunDir);
    \\    float diffuse = clamp((ndl + 0.15) * (1.2 / 1.15), 0.0, 1.2);
    \\    float back = clamp(dot(away, sunDir) / dist, 0.0, 1.0);
    \\    back *= back;
    \\    vec3 beam = sunLight.rgb * lightLook.y;
    \\    vec3 direct = beam * beam * max(beam * (0.593 - 0.213 * beam) + 0.624, 0.0) * pbrLook.x * leafSun();
    \\    vec3 c = a * (0.65 * sky + direct * (diffuse + a * (((0.08 + 0.08 * step(1.125, lightLook.w)) * back * back + (0.05 + 0.06 * step(1.125, lightLook.w)) * max(-ndl, 0.0)) / max(max(a.r, a.g), max(a.b, 1e-4)))));
    \\    float t = min(min(c.r, min(c.g, c.b)), 0.16);
    \\    float off = t * (0.20 - 0.625 * t);
    \\    float peak = max(c.r, max(c.g, c.b)) - off;
    \\    c -= off;
    \\#ifdef GL_ES
    \\    if (peak >= 0.76) {
    \\        float top = 1.0 - 0.0576 / (peak - 0.52);
    \\#else
    \\    if (peak >= 0.22) {
    \\        float top = 0.22 + 0.78 * (peak - 0.22) / (peak + 0.56);
    \\#endif
    \\        c = mix(c * (top / peak), vec3(top), 1.0 - 1.0 / ((0.15 + pbrLook.z) * (peak - top) + 1.0));
    \\    }
    \\    c = pow(clamp(c, 0.0, 1.0), vec3(0.4545));
    \\#ifndef NO_LAMPS
    \\    vec3 lamp;
    \\    float kind = fixture(worldPos, lamp);
    \\    if (kind > 0.0) {
    \\        float pool = diffusePool(lamp, kind, n);
    \\        vec3 pigment = mix(c, vec3(dot(c, vec3(0.3, 0.5, 0.2))), 0.55);
    \\        vec3 lit = vec3(1.0, 0.49, 0.15) * (0.05 + min(pigment * 4.3, vec3(0.88))) * (1.0 - min(c * 0.82, vec3(0.55)));
    \\        c = c * (1.0 - min(pool * lampGrid.w, 1.0) * vec3(0.0, 0.10, 0.48)) + lit * pool * lampGrid.w;
    \\    }
    \\#endif
    \\    leafLight = c * 1.25;
    \\#ifndef NO_AIR_FOG
    \\    leafAir = vec4(fogColor, 0.0);
    \\    if (dist > sunLight.w) {
    \\        float h = 0.5 * (worldPos.y + viewPos.y) - aerial.x;
    \\        float dens = fogDensity * 0.55 * (0.55 + 1.6 * exp(-max(h, 0.0) * aerial.y));
    \\        leafAir.rgb += sunLight.rgb * (back * back) * aerial.z;
    \\        leafAir.a = min(1.0 - exp(-(dist - sunLight.w) * dens), 0.95);
    \\    }
    \\#endif
    \\}
    \\
;
const lit_inst_vs_head =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\in vec2 vertexTexCoord;
    \\#ifdef SINGLE_WALL
    \\uniform highp mat4 matModel;
    \\#define instanceTransform matModel
    \\#else
    \\in mat4 instanceTransform;
    \\#endif
    \\flat out mediump float propCoverage;
    \\uniform mat4 mvp;
    \\uniform float sway;
    \\uniform float swayTime;
    \\uniform highp vec4 grassContact;
    \\uniform highp mat4 lightVP;
    \\uniform highp vec4 shadowBias;
    \\uniform highp mat4 dynVP;
    \\uniform highp vec4 dynBias;
    \\uniform mediump vec3 sunDir;
    \\uniform sampler2D aoMap;
    \\uniform highp vec4 aoXf;
    \\#ifdef LEAN_LEAF
    \\highp vec3 shadowPos;
    \\highp vec3 dynPos;
    \\vec3 worldPos;
    \\vec3 worldNormal;
    \\vec2 propData;
    \\vec4 tint;
    \\#else
    \\out highp vec3 shadowPos;
    \\out highp vec3 dynPos;
    \\out vec3 worldPos;
    \\out vec3 worldNormal;
    \\#ifndef WALL_VERTEX
    \\out vec2 propData; // height and window illumination
    \\#endif
    \\centroid out vec4 tint;
    \\#endif
    \\centroid out highp vec2 uv;
    \\uniform highp vec3 viewPos;
    \\#ifdef WALL_VERTEX
    \\uniform mediump vec3 irrSH[9];
    \\uniform mediump vec4 skyLook;
    \\uniform highp vec3 groundXf;
    \\uniform highp sampler2D skyBase;
    \\uniform highp sampler3D skyVol;
    \\uniform mediump vec4 skyResponse;
    \\uniform highp vec4 lampGrid;
    \\// Carry sky visibility with the irradiance. wallBrdf packs the direct
    \\// and sky lobes, window mask and height into the second varying.
    \\out mediump vec4 wallIrr;
    \\out mediump vec4 wallBrdf;
    \\#endif
    \\#ifdef LEAF_VERTEX
    \\uniform vec3 irrSH[9];
    \\uniform vec4 skyLook;
    \\uniform vec3 groundXf;
    \\uniform sampler2D skyBase;
    \\uniform sampler3D skyVol;
    \\uniform vec4 lampGrid;
    \\uniform vec4 sunLight;
    \\uniform float fogDensity;
    \\uniform vec3 fogColor;
    \\uniform vec4 aerial;
    \\out vec4 leafFill;
    \\out vec4 leafTurn;
    \\out vec4 leafAir;
    \\void leafVertex(vec3 wp) {
    \\    vec3 n = worldNormal;
    \\    float seen = 1.0;
    \\    if (groundXf.z >= 0.5) {
    \\        vec3 at = wp + n * skyLook.y;
    \\        vec2 skyUv = (at.xz + groundXf.x) * groundXf.y;
    \\        float height = at.y - textureLod(skyBase, skyUv, 0.0).r;
    \\        vec4 s = textureLod(skyVol, vec3(skyUv, sqrt(clamp(height * 0.03125, 0.0, 1.0))), 0.0);
    \\        seen = mix(1.0, clamp(2.0 * s.r + 3.0 * dot(s.gba - 0.5, n), 0.0, skyLook.w), skyLook.x);
    \\    }
    \\    seen = min(mix(max(seen, 0.0), 1.0, lampGrid.w * 0.36), 1.0);
    \\    vec3 even = irrSH[0] + irrSH[4] * (n.x * n.z) + irrSH[7] * (3.0 * n.y * n.y - 1.0) + irrSH[8] * (n.x * n.x - n.z * n.z);
    \\    leafFill = vec4((even + 0.3 * irrSH[2] * n.y) * (0.65 * seen), seen);
    \\    vec3 away = wp - viewPos;
    \\    float dist = max(length(away), 0.001);
    \\    float toward = dot(away, sunDir) / dist;
    \\    leafTurn = vec4((0.3 * (irrSH[1] * n.x + irrSH[3] * n.z) + irrSH[5] * (n.x * n.y) + irrSH[6] * (n.y * n.z)) * (0.65 * seen), toward);
    \\    leafAir = vec4(fogColor, 0.0);
    \\    if (dist > sunLight.w) {
    \\        float dens = fogDensity * 0.55;
    \\        float cap = 0.85;
    \\        if (aerial.w > 0.5) {
    \\            dens *= 0.55 + 1.6 * exp(-max(0.5 * (wp.y + viewPos.y) - aerial.x, 0.0) * aerial.y);
    \\            cap = 0.95;
    \\            float s = max(toward, 0.0);
    \\            s *= s;
    \\            leafAir.rgb += sunLight.rgb * (s * s) * aerial.z;
    \\        }
    \\        leafAir.a = min(1.0 - exp(-(dist - sunLight.w) * dens), cap);
    \\    }
    \\}
    \\#endif
    \\invariant gl_Position;
    \\
;
const lit_inst_vs_main =
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    propCoverage = instanceTransform[3].w;
    \\    float propHeight = vertexPosition.y * length(instanceTransform[1].xyz);
    \\#ifndef WALL_VERTEX
    \\    propData = vec2(propHeight, 0.0);
    \\#endif
    \\    vec3 wp = mat3(instanceTransform) * vertexPosition + instanceTransform[3].xyz;
    \\#ifndef WALL_VERTEX
    \\    if (sway > 0.0) {
    \\        float bend = min(sway, 1.5) * max(vertexPosition.y - 0.7, 0.0) * 0.0009;
    \\        wp.xz += vec2(sin(swayTime * 0.47 + wp.x * 0.21 + wp.z * 0.17), cos(swayTime * 0.39 + wp.z * 0.19 - wp.x * 0.07)) * bend;
    \\        if (grassContact.w > 0.0) {
    \\            highp vec3 delta = wp - grassContact.xyz;
    \\            float weight = (1.0 - smoothstep(0.008, 0.157, dot(delta.xz, delta.xz))) * grassContact.w;
    \\            float tip = max(propHeight, 0.0) * smoothstep(0.0, 0.10, propHeight);
    \\            wp.xz += delta.xz * (3.0 * tip * weight);
    \\            wp.y -= tip * (0.40 * weight);
    \\        }
    \\    }
    \\#endif
    \\#if !defined(GL_ES) && !defined(WALL_VERTEX)
    \\    if (sway < 0.0) wp += normalize(mat3(instanceTransform) * vertexNormal) * max(-sway * distance(viewPos, wp) - 0.011, 0.0);
    \\#endif
    \\    worldPos = wp;
    \\    worldNormal = normalize(mat3(instanceTransform) * vertexNormal);
    \\#if defined(LIT_LEAF) || !defined(GL_ES)
    \\    if (vertexNormal.y > 1.5) {
    \\        vec3 seat = vec3(vertexNormal.x, 0.0, vertexNormal.z);
    \\        vec3 face = abs(seat.x) > abs(seat.z) ? instanceTransform[2].xyz : instanceTransform[0].xyz;
    \\        vec3 away = normalize(viewPos - wp);
    \\        vec3 crown = mat3(instanceTransform) * seat / length(instanceTransform[1].xyz);
    \\        crown = normalize(vec3(crown.x, 0.0, crown.z) * 0.8 + vec3(away.x, 0.0, away.z) * 0.6 + vec3(0.0, 0.55 * vertexNormal.y - 0.65, 0.0));
    \\        worldNormal = dot(face, away) < 0.0 ? (sway > 0.0 ? vec3(-crown.x, crown.y, -crown.z) : -crown) : crown;
    \\    }
    \\#endif
    \\    vec3 sn = dot(worldNormal, sunDir) < 0.0 ? -worldNormal : worldNormal;
    \\    float slope = 1.0 - abs(dot(worldNormal, sunDir));
    \\    shadowPos = (lightVP * vec4(worldPos + sn * (shadowBias.x + shadowBias.y * slope), 1.0)).xyz * 0.5 + 0.5 - vec3(0.0, 0.0, shadowBias.z);
    \\    dynPos = (dynVP * vec4(worldPos + sn * (dynBias.x + dynBias.y * slope), 1.0)).xyz * 0.5 + 0.5 - vec3(0.0, 0.0, dynBias.z);
    \\
;
const lit_inst_vs_tail =
    \\#ifdef WALL_VERTEX
    \\    mediump vec3 n = worldNormal;
    \\    mediump float wallGi = 1.0;
    \\    if (groundXf.z >= 0.5) {
    \\        highp vec3 skyPos = wp + n * skyLook.y;
    \\        highp vec2 skyUv = (skyPos.xz + groundXf.x) * groundXf.y;
    \\        highp float height = skyPos.y - textureLod(skyBase, skyUv, 0.0).r;
    \\        mediump vec4 s = textureLod(skyVol, vec3(skyUv, sqrt(clamp(height * 0.03125, 0.0, 1.0))), 0.0);
    \\        wallGi = mix(1.0, clamp(2.0 * s.r + 3.0 * dot(s.gba - 0.5, n), 0.0, skyLook.w), skyLook.x);
    \\    }
    \\    mediump vec3 shOdd = irrSH[1]*n.x + irrSH[2]*n.y + irrSH[3]*n.z;
    \\    mediump vec3 shEven = irrSH[0] + irrSH[4]*(n.x*n.z) + irrSH[5]*(n.x*n.y) + irrSH[6]*(n.y*n.z) + irrSH[7]*(3.0*n.y*n.y-1.0) + irrSH[8]*(n.x*n.x-n.z*n.z);
    \\    wallIrr = vec4(max(shEven + shOdd,vec3(0.0)), wallGi);
    \\    mediump vec3 v = normalize(viewPos - wp);
    \\    mediump float ndl = max(dot(n,sunDir),0.0), nv = max(dot(n,v),0.001);
    \\    mediump vec3 h = normalize(sunDir+v);
    \\    mediump float nh = max(dot(n,h),0.0), vh = max(dot(v,h),0.0);
    \\    // Match the wet dielectric response of the static prop shader.
    \\    mediump float wallAo = mix(wallGi, 1.0, lampGrid.w * 0.36);
    \\    mediump float damp = skyResponse.w * (0.13 + 0.87 * max(0.0,n.y)) * min(wallAo, 1.0);
    \\    mediump float rough = 0.9 * (1.0 - 0.23 * damp);
    \\    mediump float a = rough * rough;
    \\    mediump float vis2 = 0.5 / max(mix(2.0*ndl*nv,ndl+nv,a),0.0001);
    \\    mediump float fh = 1.0-vh, fh2=fh*fh;
    \\    mediump float fs = 0.04 + 0.96*(fh2*fh2*fh);
    \\    mediump vec4 r = rough*vec4(-1.0,-0.0275,-0.572,0.022)+vec4(1.0,0.0425,1.04,-0.04);
    \\    mediump float a004 = min(r.x*r.x, exp2(-9.28*nv))*r.x+r.y;
    \\    mediump vec2 ab = vec2(-1.04,1.04)*a004+r.zw;
    \\    mediump vec3 nxh = cross(n,h);
    \\    mediump float ah = nh*a, k=min(a/(dot(nxh,nxh)+ah*ah),453.5);
    \\    mediump float direct = fs * min(k*(k*0.31831)*vis2,64.0)*3.14159*ndl;
    \\    wallBrdf = vec4(direct,0.04*ab.x+ab.y,0.0,propHeight);
    \\#endif
    \\    tint = vertexColor;
    \\#if !defined(GL_ES) && !defined(FLORA) && !defined(WALL_VERTEX)
    \\    if (sway >= 0.75 && sway <= 1.05) {
    \\        float plant = fract(dot(instanceTransform[3].xz, vec2(0.4137, 0.7253))) - 0.5;
    \\        tint.rgb *= 1.0 + plant * vec3(0.12, 0.07, -0.04);
    \\    }
    \\#endif
    \\#ifdef WALL_VERTEX
    \\    // Suburb walls use material layers. Untinted instances have a zero mask.
    \\    {
    \\        float rows = instanceTransform[0].w != 0.0 || instanceTransform[2].w < -1.0 ? instanceTransform[2].w : -1.0;
    \\#else
    \\    if (instanceTransform[0].w != 0.0 || instanceTransform[2].w < -1.0) {
    \\        float rows = instanceTransform[2].w;
    \\#endif
    \\        int pane = -1;
    \\        if (rows < -2.0) {
    \\            pane = int(-rows - 3.0);
    \\            rows = 1024.0 / 192.0;
    \\        }
    \\        int cell;
    \\        if (rows >= 0.0) {
    \\            float cols = rows == 0.0 ? 8.0 : 4.0;
    \\            int col = int(clamp(uv.x * cols, 0.0, cols - 1.0));
    \\            int row = int(clamp(uv.y * (rows == 0.0 ? 4.0 : rows), 0.0, 7.0));
    \\            cell = col < 4 ? col + 4 * row : 31;
    \\        } else if (rows > -1.9) {
    \\            if (vertexColor.a > 0.97 && vertexColor.a < 0.975 && rows < -1.0) {
    \\                int shop = int(-16.0 * rows - 16.5);
    \\                uv += vec2(float(shop & 1) * 0.5, float(shop >> 1) * 0.2421875);
    \\            }
    \\            int layer = int(vertexColor.a * 64.0 + 0.5);
    \\            cell = (layer & 1) == 0 && layer < 64 ? layer / 2 : 31;
    \\        } else {
    \\            // The shops atlas places opaque panels between the glazing and trim.
    \\            cell = uv.y >= 160.0 / 512.0 && uv.y < 256.0 / 512.0 ? 0 : 31;
    \\        }
    \\#ifndef GL_ES
    \\        bool paneHit = pane == 31 ? (vertexColor.a > 0.97 && vertexColor.a < 0.975) : cell == pane;
    \\#else
    \\        bool paneHit = cell == pane;
    \\#endif
    \\        if (paneHit) {
    \\            float room = fract(dot(instanceTransform[3].xz,vec2(0.437,0.783)));
    \\#ifdef WALL_VERTEX
    \\            wallBrdf.z = smoothstep(0.22,0.69,room);
    \\#else
    \\            propData.y = smoothstep(0.22,0.69,room);
    \\#endif
    \\        }
    \\        if (((uint(instanceTransform[1].w) >> uint(cell)) & 1u) != 0u) {
    \\            tint.rgb *= vec3(1.0) + instanceTransform[0].w * vec3(1.0, 0.48, -0.26);
    \\        }
    \\    }
    \\    int glassLayer = int(vertexColor.a * 64.0 + 0.5);
    \\    if (vertexColor.a > 0.97 ? vertexColor.a < 0.975 : glassLayer == 5 || glassLayer == 16 || glassLayer == 18 || glassLayer == 20) {
    \\        vec3 toEye = normalize(viewPos - wp);
    \\        float facing = max(dot(worldNormal, toEye), 0.0);
    \\        float edge = 1.0 - facing;
    \\        float edge2 = edge * edge;
    \\        float sky = (0.071 + 0.29 * edge2 * edge2 * edge) * mix(0.45, 1.18, smoothstep(-0.1, 0.6, 2.0 * facing * worldNormal.y - toEye.y));
    \\        bool shop = vertexColor.a > 0.97 && instanceTransform[2].w < -1.0 && instanceTransform[2].w > -1.9;
    \\        bool cloth = shop && vertexTexCoord.y > 0.1668;
    \\        bool shutter = shop && !cloth && uv.x - vertexTexCoord.x > 0.25 && uv.y - vertexTexCoord.y > 0.7;
    \\        float drop = vertexTexCoord.y < 0.2025 ? (vertexTexCoord.y - 0.167) * 28.6 : (vertexTexCoord.y - 0.203) * 25.6;
    \\        float spill = mix(0.35, 1.0, clamp(drop, 0.0, 1.0));
    \\#ifdef WALL_VERTEX
    \\        if (cloth) {
    \\            wallIrr.rgb += vec3(0.30, 0.21, 0.13) * (spill * lampGrid.w);
    \\        } else if (!shutter) {
    \\            wallBrdf.y += sky * min(wallGi * wallGi, 1.0);
    \\            wallIrr.rgb *= vec3(0.86, 0.95, 1.08);
    \\            if (shop) wallIrr.rgb += max(0.9 * lampGrid.w, 0.35);
    \\        }
    \\#elif !defined(GL_ES)
    \\        if (cloth) propData.y = -4.0 - 4.0 * spill;
    \\        else if (shop && !shutter) propData.y = -2.0 - sky;
    \\        else if (!shop && propData.y == 0.0) propData.y = -sky;
    \\#endif
    \\    }
    \\#if !defined(WALL_VERTEX) && !defined(GL_ES)
    \\    if (instanceTransform[2].w <= -1.0 && instanceTransform[2].w > -1.9) {
    \\        uint paint = uint(instanceTransform[1].w);
    \\        bool panel = glassLayer == 45;
    \\        if ((((paint >> 22u) & 1u) != 0u && (panel || glassLayer == 4 || glassLayer == 39 || glassLayer == 60)) || (((paint >> 23u) & 1u) != 0u && panel)) tint.rgb *= vec3(0.67, 0.675, 0.585);
    \\        if (panel && ((paint >> 21u) & 1u) != 0u) tint.a = 4.0 / 64.0;
    \\        if (glassLayer == 41 && ((paint >> 21u) & 1u) != 0u) propData.y = -10.0;
    \\    }
    \\    if (glassLayer == 37 && instanceTransform[2].w <= -1.0 && instanceTransform[2].w > -1.9 && ((uint(instanceTransform[1].w) >> 21u) & 1u) != 0u) propData.y = -9.0;
    \\    if (glassLayer == 44 && instanceTransform[2].w < -1.0 && instanceTransform[2].w > -1.9 && ((uint(instanceTransform[1].w) >> 21u) & 1u) != 0u) {
    \\        tint.a = 46.0 / 64.0;
    \\        if (int(-16.0 * instanceTransform[2].w - 16.5) == 7) wp = instanceTransform[3].xyz;
    \\    }
    \\#endif
    \\#ifdef LEAN_LEAF
    \\    leanLeaf();
    \\#endif
    \\#ifdef LEAF_VERTEX
    \\    leafVertex(wp);
    \\#endif
    \\    gl_Position = mvp * vec4(wp, 1.0);
    \\}
;

const depth_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\uniform mat4 mvp;
    \\out vec2 uv;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const depth_inst_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in mat4 instanceTransform;
    \\uniform mat4 mvp;
    \\out vec2 uv;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    vec3 wp = mat3(instanceTransform) * vertexPosition + instanceTransform[3].xyz;
    \\    gl_Position = mvp * vec4(wp, 1.0);
    \\}
;

const depth_skin_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexBoneIndices;
    \\in vec4 vertexBoneWeights;
    \\uniform mat4 mvp;
    \\uniform mat4 boneMatrices[56];
    \\out vec2 uv;
    \\void main() {
    \\    mat4 s = boneMatrices[int(vertexBoneIndices.x)] * vertexBoneWeights.x
    \\        + boneMatrices[int(vertexBoneIndices.y)] * vertexBoneWeights.y
    \\        + boneMatrices[int(vertexBoneIndices.z)] * vertexBoneWeights.z
    \\        + boneMatrices[int(vertexBoneIndices.w)] * vertexBoneWeights.w;
    \\    uv = vertexTexCoord;
    \\    gl_Position = mvp * (s * vec4(vertexPosition, 1.0));
    \\}
;

const depth_fs =
    \\#version 330
    \\in vec2 uv;
    \\uniform sampler2D texture0;
    \\uniform vec4 colDiffuse;
    \\out vec4 finalColor;
    \\void main() {
    \\    if (texture(texture0, uv).a * colDiffuse.a < 0.45) discard;
    \\    finalColor = vec4(1.0);
    \\}
;

// The last affine matrix component is free in the lit instance path.
// A negative value draws the complementary pixels of a distant card.
// Keep the depth prepass and single-pass cutouts on the same screen mask.
const prop_coverage_fs =
    \\flat in mediump float propCoverage;
    \\bool covered() {
    \\    if (propCoverage == 1.0) return true;
    \\    // Stratify each 2x2 tile but vary its phase to avoid diagonal bands.
    \\    highp uvec2 p = uvec2(gl_FragCoord.xy);
    \\    highp uint h = (p.x >> 1u) * 1597334677u + (p.y >> 1u) * 3812015801u;
    \\    h = (h ^ (h >> 16u)) * 2246822519u;
    \\    highp uint cell = ((p.x ^ p.y) & 1u) * 2u + (p.y & 1u);
    \\    highp float n = float(((h >> 24u) ^ (cell << 6u))) * (1.0 / 256.0);
    \\    return propCoverage < 0.0 ? n >= -propCoverage : n < propCoverage;
    \\}
    \\
;

const prepass_body =
    \\centroid in highp vec2 uv;
    \\uniform sampler2D texture0;
    \\uniform vec4 colDiffuse;
    \\out vec4 finalColor;
    \\void main() {
    \\    if (texture(texture0, uv).a * colDiffuse.a < 0.45) discard;
    \\#ifdef LOD_FADE
    \\    if (!covered()) discard;
    \\#endif
    \\    finalColor = vec4(1.0);
    \\}
;

const screen_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\void main() {
    \\    gl_Position = vec4(vertexPosition.xy, 0.0, 1.0);
    \\}
;

const sift_fs =
    \\#version 330
    \\uniform highp sampler2D texture0;
    \\uniform highp vec3 rule;
    \\out vec4 finalColor;
    \\highp float pair(highp ivec2 a, highp ivec2 b, highp ivec2 last) {
    \\    return 0.5 * (texelFetch(texture0, clamp(a, ivec2(0), last), 0).r + texelFetch(texture0, clamp(b, ivec2(0), last), 0).r);
    \\}
    \\void main() {
    \\    highp ivec2 at = ivec2(gl_FragCoord.xy) * 2;
    \\    highp ivec2 last = textureSize(texture0, 0) - 1;
    \\    highp vec4 d = vec4(texelFetch(texture0, at, 0).r, texelFetch(texture0, at + ivec2(1, 0), 0).r, texelFetch(texture0, at + ivec2(0, 1), 0).r, texelFetch(texture0, at + 1, 0).r);
    \\    highp vec2 lo = min(d.xy, d.zw);
    \\    highp vec2 hi = max(d.xy, d.zw);
    \\    highp float back = max(hi.x, hi.y);
    \\    highp float front = min(lo.x, lo.y);
    \\    highp vec2 near = 0.5 * vec2(d.x + d.z, d.x + d.y);
    \\    highp vec2 far = 0.5 * vec2(d.y + d.w, d.z + d.w);
    \\    highp vec2 before = vec2(pair(at + ivec2(-1, 0), at + ivec2(-1, 1), last), pair(at + ivec2(0, -1), at + ivec2(1, -1), last));
    \\    highp vec2 after = vec2(pair(at + ivec2(2, 0), at + ivec2(2, 1), last), pair(at + ivec2(0, 2), at + ivec2(1, 2), last));
    \\    highp vec2 slope = far - near;
    \\    highp vec2 bend = min(abs(near - before - slope), abs(after - far - slope));
    \\    bool even = all(lessThan(bend, rule.z + 0.3 * abs(slope)));
    \\    if (even || back - front < rule.x) front = 0.5 * (near.x + far.x);
    \\    else if (dot(step(d, vec4(front + rule.x)), vec4(1.0)) < 2.0) front = back;
    \\    float solid = 0.0;
    \\    for (int i = 0; i < 36 && solid < rule.y; i++) {
    \\        highp ivec2 to = at + ivec2(i % 6, i / 6) * 2 - 5;
    \\        solid += step(texelFetch(texture0, clamp(to, ivec2(0), last), 0).r, front + rule.x);
    \\    }
    \\    gl_FragDepth = solid < rule.y ? back : front;
    \\    finalColor = vec4(1.0);
    \\}
;

const opaque_depth_fs =
    \\#version 330
    \\void main() {}
;

const prepass_fs = "#version 330\n#define LOD_FADE\n" ++ prop_coverage_fs ++ prepass_body;
const prepass_full_fs = "#version 330\n" ++ prepass_body;

const common_fs =
    \\const float PI = 3.14159265;
    \\uniform sampler2D envMap;
    \\uniform float envScale;
    \\uniform float exposure;
    \\uniform vec3 gradeTint;
    \\uniform float gradeSat;
    \\uniform float postFx;
    \\uniform vec3 fogColor;
    \\float dhash(vec2 p) {
    \\    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
    \\}
    \\float dnoise(vec2 p) {
    \\    vec2 i = floor(p);
    \\    vec2 f = fract(p);
    \\    vec2 u = f * f * (3.0 - 2.0 * f);
    \\    return mix(mix(dhash(i), dhash(i + vec2(1.0, 0.0)), u.x), mix(dhash(i + vec2(0.0, 1.0)), dhash(i + vec2(1.0, 1.0)), u.x), u.y);
    \\}
    \\vec2 dirUV(vec3 d) {
    \\    return vec2(atan(d.z, d.x) / (2.0 * PI) + 0.5, acos(clamp(d.y, -1.0, 1.0)) / PI);
    \\}
    \\vec3 env(vec3 d, float lod) {
    \\    d = normalize(d);
    \\    vec3 sky = textureLod(envMap, dirUV(vec3(d.x, max(d.y, 0.02), d.z)), lod).rgb * envScale;
    \\    vec3 ground = vec3(0.42, 0.38, 0.30) * envScale * 0.5;
    \\    return mix(ground, sky, smoothstep(-0.12, 0.04, d.y));
    \\}
    \\vec3 gradeMapped(vec3 c) {
    \\    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    \\    float chroma = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    \\    c = mix(vec3(l), c, gradeSat + (1.0 - chroma) * 0.12);
    \\    c *= mix(vec3(0.99, 0.995, 1.012), vec3(1.01, 1.0, 0.988), smoothstep(0.12, 0.7, l));
    \\    c = mix(c, c * c * (3.0 - 2.0 * c), 0.3);
    \\    c = max(c - 0.018, 0.0) * 1.018;
    \\    c *= gradeTint;
    \\    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    \\}
    \\vec3 grade(vec3 c) {
    \\    if (postFx > 0.5) return c;
    \\    c *= exposure;
    \\    return gradeMapped(clamp((c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14), 0.0, 1.0));
    \\}
    \\
;

const road_motion = if (assets.mobile) "" else
    \\uniform highp vec2 roadMotion;
    \\uniform highp vec4 roadAnchor;
    \\uniform sampler2D streakLib;
    \\float roadGrain(highp vec2 p, float scale, float slice) {
    \\    highp vec2 dx = dFdx(p);
    \\    highp vec2 dy = dFdy(p);
    \\    float still = texture(matLib, vec3(p * scale, slice)).r;
    \\    float run = length(roadMotion);
    \\    if (run < 0.02) return still;
    \\    highp vec2 along = roadMotion / run;
    \\    highp vec2 side = vec2(-along.y, along.x);
    \\    highp float thin = max(length(vec2(dot(side, dx), dot(side, dy))), 1e-5);
    \\    float own = length(vec2(dot(along, dx), dot(along, dy)));
    \\    float reach = min(run, thin * 40.0);
    \\    if (reach < own) return still;
    \\    highp vec2 q = p - roadAnchor.xy;
    \\    highp vec2 at = (vec2(dot(along, q), dot(side, q)) + roadAnchor.zw) * scale;
    \\    float streak = textureLod(streakLib, at, log2(thin * scale * 512.0)).r;
    \\    return mix(still, streak, smoothstep(0.15, 0.8, run) * 0.85);
    \\}
    \\
;

const road_grain = if (assets.mobile)
    \\            float aggregate = texture(matLib, vec3(worldPos.xz * mix(0.72, 0.64, frontier), mix(47.0, 42.0, frontier))).r - 0.5;
    \\
else
    \\            float aggregate = roadGrain(worldPos.xz, mix(0.72, 0.64, frontier), mix(47.0, 42.0, frontier)) - 0.5;
    \\
;

const lit_fs_head =
    \\#version 330
    \\#ifndef HELD_SUN
    \\in vec3 worldPos;
    \\#endif
    \\in vec3 worldNormal;
    \\#if defined(FLAT_STRUCTURE) || defined(ROADSIDE)
    \\#define CHUNK_LIT
    \\#endif
    \\#ifdef FLAT_STRUCTURE
    \\flat in mediump vec4 streetLight;
    \\#endif
    \\centroid in vec4 tint;
    \\#ifdef ACTOR
    \\in highp vec2 uv;
    \\#else
    \\centroid in highp vec2 uv;
    \\#endif
    \\#ifdef WALL_VERTEX
    \\in mediump vec4 wallIrr;
    \\in mediump vec4 wallBrdf;
    \\#define propData wallBrdf.wz
    \\#elif defined(HELD_SUN)
    \\const vec2 propData = vec2(10.0, 0.0);
    \\#else
    \\in vec2 propData;
    \\#endif
    \\uniform sampler2D texture0;
    \\uniform sampler2D normalMap;
    \\#ifdef BAKED_PROPS
    \\#if defined(UNLAYERED_PROP) || defined(ARCH_NORMAL)
    \\const bool hasNormalMap = true;
    \\#else
    \\uniform bool hasNormalMap;
    \\#endif
    \\#endif
    \\uniform vec4 colDiffuse;
    \\#ifdef PROP_TAG
    \\const float diffuseTag = PROP_TAG / 255.0;
    \\#else
    \\#define diffuseTag colDiffuse.a
    \\#endif
    \\#ifdef HELD_SUN
    \\const highp vec3 shadowPos = vec3(0.0);
    \\const highp vec3 dynPos = vec3(0.0);
    \\in mediump vec3 toEye;
    \\flat in mediump float heldSun;
    \\#ifdef VIEWMODEL_GUN
    \\flat in mediump vec3 faceU;
    \\flat in mediump vec3 faceV;
    \\#endif
    \\#else
    \\in highp vec3 shadowPos;
    \\in highp vec3 dynPos;
    \\#endif
    \\uniform mediump sampler2DShadow shadowMap;
    \\uniform highp mat4 lightVP;
    \\uniform vec3 ambSky;
    \\uniform vec3 ambGround;
    \\uniform vec3 shadeTint;
    \\uniform highp vec4 shadowBias;
    \\uniform mediump sampler2DShadow dynMap;
    \\uniform highp mat4 dynVP;
    \\uniform highp vec4 dynBias;
    \\uniform highp mat4 carVP;
    \\uniform highp vec4 carBias;
    \\uniform highp vec4 shadowAtlas;
    \\uniform highp vec4 dynRect;
    \\uniform vec3 shadeFill;
    \\#if defined(RACE_SURFACE) || defined(FLAT_STRUCTURE) || defined(ROADSIDE)
    \\const float detail = 5.0;
    \\#else
    \\uniform float detail;
    \\#endif
    \\uniform vec3 sunDir;
    \\uniform vec3 sunColor;
    \\uniform vec3 viewPos;
    \\#ifdef GROUND_PAGE
    \\uniform highp float pageDistance;
    \\#define viewPos (worldPos + vec3(0.0, pageDistance, 0.0))
    \\#endif
    \\#ifdef HELD_SUN
    \\#define worldPos (viewPos - toEye)
    \\#endif
    \\#if defined(RACE_SURFACE) || defined(FLAT_STRUCTURE) || defined(ROADSIDE)
    \\const float roughness = 1.0;
    \\const float metallic = 0.0;
    \\#elif defined(LIT_LEAF) || defined(LIT_PROP)
    \\const float roughness = 0.9;
    \\const float metallic = 0.0;
    \\#else
    \\uniform float roughness;
    \\uniform float metallic;
    \\#endif
    \\uniform float fogDensity;
    \\uniform float shadowTexel;
    \\#if defined(LIT_TERRAIN) || defined(LIT_SOLID) || defined(LIT_LEAF) || defined(LIT_PROP) || defined(VIEWMODEL_GUN) || defined(HAND_SKIN) || defined(ACTOR)
    \\const float glassAlpha = 0.0;
    \\const float sheen = 0.0;
    \\#ifdef PACKED_VIEW
    \\const float gunMr = 1.0;
    \\#elif defined(VIEWMODEL_GUN)
    \\uniform float gunMr;
    \\#else
    \\const float gunMr = 0.0;
    \\#endif
    \\#elif defined(PROP_FIXED)
    \\uniform float glassAlpha;
    \\const float sheen = 0.0;
    \\const float gunMr = 0.0;
    \\#else
    \\uniform float glassAlpha;
    \\uniform float sheen;
    \\uniform float gunMr;
    \\#endif
    \\#ifdef MAP_CONST
    \\const float prism = MAP_PRISM;
    \\const float courtyard = MAP_COURTYARD;
    \\#else
    \\uniform float prism;
    \\uniform float courtyard;
    \\#endif
    \\uniform sampler2D mtex3;
    \\uniform float matOn;
    \\uniform float matId;
    \\uniform sampler2D groundMap;
    \\uniform vec4 sunLight;
    \\uniform vec4 skyFill;
    \\uniform vec4 groundFill;
    \\
    \\uniform sampler2D groundDetail;
    \\uniform mediump sampler2DArray terrainLib;
    \\uniform vec4 terrainPick;
    \\uniform vec4 terrainLook;
    \\#ifdef MAP_CONST
    \\const vec4 terrainNormal = MAP_NORMAL;
    \\#else
    \\uniform vec4 terrainNormal;
    \\#endif
    \\uniform vec4 terrainMean[5];
    \\uniform vec4 terrainPickMean[5];
    \\#ifdef MAP_CONST
    \\const vec4 terrainSnow = MAP_SNOW;
    \\const vec4 terrainPave = MAP_PAVE;
    \\const vec4 terrainEven = MAP_EVEN;
    \\#else
    \\uniform vec4 terrainSnow;
    \\uniform vec4 terrainPave;
    \\uniform vec4 terrainEven;
    \\#endif
    \\uniform vec4 terrainScree;
    \\uniform vec3 groundXf;
    \\#ifdef FRONTIER_STATIC_ROCK
    \\const bool sedimentContact = true;
    \\#else
    \\#ifdef PROP_TAG
    \\const bool sedimentContact = false;
    \\#else
    \\uniform bool sedimentContact;
    \\#endif
    \\#endif
    \\#ifdef MAP_DRY
    \\const highp vec4 sea = vec4(0.0);
    \\#else
    \\uniform highp vec4 sea;
    \\#endif
    \\#ifdef PROP_BARE
    \\const float layered = 0.0;
    \\#else
    \\uniform float layered;
    \\#endif
    \\uniform float uvScale;
    \\uniform float layerContrast;
    \\uniform float layerMacro;
    \\uniform float staticShadow;
    \\uniform highp vec2 shadowFar;
    \\uniform int fxBits;
    \\uniform mediump sampler2DArray matLib;
    \\#if !defined(GL_ES) && !defined(NO_DRESS) && (defined(PROP_FIXED) || defined(LIT_PROP)) && !defined(LIT_LEAF) && !defined(WALL_VERTEX)
    \\#define DRESSED
    \\uniform sampler2DArray surfaces;
    \\const vec4 stuffs[16] = vec4[16](
    \\    vec4(0.0, 1.0, 0.90, 0.0),
    \\    vec4(6.0, 1.2, 0.40, 0.80),
    \\    vec4(7.0, 0.9, 0.82, 0.05),
    \\    vec4(5.0, 1.4, 0.44, 0.06),
    \\    vec4(4.0, 0.9, 0.52, 0.0),
    \\    vec4(3.0, 0.9, 0.93, 0.0),
    \\    vec4(2.0, 1.2, 0.92, 0.0),
    \\    vec4(0.0, 1.0, 0.24, 0.0),
    \\    vec4(0.0, 1.6, 0.90, 0.0),
    \\    vec4(1.0, 1.6, 0.86, 0.0),
    \\    vec4(8.0, 0.9, 0.74, 0.0),
    \\    vec4(9.0, 0.24, 0.93, 0.0),
    \\    vec4(10.0, 0.5, 0.82, 0.0),
    \\    vec4(11.0, 1.6, 0.78, 0.0),
    \\    vec4(3.0, 0.9, 0.93, 0.0),
    \\    vec4(4.0, 0.9, 0.52, 0.0));
    \\vec4 dress(vec4 kind, highp vec2 at, highp vec2 dx, highp vec2 dy, highp float metres) {
    \\    highp float scale = exp2(floor(metres)) / kind.y;
    \\    vec4 near = textureGrad(surfaces, vec3(at * scale, kind.x), dx * scale, dy * scale);
    \\    float turnover = smoothstep(0.88, 1.0, fract(metres));
    \\    if (turnover > 0.0) near = mix(near, textureGrad(surfaces, vec3(at * scale * 2.0, kind.x), dx * scale * 2.0, dy * scale * 2.0), turnover);
    \\    return near * 2.0 - 1.0;
    \\}
    \\#endif
    \\
++ road_motion ++
    \\uniform sampler2D partMask;
    \\uniform vec4 partTint[3];
    \\uniform vec3 partMean;
    \\uniform float tinted;
    \\#if defined(LIT_TERRAIN) || defined(LIT_SOLID) || defined(VIEWMODEL_GUN)
    \\const float skinned = 0.0;
    \\const float sway = 0.0;
    \\#elif defined(LIT_LEAF)
    \\const float skinned = 0.0;
    \\const float sway = 1.0;
    \\#elif defined(LIT_PROP)
    \\const float skinned = 0.0;
    \\#ifdef STATIC_PROP
    \\const float sway = 0.0;
    \\#else
    \\uniform highp float sway;
    \\#endif
    \\#elif defined(HAND_SKIN) || defined(ACTOR)
    \\const float skinned = 1.0;
    \\const float sway = 0.0;
    \\#elif defined(PROP_FIXED)
    \\const float skinned = 0.0;
    \\#ifdef PROP_RIGID
    \\const float sway = 0.0;
    \\#else
    \\uniform highp float sway;
    \\#endif
    \\#else
    \\uniform highp float skinned;
    \\uniform highp float sway;
    \\#endif
    \\uniform vec3 irrSH[9];
    \\uniform vec3 irrDown;
    \\#if defined(SPARE) && defined(MAP_CONST) && defined(MAP_GRAIN)
    \\const float roughEnv = MAP_ROUGH;
    \\const float envDesat = MAP_DESAT;
    \\const vec3 wallGrain = MAP_GRAIN;
    \\#else
    \\uniform float roughEnv;
    \\uniform float envDesat;
    \\uniform vec3 wallGrain;
    \\#endif
    \\uniform vec4 mapGrade;
    \\#ifndef GL_ES
    \\#ifdef SPARE
    \\const float fullGrain = 0.0;
    \\#else
    \\uniform float fullGrain;
    \\#endif
    \\#endif
    \\uniform float roadGloss;
    \\uniform vec4 skyResponse;
    \\#ifdef INDOOR_FLAG
    \\uniform float indoor;
    \\#endif
    \\#ifdef NO_RAIN
    \\#define RAIN_AMOUNT 0.0
    \\#elif defined(FULL_RAIN)
    \\#define RAIN_AMOUNT 1.0
    \\#else
    \\#define RAIN_AMOUNT skyResponse.w
    \\#endif
    \\uniform vec4 reflectedAir;
    \\float roadSheen = 0.0;
    \\float matteAsphalt = 0.0;
    \\float roadShade = 0.0;
    \\float wetRoad = 0.0;
    \\float asphaltReflectionCap = 0.90;
    \\#define ROAD_GREY 0.72
    \\float roadGrey = 0.0;
    \\float lampFace = 0.0;
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE)
    \\vec3 roadGlow = vec3(0.0);
    \\#ifndef GL_ES
    \\float roadHood = 0.0;
    \\#endif
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\float roadFilm = 0.0;
    \\#endif
    \\#endif
    \\#ifndef GL_ES
    \\vec3 paneSky = vec3(0.0);
    \\#endif
    \\uniform vec4 lightLook;
    \\uniform vec2 toneLook;
    \\uniform vec4 pbrLook;
    \\#if defined(LIT_TERRAIN) || defined(LIT_SOLID) || defined(LIT_LEAF) || defined(LIT_PROP) || defined(HAND_SKIN) || defined(ACTOR) || defined(PROP_FIXED)
    \\const vec3 emissive = vec3(0.0);
    \\#else
    \\uniform vec3 emissive;
    \\#endif
    \\uniform sampler2D emissionMap;
    \\uniform sampler2D envMap;
    \\uniform float envYaw;
    \\uniform sampler2D probeMap;
    \\uniform float probeOn;
    \\#ifdef NO_PBR_VIEW
    \\const int pbrView = 0;
    \\#else
    \\uniform int pbrView;
    \\#endif
    \\
;

const light_functions =
    \\vec3 toLinear(vec3 c) {
    \\#if defined(TERRAIN_BAKE) || (defined(LIT_LEAF) && !defined(RACE_LEAF))
    \\    return pow(max(c, vec3(0.0)), vec3(2.2));
    \\#elif defined(LIT_PROP) || defined(RACE_LEAF)
    \\    return c * c * max(c * (0.593 - 0.213 * c) + 0.624, 0.0);
    \\#else
    \\    return max(c * (c * (c * (0.593 - 0.213 * c) + 0.6263) - 0.0028), 0.0);
    \\#endif
    \\}
    \\vec3 toDisplay(vec3 c) {
    \\    return pow(clamp(c, 0.0, 1.0), vec3(0.4545));
    \\}
    \\vec3 mapLook(vec3 c) {
    \\#ifdef GRADE_BLACK_ONLY
    \\    return clamp((c - mapGrade.z) / (1.0 - mapGrade.z), 0.0, 1.0);
    \\#else
    \\    c = mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, mapGrade.y);
    \\    c = clamp(c, 0.0, 1.0);
    \\    c = mix(c, c * c * (3.0 - 2.0 * c), mapGrade.x);
    \\    c = max(c - mapGrade.z, 0.0) / (1.0 - mapGrade.z);
    \\    float vivid = (max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))) / (max(c.r, max(c.g, c.b)) + 0.02);
    \\    float excess = max(vivid - 0.4, 0.0) / max(vivid, 0.01) * smoothstep(-0.02, 0.16, c.r - c.b) * mapGrade.w;
    \\    c = mix(c, vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), excess);
    \\    return c;
    \\#endif
    \\}
    \\vec3 toneLinear(vec3 c, float toeSat) {
    \\    c = max(c, vec3(0.0));
    \\    float lo = min(c.r, min(c.g, c.b));
    \\    float hi = max(c.r, max(c.g, c.b));
    \\    float ih = 1.0 / (hi + 1e-4);
    \\    float t = min(lo, 0.16);
    \\    float off = t * (0.20 - 0.625 * t);
    \\    float ko = off * (toeSat - toeSat * lo * ih);
    \\    c = c * (1.0 + ko * ih) - (off + ko);
    \\    float peak = hi - off;
    \\#ifdef GL_ES
    \\    if (peak < 0.76) return c;
    \\    float top = 1.0 - 0.0576 / (peak - 0.52);
    \\#else
    \\    if (peak < 0.22) return c;
    \\    float top = 0.22 + 0.78 * (peak - 0.22) / (peak + 0.56);
    \\#endif
    \\    c *= top / peak;
    \\#ifdef CHUNK_LIT
    \\    return mix(vec3(top), c, 1.0 / ((0.15 + pbrLook.z) * (peak - top) + 1.0));
    \\#else
    \\    return mix(c, vec3(top), 1.0 - 1.0 / ((0.15 + pbrLook.z) * (peak - top) + 1.0));
    \\#endif
    \\}
    \\// Haze is applied after tone mapping. Dry scenes can share the same
    \\// display volume regardless of the amount of aerial fog.
    \\#if defined(MOBILE_ENV) && (defined(NO_AIR_FOG) || defined(NO_RAIN)) && !defined(ANALYTIC_TONE) && (defined(PACKED_VIEW) || defined(HAND_SKIN) || defined(ACTOR) || defined(WALL_VERTEX) || defined(CHUNK_LIT) || defined(STATIC_PROP))
    \\#define DISPLAY_VOLUME
    \\uniform highp sampler3D displayLut;
    \\#endif
    \\vec3 displayTone(vec3 rgb, float toeSat) {
    \\#ifdef DISPLAY_VOLUME
    \\    // These variants use a fixed toe saturation. Compact the full
    \\    // positive radiance range, including specular highlights.
    \\    vec3 c = clamp(rgb, 0.0, 250.0);
    \\    vec3 coord = c * inversesqrt(max(c * c + 4.0 * c, 6.2e-5)) * (127.0/128.0) + (0.5/128.0);
    \\    return textureLod(displayLut, coord, 0.0).rgb;
    \\#else
    \\    return toDisplay(toneLinear(rgb, toeSat));
    \\#endif
    \\}
    \\#ifdef GRADED_VOLUME
    \\uniform highp sampler3D gradedLut;
    \\uniform int gradedReady;
    \\vec3 finish(vec3 rgb, float toeSat) {
    \\    if (gradedReady == 0) return mapLook(displayTone(rgb, toeSat));
    \\    vec3 c = clamp(rgb, 0.0, 250.0);
    \\    c *= inversesqrt(max(c * c + 4.0 * c, 6.2e-5));
    \\    return textureLod(gradedLut, c * vec3(63.0/64.0, 63.0/64.0, 63.0/128.0) + vec3(0.5/64.0, 0.5/64.0, toeSat > 0.0 ? 0.5/128.0 : 64.5/128.0), 0.0).rgb;
    \\}
    \\#else
    \\vec3 finish(vec3 rgb, float toeSat) {
    \\    return mapLook(displayTone(rgb, toeSat));
    \\}
    \\#endif
    \\vec2 splitSum(float rough, float nv) {
    \\    vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    \\    float a004 = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
    \\    return vec2(-1.04, 1.04) * a004 + r.zw;
    \\}
    \\float ggxD(vec3 n, vec3 h, float nh, float a) {
    \\    float ah = nh * a;
    \\#if defined(STATIC_PROP) && defined(NO_RAIN) && !defined(SURFACE_CLASS)
    \\    // Unit vectors give |N x H|² = 1 - (N.H)². The fixed dry prop
    \\    // roughness is 0.9, well away from the sharp-specular limit.
    \\    float signedNH = dot(n, h);
    \\    float k = min(a / (1.0 - signedNH * signedNH + ah * ah), 453.5);
    \\#else
    \\    vec3 nxh = cross(n, h);
    \\    float k = min(a / (dot(nxh, nxh) + ah * ah), 453.5);
    \\#endif
    \\    return k * (k * 0.31831);
    \\}
    \\vec3 irradiance(vec3 n) {
    \\    vec3 c = irrSH[0] + irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z + irrSH[4] * (n.x * n.z) + irrSH[5] * (n.x * n.y) + irrSH[6] * (n.y * n.z) + irrSH[7] * (3.0 * n.y * n.y - 1.0) + irrSH[8] * (n.x * n.x - n.z * n.z);
    \\    return max(c, vec3(0.0));
    \\}
    \\#ifdef PACKED_VIEW
    \\uniform vec4 heldAir;
    \\#endif
    \\#if defined(PACKED_VIEW) || (defined(HAND_SKIN) && defined(HELD_SUN)) || (defined(MODEST) && defined(LIT_SOLID) && defined(NEON_ROAD) && !defined(TERRAIN_BAKE) && !defined(GL_ES))
    \\#define SKY_VOLUME
    \\uniform mediump sampler3D specVolume;
    \\#endif
    \\#if !defined(GL_ES) && !defined(MOBILE_ENV)
    \\vec3 sceneGloss(vec3 d, float width) {
    \\    float bearing = atan(d.z, d.x == 0.0 && d.z == 0.0 ? 1.0 : d.x);
    \\    vec2 uvP = vec2(bearing * 0.159155 + 0.5, acos(clamp(d.y, -1.0, 1.0)) * 0.31831);
    \\    vec3 scene = toLinear(textureLod(probeMap, uvP, 0.65 + 6.35 * width).rgb);
    \\    float light = dot(scene, vec3(0.2126, 0.7152, 0.0722));
    \\    if (probeOn > 0.0) return mix(scene, vec3(light), envDesat) * pbrLook.w;
    \\    vec3 sky = max(irrSH[0] + irrSH[2] * max(d.y, 0.0), vec3(0.0));
    \\    return sky * (0.18 + 2.5 * light);
    \\}
    \\#endif
    \\vec3 reflectedSky(vec3 d, float rough) {
    \\#if !defined(GL_ES) && !defined(MOBILE_ENV) && (defined(VIEWMODEL_GUN) || defined(HELD_LOOK) || defined(CLASSIC_CAR))
    \\    if (probeOn != 0.0) return sceneGloss(d, rough * rough);
    \\#endif
    \\    float pl = rough * (2.0 - rough);
    \\    // Level pavement reflects the overhead bake camera straight up.
    \\    // Longitude is arbitrary there, but atan(0, 0) can poison the bake.
    \\    float bearing = atan(d.z, d.x == 0.0 && d.z == 0.0 ? 1.0 : d.x);
    \\#if !defined(MOBILE_ENV) && !defined(SKY_VOLUME)
    \\    if (probeOn > 0.5) {
    \\        vec3 pr = toLinear(textureLod(probeMap, vec2(bearing * 0.159155 + 0.5, acos(clamp(d.y, -1.0, 1.0)) * 0.31831), 7.0 * pl).rgb) * pbrLook.w;
    \\        return mix(pr, vec3(dot(pr, vec3(0.2126, 0.7152, 0.0722))), envDesat);
    \\    }
    \\#endif
    \\#ifdef SKY_VOLUME
    \\    vec2 uv = d.xz * (0.4 / max(1.0+d.y,0.8)) + 0.5;
    \\    vec3 spec = textureLod(specVolume,vec3(uv,(16.0*pl+0.5)/17.0),0.0).rgb;
    \\    vec3 reflected = spec*spec*4.0;
    \\#else
    \\    vec2 euv = vec2((bearing - envYaw) * 0.159155 + 0.5, acos(clamp(d.y, 0.02, 1.0)) * 0.572916);
    \\    vec3 up = toLinear(textureLod(envMap, euv, pbrLook.y * pl).rgb) * pbrLook.w;
    \\    if (reflectedAir.w > 0.5) {
    \\        vec3 tintSky = mix(fogColor,reflectedAir.rgb,smoothstep(0.0,0.78,d.y));
    \\        up = mix(up, toLinear(tintSky) * (0.48 + dot(up,vec3(0.21,0.72,0.07))), 0.78);
    \\    }
    \\    up = mix(up, vec3(dot(up, vec3(0.2126, 0.7152, 0.0722))), envDesat);
    \\    vec3 reflected = up * skyResponse.rgb * skyResponse.rgb;
    \\#endif
    \\    vec3 env = mix(irrDown, reflected, smoothstep(-0.06 - rough * 0.14, 0.04 + rough * 0.3, d.y));
    \\#ifdef MOBILE_ENV
    \\    return env;
    \\#else
    \\    return mix(env, irradiance(d), roughEnv * smoothstep(0.3, 0.85, rough));
    \\#endif
    \\}
    \\vec3 ambientSH(vec3 n) {
    \\    return pow(irradiance(n), vec3(0.4545));
    \\}
    \\vec3 toneMap(vec3 c) {
    \\#ifdef FXSW
    \\    if (toneLook.x <= 0.0) return min(c, vec3(1.0));
    \\#endif
    \\    float l = max(dot(c, vec3(0.2126, 0.7152, 0.0722)), 0.0001);
    \\    if (l <= 0.6) return min(c, vec3(1.0));
    \\    float x = l * l * toneLook.x;
    \\    float t = sqrt(clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0));
    \\    return min(c * mix(1.0, t / l, toneLook.y * smoothstep(0.6, 1.0, l)), vec3(1.0));
    \\}
    \\#if (defined(LIT_PROP) || defined(PROP_SURFACE)) && !defined(NO_SURFACE)
    \\#define SURFACE_CLASS
    \\#endif
    \\const float layScale[64] = float[64](0.25, 1.25, 0.8, 0.5, 0.8, 1.0, 0.8, 0.6, 1.4, 2.0, 0.8, 0.58, 0.8, 1.0, 0.8, 1.0, 0.8, 1.0, 0.8, 1.0, 0.8, 1.0, 0.83, 1.0, 0.63, 1.0, 0.42, 1.0, 0.9, 1.0, 0.9, 1.0, 1.0, 1.0, 0.83, 1.0, 0.5, 1.0, 1.0, 1.0, 0.25, 1.0, 0.33, 1.0, 1.0, 1.0, 0.67, 1.0, 0.33, 1.0, 0.83, 1.0, 0.83, 1.0, 0.5, 1.0, 1.0, 1.0, 0.67, 1.0, 0.5, 1.0, 0.5, 1.0);
    \\out vec4 finalColor;
    \\
++ static_side_glsl ++
    \\#if defined(GL_ES) && defined(GROUND_RECEIVER)
    \\#ifndef SINGLE_DYNAMIC_TAP
    \\#define SINGLE_DYNAMIC_TAP
    \\#endif
    \\#ifndef HARD_STATIC
    \\#define HARD_STATIC
    \\#endif
    \\#endif
    \\
++ tent_shadow ++
    \\float dynShadow(highp vec3 p, vec3 n, float ndl) {
    \\    if (dynBias.w < 0.5) return 1.0;
    \\    highp vec4 dp = dynVP * vec4(p + n * (dynBias.x + dynBias.y * (1.0 - ndl)), 1.0);
    \\    highp vec3 dq = dp.xyz * 0.5 + 0.5;
    \\#if defined(OLD_WALL) || defined(RACE_CAR_PAINT)
    \\    highp vec2 near = min(dq.xy, 1.0 - dq.xy);
    \\#else
    \\    highp vec2 near = min(dq.xy - dynRect.xy, dynRect.zw - dq.xy);
    \\#endif
    \\    if (min(near.x, near.y) <= 0.0 || dq.z >= 1.0) return 1.0;
    \\    highp float ref = dq.z - dynBias.z;
    \\    highp vec2 du = vec2(dq.x * shadowAtlas.x, dq.y);
    \\    float d = texture(dynMap, vec3(du, ref));
    \\#ifndef SINGLE_DYNAMIC_TAP
    \\    if (dynBias.w > 1.5) d = tentShadow(dynMap, vec3(du, ref), vec2(textureSize(dynMap, 0)));
    \\#endif
    \\    return mix(1.0, d, min(20.0 * min(near.x, near.y), 1.0));
    \\}
    \\float staticAt(highp vec3 p, vec3 n, float ndl) {
    \\    if (staticShadow < 0.5) return 1.0;
    \\    highp vec4 lp = lightVP * vec4(p + n * (shadowBias.x + shadowBias.y * (1.0 - ndl)), 1.0);
    \\    highp vec3 sp = lp.xyz * 0.5 + 0.5;
    \\    highp vec2 rim = min(sp.xy, 1.0 - sp.xy);
    \\    if (min(rim.x, rim.y) <= 0.0 || sp.z >= 1.0) return 1.0;
    \\    float lit = tentShadow(shadowMap, vec3(sp.xy, sp.z - shadowBias.z), staticSize);
    \\    return mix(1.0, lit, smoothstep(0.0, abs(shadowBias.w), min(rim.x, rim.y)));
    \\}
    \\float shadowAt(highp vec3 p, vec3 n, float ndl) {
    \\    if (ndl <= 0.0) return 1.0;
    \\    return min(dynShadow(p, n, ndl), staticAt(p, n, ndl));
    \\}
    \\float pairShadow(mediump sampler2DShadow map, highp vec3 p, highp float r) {
    \\    return 0.5 * (texture(map, vec3(p.xy + vec2(-0.5, -0.25) * r, p.z)) + texture(map, vec3(p.xy + vec2(0.5, 0.25) * r, p.z)));
    \\}
    \\#ifdef GL_ES
    \\#define staticSoft(sp, dist) tentShadow(shadowMap, sp, staticSize)
    \\#else
    \\float staticSoft(highp vec3 sp, float dist) {
    \\    float broad = tentShadow(shadowMap, sp, staticSize);
    \\    if (broad < 0.005 || broad > 0.995) return broad;
    \\#ifdef TERRAIN_BAKE
    \\    float nearField = 1.0;
    \\#else
    \\    float nearField = 1.0 - smoothstep(15.0, 60.0, dist);
    \\    if (nearField <= 0.0) return broad;
    \\#endif
    \\    highp vec3 test = sp - vec3(0.0, 0.0, 22.0 * shadowBias.z);
    \\    float clear = tentShadow(shadowMap, test, staticSize);
    \\    float contact = clamp((clear - broad) / (1.0 - broad), 0.0, 1.0);
    \\    float centre = textureLod(shadowMap, sp, 0.0);
    \\    return mix(broad, centre, nearField * (0.22 + 0.66 * contact));
    \\}
    \\#endif
    \\float staticVary(float dist) {
    \\#ifdef STATIC_INTERIOR
    \\    // CPU bounds include both normal offsets and the entire edge fade.
    \\#ifdef SOFT_STATIC
    \\    return tentShadow(shadowMap, shadowPos, staticSize);
    \\#else
    \\    return texture(shadowMap, shadowPos);
    \\#endif
    \\#else
    \\#ifdef FXSW
    \\    if (staticShadow < 0.5 || dist > shadowFar.y) return 1.0;
    \\#elif !defined(CHUNK_LIT)
    \\    if (staticShadow < 0.5) return 1.0;
    \\#endif
    \\    highp vec3 sp = shadowPos;
    \\    highp vec2 rim = min(sp.xy, 1.0 - sp.xy);
    \\#if defined(GL_ES) && ((defined(HARD_STATIC) && !defined(SOFT_STATIC)) || (defined(CHUNK_LIT) && defined(NO_AIR_FOG)))
    \\    // Both filters fade to zero weight outside the atlas. Keep the depth
    \\    // test and the same rim function for clear chunk surfaces.
    \\    if (sp.z >= 1.0) return 1.0;
    \\#else
    \\    if (min(rim.x, rim.y) <= 0.0 || sp.z >= 1.0) return 1.0;
    \\#endif
    \\#ifdef FXSW
    \\    float lit = staticShadow < 1.5 ? texture(shadowMap, sp) : (staticShadow > 3.5 ? pairShadow(shadowMap, sp, shadowTexel) : tentShadow(shadowMap, sp, staticSize));
    \\    return mix(1.0, lit, smoothstep(0.0, abs(shadowBias.w), min(rim.x, rim.y)) * (1.0 - smoothstep(shadowFar.x, shadowFar.y, dist)));
    \\#elif defined(SOFT_STATIC)
    \\    float lit = staticSoft(sp, dist);
    \\    return mix(1.0, lit, smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\#elif defined(RACE_CAR_MESH)
    \\    float lit = pairShadow(shadowMap, sp, shadowTexel);
    \\    return mix(1.0, lit, smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\#elif defined(HARD_STATIC)
    \\    float lit = texture(shadowMap, sp);
    \\    return mix(1.0, lit, smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\#else
    \\    float lit = staticShadow > 1.5 ? staticSoft(sp, dist) : texture(shadowMap, sp);
    \\#if defined(MUD_GROUND) && !defined(GL_ES)
    \\    lit = smoothstep(0.24, 0.76, lit);
    \\#endif
    \\    return mix(1.0, lit, smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\#endif
    \\#endif
    \\}
    \\float dynVary(float dist) {
    \\    if (dynBias.w < 0.5) return 1.0;
    \\    highp vec3 dq = dynPos;
    \\#if defined(OLD_WALL) || defined(RACE_CAR_PAINT)
    \\    highp vec2 near = min(dq.xy, 1.0 - dq.xy);
    \\#else
    \\    highp vec2 near = min(dq.xy - dynRect.xy, dynRect.zw - dq.xy);
    \\#endif
    \\    if (min(near.x, near.y) <= 0.0 || dq.z >= 1.0) return 1.0;
    \\    highp vec3 du = vec3(dq.x * shadowAtlas.x, dq.y, dq.z);
    \\    float d = texture(dynMap, du);
    \\#ifndef SINGLE_DYNAMIC_TAP
    \\#ifdef GL_ES
    \\    if (dynBias.w > 1.5) d = tentShadow(dynMap, du, vec2(textureSize(dynMap, 0)));
    \\#else
    \\    if (dynBias.w > 1.5 && dist > 15.0)
    \\        d = mix(d, tentShadow(dynMap, du, vec2(textureSize(dynMap, 0))), smoothstep(15.0, 38.0, dist));
    \\#endif
    \\#endif
    \\#ifndef GL_ES
    \\    d = mix(d, 1.0, smoothstep(52.0, 60.0, dist));
    \\#endif
    \\    return mix(1.0, d, min(20.0 * min(near.x, near.y), 1.0));
    \\}
    \\#ifdef GROUND_RECEIVER
    \\uniform vec3 groundShade;
    \\vec3 castShade(vec3 n, float dist) {
    \\#ifdef BIG_GROUND
    \\    float hidden = (1.0 - staticVary(dist)) * (1.0 - smoothstep(58.0, 88.0, dist));
    \\    highp vec2 rim = min(dynPos.xy - dynRect.xy, dynRect.zw - dynPos.xy);
    \\#ifdef GL_ES
    \\    if (min(rim.x, rim.y) > 0.0) hidden = max(hidden, 1.0 - texture(dynMap, vec3(dynPos.x * shadowAtlas.x, dynPos.yz)));
    \\#else
    \\    if (min(rim.x, rim.y) > 0.0) hidden = max(hidden, 1.0 - dynVary(dist));
    \\#endif
    \\    vec3 dim = mix(groundShade, vec3(dot(groundShade, vec3(0.3333))), 0.5);
    \\#ifdef RAIN_FILM
    \\    hidden *= 0.6;
    \\#endif
    \\    return 1.0 - (1.0 - dim) * (hidden * clamp(5.0 * dot(n, sunDir), 0.0, 1.0));
    \\#endif
    \\    highp vec2 near = min(dynPos.xy - dynRect.xy, dynRect.zw - dynPos.xy);
    \\    if (min(near.x, near.y) <= 0.0) return vec3(1.0);
    \\#ifdef GL_ES
    \\    float hid = 1.0 - texture(dynMap, vec3(dynPos.x * shadowAtlas.x, dynPos.yz));
    \\#else
    \\    float hid = 1.0 - dynVary(dist);
    \\    if (hid <= 0.0) return vec3(1.0);
    \\#endif
    \\    return 1.0 - (1.0 - groundShade) * (hid * staticVary(dist) * clamp(5.0 * dot(n, sunDir), 0.0, 1.0));
    \\}
    \\#endif
    \\float sunShadow(vec3 n, float ndl, float dist) {
    \\    if (ndl <= 0.0) return 1.0;
    \\    float s = staticVary(dist);
    \\    if (s <= 0.0) return 0.0;
    \\#ifdef TERRAIN_BAKE
    \\    return s;
    \\#else
    \\#ifdef STATIC_INTERIOR
    \\    return s;
    \\#else
    \\    return min(dynVary(dist), s);
    \\#endif
    \\#endif
    \\}
    \\float carShadow(highp vec3 p) {
    \\    vec3 g = normalize(worldNormal);
    \\    if (!gl_FrontFacing) g = -g;
    \\    float ndl = max(dot(g, sunDir), 0.0);
    \\    if (ndl <= 0.0) return 1.0;
    \\    if (carBias.w > 0.0) {
    \\        highp vec3 cq = (carVP * vec4(p + g * (carBias.x + carBias.y * (1.0 - ndl)), 1.0)).xyz * 0.5 + 0.5;
    \\        highp vec2 rim = min(cq.xy, 1.0 - cq.xy);
    \\        if (min(rim.x, rim.y) > 0.01 && cq.z < 1.0) {
    \\            float c = tentShadow(dynMap, vec3(shadowAtlas.y + cq.x * shadowAtlas.z, cq.y * shadowAtlas.w, cq.z - carBias.z), vec2(1.0, shadowAtlas.x) / carBias.w);
    \\            return min(c, staticAt(p, g, ndl));
    \\        }
    \\    }
    \\    return shadowAt(p, g, ndl);
    \\}
    \\
;

const library_marker = "// @scene_lighting";
const lit_fs_fog = lightbake.glsl ++ "\n" ++ library_marker ++ "\n";
const light_library = "uniform vec3 fogColor;\n" ++ light_functions ++ "\n" ++
    \\#ifdef LEAF_VERTEX
    \\in vec4 leafFill;
    \\in vec4 leafTurn;
    \\in vec4 leafAir;
    \\#endif
    \\uniform vec4 aerial;
++ "\n" ++ @embedFile("lamppool.glsl") ++ @embedFile("atmosphere.glsl") ++ "\n" ++
    \\#if !defined(TERRAIN_BAKE) && (defined(RACE_SURFACE) || defined(LIT_TERRAIN) || defined(GROUND_RECEIVER) || (defined(OPEN_ROAD) && !defined(HAND_SKIN)))
    \\#define HEADLAMP_RECEIVER
    \\uniform highp vec4 headlamps[6];
    \\#ifdef GL_ES
    \\float lowBeam(highp vec3 at, highp vec3 axis, float spread, float strength) {
    \\    if (strength <= 0.0) return 0.0;
    \\    highp float along = worldPos.x * axis.x + worldPos.z * axis.y - at.x;
    \\    if (along <= 0.0 || along >= 35.0) return 0.0;
    \\    float run = along;
    \\    float edge = 1.5873 - 1.5873 * abs(worldPos.x * axis.y - worldPos.z * axis.x - at.z) / (spread + 0.265 * run);
    \\    if (edge <= 0.0) return 0.0;
    \\    float height = worldPos.y - at.y - along * axis.z;
    \\    vec4 s = clamp(vec4(edge, 0.24444 - 2.2222 * height - 0.026667 * run, (height + 2.1 + run * 0.12) / (1.4 + run * 0.12), run * 0.33333), 0.0, 1.0);
    \\    float fall = min(1.25 - run * 0.0357143, 1.0);
    \\    s *= s * (3.0 - 2.0 * s);
    \\    return strength * (s.x * s.y) * (s.z * s.w) * (fall * fall * (3.0 - 2.0 * fall));
    \\}
    \\#endif
    \\vec3 lowBeams(vec3 col) {
    \\    if (headlamps[0].w <= 0.0 || worldNormal.y < 0.32) return col;
    \\#ifdef GL_ES
    \\    float power = lowBeam(vec3(headlamps[0].x, headlamps[1].x, headlamps[2].x), vec3(headlamps[3].x, headlamps[4].x, headlamps[5].x), headlamps[3].w, headlamps[0].w);
    \\    power += lowBeam(vec3(headlamps[0].y, headlamps[1].y, headlamps[2].y), vec3(headlamps[3].y, headlamps[4].y, headlamps[5].y), headlamps[4].w, headlamps[1].w);
    \\    power += lowBeam(vec3(headlamps[0].z, headlamps[1].z, headlamps[2].z), vec3(headlamps[3].z, headlamps[4].z, headlamps[5].z), headlamps[5].w, headlamps[2].w);
    \\    if (power <= 0.0) return col;
    \\#else
    \\    float power = 0.0;
    \\    for (int i = 0; i < 6; i += 2) {
    \\        if (headlamps[i].w <= 0.0) break;
    \\        highp vec3 d = worldPos - headlamps[i].xyz;
    \\        highp vec4 axis = headlamps[i + 1];
    \\        highp float run = dot(d.xz, axis.xz);
    \\        if (run <= 0.0 || run >= 35.0) continue;
    \\        highp float height = d.y - run * axis.y;
    \\        float lateral = abs(dot(d.xz, vec2(axis.z, -axis.x)));
    \\        float width = axis.w + 0.265 * run;
    \\        float edge = 1.0 - smoothstep(0.37 * width, width, lateral);
    \\        float cutoff = (1.0 - smoothstep(-0.34, 0.11, height + run * 0.012)) * smoothstep(-2.1 - run * 0.12, -0.7, height);
    \\        float pool = smoothstep(0.0, 3.0, run) * (1.0 - smoothstep(7.0, 35.0, run));
    \\        power += headlamps[i].w * pool * cutoff * edge;
    \\    }
    \\#endif
    \\    return col + vec3(0.93, 0.97, 1.0) * min(power, 1.3) * (0.105 + 0.48 * col) * max(1.0 - col, 0.0);
    \\}
    \\#endif
    \\#if defined(FIRING_LIGHT) && !defined(TERRAIN_BAKE)
    \\uniform highp vec4 firingLight;
    \\vec3 firingBounce(vec3 col) {
    \\    if (firingLight.w <= 0.0) return col;
    \\    highp vec3 to = firingLight.xyz - worldPos;
    \\    highp float rr = dot(to, to);
    \\    highp float span = max(144.0, firingLight.w * 46.0);
    \\    if (rr >= span) return col;
    \\    float reach = 1.0 - rr / span;
    \\    vec3 n = normalize(worldNormal) * (gl_FrontFacing ? 1.0 : -1.0);
    \\    float face = max(dot(n, to) * inversesqrt(max(rr, 0.01)), 0.0);
    \\    float beam = firingLight.w * reach * reach * (0.12 + 0.88 * face) / (1.0 + 0.13 * rr);
    \\    return col + vec3(1.0, 0.58, 0.24) * beam * (0.09 + 0.75 * col) * (1.0 - 0.65 * col);
    \\}
    \\#endif
    \\#ifdef RACE_LEAF
    \\vec3 airFog(vec3 col, highp float dist, float towardSun) {
    \\#else
    \\vec3 airFog(vec3 col, highp float dist) {
    \\#endif
    \\#if defined(FIRING_LIGHT) && !defined(TERRAIN_BAKE)
    \\    col = firingBounce(col);
    \\#endif
    \\#ifndef NO_LAMPS
    \\#ifdef GROUND_RECEIVER
    \\    // All terrain receivers contain the diffuse pool. Only glare depends on the view.
    \\    if (RAIN_AMOUNT > 0.0)
    \\#endif
    \\    col = localLight(col);
    \\#endif
    \\#ifdef HEADLAMP_RECEIVER
    \\    col = lowBeams(col);
    \\#endif
    \\#ifdef NO_AIR_FOG
    \\    return col;
    \\#else
    \\    if (dist <= sunLight.w) return col;
    \\    float dens = fogDensity * 0.55;
    \\    float cap = 0.85;
    \\    vec3 fc = fogColor;
    \\    // Both circuits supply height fog via depthLook, including the
    \\    // fallback when the palette has no aerial parameters.
    \\#if !defined(ROADSIDE) && !defined(RACE_LEAF) && !defined(RACE_SURFACE) && !defined(FRONTIER_RECEIVER)
    \\    if (aerial.w > 0.5)
    \\#endif
    \\    {
    \\        float h = 0.5 * (worldPos.y + viewPos.y) - aerial.x;
    \\        dens *= 0.55 + 1.6 * exp(-max(h, 0.0) * aerial.y);
    \\        cap = 0.95;
    \\#ifdef RACE_LEAF
    \\        float s = towardSun;
    \\#elif defined(ROADSIDE) || defined(RACE_SURFACE) || defined(FRONTIER_RECEIVER)
    \\        float s = max(dot(worldPos - viewPos, sunDir) / max(dist, 0.1), 0.0);
    \\#else
    \\        float s = max(dot((worldPos - viewPos) / max(dist, 0.1), sunDir), 0.0);
    \\#endif
    \\#ifndef RACE_LEAF
    \\        s *= s;
    \\#endif
    \\        fc += sunLight.rgb * (s * s) * aerial.z;
    \\    }
    \\    float fog = min(1.0 - exp(-max(dist - sunLight.w, 0.0) * dens), cap);
    \\    return mix(col, fc, fog);
    \\#endif
    \\}
    \\
;

const lit_fs_frontier_sediment =
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(RACE_RUBBLE)
    \\#define RACE_RUBBLE
    \\float chance(ivec2 i, uint salt) {
    \\    uint h = uint(i.x) * 374761393u + uint(i.y) * 668265263u + salt * 2246822519u;
    \\    h = (h ^ (h >> 13u)) * 1274126177u;
    \\    return float((h ^ (h >> 16u)) & 1023u) / 1023.0;
    \\}
    \\#ifdef MODEST
    \\uniform sampler2D leafGaps;
    \\#endif
    \\float drift(highp vec2 p) {
    \\    highp vec2 c = floor(p);
    \\    vec2 f = p - c;
    \\    ivec2 i = ivec2(c);
    \\    f = f * f * (3.0 - 2.0 * f);
    \\    return mix(mix(chance(i, 0u), chance(i + ivec2(1, 0), 0u), f.x), mix(chance(i + ivec2(0, 1), 0u), chance(i + ivec2(1, 1), 0u), f.x), f.y);
    \\}
    \\#ifdef FOREST_GRANITE
    \\float joint(highp vec3 p, vec3 lay, float gap, float k, float wide, highp vec2 w, float wander) {
    \\    highp float v = dot(p, lay) / gap + k;
    \\    highp float cell = floor(v);
    \\    float pick = chance(ivec2(int(cell), int(k)), 7u);
    \\    float off = abs(v - cell - (0.22 + 0.56 * pick) + wander) * gap;
    \\    if (off > wide) return 0.0;
    \\    return smoothstep(0.56, 0.74, drift(w * 0.17 + vec2(cell * 3.7 + k * 5.0, cell * 1.9))) * (0.45 + 0.55 * pick) * (1.0 - smoothstep(wide * 0.2, wide, off));
    \\}
    \\#endif
    \\vec3 rubble(highp vec2 p, float share, float px) {
    \\    ivec2 c = ivec2(floor(p));
    \\    vec2 f = p - floor(p);
    \\    vec2 sun = normalize(sunDir.xz + vec2(0.0001));
    \\    vec3 found = vec3(0.0, 1.0, 0.0);
    \\    float top = 9.0;
    \\#ifdef MODEST
    \\    ivec2 side = ivec2(step(0.5, f));
    \\    for (int y = -1; y <= 0; y++) for (int x = -1; x <= 0; x++) {
    \\        ivec2 o = ivec2(x, y) + side;
    \\        ivec2 k = c + o;
    \\        if (chance(k, 1u) > share) continue;
    \\        vec2 q = f - vec2(o) - 0.2 - 0.6 * vec2(chance(k, 2u), chance(k, 3u));
    \\#else
    \\    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    \\        ivec2 k = c + ivec2(x, y);
    \\        if (chance(k, 1u) > share) continue;
    \\        vec2 q = f - vec2(x, y) - 0.2 - 0.6 * vec2(chance(k, 2u), chance(k, 3u));
    \\#endif
    \\        float turn = chance(k, 4u) * 6.283;
    \\        float ct = cos(turn);
    \\        float st = sin(turn);
    \\        float r = 0.15 + 0.26 * chance(k, 6u) * chance(k, 5u) + 0.08 * chance(k, 5u);
    \\        vec2 e = vec2(q.x * ct - q.y * st, q.x * st + q.y * ct) / r;
    \\        e.x *= 1.0 + 0.7 * chance(k, 8u);
    \\        float d = mix(length(e), max(max(abs(e.x), abs(e.y)), abs(e.x + e.y) * 0.74), 0.62);
    \\        float facing = dot(q, sun) / r;
    \\        if (d < top) {
    \\            top = d;
    \\            float body = 1.0 - smoothstep(1.0 - px / r, 1.0 + px / r, d);
    \\            float shade = 1.0 - 0.62 * (1.0 - smoothstep(0.9, 1.65, d)) * smoothstep(0.35, -0.5, facing);
    \\            found = vec3(body, mix(shade, clamp(0.98 + 0.5 * facing, 0.5, 1.42), body), chance(k, 7u));
    \\        }
    \\    }
    \\    return found;
    \\}
    \\vec3 desertFloor(vec3 painted, vec3 n, float dist, vec3 pigment) {
    \\    float level = smoothstep(0.60, 0.84, n.y);
    \\    if (level <= 0.0) return painted;
    \\    highp vec2 p = worldPos.xz;
    \\    float grit = texture(matLib, vec3(p * 0.72, 45.0)).r - 0.5;
    \\    float silt = texture(matLib, vec3(p * 0.21, 44.0)).r - 0.5;
    \\    float broad = drift(p * 0.11) * 0.6 + drift(p * 0.47 + 7.0) * 0.4;
    \\    float stony = smoothstep(0.40, 0.68, broad + silt * 0.5);
    \\    vec3 tan = mix(pigment, dot(pigment, vec3(0.3, 0.59, 0.11)) * vec3(1.075, 0.955, 0.825), 0.80);
    \\    vec3 col = tan * (0.99 + silt * 0.42 + grit * mix(0.85, 1.6, stony) + (broad - 0.5) * 0.34);
    \\    float litter = smoothstep(0.62, 0.80, drift(p * vec2(1.3, 2.1)) * 0.6 + broad * 0.5) * (1.0 - stony);
    \\    col = mix(col, tan * vec3(1.10, 1.0, 0.74) * (0.94 + grit * 0.9), litter * 0.5);
    \\    float px = length(fwidth(p)) * 0.7;
    \\    float near = (1.0 - smoothstep(18.0, 46.0, dist)) * (1.0 - smoothstep(0.12, 0.38, px * 6.5));
    \\    if (near > 0.0) {
    \\        vec3 small = rubble(p * 6.5 + 1.6 * vec2(drift(p * 2.7), drift(p * 2.7 + 13.0)), 0.10 + 0.55 * stony, px * 6.5);
    \\        vec3 pebble = mix(tan * vec3(1.08, 0.86, 0.72), tan * 1.14, small.z);
    \\        col = mix(col * mix(1.0, small.y, near), pebble * small.y, small.x * near);
    \\    }
    \\#ifdef MODEST
    \\    float mid = 1.0 - smoothstep(48.0, 74.0, dist);
    \\#else
    \\    float mid = 1.0 - smoothstep(50.0, 110.0, dist);
    \\#endif
    \\    if (mid > 0.0) {
    \\        vec3 big = rubble(p * 1.7 + 31.0, 0.05 + 0.30 * stony, px * 1.7);
    \\        vec3 slab = mix(tan * vec3(0.94, 0.75, 0.62), tan * vec3(1.03, 0.95, 0.87), big.z);
    \\        col = mix(col * mix(1.0, big.y, mid), slab * big.y * (1.0 + grit * 0.7), big.x * mid);
    \\    }
    \\#ifdef MODEST
    \\    float away = smoothstep(60.0, 90.0, dist);
    \\#else
    \\    float away = smoothstep(48.0, 105.0, dist);
    \\#endif
    \\    if (away > 0.0) {
    \\        vec3 bush = rubble(p * 0.42 + 5.0, 0.16 + 0.44 * smoothstep(0.38, 0.62, drift(p * 0.037 + 3.0)), min(px * 0.42, 0.12));
    \\        vec3 sage = mix(vec3(0.38, 0.375, 0.27), vec3(0.52, 0.455, 0.31), bush.z);
    \\        col = mix(col * mix(1.0, bush.y, away), sage * bush.y, bush.x * away * 0.85);
    \\    }
    \\    return mix(painted, col, level * 0.92);
    \\}
    \\#endif
    \\vec3 frontierStudyGround(highp vec3 pos, inout vec3 n, float dist, vec3 mineral, bool reliefNormal) {
    \\    highp vec2 p = pos.xz;
    \\    float ripple = texture(matLib, vec3(p * 0.17, 44.0)).r - 0.5;
    \\    float grain = texture(matLib, vec3(p * 0.66, 44.0)).r - 0.5;
    \\    float chips = texture(matLib, vec3(p * 0.96, 45.0)).r - 0.5;
    \\    float slope = 1.0 - n.y;
    \\    float cut = smoothstep(0.10, 0.34, slope + ripple * 0.06);
    \\    float stony = smoothstep(0.014, 0.12, slope + ripple * 0.09);
    \\    float wash = abs(p.y + 131.9 + (p.x - 35.0) * 0.082 + 0.85 * sin(p.x * 0.17));
    \\    float sandWeight = mix(0.20, 0.74, 1.0 - smoothstep(1.0, 5.0, wash + ripple * 4.4));
    \\    vec3 sand = mineral + vec3(0.053, 0.047, 0.042);
    \\    sand *= (1.0 + grain * 1.15 + ripple * 0.24);
    \\    vec3 soil = mineral * 0.94 * (1.0 + grain * 1.24 + ripple * 0.39);
    \\    vec3 gravel = mineral * 0.98 * (1.0 + chips * 2.0 + ripple * 0.34);
    \\    vec3 sediment = mix(mix(soil, sand, sandWeight), gravel, stony * 0.84);
    \\    highp vec2 wall = vec2(abs(n.x) > abs(n.z) ? p.y : p.x, -pos.y) * vec2(0.34, 0.64);
    \\    wall += vec2(ripple * 0.09, ripple * 0.025);
    \\    float stone = texture(matLib, vec3(wall, 24.0)).r - 0.5;
    \\    vec3 bedrock = mineral * vec3(1.025, 0.995, 0.965) * (1.0 + stone * 1.15 + grain * 0.61);
    \\    if (reliefNormal) {
    \\        float close = 1.0 - smoothstep(23.0, 63.0, dist);
    \\        float relief = close * mix(mix(grain, chips, stony), stone, cut) * 0.010;
    \\        vec3 dx = dFdx(pos);
    \\        vec3 dy = dFdy(pos);
    \\        vec3 r1 = cross(dy, n);
    \\        vec3 r2 = cross(n, dx);
    \\        float det = dot(dx, r1);
    \\        n = normalize(abs(det) * n - sign(det) * (dFdx(relief) * r1 + dFdy(relief) * r2) + n * 1e-6);
    \\    }
    \\    return mix(sediment, bedrock, cut);
    \\}
;

const lit_fs_ground = lit_fs_frontier_sediment ++
    \\float groundOcc = 1.0;
    \\float frontierSection(vec2 p) {
    \\    float approach = smoothstep(12.0, 17.0, p.x) * (1.0 - smoothstep(57.0, 62.0, p.x));
    \\    approach *= 1.0 - smoothstep(24.0, 39.0, abs(p.y + 120.7));
    \\    float canyon = smoothstep(-24.0, -19.0, p.y) * (1.0 - smoothstep(22.0, 27.0, p.y));
    \\    canyon *= 1.0 - smoothstep(25.0, 39.0, abs(p.x - 171.0));
    \\    float ridge = smoothstep(-55.0, -50.0, p.y) * (1.0 - smoothstep(-10.0, -5.0, p.y));
    \\    ridge *= 1.0 - smoothstep(25.0, 40.0, abs(p.x + 177.0));
    \\    return max(approach, max(canyon, ridge));
    \\}
    \\float frontierStudy(highp vec2 p) {
    \\    return smoothstep(9.0, 15.0, p.x) * (1.0 - smoothstep(58.0, 65.0, p.x))
    \\        * (1.0 - smoothstep(37.0, 66.0, abs(p.y + 120.67)));
    \\}
    \\float frontierBend(highp vec2 p) {
    \\    return smoothstep(53.0, 68.0, p.x) * (1.0 - smoothstep(96.0, 118.0, p.x))
    \\        * (1.0 - smoothstep(12.0, 30.0, abs(p.y + 119.0)));
    \\}
    \\vec3 frontierGround(inout vec3 n, vec2 guv, float dist) {
    \\    vec4 pigment = texture(groundMap, guv);
    \\    groundOcc = min(pigment.a * groundFill.w + skyFill.w, 1.0);
    \\#ifdef FRONTIER_OUTSIDE_STUDY
    \\    const float study = 0.0;
    \\#else
    \\    highp vec2 p = worldPos.xz;
    \\    float vistaWidth = mix(47.0, 108.0, smoothstep(24.0, 140.0, p.x));
    \\    float study = smoothstep(-18.0, 9.0, p.x) * (1.0 - smoothstep(135.0, 203.0, p.x))
    \\        * (1.0 - smoothstep(vistaWidth, vistaWidth + 32.0, abs(p.y + 120.67)));
    \\    if (study >= 0.999 && pbrView < 8) return frontierStudyGround(worldPos, n, dist, pigment.rgb, true);
    \\#endif
    \\    float sandstone = smoothstep(0.05, 0.25, 1.0 - n.y);
    \\    highp vec2 groundUv = worldPos.xz * terrainLook.y;
    \\    highp vec2 wallX = vec2(worldPos.z, -worldPos.y) * terrainLook.x;
    \\    highp vec2 wallZ = vec2(worldPos.x, -worldPos.y) * terrainLook.x;
    \\    if (pbrView == 8) return n * 0.5 + 0.5;
    \\    if (pbrView == 9) return vec3(sandstone);
    \\    if (pbrView == 10) return vec3(sandstone, 4.0 * sandstone * (1.0 - sandstone), 1.0 - sandstone);
    \\    vec3 w = abs(n);
    \\    w *= w;
    \\    w *= w;
    \\    w /= max(dot(w, vec3(1.0)), 0.001);
    \\    if (pbrView == 11) return mix(vec3(fract(groundUv), 0.0), vec3(fract(wallX), 1.0) * w.x + vec3(fract(wallZ), 1.0) * w.z, sandstone);
    \\    float floorSlice = terrainPick.y;
    \\    vec3 floorMean = terrainMean[int(floorSlice * 0.5 + 0.25)].rgb;
    \\    vec3 groundColor = texture(terrainLib, vec3(groundUv, floorSlice)).rgb / max(floorMean, vec3(0.05));
    \\    highp vec2 dxX = dFdx(wallX);
    \\    highp vec2 dyX = dFdy(wallX);
    \\    highp vec2 dxZ = dFdx(wallZ);
    \\    highp vec2 dyZ = dFdy(wallZ);
    \\    vec3 pigmentDetail = groundColor;
    \\    if (sandstone > 0.0) {
    \\        vec3 walls = textureGrad(terrainLib, vec3(wallX, 0.0), dxX, dyX).rgb * w.x;
    \\        walls += textureGrad(terrainLib, vec3(wallZ, 0.0), dxZ, dyZ).rgb * w.z;
    \\        walls /= max(terrainMean[0].rgb * max(w.x + w.z, 0.001), vec3(0.05));
    \\        pigmentDetail = mix(groundColor, walls, sandstone);
    \\    }
    \\    float grain = dot(pigmentDetail, vec3(0.2126, 0.7152, 0.0722));
    \\    float detail = clamp(1.0 + (grain - 1.0) * mix(0.92, 1.0, sandstone), 0.55, 1.5);
    \\    vec3 mineral = clamp(pigmentDetail / max(grain, 0.04), 0.83, 1.19);
    \\    vec3 original = pigment.rgb * detail * mix(vec3(1.0), mineral, 0.30);
    \\    if (study <= 0.001) return original;
    \\    vec3 studyNormal = n;
    \\    vec3 terrain = frontierStudyGround(worldPos, studyNormal, dist, pigment.rgb, true);
    \\    n = normalize(mix(n, studyNormal, study));
    \\    return mix(original, terrain, study);
    \\}
    \\#ifdef TERRAIN_BAKE
    \\float bakeLayer = 0.0;
    \\float bakeDetail = 1.0;
    \\float bakeRelief = 1.0;
    \\#endif
    \\vec3 groundSurface(inout vec3 n, float dist) {
    \\    vec2 guv = (worldPos.xz + groundXf.x) * groundXf.y;
    \\#ifndef TERRAIN_PLAIN
    \\#if defined(RACE_RUBBLE) && !defined(TERRAIN_BAKE)
    \\    if (terrainEven.w > 0.5) {
    \\        vec3 rise = n;
    \\#if defined(MODEST) && defined(FRONTIER_OUTSIDE_STUDY)
    \\        if (n.y >= 0.84) {
    \\            vec4 flatPigment = texture(groundMap, guv);
    \\            groundOcc = min(flatPigment.a * groundFill.w + skyFill.w, 1.0);
    \\            return desertFloor(flatPigment.rgb, rise, dist, flatPigment.rgb);
    \\        }
    \\#endif
    \\        vec3 painted = frontierGround(n, guv, dist);
    \\        return desertFloor(painted, rise, dist, texture(groundMap, guv).rgb);
    \\    }
    \\#else
    \\    if (terrainEven.w > 0.5) {
    \\        vec3 painted = frontierGround(n, guv, dist);
    \\#if defined(WEAK_CARD) && !defined(GL_ES)
    \\        painted = mix(painted, dot(painted, vec3(0.3, 0.59, 0.11)) * vec3(1.075, 0.955, 0.825), 0.80 * smoothstep(0.60, 0.84, n.y));
    \\#endif
    \\        return painted;
    \\    }
    \\#endif
    \\#endif
    \\    vec3 an = abs(n);
    \\    float ny0 = n.y;
    \\    float steep = 1.0 - smoothstep(terrainScree.y, terrainScree.z, n.y);
    \\    vec4 gm = texture(groundMap, guv, steep * 3.0 + terrainScree.w);
    \\    vec3 g = gm.rgb;
    \\#ifndef TERRAIN_LEAN
    \\    float mark = 0.0;
    \\    if (terrainSnow.w > 0.0) {
    \\        float span = g.b - g.r;
    \\        float even = 0.5 * (g.r + g.b) - 0.12 * span;
    \\        float ice = smoothstep(0.11, 0.15, span) * step(even, g.g);
    \\        mark = (g.g - even) * (1.0 - ice);
    \\        steep *= 1.0 - ice * step(0.2, terrainEven.w);
    \\        g.g -= mark;
    \\        mark = mix(mark, 0.1, step(0.2, terrainEven.w) * step(0.205, span) * step(even, g.g + 0.004));
    \\    }
    \\#endif
    \\    float mx = max(max(g.r, g.g), g.b);
    \\    float mn = min(min(g.r, g.g), g.b);
    \\    float sat = (mx - mn) / max(mx, 0.001);
    \\    float lum = dot(g, vec3(0.3, 0.59, 0.11));
    \\    float grassW = smoothstep(0.0, 0.035, g.g - max(g.r * 0.97, g.b * 1.12));
    \\    float snowW = smoothstep(0.66, 0.76, lum) * (1.0 - smoothstep(0.1, 0.18, sat));
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainSnow.w > 0.0) snowW = smoothstep(0.53, 0.61, lum);
    \\#endif
    \\    float paintSnow = snowW;
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainPave.w > 0.0) {
    \\        paintSnow = mix(snowW, max(snowW, smoothstep(0.5, 0.7, lum) * (1.0 - smoothstep(0.12, 0.25, sat))), terrainPave.w);
    \\        g = mix(g, terrainMean[int(terrainPick.y * 0.5 + 0.25)].rgb * vec3(1.0, 0.97, 0.85), paintSnow * terrainPave.w);
    \\        snowW *= 1.0 - terrainPave.w;
    \\    }
    \\#endif
    \\    float greyW = (1.0 - smoothstep(0.1, 0.2, sat)) * (1.0 - snowW) * (1.0 - grassW);
    \\    float warm = max(1.0 - grassW - snowW - greyW, 0.0);
    \\    float sandW = warm * smoothstep(0.46, 0.56, lum);
    \\#if defined(GRAZING_ROCK) && defined(TERRAIN_BAKE)
    \\    if (worldPos.x > 600.0 && worldPos.x < 860.0 && worldPos.z > -640.0 && worldPos.z < -470.0 && g.r > g.g + 0.012 && g.g > g.b && n.y > 0.84) sandW = warm;
    \\#endif
    \\    float dirtW = warm - sandW;
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainEven.x > 0.0) {
    \\        vec3 sm = terrainMean[int(terrainPick.z * 0.5 + 0.25)].rgb;
    \\        float bd = texture(groundDetail, worldPos.xz * 0.37).b;
    \\        float lift = terrainEven.x * warm * (1.0 - smoothstep(0.4, 0.6, lum)) * smoothstep(0.3, 0.55, bd + 0.15);
    \\        g = mix(g, sm * (mix(lum, terrainEven.z, 0.75) / max(dot(sm, vec3(0.3, 0.59, 0.11)), 0.05)), lift);
    \\    }
    \\#endif
    \\#if defined(GRAZING_ROCK) && !defined(GL_ES)
    \\    vec2 tatter = textureLod(groundDetail, (worldPos.xz + worldPos.yy * vec2(0.71, -0.53)) * 0.061, 3.0).rg + textureLod(groundDetail, (worldPos.zx + worldPos.yy * vec2(-0.43, 0.67)) * 0.019, 3.0).rg - 1.0;
    \\    float side = step(n.y + 0.45 * tatter.r + 0.3 * tatter.g, min(terrainScree.z + 0.04, max(an.x, an.z) * 1.05));
    \\#else
    \\    float side = step(n.y, min(terrainScree.z + 0.04, max(an.x, an.z) * 1.05));
    \\#endif
    \\    float sideX = step(an.z, an.x);
    \\    highp vec2 suv = vec2(-worldPos.y, mix(worldPos.x * sign(n.z), -worldPos.z * sign(n.x), sideX));
    \\    highp vec2 puv = mix(worldPos.xz, suv, side);
    \\#ifdef PIT_SLOPES
    \\    puv = worldPos.xz - mix(vec2(0.0, sign(n.z)), vec2(sign(n.x), 0.0), step(an.z + 0.2 * sin(worldPos.y * 5.0 + worldPos.x * 3.0), an.x)) * (min(worldPos.y, 0.0) * 0.6 * step(n.y, 0.86));
    \\#endif
    \\    vec3 tx = mix(vec3(1.0, 0.0, 0.0), vec3(0.0, -1.0, 0.0), side);
    \\    vec3 ty = mix(vec3(0.0, 0.0, -1.0), -mix(vec3(sign(n.z), 0.0, 0.0), vec3(0.0, 0.0, -sign(n.x)), sideX), side);
    \\    vec3 mac = texture(terrainLib, vec3(puv * vec2(mix(1.0, 0.6, side), 1.0) * (terrainLook.x * terrainLook.z), 0.0)).rgb;
    \\    vec3 macRel = mac / max(terrainMean[0].rgb, vec3(0.03));
    \\    float mv = dot(macRel, vec3(0.3, 0.59, 0.11));
    \\    float jit = mv - 1.0;
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainSnow.w > 0.0) {
    \\        float crisp = mix(min(lum, 0.46), max(lum, 0.7), smoothstep(0.545, 0.595, lum + clamp(jit, -0.5, 0.5) * 0.2));
    \\        crisp = mix(lum, crisp, smoothstep(-0.025, 0.0, g.r - g.b));
    \\        g *= crisp / max(lum, 0.05);
    \\        lum = crisp;
    \\    }
    \\#endif
    \\    float vsteep = 1.0 - smoothstep(0.2, 0.34, n.y);
    \\    float rockW = max(greyW * terrainNormal.z, steep * (1.0 - max(snowW, grassW) * (1.0 - vsteep)));
    \\    float rock = step(0.5, rockW + jit * 0.35);
    \\#ifdef WET_SNOW
    \\    rock = step(0.5, (1.0 - snowW) * (1.0 - smoothstep(0.1, 0.14, g.b - g.r))) * step(ny0, 0.88);
    \\    if (max(abs(worldPos.x), abs(worldPos.z)) > 76.0 && g.r - g.b < 0.1 && g.g < g.r * 1.34) {
    \\        float cold = g.b - g.r;
    \\        float snowy = step(0.58, lum + cold * 0.6 + jit * 0.2 + smoothstep(0.7, 0.88, ny0) * 0.32);
    \\        vec3 powder = max(g, mix(vec3(0.8, 0.775, 0.785), vec3(0.46, 0.565, 0.76), clamp(cold * 4.0, 0.0, 1.0)));
    \\        vec3 crag = mix(g, lum * vec3(1.03, 1.0, 0.95), 0.65) * min(1.0, 0.44 / max(lum, 0.05));
    \\        g = mix(crag, powder, snowy);
    \\        lum = dot(g, vec3(0.3, 0.59, 0.11));
    \\        rock = 1.0 - snowy;
    \\    }
    \\#endif
    \\    vec4 wv = vec4(grassW, dirtW + greyW, sandW, snowW) + vec4(jit, -jit, 0.5 * jit, -0.5 * jit) * 0.3;
    \\    float l = mix(terrainPick.x, terrainPick.y, step(wv.x, wv.y));
    \\    float best = max(wv.x, wv.y);
    \\    l = mix(l, terrainPick.z, step(best, wv.z));
    \\    best = max(best, wv.z);
    \\    l = mix(l, terrainPick.w, step(best, wv.w));
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainSnow.w > 0.0) l = mark > 0.05 ? terrainPick.x : mark < -0.045 ? terrainPick.z : lum < 0.53 && g.r > g.b ? terrainPick.y : terrainPick.w;
    \\#endif
    \\    float scree = rock * step(mix(terrainScree.y, terrainScree.z, 0.8) + jit * 0.04, ny0);
    \\#ifdef WET_SNOW
    \\    scree = 0.0;
    \\#endif
    \\    rock -= scree;
    \\    l = mix(l, 0.0, rock);
    \\    l = mix(l, terrainScree.x, scree);
    \\    vec4 mean4 = wv.y >= wv.x ? terrainPickMean[1] : terrainPickMean[0];
    \\    if (wv.z >= max(wv.x, wv.y)) mean4 = terrainPickMean[2];
    \\    if (wv.w >= best) mean4 = terrainPickMean[3];
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainSnow.w > 0.0) mean4 = mark > 0.05 ? terrainPickMean[0] : mark < -0.045 ? terrainPickMean[2] : lum < 0.53 && g.r > g.b ? terrainPickMean[1] : terrainPickMean[3];
    \\#endif
    \\    if (rock > 0.5) mean4 = terrainMean[0];
    \\    if (scree > 0.5) mean4 = terrainPickMean[4];
    \\    highp vec2 tuv = puv * mix(terrainLook.y, terrainLook.x, rock);
    \\#if defined(TALL_ROCK) && !defined(GL_ES)
    \\    if (rock > 0.5) tuv *= mix(vec2(1.0), vec2(0.9, 0.9), side);
    \\#endif
    \\#ifdef GRAZING_ROCK
    \\    float basalt = 1.0 - step(0.5, abs(l - terrainPick.y));
    \\    highp vec2 flow = puv * mat2(0.078, -0.041, 0.041, 0.078);
    \\    highp vec2 fault = sin(flow + 1.8 * sin(flow.yx * vec2(0.51, 0.72)));
    \\    tuv += basalt * (fault * 0.2 + sin(puv.yx * vec2(0.58, 0.34)) * 0.025);
    \\#endif
    \\    if (pbrView == 8) return n * 0.5 + 0.5;
    \\    if (pbrView == 9) return vec3(steep);
    \\    if (pbrView == 10) return vec3(rock, scree, 1.0 - rock - scree);
    \\    if (pbrView == 11) return vec3(fract(tuv), side);
    \\    vec3 alb = texture(terrainLib, vec3(tuv, l)).rgb;
    \\    vec3 nt = texture(terrainLib, vec3(tuv, l + 1.0)).rgb;
    \\#if defined(GRAZING_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    if (basalt > 0.5) {
    \\        highp vec2 strata = mat2(0.31, 0.24, -0.24, 0.31) * tuv + fault.yx * 0.15;
    \\        float seams = smoothstep(-0.7, 0.8, fault.y + 0.54 * fault.x + 1.6 * jit);
    \\        float deposit = (0.42 + 0.52 * seams) * smoothstep(6.0, 42.0, dist);
    \\        vec3 bed = texture(terrainLib, vec3(strata, 0.0)).rgb / max(terrainMean[0].rgb, vec3(0.03));
    \\        alb = mix(alb, mean4.rgb * bed, deposit);
    \\        nt = mix(nt, vec3(0.5, 0.5, 0.82), 0.74 * deposit);
    \\    }
    \\#endif
    \\    vec3 mean = max(mean4.rgb, vec3(0.03));
    \\    // Keep the painted geology visible through the forest rock scan.
    \\    float rockTint = mix(0.9 - 0.31 * terrainNormal.z * (1.0 - terrainSnow.w), terrainLook.w, terrainEven.w);
    \\#ifdef WET_SNOW
    \\    rockTint = 0.22;
    \\#endif
    \\    vec3 target = mix(g, mean, mix(terrainLook.w, rockTint, rock * steep)) * (1.0 - 0.115 * snowW * (1.0 - rock));
    \\#ifdef TERRAIN_BAKE
    \\    if (terrainScree.w == 0.0 && terrainSnow.w == 0.0 && l == terrainPick.x && terrainPick.x != terrainPick.y) {
    \\        float greyed = terrainPave.z > 0.5 ? 0.7 : terrainNormal.z >= 1.0 ? min(steep * 4.0, 1.0) : 0.0;
    \\        target -= max(target.b - 0.45 * target.g, 0.0) * 1.8 * greyed;
    \\    }
    \\    bakeLayer = l;
    \\    bakeDetail = mean4.w * smoothstep(0.0, 0.55, abs(2.0 * snowW - 1.0));
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainSnow.w > 0.0) bakeDetail = mark > 0.05 ? 1.0 : mean4.w;
    \\#endif
    \\    vec3 rel = vec3(1.0);
    \\#else
    \\    vec3 rel = mix(vec3(1.0), alb / mean, mean4.w) * mix(1.0, nt.b, 0.5 * mean4.w);
    \\#endif
    \\    float far = smoothstep(30.0, 130.0, dist) * rock;
    \\    rel = mix(rel * mix(1.0, clamp(mv, 0.6, 1.4), terrainNormal.w), rel * 0.35 + macRel * 0.65, far);
    \\    rel *= mix(1.0, (0.53 + 0.58 * smoothstep(0.15, 0.7, nt.b)) * clamp(mv, 0.75, 1.25), rock * mix(0.85, 0.32, terrainEven.w));
    \\    vec3 col = target * rel;
    \\    float pave = 0.0;
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainNormal.z < 1.0) {
    \\        float paveW = (1.0 - smoothstep(terrainPave.x, terrainPave.y, sat)) * (1.0 - grassW) * (1.0 - paintSnow * (1.0 - terrainPave.z));
    \\        if (abs(terrainPave.x - 0.085) < 0.002) paveW *= smoothstep(0.268, 0.300, lum) * smoothstep(0.95, 0.985, ny0);
    \\        pave = paveW * (1.0 - terrainNormal.z) * (1.0 - rock) * smoothstep(terrainScree.z, terrainScree.z + 0.08, ny0);
    \\    }
    \\    wetRoad = pave;
    \\    if (pave > 0.0) {
    \\        vec4 ow = vec4(grassW, dirtW, sandW + snowW * 0.4, greyW);
    \\#ifdef PAVE_SCALE
    \\        puv *= PAVE_SCALE / 0.42;
    \\#endif
    \\        float pd = dot((texture(groundDetail, puv * 0.42) - 0.5) * vec4(1.0, 0.9, 0.6, 0.8), ow) / max(ow.x + ow.y + ow.z + ow.w, 0.001);
    \\        pd *= 0.95 * mix(0.55, 1.0, 1.0 - smoothstep(20.0, 140.0, dist)) * mix(1.0, 0.55, snowW);
    \\#ifdef TERRAIN_BAKE
    \\        col = mix(col, g, pave);
    \\#else
    \\        col = mix(col, g * (1.0 + pd), pave);
    \\#endif
    \\    }
    \\#ifdef TERRAIN_BAKE
    \\    bakeDetail *= 1.0 - pave;
    \\    if (pave > 0.5) {
    \\        // Two spare codes route Suburb footways and roads to their own
    \\        // existing relief channels. No extra sample in the gameplay shader.
    \\        bakeLayer = terrainPave.x > 1.0 && lum > 0.385 ? 14.0 : 15.0;
    \\#if defined(GL_ES) || defined(WEAK_CARD)
    \\        if (abs(terrainPave.x - 0.08) < 0.001 && g.b > g.r * 0.985) {
    \\            bakeLayer = 14.0;
    \\            col *= mix(vec3(1.0), vec3(1.0, 0.92, 0.80), pave);
    \\        }
    \\#else
    \\        float cool = g.b / max(g.r, 0.001);
    \\        if (abs(terrainPave.x - 0.08) < 0.001 && (cool > 0.985 || (cool > 0.86 && dot(g.rgb, vec3(0.3333)) > 0.47 + 0.21 * RAIN_AMOUNT))) {
    \\            bakeLayer = 14.0;
    \\            col *= mix(vec3(1.0), vec3(1.0, 0.92, 0.80), pave * smoothstep(0.84, 0.985, cool));
    \\        }
    \\#endif
    \\        bakeDetail = pave;
    \\    }
    \\#endif
    \\#endif
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainEven.y > 0.0) {
    \\        float pf = (1.0 - smoothstep(12.0, 45.0, dist)) * (1.0 - rock) * (1.0 - pave) * (1.0 - grassW) * terrainEven.y;
    \\        vec4 pn = texture(groundDetail, puv * 2.3 + vec2(0.37, 0.71));
    \\        float peb = smoothstep(0.66, 0.74, pn.b) * pf;
    \\        float lit = smoothstep(0.66, 0.78, pn.a);
    \\#ifndef TERRAIN_BAKE
    \\        col *= 1.0 - peb * mix(0.32, -0.12, lit);
    \\#endif
    \\    }
    \\#endif
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainPave.w > 0.0) {
    \\        float shadeSide = smoothstep(0.02, -0.2, dot(n.xz, sunDir.xz));
    \\        float hollow = smoothstep(0.9, 0.55, gm.a);
    \\        float field = smoothstep(0.42, 0.62, 0.45 * shadeSide + 0.35 * hollow + 0.3 * smoothstep(0.45, 0.75, lum) + jit * 0.12 - 0.05);
    \\        float patchSnow = terrainPave.w * field * smoothstep(0.5, 0.7, ny0) * (1.0 - rock) * (1.0 - pave);
    \\        col = mix(col, terrainSnow.rgb * (0.85 + 0.15 * nt.b), patchSnow);
    \\#ifdef TERRAIN_BAKE
    \\        bakeDetail *= 1.0 - patchSnow;
    \\#endif
    \\    }
    \\#endif
    \\#ifdef TERRAIN_BAKE
    \\    vec3 geoN = n;
    \\#endif
    \\    vec2 nm = (nt.rg * 2.0 - 1.0) * mix(terrainNormal.y, terrainNormal.x, rock) * (1.0 - pave);
    \\#ifndef TERRAIN_LEAN
    \\    nm *= mark < -0.045 ? mix(0.55, 1.0, rock) : 1.0;
    \\#endif
    \\    n = normalize(n + tx * nm.x + ty * nm.y);
    \\#ifndef TERRAIN_LEAN
    \\    if (terrainSnow.w > 0.0) {
    \\        float ledge = smoothstep(0.16, 0.3, n.y - ny0 + jit * 0.05) * (1.0 - smoothstep(terrainScree.y - 0.1, terrainScree.z, ny0)) * rock * terrainSnow.w * 0.9;
    \\        ledge = max(ledge, (1.0 - smoothstep(0.8, 0.9, mv)) * smoothstep(0.15, 0.35, ny0) * rock * terrainSnow.w * 0.85);
    \\#ifdef WET_SNOW
    \\        ledge *= 0.12;
    \\#endif
    \\        col = mix(col, terrainSnow.rgb * (0.92 + 0.08 * nt.b), ledge);
    \\#ifdef TERRAIN_BAKE
    \\        bakeDetail *= 1.0 - ledge;
    \\#endif
    \\    }
    \\#endif
    \\#ifdef TERRAIN_BAKE
    \\    n = geoN;
    \\#ifdef MOBILE_ENV
    \\    // In rain the shallow highlights come from the live film. Integrate
    \\    // stationary grain shadows at the lightmap footprint, using the same
    \\    // quantized blend as the receiver. Albedo stays at full material resolution.
    \\    if (RAIN_AMOUNT > 0.0 && terrainEven.w < 0.5 && bakeLayer < 13.5) {
    \\        float w = floor(bakeDetail * 15.0 + 0.5) / 15.0;
    \\        vec2 bump = (nt.rg * 2.0 - 1.0) * mix(terrainNormal.y, terrainNormal.x, rock) * w;
    \\        float lit0 = dot(n, sunDir);
    \\        float lit1 = dot(normalize(n + tx*bump.x + ty*bump.y), sunDir);
    \\        float shade = mix(1.0, 0.5 + 0.5 * clamp(lit1 / max(lit0, 0.1), 0.0, 2.0), smoothstep(0.0, 0.35, lit0));
    \\        bakeRelief = mix(1.0, nt.b, 0.5 * w) * shade;
    \\    }
    \\#endif
    \\#endif
    \\    col = mix(col, fogColor, smoothstep(90.0, 420.0, dist) * 0.3 * rock);
    \\    groundOcc = min(gm.a * groundFill.w + skyFill.w, 1.0);
    \\    return col;
    \\}
    \\
;

const lit_fs_relief =
    \\#if !defined(MICRO_FN) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\#define MICRO_FN
    \\uniform sampler2DArray noiseLib;
    \\#if defined(THRIFT) && defined(GROUND_CACHED) && !defined(TREELINE) && !defined(BIG_GROUND)
    \\uniform sampler2D swellMips;
    \\vec3 swellAt(highp vec2 p, float wide) {
    \\    vec3 s = textureLod(swellMips, p * (1.0 / 64.0) + 0.5 / 512.0, max(log2(wide) + 2.0, 0.0)).rgb;
    \\    return vec3(s.x, (s.yz - 0.50196) * 3.75);
    \\}
    \\vec3 swell(highp vec2 p) {
    \\    vec3 s = textureLod(swellMips, p * (1.0 / 64.0) + 0.5 / 512.0, 0.0).rgb;
    \\    return vec3(s.x, (s.yz - 0.50196) * 3.75);
    \\}
    \\#elif defined(SPARE)
    \\#define swellAt(p, wide) swell(p)
    \\uniform sampler2D swellLib;
    \\vec3 swell(highp vec2 p) {
    \\    vec3 s = textureLod(swellLib, p * 0.001953125 + 0.000244140625, 0.0).rgb;
    \\    return vec3(s.x, s.yz * 4.0 - 2.0);
    \\}
    \\#else
    \\vec3 swell(highp vec2 p) {
    \\    highp vec2 c = floor(p);
    \\    vec2 f = p - c;
    \\    vec4 h = texelFetch(noiseLib, ivec3(ivec2(c) & 511, 0), 0);
    \\    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    \\    vec2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
    \\    float e = h.x - h.y - h.z + h.w;
    \\    return vec3(h.x + (h.y - h.x) * u.x + (h.z - h.x) * u.y + e * u.x * u.y, du * vec2(h.y - h.x + e * u.y, h.z - h.x + e * u.x));
    \\}
    \\#define swellAt(p, wide) swell(p)
    \\#endif
    \\vec3 micro(highp vec2 p, float px, vec3 freq, vec3 amp) {
    \\    vec3 total = vec3(0.0);
    \\#ifdef GROUND_RECEIVER
    \\    // Keep frequencies and amplitudes constant at each terrain call site.
    \\    // This avoids dynamic vector indexing in the inner loop on the 610M.
    \\    vec3 weights = 1.0 - smoothstep(vec3(0.22), vec3(0.62), freq * px);
    \\    if (weights.x > 0.0) {
    \\        vec3 w = swellAt(p * freq.x, freq.x * px);
    \\        total += vec3((w.x - 0.5) * 2.0, w.yz) * amp.x * weights.x;
    \\    }
    \\    if (weights.y > 0.0) {
    \\        vec3 w = swellAt(p * freq.y + 17.3, freq.y * px);
    \\        total += vec3((w.x - 0.5) * 2.0, w.yz) * amp.y * weights.y;
    \\    }
    \\    if (weights.z > 0.0) {
    \\        vec3 w = swellAt(p * freq.z + 34.6, freq.z * px);
    \\        total += vec3((w.x - 0.5) * 2.0, w.yz) * amp.z * weights.z;
    \\    }
    \\#else
    \\    for (int i = 0; i < 3; i++) {
    \\        float seen = 1.0 - smoothstep(0.22, 0.62, freq[i] * px);
    \\        if (seen > 0.0) {
    \\            vec3 w = swellAt(p * freq[i] + float(i) * 17.3, freq[i] * px);
    \\            total += vec3((w.x - 0.5) * 2.0, w.yz) * amp[i] * seen;
    \\        }
    \\    }
    \\#endif
    \\    return total;
    \\}
    \\vec3 fibres(highp vec2 p, float px, vec2 squash) {
    \\    float width = px * 22.0;
    \\    vec3 growth = swellAt(p * squash + 4.7, width);
    \\    vec2 dir = squash / 22.0;
    \\    float seen = 1.0 - smoothstep(0.22, 0.62, width);
    \\    vec3 grain = vec3((growth.x - 0.5) * 0.24, growth.yz * dir * 0.085) * seen;
    \\    float cut = 1.0 - smoothstep(0.22, 0.62, width * 3.1);
    \\    if (cut > 0.0) {
    \\        highp vec2 q = p * squash * 3.1 + dir * ((growth.x - 0.5) * 0.93);
    \\        vec3 ridge = swellAt(q, width * 3.1);
    \\        float split = (1.0 - smoothstep(0.04, 0.23, ridge.x)) * smoothstep(0.35, 0.78, growth.x);
    \\        grain += vec3((ridge.x - 0.5) * 0.32 - split * 0.14, ridge.yz * dir * 0.165) * cut;
    \\        float fine = 1.0 - smoothstep(0.22, 0.62, width * 8.6);
    \\        if (fine > 0.0) {
    \\            vec3 pore = swellAt(q * 2.77 + 11.4, width * 8.6);
    \\            grain += vec3((pore.x - 0.5) * 0.24, pore.yz * dir * 0.13) * fine;
    \\        }
    \\    }
    \\    return grain;
    \\}
    \\vec4 bedding(highp vec3 at, highp float along, float px) {
    \\    float drift = swell(at.xz * 0.047).x - 0.5;
    \\    float ragged = swell(vec2(along * 0.63, at.y * 0.9) + 4.7).x - 0.5;
    \\    highp float h = at.y + drift * 2.6 + ragged * 0.36;
    \\    vec3 bed = swell(vec2(3.7, h * 0.56));
    \\    vec3 thin = swell(vec2(9.1, h * 2.2 + drift));
    \\    float some = 1.0 - smoothstep(0.12, 0.4, px * 2.2);
    \\    float fine = 1.0 - smoothstep(0.12, 0.4, px * 7.6);
    \\    float leaf = fine > 0.0 ? swell(vec2(along * 0.09, h * 7.6)).x : 0.5;
    \\    float k = 0.03 + px * 0.5;
    \\    float level = bed.x + (thin.x - 0.5) * 0.24 * some;
    \\    float pale = smoothstep(0.53 - k, 0.53 + k, level);
    \\    vec3 c = mix(vec3(0.655, 0.400, 0.300), vec3(0.850, 0.700, 0.580), pale);
    \\    c = mix(c, mix(vec3(0.735, 0.475, 0.365), vec3(0.790, 0.600, 0.480), pale), smoothstep(0.45, 0.62, swell(vec2(along * 0.17, h * 1.1) + 21.0).x) * 0.55);
    \\    float form = 1.0 + (thin.x - 0.5) * 0.34 * some + (leaf - 0.5) * 0.30 * fine;
    \\    float under = (1.0 - smoothstep(0.02, 0.11 + k, abs(level - 0.45))) * smoothstep(0.1, 0.7, bed.z);
    \\    float lip = (1.0 - smoothstep(0.02, 0.10 + k, abs(level - 0.60))) * smoothstep(0.1, 0.7, bed.z);
    \\    float notch = (1.0 - smoothstep(0.02, 0.12, abs(thin.x - 0.42))) * smoothstep(0.2, 0.9, thin.z) * some;
    \\    form *= (1.0 - 0.46 * under) * (1.0 + 0.13 * lip) * (1.0 - 0.26 * notch);
    \\    if (px < 0.12) {
    \\        // A joint opens unevenly and dies out within the bed. Keep the
    \\        // variation continuous at the row boundary, even on sloped faces.
    \\        highp float bedId = h * 0.86 + drift * 0.52 + ragged * 0.25;
    \\        float row = floor(bedId);
    \\        float seat = fract(bedId);
    \\        float taper = smoothstep(0.0, 0.28, min(seat, 1.0 - seat));
    \\        float split = abs(swell(vec2(along * 0.62 + row * 13.7 + ragged * 0.38, h * 0.48)).x - 0.5);
    \\        float openJoint = taper * smoothstep(-0.17, 0.14, ragged + drift * 0.23);
    \\        float crack = 1.0 - smoothstep(0.002, 0.012 + 0.021 * openJoint + px, split);
    \\        form *= 1.0 - 0.34 * crack * openJoint * (1.0 - smoothstep(0.03, 0.12, px));
    \\    }
    \\    form *= 1.0 + (swell(vec2(along * 0.45, h * 0.8) + 8.3).x - 0.5) * 0.24;
    \\    return vec4(c, form);
    \\}
    \\float dice(float a, float b) {
    \\    ivec2 i = ivec2(floor(vec2(a, b) + 0.5));
    \\    uint h = uint(i.x) * 374761393u + uint(i.y) * 668265263u;
    \\    h = (h ^ (h >> 13u)) * 1274126177u;
    \\    return float((h ^ (h >> 16u)) & 65535u) / 65535.0;
    \\}
    \\vec4 ledges(highp vec3 at, highp float along, float px) {
    \\    highp float tile = along * 0.18 + (swell(vec2(along * 0.3, at.y * 0.45)).x - 0.5) * 0.55;
    \\    float slab = floor(tile);
    \\    highp float h = at.y + (swell(at.xz * 0.031 + 3.0).x - 0.5) * 1.5 + (swell(vec2(along * 0.9, at.y * 0.5 + 4.7)).x - 0.5) * 0.17 + (dice(slab, 17.0) - 0.5) * 0.30;
    \\    highp float row = h * 0.46 + swell(vec2(3.7, h * 0.26)).x * 0.83;
    \\    float id = floor(row);
    \\    float seat = fract(row) + (swell(vec2(along * 1.7 + id * 9.1, id * 3.3)).x - 0.5) * 0.10;
    \\    float wide = min(0.15, px * 0.35);
    \\    float pale = smoothstep(0.40, 0.60, dice(id, 7.0) * 0.55 + mod(id, 2.0) * 0.36 + (swell(at.xz * 0.05 + id * 5.31).x - 0.5) * 0.35);
    \\    vec3 c = mix(vec3(0.555, 0.407, 0.343), vec3(0.715, 0.570, 0.485), pale);
    \\    float form = (1.0 - (0.34 + 0.20 * dice(id, 53.0)) * (1.0 - smoothstep(0.02, 0.20 + wide, seat))) * (1.0 + 0.21 * smoothstep(0.82 - wide, 0.94 - wide, seat) * (1.0 - smoothstep(0.97 - wide, 1.0, seat)));
    \\    highp float fine = h * 1.85 + swell(vec2(along * 0.16, h * 0.7)).x * 0.7;
    \\    float leaf = floor(fine);
    \\    float seen = 1.0 - smoothstep(0.25, 0.60, px * 2.6);
    \\    if (seen > 0.0) form *= 1.0 + seen * ((swell(vec2(leaf * 5.31 + 0.5, along * 0.10)).x - 0.5) * 0.34 - (1.0 - smoothstep(0.05, 0.34 + px * 2.6, fract(fine))) * smoothstep(0.35, 0.70, swell(vec2(leaf * 2.17 + 4.0, along * 0.33)).x) * 0.30);
    \\    highp float u = along * 0.34 + dice(id, 31.0) * 9.0 + (swell(vec2(along * 0.7, h * 1.1)).x - 0.5) * 0.22;
    \\    float post = floor(u);
    \\    float joint = 0.15 + 0.7 * dice(post, id + 90.0);
    \\    float split = fract(u);
    \\    float crack = (1.0 - smoothstep(0.002, 0.014 + px * 0.32, abs(split - joint))) * smoothstep(0.35, 0.75, dice(post + 50.0, id)) * smoothstep(0.30, 0.55, swell(vec2(along * 0.9 + id * 5.0, h * 0.9)).x) * (1.0 - smoothstep(0.3, 0.7, px));
    \\    form *= (1.0 - 0.36 * crack) * (1.0 + (dice(post + step(joint, split), id + 70.0) - 0.5) * 0.12);
    \\    form *= 1.0 + (swell(vec2(along * 0.33 + id * 7.3, id * 3.1 + 0.5)).x - 0.5) * 0.26 + micro(vec2(along, at.y * 1.45), px, vec3(1.6, 5.7, 23.0), vec3(0.135, 0.155, 0.15)).x;
    \\    return vec4(c, max(form * 1.04, 0.53));
    \\}
    \\vec4 fluting(highp vec3 at, highp float along, float px) {
    \\    highp float q = along + (swell(vec2(along * 0.13, at.y * 0.10)).x - 0.5) * 2.2 + (swell(vec2(along * 0.7, at.y * 0.55)).x - 0.5) * 0.35;
    \\    float form = 1.0;
    \\    float low = 0.0;
    \\    vec2 rate = vec2(0.47, 1.46);
    \\    vec2 fall = vec2(0.18, 0.74);
    \\    vec2 deep = vec2(0.19, 0.17);
    \\    vec2 lean = vec2(0.18, 0.14);
    \\    for (int k = 0; k < 2; k++) {
    \\        float seen = 1.0 - smoothstep(0.22, 0.60, px * rate[k]);
    \\        if (seen <= 0.0) break;
    \\        vec3 rill = swell(vec2(q * rate[k] + float(k) * 7.7, at.y * fall[k] + float(k) * 3.1));
    \\        float e = rill.x - 0.5;
    \\        float cut = smoothstep(0.0, 1.0, 1.08 - sqrt(e * e + 0.0012) * 4.6);
    \\        form *= (1.0 - seen * deep[k] * cut) * (1.0 + seen * lean[k] * clamp(rill.y * sign(e) * 0.6, -1.0, 1.0) * smoothstep(0.0, 0.12, abs(e)) * (1.0 - 0.5 * cut));
    \\        low += 0.5 * cut;
    \\    }
    \\    vec3 c = mix(vec3(0.500, 0.325, 0.262), vec3(0.610, 0.430, 0.352), smoothstep(0.30, 0.70, swell(vec2(along * 0.23, at.y * 0.16 + 31.0)).x));
    \\    c = mix(c, vec3(0.665, 0.515, 0.435), smoothstep(0.56, 0.80, swell(vec2(q * 0.55, at.y * 0.31 + 11.0)).x) * 0.38 * (1.0 - 0.6 * low));
    \\    highp vec2 face = vec2(q * 1.16 + at.y * 0.19, at.y * 0.61 - along * 0.12);
    \\    vec3 block = swell(face);
    \\    float fracture = block.x - 0.49;
    \\    float width = clamp(px * 0.68, 0.018, 0.14);
    \\    // A noise isoline makes closed ink loops. Only the steep,
    \\    // broken edges of the formation catch a crevice shadow.
    \\    float cutEdge = (1.0 - smoothstep(0.0, 0.092 + width, abs(fracture)))
    \\        * smoothstep(0.48, 1.16, abs(block.y) + abs(block.z));
    \\    float lightSide = clamp(block.y * 0.74 - block.z * 0.63, -1.0, 1.0);
    \\    float facet = lightSide * (smoothstep(-width - 0.065, width + 0.065, fracture) - 0.46);
    \\    float show = 1.0 - smoothstep(0.18, 0.47, px);
    \\    form *= 1.0 + show * (0.23 * facet - 0.15 * cutEdge + 0.15 * fracture);
    \\    vec3 bedding = swell(vec2(along * 0.32 + 13.1, at.y * 0.48));
    \\    vec3 chip = swell(vec2(q * 2.35, at.y * 3.15 + 2.3));
    \\    highp float layer = at.y * 0.94 + 0.41 * bedding.x + 0.16 * block.x + 0.075 * chip.x;
    \\    float seam = fract(layer);
    \\    float aa = min(0.19, px * 0.95);
    \\    float shelf = (1.0 - smoothstep(0.21, 0.47, px)) * smoothstep(0.16, 0.64, bedding.x + 0.35 * fracture);
    \\    float under = 1.0 - smoothstep(0.015, 0.15 + aa, seam);
    \\    float lip = smoothstep(0.83 - aa, 0.96 - aa, seam) * (1.0 - smoothstep(0.98 - aa, 1.0, seam));
    \\    form *= 1.0 + shelf * (0.13 * lip - 0.29 * under) + show * (0.17 * (chip.x - 0.5) - 0.075 * chip.z);
    \\    form *= 1.0 + micro(face, px, vec3(1.7, 5.4, 20.0), vec3(0.14, 0.15, 0.15)).x;
    \\    c = c * vec3(1.03, 1.09, 1.13) + vec3(0.025, 0.034, 0.039);
    \\    return vec4(c, clamp(form * 1.18, 0.55, 1.45));
    \\}
    \\vec4 faced(highp vec3 at, vec3 n, float px, float kind) {
    \\#ifdef MODEST
    \\    float turn = smoothstep(0.46, 0.54, abs(n.x) / max(abs(n.x) + abs(n.z), 0.001));
    \\#else
    \\    float turn = smoothstep(0.40, 0.60, abs(n.x) / max(abs(n.x) + abs(n.z), 0.001));
    \\#endif
    \\    vec4 a = turn < 1.0 ? (kind > 0.5 ? ledges(at, at.x, px) : fluting(at, at.x, px)) : vec4(0.0);
    \\    vec4 b = turn > 0.0 ? (kind > 0.5 ? ledges(at, at.z, px) : fluting(at, at.z, px)) : vec4(0.0);
    \\    return mix(a, b, turn);
    \\}
    \\vec3 stones(highp vec2 p, float crowd, vec3 sun) {
    \\    highp vec2 c = floor(p);
    \\    vec4 r = texelFetch(noiseLib, ivec3(ivec2(c) & 511, 1), 0);
    \\    if (r.x > crowd) return vec3(0.0, 1.0, r.y);
    \\    float size = 0.15 + 0.21 * r.y * r.y;
    \\    vec2 q = p - c - 0.36 - 0.28 * r.zw;
    \\    float a = r.x / crowd * 6.283;
    \\    vec2 t = vec2(cos(a) * q.x + sin(a) * q.y, cos(a) * q.y - sin(a) * q.x) * vec2(1.0, 1.2 + 0.6 * r.z);
    \\    float m = mix(length(t), max(abs(t.x) * 0.87 + abs(t.y) * 0.5, abs(t.y)), 0.55) / size;
    \\    float cover = 1.0 - smoothstep(0.84, 1.02, m);
    \\    vec2 toward = sun.xz / max(length(sun.xz), 0.01);
    \\    float dusk = 1.0 - smoothstep(0.75, 1.2, length(q + toward * size * 0.55) / size);
    \\    float light = 1.0 + 0.30 * dot(q, toward) / size - 0.16 * smoothstep(0.55, 1.0, m);
    \\    return vec3(cover, mix(1.0 - 0.45 * dusk, light, cover), fract(r.y * 7.3 + r.w));
    \\}
    \\#endif
    \\
;

const lit_fs_sea = std.fmt.comptimePrint("#define WATER_SLOPE {d}.0\n", .{matlib.water_slope_slice}) ++ lit_fs_relief ++
    \\vec3 skyEnv(vec3 d, float lod) {
    \\    if (reflectedAir.w > 0.5) return skyTint(d);
    \\    vec2 euv = vec2((atan(d.z, d.x) - envYaw) * 0.159155 + 0.5, acos(clamp(d.y, 0.02, 1.0)) * 0.572916);
    \\    return textureLod(envMap, euv, lod).rgb * skyResponse.rgb;
    \\}
    \\vec3 waterLight() {
    \\    return pow(max(irradiance(vec3(0.0, 1.0, 0.0)) + toLinear(sunLight.rgb * lightLook.y) * pbrLook.x * max(sunDir.y, 0.0), vec3(1e-5)), vec3(0.4545));
    \\}
    \\#if defined(ISLAND_SWELL) && !defined(SEA_A)
    \\#define SEA_DRIFT (p + 2.6 * sin(p.yx * 0.071 + vec2(0.0, 1.3)))
    \\#ifndef SEA_A
    \\#define SEA_A (SEA_DRIFT * vec2(0.13, 0.17) + t * vec2(0.022, 0.004))
    \\#define SEA_B (vec2(dot(SEA_DRIFT, vec2(0.93, 0.36)), dot(SEA_DRIFT, vec2(-0.36, 0.93))) * vec2(0.42, 0.62) + t * vec2(0.045, -0.007))
    \\#endif
    \\#endif
    \\#ifdef OPEN_SEA
    \\#define FARSEA smoothstep(12.0, 95.0, dist)
    \\#ifndef SEA_SKY
    \\#define SEA_SKY mix(sky * vec3(0.55, 0.75, 0.95) * (0.9 + 0.4 * sb), vec3(0.24, 0.52, 0.80), FARSEA)
    \\#endif
    \\#define SEA_NET ((1.0 - smoothstep(0.025, 0.155, abs(sa + sb * 0.63))) * (0.36 + 0.55 * smoothstep(-0.5, 0.6, sb - sa)))
    \\#ifndef SEA_DEEP
    \\#define SEA_DEEP mix(vec3(0.032, 0.365, 0.38) * (0.98 + 0.15 * sa) + vec3(0.18, 0.32, 0.25) * SEA_NET * (1.0 - smoothstep(6.0, 14.0, off)), vec3(0.016, 0.235, 0.395) * mix((vec3(0.83, 0.85, 0.87) + vec3(0.21, 0.24, 0.19) * smoothstep(-0.5, 0.6, sb + 0.4 * sa)), vec3(1.0), FARSEA), smoothstep(5.0, 16.0, off + 1.5 * sa))
    \\#endif
    \\#endif
    \\#ifndef SHELF
    \\#define SHELF 97.5
    \\#define SEA_CLEAR 1.0
    \\#endif
    \\#ifndef SEA_DEEP
    \\#define SEA_DEEP vec3(0.025, 0.145, 0.255)
    \\#endif
    \\#ifndef SEA_SKY
    \\#define SEA_SKY sky
    \\#endif
    \\#ifndef SEA_GLINT
    \\#define SEA_GLINT 1.25
    \\#endif
    \\#ifndef LAKE_SHOAL
    \\#define LAKE_SHOAL vec3(0.05, 0.205, 0.205)
    \\#define LAKE_BASIN vec3(0.042, 0.142, 0.148)
    \\#endif
    \\#ifndef SEA_A
    \\#define SEA_A (p * (0.085 * scale) + t * vec2(0.017, 0.003))
    \\#define SEA_B (vec2(dot(p, vec2(0.6, 0.8)), dot(p, vec2(-0.8, 0.6))) * (0.23 * scale) + t * vec2(0.031, -0.005))
    \\#endif
    \\#ifdef FAR_SEA
    \\vec4 farSea(highp vec2 p, float sa, float sb, float dist, vec3 lit, vec3 v) {
    \\    highp float t = sea.y;
    \\    float near = 1.0 - smoothstep(60.0, 280.0, dist);
    \\    vec2 g = (vec2(sa * 0.2, 0.0) + vec2(0.6, 0.8) * (sb * 0.14)) * (1.0 + 0.38 * RAIN_AMOUNT) * mix(0.5, 1.0, near);
    \\    vec3 wn = normalize(vec3(-g.x, 1.0, -g.y));
    \\    float e = 1.0 - clamp(abs(dot(wn, v)), 0.0, 1.0);
    \\    float e2 = e * e;
    \\    float fres = 0.02 + 0.98 * e2 * e2 * e;
    \\    float lane = smoothstep(-0.15, 0.8, max(dot(reflect(-v, wn), sunDir), 0.0));
    \\    float breeze = sin(p.x * 0.017 + 1.9 * sin(p.y * 0.011 + t * 0.03));
    \\    float glint = lane * lane * lane * lane * (0.05 + 0.22 * smoothstep(-0.1, 0.8, sb + 0.5 * sa));
    \\    vec3 water = mix(vec3(0.040, 0.165, 0.275) * (1.0 + 0.16 * breeze) * lit, vec3(0.175, 0.345, 0.485) * (1.0 + 0.07 * breeze), fres) + sunLight.rgb * glint;
    \\    return vec4(airFog(water, dist), 1.0);
    \\}
    \\#endif
    \\#ifdef STILL_SEA
    \\vec4 stillSea(highp vec2 p, float off, float dist, vec3 lit) {
    \\    highp float t = sea.y;
    \\    vec3 v = normalize(viewPos - worldPos);
    \\    highp vec2 bent = p + 5.0 * sin(p.yx * 0.031) + 2.2 * sin(p.yx * 0.083);
    \\    float sa = texture(matLib, vec3(bent.yx * vec2(0.083, 0.052) + t * 0.01, WATER_SLOPE)).r * 2.0 - 1.0;
    \\    float breeze = texture(matLib, vec3(dot(bent, vec2(0.0071, 0.0032)), dot(bent, vec2(-0.0019, 0.0043)) + t * 0.0016, WATER_SLOPE)).r * 2.0 - 1.0;
    \\    float near = 1.0 - smoothstep(90.0, 420.0, dist);
    \\    float ruffle = smoothstep(-0.35, 0.45, breeze);
    \\    vec3 wn = normalize(vec3(-sa * mix(0.02, 0.085, near) * (0.4 + ruffle), 1.0, -sa * 0.045 * near));
    \\    vec3 r = reflect(-v, wn);
    \\    sa *= mix(0.12, 1.0, near);
    \\    float e = 1.0 - clamp(dot(wn, v), 0.0, 1.0);
    \\    float e2 = e * e;
    \\    float fres = (0.02 + 0.98 * e2 * e2 * e) * mix(1.0, 0.82, ruffle);
    \\    vec3 deep = SEA_DEEP;
    \\    vec3 sky = mix(fogColor, fogColor * vec3(0.52, 0.74, 0.96), smoothstep(0.0, 0.6, r.y));
    \\    float wall = STILL_WALL;
    \\    float bright = smoothstep(-0.15, 0.5, breeze + 0.35 * sa);
    \\    sky = mix(sky, lit * vec3(0.19, 0.25, 0.28) * (1.0 + 0.5 * breeze + 0.4 * sa), (0.86 - 0.5 * bright) * wall * smoothstep(0.72, 0.18, r.y));
    \\    float sd = max(dot(r, sunDir), 0.0);
    \\    float glint = exp2(log2(max(sd, 1e-4)) * 90.0) * (0.25 + 0.9 * smoothstep(0.1, 0.8, sa + 0.4 * breeze)) * (1.0 - 0.6 * RAIN_AMOUNT);
    \\    return vec4(airFog(mix(deep * lit * (1.0 + 0.10 * breeze), sky, fres) + sunLight.rgb * glint * 0.8, dist), 1.0);
    \\}
    \\#endif
    \\vec4 seaSurface(float dist, vec3 lit) {
    \\    highp vec2 p = worldPos.xz;
    \\    highp vec2 guv = (p + groundXf.x) * groundXf.y;
    \\    float enc = (guv.x < 0.0 || guv.y < 0.0 || guv.x > 1.0 || guv.y > 1.0) ? 1.0 : texture(groundMap, guv).a;
    \\    float off = enc * 12.5 - 4.0 + max(enc - 0.8, 0.0) * SHELF;
    \\    if (off <= 0.0) return vec4(0.0);
    \\#ifdef STILL_SEA
    \\    float still = off > 5.0 && viewPos.y > worldPos.y ? smoothstep(STILL_SEA * 0.45, STILL_SEA, dist) : 0.0;
    \\    if (still >= 1.0) return stillSea(p, off, dist, lit);
    \\#endif
    \\#ifdef SEA_PAINT
    \\    vec3 seaPaint = toLinear(textureLod(groundMap, clamp(guv, 0.0, 1.0), 0.0).rgb);
    \\#endif
    \\    float open = smoothstep(14.0, 20.0, off);
    \\    float pond = step(2.5, sea.x) * (1.0 - open);
    \\    float lake = max(step(1.5, sea.w), pond) * (1.0 - open);
    \\    float amp = mix(mix(1.0, 0.85, lake), 0.4, pond) * (1.0 + 0.38 * RAIN_AMOUNT);
    \\    float scale = mix(1.0, 2.4, pond);
    \\    highp float t = sea.y;
    \\    highp vec2 a = SEA_A;
    \\#ifdef WIDE_SEA
    \\    vec3 away = normalize(viewPos - worldPos);
    \\    if (dist > WIDE_SEA && off > 14.0 && away.y > 0.0) {
    \\        float sa = (texture(matLib, vec3(a, WATER_SLOPE)).r * 2.0 - 1.0) * 0.25;
    \\        const float sb = 0.0;
    \\        const vec3 sky = vec3(0.0);
    \\        float e = 1.0 - away.y;
    \\        float e2 = e * e;
    \\        float fres = 0.02 + 0.98 * e2 * e2 * e;
    \\        float shine = smoothstep(-0.15, 0.8, dot(vec3(-away.x, away.y, -away.z), sunDir)) * 0.03;
    \\        return vec4(airFog(mix(SEA_DEEP * lit, SEA_SKY, fres) + sunLight.rgb * shine, dist), 1.0);
    \\    }
    \\#endif
    \\    highp vec2 b = SEA_B;
    \\    float sa = texture(matLib, vec3(a, WATER_SLOPE)).r * 2.0 - 1.0;
    \\    float sb = texture(matLib, vec3(b, WATER_SLOPE)).r * 2.0 - 1.0;
    \\#ifdef FAR_SEA
    \\    if (dist > 95.0 && off > 20.0 && viewPos.y > worldPos.y) return farSea(p, sa, sb, dist, lit, normalize(viewPos - worldPos));
    \\#endif
    \\#ifdef SHELF_TINT
    \\    sa *= mix(1.0, 0.25, smoothstep(60.0, 320.0, dist));
    \\    sb *= mix(1.0, 0.25, smoothstep(60.0, 320.0, dist));
    \\#endif
    \\    float near = 1.0 - smoothstep(60.0, 280.0, dist);
    \\#ifdef FOREST_LAKE
    \\    // Cross the two wind directions and let the ripples die out at the bank.
    \\    vec2 g = (vec2(0.098, 0.051) * sa + vec2(-0.036, 0.075) * sb) * mix(0.35, 1.0, smoothstep(0.0, 3.2, off));
    \\#else
    \\    vec2 g = (vec2(sa * 0.2, 0.0) + vec2(0.6, 0.8) * (sb * 0.14)) * amp * mix(0.5, 1.0, near);
    \\#endif
    \\#ifdef SEA_CALM
    \\    g *= SEA_CALM;
    \\#endif
    \\#if defined(CANYON_POOL) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    {
    \\        float close = 1.0 - smoothstep(14.0, 55.0, dist);
    \\        vec3 chop = swell(p * vec2(2.1, 3.4) + t * vec2(0.22, 0.71)) + swell(p.yx * vec2(4.9, 3.1) + t * vec2(-0.63, 0.34) + 9.0) * 0.55;
    \\        g += chop.yz * vec2(0.020, 0.034) * mix(0.35, 1.0, close);
    \\    }
    \\#endif
    \\#ifdef SHELF_TINT
    \\    highp vec3 roll = vec3(dot(p, vec2(0.094, 0.076)), dot(p, vec2(-0.071, 0.19)), dot(p, vec2(0.3, -0.217))) - t * vec3(1.09, 1.41, 1.9) + vec3(0.0, 1.3, 4.1);
    \\    vec3 lift = cos(roll) * vec3(0.3, 0.17, 0.08) * smoothstep(6.0, 40.0, off) * near * near;
    \\    g += vec2(dot(lift, vec3(0.094, -0.071, 0.3)), dot(lift, vec3(0.076, 0.19, -0.217)));
    \\#endif
    \\    if (RAIN_AMOUNT > 0.0 && dist < 13.0) g += drops(p*1.75,dropAway(p*1.75),dist,1.0) * 0.6;
    \\    vec3 wn = normalize(vec3(-g.x, 1.0, -g.y));
    \\    vec3 v = normalize(viewPos - worldPos);
    \\    float nv = clamp(abs(dot(wn, v)), 0.0, 1.0);
    \\    float e = 1.0 - nv;
    \\    float e2 = e * e;
    \\    float fres = 0.02 + 0.98 * e2 * e2 * e;
    \\    vec3 r = reflect(-v, wn);
    \\    vec3 sky = skyEnv(vec3(r.x, abs(r.y), r.z), mix(1.0, 4.5, smoothstep(8.0, 260.0, dist)));
    \\    float sd = max(dot(r, sunDir), 0.0);
    \\#ifdef FOREST_LAKE
    \\    float highlight = smoothstep(0.989, 1.0, sd);
    \\    float glint = highlight * highlight * 0.40 * smoothstep(0.22, 0.95, sb - sa) * smoothstep(0.1, 1.8, off);
    \\#elif defined(PARK_POND)
    \\    float glint = smoothstep(0.994, 1.0, sd) * (0.20 + 0.66 * smoothstep(-0.35, 0.5, sb));
    \\#elif defined(SEA_GLITTER)
    \\    float glint = exp2(log2(max(sd, 1e-4)) * mix(260.0, 1400.0, near)) * mix(1.6, 6.0, near) * (1.0 - 0.5 * pond);
    \\#else
    \\    float spark = smoothstep(0.1, 0.8, sb + 0.5 * sa);
    \\#ifdef OPEN_SEA
    \\    float glint = exp2(log2(max(sd, 1e-4)) * mix(24.0, 90.0, near)) * (0.08 + 0.75 * spark);
    \\#else
    \\    float beam = exp2(log2(max(sd, 1e-4)) * mix(200.0, 340.0, near));
    \\    float glint = beam * mix(0.24, 0.1 + SEA_GLINT * spark, 1.0 - smoothstep(14.0, 60.0, dist)) * (1.0 - 0.4 * pond) * (1.0 - 0.6 * RAIN_AMOUNT);
    \\#endif
    \\#endif
    \\    // Positive shore codes represent metres of water above the bed.
    \\    float depth = 0.25 * off;
    \\    float path = depth / max(abs(v.y), 0.34);
    \\    float absorb = 1.0 - exp(-path * SEA_CLEAR * mix(1.08, 1.53, pond));
    \\    float opaque = smoothstep(1.1, 2.0, depth * SEA_CLEAR);
    \\    // Keep a little transmission in nearby inland water. The bed
    \\    // is deeper than a submerged arm or head in the same column.
    \\    float inland = lake * (1.0 - smoothstep(6.0, 22.0, dist)) * smoothstep(0.65, 1.60, depth);
    \\    float body = mix(absorb, 1.0, opaque) * (1.0 - 0.27 * inland);
    \\    float alpha = fres + (1.0 - fres) * body;
    \\    if (v.y < 0.0) {
    \\        float internal = 1.0 - smoothstep(0.53, 0.76, nv);
    \\        vec3 ceiling = mix(sky * vec3(0.63, 0.89, 0.92), vec3(0.052, 0.235, 0.265) * lit, internal * 0.84);
    \\        return vec4(ceiling * (1.0 + 0.17 * sa + 0.09 * sb), 0.37 + 0.57 * internal);
    \\    }
    \\#ifdef FOREST_LAKE
    \\    // Approximate the wooded shore with a ring outside forest.lake. Reflect
    \\    // its skyline in world space, shortening the sightline along the river.
    \\    highp vec2 radial = p - vec2(36.0, 38.0);
    \\    highp float radius2 = dot(radial, radial);
    \\    highp float along = dot(radial, r.xz);
    \\    float reach = mix(sqrt(max(625.0 - radius2 + along * along, 0.0)) - along, 7.0, smoothstep(400.0, 625.0, radius2));
    \\    highp vec2 bank = p + r.xz * reach;
    \\    float canopy = dot(sin(bank * vec2(0.72, 0.44)), vec2(0.77, 1.13));
    \\    float tops = 1.0 - abs(fract(dot(bank, vec2(0.19, -0.32))) * 2.0 - 1.0);
    \\    float skyline = 3.7 + canopy + tops * (2.35 + 0.8 * canopy);
    \\    float reflectedHeight = r.y * reach;
    \\    vec3 trees = mix(vec3(0.105, 0.125, 0.094), vec3(0.19, 0.26, 0.157), smoothstep(-1.4, 1.8, canopy + 0.6 * sb)) * lit;
    \\    sky = mix(trees, sky * vec3(0.81, 0.93, 0.99), smoothstep(-0.85, 1.45, reflectedHeight - skyline));
    \\    vec3 deep = mix(vec3(0.176, 0.232, 0.15), vec3(0.046, 0.106, 0.130), smoothstep(0.08, 1.45, depth));
    \\    deep *= 1.0 + 0.13 * (sa - sb);
    \\#elif defined(PARK_POND)
    \\    // Wind ripples break the low reflection of the trees and pale walls.
    \\    float cover = smoothstep(-0.28, 0.64, sa + 0.4 * sb);
    \\    vec3 bank = mix(vec3(0.13, 0.185, 0.083), vec3(0.49, 0.46, 0.39), cover) * lit;
    \\    sky = mix(bank, sky, smoothstep(0.05, 0.41, r.y + 0.08 * sb));
    \\    vec3 deep = mix(vec3(0.12, 0.42, 0.39), vec3(0.022, 0.295, 0.290), smoothstep(0.03, 0.85, depth));
    \\    deep *= vec3(0.87,0.95,1.12);
    \\    deep += vec3(0.023, 0.035, 0.026) * (1.0 - smoothstep(0.01, 0.12, abs(sa + 0.55 * sb))) * (1.0 - smoothstep(0.22, 0.93, depth)) * cover;
    \\#elif defined(CANYON_POOL) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    float climb = r.y / max(length(r.xz), 0.05);
    \\    float bearing = atan(r.z, r.x);
    \\    float ridge = 0.34 + 0.09 * sin(bearing * 3.0 + 0.7) + 0.06 * sin(bearing * 8.0) + 0.03 * sin(bearing * 19.0);
    \\    float beds = smoothstep(0.42, 0.58, swell(vec2(2.3, climb * 34.0 + sin(bearing * 5.0))).x);
    \\    vec3 cliffs = mix(vec3(0.55, 0.32, 0.235), vec3(0.80, 0.63, 0.51), beds * smoothstep(0.10, 0.17, climb));
    \\    cliffs = mix(vec3(0.70, 0.57, 0.47), cliffs, smoothstep(0.03, 0.09, climb)) * lit * 0.8;
    \\    sky = mix(cliffs, sky, smoothstep(ridge - 0.03, ridge + 0.05, climb));
    \\    vec3 deep = mix(vec3(0.185, 0.245, 0.165), vec3(0.040, 0.235, 0.190), smoothstep(0.10, 0.95, depth));
    \\    deep = mix(deep, vec3(0.018, 0.165, 0.150), smoothstep(0.8, 2.3, depth)) * (1.0 + 0.16 * (sa - sb) * near);
    \\#elif defined(OPEN_SEA)
    \\    vec3 deep = SEA_DEEP;
    \\#else
    \\    vec3 deep = mix(mix(SEA_DEEP, mix(LAKE_SHOAL, LAKE_BASIN, clamp(depth * 0.36, 0.0, 1.0)), lake), vec3(0.045, 0.205, 0.235), pond);
    \\#endif
    \\#if defined(PARK_POND) || defined(FOREST_LAKE)
    \\#ifndef MOBILE_ENV
    \\    // For these two basins setSea pins one panoramic capture across the bank.
    \\    if (probeOn > 0.5) {
    \\        vec2 uv = vec2(atan(r.z, r.x) * 0.159155 + 0.5, acos(clamp(r.y,0.0,1.0)) * 0.31831);
    \\        sky = mix(sky, textureLod(probeMap, uv, 1.2).rgb, 0.70);
    \\    }
    \\#endif
    \\#ifdef PARK_POND
    \\    fres = min(0.94, fres + 0.06 * e + 0.03 * e2);
    \\    alpha = fres + (1.0 - fres) * body;
    \\#endif
    \\#endif
    \\    vec3 water = mix(deep * lit, SEA_SKY, fres / max(alpha, 0.001)) + sunLight.rgb * glint;
    \\#ifdef FOREST_LAKE
    \\    // Six 3.2 m deck sections along the 2.6 rad pier in forest.lakeshore.
    \\    vec2 dock = abs(mat2(-0.8569, 0.5155, 0.5155, 0.8569) * radial - vec2(16.0, 0.0));
    \\    float shade = smoothstep(0.0, 1.4, max(dock.x - 9.6, dock.y - 1.45));
    \\    vec3 c = water * mix(0.53, 1.0, shade) * mix(0.72, 1.0, smoothstep(0.0, 1.5, off));
    \\    const float foam = 0.0;
    \\#else
    \\    highp float tide = t * 0.8 + sa * 1.1 + (p.x + p.y) * 0.11;
    \\    float lap = off - 0.35 - 0.3 * sin(tide);
    \\    float foam = (1.0 - smoothstep(0.0, 0.85, abs(lap))) * smoothstep(-0.25, 0.55, sb * 0.6 + sa * 0.4 + 0.15);
    \\#ifdef ISLAND_SWELL
    \\    // A narrow broken leading edge and a wider wash on the retreat.
    \\    float crest = 1.0 - smoothstep(0.035, 0.26, abs(lap + sb * 0.42));
    \\    float wash = (1.0 - smoothstep(0.07, 1.18, off)) * smoothstep(-0.42, 0.46, sa - sb);
    \\    foam = max(foam * 0.67, crest * smoothstep(-0.55, 0.12, sa + sb)) + wash * 0.36;
    \\    foam = min(foam, 1.0) * (1.0 - smoothstep(50.0, 165.0, dist));
    \\#else
    \\    foam *= (1.0 - pond) * mix(0.53, 0.075, lake);
    \\#endif
    \\    vec3 c = mix(water, vec3(0.78, 0.82, 0.81), foam * 0.5);
    \\#endif
    \\#ifdef STILL_SEA
    \\    if (still > 0.0) return mix(vec4(airFog(c, dist), max(alpha, foam * 0.36)), stillSea(p, off, dist, lit), still);
    \\#endif
    \\    return vec4(airFog(c, dist), max(alpha, foam * 0.36) * smoothstep(0.0, 0.22, off));
    \\}
    \\#if defined(WET_SNOW) && !defined(TERRAIN_BAKE)
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\vec2 hash2(highp ivec2 i) {
    \\    uint k = uint(i.x) * 374761393u + uint(i.y) * 668265263u;
    \\    k = (k ^ (k >> 13u)) * 1274126177u;
    \\    k ^= k >> 16u;
    \\    return vec2(uvec2(k, k >> 12u) & 4095u) / 4095.0;
    \\}
    \\uniform sampler2D snowGrain;
    \\uniform sampler2D snowFoot;
    \\uniform sampler2D snowRock;
    \\uniform sampler2D snowMap;
    \\uniform sampler2D snowRoad;
    \\uniform sampler2D snowPond;
    \\uniform sampler2D snowMirror;
    \\const mat2 SPIN_A = mat2(0.7986, 0.6018, -0.6018, 0.7986);
    \\const mat2 SPIN_B = mat2(0.2588, -0.9659, 0.9659, 0.2588);
    \\float roadLat = 99.0;
    \\float slushy = 0.0;
    \\vec3 sunStain(vec3 baked) {
    \\    float mean = max(dot(baked, vec3(0.3333)), 0.03);
    \\    float warmth = (baked.r - baked.b) / mean;
    \\    vec3 hue = sunLight.rgb / max(dot(sunLight.rgb, vec3(0.3333)), 0.01);
    \\    float low = smoothstep(0.18, 0.55, 1.0 - sunLight.b / max(sunLight.r, 0.01));
    \\    vec3 stain = mix(vec3(1.0), hue, low * smoothstep(0.12, 0.6, warmth / max(hue.r - hue.b, 0.1)));
    \\    float night = smoothstep(0.0, 0.3, 1.0 - sunLight.r / max(sunLight.b, 0.01)) * smoothstep(4.4, 5.4, roadLat) * smoothstep(0.0, 0.1, warmth);
    \\    return mix(stain, baked / mean, night);
    \\}
    \\vec3 packedSnow(vec3 col, vec3 baked, vec3 n, float dist) {
    \\    highp vec2 lake = worldPos.xz - vec2(56.0, -6.0);
    \\    if (dot(lake, lake) < 104.0) return col;
    \\    float warmSun = smoothstep(0.16, 0.38, 1.0 - sunLight.b / max(sunLight.r, 0.01));
    \\    float mean = max(dot(baked, vec3(0.3333)), 0.025);
    \\    vec3 hue = baked / mean;
    \\    vec3 stain = mix(sunStain(baked), hue, warmSun);
    \\    baked /= max(stain, vec3(0.05));
    \\    float pale = dot(baked, vec3(0.3333));
    \\    float snow = smoothstep(0.3, 0.42, pale + 0.5 * max(baked.b - baked.r, 0.0)) * (1.0 - smoothstep(0.09, 0.17, baked.g - baked.r)) * (1.0 - smoothstep(0.03, 0.10, (baked.r - baked.b) / max(pale, 0.05))) * smoothstep(0.62, 0.8, n.y);
    \\    snow = mix(snow, smoothstep(0.15, 0.32, mean) * smoothstep(0.62, 0.8, n.y), warmSun);
    \\    if (snow < 0.01 || slushy > 0.99) return col;
    \\    highp vec2 p = worldPos.xz;
    \\    vec2 sun = sunDir.xz / max(length(sunDir.xz), 0.05);
    \\    float rake = length(sunDir.xz) / max(sunDir.y, 0.35);
    \\    vec4 low = texture(snowMap, (p + 88.0) * 0.0056818);
    \\    vec4 g1 = texture(snowGrain, SPIN_A * p * 0.125, -0.6);
    \\    vec4 g2 = texture(snowGrain, SPIN_B * p * 0.0463 + 0.31, -0.6);
    \\    float amp = mix(0.42, 1.12, low.z);
    \\    vec2 tilt = (low.xy - 0.5) * 1.1 + ((g1.xy - 0.5) * SPIN_A * 0.95 + (g2.xy - 0.5) * SPIN_B * 0.55) * amp;
    \\    float hollow = ((g1.z - 0.5) * 0.36 + (g2.z - 0.5) * 0.18) * amp;
    \\    float crisp = 1.0 - smoothstep(14.0, 46.0, dist);
    \\    if (crisp > 0.02) {
    \\        vec4 g3 = texture(snowGrain, SPIN_B * p * 0.41 + 0.23, -0.7);
    \\        vec4 g4 = texture(snowGrain, SPIN_A * p * 1.37 + 0.61, -0.7);
    \\        tilt += ((g3.xy - 0.5) * SPIN_B * 1.25 + (g4.xy - 0.5) * SPIN_A * 1.05) * crisp;
    \\        hollow += ((g3.z - 0.5) * 0.34 + (g4.z - 0.5) * 0.30) * crisp;
    \\    }
    \\    float delta = -dot(tilt, sun) * rake * 0.70 * (1.0 - 0.55 * RAIN_AMOUNT) - max(hollow, 0.0) * 0.45;
    \\    float pit = 0.0;
    \\    float near = 1.0 - smoothstep(24.0, 62.0, dist);
    \\    if (near > 0.02) {
    \\        vec4 f = textureLod(snowFoot, p * 0.125, log2(max(dist * 0.12, 1.0)));
    \\        float here = near * (1.0 - smoothstep(0.0, 0.08, f.w - mix(0.22, 0.86, low.w)));
    \\        delta -= dot(f.xy - 0.5, sun) * 2.7 * rake * 0.62 * here;
    \\        pit = f.z * 0.09 * here;
    \\    }
    \\    float open = smoothstep(0.42, 0.62, pale);
    \\    float light = mix(dot(col, vec3(0.3333)), pale, 0.88) * (0.935 + clamp(delta * 0.82, -0.29, 0.22) * mix(0.42, 1.0, open)) * (1.0 - pit);
    \\    light -= max(light - 0.80, 0.0) * 0.40;
    \\    vec3 powder = light * mix(vec3(0.905, 0.98, 1.115), vec3(0.992, 0.996, 1.010), smoothstep(0.34, 0.70, light));
    \\    if (dist < 16.0) {
    \\        highp vec2 g = p * 58.0;
    \\        vec2 h = hash2(ivec2(floor(g)));
    \\        vec3 v = normalize(viewPos - worldPos);
    \\        float tilt = fract(h.y * 7.0 + dot(v, vec3(9.0, 13.0, 11.0)));
    \\        float flash = step(0.986, h.x) * smoothstep(0.86, 1.0, tilt) * (1.0 - smoothstep(0.15, 0.5, length(fract(g) - 0.5)));
    \\        powder += flash * 0.42 * open * (1.0 - smoothstep(4.0, 16.0, dist)) * sunLight.rgb;
    \\    }
    \\    // The powder already carries blue skylight. Keep the sun colour on the lit side.
    \\    vec3 evening = mix(vec3(1.0), hue, mix(0.12, 1.0, smoothstep(-0.25, 0.44, hue.r - hue.b)));
    \\    powder *= mix(mix(vec3(1.0), vec3(stain.r, max(stain.g, 1.0), stain.b), 0.8), evening, warmSun);
    \\    return mix(col, powder, snow * 0.94 * (1.0 - slushy));
    \\}
    \\#endif
    \\// Only Alpine's level pond. Use its blue-green mask to preserve the snow lip.
    \\vec3 frozenPond(vec3 col, float dist) {
    \\    highp vec2 p = worldPos.xz - vec2(56.0, -6.0);
    \\    float d2 = dot(p,p);
    \\    if (d2 > 200.0 || worldNormal.y < 0.94) return col;
    \\    float film = (1.0 - smoothstep(118.0, 172.0, d2)) * smoothstep(0.065, 0.19, col.b - col.r);
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\    film = mix(film, 1.0 - smoothstep(118.0, 172.0, d2), smoothstep(0.18, 0.55, 1.0 - sunLight.b / max(sunLight.r, 0.01)));
    \\#endif
    \\    vec3 v = normalize(viewPos - worldPos);
    \\    float skim = clamp(1.0 - v.y, 0.0, 1.0);
    \\    vec3 sheen = fogColor * vec3(0.82,0.91,0.97);
    \\#if !defined(MOBILE_ENV) && (defined(GL_ES) || defined(WEAK_CARD))
    \\    // The frozen lake and its walkable rim are inside the same probe cell.
    \\    if (probeOn > 0.5) {
    \\        vec3 ray = vec3(-v.x, v.y, -v.z);
    \\        float stable = smoothstep(20.0,26.0,viewPos.x) * (1.0 - smoothstep(14.0,18.6,abs(viewPos.z)));
    \\        float blur = 1.3;
    \\        vec2 uv = vec2(atan(ray.z,ray.x) * 0.159155 + 0.5, acos(clamp(ray.y,0.0,1.0)) * 0.31831);
    \\        sheen = mix(sheen, textureLod(probeMap, uv, blur).rgb, stable);
    \\    }
    \\#endif
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\    float lum = dot(col, vec3(0.45));
    \\    vec2 rub = (texture(snowGrain, p * 0.11).xy - 0.5) * 0.009 + (texture(snowGrain, p * vec2(0.62, 0.47), -0.5).xy - 0.5) * 0.021;
    \\    vec3 ray = normalize(vec3(rub.x - v.x, max(v.y, 0.02), rub.y - v.z));
    \\    vec3 far = vec3(p.x, 0.0, p.y);
    \\    float slant = max(dot(ray.xz, ray.xz), 0.01);
    \\    float along = dot(ray.xz, far.xz);
    \\    float away = dot(far, far);
    \\    float reach = 24.0;
    \\    vec3 seen = vec3(0.0);
    \\    float shown = 0.0;
    \\    for (int k = 0; k < 2; k++) {
    \\        vec3 to = far + ray * ((sqrt(max(along * along - slant * (away - reach * reach), 0.0)) - along) / slant);
    \\        vec2 flat_ = abs(to.xz);
    \\        float big = max(flat_.x, flat_.y);
    \\        float cell = flat_.x > flat_.y ? (to.x < 0.0 ? 0.0 : 2.0) : (to.z < 0.0 ? 1.0 : 3.0);
    \\        float side = cell < 0.5 ? -to.z : cell < 1.5 ? to.x : cell < 2.5 ? to.z : -to.x;
    \\        float rise = to.y / big;
    \\        vec4 hit = textureLod(snowMirror, vec2((cell + clamp(side / big * 0.5 + 0.5, 0.001, 0.999)) * 0.25, rise), 0.0);
    \\        reach = max(hit.a * 128.0, 14.0);
    \\        seen = hit.rgb;
    \\        shown = 1.0 - smoothstep(0.82, 0.98, rise);
    \\    }
    \\    sheen = mix(sheen, seen, shown);
    \\    vec4 ice = texture(snowPond, p / 36.0 + 0.5, -0.5);
    \\    vec4 fleck = texture(snowGrain, p * 0.21, -0.5);
    \\    float dust = ice.y * smoothstep(0.06, 0.54, ice.y + (fleck.z - 0.5) * 0.9 + (texture(snowGrain, p * 0.83, -0.5).w - 0.5) * 0.7);
    \\    vec3 clearIce = mix(vec3(0.034, 0.215, 0.235), vec3(0.068, 0.345, 0.355), ice.z) * (0.50 + 0.85 * lum) * (0.90 + 0.22 * fleck.w);
    \\    float mirror = (0.07 + 0.56 * skim * skim * skim) * (1.0 - min(dust, 0.8) * 0.8);
    \\    clearIce = mix(clearIce, sheen * mix(vec3(0.60, 0.98, 0.90), vec3(0.94, 1.0, 0.98), skim * skim), min(mirror, 0.85));
    \\    vec3 rimeTone = vec3(0.96, 0.93, 0.95) * (0.36 + 0.95 * lum);
    \\    clearIce = mix(clearIce, rimeTone, min(dust, 0.78));
    \\    clearIce = mix(clearIce, rimeTone * 1.05, min(ice.x, 0.60));
    \\    float day = (1.0 - smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01)));
    \\    float hem = smoothstep(112.0, 166.0, d2) * 0.95 + (ice.w - 0.5) * 0.7;
    \\    clearIce = mix(clearIce, mix(col, vec3(0.80, 0.84, 0.90) * (0.42 + dot(col, vec3(0.38))), day), smoothstep(0.46, 0.76, hem) * 0.94);
    \\    vec3 pond = mix(col, clearIce, film);
    \\    float shore = day * smoothstep(125.0, 168.0, d2) * smoothstep(0.03, 0.09, pond.g - pond.r);
    \\    return mix(pond, (0.12 + 0.95 * dot(pond, vec3(0.3333))) * vec3(0.96, 0.985, 1.06), shore);
    \\#else
    \\    // A chipped, branching stress seam with flat sections between the kinks.
    \\    highp vec2 q = mat2(0.82,-0.57,0.57,0.82) * p;
    \\    float seam = q.y - 1.8 + 0.47 * abs(q.x + 2.1) - 0.55 * abs(q.x - 0.4)
    \\                 + 0.22 * abs(q.x - 2.6) - 0.21 * abs(q.x - 4.1);
    \\    float hair = min(abs(seam), abs(seam - 0.55 * (q.x + 2.1)) + max(0.0,-2.1-q.x));
    \\    float width = 0.011 + dist * 0.0009;
    \\    float split = (1.0 - smoothstep(0.0, width, hair)) * clamp(0.017 / width,0.0,1.0);
    \\    vec3 clearIce = col * vec3(0.80,1.0,0.86);
    \\    clearIce = mix(clearIce, sheen, 0.055 + 0.37 * skim * skim * skim);
    \\    return mix(col, clearIce + vec3(0.43,0.39,0.32) * split, film);
    \\#endif
    \\}
    \\#endif
    \\vec3 wetBank(vec3 land) {
    \\    highp vec2 guv = (worldPos.xz + groundXf.x) * groundXf.y;
    \\    float enc = texture(groundMap, guv).a;
    \\#if defined(STRATA) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    float damp = smoothstep(0.285, 0.335, enc);
    \\#else
    \\    float damp = smoothstep(0.195, 0.322, enc);
    \\#endif
    \\#if defined(BIG_GROUND) && defined(CLEAN_ROAD)
    \\    // Battle Island paint already shades the tidal wash.
    \\    damp *= 0.60 * (1.0 - smoothstep(-0.04, 0.85, worldPos.y));
    \\#endif
    \\    return land * mix(vec3(1.0), vec3(0.54, 0.67, 0.70), damp);
    \\}
    \\
;

const lit_fs_grain =
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\    float grainDist = dist;
    \\#ifdef DRESSED
    \\    if (dressed) grainDist = 1e4;
    \\    else
    \\#endif
    \\#ifdef SPARE
    \\    if (abs(diffuseTag * 255.0 - 248.0) < 0.5) {
    \\#else
    \\    if (diffuseTag > 247.5 / 255.0 && diffuseTag < 254.5 / 255.0) {
    \\#endif
    \\        highp vec3 dX = dFdx(worldPos), dY = dFdy(worldPos);
    \\        highp vec3 sight = (viewPos - worldPos) / max(dist, 0.001);
    \\        float span = sqrt(abs(dot(cross(dX, dY), sight)));
    \\        grainDist = clamp(span / 0.0013, dist * 0.30, dist);
    \\    }
    \\    if (abs(diffuseTag * 255.0 - 248.0) < 0.5 && grainDist < 18.0) {
    \\        vec3 face = abs(worldNormal);
    \\        vec2 plane = face.y > max(face.x, face.z) ? worldPos.xz : (face.x > face.z ? worldPos.zy : worldPos.xy);
    \\        float coat = texture(matLib, vec3(plane * 0.73, 15.0)).r;
    \\        float grain = texture(matLib, vec3(plane * mat2(1.51, -0.74, 0.74, 1.51), 27.0)).r - 0.5;
    \\        float high = max(texel.r, max(texel.g, texel.b));
    \\        float paint = smoothstep(0.06, 0.25, high - min(texel.r, min(texel.g, texel.b)));
    \\        float wear = 1.0 - smoothstep(0.325, 0.424, coat + 0.36 * grain);
    \\        float reach = (1.0 - smoothstep(8.0, 18.0, grainDist)) * smoothstep(0.08, 0.30, high);
    \\        float tooth = (coat - 0.495) * 1.26 + grain * 1.38;
    \\        vec3 exposed = mix(vec3(0.39, 0.21, 0.115), vec3(0.57, 0.55, 0.50), smoothstep(-0.035, 0.075, grain));
    \\        base = mix(base, exposed * tint.rgb * colDiffuse.rgb, reach * wear * mix(0.32, 0.69, paint));
    \\        base *= 1.0 + reach * clamp(tooth, -0.28, 0.32);
    \\        vec3 dx = dFdx(worldPos), dy = dFdy(worldPos);
    \\        vec3 slope = dx * dFdx(tooth) + dy * dFdy(tooth);
    \\        n = normalize(n - slope * (reach * 0.64 * inversesqrt(max(dot(dx, dx) + dot(dy, dy), 1e-10))));
    \\    }
    \\    bool deck = abs(diffuseTag * 255.0 - 249.0) < 0.5;
    \\    bool sandstone = diffuseTag > 252.5 / 255.0 && diffuseTag < 254.5 / 255.0;
    \\    if ((deck || (diffuseTag > 250.5 / 255.0 && diffuseTag < 254.5 / 255.0)) && grainDist < 16.0 && fullGrain > 0.5) {
    \\        vec3 ga = abs(worldNormal);
    \\        bool flatOn = ga.y > max(ga.x, ga.z);
    \\        highp vec2 gp = flatOn ? worldPos.xz : (ga.x > ga.z ? worldPos.zy : worldPos.xy);
    \\        vec3 axisA = flatOn || ga.x <= ga.z ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 0.0, 1.0);
    \\        vec3 axisB = flatOn ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
    \\        float px = grainDist * 0.0013;
    \\        float warm = sandstone ? 0.0 : smoothstep(0.2, 0.38, (texel.r - texel.b) / max(texel.r, 0.05)) * smoothstep(0.42, 0.56, texel.g / max(texel.r, 0.05)) * step(texel.g, texel.r);
    \\        if (abs(tint.a * 255.0 - 253.0) < 1.5) warm = 0.0;
    \\        float pane = smoothstep(0.03, 0.12, texel.b - texel.r) * (1.0 - smoothstep(0.3, 0.45, texel.g));
    \\        float paint = 0.0;
    \\        float turn = 0.0;
    \\        if (!deck && diffuseTag < 251.5 / 255.0) {
    \\            float red = smoothstep(0.075, 0.16, texel.r - max(texel.g, texel.b)) * (1.0 - smoothstep(0.46, 0.65, texel.g / max(texel.r, 0.05)));
    \\            float green = smoothstep(0.04, 0.085, texel.g - max(texel.r, texel.b));
    \\            float blue = smoothstep(0.48, 0.58, texel.b) * smoothstep(0.06, 0.14, texel.b - texel.r);
    \\            paint = max(red, max(green, blue));
    \\            turn = red;
    \\        }
    \\        float wood = max(warm, paint);
    \\        vec3 mineral = wood < 0.98 ? micro(gp, px, vec3(8.0, 27.0, 88.0), vec3(0.045, 0.075, 0.12)) : vec3(0.0);
    \\        vec3 grown = vec3(0.0);
    \\        highp vec2 px1 = dFdx(gp), px2 = dFdy(gp);
    \\        highp vec2 uv1 = dFdx(uv), uv2 = dFdy(uv);
    \\        float board = deck && flatOn ? smoothstep(0.24, 0.4, texel.b / max(texel.g, 0.05)) * warm : 0.0;
    \\        if (board > 0.0) gp.y += board * 0.002 * sin(gp.x * 4.0 + gp.y * 14.0);
    \\        if (warm > 0.02 && board < 0.99 && px * 85.0 < 0.62) {
    \\            float dA = dot(textureLod(texture0, uv, 2.0).rgb, vec3(1.0));
    \\            highp float det = px1.x * px2.y - px1.y * px2.x;
    \\            highp vec2 ua = (uv1 * px2.y - uv2 * px1.y) / (abs(det) > 1e-12 ? det : 1e-12) * 0.02;
    \\            highp vec2 ub = (uv2 * px1.x - uv1 * px2.x) / (abs(det) > 1e-12 ? det : 1e-12) * 0.02;
    \\            float across = abs(dot(textureLod(texture0, uv + ua, 2.0).rgb, vec3(1.0)) - dA) + abs(dot(textureLod(texture0, uv - ua, 2.0).rgb, vec3(1.0)) - dA);
    \\            float along = abs(dot(textureLod(texture0, uv + ub, 2.0).rgb, vec3(1.0)) - dA) + abs(dot(textureLod(texture0, uv - ub, 2.0).rgb, vec3(1.0)) - dA);
    \\            float direction = smoothstep(0.4, 0.6, (across + 0.004) / (across + along + 0.008));
    \\            turn = mix(turn, direction, (1.0 - board) * (1.0 - smoothstep(0.30, 0.62, px * 85.0)));
    \\        }
    \\        if (wood > 0.02) {
    \\            vec2 footprint = max(vec2(px), max(abs(px1), abs(px2)));
    \\            if (turn < 0.99) grown += fibres(gp, footprint.y, vec2(2.15, 22.0)) * (1.0 - turn);
    \\            if (turn > 0.01) grown += fibres(gp, footprint.x, vec2(22.0, 2.15)) * turn;
    \\        }
    \\        vec3 grit = mix(mineral, grown, wood) * (1.0 - wallGrain.z) * (1.0 - pane) * (1.0 - smoothstep(9.0, 16.0, grainDist));
    \\        float hold = 1.05 - 0.6 * smoothstep(0.45, 0.8, dot(texel.rgb, vec3(0.3333)));
    \\        if (board > 0.0) {
    \\            float timber = (1.0 - smoothstep(9.0, 16.0, grainDist)) * board;
    \\            base *= mix(vec3(1.0), vec3(0.90, 0.92, 0.94), timber);
    \\            hold = mix(hold, 1.05, board);
    \\        }
    \\        base *= clamp(1.0 + grit.x * hold, 0.62, 1.34);
    \\        n = normalize(n - (axisA * grit.y + axisB * grit.z) * 0.85);
    \\    }
    \\    if (diffuseTag > 250.5 / 255.0 && diffuseTag < 254.5 / 255.0 && grainDist < 45.0 && abs(n.y) < 0.4) {
    \\        float pale = smoothstep(0.5, 0.68, texel.g) * (1.0 - smoothstep(0.16, 0.3, (texel.r - texel.b) / max(texel.r, 0.05)));
    \\        highp vec2 wp = abs(n.x) > abs(n.z) ? worldPos.zy : worldPos.xy;
    \\        highp vec2 wx = dFdx(wp) * 0.37;
    \\        highp vec2 wy = dFdy(wp) * 0.37;
    \\        if (pale > 0.0) {
    \\        vec2 rake = vec2(abs(n.x) > abs(n.z) ? sunDir.z : sunDir.x, sunDir.y) * 0.03;
    \\        float trowel = textureGrad(matLib, vec3(wp * 0.37, 1.0), wx, wy).r - textureGrad(matLib, vec3((wp + rake * 2.2) * 0.37, 1.0), wx, wy).r;
    \\        trowel += 0.7 * (textureGrad(matLib, vec3(wp * 1.3 + 0.4, 1.0), wx * 3.513514, wy * 3.513514).r - textureGrad(matLib, vec3((wp + rake) * 1.3 + 0.4, 1.0), wx * 3.513514, wy * 3.513514).r);
    \\        float raked = wallGrain.x;
    \\        if (wallGrain.y < wallGrain.x) raked = mix(wallGrain.y, wallGrain.x, dot(normalize(worldNormal), sunDir) > 0.02 ? staticVary(dist) : 0.0);
    \\        base *= clamp(1.0 + trowel * raked * pale * (1.0 - smoothstep(22.0, 45.0, dist)), 0.72, 1.18);
    \\        }
    \\    }
    \\    if (abs(diffuseTag * 255.0 - 253.0) < 0.5) {
    \\        vec3 faceNormal = normalize(worldNormal);
    \\        highp float along = dot(worldPos.xz, vec2(0.819152, 0.573576));
    \\        float reach = length(worldPos.xz);
    \\        float bed = reach > 68.0 && max(abs(worldPos.x), abs(worldPos.z)) > 71.0 ? smoothstep(-1.45, 1.45, worldPos.y - 10.6 - 2.6 * sin(along * 0.043 + 0.8) + (swell(vec2(along * 0.4, worldPos.y * 0.5)).x - 0.5) * 2.0) : 1.0;
    \\        vec4 rock = bed > 0.0 ? faced(worldPos, faceNormal, dist * 0.0011, 1.0) : vec4(0.0);
    \\        if (bed < 1.0) rock = mix(faced(worldPos, faceNormal, dist * 0.0011, 0.0), rock, bed);
    \\        float worn = 0.55 * dot(tint.rgb * colDiffuse.rgb, vec3(0.3, 0.59, 0.11));
    \\        float side = 1.0 - smoothstep(0.60, 0.86, abs(faceNormal.y));
    \\        vec3 cap = vec3(0.655, 0.535, 0.470) * (0.85 + 0.3 * swell(worldPos.xz * 1.1).x);
    \\        float lone = 1.0 - smoothstep(6.0, 7.5, length(worldPos.xz - vec2(-60.0, -60.0)));
    \\        if (lone > 0.0) {
    \\            vec3 lump = micro(vec2(worldPos.x + worldPos.z * 0.65, worldPos.y - worldPos.z * 0.35), dist * 0.0011, vec3(0.75, 2.1, 6.3), vec3(0.20, 0.26, 0.20));
    \\            vec3 body = vec3(0.504, 0.366, 0.303) * (1.0 + 0.50 * lump.x);
    \\            rock = mix(rock, vec4(body, 1.0 + 0.16 * (rock.a - 1.0)), lone);
    \\        }
    \\        // The painted mesa carries continuous mineral detail across the
    \\        // world-space projections. Let it break up the procedural bands.
    \\        vec3 stone = mix(cap, rock.rgb * rock.a, side) * vec3(1.03, 0.93, 0.86);
    \\        vec3 oxide = texel.rgb * vec3(0.93, 1.05, 1.12);
    \\        float nearFace = 1.0 - smoothstep(32.0, 94.0, dist);
    \\        float tooth = textureLod(matLib, vec3(vec2(along, worldPos.y) * vec2(0.41, 0.54), 24.0),
    \\            max(0.0, log2(max(0.001, dist * 0.29)))).r;
    \\        base = mix(stone, oxide, 0.28 + 0.27 * nearFace) * clamp(0.60 + worn * 0.90, 0.60, 1.12);
    \\        base *= 1.0 + nearFace * clamp((tooth - 0.5) * 0.65, -0.21, 0.21);
    \\    }
    \\    if (sandstone && dist < 36.0) {
    \\        float seen = 1.0 - smoothstep(17.0, 36.0, dist);
    \\        highp vec2 bedrock = vec2(worldPos.x * 1.7 + worldPos.z * 0.84, worldPos.y * 2.3 - worldPos.z * 0.43);
    \\        highp vec2 crosscut = vec2(worldPos.z * 2.1 - worldPos.x * 0.75, worldPos.y * 1.3 + worldPos.x * 0.38);
    \\        vec3 jointA = swell(bedrock + 1.73);
    \\        vec3 jointB = swell(crosscut - 2.91);
    \\        vec3 chips = micro(vec2(worldPos.x - worldPos.z * 0.63, worldPos.y + worldPos.z * 0.47), dist * 0.0014, vec3(4.3, 11.1, 25.7), vec3(0.11, 0.095, 0.07));
    \\        vec3 slopeA = vec3(1.07, 0.27, -0.74);
    \\        vec3 slopeB = vec3(-0.31, 1.52, 0.56);
    \\        vec2 cuts = fract(vec2(dot(worldPos, slopeA), dot(worldPos, slopeB)) + vec2(0.41, 0.34) * (vec2(jointB.x, jointA.x) - 0.5) + chips.x * 0.265) - 0.5;
    \\        vec2 gates = smoothstep(vec2(0.34, 0.39), vec2(0.64, 0.71), vec2(jointA.x, jointB.x));
    \\        float width = 0.015 + 0.0011 * dist;
    \\        vec2 groove = 1.0 - smoothstep(vec2(0.0), vec2(width), abs(cuts));
    \\        float openCut = max(groove.x * gates.x, groove.y * gates.y);
    \\        vec2 bevel = gates * sign(cuts) * (1.0 - smoothstep(vec2(width * 0.5), vec2(width * 3.6), abs(cuts)));
    \\        vec3 rake = slopeA * bevel.x + slopeB * bevel.y;
    \\        rake -= n * dot(n, rake);
    \\        n = normalize(n - seen * (0.29 * rake + vec3(chips.y, chips.z, -chips.y * 0.63 + chips.z * 0.47)));
    \\        float rim = max(0.0, -dot(sunDir, rake));
    \\        base *= 1.0 + seen * (chips.x - 0.49 * openCut + 0.17 * rim);
    \\    }
    \\    if (abs(diffuseTag * 255.0 - 251.0) < 0.5 && dist < 120.0) {
    \\#ifdef SPARE
    \\        float lit = max(texel.r, max(texel.g, texel.b));
    \\        float glazed = (1.0 - smoothstep(0.36, 0.48, lit)) * smoothstep(0.03, 0.07, lit) * (1.0 - smoothstep(0.0, 0.035, texel.r - texel.b)) * (1.0 - smoothstep(0.012, 0.04, texel.g - max(texel.r, texel.b))) * step(abs(n.y), 0.3);
    \\        if (glazed > 0.0) {
    \\            vec3 far = textureLod(texture0, uv, 3.0).rgb;
    \\            glazed *= (1.0 - smoothstep(0.34, 0.44, max(far.r, max(far.g, far.b)))) * (1.0 - smoothstep(0.0, 0.035, far.r - far.b));
    \\        }
    \\#else
    \\        vec3 far = textureLod(texture0, uv, 3.0).rgb;
    \\        vec2 dim = vec2(max(texel.r, max(texel.g, texel.b)), max(far.r, max(far.g, far.b)));
    \\        float glazed = (1.0 - smoothstep(0.36, 0.48, dim.x)) * (1.0 - smoothstep(0.34, 0.44, dim.y)) * smoothstep(0.03, 0.07, dim.x) * (1.0 - smoothstep(0.0, 0.035, texel.r - texel.b)) * (1.0 - smoothstep(0.0, 0.035, far.r - far.b)) * (1.0 - smoothstep(0.012, 0.04, texel.g - max(texel.r, texel.b))) * step(abs(n.y), 0.3);
    \\#endif
    \\        if (glazed > 0.0) {
    \\            vec3 eye = (viewPos - worldPos) / max(dist, 0.001);
    \\            vec3 plane = normalize(normalize(worldNormal) + vec3(0.012 * sin(worldPos.y * 5.0 + worldPos.x * 3.0), 0.02 * sin(worldPos.x * 4.0 + worldPos.z * 3.0), 0.012 * sin(worldPos.y * 4.0)));
    \\            float edge = 1.0 - clamp(abs(dot(eye, plane)), 0.0, 1.0);
    \\            vec3 seen = pow(max(min(reflectedSky(reflect(-eye, plane), 0.10), vec3(1.0)), vec3(0.0)), vec3(0.4545));
    \\            paneSky = seen * glazed * mix(0.10, 0.43, edge * edge * edge) * (1.0 - smoothstep(60.0, 120.0, dist));
    \\            base *= 1.0 - 0.35 * glazed * (1.0 - smoothstep(60.0, 120.0, dist));
    \\        }
    \\#ifdef SPARE
    \\        if (worldPos.y < 1.65 && abs(n.y) < 0.6)
    \\#endif
    \\        {
    \\            float foot = (1.0 - smoothstep(0.05, 1.25, worldPos.y + (swell(vec2(worldPos.x + worldPos.z, worldPos.y * 0.7) * 1.3).x - 0.5) * 0.8)) * (1.0 - smoothstep(0.3, 0.6, abs(n.y))) * (1.0 - glazed);
    \\            base = mix(base, vec3(0.62, 0.505, 0.42) * (0.72 + 0.6 * dot(base, vec3(0.3333))), foot * 0.42);
    \\        }
    \\    }
    \\    if (abs(diffuseTag * 255.0 - 250.0) < 0.5) {
    \\        // A normal map can flip the dominant axis every pixel on a diagonal face.
    \\        // Keep the strata and erosion in two continuous, perpendicular world frames.
    \\        const highp vec2 strata = vec2(0.819152, 0.573576);
    \\        highp float along = dot(worldPos.xz, strata);
    \\        highp float across = dot(worldPos.xz, vec2(-strata.y, strata.x));
    \\        vec3 faceNormal = normalize(worldNormal);
    \\        float px = dist * 0.0011;
    \\#ifdef MODEST
    \\        float farBed = smoothstep(52.0, 66.0, dist);
    \\#else
    \\        float farBed = smoothstep(38.0, 86.0, dist);
    \\#endif
    \\        vec4 rock = farBed < 1.0 ? bedding(worldPos, along, px) : vec4(0.0);
    \\        if (farBed > 0.0) {
    \\            vec4 cliff = faced(worldPos * 0.82, faceNormal, px * 0.82, 1.0);
    \\            cliff.rgb *= vec3(1.20, 1.14, 1.11);
    \\            rock = mix(rock, cliff, farBed);
    \\        }
    \\        highp float h = worldPos.y + (swell(worldPos.xz * 0.047).x - 0.5) * 2.6 + (swell(vec2(along * 0.63, worldPos.y * 0.9) + 4.7).x - 0.5) * 0.36;
    \\        float form = rock.a;
    \\        for (int k = 0; k < 2; k++) {
    \\            float rate = k == 0 ? 1.54 : 5.6;
    \\#ifdef MODEST
    \\            if (px * rate >= 0.36) break;
    \\#else
    \\            if (px * rate >= 0.55) break;
    \\#endif
    \\            // Erosion crosses the bedding. A continuous offset prevents horizontal seams.
    \\            vec3 erosion = swell(vec2(across * 0.47, h * 0.23) * rate);
    \\            highp float row = h * rate + erosion.x * 0.86;
    \\            float seat = fract(row);
    \\            float wide = px * rate;
    \\#ifdef MODEST
    \\            float seen = 1.0 - smoothstep(0.16, 0.36, wide);
    \\#else
    \\            float seen = 1.0 - smoothstep(0.20, 0.55, wide);
    \\#endif
    \\            float tone = swell(vec2(floor(row) * 5.31 + 0.5, along * 0.13 + float(k) * 17.0)).x - 0.5;
    \\            float groove = 1.0 - smoothstep(0.05, 0.16 + wide, seat);
    \\            float edge = smoothstep(0.70, 0.92, seat) * (1.0 - smoothstep(0.96, 1.0, seat));
    \\            float intact = smoothstep(0.30, 0.67, erosion.x);
    \\            form *= 1.0 + seen * (tone * 0.23 + intact * (edge * 0.12 - groove * 0.29) + 0.10 * erosion.y);
    \\        }
    \\        float worn = clamp(0.70 + dot(base, vec3(0.3, 0.59, 0.11)) * 0.95, 0.80, 1.10);
    \\        float side = 1.0 - smoothstep(0.80, 0.97, abs(faceNormal.y));
    \\        vec3 grit = micro(abs(faceNormal.y) > 0.7 ? worldPos.xz : vec2(across, worldPos.y), px, vec3(3.1, 11.0, 37.0), vec3(0.13, 0.13, 0.12));
    \\        vec3 bed = rock.rgb * vec3(0.677, 0.657, 0.691);
    \\        // Use vertical erosion at the scale of the whole formation. Keep the
    \\        // recesses legible beyond the distance at which small strata disappear.
    \\        vec3 fold = swell(vec2(along * 0.225 + h * 0.034, h * 0.092));
    \\        float channel = 1.0 - smoothstep(0.04, 0.23, abs(fold.x - 0.42));
    \\        form *= 1.0 - channel * 0.24 + 0.14 * clamp(fold.y, -1.0, 1.0);
    \\        vec3 tangent = vec3(strata.x, 0.0, strata.y);
    \\        vec3 relief = tangent * (fold.y * 0.23) + vec3(-strata.y, 0.0, strata.x) * (grit.y * 0.27) + vec3(0.0, fold.z * 0.14 + grit.z * 0.27, 0.0);
    \\        n = normalize(n + side * (relief - n * dot(relief, n)));
    \\#ifdef MODEST
    \\        vec3 cap = vec3(0.52, 0.415, 0.345) * (0.84 + 0.32 * (side < 1.0 ? swell(worldPos.xz * 1.1).x : 0.0));
    \\#else
    \\        vec3 cap = vec3(0.52, 0.415, 0.345) * (0.84 + 0.32 * swell(worldPos.xz * 1.1).x);
    \\#endif
    \\        base = mix(cap, bed * max(form, 0.36), side) * worn * (1.0 + grit.x) * 0.86;
    \\    }
    \\#endif
    \\
;

const lit_fs_layer = lit_fs_grain ++
    \\#ifdef FXSW
    \\    if (layered > 0.5 && tint.a < 0.9393 && (fxBits & 1) == 0) {
    \\#elif defined(WALL_VERTEX)
    \\    if (tint.a < 0.9393) {
    \\#else
    \\    if (layered > 0.5 && tint.a < 0.9393) {
    \\#endif
    \\        float lay = floor(tint.a * 64.0 + 0.5);
    \\        float sl = mod(lay, 2.0) > 0.5 ? 31.5 + lay * 0.5 : lay * 0.5;
    \\        vec3 an = abs(n);
    \\        vec3 m = vec3(texture(matLib, vec3(uv * uvScale, sl)).r * 2.0);
    \\#ifndef WALL_VERTEX
    \\        if (layered > 3.5) {
    \\            base *= max(1.0 + (m - 1.0) * 0.85, vec3(0.0));
    \\        } else if (layered > 2.5) {
    \\            base *= max(1.0 + (m - 1.0) * 0.6, vec3(0.0));
    \\        } else
    \\#endif
    \\        {
    \\            highp vec2 duv = an.y > 0.6 ? worldPos.xz : (an.x > an.z ? worldPos.zy : worldPos.xy);
    \\            float dt = texture(matLib, vec3(duv * 0.12, 0.0)).r * 2.0;
    \\            if (layered > 1.5) {
    \\                base *= max(1.0 + (m - 1.0) * layerContrast, vec3(0.0)) * mix(1.0, dt, layerMacro);
    \\            } else {
    \\                base *= m * mix(1.0, dt, 0.15) * mix(0.9, 1.0, smoothstep(0.0, 1.1, propData.x));
    \\            }
    \\        }
    \\    }
    \\
;

const lit_fs_deco =
    \\    if (detail > 4.5 && detail < 5.5 && tint.a < 0.97) {
    \\#ifdef FLAT_STRUCTURE
    \\        // These boxes use layers 0 through 15, encoded as even values.
    \\        float lay = 2.0 * floor(tint.a * 32.0 + 0.5);
    \\#else
    \\        float lay = floor(tint.a * 64.0 + 0.5);
    \\#endif
    \\#if defined(NEON_ROAD) && !defined(RACE_SURFACE) && !defined(TERRAIN_BAKE)
    \\        if (lay == 60.0) {
    \\            float power = smoothstep(0.46, 0.95, max(max(tint.r, tint.g), tint.b));
    \\            vec3 lit = finish(toLinear(tint.rgb) * (0.72 + 2.96 * power), 0.85);
    \\            finalColor = vec4(airFog(lit, dist), 1.0);
    \\            return;
    \\        }
    \\#endif
    \\#ifndef RACE_SURFACE
    \\        float sl = mod(lay, 2.0) > 0.5 ? 31.5 + lay * 0.5 : lay * 0.5;
    \\        vec3 an = abs(n);
    \\        highp vec2 wuv = an.y > 0.6 ? worldPos.xz : (an.x > an.z ? worldPos.zy : worldPos.xy);
    \\#if defined(INDOOR_FLAG) && !defined(GL_ES)
    \\        if (lay == 30.0 && (an.y > 0.9 || min(abs(worldPos.y - 11.0), abs(worldPos.y - 2.6)) < 0.03) && max(tint.r, tint.b) < 0.22 && abs(tint.r - tint.b) < 0.005 && abs(worldPos.x - 735.65) > 0.5) {
    \\            float lean = dist * max(1.0, dist / max(viewPos.y - worldPos.y, 0.3)) * 0.00078;
    \\            lean = smoothstep(0.03, 0.20, lean);
    \\            base = mix(base, vec3(0.43, 0.405, 0.365), lean);
    \\            n = normalize(mix(n, vec3(0.0, 1.0, 0.0), lean));
    \\        }
    \\        if (lay == 14.0 && tint.b > 0.62 * tint.r) {
    \\            highp vec2 q = an.y > 0.6 ? worldPos.xz / vec2(0.56, 0.42) : vec2(wuv.x / 0.56, worldPos.y / 0.17);
    \\            highp float course = floor(q.y);
    \\            q.x += 0.5 * mod(course, 2.0) + 0.22 * sin(course * 2.7);
    \\            highp float sack = floor(q.x);
    \\            vec2 f = 2.0 * vec2(q.x - sack, q.y - course) - 1.0;
    \\            float pick = fract(sin(dot(vec2(mod(sack, 61.0), mod(course, 53.0)), vec2(12.99, 78.23))) * 437.58);
    \\            f.y += 0.14 * (pick - 0.5) * (1.0 - f.x * f.x);
    \\            float clear = 1.0 - smoothstep(28.0, 90.0, dist);
    \\            float soft = 0.05 + dist * 0.008;
    \\            float edge = 1.0 - pow(1.0 - f.x * f.x * f.x * f.x, 0.5) * (1.0 - f.y * f.y * f.y * f.y);
    \\            float seam = smoothstep(0.52 - soft, 0.98, edge);
    \\            base *= mix(0.84, (0.90 + 0.22 * pick) * (1.0 - 0.72 * seam), clear);
    \\            vec2 bulge = vec2(f.x * f.x * f.x * 0.75, f.y * 0.95) * clear;
    \\            if (an.y > 0.6) n = normalize(n + vec3(bulge.x, 0.0, bulge.y) * 0.7);
    \\            else n = normalize(n + (an.x > an.z ? vec3(0.0, bulge.y, bulge.x) : vec3(bulge.x, bulge.y, 0.0)));
    \\        }
    \\#endif
    \\#ifdef SLOPE_TILES
    \\        if (lay == 3.0) wuv = 1.9 * (an.x > an.z ? vec2(worldPos.z, sign(n.x) * worldPos.x) : vec2(worldPos.x, sign(n.z) * worldPos.z));
    \\#endif
    \\#endif
    \\#if !defined(RACE_SURFACE) && !defined(GL_ES)
    \\        if (lay == 26.0 && an.y > 0.6 && dist < 60.0) {
    \\            float grit = texture(matLib, vec3(worldPos.xz * 1.7, 45.0)).r - 0.5;
    \\            float flake = texture(matLib, vec3(worldPos.zx * 0.31, 14.0)).r - 0.5;
    \\            float wear = texture(matLib, vec3(worldPos.xz * vec2(0.0581, 0.0238), 48.0)).r;
    \\            float split = clamp(1.1 - (0.85 - wear) / max(0.0105, fwidth(wear) * 0.7), 0.0, 1.0);
    \\            float chips = max(smoothstep(0.0, 0.08, grit * 0.65 + flake * 1.05), split);
    \\            base = mix(base * (1.0 + grit * 0.35), vec3(0.23, 0.225, 0.22), chips * 0.85 * (1.0 - smoothstep(20.0, 60.0, dist)));
    \\        }
    \\#endif
    \\#if defined(SUBURB_DECOR) || defined(COMBAT_NO_PAINT)
    \\        // Ordinary structure layers never encode the racing surfaces.
    \\        {
    \\#else
    \\#ifndef ROADSIDE
    \\#ifndef RACE_SURFACE
    \\        float procedure = terrainEven.w > 0.5 ? frontierBend(worldPos.xz) : 0.0;
    \\        float study = terrainEven.w > 0.5 ? max(frontierStudy(worldPos.xz), procedure) : 0.0;
    \\#endif
    \\        // Highway asphalt, forest gravel and highway paint use codes 31, 33, and 35.
    \\#ifdef RACE_SURFACE
    \\        {
    \\#else
    \\        if (lay == 31.0 || lay == 35.0) {
    \\#endif
    \\#ifdef NEON_ROAD
    \\            const float frontier = 0.0;
    \\#elif defined(ROAD_KIND)
    \\            const float frontier = ROAD_KIND;
    \\#else
    \\            float frontier = terrainEven.w;
    \\#endif
    \\
++ road_grain ++
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(TERRAIN_BAKE)
    \\            float wear = texture(matLib, vec3(uv.x * (1.0 + frontier), uv.y, 48.0 + frontier), -0.45).r;
    \\            vec2 span = fwidth(uv) * vec2(512.0 * (1.0 + frontier), 512.0);
    \\            float footprint = max(span.x, span.y);
    \\            float blurred = smoothstep(0.85, 4.5, footprint);
    \\            float resolved = 1.0 - smoothstep(2.5, 9.0, footprint);
    \\            float onset = mix(0.763, 0.732, frontier) - 0.070 * blurred;
    \\            float edgeWidth = clamp(0.48 * fwidth(wear), 0.028, 0.100);
    \\            float broken = smoothstep(mix(0.63, 0.59, frontier), onset + 0.035, wear) * resolved;
    \\            float cracks = smoothstep(onset - edgeWidth, onset + edgeWidth, wear - aggregate * 0.12) * broken;
    \\#else
    \\            float wear = texture(matLib, vec3(uv.x * (1.0 + frontier), uv.y, 48.0 + frontier)).r;
    \\            float hairline = 1.0 / max(0.0105, fwidth(wear) * 0.7);
    \\            float cracks = clamp(1.35 - (0.825 - wear) * hairline, 0.0, 1.0) * min(1.0, 0.06 * hairline);
    \\#endif
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE)
    \\            // Anchor repairs to the city grid, independent of the repeated
    \\            // lane texture. Keep the grit in the pores when the car moves.
    \\            highp vec2 paving = worldPos.xz * mat2(0.023, -0.017, 0.017, 0.023);
    \\            float repair = texture(matLib, vec3(paving, 48.0), 2.0).r;
    \\            float sealed = smoothstep(0.49, 0.617, repair);
    \\            cracks *= 0.12 + 0.54 * (1.0 - sealed);
    \\            aggregate *= 0.76;
    \\#endif
    \\            roadShade = 1.0;
    \\            float exposedStone = smoothstep(0.039, 0.17, aggregate);
    \\            float patchTone = clamp(wear - mix(0.59, 0.45, frontier), mix(-0.21, -0.26, frontier), 0.06);
    \\            float surface = max(0.43, 1.04 + aggregate * mix(2.37, 2.74, frontier) + patchTone * 1.32 + exposedStone * mix(0.20, 0.29, frontier));
    \\            float dust = frontier * clamp(abs(10.0 * uv.x - 5.0) + aggregate - 4.0, 0.0, 1.0);
    \\            vec3 dustyEdge = vec3(0.292, 0.222, 0.160);
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(TERRAIN_BAKE)
    \\            float across = abs(uv.x - 0.5) * 17.2;
    \\            float shoulder = smoothstep(7.95, 8.59, across - aggregate * 1.2 - patchTone * 1.5) * resolved;
    \\            float scuff = smoothstep(0.035, 0.16, -patchTone) * resolved;
    \\            float lip = (broken - cracks) * (1.0 - blurred);
    \\            surface *= 1.0 - cracks * mix(0.48, 0.52, frontier) + lip * (0.035 + exposedStone * 0.24);
    \\            surface *= 1.0 - scuff * 0.062 + shoulder * clamp(aggregate * 1.55 + exposedStone * 0.12 - 0.055, -0.25, 0.29);
    \\#else
    \\            surface *= 1.0 - cracks * mix(0.285, 0.34, frontier);
    \\#endif
    \\            if (lay == 35.0) {
    \\                lampFace = max(base.r - base.b - 0.012, 0.0) * step(abs(base.g - base.b), 0.002);
    \\                base.r -= lampFace;
    \\#ifdef FRONTIER_HIGHWAY
    \\                // Paint only spans the centre, half lanes and outer edge.
    \\                // A linear ramp samples their wear without a cubic per pixel.
    \\                float edgePaint = abs(uv.x - 0.5) * 2.0;
    \\#else
    \\                float edgePaint = smoothstep(0.04, 0.39, abs(uv.x - 0.5));
    \\#endif
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(TERRAIN_BAKE)
    \\                float border = across < 1.0 ? min(across - 0.060, mix(0.205, 0.184, frontier) - across) :
    \\                    across < 6.0 ? 0.08 - abs(across - 4.3) : mix(0.085, 0.070, frontier) - abs(across - mix(8.20, 8.44, frontier));
    \\                float flake = (1.0 - smoothstep(0.002, 0.032, border)) * resolved;
    \\                float chips = smoothstep(mix(0.032, 0.037, frontier), mix(0.142, 0.12, frontier), -aggregate + edgePaint * 0.018 + flake * 0.043 + scuff * 0.016);
    \\#else
    \\                float chips = smoothstep(mix(0.032, 0.037, frontier), mix(0.142, 0.12, frontier), -aggregate + edgePaint * 0.018);
    \\#endif
    \\                chips = max(chips, cracks);
    \\                vec3 asphalt = mix(vec3(0.124, 0.126, 0.13), vec3(0.143, 0.143, 0.142), frontier);
    \\                asphalt = mix(asphalt * mix(1.65, 1.95, frontier), dustyEdge, dust) * surface;
    \\                base = mix(base * (0.93 + aggregate * 0.78), asphalt, chips * 0.94);
    \\            } else {
    \\#ifdef NEON_ROAD
    \\                base.rb = base.g * vec2(0.925, 1.146);
    \\#endif
    \\                float spill = max(base.r - base.b - 0.012, 0.0);
    \\                base.r -= spill;
    \\                lampFace = spill * surface;
    \\                roadGrey = ROAD_GREY;
    \\                base = mix(base * mix(1.65, 1.95, frontier), dustyEdge, dust) * surface;
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\                if (dist < 16.0) {
    \\                    highp vec2 cell = floor(worldPos.xz * 40.0);
    \\                    highp float pick = fract(sin(dot(mod(cell, 512.0), vec2(12.9898, 78.233))) * 4375.85);
    \\                    vec3 mineral = pick < 0.3 ? vec3(1.25, 1.0, 0.78) : pick < 0.5 ? vec3(0.9, 1.0, 1.2) : vec3(1.0);
    \\                    base *= mix(vec3(1.0), mineral, exposedStone * 0.8 * (1.0 - smoothstep(5.0, 16.0, dist)));
    \\                }
    \\#endif
    \\#ifndef ROAD_LIGHTMAP
    \\                matteAsphalt = 1.0;
    \\                asphaltReflectionCap = mix(0.69, 0.61, frontier);
    \\                highp vec3 dpX = dFdx(worldPos);
    \\                highp vec3 dpY = dFdy(worldPos);
    \\                highp vec3 gradX = cross(dpY, n);
    \\                highp vec3 gradY = cross(n, dpX);
    \\                highp float det = dot(dpX, gradX);
    \\                float relief = (aggregate * mix(0.0064, 0.0057, frontier) - cracks * mix(0.0014, 0.0011, frontier)) * (1.0 - smoothstep(22.0, 68.0, dist));
    \\                highp vec3 bump = sign(det) * (gradX * dFdx(relief) + gradY * dFdy(relief));
    \\                n = normalize(max(abs(det), 1e-6) * n - bump);
    \\#endif
    \\            }
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE)
    \\            float stripe = step(34.0, lay);
    \\            float height = max(viewPos.y - worldPos.y, 0.35);
    \\            highp vec2 delta = worldPos.xz - viewPos.xz;
    \\            float rim = clamp(1.0 - height / max(dist, 0.35), 0.0, 1.0);
    \\            float polish = smoothstep(0.018, 0.128, -patchTone + aggregate * 0.24);
    \\            float film = clamp(0.14 + 0.22 * polish + 0.16 * sealed + 0.62 * RAIN_AMOUNT - 1.32 * aggregate * (1.0 - 0.5 * RAIN_AMOUNT) - 0.5 * cracks, 0.04, 0.85);
    \\            base *= (1.13 - 0.24 * polish - 0.18 * film);
    \\            float facing = max(0.0, dot(delta, sunDir.xz) / max(dist, 0.35));
    \\            facing *= facing;
    \\            facing *= facing;
    \\            vec3 glint = vec3(0.032, 0.047, 0.085) + vec3(0.136, 0.066, 0.025) * (facing * facing);
    \\#ifdef OPEN_ASPHALT
    \\            const float deck = 0.0;
    \\            const float tunnel = 0.0;
    \\#else
    \\            float corridor = 1.0 - smoothstep(10.0, 14.0, abs(worldPos.x - 330.0));
    \\            float deck = corridor * (1.0 - smoothstep(85.0, 96.0, abs(worldPos.z)));
    \\#ifndef GL_ES
    \\            roadHood = deck;
    \\#endif
    \\            float tunnel = deck;
    \\            highp vec2 lamps = vec2(0.0);
    \\            if (corridor > 0.0 && abs(worldPos.z) < 144.0) {
    \\                lamps = worldPos.xz + delta * (8.155 / height);
    \\                highp float beyond = max(abs(lamps.y) - 90.0, 0.0);
    \\                highp float gateX = mix(lamps.x, worldPos.x, min(1.0, beyond / max(abs(lamps.y - worldPos.z), 0.001)));
    \\                float aperture = 1.0 - smoothstep(8.6, 11.6, abs(gateX - 330.0));
    \\                float ceiling = 1.0 - smoothstep(86.0, 93.0, abs(lamps.y));
    \\                tunnel = mix(deck, ceiling * corridor, aperture * (1.0 - smoothstep(115.0, 144.0, abs(worldPos.z))));
    \\            }
    \\#endif
    \\#ifdef GL_ES
    \\            highp vec2 reflected = worldPos.xz * 0.020 + delta * (8.7 / max(dist, 0.35));
    \\            float block = abs(fract((abs(delta.x) > abs(delta.y) ? reflected.y : reflected.x) + aggregate) - 0.5);
    \\            float light = clamp(1.0 - 8.0 * abs(block - 0.28), 0.0, 1.0) * clamp(rim * 5.0 - 3.0, 0.0, 1.0);
    \\            glint += vec3(0.061, 0.145, 0.218) * light;
    \\#else
    \\#ifdef WEAK_CARD
    \\            if (tunnel < 1.0) {
    \\                highp vec2 bank = mix(vec2(-467.0, -466.0), vec2(480.0, 398.0), step(vec2(0.0), delta));
    \\                highp vec2 meet = abs(bank - worldPos.xz) / max(abs(delta), vec2(0.01));
    \\                highp float run = min(meet.x, meet.y);
    \\                highp float along = meet.x < meet.y ? worldPos.z + delta.y * run : worldPos.x + delta.x * run;
    \\                highp float block = (along + 49.0 * aggregate + 13.0 * patchTone) * 0.0215;
    \\                float tower = fract(floor(block) * 0.618034 + (meet.x < meet.y ? 0.13 : 0.71));
    \\                float edge = abs(fract(block) - 0.5);
    \\                float rise = min(260.0, height * run) + 104.0 * aggregate;
    \\                float roof = 91.0 + 79.0 * fract(tower * 3.71);
    \\                float body = (1.0 - smoothstep(0.29, 0.49, edge)) * (1.0 - smoothstep(roof - 8.0, roof + 14.0, rise));
    \\                vec3 glass = mix(vec3(0.21, 0.69, 1.0), vec3(1.0, 0.51, 0.18), smoothstep(0.49, 0.68, tower));
    \\                float glow = 0.11 * (1.0 - smoothstep(0.000, 0.225, abs(edge - 0.275)));
    \\                glow += 0.12 * (1.0 - smoothstep(1.0, 31.5, abs(rise - roof + 4.0)));
    \\                glint = mix(glint + vec3(0.033, 0.058, 0.11), vec3(0.013, 0.028, 0.053) + glass * glow, body);
    \\            }
    \\#else
    \\            // Diffuse skylight remains visible between pools of lamp light.
    \\            glint += vec3(0.024, 0.043, 0.067) * rim;
    \\#endif
    \\#endif
    \\#ifndef OPEN_ASPHALT
    \\            if (tunnel > 0.0) {
    \\                float run = abs(fract(lamps.y / 9.0) - 0.5) * 9.0;
    \\                float row = abs(abs(lamps.x - 330.0) - 6.4 + aggregate * 3.8);
    \\                float beam = (1.0 - smoothstep(0.24, 2.25, row)) * (1.0 - smoothstep(2.0, 4.45, run));
    \\                float pool = 1.0 - smoothstep(0.1, 6.3, abs(abs(worldPos.x - 330.0) - 6.4));
    \\                vec3 amber = vec3(1.0, 0.60, 0.27) * (0.071 + pool * 0.12 + beam * 0.56);
    \\                glint = mix(glint, amber, tunnel);
    \\            }
    \\#endif
    \\#ifdef OPEN_ASPHALT
    \\            const float quay = 0.0;
    \\#else
    \\            float quay = (1.0 - smoothstep(8.6, 10.0, abs(worldPos.z + 235.0))) * (1.0 - smoothstep(124.0, 135.0, abs(worldPos.x - 40.0)));
    \\#endif
    \\            float grit = clamp(1.0 + aggregate * 5.0 - cracks * 0.65, 0.18, 1.7);
    \\            float lateral = (uv.x - 0.5) * 17.2;
    \\            float pole = (tint.r * 255.0 - 128.0) / 127.0 * (1.0 - stripe);
    \\            float pool = abs(pole) * smoothstep(-4.6, 6.6, lateral * sign(pole));
    \\            vec3 lampHue = mix(vec3(0.49,0.65,1.0), vec3(1.0,0.51,0.18), smoothstep(-110.0, 12.0, worldPos.z));
    \\            glint += lampHue * (0.68 * pool * grit);
    \\            // Low signs spill beyond the screen-space reflection, even when
    \\            // the shop that casts them has just passed out of view.
    \\            float shop = (tint.b * 255.0 - 128.0) / 127.0;
    \\            float sheen = smoothstep(0.45, 7.9, abs(lateral)) * (1.0 - stripe);
    \\            vec3 shopLight = max(shop, 0.0) * vec3(1.0, 0.13, 0.33) + max(-shop, 0.0) * vec3(0.06, 0.78, 1.0);
    \\            glint += shopLight * (2.35 * sheen * grit * (1.0 - tunnel));
    \\            if (quay > 0.0) {
    \\                highp vec2 mirror = worldPos.xz + delta * (0.47 / height);
    \\                float rail = abs(abs(mirror.y + 235.0) - 10.22 + aggregate * 3.4);
    \\                float seam = 1.0 - smoothstep(0.1, 2.45, rail);
    \\                float along = abs(worldPos.x - 40.0);
    \\                float sockets = abs(fract((along - 22.0) * 0.09375 + 0.5) - 0.5);
    \\                float stay = (1.0 - smoothstep(0.01, 0.36, sockets)) * smoothstep(18.0, 22.0, along) * smoothstep(1.4, 8.2, lateral);
    \\                float pier = 1.0 - smoothstep(1.5, 8.0, abs(worldPos.x - mix(27.0, 36.0, step(0.0, lateral))));
    \\                float flare = 0.65 * seam + 0.46 * stay + 0.43 * pier * smoothstep(0.8, 7.4, abs(lateral));
    \\                glint += vec3(0.18, 0.56, 1.0) * (quay * flare * grit);
    \\            }
    \\            float contact = smoothstep(0.487, 0.50, abs(uv.x - 0.5));
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\            // Only opaque wet road writes above unity into the floating point target.
    \\            roadFilm = RAIN_AMOUNT * film * film * (1.0 - 0.68 * stripe) * (1.0 - contact) * (1.0 - tunnel);
    \\            glint *= 0.84;
    \\#endif
    \\            base *= 1.0 - 0.25 * contact;
    \\            roadGlow = glint * (0.26 + 0.74 * rim * rim) * (film + stripe * 0.32) * (1.0 - 0.62 * contact);
    \\            roadGlow += base * (vec3(0.32, 0.34, 0.38) * stripe + vec3(0.58, 0.42, 0.27) * deck + lampHue * (0.46 * pool));
    \\            roadGrey = mix(0.73, 0.26 * step(0.5, tint.b), stripe);
    \\            roadShade = 0.0;
    \\            roadSheen = mix(0.52, 0.78, stripe) + 0.13 * film;
    \\            matteAsphalt = mix(0.80, 0.22, film) * (1.0 - stripe);
    \\            asphaltReflectionCap = 0.96;
    \\#endif
    \\#ifndef RACE_SURFACE
    \\        } else
    \\#endif
    \\#endif
    \\#ifndef RACE_SURFACE
    \\        if (lay == 33.0) {
    \\            float grit = texture(matLib, vec3(worldPos.xz * 0.72, 45.0)).r - 0.5;
    \\            vec3 ground = texture(groundMap, (worldPos.xz + groundXf.x) * groundXf.y).rgb;
    \\            float off = abs(uv.x * 2.0 - 1.0) - 1.0;
    \\#ifdef RACE_RUBBLE
    \\            {
    \\                float south = terrainEven.w;
    \\                highp vec2 p = worldPos.xz;
    \\                vec3 land = groundXf.z > 0.0 ? ground : base;
    \\                float metres = off * 7.0;
    \\                float rough = drift(p * 1.1) * 0.58 + drift(p * 3.9) * 0.34 + drift(p * 12.0) * 0.08;
    \\                float px = length(fwidth(p)) * 0.7;
    \\                float brink = mix(0.03, 0.46, rough);
    \\                float loose = smoothstep(brink - 0.05 - px, brink + 0.05 + px, metres);
    \\                float outer = smoothstep(0.45, 1.25, metres + (rough - 0.5) * 1.3);
    \\                land = mix(vec3(dot(land, vec3(0.3, 0.59, 0.11))) * vec3(1.06, 1.0, 0.86), land, 0.35 + 0.65 * south);
    \\                vec3 dust = mix(vec3(0.272, 0.258, 0.232), dot(land, vec3(0.3, 0.59, 0.11)) * vec3(1.05, 0.94, 0.81), south);
    \\                vec3 soil = mix(dust, mix(land, dust, 0.45 * south), outer * mix(0.85, 1.0, south));
    \\                soil *= 1.0 + grit * mix(1.15, 0.85, outer) + (rough - 0.5) * 0.34;
    \\                float close = (1.0 - smoothstep(16.0, 42.0, dist)) * (1.0 - smoothstep(0.10, 0.34, px * 13.0));
    \\                if (close > 0.0) {
    \\                    vec3 fine = rubble(p * 13.0 + 1.7 * vec2(drift(p * 5.3), drift(p * 5.3 + 19.0)), 0.52 - 0.24 * outer, px * 13.0);
    \\                    vec3 chip = mix(mix(vec3(0.225, 0.22, 0.21), vec3(0.345, 0.335, 0.312), fine.z), dust * mix(vec3(0.98, 0.80, 0.68), vec3(1.2), fine.z), south);
    \\                    soil = mix(soil * mix(1.0, fine.y, close), chip * fine.y, fine.x * close);
    \\                }
    \\                float mid = (1.0 - smoothstep(40.0, 85.0, dist)) * (1.0 - smoothstep(0.16, 0.45, px * 4.1));
    \\                if (mid > 0.0) {
    \\                    vec3 rock = rubble(p * 4.1 + 11.0 + 1.5 * vec2(drift(p * 1.7), drift(p * 1.7 + 23.0)), 0.13 + 0.12 * outer, px * 4.1);
    \\                    vec3 chunk = mix(mix(vec3(0.25, 0.25, 0.245), vec3(0.335, 0.328, 0.31), rock.z), dust * mix(vec3(0.92, 0.64, 0.50), vec3(1.12, 1.0, 0.9), rock.z), south);
    \\                    soil = mix(soil * mix(1.0, rock.y, mid), chunk * rock.y * (1.0 + grit * 0.6), rock.x * mid);
    \\                }
    \\                vec3 tarmac = mix(vec3(0.262, 0.262, 0.262), vec3(0.272, 0.262, 0.250), south) * (1.0 + grit * 1.1);
    \\                tarmac = mix(tarmac, dust, 0.40 * smoothstep(0.25, 0.75, rough) * smoothstep(0.0, 0.35, metres));
    \\                float lip = smoothstep(brink - 0.10, brink, metres) * (1.0 - loose);
    \\                base = mix(tarmac * (1.0 - 0.35 * lip), soil * (0.72 + 0.28 * smoothstep(brink, brink + 0.09, metres)), loose);
    \\                roadShade = 1.0;
    \\            }
    \\#else
    \\#if defined(WEAK_CARD) && !defined(GL_ES)
    \\            float w = terrainEven.w;
    \\            highp vec2 p = worldPos.zx * 1.1;
    \\            float chip = texture(matLib, vec3(p, 45.0)).r;
    \\            float lean = chip - texture(matLib, vec3(p + normalize(sunDir.zx) * 0.01, 45.0)).r;
    \\            float fade = 1.0 - smoothstep(14.0, 55.0, dist);
    \\            float rock = smoothstep(0.5, 0.8, chip) * fade;
    \\            float loose = smoothstep(mix(0.002, -0.014, w), 0.084, off + grit * 0.3);
    \\            float verge = smoothstep(0.061, 0.178, off + grit * 0.3) * groundXf.z;
    \\            vec3 tone = mix(vec3(1.04, 0.98, 0.87), vec3(1.05, 0.94, 0.81), w);
    \\            vec3 L = vec3(0.3, 0.59, 0.11);
    \\            vec3 gravel = mix(dot(base, L), dot(ground, L), verge * 0.8) * tone;
    \\            gravel *= max(0.45, 1.0 + grit * 1.3 + (chip - 0.5) * 0.9) * (1.0 + clamp(lean * 3.5, -0.4, 0.5) * fade);
    \\            gravel = mix(gravel, gravel * 1.2, rock);
    \\            base = mix(mix(vec3(0.205, 0.204, 0.201), vec3(0.36, 0.315, 0.265), w) * (1.0 + grit * 1.46), gravel, loose);
    \\#else
    \\            float loose = smoothstep(mix(0.002, -0.014, terrainEven.w), 0.084, off + grit * 0.19);
    \\            float verge = smoothstep(0.061, 0.178, off + grit * 0.15) * groundXf.z;
    \\            vec3 gravel = base * max(0.5, 1.0 + grit * mix(2.14, 1.84, terrainEven.w));
    \\            base = mix(mix(vec3(0.205, 0.204, 0.201), vec3(0.36, 0.315, 0.265), terrainEven.w) * (1.0 + grit * 1.46), mix(gravel, mix(vec3(dot(ground, vec3(0.3, 0.55, 0.15))), ground, 0.55) * 0.82, verge), loose);
    \\#endif
    \\#endif
    \\#ifndef ROADSIDE
    \\        } else if (lay == 13.0) {
    \\            float wear = texture(matLib, vec3(uv, sl)).r - 0.5;
    \\            float section = terrainEven.w > 0.5 ? frontierSection(worldPos.xz) : 0.0;
    \\            float asphaltSlice = mix(37.0, 41.0, terrainEven.w);
    \\            float aggregate = texture(matLib, vec3(wuv * mix(0.54, 0.82, section), asphaltSlice)).r - 0.5;
    \\            highp vec2 studyUv = worldPos.xz * 0.67;
    \\            highp vec2 sampleDx = dFdx(studyUv);
    \\            highp vec2 sampleDy = dFdy(studyUv);
    \\            float grain = aggregate;
    \\            if (study > 0.0) grain = textureGrad(matLib, vec3(studyUv, 42.0), sampleDx, sampleDy).r - 0.5;
    \\            if (procedure > 0.0) {
    \\                float asphaltGrain = textureGrad(matLib, vec3(studyUv, 43.0), sampleDx, sampleDy).r - 0.5;
    \\                grain = mix(grain, asphaltGrain, procedure);
    \\            }
    \\            float roadOn = step(0.01, roadGloss);
    \\            vec3 before = base * max(mix(0.6, 0.4, roadOn), 1.0 + wear * mix(1.5, 0.72, section) + aggregate * mix(1.4, 2.3, section)) * mix(1.3, 1.16, section);
    \\            float roadEdge = smoothstep(0.79, 1.02, abs(uv.x * 2.0 - 1.0) + grain * 0.11);
    \\            vec3 chipseal = vec3(0.152, 0.157, 0.171) + procedure * vec3(0.029, 0.009, -0.019);
    \\            vec3 asphalt = mix(chipseal, vec3(0.288, 0.248, 0.215), roadEdge);
    \\            float repair = texture(matLib, vec3(uv, 38.0)).r - 0.5;
    \\            asphalt *= 1.0 + grain * 1.75 + mix(clamp(wear, -0.14, 0.14) * 0.14, repair * 0.82, procedure);
    \\            float paint = step(0.19, tint.r - tint.b);
    \\            vec3 marking = base * (1.0 + grain * 0.36);
    \\            base = mix(before, mix(asphalt, marking, paint), study);
    \\            vec3 dpx = dFdx(worldPos);
    \\            vec3 dpy = dFdy(worldPos);
    \\            vec3 r1 = cross(dpy, n);
    \\            vec3 r2 = cross(n, dpx);
    \\            float det = dot(dpx, r1);
    \\            wetRoad = roadOn * (1.0 - paint);
    \\            float bump = mix(wear * 0.012 + aggregate * 0.006 * section, grain * 0.0026, study) * roadOn * (1.0 - paint * study);
    \\            vec3 sg = sign(det) * (dFdx(bump) * r1 + dFdy(bump) * r2);
    \\            n = normalize(mix(n, abs(det) * n - sg, roadOn) + n * 1e-6);
    \\            vec3 rv = (viewPos - worldPos) / max(dist, 0.001);
    \\            float graze = 1.0 - clamp(rv.y, 0.0, 1.0);
    \\            graze *= graze;
    \\            graze *= graze;
    \\            float glare = max(dot(vec3(-rv.x, rv.y, -rv.z), sunDir), 0.0);
    \\            glare *= glare;
    \\            glare *= glare;
    \\            float sheen = mix(0.32, 0.7, roadOn) * clamp(0.72 + wear * 2.1 + aggregate * 1.6, 0.18, 0.95) * mix(1.0, 0.57, terrainEven.w) * mix(1.0, 0.7, section);
    \\            base += (skyFill.rgb * 0.035 + sunLight.rgb * (glare * glare * sheen)) * graze * graze * (1.0 - study);
    \\        } else if (lay == 11.0 && tint.r < 0.68 && study > 0.0) {
    \\            highp vec2 p = worldPos.xz;
    \\            float chips = texture(matLib, vec3(p * 0.96, 45.0)).r - 0.5;
    \\            float grain = texture(matLib, vec3(p * 0.66, 44.0)).r - 0.5;
    \\            float ripple = texture(matLib, vec3(p * 0.17, 44.0)).r - 0.5;
    \\            vec3 mineral = texture(groundMap, (p + groundXf.x) * groundXf.y).rgb;
    \\#ifdef RACE_RUBBLE
    \\            mineral = dot(mineral, vec3(0.3, 0.59, 0.11)) * vec3(1.05, 0.96, 0.86);
    \\#endif
    \\            vec3 chip = mineral * 0.98 * (1.0 + chips * 2.0 + ripple * 0.34);
    \\            vec3 dirt = mineral * 0.94 * (1.0 + grain * 1.24 + ripple * 0.39);
    \\            vec3 sand = (mineral + vec3(0.053, 0.047, 0.042)) * (1.0 + grain * 1.15 + ripple * 0.24);
    \\            float offset = (abs(uv.x * 2.0 - 1.0) - 1.0) * 5.4;
    \\#ifdef RACE_RUBBLE
    \\            float ragged = 0.22 + chips * 0.16 + (drift(p * 1.1) * 0.58 + drift(p * 3.9) * 0.42 - 0.5) * 1.1;
    \\#else
    \\            float ragged = chips * 0.98 + ripple * 1.87;
    \\#endif
    \\            float loose = smoothstep(0.10, 0.80, offset + ragged);
    \\            float dust = smoothstep(0.52, 1.43, offset + ragged);
    \\            vec3 shoulder = mix(vec3(0.205, 0.197, 0.176), mix(chip, mix(dirt, sand, 0.26), dust * 0.76), loose);
    \\            float original = texture(matLib, vec3(wuv * layScale[int(lay)], sl)).r;
    \\            base = mix(base * mix(0.25, 2.5, original), shoulder, study);
    \\#endif
    \\#if defined(FOREST_GRANITE) && defined(RACE_RUBBLE) && !defined(TERRAIN_BAKE)
    \\        } else if (lay == 20.0 && n.y > 0.85) {
    \\            float ripple = texture(matLib, vec3(worldPos.xz * vec2(0.09, 0.17), 40.0)).r - 0.5;
    \\            float wave = texture(matLib, vec3(worldPos.zx * vec2(0.061, 0.043), 40.0)).r - 0.5;
    \\            base *= 1.0 + ripple * 0.95 + wave * 0.48;
    \\            n = normalize(n + vec3(ripple, 0.0, wave) * 0.46);
    \\        } else if (lay == 48.0) {
    \\            bool facing = an.x > an.z;
    \\            bool lid = an.y > 0.72;
    \\            highp vec2 w = lid ? worldPos.xz : facing ? worldPos.zy : worldPos.xy + vec2(37.0, 11.0);
    \\            highp vec3 rx = dFdx(worldPos);
    \\            highp vec3 ry = dFdy(worldPos);
    \\            vec2 gx = (lid ? rx.xz : facing ? rx.zy : rx.xy) * vec2(1.0, -1.0);
    \\            vec2 gy = (lid ? ry.xz : facing ? ry.zy : ry.xy) * vec2(1.0, -1.0);
    \\            w.y = -w.y;
    \\            float near = 1.0 - smoothstep(18.0, 48.0, dist);
    \\            vec3 big = textureGrad(terrainLib, vec3(w / 58.0, 10.0), gx / 58.0, gy / 58.0).rgb;
    \\            vec3 small = textureGrad(terrainLib, vec3(w / 17.0 + 0.37, 11.0), gx / 17.0, gy / 17.0).rgb;
    \\            vec3 fine = near > 0.0 ? textureGrad(terrainLib, vec3(w / 4.3 + 0.71, 11.0), gx / 4.3, gy / 4.3).rgb : vec3(0.5, 0.5, 0.44);
    \\            vec2 tilt = (big.rg * 2.0 - 1.0) * 0.7 + (small.rg * 2.0 - 1.0) * 0.35 + (fine.rg * 2.0 - 1.0) * 0.16 * near;
    \\            float held = clamp(dot(base, vec3(0.3, 0.59, 0.11)) / 0.062, 0.12, 1.50);
    \\            float wander = (drift(w * 0.75 + 9.0) - 0.5) * 0.10 + (drift(w * 2.6 + 3.0) - 0.5) * 0.035;
    \\            float wide = 0.015 + 0.19 * pow(drift(w * 0.55), 3.0) + dist * 0.0010;
    \\            float crack = max(max(joint(worldPos, vec3(0.80, 0.28, 0.53), 6.1, 1.0, wide, w, wander), joint(worldPos, vec3(-0.50, 0.22, 0.84), 7.3, 2.0, wide, w, wander)), joint(worldPos, vec3(0.20, 0.93, -0.30), 4.7, 3.0, wide * 0.8, w, wander));
    \\            crack *= 1.0 - 0.6 * smoothstep(40.0, 170.0, dist);
    \\            if (dist < 75.0) crack = max(crack, 0.6 * (1.0 - smoothstep(30.0, 75.0, dist)) * max(joint(worldPos, vec3(0.62, 0.42, 0.66), 1.9, 4.0, wide * 0.6, w, wander), joint(worldPos, vec3(-0.60, 0.62, 0.50), 2.3, 5.0, wide * 0.6, w, wander)));
    \\            float tone = mix(1.0, big.b / 0.44, 0.42) * mix(1.0, small.b / 0.44, 0.38) * mix(1.0, fine.b / 0.44, 0.45 * near);
    \\            tone *= (1.0 - 0.24 * (1.0 - smoothstep(0.10, 0.30, big.b))) * (1.0 - mix(0.78, 0.46, smoothstep(0.75, 1.05, held)) * crack);
    \\            float wash = drift(vec2(w.x * 0.95, w.y * 0.05)) * 0.6 + drift(vec2(w.x * 3.1 + 7.0, w.y * 0.12)) * 0.4;
    \\            tone *= 1.0 - 0.52 * smoothstep(0.48, 0.70, wash) * (1.0 - smoothstep(0.45, 0.75, an.y));
    \\            vec3 stone = mix(vec3(0.084, 0.091, 0.099), vec3(0.172, 0.181, 0.188), smoothstep(0.30, 0.70, drift(w * 0.11 + 5.0) * 0.7 + drift(w * 0.031 + 2.0) * 0.3));
    \\            float rust = smoothstep(0.58, 0.76, drift(w * vec2(0.16, 0.07) + 41.0) * 0.7 + drift(w * 1.3 + 17.0) * 0.3);
    \\            stone = mix(stone, vec3(0.190, 0.140, 0.100), 0.16 * rust);
    \\            float crust = smoothstep(0.60, 0.70, drift(w * 0.42 + 21.0) * 0.5 + drift(w * 2.1 + 3.0) * 0.5);
    \\            stone = mix(stone, vec3(0.100, 0.118, 0.082), 0.30 * crust);
    \\            vec3 turf = mix(vec3(0.036, 0.052, 0.018), vec3(0.082, 0.098, 0.036), drift(worldPos.xz * 1.7) * 0.6 + drift(worldPos.xz * 5.1) * 0.4);
    \\            float grown = 0.9 * smoothstep(0.52, 0.80, n.y) * smoothstep(0.32, 0.52, drift(worldPos.xz * 0.43 + 9.0) * 0.6 + drift(worldPos.xz * 1.9) * 0.4) * smoothstep(0.75, 1.0, held);
    \\            base = mix(stone * tone, turf * (0.7 + 0.7 * fine.b), grown) * held;
    \\            n = normalize(n + (lid ? vec3(tilt.x, 0.0, -tilt.y) : facing ? vec3(0.0, tilt.y, tilt.x) : vec3(tilt.x, tilt.y, 0.0)) * (1.0 - 0.6 * grown));
    \\#endif
    \\        } else {
    \\#endif
    \\#endif
    \\#ifndef RACE_SURFACE
    \\#ifndef NO_LOGS
    \\            // Log ends carry local coordinates for one cut in the
    \\            // end-grain atlas. Other layer-12 meshes use world detail.
    \\#ifdef FRONTIER_HIGHWAY
    \\            // This route has no cut logs. Keep the extra sample and
    \\            // local bark coordinates out of its mobile roadside program.
    \\            const bool logEnd = false;
    \\#else
    \\            bool logEnd = lay == 24.0 && uv.x < -1.0;
    \\#endif
    \\            bool sawn = lay > 21.5 && lay < 22.5;
    \\            vec4 gd = logEnd ? vec4(texture(matLib, vec3(uv + vec2(2.0, 0.0), 12.0)).r) : sawn ? vec4(texture(matLib, vec3(uv.y < -1.0 ? uv : wuv * 0.83, 11.0)).r) : lay > 23.5 && lay < 24.5 ? texture(groundDetail, wuv * 0.42) : vec4(0.5);
    \\#endif
    \\            float dt = texture(matLib, vec3(wuv * 0.11, 0.0)).r * 2.0;
    \\#if defined(INDOOR_FLAG) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\            if (lay > 0.5) {
    \\                if (abs(lay - 4.0) < 0.5) {
    \\                    wuv = wuv.yx;
    \\                    sl = 11.0;
    \\                    lay = 22.0;
    \\                }
    \\                float pane = 1.0 - step(0.5, abs(lay - 20.0));
    \\                float grain = texture(matLib, vec3(wuv * layScale[int(lay)], sl)).r * 2.0;
    \\                bool coated = abs(lay - 2.0) < 0.5 || abs(lay - 60.0) < 0.5;
    \\                base *= mix(max(1.0 + (grain - 1.0) * (coated ? 0.7 : 1.5), 0.0) * mix(1.0, dt, 0.3), mix(1.0, dt, 0.15), pane);
    \\                if (an.y < 0.5 && (coated || abs(lay - 44.0) < 0.5 || abs(lay - 28.0) < 0.5)) {
    \\                    float run = texture(matLib, vec3(wuv * vec2(0.63, 0.052), 0.0)).r * 2.0;
    \\                    base *= mix(coated ? vec3(0.97, 0.96, 0.945) : vec3(0.84, 0.81, 0.77), vec3(coated ? 1.01 : 1.04), smoothstep(0.72, 1.06, run));
    \\                }
    \\            } else
    \\#endif
    \\#ifndef NO_LOGS
    \\            if (lay < 22.5 && lay > 21.5) {
    \\                base *= max(1.0 + (gd.g - 0.5) * 2.6, 0.2) * mix(1.0, dt, 0.35);
    \\            } else if (lay < 24.5 && lay > 23.5) {
    \\                float grain = logEnd ? clamp(1.0 + (gd.a - 0.605) * 5.1, 0.36, 1.31) : 1.0 + (gd.a - 0.5) * 0.95;
    \\                base *= grain * mix(1.0, dt, 0.3);
    \\#if !defined(FLAT_STRUCTURE) && !defined(COMBAT_NO_PAINT) && !defined(ROADSIDE)
    \\            } else if (lay < 26.5 && lay > 25.5) {
    \\                float grit = texture(matLib, vec3(wuv * 0.54, 37.0)).r;
    \\                float traffic = sin(wuv.x * 1.7 + 1.9 * sin(wuv.y * 1.3)) * sin(wuv.y * 1.1 + 1.6 * sin(wuv.x * 0.9));
    \\                base *= (0.9 + 0.3 * grit) * (1.0 - 0.62 * smoothstep(0.2, 0.32, 0.5 - grit + 0.05 * traffic));
    \\#endif
    \\            } else {
    \\#else
    \\            {
    \\                bool sawn = lay > 21.5 && lay < 22.5;
    \\#endif
    \\#if !defined(FLAT_STRUCTURE) && !defined(COMBAT_NO_PAINT)
    \\                if (lay < 0.5 && abs(tint.g - tint.b) < 0.002 && tint.r > tint.b - 0.002) {
    \\                    lampFace = max(tint.r - tint.b, 0.0);
    \\                    base = tint.bbb;
    \\                    lay = 10.0;
    \\                    sl = 5.0;
    \\                }
    \\#endif
    \\                highp vec2 grainUv = wuv * layScale[int(lay)];
    \\#ifndef FRONTIER_HIGHWAY
    \\                if (lay == 58.0 && uv.y < -1.0) grainUv = uv;
    \\#endif
    \\#ifdef NO_LOGS
    \\                if (sawn) {
    \\                    grainUv = uv.y < -1.0 ? uv : wuv * 0.83;
    \\                    sl = 11.0;
    \\                }
    \\#endif
    \\                vec3 m = vec3(texture(matLib, vec3(grainUv, sl)).r * 2.0);
    \\#ifdef NO_LOGS
    \\                base *= max(1.0 + (m - 1.0) * (sawn ? 1.3 : 1.5), vec3(sawn ? 0.2 : 0.0)) * mix(1.0, dt, sawn ? 0.35 : 0.3);
    \\#else
    \\                base *= max(1.0 + (m - 1.0) * 1.5, vec3(0.0)) * mix(1.0, dt, 0.3);
    \\#endif
    \\                lampFace *= mix(max(1.0 + (m.r - 1.0) * 1.5, 0.0), 1.0, step(0.6, lampFace));
    \\#ifdef WARM_PANES
    \\                if (lay > 17.5 && lay < 18.5) lampFace = 0.62 * lampGrid.w * step(1.5 * tint.r, tint.b);
    \\#endif
    \\            }
    \\#endif
    \\        }
    \\    }
    \\
;

const lit_fs_tint =
    \\    if (tinted > 0.5) {
    \\        vec3 pm = texture(partMask, uv).rgb;
    \\        vec3 shade = clamp(vec3(dot(base, vec3(0.3, 0.59, 0.11))) / max(partMean, vec3(0.02)), vec3(0.3), vec3(1.6));
    \\        vec3 shoulder = vec3(partTint[0].a, partTint[1].a, partTint[2].a);
    \\        shade -= max(shade - 0.80, 0.0) * shoulder;
    \\        base = mix(base, partTint[0].rgb * shade.x, pm.r * step(0.0, partTint[0].a));
    \\        base = mix(base, partTint[1].rgb * shade.y, pm.g * step(0.0, partTint[1].a));
    \\        base = mix(base, partTint[2].rgb * shade.z, pm.b * step(0.0, partTint[2].a));
    \\    }
    \\
;

const lit_fs_start = lit_fs_relief ++
    \\#if defined(SURFACE_CLASS) && !defined(NO_GLASS_SKY) && !defined(GL_ES)
    \\float paneCell(vec2 p) {
    \\    vec3 q = fract(vec3(p.xyx) * 0.1031);
    \\    q += dot(q, q.yzx + 33.33);
    \\    return fract((q.x + q.y) * q.z);
    \\}
    \\float paneBlur(vec2 p) {
    \\    vec2 c = floor(p), f = p - c;
    \\    f = f * f * (3.0 - 2.0 * f);
    \\    return mix(mix(paneCell(c), paneCell(c + vec2(1.0, 0.0)), f.x), mix(paneCell(c + vec2(0.0, 1.0)), paneCell(c + vec2(1.0, 1.0)), f.x), f.y);
    \\}
    \\#endif
    \\void main() {
    \\#ifdef FXSW
    \\    vec4 texel = (fxBits & 8) != 0 ? vec4(0.6) : texture(texture0, uv);
    \\#else
    \\    vec4 texel = texture(texture0, uv);
    \\#endif
;

const lit_fs_cut =
    \\    if (texel.a * colDiffuse.a < 0.45) discard;
;

const lit_fs_surface =
    \\    vec3 n = normalize(worldNormal);
    \\#ifndef FLAT_STRUCTURE
    \\#ifdef RACE_LEAF
    \\    if (!gl_FrontFacing) n = vec3(-n.x, n.y, -n.z);
    \\#elif !defined(HELD_SUN)
    \\    if (!gl_FrontFacing) n = sway > 0.0 ? vec3(-n.x, abs(n.y), -n.z) : -n;
    \\#endif
    \\#endif
    \\#ifdef FRONTIER_BAKE
    \\    const float dist = 72.0;
    \\#elif defined(TERRAIN_BAKE)
    \\    float dist = 4.0;
    \\#else
    \\    float dist = length(viewPos - worldPos);
    \\#endif
    \\#ifdef CHUNK_LIT
    \\    // Untextured solid meshes use the default white diffuse material.
    \\    vec3 base = tint.rgb;
    \\#else
    \\    vec3 base = tint.rgb * colDiffuse.rgb * texel.rgb;
    \\#endif
    \\    float bakedOcc = 1.0;
    \\    float ambientFloor = 0.0;
    \\#ifdef DRESSED
    \\    int stuff = tint.a > 0.9393 && sway == 0.0 ? int((1.0 - tint.a) * 255.0 + 0.5) : 0;
    \\    bool dressed = stuff > 0 && stuff != 7 && abs(diffuseTag * 255.0 - 253.0) > 0.5;
    \\    vec4 finishing = vec4(0.0);
    \\    if (dressed) {
    \\        highp vec2 ux = dFdx(uv), uy = dFdy(uv);
    \\        highp vec3 wx = dFdx(worldPos), wy = dFdy(worldPos);
    \\        highp float real = length(cross(wx, wy));
    \\        highp float laid = abs(ux.x * uy.y - ux.y * uy.x);
    \\        highp float metres = 0.5 * log2(max(real, 1e-16) / max(laid, 1e-16));
    \\        finishing = stuff > 13 ? dress(stuffs[stuff], uv.yx, ux.yx, uy.yx, metres).yxzw : dress(stuffs[stuff], uv, ux, uy, metres);
    \\        if (dist < 4.5 && stuffs[stuff].x != 9.0 && stuffs[stuff].x != 10.0) {
    \\            vec4 closer = stuffs[stuff];
    \\            closer.y *= 0.21;
    \\            vec4 tight = stuff > 13 ? dress(closer, uv.yx, ux.yx, uy.yx, metres).yxzw : dress(closer, uv, ux, uy, metres);
    \\            finishing += tight * vec4(1.1, 1.1, 1.5, 0.6) * (1.0 - smoothstep(1.8, 4.5, dist));
    \\        }
    \\        base *= exp(finishing.z);
    \\    }
    \\#endif
    \\#if defined(MICRO_FN) && !defined(FLORA) && (defined(LIT_LEAF) || defined(LIT_PROP) || defined(PROP_FIXED))
    \\    if (sway > 0.0 && abs(tint.a * 255.0 - 251.0) < 0.45 && dist < 15.0) {
    \\        float reach = 1.0 - smoothstep(5.0, 15.0, dist);
    \\        float value = dot(texel.rgb, vec3(0.30, 0.59, 0.11));
    \\        highp vec2 grainAt = worldPos.xz * 29.0 + worldPos.y * vec2(2.4, -3.7);
    \\        vec3 furrow = swell(grainAt + value * 0.48);
    \\        float closeGrain = 1.0 - smoothstep(2.5, 6.0, dist);
    \\        vec3 fleck = closeGrain > 0.0 ? swell(grainAt * 2.55 + worldPos.y * vec2(8.0, 17.0)) : vec3(0.5, 0.0, 0.0);
    \\        float split = furrow.x + (fleck.x - 0.5) * (0.53 * closeGrain);
    \\        float cavity = 1.0 - smoothstep(0.15, 0.36, split);
    \\        float edge = smoothstep(0.65, 0.89, split);
    \\        vec2 slope = furrow.yz * 0.32 + fleck.yz * (0.18 * closeGrain);
    \\        n = normalize(n - vec3(slope.x, dot(slope, vec2(0.083, -0.128)), slope.y) * reach);
    \\        vec3 fibre = base * (1.07 - 0.35 * cavity + 0.17 * edge);
    \\        fibre += (vec3(0.037, 0.034, 0.028) + 0.16 * base) * edge;
    \\        base = mix(base, fibre, reach);
    \\    }
    \\#endif
    \\
;

const lit_fs_post = lit_fs_surface ++ "\n" ++ lit_fs_normal;
const lit_fs_leaf_vertex =
    \\#ifdef LEAF_VERTEX
    \\    if (sway > 0.0 && RAIN_AMOUNT <= 0.0) {
    \\        float facing = dot(n, sunDir);
    \\        float lit = 1.0;
    \\        if (facing > -0.15) {
    \\            lit = staticVary(dist);
    \\            if (lit > 0.0) lit = min(lit, dynVary(dist));
    \\        }
    \\        vec3 alb = toLinear(base);
    \\        vec3 sky = max(leafFill.rgb + (gl_FrontFacing ? leafTurn.rgb : -leafTurn.rgb), vec3(0.0));
    \\        vec3 sun = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;
    \\        float back = clamp(leafTurn.w, 0.0, 1.0);
    \\        back *= back;
    \\        back *= back;
    \\        float behind = max(-facing, 0.0);
    \\        float live = smoothstep(0.0, 0.045, base.g - max(base.r, base.b)) * step(0.75, sway) * step(sway, 1.05);
    \\        float night = step(1.125, lightLook.w);
    \\        vec3 tone = alb / max(max(alb.r, alb.g), max(alb.b, 1e-4));
    \\        vec3 col = alb * (sky + min(sun * (clamp((facing + 0.15) / 1.15, 0.0, 1.0) * lit * 1.32), vec3(8.0)));
    \\        col += alb * (sky * (0.48 * live) + vec3(1.00, 1.08, 0.72) * sun * (live * (0.12 * behind + 0.18 * back) * mix(lit, leafFill.a, 0.23)));
    \\        col += min(vec3(0.022), alb * 0.35) * sky;
    \\        col += min(sky * 0.06, col * mix(1.0, 0.19, live)) * mix(vec3(1.0), tone, 0.85);
    \\        col += alb * tone * sun * (lit * ((0.08 + 0.08 * night) * back + (0.05 + 0.06 * night) * behind));
    \\        col = localLight(finish(col, 0.0));
    \\        finalColor = vec4(mix(col, leafAir.rgb, leafAir.a), 1.0);
    \\        return;
    \\    }
    \\#endif
;

const lit_fs_normal =
    \\#ifdef BAKED_PROPS
    \\    if (hasNormalMap) {
    \\#endif
    \\#ifdef FXSW
    \\    vec4 nmt = (fxBits & 2) != 0 ? vec4(0.0) : texture(normalMap, uv);
    \\#else
    \\    vec4 nmt = texture(normalMap, uv);
    \\#endif
    \\#if !defined(GL_ES) && !defined(BAKED_PROPS) && !defined(HELD_SUN)
    \\#define GLOVE_ROUGH nmt.b
    \\#endif
    \\#if defined(PACKED_VIEW) || defined(HELD_SUN)
    \\    if (nmt.b > 0.3 && nmt.a > 0.5) {
    \\#else
    \\    if (nmt.b > 0.3 && nmt.a > 0.5 && dist < 220.0) {
    \\#endif
    \\#if defined(VIEWMODEL_GUN) && defined(HELD_SUN)
    \\        vec3 nm = nmt.xyz * 2.0 - 1.0;
    \\        vec3 pn = normalize(cross(n, faceU * nm.x + faceV * nm.y) + n * nm.z);
    \\#else
    \\#ifdef VIEWMODEL_GUN
    \\        vec3 dp1 = dFdx(worldPos * 2048.0);
    \\        vec3 dp2 = dFdy(worldPos * 2048.0);
    \\        vec2 du1 = dFdx(uv * 2048.0);
    \\        vec2 du2 = dFdy(uv * 2048.0);
    \\        vec3 p2 = cross(dp2, n);
    \\        vec3 p1 = cross(n, dp1);
    \\        vec3 tt = p2 * du1.x + p1 * du2.x;
    \\        vec3 bb = p2 * du1.y + p1 * du2.y;
    \\        float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-4));
    \\#else
    \\        highp vec3 dp1 = dFdx(worldPos);
    \\        highp vec3 dp2 = dFdy(worldPos);
    \\        highp vec2 du1 = dFdx(uv);
    \\        highp vec2 du2 = dFdy(uv);
    \\        highp vec3 p2 = cross(dp2, n);
    \\        highp vec3 p1 = cross(n, dp1);
    \\        highp vec3 tt = p2 * du1.x + p1 * du2.x;
    \\        highp vec3 bb = p2 * du1.y + p1 * du2.y;
    \\#if !defined(GL_ES) && !defined(LIT_LEAF) && !defined(FRONTIER_STATIC_ROCK) && (defined(PROP_FIXED) || defined(LIT_PROP))
    \\        highp float basisFloor = matId == -3.0 && tint.a >= 0.976 && propData.y == 0.0 ? 1e-24 : 1e-12;
    \\#elif defined(GLOVE_ROUGH)
    \\        highp float basisFloor = gunMr > 0.2 && gl_DepthRange.far < 0.1 ? 1e-20 : 1e-12;
    \\#else
    \\        const highp float basisFloor = 1e-12;
    \\#endif
    \\        highp float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), basisFloor));
    \\#endif
    \\        vec3 nm = nmt.xyz * 2.0 - 1.0;
    \\#ifdef DRESSED
    \\        nm.xy -= finishing.xy;
    \\#endif
    \\#ifdef GLOVE_ROUGH
    \\        if (gunMr > 0.2 && gunMr < 0.3) nm.z = sqrt(max(1.0 - dot(nm.xy, nm.xy), 0.05));
    \\#endif
    \\        vec3 pn = normalize((tt * nm.x + bb * nm.y) * im + n * nm.z);
    \\#endif
    \\#if defined(PACKED_VIEW) || defined(HELD_SUN)
    \\        // First-person meshes are entirely inside the full normal-map range.
    \\        n = pn;
    \\#else
    \\        n = normalize(mix(pn, n, smoothstep(120.0, 220.0, dist)));
    \\#endif
    \\    }
    \\#if !defined(GL_ES) && !defined(BAKED_PROPS) && !defined(LIT_LEAF) && !defined(VIEWMODEL_GUN) && !defined(HELD_SUN) && !defined(PACKED_VIEW) && !defined(CHUNK_LIT)
    \\    else if (dist < 70.0) {
    \\        ivec2 reliefSize = textureSize(texture0, 0);
    \\        if (reliefSize.x > 200) {
    \\            const vec3 weigh = vec3(0.3, 0.59, 0.11);
    \\            vec2 px = 1.3 / vec2(reliefSize);
    \\            float h0 = dot(texel.rgb, weigh);
    \\            float hx = dot(texture(texture0, uv + vec2(px.x, 0.0)).rgb, weigh);
    \\            float hy = dot(texture(texture0, uv + vec2(0.0, px.y)).rgb, weigh);
    \\            highp vec3 rp1 = dFdx(worldPos);
    \\            highp vec3 rp2 = dFdy(worldPos);
    \\            highp vec2 ru1 = dFdx(uv);
    \\            highp vec2 ru2 = dFdy(uv);
    \\            highp vec3 q2 = cross(rp2, n);
    \\            highp vec3 q1 = cross(n, rp1);
    \\            highp vec3 rt = q2 * ru1.x + q1 * ru2.x;
    \\            highp vec3 rb = q2 * ru1.y + q1 * ru2.y;
    \\            highp float rm = inversesqrt(max(max(dot(rt, rt), dot(rb, rb)), 1e-12));
    \\            vec2 slope = clamp(vec2(hx - h0, hy - h0) / (h0 + 0.4) * 2.6, -0.55, 0.55);
    \\            n = normalize(n - (rt * slope.x + rb * slope.y) * rm * (1.0 - smoothstep(25.0, 70.0, dist)));
    \\        }
    \\    }
    \\#ifdef DRESSED
    \\    if (dist < 16.0 && !dressed) {
    \\#else
    \\    if (dist < 16.0) {
    \\#endif
    \\        vec2 fineSize = vec2(textureSize(texture0, 0));
    \\        if (fineSize.x > 200.0) {
    \\            vec2 fineUv = uv * fineSize / 150.0;
    \\            float nearWeight = 1.0 - smoothstep(3.5, 14.0, dist);
    \\#if defined(PROP_FIXED) || defined(LIT_PROP)
    \\            vec3 surfaceNormal = abs(worldNormal);
    \\            vec2 surfacePos = surfaceNormal.y > max(surfaceNormal.x, surfaceNormal.z) ? worldPos.xz : (surfaceNormal.x > surfaceNormal.z ? worldPos.zy : worldPos.xy);
    \\            float tag = floor((1.0 - tint.a) * 255.0 + 0.5);
    \\            bool timber = tag == 5.0 || tag == 4.0 || (tag == 0.0 && surfaceNormal.y < 0.25 && texel.r > texel.g * 1.10 && texel.g > texel.b * 1.15);
    \\            vec2 texX = dFdx(uv) * fineSize, texY = dFdy(uv) * fineSize;
    \\            float footprint = abs(texX.x * texY.y - texX.y * texY.x);
    \\            float resolve = 1.0 - smoothstep(0.23, 1.6, footprint);
    \\            vec2 tile = mat2(0.83, 0.56, -0.56, 0.83) * surfacePos;
    \\            vec2 grainPos = timber ? surfacePos.yx * vec2(0.94, 2.1) : tile * 0.88;
    \\            float detailLayer = timber ? 11.0 : 14.0;
    \\#ifdef GL_ES
    \\            float tooth = texture(matLib, vec3(grainPos, detailLayer)).r - 0.5;
    \\            float pores = texture(matLib, vec3(tile.yx * 1.47 + 0.37, 45.0)).r - 0.5;
    \\            float patina = texture(matLib, vec3(fineUv, 45.0)).r - 0.5;
    \\#else
    \\            float tooth, pores, patina;
    \\            bool authored = nmt.b > 0.3 && nmt.a > 0.5;
    \\            if (authored) {
    \\                vec3 speckAt = vec3(grainPos * 2.7, detailLayer);
    \\                tooth = 0.38 * (texture(matLib, speckAt).r - texture(matLib, speckAt, 3.5).r);
    \\                pores = 0.0;
    \\                patina = 0.0;
    \\            } else if (fullGrain > 0.5) {
    \\                tooth = texture(matLib, vec3(grainPos, detailLayer)).r - 0.5;
    \\                pores = texture(matLib, vec3(tile.yx * 1.47 + 0.37, 45.0)).r - 0.5;
    \\                patina = texture(matLib, vec3(fineUv, 45.0)).r - 0.5;
    \\            } else {
    \\                tooth = texture(matLib, vec3(grainPos, detailLayer), 1.0).r - 0.5;
    \\                pores = 0.0;
    \\                patina = tooth * 0.5;
    \\            }
    \\#endif
    \\            float solid = smoothstep(0.025, 0.14, max(max(texel.r, texel.g), texel.b)) * (tag == 7.0 ? 0.0 : 1.0);
    \\            float strength = (0.68 + 0.32 * resolve) * nearWeight * solid;
    \\            float relief = tooth * (timber ? 1.6 : 0.87) + pores * (timber ? 0.34 : 0.74);
    \\            base *= 1.0 + clamp(relief + patina * 0.71, -0.25, 0.25) * strength;
    \\#else
    \\            float fine = texture(matLib, vec3(fineUv, 45.0)).r + texture(matLib, vec3(fineUv.yx * 2.3 + 0.37, 14.0)).r - 1.0;
    \\            float strength = (0.55 + 0.32 * nearWeight) * (1.0 - wallGrain.z * smoothstep(0.34, 0.5, texel.g));
    \\            base *= clamp(1.0 + fine * strength * (1.0 - smoothstep(5.0, 16.0, dist)), 0.72, 1.3);
    \\#endif
    \\        }
    \\    }
    \\#endif
    \\#ifdef BAKED_PROPS
    \\    }
    \\#endif
    \\#if !defined(GL_ES) && (defined(PROP_FIXED) || defined(LIT_PROP) || defined(PROP_SURFACE)) && !defined(LIT_LEAF) && !defined(WALL_VERTEX)
    \\    // Painted windows share relief with timber trim. Keep the pane
    \\    // nearly planar so the trim's grain cannot sparkle across it.
    \\    if (sway == 0.0 && tint.a >= 0.9706 && tint.a < 0.9745) {
    \\        vec3 pane = normalize(worldNormal);
    \\        n = normalize(mix(gl_FrontFacing ? pane : -pane, n, 0.22));
    \\    }
    \\#endif
    \\
;

// Map-specific solids use detail 0, 5 (decals) or 7 (track). Only the
// separate terrain programs receive detail 1. Keep generic fallback support.
const lit_fs_grounded =
    \\#if !defined(GL_ES) || !defined(LIT_SOLID) || !defined(MAP_CONST)
    \\    if (detail > 0.5 && detail < 1.5 && groundXf.z > 0.5) {
    \\        base = groundSurface(n, dist);
    \\        if (pbrView >= 8 && pbrView <= 11) {
    \\            finalColor = vec4(base, 1.0);
    \\            return;
    \\        }
    \\        bakedOcc = groundOcc;
    \\        // The directional sky bake can over-occlude exposed desert slopes.
    \\        // Retain a small sand bounce in those areas without lifting direct shadows.
    \\        ambientFloor = terrainEven.w * (0.18 + 0.20 * max(n.y, 0.0));
    \\    }
    \\#endif
    \\#ifndef TERRAIN_DRY
    \\#ifndef TERRAIN_BAKE
    \\    if (sea.x > 0.5 && groundXf.z > 0.5 && worldNormal.y > 0.7 && worldPos.y < sea.z) {
    \\#ifdef LIT_SOLID
    \\        finalColor = seaSurface(dist, waterLight());
    \\        return;
    \\#else
    \\        base = wetBank(base);
    \\#endif
    \\    }
    \\#endif
    \\#endif
    \\
;

const lit_fs_light = lit_fs_leaf_vertex ++ "\n" ++
    \\#if !defined(GL_ES) && !defined(LIT_LEAF) && !defined(FRONTIER_STATIC_ROCK) && (defined(LIT_PROP) || defined(PROP_FIXED))
    \\    if (propData.x < 0.5 && n.y < 0.72 && groundXf.z > 0.5 && dist < 38.0) {
    \\        vec2 plane = abs(n.x) > abs(n.z) ? worldPos.zy : worldPos.xy;
    \\        float grain = textureLod(matLib, vec3(plane * 0.81, 14.0), max(0.0, log2(max(dist * 0.26, 1.0)))).r - 0.5;
    \\        float edge = 1.0 - smoothstep(0.01, 0.34, propData.x + 0.22 * grain);
    \\        edge *= (1.0 - smoothstep(0.28, 0.72, n.y)) * (1.0 - smoothstep(23.0, 38.0, dist));
    \\        edge *= 1.0 - smoothstep(0.35, 0.70, worldPos.y - textureLod(skyBase, (worldPos.xz + groundXf.x) * groundXf.y, 0.0).r);
    \\        vec3 pigment = textureLod(groundMap, (worldPos.xz + groundXf.x) * groundXf.y, 0.0).rgb;
    \\        vec3 soil = pigment / max(dot(pigment, vec3(0.30, 0.59, 0.11)), 0.10);
    \\        base *= mix(vec3(1.0), clamp(soil, 0.62, 1.38) * (0.75 + 0.18 * grain), 0.74 * edge);
    \\    }
    \\#endif
    \\
++ lightbake.glsl_apply ++
    \\    bakedOcc = max(bakedOcc, ambientFloor);
    \\    vec3 interior = lampFace * mix(vec3(1.0, 0.85, 0.64), vec3(1.0, 0.95, 0.84), lampFace);
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE) && !defined(RACE_SURFACE)
    \\    if (roadSheen == 0.0 && abs(worldPos.x - 330.0) < 13.0 && abs(worldPos.z) < 94.0 && worldPos.y < 12.8) {
    \\        float bay = abs(fract(worldPos.z / 9.0) - 0.5);
    \\        float falloff = 1.0 - smoothstep(0.12, 0.52, bay);
    \\        float overhead = 1.0 - smoothstep(0.25, 5.4, abs(abs(worldPos.x - 330.0) - 6.4));
    \\        float lamp = 0.44 + falloff * (0.29 + 0.50 * overhead);
    \\        float reach = (1.0 - smoothstep(86.0, 94.0, abs(worldPos.z))) * smoothstep(3.0, 5.1, worldPos.y);
    \\        interior += base * vec3(0.97, 0.81, 0.65) * lamp * reach;
    \\    }
    \\#endif
    \\#ifndef GL_ES
    \\    interior += paneSky;
    \\#endif
    \\#ifndef NO_WINDOW_LIGHT
    \\    bakedOcc = mix(bakedOcc, 1.0, lampGrid.w * 0.36);
    \\#if defined(BAKED_PROPS) || !defined(MOBILE_ENV)
    \\    // Only the instanced vertex shader supplies a nonzero window mask.
    \\    // Existing blue glazing charts exclude the brown mullions and frames.
    \\    if (lampGrid.w * propData.y > 0.0) {
    \\        float glass = smoothstep(0.01,0.13,base.b - base.r) * smoothstep(0.14,0.49,base.b);
    \\        interior = vec3(0.93,0.53,0.21) * (glass * propData.y * lampGrid.w);
    \\    }
    \\#endif
    \\#endif
    \\#if defined(SURFACE_CLASS) && !defined(WALL_VERTEX) && !defined(GL_ES)
    \\    if (propData.y < -8.5) interior = vec3(0.0);
    \\    else if (propData.y < -4.0) {
    \\        base = mix(base, vec3(0.80, 0.42, 0.41) * (0.6 + 0.6 * base.r), 0.6 * smoothstep(0.12, 0.35, base.r - max(base.g, base.b)));
    \\        interior = base * vec3(0.30, 0.21, 0.13) * ((-propData.y - 4.0) * 0.25 * lampGrid.w);
    \\    }
    \\    else if (propData.y < -1.5) interior = base * max(0.9 * lampGrid.w, 0.35);
    \\#endif
    \\#ifdef FLAT_STRUCTURE
    \\    float ndl0 = streetLight.w;
    \\#else
    \\    float ndl0 = dot(n, sunDir);
    \\#endif
    \\    float ndl = max(ndl0, 0.0);
    \\#if defined(ROADSIDE) && !defined(NO_AIR_FOG) && !defined(FXSW)
    \\    // With aerial fog, keep the shadow result live only across direct light.
    \\#define LATE_ROADSIDE_SHADOW
    \\#elif defined(HELD_SUN)
    \\    float vis = ndl <= 0.0 ? 1.0 : heldSun;
    \\#elif defined(VIEWMODEL_GUN) || defined(HAND_SKIN)
    \\    float heldSun = staticVary(dist);
    \\    float vis = ndl <= 0.0 ? 1.0 : (heldSun <= 0.0 ? 0.0 : min(dynVary(dist), heldSun));
    \\#elif defined(MODEST) && defined(RACE_RUBBLE) && !defined(FXSW)
    \\    float fixedSun = 1.0;
    \\    float movingSun = 1.0;
    \\    if ((sway > 0.0 ? ndl0 + 0.15 : ndl) > 0.0) {
    \\        fixedSun = staticVary(dist);
    \\        if (fixedSun > 0.0 || roadShade > 0.0) movingSun = dynVary(dist);
    \\    }
    \\    float vis = min(movingSun, fixedSun);
    \\#else
    \\    float vis = sunShadow(n, sway > 0.0 ? max(ndl0 + 0.15, 0.0) : ndl, dist);
    \\#endif
    \\#if defined(GRAZING_ROCK) && defined(TERRAIN_BAKE)
    \\    float raked = (1.0 - smoothstep(0.62, 0.82, n.y)) * (1.0 - smoothstep(0.20, 0.55, ndl));
    \\    ndl = mix(ndl, 0.16 + 0.35 * ndl, raked);
    \\    ndl0 = mix(ndl0, ndl, raked);
    \\    vis = mix(vis, 1.0, raked * 0.88);
    \\#endif
    \\#if defined(RACE_RUBBLE) && !defined(LATE_ROADSIDE_SHADOW)
    \\    if (roadShade > 0.0 && vis < 1.0) {
    \\        highp vec2 p = worldPos.xz;
    \\        float gaps = 0.33;
    \\        if (terrainEven.w < 0.5) {
    \\            vec2 along = normalize(sunDir.xz + vec2(0.0001));
    \\            highp vec2 q = vec2(dot(p, along) * 0.34, dot(p, vec2(-along.y, along.x)) * 0.62);
    \\#ifdef MODEST
    \\            float open = textureGrad(leafGaps, q / 64.0, dFdx(q) / 64.0, dFdy(q) / 64.0).r;
    \\#else
    \\            float leaves = drift(q) * 0.42 + drift(q * 2.3 + 9.0) * 0.34 + drift(q * 5.3 + 3.0) * 0.24;
    \\#endif
    \\            float roofed = step(-335.0, p.x) * step(p.x, -172.0) * step(290.0, p.y) * step(p.y, 362.0);
    \\#ifndef MODEST
    \\            float open = smoothstep(0.46, 0.68, leaves);
    \\#endif
    \\            gaps = (0.17 + 0.62 * open) * (1.0 - roofed);
    \\        }
    \\#if defined(MODEST) && !defined(FXSW)
    \\        vis = min(mix(gaps, 1.0, fixedSun), mix(0.06, 1.0, movingSun));
    \\#else
    \\        vis = min(mix(gaps, 1.0, staticVary(dist)), mix(0.06, 1.0, dynVary(dist)));
    \\#endif
    \\    }
    \\#endif
    \\#ifdef FXSW
    \\    if (lightLook.y < 0.0) {
    \\        vec3 ofill = mix(groundFill.rgb, skyFill.rgb, n.y * 0.5 + 0.5);
    \\        vec3 ocol = base * min(ofill + sunLight.rgb * ndl * vis + 0.06 * max(n.y, 0.0), vec3(1.12));
    \\        finalColor = vec4(airFog(ocol, dist), glassAlpha > 0.0 ? glassAlpha : 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#ifdef FXSW
    \\    if (pbrView < 0) {
    \\        float oactor = max(skinned, sheen);
    \\        vec3 oorm = vec3(1.0, roughness, metallic);
    \\        if (gunMr > 0.5) oorm = texture(partMask, uv).rgb;
    \\        vec3 ofill = ambientSH(n) * (1.0 + 0.12 * oactor) * oorm.r;
    \\        ofill *= mix(shadeFill * (sway > 0.0 ? 0.92 : 1.0), vec3(1.0), vis * smoothstep(0.0, 0.25, ndl));
    \\        float owrap = sway > 0.0 ? 0.0 : lightLook.x;
    \\        float okey = clamp((ndl0 + owrap) / (1.0 + owrap), 0.0, 1.0) * vis;
    \\        vec3 olight = ofill + sunLight.rgb * okey * lightLook.y + 0.06 * max(n.y, 0.0);
    \\        vec3 ocol = base * min(olight, vec3(lightLook.w));
    \\        float oshiny = max(max(oorm.b, sheen), max(1.0 - oorm.g * 2.0, 0.0));
    \\        if (oshiny + oactor > 0.01) {
    \\            vec3 ov = (viewPos - worldPos) / max(dist, 0.001);
    \\            vec3 oh = normalize(sunDir + ov);
    \\            float onv = clamp(dot(n, ov), 0.0, 1.0);
    \\            float ovh = clamp(dot(ov, oh), 0.0, 1.0);
    \\            float onh = clamp(dot(n, oh), 0.0, 1.0);
    \\            float ocoat = skinned * (1.0 - tint.a);
    \\            float orough = clamp(min(oorm.g, 1.0 - ocoat), 0.18, 1.0);
    \\            float oa = orough * orough;
    \\            float oa2 = oa * oa;
    \\            highp float od = (1.0 - onh * onh) + onh * onh * oa2;
    \\            float ok = (orough + 1.0) * (orough + 1.0) * 0.125;
    \\            float odirect = min(oa2 / (12.56637 * od * od * mix(onv, 1.0, ok) * mix(ndl, 1.0, ok)), 12.0) * ndl * vis;
    \\            vec3 of0 = mix(vec3(0.04), base * base, oorm.b);
    \\            float oedge = 1.0 - onv;
    \\            float ofh = 1.0 - ovh;
    \\            vec3 ofd = mix(of0, vec3(1.0), ofh * ofh * ofh * ofh * ofh);
    \\            vec3 ofe = mix(of0, max(vec3(1.0 - orough), of0), oedge * oedge * oedge * oedge * oedge);
    \\            float oheld = step(0.5, gunMr);
    \\            float oblend = smoothstep(-0.15 - orough * 0.6, 0.2 + orough * 0.6, reflect(-ov, n).y) * (1.0 - 0.6 * oheld);
    \\            vec3 oenv = mix(groundFill.rgb, skyFill.rgb, oblend) * mix(1.0, oorm.r * 0.42, oheld);
    \\            vec3 ospec = ofd * (sunLight.rgb * sunLight.rgb) * odirect + ofe * (oenv * oenv) * (1.0 - 0.5 * orough) * max(lightLook.z, 0.0);
    \\            ocol = sqrt(max(ocol * ocol * (1.0 - oorm.b) + ospec * max(oshiny, ocoat), vec3(0.0)));
    \\        }
    \\        finalColor = vec4(airFog(toneMap(ocol), dist), glassAlpha > 0.0 ? glassAlpha : 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#if defined(MODEST) && defined(LIT_SOLID) && defined(NEON_ROAD) && !defined(TERRAIN_BAKE) && !defined(GL_ES)
    \\    if (roadSheen > 0.0) {
    \\        vec3 streetAlb = toLinear(base);
    \\        float streetAo = min(bakedOcc, 1.0);
    \\        vec3 streetSky = irradiance(n);
    \\        vec3 streetView = (viewPos - worldPos) / max(dist, 0.001);
    \\        float streetNv = max(dot(n, streetView), 0.001);
    \\        float streetRough = mix(mix(1.0, 0.22, roadSheen), 0.56, matteAsphalt);
    \\        float streetA = streetRough * streetRough;
    \\        float streetF0 = mix(0.04, 0.021, matteAsphalt);
    \\        vec3 streetSun = toLinear(sunLight.rgb * lightLook.y) * (pbrLook.x * ndl * vis);
    \\        vec3 streetHalf = normalize(sunDir + streetView);
    \\        float streetEdge = 1.0 - max(dot(streetView, streetHalf), 0.0);
    \\        float streetEdge2 = streetEdge * streetEdge;
    \\        float streetFresnel = streetF0 + max(clamp((1.0 - streetRough) * 1.8, 0.0, 1.0) - streetF0, 0.0) * streetEdge2 * streetEdge2 * streetEdge;
    \\        float streetGlint = min(ggxD(n, streetHalf, max(dot(n, streetHalf), 0.0), streetA) * 0.5 / max(mix(2.0 * ndl * streetNv, ndl + streetNv, streetA), 0.0001), 64.0);
    \\        vec2 streetFit = splitSum(streetRough, streetNv);
    \\        float streetMirror = streetF0 * streetFit.x + streetFit.y;
    \\        vec3 streetBody = streetAlb * (1.0 - streetMirror);
    \\        vec3 streetLit = streetBody * (streetSky * streetAo + min(streetSun, vec3(8.0)));
    \\        streetLit += streetSky * streetAo * min(vec3(0.022 - 0.022 * matteAsphalt), streetAlb * 0.35);
    \\        vec3 streetWay = normalize(mix(reflect(-streetView, n), n, streetA));
    \\        vec3 streetShine = reflectedSky(streetWay, streetRough) * (streetMirror * streetAo * max(lightLook.z, 0.0));
    \\        streetShine = mix(streetShine, min(streetShine, streetLit * 0.6), matteAsphalt) + streetSun * (streetFresnel * streetGlint * 3.14159);
    \\        streetShine = mix(streetShine, min(streetShine, streetLit * asphaltReflectionCap), matteAsphalt);
    \\        vec3 street = finish(streetLit + streetShine, 0.85) + interior;
    \\        street = mix(street, vec3(dot(street, vec3(0.3, 0.59, 0.11))), roadGrey) + roadGlow;
    \\        street += (0.05 + base) * vec3(0.30, 0.33, 0.43) * (1.0 - smoothstep(0.02, 0.24, dot(street, vec3(0.3, 0.59, 0.11)))) * (1.0 - 0.7 * roadHood);
    \\#if !defined(GL_ES) && !defined(TERRAIN_BAKE)
    \\        streetAo *= 1.0 - 0.9 * roadHood;
    \\#endif
    \\        street = wetSurface(street, n, dist, matteAsphalt, smoothstep(0.3, 0.96, streetAo));
    \\        finalColor = vec4(airFog(street, dist), 1.0 + roadFilm);
    \\        return;
    \\    }
    \\#elif defined(MODEST) && defined(LIT_SOLID)
    \\    if (matteAsphalt > 0.5) {
    \\        vec3 paveAlb = toLinear(base);
    \\        float paveAo = min(bakedOcc, 1.0);
    \\        vec3 paveSky = irradiance(n);
    \\        vec3 paveView = (viewPos - worldPos) / max(dist, 0.001);
    \\        float paveNv = max(dot(n, paveView), 0.001);
    \\        vec3 paveSun = toLinear(sunLight.rgb * lightLook.y) * (pbrLook.x * ndl * vis);
    \\        float paveRough = mix(0.56, 0.94, terrainEven.w);
    \\        float paveA = paveRough * paveRough;
    \\        vec3 paveHalf = normalize(sunDir + paveView);
    \\        float paveEdge = 1.0 - max(dot(paveView, paveHalf), 0.0);
    \\        float paveEdge2 = paveEdge * paveEdge;
    \\        float paveFresnel = 0.021 + (clamp((1.0 - paveRough) * 1.8, 0.0, 1.0) - 0.021) * paveEdge2 * paveEdge2 * paveEdge;
    \\        float paveGlint = min(ggxD(n, paveHalf, max(dot(n, paveHalf), 0.0), paveA) * 0.5 / max(mix(2.0 * ndl * paveNv, ndl + paveNv, paveA), 0.0001), 64.0);
    \\        vec2 paveFit = splitSum(paveRough, paveNv);
    \\        float paveMirror = 0.021 * paveFit.x + paveFit.y;
    \\        vec3 paveBody = paveAlb * (1.0 - paveMirror);
    \\        vec3 paveLit = paveBody * (paveSky * paveAo + min(paveSun, vec3(8.0)));
    \\        vec3 paveShine = paveSky * (paveMirror * paveAo * max(lightLook.z, 0.0));
    \\        paveShine = min(paveShine, paveLit * mix(0.6, 8.0, terrainEven.w)) + paveSun * (paveFresnel * paveGlint * 3.14159);
    \\        vec3 paved = finish(paveLit + min(paveShine, paveLit * asphaltReflectionCap), 0.85) + interior;
    \\        paved = mix(paved, vec3(dot(paved, vec3(0.3, 0.59, 0.11))), roadGrey);
    \\        paved *= 1.0 + roadGrey * 0.44 * (1.0 - smoothstep(0.09, 0.32, paved.g));
    \\        paved = wetSurface(paved, n, dist, 1.0, smoothstep(0.3, 0.96, paveAo));
    \\        finalColor = vec4(airFog(paved, dist), 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#if defined(MODEST) && defined(LIT_LEAF)
    \\    if (sway > 0.0 && RAIN_AMOUNT <= 0.0) {
    \\        vec3 leafAlb = toLinear(base);
    \\        float leafAo = min(bakedOcc, 1.0);
    \\#ifdef LATE_ROADSIDE_SHADOW
    \\        float leafVis = sunShadow(n, max(ndl0 + 0.15, 0.0), dist);
    \\#else
    \\        float leafVis = vis;
    \\#endif
    \\        vec3 leafSky = mix(irradiance(n), irradiance(-n), 0.35) * (0.65 * leafAo);
    \\        vec3 leafSun = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;
    \\        vec3 leafWay = (worldPos - viewPos) / max(dist, 0.001);
    \\        float leafBack = clamp(dot(leafWay, sunDir), 0.0, 1.0);
    \\        leafBack *= leafBack;
    \\        leafBack *= leafBack;
    \\        float leafLive = smoothstep(0.0, 0.045, base.g - max(base.r, base.b)) * step(0.75, sway) * step(sway, 1.05);
    \\        float leafNight = step(1.125, lightLook.w);
    \\        vec3 leafTone = leafAlb / max(max(leafAlb.r, leafAlb.g), max(leafAlb.b, 1e-4));
    \\        vec3 leafLit = leafAlb * (leafSky + min(leafSun * (clamp((ndl0 + 0.15) / 1.15, 0.0, 1.0) * leafVis * 1.32), vec3(8.0)));
    \\        leafLit += leafLive * leafAlb * (0.48 * leafSky + vec3(1.00, 1.08, 0.72) * leafSun * ((0.12 * max(-ndl0, 0.0) + 0.18 * leafBack) * mix(leafVis, leafAo, 0.23)));
    \\        leafLit += min(vec3(0.022), leafAlb * 0.35) * leafSky;
    \\        leafLit += min(leafSky * 0.06, leafLit * mix(1.0, 0.19, leafLive)) * mix(vec3(1.0), leafTone, 0.85);
    \\        leafLit += leafAlb * leafTone * leafSun * (leafVis * ((0.08 + 0.08 * leafNight) * leafBack + (0.05 + 0.06 * leafNight) * clamp(-ndl0, 0.0, 1.0)));
    \\        vec3 leafOut = finish(leafLit, 0.0) + interior;
    \\        leafOut = wetSurface(leafOut, n, dist, 0.0, smoothstep(0.3, 0.96, leafAo));
    \\        finalColor = vec4(airFog(leafOut, dist), 1.0);
    \\        return;
    \\    }
    \\#endif
    \\    float actor = max(skinned, sheen);
    \\    vec3 orm = vec3(1.0, roughness, metallic);
    \\#if (defined(PROP_FIXED) || defined(LIT_PROP) || defined(PROP_SURFACE)) && !defined(LIT_LEAF) && !defined(WALL_VERTEX)
    \\    if (sway == 0.0 && tint.a >= 0.9706 && tint.a < 0.998) {
    \\        float tag = floor((1.0 - tint.a) * 255.0 + 0.5);
    \\        vec2 finishRM = tag < 1.5 ? vec2(0.39, 0.79) :
    \\                        tag < 2.5 ? vec2(0.85, 0.04) :
    \\                        tag < 3.5 ? vec2(0.47, 0.07) :
    \\                        tag < 4.5 ? vec2(0.58, 0.0) :
    \\                        tag < 5.5 ? vec2(0.93, 0.0) :
    \\                        tag < 6.5 ? vec2(0.92, 0.0) : vec2(0.24, 0.0);
    \\        float pores = clamp(0.5 - dot(base, vec3(0.30, 0.59, 0.11)), -0.38, 0.38);
    \\        finishRM.x += pores * (tag < 6.5 ? 0.19 : 0.04);
    \\        orm.gb = mix(orm.gb, finishRM, 1.0 - smoothstep(32.0, 74.0, dist));
    \\    }
    \\#ifdef DRESSED
    \\    if (dressed) orm.gb = vec2(clamp(stuffs[stuff].z + 0.35 * finishing.w, 0.08, 1.0), stuffs[stuff].w);
    \\    if (stuff == 7) orm.gb = vec2(mix(0.07, 0.70, smoothstep(0.20, 0.34, dot(texel.rgb, vec3(0.30, 0.59, 0.11)))), 0.0);
    \\#endif
    \\#endif
    \\#ifdef GLOVE_ROUGH
    \\    if (gunMr > 0.2 && gunMr < 0.3) orm.g = GLOVE_ROUGH;
    \\#endif
    \\    if (gunMr > 0.5) orm = texture(partMask, uv).rgb;
    \\#ifdef WALL_VERTEX
    \\    float ao = bakedOcc;
    \\    const float micro = 1.0;
    \\#else
    \\    float armour = step(1.1, gunMr) * step(gunMr, 1.4);
    \\    float matAo = mix(1.0, mix(0.2, 0.4, armour) + mix(0.8, 0.6, armour) * orm.r, step(gunMr, 2.0));
    \\    float ao = matAo * bakedOcc;
    \\    // 0.9999 rounds to one at mediump. Bound the denominator after subtraction.
    \\    float micro = max(clamp(ndl * inversesqrt(max(1.0 - matAo, 0.0001)), 0.0, 1.0), armour);
    \\#endif
    \\#ifndef LATE_ROADSIDE_SHADOW
    \\    float key = ndl * vis * micro * micro;
    \\    if (sway > 0.0) key = clamp((ndl0 + 0.15) / 1.15, 0.0, 1.0) * vis * 1.2;
    \\#endif
    \\    vec3 alb = toLinear(base);
    \\    vec3 bounceOcc = max(vec3(ao), ((ao * (2.0404 * alb - 0.3324) + (0.6417 - 4.7951 * alb)) * ao + (2.7552 * alb + 0.6903)) * ao);
    \\#ifdef WALL_VERTEX
    \\    vec3 irrN = wallIrr.rgb;
    \\    vec3 amb = irrN;
    \\#elif defined(FLAT_STRUCTURE)
    \\    vec3 irrN = streetLight.rgb;
    \\    vec3 amb = irrN;
    \\#else
    \\#if defined(VIEWMODEL_GUN) || defined(ACTOR) || defined(STATIC_PROP) || defined(LIT_SOLID)
    \\    vec3 irrN = max(irrSH[0] - irrSH[7] + n.x * (irrSH[1] + irrSH[4] * n.z + irrSH[5] * n.y + irrSH[8] * n.x) + n.y * (irrSH[2] + irrSH[6] * n.z + 3.0 * irrSH[7] * n.y) + n.z * (irrSH[3] - irrSH[8] * n.z), vec3(0.0));
    \\    vec3 amb = irrN;
    \\#else
    \\    vec3 shOdd = irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z;
    \\    vec3 shEven = irrSH[0] + irrSH[4] * (n.x * n.z) + irrSH[5] * (n.x * n.y) + irrSH[6] * (n.y * n.z) + irrSH[7] * (3.0 * n.y * n.y - 1.0) + irrSH[8] * (n.x * n.x - n.z * n.z);
    \\    vec3 irrN = max(shEven + shOdd, vec3(0.0));
    \\    vec3 amb = irrN;
    \\    if (sway > 0.0) amb = mix(amb, max(shEven - shOdd, vec3(0.0)), 0.35) * 0.65;
    \\#endif
    \\#endif
    \\#if defined(VIEWMODEL_GUN) || defined(HAND_SKIN)
    \\    const float held = 1.0;
    \\    float heldFill = 1.0 + 1.3 * (1.0 - heldSun);
    \\    amb *= heldFill;
    \\#ifdef HAND_SKIN
    \\    amb = mix(amb, vec3(dot(amb, vec3(0.2126, 0.7152, 0.0722))), 0.6);
    \\#endif
    \\#elif defined(HELD_LOOK)
    \\    float held = max(step(0.5, gunMr), step(0.5, skinned)) * step(dist, 1.6);
    \\    float facing = mix(1.0, smoothstep(0.0, 0.45, dot(normalize(worldNormal), sunDir)), held);
    \\    key *= facing;
    \\    vis *= facing;
    \\    float heldFill = 1.0 + 1.3 * held * (1.0 - staticVary(dist));
    \\    amb *= heldFill;
    \\#endif
    \\#if defined(VIEWMODEL_GUN) || defined(HELD_LOOK)
    \\#ifdef VIEWMODEL_GUN
    \\    const float steel = 1.0;
    \\#else
    \\    float steel = held * step(0.5, gunMr);
    \\#endif
    \\    const vec3 luma = vec3(0.2126, 0.7152, 0.0722);
    \\#ifdef PACKED_VIEW
    \\    vec3 airHue = heldAir.rgb;
    \\    float airLum = heldAir.a;
    \\    const float glove = 0.0;
    \\    amb *= 0.95 + 0.35 * n.y;
    \\#else
    \\    float airLum = dot(irrSH[0], luma);
    \\    vec3 airHue = mix(vec3(1.0), irrSH[0] / max(airLum, 0.0001), 0.35);
    \\    float glove = step(0.2, gunMr) * step(gunMr, 0.3);
    \\    amb = mix(amb, mix(airHue, vec3(1.0), glove) * dot(amb, luma), max(0.85 * steel, glove)) * (1.0 + steel * (0.35 * n.y - 0.05));
    \\#endif
    \\#endif
    \\    amb *= bounceOcc;
    \\#ifdef LIT_LEAF
    \\    if (RAIN_AMOUNT > 0.0) amb *= mix(1.0, (0.35 + 0.65 * ao) * mix(0.42, 1.05, smoothstep(0.06, 0.34, dot(base, vec3(0.3, 0.59, 0.11)))) * (0.8 + 0.25 * n.y), step(0.001, sway));
    \\#endif
    \\    // The sky volume includes indirect light and can exceed unity.
    \\    // Preserve that bounce in amb, but visibility and wetness are fractions.
    \\    float skyOpen = min(ao, 1.0);
    \\    float lift = 0.022 - 0.022 * matteAsphalt;
    \\#ifdef LATE_ROADSIDE_SHADOW
    \\    float vis = sunShadow(n, sway > 0.0 ? max(ndl0 + 0.15, 0.0) : ndl, dist);
    \\    float key = ndl * vis * micro * micro;
    \\#endif
    \\    vec3 sunL = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;
    \\#if defined(VIEWMODEL_GUN) || defined(HELD_LOOK)
    \\    sunL = mix(sunL, vec3(dot(sunL, luma)), 0.32 * steel);
    \\#endif
    \\#if defined(SUBURB_DECOR) || (defined(CHUNK_LIT) && defined(NO_RAIN))
    \\    // Dry structure and roadside draws bind non-metallic, unit-rough
    \\    // materials. Asphalt and paint have their own draws.
    \\    // With unit roughness splitSum has r.x == 0, so ab is independent
    \\    // of the view angle. The direct highlight still uses the actual view.
    \\#ifdef CHUNK_LIT
    \\    {
    \\#else
    \\    if (roughness == 1.0 && metallic == 0.0 && matteAsphalt == 0.0 && roadSheen == 0.0) {
    \\#endif
    \\        // With no direct light the whole highlight is zero. The diffuse
    \\        // and sky terms below still use the original material and occlusion.
    \\        vec3 spec = vec3(0.0);
    \\#ifdef CHUNK_LIT
    \\        if (ndl > 0.0 && vis > 0.0)
    \\#endif
    \\        {
    \\            vec3 v = (viewPos - worldPos) / max(dist, 0.001);
    \\            float nv = max(dot(n, v), 0.001);
    \\#ifdef CHUNK_LIT
    \\            // At unit roughness GGX D is 1/pi. For unit view and sun
    \\            // directions V.H = sqrt((1 + V.L) / 2). Keep the angle,
    \\            // shadow visibility and the original grazing-angle cap.
    \\            const float df = 0.31831;
    \\            float f = 1.0 - sqrt(max(0.5 + 0.5 * dot(v, sunDir), 0.0));
    \\#else
    \\            vec3 h = normalize(sunDir + v);
    \\            float nh = max(dot(n, h), 0.0);
    \\            float f = 1.0 - max(dot(v, h), 0.0);
    \\            float df = ggxD(n, h, nh, 1.0);
    \\#endif
    \\            float f2 = f * f;
    \\            float fs = 0.04 + 0.96 * (f2 * f2 * f);
    \\            float vis2 = 0.5 / (ndl + nv);
    \\            spec = fs * min(df * vis2, 64.0) * 3.14159 * sunL * (ndl * vis);
    \\        }
    \\        vec2 ab = splitSum(1.0, 0.5);
    \\        float fss = 0.04 * ab.x + ab.y;
    \\        float missing = 1.0 - (ab.x + ab.y);
    \\        const float favg = 0.04 + 0.96 / 21.0;
    \\        float fms = fss * favg / (1.0 - missing * favg);
    \\        vec3 diffuse = amb * (fms * missing + min(vec3(lift), alb * 0.35) + alb * (1.0 - fss)) + alb * min(sunL * key, vec3(8.0));
    \\        vec3 lin = diffuse + (spec + irrN * fss * (skyOpen * max(lightLook.z, 0.0)));
    \\        vec3 col = finish(lin, 0.85) + interior;
    \\#ifdef INDOOR_FLAG
    \\        if (indoor < 0.5)
    \\#endif
    \\        col = wetSurface(col, n, dist, wetRoad, smoothstep(0.3, 0.96, ao));
    \\        finalColor = vec4(airFog(col, dist), 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#ifdef WALL_VERTEX
    \\    float wallFss = wallBrdf.y;
    \\    // The two a004 terms in the split sum cancel. Recover the missing
    \\    // energy from roughness so the pane mask needs no extra varying.
    \\    float wallDamp = RAIN_AMOUNT * (0.13 + 0.87 * max(0.0,n.y)) * skyOpen;
    \\    float wallMissing = 0.495 * (1.0 - 0.23 * wallDamp);
    \\    const float wallFavg = 0.04 + 0.96/21.0;
    \\    float wallFms = wallFss * wallFavg / (1.0-wallMissing*wallFavg);
    \\#ifdef OLD_WALL
    \\    const float wallLift = 0.0;
    \\#else
    \\    const float wallLift = 0.022;
    \\#endif
    \\    vec3 wallDiffuse = amb * (wallFms * wallMissing + min(vec3(wallLift), alb * 0.35) + alb * (1.0 - wallFss)) + alb * min(sunL*key,vec3(8.0));
    \\    vec3 wallShine = sunL * (wallBrdf.x * vis) + irrN * wallFss * (skyOpen * max(lightLook.z,0.0));
    \\    vec3 wallLinear = wallDiffuse + wallShine;
    \\#ifdef OLD_WALL
    \\    wallLinear *= 1.0 - 0.22 * wallDamp;
    \\#else
    \\    wallLinear *= 1.0 - 0.4 * wallDamp;
    \\#endif
    \\    vec3 wallColor = finish(wallLinear, 0.85);
    \\    finalColor = vec4(airFog(wallColor + interior,dist),1.0);
    \\    return;
    \\#endif
    \\    // Outfit alpha is perceptual roughness. Hands and legacy rigs have
    \\    // opaque vertex colours and keep the caller's surface.
    \\    float outfit = skinned * step(tint.a, 0.98);
    \\    float rough = mix(clamp(mix(orm.g, tint.a, outfit), 0.08, 1.0), 0.22, roadSheen);
    \\    float damp = RAIN_AMOUNT * (0.13 + 0.87 * max(0.0,n.y)) * skyOpen;
    \\#ifdef INDOOR_FLAG
    \\    damp *= 1.0 - indoor;
    \\#endif
    \\    rough *= 1.0 - damp * mix(0.23,0.41,orm.b);
    \\    rough = mix(rough, mix(0.56, 0.94, terrainEven.w), matteAsphalt);
    \\    float mtl = clamp(orm.b, 0.0, 1.0);
    \\#ifdef TERRAIN_BAKE
    \\    vec3 v = vec3(0.0, 1.0, 0.0);
    \\#elif defined(HELD_SUN)
    \\    vec3 v = normalize(toEye);
    \\#else
    \\    vec3 v = (viewPos - worldPos) / max(dist, 0.001);
    \\#endif
    \\    float nv = max(dot(n, v), 0.001);
    \\#if !defined(NO_SPEC_AA) && !defined(TERRAIN_BAKE) && !defined(LIT_LEAF) && !defined(LIT_PROP) && !defined(PROP_SURFACE)
    \\    vec3 turnX = dFdx(n);
    \\    vec3 turnY = dFdy(n);
    \\    float blur = min(0.4 * (dot(turnX, turnX) + dot(turnY, turnY)), 0.2);
    \\    rough = min(rough + blur, 1.0);
    \\    float a = rough * rough;
    \\#else
    \\    float a = rough * rough;
    \\#endif
    \\    float a2 = a * a;
    \\#ifdef VIEWMODEL_GUN
    \\    vec3 f0 = mix(vec3(0.04), max(alb, vec3(0.03, 0.031, 0.033)), mtl);
    \\#elif defined(LIT_LEAF) || defined(LIT_PROP) || defined(PROP_SURFACE)
    \\    vec3 f0 = mix(vec3(0.04), alb, mtl);
    \\#else
    \\    vec3 f0 = mix(vec3(mix(0.04, 0.021, matteAsphalt)), max(alb, vec3(0.045, 0.047, 0.05) * step(0.5, gunMr)), mtl);
    \\#endif
    \\    f0 = mix(f0, sqrt(max(f0, vec3(0.0)) * 0.56), mtl * step(3.5, gunMr));
    \\#if defined(DRESSED) && (defined(PROP_FIXED) || defined(LIT_PROP) || defined(PROP_SURFACE)) && !defined(LIT_LEAF) && !defined(WALL_VERTEX)
    \\    if (stuff == 5 || stuff == 6 || stuff == 14) f0 *= 0.15 + 0.85 * smoothstep(0.0, 0.16, dot(base, vec3(0.30, 0.59, 0.11)));
    \\#endif
    \\    vec3 sunSpec = vec3(0.0);
    \\    // Only the direct GGX lobe vanishes. Keep the split-sum response
    \\    // and view-dependent sky reflection outside this test.
    \\#if defined(MOBILE_ENV) && (defined(PACKED_VIEW) || defined(HAND_SKIN) || defined(LIT_PROP) || defined(LIT_LEAF))
    \\    if (ndl > 0.0 && vis > 0.0)
    \\#endif
    \\    {
    \\        vec3 h = normalize(sunDir + v);
    \\        float nh = max(dot(n, h), 0.0);
    \\        float vh = max(dot(v, h), 0.0);
    \\#ifdef PACKED_VIEW
    \\        float denom = max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\#else
    \\        float vis2 = 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\#endif
    \\        float fh = 1.0 - vh;
    \\        float fh2 = fh * fh;
    \\#if defined(GL_ES) || defined(VIEWMODEL_GUN) || defined(HAND_SKIN) || defined(TERRAIN_BAKE)
    \\        vec3 fs = f0 + (1.0 - f0) * (fh2 * fh2 * fh);
    \\#else
    \\        float grazing = max(clamp((1.0 - rough) * 1.8, 0.0, 1.0), max(step(0.01, gunMr), actor));
    \\        vec3 fs = f0 + max(vec3(grazing) - f0, 0.0) * (fh2 * fh2 * fh);
    \\#endif
    \\#ifdef PACKED_VIEW
    \\        sunSpec = sunL * (fs * (min(ggxD(n, h, nh, a) * 1.570795 / denom, 201.06176) * (ndl * vis)));
    \\#else
    \\        sunSpec = fs * min(ggxD(n, h, nh, a) * vis2, 64.0) * 3.14159 * sunL * (ndl * vis);
    \\#if !defined(GL_ES) && !defined(TERRAIN_BAKE)
    \\        if (gunMr > 3.5) {
    \\            float wide = max(a, 0.30);
    \\            sunSpec += fs * min(ggxD(n, h, nh, wide) * 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, wide), 0.0001), 12.0) * 3.14159 * sunL * (ndl * vis * 0.55);
    \\        }
    \\#endif
    \\#endif
    \\    }
    \\#if !defined(GL_ES) && (defined(PROP_FIXED) || defined(LIT_PROP) || defined(PROP_SURFACE)) && !defined(LIT_LEAF) && !defined(WALL_VERTEX)
    \\    // Keep low-angle sun from clipping the coloured finish on broad
    \\    // metal panels. Scale all channels together to preserve hue.
    \\    if (sway == 0.0 && tint.a > 0.986 && tint.a < 0.998) {
    \\        float peak = max(sunSpec.r, max(sunSpec.g, sunSpec.b));
    \\        sunSpec /= 1.0 + 1.5 * peak * (1.0 - smoothstep(32.0, 74.0, dist));
    \\    }
    \\#elif defined(VIEWMODEL_GUN)
    \\    sunSpec /= 1.0 + 1.3 * sunSpec.g;
    \\#elif defined(HAND_SKIN)
    \\    sunSpec /= 1.0 + 3.0 * sunSpec.g;
    \\#elif !defined(LIT_LEAF) && !defined(LIT_PROP) && !defined(PROP_SURFACE)
    \\#ifdef HELD_LOOK
    \\    sunSpec /= 1.0 + mix(mix(3.0, 1.3, held), 0.35, armour) * step(0.2, gunMr) * sunSpec;
    \\#else
    \\    sunSpec /= 1.0 + mix(3.0, 0.35, armour) * step(0.2, gunMr) * sunSpec;
    \\#endif
    \\#endif
    \\    vec2 ab = splitSum(rough, nv);
    \\    vec3 fss = f0 * ab.x + ab.y;
    \\    vec3 kd = alb * (1.0 - mtl);
    \\#ifdef VIEWMODEL_GUN
    \\    lift = 0.0;
    \\#elif defined(HELD_LOOK)
    \\    lift *= 1.0 - steel;
    \\#endif
    \\    // Limit the neutral fill to the diffuse reflectance of the surface.
    \\    // A constant white term overwhelms dark joins and bare metal.
    \\#if defined(LIT_PROP) || defined(PROP_FIXED) || defined(PROP_SURFACE) || (defined(LIT_SOLID) && !defined(TERRAIN_BAKE))
    \\    vec3 fillFloor = min(vec3(lift), kd * 0.35);
    \\#else
    \\    vec3 fillFloor = vec3(lift);
    \\#endif
    \\#if defined(PACKED_VIEW) || (defined(STATIC_PROP) && defined(NO_RAIN))
    \\    // In splitSum the two a004 terms cancel in ab.x + ab.y.
    \\    // Fold the missing energy into the multiple scattering term.
    \\    float ess = 1.0 - 0.55 * rough;
    \\    vec3 favg = f0 + (1.0 - f0) / 21.0;
    \\    vec3 fms = fss / (1.0 - (1.0 - ess) * favg) - fss;
    \\    vec3 diffuse = amb * (fms + fillFloor + kd * (1.0 - fss)) + kd * min(sunL * key, vec3(8.0));
    \\#else
    \\    float ess = ab.x + ab.y;
    \\    vec3 favg = f0 + (1.0 - f0) / 21.0;
    \\#ifdef SPARE
    \\    vec3 fms = fss * favg;
    \\#else
    \\    vec3 fms = fss * favg / (1.0 - (1.0 - ess) * favg);
    \\#endif
    \\    vec3 diffuse = amb * (fms * (1.0 - ess) + fillFloor + kd * (1.0 - fss)) + kd * min(sunL * key, vec3(8.0));
    \\#endif
    \\    // Rough surfaces use broad sky irradiance instead of a probe.
    \\    // Both paths need occlusion, including under roofs and in recesses.
    \\    vec3 envSpec = irrN * fss * (skyOpen * max(lightLook.z, 0.0));
    \\    if (rough < 0.6 || mtl > 0.05 || gunMr > 0.5 || skinned > 0.0 || sheen > 0.0 || glassAlpha > 0.0 || roadSheen > 0.0) {
    \\        vec3 r = reflect(-v, n);
    \\        float seen = skyOpen;
    \\#if defined(VIEWMODEL_GUN) || defined(HAND_SKIN)
    \\        float specOcc = clamp(seen + exp2(-16.0 * a - 1.0) * (nv + seen - 1.0), 0.0, 1.0);
    \\#else
    \\        float specOcc = clamp(pow(nv + seen, exp2(-16.0 * a - 1.0)) - 1.0 + seen, 0.0, 1.0);
    \\#endif
    \\#if !defined(NO_SPEC_BOUNCE) && !defined(VIEWMODEL_GUN) && !defined(HAND_SKIN) && !defined(LIT_LEAF) && !defined(LIT_PROP) && !defined(PROP_SURFACE)
    \\        vec3 open = max(vec3(specOcc), ((specOcc * (2.0404 * f0 - 0.3324) + (0.6417 - 4.7951 * f0)) * specOcc + (2.7552 * f0 + 0.6903)) * specOcc);
    \\#else
    \\        float open = specOcc;
    \\#endif
    \\#if !defined(LIT_LEAF) && !defined(LIT_PROP) && !defined(PROP_SURFACE)
    \\#if defined(VIEWMODEL_GUN) || defined(HAND_SKIN) || defined(HELD_LOOK)
    \\        open *= heldFill;
    \\#endif
    \\#ifndef VIEWMODEL_GUN
    \\        open *= 1.0 - step(0.5, gunMr) * (1.0 - armour) * (0.2 * nv * nv + 0.3 * clamp(0.375 - 1.25 * r.y, 0.0, 1.0));
    \\#endif
    \\#endif
    \\        vec3 mirror = reflectedSky(normalize(mix(r, n, a)), rough);
    \\        // Narrow horizon reflections turn with the forged bevels. Use
    \\        // the existing irradiance and the material's specular response.
    \\        if (gunMr > 3.5) {
    \\            float sharp = 0.03 + 0.55 * a;
    \\            float over = smoothstep(-sharp, sharp, r.y);
    \\            float rim = (r.y - 0.10) / (0.07 + 0.55 * a);
    \\            vec3 above = mirror * 1.15 + irrN * (0.22 + 0.55 * max(r.y, 0.0) + 2.1 * exp(-rim * rim));
    \\            mirror = mix(mirror * 0.35 + irrDown * 0.30, above, over);
    \\        }
    \\#if defined(VIEWMODEL_GUN) || defined(HELD_LOOK)
    \\        mirror = mix(mirror, mix(airHue, vec3(1.0), glove) * dot(mirror, luma), max(0.8 * steel, glove));
    \\#endif
    \\#ifdef VIEWMODEL_GUN
    \\        envSpec = mirror * (0.45 * max(lightLook.z, 0.0));
    \\#else
    \\        vec3 probeSpec = mirror * fss * (open * max(lightLook.z, 0.0));
    \\#if !defined(GL_ES) && (defined(LIT_PROP) || defined(PROP_SURFACE)) && !defined(LIT_LEAF)
    \\        // Fade to the broad lobe before either probe cutoff. Otherwise
    \\        // grain straddling the roughness threshold outlines each pore.
    \\        float probeWeight = max(1.0 - smoothstep(0.48, 0.60, rough), smoothstep(0.05, 0.10, mtl));
    \\        envSpec = mix(envSpec, probeSpec, probeWeight);
    \\#else
    \\        envSpec = probeSpec;
    \\#endif
    \\#endif
    \\#if defined(VIEWMODEL_GUN) || defined(HELD_LOOK)
    \\        vec2 ahead = -v.xz * inversesqrt(max(dot(v.xz, v.xz), 0.0001));
    \\        vec2 flank = vec2(-ahead.y, ahead.x);
    \\        vec3 seenBy = vec3(dot(r.xz, flank), r.y, dot(r.xz, ahead));
    \\        float wide = 0.05 + 1.3 * a;
    \\        vec4 from = vec4(0.30 + wide, 0.35 - 0.5 * a, 0.84 - 0.5 * a, 0.86 - 0.5 * a);
    \\        vec4 ramp = vec4(abs(0.18 * seenBy.y - 0.984 * seenBy.z), seenBy.y, vec2(-0.80, 0.86) * seenBy.x + vec2(0.42, 0.30) * seenBy.y + vec2(0.43, 0.41) * seenBy.z);
    \\        ramp = clamp((ramp - from) / (vec4(0.30 - min(wide, 0.30), 0.75, 0.97, 0.98) - from), 0.0, 1.0);
    \\        ramp *= ramp * (3.0 - 2.0 * ramp);
    \\        float top = ramp.x * ramp.y;
    \\        float left = ramp.z;
    \\        float right = ramp.w;
    \\        float sunSide = dot(sunDir.xz, flank);
    \\        vec2 facing = vec2(seenBy.x, seenBy.y - 0.32) / vec2(0.42 + 0.4 * a, 0.34 + 0.24 * a);
    \\        float front = max(1.0 - dot(facing, facing), 0.0) * clamp(1.1 * seenBy.z + 0.22, 0.0, 1.0);
    \\        vec3 air = airHue * (airLum * (2.9 * top + (1.0 - 0.8 * a) * (2.1 * left + 1.6 * right) + 0.8 * front));
    \\        vec3 lamp = (air + sunL * ((0.10 + 0.16 * vis) * (2.0 * top + 2.2 * (1.0 - sunSide) * left + 2.2 * (1.0 + sunSide) * right))) / (1.0 + 2.2 * a);
    \\#ifdef VIEWMODEL_GUN
    \\        envSpec = (envSpec + lamp) * fss * (open * (0.7 + 0.55 * clamp(1.1 * r.y + 0.445, 0.0, 1.0)));
    \\#else
    \\        envSpec += lamp * fss * open * max(steel, 0.9 * armour);
    \\        envSpec *= 1.0 + steel * (0.55 * clamp(1.1 * r.y + 0.445, 0.0, 1.0) - 0.3);
    \\#endif
    \\#endif
    \\    }
    \\#ifdef ROAD_LIGHT_BAKE
    \\    // The overhead bake camera misses the broad sun reflection seen
    \\    // from the track. Integrate the asphalt GGX lobe around the normal
    \\    // at a shallow viewing angle. Only the map baker runs this loop.
    \\    vec3 tangent = normalize(cross(n, abs(n.x) < 0.9 ? vec3(1,0,0) : vec3(0,0,1)));
    \\    vec3 bitangent = cross(n, tangent);
    \\    const float roadNv = 0.25;
    \\    float smith = 0.5 / max(mix(2.0 * ndl * roadNv, ndl + roadNv, a), 0.0001);
    \\    float lobe = 0.0;
    \\    for (int i = 0; i < 8; ++i) {
    \\        float angle = float(i) * 0.78539816;
    \\        vec3 eye = n * roadNv + sqrt(1.0 - roadNv * roadNv) * (cos(angle) * tangent + sin(angle) * bitangent);
    \\        vec3 halfDir = normalize(eye + sunDir);
    \\        float edge = clamp(1.0 - dot(eye, halfDir), 0.0, 1.0);
    \\        float edge2 = edge * edge;
    \\        float fresnel = 0.021 + 0.979 * edge2 * edge2 * edge;
    \\        lobe += fresnel * min(ggxD(n, halfDir, max(dot(n, halfDir), 0.0), a) * smith, 64.0);
    \\    }
    \\    vec3 reflected = envSpec + sunL * (ndl * vis * (3.14159 / 8.0) * lobe * terrainEven.w);
    \\#elif defined(TERRAIN_BAKE)
    \\    vec3 reflected = envSpec;
    \\#if defined(LIT_TERRAIN) && !defined(NO_PAVEMENT)
    \\    float lawn = 0.65 * step(2.5, terrainPave.y) * smoothstep(0.7, 0.9, 1.0 - kd.b / max(kd.g, 1e-4)) * smoothstep(0.0, 0.12, 1.04 - kd.r / max(kd.g, 1e-4));
    \\    diffuse = mix(diffuse, amb * kd + kd * min(sunL * key, vec3(8.0)), lawn);
    \\    reflected *= 1.0 - lawn;
    \\#endif
    \\#else
    \\#ifndef MOBILE_ENV
    \\    envSpec = mix(envSpec, min(envSpec, diffuse * 0.6), matteAsphalt * (1.0 - terrainEven.w));
    \\#endif
    \\    vec3 reflected = sunSpec + envSpec;
    \\#endif
    \\#if defined(SURFACE_CLASS) && !defined(NO_RAIN)
    \\    // Material tags fade to matte over distance. Keep rust (0.04)
    \\    // and enamel (0.07) at their authored response without a hard cut.
    \\    float film = RAIN_AMOUNT * (1.0 - smoothstep(0.04, 0.07, mtl));
    \\    reflected = mix(reflected, min(reflected, diffuse * 0.5), film);
    \\#endif
    \\    vec3 lin = diffuse + mix(reflected, min(reflected, diffuse * asphaltReflectionCap), matteAsphalt);
    \\#if !defined(LIT_SOLID) && !defined(LIT_TERRAIN) && !defined(OPEN_ROAD)
    \\#ifdef SURFACE_CLASS
    \\    lin *= 1.0 - mix(0.4, 0.22, mtl) * damp;
    \\#if !defined(NO_GLASS_SKY) && !defined(GL_ES)
    \\    float pane = propData.y < -4.0 ? 0.0 : propData.y < -1.5 ? -propData.y - 2.0 : max(-propData.y, 0.0);
    \\    lin = mix(lin, irrN * vec3(0.86, 0.95, 1.08) * max(lightLook.z, 0.0), pane * min(ao * ao, 1.0));
    \\    if (propData.y < -9.5) {
    \\        vec2 m = uv * uvScale - vec2(0.0, 2.0);
    \\        bool roof = m.y > 10.0;
    \\        vec3 along = normalize(cross(vec3(0.0, 1.0, 0.0), n) + vec3(1e-5, 0.0, 0.0));
    \\        float turn = dot(dFdx(worldPos), along) * dFdx(m.x) + dot(dFdy(worldPos), along) * dFdy(m.x);
    \\        vec2 lean = vec2(turn < 0.0 ? dot(v, along) : -dot(v, along), -v.y) / max(nv, 0.25);
    \\        float ridge = m.x * 114.24;
    \\        float crisp = 1.0 - smoothstep(0.9, 2.6, fwidth(ridge));
    \\        float rib = sin(ridge) * crisp;
    \\        float haze = paneBlur(vec2(m.x * 0.9 + 3.0, m.y * 0.55)) * 0.6 + paneBlur(vec2(m.x * 9.0, m.y * 0.5 + 7.0)) * 0.4;
    \\        float glint = smoothstep(0.52, 0.86, haze + 0.05 * rib);
    \\        vec3 light = irrN * max(lightLook.z, 0.0) + sunL * (0.24 + 0.55 * vis * max(ndl0, 0.0));
    \\        vec3 scene;
    \\        if (roof) {
    \\            float low = smoothstep(12.0, 13.4, m.y + 0.4 * haze);
    \\            scene = mix(vec3(0.19, 0.245, 0.31), vec3(0.215, 0.245, 0.18), 0.75 * low);
    \\        } else {
    \\            vec2 near = m + clamp(lean, -2.5, 2.5) * 0.35 + vec2(0.035 * cos(ridge) * crisp, 0.0);
    \\            vec2 deep = m + clamp(lean, -2.5, 2.5) * 0.95 + vec2(0.05 * cos(ridge) * crisp, 0.0);
    \\            float back = smoothstep(0.35, -0.35, deep.y - 1.15 - 0.9 * paneBlur(vec2(deep.x * 1.9 + 11.0, 4.0)));
    \\            float crown = 0.98 + 0.75 * paneBlur(vec2(near.x * 2.6, 2.0));
    \\            float leaf = smoothstep(0.24, -0.20, near.y - crown + 0.45 * (paneBlur(near * 8.0) - 0.5)) * smoothstep(0.76, 0.86, near.y);
    \\            float under = smoothstep(0.14, -0.14, near.y - 0.36 - 0.3 * paneBlur(vec2(near.x * 3.1 + 5.0, 9.0)));
    \\            float dab = 0.6 * paneBlur(near * 11.0 + 3.0) + 0.4 * paneBlur(near * 4.0 + 9.0);
    \\            scene = mix(vec3(0.215, 0.24, 0.175), vec3(0.10, 0.13, 0.055), 0.8 * back);
    \\            scene = mix(scene, vec3(0.24, 0.17, 0.10), smoothstep(0.055, 0.02, abs(near.y - 0.80)));
    \\            scene = mix(scene, mix(vec3(0.052, 0.078, 0.028), vec3(0.215, 0.245, 0.042), smoothstep(0.32, 0.85, dab)), 0.80 * max(leaf, 0.75 * under));
    \\        }
    \\        float edge = 1.0 - nv;
    \\        scene = mix(scene, vec3(0.52, 0.55, 0.55), (roof ? 0.10 : 0.08) + (roof ? 0.62 : 0.34) * glint + 0.35 * edge * edge * edge);
    \\        lin = scene * light * (1.0 + 0.13 * rib) * mix(0.6, 1.0, min(ao, 1.0)) + sunSpec * 0.35;
    \\    } else if (propData.y < -8.5) {
    \\        float view = texture(matLib, vec3(uv * uvScale, 50.0)).r;
    \\        vec3 ray = reflect(-v, n);
    \\        ray = normalize(vec3(ray.x, 0.16 + 0.6 * abs(ray.y), ray.z));
    \\        vec3 sky = toLinear(textureLod(envMap, vec2((atan(ray.z, ray.x) - envYaw) * 0.159155 + 0.5, acos(ray.y) * 0.572916), 2.0).rgb) * pbrLook.w;
    \\        sky *= skyResponse.rgb * skyResponse.rgb;
    \\        if (reflectedAir.w > 0.5) {
    \\            vec3 air = irradiance(vec3(ray.x * 0.8, 0.35, ray.z * 0.8));
    \\            sky = toLinear(mix(fogColor, reflectedAir.rgb, smoothstep(0.0, 0.6, ray.y)));
    \\            sky = mix(sky, air * (dot(sky, vec3(0.2126, 0.7152, 0.0722)) / max(dot(air, vec3(0.2126, 0.7152, 0.0722)), 1e-4)), 0.5);
    \\        }
    \\        float dim = 1.0 - smoothstep(0.12, 0.26, dot(reflectedAir.rgb, vec3(0.3333)));
    \\        sky *= reflectedAir.w > 0.5 ? mix(1.7, 0.75, dim) : max(lightLook.z, 0.0);
    \\        float bright = dot(sky, vec3(0.2126, 0.7152, 0.0722));
    \\        float puff = smoothstep(0.42, 0.74, view);
    \\        float trees = 1.0 - smoothstep(0.17, 0.25, view);
    \\        vec3 scene = mix(sky * (reflectedAir.w > 0.5 ? vec3(0.80, 0.94, 1.08) : vec3(0.66, 0.60, 0.88)), mix(sky, vec3(bright), reflectedAir.w > 0.5 ? 0.0 : 0.6) * 1.6, 0.6 * puff);
    \\        scene = mix(scene, mix(sky, vec3(bright), 0.7) * vec3(0.17, 0.22, 0.13), 0.85 * trees);
    \\#if !defined(NO_RAIN) && !defined(GL_ES)
    \\        scene = mix(scene, dot(scene, vec3(0.2126, 0.7152, 0.0722)) * vec3(0.34, 0.42, 0.50), RAIN_AMOUNT);
    \\#endif
    \\        lin = mix(lin * vec3(0.57, 0.61, 0.62), scene * mix(0.55, 1.0, min(ao, 1.0)), 0.29 + 0.62 * pow(1.0 - nv, 3.0)) + sunSpec * 0.6;
    \\    }
    \\#endif
    \\#else
    \\    lin *= 1.0 - 0.22 * damp;
    \\#endif
    \\#endif
    \\    float toeSat = 0.85;
    \\    if (sway > 0.0) {
    \\        toeSat = 0.0;
    \\        vec3 leafHue = kd / max(max(kd.r, kd.g), max(kd.b, 1e-4));
    \\        float back = clamp(dot(-v, sunDir), 0.0, 1.0);
    \\#if !defined(GL_ES) && !defined(FLORA)
    \\        float liveLeaf = smoothstep(0.0, 0.045, base.g - max(base.r, base.b)) * step(0.75, sway) * step(sway, 1.05);
    \\        float acrossLeaf = 0.12 * max(-ndl0, 0.0) + 0.18 * back * back * back * back;
    \\        diffuse += liveLeaf * kd * (0.48 * amb + vec3(1.00, 1.08, 0.72) * sunL * acrossLeaf * mix(vis, skyOpen, 0.23));
    \\        sunSpec *= 1.0 - liveLeaf * (0.52 - 0.31 * damp);
    \\        envSpec = mix(envSpec, min(envSpec, diffuse * (0.19 + 0.34 * damp)), liveLeaf);
    \\#endif
    \\        lin = diffuse * (1.0 - 0.20*damp) + (min(sunSpec * (0.5 + 0.18*damp), diffuse * (0.40 + 0.60*damp)) + envSpec) * mix(vec3(1.0), leafHue, 0.85);
    \\        lin += kd * leafHue * sunL * vis * ((0.08 + 0.08 * step(1.125, lightLook.w)) * back * back * back * back + (0.05 + 0.06 * step(1.125, lightLook.w)) * clamp(-ndl0, 0.0, 1.0));
    \\    }
    \\#ifndef PACKED_VIEW
    \\    if (emissive.r + emissive.g + emissive.b > 0.0) {
    \\#ifdef VIEWMODEL_GUN
    \\        lin += 2.2 * (1.0 - exp(-5.0 * emissive * toLinear(texture(emissionMap, uv).rgb)));
    \\#else
    \\        lin += emissive * toLinear(texture(emissionMap, uv).rgb);
    \\#endif
    \\    }
    \\#endif
    \\#ifdef FXSW
    \\    if (pbrView > 0) {
    \\        vec3 dbg = pbrView == 1 ? alb : pbrView == 2 ? n * 0.5 + 0.5 : pbrView == 3 ? vec3(mtl) : pbrView == 4 ? vec3(rough) : pbrView == 5 ? vec3(ao) : pbrView == 6 ? diffuse : envSpec + sunSpec;
    \\        finalColor = vec4(pbrView == 2 || pbrView > 2 && pbrView < 6 ? dbg : toDisplay(dbg), 1.0);
    \\        return;
    \\    }
    \\#endif
    \\    if (gunMr > 1.5 && gunMr < 2.5) { finalColor = vec4(base, 1.0); return; }
    \\    vec3 col = finish(lin, toeSat) + interior;
    \\#if (defined(WEAK_CARD) || (defined(SURFACE_CLASS) && defined(MICRO_FN))) && !defined(GL_ES) && !defined(LIT_SOLID) && !defined(LIT_TERRAIN) && !defined(OPEN_ROAD) && !defined(HELD_SUN)
    \\    bool stained = propData.y < -8.5 && propData.y > -9.5;
    \\    bool dullPane = stained || (propData.y > -4.0 && propData.y != 0.0) || (tint.a >= 0.9706 && tint.a < 0.9745);
    \\    if (dullPane && abs(n.y) < 0.5 && reflectedAir.w > 0.5) {
    \\        float night = 1.0 - smoothstep(0.14, 0.26, dot(reflectedAir.rgb, vec3(0.3333)));
    \\        float cloudy = 1.0 - smoothstep(0.16, 0.30, (reflectedAir.b - reflectedAir.r) / max(reflectedAir.b, 0.01));
    \\        vec3 dusk = mix(vec3(0.38, 0.58, 1.0), vec3(0.52, 0.60, 0.70), smoothstep(0.06, 0.12, dot(reflectedAir.rgb, vec3(0.3333))));
    \\        col = mix(col, dot(col, vec3(0.3, 0.59, 0.11)) * mix(vec3(0.82, 0.88, 0.94), dusk, night), max(night, cloudy) * (stained ? 1.0 : smoothstep(0.01, 0.09, col.b - col.r)));
    \\    }
    \\#endif
    \\#if defined(SURFACE_CLASS) && !defined(NO_RAIN) && !defined(GL_ES) && !defined(HELD_SUN) && !defined(VERTEX_SKY) && defined(MICRO_FN)
    \\    if (RAIN_AMOUNT > 0.0 && glassAlpha <= 0.0 && sway <= 0.0 && propData.y > -4.0) {
    \\        vec3 flatUp = normalize(worldNormal);
    \\        float reach = RAIN_AMOUNT * smoothstep(0.34, 0.80, skyOpen) * smoothstep(0.25, 0.75, ao);
    \\        float level = smoothstep(0.55, 0.95, flatUp.y) * reach;
    \\        if (level > 0.0) {
    \\            highp vec2 at = worldPos.xz;
    \\            float lie = swell(at * 0.37).x * 0.62 + swell(at * 1.45 + 13.0).x * 0.38;
    \\            float pond = (1.0 - smoothstep(0.30, 0.50, (col.r - col.b) / max(col.r, 0.05))) * smoothstep(0.46, 0.55, lie + 0.10 * (1.0 - smoothstep(0.10, 0.45, dot(base, vec3(0.3, 0.59, 0.11)))) - 0.05) * smoothstep(0.985, 0.999, flatUp.y);
    \\            vec3 skin = normalize(mix(flatUp, n, 0.75 * (1.0 - pond) * (1.0 - smoothstep(8.0, 34.0, dist))));
    \\            if (pond > 0.0 && dist < 13.0) {
    \\                highp vec2 p = at * 4.096;
    \\                vec2 ring = drops(p, dropAway(p), dist, 1.0) * pond * 0.35;
    \\                skin = normalize(skin + vec3(ring.x, 0.0, ring.y));
    \\            }
    \\            float turned = 1.0 - max(dot(skin, v), 0.0);
    \\            float mirror = turned * turned;
    \\            mirror = mix(0.04 + 0.34 * mirror, 0.15 + 0.74 * mirror, pond) * level;
    \\            vec3 ray = reflect(-v, skin);
    \\            vec3 seen = wetSky(ray, turned, pond, lie);
    \\            puddle = level * (0.25 + 0.6 * pond);
    \\            vec3 soak = mix(vec3(dot(col, vec3(0.3, 0.59, 0.11))), col, 1.25);
    \\            col = mix(col, max(soak, vec3(0.0)) * (0.66 - 0.16 * pond), level) * (1.0 - mirror) + seen * mirror;
    \\        } else {
    \\            vec2 side = abs(flatUp.x) > abs(flatUp.z) ? worldPos.zy : worldPos.xy;
    \\            float run = swell(side * vec2(0.55, 0.30)).x * 0.5 + swell(side * vec2(3.9, 0.45) + 31.0).x * 0.3 + swell(side * vec2(11.0, 1.1) + 7.0).x * 0.2;
    \\            float pale = smoothstep(0.25, 0.75, dot(col, vec3(0.3, 0.59, 0.11)));
    \\            col *= mix(vec3(1.0), mix(vec3(0.90, 0.91, 0.92), vec3(0.70, 0.72, 0.75), smoothstep(0.34, 0.64, run)) * (1.0 - 0.12 * pale), reach);
    \\        }
    \\    }
    \\#endif
    \\#if defined(LIT_SOLID) && !defined(ROAD_LIGHT_BAKE) && !defined(FLAT_STRUCTURE) && !defined(COMBAT_NO_PAINT)
    \\    col = mix(col, vec3(dot(col, vec3(0.3, 0.59, 0.11))), roadGrey);
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE)
    \\    col += roadGlow;
    \\#endif
    \\#ifdef FOREST_GRANITE
    \\    col *= 1.0 + roadGrey * 0.44 * (1.0 - smoothstep(0.09, 0.32, col.g));
    \\#endif
    \\#endif
    \\#if (defined(LIT_SOLID) || (defined(OPEN_ROAD) && !defined(HAND_SKIN)) || defined(LIT_TERRAIN)) && !defined(TERRAIN_BAKE)
    \\#ifdef INDOOR_FLAG
    \\    if (indoor < 0.5)
    \\#endif
    \\#ifdef GL_ES
    \\    col = wetSurface(col, n, dist, max(matteAsphalt, wetRoad), smoothstep(0.3, 0.96, ao));
    \\#else
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE)
    \\    ao *= 1.0 - 0.9 * roadHood;
    \\#endif
    \\    col = wetSurface(col, n, dist, max(matteAsphalt, wetRoad) - 20.0 * step(abs(roughness - 0.923), 0.001), smoothstep(0.3, 0.96, ao));
    \\#endif
    \\#if defined(WET_SNOW) && !defined(TERRAIN_BAKE)
    \\    col = frozenPond(col, dist);
    \\#endif
    \\#endif
    \\#ifdef ROAD_LIGHT_BAKE
    \\    float rainExposure = RAIN_AMOUNT > 0.0 ? smoothstep(0.30, 0.96, ao) : 1.0;
    \\    finalColor = vec4(col / 0.69, rainExposure);
    \\    return;
    \\#elif defined(TERRAIN_BAKE)
    \\#ifdef FRONTIER_BAKE
    \\    // Frontier has no terrain classifier. Store exposure to rain in
    \\    // alpha using the same geometric normal as the live wet surface.
    \\    float exposureToRain = 0.0;
    \\    if (RAIN_AMOUNT > 0.0) exposureToRain = smoothstep(0.42, 0.94, skyVis(normalize(worldNormal)));
    \\#endif
    \\    if (lampGrid.z > 0.0) {
    \\        // The bake has no view-dependent puddle term. Keep the pool under
    \\        // the live wet film and preserve the dry ground's bounce response.
    \\        vec3 bounce = localLight(col) - col;
    \\        col += bounce * (RAIN_AMOUNT > 0.0 ? 1.0 : (0.93 + 0.39 * vis) * (0.88 + 0.12 * ao));
    \\    }
    \\#ifdef FRONTIER_BAKE
    \\    finalColor = vec4(col, exposureToRain);
    \\#else
    \\    if (terrainEven.w > 0.2 && terrainEven.w < 0.5) {
    \\        float warm = smoothstep(1.02, 1.35, col.r / max(col.b, 0.01));
    \\        float white = smoothstep(0.34, 0.58, min(base.r, base.b));
    \\        col = mix(col, dot(col, vec3(0.3, 0.5, 0.2)) * vec3(1.10, 0.965, 0.95), 0.8 * warm * white);
    \\        col.g = mix(col.g, min(col.g, (col.r + col.b) * 0.5 + 0.02), warm);
    \\        float lum = dot(col, vec3(0.3, 0.5, 0.2));
    \\        float cold = smoothstep(1.25, 2.1, col.b / max(col.r, 0.01)) * smoothstep(0.08, 0.2, lum);
    \\        col = mix(col, lum * vec3(0.80, 1.0, 1.30), 0.7 * cold * white);
    \\    }
    \\    finalColor = vec4(col * bakeRelief, (bakeLayer * 16.0 + floor(bakeDetail * 15.0 + 0.5)) / 255.0);
    \\#endif
    \\    return;
    \\#endif
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE)
    \\    col += (0.04 + base) * vec3(0.23, 0.25, 0.35) * (1.0 - smoothstep(0.02, 0.28, dot(col, vec3(0.3, 0.59, 0.11))));
    \\#endif
    \\#ifdef FXSW
    \\    if ((fxBits & 4) == 0) col = airFog(col, dist);
    \\#else
    \\    col = airFog(col, dist);
    \\#endif
    \\    finalColor = vec4(col, glassAlpha > 0.0 ? glassAlpha : 1.0);
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    finalColor.a += roadFilm;
    \\#endif
    \\}
;

const lit_fs_tail = lit_fs_grounded ++ lit_fs_light;

const albedo_bias = -0.75;
const person_decl = "\nuniform highp float personHide;\n";
const person_cut =
    \\    if (personHide > 0.0) {
    \\        highp float threshold = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    \\        float cover = max(personHide, 1.0 - smoothstep(0.16, 0.5, dist));
    \\        if (threshold < cover) discard;
    \\    }
    \\
;

const actor_define = "#version 330\n#define ACTOR\n#define VERTEX_SKY\n#define NO_WINDOW_LIGHT";
const actor_vs = actor_define ++ lit_vs["#version 330".len..];
const actor_fs = actor_define ++ lit_fs_head["#version 330".len..] ++ actor_fs_decl ++ person_decl ++ lit_fs_fog ++ wound_glsl ++ actor_fs_surface ++ lit_fs_tint ++ person_cut ++ actor_fs_light;
const actor_relief_fs = "#version 330\n#define ACTOR_RELIEF" ++ actor_fs["#version 330".len..];
const actor_grain_fs = "#version 330\n#define ACTOR_GRAIN" ++ actor_relief_fs["#version 330".len..];
const wound_glsl = "\n#ifdef WOUND\n" ++ @embedFile("sworddata/wound.fs") ++ "\n#endif\n";
const wound_define = "#version 330\n#define WOUND";
const wounded_fs = wound_define ++ actor_fs["#version 330".len..];
const wounded_relief_fs = wound_define ++ actor_relief_fs["#version 330".len..];
const wounded_grain_fs = wound_define ++ actor_grain_fs["#version 330".len..];
pub const Wounds = [12][4]f32;
const actor_grain_span: f32 = 760;
const actor_fs_decl =
    \\uniform vec3 actorKey;
    \\uniform vec3 actorRim;
    \\uniform vec4 actorLook;
    \\uniform vec4 actorSide;
    \\uniform vec4 actorForm;
    \\
;
const actor_fs_surface =
    \\void main() {
    \\    vec3 n = normalize(worldNormal);
    \\    if (!gl_FrontFacing) n = -n;
    \\    highp vec3 dp1 = dFdx(worldPos);
    \\    highp vec3 dp2 = dFdy(worldPos);
    \\    highp vec3 face = cross(dp1, dp2);
    \\    n -= face * (2.0 * min(dot(n, face), 0.0) / max(dot(face, face), 1e-24));
    \\    float dist = length(viewPos - worldPos);
    \\    vec3 base = colDiffuse.rgb * texture(texture0, uv, actorLook.z).rgb;
    \\    float vivid = max(base.r, max(base.g, base.b));
    \\    vivid = (vivid - min(base.r, min(base.g, base.b))) / (vivid + 0.02);
    \\    float cloth = clamp(4.5 * tint.a - 2.72, 0.22, 1.0);
    \\    base = mix(base, vec3(dot(base, vec3(0.34, 0.5, 0.16)) + 0.02), actorLook.w * min(vivid * 1.65, 1.0) * cloth);
    \\    float rough = tint.a;
    \\    float fold = 1.0;
    \\#ifdef ACTOR_RELIEF
    \\    vec3 relief = texture(normalMap, uv).rgb;
    \\    vec2 tilt = (relief.xy * 2.0 - 1.0) * actorLook.y;
    \\    highp vec2 du1 = dFdx(uv);
    \\    highp vec2 du2 = dFdy(uv);
    \\    fold = 1.0 - 0.75 * min(dot(tilt, tilt), 0.6);
    \\    highp vec3 p2 = cross(dp2, n);
    \\    highp vec3 p1 = cross(n, dp1);
    \\    highp vec3 tt = p2 * du1.x + p1 * du2.x;
    \\    highp vec3 bb = p2 * du1.y + p1 * du2.y;
    \\    highp float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-20));
    \\#ifdef ACTOR_GRAIN
    \\    float ink = dot(base, vec3(0.34, 0.5, 0.16));
    \\    highp float cell = dot(dp1, p2);
    \\    vec2 nap = vec2(dFdx(ink), dFdy(ink)) / (ink + 0.12);
    \\    nap *= 0.0016 * smoothstep(0.4, 0.86, relief.b) / (1.0 + 60.0 * dot(nap, nap));
    \\    vec3 grain = (p2 * nap.x + p1 * nap.y) * (sign(cell) / max(abs(cell), 0.3 * sqrt(dot(dp1, dp1) * dot(dp2, dp2)) + 1e-12));
    \\    n = normalize(tt * (im * tilt.x) + bb * (im * tilt.y) + n * sqrt(max(1.0 - dot(tilt, tilt), 0.04)) - grain);
    \\#else
    \\    n = normalize(tt * (im * tilt.x) + bb * (im * tilt.y) + n * sqrt(max(1.0 - dot(tilt, tilt), 0.04)));
    \\#endif
    \\    rough = mix(rough, relief.b, actorLook.y);
    \\#endif
    \\
;
const actor_fs_light =
    \\#ifdef WOUND
    \\    vec3 ember = vec3(0.0);
    \\    float gone = 0.0;
    \\    for (int k = 0; k < 4; k++) woundOn(k, base, rough, n, ember, gone);
    \\#endif
    \\    float ndl0 = dot(n, sunDir);
    \\    float ndl = max(ndl0, 0.0);
    \\    float vis = sunShadow(n, ndl, dist);
    \\    // sunShadow skips backfaces. Fade only the indirect lift near the
    \\    // terminator so tiny normal changes cannot toggle fill and sheen.
    \\    float shadeLift = (1.0 - vis) * smoothstep(0.0, 0.12, ndl);
    \\    float open = skyVis(n);
    \\    vec3 alb = toLinear(base);
    \\    vec3 contact = (tint.rgb * tint.rgb * 0.86 + 0.14) * fold * mix(0.55 + 0.45 * tint.g, 1.0, actorLook.y);
    \\    float pale = max(alb.r, max(alb.g, alb.b));
    \\    float damp = RAIN_AMOUNT * (0.13 + 0.87 * max(0.0, n.y)) * min(open, 1.0);
    \\    float dryRough = clamp(rough * 1.45 - 0.35, 0.17, 0.95);
    \\    rough = dryRough * (1.0 - 0.23 * damp);
    \\    vec3 v = (viewPos - worldPos) / max(dist, 0.001);
    \\    float nv = max(abs(dot(n, v)), 0.001);
    \\    float a = rough * rough;
    \\#ifdef ACTOR_RELIEF
    \\    a = sqrt(min(a * a + min(0.5 * (dot(dFdx(n), dFdx(n)) + dot(dFdy(n), dFdy(n))), 0.18), 1.0));
    \\#endif
    \\    float matte = smoothstep(0.42, 0.86, dryRough);
    \\    float polish = 1.0 - smoothstep(0.22, 0.5, dryRough);
    \\    float glass = 1.0 - smoothstep(0.19, 0.3, dryRough);
    \\    vec3 f0 = vec3(mix(0.045, 0.014, matte) + 0.04 * glass) + alb * ((1.0 - pale) * 0.6 * polish);
    \\    float soft = 1.0 - 0.7 * matte;
    \\    vec3 sunSpec = vec3(0.0);
    \\    if (ndl > 0.0 && vis > 0.0) {
    \\        vec3 h = normalize(sunDir + v);
    \\        float fh = 1.0 - max(dot(v, h), 0.0);
    \\        float fh2 = fh * fh;
    \\        vec3 fs = f0 + (1.0 - f0) * (fh2 * fh2 * fh * soft);
    \\        float smith = 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\        sunSpec = fs * (min(ggxD(n, h, max(dot(n, h), 0.0), a) * smith, 64.0) * 3.14159 * ndl * vis);
    \\    }
    \\    vec2 ab = splitSum(rough, nv);
    \\    vec3 fss = f0 * ab.x + ab.y * soft;
    \\    vec3 r = reflect(-v, n);
    \\    vec3 around = mix(irrDown, irradiance(r), smoothstep(-0.04 - 0.3 * a, 0.04 + 0.3 * a, r.y)) * (1.0 - 0.5 * polish + glass * 1.1 * smoothstep(-0.02, 0.22, r.y));
    \\    float key = clamp((ndl0 + actorLook.x) / (1.0 + actorLook.x), 0.0, 1.0) * vis;
    \\    float side = smoothstep(-0.75, 0.85, dot(n, actorSide.xyz));
    \\#ifdef GL_ES
    \\    const float hidden = 0.0;
    \\    float brink = side;
    \\#else
    \\#ifndef MOBILE_ENV
    \\    if (probeOn != 0.0 && polish > 0.0) around = mix(around, sceneGloss(r, a), 0.86 * polish);
    \\#endif
    \\    float hidden = actorSide.w * (1.0 - smoothstep(0.0, 0.40, key)) * (1.0 - smoothstep(0.055, 0.22, pale));
    \\    float brink = max(side, hidden * smoothstep(-0.35, 0.8, n.y));
    \\    float lightAngle = clamp(dot(r, actorSide.xyz), 0.0, 1.0);
    \\    float width = 0.045 + 0.55 * a;
    \\    float lobe = width / (width + 1.0 - lightAngle);
    \\    around += irrSH[0] * (actorSide.w * lobe * lobe * (1.0 - 0.8 * matte) * (0.78 / width));
    \\#endif
    \\    float fill = mix(actorForm.x + 0.62 * hidden, actorForm.y + 0.3 * shadeLift + 1.1 * hidden, side);
    \\    vec3 indirect = irradiance(n) * fill;
    \\#ifndef GL_ES
    \\    indirect += irrSH[0] * (hidden * (1.3 + 0.98 * n.y));
    \\    around += irrSH[0] * (hidden * (1.5 + 1.25 * r.y));
    \\#endif
    \\    vec3 diffuse = alb * (1.0 - fss) * (1.0 - 0.4 * glass) * (indirect * (open * (1.0 + 0.02 * mix(1.0, matte, damp) / (alb.g + 0.02))) * contact + actorKey * (key * mix(contact.g, 1.0, 0.12) * (1.0 - 0.45 * matte * smoothstep(0.1, 0.5, pale))));
    \\    float edge = 1.0 - nv;
    \\    vec3 sheen = actorRim * mix(vec3(1.0), alb / (pale + 0.03), 0.65) * (0.35 + 0.65 * matte) * (edge * edge * edge * open * mix(actorForm.z, 1.0, brink) * (1.0 + 0.5 * shadeLift + 1.6 * hidden) * (1.0 - 0.5 * damp));
    \\    vec3 reflected = (around * fss * open + actorKey * sunSpec * (actorForm.w * (1.0 - 0.18 * damp))) * contact.g;
    \\    vec3 lin = diffuse * (1.0 - damp * (0.16 + 0.22 * matte)) + reflected + sheen;
    \\#ifdef FXSW
    \\    if (pbrView > 0) {
    \\        vec3 dbg = pbrView == 1 ? alb : pbrView == 2 ? n * 0.5 + 0.5 : pbrView == 3 ? f0 : pbrView == 4 ? vec3(rough) : pbrView == 5 ? contact : pbrView == 6 ? diffuse : reflected;
    \\        finalColor = vec4(pbrView == 2 || pbrView == 4 || pbrView == 5 ? dbg : toDisplay(dbg), 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#ifdef WOUND
    \\    lin = lin * (1.0 - gone) + ember;
    \\#endif
    \\    finalColor = vec4(airFog(finish(lin, 0.85), dist), 1.0);
    \\}
;

const vm_head = "#version 330\n#define VIEWMODEL_GUN" ++ static_grade_define ++ lit_fs_head["#version 330".len..];
const vm_open = vm_head ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_post ++ lit_fs_light;
const vm_packed = "#version 330\n#define PACKED_VIEW" ++ vm_open["#version 330".len..];
const vm_cutout = vm_head ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_cut ++ "\n" ++ lit_fs_post ++ lit_fs_light;

const lit_fs_body = person_decl ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_cut ++ "\n" ++ lit_fs_post ++ lit_fs_tint ++ person_cut ++ lit_fs_light;

// Only instanced scenery receives wind. Specialize the model source
// here so unrelated shaders keep their existing driver cache keys.
const model_head = if (assets.mobile)
    "#version 330\n#define FIRING_LIGHT" ++ static_grade_define ++ replaceAll(lit_fs_head["#version 330".len..], "uniform highp float sway;", "const float sway = 0.0;")
else
    "#version 330\n#define FIRING_LIGHT\n#define HELD_LOOK" ++ replaceAll(lit_fs_head["#version 330".len..], "uniform highp float sway;", "const float sway = 0.0;");
const lit_fs = model_head ++ lit_fs_body;
const lit_fs_road =
    \\    if (detail > 6.5 && (tint.a < 0.994 || tint.a > 0.998)) {
    \\        float road = clamp((1.0 - tint.a) * 1.6, 0.0, 1.0);
    \\        vec3 avg = texture(texture0, uv, 3.5).rgb;
    \\        vec3 mid = texture(texture0, uv, 1.2).rgb;
    \\        float lum = dot(mid, vec3(0.3, 0.59, 0.11));
    \\        float alum = dot(avg, vec3(0.3, 0.59, 0.11));
    \\        float amx = max(max(avg.r, avg.g), avg.b);
    \\        float asat = (amx - min(min(avg.r, avg.g), avg.b)) / max(amx, 0.001);
    \\        float near = 1.0 - smoothstep(25.0, 160.0, dist);
    \\        vec3 an = abs(n);
    \\        highp vec2 wuv = an.y > 0.6 ? worldPos.xz : (an.x > an.z ? worldPos.zy : worldPos.xy);
    \\        vec4 d1 = texture(mtex3, wuv * 0.31);
    \\        float dev = lum - alum;
    \\        float mmx = max(max(mid.r, mid.g), mid.b);
    \\        float msat = (mmx - min(min(mid.r, mid.g), mid.b)) / max(mmx, 0.001);
    \\        float paint = max(smoothstep(0.07, 0.13, dev) * smoothstep(0.42, 0.55, lum) * smoothstep(0.55, 0.9, road), smoothstep(0.78, 0.87, lum));
    \\        float keep = max(paint * (1.0 - smoothstep(0.3, 0.5, msat)), smoothstep(0.14, 0.24, msat));
    \\        float rub = (1.0 - smoothstep(-0.09, -0.02, dev));
    \\        vec3 tone = vec3(0.27, 0.268, 0.275) * mix(0.72, 1.22, clamp(alum * 1.6, 0.0, 1.0));
    \\        vec3 asph = tone * (1.0 + (d1.r - 0.5) * mix(0.22, 0.72, near)) * (1.0 - rub * 0.21);
    \\        vec3 lines = mix(vec3(0.84, 0.84, 0.82), mid * vec3(1.05, 1.05, 1.1), step(0.24, msat));
    \\        vec3 roadc = mix(asph, lines * (1.0 + (d1.r - 0.5) * 0.25), keep * 0.95);
    \\        float grassW = smoothstep(0.0, 0.035, avg.g - max(avg.r * 0.97, avg.b * 1.1));
    \\        float steep = 1.0 - smoothstep(0.5, 0.78, an.y);
    \\        float rockW = max(steep, (1.0 - smoothstep(0.07, 0.16, asat)) * (1.0 - grassW)) * (1.0 - grassW * (1.0 - steep));
    \\        float dirtW = max(1.0 - grassW - rockW, 0.0);
    \\        vec3 sharp = mix(avg, base, 0.90);
    \\        float dm = (d1.g - 0.5) * 1.1 * grassW + (d1.b - 0.5) * 0.9 * dirtW + (d1.a - 0.5) * 1.1 * rockW;
    \\        vec3 land = sharp * (1.0 + dm * mix(0.4, 1.0, near));
    \\        land = mix(land, land * vec3(1.03, 1.06, 0.9), grassW * smoothstep(0.5, 0.7, d1.g) * 0.6);
    \\        base = mix(land, roadc, road);
    \\        wetRoad = road * (1.0 - keep);
    \\        roadSheen = roadGloss * wetRoad;
    \\        base *= 1.0 - 0.12 * roadSheen;
    \\        bakedOcc = min(texture(groundMap, (worldPos.xz + n.xz * 0.5 + aoXf.x) * aoXf.y).a * aoXf.z + aoXf.w, 1.0);
    \\    }
    \\
;

const lit_fs_open = "#version 330\n#define OPEN_ROAD" ++ model_head["#version 330".len..] ++ "uniform highp vec4 aoXf;\n" ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_post ++ lit_fs_road ++ lit_fs_tint ++ lit_fs_light;
// Renderer.draw uses the default white albedo and supplies no mesh normal map.
const lit_fs_solid_start =
    \\#ifdef TIER_FADE
    \\uniform highp vec4 tierFade;
    \\#ifdef TIER_HIDE
    \\uniform highp vec2 tierHide;
    \\#endif
    \\bool faded() {
    \\    highp vec2 off = worldPos.xz - viewPos.xz;
    \\    highp float away = sqrt(dot(off, off) + tierFade.w);
    \\    float kept = 1.0 - smoothstep(tierFade.x, tierFade.y, away);
    \\    highp uvec2 p = uvec2(gl_FragCoord.xy);
    \\    highp uint h = (p.x >> 1u) * 1597334677u + (p.y >> 1u) * 3812015801u;
    \\    h = (h ^ (h >> 16u)) * 2246822519u;
    \\    highp uint cell = ((p.x ^ p.y) & 1u) * 2u + (p.y & 1u);
    \\    highp float n = float(((h >> 24u) ^ (cell << 6u))) * (1.0 / 256.0);
    \\#ifdef TIER_HIDE
    \\    if (n < 1.0 - smoothstep(tierHide.x, tierHide.y, away)) return true;
    \\#endif
    \\    return tierFade.z > 0.0 ? n < kept : n >= kept;
    \\}
    \\#endif
    \\void main() {
    \\#ifdef TIER_FADE
    \\    if (faded()) discard;
    \\#endif
    \\#ifdef FXSW
    \\    vec4 texel = (fxBits & 8) != 0 ? vec4(0.6) : vec4(1.0);
    \\#else
    \\    const vec4 texel = vec4(1.0);
    \\#endif
;

const lit_fs_opaque = "#version 330\n#define LIT_SOLID" ++ static_grade_define ++ lit_fs_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_ground ++ lit_fs_sea ++ lit_fs_solid_start ++ "\n" ++ lit_fs_surface ++ lit_fs_deco ++ lit_fs_tail;
const lit_fs_race_surface = "#version 330\n#define RACE_SURFACE\n#define HARD_STATIC\n" ++ lit_fs_opaque["#version 330\n".len..];
const lit_fs_road_bake = "#version 330\n#define RACE_SURFACE\n#define LIT_SOLID\n#define HARD_STATIC\n#define TERRAIN_BAKE\n#define ROAD_LIGHT_BAKE" ++ lit_fs_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_solid_start ++ "\n" ++ lit_fs_surface ++
    \\    base = vec3(0.23);
    \\    matteAsphalt = 1.0;
    \\    asphaltReflectionCap = mix(0.69, 0.61, terrainEven.w);
    \\
++ lit_fs_light;
const lit_fs_road_baked = "#version 330\n#define RACE_SURFACE\n#define LIT_SOLID\n#define ROAD_LIGHTMAP" ++ lit_fs_head["#version 330".len..] ++ lit_fs_fog ++
    \\uniform vec3 roadSky;
    \\uniform sampler2D groundLit;
    \\
++ lit_fs_solid_start ++ "\n" ++ lit_fs_surface ++ lit_fs_deco ++
    \\    highp vec2 bakedUv = (worldPos.xz + groundXf.x) * groundXf.y;
    \\    vec4 illumination = texture(groundLit, vec2(bakedUv.x, 1.0 - bakedUv.y));
    \\    vec3 light = illumination.rgb * 3.0;
    \\#ifdef NEON_ROAD
    \\    light = sqrt(light * light + vec3(0.33, 0.37, 0.50) * vec3(0.33, 0.37, 0.50));
    \\#endif
    \\    light = mix(light, vec3(dot(light, vec3(0.3, 0.59, 0.11))), roadGrey);
    \\    // A moving caster blocks direct sun. Keep the sky contribution and
    \\    // avoid darkening a patch already in static shade a second time.
    \\    vec3 shade = min(light, mix(roadSky, vec3(dot(roadSky, vec3(0.3, 0.59, 0.11))), roadGrey));
    \\    float vary = dynVary(dist);
    \\    vec3 col = base * mix(shade, light, vary) + lampFace * vec3(0.94, 0.88, 0.80);
    \\#ifdef NEON_ROAD
    \\    col += roadGlow;
    \\#ifndef GL_ES
    \\    illumination.a *= 1.0 - roadHood;
    \\#endif
    \\#endif
    \\#ifdef FOREST_GRANITE
    \\    col *= 1.0 + roadGrey * 0.44 * (1.0 - smoothstep(0.09, 0.32, col.g));
    \\#endif
    \\#ifdef ROAD_GLINT
    \\    vec3 toward = sunDir + (viewPos - worldPos) / max(dist, 0.001);
    \\    float span = inversesqrt(max(dot(toward, toward), 0.0001));
    \\    float nh = dot(n, toward) * span;
    \\    float lobe = 0.8 / (1.8 - nh * nh);
    \\    float edge = 1.0 - dot(sunDir, toward) * span;
    \\    edge *= edge;
    \\    col += (light - shade) * (min(base.r, 0.33 - 0.32 * base.r) * vary * min(lobe * lobe * (0.6 + 20.0 * edge * edge), 3.4));
    \\#endif
    \\#ifndef NO_RAIN
    \\    // The bake supplies shelter. Keep the moving puddle glints, wet paint,
    \\    // raindrop impacts and lamp reflections in the camera pass.
    \\    col = wetSurface(col, n, dist, 1.0, illumination.a);
    \\#endif
    \\    finalColor = vec4(airFog(col, dist), 1.0);
    \\#if defined(NEON_ROAD) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    finalColor.a += roadFilm;
    \\#endif
    \\}
;
const lit_fs_terrain = lit_fs_head ++ lit_fs_fog ++ lit_fs_ground ++ lit_fs_sea ++ lit_fs_solid_start ++ "\n" ++ lit_fs_surface ++ "\n" ++ lit_fs_tail;

const lit_fs_terrain_plain = "#version 330\n#define GROUND_RECEIVER" ++ lit_fs_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_sea ++ "\n" ++
    \\#ifdef BIG_GROUND
    \\#define PAVE_SCALE 2.1
    \\#endif
    \\#define FRAY 0.60
    \\uniform sampler2D groundLit;
    \\#ifndef RAIN_FILM
    \\uniform sampler2D groundCode;
    \\#endif
    \\uniform vec4 codePick;
    \\uniform vec4 terrainInvMean[5];
    \\#if defined(SOD) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\vec3 turfFloor(vec3 col, vec3 baked, vec3 n, highp vec2 p, float l, float dist) {
    \\    float green = smoothstep(0.0, 0.045, baked.g - max(baked.r * 0.98, baked.b)) * smoothstep(0.62, 0.8, n.y);
    \\    float lawn = step(abs(l - terrainPick.x), 0.5) * smoothstep(0.62, 0.8, n.y);
    \\    float sod = SOD_WHOLE > 0.5 ? max(green, lawn) : green;
    \\    if (SOD_WHOLE < 0.5 && lawn > 0.01 && green < 0.99) {
    \\        vec3 dirt = texture(terrainLib, vec3(p * terrainLook.y, terrainPick.y)).rgb * terrainInvMean[int(terrainPick.y * 0.5)].rgb;
    \\        col = mix(col, baked * mix(vec3(1.0), dirt, 0.85), lawn * (1.0 - green));
    \\    }
    \\    if (sod < 0.01) return col;
    \\    float close = 1.0 - smoothstep(5.0, 26.0, dist);
    \\    float feet = 1.0 - smoothstep(2.0, 9.0, dist);
    \\    vec3 mean = terrainInvMean[int(terrainPick.x * 0.5)].rgb;
    \\    highp vec2 q = vec2(dot(p, vec2(0.83, 0.56)), dot(p, vec2(-0.56, 0.83)));
    \\    vec3 a = texture(terrainLib, vec3(q * 1.45, terrainPick.x)).rgb * mean;
    \\    vec3 b = texture(terrainLib, vec3(q.yx * 0.93 + 0.4, terrainPick.x)).rgb * mean;
    \\    float cover = swell(p * 0.9).x;
    \\    float fine = dot(mix(a, b, smoothstep(0.35, 0.65, cover)), vec3(0.3, 0.59, 0.11)) - 1.0;
    \\    float px = dist * 0.0011;
    \\    vec3 tuft = micro(p, px, vec3(1.35, 3.9, 11.0), vec3(0.13, 0.15, 0.11));
    \\    vec3 straw = feet > 0.0 ? fibres(q + 31.0, px, vec2(52.0, 12.0)) * feet : vec3(0.0);
    \\    vec2 rake = vec2(dot(sunDir.xz, vec2(0.83, 0.56)), dot(sunDir.xz, vec2(-0.56, 0.83)));
    \\    float crest = clamp(-dot(tuft.yz, sunDir.xz) * 0.46 - dot(straw.yz, rake) * 0.15, -0.23, 0.23);
    \\    float grain = clamp(fine * mix(0.55, 0.39, feet) + tuft.x * 0.83 + straw.x * 0.17 + crest * close, -0.52, 0.57);
    \\    float keepSurface = lawn * mix(0.62, 0.40, close);
    \\    vec3 turf = mix(baked, col, keepSurface) * (1.0 + grain * vec3(1.06, 1.0, 0.78));
    \\    if (close > 0.0) {
    \\        float dry = 0.52 * cover + 0.48 * swell(p * 3.7 + 3.0).x + 0.32 * tuft.x + 0.13 * straw.x;
    \\        float worn = smoothstep(0.54, 0.82, dry);
    \\        float value = dot(turf, vec3(0.3, 0.59, 0.11));
    \\        turf = mix(turf, value * mix(vec3(0.80, 0.99, 0.65), vec3(1.23, 0.99, 0.63), worn), (0.22 + 0.44 * worn) * close);
    \\    }
    \\    turf *= mix(vec3(1.0), SOD * mix(1.0, 0.68, close * close), SOD_WHOLE > 0.5 ? sod : green);
    \\    return mix(col, turf, sod);
    \\}
    \\#endif
    \\#if defined(BIG_GROUND) && !defined(GL_ES)
    \\vec4 evenDetail(highp vec2 uv, float cells) {
    \\    highp vec2 at = uv * cells;
    \\    highp vec2 low = floor(at);
    \\    vec2 f = smoothstep(0.0, 1.0, vec2(at - low));
    \\    vec4 a = textureLod(groundDetail, (low + 0.5) / cells, 0.0);
    \\    vec4 b = textureLod(groundDetail, (low + vec2(1.5, 0.5)) / cells, 0.0);
    \\    vec4 c = textureLod(groundDetail, (low + vec2(0.5, 1.5)) / cells, 0.0);
    \\    vec4 d = textureLod(groundDetail, (low + 1.5) / cells, 0.0);
    \\    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y) - 0.5;
    \\}
    \\#endif
    \\#if !defined(GL_ES) && !defined(GROUND_PAGE) && !defined(TERRAIN_BAKE) && !defined(FAR_GROUND)
    \\#define CLOSE_GRAIN
    \\#ifndef DRESSED
    \\uniform sampler2DArray surfaces;
    \\#endif
    \\vec3 closeGrain(vec3 col, vec3 up, float dist) {
    \\    if (dist > 4.5) return col;
    \\    highp vec3 at = vec3(mat2(1.02, 0.67, -0.67, 1.02) * worldPos.xz, 11.0);
    \\    vec4 g = (texture(surfaces, at) - texture(surfaces, at, 3.0)) * 4.0;
    \\    float on = (1.0 - smoothstep(2.0, 4.5, dist)) * smoothstep(0.35, 0.7, up.y);
    \\    return col * exp(clamp(g.z * 1.3 - dot(g.xy, sunDir.xz) * 0.8, -0.5, 0.45) * on);
    \\}
    \\#endif
    \\#if defined(BIG_GROUND) && !defined(GL_ES) && !defined(FAR_GROUND)
    \\vec4 chips(highp vec2 p) {
    \\    highp vec2 c = mod(p, 1024.0);
    \\    highp vec4 h = fract(vec4(c.xyx, c.y) * vec4(0.1031, 0.1030, 0.0973, 0.1099));
    \\    h += dot(h, h.wzxy + 33.33);
    \\    return fract((h.xxyz + h.yzzw) * h.zywx);
    \\}
    \\float crumbs(highp vec2 p) {
    \\    highp vec2 low = floor(p);
    \\    vec2 f = smoothstep(0.0, 1.0, vec2(p - low));
    \\    return mix(mix(chips(low).x, chips(low + vec2(1.0, 0.0)).x, f.x), mix(chips(low + vec2(0.0, 1.0)).x, chips(low + 1.0).x, f.x), f.y);
    \\}
    \\#if !defined(WEAK_CARD) && !defined(SNOWFIELD)
    \\#define UNTILED
    \\vec4 untile(highp vec2 uv, float slice, float pick, highp vec2 dx, highp vec2 dy) {
    \\    float low = floor(pick);
    \\#ifdef SPARE
    \\    float turn = pick - low;
    \\    vec4 a = turn < 0.9 ? textureGrad(terrainLib, vec3(uv + sin(vec2(3.0, 7.0) * low), slice), dx, dy) : vec4(0.0);
    \\    vec4 b = turn > 0.1 ? textureGrad(terrainLib, vec3(uv + sin(vec2(3.0, 7.0) * (low + 1.0)), slice), dx, dy) : vec4(0.0);
    \\
    \\    if (turn <= 0.1) return a;
    \\    if (turn >= 0.9) return b;
    \\
    \\    return mix(a, b, smoothstep(0.2, 0.8, turn - 0.1 * clamp(dot(a.rgb - b.rgb, vec3(1.0)), -1.0, 1.0)));
    \\#else
    \\    vec4 a = textureGrad(terrainLib, vec3(uv + sin(vec2(3.0, 7.0) * low), slice), dx, dy);
    \\    vec4 b = textureGrad(terrainLib, vec3(uv + sin(vec2(3.0, 7.0) * (low + 1.0)), slice), dx, dy);
    \\    return mix(a, b, smoothstep(0.2, 0.8, pick - low - 0.1 * dot(a.rgb - b.rgb, vec3(1.0))));
    \\#endif
    \\}
    \\#endif
    \\vec3 gravelOn(vec3 under, vec3 other, highp vec2 at, float scale, float amount, float blur) {
    \\    highp vec2 q = at * scale;
    \\    highp vec2 c = floor(q);
    \\    vec4 h = chips(c);
    \\    if (h.w > amount) return under;
    \\    vec4 g = chips(c + 71.0);
    \\    vec2 o = vec2(q - c) - 0.5 - (h.xy - 0.5) * 0.44;
    \\    o = vec2(o.x * (0.8 + 0.4 * g.x) + o.y * (g.y - 0.5) * 0.7, o.y);
    \\    float size = 0.13 + 0.17 * h.z;
    \\    float soft = min(blur * scale / size, 0.9);
    \\    float on = 1.0 - smoothstep(1.0 - soft * 0.5 - 0.08, 1.0 + soft, length(o) / size);
    \\    float under_it = 1.0 - smoothstep(0.7, 1.65, length(o - vec2(0.05, 0.06)) / size);
    \\    float tone = dot(mix(under, other, 0.6), vec3(0.3, 0.59, 0.11));
    \\    vec3 stone = tone * mix(vec3(1.12, 1.02, 0.88), vec3(1.0, 1.0, 0.98), g.z) * (0.62 + 0.42 * g.w - 0.3 * dot(o, vec2(0.6, 0.8)) / size);
    \\    return mix(under * (1.0 - 0.42 * under_it), stone, on);
    \\}
    \\#endif
    \\#if defined(WET_SNOW) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\vec3 slushRoad(vec3 col, vec3 baked, vec3 n, float dist) {
    \\    highp vec2 p = worldPos.xz;
    \\    highp vec2 lake = p - vec2(56.0, -6.0);
    \\    if (max(abs(p.x), abs(p.y)) > 88.0) return col;
    \\    roadLat = 90.0;
    \\    if (dot(lake, lake) < 160.0) return col;
    \\    vec4 road = texture(snowRoad, (p + 88.0) * 0.0056818);
    \\    roadLat = abs(road.x);
    \\    if (road.y < 0.02 || n.y < 0.8) return col;
    \\    vec3 stain = sunStain(baked);
    \\    baked /= max(stain, vec3(0.05));
    \\    float mean = max(dot(baked, vec3(0.3333)), 0.04);
    \\    float bright = max(mean, road.w);
    \\    vec4 g1 = texture(snowGrain, SPIN_A * p * 0.25, -0.5);
    \\    vec4 g2 = texture(snowGrain, SPIN_B * p * 0.111 + 0.17, -0.5);
    \\    vec4 g3 = texture(snowGrain, p * 0.93, -0.5);
    \\    float wide = texture(snowGrain, p * 0.0463 + 0.71).w;
    \\    float rag = (g2.w - 0.5) * 0.62 + (g1.w - 0.5) * 0.52 * (1.0 - smoothstep(18.0, 60.0, dist));
    \\    float reach = road.y + rag * 0.62 * smoothstep(0.02, 0.2, road.y);
    \\    vec4 e = (road.x - vec4(-2.35, -0.85, 0.75, 2.3)) / vec4(0.24, 0.30, 0.28, 0.22);
    \\    vec4 cut = exp(-e * e) * vec4(0.7, 1.0, 1.0, 0.75) * (0.45 + 1.1 * vec4(g2.w, wide, 1.0 - g2.w, 1.0 - wide)) * (1.0 - smoothstep(3.6, 4.8, abs(road.x)));
    \\    vec3 track = vec3(vec2(road.z, sqrt(max(1.0 - road.z * road.z, 0.0))) * dot(e, cut) * 2.0, dot(cut, vec4(1.0)));
    \\    float mud = smoothstep(0.46, 0.58, reach);
    \\    slushy = smoothstep(0.10, 0.42, reach);
    \\    if (slushy < 0.01) return col;
    \\    vec2 sun = sunDir.xz / max(length(sunDir.xz), 0.05);
    \\    vec3 clod = vec3((g1.xy - 0.5) * SPIN_A * 1.7 + (g2.xy - 0.5) * SPIN_B * 1.2, (g1.z - 0.5) * 0.62 + (g2.z - 0.5) * 0.42);
    \\    float lit = clamp(1.0 - dot(clod.xy * 1.45 + track.xy * 0.16, sun) - clod.z * 1.0 - track.z * 0.10, 0.45, 1.45);
    \\    float grit = (0.5 - g3.z) * 1.1;
    \\    float rim = smoothstep(0.44, 0.56, reach) * (1.0 - smoothstep(0.60, 0.86, reach));
    \\    float damp = clamp(smoothstep(0.42, 0.60, wide + (0.42 - mean) * 0.6) * 0.75 + track.z * 0.55 + rim * 0.5, 0.0, 1.0);
    \\    float glow = mix(min(mean, bright * 0.62), bright * 0.52, 1.0 - smoothstep(0.5, 0.8, reach));
    \\    vec3 earth = mix(vec3(0.60, 0.51, 0.445), vec3(0.42, 0.355, 0.31), damp) * (0.365 + 0.405 * glow) * lit * (1.0 + grit * 0.8) * mix(vec3(1.0), stain, 0.7);
    \\    float low = track.z * 0.42 + (1.0 - wide) * 0.62 + g2.w * 0.16 + clod.z * 0.25;
    \\    float pool = smoothstep(0.80, 0.86, low) * mud;
    \\    vec3 v = normalize(viewPos - worldPos);
    \\    float skim = 1.0 - clamp(v.y, 0.0, 1.0);
    \\    vec3 above = mix(fogColor, skyTint(vec3(-v.x, max(v.y, 0.12), -v.z)), 0.7);
    \\    earth = mix(earth, mix(earth * 0.52, above * (0.35 + 0.8 * mean), 0.22 + 0.62 * skim * skim), pool * 0.92);
    \\    float light = bright * (0.92 + clamp(-dot(clod.xy, sun) * 0.8 - clod.z * 0.5, -0.25, 0.18));
    \\    vec3 white = light * mix(vec3(0.80, 0.95, 1.25), vec3(0.985, 0.985, 1.035), smoothstep(0.44, 0.80, light)) * mix(vec3(1.0), vec3(stain.r, max(stain.g, 1.0), stain.b), 0.8);
    \\    float scrap = (g1.w - 0.5) * 0.85 + (g3.w - 0.5) * 0.25;
    \\    float crumb = smoothstep(0.03, 0.10, scrap * 0.9 + 0.12 - smoothstep(0.46, 0.98, reach) * 0.34) * mud * (1.0 - pool);
    \\    vec3 slush = mix(white * vec3(0.80, 0.79, 0.78), earth * 1.25, 0.18 + 0.62 * smoothstep(0.20, 0.52, reach + scrap * 0.35));
    \\    slush = mix(slush, above * (0.4 + 0.6 * bright), 0.10 + 0.30 * skim * skim * smoothstep(0.24, 0.44, reach));
    \\    vec3 ground = mix(slush, earth, mud);
    \\    ground = mix(ground, mix(white * 0.93, slush, 0.25), crumb * 0.85);
    \\    return mix(col, ground, slushy);
    \\}
    \\vec3 stoneFace(vec3 col, vec3 n, float dist) {
    \\    float rim = smoothstep(80.0, 86.0, max(abs(worldPos.x), abs(worldPos.z)));
    \\    if (rim <= 0.0) return col;
    \\    vec2 side = n.xz * n.xz;
    \\    side *= side;
    \\    float t = side.x / max(side.x + side.y, 1e-5);
    \\    float gap = 0.0;
    \\    float tone = 0.0;
    \\    vec3 tip = vec3(0.0);
    \\    for (int k = 0; k < 2; k++) {
    \\        float w = k == 0 ? t : 1.0 - t;
    \\        if (w < 0.03) continue;
    \\        vec3 run = k == 0 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
    \\        highp vec2 p = vec2(k == 0 ? worldPos.z : worldPos.x + 7.3, worldPos.y * 0.56);
    \\        vec4 r1 = texture(snowRock, SPIN_A * p * 0.0575, -0.4);
    \\        vec4 r2 = texture(snowRock, SPIN_B * p * 0.0217 + 0.37, -0.4);
    \\        vec2 lean = ((r1.xy - 0.5) * SPIN_A * 0.78 + (r2.xy - 0.5) * SPIN_B * 0.62) * 4.0;
    \\        gap += w * (r1.z * 0.72 + r2.z * 0.42);
    \\        vec3 tex = texture(terrainLib, vec3(p.yx * 0.105, 0.0)).rgb * terrainInvMean[0].rgb;
    \\        vec3 wide = texture(terrainLib, vec3(p.yx * 0.031 + 0.37, 0.0)).rgb * terrainInvMean[0].rgb;
    \\        tone += w * (dot(tex, vec3(0.3333)) * 0.75 + dot(wide, vec3(0.3333)) * 0.55 - 0.30);
    \\        tip -= w * (run * lean.x + vec3(0.0, lean.y * 0.9, 0.0));
    \\    }
    \\    gap = clamp(gap, 0.0, 1.0);
    \\    highp vec2 g = worldPos.xz;
    \\    float up = worldPos.y;
    \\    float broad = texture(snowGrain, g * 0.0069 + up * 0.004).w;
    \\    vec4 mid = texture(snowGrain, vec2((g.x + g.y * 0.8) * 0.052, up * 0.017) + 0.4);
    \\    float patchy = mid.w;
    \\    float bits = mid.z * 0.6 + 0.2;
    \\    vec3 rough = normalize(n + tip);
    \\    float cap = smoothstep(17.0, 38.0, up + (broad - 0.5) * 20.0 + (patchy - 0.5) * 12.0);
    \\    float cover = n.y * mix(0.70, 0.92, cap) + rough.y * mix(0.42, 0.16, cap) + (broad - 0.5) * 0.22 + (patchy - 0.5) * mix(0.46, 0.20, cap) + (bits - 0.5) * 0.08 * (1.0 - smoothstep(60.0, 180.0, dist)) + cap * 0.10 - 0.05;
    \\    float snow = smoothstep(0.545, 0.605, cover);
    \\    vec3 stone = mix(vec3(0.37, 0.345, 0.315), vec3(0.58, 0.55, 0.51), smoothstep(0.25, 0.75, patchy * 0.5 + broad * 0.5)) * clamp(mix(tone * 1.08 - 0.05, tone * 1.5 - 0.5, smoothstep(90.0, 190.0, dist)), 0.40, 1.7) * (1.0 - mix(0.42, 0.72, smoothstep(90.0, 190.0, dist)) * gap);
    \\    float soft = 1.0 - smoothstep(40.0, 160.0, dist);
    \\    vec2 roll = texture(snowGrain, g * 0.05).xy - 0.5;
    \\    vec3 bank = normalize(n + tip * 0.22 - vec3(roll.x, 0.0, roll.y) * mix(0.25, 0.42, soft));
    \\    vec3 face = normalize(mix(rough, bank, snow));
    \\    vec3 skin = mix(stone, vec3(0.90, 0.905, 0.925), snow);
    \\    float direct = max(dot(face, sunDir), 0.0) * smoothstep(-0.1, 0.15, dot(n, sunDir));
    \\    float open = mix(mix(0.62, 1.0, clamp(rough.y * 0.5 + 0.6, 0.0, 1.0)) * (1.0 - 0.4 * gap), 1.0, snow);
    \\    vec3 light = pow(max(irradiance(face) * open + toLinear(sunLight.rgb * lightLook.y) * pbrLook.x * direct, vec3(1e-5)), vec3(0.4545));
    \\    vec3 done = skin * light;
    \\    done -= max(done - vec3(0.80), 0.0) * 0.55;
    \\    return mix(col, done, rim);
    \\}
    \\#endif
    \\#if defined(TALL_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\float mountain() {
    \\    return smoothstep(2.0, 5.0, worldPos.y) * smoothstep(73.5, 76.5, max(abs(worldPos.x), abs(worldPos.z)));
    \\}
    \\vec3 woodland(vec3 turf, vec3 baked, vec3 face, float dist) {
    \\    float high = mountain();
    \\    float wild = max(high, 0.5 * (1.0 - smoothstep(0.58, 0.78, face.y)));
    \\    float broad = swell(worldPos.xz * 0.043).x;
    \\    float patchy = swell(worldPos.xz * 0.23 + 4.0).x;
    \\    highp vec2 lie = worldPos.xz - worldPos.y * 0.8 * (abs(face.x) > abs(face.z) ? vec2(sign(face.x), 0.0) : vec2(0.0, sign(face.z))) * step(face.y, 0.86);
    \\    vec3 shrub = swell(lie * 0.62 + 2.0);
    \\    vec3 leaf = swell(lie * 2.1 + 9.0);
    \\    float speck = shrub.x * 0.6 + leaf.x * 0.4;
    \\    float moonlit = smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\    vec3 hour = mix(mix(vec3(1.0), vec3(0.60, 0.64, 0.70), clamp(RAIN_AMOUNT, 0.0, 1.0)), vec3(0.32, 0.42, 0.66), moonlit);
    \\    vec3 bed = texture(terrainLib, vec3(mat2(0.87, 0.49, -0.49, 0.87) * lie * 0.21, terrainPick.x)).rgb * terrainInvMean[int(terrainPick.x * 0.5)].rgb;
    \\    float clump = smoothstep(0.36, 0.62, patchy * 0.25 + speck * 0.75);
    \\    vec3 fern = mix(vec3(0.046, 0.066, 0.034), vec3(0.096, 0.126, 0.058), smoothstep(0.32, 0.68, broad * 0.6 + patchy * 0.4));
    \\    fern = mix(fern, vec3(0.082, 0.070, 0.050), 0.45 * smoothstep(0.50, 0.70, shrub.x));
    \\    fern *= clamp(1.0 - dot(shrub.yz * 0.5 + leaf.yz * 0.3 * (1.0 - smoothstep(20.0, 90.0, dist)), sunDir.xz), 0.76, 1.22);
    \\    fern *= mix(0.72, 1.08, clump) * clamp(1.0 + dot(bed - 1.0, vec3(0.3, 0.55, 0.15)), 0.6, 1.4);
    \\    float lum = clamp(dot(baked, vec3(0.3, 0.59, 0.11)) / 0.17, 0.72, 1.25);
    \\    if (dist < 80.0) {
    \\        vec3 near = texture(terrainLib, vec3(lie.yx * 0.57, terrainPick.x)).rgb * terrainInvMean[int(terrainPick.x * 0.5)].rgb;
    \\        fern *= mix(1.0, clamp(dot(near, vec3(0.3, 0.55, 0.15)) * 1.6 - 0.6, 0.35, 1.9), 1.0 - smoothstep(40.0, 80.0, dist));
    \\    }
    \\    float warm = smoothstep(0.80, 1.12, baked.r / max(baked.g, 0.01));
    \\    fern *= mix(vec3(1.0), vec3(1.20, 0.86, 0.66), warm);
    \\    return mix(turf, fern * lum * hour, wild);
    \\}
    \\#endif
    \\#if defined(CLIFF_ROCK) && !defined(CLIFFS)
    \\#define CLIFFS
    \\#endif
    \\#if defined(CLIFFS) && !defined(GL_ES)
    \\#define CRAG
    \\struct Crag { vec3 tone; vec3 lean; float shelf; };
    \\Crag cragFace(highp vec2 p, vec3 run, float far) {
    \\    const highp mat2 closeTurn = mat2(0.9563, 0.2924, -0.2924, 0.9563);
    \\    const highp mat2 wideTurn = mat2(0.7880, -0.6157, 0.6157, 0.7880);
    \\    highp vec2 uv1 = closeTurn * p * 0.0588;
    \\    highp vec2 uv2 = wideTurn * p * 0.0171 + vec2(0.37, 0.11);
    \\    vec3 fine = texture(terrainLib, vec3(uv1, 0.0)).rgb * terrainInvMean[0].rgb;
    \\    vec2 fineTilt = (texture(terrainLib, vec3(uv1, 1.0)).rg * 2.0 - 1.0) * closeTurn;
    \\#ifdef CLIFF_ROCK
    \\    vec3 wide = texture(terrainLib, vec3(uv2, 0.0)).rgb * terrainInvMean[0].rgb;
    \\    vec2 wideTilt = vec2(0.0);
    \\    vec2 tilt = fineTilt * (0.68 - 0.27 * far);
    \\#else
    \\    vec3 wide = texture(terrainLib, vec3(uv2, 0.0)).rgb * terrainInvMean[0].rgb;
    \\    vec2 wideTilt = (texture(terrainLib, vec3(uv2, 1.0)).rg * 2.0 - 1.0) * wideTurn;
    \\    vec2 tilt = wideTilt * 0.86 + fineTilt * (0.77 - 0.53 * far);
    \\#endif
    \\    Crag c;
    \\    c.tone = mix(vec3(1.0), fine, 0.75 * (1.0 - 0.7 * far)) * mix(vec3(1.0), wide, 0.8);
    \\    c.lean = run * tilt.x + vec3(0.0, tilt.y, 0.0);
    \\    c.shelf = wideTilt.y + fineTilt.y * 0.6 * (1.0 - far);
    \\    return c;
    \\}
    \\#ifdef SNOWFIELD
    \\float iceCell(highp ivec2 at, highp ivec2 size) {
    \\    float code = texelFetch(groundLit, clamp(at, ivec2(0), size - 1), 0).a * 255.0;
    \\    return 1.0 - step(0.5, abs(floor(code * 0.0625 + 0.02) - terrainPick.x));
    \\}
    \\float iceAt(highp vec2 uv) {
    \\    highp ivec2 size = textureSize(groundLit, 0);
    \\    highp vec2 wide = uv * vec2(size);
    \\    highp float stride = max(1.0, 0.5 * max(length(dFdx(wide)), length(dFdy(wide))));
    \\    highp vec2 at = wide / stride - 0.5;
    \\    highp vec2 low = floor(at);
    \\    vec2 part = at - low;
    \\    vec4 found = vec4(iceCell(ivec2((low + 0.5) * stride), size), iceCell(ivec2((low + vec2(1.5, 0.5)) * stride), size), iceCell(ivec2((low + vec2(0.5, 1.5)) * stride), size), iceCell(ivec2((low + 1.5) * stride), size));
    \\    return mix(mix(found.x, found.y, part.x), mix(found.z, found.w, part.x), part.y);
    \\}
    \\#endif
    \\vec3 crag(vec3 baked, vec3 face, float dist) {
    \\    vec2 turn = abs(face.xz);
    \\    turn *= turn;
    \\    turn *= turn;
    \\    float t = turn.x / max(turn.x + turn.y, 1e-5);
    \\    float far = smoothstep(50.0, 320.0, dist);
    \\    highp float high = -worldPos.y - dot(worldPos.xz, vec2(0.055, -0.035));
    \\    vec3 deposit = texture(groundDetail, vec2(dot(worldPos.xz, vec2(0.79, 0.61)), high) * 0.0061).rgb - vec3(0.5, 0.5, 0.41);
    \\    float broad = deposit.g;
    \\    highp vec2 bend = vec2(deposit.b, deposit.r) * 1.65;
    \\    Crag a = cragFace(vec2(worldPos.z, high) + bend, vec3(0.0, 0.0, 1.0), far);
    \\    Crag b = cragFace(vec2(worldPos.x + 7.3, high) + bend, vec3(1.0, 0.0, 0.0), far);
    \\    vec3 tone = mix(b.tone, a.tone, t);
    \\    vec3 lean = mix(b.lean, a.lean, t);
    \\    float shelf = mix(b.shelf, a.shelf, t);
    \\    float stone = (1.0 - smoothstep(0.58, 0.82, face.y)) * (1.0 - smoothstep(0.58, 0.90, baked.g)) * (1.0 - 0.9 * smoothstep(0.14, 0.26, baked.b - baked.r));
    \\#ifdef SNOWFIELD
    \\    float moon = smoothstep(0.10, 0.30, 1.0 - sunLight.r / max(sunLight.b, 0.01));
    \\    stone = mix(stone, 1.0 - smoothstep(0.58, 0.82, face.y), moon);
    \\#endif
    \\    float before = dot(face, sunDir);
    \\    float after = dot(normalize(face + lean * 0.9), sunDir);
    \\    float shade = 1.0 + clamp((after - before) * 0.9, -clamp(before, 0.12, 0.5), 0.5) + lean.y * 0.16;
    \\    float grey = dot(baked, vec3(0.3333));
    \\#ifdef CLIFF_ROCK
    \\    vec3 rock = baked * clamp(mix(vec3(1.0), tone, 0.73), 0.64, 1.42);
    \\    return mix(baked, rock * clamp(shade + 0.36 * broad, 0.68, 1.34), stone);
    \\#else
    \\    vec3 base = mix(vec3(grey), baked, 0.55);
    \\    base *= mix(1.0, min(1.0, 0.30 / max(grey, 0.01)), 0.72);
    \\#ifdef SNOWFIELD
    \\    tone = mix(tone, vec3(dot(tone, vec3(0.3333))), moon * 0.9);
    \\    base = mix(base, dot(base, vec3(0.3333)) * vec3(0.80, 0.97, 1.23), moon);
    \\#endif
    \\    vec3 rock = base * clamp(tone, 0.35, 1.9) * shade * (1.0 + broad * 0.5);
    \\    float snow = smoothstep(0.16, 0.44, shelf * 0.8 + (face.y - 0.36) * 0.5 + broad * 0.5) * smoothstep(3.0, 16.0, worldPos.y);
    \\    rock = mix(rock, min(baked * vec3(2.25, 2.35, 2.5), vec3(0.76, 0.82, 0.90)), snow * 0.9);
    \\    return mix(baked, rock, stone);
    \\#endif
    \\}
    \\#endif
    \\#ifdef CLIFFS
    \\vec3 bedrock(vec3 baked, vec3 face, float dist) {
    \\    highp float high = -worldPos.y - dot(worldPos.xz, vec2(0.065, -0.038));
    \\    highp vec2 weave = vec2(dot(worldPos.xz, vec2(0.84, 0.54)), high);
    \\    vec3 field = texture(groundDetail, weave * 0.0071).rgb - vec3(0.5, 0.5, 0.41);
    \\    const highp mat2 tilt = mat2(0.9511, 0.3090, -0.3090, 0.9511);
    \\    highp vec2 shift = vec2(field.b, field.r) * 0.056;
    \\    highp vec2 a = tilt * vec2(worldPos.z, high) * 0.029 + shift;
    \\    highp vec2 b = vec2(worldPos.x, high) * tilt * 0.032 + shift + 0.37;
    \\    vec2 weight = face.xz * face.xz;
    \\    weight *= weight;
    \\    vec3 side = texture(terrainLib, vec3(a, 0.0)).rgb;
    \\    vec3 front = texture(terrainLib, vec3(b, 0.0)).rgb;
    \\    vec3 rock = mix(front, side, weight.x / max(weight.x + weight.y, 1e-5)) * terrainInvMean[0].rgb;
    \\    float steep = 1.0 - smoothstep(0.58, 0.82, face.y);
    \\    float stone = steep * (1.0 - smoothstep(0.42, 0.80, baked.g)) * (1.0 - 0.9 * smoothstep(0.14, 0.26, baked.b - baked.r));
    \\    vec3 tone = clamp((rock - 1.0) * 0.76 + field.g * 0.65 + field.r * 0.46, -0.46, 0.49);
    \\    baked *= 1.0 + tone * stone;
    \\#ifdef SNOWFIELD
    \\    float shelf = smoothstep(0.15, 0.42, field.r + 0.55 * field.g + (face.y - 0.41) * 0.85 - tone.r * 0.33) * smoothstep(8.0, 80.0, worldPos.y);
    \\    baked = mix(baked, min(baked * vec3(2.25, 2.35, 2.5), vec3(0.76, 0.82, 0.90)), shelf * stone * 0.75);
    \\#endif
    \\    return baked;
    \\}
    \\#endif
    \\#if defined(CLIFF_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\vec3 cinders(vec3 col, vec3 baked, highp vec2 at, float dist, float level) {
    \\    float tone = dot(baked, vec3(0.3, 0.59, 0.11));
    \\    float hue = max(max(baked.r, baked.g), baked.b) - min(min(baked.r, baked.g), baked.b);
    \\    float cinder = (1.0 - smoothstep(0.36, 0.52, tone)) * (1.0 - smoothstep(0.05, 0.13, hue)) * (1.0 - 0.7 * smoothstep(300.0, 1200.0, dist)) * smoothstep(0.52, 0.74, level);
    \\    if (cinder <= 0.0) return col;
    \\    const mat2 turn = mat2(0.81, 0.59, -0.59, 0.81);
    \\    float away = smoothstep(18.0, 75.0, dist);
    \\    highp vec2 slab = turn * at * 0.0173 + 0.055 * vec2(sin(at.y * 0.083 + 1.3 * sin(at.x * 0.047)), sin(at.x * 0.071 + 1.7 * sin(at.y * 0.039)));
    \\    vec2 toSun = normalize(sunDir.xz);
    \\    vec2 toSlab = turn * toSun;
    \\    float lump = texture(matLib, vec3(slab, 24.0)).r;
    \\    float facing = (lump - texture(matLib, vec3(slab + toSlab * 0.007, 24.0)).r) * 2.2;
    \\    float form = 0.94 + 0.50 * (lump - 0.5);
    \\    if (away > 0.0) {
    \\        highp vec2 rope = at * 0.13;
    \\        float fold = texture(matLib, vec3(rope, 24.0)).r;
    \\        float crumb = texture(matLib, vec3(at.yx * 0.47, 24.0)).r - 0.5;
    \\        facing += (fold - texture(matLib, vec3(rope + toSun * 0.014, 24.0)).r) * 2.0 * away;
    \\        form += (0.50 * (fold - 0.5) + 0.34 * crumb) * away;
    \\    }
    \\    float body = dot(col, vec3(0.3, 0.59, 0.11));
    \\    vec3 crust = mix(col, body * vec3(1.02, 0.995, 0.99), mix(0.35, 0.7, away)) * form;
    \\    crust *= clamp(1.0 + facing, 0.42, 1.75);
    \\#ifndef FAR_GROUND
    \\    float strewn = 1.0 - smoothstep(12.0, 30.0, dist);
    \\    if (strewn > 0.0) {
    \\        vec3 chip = gravelOn(crust, crust * 1.2, at, 2.7, 0.10, dist * 0.0011);
    \\        chip = gravelOn(chip, crust * 1.1, at + 5.3, 7.3, 0.18, dist * 0.0011);
    \\        crust = mix(crust, chip, strewn);
    \\    }
    \\#endif
    \\    return mix(col, crust * mix(0.86, 1.0, away), cinder);
    \\}
    \\vec3 strip(vec3 baked, highp vec2 buv, float dist, out float paint) {
    \\    paint = 0.0;
    \\    highp vec2 at = worldPos.xz - vec2(20.0, -876.0);
    \\    float across = abs(at.y);
    \\    float ends = 360.0 - abs(at.x);
    \\    if (ends < -1.0 || across > 22.6) return baked;
    \\    vec2 away = vec2(0.0);
    \\    if (ends < 40.0 && across < 19.6) away.x = (ends - 44.0) * sign(at.x);
    \\    else if (across > 17.0) away.y = (16.0 - across) * sign(at.y);
    \\    else if (across < 2.4) away.y = (4.2 - across) * (at.y < 0.0 ? -1.0 : 1.0);
    \\    if (away.x != 0.0 || away.y != 0.0) baked = textureLod(groundLit, buv + vec2(away.x, -away.y) * groundXf.y, 0.0).rgb;
    \\    float grit = swell(at * 0.13).x * 0.6 + swell(at * 0.61 + 4.0).x * 0.4;
    \\    float verge = smoothstep(14.5, 20.5, -at.y + (grit - 0.5) * 9.0);
    \\    baked = mix(baked, vec3(0.235, 0.205, 0.172) * (0.62 + 0.75 * grit) * dot(baked, vec3(0.45, 0.75, 0.3)) * 2.6, verge * 0.92);
    \\    baked *= vec3(0.93, 0.955, 0.95);
    \\    return baked;
    \\}
    \\#ifndef FAR_GROUND
    \\float fissure(highp vec2 p, float freq, float px) {
    \\    p += vec2(swell(p * 1.3).x, swell(p * 1.3 + 9.0).x) * 0.24 + vec2(swell(p * 5.1).x, swell(p * 5.1 + 9.0).x) * 0.065;
    \\    highp vec2 q = p * freq;
    \\    highp vec2 c = floor(q);
    \\    vec2 f = q - c;
    \\    float best = 9.0;
    \\    float second = 9.0;
    \\    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    \\        vec2 o = vec2(x, y) + chips(c + vec2(x, y) + 71.0).xy - f;
    \\        float d = dot(o, o);
    \\        second = min(second, max(best, d));
    \\        best = min(best, d);
    \\    }
    \\    float gap = 0.5 * (sqrt(second) - sqrt(best));
    \\    float wide = 0.007 + 0.010 * crumbs(p * 9.0) + px;
    \\    return (1.0 - smoothstep(0.3, 1.0, gap / freq / wide)) * min(1.0, 0.016 / wide);
    \\}
    \\vec3 tarmac(vec3 col, vec3 n, float dist) {
    \\    highp vec2 p = worldPos.xz;
    \\    float px = max(max(fwidth(p.x), fwidth(p.y)) * 0.55, dist * 0.0008);
    \\    float near = 1.0 - smoothstep(18.0, 46.0, dist);
    \\    if (near > 0.0) {
    \\        float gate = smoothstep(0.50, 0.60, swell(p * 0.061 + 9.0).x);
    \\        float tight = smoothstep(0.58, 0.66, swell(p * 0.083 + 21.0).x);
    \\        col *= 1.0 - near * min(0.38, (gate > 0.0 ? 0.35 * gate * fissure(p, 0.21, px) : 0.0) + (tight > 0.0 ? 0.18 * tight * fissure(p + 40.0, 1.3, px) : 0.0));
    \\    }
    \\    if (abs(p.x - 20.0) < 361.0 && abs(p.y + 876.0) < 22.0) {
    \\        highp vec2 slab = floor(vec2(p.x / 13.0, p.y / 5.5));
    \\        vec4 h = chips(slab + 300.0);
    \\        vec2 inset = (0.5 - abs(fract(vec2(p.x / 13.0, p.y / 5.5)) - 0.5)) * vec2(13.0, 5.5);
    \\        col *= 1.0 - step(0.87, h.x) * (0.13 - 0.06 * h.y) * smoothstep(0.0, 0.5, min(inset.x, inset.y) + 0.5 * (swell(p * 1.7).x - 0.5));
    \\        float lane = swell(vec2(p.x * 0.047 + 5.0, p.y * 1.9 + 0.7 * sin(p.x * 0.031))).x * 0.6 + swell(vec2(p.x * 0.11, p.y * 6.3)).x * 0.4;
    \\        float worn = 1.0 - smoothstep(5.0, 11.0, abs(p.y + 876.0));
    \\        col *= 1.0 - 0.16 * worn * smoothstep(0.54, 0.80, lane);
    \\    }
    \\    if (abs(p.x - 684.0) < 40.5 && abs(p.y + 330.0) < 112.5) {
    \\        vec2 joint = 4.0 - abs(mod(p, 8.0) - 4.0);
    \\        col *= 1.0 - 0.45 * near * (1.0 - smoothstep(0.02, 0.05 + px, min(joint.x, joint.y)));
    \\        float stain = swell(p * 0.17 + 2.0).x * 0.6 + swell(p * 0.61 + 7.0).x * 0.4;
    \\        col *= mix(1.22, 0.92, smoothstep(0.44, 0.66, stain));
    \\        float lie = swell(p * 0.115 + 14.0).x * 0.62 + swell(p * 0.52 + 3.0).x * 0.30 + swell(p * 2.3).x * 0.08;
    \\        float pool = smoothstep(0.62, 0.74, lie);
    \\        float skim = 1.0 - max(dot(normalize(viewPos - worldPos), n), 0.0);
    \\        vec3 sky = mix(fogColor, vec3(dot(fogColor, vec3(0.3333))), 0.55) * 0.62;
    \\        col = mix(col, col * 0.42 + sky * (0.06 + 0.52 * skim * skim * skim), pool * 0.94);
    \\    }
    \\    return col;
    \\}
    \\#endif
    \\#endif
    \\#if defined(TREELINE) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\float lot(ivec2 i, uint salt) {
    \\    uint h = uint(i.x) * 374761393u + uint(i.y) * 668265263u + salt * 2246822519u;
    \\    h = (h ^ (h >> 13u)) * 1274126177u;
    \\    return float((h ^ (h >> 16u)) & 1023u) / 1023.0;
    \\}
    \\vec3 lumps(highp vec2 p, float share, float px) {
    \\    ivec2 c = ivec2(floor(p));
    \\    vec2 f = p - floor(p);
    \\    vec2 sun = normalize(sunDir.xz + vec2(0.0001));
    \\    vec3 found = vec3(0.0, 1.0, 0.0);
    \\    float top = 9.0;
    \\#ifdef MODEST
    \\    ivec2 half0 = ivec2(step(0.5, f));
    \\    for (int y = -1; y <= 0; y++) for (int x = -1; x <= 0; x++) {
    \\        ivec2 o = ivec2(x, y) + half0;
    \\        ivec2 k = c + o;
    \\        if (lot(k, 1u) > share) continue;
    \\        vec2 q = f - vec2(o) - 0.2 - 0.6 * vec2(lot(k, 2u), lot(k, 3u));
    \\#else
    \\    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    \\        ivec2 k = c + ivec2(x, y);
    \\        if (lot(k, 1u) > share) continue;
    \\        vec2 q = f - vec2(x, y) - 0.2 - 0.6 * vec2(lot(k, 2u), lot(k, 3u));
    \\#endif
    \\        float turn = lot(k, 4u) * 6.283;
    \\        float ct = cos(turn);
    \\        float st = sin(turn);
    \\        float r = 0.16 + 0.24 * lot(k, 5u);
    \\        vec2 e = vec2(q.x * ct - q.y * st, q.x * st + q.y * ct) / r;
    \\        e.x *= 1.0 + 0.7 * lot(k, 8u);
    \\        float d = mix(length(e), max(max(abs(e.x), abs(e.y)), abs(e.x + e.y) * 0.74), 0.5);
    \\        float facing = dot(q, sun) / r;
    \\        if (d < top) {
    \\            top = d;
    \\            float body = 1.0 - smoothstep(1.0 - px / r, 1.0 + px / r, d);
    \\            float shade = 1.0 - 0.6 * (1.0 - smoothstep(0.9, 1.75, d)) * smoothstep(0.35, -0.5, facing);
    \\            found = vec3(body, mix(shade, clamp(0.98 + 0.5 * facing, 0.45, 1.45), body), lot(k, 7u));
    \\        }
    \\    }
    \\    return found;
    \\}
    \\const float FAR_ROCK = 10.0;
    \\vec3 farRock(vec3 col, vec3 baked, vec3 n, float dist, float flank) {
    \\    float seen = flank * mix(0.94, 1.0, smoothstep(80.0, 150.0, dist));
    \\    highp vec3 dx = dFdx(worldPos);
    \\    highp vec3 dy = dFdy(worldPos);
    \\    if (seen <= 0.01) return col;
    \\    bool facing = abs(n.x) > abs(n.z);
    \\    highp vec2 w = facing ? worldPos.zy : worldPos.xy + vec2(37.0, 11.0);
    \\    vec2 wx = facing ? dx.zy : dx.xy;
    \\    vec2 wy = facing ? dy.zy : dy.xy;
    \\    vec3 big = textureGrad(terrainLib, vec3(w * vec2(1.0, -1.0) / 96.0, FAR_ROCK), wx * vec2(1.0, -1.0) / 96.0, wy * vec2(1.0, -1.0) / 96.0).rgb;
    \\    vec3 small = textureGrad(terrainLib, vec3(w * vec2(1.0, -1.0) / 31.0, FAR_ROCK + 1.0), wx * vec2(1.0, -1.0) / 31.0, wy * vec2(1.0, -1.0) / 31.0).rgb;
    \\    float near = 1.0 - smoothstep(22.0, 64.0, dist);
    \\    vec3 fine = near > 0.0 ? textureGrad(terrainLib, vec3(w * vec2(1.0, -1.0) / 7.3, FAR_ROCK + 1.0), wx * vec2(1.0, -1.0) / 7.3, wy * vec2(1.0, -1.0) / 7.3).rgb : vec3(0.5, 0.5, 0.44);
    \\    vec2 tilt = (big.rg * 2.0 - 1.0) * 1.7 + (small.rg * 2.0 - 1.0) * 0.8 + (fine.rg * 2.0 - 1.0) * 0.35 * near;
    \\    tilt *= mix(1.0, 0.55, near);
    \\    vec3 m = normalize(n + (facing ? vec3(0.0, tilt.y, tilt.x) : vec3(tilt.x, tilt.y, 0.0)));
    \\    float flat0 = max(dot(n, sunDir), 0.0);
    \\    float lit = (0.42 + 1.1 * max(dot(m, sunDir), 0.0) + 0.16 * m.y) / (0.42 + 1.1 * flat0 + 0.16 * n.y);
    \\    float tone = (big.b / 0.44) * mix(1.0, small.b / 0.44, 0.6) * mix(1.0, fine.b / 0.44, 0.45 * near);
    \\    tone = mix(tone, pow(max(tone, 0.02), 0.5), near);
    \\    float lum = dot(baked, vec3(0.3, 0.59, 0.11));
    \\    vec3 hue = mix(vec3(1.0), sunLight.rgb / max(dot(sunLight.rgb, vec3(0.3, 0.59, 0.11)), 0.01), 0.35);
    \\    vec3 stone = vec3(1.02, 0.975, 0.90) * hue * lum * mix(1.0, clamp(lit, 0.49, 1.38), 0.74) * mix(1.0, clamp(tone, 0.40, 1.40), 0.75);
    \\    float grown = smoothstep(0.62, 0.80, m.y) * smoothstep(0.55, 0.75, n.y);
    \\    stone = mix(stone, vec3(0.62, 0.74, 0.42) * lum * tone, grown * 0.7);
    \\    return mix(col, stone, seen * 0.79);
    \\}
    \\vec3 heath(vec3 col, vec3 baked, vec3 n, float dist) {
    \\    float open = smoothstep(0.42, 0.60, n.y);
    \\    float flank = 1.0 - smoothstep(0.72, 0.88, n.y);
    \\    col = farRock(col, baked, n, dist, flank);
    \\    open *= 1.0 - flank * 0.85;
    \\    if (open <= 0.0) return col;
    \\    highp vec2 p = worldPos.xz;
    \\    float px = max(length(dFdx(p)), length(dFdy(p))) * 0.7;
    \\    float rise = 1.0 - n.y;
    \\    float broad = swell(p * 0.021).x * 0.5 + swell(p * 0.073 + 4.0).x * 0.3 + swell(p * 0.24 + 9.0).x * 0.2;
    \\    float tuft = micro(p, px, vec3(0.55, 1.7, 5.2), vec3(0.17, 0.18, 0.15)).x;
    \\    float away = smoothstep(16.0, 60.0, dist);
    \\    vec3 land = col * mix(vec3(0.84, 0.94, 0.80), vec3(1.16, 1.08, 0.90), smoothstep(0.38, 0.62, broad));
    \\    land *= 1.0 + tuft * mix(0.55, 1.0, away);
    \\    highp float level = worldPos.y * 0.40 + 3.0 * swell(p * 0.043 + 2.0).x + 0.9 * swell(p * 0.19 + 6.0).x;
    \\    float band = swell(vec2(level, dot(p, vec2(0.031, -0.027)) + 3.0)).x;
    \\    float bare = smoothstep(0.10, 0.34, rise + (broad - 0.5) * 0.5) * smoothstep(0.56, 0.70, band + tuft * 0.35);
    \\#ifdef MODEST
    \\    float seams = bare > 0.0 ? swell(vec2(level * 6.5, dot(p, vec2(0.23, -0.19)))).x : 0.5;
    \\#else
    \\    float seams = swell(vec2(level * 6.5, dot(p, vec2(0.23, -0.19)))).x;
    \\#endif
    \\    vec3 rock = vec3(0.45, 0.435, 0.405) * (0.58 + 0.74 * seams + tuft * 0.5);
    \\    land = mix(land, rock, bare * 0.82);
    \\#ifdef MODEST
    \\    if (away > 0.0 || dist < 130.0 && bare > 0.1) {
    \\#endif
    \\    float grown = smoothstep(0.44, 0.62, swell(p * 0.031 + 3.0).x * 0.7 + swell(p * 0.13 + 8.0).x * 0.3);
    \\    float cut = min(px * 0.40, 0.14);
    \\    highp vec2 bent = p + 1.5 * vec2(swell(p * 0.9).x, swell(p * 0.9 + 17.0).x) + 0.5 * vec2(swell(p * 2.7 + 5.0).x, swell(p * 2.7 + 23.0).x);
    \\#ifdef MODEST
    \\    vec3 bush = away > 0.0 ? lumps(bent * 0.40 + 5.0, 0.10 + 0.62 * grown, cut) : vec3(0.0, 1.0, 0.0);
    \\#else
    \\    vec3 bush = lumps(bent * 0.40 + 5.0, 0.10 + 0.62 * grown, cut);
    \\#endif
    \\    vec3 shrub = mix(vec3(0.125, 0.155, 0.075), vec3(0.265, 0.275, 0.125), bush.z) * (1.0 + tuft * 1.2);
    \\    land = mix(land * mix(1.0, bush.y, away), shrub * bush.y, bush.x * away * 0.88);
    \\    float stony = smoothstep(0.50, 0.66, swell(p * 0.027 + 21.0).x * 0.65 + swell(p * 0.11 + 13.0).x * 0.35) * smoothstep(0.02, 0.14, rise);
    \\#ifdef MODEST
    \\    vec3 crag = away * stony > 0.0 ? lumps(bent * 0.31 + 17.0, 0.03 + 0.34 * stony, min(px * 0.31, 0.14)) : vec3(0.0, 1.0, 0.0);
    \\#else
    \\    vec3 crag = lumps(bent * 0.31 + 17.0, 0.03 + 0.34 * stony, min(px * 0.31, 0.14));
    \\#endif
    \\    vec3 grey = mix(vec3(0.25, 0.245, 0.225), vec3(0.38, 0.365, 0.33), crag.z) * (1.0 + tuft * 1.6 + (swell(bent * vec2(0.7, 2.3)).x - 0.5) * 0.7);
    \\    land = mix(land * mix(1.0, crag.y, away), grey * crag.y, crag.x * away * 0.92);
    \\    float mid = 1.0 - smoothstep(60.0, 130.0, dist);
    \\#ifdef MODEST
    \\    mid *= step(0.08, stony + bare);
    \\#endif
    \\    if (mid > 0.0) {
    \\        vec3 small = lumps(bent * 1.15 + 31.0, 0.03 + 0.28 * stony + 0.12 * bare, min(px * 1.15, 0.2));
    \\        vec3 chip = mix(vec3(0.23, 0.225, 0.205), vec3(0.37, 0.355, 0.32), small.z) * (1.0 + tuft * 1.2);
    \\        land = mix(land * mix(1.0, small.y, mid), chip * small.y, small.x * mid * 0.9);
    \\    }
    \\#ifdef MODEST
    \\    }
    \\#endif
    \\    float under = 1.0 - smoothstep(34.0, 70.0, dist);
    \\    if (under > 0.0) {
    \\        float needle = swell(vec2(dot(p, vec2(5.3, 2.1)), dot(p, vec2(-7.9, 19.0)))).x * 0.5 + swell(vec2(dot(p, vec2(-14.0, 11.0)), dot(p, vec2(3.7, 4.9)))).x * 0.5;
    \\        float mossy = smoothstep(0.38, 0.56, swell(p * 0.21 + 14.0).x * 0.6 + swell(p * 0.83 + 2.0).x * 0.4);
    \\        vec3 litter = mix(vec3(0.175, 0.138, 0.082), vec3(0.120, 0.165, 0.055), mossy) * (0.45 + 1.25 * needle);
    \\        land = mix(land, litter, under * 0.55 * (1.0 - bare));
    \\    }
    \\    float green = smoothstep(-0.02, 0.05, land.g - land.r);
    \\    // Keep the sun and canopy variation in the baked light on patches of litter.
    \\    float exposure = clamp(dot(baked, vec3(0.30, 0.59, 0.11)) * 4.2, 0.54, 1.45);
    \\    float straw = smoothstep(0.48, 0.68, broad + tuft * 0.34);
    \\    vec3 pigment = mix(vec3(0.89, 1.01, 0.98), vec3(1.24, 1.04, 0.89), straw);
    \\    land = mix(vec3(dot(land, vec3(0.3, 0.59, 0.11))), land, 0.90) * mix(vec3(1.0), pigment, green);
    \\    land *= mix(1.0, exposure, 0.58 * under);
    \\    return mix(col, land, open);
    \\}
    \\#endif
    \\#if defined(MUD_GROUND) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\float tread(highp vec2 p, highp float across, highp float along, float px) {
    \\    float band = 1.0 - smoothstep(0.19, 0.27, abs(across));
    \\    if (band <= 0.0) return 0.0;
    \\    float bars = abs(fract(along * 5.5 + abs(across) * 2.4) - 0.5);
    \\    float cut = smoothstep(0.17, 0.27, bars) * (1.0 - smoothstep(0.05, 0.12, px));
    \\    return band * (0.42 + 0.58 * cut);
    \\}
    \\float seam(highp float at, float half_wide, float px) {
    \\    float wide = max(half_wide, px * 0.6);
    \\    return (1.0 - smoothstep(wide * 0.6, wide * 1.4, abs(at))) * min(1.0, half_wide / wide + 0.12);
    \\}
    \\float blot(highp vec2 p, vec2 lean, float reach, float crowd) {
    \\    highp vec2 c = floor(p + lean * reach);
    \\    vec4 r = fract(vec4(c.xyxy) * vec4(0.1031, 0.1030, 0.0973, 0.1099));
    \\    r += dot(r, r.wzxy + 33.33);
    \\    r = fract((r.xxyz + r.yzzw) * r.zywx);
    \\    if (r.x > crowd) return 0.0;
    \\    float size = 0.12 + 0.17 * r.y * r.y;
    \\    vec2 q = p - c - 0.32 - 0.36 * r.zw;
    \\    float far = clamp(-dot(q, lean) / max(dot(lean, lean), 0.0001), 0.0, size * 0.85);
    \\    q += lean * far;
    \\    return 1.0 - smoothstep(size * 0.72, size, length(q));
    \\}
    \\vec4 dome(highp vec2 p, vec2 lean, float reach, float crowd, vec3 toward) {
    \\    highp vec2 c = floor(p + lean * reach);
    \\    vec4 r = fract(vec4(c.xyxy) * vec4(0.1031, 0.1030, 0.0973, 0.1099));
    \\    r += dot(r, r.wzxy + 33.33);
    \\    r = fract((r.xxyz + r.yzzw) * r.zywx);
    \\    if (r.x > crowd) return vec4(0.0, 1.0, r.y, 0.0);
    \\    float size = 0.13 + 0.20 * r.y * r.y;
    \\    float turn = r.x / crowd * 6.283;
    \\    vec2 axis = vec2(cos(turn), sin(turn));
    \\    vec2 squash = vec2(1.0, 1.15 + 0.55 * r.z);
    \\    float tall = 0.60 + 0.35 * r.w;
    \\    vec2 q = p - c - 0.32 - 0.36 * r.zw;
    \\    q = vec2(dot(q, axis), axis.x * q.y - axis.y * q.x) * squash;
    \\    vec2 e = vec2(dot(lean, axis), axis.x * lean.y - axis.y * lean.x) * squash * tall;
    \\    vec2 dir = q * inversesqrt(max(dot(q, q), 0.000001));
    \\    float round = size * (1.0 + 0.11 * dir.x * (dir.x * dir.x - 3.0 * dir.y * dir.y) + 0.04 * dir.y);
    \\    float a = dot(e, e) + 1.0;
    \\    float b = dot(q, e);
    \\    float disc = b * b - a * (dot(q, q) - round * round);
    \\    if (disc <= 0.0) return vec4(0.0, 1.0, r.y, 0.0);
    \\    float rise = (sqrt(disc) - b) / a;
    \\    if (rise <= 0.0) return vec4(0.0, 1.0, r.y, 0.0);
    \\    vec3 m = vec3(q + e * rise, rise) / round;
    \\    vec3 facet = floor(m * 2.2 + r.yzw * 1.7) + 0.5 - r.yzw * 1.7;
    \\    m = normalize(m + 0.30 * facet / 2.2);
    \\    vec3 s = vec3(dot(toward.xy, axis), axis.x * toward.y - axis.y * toward.x, toward.z);
    \\    vec3 out3 = normalize(vec3(m.xy * squash, m.z / tall));
    \\    float light = (0.76 + 0.18 * m.z + 0.80 * max(dot(out3, s), 0.0)) / (0.86 + 0.80 * toward.z);
    \\    light *= 0.62 + 0.38 * smoothstep(0.0, 0.45, rise / round);
    \\    return vec4(smoothstep(0.0, 0.10, disc / (a * round * round)), light, fract(r.y * 7.3 + r.w), rise);
    \\}
    \\#ifdef GROUND_PAGE
    \\float pageMark = 0.0;
    \\#endif
    \\vec3 earthworks(vec3 col, vec3 baked, vec3 n, float l, float dist) {
    \\    bool level = n.y > 0.66;
    \\    bool facing = abs(n.x) > abs(n.z);
    \\    highp vec2 p = level ? worldPos.xz : facing ? worldPos.zy : worldPos.xy;
    \\    float dug = level ? step(worldPos.y, -0.02) * 0.46 : 0.0;
    \\    vec2 downhill = facing ? vec2(-sign(n.x), 0.0) : vec2(0.0, -sign(n.z));
    \\    p += downhill * dug * worldPos.y;
    \\    vec3 sun = level ? sunDir : facing ? vec3(sunDir.z, 0.0, sunDir.y) : vec3(sunDir.x, 0.0, sunDir.y);
    \\    highp vec2 g = worldPos.xz;
    \\    float px = max(dist * 0.0009, 0.0006) / clamp(level ? 1.0 : 0.8, 0.3, 1.0);
    \\    vec3 eyeward = normalize(viewPos - worldPos);
    \\#ifdef GROUND_PAGE
    \\    float open = min(1.0, 1.65 / dist);
    \\    float spread = px * mix(1.0, 2.2, 1.0 - min(open * 2.0, 1.0));
    \\#else
    \\    float spread = px * mix(1.0, 2.2, 1.0 - clamp(dot(eyeward, n) * 2.0, 0.0, 1.0));
    \\    float open = clamp(dot(eyeward, n), 0.0, 1.0);
    \\#endif
    \\#ifdef GROUND_PAGE
    \\    vec3 along = vec3(0.0);
    \\#else
    \\    vec3 along = eyeward - n * open;
    \\#endif
    \\    vec2 tilt = level ? along.xz + downhill * dug * along.y : facing ? along.zy : along.xy;
    \\    tilt /= max(open, 0.16);
    \\    float flatten = mix(0.40, 1.0, smoothstep(0.05, 0.42, open));
    \\    float day = 1.0 - smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\    float lum = dot(baked, vec3(0.3333));
    \\    float edge = max(abs(g.x), abs(g.y));
    \\    float broad = swell(g * 0.085).x * 0.6 + swell(g * 0.31 + 6.0).x * 0.4;
    \\    if (edge > 74.0) {
    \\        float turf = smoothstep(-0.03, 0.03, baked.g - baked.r) * smoothstep(74.0, 78.0, edge);
    \\        float wide = swell(g * 0.024 + 3.0).x * 0.55 + swell(g * 0.071 + 8.0).x * 0.45;
    \\        float tuft = micro(g, spread, vec3(0.62, 2.1, 6.3), vec3(0.16, 0.18, 0.18)).x;
    \\        vec3 grass = col * mix(vec3(0.62, 0.78, 0.66), vec3(0.96, 1.02, 0.86), smoothstep(0.36, 0.64, wide + tuft * 0.14));
    \\        grass = mix(grass, dot(col, vec3(0.3, 0.59, 0.11)) * vec3(1.12, 1.00, 0.70), smoothstep(0.56, 0.70, broad + tuft * 0.2) * 0.4);
    \\        return mix(col, grass * (1.0 + tuft * 0.75), smoothstep(74.0, 78.0, edge));
    \\    }
    \\    float rim = min(min(g.x + 36.0, 40.0 - g.x), min(g.y + 16.0, 37.0 - g.y));
    \\    rim = max(rim, min(min(g.x + 72.0, -42.0 - g.x), min(g.y - 42.0, 70.0 - g.y)));
    \\    rim = max(rim, min(min(g.x - 34.0, 68.0 - g.x), min(g.y - 42.0, 62.8 - g.y)));
    \\    if (worldPos.y < -0.3) rim = worldPos.y < -6.5 ? min(min(g.x - 20.4, 53.6 - g.x), min(g.y + 55.6, -20.2 - g.y)) : -9.0;
    \\    float stock = max(min(min(g.x + 72.0, -48.0 - g.x), min(g.y + 36.0, 34.0 - g.y)), min(min(g.x + 72.0, -44.0 - g.x), min(g.y + 72.0, -50.0 - g.y)));
    \\    rim += (swell(g * 0.9).x - 0.5) * 0.42 + (swell(g * 4.7 + 3.0).x - 0.5) * 0.26 + (swell(g * 15.0 + 8.0).x - 0.5) * 0.16;
    \\    float paved = max(step(0.0, rim), step(13.5, l) * step(0.0, stock)) * step(0.93, n.y);
    \\#ifdef GROUND_PAGE
    \\    pageMark = paved > 0.5 ? 0.4 : 0.0;
    \\#endif
    \\    vec3 clod = micro(p, spread, vec3(1.3, 4.9, 17.0), level ? vec3(0.17, 0.20, 0.19) : vec3(0.20, 0.24, 0.22));
    \\    float rake = clamp(clod.x * 0.45 - dot(clod.yz, sun.xz) * 0.62, -0.52, 0.5) * flatten * 0.62;
    \\    if (paved > 0.5) {
    \\        float even = mix(lum, 0.575, 0.68 * smoothstep(0.17, 0.36, lum) * day);
    \\        vec3 slab = mix(col, vec3(dot(col, vec3(0.3333))) * vec3(1.035, 1.0, 0.945), 0.8) * (even / max(lum, 0.05));
    \\        slab = mix(slab, even * vec3(1.035, 1.0, 0.945), 0.72);
    \\        float grain = micro(g, spread, vec3(9.0, 34.0, 88.0), vec3(0.030, 0.050, 0.075)).x;
    \\        slab *= 1.0 + grain;
    \\        float dusty = smoothstep(0.50, 0.66, swell(g * 0.21 + 14.0).x * 0.6 + swell(g * 0.83).x * 0.4);
    \\        slab = mix(slab, slab * vec3(1.13, 1.08, 1.0), dusty * 0.7);
    \\        float moist = smoothstep(0.60, 0.70, swell(g * 0.16 + 31.0).x * 0.65 + swell(g * 0.9 + 3.0).x * 0.35);
    \\        slab *= 1.0 - 0.17 * moist * vec3(0.9, 0.98, 1.05);
    \\        vec3 pits = stones(g / 0.075, 0.16, sun);
    \\        slab *= 1.0 - 0.30 * pits.x * (1.0 - smoothstep(0.004, 0.014, spread));
    \\        highp float bay = g.x - 1.1905;
    \\        bay -= round(bay / 4.7619) * 4.7619;
    \\        highp float pour = g.y - round(g.y / 5.5) * 5.5;
    \\        float cuts = max(seam(bay, 0.008, spread), seam(pour, 0.008, spread));
    \\        slab *= 1.0 - 0.40 * cuts;
    \\        vec3 vein = swell(g * 0.62 + vec2(swell(g * 2.1).x, swell(g * 2.1 + 9.0).x) * 0.42);
    \\        float hair = seam((vein.x - 0.5) / max(length(vein.yz) * 0.62, 0.25), 0.005, spread) * smoothstep(0.55, 0.68, swell(g * 0.12 + 40.0).x);
    \\        slab *= 1.0 - 0.55 * hair;
    \\        float soiled = 1.0 - smoothstep(0.0, 0.7, rim + (swell(g * 0.7 + 2.0).x - 0.3) * 2.2 + (swell(g * 2.9).x - 0.5) * 0.9);
    \\        soiled = max(soiled, smoothstep(0.66, 0.74, swell(g * 0.33 + 51.0).x * 0.6 + swell(g * 1.9 + 7.0).x * 0.4) * 0.7);
    \\        vec3 crust = dot(slab, vec3(0.3333)) * vec3(0.92, 0.77, 0.63) * (1.0 + rake);
    \\        slab = mix(slab, crust, soiled * 0.85);
    \\        float verge = 1.0 - smoothstep(0.0, 0.55, rim + (swell(g * 6.1 + 12.0).x - 0.5) * 0.7);
    \\        slab = mix(slab, vec3(0.470, 0.396, 0.334) * mix(1.0, slab.g / 0.55, 0.6) * (1.0 + rake), verge * 0.9 * day * step(-0.3, worldPos.y));
    \\        for (int k = 0; k < 2; k++) {
    \\            float cell = k == 0 ? 0.16 : 0.055;
    \\            float seen = 1.0 - smoothstep(0.14, 0.42, spread / cell);
    \\            if (seen <= 0.0) break;
    \\            vec3 chip = stones(g / cell + float(k) * 9.1, 0.012 + 0.34 * soiled, sun);
    \\            vec3 tone = mix(vec3(0.62, 0.55, 0.48), vec3(1.02, 0.97, 0.90), chip.z);
    \\            slab = mix(slab, mix(slab * chip.y, dot(slab, vec3(0.3333)) * tone * chip.y, chip.x), seen);
    \\        }
    \\        col = slab;
    \\    } else {
    \\        float steep = 1.0 - smoothstep(0.82, 0.96, n.y);
    \\        float kept = smoothstep(0.12, 0.30, lum);
    \\        float target = mix(lum, 0.445 + (lum - 0.445) * 0.42, day * 0.85 * kept);
    \\        float press = mix(1.0, clamp(dot(col, vec3(0.3333)) / max(lum, 0.03), 0.55, 1.6), 0.34 * (1.0 - steep) * flatten);
    \\        float fade = max(log2(spread * 1024.0 * terrainLook.y), 0.0);
    \\        highp vec2 turned = vec2(dot(p, vec2(0.79, 0.61)), dot(p, vec2(-0.61, 0.79)));
    \\        float bed = l < 9.5 ? l : terrainPick.w;
    \\        float crumb = dot(textureLod(terrainLib, vec3(turned * terrainLook.y, bed), fade).rgb * terrainInvMean[int(bed * 0.5)].rgb, vec3(0.3333));
    \\        float chaff = dot(textureLod(terrainLib, vec3(p * terrainLook.y * 1.9 + 0.31, terrainPick.w), fade + 0.93).rgb * terrainInvMean[int(terrainPick.w * 0.5)].rgb, vec3(0.3333));
    \\        press *= 1.0 + clamp((crumb - 1.0) * mix(0.45, 0.8, steep) + (chaff - 1.0) * 1.1, -0.5, 0.6) * flatten;
    \\        vec3 soil = mix(baked / max(lum, 0.03), vec3(1.15, 0.995, 0.855), 0.72) * target * press;
    \\        float moist = smoothstep(0.52, 0.68, broad + clod.x * 0.12);
    \\        soil *= mix(vec3(1.05, 1.04, 1.03), vec3(0.78, 0.76, 0.75), moist * 0.85);
    \\        soil *= 1.0 + rake;
    \\        vec3 lumpy = micro(p + 40.0, spread, vec3(2.4, 9.0, 34.0), vec3(0.10, 0.15, 0.17));
    \\        soil *= 1.0 + clamp(lumpy.x * 0.5 - dot(lumpy.yz, sun.xz) * 0.5, -0.4, 0.4) * (0.42 + 0.30 * steep) * flatten;
    \\        soil *= mix(vec3(0.93, 0.925, 0.92), vec3(1.07, 1.06, 1.05), smoothstep(0.3, 0.7, swell(p * 0.55 + 9.0).x * 0.6 + swell(p * 1.7 + 23.0).x * 0.4));
    \\        float track = 0.0;
    \\        if (level && steep < 0.6) {
    \\            vec3 way = swell(g * 0.052 + 11.0);
    \\            float bend = length(way.yz) * 0.052;
    \\            highp float off = (way.x - 0.5) / max(bend, 0.028);
    \\            highp float run = abs(way.y) > abs(way.z) ? g.y : g.x;
    \\            track = max(tread(g, off - 0.95, run, spread), tread(g, off + 0.95, run, spread)) * smoothstep(0.35, 0.5, swell(g * 0.09 + 27.0).x);
    \\            highp float sway = (swell(vec2(g.x * 0.045, 3.0)).x - 0.5) * 1.5;
    \\            highp float haul = g.y - 40.0 + sway;
    \\            float busy = 1.0 - smoothstep(66.0, 71.0, abs(g.x));
    \\            track = max(track, busy * max(max(tread(g, haul - 1.3, g.x, spread), tread(g, haul - 3.3, g.x + 0.07, spread)), max(tread(g, haul + 1.4, g.x + 0.1, spread), tread(g, haul + 3.4, g.x, spread))));
    \\            track *= mix(0.45, 0.94, smoothstep(0.28, 0.69, broad + clod.x * 0.1));
    \\            soil *= 1.0 - 0.34 * track;
    \\        }
    \\#ifdef GROUND_PAGE
    \\        pageMark = 0.2 * track;
    \\#endif
    \\        float gravelly = smoothstep(0.42, 0.62, swell(g * 0.17 + 4.0).x * 0.6 + swell(g * 0.74 + 8.0).x * 0.4);
    \\        float loose = clamp(max(gravelly * 0.8, steep) * (1.0 - track * 0.8), 0.0, 1.0);
    \\        float bright = dot(soil, vec3(0.3333));
    \\        float still = 1.0 - track * 0.85;
    \\        vec3 local = vec3(sun.x, sun.z, max(dot(sunDir, n), 0.12));
    \\        vec2 thrown = local.xy / local.z;
    \\        thrown *= min(1.0, 1.0 / max(length(thrown), 0.01));
    \\        float patches = swell(p * 0.8 + 5.7).x;
    \\        float wide = 0.65 + 0.65 / max(open, 0.28);
    \\        for (int k = 3; k >= 0; k--) {
    \\            float cell = k == 0 ? 0.62 : k == 1 ? 0.27 : k == 2 ? 0.125 : 0.055;
    \\            float seen = 1.0 - smoothstep(0.17, 0.42, px * wide / cell);
    \\            if (seen <= 0.0) continue;
    \\#if defined(GROUND_PAGE) && !defined(LOW_GROUND)
    \\            if (k < 2 && level && n.y > 0.8) continue;
    \\#endif
    \\            float drift = smoothstep(0.34, 0.68, (k & 1) == 0 ? patches : 1.0 - patches);
    \\            float crowd = (k == 0 ? 0.015 + 0.05 * loose : k == 1 ? 0.09 + 0.18 * loose : k == 2 ? 0.09 + 0.24 * loose : 0.14 + 0.26 * loose) * mix(k < 2 ? 0.45 : 0.15, 1.5, drift) * still;
    \\            float spin = float(k) * 1.31 + 0.49;
    \\            mat2 way = mat2(cos(spin), sin(spin), -sin(spin), cos(spin));
    \\            highp vec2 at = way * p / cell + float(k) * 7.3;
    \\            if (k >= 2) {
    \\                vec3 chip = stones(at, crowd, vec3(way * sun.xz, sun.y).xzy);
    \\                vec3 tint = mix(vec3(1.0, 0.9, 0.78), vec3(1.34, 1.24, 1.12), chip.z);
    \\                soil = mix(soil, mix(soil, bright * tint, chip.x) * chip.y, seen);
    \\                continue;
    \\            }
    \\            vec2 lean = way * tilt;
    \\            vec2 fall = way * thrown;
    \\            vec3 toward = vec3(way * local.xy, local.z);
    \\            vec4 rock = dome(at, lean, 0.0, crowd, toward);
    \\            vec2 home = floor(at);
    \\            vec4 near = vec4(0.0);
    \\            if (floor(at + lean * 0.09) != home) near = dome(at, lean, 0.09, crowd, toward);
    \\            if (near.w > rock.w) rock = near;
    \\            if (k == 0 && floor(at + lean * 0.19) != home) {
    \\                near = dome(at, lean, 0.19, crowd, toward);
    \\                if (near.w > rock.w) rock = near;
    \\            }
    \\            float under = 0.0;
    \\            if (rock.x < 0.99) {
    \\                under = blot(at, fall, 0.07, crowd);
    \\                if (k < 1) under = max(under, blot(at, fall, 0.17, crowd));
    \\            }
    \\            vec3 tone = rock.z < 0.30 ? vec3(1.18, 1.03, 0.89) : rock.z < 0.66 ? vec3(1.46, 1.32, 1.16) : rock.z < 0.90 ? vec3(1.32, 1.26, 1.18) : vec3(1.02, 0.95, 0.88);
    \\            float skin = 1.0 + clod.x * 0.4;
    \\            soil = mix(soil, mix(soil * (1.0 - 0.52 * under), bright * tone * rock.y * skin, rock.x), seen);
    \\        }
    \\        col = soil;
    \\    }
    \\    if (n.y > 0.975) {
    \\        const vec4 pools[12] = vec4[12](
    \\            vec4(-14.0, 41.6, 1.5, 0.62), vec4(-27.0, 38.9, 1.1, 0.5), vec4(4.0, 38.4, 1.3, 0.55), vec4(21.0, 41.9, 1.2, 0.6),
    \\            vec4(-39.6, 3.4, 1.0, 1.7), vec4(-41.2, -9.5, 0.8, 1.3), vec4(41.0, -46.6, 1.5, 0.7), vec4(46.5, -52.8, 1.1, 0.6),
    \\            vec4(49.0, -44.6, 1.4, 0.8), vec4(30.4, 58.2, 1.2, 0.6), vec4(12.5, 46.6, 0.9, 0.55), vec4(26.0, -46.0, 0.9, 0.7));
    \\        float pool = -1.0;
    \\        for (int k = 0; k < 12; k++) {
    \\            highp vec2 away = g - pools[k].xy;
    \\            if (abs(away.x) > 6.0 || abs(away.y) > 6.0) continue;
    \\            pool = max(pool, 1.0 - length(away * vec2(1.0, 1.0 / pools[k].w)) / pools[k].z);
    \\        }
    \\        float hollow = swell(g * 0.19 + 60.0).x * 0.62 + swell(g * 0.61 + 17.0).x * 0.38;
    \\        pool = max(pool, paved > 0.5 ? -1.0 : (hollow - 0.872) * 5.0);
    \\        if (pool > -0.6) {
    \\            float ragged = pool + (swell(g * 1.35 + 5.0).x - 0.5) * 0.75 + (swell(g * 4.3).x - 0.5) * 0.26;
    \\            float soaked = smoothstep(-0.22, 0.06, ragged);
    \\            float sheet = smoothstep(0.07, 0.07 + max(spread * 1.6, 0.035), ragged);
    \\            col *= mix(vec3(1.0), vec3(0.66, 0.655, 0.665), soaked);
    \\#ifdef GROUND_PAGE
    \\            col *= mix(vec3(1.0), vec3(0.72, 0.70, 0.68), sheet * 0.94);
    \\            pageMark = -sheet * smoothstep(0.05, 0.42, ragged);
    \\            return col;
    \\#endif
    \\            float graze = 1.0 - clamp(eyeward.y, 0.0, 1.0);
    \\            float mirror = (0.16 + 0.52 * graze * graze) * smoothstep(0.05, 0.42, ragged);
    \\            float cloud = smoothstep(0.42, 0.60, swell(g * 0.55 + 70.0).x);
    \\            vec3 above = mix(mix(fogColor * vec3(0.98, 1.0, 1.03), fogColor * vec3(0.56, 0.76, 1.04), clamp(eyeward.y * 2.0, 0.0, 1.0)), fogColor * 1.06, cloud * 0.6);
    \\            col = mix(col, mix(col * vec3(0.72, 0.70, 0.68), above, mirror), sheet * 0.94);
    \\        }
    \\    }
    \\    return col;
    \\}
    \\#endif
    \\#if defined(MUD_GROUND) && defined(GROUND_CACHED)
    \\vec3 quarry(vec3 col, float mark, vec3 n, float dist) {
    \\    highp vec2 g = worldPos.xz;
    \\    if (max(abs(g.x), abs(g.y)) > 74.0) return col;
    \\    vec3 eyeward = (viewPos - worldPos) / max(dist, 0.001);
    \\    float open = clamp(dot(eyeward, n), 0.0, 1.0);
    \\#ifndef LOW_GROUND
    \\    if (mark < 0.3) {
    \\        bool facing = abs(n.x) > abs(n.z);
    \\        float dug = step(worldPos.y, -0.02) * 0.46;
    \\        vec2 downhill = facing ? vec2(-sign(n.x), 0.0) : vec2(0.0, -sign(n.z));
    \\        highp vec2 p = g + downhill * dug * worldPos.y;
    \\        float px = max(dist * 0.0009, 0.0006);
    \\        vec3 along = eyeward - n * open;
    \\        vec2 tilt = (along.xz + downhill * dug * along.y) / max(open, 0.16);
    \\        float wide = 0.65 + 0.65 / max(open, 0.28);
    \\        vec3 local = vec3(sunDir.xz, max(dot(sunDir, n), 0.12));
    \\        vec2 thrown = local.xy / local.z;
    \\        thrown *= min(1.0, 1.0 / max(length(thrown), 0.01));
    \\        float bright = dot(col, vec3(0.3333));
    \\        float patches = swell(p * 0.8 + 5.7).x;
    \\        float loose = smoothstep(0.42, 0.62, swell(g * 0.17 + 4.0).x * 0.6 + swell(g * 0.74 + 8.0).x * 0.4) * 0.8;
    \\        float track = clamp(mark * 5.0, 0.0, 1.0);
    \\        loose *= 1.0 - track * 0.8;
    \\        for (int k = 1; k >= 0; k--) {
    \\            float cell = k == 0 ? 0.62 : 0.27;
    \\            float seen = 1.0 - smoothstep(0.17, 0.42, px * wide / cell);
    \\            if (seen <= 0.0) continue;
    \\            float drift = smoothstep(0.34, 0.68, k == 0 ? patches : 1.0 - patches);
    \\            float crowd = (k == 0 ? 0.015 + 0.05 * loose : 0.09 + 0.18 * loose) * mix(0.45, 1.5, drift) * (1.0 - track * 0.85);
    \\            float spin = float(k) * 1.31 + 0.49;
    \\            mat2 way = mat2(cos(spin), sin(spin), -sin(spin), cos(spin));
    \\            highp vec2 at = way * p / cell + float(k) * 7.3;
    \\            vec2 lean = way * tilt;
    \\            vec2 fall = way * thrown;
    \\            vec3 toward = vec3(way * local.xy, local.z);
    \\            vec4 rock = dome(at, lean, 0.0, crowd, toward);
    \\            vec2 home = floor(at);
    \\            vec4 near = vec4(0.0);
    \\            if (floor(at + lean * 0.09) != home) near = dome(at, lean, 0.09, crowd, toward);
    \\            if (near.w > rock.w) rock = near;
    \\            if (k == 0 && floor(at + lean * 0.19) != home) {
    \\                near = dome(at, lean, 0.19, crowd, toward);
    \\                if (near.w > rock.w) rock = near;
    \\            }
    \\            float under = 0.0;
    \\            if (rock.x < 0.99) {
    \\                under = blot(at, fall, 0.07, crowd);
    \\                if (k < 1) under = max(under, blot(at, fall, 0.17, crowd));
    \\            }
    \\            if (rock.x + under <= 0.0) continue;
    \\            vec3 tone = rock.z < 0.30 ? vec3(1.18, 1.03, 0.89) : rock.z < 0.66 ? vec3(1.46, 1.32, 1.16) : rock.z < 0.90 ? vec3(1.32, 1.26, 1.18) : vec3(1.02, 0.95, 0.88);
    \\            float skin = 1.0 + micro(p, px, vec3(1.3, 4.9, 17.0), vec3(0.17, 0.20, 0.19)).x * 0.4;
    \\            col = mix(col, mix(col * (1.0 - 0.52 * under), bright * tone * rock.y * skin, rock.x), seen);
    \\        }
    \\    }
    \\#endif
    \\    if (mark < -0.01) {
    \\        float graze = 1.0 - clamp(eyeward.y, 0.0, 1.0);
    \\        float cloud = smoothstep(0.42, 0.60, swell(g * 0.55 + 70.0).x);
    \\        vec3 above = mix(mix(fogColor * vec3(0.98, 1.0, 1.03), fogColor * vec3(0.56, 0.76, 1.04), clamp(eyeward.y * 2.0, 0.0, 1.0)), fogColor * 1.06, cloud * 0.6);
    \\        col = mix(col, above, -mark * 0.94 * (0.16 + 0.52 * graze * graze));
    \\    }
    \\    return col;
    \\}
    \\#endif
    \\#if defined(GROUND_CACHED) && !defined(FAR_GROUND)
    \\uniform sampler2DArray groundPages;
    \\uniform highp vec4 pageSpan;
    \\uniform highp vec4 pageAt[7];
    \\#ifdef MUD_GROUND
    \\const float pageStretch = 0.6;
    \\#else
    \\const float pageStretch = 0.1;
    \\#endif
    \\vec4 pageRead(int k, highp vec2 dx, highp vec2 dy) {
    \\    highp float s = pageAt[k].w;
    \\    return textureGrad(groundPages, vec3(worldPos.xz * s, float(k)), dx * s, dy * s);
    \\}
    \\bool paged(vec3 up, out vec4 page) {
    \\    highp vec2 dx = dFdx(worldPos.xz);
    \\    highp vec2 dy = dFdy(worldPos.xz);
    \\    highp float wide = sqrt(max(max(dot(dx, dx), dot(dy, dy)), 1e-12));
    \\    highp float thin = max(abs(dx.x * dy.y - dx.y * dy.x) / wide, wide * 0.125);
    \\    vec2 mid = 0.5 - mod(floor(gl_FragCoord.xy), 2.0);
    \\    highp vec2 away = abs(worldPos.xz + dx * mid.x + dy * mid.y - pageAt[0].xy);
    \\    float reach = log2(max(max(away.x, away.y) / pageAt[0].z, 1e-3));
    \\    if (reach > pageSpan.z) return false;
    \\    float ring = ceil(reach);
    \\    float need = log2(thin / pageSpan.x);
    \\#ifdef BIG_GROUND
    \\    if (up.y < 0.84 || need > pageSpan.z) return false;
    \\    if (length(roadMotion) > 0.15 || distance(viewPos, worldPos) > 40.0) return false;
    \\#endif
    \\#ifdef LOW_GROUND
    \\    if (up.y < 0.8 && log2(thin / 0.0024) < ring - pageStretch - 0.8) return false;
    \\#else
    \\    if (log2(thin / 0.0024) < ring - pageStretch - (pageSpan.x > 0.003 ? 0.8 : 0.0)) return false;
    \\#endif
    \\#ifdef BIG_GROUND
    \\    need -= 0.2;
    \\#endif
    \\    float lod = max(need + 0.2, max(ring + smoothstep(-0.25, 0.0, reach - ring), 0.0));
    \\    float ready = max(away.x, away.y) > pageSpan.w ? pageSpan.y + 1.0 : pageSpan.y;
    \\    if (ready - lod > (pageSpan.x > 0.003 ? 2.2 : 1.0)) return false;
    \\    lod = max(lod, ready);
    \\    lod = min(lod, pageSpan.z);
    \\    int low = int(lod);
    \\    float blend = lod - float(low);
    \\    page = pageRead(low, dx, dy);
    \\    if (blend > 0.01) page = mix(page, pageRead(min(low + 1, int(pageSpan.z)), dx, dy), blend);
    \\#if defined(WET_SNOW) || defined(MUD_GROUND)
    \\    float tag = page.a + dFdx(page.a) * mid.x + dFdy(page.a) * mid.y;
    \\#endif
    \\#ifdef WET_SNOW
    \\    if (tag < 0.47) return false;
    \\#endif
    \\#ifdef MUD_GROUND
    \\    highp vec3 sight = viewPos - worldPos;
    \\    float span = length(sight);
    \\    float here = span * (0.65 + 0.65 / max(dot(sight, up) / span, 0.28)) * 0.0009;
    \\    vec2 held = 0.0024 / 0.00178 * exp2(vec2(float(low), float(min(low + 1, int(pageSpan.z)))));
    \\    vec2 grit = held * (0.65 + 0.65 / clamp(1.65 / held, 0.28, 1.0)) * 0.0009;
    \\    vec2 fine = smoothstep(0.17, 0.42, grit / 0.055);
    \\    vec2 mean = smoothstep(0.17, 0.42, grit / 0.125);
    \\    float lost = max(mix(fine.x, fine.y, blend) - smoothstep(0.17, 0.42, here / 0.055), mix(mean.x, mean.y, blend) - smoothstep(0.17, 0.42, here / 0.125));
    \\    lost += dFdx(lost) * mid.x + dFdy(lost) * mid.y;
    \\#ifndef LOW_GROUND
    \\    if (tag < 0.69 && lost > 0.12) return false;
    \\#endif
    \\#endif
    \\    return true;
    \\}
    \\#endif
    \\void main() {
    \\    highp float dist = length(viewPos - worldPos);
    \\#if defined(GROUND_CACHED) && !defined(FAR_GROUND)
    \\    {
    \\        vec3 up = normalize(worldNormal);
    \\        vec4 page = vec4(0.0);
    \\        if (paged(up, page)) {
    \\            vec3 col = page.rgb;
    \\            page.a = page.a * 2.0 - 1.0;
    \\#ifdef MUD_GROUND
    \\            col = quarry(col, page.a, up, dist);
    \\            page.a = (page.a - 0.4) / 0.6;
    \\#endif
    \\            page.a = max(page.a, 0.0);
    \\#ifdef CLOSE_GRAIN
    \\            col = closeGrain(col, up, dist);
    \\#endif
    \\#ifndef NO_CAST
    \\            col *= castShade(up, dist);
    \\#endif
    \\            col = wetSurface(col, up, dist, page.a, 1.0);
    \\#if defined(WET_SNOW)
    \\            col = frozenPond(col, dist);
    \\#endif
    \\#ifndef MAP_DRY
    \\            if (sea.x > 0.5 && worldPos.y < sea.z) col = wetBank(col);
    \\            else
    \\#endif
    \\            col = clamp(col, 0.0, 1.0);
    \\            finalColor = vec4(airFog(col, dist), 1.0);
    \\            return;
    \\        }
    \\    }
    \\#endif
    \\    highp vec2 fuv = (worldPos.xz + groundXf.x) * groundXf.y;
    \\    highp vec2 buv = vec2(fuv.x, 1.0 - fuv.y);
    \\#if defined(BIG_GROUND) && !defined(GL_ES) && !defined(FAR_GROUND) && !defined(MAP_DRY)
    \\    // A mixed shore tile can extend well below bigground.hidden_bed.
    \\    // Battle oceans sit at y=0 and deepWater extinguishes transmission
    \\    // by 5.4 m. Keep the original depth and baked tint for refraction,
    \\    // but skip buried material layers. Divers still see the full bed.
    \\    if (viewPos.y > 0.0 && worldPos.y < -6.0) {
    \\        finalColor = vec4(textureLod(groundLit, buv, 0.0).rgb, 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#if defined(BIG_GROUND) && defined(FAR_GROUND)
    \\    vec4 lit = texture(groundLit, buv);
    \\    vec3 baked = lit.rgb;
    \\#ifdef SNOWFIELD
    \\    float warmSun = smoothstep(0.18, 0.55, 1.0 - sunLight.b / max(sunLight.r, 0.01));
    \\#ifdef CRAG
    \\    float icy = iceAt(buv);
    \\#else
    \\    const float icy = 0.0;
    \\#endif
    \\    baked = mix(baked, dot(baked, vec3(0.3333)) * vec3(0.99, 0.99, 1.05), 0.78 * (1.0 - icy) * warmSun * smoothstep(0.0, 0.08, baked.g - baked.r));
    \\    baked.g = mix(baked.g, min(baked.g, dot(baked.rb, vec2(0.5)) + 0.015), warmSun);
    \\    baked *= mix(vec3(1.0), vec3(0.84, 0.98, 1.16), icy * warmSun);
    \\    vec4 grain = texture(groundDetail, vec2(dot(worldPos.xz, vec2(0.0461, 0.0287)), dot(worldPos.xz, vec2(-0.0287, 0.0461)))) - 0.5;
    \\    baked *= 1.0 + dot(grain, vec4(0.34, 0.26, 0.30, 0.22)) * smoothstep(18.0, 70.0, dist);
    \\#else
    \\    highp vec2 broad = vec2(dot(worldPos.xz, vec2(0.0461, 0.0287)), dot(worldPos.xz, vec2(-0.0287, 0.0461)));
    \\    highp vec2 broadX = dFdx(broad);
    \\    highp vec2 broadY = dFdy(broad);
    \\    if (dist > 18.0) {
    \\        vec4 grain = textureGrad(groundDetail, broad, broadX, broadY) - 0.5;
    \\        baked *= 1.0 + dot(grain, vec4(0.34, 0.26, 0.30, 0.22)) * smoothstep(18.0, 70.0, dist) * (1.0 - 0.6 * smoothstep(300.0, 1100.0, dist)) * (1.0 - 0.8 * smoothstep(0.92, 0.985, lit.a));
    \\    }
    \\#if defined(CLIFF_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    if (texelFetch(groundLit, ivec2(buv * vec2(textureSize(groundLit, 0))), 0).a < 0.86) baked = cinders(baked, baked, worldPos.xz, dist, normalize(worldNormal).y);
    \\#endif
    \\#endif
    \\#elif !defined(BIG_GROUND)
    \\    vec3 baked = texture(groundLit, buv).rgb;
    \\#endif
    \\#if defined(CLIFFS) && (defined(FAR_GROUND) || !defined(BIG_GROUND))
    \\    vec3 face = normalize(worldNormal);
    \\#ifdef CRAG
    \\#ifdef SNOWFIELD
    \\    if (face.y < 0.82 && icy < 0.99) baked = mix(crag(baked, face, dist), baked, icy);
    \\#else
    \\    if (face.y < 0.82) baked = crag(baked, face, dist);
    \\#endif
    \\#else
    \\    if (face.y < 0.82) baked = bedrock(baked, face, dist);
    \\#endif
    \\#endif
    \\    #ifdef FAR_GROUND
    \\    #if defined(CLIFF_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\        float marked;
    \\        baked = strip(baked, buv, dist, marked);
    \\        baked = mix(baked, baked * vec3(2.1, 2.07, 1.98), marked);
    \\    #endif
    \\        vec3 plain = wetSurface(baked, normalize(worldNormal), dist, 0.0, 1.0);
    \\    #ifndef MAP_DRY
    \\        if (sea.x > 0.5 && worldPos.y < sea.z) plain = wetBank(plain);
    \\    #endif
    \\        finalColor = vec4(airFog(clamp(plain, 0.0, 1.0), dist), 1.0);
    \\        return;
    \\    #endif
    \\#if (!defined(NO_PAVEMENT) || defined(WARM_CHROMA)) && !defined(RUNTIME_GROUND)
    \\    baked = mix(baked, dot(baked, vec3(1.0 / 3.0)) * vec3(1.0 + codePick.z, 1.0, 1.0 - codePick.z), codePick.y);
    \\#endif
    \\#if defined(SNOW_GROUND) && !defined(RUNTIME_GROUND)
    \\    float even = dot(baked.rb, vec2(0.621, 0.366));
    \\    float tint = baked.g - even;
    \\    baked.g = even + tint * smoothstep(0.024, 0.06, tint);
    \\#endif
    \\    vec3 n = normalize(worldNormal);
    \\    vec3 an = abs(n);
    \\#if defined(GRAZING_ROCK) && !defined(GL_ES)
    \\    vec2 tatter = textureLod(groundDetail, (worldPos.xz + worldPos.yy * vec2(0.71, -0.53)) * 0.061, 3.0).rg + textureLod(groundDetail, (worldPos.zx + worldPos.yy * vec2(-0.43, 0.67)) * 0.019, 3.0).rg - 1.0;
    \\    float side = step(n.y + 0.45 * tatter.r + 0.3 * tatter.g, min(terrainScree.z + 0.04, max(an.x, an.z) * 1.05));
    \\#else
    \\    float side = step(n.y, min(terrainScree.z + 0.04, max(an.x, an.z) * 1.05));
    \\#endif
    \\    float sideX = step(an.z, an.x);
    \\#ifdef GROUND_FRAY
    \\    highp vec2 puv = side < 0.5 ? worldPos.xz : vec2(-worldPos.y, sideX > 0.5 ? -worldPos.z * sign(n.x) : worldPos.x * sign(n.z));
    \\#ifdef PIT_SLOPES
    \\    puv = worldPos.xz - mix(vec2(0.0, sign(n.z)), vec2(sign(n.x), 0.0), step(an.z + 0.2 * sin(worldPos.y * 5.0 + worldPos.x * 3.0), an.x)) * (min(worldPos.y, 0.0) * 0.6 * step(n.y, 0.86));
    \\#endif
    \\#ifdef BIG_GROUND
    \\#ifdef SNOWFIELD
    \\    vec4 wide = texture(groundDetail, vec2(dot(puv, vec2(0.0571, 0.0196)), dot(puv, vec2(-0.0196, 0.0571))));
    \\    vec4 close = texture(groundDetail, vec2(dot(puv, vec2(0.231, -0.052)), dot(puv, vec2(0.052, 0.231))));
    \\    buv += (wide.rg + wide.gr + close.rg * 0.5 - 1.25) * (1.5 * groundXf.y);
    \\#elif !defined(GL_ES) && !defined(FAR_GROUND) && !defined(WEAK_CARD)
    \\#define PICKED_GROUND
    \\#ifdef RUNTIME_GROUND
    \\    highp vec2 room = vec2(textureSize(groundLit, 0));
    \\#else
    \\    highp vec2 room = vec2(textureSize(groundCode, 0));
    \\#endif
    \\    float loosen = 1.0 - smoothstep(45.0, 86.0, dist);
    \\    vec4 sway = loosen > 0.0 ? evenDetail(puv * 0.051, 32.0) : vec4(0.0);
    \\#if defined(CLEAN_ROAD) && defined(RUNTIME_GROUND)
    \\    float tarred = 0.0;
    \\    for (int k = 0; k < 4; k++) tarred = max(tarred, texelFetch(groundLit, clamp(ivec2(floor(buv * room - 0.5)) + ivec2(k & 1, k >> 1), ivec2(0), ivec2(room) - 1), 0).a);
    \\    tarred = step(0.875, tarred);
    \\    loosen *= 1.0 - 0.88 * tarred;
    \\#endif
    \\    highp vec2 spot = buv * room - 0.5 + (sway.rg + sway.ba) * loosen;
    \\    highp vec2 corner = floor(spot);
    \\    vec2 part = smoothstep(0.0, 1.0, vec2(spot - corner));
    \\#if defined(CLEAN_ROAD) && defined(RUNTIME_GROUND)
    \\    part = mix(part, vec2(spot - corner), tarred);
    \\#endif
    \\    vec4 share = vec4((1.0 - part.x) * (1.0 - part.y), part.x * (1.0 - part.y), (1.0 - part.x) * part.y, part.x * part.y);
    \\    vec4 kinds;
    \\    vec4 codes;
    \\    vec3 tints[4];
    \\    for (int k = 0; k < 4; k++) {
    \\        ivec2 at = clamp(ivec2(corner) + ivec2(k & 1, k >> 1), ivec2(0), ivec2(room) - 1);
    \\#ifdef RUNTIME_GROUND
    \\        vec4 here = texelFetch(groundLit, at, 0);
    \\        codes[k] = here.a * 255.0;
    \\#else
    \\        vec4 here = texelFetch(groundCode, at, 0);
    \\        codes[k] = dot(here.ra, codePick.xw) * 255.0;
    \\#endif
    \\        kinds[k] = floor(codes[k] * 0.0625 + 0.02);
    \\#ifdef SPARE
    \\    }
    \\
    \\    bool mixed = any(notEqual(kinds, kinds.xxxx));
    \\
    \\    for (int k = 0; k < (mixed ? 4 : 1); k++) {
    \\        vec2 at = mixed ? clamp(corner + vec2(k & 1, k >> 1), vec2(0.0), room - 1.0) : corner + part;
    \\#endif
    \\#ifdef RAIN_FILM
    \\        tints[k] = textureLod(groundLit, (vec2(at) + 0.5) / room, 0.0).rgb;
    \\#else
    \\        tints[k] = textureLod(groundCode, (vec2(at) + 0.5) / room, 0.0).rgb;
    \\#endif
    \\    }
    \\    // In a uniform cell every candidate wins the same four weights.
    \\    // Only material boundaries need the noise samples and runner-up.
    \\    float best = -9.0;
    \\    float next = -9.0;
    \\    vec4 mine = share;
    \\    vec4 theirs = vec4(0.0);
    \\    bool sawn = false;
    \\    if (any(notEqual(kinds, kinds.xxxx))) {
    \\        float fade = smoothstep(14.0, 50.0, dist);
    \\        vec4 torn = mix(fade < 1.0 ? evenDetail(puv * 0.27, 32.0) : vec4(0.0),
    \\                        fade > 0.0 ? evenDetail(puv * 0.27, 8.0) : vec4(0.0), fade);
    \\        vec4 slab = step(abs(kinds - 14.0), vec4(0.5));
    \\        float slabs = dot(slab, vec4(1.0));
    \\        sawn = slabs > 0.5 && max(max(kinds.x, kinds.y), max(kinds.z, kinds.w)) > 14.5;
    \\        float ragged = sawn ? 0.14 : max(max(kinds.x, kinds.y), max(kinds.z, kinds.w)) > 13.5 ? 0.55 : 0.95;
    \\#ifdef CLEAN_ROAD
    \\        if (max(max(kinds.x, kinds.y), max(kinds.z, kinds.w)) > 14.5) ragged = 0.16;
    \\#endif
    \\        for (int k = 0; k < 4; k++) {
    \\            vec4 same = share * step(abs(kinds - kinds[k]), vec4(0.5));
    \\            float turn = kinds[k] * 1.7;
    \\            float score = dot(same, vec4(1.0)) + dot(torn, vec4(cos(turn), sin(turn), cos(turn * 1.9), sin(turn * 1.9))) * ragged;
    \\            if (score > best + 0.0001) {
    \\                next = best;
    \\                theirs = mine;
    \\                best = score;
    \\                mine = same;
    \\            } else if (score < best - 0.0001 && score > next) {
    \\                next = score;
    \\                theirs = same;
    \\            }
    \\        }
    \\    }
    \\    mine /= max(dot(mine, vec4(1.0)), 0.0001);
    \\    float picked = dot(mine, codes);
    \\#ifdef SPARE
    \\    vec4 lit = vec4(mixed ? tints[0] * mine.x + tints[1] * mine.y + tints[2] * mine.z + tints[3] * mine.w : tints[0], picked / 255.0);
    \\#else
    \\    vec4 lit = vec4(tints[0] * mine.x + tints[1] * mine.y + tints[2] * mine.z + tints[3] * mine.w, picked / 255.0);
    \\#endif
    \\    float hem = 1.0;
    \\    if (next > -8.0) {
    \\        theirs /= max(dot(theirs, vec4(1.0)), 0.0001);
    \\        vec3 other = tints[0] * theirs.x + tints[1] * theirs.y + tints[2] * theirs.z + tints[3] * theirs.w;
    \\        hem = smoothstep(0.0, 0.05 + dist * 0.004, best - next);
    \\        lit.rgb = mix((lit.rgb + other) * 0.5, lit.rgb, hem);
    \\        lit.rgb *= 1.0 - 0.10 * (1.0 - smoothstep(0.0, 0.22, best - next)) * (1.0 - smoothstep(20.0, 60.0, dist));
    \\        float close = 1.0 - smoothstep(22.0, 52.0, dist);
    \\        if (sawn) lit.rgb *= mix(vec3(1.0), vec3(0.42, 0.38, 0.33), (1.0 - smoothstep(0.11, 0.17 + dist * 0.004, best - next)) * close);
    \\        if (close > 0.0) {
    \\            float border = 1.0 - smoothstep(0.0, 0.66, best - next);
    \\            float cloud = crumbs(puv * 2.3) * 0.45 + crumbs(puv * 7.1) * 0.35 + crumbs(puv * 19.0) * 0.2;
    \\            float rough = 0.03 + dist * 0.004;
    \\            float spill = smoothstep(0.52 - rough, 0.52 + rough, cloud * 0.9 + border * 0.55 - 0.48) * close;
    \\#ifdef CLEAN_ROAD
    \\            if (max(max(kinds.x, kinds.y), max(kinds.z, kinds.w)) > 14.5) spill *= 0.3;
    \\#endif
    \\            if (spill > 0.5) {
    \\                picked = dot(theirs, codes);
    \\                lit.a = picked / 255.0;
    \\            }
    \\            lit.rgb = mix(lit.rgb, other, spill * 0.92);
    \\            float small = 1.0 - smoothstep(9.0, 26.0, dist);
    \\            if (small > 0.0) {
    \\                vec3 strewn = gravelOn(lit.rgb, other, puv, 15.0, border * 0.62, dist * 0.0011);
    \\                strewn = gravelOn(strewn, other, puv + 3.7, 7.5, border * 0.42, dist * 0.0011);
    \\                lit.rgb = mix(lit.rgb, strewn, small);
    \\            }
    \\        }
    \\    }
    \\#ifndef RAIN_FILM
    \\    if (dist > 58.0) lit.rgb = mix(lit.rgb, textureLod(groundLit, buv, 0.0).rgb, smoothstep(58.0, 88.0, dist));
    \\#endif
    \\    vec3 baked = lit.rgb;
    \\#else
    \\    vec4 fray = texture(groundDetail, puv * 0.31, 4.0) - 0.5;
    \\#ifdef CLIFF_ROCK
    \\    fray *= 1.0 - 0.8 * side;
    \\#endif
    \\    buv += (fray.rg + fray.ba) * (3.8 * groundXf.y * (1.0 - smoothstep(45.0, 86.0, dist)));
    \\#endif
    \\#ifndef FAR_GROUND
    \\#ifndef PICKED_GROUND
    \\#ifdef RAIN_FILM
    \\    vec4 lit = textureLod(groundLit, buv, 0.0);
    \\#else
    \\    vec4 lit = textureLod(groundCode, buv, 0.0);
    \\    if (dist > 58.0) lit.rgb = mix(lit.rgb, textureLod(groundLit, buv, 0.0).rgb, smoothstep(58.0, 88.0, dist));
    \\#endif
    \\    vec3 baked = lit.rgb;
    \\#endif
    \\#ifdef SNOWFIELD
    \\    float warmSun = smoothstep(0.18, 0.55, 1.0 - sunLight.b / max(sunLight.r, 0.01));
    \\#ifdef CRAG
    \\    float icy = iceAt(buv);
    \\#else
    \\    const float icy = 0.0;
    \\#endif
    \\    baked = mix(baked, dot(baked, vec3(0.3333)) * vec3(0.99, 0.99, 1.05), 0.78 * (1.0 - icy) * warmSun * smoothstep(0.0, 0.08, baked.g - baked.r));
    \\    baked.g = mix(baked.g, min(baked.g, dot(baked.rb, vec2(0.5)) + 0.015), warmSun);
    \\    baked *= mix(vec3(1.0), vec3(0.84, 0.98, 1.16), icy * warmSun);
    \\    vec4 grain = texture(groundDetail, vec2(dot(worldPos.xz, vec2(0.0461, 0.0287)), dot(worldPos.xz, vec2(-0.0287, 0.0461)))) - 0.5;
    \\    baked *= 1.0 + dot(grain, vec4(0.34, 0.26, 0.30, 0.22)) * smoothstep(18.0, 70.0, dist);
    \\#else
    \\    highp vec2 broad = vec2(dot(worldPos.xz, vec2(0.0461, 0.0287)), dot(worldPos.xz, vec2(-0.0287, 0.0461)));
    \\    highp vec2 broadX = dFdx(broad);
    \\    highp vec2 broadY = dFdy(broad);
    \\    if (dist > 18.0) {
    \\        vec4 grain = textureGrad(groundDetail, broad, broadX, broadY) - 0.5;
    \\        baked *= 1.0 + dot(grain, vec4(0.34, 0.26, 0.30, 0.22)) * smoothstep(18.0, 70.0, dist) * (1.0 - 0.6 * smoothstep(300.0, 1100.0, dist)) * (1.0 - 0.8 * smoothstep(0.92, 0.985, lit.a));
    \\    }
    \\#endif
    \\#endif
    \\#if defined(CLIFFS) && !defined(FAR_GROUND)
    \\    vec3 face = n;
    \\#ifdef CRAG
    \\#ifdef SNOWFIELD
    \\    if (face.y < 0.82 && icy < 0.99) baked = mix(crag(baked, face, dist), baked, icy);
    \\#else
    \\    if (face.y < 0.82) baked = crag(baked, face, dist);
    \\#endif
    \\#else
    \\    if (face.y < 0.82) baked = bedrock(baked, face, dist);
    \\#endif
    \\#endif
    \\#else
    \\#ifdef ISLE_TERRAIN
    \\    buv += (texture(groundDetail, worldPos.xz * 0.27 + worldPos.y * vec2(0.17, -0.11)).rg - 0.5) * (0.36 * groundXf.y);
    \\#else
    \\    vec2 fray = abs(fract(worldPos.zx * vec2(1.93, 2.27) + worldPos.yx * 0.57) - 0.5);
    \\    fray += abs(fract(fray * 4.1 + fray.yx * vec2(2.3, -2.9)) - 0.5);
    \\    buv += (fray - 0.5) * (FRAY * groundXf.y);
    \\#endif
    \\#endif
    \\#else
    \\    highp vec2 suv = vec2(-worldPos.y, mix(worldPos.x * sign(n.z), -worldPos.z * sign(n.x), sideX));
    \\    highp vec2 puv = mix(worldPos.xz, suv, side);
    \\#ifdef PIT_SLOPES
    \\    puv = worldPos.xz - mix(vec2(0.0, sign(n.z)), vec2(sign(n.x), 0.0), step(an.z + 0.2 * sin(worldPos.y * 5.0 + worldPos.x * 3.0), an.x)) * (min(worldPos.y, 0.0) * 0.6 * step(n.y, 0.86));
    \\#endif
    \\#endif
    \\    // Filtering a packed layer ID with its neighbours selects unrelated materials.
    \\    // The phone loads groundCode on its own with nearest filtering.
    \\#ifdef PICKED_GROUND
    \\    float code = picked;
    \\#elif defined(RUNTIME_GROUND) || !defined(GL_ES)
    \\#ifdef RUNTIME_GROUND
    \\    highp ivec2 size = textureSize(groundLit, 0);
    \\#else
    \\    highp ivec2 size = textureSize(groundCode, 0);
    \\#endif
    \\#ifdef MAP_DRY
    \\    highp ivec2 cell = ivec2(clamp(buv * vec2(size), vec2(0.0), vec2(size - 1)));
    \\#else
    \\    highp ivec2 cell = clamp(ivec2(buv * vec2(size)), ivec2(0), size - 1);
    \\#endif
    \\#ifdef RUNTIME_GROUND
    \\    float code = texelFetch(groundLit, cell, 0).a * 255.0;
    \\#else
    \\    float code = dot(texelFetch(groundCode, cell, 0).ra, codePick.xw) * 255.0;
    \\#endif
    \\#else
    \\    float code = dot(texture(groundCode, buv).ra, codePick.xw) * 255.0;
    \\#endif
    \\    float l = floor(code * 0.0625 + 0.02);
    \\    float w = clamp((code - l * 16.0) * (1.0 / 15.0), 0.0, 1.0);
    \\#ifdef NO_PAVEMENT
    \\    if (l > 13.5) l = 0.0;
    \\#endif
    \\#ifdef CLIFF_ROCK
    \\    if (n.y < terrainScree.y + 0.06) {
    \\        l = 0.0;
    \\        w = 1.0;
    \\    }
    \\    bool jagged = abs(l - terrainPick.w) < 0.5 || (l < 0.5 && (n.y > 0.5 || worldPos.y > 64.0 || worldPos.z < -640.0));
    \\    if (jagged) l = 0.0;
    \\    else if (l < 0.5) l = terrainPick.w;
    \\#endif
    \\#ifdef BIG_GROUND
    \\#ifdef CLEAN_ROAD
    \\    // The wet sand is dark enough to be classified as a different
    \\    // material. Keep its dry grain scale across the tidal band.
    \\    if (worldPos.y < 1.55 && n.y > 0.94 && l < 13.5 && baked.r > (sunLight.b > sunLight.r ? 0.5 : 1.10) * baked.b) l = terrainPick.z;
    \\#endif
    \\    w *= l < 13.5 && abs(l - terrainPick.z) < 0.5 ? 1.0 - smoothstep(6.0, 38.0, dist) : 1.0 - smoothstep(38.0, 89.0, dist);
    \\#endif
    \\#if defined(STRATA) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    highp vec3 surfaceX = dFdx(worldPos);
    \\    highp vec3 surfaceY = dFdy(worldPos);
    \\    highp vec2 stepX = surfaceX.xz;
    \\    highp vec2 stepY = surfaceY.xz;
    \\    float px = max(min(length(surfaceX), length(surfaceY)), 0.0005);
    \\    float spread = sqrt(max(length(stepX), px) * max(length(stepY), px));
    \\    float day = 1.0 - smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\    float dry = day * (1.0 - RAIN_AMOUNT);
    \\    float scarp = 0.0;
    \\    float scree = 0.0;
    \\    float strand = 0.0;
    \\    float ridge = 0.0;
    \\    {
    \\        highp vec2 reach = vec2(2.3, 0.9) * groundXf.y;
    \\        highp vec2 pool = worldPos.xz - vec2(-58.0, 57.0);
    \\        highp float turn = atan(pool.y, pool.x);
    \\        highp float away = length(pool);
    \\        float rim = away - 10.5 - 1.8 * sin(2.0 * turn + 0.6) - 1.1 * sin(3.0 * turn - 1.0);
    \\        strand = (1.0 - smoothstep(2.6, 6.0, rim)) * smoothstep(-7.0, -2.0, rim);
    \\        if (strand > 0.0) {
    \\            highp vec2 out2 = pool / max(away, 0.1) * groundXf.y;
    \\            vec3 bank = 0.5 * (textureLod(groundLit, buv + out2 * (6.5 - min(rim, 3.0)), 0.0).rgb + textureLod(groundLit, buv + out2 * (9.0 - min(rim, 3.0)), 0.0).rgb);
    \\            baked = mix(baked, max(baked, bank * 0.97), strand);
    \\        }
    \\        float lum = dot(baked, vec3(0.3, 0.59, 0.11));
    \\        scarp = smoothstep(mix(0.70, 0.80, smoothstep(4.0, 7.0, worldPos.y)), mix(0.56, 0.69, smoothstep(4.0, 7.0, worldPos.y)), n.y);
    \\        scree = smoothstep(0.93, 0.84, n.y) * (1.0 - scarp);
    \\        float rusty = smoothstep(0.04, 0.16, baked.r - baked.b * 0.95) ;
    \\        if (scarp + scree > 0.0) {
    \\            vec3 calm = 0.25 * (textureLod(groundLit, buv + reach, 0.0).rgb + textureLod(groundLit, buv - reach, 0.0).rgb + textureLod(groundLit, buv + vec2(-reach.y, reach.x), 0.0).rgb + textureLod(groundLit, buv + vec2(reach.y, -reach.x), 0.0).rgb);
    \\            float even = mix(lum, dot(calm, vec3(0.3, 0.59, 0.11)), 0.42);
    \\            vec3 warmth = calm / max(dot(calm, vec3(0.3, 0.59, 0.11)), 0.02);
    \\            warmth = mix(vec3(1.0), warmth / vec3(1.23, 0.955, 0.75), 0.75);
    \\            if (scarp > 0.0) {
    \\                highp float along = atan(worldPos.z, worldPos.x) * 82.0;
    \\                float brink = worldPos.y - 8.6 - 2.6 * sin(along * 0.043 + 0.8) - 1.3 * sin(along * 0.149);
    \\                float ledge = smoothstep(-1.65, 1.65, brink + (swell(vec2(along * 0.4, worldPos.y * 0.5)).x - 0.5) * 2.0);
    \\                vec4 rock = ledge < 1.0 ? faced(vec3(worldPos.x, worldPos.y + 0.12 * max(abs(worldPos.x), abs(worldPos.z)), worldPos.z), n, px, 0.0) : vec4(0.0);
    \\                if (ledge > 0.0) rock = mix(rock, faced(worldPos, n, px, 1.0) * vec4(1.05, 1.05, 1.05, 1.0), ledge);
    \\                // Keep the photographic grain and its normal response on the
    \\                // steep walls. The old path faded both out on the cliff.
    \\                highp vec2 faceUV = vec2(along * 0.125, -worldPos.y * 0.17);
    \\                highp vec2 tangent = vec2(-worldPos.z, worldPos.x) * (10.25 / max(dot(worldPos.xz, worldPos.xz), 1.0));
    \\                highp vec2 faceX = vec2(dot(tangent, stepX), -surfaceX.y * 0.17);
    \\                highp vec2 faceY = vec2(dot(tangent, stepY), -surfaceY.y * 0.17);
    \\                vec3 faceColor = textureGrad(terrainLib, vec3(faceUV, 0.0), faceX, faceY).rgb * terrainInvMean[0].rgb;
    \\                vec2 tilt = textureGrad(terrainLib, vec3(faceUV, 1.0), faceX, faceY).rg * 2.0 - 1.0;
    \\                vec3 rake = vec3(-n.z * tilt.x, -tilt.y, n.x * tilt.x);
    \\                float lightShift = dot(normalize(n + rake * 0.42) - n, sunDir);
    \\                vec3 detail = clamp(mix(vec3(1.0), faceColor, 0.66), 0.65, 1.30);
    \\                detail *= 1.0 + clamp(lightShift * 0.62, -0.16, 0.16);
    \\                baked = mix(baked, rock.rgb * warmth * (rock.a * 0.78 + 0.22) * even * 1.52 * detail, scarp);
    \\            }
    \\            vec3 talus = mix(vec3(0.700, 0.575, 0.490), vec3(0.765, 0.655, 0.575), swell(worldPos.xz * 0.31).x) * (0.86 + 0.28 * swell(worldPos.xz * vec2(1.3, 1.7)).x);
    \\            baked = mix(baked, talus * vec3(1.07, 1.01, 0.96) * warmth * even * 1.55, scree * 0.85);
    \\            w *= 1.0 - 0.85 * max(scarp, scree);
    \\        }
    \\        float level = 1.0 - max(scarp, scree);
    \\        lum = dot(baked, vec3(0.3, 0.59, 0.11));
    \\        float shade = (1.0 - smoothstep(0.40, 0.56, lum)) * dry * level * smoothstep(0.08, 0.16, lum);
    \\        baked *= mix(1.0, (0.415 + (lum - 0.40) * 0.82) / max(lum, 0.08), shade);
    \\        baked = mix(baked, dot(baked, vec3(0.3, 0.59, 0.11)) * vec3(1.23, 0.955, 0.75), 0.62 * dry * level);
    \\        baked *= mix(vec3(1.0), mix(vec3(0.945, 0.950, 0.988), vec3(0.955, 1.02, 1.07), shade), dry * level);
    \\        float broad = (swell(worldPos.xz * 0.13).x - 0.5) * 0.085 + (swell(worldPos.xz * 0.47 + 5.0).x - 0.5) * 0.084 + (swell(worldPos.xz * 1.7 + 2.0).x - 0.5) * 0.072 * (1.0 - smoothstep(30.0, 80.0, dist));
    \\        baked *= 1.0 + broad * level * vec3(0.95, 1.0, 1.08);
    \\        if (dist < 70.0) {
    \\            bool street = worldPos.z < -46.0;
    \\            bool yard = !street && worldPos.x > -14.0 && worldPos.x < 4.0 && worldPos.z < 25.0;
    \\            if ((street && worldPos.z > -57.0 && worldPos.x > -52.0 && worldPos.x < 14.0) || yard) {
    \\                highp vec2 run = street ? worldPos.xz : worldPos.zx;
    \\                float lane = street ? run.y + 51.6 + 0.8 * sin(run.x * 0.075 + 1.0) : run.y + 5.0 + 1.5 * sin(run.x * 0.09);
    \\                lane += (swell(worldPos.xz * 0.6).x - 0.5) * 0.22;
    \\                float rut = min(abs(abs(lane + 1.25) - 0.78), abs(abs(lane - 1.35) - 0.78)) + (swell(worldPos.xz * 0.9 + 7.0).x - 0.5) * 0.10 + (swell(worldPos.xz * 6.1).x - 0.5) * 0.09;
    \\                float worn = (street ? smoothstep(-52.0, -45.0, run.x) * (1.0 - smoothstep(4.0, 14.0, run.x)) : 0.8 * smoothstep(-46.0, -40.0, run.x) * (1.0 - smoothstep(14.0, 24.0, run.x))) * (1.0 - smoothstep(35.0, 70.0, dist)) * level;
    \\                float torn = 0.25 + 0.75 * smoothstep(0.25, 0.65, swell(run * vec2(0.37, 1.3) + 2.0).x);
    \\                float soft = 0.11 + spread * 1.2;
    \\                float crumb = 0.35 + 1.3 * swell(worldPos.xz * 13.0).x;
    \\                ridge = worn * smoothstep(0.08, 0.15, rut) * (1.0 - smoothstep(0.19, 0.33, rut));
    \\                baked *= 1.0 + worn * (0.035 * (1.0 - smoothstep(0.22, 0.42, rut)) + torn * crumb * (0.07 * (1.0 - smoothstep(0.015, soft + 0.06, abs(rut - 0.18))) - 0.23 * (1.0 - smoothstep(0.015, soft, rut))));
    \\            }
    \\            if (!street && worldPos.x > -18.0 && worldPos.x < 15.0 && abs(worldPos.z) < 14.0) {
    \\                float path = abs(worldPos.z + 2.6 - 0.256 * worldPos.x + 0.9 * sin(worldPos.x * 0.21) + (swell(worldPos.xz * 0.8 + 9.0).x - 0.5) * 0.7);
    \\                float trod = smoothstep(-18.0, -14.0, worldPos.x) * (1.0 - smoothstep(10.0, 15.0, worldPos.x)) * level;
    \\                baked *= 1.0 + trod * (0.045 * (1.0 - smoothstep(0.30, 0.62, path)) - 0.075 * smoothstep(0.45, 0.68, path) * (1.0 - smoothstep(0.75, 1.5, path)) * (0.5 + swell(worldPos.xz * 5.0).x));
    \\                ridge = max(ridge, 0.6 * trod * smoothstep(0.55, 0.75, path) * (1.0 - smoothstep(0.85, 1.5, path)));
    \\            }
    \\        }
    \\        w *= mix(0.43, 0.0, smoothstep(13.0, 48.0, dist));
    \\        puv = worldPos.xz + worldPos.xz / max(length(worldPos.xz), 1.0) * worldPos.y * 0.5;
    \\    }
    \\#endif
    \\#if defined(STRATA) && !defined(GL_ES) && defined(WEAK_CARD)
    \\    float scarp = smoothstep(0.88, 0.66, n.y);
    \\    if (scarp > 0.0) {
    \\        highp float along = atan(worldPos.z, worldPos.x) * 82.0;
    \\        highp float high = worldPos.y;
    \\        float near = 1.0 - smoothstep(5.0, 24.0, dist);
    \\        float drift = sin(along * 0.052 + 0.8) + 0.6 * sin(along * 0.131 + high * 0.09);
    \\        highp vec2 face = vec2(along + drift * 1.1 + high * 0.12, -high * 0.86 + drift * 0.8);
    \\        float brink = high - 9.5 - 2.6 * sin(along * 0.043 + 0.8) - 1.3 * sin(along * 0.149);
    \\        float rockA = texture(matLib, vec3(face * 0.074, 53.0)).r;
    \\        float paleA = texture(matLib, vec3(face * 0.074, 53.0 + 1.0)).r;
    \\        float ledge = smoothstep(-0.25, 0.25, brink + (rockA - 0.5) * 2.2);
    \\        float rockB = texture(matLib, vec3(face * 0.083, 53.0 + 2.0)).r;
    \\        float paleB = texture(matLib, vec3(face * 0.083, 53.0 + 3.0)).r;
    \\        float grit = texture(matLib, vec3(face * 0.31, 53.0 + 2.0 * ledge)).r - 0.5;
    \\        float dust = texture(matLib, vec3(face * 1.05, 24.0)).r - 0.5;
    \\        float form = mix(rockA, rockB, ledge) * 2.0;
    \\        float pale = mix(paleA, paleB, ledge);
    \\        float patchy = 0.5 + 0.5 * sin(along * 0.081 + 1.9) * sin(along * 0.033 + high * 0.05);
    \\        highp vec2 reach = vec2(2.3, 0.9) * groundXf.y;
    \\        vec3 calm = 0.25 * (textureLod(groundLit, buv + reach, 0.0).rgb + textureLod(groundLit, buv - reach, 0.0).rgb + textureLod(groundLit, buv + vec2(-reach.y, reach.x), 0.0).rgb + textureLod(groundLit, buv + vec2(reach.y, -reach.x), 0.0).rgb);
    \\        baked = mix(baked, calm, scarp * 0.85);
    \\        w = mix(w, 0.35, scarp);
    \\        float wall = scarp * smoothstep(0.06, 0.2, baked.r - baked.b * 0.9);
    \\        baked = mix(baked, dot(baked, vec3(0.3, 0.59, 0.11)) * vec3(1.36, 0.93, 0.78), wall * 0.7) * (1.0 - 0.38 * RAIN_AMOUNT * wall);
    \\        form = mix(1.0, max(form, 0.02), 0.72) * (1.0 + grit * 0.3 * near + dust * 0.12 * near);
    \\        baked *= mix(vec3(1.0), form * mix(vec3(1.06, 0.98, 0.95), vec3(1.10, 1.19, 1.24), pale * (0.35 + 0.65 * patchy)), wall);
    \\        baked = mix(baked, baked - max(baked - vec3(0.60, 0.46, 0.39), 0.0) * 0.6, wall);
    \\    }
    \\#endif
    \\#if defined(STRATA) && !defined(GL_ES) && defined(WEAK_CARD)
    \\    {
    \\        float lum = dot(baked, vec3(0.3, 0.59, 0.11));
    \\        float dim = (1.0 - smoothstep(0.30, 0.52, lum)) * smoothstep(0.7, 0.88, n.y);
    \\        baked *= mix(vec3(1.0), vec3(1.23, 1.25, 1.22), dim);
    \\        float soot = (1.0 - smoothstep(0.12, 0.25, lum)) * smoothstep(0.55, 0.8, n.y);
    \\        baked = mix(baked, vec3(0.285, 0.225, 0.19) * (0.72 + 1.6 * lum), soot * 0.72);
    \\    }
    \\#endif
    \\#if defined(TALL_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    {
    \\        float lum = dot(baked, vec3(0.3, 0.59, 0.11));
    \\        float steep = smoothstep(0.84, 0.62, n.y);
    \\        baked *= mix(vec3(1.0), vec3(1.30, 1.27, 1.26), steep * (1.0 - smoothstep(0.12, 0.34, lum)));
    \\        float sward = smoothstep(0.02, 0.08, baked.g - max(baked.r, baked.b)) * (1.0 - steep);
    \\        if (sward > 0.01) {
    \\            float meadow = swell(worldPos.xz * 0.085).x * 0.6 + swell(worldPos.xz * 0.43 + 9.1).x * 0.4;
    \\            baked *= mix(vec3(1.0), mix(vec3(0.97, 0.98, 0.95), vec3(1.12, 1.07, 0.96), smoothstep(0.32, 0.68, meadow)), sward);
    \\        }
    \\    }
    \\#endif
    \\#if defined(TALL_ROCK) && !defined(GL_ES) && defined(WEAK_CARD)
    \\    vec2 drift = texture(groundDetail, worldPos.xz * 0.0137 + worldPos.y * vec2(0.021, -0.013)).rg - 0.5;
    \\    float crag = smoothstep(.90, .66, n.y + drift.x * .7 + max(.6 - .2 * worldPos.y, .8 * (baked.g - baked.r)));
    \\    if (crag > 0.5 && l < 13.5) l = 0.0;
    \\#endif
    \\    highp vec2 tuv = puv * (l < 0.5 ? terrainLook.x : terrainLook.y);
    \\#ifdef ISLE_TERRAIN
    \\    vec3 faces = an * an;
    \\    faces *= faces;
    \\    faces *= faces;
    \\    faces /= dot(faces, vec3(1.0));
    \\    float scale = l < 0.5 ? terrainLook.x * 1.3 : terrainLook.y;
    \\    highp vec3 bank = worldPos * scale;
    \\    tuv = bank.xz;
    \\    highp vec3 dx = dFdx(worldPos) * scale;
    \\    highp vec3 dy = dFdy(worldPos) * scale;
    \\#endif
    \\#ifdef CLIFF_ROCK
    \\    if (abs(l - terrainPick.y) < 0.5) tuv = puv * 0.2;
    \\    if (jagged) tuv = puv * 0.083;
    \\    if (abs(l - terrainPick.w) < 0.5) tuv = puv * terrainLook.x;
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(FAR_GROUND)
    \\    float marked;
    \\    baked = strip(baked, buv, dist, marked);
    \\#endif
    \\#endif
    \\#if defined(TALL_ROCK) && !defined(GL_ES)
    \\    if (l < 0.5) tuv *= mix(vec2(1.0), vec2(0.9, 0.9), side);
    \\#endif
    \\    vec3 col;
    \\#ifndef NO_PAVEMENT
    \\    if (l > 13.5) {
    \\#ifdef PAVE_SCALE
    \\        highp vec2 turned = vec2(dot(worldPos.xz, vec2(0.81, 0.59)), dot(worldPos.xz, vec2(-0.59, 0.81)));
    \\        vec4 surface = vec4(0.0);
    \\        if (l < 14.5) {
    \\            surface.b = (texture(matLib, vec3(turned * 0.40, 31.0)).r - 0.5) * 2.3;
    \\        } else {
    \\            surface.b = (texture(matLib, vec3(turned * 0.54, 37.0)).r - 0.355) * 1.25 + (texture(matLib, vec3(worldPos.zx * 0.083, 37.0)).r - 0.355) * 0.95;
    \\        }
    \\        surface.a = surface.b * 1.6;
    \\#else
    \\        vec4 surface = texture(groundDetail, worldPos.xz * 0.42) - 0.5;
    \\#endif
    \\        float pd = mix(dot(surface.ga, vec2(0.24, 0.65)), surface.b * 1.06, 15.0 - l);
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(FAR_GROUND) && !defined(TERRAIN_BAKE)
    \\        if (dist < 19.0) {
    \\            vec2 paving = mat2(0.62, 0.35, -0.35, 0.62) * worldPos.xz;
    \\            float aggregate = texture(matLib, vec3(paving, 47.0)).r - 0.5;
    \\            pd += (aggregate * (l > 14.5 ? 0.88 : 0.42) - 0.18 * pd) * (1.0 - smoothstep(5.0, 19.0, dist));
    \\        }
    \\#endif
    \\        col = baked * (1.0 + pd * w * mix(0.95, 0.52, smoothstep(20.0, 140.0, dist)));
    \\#if (defined(CITY_ROAD) || defined(CLEAN_ROAD)) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\        if (l > 14.5) {
    \\            float wear = texture(matLib, vec3(worldPos.xz * vec2(0.0581, 0.0238), 48.0)).r;
    \\#ifdef BIG_GROUND
    \\            col *= 1.0 - 0.34 * smoothstep(0.66, 0.90, wear);
    \\#else
    \\            float hairline = 1.0 / max(0.0105, fwidth(wear) * 0.7);
    \\            col *= 1.0 - 0.5 * clamp(1.1 - (0.85 - wear) * hairline, 0.0, 1.0) * min(1.0, 0.06 * hairline);
    \\#endif
    \\            if (dist < 11.0) {
    \\                highp vec2 at = worldPos.xz * 48.0;
    \\                highp vec2 cell = floor(at);
    \\                highp float pick = fract(sin(dot(mod(cell, 512.0), vec2(12.9898, 78.233))) * 4375.85);
    \\                float off = length(vec2(at - cell) - 0.5 + vec2(pick - 0.8, 0.6 - pick) * 0.5);
    \\                float stone = step(0.8, pick) * (1.0 - smoothstep(0.2, 0.42, off)) * (1.0 - smoothstep(3.0, 11.0, dist));
    \\                float kind = fract(pick * 91.0);
    \\                vec3 mineral = kind < 0.3 ? vec3(1.35, 1.05, 0.85) : kind < 0.5 ? vec3(1.0, 1.12, 1.3) : vec3(1.3);
    \\                col = mix(col, (col + 0.05) * mineral * 1.15, stone * 0.65);
    \\            }
    \\        }
    \\#endif
    \\#if defined(PICKED_GROUND) && defined(PAVE_SCALE)
    \\        if (l < 14.5 && dist < 48.0) {
    \\            float joint = 1.0 - smoothstep(-0.58, -0.22, surface.b);
    \\            float wild = smoothstep(0.42, 0.62, crumbs(puv * 0.55) * 0.6 + crumbs(puv * 3.4) * 0.4);
    \\            float blade = crumbs(puv * 34.0) * 0.6 + crumbs(puv * 71.0) * 0.4;
    \\            vec3 green = mix(vec3(0.24, 0.29, 0.11), vec3(0.45, 0.46, 0.20), blade) * (0.45 + 0.9 * dot(baked, vec3(0.33)));
    \\            col = mix(col, green, joint * wild * 0.85 * (1.0 - smoothstep(26.0, 48.0, dist)));
    \\        }
    \\#endif
    \\    } else
    \\#endif
    \\#ifdef SNOWFIELD
    \\    if (l < 13.5 && (abs(l - terrainPick.w) < 0.5 || abs(l - terrainPick.x) < 0.5) && side < 0.5) {
    \\        float near = 1.0 - smoothstep(40.0, 170.0, dist);
    \\        float fine = 1.0 - smoothstep(16.0, 60.0, dist);
    \\        float crusty = smoothstep(-0.08, 0.13, grain.r * 0.7 + grain.b * 0.5 + (wide.b - 0.41) * 0.35);
    \\        float calm = clamp(0.72 + grain.g * 2.2, 0.35, 1.0);
    \\        float relief = (mix(close.r, close.g, crusty) - 0.5) * fine * 0.50 + (mix(wide.r, wide.g, crusty) - 0.5) * near * 0.62 * calm;
    \\        relief /= 1.0 + abs(relief) * 1.6;
    \\        vec3 snow = baked * (1.0 + relief * vec3(1.12, 0.84, 0.45)) * vec3(1.05, 1.09, 1.07);
    \\        if (abs(l - terrainPick.x) < 0.5) {
    \\            float vein = smoothstep(0.52, 0.86, wide.b) * near + smoothstep(0.58, 0.95, close.b) * 0.45 * fine;
    \\            vec3 ice = baked * (0.90 + (wide.b - 0.41) * 0.9 * near + (close.b - 0.41) * 0.35 * fine);
    \\            ice = mix(ice, vec3(0.80, 0.88, 0.92) * dot(baked, vec3(0.62)) + 0.08, min(vein, 1.0) * mix(0.35, 0.72, fine));
    \\            float skim = 1.0 - clamp(dot(normalize(viewPos - worldPos), n), 0.0, 1.0);
    \\            ice += fogColor * (skim * skim * skim * skim * 0.30);
    \\            float pale = dot(baked, vec3(0.3333));
    \\            float dust = max(smoothstep(0.04, 0.16, grain.r + relief * 0.35) * 0.5 * near, smoothstep(0.46, 0.66, pale + relief * 0.5));
    \\            snow = mix(ice, snow * mix(1.45, 1.0, smoothstep(0.40, 0.70, pale)), dust);
    \\        } else {
    \\            float thin = smoothstep(0.78, 0.55, dot(baked, vec3(0.3333)) + relief * 0.5) * smoothstep(0.78, 0.95, baked.r / max(baked.b, 0.01));
    \\            float bits = smoothstep(0.50, 0.62, close.a) * thin * fine;
    \\            snow = mix(snow, baked * mix(vec3(0.46, 0.45, 0.45), vec3(0.80, 0.66, 0.44), smoothstep(0.46, 0.54, wide.g)), bits * 0.85);
    \\        }
    \\        col = snow - max(snow - vec3(0.80, 0.83, 0.87), 0.0) * 0.62;
    \\    } else if (l < 13.5 && abs(l - terrainPick.z) < 0.5 && side < 0.5) {
    \\        float press = dot(texture(terrainLib, vec3(tuv, l)).rgb * terrainInvMean[int(l * 0.5)].rgb, vec3(0.3333));
    \\        float relief = (press - 1.0) * w + (wide.r - 0.5) * 0.5;
    \\        col = baked * (1.0 + clamp(relief, -0.6, 0.5) * vec3(1.05, 0.88, 0.60)) * vec3(0.98, 1.04, 1.03);
    \\    } else
    \\#endif
    \\    {
    \\        vec3 alb = texture(terrainLib, vec3(tuv, l)).rgb;
    \\#ifdef UNTILED
    \\#ifndef SWEPT
    \\        highp vec2 dxGround = dFdx(tuv);
    \\        highp vec2 dyGround = dFdy(tuv);
    \\#endif
    \\        bool loose = l > 0.5 && side < 0.5;
    \\#ifdef SWEPT
    \\        loose = loose && rush < 1.0;
    \\#if defined(SPARE) && !defined(ISLE_TERRAIN)
    \\        loose = loose && felt;
    \\#endif
    \\#endif
    \\        float shuffle = loose ? crumbs(puv * 0.23) * 6.0 : 0.0;
    \\#ifdef SWEPT
    \\        if (loose) alb = mix(untile(tuv, l, shuffle, dxGround, dyGround).rgb, alb, rush);
    \\#else
    \\        if (loose) alb = untile(tuv, l, shuffle, dxGround, dyGround).rgb;
    \\#endif
    \\#endif
    \\#if defined(STRATA) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\        highp vec2 other = vec2(dot(tuv, vec2(0.52, 0.61)), dot(tuv, vec2(-0.61, 0.52))) + 0.37;
    \\        float swap = smoothstep(0.40, 0.60, swell(puv * 0.43 + 3.0).x);
    \\        alb = mix(alb, texture(terrainLib, vec3(other, l)).rgb, swap);
    \\#endif
    \\        vec4 invMean = terrainInvMean[int(l * 0.5)];
    \\#if defined(CLIFF_ROCK) && defined(WEAK_CARD)
    \\        if (l > 0.5 && side < 0.5) alb *= mix(1.0, 1.0 / max(dot(textureLod(terrainLib, vec3(tuv, l), 7.0).rgb * invMean.rgb, vec3(0.3333)), 0.36), 0.85);
    \\#endif
    \\        float e = w * min(1.0, 4.78 - 4.5 * baked.g);
    \\#ifdef CRAG
    \\        e *= smoothstep(0.58, 0.82, n.y);
    \\#endif
    \\        float rocky = step(l, 0.5);
    \\#ifdef ISLE_TERRAIN
    \\        if (faces.y < 0.97) {
    \\            vec3 east = textureGrad(terrainLib, vec3(-bank.yz, l), -dx.yz, -dy.yz).rgb;
    \\            vec3 north = textureGrad(terrainLib, vec3(-bank.y, bank.x, l), vec2(-dx.y, dx.x), vec2(-dy.y, dy.x)).rgb;
    \\            alb = east * faces.x + alb * faces.y + north * faces.z;
    \\        }
    \\#endif
    \\        float keep = 0.65 * smoothstep(30.0, 130.0, dist) * rocky;
    \\        col = baked * mix(vec3(1.0), alb * invMean.rgb, e * invMean.w * (1.0 - keep));
    \\#if !defined(MOBILE_ENV) || !defined(RUNTIME_GROUND) || defined(NO_RAIN)
    \\        vec3 nt = texture(terrainLib, vec3(tuv, l + 1.0)).rgb;
    \\#ifdef UNTILED
    \\#ifdef SWEPT
    \\        if (loose) nt = mix(untile(tuv, l + 1.0, shuffle, dxGround, dyGround).rgb, nt, rush);
    \\#else
    \\        if (loose) nt = untile(tuv, l + 1.0, shuffle, dxGround, dyGround).rgb;
    \\#endif
    \\#endif
    \\        vec2 nm = (nt.rg * 2.0 - 1.0) * mix(terrainNormal.y, terrainNormal.x, rocky) * e;
    \\        vec3 lean = side < 0.5 ? vec3(nm.x, 0.0, -nm.y) : sideX > 0.5 ? vec3(0.0, -nm.x, nm.y * sign(n.x)) : vec3(-nm.y * sign(n.z), -nm.x, 0.0);
    \\#ifdef ISLE_TERRAIN
    \\        lean = vec3(nm.x, 0.0, -nm.y);
    \\        if (faces.y < 0.97) {
    \\            vec3 east = textureGrad(terrainLib, vec3(-bank.yz, l + 1.0), -dx.yz, -dy.yz).rgb;
    \\            vec3 north = textureGrad(terrainLib, vec3(-bank.y, bank.x, l + 1.0), vec2(-dx.y, dx.x), vec2(-dy.y, dy.x)).rgb;
    \\            vec3 lateral = vec3(0.0, -east.r * 2.0 + 1.0, east.g * 2.0 - 1.0) * faces.x + vec3(1.0 - north.g * 2.0, 1.0 - north.r * 2.0, 0.0) * faces.z;
    \\            lean = lean * faces.y + lateral * mix(terrainNormal.y, terrainNormal.x, rocky) * e;
    \\            nt.b = dot(vec3(east.b, nt.b, north.b), faces);
    \\        }
    \\#endif
    \\        float lit0 = dot(n, sunDir);
    \\        float lit1 = dot(normalize(n + lean), sunDir);
    \\        float shade = 1.0 + clamp((lit1 - lit0) * 0.8, -clamp(lit0, 0.0, 0.5), 0.5);
    \\        col *= mix(1.0, nt.b, 0.5 * e) * shade;
    \\#ifdef ISLE_TERRAIN
    \\        if (abs(l - terrainPick.x) < 0.5) {
    \\            float sun = smoothstep(0.55, 0.93, sunLight.r / max(sunLight.b, 0.01));
    \\            vec3 broad = texture(terrainLib, vec3(worldPos.zx * 0.053 + 0.39, l), 2.0).rgb;
    \\            float dry = texture(groundDetail, worldPos.xz * 0.0137 + 0.21).g * 0.6 + texture(groundDetail, worldPos.zx * 0.071).r * 0.4;
    \\            float pale = clamp(smoothstep(0.34, 0.57, broad.r + 0.4 * (alb.r - alb.g) + 0.12 * (alb.g - 0.4)) + smoothstep(0.43, 0.60, dry + 0.7 * (alb.r - alb.g + 0.05)) * 0.85, 0.0, 1.0);
    \\            float value = dot(col, vec3(0.3, 0.59, 0.11));
    \\            vec3 growth = value * mix(vec3(0.80, 0.92, 0.42), vec3(1.22, 1.06, 0.66), pale);
    \\            col = mix(col, growth, 0.87 * sun);
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\        } else if (abs(l - terrainPick.z) < 0.5 && n.y < 0.96 && dist < 12.0) {
    \\            float toe = (1.0 - smoothstep(0.70, 0.96, n.y)) * smoothstep(0.43, 0.68, n.y) * (1.0 - smoothstep(6.0, 12.0, dist));
    \\            vec3 chips = stones((worldPos.xz - worldPos.y * vec2(0.28, 0.19)) * 12.1, 0.22, sunDir);
    \\            vec3 stone = mix(col, dot(col, vec3(0.3, 0.59, 0.11)) * vec3(1.07, 1.02, 0.98) * (0.68 + 0.48 * chips.z), chips.x);
    \\            col = mix(col, stone * chips.y, toe * 0.65);
    \\#endif
    \\        }
    \\#endif
    \\#if defined(CITY_ROAD) && !defined(SOD) && !defined(GL_ES) && !defined(WEAK_CARD) && !defined(TERRAIN_BAKE) && !defined(PLAIN_SURFACE) && !defined(FAR_GROUND)
    \\        if (abs(l - terrainPick.x) < 0.5 && dist < 42.0) {
    \\            float lawn = smoothstep(0.0, 0.045, baked.g - max(baked.r * 0.98, baked.b)) * smoothstep(0.62, 0.8, n.y) * (1.0 - smoothstep(12.0, 42.0, dist));
    \\            vec3 stems = alb * invMean.rgb;
    \\            float straw = smoothstep(0.06, 0.48, stems.r - stems.g + 0.42 * (stems.g - 1.0));
    \\            float value = dot(col, vec3(0.3, 0.59, 0.11));
    \\            vec3 grass = mix(col * vec3(0.91, 0.94, 1.05), value * mix(vec3(0.84, 0.99, 0.65), vec3(1.23, 1.01, 0.60), straw), 0.24 + 0.47 * straw);
    \\            col = mix(col, grass * clamp(1.0 + (shade - 1.0) * 0.36 + (nt.b - 1.0) * 0.27, 0.77, 1.13), lawn);
    \\        }
    \\#endif
    \\#endif
    \\#ifndef BAKED_NO_PEBBLES
    \\        if (terrainEven.y > 0.0) {
    \\            float pf = (1.0 - smoothstep(12.0, 45.0, dist)) * (1.0 - rocky) * step(0.5, abs(l - terrainPick.x)) * terrainEven.y;
    \\            vec4 pn = texture(groundDetail, puv * 2.3 + vec2(0.37, 0.71));
    \\            col *= 1.0 - smoothstep(0.66, 0.74, pn.b) * pf * mix(0.32, -0.12, smoothstep(0.66, 0.78, pn.a));
    \\        }
    \\#endif
    \\    }
    \\#if defined(TALL_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    if (l < 13.5 && (n.y < 0.93 || mountain() > 0.0)) col = woodland(col, baked, n, dist);
    \\#endif
    \\#if defined(TALL_ROCK) && !defined(GL_ES) && defined(WEAK_CARD)
    \\    if (l < 13.5) {
    \\        float value = dot(col, vec3(0.3, 0.59, 0.11));
    \\        float tone = clamp(value / max(dot(baked, vec3(0.3, 0.59, 0.11)), 0.03), 0.4, 1.8);
    \\        float sward = smoothstep(0.0, 0.05, baked.g - baked.r);
    \\        col = mix(col, mix(vec3(value), col, 0.95) * vec3(0.80, 0.82, 0.78), sward);
    \\        float depth = pow(clamp(dot(baked, vec3(0.3, 0.59, 0.11)) / 0.22, 0.30, 2.2), 0.62);
    \\        highp vec2 wall = vec2(-worldPos.y, worldPos.x + worldPos.z * 0.83 - worldPos.y * 0.17);
    \\        float slab = dot(texture(terrainLib, vec3(wall * vec2(0.0195, 0.0335), 0.0)).rgb * terrainInvMean[0].rgb, vec3(0.333));
    \\        float fine = mix(tone * tone, 1.0, 0.45 + 0.35 * smoothstep(15.0, 90.0, dist));
    \\        float damp = smoothstep(0.02, 0.16, texture(groundDetail, vec2(wall.y * 0.021, wall.x * 0.0011)).g - 0.5);
    \\        vec3 rock = mix(vec3(.105, .110, .112), vec3(.215, .217, .206), smoothstep(-.12, .16, drift.y)) * fine * mix(0.42, 1.40, smoothstep(0.5, 1.3, slab)) * (1.0 - 0.5 * damp) * depth;
    \\        float shelf = smoothstep(0.36, 0.54, n.y + drift.x * 1.5 + drift.y * 0.5 + (slab - 1.0) * 0.28);
    \\        rock = mix(rock, mix(vec3(0.070, 0.112, 0.038), vec3(0.185, 0.240, 0.076), smoothstep(-.12, .16, drift.x)) * (0.45 + 0.75 * tone) * depth, 1.0);
    \\        rock *= mix(vec3(1.0), vec3(0.58, 0.62, 0.68), clamp(RAIN_AMOUNT, 0.0, 1.0));
    \\        col = mix(col, rock, crag * (1.0 - 0.10 * sward));
    \\    }
    \\#endif
    \\#if !defined(GL_ES) && !defined(WEAK_CARD) && !defined(FAR_GROUND)
    \\    if (dist < 7.0) {
    \\        vec2 gritUv = mat2(1.54, -0.62, 0.62, 1.54) * worldPos.xz;
    \\        float grit = texture(matLib, vec3(gritUv, 45.0)).r - 0.5;
    \\        float fleck = texture(matLib, vec3(gritUv.yx * 0.44 + 0.23, 42.0)).r - 0.5;
    \\        float detailMix = l > 13.5 ? 1.0 : 0.52;
    \\        col *= 1.0 + clamp(grit * 0.78 + fleck * detailMix, -0.21, 0.21) * (1.0 - smoothstep(2.0, 7.0, dist));
    \\    }
    \\#endif
    \\#ifdef CLOSE_GRAIN
    \\    col = closeGrain(col, n, dist);
    \\#endif
    \\#if defined(CLIFF_ROCK) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    if (l < 13.5) col = cinders(col, baked, puv, dist, side > 0.5 ? 0.68 : 1.0);
    \\#ifndef FAR_GROUND
    \\    else col = tarmac(col, n, dist);
    \\    if (marked > 0.0) col = mix(col, baked * vec3(2.1, 2.07, 1.98) * (0.72 + 0.28 * clamp(col.g / max(baked.g, 0.02), 0.0, 1.6)), marked);
    \\#endif
    \\#endif
    \\#if defined(WET_SNOW) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD) && !defined(FAR_GROUND)
    \\    if (l < 0.5) {
    \\        float grey = dot(col, vec3(0.3333));
    \\        col = mix(vec3(grey), col, 0.8) * mix(0.66, 1.0, smoothstep(0.56, 0.72, grey)) * vec3(1.02, 1.0, 0.97);
    \\    }
    \\    float mud = smoothstep(0.035, 0.09, (baked.r - baked.b) / max(dot(baked, vec3(0.3333)), 0.05)) * (1.0 - smoothstep(0.4, 0.52, dot(baked, vec3(0.3333)))) * step(0.5, l);
    \\    col *= mix(vec3(1.0), vec3(0.96, 0.85, 0.76), mud);
    \\    {
    \\        float dim = dot(baked, vec3(0.3333));
    \\        highp vec2 pondward = worldPos.xz - vec2(56.0, -6.0);
    \\        float day = (1.0 - smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01)));
    \\        float soil = (1.0 - smoothstep(0.19, 0.35, dim)) * step(190.0, dot(pondward, pondward)) * step(0.5, l) * day * smoothstep(0.7, 0.86, n.y);
    \\        float clods = clamp(dot(col, vec3(0.3333)) / max(dim, 0.03), 0.5, 1.7);
    \\        col = mix(col, (0.11 + 0.62 * dim) * clods * vec3(1.08, 0.985, 0.93), soil * 0.9);
    \\        float glacier = day * smoothstep(0.09, 0.17, baked.g - baked.r) * smoothstep(58.0, 70.0, worldPos.z) * (1.0 - smoothstep(46.0, 56.0, abs(worldPos.x - 1.0))) * (1.0 - smoothstep(0.72, 0.88, n.y));
    \\        if (glacier > 0.01) {
    \\            highp vec2 wall = vec2(abs(n.x) > abs(n.z) ? worldPos.z : worldPos.x, worldPos.y);
    \\            float slab = swell(wall * vec2(0.16, 0.045)).x * 0.5 + swell(wall * vec2(0.47, 0.13) + 5.3).x * 0.3 + swell(wall * vec2(1.6, 0.5) + 2.1).x * 0.2;
    \\            vec3 stone = vec3(0.40, 0.395, 0.39) * (0.6 + 0.8 * swell(wall * vec2(2.6, 0.7) + 8.8).x);
    \\            vec3 cap = mix(vec3(0.60, 0.68, 0.82), vec3(0.80, 0.85, 0.93), swell(wall * vec2(0.8, 0.22) + 3.0).x);
    \\            col = mix(col, mix(stone, cap, smoothstep(0.43, 0.55, slab)) * (0.62 + 0.7 * dim), glacier);
    \\        }
    \\    }
    \\    col = slushRoad(col, baked, n, dist);
    \\    col = packedSnow(col, baked, n, dist);
    \\    col = stoneFace(col, n, dist);
    \\#endif
    \\#if defined(WET_SNOW) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && defined(WEAK_CARD) && !defined(FAR_GROUND)
    \\    {
    \\        float pale = dot(col, vec3(0.3333));
    \\        float warm = (col.r - col.b) / max(pale, 0.05);
    \\        float cold = smoothstep(0.34, 0.50, pale + 0.4 * max(col.b - col.r, 0.0)) * (1.0 - smoothstep(0.0, 0.07, warm));
    \\        vec2 crust = texture(groundDetail, worldPos.xz * 0.17).rg - 0.5;
    \\        vec2 grain = texture(groundDetail, worldPos.zx * 0.71 + 0.37).rg - 0.5;
    \\        float light = pale * 1.09 * (1.0 + clamp(crust.r * 0.24 + crust.g * 0.16 + (grain.r + grain.g) * 0.24, -0.11, 0.08) * (1.0 - smoothstep(25.0, 90.0, dist)));
    \\        vec3 powder = light * mix(vec3(0.89, 0.975, 1.135), vec3(0.975, 0.995, 1.03), smoothstep(0.38, 0.74, light));
    \\        float dirt = smoothstep(0.02, 0.12, warm) * smoothstep(0.7, 0.86, n.y);
    \\        col = mix(col * mix(vec3(1.0), vec3(0.64, 0.58, 0.53), dirt), powder, cold);
    \\    }
    \\#endif
    \\#if defined(STRATA) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    if (scarp < 0.99 && dist < 90.0) {
    \\        float loose = max(scree, strand);
    \\        vec3 bed = max(col, baked * 0.7);
    \\        highp vec2 rise = mix(worldPos.xz / max(length(worldPos.xz), 1.0), (worldPos.xz - vec2(-58.0, 57.0)) / max(length(worldPos.xz - vec2(-58.0, 57.0)), 1.0), strand);
    \\        highp vec2 lay = worldPos.xz + rise * worldPos.y * 0.5;
    \\        float herd = max(smoothstep(0.52, 0.76, swell(lay * 0.19 + 11.0).x * 0.6 + swell(lay * 0.71 + 4.0).x * 0.4), ridge * 1.3);
    \\        col *= 1.0 + (1.0 - scarp) * (micro(lay, spread, vec3(3.0, 17.0, 47.0), vec3(0.042, 0.064, 0.083)).x + micro(lay + 31.0, spread, vec3(29.0, 71.0, 113.0), vec3(0.055, 0.085, 0.09)).x);
    \\        for (int k = 0; k < 4; k++) {
    \\            float cell = k == 0 ? 1.15 : k == 1 ? 0.42 : k == 2 ? 0.155 : 0.058;
    \\            float crowd = k == 0 ? 0.12 * loose + 0.004 + 0.022 * herd : k == 1 ? mix(0.018 + 0.11 * herd, 0.24, loose) : k == 2 ? mix(0.055 + 0.23 * herd, 0.36, loose) : 0.13 + 0.24 * herd;
    \\            float seen = (1.0 - smoothstep(0.16, 0.46, spread / cell)) * (1.0 - scarp);
    \\            if (seen <= 0.0) break;
    \\            highp vec2 at = mat2(0.88, 0.47, -0.47, 0.88) * lay / cell + float(k) * 7.3;
    \\            vec3 rock = stones(at, crowd, vec3(mat2(0.88, 0.47, -0.47, 0.88) * sunDir.xz, sunDir.y).xzy);
    \\            rock.y = min(mix(1.0, rock.y, 1.0 - 0.6 * loose), 1.12);
    \\            vec3 tone = rock.z < 0.3 ? vec3(0.84, 0.77, 0.71) : rock.z < 0.60 ? vec3(1.08, 1.05, 1.01) : rock.z < 0.86 ? vec3(1.19, 1.18, 1.16) : vec3(0.92, 0.91, 0.91);
    \\            float shadow = mix(1.0, rock.y, 0.52 + 0.34 * smoothstep(0.35, 0.6, dot(baked, vec3(0.3333))));
    \\            col = mix(col, mix(col * shadow, bed * tone * rock.y, rock.x), seen);
    \\        }
    \\    }
    \\#endif
    \\#if defined(SOD) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    if (l < 13.5) {
    \\#ifdef TALL_ROCK
    \\        float peak = mountain();
    \\        if (peak < 1.0) col = mix(turfFloor(col, baked, n, worldPos.xz, l, dist), col, peak);
    \\#else
    \\        col = turfFloor(col, baked, n, worldPos.xz, l, dist);
    \\#endif
    \\    }
    \\#ifdef TALL_ROCK
    \\    if (sunLight.b > 1.09 * sunLight.r) {
    \\        float moon = smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\        float green = smoothstep(-0.01, 0.04, max(col.g - max(col.r, col.b), col.r * 0.7 - col.b));
    \\        vec3 cool = dot(col, vec3(0.30, 0.59, 0.11)) * vec3(0.68, 0.82, 1.0);
    \\        col = mix(col, cool, 0.75 * green * moon);
    \\    }
    \\#endif
    \\#endif
    \\#if !defined(TERRAIN_BAKE) && !defined(WET_SNOW) && !defined(GL_ES) && !defined(WEAK_CARD) && !defined(PLAIN_SURFACE) && !defined(FAR_GROUND)
    \\#ifdef BIG_GROUND
    \\    float turf = smoothstep(0.0, 0.05, baked.g - max(baked.r * 0.99, baked.b)) * smoothstep(0.7, 0.85, n.y) * (1.0 - smoothstep(48.0, 88.0, dist));
    \\    if (l < 13.5 && turf > 0.01) {
    \\        float meadow = swell(worldPos.xz * 0.09).x;
    \\        float clump = swell(worldPos.xz * 0.47 + 9.1).x;
    \\        float tuft = mix(swell(worldPos.xz * 2.3 + 3.7).x, 0.5, smoothstep(30.0, 90.0, dist));
    \\        float grain = clamp(dot(col - baked, vec3(0.30, 0.59, 0.11)) * 2.7, -0.32, 0.32);
    \\        float rich = smoothstep(0.32, 0.68, meadow * 0.45 + clump * 0.35 + tuft * 0.2);
    \\        float worn = smoothstep(0.50, 0.80, clump * 0.55 + tuft * 0.3 + (1.0 - meadow) * 0.15 + grain * 0.48);
    \\        vec3 grass = col * mix(vec3(1.08, 1.02, 1.04), vec3(0.74, 0.85, 0.89), rich);
    \\        vec3 tint = mix(vec3(0.83, 1.04, 0.64), vec3(1.20, 0.98, 0.66), worn);
    \\        grass = mix(grass, dot(grass, vec3(0.3, 0.59, 0.11)) * tint, 0.21 + 0.55 * worn);
    \\        col = mix(col, grass * (1.0 + 0.26 * grain), turf);
    \\    }
    \\#endif
    \\    if (dist < 18.0) {
    \\        float bare = 1.0 - smoothstep(0.0, 0.05, baked.g - max(baked.r * 0.99, baked.b));
    \\        if (bare > 0.01) {
    \\            bool level = n.y > 0.6;
    \\            highp vec2 mp = level ? worldPos.xz : (abs(n.x) > abs(n.z) ? worldPos.zy : worldPos.xy);
    \\            vec3 grit = micro(mp, dist * 0.0013, vec3(5.5, 21.0, 74.0), vec3(0.09, 0.13, 0.17));
    \\            #if defined(STRATA) && !defined(WEAK_CARD)
    \\            grit *= 0.30;
    \\            #endif
    \\            vec2 rake = level ? sunDir.xz : vec2(abs(n.x) > abs(n.z) ? sunDir.z : sunDir.x, sunDir.y);
    \\            col *= 1.0 + clamp(grit.x * 0.7 - dot(grit.yz, rake) * 0.55, -0.4, 0.34) * bare * (1.0 - smoothstep(10.0, 18.0, dist));
    \\        }
    \\    }
    \\#endif
    \\#if defined(TREELINE) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    col = heath(col, baked, n, dist);
    \\    float moonlit = smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\    col = mix(col, mix(col, dot(col, vec3(0.3, 0.59, 0.11)) * vec3(0.74, 0.88, 1.06), 0.62) * 0.86, moonlit);
    \\#endif
    \\#if defined(WEAK_CARD) && !defined(GL_ES) && !defined(TERRAIN_BAKE)
    \\    col *= mix(vec3(1.0), vec3(0.955, 0.945, 0.985), smoothstep(0.02, 0.10, (col.g - max(col.r * 0.95, col.b * 1.15)) / max(col.g, 0.01)));
    \\#endif
    \\#if defined(TREELINE) && !defined(GL_ES) && defined(WEAK_CARD) && !defined(TERRAIN_BAKE)
    \\    col *= mix(vec3(1.0), vec3(0.74, 0.92, 0.83), smoothstep(0.02, 0.14, 1.0 - n.y) * smoothstep(0.0, 0.05, col.r - col.b) * (1.0 - smoothstep(140.0, 260.0, dist)));
    \\#endif
    \\#if (defined(TREELINE) || defined(TALL_ROCK)) && !defined(GL_ES) && defined(WEAK_CARD)
    \\    float moonlit = smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\    float pallor = dot(col, vec3(0.3, 0.59, 0.11));
    \\    float glow = smoothstep(0.10, 0.24, col.r - col.b);
    \\    col = mix(col, mix(mix(col, pallor * vec3(0.72, 0.88, 1.10), 0.74) * 0.84, pallor * vec3(1.22, 0.98, 0.66) * 0.62, glow), moonlit);
    \\#endif
    \\#if defined(MUD_GROUND) && !defined(TERRAIN_BAKE) && !defined(GL_ES) && !defined(WEAK_CARD)
    \\    col = earthworks(col, baked, n, l, dist);
    \\#endif
    \\#if defined(ARENA_RIM) && !defined(TERRAIN_BAKE)
    \\    highp vec2 bankAt = worldPos.xz * (1.0 + 0.0038 * max(worldPos.y, 0.0));
    \\    highp vec2 bankDx = dFdx(bankAt);
    \\    highp vec2 bankDy = dFdy(bankAt);
    \\    float bankEdge = smoothstep(75.0, 83.0, max(abs(worldPos.x), abs(worldPos.z)));
    \\    if (bankEdge > 0.0) {
    \\        const highp mat2 crossGrain = mat2(0.8572, 0.5150, -0.5150, 0.8572);
    \\        highp vec2 across = crossGrain * bankAt;
    \\        highp vec2 acrossX = crossGrain * bankDx;
    \\        highp vec2 acrossY = crossGrain * bankDy;
    \\        vec3 cover = textureGrad(groundDetail, bankAt * 0.041, bankDx * 0.041, bankDy * 0.041).rgb - vec3(0.5, 0.5, 0.41);
    \\        vec3 stone = textureGrad(terrainLib, vec3(across * 0.083, 0.0), acrossX * 0.083, acrossY * 0.083).rgb * terrainInvMean[0].rgb;
    \\        float relief = dot(stone - 1.0, vec3(0.34, 0.52, 0.14));
    \\        float scar = smoothstep(0.12, 0.41, (1.0 - n.y) + cover.r * 0.68 - cover.b * 0.36 + relief * 0.26);
    \\        float brush = smoothstep(-0.10, 0.15, cover.g - cover.r * 0.6 + relief * 0.12);
    \\        float luma = dot(col, vec3(0.30, 0.59, 0.11));
    \\#ifdef MUD_GROUND
    \\        vec3 mineral = vec3(1.10, 0.98, 0.75);
    \\#else
    \\        vec3 mineral = vec3(1.00, 1.00, 0.87);
    \\#endif
    \\        vec3 slope = col * mix(vec3(1.05, 1.00, 0.94), vec3(0.65, 0.79, 0.81), brush);
    \\        slope = mix(slope, mineral * luma, scar * 0.76);
    \\        float contrast = relief * (0.42 + 0.34 * scar) + cover.r * 0.37 + cover.g * 0.19;
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\        vec2 tilt = (textureGrad(terrainLib, vec3(across * 0.083, 1.0), acrossX * 0.083, acrossY * 0.083).rg * 2.0 - 1.0) * crossGrain;
    \\        float facing = dot(normalize(n + vec3(tilt.x, 0.0, -tilt.y) * 0.70) - n, sunDir);
    \\        vec3 grit = textureGrad(terrainLib, vec3(bankAt * 0.22, terrainPick.x), bankDx * 0.22, bankDy * 0.22).rgb * terrainInvMean[int(terrainPick.x * 0.5)].rgb;
    \\        contrast += facing * 0.68 + dot(grit - 1.0, vec3(0.11, 0.19, 0.08)) * (1.0 - 0.68 * scar);
    \\#endif
    \\#if !defined(GL_ES) && !defined(WEAK_CARD)
    \\        bool flank = abs(n.x) > abs(n.z);
    \\        highp vec2 lay = flank ? vec2(worldPos.z, worldPos.y * 1.25 + abs(worldPos.x) * 0.7) : vec2(worldPos.x, worldPos.y * 1.25 + abs(worldPos.z) * 0.7);
    \\        highp vec3 stepX = dFdx(worldPos);
    \\        highp vec3 stepY = dFdy(worldPos);
    \\        highp vec2 layX = flank ? vec2(stepX.z, stepX.y * 1.25 + stepX.x * sign(worldPos.x) * 0.7) : vec2(stepX.x, stepX.y * 1.25 + stepX.z * sign(worldPos.z) * 0.7);
    \\        highp vec2 layY = flank ? vec2(stepY.z, stepY.y * 1.25 + stepY.x * sign(worldPos.x) * 0.7) : vec2(stepY.x, stepY.y * 1.25 + stepY.z * sign(worldPos.z) * 0.7);
    \\        const highp vec2 tall = vec2(0.19, 0.095);
    \\        const highp vec2 thin = vec2(0.61, 0.27);
    \\        vec3 tuft = textureGrad(groundDetail, lay * tall, layX * tall * 0.6, layY * tall * 0.6).rgb - vec3(0.5, 0.5, 0.41);
    \\        vec3 blade = textureGrad(groundDetail, lay * thin + 0.37, layX * thin * 0.6, layY * thin * 0.6).rgb - vec3(0.5, 0.5, 0.41);
    \\        vec3 patch_ = textureGrad(groundDetail, lay.yx * 0.021 + 0.61, layX.yx * 0.021, layY.yx * 0.021).rgb - vec3(0.5, 0.5, 0.41);
    \\        float sward = (1.0 - 0.7 * scar) * (1.0 - smoothstep(0.90, 0.97, n.y) * 0.4);
    \\        float lush = smoothstep(-0.10, 0.12, patch_.g + tuft.g * 0.35);
    \\        slope *= mix(vec3(1.0), mix(vec3(1.16, 1.02, 0.74), vec3(0.72, 0.90, 0.66), lush), sward * 0.75);
    \\        contrast = contrast * 0.55 + (tuft.g * 1.5 + tuft.r * 0.9 + blade.g * 1.1 + blade.r * 0.6) * sward;
    \\#endif
    \\        col = mix(col, slope * clamp(1.0 + contrast, 0.45, 1.5), bankEdge);
    \\    }
    \\#endif
    \\#ifndef NO_CAST
    \\    col *= castShade(n, dist);
    \\#endif
    \\#if defined(BIG_GROUND) && !defined(TERRAIN_BAKE) && !defined(GL_ES)
    \\    float tinge = abs(sunLight.r - sunLight.b) / max(max(sunLight.r, sunLight.b), 0.01);
    \\    float calm = step(13.5, l) * 0.55 * smoothstep(0.22, 0.42, tinge);
    \\    col = mix(col, vec3(dot(col, vec3(0.2126, 0.7152, 0.0722))), calm);
    \\#endif
    \\#ifdef GROUND_PAGE
    \\    float mark = step(13.5, l) * w;
    \\#ifdef MUD_GROUND
    \\    mark = pageMark < 0.4 ? pageMark : 0.4 + 0.6 * mark;
    \\#endif
    \\#if defined(WET_SNOW) && !defined(WEAK_CARD)
    \\    if (slushy > 0.0) mark = -slushy;
    \\#endif
    \\    finalColor = vec4(clamp(col, 0.0, 1.0), 0.5 + 0.5 * mark);
    \\    return;
    \\#endif
    \\    // Rain and shoreline darkening affect the bed below the water sheet.
    \\    col = wetSurface(col, n, dist, step(13.5, l) * w, 1.0);
    \\#if defined(WET_SNOW) && !defined(TERRAIN_BAKE)
    \\    col = frozenPond(col, dist);
    \\#endif
    \\    // Baked terrain has unit roughness, so its grazing correction is zero.
    \\#ifndef MAP_DRY
    \\    if (sea.x > 0.5 && n.y > 0.7 && worldPos.y < sea.z) {
    \\        col = wetBank(col);
    \\    } else
    \\#endif
    \\    {
    \\        col = clamp(col, 0.0, 1.0);
    \\    }
    \\    finalColor = vec4(airFog(col, dist), 1.0);
    \\}
;

const swept_sweep =
    \\#if defined(BIG_GROUND) && !defined(FAR_GROUND)
    \\#define SWEPT
    \\vec4 swept(mediump sampler2DArray t, highp vec2 q, float slice, highp vec2 move, highp vec2 dx, highp vec2 dy) {
    \\    float run = length(move);
    \\    if (run < 1e-4) return textureGrad(t, vec3(q, slice), dx, dy);
    \\    highp vec2 along = move / run;
    \\    highp vec2 across = vec2(-along.y, along.x);
    \\    float thin = max(length(vec2(dot(across, dx), dot(across, dy))), 1e-5);
    \\    float own = length(vec2(dot(along, dx), dot(along, dy)));
    \\    float reach = max(own, min(run, thin * 48.0));
    \\    highp vec2 hop = along * reach * 0.25;
    \\    highp vec2 g1 = along * max(own, min(reach * 0.3, thin * 14.0));
    \\    highp vec2 g2 = across * thin;
    \\    vec4 sum = textureGrad(t, vec3(q - hop * 1.5, slice), g1, g2);
    \\    sum += textureGrad(t, vec3(q - hop * 0.5, slice), g1, g2);
    \\    sum += textureGrad(t, vec3(q + hop * 0.5, slice), g1, g2);
    \\    sum += textureGrad(t, vec3(q + hop * 1.5, slice), g1, g2);
    \\    return sum * 0.25;
    \\}
    \\#endif
    \\void main() {
    \\
;

const swept_small =
    \\#ifdef SWEPT
    \\    float small = (1.0 - smoothstep(9.0, 26.0, dist)) * (1.0 - smoothstep(0.2, 0.6, length(roadMotion)));
    \\#else
    \\    float small = 1.0 - smoothstep(9.0, 26.0, dist);
    \\#endif
    \\
;

const swept_albedo =
    \\#ifdef SWEPT
    \\        float rush = smoothstep(0.15, 0.6, length(roadMotion)) * (1.0 - side) * (1.0 - smoothstep(30.0, 60.0, dist));
    \\        highp vec2 move = roadMotion * 1.3 * (l < 0.5 ? terrainLook.x : terrainLook.y);
    \\        // Keep gradients outside the weight branches. At either endpoint
    \\        // the swept or de-tiled pair can replace the regular sample entirely.
    \\        highp vec2 dxGround = dFdx(tuv);
    \\        highp vec2 dyGround = dFdy(tuv);
    \\#if defined(SPARE) && !defined(ISLE_TERRAIN)
    \\#ifdef CRAG
    \\        bool felt = w > 0.0 && n.y > 0.58;
    \\#else
    \\        bool felt = w > 0.0;
    \\#endif
    \\        if (!felt) rush = 0.0;
    \\        bool regular = felt && rush < 1.0;
    \\#else
    \\        bool regular = rush < 1.0;
    \\#endif
    \\#ifdef UNTILED
    \\        regular = regular && (rush > 0.0 || l <= 0.5 || side >= 0.5);
    \\#endif
    \\        vec3 alb = regular ? textureGrad(terrainLib, vec3(tuv, l), dxGround, dyGround).rgb : vec3(0.0);
    \\        if (rush > 0.0) alb = mix(alb, swept(terrainLib, tuv, l, move, dxGround, dyGround).rgb, rush);
    \\#else
    \\        vec3 alb = texture(terrainLib, vec3(tuv, l)).rgb;
    \\#endif
    \\
;

const swept_even =
    \\#ifdef SWEPT
    \\        alb = max((alb - 1.0 / invMean.rgb) * (1.0 + 1.3 * rush) + 1.0 / invMean.rgb, 0.0);
    \\#endif
    \\        float e = w * min(1.0, 4.78 - 4.5 * baked.g);
    \\
;

const swept_normal =
    \\#ifdef SWEPT
    \\        vec3 nt = regular ? textureGrad(terrainLib, vec3(tuv, l + 1.0), dxGround, dyGround).rgb : vec3(0.0);
    \\        if (rush > 0.0) nt = mix(nt, swept(terrainLib, tuv, l + 1.0, move, dxGround, dyGround).rgb, rush);
    \\#else
    \\        vec3 nt = texture(terrainLib, vec3(tuv, l + 1.0)).rgb;
    \\#endif
    \\
;

const swept_close =
    \\#ifdef SWEPT
    \\        float close = (1.0 - smoothstep(22.0, 52.0, dist)) * (1.0 - smoothstep(0.15, 0.5, length(roadMotion)));
    \\#else
    \\        float close = 1.0 - smoothstep(22.0, 52.0, dist);
    \\#endif
    \\
;

const swept_hem =
    \\#ifdef SWEPT
    \\        hem = smoothstep(0.0, 0.05 + dist * 0.004 + 0.4 * smoothstep(0.15, 0.6, length(roadMotion)), best - next);
    \\#else
    \\        hem = smoothstep(0.0, 0.05 + dist * 0.004, best - next);
    \\#endif
    \\
;

const lit_fs_terrain_baked = if (assets.mobile) lit_fs_terrain_plain else blk: {
    @setEvalBranchQuota(4_000_000);

    var text: []const u8 = lit_fs_terrain_plain;

    text = replaceAll(text, "void main() {\n", swept_sweep);
    text = replaceAll(text, "            float small = 1.0 - smoothstep(9.0, 26.0, dist);\n", swept_small);
    text = replaceAll(text, "        float close = 1.0 - smoothstep(22.0, 52.0, dist);\n", swept_close);
    text = replaceAll(text, "        hem = smoothstep(0.0, 0.05 + dist * 0.004, best - next);\n", swept_hem);
    text = replaceAll(text, "        vec3 alb = texture(terrainLib, vec3(tuv, l)).rgb;\n", swept_albedo);
    text = replaceAll(text, "        float e = w * min(1.0, 4.78 - 4.5 * baked.g);\n", swept_even);
    text = replaceAll(text, "        vec3 nt = texture(terrainLib, vec3(tuv, l + 1.0)).rgb;\n", swept_normal);

    break :blk text ++ "";
};

const lit_fs_falls =
    \\#ifdef FALLS
    \\vec4 fallingWater(float dist, vec3 lit) {
    \\    lit = mix(lit, vec3(dot(lit, vec3(0.3333))), 0.5);
    \\    highp float t = sea.y;
    \\    float fade = worldNormal.z / sqrt(max(1.0 - worldNormal.z * worldNormal.z, 0.001));
    \\    float side = worldNormal.x / max(worldNormal.z, 0.05) * fade;
    \\    highp float drop = worldPos.y + dot(worldPos.xz, vec2(0.19, 0.23));
    \\    float seed = dot(worldPos.xz, vec2(0.011, -0.017));
    \\    float veil = texture(matLib, vec3(side * 0.13 + seed, drop * 0.013 + t * 0.085, WATER_SLOPE)).r;
    \\    float strand = texture(matLib, vec3(side * 0.42 - seed, drop * 0.024 + t * 0.17, WATER_SLOPE)).r;
    \\    float white = clamp((strand - 0.5) * 1.5 + (veil - 0.5) * 1.3 + 0.62, 0.0, 1.0);
    \\    float body = smoothstep(1.0, 0.45, abs(side) + (veil - 0.5) * 0.9 + (strand - 0.5) * 0.4);
    \\    vec3 c = mix(vec3(0.34, 0.45, 0.50), vec3(0.90, 0.94, 0.97), white) * lit;
    \\    return vec4(airFog(c, dist), body * mix(0.62, 0.97, white) * clamp((fade - 1.0) * 0.5, 0.0, 1.0));
    \\}
    \\#endif
    \\
;

const lit_fs_deep_sea = lit_fs_head ++ lit_fs_fog ++ lit_fs_sea ++ "\n" ++ lit_fs_falls ++ deepwater.fs;

const lit_fs_open_sea = lit_fs_head ++ lit_fs_fog ++ lit_fs_sea ++ "\n" ++ lit_fs_falls ++
    \\void main() {
    \\#ifdef FALLS
    \\    if (worldNormal.y < 0.5) {
    \\        finalColor = fallingWater(length(viewPos - worldPos), waterLight());
    \\        return;
    \\    }
    \\#endif
    \\    finalColor = seaSurface(length(viewPos - worldPos), waterLight());
    \\}
;

const lit_fs_molten = lit_fs_head ++ lit_fs_fog ++ lit_fs_sea ++ "\n" ++
    \\float crustAt(highp vec2 q) {
    \\    return texture(matLib, vec3(q, 31.0)).r;
    \\}
    \\void main() {
    \\    highp float dist = length(viewPos - worldPos);
    \\    float core = tint.r;
    \\    float steep = tint.g;
    \\    float pace = mix(0.15, 0.7, core) * (0.6 + 4.0 * steep);
    \\    highp float c0 = fract(sea.y * 0.04);
    \\    highp float c1 = fract(sea.y * 0.04 + 0.5);
    \\    highp vec2 q = uv * vec2(1.0, mix(1.0, 0.4, steep));
    \\    highp vec2 qa = q - vec2(0.0, pace * 25.0 * (c0 - 0.5));
    \\    highp vec2 qb = q - vec2(0.0, pace * 25.0 * (c1 - 0.5)) + 3.7;
    \\    float turn = abs(c0 * 2.0 - 1.0);
    \\    float plate = mix(crustAt(qa * 0.075), crustAt(qb * 0.075), turn);
    \\    float broad = mix(texture(matLib, vec3(qa * 0.019, 24.0)).r, texture(matLib, vec3(qb * 0.019, 24.0)).r, turn) - 0.5;
    \\    float crack = mix(1.0 - smoothstep(0.29, 0.435, plate + broad * 0.31), 0.17, smoothstep(50.0, 220.0, dist));
    \\    float skin = smoothstep(0.22, 0.66, 0.56 - core * 0.52 + broad * 2.2 - steep * 0.34);
    \\    float hot = mix(0.60 + 0.26 * core + broad * 0.9 + crack * 0.24 - (plate - 0.45) * 0.5, crack * (0.4 + 0.55 * core), skin);
    \\    hot *= smoothstep(0.0, 0.12, core);
    \\    vec3 crust = vec3(0.087, 0.082, 0.083) * waterLight() * (0.30 + 1.4 * plate + broad);
    \\    vec3 fire = vec3(0.86, 0.075, 0.01) * smoothstep(0.03, 0.36, hot) + vec3(0.16, 0.36, 0.025) * smoothstep(0.3, 0.72, hot) + vec3(0.0, 0.34, 0.16) * smoothstep(0.72, 1.05, hot);
    \\    vec3 c = mix(crust, fire, smoothstep(0.04, 0.27, hot));
    \\    finalColor = vec4(airFog(clamp(c, 0.0, 1.0), dist), 1.0);
    \\}
;

const crust_vs = replaceAll(replaceAll(replaceAll(lit_rigid_vs, "    vec4 p = vec4(vertexPosition, 1.0);\n    vec3 n = vertexNormal;\n", lavacrust.vs_move), "    uv = vertexTexCoord;\n", "    uv = spot;\n"), "void main() {\n", lavacrust.vs_head ++ "void main() {\n") ++ "";
const lit_fs_crust = lit_fs_head ++ lit_fs_fog ++ lit_fs_sea ++ "\n" ++ lavacrust.fs;

const baked_terrain = 7;
const dry_baked_terrain = 10;
const groundpages = @import("groundpages.zig");
const frontier_terrain = 2;
const frontier_baked_source = "#version 330\n#define GROUND_RECEIVER\n#define FRONTIER_RECEIVER" ++ lit_fs_head["#version 330".len..] ++ lit_fs_fog ++
    \\uniform sampler2D groundLit;
    \\void main() {
    \\    highp vec2 pos = (worldPos.xz + groundXf.x) * groundXf.y;
    \\    vec4 baked = texture(groundLit, vec2(pos.x, 1.0 - pos.y), -0.75);
    \\    vec3 color = baked.rgb;
    \\    highp float dist = length(viewPos - worldPos);
    \\#ifdef FRONTIER_BAKED_DETAIL
    \\    float nearDetail = 1.0 - smoothstep(35.0, 85.0, dist);
    \\    if (nearDetail > 0.0) {
    \\        vec3 n = normalize(worldNormal);
    \\        float rock = smoothstep(0.05, 0.25, 1.0 - n.y);
    \\        highp vec2 wall = vec2(abs(n.x) > abs(n.z) ? worldPos.z : worldPos.x, -worldPos.y);
    \\        float rockLayer = step(0.5, rock);
    \\        highp vec2 uv = rockLayer > 0.5 ? wall * terrainLook.x : worldPos.xz * terrainLook.y;
    \\        float layer = mix(terrainPick.y, 0.0, rockLayer);
    \\        vec3 meanColor = max(mix(terrainPickMean[1].rgb, terrainMean[0].rgb, rockLayer), vec3(0.05));
    \\        vec3 materialColor = texture(terrainLib, vec3(uv, layer)).rgb / meanColor;
    \\        float grain = dot(materialColor, vec3(0.2126, 0.7152, 0.0722));
    \\        vec3 grainFit = vec3(0.55, -0.24, 0.27) + vec3(0.45, -0.26, 0.13) * rockLayer;
    \\        color *= 1.0 + nearDetail * clamp((grain - 1.0) * grainFit.x, grainFit.y, grainFit.z);
    \\    }
    \\    color *= castShade(normalize(worldNormal), dist);
    \\#endif
    \\    if (RAIN_AMOUNT > 0.0) color = wetSurface(color, normalize(worldNormal), dist, 0.0, baked.a);
    \\    finalColor = vec4(airFog(color, dist), 1.0);
    \\}
;

// The variants share large, identical lighting and weather functions.
// Store the body once and insert only the defines when linking a program.
const terrain_variants = [_][]const u8{
    "#define LIT_TERRAIN\n#define TERRAIN_PLAIN\n#define TERRAIN_DRY\n",
    "#define LIT_TERRAIN\n#define TERRAIN_PLAIN\n",
    "#define LIT_TERRAIN\n",
    "#define LIT_TERRAIN\n#define TERRAIN_LEAN\n#define TERRAIN_PLAIN\n#define TERRAIN_DRY\n",
    "#define LIT_TERRAIN\n#define TERRAIN_LEAN\n#define TERRAIN_PLAIN\n",
    "#define LIT_TERRAIN\n#define TERRAIN_BAKE\n#define TERRAIN_LEAN\n#define TERRAIN_PLAIN\n#define TERRAIN_DRY\n",
    "#define LIT_TERRAIN\n#define TERRAIN_BAKE\n#define TERRAIN_LEAN\n#define TERRAIN_PLAIN\n",
    "",
    "#define LIT_TERRAIN\n#define TERRAIN_BAKE\n#define TERRAIN_PLAIN\n#define TERRAIN_DRY\n",
    "#define LIT_TERRAIN\n#define TERRAIN_BAKE\n#define TERRAIN_PLAIN\n",
    "#define MAP_DRY\n",
};

fn terrainShader(index: usize, defines: []const u8) rl.Shader {
    var buffer: [1024]u8 = undefined;
    const mud = switch (shared.terrain.current) {
        .construction => "#define MUD_GROUND\n#define PIT_SLOPES\n#define ARENA_RIM\n",
        .japan => "#define ARENA_RIM\n",
        .desert => "#define POROUS_SAND\n",
        .alpine => "#define WET_SNOW\n",
        .forest => "#define TALL_ROCK\n",
        .islands => "#define ISLE_TERRAIN\n",
        .forest_race => "#define TREELINE\n",
        .battle_volcano => "#define GRAZING_ROCK\n",
        else => "",
    };
    const firing = if (shared.maps.battle.current() != null) "#define FIRING_LIGHT\n" else "";
    const sod = if (assets.mobile or (shared.terrain.current != .forest and std.c.getenv("DF_SWARD") == null)) "" else switch (shared.terrain.current) {
        .forest => "#define SOD vec3(0.90, 0.89, 0.98)\n#define SOD_WHOLE 0.0\n",
        .japan => "#define SOD vec3(0.86, 0.87, 0.98)\n#define SOD_WHOLE 0.0\n",
        .islands => "#define SOD vec3(0.96, 0.95, 0.96)\n#define SOD_WHOLE 1.0\n",
        .construction, .battle_island, .battle_volcano => "#define SOD vec3(0.92, 0.92, 0.98)\n#define SOD_WHOLE 0.0\n",
        else => "",
    };
    const flags = std.fmt.bufPrint(&buffer, "{s}{s}{s}{s}{s}", .{ defines, mud, firing, sod, terrain_variants[index] }) catch unreachable;
    if (index == baked_terrain or index == dry_baked_terrain) return mapShader(lit_rigid_vs, lit_fs_terrain_baked, flags);
    return mapShader(lit_rigid_vs, lit_fs_terrain, flags);
}

const frontier_outside_terrain = terrain_variants.len;
const frontier_baking_terrain = terrain_variants.len + 1;
const frontier_baked_terrain = terrain_variants.len + 2;
const frontier_baked_detail_terrain = terrain_variants.len + 3;
const open_baked_terrain = terrain_variants.len + 4;
const open_dry_baked_terrain = terrain_variants.len + 5;
const open_sea = terrain_variants.len + 6;
const molten = terrain_variants.len + 7;
const page_terrain = terrain_variants.len + 8;
const terrain_program_count = terrain_variants.len + 9;
const lit_fs_prop_head = if (assets.mobile) "#version 330\n#define BAKED_PROPS" ++ lit_fs_head["#version 330".len..] else lit_fs_head;
const lit_fs_contact_spec = std.fmt.comptimePrint(
    "const highp vec2 contactOrigin = vec2({d}, {d});\n" ++
        "const highp vec2 contactSpan = vec2({d}, {d});\n" ++
        "const highp vec2 contactHeight = vec2({d}, {d});\n" ++
        "const float contactLayer = {d}.0;\n",
    .{ frontier.contact_origin[0], frontier.contact_origin[1], frontier.contact_span[0], frontier.contact_span[1], frontier.contact_height[0], frontier.contact_height[1], matlib.frontier_contact_height },
);

const lit_fs_contact_sample = lit_fs_contact_spec ++
    \\highp float rockGroundHeight(highp vec2 p) {
    \\    return contactHeight.x + textureLod(matLib, vec3(p, contactLayer), 0.0).r * contactHeight.y;
    \\}
    \\
;

// The sediment field repeats every 31.25 m. Fit three complete grit tiles
// inside it.
const film_size = 1408;
const film_fs =
    \\#version 330
    \\uniform mediump sampler2DArray matLib;
    \\out vec4 finalColor;
    \\void main() {
    \\    highp vec2 uv = gl_FragCoord.xy * (1.0 / 1408.0);
    \\    float film = textureLod(matLib, vec3(uv,44.0), 2.0).r;
    \\    float nearGrit = textureLod(matLib, vec3(uv.yx*3.0,44.0), 1.0).r;
    \\    highp vec2 cell = floor(uv * 128.0);
    \\    highp vec2 h = fract(cell * vec2(0.1031, 0.1130));
    \\    h += dot(h, h.yx + 19.19);
    \\    finalColor = vec4(film + (nearGrit-0.5)*0.49, nearGrit, 0.3 + 0.4 * fract((h.x + h.y) * h));
    \\}
;

const frontier_bank_size = 512;
const frontier_bank_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\void main() { gl_Position = mvp * vec4(vertexPosition, 1.0); }
;
const frontier_bank_fs =
    \\#version 330
    \\out vec4 finalColor;
    \\uniform sampler2D groundMap;
    \\uniform mediump sampler2DArray matLib;
    \\uniform highp vec3 groundXf;
    \\
++ lit_fs_contact_sample ++ lit_fs_frontier_sediment ++ std.fmt.comptimePrint(
    \\void main() {{
    \\    highp vec2 uv = gl_FragCoord.xy / {d}.0;
    \\    highp vec2 xz = contactOrigin + uv * contactSpan;
    \\    highp vec2 off = 1.0 / contactSpan;
    \\    highp float h = rockGroundHeight(uv);
    \\    highp float dx = rockGroundHeight(uv + vec2(off.x, 0.0)) - h;
    \\    highp float dz = rockGroundHeight(uv + vec2(0.0, off.y)) - h;
    \\    vec3 n = normalize(vec3(-dx, 1.0, -dz));
    \\    vec4 pigment = texture(groundMap, (xz + groundXf.x) * groundXf.y);
    \\    finalColor = vec4(frontierStudyGround(vec3(xz.x, h, xz.y), n, 0.0, pigment.rgb, false) * 0.5, pigment.a);
    \\}}
    \\
, .{frontier_bank_size});

const lit_fs_frontier_bank =
    \\uniform sampler2D frontierBank;
    \\
;

fn contactSource(comptime baked: bool) []const u8 {
    return
    \\    if (sedimentContact && groundXf.z > 0.5 && dist < 120.0) {
    \\        float foot = 0.0;
    \\        highp vec2 onGround = (worldPos.xz - contactOrigin) / contactSpan;
    \\        if (all(greaterThan(onGround, vec2(0.008))) && all(lessThan(onGround, vec2(0.992)))) {
    \\            highp float h = rockGroundHeight(onGround);
    \\            highp float gap = worldPos.y - h;
    \\            if (gap < 2.25) {
    \\                highp vec2 off = 1.0 / contactSpan;
    \\                highp float dx = rockGroundHeight(onGround + vec2(off.x, 0.0)) - h;
    \\                highp float dz = rockGroundHeight(onGround + vec2(0.0, off.y)) - h;
    \\                vec3 bankNormal = normalize(vec3(-dx, 1.0, -dz));
    \\
    ++ (if (baked)
        \\                vec4 pigment = texture(frontierBank, onGround);
        \\                vec3 bank = pigment.rgb * 2.0;
        \\
    else
        \\                vec4 pigment = texture(groundMap, (worldPos.xz + groundXf.x) * groundXf.y);
        \\                vec3 bank = frontierStudyGround(worldPos, bankNormal, dist, pigment.rgb, false);
        \\
    ) ++
        \\                foot = (1.0 - smoothstep(0.06, 0.51, gap)) * mix(0.22, 1.0, smoothstep(0.08, 0.52, abs(n.y)));
        \\                float coat = 0.76 * (1.0 - smoothstep(0.50, 2.25, gap));
        \\                vec3 luma = vec3(0.25, 0.62, 0.13);
        \\                vec3 matched = bank * (dot(base, luma) / max(dot(bank, luma), 0.08));
        \\                base = mix(mix(base, matched, coat), bank, foot);
        \\                n = normalize(mix(n, bankNormal, foot * 0.73));
        \\                bakedOcc = mix(1.0, min(pigment.a * groundFill.w + skyFill.w, 1.0), foot);
        \\            }
        \\        }
        \\        if (dist < 48.0) {
        \\            vec3 axis = abs(n);
        \\            highp vec2 mineralUV = axis.y > 0.58 ? worldPos.xz : vec2(axis.x > axis.z ? worldPos.z : worldPos.x, worldPos.y);
        \\            float faces = texture(matLib, vec3(mineralUV * 1.14, 24.0)).r - 0.5;
        \\            float grains = texture(matLib, vec3(mineralUV * 1.71, 45.0)).r - 0.5;
        \\            float exposed = (1.0 - foot) * (1.0 - smoothstep(15.0, 48.0, dist));
        \\            base *= 1.0 + exposed * (faces * 0.80 + grains * 0.34);
        \\            if (dist < 30.0) {
        \\                vec3 r1 = cross(dFdy(worldPos), n);
        \\                vec3 r2 = cross(n, dFdx(worldPos));
        \\                float det = dot(dFdx(worldPos), r1);
        \\                float relief = exposed * (faces * 0.007 + grains * 0.0014);
        \\                vec3 surface = abs(det) * n - sign(det) * (dFdx(relief) * r1 + dFdy(relief) * r2);
        \\                n = normalize(surface + n * 1e-6);
        \\            }
        \\        }
        \\    }
        \\
    ;
}

const prop_fixed = if (assets.mobile) "#version 330" else "#version 330\n#define PROP_FIXED";
const lit_fs_plain = prop_fixed ++ "\n#define PROP_SURFACE" ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_frontier_sediment ++ lit_fs_contact_sample ++ lit_fs_start ++ "\n" ++ lit_fs_post ++ lit_fs_layer ++ contactSource(false) ++ lit_fs_light;
const lit_fs_plain_eq = prop_fixed ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_post ++ lit_fs_layer ++ lit_fs_light;
const lit_fs_prop_cut =
    \\    if (texel.a * colDiffuse.a < 0.45 || !covered()) discard;
;
const lit_fs_plain_cut = prop_fixed ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ "\n" ++ prop_coverage_fs ++ lit_fs_start ++ "\n" ++ lit_fs_prop_cut ++ "\n" ++ lit_fs_post ++ lit_fs_layer ++ lit_fs_light;
const lit_fs_leaf_head = "#version 330\n#define LIT_LEAF\n#define HARD_STATIC" ++ static_grade_define ++ lit_fs_prop_head["#version 330".len..];
const lit_fs_leaf_layer =
    \\    if (layered > 0.5 && tint.a < 0.9393) {
    \\        float lay = floor(tint.a * 64.0 + 0.5);
    \\        float pairOf = lay * 0.5;
    \\        float sl = fract(pairOf) > 0.25 ? 31.5 + pairOf : pairOf;
    \\        vec3 m = vec3(texture(matLib, vec3(uv * uvScale, sl)).r * 2.0);
    \\        base *= max(1.0 + (m - 1.0) * (layered > 3.5 ? 0.85 : 0.6), vec3(0.0));
    \\    }
    \\
;
const lit_fs_leaf_eq = lit_fs_leaf_head ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ lit_fs_leaf_layer ++ lit_fs_normal ++ lit_fs_light;
const lit_fs_leaf_eq_flat = lit_fs_leaf_head ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ lit_fs_leaf_layer ++ lit_fs_light;
const lit_fs_leaf_cut_flat = lit_fs_leaf_head ++ lit_fs_fog ++ "\n" ++ prop_coverage_fs ++ lit_fs_start ++ "\n" ++ lit_fs_prop_cut ++ "\n" ++ lit_fs_surface ++ lit_fs_leaf_layer ++ lit_fs_light;
const prop_define = "#version 330\n#define LIT_PROP\n#define HARD_STATIC" ++ static_grade_define;
const lit_fs_prop_lean = prop_define ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ lit_fs_grain ++ lit_fs_leaf_layer ++ lit_fs_normal ++ lit_fs_light;
// Preserve the general material layering and coverage test during range fades.
// The regular scenery variants supply the matching weather and shadow defines.
const lit_fs_prop_fade = prop_define ++ lit_fs_plain_cut["#version 330".len..];
// Match the full fade shader's coverage and layer math for stationary
// meshes that have no normal texture. Neither normal reconstruction nor
// two-sided foliage lighting is used by these materials.
const lit_fs_prop_fade_flat = prop_define ++ "\n#define STATIC_PROP" ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ "\n" ++ prop_coverage_fs ++ lit_fs_start ++ "\n" ++ lit_fs_prop_cut ++ "\n" ++ lit_fs_surface ++ "\n" ++ lit_fs_layer ++ lit_fs_light;
const lit_fs_prop_static_head = "#version 330\n#define LIT_PROP\n#define HARD_STATIC\n#define STATIC_PROP" ++ static_grade_define ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ "\n";
// propShader routes flat and fading architecture to other programs.
const lit_fs_prop_static = "#version 330\n#define ARCH_NORMAL" ++ lit_fs_prop_static_head["#version 330".len..] ++ lit_fs_normal ++ lit_fs_layer ++ lit_fs_light;
const lit_fs_prop_flat = lit_fs_prop_static_head ++ lit_fs_layer ++ lit_fs_light;
const lit_fs_leaf_cut = lit_fs_leaf_head ++ lit_fs_fog ++ "\n" ++ prop_coverage_fs ++ lit_fs_start ++ "\n" ++ lit_fs_prop_cut ++ "\n" ++ lit_fs_surface ++ lit_fs_leaf_layer ++ lit_fs_normal ++ lit_fs_light;

// Only Forest Camp cutouts use this shader. depthLook supplies height
// fog on this course, even for palettes without aerial coefficients.
// Share the high-precision projection while retaining both distance guards.
const race_leaf_head = "#version 330\n#define RACE_LEAF" ++ lit_fs_leaf_head["#version 330".len..];
const lit_fs_leaf_diffuse =
    \\    vec3 a = toLinear(base);
    \\    vec3 sky = max(irrSH[0] + 0.30 * (irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z), vec3(0.0));
    \\    float ndl = dot(n, sunDir);
    \\    float sunlit = staticVary(dist);
    \\    float diffuse = clamp((ndl + 0.15) * (1.2 / 1.15), 0.0, 1.2);
    \\    highp float sunProjection = dot(worldPos - viewPos, sunDir);
    \\    float back = clamp(sunProjection / max(dist, 0.001), 0.0, 1.0);
    \\    back *= back;
    \\    vec3 direct = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x * sunlit;
    \\    vec3 color = a * (0.65 * sky + direct * (diffuse + a * ((0.08 * back * back + 0.05 * max(-ndl, 0.0)) / max(max(a.r, a.g), max(a.b, 1e-4)))));
    \\    finalColor = vec4(airFog(finish(color, 0.0), dist, back), 1.0);
    \\}
;
const lit_fs_leaf_diffuse_cut = race_leaf_head ++ lit_fs_fog ++ "\n" ++ prop_coverage_fs ++ lit_fs_start ++ "\n" ++ lit_fs_prop_cut ++ "\n" ++ lit_fs_surface ++ lit_fs_leaf_layer ++ lit_fs_leaf_diffuse;
const lit_fs_leaf_diffuse_eq = race_leaf_head ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ lit_fs_leaf_layer ++ lit_fs_leaf_diffuse;
pub var race_leaf_diffuse = assets.mobile;
pub var lean_leaf = assets.mobile;
const lean_leaf_mark = "#version 330\n#define LEAN_LEAF";
const lean_leaf_head = lean_leaf_mark ++
    \\
    \\uniform sampler2D texture0;
    \\uniform vec4 mapGrade;
    \\centroid in highp vec2 uv;
    \\in mediump vec3 leafLight;
    \\#ifndef NO_AIR_FOG
    \\in mediump vec4 leafAir;
    \\#endif
    \\out vec4 finalColor;
    \\
;
const lean_leaf_main =
    \\    vec3 c = texel.rgb * leafLight;
    \\    c = clamp(mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, mapGrade.y), 0.0, 1.0);
    \\    c = mix(c, c * c * (3.0 - 2.0 * c), mapGrade.x);
    \\    c = max(c - mapGrade.z, 0.0) / (1.0 - mapGrade.z);
    \\    float vivid = (max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))) / (max(c.r, max(c.g, c.b)) + 0.02);
    \\    float excess = max(vivid - 0.4, 0.0) / max(vivid, 0.01) * smoothstep(-0.02, 0.16, c.r - c.b) * mapGrade.w;
    \\    c = mix(c, vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), excess);
    \\#ifndef NO_AIR_FOG
    \\    c = mix(c, leafAir.rgb, leafAir.a);
    \\#endif
    \\    finalColor = vec4(c, 1.0);
    \\}
;
const lean_leaf_cut = lean_leaf_head ++ prop_coverage_fs ++ "void main() {\n    vec4 texel = texture(texture0, uv);\n    if (texel.a < 0.45 || !covered()) discard;\n" ++ lean_leaf_main;
const lean_leaf_solid = lean_leaf_head ++ "void main() {\n    vec4 texel = texture(texture0, uv);\n" ++ lean_leaf_main;

// These variants only see materials verified at load time. The coverage
// test and the original layered programs remain available for all fades.
const unlayered_define = "#version 330\n#define UNLAYERED_PROP";
const unlayered_leaf_head = unlayered_define ++ lit_fs_leaf_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ "\n";
const unlayered_leaf = unlayered_leaf_head ++ lit_fs_normal ++ lit_fs_light;
const unlayered_leaf_flat = unlayered_leaf_head ++ lit_fs_light;
const leaf_sources = [_][:0]const u8{
    lit_fs_leaf_cut,         lit_fs_leaf_eq,         lit_fs_leaf_cut_flat, lit_fs_leaf_eq_flat,
    lit_fs_leaf_diffuse_cut, lit_fs_leaf_diffuse_eq, unlayered_leaf,       unlayered_leaf_flat,
    lean_leaf_cut,           lean_leaf_solid,
};
const flora_define = "#version 330\n#define FLORA";
const flora_card_define = flora_define ++ "\n#define FLORA_CARD";
const flora_blade_define = flora_define ++ "\n#define FLORA_BLADE";
const flora_bark_define = flora_define ++ "\n#define FLORA_BARK";
const flora_vs_decl =
    \\flat out vec4 floraSeed;
    \\flat out highp float floraFoot;
    \\#ifdef FLORA_CARD
    \\uniform vec4 cardSpan;
    \\uniform float cardFrames;
    \\out highp vec4 cardAt;
    \\out highp vec2 cardLast;
    \\flat out vec3 cardMix;
    \\flat out ivec4 cardCell;
    \\flat out ivec2 cardCellLast;
    \\flat out vec4 cardTurn;
    \\vec3 cardDir(vec2 cell) {
    \\    vec2 e = cell / (cardFrames - 1.0) * 2.0 - 1.0;
    \\    vec2 p = vec2(e.x + e.y, e.x - e.y) * 0.5;
    \\    return normalize(vec3(p.x, 1.0 - abs(p.x) - abs(p.y), p.y));
    \\}
    \\vec2 cardSpot(vec2 cell, vec3 off) {
    \\    vec3 d = cardDir(cell);
    \\    vec3 side = d.y > 0.999 ? vec3(1.0, 0.0, 0.0) : normalize(cross(vec3(0.0, 1.0, 0.0), d));
    \\    return vec2(dot(off, side), dot(off, cross(d, side))) * 0.5 + 0.5;
    \\}
    \\#endif
    \\void main() {
    \\
;
const flora_vs_move =
    \\#ifdef FLORA_CARD
    \\    {
    \\        mat3 turn = mat3(instanceTransform);
    \\        float big = length(turn[1]);
    \\        vec3 mid = turn * cardSpan.xyz + instanceTransform[3].xyz;
    \\        vec3 eye = normalize(viewPos - mid);
    \\        vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), abs(eye.y) > 0.999 ? vec3(0.01, eye.y, 0.0) : eye));
    \\        vec3 off = side * vertexPosition.x + cross(eye, side) * vertexPosition.y;
    \\        wp = mid + off * cardSpan.w * big;
    \\        vec3 from = transpose(turn) * eye / big;
    \\        off = transpose(turn) * off / big;
    \\        from.y = max(from.y, 0.0);
    \\        vec2 p = from.xz / (abs(from.x) + abs(from.y) + abs(from.z));
    \\        vec2 spot = clamp(vec2(p.x + p.y, p.x - p.y) * 0.5 + 0.5, 0.0, 0.9999) * (cardFrames - 1.0);
    \\        vec2 a = floor(spot);
    \\        vec2 f = spot - a;
    \\        vec2 b = a + (f.x > f.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
    \\        vec2 c = a + 1.0;
    \\        cardMix = f.x > f.y ? vec3(1.0 - f.x, f.x - f.y, f.y) : vec3(1.0 - f.y, f.y - f.x, f.x);
    \\#ifdef THRIFT
    \\        cardMix = max(cardMix - 0.22, 0.0);
    \\        cardMix /= cardMix.x + cardMix.y + cardMix.z;
    \\#endif
    \\        cardAt = vec4(cardSpot(a, off), cardSpot(b, off));
    \\        cardLast = cardSpot(c, off);
    \\        cardCell = ivec4(a, b);
    \\        cardCellLast = ivec2(c);
    \\        cardTurn = vec4(turn[0].xz, turn[2].xz) / big;
    \\    }
    \\#elif defined(FLORA_BLADE)
    \\    {
    \\        vec3 root = (instanceTransform * vec4(vertexPosition.x, 0.0, vertexPosition.z, 1.0)).xyz;
    \\        float far = distance(viewPos, root);
    \\        float keep = clamp(pow(7.0 / max(far, 0.1), 1.15), 0.0, 1.0);
    \\        float grown = clamp((keep * 1.15 - vertexColor.r) / (0.15 * keep), 0.0, 1.0) * smoothstep(62.0, 44.0, far + 8.0 * vertexColor.g);
    \\        float tall = instanceTransform[1].y * vertexPosition.y * grown;
    \\        vec3 face = normalize(mat3(instanceTransform) * vertexNormal * vec3(1.0, 0.0, 1.0));
    \\        float gust = 0.35 + 0.065 * sin(swayTime * 0.56 + root.x * 0.21 + root.z * 0.17);
    \\        vec2 push = vec2(0.32, 0.20) * gust;
    \\        float t = vertexTexCoord.y;
    \\        float lean = vertexColor.a * 0.75;
    \\        vec2 bend = (face.xz * lean + push) * (t * t * tall);
    \\        wp = root + vec3(bend.x, tall * t * (1.0 - 0.28 * lean * t), bend.y);
    \\        wp += cross(face, vec3(0.0, 1.0, 0.0)) * (vertexTexCoord.x * min(pow(keep, -0.85), 7.0) * smoothstep(0.0, 0.25, grown));
    \\    }
    \\#else
    \\    if (instanceTransform[2].w > 0.0) {
    \\        float rest = distance(viewPos, instanceTransform[3].xyz) / instanceTransform[2].w;
    \\        float curl = clamp(length(wp.xz - instanceTransform[3].xz), 0.0, 1.0) * 0.25;
    \\        wp.y -= 0.16 * smoothstep(0.55 + curl, 0.78 + curl, rest);
    \\    }
    \\#ifndef FLORA_BARK
    \\    if (sway > 0.0) {
    \\        float phase = vertexColor.b * 6.2832 + instanceTransform[1].w * 40.0;
    \\        float rustle = sin(swayTime * 0.62 + phase) * vertexColor.g * vertexColor.g;
    \\        wp.xz += vec2(0.003, 0.0018) * (rustle * min(sway, 1.0));
    \\    }
    \\#endif
    \\#endif
    \\
;
const flora_vs_tint =
    \\    floraSeed = vec4(fract(instanceTransform[1].w * 7.13), fract(instanceTransform[1].w * 3.71), fract(instanceTransform[1].w * 13.7), instanceTransform[2].w > 0.0 ? -1.0 : instanceTransform[0].w);
    \\    floraFoot = instanceTransform[3].y;
    \\#ifdef FLORA_BLADE
    \\    {
    \\        float code = instanceTransform[1].w;
    \\        vec3 soil = vec3(mod(code, 256.0), mod(floor(code / 256.0), 256.0), floor(code / 65536.0)) / 255.0;
    \\        float t = vertexTexCoord.y;
    \\        vec3 face = normalize(mat3(instanceTransform) * vertexNormal * vec3(1.0, 0.0, 1.0));
    \\        tint = vec4(soil * mix(vec3(0.80, 0.86, 0.74), vec3(1.28, 1.26, 1.05), t) * (0.80 + 0.40 * vertexColor.b), mix(0.22, 1.0, t));
    \\        worldNormal = normalize(vec3(0.0, 1.0, 0.0) + face * (0.55 * vertexColor.a));
    \\    }
    \\#elif defined(FLORA_BARK)
    \\    tint = vec4(vertexColor.rgb * (0.84 + 0.32 * floraSeed.y), vertexColor.a);
    \\    if (vertexColor.r > 0.99) floraSeed.w = -1.0;
    \\#else
    \\    tint = vec4(mix(vec3(0.88, 0.94, 0.90), vec3(0.99, 1.01, 0.82), floraSeed.x * floraSeed.x) * (0.82 + 0.28 * floraSeed.y), vertexColor.r);
    \\    if (instanceTransform[2].w < 0.0) tint.rgb *= mix(vec3(0.72, 0.88, 1.02), vec3(1.30, 1.24, 0.82), -instanceTransform[2].w);
    \\#ifndef FLORA_CARD
    \\    tint.rgb *= 0.68 + 0.64 * vertexColor.a;
    \\#endif
    \\#endif
    \\    gl_Position = mvp * vec4(wp, 1.0);
    \\    return;
    \\
;
const flora_vs_body = replaceAll(replaceAll(replaceAll(lit_inst_vs, "void main() {\n", flora_vs_decl), "#ifndef WALL_VERTEX\n    if (sway > 0.0) {\n", flora_vs_move ++ "#ifndef WALL_VERTEX\n    if (sway > 0.0) {\n"), "    tint = vertexColor;\n", flora_vs_tint) ++ "";
const flora_vs = "#version 330\n#define LIT_LEAF\n#define FLORA" ++ flora_vs_body["#version 330".len..];
const flora_blade_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\in vec2 vertexTexCoord;
    \\in mat4 instanceTransform;
    \\uniform mat4 mvp;
    \\uniform vec3 viewPos;
    \\uniform float swayTime;
    \\uniform mat4 lightVP;
    \\uniform vec4 shadowBias;
    \\uniform mat4 dynVP;
    \\uniform vec4 dynBias;
    \\uniform vec4 dynRect;
    \\uniform vec4 shadowAtlas;
    \\uniform vec3 sunDir;
    \\uniform vec4 sunLight;
    \\uniform float fogDensity;
    \\uniform vec3 fogColor;
    \\uniform vec4 aerial;
    \\uniform vec4 skyResponse;
    \\uniform vec3 groundXf;
    \\uniform vec3 groundShade;
    \\uniform float staticShadow;
    \\uniform sampler2D texture0;
    \\uniform sampler2DShadow shadowMap;
    \\uniform sampler2DShadow dynMap;
    \\uniform vec4 bladePick;
    \\uniform vec4 bladeKeep;
    \\uniform highp vec4 grassContact;
    \\uniform vec4 bladeLook;
    \\uniform vec3 bladeTone;
    \\out vec3 hue;
    \\out vec2 across;
    \\out vec4 air;
    \\#ifdef THRIFT
    \\uniform sampler2D swellMips;
    \\float lump(vec2 p) {
    \\    return textureLod(swellMips, p * (1.0 / 64.0) + 0.5 / 512.0, 0.0).r;
    \\}
    \\#else
    \\float lump(vec2 p) {
    \\    vec2 c = floor(p);
    \\    vec2 f = p - c;
    \\    ivec2 i = ivec2(c);
    \\    uvec4 k = uvec4(ivec4(i.x, i.x + 1, i.x, i.x + 1)) * 374761393u + uvec4(ivec4(i.y, i.y, i.y + 1, i.y + 1)) * 668265263u;
    \\    k = (k ^ (k >> 13u)) * 1274126177u;
    \\    vec4 h = vec4((k ^ (k >> 16u)) & 1023u) / 1023.0;
    \\    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    \\    return mix(mix(h.x, h.y, u.x), mix(h.z, h.w, u.x), u.y);
    \\}
    \\#endif
    \\float sunAt(vec3 p) {
    \\    float s = 1.0;
    \\    if (staticShadow > 0.5) {
    \\        vec3 q = (lightVP * vec4(p + vec3(0.0, shadowBias.x, 0.0), 1.0)).xyz * 0.5 + 0.5 - vec3(0.0, 0.0, shadowBias.z);
    \\        vec2 rim = min(q.xy, 1.0 - q.xy);
    \\        if (min(rim.x, rim.y) > 0.0 && q.z < 1.0) s = mix(1.0, textureLod(shadowMap, q, 0.0), smoothstep(0.0, shadowBias.w, min(rim.x, rim.y)));
    \\    }
    \\    return s;
    \\}
    \\float castAt(vec3 p) {
    \\    if (dynBias.w < 0.5) return 1.0;
    \\    vec3 q = (dynVP * vec4(p + vec3(0.0, dynBias.x, 0.0), 1.0)).xyz * 0.5 + 0.5 - vec3(0.0, 0.0, dynBias.z);
    \\    vec2 rim = min(q.xy - dynRect.xy, dynRect.zw - q.xy);
    \\    if (min(rim.x, rim.y) <= 0.0 || q.z >= 1.0) return 1.0;
    \\    return textureLod(dynMap, vec3(q.x * shadowAtlas.x, q.y, q.z), 0.0);
    \\}
    \\void main() {
    \\    vec3 root = instanceTransform[0].xyz * vertexPosition.x + instanceTransform[2].xyz * vertexPosition.z + instanceTransform[3].xyz;
    \\    ivec2 spot = ivec2(clamp(floor((root.xz - instanceTransform[3].xz) * bladeLook.x + 2.0), 0.0, 3.0));
    \\    float far = distance(viewPos, root);
    \\    float keep = clamp(pow(bladeKeep.x / max(far, 0.1), bladeKeep.y), 0.0, 1.0);
    \\    float order = vertexColor.r;
    \\    float kind = vertexNormal.y;
    \\    float grown = clamp((keep * 1.15 - order) / (0.15 * keep), 0.0, 1.0) * (1.0 - smoothstep(bladeKeep.z * 0.62, bladeKeep.z, far + 5.0 * vertexColor.g));
    \\    if (((int(instanceTransform[2].w) >> (spot.y * 4 + spot.x)) & 1) == 0) grown = 0.0;
    \\    if (kind < 0.25 && vertexColor.g > instanceTransform[1].z) grown = 0.0;
    \\    if (kind > 0.25 && vertexColor.g > (kind > 0.6 ? instanceTransform[0].w : instanceTransform[1].x)) grown = 0.0;
    \\    grown *= smoothstep(0.10, 0.40, far);
    \\    if (grown <= 0.002) {
    \\        hue = vec3(0.0);
    \\        across = vec2(0.0);
    \\        air = vec4(0.0);
    \\        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    \\        return;
    \\    }
    \\    float away = smoothstep(9.0, 30.0, far);
    \\    float t = kind > 0.75 ? 1.0 : vertexTexCoord.y;
    \\    float tall = instanceTransform[1].y * vertexPosition.y * grown;
    \\    vec2 facing = normalize(instanceTransform[0].xz * vertexNormal.x + instanceTransform[2].xz * vertexNormal.z);
    \\    float gust = 0.35 + 0.065 * sin(swayTime * 0.56 + root.x * 0.21 + root.z * 0.17);
    \\    vec2 push = vec2(0.20, 0.13) * gust;
    \\    float lean = vertexColor.a * (kind > 0.25 ? 0.3 : 1.0);
    \\    float straighten = smoothstep(6.2, 7.4, far);
    \\    float arch = mix(t * t, t, straighten);
    \\    float curl = lean * (0.48 + 0.23 * vertexColor.b);
    \\    vec2 sweep = vec2(-facing.y, facing.x) * (vertexColor.b - 0.5);
    \\    vec2 bend = ((facing * lean + push) * arch + sweep * (0.82 * t * (t - arch))) * tall;
    \\    vec3 at = root + vec3(bend.x, tall * (t - curl * arch * t), bend.y);
    \\    if (grassContact.w > 0.0) {
    \\        highp vec3 delta = root - grassContact.xyz;
    \\        float weight = (1.0 - smoothstep(0.008, 0.157, dot(delta, delta))) * grassContact.w * t * t;
    \\        at.xz += delta.xz * (3.0 * tall * weight);
    \\        at.y -= tall * (0.40 * weight);
    \\    }
    \\    vec2 look = normalize(root.xz - viewPos.xz + vec2(1e-4));
    \\    vec2 flat2 = vec2(-look.y, look.x);
    \\    vec2 side = vec2(-facing.y, facing.x);
    \\    if (dot(side, flat2) < 0.0) side = -side;
    \\    side = normalize(mix(side, flat2, mix(0.35, 0.95, away)));
    \\    float wide = (1.0 + 0.07 * straighten) * min(pow(keep, -bladeKeep.w), 5.2) * smoothstep(0.0, 0.25, grown) * (1.0 + 0.9 * smoothstep(0.45, 1.0, (viewPos.y - root.y) / max(far, 0.1)));
    \\    vec2 uv = (root.xz + groundXf.x) * groundXf.y;
    \\    vec3 soil = textureLod(texture0, vec2(uv.x, 1.0 - uv.y), 0.0).rgb;
    \\    soil = mix(soil, dot(soil, vec3(1.0 / 3.0)) * vec3(1.0 + bladePick.z, 1.0, 1.0 - bladePick.z), bladePick.y);
    \\    float bright = dot(soil, vec3(0.3, 0.59, 0.11));
    \\    float meadow = lump(root.xz * 0.085) * 0.6 + lump(root.xz * 0.43 + 9.1) * 0.4;
    \\    if (bladeLook.w < 0.5) {
    \\        float value = dot(soil, vec3(0.3, 0.59, 0.11));
    \\        // Keep tawny patches along paths and the cool green of the
    \\        // shaded ground. Saturating both made every tip lime yellow.
    \\        soil = mix(soil, value * vec3(0.93, 1.04, 0.76), 0.36 + 0.32 * (1.0 - smoothstep(-0.02, 0.025, soil.g - soil.r)));
    \\        soil *= mix(vec3(0.89, 0.96, 1.02), vec3(1.14, 1.04, 0.88), smoothstep(0.32, 0.68, meadow));
    \\    } else if (bladeLook.w < 1.5) {
    \\        float wide2 = lump(root.xz * 0.09);
    \\        float heap = lump(root.xz * 0.47 + 9.1);
    \\        float tuft = lump(root.xz * 2.3 + 3.7);
    \\        soil *= mix(vec3(1.18, 1.10, 0.97), vec3(0.80, 0.90, 0.74), smoothstep(0.32, 0.68, wide2 * 0.45 + heap * 0.35 + tuft * 0.2));
    \\        float worn = smoothstep(0.60, 0.70, heap * 0.55 + tuft * 0.3 + (1.0 - wide2) * 0.15);
    \\        soil = mix(soil, dot(soil, vec3(0.3, 0.59, 0.11)) * vec3(1.42, 1.18, 0.82), worn * 0.55);
    \\    }
    \\    soil *= bladeTone;
    \\    float rich = smoothstep(0.40, 0.72, lump(root.xz * 1.35 + 4.7));
    \\    float sun = sunAt(root + vec3(0.0, 0.06 + 0.5 * tall * t, 0.0));
    \\    float veil = castAt(root + vec3(0.0, 0.05, 0.0));
    \\    vec3 dir = (root - viewPos) / max(far, 0.01);
    \\    if (kind > 0.75) {
    \\        vec3 eye = -dir;
    \\        vec3 face = normalize(vec3(eye.x * 0.7, 0.9, eye.z * 0.7));
    \\        vec3 right = normalize(cross(face, vec3(0.31, 0.2, 0.93)));
    \\        float head = 1.0 + 1.1 * smoothstep(6.0, 26.0, far);
    \\        at += (right * vertexTexCoord.x + cross(right, face) * (vertexTexCoord.y - 1.0)) * head * smoothstep(0.0, 0.5, grown);
    \\        if (kind > 1.25) at += face * 0.0008;
    \\        float level = clamp(bright / max(instanceTransform[1].w, 0.05), 0.12, 1.15);
    \\        vec3 petal = vertexColor.b > 0.82 ? vec3(0.98, 0.74, 0.13) : vec3(0.92, 0.91, 0.83);
    \\        hue = (kind > 1.25 ? vec3(0.97, 0.53, 0.065) : petal) * level * (0.72 + 0.22 * sun);
    \\        across = vec2(0.0);
    \\    } else {
    \\        at.xz += side * vertexTexCoord.x * wide * (1.0 - 0.86 * straighten * t);
    \\        float tilt = t * lean;
    \\        vec3 leaf = normalize(vec3(-facing.x, 0.13, -facing.y) * (1.0 - 2.35 * curl * arch) + vec3(0.0, 1.95 * tilt + 0.08, 0.0));
    \\        float hit = abs(dot(leaf, sunDir));
    \\        float light = mix(1.0, 0.74 + 0.52 * hit, sun * (1.0 - 0.6 * away));
    \\        float deep = mix(bladeLook.y + 0.12 * straighten, bladeLook.z, smoothstep(0.0, 0.85, t));
    \\        deep = mix(deep, 1.0, 0.75 * away);
    \\        vec3 paint = soil * mix(vec3(0.72, 0.84, 0.90), vec3(1.02, 0.95, 1.04), vertexColor.b) * mix(1.0, 0.80, rich) * (0.84 + 0.32 * fract(vertexColor.g * 7.3 + vertexColor.b * 3.1));
    \\        vec3 base = mix(vec3(0.74, 0.90, 1.00), vec3(0.93, 0.93, 0.76), vertexColor.b);
    \\        vec3 crown = mix(vec3(1.04, 1.20, 0.95), vec3(1.38, 1.19, 0.81), vertexColor.b);
    \\        paint *= mix(mix(base, crown, t), vec3(1.0), away);
    \\        float dry = kind > 0.25 ? float(kind < 0.6) : step(fract(vertexColor.g * 13.7 + vertexColor.a * 5.3), instanceTransform[1].x);
    \\        vec3 straw = mix(vec3(0.84, 0.88, 0.51), vec3(1.65, 1.37, 0.80), t);
    \\        paint = mix(paint, bright * straw * (0.82 + 0.38 * vertexColor.b), dry * 0.87);
    \\        float back = max(dot(dir, sunDir), 0.0);
    \\        back *= back;
    \\        paint += soil * vec3(0.85, 1.0, 0.40) * (back * sun * t * 0.45 * (1.0 - 0.5 * away));
    \\        hue = paint * deep * light;
    \\        float gloss = dot(leaf, normalize(sunDir - dir));
    \\        gloss *= gloss;
    \\        gloss *= gloss;
    \\        hue += bright * vec3(0.93, 0.95, 0.82) * (gloss * gloss * sun * t * (1.0 - away) * 0.38);
    \\        across = vec2(sign(vertexTexCoord.x), (1.0 - away) * (0.38 + 0.62 * sun) * dot(side, sunDir.xz));
    \\    }
    \\    float wet = skyResponse.w;
    \\    hue *= mix(1.0, 0.80, wet);
    \\    hue += fogColor * (wet * 0.10 * t * (1.0 - abs(dir.y)));
    \\    hue *= mix(groundShade, vec3(1.0), mix(1.0, veil, sun));
    \\    if (sunLight.b > 1.09 * sunLight.r) {
    \\        float moon = smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\        float green = smoothstep(-0.01, 0.04, hue.g - max(hue.r, hue.b));
    \\        vec3 cool = dot(hue, vec3(0.30, 0.59, 0.11)) * vec3(0.68, 0.82, 1.0);
    \\        hue = mix(hue, cool, 0.75 * green * moon);
    \\    }
    \\    air = vec4(fogColor, 0.0);
    \\    if (far > sunLight.w) {
    \\        float h = 0.5 * (at.y + viewPos.y) - aerial.x;
    \\        float dens = fogDensity * 0.55;
    \\        if (aerial.w > 0.5) {
    \\            dens *= 0.55 + 1.6 * exp(-max(h, 0.0) * aerial.y);
    \\            float s = max(dot(dir, sunDir), 0.0);
    \\            s *= s;
    \\            air.rgb += sunLight.rgb * (s * s) * aerial.z;
    \\        }
    \\        air.a = min(1.0 - exp(-(far - sunLight.w) * dens), 0.95);
    \\    }
    \\    gl_Position = mvp * vec4(at, 1.0);
    \\}
;
const flora_bark_vs = "#version 330\n#define LIT_LEAF\n#define FLORA\n#define FLORA_BARK" ++ flora_vs_body["#version 330".len..];
const flora_card_vs = "#version 330\n#define LIT_LEAF\n#define FLORA\n#define FLORA_CARD" ++ flora_vs_body["#version 330".len..];
const flora_fs_decl =
    \\#ifdef FLORA_PASS
    \\const float floraLay = FLORA_PASS;
    \\#else
    \\uniform float floraLay;
    \\#endif
    \\uniform float floraZoom;
    \\flat in vec4 floraSeed;
    \\flat in highp float floraFoot;
    \\#ifdef FLORA_BARK
    \\#define FLORA_BUMP 2.3
    \\#else
    \\#define FLORA_BUMP 0.8
    \\#endif
    \\#ifdef FLORA_CARD
    \\#define FLORA_GLOW 0.18
    \\#else
    \\#define FLORA_GLOW 0.42
    \\#endif
    \\#ifdef FLORA_CARD
    \\in highp vec4 cardAt;
    \\in highp vec2 cardLast;
    \\flat in vec3 cardMix;
    \\flat in ivec4 cardCell;
    \\flat in ivec2 cardCellLast;
    \\flat in vec4 cardTurn;
    \\uniform float cardFrames;
    \\vec2 cardUv(vec2 at, ivec2 cell) {
    \\    return (vec2(cell) + clamp(at, 0.008, 0.992)) / cardFrames;
    \\}
    \\float cardIn(vec2 at) {
    \\    return step(max(abs(at.x - 0.5), abs(at.y - 0.5)), 0.5);
    \\}
    \\#endif
    \\
;
const flora_fs_start =
    \\void main() {
    \\#ifdef FLORA_BLADE
    \\    const vec4 texel = vec4(1.0);
    \\    const float leafCover = 1.0;
    \\#elif defined(FLORA_BARK)
    \\    vec4 texel = vec4(texture(texture0, uv).rgb, 1.0);
    \\    const float leafCover = 1.0;
    \\    if (!covered()) discard;
    \\#else
    \\#ifdef FLORA_CARD
    \\    vec2 ua = cardUv(cardAt.xy, cardCell.xy);
    \\    vec2 ub = cardUv(cardAt.zw, cardCell.zw);
    \\    vec2 uc = cardUv(cardLast, cardCellLast);
    \\    vec3 part = cardMix * vec3(cardIn(cardAt.xy), cardIn(cardAt.zw), cardIn(cardLast));
    \\#ifdef THRIFT
    \\    vec4 ta = cardMix.x > 0.0 ? texture(texture0, ua) : vec4(0.0);
    \\    vec4 tb = cardMix.y > 0.0 ? texture(texture0, ub) : vec4(0.0);
    \\    vec4 tc = cardMix.z > 0.0 ? texture(texture0, uc) : vec4(0.0);
    \\#else
    \\    vec4 ta = texture(texture0, ua);
    \\    vec4 tb = texture(texture0, ub);
    \\    vec4 tc = texture(texture0, uc);
    \\#endif
    \\    vec3 heft = part * (vec3(ta.a, tb.a, tc.a) + 0.02);
    \\    vec4 texel = vec4((ta.rgb * heft.x + tb.rgb * heft.y + tc.rgb * heft.z) / max(heft.x + heft.y + heft.z, 1e-4), dot(part, vec3(ta.a, tb.a, tc.a)));
    \\#else
    \\    vec4 texel = texture(texture0, uv, -0.6);
    \\#endif
    \\#ifdef FLORA_LAID
    \\    const float leafCover = 1.0;
    \\#else
    \\#ifdef FLORA_CARD
    \\    float small = 0.35;
    \\#else
    \\    highp vec2 step1 = dFdx(uv) * vec2(2048.0, 1024.0);
    \\    highp vec2 step2 = dFdy(uv) * vec2(2048.0, 1024.0);
    \\    float small = smoothstep(1.0, 3.2, 0.5 * log2(max(max(dot(step1, step1), dot(step2, step2)), 1e-6)));
    \\#endif
    \\    float leafCover = mix(clamp((texel.a - 0.42) / max(fwidth(texel.a), 0.002) + 0.5, 0.0, 1.0), smoothstep(0.18, 0.72, texel.a), small);
    \\#ifndef FLORA_CARD
    \\    highp vec3 plane = cross(dFdx(worldPos), dFdy(worldPos));
    \\    leafCover *= smoothstep(0.05, 0.30, abs(dot(normalize(plane), normalize(viewPos - worldPos))));
    \\#endif
    \\    if (leafCover < 0.1 || !covered()) discard;
    \\    if (floraLay > 0.5) {
    \\        finalColor = vec4(0.0, 0.0, 0.0, leafCover);
    \\        return;
    \\    }
    \\#endif
    \\#endif
    \\
;
const flora_fs_normal =
    \\#ifdef FLORA_BLADE
    \\    bakedOcc = tint.a;
    \\#elif defined(FLORA_CARD)
    \\#ifdef THRIFT
    \\    vec4 fa = cardMix.x > 0.0 ? texture(normalMap, ua) : vec4(0.0);
    \\    vec4 fb = cardMix.y > 0.0 ? texture(normalMap, ub) : vec4(0.0);
    \\    vec4 fc = cardMix.z > 0.0 ? texture(normalMap, uc) : vec4(0.0);
    \\#else
    \\    vec4 fa = texture(normalMap, ua);
    \\    vec4 fb = texture(normalMap, ub);
    \\    vec4 fc = texture(normalMap, uc);
    \\#endif
    \\    vec4 form = (fa * heft.x + fb * heft.y + fc * heft.z) / max(heft.x + heft.y + heft.z, 1e-4);
    \\    vec3 fn = form.xyz * 2.0 - 1.0;
    \\    n = normalize(vec3(cardTurn.x * fn.x + cardTurn.z * fn.z, fn.y, cardTurn.y * fn.x + cardTurn.w * fn.z));
    \\    bakedOcc = form.a;
    \\#else
    \\    vec3 nmt = texture(normalMap, uv).xyz;
    \\    bakedOcc = tint.a * (0.25 + 0.75 * nmt.z);
    \\    if (dist * floraZoom < 60.0) {
    \\        highp vec3 dp1 = dFdx(worldPos);
    \\        highp vec3 dp2 = dFdy(worldPos);
    \\        highp vec2 du1 = dFdx(uv);
    \\        highp vec2 du2 = dFdy(uv);
    \\        highp vec3 p2 = cross(dp2, n);
    \\        highp vec3 p1 = cross(n, dp1);
    \\        highp vec3 tt = p2 * du1.x + p1 * du2.x;
    \\        highp vec3 bb = p2 * du1.y + p1 * du2.y;
    \\        highp float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-12));
    \\        vec2 nm = (nmt.xy * 2.0 - 1.0) * (1.0 - smoothstep(30.0, 60.0, dist * floraZoom));
    \\        n = normalize((tt * nm.x + bb * nm.y) * im * FLORA_BUMP + n * sqrt(max(1.0 - 0.64 * dot(nm, nm), 0.05)));
    \\    }
    \\#endif
    \\#ifndef FLORA_BLADE
    \\    if (floraSeed.w > 0.0) {
    \\#ifdef FLORA_CARD
    \\        float grain = 0.5;
    \\#else
    \\        float grain = nmt.z;
    \\#endif
    \\        float lie = smoothstep(0.62, 1.05, n.y * 0.75 + bakedOcc * 0.45 + 0.35 * (grain - 0.5) + 0.2 * (floraSeed.z - 0.5));
    \\        base = mix(base, vec3(0.86, 0.89, 0.93), lie * floraSeed.w);
    \\    }
    \\#endif
    \\#ifdef FLORA_BARK
    \\    {
    \\        float rise = max(worldPos.y - floraFoot, 0.0);
    \\        float shy = 0.5 - 0.5 * dot(normalize(n.xz + 1e-4), normalize(sunDir.xz + 1e-4));
    \\        base = mix(vec3(dot(base, vec3(0.30, 0.59, 0.11))), base, 0.72);
    \\        float ridge = dot(texel.rgb, vec3(0.30, 0.59, 0.11));
    \\        float wide = dot(textureLod(texture0, uv * 0.19 + floraSeed.xy, 3.0).rgb, vec3(0.30, 0.59, 0.11)) - 0.34;
    \\        float broad = dot(textureLod(texture0, uv * 0.61 + floraSeed.yz, 2.0).rgb, vec3(0.30, 0.59, 0.11)) - 0.34;
    \\        base *= mix(1.0, smoothstep(0.02, 0.55, ridge) * 1.25 + 0.12, 1.0 - smoothstep(18.0, 45.0, dist * floraZoom));
    \\        float fissure = smoothstep(0.16, 0.45, ridge);
    \\        float scuff = (nmt.z - 0.62) * 0.24 + (fissure - 0.5) * 0.14;
    \\        float woodNear = (1.0 - smoothstep(6.0, 20.0, dist * floraZoom)) * step(0.0, floraSeed.w);
    \\        base *= (1.0 - 0.22 * shy) + woodNear * (0.05 + 0.10 * shy + scuff);
    \\        float damp = 0.62 * shy + 0.30 * (1.0 - smoothstep(0.1, 2.6, rise)) + 0.35 * (floraSeed.z - 0.5) + 3.2 * wide + 2.2 * broad + 1.1 * (0.40 - ridge);
    \\        float moss = smoothstep(0.62, 1.05, damp) * (1.0 - smoothstep(2.2, 4.6, rise)) * (1.0 - abs(floraSeed.w));
    \\        base = mix(base, vec3(0.245, 0.265, 0.130) * (0.35 + 1.9 * ridge), moss * 0.62);
    \\    }
    \\    const float leafOpen = 1.0;
    \\#else
    \\#ifdef FLORA_BLADE
    \\    const float green = 1.0;
    \\#else
    \\    float green = smoothstep(-0.03, 0.02, texel.g - max(texel.r, texel.b));
    \\    base = mix(colDiffuse.rgb * texel.rgb * dot(tint.rgb, vec3(0.3333)), base, green);
    \\    base = mix(vec3(dot(base, vec3(0.30, 0.59, 0.11))), base, mix(0.96, 0.76, green));
    \\#endif
    \\    float leafOpen = smoothstep(0.03, 0.42, bakedOcc);
    \\    bakedOcc = 0.10 + 0.90 * sqrt(bakedOcc);
    \\#endif
    \\
;
const flora_fs_under =
    \\#ifndef FLORA_CARD
    \\    amb += sunL * vec3(0.070, 0.080, 0.042) * (1.0 - vis) * (0.35 + 0.65 * ao);
    \\#endif
    \\
;
const flora_fs_thru =
    \\#ifndef FLORA_BARK
    \\        float thin = 0.40 * back * back * back * back + 0.30 * clamp(0.25 - 0.75 * ndl0, 0.0, 1.0);
    \\#ifdef FLORA_CARD
    \\        thin *= 0.25;
    \\#endif
    \\        lin += kd * leafHue * mix(vec3(0.62, 0.55, 0.58), vec3(0.86, 1.12, 0.60), green) * sunL * mix(vis, 1.0, FLORA_GLOW) * leafOpen * thin * step(-0.5, floraSeed.w);
    \\#endif
    \\
;
const flora_fs_light = replaceAll(replaceAll(replaceAll(replaceAll(lit_fs_light, "    vec3 sunL = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;\n", "    vec3 sunL = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;\n" ++ flora_fs_under), "        lin += kd * leafHue * sunL * vis * ((0.08 + 0.08 * step(1.125, lightLook.w)) * back * back * back * back + (0.05 + 0.06 * step(1.125, lightLook.w)) * clamp(-ndl0, 0.0, 1.0));\n", flora_fs_thru), "    finalColor = vec4(col, glassAlpha > 0.0 ? glassAlpha : 1.0);\n", "    finalColor = vec4(col, leafCover);\n"), "    if (sway > 0.0) key = clamp((ndl0 + 0.15) / 1.15, 0.0, 1.0) * vis * 1.2;\n", "#ifdef FLORA_BARK\n    key = ndl * vis * mix(0.5, 1.0, bakedOcc);\n#elif defined(FLORA_CARD)\n    key = ndl * vis * mix(0.12, 0.92, leafOpen);\n#else\n    key = clamp((ndl0 + 0.15) / 1.15, 0.0, 1.0) * vis * mix(0.35, 1.2, leafOpen);\n#endif\n") ++ "";
const flora_fs_surface = replaceAll(lit_fs_surface, "    if (!gl_FrontFacing) n = sway > 0.0 ? vec3(-n.x, abs(n.y), -n.z) : -n;\n", "") ++ "";
const flora_fs_body = lit_fs_leaf_head["#version 330".len..] ++ lit_fs_fog ++ "\n" ++ prop_coverage_fs ++ flora_fs_decl ++ flora_fs_start ++ flora_fs_surface ++ flora_fs_normal ++ flora_fs_light;
const flora_leaf_fs = flora_define ++ flora_fs_body;
const flora_card_fs = flora_card_define ++ flora_fs_body;
const flora_blade_fs = flora_blade_define ++ "\n" ++
    \\in vec3 hue;
    \\in vec2 across;
    \\in vec4 air;
    \\out vec4 finalColor;
    \\void main() {
    \\    float rib = max(0.0, 1.0 - 5.0 * abs(across.x));
    \\    vec3 c = hue * (1.0 + 0.32 * across.y * across.x + 0.15 * abs(across.y) * rib);
    \\    finalColor = vec4(mix(clamp(c, 0.0, 1.0), air.rgb, air.a), 1.0);
    \\}
;
const flora_bark_fs = flora_bark_define ++ flora_fs_body;
const flora_sources = [_][:0]const u8{ lit_fs_leaf_cut, lit_fs_leaf_eq, flora_leaf_fs, flora_card_fs, flora_blade_fs, flora_bark_fs };
const leaf_table = if (assets.mobile) leaf_sources else flora_sources;
extern fn glEnable(cap: c_uint) callconv(.c) void;
extern fn glDisable(cap: c_uint) callconv(.c) void;
const wall_define = "#version 330\n#define WALL_VERTEX";
const veil_vs = replaceAll(replaceAll(replaceAll(lit_rigid_vs, "    vec4 p = vec4(vertexPosition, 1.0);\n    vec3 n = vertexNormal;\n", veil_move), "    gl_Position = mvp * p;\n", "    gl_Position = mvp * vec4(p.xyz + pull, 1.0);\n"), "void main() {\n", veil_head ++ "void main() {\n") ++ "";

const veil_head =
    \\in vec4 vertexTangent;
    \\uniform highp vec3 veilEye;
    \\uniform highp vec4 veilWind;
    \\uniform highp vec4 veilHit;
    \\uniform highp vec3 veilAcross;
    \\uniform highp vec3 veilAlong;
    \\out mediump vec2 veilKind;
    \\uniform highp vec4 veilBurn[3];
    \\out highp vec3 veilSpot;
    \\highp float billow(highp vec2 q, highp float w) {
    \\    highp float t = veilWind.x;
    \\    highp float air = sin(q.x * 1.3 + t * 1.15) + 0.55 * sin(q.x * 3.1 - t * 1.9 + q.y * 3.4) + 0.3 * sin(q.x * 6.7 + t * 2.7 - q.y * 5.0);
    \\    highp float r = distance(q, veilHit.xy);
    \\    highp float a = veilHit.z;
    \\    highp float sag = exp(-r * r * 5.5) * exp(-a * 2.4) * cos(a * 9.0) * min(a * 22.0, 1.0);
    \\    highp float front = (r - 2.7 * a) * 3.2;
    \\    highp float wave = 0.55 * exp(-front * front) * exp(-a * 1.9) * cos(r * 9.0 - a * 24.0) * min(a * 9.0, 1.0);
    \\    return w * (veilWind.y * air + veilHit.w * (sag + wave));
    \\}
    \\
;

const veil_move =
    \\    highp vec4 p = vec4(vertexPosition, 1.0);
    \\    vec3 n = vertexNormal;
    \\    highp float kind = vertexTangent.w;
    \\    highp vec3 pull = vec3(0.0);
    \\    veilSpot = vec3((kind > 0.5 && kind < 1.5) || kind > 3.5 ? vertexTangent.xy : vec2(900.0), kind > 3.5 ? 1.0 : 0.0);
    \\    veilKind = vec2(kind > 0.5 && kind < 1.5 ? 1.0 : 0.0, kind > 2.5 && kind < 3.5 ? 1.0 : 0.0);
    \\    if (kind > 1.5 && kind < 3.5) {
    \\        highp vec3 back = veilEye - p.xyz;
    \\        highp float far = length(back);
    \\        pull = back * min((0.03 + 0.008 * far) / max(far, 0.001), 0.4);
    \\    } else if (kind > 0.5) {
    \\        highp vec2 q = vertexTangent.xy;
    \\        highp float w = vertexTangent.z;
    \\        highp float at = billow(q, w);
    \\        highp vec2 lean = vec2(billow(q + vec2(0.05, 0.0), w) - at, billow(q + vec2(0.0, 0.05), w) - at) * 20.0;
    \\        p.xyz += veilAlong * at;
    \\        highp float droop = 0.0;
    \\        for (int i = 0; i < 3; i++) {
    \\            highp float off = (q.x - veilBurn[i].x) * 3.6;
    \\            droop = max(droop, veilBurn[i].z * exp(-off * off));
    \\        }
    \\        p.y -= 0.17 * droop * smoothstep(0.95, 1.5, q.y);
    \\        n = normalize(n - (dot(n, veilAlong) < 0.0 ? -1.0 : 1.0) * (veilAcross * lean.x + vec3(0.0, 1.0, 0.0) * lean.y));
    \\    }
    \\
;

const veil_fs = "#version 330\n#define LIT_PROP\n#define HARD_STATIC" ++ static_grade_define ++ replaceAll(lit_fs_head["#version 330".len..], "uniform highp float sway;", "in mediump vec2 veilKind;\nin highp vec3 veilSpot;\nuniform highp vec4 veilBurn[3];\n#define sway veilKind.x") ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ veil_char ++ lit_fs_surface ++ replaceAll(lit_fs_light, "    finalColor = vec4(col, glassAlpha > 0.0 ? glassAlpha : 1.0);\n", veil_blend) ++ "";

const lean_veil_vs = "#version 330\n#define VERTEX_SKY" ++ replaceAll(replaceAll(veil_vs["#version 330".len..], "void main() {\n", lean_veil_out ++ "void main() {\n"), "    tint = vertexColor;\n", lean_veil_light ++ "    tint = vertexColor;\n") ++ "";
const lean_veil_fs = blk: {
    @setEvalBranchQuota(200_000);

    break :blk "#version 330\n#define VERTEX_SKY" ++ veil_fs["#version 330".len..std.mem.indexOf(u8, veil_fs, lit_fs_start).?] ++ lean_veil_in ++ lit_fs_start ++ "\n" ++ veil_char ++ lean_veil_shade ++ veil_blend ++ "}\n";
};

const lean_veil_out =
    \\uniform mediump vec3 irrSH[9];
    \\uniform highp vec4 lightLook;
    \\uniform mediump vec4 skyResponse;
    \\out mediump vec4 veilSky;
    \\out mediump vec4 veilGlow;
    \\out mediump vec4 veilOpen;
    \\out mediump vec4 veilSun;
    \\
;

const lean_veil_in =
    \\in mediump vec4 veilSky;
    \\in mediump vec4 veilGlow;
    \\in mediump vec4 veilOpen;
    \\in mediump vec4 veilSun;
    \\
;

const lean_veil_light =
    \\    {
    \\        highp vec3 g = worldNormal;
    \\        highp vec3 v = normalize(veilEye - worldPos);
    \\        highp float face = dot(g, sunDir);
    \\        highp float ndl = max(face, 0.0);
    \\        highp float nv = max(dot(g, v), 0.001);
    \\        highp float ao = 1.0;
    \\        if (groundXf.z >= 0.5) ao = mix(1.0, clamp(2.0 * skyAt.r + 3.0 * dot(skyAt.gba - 0.5, g), 0.0, skyLook.w), skyLook.x);
    \\        ao = mix(ao, 1.0, lampGrid.w * 0.36);
    \\        highp float damp = skyResponse.w * (0.13 + 0.87 * max(0.0, g.y)) * ao;
    \\        highp float rough = 0.9 * (1.0 - 0.23 * damp);
    \\        highp float a = rough * rough;
    \\        highp vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    \\        highp float a004 = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
    \\        highp vec2 ab = vec2(-1.04, 1.04) * a004 + r.zw;
    \\        highp float fss = 0.04 * ab.x + ab.y;
    \\        highp float lost = 1.0 - ab.x - ab.y;
    \\        highp float fms = fss * 0.085714 / (1.0 - lost * 0.085714);
    \\        highp vec3 odd = irrSH[1] * g.x + irrSH[2] * g.y + irrSH[3] * g.z;
    \\        highp vec3 even = irrSH[0] + irrSH[4] * (g.x * g.z) + irrSH[5] * (g.x * g.y) + irrSH[6] * (g.y * g.z) + irrSH[7] * (3.0 * g.y * g.y - 1.0) + irrSH[8] * (g.x * g.x - g.z * g.z);
    \\        highp vec3 near = max(even + odd, vec3(0.0));
    \\        highp vec3 h = normalize(sunDir + v);
    \\        highp float nh = max(dot(g, h), 0.0);
    \\        highp float k = min(a / (1.0 - nh * nh + nh * nh * a * a), 453.5);
    \\        highp float dim = 1.0 - max(dot(v, h), 0.0);
    \\        highp float gloss = (0.04 + 0.96 * dim * dim * dim * dim * dim) * min(k * k * 0.31831 * 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001), 64.0) * 3.14159 * ndl;
    \\        highp float web = kind > 0.5 && kind < 1.5 ? 1.0 : 0.0;
    \\        highp float back = max(dot(-v, sunDir), 0.0);
    \\        back *= back;
    \\        highp float full = step(1.125, lightLook.w);
    \\        veilSky = vec4(mix(near, mix(near, max(even - odd, vec3(0.0)), 0.35) * 0.65, web), fms * lost + 0.022);
    \\        veilGlow = vec4(near * (fss * max(lightLook.z, 0.0)), 1.0 - fss);
    \\        veilOpen = vec4(((2.0404 * ao - 4.7951) * ao + 2.7552) * ao, ((0.6417 - 0.3324 * ao) * ao + 0.6903) * ao, ao, damp);
    \\        veilSun = vec4(mix(face, clamp((face + 0.15) / 1.15, 0.0, 1.0) * 1.2, web), gloss * mix(1.0, 0.5 + 0.18 * damp, web), (0.08 + 0.08 * full) * back * back + (0.05 + 0.06 * full) * max(-face, 0.0), mix(face, face + 0.15, web));
    \\    }
    \\
;

const lean_veil_shade =
    \\    vec3 kd = toLinear(tint.rgb * colDiffuse.rgb * texel.rgb);
    \\    float dist = length(viewPos - worldPos);
    \\    float vis = sunShadow(worldNormal, veilSun.w, dist);
    \\    vec3 sunL = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;
    \\    vec3 amb = veilSky.rgb * max(kd * veilOpen.x + veilOpen.y, vec3(veilOpen.z));
    \\    float wetLeaf = mix(1.0, mix(0.3, 1.0, smoothstep(0.004, 0.075, dot(kd, vec3(0.3, 0.59, 0.11)))), step(0.001, veilKind.x * veilOpen.w));
    \\    amb *= wetLeaf;
    \\    vec3 lin = amb * (veilSky.w + kd * veilGlow.w) + kd * min(sunL * (max(veilSun.x, 0.0) * vis), vec3(8.0));
    \\    vec3 shine = sunL * (veilSun.y * vis);
    \\    if (veilKind.x > 0.0) {
    \\        vec3 hue = kd / max(max(kd.r, kd.g), max(kd.b, 1e-4));
    \\        shine = (min(shine, lin * (0.4 + 0.6 * veilOpen.w)) + veilGlow.rgb * wetLeaf * wetLeaf) * (0.15 + 0.85 * hue);
    \\        lin = lin * (1.0 - 0.2 * veilOpen.w) + shine + kd * hue * sunL * (vis * veilSun.z);
    \\    } else {
    \\        shine += veilGlow.rgb;
    \\        lin = (lin + mix(shine, min(shine, lin * 0.5), RAIN_AMOUNT)) * (1.0 - 0.4 * veilOpen.w);
    \\    }
    \\    vec3 col = airFog(finish(lin, veilKind.x > 0.0 ? 0.0 : 0.85), dist);
    \\
;

const veil_char =
    \\    if (texel.a * tint.a < 0.006) discard;
    \\    vec3 scorch = vec3(1.0);
    \\    vec3 ember = vec3(0.0);
    \\    float whole = 1.0;
    \\    highp vec2 cloth = veilSpot.xy;
    \\    vec3 rim = vec3(length(cloth - veilBurn[0].xy), length(cloth - veilBurn[1].xy), length(cloth - veilBurn[2].xy)) - vec3(veilBurn[0].z, veilBurn[1].z, veilBurn[2].z);
    \\    float gap = min(rim.x, min(rim.y, rim.z));
    \\    if (gap < 0.33) {
    \\        vec2 heat = gap == rim.x ? veilBurn[0].zw : (gap == rim.y ? veilBurn[1].zw : veilBurn[2].zw);
    \\        float rag = 0.032 * sin(cloth.x * 23.0 + cloth.y * 17.0 + 2.0 * sin(cloth.y * 31.0)) + 0.02 * sin(cloth.x * 67.0 - cloth.y * 53.0 + 1.7 * sin(cloth.x * 19.0)) + 0.01 * sin(cloth.x * 139.0 + cloth.y * 97.0);
    \\        gap += rag * min(heat.x * 5.0, 1.0);
    \\        if (veilSpot.z > 0.5) {
    \\            scorch = mix(vec3(0.46, 0.30, 0.18), vec3(1.0), smoothstep(-0.05, 0.26, gap)) * (0.45 + 0.55 * smoothstep(-0.10, 0.01, gap));
    \\            ember = vec3(0.62, 0.19, 0.03) * (heat.y * (1.0 - smoothstep(0.0, 0.05, abs(gap + 0.05))));
    \\            whole = smoothstep(-0.008, 0.008, gap + 0.080 + 0.012 * sin(cloth.x * 290.0) * sin(cloth.x * 113.0));
    \\        } else {
    \\            scorch = vec3(0.06 + 0.94 * smoothstep(0.01, 0.17, gap));
    \\            ember = vec3(1.0, 0.36, 0.06) * (heat.y * (1.0 - smoothstep(0.0, 0.045, gap)));
    \\            whole = smoothstep(-0.006, 0.006, gap);
    \\        }
    \\        if (texel.a * tint.a * whole < 0.006) discard;
    \\    }
    \\
;

const veil_blend =
    \\    float cover = texel.a * tint.a * whole;
    \\    if (veilKind.y > 0.5) {
    \\        float direct = dot(sunL, vec3(0.3333)) * max(sunDir.y, 0.0) * vis;
    \\        cover *= direct / (direct + dot(amb, vec3(0.3333)) + 0.0001);
    \\    }
    \\    finalColor = vec4(col * scorch + ember, cover);
    \\
;

pub const unburnt = [4]f32{ -900, -900, 0, 0 };

pub const VeilMotion = struct {
    wind: [4]f32,
    hit: [4]f32,
    burns: [3][4]f32,
    across: [3]f32,
    along: [3]f32,
};

const Veil = struct {
    mode: SceneryMode,
    shader: rl.Shader,
    locs: Locs,
    material: rl.Material,
    eye: c_int,
    wind: c_int,
    hit: c_int,
    burn: c_int,
    across: c_int,
    along: c_int,
};

const lit_fs_prop_wall = wall_define ++ lit_fs_prop_flat["#version 330".len..];
const unlayered_static_head = unlayered_define ++ lit_fs_prop_static_head["#version 330".len..];
const unlayered_static = unlayered_static_head ++ lit_fs_normal ++ lit_fs_light;
const unlayered_wall = wall_define ++ unlayered_static_head["#version 330".len..] ++ lit_fs_light;
const single_wall_define = "#version 330\n#define SINGLE_WALL\n#define WALL_VERTEX";
const lit_fs_single_wall = single_wall_define ++ lit_fs_prop_flat["#version 330".len..];
const frontier_rock_define = "#version 330\n#define FRONTIER_STATIC_ROCK\n#define LIT_PROP\n#define STATIC_PROP\n#define HARD_STATIC";
const frontier_rock_head = frontier_rock_define ++ lit_fs_prop_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_frontier_bank ++ lit_fs_contact_sample ++ lit_fs_start ++ "\n" ++ lit_fs_surface;
const frontier_rock_tail = contactSource(true) ++ lit_fs_light;
const lit_fs_prop_frontier = frontier_rock_head ++ "\n" ++ lit_fs_normal ++ frontier_rock_tail;
const lit_fs_prop_frontier_flat = frontier_rock_head ++ frontier_rock_tail;
const prop_sources = [_][:0]const u8{
    lit_fs_prop_lean,     lit_fs_prop_static,        lit_fs_prop_flat,   lit_fs_prop_wall,
    lit_fs_prop_frontier, lit_fs_prop_frontier_flat, lit_fs_prop_fade,   lit_fs_prop_fade_flat,
    unlayered_static,     unlayered_wall,            lit_fs_single_wall,
};

// Keep the optional specializations tied to the program table at compile time.
fn programIndex(comptime sources: []const [:0]const u8, comptime source: [:0]const u8) usize {
    for (sources, 0..) |item, i| {
        if (std.mem.eql(u8, item, source)) return i;
    }
    @compileError("Missing scenery program");
}
const leaf_plain = programIndex(&leaf_sources, unlayered_leaf);
const leaf_plain_flat = programIndex(&leaf_sources, unlayered_leaf_flat);
const leaf_lean = programIndex(&leaf_sources, lean_leaf_cut);
const prop_plain = programIndex(&prop_sources, unlayered_static);
const wall_plain = programIndex(&prop_sources, unlayered_wall);
const wall_single = programIndex(&prop_sources, lit_fs_single_wall);
const leaf_variants = leaf_table.len;
const prop_variants = if (assets.mobile) prop_sources.len else 1;
const shadow_variants = if (assets.mobile) 2 else 1;
const leaf_program_count = leaf_variants * shadow_variants;
const prop_program_count = prop_variants * shadow_variants;

// Combat maps clear distance fog even when windows and lamps are lit.
// Keep the dynamic weather program for foggy storms and the menu.
const SceneryMode = enum { clear, hazy, night, rain, weather };
// The phone picks one shadow filter per map load, so props, walls and roads
// never show two filters after a settings change.
var soft_map: ?bool = null;

fn softShadows() bool {
    return if (assets.mobile) soft_map orelse settings.soft_shadows else settings.soft_shadows;
}

const Scenery = struct {
    mode: SceneryMode,
    hands: ?HandProgram,
    actors: [6]?ActorProgram,
    gun_programs: [3]?GunProgram,
    car_programs: [car_program_count]?CarShader = @splat(null),
    leaf_programs: [leaf_program_count]InstProgram,
    leaf_locs: [leaf_program_count]Locs,
    leaf_done: [leaf_program_count]bool = @splat(false),
    prop_programs: [prop_program_count]InstProgram,
    prop_locs: [prop_program_count]Locs,
    prop_done: [prop_program_count]bool = @splat(false),
    prop_normal: [prop_program_count]bool = @splat(false),
    soft: bool = false,

    fn release(self: *const Scenery) void {
        const fallback = rlgl.rlGetShaderIdDefault();
        if (self.hands) |hands| rl.UnloadShader(hands.shader);
        for (self.actors) |slot| {
            if (slot) |p| rl.UnloadShader(p.shader);
        }
        for (self.gun_programs) |slot| {
            if (slot) |p| rl.UnloadShader(p.shader);
        }
        for (self.car_programs) |slot| {
            if (slot) |p| {
                if (p.shader.id != 0 and p.shader.id != fallback) rl.UnloadShader(p.shader);
            }
        }
        for (self.leaf_programs) |p| {
            if (p.shader.id != 0 and p.shader.id != fallback) rl.UnloadShader(p.shader);
        }
        for (self.prop_programs) |p| {
            if (p.shader.id != 0 and p.shader.id != fallback) rl.UnloadShader(p.shader);
        }
    }

    fn wantsLeaf(self: *const Scenery, i: usize) bool {
        const kind = i % leaf_variants;
        const race = kind == 4 or kind == 5;
        const half = shadow_variants == 1 or (i >= leaf_variants) == self.soft;

        return !self.leaf_done[i] and half and (!race or (!assets.mobile and kind == 4) or shared.terrain.current == .forest_race or bigground.active()) and (kind < leaf_lean or bigground.active());
    }

    fn wantsProp(self: *const Scenery, i: usize) bool {
        const kind = i % prop_variants;
        const sediment = kind == 4 or kind == 5;
        const half = shadow_variants == 1 or (i >= prop_variants) == self.soft;

        return !self.prop_done[i] and half and (!sediment or shared.terrain.current == .desert_race);
    }

    // The maps of one kind share a set. Programs that only another map or
    // the other shadow filter can pick stay on the default shader.
    fn fill(self: *Scenery) void {
        self.soft = assets.mobile and softShadows();

        inline for (0..leaf_program_count) |i| {
            const kind = i % leaf_variants;

            if (self.wantsLeaf(i)) {
                const program = sceneryProgram(leaf_table[0..leaf_variants], i, assets.mobile, self.mode);

                attachSky(program.shader);
                self.leaf_programs[i] = program;
                self.leaf_locs[i] = locsFor(program.shader);
                self.leaf_done[i] = true;

                if (assets.mobile and kind < 2 and self.leaf_locs[i].has_normal_map >= 0) {
                    const on: c_int = 1;

                    rl.SetShaderValue(program.shader, self.leaf_locs[i].has_normal_map, &on, rl.SHADER_UNIFORM_INT);
                }
            }
        }

        inline for (0..prop_program_count) |i| {
            if (self.wantsProp(i)) {
                const program = sceneryProgram(prop_sources[0..prop_variants], i, false, self.mode);

                attachSky(program.shader);
                self.prop_programs[i] = program;
                self.prop_locs[i] = locsFor(program.shader);
                self.prop_done[i] = true;
            }
        }
    }

    fn init(mode: SceneryMode) Scenery {
        const blank: rl.Shader = .{ .id = rlgl.rlGetShaderIdDefault(), .locs = rlgl.rlGetShaderLocsDefault() };
        const unset: InstProgram = .{ .shader = blank, .locs = @splat(-1) };
        const unset_locs = locsFor(blank);

        return .{
            .mode = mode,
            .hands = if (assets.mobile) HandProgram.init(mode) else null,
            .actors = .{ ActorProgram.init(actor_fs, mode), ActorProgram.init(actor_relief_fs, mode), ActorProgram.init(actor_grain_fs, mode), null, null, null },
            .gun_programs = if (assets.mobile) .{
                GunProgram.init(vm_cutout, mode),
                GunProgram.init(vm_open, mode),
                if (mode == .clear or mode == .night or mode == .rain) GunProgram.init(vm_packed, mode) else null,
            } else @splat(null),
            .leaf_programs = @splat(unset),
            .leaf_locs = @splat(unset_locs),
            .prop_programs = @splat(unset),
            .prop_locs = @splat(unset_locs),
        };
    }
};

const prop_kind_count = 64;

const PropKind = struct {
    program: ?InstProgram = null,
    locs: Locs = undefined,
    bound: ?[inst_names.len]f32 = null,
    tried: bool = false,
};

fn pickMeans() [5][4]f32 {
    const slices = [5]f32{ terrainlib.pick[0], terrainlib.pick[1], terrainlib.pick[2], terrainlib.pick[3], terrainlib.scree[0] };
    var means: [5][4]f32 = undefined;

    for (&means, slices) |*m, slice| m.* = terrainlib.means[@min(terrainlib.means.len - 1, @as(usize, @intFromFloat(@max(slice * 0.5 + 0.25, 0))))];

    return means;
}

const InstProgram = struct { shader: rl.Shader, locs: [inst_names.len]c_int };

// Each scene keeps the variants for its own weather. A link failure
// must fall back to the complete shader, including rain and local lights.
fn sceneShader(comptime vertex: [:0]const u8, comptime fragment: [:0]const u8, mode: SceneryMode) rl.Shader {
    if (assets.mobile and mode != .weather) {
        const dry = "#define NO_RAIN\n#define NO_LAMPS\n#define NO_WINDOW_LIGHT\n";
        const flags: []const u8 = switch (mode) {
            .clear => dry ++ "#define NO_AIR_FOG\n",
            .hazy => dry,
            .night => "#define NO_RAIN\n#define NO_AIR_FOG\n",
            .rain => "#define NO_AIR_FOG\n#define FULL_RAIN\n",
            .weather => unreachable,
        };
        const sh = mapShader(vertex, fragment, flags);
        if (sh.id != 0) return sh;
    }
    return fastShader(vertex, fragment);
}

const vertex_sky = "#version 330\n#define VERTEX_SKY";
const held_define = "\n#define VERTEX_SKY\n#define HELD_SUN";

const leaf_mark = "#version 330\n#define LIT_LEAF";
const race_leaf_mark = "#version 330\n#define RACE_LEAF";
const unlayered_leaf_mark = unlayered_define ++ "\n#define LIT_LEAF";

fn sceneryShader(comptime sources: []const [:0]const u8, comptime i: usize, comptime sky: bool, mode: SceneryMode) rl.Shader {
    const source = sources[i % sources.len];
    const lit_source = if (sky) vertex_sky ++ source["#version 330".len..] else source;
    const fragment = if (i < sources.len) lit_source else "#version 330\n#define SOFT_STATIC" ++ lit_source["#version 330".len..];

    const vertex = comptime if (std.mem.startsWith(u8, source, lean_leaf_mark))
        lean_leaf_vs
    else if (std.mem.startsWith(u8, source, flora_card_define))
        flora_card_vs
    else if (std.mem.startsWith(u8, source, flora_blade_define))
        flora_blade_vs
    else if (std.mem.startsWith(u8, source, flora_bark_define))
        flora_bark_vs
    else if (std.mem.startsWith(u8, source, flora_define))
        flora_vs
    else if (assets.mobile and std.mem.eql(u8, source, lit_fs_single_wall))
        single_wall_define ++ lit_inst_vs["#version 330".len..]
    else if (assets.mobile and (std.mem.eql(u8, source, lit_fs_prop_wall) or std.mem.eql(u8, source, unlayered_wall)))
        wall_define ++ lit_inst_vs["#version 330".len..]
    else if (sky) vertex_sky ++ (if (std.mem.startsWith(u8, source, leaf_mark) or std.mem.startsWith(u8, source, race_leaf_mark) or std.mem.startsWith(u8, source, unlayered_leaf_mark)) "\n#define LIT_LEAF" else "") ++ lit_inst_vs["#version 330".len..] else lit_inst_vs;
    return sceneShader(vertex, fragment, mode);
}

fn sceneryProgram(comptime sources: []const [:0]const u8, comptime i: usize, comptime sky: bool, mode: SceneryMode) InstProgram {
    const program = instProgram(sceneryShader(sources, i, sky, mode));

    assets.pace();

    return program;
}

fn instProgram(shader_in: rl.Shader) InstProgram {
    var sh = shader_in;
    var locs: [inst_names.len]c_int = undefined;
    const matlib_unit = matlib_slot;

    for (inst_names, &locs) |name, *location| location.* = rl.GetShaderLocation(sh, name);

    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "matLib"), &matlib_unit, rl.SHADER_UNIFORM_INT);
    sh.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(sh, "instanceTransform");
    assets.pace();

    return .{ .shader = sh, .locs = locs };
}

const inst_names = [_][:0]const u8{ "sway", "swayTime", "matId", "layered", "uvScale", "layerContrast", "detail", "glassAlpha", "roughness", "metallic", "layerMacro" };

const lit_fs_car_head = @import("livery.zig").shader ++
    \\uniform sampler2D texture1;
    \\uniform sampler2D texture2;
    \\#ifdef WHEEL_BATCH
    \\flat in highp mat3 wheelNormal;
    \\#else
    \\uniform highp mat4 matNormal;
    \\uniform mat4 matModel;
    \\#define wheelNormal mat3(matNormal)
    \\#endif
    \\uniform vec3 reflSky;
    \\uniform vec3 reflHorizon;
    \\uniform vec3 reflGround;
    \\uniform vec4 carTune;
    \\uniform vec4 carLine;
    \\#ifdef CAR_OBJECT_NORMAL
    \\const float carNrmTs = 0.0;
    \\#else
    \\uniform float carNrmTs;
    \\#endif
    \\uniform vec3 carCoat;
    \\#define maskUv vec2(uv.x, carCoat.x < -0.5 ? 1.0 - uv.y : uv.y)
    \\uniform vec4 carShine;
    \\uniform vec4 carFit[4];
    \\uniform vec3 carSH[9];
    \\uniform float carRange;
    \\const float PI = 3.14159265;
    \\uniform sampler2D photoSky;
    \\vec3 carIrradiance(vec3 d) {
    \\    vec3 e = carSH[0] + carSH[1] * d.y + carSH[2] * d.z + carSH[3] * d.x + carSH[4] * (d.x * d.y) + carSH[5] * (d.y * d.z) + carSH[6] * (3.0 * d.z * d.z - 1.0) + carSH[7] * (d.x * d.z) + carSH[8] * (d.x * d.x - d.y * d.y);
    \\    return max(e, 0.0);
    \\}
    \\vec3 carEnv(vec3 r, float lod) {
    \\    vec2 euv = vec2(atan(r.z, r.x) * 0.15915 + 0.5, acos(clamp(r.y, -1.0, 1.0)) * 0.31831);
    \\    euv.y = euv.y * carTune.x + carTune.y + (carShine.w - 1.0);
    \\    vec3 e = textureLod(photoSky, euv, lod).rgb;
    \\    return e * e * carRange;
    \\}
    \\#if !defined(GL_ES) && !defined(MOBILE_ENV)
    \\vec3 sceneGloss(vec3 d, float width);
    \\#endif
    \\vec3 carScene(vec3 r, float blur, vec3 top, vec3 rim, vec3 road) {
    \\#if !defined(GL_ES) && !defined(MOBILE_ENV)
    \\    if (blur == 0.0 && probeOn != 0.0) return sceneGloss(r, 0.05);
    \\#endif
    \\    highp vec2 hit = worldPos.xz * 0.6 + r.xz * (22.0 / max(length(r.xz), 0.3));
    \\#ifdef WHEEL_BATCH
    \\    float side = abs(r.x);
    \\#else
    \\    float side = abs(dot(normalize(matModel[0].xyz), r));
    \\#endif
    \\    float leaf = sin(hit.x * 0.43 + 1.9 * sin(hit.y * 0.21)) + 0.6 * sin(hit.y * 0.83 - hit.x * 0.37);
    \\    float trees = 0.06 + 0.3 * side * side + (0.008 + 0.02 * side) * leaf;
    \\    float rise = r.y - trees * (1.0 - 0.6 * blur);
    \\    float soft = 0.11 + 0.4 * blur;
    \\    float drift = sin(hit.x * 0.23 + hit.y * 0.19 + 0.8 * sin(hit.y * 0.07 - hit.x * 0.05));
    \\    float sharp = max(1.0 - 2.2 * blur, 0.0);
    \\    float band = (1.0 - smoothstep(0.0, 0.6, rise)) * sharp;
    \\    vec3 high = mix(rim, top, clamp(rise * 1.6, 0.0, 1.0)) * mix(0.7 + 0.2 * smoothstep(-0.9, 0.9, drift), 1.0, blur);
    \\    high = high * mix(1.0, 0.36, smoothstep(0.2, 0.85, rise) * (1.0 - 0.5 * blur)) + rim * band;
    \\    vec3 low = road * mix(mix(0.3, 1.0, smoothstep(0.02, -0.34, r.y)), 1.0, min(blur * 2.0, 1.0));
    \\    return mix(low, high, smoothstep(-soft, soft, rise));
    \\}
    \\vec2 envBRDF(float rough, float nv) {
    \\    vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    \\    float a004 = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
    \\    vec2 ab = vec2(-1.04, 1.04) * a004 + r.zw;
    \\    return ab;
    \\}
    \\
;

const lit_fs_car_light =
    \\#ifndef OPAQUE_CAR
    \\    if (colDiffuse.a > 250.5 / 255.0 && colDiffuse.a < 254.5 / 255.0 && texel.a < 0.5) discard;
    \\#endif
    \\#ifdef MATTE_CARS
    \\    vec3 n = normalize(worldNormal);
    \\    if (!gl_FrontFacing) n = -n;
    \\    vec3 diffuse = tint.rgb * colDiffuse.rgb * texel.rgb;
    \\    if (uv.x < -1023.0) diffuse = vec3(0.035, 0.04, 0.042);
    \\    diffuse *= 0.66 + 0.34 * max(n.y, 0.0);
    \\#ifndef CARLAB
    \\    diffuse = airFog(diffuse, length(viewPos - worldPos));
    \\#endif
    \\    finalColor = vec4(diffuse, colDiffuse.a);
    \\#elif !defined(CARLAB)
    \\    vec3 g = normalize(worldNormal);
    \\#ifdef RACE_CAR_MESH
    \\    vec3 n = g;
    \\#else
    \\    vec3 tn = texture(texture2, uv).rgb * 2.0 - 1.0;
    \\    vec3 n = g;
    \\    if (dot(tn, tn) >= 0.04 && uv.x >= -1023.0) {
    \\        if (carNrmTs > 0.5) {
    \\            highp vec3 dp1 = dFdx(worldPos);
    \\            highp vec3 dp2 = dFdy(worldPos);
    \\            highp vec2 du1 = dFdx(uv);
    \\            highp vec2 du2 = dFdy(uv);
    \\            highp vec3 p2 = cross(dp2, g);
    \\            highp vec3 p1 = cross(g, dp1);
    \\            highp vec3 tt = p2 * du1.x + p1 * du2.x;
    \\            highp vec3 bb = p2 * du1.y + p1 * du2.y;
    \\            highp float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-12));
    \\            n = tt * im * tn.x - bb * im * tn.y + g * tn.z;
    \\        } else {
    \\            n = wheelNormal * tn;
    \\        }
    \\    }
    \\#endif
    \\    if (!gl_FrontFacing) {
    \\        g = -g;
    \\        n = -n;
    \\    }
    \\#ifndef RACE_CAR_MESH
    \\    n = normalize(n + g * max(0.25 - dot(n, g), 0.0) * 2.0);
    \\#endif
    \\    highp vec3 toEye = viewPos - worldPos;
    \\    highp float dist = length(toEye);
    \\    vec3 v = toEye / max(dist, 0.001);
    \\    vec3 r = reflect(-v, n);
    \\    vec3 sky = mix(reflHorizon, reflSky, clamp(r.y, 0.0, 1.0));
    \\#ifdef RACE_CAR_PAINT
    \\#ifdef WHEEL_BATCH
    \\    float side = r.x;
    \\#else
    \\    float side = dot(normalize(matModel[0].xyz), r);
    \\#endif
    \\    float leaf = sin(float(worldPos.x * 0.26 + worldPos.z * 0.22) + 9.0 * r.x + 6.0 * r.z);
    \\    float rise = r.y - 0.08 - 0.42 * side * side - (0.015 + 0.05 * abs(side)) * leaf;
    \\    float skyline = clamp(0.5 + 11.0 * rise, 0.0, 1.0);
    \\    float band = skyline * clamp(1.6 - 6.0 * rise, 0.0, 1.0);
    \\    vec3 env = mix(reflGround * 0.62, sky, skyline) + reflHorizon * (0.1 * band);
    \\    float edge = 1.0 - clamp(dot(n, v), 0.0, 1.0);
    \\    if (uv.x < -1023.0) {
    \\        vec3 pane = vec3(0.018, 0.024, 0.028) + env * (0.08 + 0.45 * edge * edge);
    \\        finalColor = vec4(airFog(pane, dist), 0.99);
    \\        return;
    \\    }
    \\    vec3 mk = texture(texture1, maskUv).rgb;
    \\    vec3 base = wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv);
    \\    float crease = clamp(tint.a * 1.3333 - 0.3333, 0.0, 1.0);
    \\    float gloss = (1.0 - mk.r) * (1.0 - mk.r);
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\#ifdef CAR_WORLD_SHADOWS
    \\    float direct = ndl * sunShadow(n, ndl, dist);
    \\#else
    \\    float direct = ndl * carShadow(worldPos);
    \\#endif
    \\    float paint = clamp(2.14 - 7.14 * mk.r, 0.0, 1.0);
    \\    skyline *= paint;
    \\    base *= 1.0 - paint * (0.2 + 0.42 * carShine.w * edge) + 0.2 * skyline;
    \\    vec3 col = base * (mix(0.22, 1.0, crease * mk.b) * mix(groundFill.rgb, skyFill.rgb, n.y * 0.5 + 0.5) + 0.56 * direct * mix(0.4, 1.0, crease) * sunLight.rgb);
    \\#ifdef OPAQUE_CAR
    \\    const float body = 1.0;
    \\#else
    \\    float body = colDiffuse.a * (tint.a < 0.12 && colDiffuse.a < 0.98 ? 0.22 : 1.0);
    \\#endif
    \\    float weight = min((gloss * (0.35 - 0.22 * body + 0.7 * edge * edge * edge) + mk.g * 0.32) * carShine.x + paint * band * (0.14 + 0.34 * edge), 0.72) * mix(0.25, 1.0, crease);
    \\#ifdef OPAQUE_CAR
    \\    const float cover = 1.0;
    \\#else
    \\    float cover = mix(weight, 1.0, body);
    \\#endif
    \\    vec3 specTint = mix(vec3(1.0), base, mk.g * 0.92);
    \\    col = mix(col, env * specTint * (0.62 + 0.24 * skyline), weight / cover);
    \\    float glint = max(dot(r, sunDir), 0.0);
    \\    glint *= glint;
    \\    glint *= glint;
    \\    glint *= glint;
    \\    col += sunLight.rgb * specTint * (glint * glint * gloss * direct * (0.6 * carShine.x));
    \\    col *= carShine.z;
    \\    float lens = clamp(1.7 - 8.5 * tint.a, 0.0, 1.0) * step(0.98, colDiffuse.a) * skyFill.w;
    \\    float core = clamp(1.6 * texel.r - 0.5, 0.0, 1.0) * step(texel.g, texel.r * 0.95);
    \\    col += vec3(1.0, 0.16 * core * lens, 0.08 * core * lens) * (lens * (0.55 + 0.45 * core));
    \\    finalColor = vec4(airFog(col, dist), cover);
    \\#else
    \\    vec3 top = toLinear(reflSky);
    \\    vec3 rim = toLinear(reflHorizon) * 1.7;
    \\    vec3 road = toLinear(reflHorizon) * 0.09;
    \\    if (uv.x < -1023.0) {
    \\        float edge = 1.0 - clamp(dot(n, v), 0.0, 1.0);
    \\        vec3 pane = vec3(0.004, 0.005, 0.006) + carScene(r, 0.0, top, rim, road) * (0.2 + 0.7 * edge * edge * edge);
    \\        finalColor = vec4(airFog(finish(pane, 0.0), dist), 0.99);
    \\        return;
    \\    }
    \\    vec3 mk = texture(texture1, maskUv).rgb;
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\    float ndlg = max(dot(g, sunDir), 0.0);
    \\#ifdef CAR_WORLD_SHADOWS
    \\    float shade = sunShadow(n, max(ndl, ndlg), dist);
    \\#else
    \\    float shade = carShadow(worldPos);
    \\#endif
    \\    vec3 base = wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv);
    \\    vec3 alb = toLinear(base);
    \\    alb = max(mix(vec3(dot(alb, vec3(0.2126, 0.7152, 0.0722))), alb, 1.14), 0.0) * 0.9;
    \\    alb *= 1.0 - 0.62 * smoothstep(0.25, 0.8, dot(alb, vec3(0.3333)));
    \\    float onWheel = step(1.5, carShine.w);
    \\    float carFlake = carShine.w - 2.0 * onWheel;
    \\    float paint = carCoat.x > 0.5 ? carCoat.y : 1.0 - smoothstep(0.16, 0.3, mk.r);
    \\    float glass = 1.0 - step(0.98, colDiffuse.a);
    \\    float lacquer = paint * (1.0 - glass);
    \\    float metal = mk.g * (1.0 - glass);
    \\    float rough = mix(clamp(mix(mk.r, 0.3, lacquer), 0.08, 1.0), 0.05, glass);
    \\    float rubber = smoothstep(0.6, 0.8, mk.r) * (1.0 - paint) * (1.0 - clamp(mk.g * 4.0, 0.0, 1.0));
    \\#ifndef CAR_WORLD_SHADOWS
    \\    vec3 axle = normalize(matModel[0].xyz);
    \\    vec3 arm = worldPos - matModel[3].xyz;
    \\    float across = dot(arm, axle);
    \\    float flank = smoothstep(0.45, 0.8, abs(dot(g, axle)));
    \\    float tyre = rubber * onWheel;
    \\    float crisp = tyre * (1.0 - smoothstep(5.0, 14.0, dist));
    \\    float groove = smoothstep(0.32, 0.42, abs(fract(across * 21.0) - 0.5)) * (1.0 - flank);
    \\    float rib = smoothstep(0.34, 0.46, abs(fract(length(arm - axle * across) * 38.0) - 0.5)) * flank;
    \\    alb *= 1.0 - 0.4 * tyre * (1.0 - flank) - crisp * (0.35 * groove + 0.4 * rib);
    \\#endif
    \\    float crease = clamp(tint.a * 1.3333 - 0.3333, 0.0, 1.0);
    \\    float open = mix(1.0, crease * mk.b, 0.92);
    \\#ifdef WHEEL_BATCH
    \\    const float ground = 0.0;
    \\#else
    \\    float lift = dot(worldPos - matModel[3].xyz, normalize(matModel[1].xyz));
    \\    float ground = (1.0 - onWheel) * smoothstep(0.62, 0.05, lift);
    \\#endif
    \\    float occ = open * skyVis(n) * (1.0 - 0.45 * ground);
    \\    float nv = max(dot(n, v), 0.001);
    \\    float nvg = max(dot(g, v), 0.001);
    \\    vec3 sunL = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;
    \\    float direct = ndl * shade * mix(0.35, 1.0, crease);
    \\    vec3 amb = irradiance(n) * occ * mix(0.72, 1.0, smoothstep(-0.75, 0.25, n.y));
    \\    float flake = lacquer * carFlake;
    \\    float sheen = max(metal, 0.62 * flake);
    \\    vec3 f0 = mix(vec3(0.04 * (1.0 - paint)), alb, sheen);
    \\    vec2 ab = splitSum(rough, nv);
    \\    vec3 wide = carScene(normalize(mix(r, n, rough * rough)), clamp(rough * 1.25, 0.0, 1.0), top, rim, road * (1.8 + 3.2 * metal));
    \\    vec3 hv = normalize(sunDir + v);
    \\    float fh = 1.0 - max(dot(v, hv), 0.0);
    \\    float fh5 = fh * fh * fh * fh * fh;
    \\    float a = rough * rough;
    \\    float vis = 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\    vec3 lin = alb * (1.0 - sheen) * mix(1.0, 0.1, glass) * (amb + sunL * direct);
    \\    lin += wide * (f0 * ab.x + ab.y * clamp(dot(f0, vec3(16.5)), 0.0, 1.0)) * (mix(occ, sqrt(occ), metal) * (1.0 - 0.7 * rubber) * mix(1.0, 1.25, flake));
    \\    lin += (f0 + (1.0 - f0) * fh5) * min(ggxD(n, hv, max(dot(n, hv), 0.0), a) * vis, 48.0) * 3.14159 * sunL * direct;
    \\    float e = 1.0 - nvg;
    \\    float fc = (mix(0.16, 0.12, glass) + 0.9 * e * e * e * e * e) * paint;
    \\    vec3 rg = reflect(-v, g);
    \\    vec3 pure = alb / max(max(alb.r, max(alb.g, alb.b)), 0.002);
    \\    float vivid = (1.0 - min(pure.r, min(pure.g, pure.b))) * lacquer;
    \\    lin = mix(lin, pure * max(lin.r, max(lin.g, lin.b)), 0.55 * vivid);
    \\    float seen = clamp(1.15 * crease - 0.15, 0.0, 1.0) * mix(1.0, skyVis(g), 0.7);
    \\    vec3 mirrored = carScene(rg, 0.0, top, rim, road) * mix(vec3(1.0), pure, 0.6 * vivid) * seen * (1.0 + 0.7 * glass);
    \\    float body = colDiffuse.a * (tint.a < 0.12 && colDiffuse.a < 0.98 ? 0.22 : 1.0);
    \\    float cover = body + (1.0 - body) * fc;
    \\    lin = lin * (body * (1.0 - fc)) + mirrored * fc;
    \\    float gleam = max(dot(rg, sunDir), 0.0);
    \\    lin += sunL * (paint * shade * smoothstep(0.0, 0.25, dot(g, sunDir)) * (0.04 + 0.96 * fh5) * (9.0 * pow(gleam, 220.0) + 2.0 * pow(gleam, 40.0)));
    \\    float crest = max(lin.r, max(lin.g, lin.b));
    \\    float over = max(crest - 0.36, 0.0);
    \\    lin *= (crest - over + over / (1.0 + 2.0 * over)) / max(crest, 0.001);
    \\    vec3 col = finish(lin / max(cover, 0.01), 0.0);
    \\    float lens = smoothstep(0.2, 0.08, tint.a) * step(0.98, colDiffuse.a) * skyFill.w;
    \\    float heat = smoothstep(0.1, 0.85, texel.r);
    \\    float white = texel.g * texel.g * step(texel.g, texel.r * 0.95);
    \\    vec3 hot = mix(vec3(0.58, 0.012, 0.01), vec3(0.97, 0.05, 0.03), heat) * (0.8 + 0.25 * nv) + white * vec3(0.1, 0.5, 0.36);
    \\    hot += max(lens - 0.9, 0.0) * vec3(0.35, 0.2, 0.13) * (0.35 + 0.65 * heat);
    \\    col = mix(col, hot, clamp(lens * 1.1, 0.0, 1.0));
    \\    finalColor = vec4(airFog(col, dist), cover);
    \\#endif
    \\#else
    \\    vec4 mk = texture(texture1, maskUv);
    \\    vec3 g = normalize(worldNormal);
    \\#ifdef CAR_MESH_NORMALS
    \\    vec3 n = g;
    \\#else
    \\    vec3 tn = texture(texture2, uv).rgb * 2.0 - 1.0;
    \\    vec3 n = dot(tn, tn) < 0.04 ? g : normalize(wheelNormal * tn);
    \\#endif
    \\    if (!gl_FrontFacing) {
    \\        g = -g;
    \\        n = -n;
    \\    }
    \\    n = normalize(n + g * max(0.25 - dot(n, g), 0.0) * 2.0);
    \\    highp vec3 toEye = viewPos - worldPos;
    \\    highp float dist = length(toEye);
    \\    vec3 v = normalize(toEye);
    \\    // Negative U marks polished cabin panes with two sharp studio light cards.
    \\    if (uv.x < -1023.0) {
    \\        vec3 reflection = normalize(transpose(mat3(matModel)) * reflect(-v, n));
    \\        vec2 q = reflection.xz;
    \\        float upper = min(min(q.x - 0.88 * q.y + 0.192, -q.y - 0.315 * q.x - 0.436), q.y + 0.58);
    \\        float lower = min(min(q.y + 0.25, -0.105 - q.y), min(q.y + 0.7 * q.x + 0.51, q.y - 0.3 * q.x + 0.14));
    \\        float panel = smoothstep(-0.005, 0.005, max(upper, lower)) * step(0.45, reflection.y);
    \\        float wall = 0.31 * smoothstep(0.59, 0.80, -q.x) * smoothstep(0.33, 0.45, -q.y);
    \\        vec3 smoked = mix(vec3(0.021, 0.041, 0.037) + wall, vec3(0.96, 1.0, 0.99), panel);
    \\#ifndef CARLAB
    \\        smoked = airFog(smoked * skyResponse.rgb, dist);
    \\#endif
    \\        finalColor = vec4(smoked, 0.99);
    \\        return;
    \\    }
    \\    vec3 base = wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv);
    \\    float glass = 1.0 - step(0.98, colDiffuse.a);
    \\    float paint = 1.0 - smoothstep(0.16, 0.3, mk.r);
    \\    base *= mix(1.0, carTune.z, glass);
    \\    float rough = clamp(mix(mk.r + carFit[2].w, carFit[2].z, paint), 0.03, 1.0);
    \\    float metal = mk.g * smoothstep(carFit[3].x, carFit[3].x + 0.1, mk.g);
    \\    vec3 alb = pow(max(base, vec3(0.065)), vec3(2.2));
    \\    vec3 f0 = mix(vec3(0.04), alb, metal);
    \\    vec3 kd = alb * (1.0 - metal);
    \\    float a = rough * rough;
    \\    float nv = max(dot(n, v), 0.001);
    \\    float near = step(dist, 60.0);
    \\    mat3 toCar = transpose(mat3(matModel));
    \\    float lift = worldPos.y - matModel[3].y;
    \\    float occ = mix(1.0, mk.b * max(clamp(tint.a * 1.3333 - 0.3333, 0.0, 1.0), step(tint.a, 0.12)), carFit[0].z) * mix(carFit[1].x, 1.0, smoothstep(0.0, carFit[1].y, lift)) * mix(1.0, carFit[1].z, smoothstep(0.0, 0.7, -g.y));
    \\    vec2 ab = envBRDF(rough, nv);
    \\    vec3 brdf = f0 * ab.x + ab.y;
    \\    vec3 diffuse = kd * skyResponse.rgb * skyResponse.rgb * carIrradiance(toCar * n) * occ * carFit[0].x * (1.0 - brdf);
    \\#ifndef CARLAB
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\    float sunNdl = ndl * carShadow(worldPos);
    \\    float skyFacing = smoothstep(0.0, 0.85, g.y);
    \\    diffuse *= mix(0.56, 1.18, skyFacing) * (1.0 - 0.30 * sunNdl);
    \\#endif
    \\#ifdef CARLAB
    \\    vec3 key = normalize(v * 0.7 + vec3(-v.z, 1.3, v.x) * 0.75);
    \\    float soft = clamp(dot(n, key) * 0.7 + 0.3, 0.0, 1.0);
    \\    diffuse = diffuse * carLine.x + kd * (soft * soft * carLine.y);
    \\#endif
    \\    vec3 r = reflect(-v, n);
    \\    float horizon = clamp(1.0 + dot(r, g) * carFit[3].y, 0.0, 1.0);
    \\    float specOcc = clamp(pow(nv + occ, exp2(-16.0 * a - 1.0)) - 1.0 + occ, 0.0, 1.0) * horizon;
    \\    float coat = carFit[2].x * paint * near;
    \\    float sharp = step(0.01, coat);
    \\    vec3 rr = toCar * r;
    \\    vec3 env = carShine.w * near > 0.5 ? carEnv(rr, mix(carTune.w * sqrt(rough), carFit[2].y, sharp)) : carIrradiance(rr);
    \\    env *= skyResponse.rgb * skyResponse.rgb;
    \\#ifdef CARLAB
    \\    float strip = smoothstep(0.06, 0.1, rr.y) * (1.0 - smoothstep(0.2, 0.26, rr.y)) * smoothstep(0.35, 0.7, abs(dot(toCar * g, vec3(1.0, 0.0, 0.0))));
    \\    env = env * carLine.w + strip * coat * carLine.z;
    \\#endif
    \\    float singleScatter = ab.x + ab.y;
    \\    vec3 ms = 1.0 + f0 * (1.0 / max(singleScatter, 0.02) - 1.0);
    \\    vec3 col = diffuse + env * brdf * ms * specOcc * carFit[0].y * carShine.x;
    \\    float fc = (0.04 + 0.96 * pow(1.0 - nv, 5.0)) * coat;
    \\    col = col * (1.0 - fc) + env * fc * specOcc;
    \\#ifndef CARLAB
    \\    vec3 h = normalize(sunDir + v);
    \\    float nh = max(dot(n, h), 0.0);
    \\    float a2 = a * a;
    \\    float dd = nh * nh * (a2 - 1.0) + 1.0;
    \\    float spec = a2 / (PI * dd * dd) * 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\    vec3 fs = f0 + (1.0 - f0) * pow(1.0 - max(dot(sunDir, h), 0.0), 5.0);
    \\    vec3 sun = pow(sunLight.rgb, vec3(2.2)) * carFit[3].z;
    \\    vec3 tone = mix(reflGround, reflSky, n.y * 0.5 + 0.5);
    \\    col += (kd / PI + fs * min(spec, 60.0)) * sun * sunNdl * occ + kd * tone * tone * carFit[3].w * occ;
    \\#endif
    \\    col *= carFit[0].w * carShine.z;
    \\    col = max(col, 0.0);
    \\    highp vec3 hdr = col;
    \\    vec3 aces = (hdr * (2.43 * hdr + 0.03)) / (hdr * (2.43 * hdr + 0.59) + 0.14);
    \\    col = mix(clamp(col, 0.0, 1.0), aces, carFit[1].w);
    \\    col = mix(col * 12.92, 1.055 * pow(col, vec3(0.41667)) - 0.055, step(0.0031308, col));
    \\    col = mix(vec3(dot(col, vec3(0.2126, 0.7152, 0.0722))), col, carShine.y);
    \\#ifndef CARLAB
    \\    col = airFog(col, dist);
    \\#endif
    \\    finalColor = vec4(col, colDiffuse.a * (tint.a < 0.12 && colDiffuse.a < 0.98 ? 0.22 : 1.0));
    \\#endif
    \\}
;

const classic_car_head = @import("livery.zig").shader ++
    \\uniform sampler2D texture1;
    \\uniform sampler2D texture2;
    \\#ifdef WHEEL_BATCH
    \\flat in highp mat3 wheelNormal;
    \\#else
    \\uniform highp mat4 matNormal;
    \\uniform mat4 matModel;
    \\#define wheelNormal mat3(matNormal)
    \\#endif
    \\uniform vec3 reflSky;
    \\uniform vec3 reflHorizon;
    \\uniform vec3 reflGround;
    \\uniform vec4 carTune;
    \\uniform vec4 carLine;
    \\#ifdef CAR_OBJECT_NORMAL
    \\const float carNrmTs = 0.0;
    \\#else
    \\uniform float carNrmTs;
    \\#endif
    \\uniform vec3 carCoat;
    \\#define maskUv vec2(uv.x, carCoat.x < -0.5 ? 1.0 - uv.y : uv.y)
    \\uniform vec4 carShine;
    \\uniform vec4 carFit[4];
    \\uniform vec3 carSH[9];
    \\uniform float carRange;
    \\const float PI = 3.14159265;
    \\uniform sampler2D photoSky;
    \\vec3 carIrradiance(vec3 d) {
    \\    vec3 e = carSH[0] + carSH[1] * d.y + carSH[2] * d.z + carSH[3] * d.x + carSH[4] * (d.x * d.y) + carSH[5] * (d.y * d.z) + carSH[6] * (3.0 * d.z * d.z - 1.0) + carSH[7] * (d.x * d.z) + carSH[8] * (d.x * d.x - d.y * d.y);
    \\    return max(e, 0.0);
    \\}
    \\vec3 carEnv(vec3 r, float lod) {
    \\    vec2 euv = vec2(atan(r.z, r.x) * 0.15915 + 0.5, acos(clamp(r.y, -1.0, 1.0)) * 0.31831);
    \\    euv.y = euv.y * carTune.x + carTune.y + (carShine.w - 1.0);
    \\    vec3 e = textureLod(photoSky, euv, lod).rgb;
    \\    return e * e * carRange;
    \\}
    \\vec2 envBRDF(float rough, float nv) {
    \\    vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    \\    float a004 = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
    \\    vec2 ab = vec2(-1.04, 1.04) * a004 + r.zw;
    \\    return ab;
    \\}
    \\
;

const classic_car_light =
    \\#ifndef OPAQUE_CAR
    \\    if (colDiffuse.a > 250.5 / 255.0 && colDiffuse.a < 254.5 / 255.0 && texel.a < 0.5) discard;
    \\#endif
    \\#ifdef MATTE_CARS
    \\    vec3 n = normalize(worldNormal);
    \\    if (!gl_FrontFacing) n = -n;
    \\    vec3 diffuse = tint.rgb * colDiffuse.rgb * texel.rgb;
    \\    if (uv.x < -1023.0) diffuse = vec3(0.035, 0.04, 0.042);
    \\    diffuse *= 0.66 + 0.34 * max(n.y, 0.0);
    \\#ifndef CARLAB
    \\    diffuse = airFog(diffuse, length(viewPos - worldPos));
    \\#endif
    \\    finalColor = vec4(diffuse, colDiffuse.a * tint.a);
    \\#elif !defined(CARLAB)
    \\    vec3 g = normalize(worldNormal);
    \\#ifdef RACE_CAR_MESH
    \\    vec3 n = g;
    \\#else
    \\    vec3 tn = texture(texture2, uv).rgb * 2.0 - 1.0;
    \\    vec3 n = g;
    \\    if (dot(tn, tn) >= 0.04 && uv.x >= -1023.0) {
    \\        if (carNrmTs > 0.5) {
    \\            highp vec3 dp1 = dFdx(worldPos);
    \\            highp vec3 dp2 = dFdy(worldPos);
    \\            highp vec2 du1 = dFdx(uv);
    \\            highp vec2 du2 = dFdy(uv);
    \\            highp vec3 p2 = cross(dp2, g);
    \\            highp vec3 p1 = cross(g, dp1);
    \\            highp vec3 tt = p2 * du1.x + p1 * du2.x;
    \\            highp vec3 bb = p2 * du1.y + p1 * du2.y;
    \\            highp float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-12));
    \\            n = tt * im * tn.x - bb * im * tn.y + g * tn.z;
    \\        } else {
    \\            n = wheelNormal * tn;
    \\        }
    \\    }
    \\#endif
    \\    if (!gl_FrontFacing) {
    \\        g = -g;
    \\        n = -n;
    \\    }
    \\#ifndef RACE_CAR_MESH
    \\    n = normalize(n + g * max(0.25 - dot(n, g), 0.0) * 2.0);
    \\#endif
    \\    highp vec3 toEye = viewPos - worldPos;
    \\    highp float dist = length(toEye);
    \\    vec3 v = toEye / max(dist, 0.001);
    \\    vec3 r = reflect(-v, n);
    \\    vec3 sky = mix(reflHorizon, reflSky, clamp(r.y, 0.0, 1.0));
    \\#ifdef RACE_CAR_PAINT
    \\    vec3 env = mix(reflGround, sky, clamp(0.46 + 3.85 * r.y, 0.0, 1.0));
    \\    float edge = 1.0 - clamp(dot(n, v), 0.0, 1.0);
    \\    if (uv.x < -1023.0) {
    \\        vec3 pane = vec3(0.018, 0.024, 0.028) + env * (0.08 + 0.45 * edge * edge);
    \\        finalColor = vec4(airFog(pane, dist), 0.99);
    \\        return;
    \\    }
    \\    vec3 mk = texture(texture1, maskUv).rgb;
    \\    vec3 base = wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv);
    \\    float gloss = (1.0 - mk.r) * (1.0 - mk.r);
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\#ifdef CAR_WORLD_SHADOWS
    \\    float direct = ndl * sunShadow(n, ndl, dist);
    \\#else
    \\    float direct = ndl * carShadow(worldPos);
    \\#endif
    \\    float paint = clamp(2.14 - 7.14 * mk.r, 0.0, 1.0);
    \\    float skyline = paint * clamp(20.0 * r.y - 3.8, 0.0, 1.0);
    \\    base *= 1.0 - paint * (0.2 + 0.42 * carShine.w * edge) + 0.2 * skyline;
    \\    vec3 col = base * (mix(0.52, 1.0, mk.b) * mix(groundFill.rgb, skyFill.rgb, n.y * 0.5 + 0.5) + 0.56 * direct * sunLight.rgb);
    \\#ifdef OPAQUE_CAR
    \\    const float body = 1.0;
    \\#else
    \\    float body = colDiffuse.a * tint.a;
    \\#endif
    \\    float weight = min((gloss * (0.35 - 0.22 * body + 0.7 * edge * edge * edge) + mk.g * 0.32) * carShine.x + skyline * (1.0 - r.y) * (0.06 + 0.5 * edge), 0.9);
    \\#ifdef OPAQUE_CAR
    \\    const float cover = 1.0;
    \\#else
    \\    float cover = mix(weight, 1.0, body);
    \\#endif
    \\    vec3 specTint = mix(vec3(1.0), base, mk.g * 0.92);
    \\    col = mix(col, env * specTint * (0.62 + 0.46 * skyline), weight / cover);
    \\    float glint = max(dot(r, sunDir), 0.0);
    \\    glint *= glint;
    \\    glint *= glint;
    \\    glint *= glint;
    \\    col += sunLight.rgb * specTint * (glint * glint * gloss * direct * (0.6 * carShine.x));
    \\    col *= carShine.z;
    \\    col.r += clamp(base.r - 2.0 * base.g, 0.0, 1.0) * skyFill.w;
    \\    finalColor = vec4(airFog(col, dist), cover);
    \\#else
    \\    vec3 env = mix(reflGround, sky, smoothstep(-0.12, 0.14, r.y));
    \\    if (uv.x < -1023.0) {
    \\#if !defined(GL_ES) && !defined(MOBILE_ENV)
    \\        if (probeOn != 0.0) env = toDisplay(sceneGloss(r, 0.05));
    \\#else
    \\        if (probeOn > 0.0) {
    \\            float probeLod = 1.0 + 4.0 * clamp(textureLod(texture1, uv, 0.0).r, 0.0, 1.0);
    \\            vec3 probe = textureLod(probeMap, vec2(atan(r.z, r.x) * 0.159155 + 0.5, acos(clamp(r.y, -1.0, 1.0)) * 0.31831), probeLod).rgb;
    \\            env = mix(env, mix(vec3(dot(probe, vec3(0.2126, 0.7152, 0.0722))), probe, 0.4) * 0.8, probeOn);
    \\        }
    \\#endif
    \\        float edge = 1.0 - clamp(dot(n, v), 0.0, 1.0);
    \\        vec3 pane = vec3(0.018, 0.024, 0.028) + env * (0.08 + 0.45 * edge * edge);
    \\        finalColor = vec4(airFog(pane, dist), 0.99);
    \\        return;
    \\    }
    \\    vec3 mk = texture(texture1, maskUv).rgb;
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\    float ndlg = max(dot(g, sunDir), 0.0);
    \\#ifdef CAR_WORLD_SHADOWS
    \\    float shade = sunShadow(n, max(ndl, ndlg), dist);
    \\#else
    \\    float shade = carShadow(worldPos);
    \\#endif
    \\    float direct = ndl * shade;
    \\    vec3 base = wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv);
    \\    vec3 alb = toLinear(base);
    \\    float onWheel = step(1.5, carShine.w);
    \\    float carFlake = carShine.w - 2.0 * onWheel;
    \\    float paint = carCoat.x > 0.5 ? carCoat.y : 1.0 - smoothstep(0.16, 0.3, mk.r);
    \\    float glass = 1.0 - step(0.98, colDiffuse.a);
    \\    float lacquer = paint * (1.0 - glass);
    \\    float rough = mix(clamp(carCoat.x > 0.5 ? mk.r : mix(mk.r, 0.28, paint), 0.06, 1.0), 0.05, glass);
    \\    float coatRough = carCoat.x > 0.5 ? max(carCoat.z, 0.089) : 0.089;
    \\    rough *= 1.0 - skyResponse.w * 0.22 * max(n.y,0.0);
    \\    float mtl = max(clamp(mk.g, 0.0, 1.0) * (1.0 - glass), lacquer * carTune.x * carFlake);
    \\    float rubber = smoothstep(0.6, 0.8, mk.r) * (1.0 - paint) * (1.0 - clamp(mk.g * 4.0, 0.0, 1.0));
    \\#ifndef CAR_WORLD_SHADOWS
    \\    vec3 axle = normalize(matModel[0].xyz);
    \\    vec3 arm = worldPos - matModel[3].xyz;
    \\    float across = dot(arm, axle);
    \\    float flank = smoothstep(0.45, 0.8, abs(dot(g, axle)));
    \\    float tyre = rubber * onWheel;
    \\    float crisp = tyre * (1.0 - smoothstep(5.0, 14.0, dist));
    \\    float groove = smoothstep(0.32, 0.42, abs(fract(across * 21.0) - 0.5)) * (1.0 - flank);
    \\    float rib = smoothstep(0.34, 0.46, abs(fract(length(arm - axle * across) * 38.0) - 0.5)) * flank;
    \\    alb *= 1.0 - 0.4 * tyre * (1.0 - flank) - crisp * (0.35 * groove + 0.4 * rib);
    \\    float facing = 0.55 * max(dot(n, v), 0.0) + 0.225 * (dot(n, sunDir) + 1.0);
    \\    alb *= mix(1.0, mix(carLine.w, 1.12, smoothstep(0.3, 0.92, facing)), lacquer * smoothstep(0.3, 0.6, carFlake) * (1.0 - onWheel));
    \\    alb *= 1.0 - 0.8 * onWheel * (1.0 - rubber) * smoothstep(0.12, 0.6, dot(alb, vec3(0.2126, 0.7152, 0.0722)));
    \\#endif
    \\    float guard = dot(alb, vec3(0.2126, 0.7152, 0.0722));
    \\    guard = 1.0 / (1.0 + 2.1 * guard * guard);
    \\    float ao = mix(1.0, mk.b, 0.75) * skyVis(n);
    \\    float nv = max(dot(n, v), 0.001);
    \\    vec3 hv = normalize(sunDir + v);
    \\    float nh = max(dot(n, hv), 0.0);
    \\    float fh = 1.0 - max(dot(v, hv), 0.0);
    \\    float fh5 = fh * fh * fh * fh * fh;
    \\    float a = rough * rough;
    \\    float a2 = a * a;
    \\    float vis2 = 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\    vec3 f0 = mix(vec3(0.04 * (1.0 - paint)), alb, mtl);
    \\    float f90 = clamp(dot(f0, vec3(16.5)), 0.0, 1.0);
    \\    vec3 fs = f0 + (f90 - f0) * fh5;
    \\    vec2 ab = splitSum(rough, nv);
    \\    vec3 fss = (f0 * ab.x + ab.y * f90) * (1.0 - 0.6 * rubber);
    \\    vec3 kd = alb * (1.0 - mtl) * mix(1.0, 0.08, glass);
    \\    vec3 sunL = toLinear(sunLight.rgb * lightLook.y) * pbrLook.x;
    \\    vec3 amb = irradiance(n) * ao;
    \\    amb = mix(amb, vec3(dot(amb, vec3(0.2126, 0.7152, 0.0722))), clamp(0.75 - 1.5 * n.y, 0.0, 1.0)) * (1.0 + 0.3 * n.y);
    \\    float specOcc = clamp(pow(nv + ao, exp2(-16.0 * a - 1.0)) - 1.0 + ao, 0.0, 1.0);
    \\    float ess = ab.x + ab.y;
    \\    vec3 favg = f0 + (1.0 - f0) / 21.0;
    \\    vec3 fms = fss * favg / (1.0 - (1.0 - ess) * favg);
    \\    vec3 lin = amb * (fms * (1.0 - ess) + kd * (1.0 - fss)) + kd * sunL * (direct * guard);
    \\    lin += fs * min(ggxD(n, hv, nh, a) * vis2, 64.0) * 3.14159 * sunL * direct;
    \\    lin += reflectedSky(normalize(mix(r, n, a)), rough) * fss * (specOcc * mix(carTune.w, 1.0, smoothstep(-0.3, 0.12, r.y)));
    \\    float nvg = max(dot(g, v), 1e-4);
    \\    float ca = coatRough * coatRough;
    \\    float e = 1.0 - nvg;
    \\    float coatBase = mix(carTune.y, 0.12, glass);
    \\    float fc = (coatBase + (1.0 - coatBase) * e * e * e * e * e) * paint;
    \\    float coatOcc = clamp(pow(nvg + ao, exp2(-16.0 * ca - 1.0)) - 1.0 + ao, 0.0, 1.0);
    \\    float vh = max(1.0 - fh, 0.01);
    \\#ifndef CAR_WORLD_SHADOWS
    \\    ca = mix(0.034, ca, glass);
    \\#endif
    \\    float coatSun = min(ggxD(g, hv, max(dot(g, hv), 0.0), ca) * (0.25 / (vh * vh)), 64.0) * 3.14159 * (0.04 + 0.96 * fh5) * paint * ndlg * shade;
    \\    vec3 rg = reflect(-v, g);
    \\    float body = colDiffuse.a * tint.a;
    \\    float cover = body + (1.0 - body) * fc;
    \\#ifndef CAR_WORLD_SHADOWS
    \\    vec3 mirrored = reflectedSky(rg, coatRough);
    \\    float ridge = rg.y - carLine.z - 0.035 * sin(rg.x * 7.0 + rg.z * 5.0);
    \\    float bend = fwidth(ridge);
    \\    float soft = 0.018 + 3.0 * bend;
    \\    float skyline = smoothstep(-soft, soft, ridge);
    \\    float above = skyline * (1.0 - smoothstep(0.0, 0.32, ridge));
    \\    float below = (1.0 - skyline) * smoothstep(-0.6, -0.05, ridge);
    \\    float strength = lacquer * coatOcc * (1.0 - onWheel) / (1.0 + 14.0 * bend);
    \\    float glare = strength * above * carLine.x * (0.3 + 0.7 * smoothstep(0.05, 0.75, e));
    \\    lin = lin * ((1.0 - glare) * (1.0 - carLine.y * strength * below)) + mix(mirrored, toLinear(reflHorizon), 0.45) * (glare * 1.7);
    \\#else
    \\    vec3 mirrored = reflectedSky(rg, coatRough);
    \\#endif
    \\    lin = lin * (body * (1.0 - fc)) + mirrored * (fc * coatOcc * mix(carTune.z, 1.0, smoothstep(-0.1, 0.05, rg.y)));
    \\#ifndef CAR_WORLD_SHADOWS
    \\    float crest = max(lin.r, max(lin.g, lin.b)) / max(cover, 0.01);
    \\    float over = max(crest - 0.42, 0.0);
    \\    lin *= (crest - over + over / (1.0 + 2.6 * over)) / max(crest, 0.001);
    \\#endif
    \\    lin += sunL * coatSun;
    \\    vec3 col = finish(lin / max(cover, 0.01), 0.0);
    \\    float lens = clamp(base.r - 2.0 * base.g, 0.0, 1.0) * skyFill.w;
    \\    col += vec3(1.0, 0.1 * lens, 0.05 * lens) * lens;
    \\    finalColor = vec4(airFog(col, dist), cover);
    \\#endif
    \\#else
    \\    vec4 mk = texture(texture1, maskUv);
    \\    vec3 g = normalize(worldNormal);
    \\#ifdef CAR_MESH_NORMALS
    \\    vec3 n = g;
    \\#else
    \\    vec3 tn = texture(texture2, uv).rgb * 2.0 - 1.0;
    \\    vec3 n = dot(tn, tn) < 0.04 ? g : normalize(wheelNormal * tn);
    \\#endif
    \\    if (!gl_FrontFacing) {
    \\        g = -g;
    \\        n = -n;
    \\    }
    \\    n = normalize(n + g * max(0.25 - dot(n, g), 0.0) * 2.0);
    \\    highp vec3 toEye = viewPos - worldPos;
    \\    highp float dist = length(toEye);
    \\    vec3 v = normalize(toEye);
    \\    // Negative U marks polished cabin panes with two sharp studio light cards.
    \\    if (uv.x < -1023.0) {
    \\        vec3 reflection = normalize(transpose(mat3(matModel)) * reflect(-v, n));
    \\        vec2 q = reflection.xz;
    \\        float upper = min(min(q.x - 0.88 * q.y + 0.192, -q.y - 0.315 * q.x - 0.436), q.y + 0.58);
    \\        float lower = min(min(q.y + 0.25, -0.105 - q.y), min(q.y + 0.7 * q.x + 0.51, q.y - 0.3 * q.x + 0.14));
    \\        float panel = smoothstep(-0.005, 0.005, max(upper, lower)) * step(0.45, reflection.y);
    \\        float wall = 0.31 * smoothstep(0.59, 0.80, -q.x) * smoothstep(0.33, 0.45, -q.y);
    \\        vec3 smoked = mix(vec3(0.021, 0.041, 0.037) + wall, vec3(0.96, 1.0, 0.99), panel);
    \\#ifndef CARLAB
    \\        smoked = airFog(smoked * skyResponse.rgb, dist);
    \\#endif
    \\        finalColor = vec4(smoked, 0.99);
    \\        return;
    \\    }
    \\    vec3 base = wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv);
    \\    float glass = 1.0 - step(0.98, colDiffuse.a);
    \\    float paint = 1.0 - smoothstep(0.16, 0.3, mk.r);
    \\    base *= mix(1.0, carTune.z, glass);
    \\    float rough = clamp(mix(mk.r + carFit[2].w, carFit[2].z, paint), 0.03, 1.0);
    \\    float metal = mk.g * smoothstep(carFit[3].x, carFit[3].x + 0.1, mk.g);
    \\    vec3 alb = pow(max(base, vec3(0.065)), vec3(2.2));
    \\    vec3 f0 = mix(vec3(0.04), alb, metal);
    \\    vec3 kd = alb * (1.0 - metal);
    \\    float a = rough * rough;
    \\    float nv = max(dot(n, v), 0.001);
    \\    float near = step(dist, 60.0);
    \\    mat3 toCar = transpose(mat3(matModel));
    \\    float lift = worldPos.y - matModel[3].y;
    \\    float occ = mix(1.0, mk.b, carFit[0].z) * mix(carFit[1].x, 1.0, smoothstep(0.0, carFit[1].y, lift)) * mix(1.0, carFit[1].z, smoothstep(0.0, 0.7, -g.y));
    \\    vec2 ab = envBRDF(rough, nv);
    \\    vec3 brdf = f0 * ab.x + ab.y;
    \\    vec3 diffuse = kd * skyResponse.rgb * skyResponse.rgb * carIrradiance(toCar * n) * occ * carFit[0].x * (1.0 - brdf);
    \\#ifndef CARLAB
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\    float sunNdl = ndl * carShadow(worldPos);
    \\    float skyFacing = smoothstep(0.0, 0.85, g.y);
    \\    diffuse *= mix(0.56, 1.18, skyFacing) * (1.0 - 0.30 * sunNdl);
    \\#endif
    \\#ifdef CARLAB
    \\    vec3 key = normalize(v * 0.7 + vec3(-v.z, 1.3, v.x) * 0.75);
    \\    float soft = clamp(dot(n, key) * 0.7 + 0.3, 0.0, 1.0);
    \\    diffuse = diffuse * carLine.x + kd * (soft * soft * carLine.y);
    \\#endif
    \\    vec3 r = reflect(-v, n);
    \\    float horizon = clamp(1.0 + dot(r, g) * carFit[3].y, 0.0, 1.0);
    \\    float specOcc = clamp(pow(nv + occ, exp2(-16.0 * a - 1.0)) - 1.0 + occ, 0.0, 1.0) * horizon;
    \\    float coat = carFit[2].x * paint * near;
    \\    float sharp = step(0.01, coat);
    \\    vec3 rr = toCar * r;
    \\    vec3 env = carShine.w * near > 0.5 ? carEnv(rr, mix(carTune.w * sqrt(rough), carFit[2].y, sharp)) : carIrradiance(rr);
    \\    env *= skyResponse.rgb * skyResponse.rgb;
    \\#ifdef CARLAB
    \\    float strip = smoothstep(0.06, 0.1, rr.y) * (1.0 - smoothstep(0.2, 0.26, rr.y)) * smoothstep(0.35, 0.7, abs(dot(toCar * g, vec3(1.0, 0.0, 0.0))));
    \\    env = env * carLine.w + strip * coat * carLine.z;
    \\#endif
    \\    float singleScatter = ab.x + ab.y;
    \\    vec3 ms = 1.0 + f0 * (1.0 / max(singleScatter, 0.02) - 1.0);
    \\    vec3 col = diffuse + env * brdf * ms * specOcc * carFit[0].y * carShine.x;
    \\    float fc = (0.04 + 0.96 * pow(1.0 - nv, 5.0)) * coat;
    \\    col = col * (1.0 - fc) + env * fc * specOcc;
    \\#ifndef CARLAB
    \\    vec3 h = normalize(sunDir + v);
    \\    float nh = max(dot(n, h), 0.0);
    \\    float a2 = a * a;
    \\    float dd = nh * nh * (a2 - 1.0) + 1.0;
    \\    float spec = a2 / (PI * dd * dd) * 0.5 / max(mix(2.0 * ndl * nv, ndl + nv, a), 0.0001);
    \\    vec3 fs = f0 + (1.0 - f0) * pow(1.0 - max(dot(sunDir, h), 0.0), 5.0);
    \\    vec3 sun = pow(sunLight.rgb, vec3(2.2)) * carFit[3].z;
    \\    vec3 tone = mix(reflGround, reflSky, n.y * 0.5 + 0.5);
    \\    col += (kd / PI + fs * min(spec, 60.0)) * sun * sunNdl * occ + kd * tone * tone * carFit[3].w * occ;
    \\#endif
    \\    col *= carFit[0].w * carShine.z;
    \\    col = max(col, 0.0);
    \\    highp vec3 hdr = col;
    \\    vec3 aces = (hdr * (2.43 * hdr + 0.03)) / (hdr * (2.43 * hdr + 0.59) + 0.14);
    \\    col = mix(clamp(col, 0.0, 1.0), aces, carFit[1].w);
    \\    col = mix(col * 12.92, 1.055 * pow(col, vec3(0.41667)) - 0.055, step(0.0031308, col));
    \\    col = mix(vec3(dot(col, vec3(0.2126, 0.7152, 0.0722))), col, carShine.y);
    \\#ifndef CARLAB
    \\    col = airFog(col, dist);
    \\#endif
    \\    finalColor = vec4(col, colDiffuse.a * tint.a);
    \\#endif
    \\}
;

const classic_car = "#version 330\n#define CLASSIC_CAR" ++ lit_fs_head["#version 330".len..] ++ classic_car_head ++ lit_fs_fog ++ lit_fs_start ++
    (if (assets.mobile) "\n#define CAR_WORLD_SHADOWS\n" else "") ++
    (if (@import("build_info").matte_cars) "\n#define MATTE_CARS\n" else "\n") ++ classic_car_light;

const lit_fs_car = lit_fs_head ++ lit_fs_car_head ++ lit_fs_fog ++ lit_fs_start ++
    (if (assets.mobile) "\n#define CAR_WORLD_SHADOWS\n" else "") ++
    (if (@import("build_info").matte_cars) "\n#define MATTE_CARS\n" else "\n") ++ lit_fs_car_light;
const lit_fs_car_lab = "#version 330\n#define CARLAB" ++ lit_fs_car["#version 330".len..];

const sky_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\out vec3 dir;
    \\void main() {
    \\    dir = vertexPosition;
    \\    vec4 p = mvp * vec4(vertexPosition, 1.0);
    \\    gl_Position = p.xyww;
    \\}
;

const sky_header = "#version 330\nin vec3 dir;\nout vec4 finalColor;\nuniform vec3 skyZenith;\nuniform vec3 sunDir;\nuniform float time;\nuniform float prism;\nuniform vec4 atmosphere;\nuniform vec3 hazeCol;\nuniform float skyMode;\nuniform float photoYaw;\nuniform sampler2D photoSky;\n" ++ common_fs ++
    \\uniform sampler2D cloudTex;
    \\float fbm(vec2 p) {
    \\    return texture(cloudTex, p * 0.125).r;
    \\}
    \\
;

const sky_body =
    \\vec3 panoramaRadiance(vec3 ph) {
    \\    vec3 qa = 2.51 - 2.43 * ph;
    \\    vec3 qb = 0.03 - 0.59 * ph;
    \\    return (-qb + sqrt(qb * qb + 0.56 * ph * qa)) / (2.0 * qa * max(exposure, 0.01));
    \\}
    \\void main() {
    \\    vec3 d = normalize(dir);
    \\#ifdef CLOUD_BAKE
    \\    if (skyMode < 0.0) {
    \\        vec3 sky = environmentSky(d, clamp(d.y, 0.0, 1.0));
    \\        finalColor = vec4(sky, 1.0);
    \\        return;
    \\    }
    \\#endif
    \\#ifndef FLAT_PHOTO_SKY
    \\    float h = clamp(d.y, 0.0, 1.0);
    \\    if (skyMode < 0.0) {
    \\        finalColor = vec4(environmentSky(d, h), 1.0);
    \\        return;
    \\    }
    \\    if (prism > 0.5) {
    \\        vec3 pc = mix(fogColor * 1.22 + vec3(0.03), fogColor * 0.5, pow(h, 0.55));
    \\        float ps = max(dot(d, sunDir), 0.0);
    \\        pc += vec3(1.0, 0.98, 0.92) * (pow(ps, 64.0) * 0.5 + pow(ps, 6.0) * 0.08);
    \\        if (d.y < 0.0) pc = fogColor * 1.22 + vec3(0.03);
    \\        finalColor = vec4(grade(pc), 1.0);
    \\        return;
    \\    }
    \\#endif
    \\    vec2 puv = vec2(0.0);
    \\    vec2 photoDx = vec2(0.0);
    \\    vec2 photoDy = vec2(0.0);
    \\#ifndef FLAT_PHOTO_SKY
    \\    if (skyMode > 0.5)
    \\#endif
    \\    {
    \\        float turn = (atan(d.z, d.x) - photoYaw) / (2.0 * PI) + 0.5;
    \\        puv = vec2(turn, acos(clamp(d.y, 0.012, 1.0)) / (PI * 0.5556));
    \\        photoDx = dFdx(puv);
    \\        photoDy = dFdy(puv);
    \\        photoDx.x -= round(photoDx.x);
    \\        photoDy.x -= round(photoDy.x);
    \\        photoDx.x += 0.09 * (1.0 - smoothstep(-0.03, 0.05, d.y));
    \\    }
    \\#ifndef FLAT_PHOTO_SKY
    \\    if (skyMode > 0.5)
    \\#endif
    \\    {
    \\        vec3 ph = textureGrad(photoSky, vec2(fract(puv.x), min(puv.y, 0.998)), photoDx, photoDy).rgb;
    \\        ph = min(pow(ph, vec3(2.2)), vec3(0.95));
    \\#if defined(CLOUD_BAKE) || !defined(FLAT_PHOTO_SKY)
    \\        if (weather.x > 0.0) ph = scatteredDaylight(ph, d, clamp(d.y, 0.0, 1.0));
    \\#endif
    \\#ifndef FLAT_PHOTO_SKY
    \\        if (atmosphere.w > 0.0) {
    \\            // Blend in tone-mapped linear space. Pale cloud highlights
    \\            // retain their contrast overhead while distant clouds pick up haze.
    \\            float towardHorizon = 1.0 - smoothstep(0.012, 0.54, h);
    \\            float clearSky = 1.0 - smoothstep(0.42, 0.79, ph.r);
    \\            vec3 air = mix(skyZenith, hazeCol, towardHorizon);
    \\            ph = mix(ph, air, atmosphere.w * (0.37 * clearSky + 0.47 * towardHorizon));
    \\        }
    \\#endif
    \\        // The HDR post pass alone needs to undo the panorama's baked tone curve.
    \\        ph += vec3(0.07, 0.11, 0.12) * (1.0 - smoothstep(0.02, 0.2, ph.r));
    \\        ph = mix(vec3(dot(ph, vec3(0.2126, 0.7152, 0.0722))), ph, 0.8);
    \\#ifdef FLAT_PHOTO_SKY
    \\        vec3 sky = gradeMapped(ph);
    \\#else
    \\#ifndef GL_ES
    \\        float bright = dot(ph, vec3(0.2126, 0.7152, 0.0722));
    \\        ph *= 1.0 - 0.42 * max(bright - 0.46, 0.0) / max(bright, 0.01);
    \\#endif
    \\        vec3 sky = postFx <= 0.5 && exposure >= 0.01 ? gradeMapped(ph) : grade(panoramaRadiance(ph));
    \\#endif
    \\        sky = mix(sky, hazeCol, (1.0 - smoothstep(-0.01, 0.075, d.y)) * step(1.5, skyMode));
    \\        finalColor = vec4(sky, 1.0);
    \\        return;
    \\    }
    \\#ifndef FLAT_PHOTO_SKY
    \\    float haze = atmosphere.x;
    \\    vec3 zenith = skyZenith;
    \\    vec3 horizon = haze > 0.0 ? hazeCol : mix(fogColor, vec3(0.42, 0.62, 0.9), 0.18);
    \\    vec3 col = mix(horizon, zenith, pow(h, 0.42));
    \\    if (haze > 0.0) col = mix(col, horizon * 1.08 + 0.03, (1.0 - smoothstep(0.0, 0.24, h)) * 0.65);
    \\    float s = max(dot(d, sunDir), 0.0);
    \\    float s4 = s * s;
    \\    s4 *= s4;
    \\    float s8 = s4 * s4;
    \\    col += vec3(1.0, 0.92, 0.75) * (solarDisc(length(discRay(d, sunDir) - sunDir)) * atmosphere.y + s8 * s8 * s8 * 0.35 + s4 * (0.08 + 0.12 * haze));
    \\    if (d.y > 0.0) {
    \\        vec2 p = d.xz / (d.y + atmosphere.z) * 0.9 + vec2(time * 0.006, time * 0.002);
    \\        vec2 q = p * 1.6;
    \\        q += (fbm(vec2(q.x * 0.31 - q.y * 0.23, q.x * 0.23 + q.y * 0.31) + 3.7) - 0.5) * 1.3;
    \\        float n = fbm(q);
    \\        float cover = smoothstep(0.53 - 0.05 * haze, 0.69 + 0.06 * haze, n) * smoothstep(0.0, 0.18, d.y);
    \\        float shade = smoothstep(0.5, 0.88, fbm(q + vec2(0.06, 0.04)));
    \\        vec3 cloud = mix(vec3(1.0, 1.0, 1.02), vec3(0.74, 0.80, 0.92), shade * 0.8);
    \\        cloud += vec3(1.0, 0.9, 0.7) * s8 * 0.4;
    \\        col = mix(col, cloud, cover);
    \\    } else {
    \\        col = mix(horizon, vec3(0.42, 0.50, 0.44), smoothstep(0.0, 0.25, -d.y));
    \\    }
    \\    finalColor = vec4(grade(col), 1.0);
    \\#endif
    \\}
;

const sky_fs = sky_header ++ "\n" ++ skycache.disc_glsl ++ "\n" ++ @embedFile("environment.glsl") ++ "\n" ++ sky_body;
const cache_sky_fs = "#version 330\n#define FLAT_PHOTO_SKY\n#define CLOUD_BAKE" ++ sky_header["#version 330".len..] ++ "\n" ++ skycache.disc_glsl ++ "\n" ++ @embedFile("environment.glsl") ++ "\n" ++ sky_body;
const photo_sky_fs = "#version 330\n#define FLAT_PHOTO_SKY" ++ sky_header["#version 330".len..] ++ "\n" ++ sky_body;

pub const Surface = struct {
    roughness: f32 = 0.78,
    metallic: f32 = 0,
};

pub const CarMaps = struct {
    normal: rl.Texture2D,
    mask: rl.Texture2D,
    masks: [64]rl.Texture2D = std.mem.zeroes([64]rl.Texture2D),
    normals: [64]rl.Texture2D = std.mem.zeroes([64]rl.Texture2D),
    coats: [64][2]f32 = std.mem.zeroes([64][2]f32),
    coat_file: bool = false,
    has_tangent_maps: bool = false,
    mask_flipped: bool = false,

    pub fn load(dir: []const u8, name: []const u8, part: []const u8) ?CarMaps {
        const normal = carMap(dir, name, part, "nrm") orelse return null;
        const mask = carMap(dir, name, part, "mat") orelse {
            rl.UnloadTexture(normal);

            return null;
        };
        var maps: CarMaps = .{ .normal = normal, .mask = mask };
        var tag: [8]u8 = undefined;

        for (1..maps.masks.len) |j| {
            const kind = std.fmt.bufPrint(&tag, "k{d}", .{j}) catch break;

            maps.masks[j] = carMap(dir, name, part, kind) orelse std.mem.zeroes(rl.Texture2D);

            const nkind = std.fmt.bufPrint(&tag, "n{d}", .{j}) catch break;

            maps.normals[j] = carMap(dir, name, part, nkind) orelse std.mem.zeroes(rl.Texture2D);
            if (maps.normals[j].id != 0) maps.has_tangent_maps = true;
        }

        maps.loadCoats(dir, name, part);

        return maps;
    }

    fn loadCoats(maps: *CarMaps, dir: []const u8, name: []const u8, part: []const u8) void {
        var buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.coat", .{ dir, name, part }, 0) catch return;

        if (!assets.exists(path)) return;

        const text = rl.LoadFileText(path.ptr) orelse return;

        defer rl.UnloadFileText(text);

        maps.coat_file = true;

        var lines = std.mem.tokenizeAny(u8, std.mem.span(text), "\r\n");

        while (lines.next()) |line| {
            var it = std.mem.tokenizeAny(u8, line, " \t");
            const j = std.fmt.parseInt(usize, it.next() orelse continue, 10) catch continue;
            const factor = std.fmt.parseFloat(f32, it.next() orelse "1") catch 1;
            const rough = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

            if (j < maps.coats.len) maps.coats[j] = .{ factor, rough };
        }
    }

    pub fn coatFor(m: *const CarMaps, material: c_int) [3]f32 {
        const j: usize = @intCast(@max(material, 0));

        if (!m.coat_file or j >= m.coats.len) return .{ if (m.mask_flipped) -1 else 0, 0, 0 };

        return .{ 1, m.coats[j][0], m.coats[j][1] };
    }

    pub fn maskFor(m: *const CarMaps, material: c_int) rl.Texture2D {
        const j: usize = @intCast(@max(material, 0));

        return if (j < m.masks.len and m.masks[j].id != 0) m.masks[j] else m.mask;
    }

    pub fn normalFor(m: *const CarMaps, material: c_int) rl.Texture2D {
        const j: usize = @intCast(@max(material, 0));

        return if (j < m.normals.len and m.normals[j].id != 0) m.normals[j] else m.normal;
    }

    pub fn tangentFor(m: *const CarMaps, material: c_int) f32 {
        const j: usize = @intCast(@max(material, 0));

        return if (j < m.normals.len and m.normals[j].id != 0) 1 else 0;
    }

    pub fn unload(m: CarMaps) void {
        rl.UnloadTexture(m.normal);
        rl.UnloadTexture(m.mask);

        for (m.masks ++ m.normals) |t| {
            if (t.id != 0) rl.UnloadTexture(t);
        }
    }
};

fn carMap(dir: []const u8, name: []const u8, part: []const u8, kind: []const u8) ?rl.Texture2D {
    var buf: [512]u8 = undefined;

    if (assets.mobile) {
        const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.{s}.etc", .{ dir, name, part, kind }, 0) catch return null;

        if (!assets.exists(path)) return null;

        const packed_tex = etc.load(path) orelse return null;

        rl.SetTextureFilter(packed_tex, rl.TEXTURE_FILTER_ANISOTROPIC_4X);

        return packed_tex;
    }

    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.{s}.png", .{ dir, name, part, kind }, 0) catch return null;

    if (!assets.exists(path)) return null;

    var tex = rl.LoadTexture(path.ptr);

    if (tex.id == 0) return null;

    rl.GenTextureMipmaps(&tex);
    mips.surface(tex);

    return tex;
}

const CarShader = struct {
    wrap: c_int = -1,
    shader: rl.Shader,
    locs: Locs,
    sky: c_int,
    horizon: c_int,
    ground: c_int,
    line: c_int = -1,
    tune: c_int,
    shine: c_int,
    photo: c_int,
    sh: c_int,
    fit: c_int,
    range: c_int,
    normal: c_int,
    nrm_ts: c_int = -1,
    coat: c_int = -1,
    probe: c_int = -1,
    probe_on: c_int = -1,
};

const paint_defines = [_][]const u8{
    "",
    "\n#define OPAQUE_CAR",
    "\n#define RACE_CAR_PAINT",
    "\n#define OPAQUE_CAR\n#define RACE_CAR_PAINT",
    "\n#define RACE_CAR_MESH\n#define RACE_CAR_PAINT",
    "\n#define OPAQUE_CAR\n#define RACE_CAR_MESH\n#define RACE_CAR_PAINT",
    "\n#define CAR_OBJECT_NORMAL\n#define RACE_CAR_PAINT",
    "\n#define OPAQUE_CAR\n#define CAR_OBJECT_NORMAL\n#define RACE_CAR_PAINT",
};

fn paintFragment(comptime family: usize, comptime classic: bool) [:0]const u8 {
    const source = if (classic) classic_car else lit_fs_car;

    return "#version 330" ++ paint_defines[family] ++ source["#version 330".len..];
}
// A front pair and up to two rear axles share the same VAO and finish.
// Keep the body shader free of indexed matrices. Wheels get the exact
// inverse transpose for each pose, including tyre deformation.
const wheel_offset = 8;
const classic_offset = if (assets.mobile) 2 * wheel_offset else 1;
const car_program_count = 2 * classic_offset;
const car_vs = "#version 330\n" ++ (if (assets.mobile) "" else "invariant gl_Position;\n") ++ "out highp vec3 wrapPoint;\n" ++ replaceAll(lit_rigid_vs["#version 330".len..], "void main() {", "void main() {\n    wrapPoint = vertexPosition;") ++ "\n";
const car_depth_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\invariant gl_Position;
    \\void main() {
    \\    vec4 p = vec4(vertexPosition, 1.0);
    \\    gl_Position = mvp * p;
    \\}
;
const car_depth_fs = "#version 330\nvoid main() {}\n";
var car_depth: ?struct { shader: rl.Shader, mvp: c_int } = null;
pub var car_close = false;
const wheel_vs = "#version 330\n#define WHEEL_BATCH" ++ car_vs["#version 330".len..];

fn carProgram(comptime fragment: [:0]const u8, wheels: bool, mode: SceneryMode) rl.Shader {
    if (assets.mobile and wheels) {
        const wheel_fs = "#version 330\n#define WHEEL_BATCH" ++ fragment["#version 330".len..];
        return sceneShader(wheel_vs, wheel_fs, mode);
    }
    return sceneShader(car_vs, fragment, mode);
}
pub var race_car_paint = assets.mobile;

var depth_fast: ?u8 = null;

fn depthFast() u8 {
    if (depth_fast == null) depth_fast = if (@import("walkcam.zig").setting("DF_DEPTHFAST", "debug.df.depthfast")) |f| @intFromFloat(f) else 1;

    return depth_fast.?;
}

var car_kind_force: ?u8 = null;

fn carKindForce() u8 {
    if (car_kind_force == null) car_kind_force = if (@import("walkcam.zig").setting("DF_CARKIND", "debug.df.carkind")) |f| @intFromFloat(f) else 0;

    return car_kind_force.?;
}
pub var race_vehicle = false;

fn phonePaint() bool {
    return !assets.mobile and std.c.getenv("DF_PHONEPAINT") != null;
}

pub var race_car_distant = false;
var generic_car_shaders: [car_program_count]?CarShader = @splat(null);
var car_dirty: [car_program_count]bool = @splat(true);
var car_eye = [3]f32{ 0, 0, 0 };
pub var car_tune = [4]f32{ 0.45, 0.08, 0.25, 0.65 };
pub var car_lab_line = [4]f32{ 0.15, 1.5, 18, 0.42 };
pub var car_line = [4]f32{ 0.84, 0.65, 0.25, 0.38 };
pub var car_flake: f32 = 1;
pub var car_classic = false;
pub var car_wheel = false;
pub var car_lamps: f32 = 0;
pub var car_brake: f32 = 0;
const car_night = .{ .dim = @as(f32, 0.1), .fill = @as(f32, 0.45), .lamp = @as(f32, 1.5), .day = @as(f32, 0.8), .brake = @as(f32, 1.1), .classic = @as(f32, 2.6) };
pub var car_look = [4]f32{ 1, 1, 1, 1 };
var canyon_fill: ?f32 = null;
var glass_maps: ?CarMaps = null;
var car_photo = [2]f32{ 0, 0 };
pub var car_lab = false;
pub const car_fit_names = [16][]const u8{ "diffuse", "spec", "ao", "exposure", "floor", "floor_h", "down", "aces", "coat", "coat_lod", "paint_rough", "rough_b", "metal", "horizon", "sun", "track" };
pub var car_fit = [16]f32{ 1.65, 0.85, 0.75, 1.18, 0.996, 0.364, 0.994, 0.25, 0.52, 1.8, 0.28, -0.002, 0.0, 1.6, 0.48, 0.15 };
pub var car_env: f32 = 1;
var car_studio_warmth: f32 = 0.0;
var car_studio_deck_warmth: f32 = 0.0;

pub fn setCarFit(spec: []const u8) void {
    var it = std.mem.tokenizeAny(u8, spec, ",; \n");

    while (it.next()) |pair| {
        const eq = std.mem.indexOfScalar(u8, pair, '=') orelse continue;

        for (car_fit_names, 0..) |name, i| {
            if (std.mem.eql(u8, name, pair[0..eq])) car_fit[i] = std.fmt.parseFloat(f32, pair[eq + 1 ..]) catch car_fit[i];
        }

        if (std.mem.eql(u8, "env", pair[0..eq])) car_env = std.fmt.parseFloat(f32, pair[eq + 1 ..]) catch car_env;
        if (std.mem.eql(u8, "studio_warmth", pair[0..eq])) car_studio_warmth = std.fmt.parseFloat(f32, pair[eq + 1 ..]) catch car_studio_warmth;
        if (std.mem.eql(u8, "studio_deck_warmth", pair[0..eq])) car_studio_deck_warmth = std.fmt.parseFloat(f32, pair[eq + 1 ..]) catch car_studio_deck_warmth;
    }

    car_dirty = @splat(true);
}

fn mapExposure(exposure: f32, radiance: [3]f32) [3]f32 {
    var c: [3]f32 = undefined;

    for (&c, radiance) |*o, v| {
        const x = v * exposure;

        o.* = std.math.clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1);
    }

    return c;
}

fn panoramaRadiance(exposure: f32, ph: [3]f32) [3]f32 {
    var c: [3]f32 = undefined;

    for (&c, ph) |*o, v| {
        const x = @min(v, 0.95);
        const qa = 2.51 - 2.43 * x;
        const qb = 0.03 - 0.59 * x;

        o.* = (-qb + @sqrt(qb * qb + 0.56 * x * qa)) / (2 * qa * @max(exposure, 0.01));
    }

    return c;
}

fn gradeColor(r: *const Renderer, c0: [3]f32) [3]f32 {
    return gradeLinear(r, mapExposure(r.exposure, c0));
}

fn gradeLinear(r: *const Renderer, c: [3]f32) [3]f32 {
    const l = c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722;
    const chroma = @max(c[0], @max(c[1], c[2])) - @min(c[0], @min(c[1], c[2]));
    const k = r.grade_sat + (1 - chroma) * 0.12;
    const t = std.math.clamp((l - 0.12) / 0.58, 0, 1);
    const warm = t * t * (3 - 2 * t);
    const cool = [3]f32{ 0.99, 0.995, 1.012 };
    const hot = [3]f32{ 1.01, 1.0, 0.988 };
    var out: [3]f32 = undefined;

    for (&out, 0..) |*o, i| {
        var x = l + (c[i] - l) * k;

        x *= cool[i] + (hot[i] - cool[i]) * warm;
        x = x + (x * x * (3 - 2 * x) - x) * 0.3;
        x = @max(x - 0.018, 0) * 1.018;
        x *= r.grade_tint[i];
        o.* = std.math.pow(f32, std.math.clamp(x, 0, 1), 1.0 / 2.2);
    }

    return out;
}

const ActorProgram = struct {
    shader: rl.Shader,
    locs: Locs,
    bones: c_int,
    key: c_int,
    rim: c_int,
    look: c_int,
    side: c_int,
    form: c_int,
    mask: c_int,
    tint: c_int,
    mean: c_int,
    tinted: c_int,
    ready: bool = false,
    burst: [2][3]f32 = @splat(@splat(0)),
    mark_loc: c_int,
    hide_loc: c_int,
    last_hide: f32 = 0,

    fn init(comptime fragment: [:0]const u8, mode: SceneryMode) ?ActorProgram {
        const sh = sceneShader(actor_vs, fragment, mode);

        if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return null;

        sh.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEIDS)] = rl.GetShaderLocationAttrib(sh, "vertexBoneIndices");
        sh.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEWEIGHTS)] = rl.GetShaderLocationAttrib(sh, "vertexBoneWeights");
        attachSky(sh);

        const bones = rl.GetShaderLocation(sh, "boneMatrices");

        if (bones < 0) {
            rl.UnloadShader(sh);

            return null;
        }

        return .{
            .shader = sh,
            .locs = locsFor(sh),
            .bones = bones,
            .key = rl.GetShaderLocation(sh, "actorKey"),
            .rim = rl.GetShaderLocation(sh, "actorRim"),
            .look = rl.GetShaderLocation(sh, "actorLook"),
            .hide_loc = rl.GetShaderLocation(sh, "personHide"),
            .side = rl.GetShaderLocation(sh, "actorSide"),
            .form = rl.GetShaderLocation(sh, "actorForm"),
            .mark_loc = rl.GetShaderLocation(sh, "wound[0]"),
            .mask = rl.GetShaderLocation(sh, "partMask"),
            .tint = rl.GetShaderLocation(sh, "partTint"),
            .mean = rl.GetShaderLocation(sh, "partMean"),
            .tinted = rl.GetShaderLocation(sh, "tinted"),
        };
    }
};

const ActorParts = struct { mask: rl.Texture2D, tints: [3][4]f32, mean: [3]f32 };
var actor_parts: ?ActorParts = null;

pub const Stage = struct {
    dir: Vec3,
    key: [3]f32,
    sky: [3]f32,
    ground: [3]f32,
    fill: [3]f32,
    fill_dir: Vec3,
    rim: [3]f32,
    wrap: f32,

    fn irradiance(s: Stage) [9][3]f32 {
        var out: [9][3]f32 = @splat(@splat(0));

        for (0..3) |c| {
            out[0][c] = (s.sky[c] + s.ground[c] + s.fill[c]) * 0.5;
            out[1][c] = s.fill[c] * 0.5 * s.fill_dir.x;
            out[2][c] = (s.sky[c] - s.ground[c] + s.fill[c] * s.fill_dir.y) * 0.5;
            out[3][c] = s.fill[c] * 0.5 * s.fill_dir.z;
        }

        return out;
    }
};

// vmhands binds the same three joints in order for every vertex.
const HandProgram = struct {
    shader: rl.Shader,
    locs: Locs,
    bones: c_int,
    mask: c_int,
    tint: c_int,
    mean: c_int,
    tinted: c_int,
    ready: bool = false,

    fn init(mode: SceneryMode) ?HandProgram {
        const vertex = "#version 330\n#define HAND_SKIN" ++ (if (assets.mobile) held_define else "") ++ lit_vs["#version 330".len..];
        // Keep the wet-surface response of the opaque model shader. The
        // hands never use the track textures or normal map here.
        const fragment = "#version 330\n#define OPEN_ROAD\n#define HAND_SKIN" ++ (if (assets.mobile) held_define else "") ++ model_head["#version 330".len..] ++ lit_fs_fog ++ lit_fs_start ++ "\n" ++ lit_fs_surface ++ "\n" ++ lit_fs_tint ++ lit_fs_light;
        const sh = sceneShader(vertex, fragment, mode);
        if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return null;
        sh.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEWEIGHTS)] = rl.GetShaderLocationAttrib(sh, "vertexBoneWeights");
        attachSky(sh);
        const bones = rl.GetShaderLocation(sh, "boneMatrices");
        if (bones < 0 or sh.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEWEIGHTS)] < 0) {
            rl.UnloadShader(sh);
            return null;
        }
        return .{
            .shader = sh,
            .locs = locsFor(sh),
            .bones = bones,
            .mask = rl.GetShaderLocation(sh, "partMask"),
            .tint = rl.GetShaderLocation(sh, "partTint"),
            .mean = rl.GetShaderLocation(sh, "partMean"),
            .tinted = rl.GetShaderLocation(sh, "tinted"),
        };
    }
};

const GunProgram = struct {
    shader: rl.Shader,
    locs: Locs,
    mr: c_int,
    emission: c_int,
    air: c_int,
    ready: bool = false,

    fn init(comptime fragment: [:0]const u8, mode: SceneryMode) ?GunProgram {
        const sh = if (assets.mobile) sceneShader("#version 330" ++ held_define ++ lit_rigid_vs["#version 330".len..], "#version 330" ++ held_define ++ fragment["#version 330".len..], mode) else sceneShader(lit_rigid_vs, fragment, mode);
        if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return null;
        const locs = locsFor(sh);
        attachSky(sh);
        const mask_unit: c_int = part_slot;
        const glow_unit: c_int = emission_slot;
        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "partMask"), &mask_unit, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "emissionMap"), &glow_unit, rl.SHADER_UNIFORM_INT);
        return .{ .shader = sh, .locs = locs, .mr = rl.GetShaderLocation(sh, "gunMr"), .emission = rl.GetShaderLocation(sh, "emissive"), .air = rl.GetShaderLocation(sh, "heldAir") };
    }
};

const Locs = struct {
    sky_response: c_int,
    lamp_grid: c_int,
    firing_light: c_int,
    reflected_air: c_int,
    rain_time: c_int,
    amb_sky: c_int,
    amb_ground: c_int,
    shade_tint: c_int,
    light_vp: c_int,
    sun_dir: c_int,
    sun_light: c_int,
    sky_fill: c_int,
    ground_fill: c_int,
    sun_color: c_int,
    view: c_int,
    roughness: c_int,
    metallic: c_int,
    fog: c_int,
    texel: c_int,
    env_scale: c_int,
    env_yaw: c_int,
    exposure: c_int,
    grade_tint: c_int,
    grade_sat: c_int,
    post: c_int,
    fog_color: c_int,
    shadow_bias: c_int,
    shade_fill: c_int,
    dyn_vp: c_int,
    dyn_bias: c_int,
    dyn_rect: c_int,
    ground_shade: c_int,
    car_vp: c_int,
    car_bias: c_int,
    atlas: c_int,
    static_on: c_int,
    shadow_far: c_int,
    fx_bits: c_int,
    detail: c_int,
    prism: c_int,
    glass: c_int,
    light_look: c_int,
    tone_look: c_int,
    probe_on: c_int,
    pbr_look: c_int,
    pbr_view: c_int,
    irr_sh: c_int,
    irr_down: c_int,
    rough_env: c_int,
    env_desat: c_int,
    map_grade: c_int,
    graded_ready: c_int,
    wall_grain: c_int,
    full_grain: c_int,
    road_gloss: c_int,
    aerial: c_int,
    has_normal_map: c_int,
    courtyard: c_int,
    ground_xf: c_int,
    sediment_contact: c_int,
    sea: c_int,
    terrain_pick: c_int,
    terrain_look: c_int,
    terrain_normal: c_int,
    terrain_mean: c_int,
    terrain_inv_mean: c_int,
    terrain_pick_mean: c_int,
    code_pick: c_int,
    terrain_snow: c_int,
    terrain_pave: c_int,
    terrain_even: c_int,
    headlamps: c_int,
    road_motion: c_int,
    road_anchor: c_int,
    terrain_scree: c_int,
    mat_on: c_int,
    mat_id: c_int,
    ao_xf: c_int = -1,
};

fn locsFor(sh: rl.Shader) Locs {
    if (sh.id != 0 and sh.id != rlgl.rlGetShaderIdDefault()) {
        rlgl.rlEnableShader(sh.id);

        inline for (.{
            .{ "envMap", env_slot },
            .{ "stormSky", storm_slot },
            .{ "specVolume", sky_volume_slot },
            .{ "displayLut", cloud_slot },
            .{ "gradedLut", cloud_slot },
            .{ "shadowMap", shadow_slot },
            .{ "groundLit", ground_lit_slot },
            .{ "groundCode", ground_code_slot },
            .{ "dynMap", dyn_slot },
            .{ "probeMap", probe_slot },
            .{ "groundDetail", ground_detail_slot },
            .{ "groundMap", ground_map_slot },
            .{ "aoMap", ground_map_slot },
            .{ "matLib", matlib_slot },
            .{ "streakLib", streak_slot },
            .{ "surfaces", surfaces.slot },
            .{ "frontierBank", part_slot },
            .{ "terrainLib", terrain_slot },
            .{ "mtex3", layer_slot },
        }) |binding| {
            const location = rl.GetShaderLocation(sh, binding[0]);
            const unit: c_int = binding[1];

            if (location >= 0) rlgl.rlSetUniform(location, &unit, rl.SHADER_UNIFORM_INT, 1);
        }

        if (!assets.mobile and !strain.weak) {
            for (snowbake.names, 0..) |name, i| {
                const location = rl.GetShaderLocation(sh, name);
                const unit = snowbake.first_unit + @as(c_int, @intCast(i));

                if (location >= 0) rlgl.rlSetUniform(location, &unit, rl.SHADER_UNIFORM_INT, 1);
            }
        }

        const normal = rl.GetShaderLocation(sh, "normalMap");
        const normal_unit: c_int = rl.MATERIAL_MAP_NORMAL;

        sh.locs[@intCast(rl.SHADER_LOC_MAP_NORMAL)] = normal;
        if (normal >= 0) rlgl.rlSetUniform(normal, &normal_unit, rl.SHADER_UNIFORM_INT, 1);
    }

    return .{
        .amb_sky = rl.GetShaderLocation(sh, "ambSky"),
        .amb_ground = rl.GetShaderLocation(sh, "ambGround"),
        .shade_tint = rl.GetShaderLocation(sh, "shadeTint"),
        .light_vp = rl.GetShaderLocation(sh, "lightVP"),
        .sky_response = rl.GetShaderLocation(sh, "skyResponse"),
        .lamp_grid = rl.GetShaderLocation(sh, "lampGrid"),
        .firing_light = rl.GetShaderLocation(sh, "firingLight"),
        .reflected_air = rl.GetShaderLocation(sh, "reflectedAir"),
        .rain_time = rl.GetShaderLocation(sh, "rainTime"),
        .sun_dir = rl.GetShaderLocation(sh, "sunDir"),
        .sun_light = rl.GetShaderLocation(sh, "sunLight"),
        .sky_fill = rl.GetShaderLocation(sh, "skyFill"),
        .ground_fill = rl.GetShaderLocation(sh, "groundFill"),
        .sun_color = rl.GetShaderLocation(sh, "sunColor"),
        .view = rl.GetShaderLocation(sh, "viewPos"),
        .roughness = rl.GetShaderLocation(sh, "roughness"),
        .metallic = rl.GetShaderLocation(sh, "metallic"),
        .fog = rl.GetShaderLocation(sh, "fogDensity"),
        .texel = rl.GetShaderLocation(sh, "shadowTexel"),
        .env_scale = rl.GetShaderLocation(sh, "envScale"),
        .env_yaw = rl.GetShaderLocation(sh, "envYaw"),
        .exposure = rl.GetShaderLocation(sh, "exposure"),
        .grade_tint = rl.GetShaderLocation(sh, "gradeTint"),
        .grade_sat = rl.GetShaderLocation(sh, "gradeSat"),
        .post = rl.GetShaderLocation(sh, "postFx"),
        .fog_color = rl.GetShaderLocation(sh, "fogColor"),
        .shadow_bias = rl.GetShaderLocation(sh, "shadowBias"),
        .dyn_vp = rl.GetShaderLocation(sh, "dynVP"),
        .dyn_bias = rl.GetShaderLocation(sh, "dynBias"),
        .dyn_rect = rl.GetShaderLocation(sh, "dynRect"),
        .ground_shade = rl.GetShaderLocation(sh, "groundShade"),
        .car_vp = rl.GetShaderLocation(sh, "carVP"),
        .car_bias = rl.GetShaderLocation(sh, "carBias"),
        .atlas = rl.GetShaderLocation(sh, "shadowAtlas"),
        .shade_fill = rl.GetShaderLocation(sh, "shadeFill"),
        .static_on = rl.GetShaderLocation(sh, "staticShadow"),
        .shadow_far = rl.GetShaderLocation(sh, "shadowFar"),
        .fx_bits = rl.GetShaderLocation(sh, "fxBits"),
        .detail = rl.GetShaderLocation(sh, "detail"),
        .prism = rl.GetShaderLocation(sh, "prism"),
        .glass = rl.GetShaderLocation(sh, "glassAlpha"),
        .light_look = rl.GetShaderLocation(sh, "lightLook"),
        .tone_look = rl.GetShaderLocation(sh, "toneLook"),
        .probe_on = rl.GetShaderLocation(sh, "probeOn"),
        .pbr_look = rl.GetShaderLocation(sh, "pbrLook"),
        .pbr_view = rl.GetShaderLocation(sh, "pbrView"),
        .irr_sh = rl.GetShaderLocation(sh, "irrSH"),
        .irr_down = rl.GetShaderLocation(sh, "irrDown"),
        .rough_env = rl.GetShaderLocation(sh, "roughEnv"),
        .env_desat = rl.GetShaderLocation(sh, "envDesat"),
        .map_grade = rl.GetShaderLocation(sh, "mapGrade"),
        .graded_ready = if (assets.mobile) -1 else rl.GetShaderLocation(sh, "gradedReady"),
        .wall_grain = rl.GetShaderLocation(sh, "wallGrain"),
        .full_grain = if (assets.mobile) -1 else rl.GetShaderLocation(sh, "fullGrain"),
        .road_gloss = rl.GetShaderLocation(sh, "roadGloss"),
        .aerial = rl.GetShaderLocation(sh, "aerial"),
        .has_normal_map = rl.GetShaderLocation(sh, "hasNormalMap"),
        .courtyard = rl.GetShaderLocation(sh, "courtyard"),
        .ground_xf = rl.GetShaderLocation(sh, "groundXf"),
        .sediment_contact = rl.GetShaderLocation(sh, "sedimentContact"),
        .sea = rl.GetShaderLocation(sh, "sea"),
        .terrain_pick = rl.GetShaderLocation(sh, "terrainPick"),
        .terrain_look = rl.GetShaderLocation(sh, "terrainLook"),
        .terrain_normal = rl.GetShaderLocation(sh, "terrainNormal"),
        .terrain_mean = rl.GetShaderLocation(sh, "terrainMean"),
        .terrain_inv_mean = rl.GetShaderLocation(sh, "terrainInvMean"),
        .terrain_pick_mean = rl.GetShaderLocation(sh, "terrainPickMean"),
        .code_pick = rl.GetShaderLocation(sh, "codePick"),
        .terrain_snow = rl.GetShaderLocation(sh, "terrainSnow"),
        .terrain_pave = rl.GetShaderLocation(sh, "terrainPave"),
        .terrain_even = rl.GetShaderLocation(sh, "terrainEven"),
        .headlamps = rl.GetShaderLocation(sh, "headlamps[0]"),
        .road_motion = rl.GetShaderLocation(sh, "roadMotion"),
        .road_anchor = rl.GetShaderLocation(sh, "roadAnchor"),
        .terrain_scree = rl.GetShaderLocation(sh, "terrainScree"),
        .mat_on = rl.GetShaderLocation(sh, "matOn"),
        .mat_id = rl.GetShaderLocation(sh, "matId"),
        .ao_xf = rl.GetShaderLocation(sh, "aoXf"),
    };
}

const SkyLocs = struct {
    env_map: c_int,
    env_scale: c_int,
    exposure: c_int,
    grade_tint: c_int,
    grade_sat: c_int,
    sun_dir: c_int,
    time: c_int,
    post: c_int,
    fog_color: c_int,
    prism: c_int,
    zenith: c_int,
    haze: c_int,
    haze_color: c_int,
    photo: c_int,
    photo_sky: c_int,
    photo_yaw: c_int,
    weather: c_int,
    celestial: c_int,
    clouds: c_int,
};

const skycache = @import("skycache.zig");
const aurora = @import("aurora.zig");
const peaks = @import("peaks.zig");
var cached_sky_programs: ?skycache.Programs = null;
var force_cached_photo: ?bool = null;
var tried_cached_photo = false;

fn cachedPhotoPrograms() ?skycache.Programs {
    if (!tried_cached_photo) {
        tried_cached_photo = true;
        const bake = shader(skycache.bake_vs, cache_sky_fs);
        const draw = shader(skycache.draw_vs, skycache.draw_fs);
        const fallback = rlgl.rlGetShaderIdDefault();
        if (bake.id != 0 and bake.id != fallback and draw.id != 0 and draw.id != fallback) {
            cached_sky_programs = skycache.Programs.init(bake, draw, cloud_slot, env_slot);
        } else {
            if (bake.id != 0 and bake.id != fallback) rl.UnloadShader(bake);
            if (draw.id != 0 and draw.id != fallback) rl.UnloadShader(draw);
        }
    }
    return cached_sky_programs;
}

pub fn releaseCachedSky() void {
    if (!assets.mobile) return;
    skycache.release();
    tried_cached_photo = false;
    if (cached_sky_programs) |p| {
        rl.UnloadShader(p.draw);
        rl.UnloadShader(p.bake);
        cached_sky_programs = null;
    }
}

const PhotoSky = struct {
    shader: rl.Shader,
    yaw: c_int,
    mode: c_int,
    haze: c_int,
    tint: c_int,
    saturation: c_int,

    fn load() ?PhotoSky {
        const sh = shader(sky_vs, photo_sky_fs);
        if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return null;

        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "photoSky"), &cloud_slot, rl.SHADER_UNIFORM_INT);

        if (assets.mobile) {
            const mode = @import("walkcam.zig").setting("DF_SKYCUBE", "debug.df.skycube");
            force_cached_photo = if (mode) |v| v > 0 else true;
        }

        return .{
            .shader = sh,
            .yaw = rl.GetShaderLocation(sh, "photoYaw"),
            .mode = rl.GetShaderLocation(sh, "skyMode"),
            .haze = rl.GetShaderLocation(sh, "hazeCol"),
            .tint = rl.GetShaderLocation(sh, "gradeTint"),
            .saturation = rl.GetShaderLocation(sh, "gradeSat"),
        };
    }
};

const photo = struct {
    var tex: rl.Texture2D = .{ .id = 0, .width = 0, .height = 0, .mipmaps = 0, .format = 0 };
    var name: [64]u8 = undefined;
    var name_len: usize = 0;
    var sun_u: f32 = 0.5;
    var sky: ?*const skies.Sky = null;

    fn want(file: []const u8, sun: f32) void {
        if (file.len == name_len and std.mem.eql(u8, file, name[0..name_len])) return;

        release();

        if (file.len == 0 or file.len > name.len) return;

        @memcpy(name[0..file.len], file);
        name_len = file.len;
        sun_u = sun;

        var sub: [96]u8 = undefined;
        var buf: [512]u8 = undefined;
        const rel = if (peaks.skyFile(file)) |own| std.fmt.bufPrint(&sub, "{s}.jpg", .{own}) catch return else std.fmt.bufPrint(&sub, "sky/{s}.{s}", .{ file, if (assets.mobile) "etc" else "jpg" }) catch return;
        const path = assets.file(&buf, rel);

        if (assets.mobile) {
            tex = etc.load(path) orelse return;
        } else {
            tex = rl.LoadTexture(path.ptr);

            if (tex.id == 0) return;

            rl.GenTextureMipmaps(&tex);
            @import("texpack.zig").squeeze(tex);
        }

        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_REPEAT);
    }

    fn release() void {
        if (assets.mobile) skycache.release();
        if (tex.id != 0) rl.UnloadTexture(tex);

        tex.id = 0;
        name_len = 0;
    }

    fn yaw(sun: Vec3) f32 {
        return std.math.atan2(sun.z, sun.x) - (sun_u - 0.5) * 2 * std.math.pi;
    }

    fn horizon(s: *const skies.Sky, look: Vec3, sun: Vec3) [3]f32 {
        const n: f32 = @floatFromInt(s.horizon.len);
        const turn = (std.math.atan2(look.z, look.x) - yaw(sun)) / (2 * std.math.pi) + 0.5;
        const at = (turn - @floor(turn)) * n - 0.5;
        const lo = @floor(at);
        const k = at - lo;
        const i: usize = @intFromFloat(@mod(lo, n));
        const j = (i + 1) % s.horizon.len;
        var out: [3]f32 = undefined;

        for (&out, s.horizon[i], s.horizon[j]) |*o, a, b| o.* = @min(a + (b - a) * k, 0.95);

        return out;
    }
};

const studio = struct {
    var tex: rl.Texture2D = .{ .id = 0, .width = 0, .height = 0, .mipmaps = 0, .format = 0 };
    var tried = false;
    var sh = carstudio.sh;
    var range = carstudio.range;
    var custom = false;

    fn atlasActive() bool {
        return @hasDecl(carstudio, "atlas") and !custom;
    }

    var png_name: [96]u8 = undefined;
    var mip_name: [96]u8 = undefined;
    var etc_name: [96]u8 = undefined;

    fn pick() void {
        const env = std.c.getenv("DF_CARENV") orelse return;
        const name = std.mem.sliceTo(env, 0);
        var sh_name: [96]u8 = undefined;
        const sh_sub = std.fmt.bufPrintSentinel(&sh_name, "cars/env/{s}.sh", .{name}, 0) catch return;
        var sh_buf: [512]u8 = undefined;
        const text = rl.LoadFileText(assets.file(&sh_buf, sh_sub).ptr) orelse return;

        defer rl.UnloadFileText(text);

        var it = std.mem.tokenizeAny(u8, std.mem.sliceTo(text, 0), " \r\n");
        const first = std.fmt.parseFloat(f32, it.next() orelse return) catch return;
        var coeffs = carstudio.sh;

        for (&coeffs) |*c| c.* = std.fmt.parseFloat(f32, it.next() orelse return) catch return;

        range = first;
        sh = coeffs;
        custom = true;
        _ = std.fmt.bufPrintSentinel(&png_name, "cars/env/{s}.png", .{name}, 0) catch return;
        _ = std.fmt.bufPrintSentinel(&mip_name, "cars/env/{s}.mip.png", .{name}, 0) catch return;
        _ = std.fmt.bufPrintSentinel(&etc_name, "cars/env/{s}.etc", .{name}, 0) catch return;
    }

    fn get() rl.Texture2D {
        if (tried) return tex;

        tried = true;
        pick();

        var buf: [512]u8 = undefined;
        const path = assets.file(&buf, if (custom) std.mem.sliceTo(if (assets.mobile) &etc_name else &png_name, 0) else if (assets.mobile) "cars/studio.etc" else "cars/studio.png");

        if (assets.mobile) {
            tex = etc.load(path) orelse return tex;
        } else {
            var mip_buf: [512]u8 = undefined;
            const chain = rl.LoadImage(assets.file(&mip_buf, if (custom) std.mem.sliceTo(&mip_name, 0) else "cars/studio.mip.png").ptr);

            if (chain.data != null) {
                tex = rl.LoadTextureFromImage(.{ .data = chain.data, .width = 1024, .height = 512, .mipmaps = carstudio.levels, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });
                rl.UnloadImage(chain);
            } else {
                tex = rl.LoadTexture(path.ptr);

                if (tex.id == 0) return tex;

                rl.GenTextureMipmaps(&tex);
            }
        }

        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_REPEAT);

        return tex;
    }
};

fn setCarStudio(cs: anytype, env_gain: f32) f32 {
    var tune = car_tune;
    const studio_texture = studio.get();
    tune[0] = if (studio.atlasActive()) 0.4375 else 1;
    tune[1] = if (studio.atlasActive()) 0.03125 else 0;
    tune[2] = 0.45;
    tune[3] = if (studio.atlasActive()) 5 else 7;
    rl.SetShaderValue(cs.shader, cs.tune, &tune, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(cs.shader, cs.photo, &cloud_slot, rl.SHADER_UNIFORM_INT);
    rl.SetShaderValue(cs.shader, cs.line, &car_lab_line, rl.SHADER_UNIFORM_VEC4);

    var studio_sh = studio.sh;

    if (!studio.custom) {
        studio_sh[3] += car_studio_deck_warmth;
        studio_sh[4] -= car_studio_deck_warmth * 0.1963;
        studio_sh[5] -= car_studio_deck_warmth;
        studio_sh[9] -= car_studio_warmth;
        studio_sh[11] += car_studio_warmth;
    }

    const env_range = studio.range * env_gain;

    for (&studio_sh) |*c| c.* *= env_gain;

    rl.SetShaderValueV(cs.shader, cs.sh, &studio_sh, rl.SHADER_UNIFORM_VEC3, 9);
    rl.SetShaderValueV(cs.shader, cs.fit, &car_fit, rl.SHADER_UNIFORM_VEC4, 4);
    rl.SetShaderValue(cs.shader, cs.range, &env_range, rl.SHADER_UNIFORM_FLOAT);
    return if (studio_texture.id != 0 and std.c.getenv("DF_NOCARSKY") == null) 1 else 0;
}

pub const PreviewPaint = struct {
    shader: rl.Shader,
    eye: c_int,
    shine: c_int,
    coat: c_int,
    photo_on: f32,

    pub fn init(mesh_normals: bool) PreviewPaint {
        const sh = if (mesh_normals)
            fastShader(car_vs, "#version 330\n#define CAR_MESH_NORMALS" ++ lit_fs_car_lab["#version 330".len..])
        else
            fastShader(car_vs, lit_fs_car_lab);
        // Garage lighting has no world sky or rain to populate this uniform.
        const clear_sky = [4]f32{ 1, 1, 1, 0 };
        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "skyResponse"), &clear_sky, rl.SHADER_UNIFORM_VEC4);
        if (std.c.getenv("DF_LABLINE")) |spec| {
            var it = std.mem.splitScalar(u8, std.mem.sliceTo(spec, 0), ',');

            for (&car_lab_line) |*t| t.* = std.fmt.parseFloat(f32, it.next() orelse break) catch t.*;
        }

        const on = setCarStudio(.{
            .shader = sh,
            .tune = rl.GetShaderLocation(sh, "carTune"),
            .line = rl.GetShaderLocation(sh, "carLine"),
            .photo = rl.GetShaderLocation(sh, "photoSky"),
            .sh = rl.GetShaderLocation(sh, "carSH"),
            .fit = rl.GetShaderLocation(sh, "carFit"),
            .range = rl.GetShaderLocation(sh, "carRange"),
        }, car_env);
        return .{ .shader = sh, .eye = rl.GetShaderLocation(sh, "viewPos"), .shine = rl.GetShaderLocation(sh, "carShine"), .coat = rl.GetShaderLocation(sh, "carCoat"), .photo_on = on };
    }

    pub fn orientMask(p: PreviewPaint, maps: CarMaps) void {
        const coat = [3]f32{ if (maps.mask_flipped) -1 else 0, 0, 0 };

        rl.SetShaderValue(p.shader, p.coat, &coat, rl.SHADER_UNIFORM_VEC3);
    }

    pub fn begin(p: PreviewPaint, eye: Vec3, finish: [4]f32) void {
        const pos = [3]f32{ eye.x, eye.y, eye.z };
        var look = finish;
        look[3] = p.photo_on * (if (studio.atlasActive()) finish[3] else @as(f32, 1));
        rl.SetShaderValue(p.shader, p.eye, &pos, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(p.shader, p.shine, &look, rl.SHADER_UNIFORM_VEC4);
        rlgl.rlActiveTextureSlot(cloud_slot);
        rlgl.rlEnableTexture(studio.tex.id);
        rlgl.rlActiveTextureSlot(0);
    }

    pub fn end() void {
        rlgl.rlActiveTextureSlot(cloud_slot);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(0);
    }
};

pub const Phase = enum { shadow, main };

pub fn viewProjectionGl() rlgl.Matrix {
    return asMat(rlgl.Matrix, rm.MatrixMultiply(asMat(rm.Matrix, rlgl.rlGetMatrixModelview()), asMat(rm.Matrix, rlgl.rlGetMatrixProjection())));
}

pub fn eyeProjection(eye: Vec3) [16]f32 {
    var m = viewProjectionGl();

    m.m12 += m.m0 * eye.x + m.m4 * eye.y + m.m8 * eye.z;
    m.m13 += m.m1 * eye.x + m.m5 * eye.y + m.m9 * eye.z;
    m.m14 += m.m2 * eye.x + m.m6 * eye.y + m.m10 * eye.z;
    m.m15 += m.m3 * eye.x + m.m7 * eye.y + m.m11 * eye.z;

    return flatMatrix(asMat(rl.Matrix, m));
}

pub var clock: ?f32 = null;
pub var sky_rate: f32 = 1;
pub var sway_boost: f32 = 1;

const inst_cap: usize = 16384;
pub var draw_calls: u64 = 0;
pub var draw_tris: u64 = 0;

pub fn tally(mesh: rl.Mesh, n: usize) void {
    draw_calls += 1;
    draw_tris += @as(u64, @intCast(mesh.triangleCount)) * n;
}

var inst_stage: [inst_cap][16]f32 = undefined;
var inst_vbos: [3]c_uint = .{ 0, 0, 0 };
var inst_frame: usize = 0;
var inst_ring: usize = 0;
var sway_loc: c_int = -2;
var emission_loc: [2][2]c_int = .{ .{ -2, -2 }, .{ -2, -2 } };
var emission_on = false;
var sheen_loc: [2]c_int = .{ -2, -2 };
pub var gun_albedo: u8 = 0;
var albedo_logged = false;
var gun_mr_loc: [2][2]c_int = .{ .{ -2, -2 }, .{ -2, -2 } };
var sway_time_loc: c_int = -1;
var mat_id_loc: c_int = -1;
var skinned_loc: [2]c_int = .{ -1, -1 };

const PartLocs = struct {
    shader: c_uint = 0,
    mask: c_int = -1,
    tint: c_int = -1,
    mean: c_int = -1,
    on: c_int = -1,
};

var part_locs: [2]PartLocs = @splat(.{});
var bones_loc: [2]c_int = .{ -1, -1 };

var cull_eye: Vec3 = .{};
const FrustumLanes = @Vector(4, f32);
var cull_sides: [3]FrustumLanes = @splat(@splat(0));
var cull_on = false;
var cull_axes: [3]Vec3 = @splat(.{});

fn setFrustum(cam: rl.Camera3D, render_scale: f32) void {
    const eye = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const look_at = Vec3{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z };
    const up0 = Vec3{ .x = cam.up.x, .y = cam.up.y, .z = cam.up.z };
    const f = look_at.sub(eye).normalize();
    const right = f.cross(up0).normalize();
    const up = right.cross(f);
    const w: f32 = @floatFromInt(@max(1, rl.GetScreenWidth()));
    const h: f32 = @floatFromInt(@max(1, rl.GetScreenHeight()));
    const v = @tan(cam.fovy * std.math.pi / 360) * 1.08;
    const hz = v * w / h;

    const lod_scale = if (assets.mobile) @min(0.85, render_scale) else 0.85;
    pixel_angle = 2 * @tan(cam.fovy * std.math.pi / 360) / h / lod_scale;
    cull_eye = eye;
    cull_axes = .{ f, right, up };
    setCullSides(.{
        f.scale(hz).sub(right).normalize(),
        f.scale(hz).add(right).normalize(),
        f.scale(v).sub(up).normalize(),
        f.scale(v).add(up).normalize(),
    });
    cull_on = true;
}

pub fn cullExtents(left: f32, right: f32, bottom: f32, top: f32) void {
    const f = cull_axes[0];
    const r = cull_axes[1];
    const u = cull_axes[2];
    const m: f32 = 1.08;

    setCullSides(.{
        f.scale(-left * m).add(r).normalize(),
        f.scale(right * m).sub(r).normalize(),
        f.scale(-bottom * m).add(u).normalize(),
        f.scale(top * m).sub(u).normalize(),
    });
}

fn setCullSides(planes: [4]Vec3) void {
    cull_sides = .{
        .{ planes[0].x, planes[1].x, planes[2].x, planes[3].x },
        .{ planes[0].y, planes[1].y, planes[2].y, planes[3].y },
        .{ planes[0].z, planes[1].z, planes[2].z, planes[3].z },
    };
}

// A chase or combat camera can move away from the gameplay eye.
// Occlusion using that eye is only valid for a matching projection.
pub fn matchesCullEye(eye: Vec3) bool {
    return cull_on and cull_eye.x == eye.x and cull_eye.y == eye.y and cull_eye.z == eye.z;
}

pub fn sphereVisible(c: Vec3, radius: f32) bool {
    if (!cull_on) return true;

    const d = c.sub(cull_eye);

    const x: FrustumLanes = @splat(d.x);
    const y: FrustumLanes = @splat(d.y);
    const z: FrustumLanes = @splat(d.z);
    const limit: FrustumLanes = @splat(-radius);
    const sides = cull_sides[0] * x + cull_sides[1] * y + cull_sides[2] * z;

    return !@reduce(.Or, sides < limit) and !(cull_axes[0].dot(d) < -radius);
}

pub fn boxVisible(bounds: rl.BoundingBox) bool {
    if (!cull_on) return true;

    const low = Vec3{ .x = bounds.min.x, .y = bounds.min.y, .z = bounds.min.z };
    const high = Vec3{ .x = bounds.max.x, .y = bounds.max.y, .z = bounds.max.z };
    const center = low.add(high).scale(0.5).sub(cull_eye);
    const half = high.sub(low).scale(0.5).add(.{ .x = 0.02, .y = 0.02, .z = 0.02 });
    const x: FrustumLanes = @splat(center.x);
    const y: FrustumLanes = @splat(center.y);
    const z: FrustumLanes = @splat(center.z);
    const hx: FrustumLanes = @splat(half.x);
    const hy: FrustumLanes = @splat(half.y);
    const hz: FrustumLanes = @splat(half.z);
    const sides = cull_sides[0] * x + cull_sides[1] * y + cull_sides[2] * z;
    const reach = @abs(cull_sides[0]) * hx + @abs(cull_sides[1]) * hy + @abs(cull_sides[2]) * hz;
    const f = cull_axes[0];
    const near_reach = @abs(f.x) * half.x + @abs(f.y) * half.y + @abs(f.z) * half.z;

    return !@reduce(.Or, sides < -reach) and !(f.dot(center) < -near_reach);
}

var pixel_angle: f32 = 0.001;

pub fn cullEye() Vec3 {
    return cull_eye;
}

pub fn pixelAngle() f32 {
    return pixel_angle;
}

pub fn pixelSize(c: Vec3, size: f32) f32 {
    const d = c.sub(cull_eye).length();

    return size / (@max(d, 0.01) * pixel_angle);
}

pub fn shadowAtlas() [4]f32 {
    const w: f32 = @floatFromInt(atlas_w);

    return .{ @as(f32, @floatFromInt(dyn_res)) / w, @as(f32, @floatFromInt(dyn_res)) / w, @as(f32, @floatFromInt(car_res)) / w, @as(f32, @floatFromInt(car_res)) / @as(f32, @floatFromInt(dyn_res)) };
}

pub fn inCarBox(p: Vec3, radius: f32) bool {
    const d = p.sub(car_focus);
    const half = car_span / 2 + radius;

    return @abs(d.dot(car_axes[0])) < half and @abs(d.dot(car_axes[1])) < half;
}

var bounce_open: f32 = 0.4;
const bounce_grey = 0.35;
const cast_none = [4]f32{ 2, 2, -1, -1 };
const cast_all = [4]f32{ 0, 0, 1, 1 };
const ground_mid = 0.25;
const Sphere = struct { vertices: c_int, center: Vec3, radius: f32 };

var cast_rect: [4]f32 = cast_all;
var cast_open = false;
pub var ground_cast = true;
var cast_split: usize = CastRuns.max;
var cast_view = false;
var cast_spots: [96][4]f32 = undefined;
var cast_n: usize = 0;
var cast_seen: std.AutoHashMapUnmanaged(c_uint, Sphere) = .empty;

const tone_knee: f32 = if (assets.mobile) 0.76 else 0.22;

fn shoulder(v: f32) f32 {
    if (v < tone_knee) return v;
    if (assets.mobile) return 1 - 0.0576 / (v - 0.52);

    const room = 1 - tone_knee;

    return tone_knee + room * (v - tone_knee) / (v - tone_knee + room);
}

fn displayed(v: f32) f32 {
    const low = @min(v, 0.16);
    const x = v - low * (0.20 - 0.625 * low);
    const shown = shoulder(x);

    return std.math.pow(f32, @max(shown, 0), 1.0 / 2.2);
}

pub fn rememberCast(m: rl.Mesh) void {
    if (m.vaoId == 0 or m.vertices == null) return;

    const box = rl.GetMeshBoundingBox(m);
    const low: Vec3 = .{ .x = box.min.x, .y = box.min.y, .z = box.min.z };
    const high: Vec3 = .{ .x = box.max.x, .y = box.max.y, .z = box.max.z };

    cast_seen.put(std.heap.page_allocator, m.vaoId, .{ .vertices = m.vertexCount, .center = low.add(high).scale(0.5), .radius = high.sub(low).length() * 0.5 }) catch {};
}

const FaceKey = struct { vao: c_uint, vbo: c_uint, vertices: c_int, triangles: c_int, indices: usize };
var face_meshes: std.AutoHashMapUnmanaged(FaceKey, ?rl.Mesh) = .empty;

fn faceMesh(m: rl.Mesh) ?rl.Mesh {
    if (m.vaoId == 0 or m.vboId == null) return null;

    const key: FaceKey = .{ .vao = m.vaoId, .vbo = m.vboId[0], .vertices = m.vertexCount, .triangles = m.triangleCount, .indices = @intFromPtr(m.indices) };
    const entry = face_meshes.getOrPut(std.heap.page_allocator, key) catch return null;

    if (!entry.found_existing) entry.value_ptr.* = buildFaceMesh(m) catch null;

    return entry.value_ptr.*;
}

const face_widths = [_]usize{ 12, 8, 12, 4 };

fn readBuffer(gpa: std.mem.Allocator, id: c_uint, size: usize) ![]align(4) u8 {
    const copy_read: c_uint = 0x8F36;

    glBindBuffer(copy_read, id);
    defer glBindBuffer(copy_read, 0);

    const from = glMapBufferRange(copy_read, 0, @intCast(size), 1) orelse return error.Unreadable;
    defer _ = glUnmapBuffer(copy_read);

    const out = try gpa.alignedAlloc(u8, .@"4", size);
    @memcpy(out, from[0..size]);

    return out;
}

fn faceFrame(at: []const [3]f32, uv: []const [2]f32, corner: [3]u16) [6]i16 {
    const e1: @Vector(3, f32) = @as(@Vector(3, f32), at[corner[1]]) - @as(@Vector(3, f32), at[corner[0]]);
    const e2: @Vector(3, f32) = @as(@Vector(3, f32), at[corner[2]]) - @as(@Vector(3, f32), at[corner[0]]);
    const d1: @Vector(2, f32) = @as(@Vector(2, f32), uv[corner[1]]) - @as(@Vector(2, f32), uv[corner[0]]);
    const d2: @Vector(2, f32) = @as(@Vector(2, f32), uv[corner[2]]) - @as(@Vector(2, f32), uv[corner[0]]);
    const u = e1 * @as(@Vector(3, f32), @splat(d2[0])) - e2 * @as(@Vector(3, f32), @splat(d1[0]));
    const v = e1 * @as(@Vector(3, f32), @splat(d2[1])) - e2 * @as(@Vector(3, f32), @splat(d1[1]));
    const long = @sqrt(@max(@reduce(.Add, u * u), @reduce(.Add, v * v)));

    if (!(long > 1e-20)) return @splat(0);

    var out: [6]i16 = undefined;

    for (out[0..3], out[3..6], 0..) |*a, *b, k| {
        const axis = [2][3]f32{ u, v };
        a.* = @intFromFloat(@round(axis[0][k] / long * 32767));
        b.* = @intFromFloat(@round(axis[1][k] / long * 32767));
    }

    return out;
}

fn sameFrame(a: [6]i16, b: [6]i16) bool {
    const wide = @Vector(6, i32);
    const gap = @abs(@as(wide, @as(@Vector(6, i16), a)) - @as(wide, @as(@Vector(6, i16), b)));

    return @reduce(.Max, gap) <= 131;
}

fn buildFaceMesh(m: rl.Mesh) !rl.Mesh {
    var arena: std.heap.ArenaAllocator = .init(std.heap.page_allocator);
    defer arena.deinit();

    const gpa = arena.allocator();
    const count: usize = @intCast(m.vertexCount);
    const corners: usize = @as(usize, @intCast(m.triangleCount)) * 3;

    if (m.vboId[0] == 0 or m.vboId[1] == 0 or m.vboId[2] == 0) return error.Unreadable;
    if (m.indices == null and corners > count) return error.Unreadable;

    var blocks: [face_widths.len]?[]align(4) u8 = @splat(null);

    for (&blocks, face_widths, 0..) |*block, width, slot| {
        if (m.vboId[slot] != 0) block.* = try readBuffer(gpa, m.vboId[slot], count * width);
    }

    const at = std.mem.bytesAsSlice([3]f32, blocks[0].?);
    const uv = std.mem.bytesAsSlice([2]f32, blocks[1].?);
    const indices = try gpa.alloc(u16, corners);
    const frames = try gpa.alloc([6]i16, count + corners / 3);
    const taken = try gpa.alloc(bool, count);
    const copied = try gpa.alloc(u16, corners / 3);
    var total = count;

    @memset(taken, false);
    @memset(frames, @splat(0));

    for (0..corners / 3) |t| {
        var corner: [3]u16 = undefined;

        for (&corner, 0..) |*c, k| {
            c.* = if (m.indices != null) m.indices[t * 3 + k] else std.math.cast(u16, t * 3 + k) orelse return error.TooLarge;
            if (c.* >= count) return error.Unreadable;
        }

        const frame = faceFrame(at, uv, corner);
        const last = for (corner, 0..) |c, k| {
            if (taken[c] and sameFrame(frames[c], frame)) break k;
        } else for (corner, 0..) |c, k| {
            if (!taken[c]) break k;
        } else 3;

        if (last < 3) {
            if (!taken[corner[last]]) frames[corner[last]] = frame;
            taken[corner[last]] = true;
            std.mem.rotate(u16, &corner, (last + 1) % 3);
        } else {
            const extra = std.math.cast(u16, total) orelse return error.TooLarge;
            frames[total] = frame;
            copied[total - count] = corner[2];
            corner[2] = extra;
            total += 1;
        }

        indices[t * 3 ..][0..3].* = corner;
    }

    const data = try gpa.alloc(u8, total * (12 + 8 + 12 + 4 + 12));
    var out = m;
    var offset: usize = 0;
    var starts: [face_widths.len]usize = undefined;

    for (blocks, face_widths, &starts) |block, width, *start| {
        start.* = offset;
        const from = block orelse continue;
        const to = data[offset..][0 .. total * width];

        @memcpy(to[0..from.len], from);
        for (copied[0 .. total - count], count..) |source, v| @memcpy(to[v * width ..][0..width], from[@as(usize, source) * width ..][0..width]);
        offset += to.len;
    }

    @memcpy(data[offset..][0 .. total * 12], std.mem.sliceAsBytes(frames[0..total]));

    out.vaoId = rlgl.rlLoadVertexArray();
    if (out.vaoId == 0) return error.Unreadable;
    out.vertexCount = @intCast(total);
    if (out.indices == null) out.indices = @ptrCast(@constCast(&face_widths));

    _ = rlgl.rlEnableVertexArray(out.vaoId);
    defer rlgl.rlDisableVertexArray();

    _ = rlgl.rlLoadVertexBuffer(data.ptr, @intCast(offset + total * 12), false);

    for (blocks, starts, 0..) |block, start, slot| {
        if (block == null) continue;

        const color = slot == 3;
        rlgl.rlSetVertexAttribute(@intCast(slot), if (color) 4 else if (slot == 1) 2 else 3, if (color) rlgl.RL_UNSIGNED_BYTE else rlgl.RL_FLOAT, color, 0, @intCast(start));
        rlgl.rlEnableVertexAttribute(@intCast(slot));
    }

    const short: c_int = 0x1402;
    rlgl.rlSetVertexAttribute(4, 4, short, true, 12, @intCast(offset));
    rlgl.rlEnableVertexAttribute(4);
    rlgl.rlSetVertexAttribute(5, 2, short, true, 12, @intCast(offset + 8));
    rlgl.rlEnableVertexAttribute(5);
    _ = rlgl.rlLoadVertexBufferElement(indices.ptr, @intCast(indices.len * @sizeOf(u16)), false);

    return out;
}

fn meshSphere(m: rl.Mesh) ?Sphere {
    if (cast_seen.get(m.vaoId)) |sphere| {
        if (sphere.vertices == m.vertexCount) return sphere;
    }

    if (m.vertices == null) return null;

    rememberCast(m);

    return cast_seen.get(m.vaoId);
}

fn openTerrain(k: usize) usize {
    return switch (k) {
        baked_terrain => open_baked_terrain,
        dry_baked_terrain => open_dry_baked_terrain,
        else => k,
    };
}

const cast_fade: f32 = 0.05;

fn castAll() void {
    cast_rect = cast_all;
    cast_n = cast_spots.len + 1;
}

fn castReset(rect: [4]f32) void {
    cast_rect = rect;
    cast_n = 0;
}

fn overlaps(a: [4]f32, b: [4]f32) bool {
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3];
}

pub fn castTouches(box: rl.BoundingBox) bool {
    if (!ground_cast or !combatMap()) return false;

    const low: Vec3 = .{ .x = box.min.x, .y = box.min.y, .z = box.min.z };
    const high: Vec3 = .{ .x = box.max.x, .y = box.max.y, .z = box.max.z };
    const half = high.sub(low).scale(0.5);
    const d = low.add(half).sub(dyn_focus);
    var spot: [4]f32 = undefined;

    for (dyn_axes, 0..) |axis, i| {
        const mid = d.dot(axis) / dyn_span + 0.5;
        const reach = (@abs(axis.x) * half.x + @abs(axis.y) * half.y + @abs(axis.z) * half.z) / dyn_span;

        spot[i] = mid - reach;
        spot[i + 2] = mid + reach;
    }

    if (!overlaps(spot, cast_rect)) return false;
    if (cast_n == 0 or cast_n > cast_spots.len) return true;

    for (cast_spots[0..cast_n]) |s| {
        if (overlaps(spot, s)) return true;
    }

    return false;
}

const CastRuns = struct {
    const max = 16;
    const side = 28;
    const block = 4;

    at: [max][2]c_int = undefined,
    n: usize = 0,

    // A full ground piece stores two triangles per cell, row by row.
    fn find(m: rl.Mesh) ?CastRuns {
        const bounds = for (@import("models.zig").chunks) |c| {
            if (c.hi.vaoId == m.vaoId) break c.hi_bounds;
        } else return null;
        const cell = shared.terrain.facet;
        const rows: usize = @intFromFloat(@round((bounds.max.x - bounds.min.x) / cell));
        const cols: usize = @intFromFloat(@round((bounds.max.z - bounds.min.z) / cell));

        if (rows > side or cols > side or rows * cols * 2 != @as(usize, @intCast(m.triangleCount))) return null;

        var hit: std.StaticBitSet(side * side) = .empty;
        var i: usize = 0;

        while (i < rows) : (i += block) {
            var j: usize = 0;

            while (j < cols) : (j += block) {
                const last = [2]usize{ @min(i + block, rows), @min(j + block, cols) };
                var box = bounds;

                box.min.x = bounds.min.x + @as(f32, @floatFromInt(i)) * cell;
                box.min.z = bounds.min.z + @as(f32, @floatFromInt(j)) * cell;
                box.max.x = bounds.min.x + @as(f32, @floatFromInt(last[0])) * cell;
                box.max.z = bounds.min.z + @as(f32, @floatFromInt(last[1])) * cell;

                if (!castTouches(box)) continue;

                for (i..last[0]) |a| for (j..last[1]) |b| {
                    const x = bounds.min.x + @as(f32, @floatFromInt(a)) * cell;
                    const z = bounds.min.z + @as(f32, @floatFromInt(b)) * cell;
                    const h = [4]f32{ shared.terrain.height(x, z), shared.terrain.height(x + cell, z), shared.terrain.height(x, z + cell), shared.terrain.height(x + cell, z + cell) };

                    if (castTouches(.{
                        .min = .{ .x = x, .y = std.mem.min(f32, &h) - 0.02, .z = z },
                        .max = .{ .x = x + cell, .y = std.mem.max(f32, &h) + 0.02, .z = z + cell },
                    })) hit.set(a * cols + b);
                };
            }
        }

        return gather(&hit);
    }

    fn gather(hit: *const std.StaticBitSet(side * side)) CastRuns {
        var all: [side * side / 2][2]c_int = undefined;
        var n: usize = 0;
        var cells = hit.iterator(.{});

        while (cells.next()) |cell| {
            const at: c_int = @intCast(cell * 6);

            if (n > 0 and all[n - 1][0] + all[n - 1][1] == at) {
                all[n - 1][1] += 6;

                continue;
            }

            all[n] = .{ at, 6 };
            n += 1;
        }

        while (n > cast_split) : (n -= 1) {
            var best: usize = 0;
            var least: c_int = std.math.maxInt(c_int);

            for (all[0 .. n - 1], all[1..n], 0..) |a, b, k| {
                const gap = b[0] - a[0] - a[1];

                if (gap < least) {
                    least = gap;
                    best = k;
                }
            }

            all[best][1] = all[best + 1][0] + all[best + 1][1] - all[best][0];
            std.mem.copyForwards([2]c_int, all[best + 1 .. n - 1], all[best + 2 .. n]);
        }

        var runs: CastRuns = .{ .n = n };

        @memcpy(runs.at[0..n], all[0..n]);

        return runs;
    }

    fn rest(runs: *const CastRuns, total: c_int, out: *[max + 1][2]c_int) []const [2]c_int {
        var n: usize = 0;
        var from: c_int = 0;

        for (runs.at[0..runs.n]) |run| {
            if (run[0] > from) {
                out[n] = .{ from, run[0] - from };
                n += 1;
            }

            from = run[0] + run[1];
        }

        if (total > from) {
            out[n] = .{ from, total - from };
            n += 1;
        }

        return out[0..n];
    }
};

fn casts(at: Vec3, radius: f32) void {
    const d = at.sub(dyn_focus);
    const u = d.dot(dyn_axes[0]) / dyn_span + 0.5;
    const v = d.dot(dyn_axes[1]) / dyn_span + 0.5;
    const reach = radius / dyn_span + 0.01;

    if (cast_n < cast_spots.len) cast_spots[cast_n] = .{ u - reach, v - reach, u + reach, v + reach };
    cast_n = @min(cast_n + 1, cast_spots.len + 1);

    const wide = reach + cast_fade;

    cast_rect[0] = @max(@min(cast_rect[0], u - wide), 0);
    cast_rect[1] = @max(@min(cast_rect[1], v - wide), 0);
    cast_rect[2] = @min(@max(cast_rect[2], u + wide), 1);
    cast_rect[3] = @min(@max(cast_rect[3], v + wide), 1);
}

fn castMesh(m: rl.Mesh, t: rl.Matrix) void {
    if (!cast_open) return;

    const s = meshSphere(m) orelse {
        castAll();

        return;
    };
    const c = s.center;
    const at: Vec3 = .{
        .x = t.m0 * c.x + t.m4 * c.y + t.m8 * c.z + t.m12,
        .y = t.m1 * c.x + t.m5 * c.y + t.m9 * c.z + t.m13,
        .z = t.m2 * c.x + t.m6 * c.y + t.m10 * c.z + t.m14,
    };
    const x = t.m0 * t.m0 + t.m1 * t.m1 + t.m2 * t.m2;
    const y = t.m4 * t.m4 + t.m5 * t.m5 + t.m6 * t.m6;
    const z = t.m8 * t.m8 + t.m9 * t.m9 + t.m10 * t.m10;

    casts(at, s.radius * @sqrt(@max(x, @max(y, z))));
}

pub fn inDynamic(p: Vec3, radius: f32) bool {
    const d = p.sub(dyn_focus);
    const half = dyn_span / 2 + radius;

    return @abs(d.dot(dyn_axes[0])) < half and @abs(d.dot(dyn_axes[1])) < half;
}

pub fn cullOff() void {
    cull_on = false;
}

fn latticeHash(x: u32, y: u32) f32 {
    var h = x *% 374761393 +% y *% 668265263;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn valueNoise(x: f32, y: f32, period: u32) f32 {
    const fx = @floor(x);
    const fy = @floor(y);
    const ix: u32 = @intFromFloat(fx);
    const iy: u32 = @intFromFloat(fy);
    const tx = x - fx;
    const ty = y - fy;
    const ux = tx * tx * (3 - 2 * tx);
    const uy = ty * ty * (3 - 2 * ty);
    const x0 = ix % period;
    const y0 = iy % period;
    const x1 = (ix + 1) % period;
    const y1 = (iy + 1) % period;
    const a = latticeHash(x0, y0);
    const b = latticeHash(x1, y0);
    const c = latticeHash(x0, y1);
    const d = latticeHash(x1, y1);

    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy;
}

fn uploadFrontierHeights() void {
    if (frontier_contact_ready or matlib_tex == 0) return;

    var heights: [matlib.size * matlib.size]u8 = undefined;
    frontier.bakeContactHeights(&heights, matlib.size);
    materials.putTop(matlib.frontier_contact_height, &heights);
    frontier_contact_ready = true;
}

// Sky and lit geometry use separate programs. The sky samples a 2D texture
// on cloud_slot, leaving the 3D binding on the same unit available here.
const gl_texture_3d: c_uint = 0x806F;
const gl_texture_wrap_r: c_uint = 0x8072;
const gl_rgb10_a2: c_uint = 0x8059;
const gl_unsigned_int_2_10_10_10_rev: c_uint = 0x8368;
const display_desat: f32 = 0.06;
var display_lut: c_uint = 0;
var display_attempted: bool = false;

// The tone curve depends on a channel and the minimum and maximum
// across RGB. Each job owns one maximum, including all permutations
// of the corresponding colors. There are no shared writes between jobs.
const DisplayVolume = struct {
    const size = if (assets.mobile) 128 else 64;
    const curves: []const f32 = if (assets.mobile) &.{0.85} else &.{ 0.85, 0 };
    values: *const [size]f32,
    data: []u32,
    grade: [4]f32,
    toe: f32,

    const V = @Vector(3, f32);

    fn mix(a: V, b: V, t: f32) V {
        return a + (b - a) * @as(V, @splat(t));
    }

    fn encode(rgb: V, g: [4]f32) u32 {
        const luma = V{ 0.2126, 0.7152, 0.0722 };
        const zero: V = @splat(0);
        const one: V = @splat(1);
        var c = @min(@max(mix(@splat(@reduce(.Add, rgb * luma)), rgb, g[1]), zero), one);

        c = mix(c, c * c * (@as(V, @splat(3)) - c - c), g[0]);
        c = @max(c - @as(V, @splat(g[2])), zero) / @as(V, @splat(1 - g[2]));

        const high = @reduce(.Max, c);
        const vivid = (high - @reduce(.Min, c)) / (high + 0.02);
        const s = std.math.clamp((c[0] - c[2] + 0.02) / 0.18, 0, 1);

        c = mix(c, @splat(@reduce(.Add, c * luma)), @max(vivid - 0.4, 0) / @max(vivid, 0.01) * s * s * (3 - 2 * s) * g[3]);

        const e = @min(@max(c, zero), one) * @as(V, @splat(1023)) + @as(V, @splat(0.5));

        return @as(u32, @intFromFloat(e[0])) | (@as(u32, @intFromFloat(e[1])) << 10) | (@as(u32, @intFromFloat(e[2])) << 20);
    }

    fn fill(volume: *DisplayVolume, index: usize) void {
        const high = size - 1 - index;
        const hi = volume.values[high];
        for (0..high + 1) |low| {
            const lo = volume.values[low];
            const ih = 1 / (hi + 0.0001);
            const t = @min(lo, 0.16);
            const off = t * (0.2 - 0.625 * t);
            const ko = off * (volume.toe - volume.toe * lo * ih);
            // At the knee, top == peak and weight == 1 (identity below it).
            const peak = @max(hi - off, tone_knee);
            const top = shoulder(peak);
            const weight = 1 / (1 + display_desat * (peak - top));

            var encoded: [size]if (assets.mobile) u32 else f32 = undefined;
            for (low..high + 1) |mid| {
                const value = volume.values[mid];
                const c = (value * (1 + ko * ih) - (off + ko)) * (top / peak);
                const mapped = std.math.clamp(top + (c - top) * weight, 0, 1);
                const display = std.math.pow(f32, mapped, 0.4545);

                encoded[mid] = if (assets.mobile) @intFromFloat(display * 1023 + 0.5) else display;
            }
            for (low..high + 1) |mid| {
                const indices = [3]usize{ low, mid, high };
                inline for (.{ .{ 0, 1, 2 }, .{ 0, 2, 1 }, .{ 1, 0, 2 }, .{ 1, 2, 0 }, .{ 2, 0, 1 }, .{ 2, 1, 0 } }) |order| {
                    const r = indices[order[0]];
                    const g = indices[order[1]];
                    const b = indices[order[2]];
                    volume.data[(b * size + g) * size + r] = if (assets.mobile)
                        encoded[r] | (encoded[g] << 10) | (encoded[b] << 20)
                    else
                        encode(.{ encoded[r], encoded[g], encoded[b] }, volume.grade);
                }
            }
        }
    }
};

var graded_for: ?[4]f32 = null;

pub fn prepareGrade() void {
    if (assets.mobile or tone_desat != display_desat or std.c.getenv("DF_DESAT") != null) return;

    const grade = mapGrade(shared.terrain.current);

    if (graded_for) |g| if (std.mem.eql(f32, &g, &grade)) return;
    if (display_lut != 0) rlgl.rlUnloadTexture(display_lut);
    display_lut = 0;
    graded_for = null;

    for (grade) |v| if (!std.math.isFinite(v)) return;
    if (grade[2] >= 1) return;

    display_lut = makeDisplayLut(grade);
    glBindTexture(gl_texture_3d, 0);
    if (display_lut != 0) graded_for = grade;
}

fn makeDisplayLut(grade: [4]f32) c_uint {
    const side = DisplayVolume.size;
    // Cache toDisplay(toneLinear(rgb, 0.85)) once. The rational grid
    // concentrates precision in dark colors. The shader applies the inverse
    // curve and maps the endpoints to the first and last texel centers.
    const data = std.heap.page_allocator.alloc(u32, side * side * side * DisplayVolume.curves.len) catch return 0;
    defer std.heap.page_allocator.free(data);
    var values: [side]f32 = undefined;
    for (&values, 0..) |*v, i| {
        const t = @as(f32, @floatFromInt(i)) / (side - 1);
        v.* = if (i == side - 1) 65504 else 4 * t * t / (1 - t * t);
    }
    for (DisplayVolume.curves, 0..) |toe, k| {
        var volume = DisplayVolume{ .values = &values, .data = data[k * side * side * side ..][0 .. side * side * side], .grade = grade, .toe = toe };
        jobs.each(side, &volume, DisplayVolume.fill);
    }
    var id: c_uint = 0;
    _ = glGetError(); // Only an error during this upload should select the fallback.
    glGenTextures(1, &id);
    glBindTexture(gl_texture_3d, id);
    glTexImage3D(gl_texture_3d, 0, gl_rgb10_a2, side, side, @intCast(side * DisplayVolume.curves.len), 0, 0x1908, gl_unsigned_int_2_10_10_10_rev, data.ptr);
    glTexParameteri(gl_texture_3d, gl_texture_min_filter, gl_linear);
    glTexParameteri(gl_texture_3d, gl_texture_mag_filter, gl_linear);
    inline for (.{ gl_texture_wrap_s, gl_texture_wrap_t, gl_texture_wrap_r }) |wrap| glTexParameteri(gl_texture_3d, wrap, gl_clamp_to_edge);
    const failed = glGetError();
    if (failed != 0) {
        rl.TraceLog(rl.LOG_WARNING, "GL display volume failed %d", failed);
        rlgl.rlUnloadTexture(id);
        return 0;
    }
    return id;
}

const cloud_size = 512;

fn paintCloudRow(pixels: *const []u8, j: usize) void {
    const size = cloud_size;
    const span: f32 = 8;
    for (0..size) |i| {
        const x = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(size)) * span;
        const y = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(size)) * span;
        var v: f32 = 0;
        var a: f32 = 0.5;
        var f: f32 = 1;
        var period: u32 = 8;

        for (0..5) |_| {
            v += a * valueNoise(x * f, y * f, period);
            f *= 2;
            period *= 2;
            a *= 0.5;
        }

        pixels.*[j * size + i] = @intFromFloat(std.math.clamp(v, 0, 1) * 255);
    }
}

fn makeClouds() c_uint {
    const size = cloud_size;
    const pixels = std.heap.page_allocator.alloc(u8, size * size) catch return 0;
    defer std.heap.page_allocator.free(pixels);
    jobs.each(size, &pixels, paintCloudRow);

    const id = rlgl.rlLoadTexture(pixels.ptr, @intCast(size), @intCast(size), rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE, 1);

    rlgl.rlTextureParameters(id, rlgl.RL_TEXTURE_WRAP_S, rlgl.RL_TEXTURE_WRAP_REPEAT);
    rlgl.rlTextureParameters(id, rlgl.RL_TEXTURE_WRAP_T, rlgl.RL_TEXTURE_WRAP_REPEAT);
    rlgl.rlTextureParameters(id, rlgl.RL_TEXTURE_MAG_FILTER, rlgl.RL_TEXTURE_FILTER_LINEAR);

    var levels: c_int = 1;

    rlgl.rlGenTextureMipmaps(id, @intCast(size), @intCast(size), rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE, &levels);
    rlgl.rlTextureParameters(id, rlgl.RL_TEXTURE_MIN_FILTER, rlgl.RL_TEXTURE_FILTER_MIP_LINEAR);

    return id;
}

pub fn asMat(comptime T: type, m: anytype) T {
    return @as(*const T, @ptrCast(&m)).*;
}

fn shadeAt(m: rl.Matrix, at: [3]f32) rl.Matrix {
    return .{
        .m12 = m.m0 * at[0] + m.m4 * at[1] + m.m8 * at[2] + m.m12,
        .m13 = m.m1 * at[0] + m.m5 * at[1] + m.m9 * at[2] + m.m13,
        .m14 = m.m2 * at[0] + m.m6 * at[1] + m.m10 * at[2] + m.m14,
        .m15 = 1,
    };
}

fn flatMatrix(m: rl.Matrix) [16]f32 {
    return .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };
}

// The scene already contains composited translucent effects. Blending its
// alpha against a cleared display would darken those pixels a second time.
pub fn combatMap() bool {
    return switch (shared.terrain.current) {
        .alpine, .construction, .desert, .forest, .islands, .japan, .neon => true,
        else => bigground.active(),
    };
}

pub fn blitNativeScene(rt: rl.RenderTexture2D) void {
    if (!assets.mobile) return;

    rlgl.rlDrawRenderBatchActive();
    glBindFramebuffer(gl_read_framebuffer, rt.id);
    glBlitFramebuffer(0, 0, rt.texture.width, rt.texture.height, 0, 0, rl.GetRenderWidth(), rl.GetRenderHeight(), gl_color_buffer_bit, gl_nearest);
    glBindFramebuffer(gl_read_framebuffer, 0);
}

pub fn uploadStatic(transforms: []const rl.Matrix) c_uint {
    if (transforms.len == 0) return 0;

    const flat = std.heap.page_allocator.alloc([16]f32, transforms.len) catch return 0;

    defer std.heap.page_allocator.free(flat);

    for (transforms, 0..) |t, i| flat[i] = flatMatrix(t);

    return rlgl.rlLoadVertexBuffer(flat.ptr, @intCast(transforms.len * 64), false);
}

fn drawMeshBatch(mesh: rl.Mesh, material: rl.Material, transforms: []const rl.Matrix) void {
    const sh = material.shader;
    const inst_loc = sh.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)];

    if (inst_loc < 0 or transforms.len > inst_cap) return rl.DrawMeshInstanced(mesh, material, transforms.ptr, @intCast(transforms.len));

    const inst_vbo = &inst_vbos[inst_frame];

    if (inst_vbo.* == 0) inst_vbo.* = rlgl.rlLoadVertexBuffer(null, @intCast(inst_cap * 64), true);

    if (inst_ring + transforms.len > inst_cap) inst_ring = 0;

    for (transforms, 0..) |t, i| inst_stage[inst_ring + i] = flatMatrix(t);

    const base = inst_ring * 64;

    rlgl.rlUpdateVertexBuffer(inst_vbo.*, &inst_stage[inst_ring], @intCast(transforms.len * 64), @intCast(base));
    inst_ring += transforms.len;
    drawFromBuffer(mesh, material, inst_vbo.*, base, transforms.len);
}

pub fn stream(vbo: c_uint, data: *const anyopaque, bytes: usize) void {
    glBindBuffer(0x8892, vbo);
    glBufferData(0x8892, @intCast(bytes), data, 0x88E0);
    glBindBuffer(0x8892, 0);
}

pub fn drawFromBuffer(mesh: rl.Mesh, material: rl.Material, vbo: c_uint, base: usize, count: usize) void {
    drawFromStream(mesh, material, vbo, base, count, null);
}

const DrawRun = struct {
    const Program = struct { id: c_uint, tint: rl.Color };
    const Stand = struct { run: u32 = 0, vao: c_uint = 0, loc: c_int = -1 };

    depth: u32 = 0,
    number: u32 = 0,
    programs: [32]Program = undefined,
    count: usize = 0,
    stands: [512]Stand = @splat(.{}),
    vao: c_uint = 0,
    skin: ?c_uint = null,
    bump: ?c_uint = null,

    fn program(d: *DrawRun, id: c_uint) ?*Program {
        for (d.programs[0..d.count]) |*p| {
            if (p.id == id) return p;
        }

        return null;
    }

    fn remember(d: *DrawRun, id: c_uint, tint: rl.Color) void {
        if (d.count == d.programs.len) return;

        d.programs[d.count] = .{ .id = id, .tint = tint };
        d.count += 1;
    }

    fn ready(d: *DrawRun, vao: c_uint, loc: c_int) bool {
        const stand = &d.stands[vao % d.stands.len];

        if (stand.run == d.number and stand.vao == vao and stand.loc == loc) return true;

        stand.* = .{ .run = d.number, .vao = vao, .loc = loc };

        return false;
    }
};

var draw_run: DrawRun = .{};

pub fn beginDrawRun() void {
    draw_run.depth += 1;

    if (draw_run.depth > 1) return;

    draw_run.number +%= 1;
    draw_run.count = 0;
    draw_run.vao = 0;
    draw_run.skin = null;
    draw_run.bump = null;
}

pub fn endDrawRun() void {
    draw_run.depth -= 1;

    if (draw_run.depth > 0) return;

    if ((draw_run.bump orelse 0) > 0) {
        rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_NORMAL);
        rlgl.rlDisableTexture();
    }

    rlgl.rlActiveTextureSlot(0);
    rlgl.rlDisableTexture();
    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableShader();
}

fn sameTint(a: rl.Color, b: rl.Color) bool {
    return a.r == b.r and a.g == b.g and a.b == b.b and a.a == b.a;
}

fn drawFromStream(mesh: rl.Mesh, material: rl.Material, vbo: c_uint, base: usize, count: usize, single: ?*const [16]f32) void {
    const sh = material.shader;
    const inst_loc = sh.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)];

    rlgl.rlEnableShader(sh.id);

    const diffuse = material.maps[@intCast(rl.MATERIAL_MAP_DIFFUSE)];
    const running = draw_run.depth > 0;
    const known = if (running) draw_run.program(sh.id) else null;
    const fresh = known == null;
    const col_loc = sh.locs[@intCast(rl.SHADER_LOC_COLOR_DIFFUSE)];

    if (col_loc != -1 and (fresh or !sameTint(known.?.tint, diffuse.color))) {
        const c = diffuse.color;
        const v = [4]f32{ @as(f32, @floatFromInt(c.r)) / 255, @as(f32, @floatFromInt(c.g)) / 255, @as(f32, @floatFromInt(c.b)) / 255, @as(f32, @floatFromInt(c.a)) / 255 };

        rlgl.rlSetUniform(col_loc, &v, rl.SHADER_UNIFORM_VEC4, 1);

        if (known) |p| p.tint = diffuse.color;
    }

    if (fresh) {
        const view = rlgl.rlGetMatrixModelview();
        const proj = rlgl.rlGetMatrixProjection();
        const view_loc = sh.locs[@intCast(rl.SHADER_LOC_MATRIX_VIEW)];
        const proj_loc = sh.locs[@intCast(rl.SHADER_LOC_MATRIX_PROJECTION)];
        const normal_loc = sh.locs[@intCast(rl.SHADER_LOC_MATRIX_NORMAL)];

        if (view_loc != -1) rlgl.rlSetUniformMatrix(view_loc, view);
        if (proj_loc != -1) rlgl.rlSetUniformMatrix(proj_loc, proj);
        if (normal_loc != -1) rlgl.rlSetUniformMatrix(normal_loc, asMat(rlgl.Matrix, rm.MatrixIdentity()));

        rlgl.rlSetUniformMatrix(sh.locs[@intCast(rl.SHADER_LOC_MATRIX_MVP)], asMat(rlgl.Matrix, rm.MatrixMultiply(rm.MatrixMultiply(asMat(rm.Matrix, rlgl.rlGetMatrixTransform()), asMat(rm.Matrix, view)), asMat(rm.Matrix, proj))));

        if (running) draw_run.remember(sh.id, diffuse.color);
    }

    if (diffuse.texture.id > 0) {
        const slot: c_int = 0;

        if (!running or draw_run.skin != diffuse.texture.id) {
            rlgl.rlActiveTextureSlot(0);
            rlgl.rlEnableTexture(diffuse.texture.id);
            draw_run.skin = diffuse.texture.id;
        }

        if (fresh) rlgl.rlSetUniform(sh.locs[@intCast(rl.SHADER_LOC_MAP_DIFFUSE)], &slot, rl.SHADER_UNIFORM_INT, 1);
    } else if (running and draw_run.skin != 0) {
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlDisableTexture();
        draw_run.skin = 0;
    }

    const samples_normal = sh.locs[@intCast(rl.SHADER_LOC_MAP_NORMAL)] >= 0;
    const bump = material.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture.id;
    if (samples_normal and (!running or draw_run.bump != bump)) {
        rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_NORMAL);
        if (bump != 0) rlgl.rlEnableTexture(bump) else rlgl.rlDisableTexture();
        if (running) draw_run.bump = bump;
    }

    if (!running or draw_run.vao != mesh.vaoId) _ = rlgl.rlEnableVertexArray(mesh.vaoId);

    if (assets.mobile and inst_loc < 0 and single != null) {
        // The staging buffer already holds column-major data, including
        // all three finish fields. Send exactly those 64 bytes once.
        glUniformMatrix4fv(sh.locs[@intCast(rl.SHADER_LOC_MATRIX_MODEL)], 1, 0, single.?);
    } else {
        const ready = running and draw_run.ready(mesh.vaoId, inst_loc);

        rlgl.rlEnableVertexBuffer(vbo);

        for (0..4) |i| {
            const loc: c_uint = @intCast(inst_loc + @as(c_int, @intCast(i)));

            if (!ready) rlgl.rlEnableVertexAttribute(loc);
            rlgl.rlSetVertexAttribute(loc, 4, rlgl.RL_FLOAT, false, 64, @intCast(base + i * 16));
            if (!ready) rlgl.rlSetVertexAttributeDivisor(loc, 1);
        }
    }

    tally(mesh, count);

    if (mesh.indices != null) {
        rlgl.rlDrawVertexArrayElementsInstanced(0, mesh.triangleCount * 3, null, @intCast(count));
    } else {
        rlgl.rlDrawVertexArrayInstanced(0, mesh.vertexCount, @intCast(count));
    }

    if (running) {
        draw_run.vao = mesh.vaoId;
        return;
    }

    if (samples_normal and bump > 0) {
        rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_NORMAL);
        rlgl.rlDisableTexture();
    }

    rlgl.rlActiveTextureSlot(0);
    if (diffuse.texture.id > 0) rlgl.rlDisableTexture();

    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableShader();
}

pub const GroundBake = enum { off, baking, baked };
var fallback_sh: [9][3]f32 = undefined;
var fallback_key: ?[6]f32 = null;
const ground_lit_slot: c_int = 2;
const ground_code_slot: c_int = 10;

pub const Renderer = struct {
    const Road = struct {
        shader: rl.Shader,
        soft: bool = false,
        locs: Locs,
        lightmap: rl.Texture2D = .{},
        baking: bool = false,
        runtime: bool = false,
    };

    lit: rl.Shader,
    firing_light: [4]f32 = @splat(0),
    lit_open: rl.Shader,
    open_locs: Locs,
    lit_inst: rl.Shader,
    lit_inst_cut: rl.Shader,
    lit_inst_eq: rl.Shader,
    equal_cut: bool = false,
    prepass_inst: [2]rl.Shader,
    prepass_sway: [2][2]c_int,
    cut_locs: Locs,
    cut_inst_locs: [inst_names.len]c_int,
    eq_locs: Locs,
    eq_inst_locs: [inst_names.len]c_int,
    inst_normal: [3]bool = @splat(false),
    inst_vals: [inst_names.len]f32 = @splat(0),
    cut_inst_bound: ?[inst_names.len]f32 = null,
    prop_kinds: [prop_kind_count]PropKind = @splat(.{}),
    flora_fits: [3][2]PropKind = @splat(@splat(.{})),
    prop_kind_defines: [768]u8 = undefined,
    prop_kind_length: ?usize = null,
    inst_sent: [inst_names.len]?f32 = @splat(null),
    eq_inst_bound: ?[inst_names.len]f32 = null,
    scenery: Scenery,
    other_scenery: ?Scenery = null,
    leaf_bound: [leaf_program_count]?[inst_names.len]f32 = @splat(null),
    leaf_solid: bool = false,
    flora: bool = false,
    flora_card: ?[4]f32 = null,
    flora_blade: bool = false,
    grass_contact: [4]f32 = @splat(0),
    grass_program: c_uint = 0,
    grass_location: c_int = -1,
    grass_bound: bool = false,
    blade_pick: [4]f32 = @splat(0),
    blade_keep: [4]f32 = @splat(1),
    blade_look: [4]f32 = @splat(1),
    blade_tone: [3]f32 = @splat(1),
    flora_lay: f32 = 0,
    flora_zoom: f32 = 1,
    world_params: ?LightingParams = null,
    inst_lighting: ?InstanceLighting = null,
    veil: ?Veil = null,
    prop_bound: [prop_program_count]?[inst_names.len]f32 = @splat(null),
    surface: ?Surface = null,
    gun_mr: bool = false,
    forged_metal: bool = false,
    drawing_viewmodel: bool = false,

    irr_last: [9][3]f32 = std.mem.zeroes([9][3]f32),
    actor_burst: [2][3]f32 = @splat(@splat(0)),
    wounds: ?*const Wounds = null,
    person_hide: f32 = 0,
    person_loc: c_int = -2,
    car_look_bound: [car_program_count]?[5]f32 = @splat(null),
    lit_solid: rl.Shader,
    solid_locs: Locs,
    solid_material: rl.Material,
    static_chunk: ?struct { shader: rl.Shader, locs: Locs, soft: bool } = null,
    tier_fade: ?struct { shader: rl.Shader, locs: Locs, fade: c_int, hide: c_int, indoor: c_int } = null,
    static_chunk_ready: bool = false,
    roadside: ?struct { shader: rl.Shader, locs: Locs, soft: bool } = null,
    road_surface: ?Road = null,
    road_open: ?Road = null,
    lit_terrain: [terrain_program_count]rl.Shader,
    solid_generic: rl.Shader,
    terrain_generic: [terrain_program_count]rl.Shader,
    terrain_wanted: bool = false,
    terrain_tried: [terrain_variants.len]bool = @splat(false),
    ground_plain: bool = false,
    terrain_locs: [terrain_program_count]Locs,
    terrain_material: [terrain_program_count]rl.Material,
    terrain_uniforms_bound: bool = false,
    terrain_surface: [terrain_program_count]?Surface = @splat(null),
    terrain_wet: [terrain_program_count]?bool = @splat(null),
    ground_bake: GroundBake = .off,
    rain_film: rl.Texture2D = .{},
    ground_color: rl.Texture2D = std.mem.zeroes(rl.Texture2D),
    frontier_bank: rl.Texture2D = .{},
    frontier_bake_on: bool = false,
    ground_code: rl.Texture2D = std.mem.zeroes(rl.Texture2D),
    depth: rl.Shader,
    depth_inst: rl.Shader,
    depth_skin: rl.Shader = undefined,
    depth_bones: c_int = -1,
    dyn_targets: [if (assets.mobile) 2 else 1][2]c_uint = @splat(.{ 0, 0 }),
    dyn_target_index: usize = 0,
    dyn_vp: rl.Matrix = .{},
    dyn_on: bool = false,
    car_vp: rl.Matrix = .{},
    car_on: bool = false,
    inst_locs: Locs,
    inst_sediment: bool = false,
    surface_fine: bool = true,
    sky: rl.Shader,
    lit_material: rl.Material,
    depth_material: rl.Material,
    sky_material: rl.Material,
    night_field: rl.Texture2D = .{},
    sky_mesh: rl.Mesh,
    sky_at: rl.Matrix = .{},
    sky_sun: [3]f32 = .{ 1, 0, 0 },
    sky_clock: f32 = 0,
    locs: Locs,
    sky_locs: SkyLocs,
    photo_sky: ?PhotoSky,
    env: rl.Texture2D,
    mats: [5]rl.Texture2D = @splat(.{ .id = 0, .width = 0, .height = 0, .mipmaps = 0, .format = 0 }),
    mat_on: f32 = 0,
    ground_detail: rl.Texture2D = .{ .id = 0, .width = 0, .height = 0, .mipmaps = 0, .format = 0 },
    ground_map: rl.Texture2D = .{ .id = 0, .width = 0, .height = 0, .mipmaps = 0, .format = 0 },
    ground_ao: [2]f32 = .{ 0, 1 },
    sun_light: [3]f32 = .{ 0.5, 0.48, 0.44 },
    sky_fill: [3]f32 = .{ 0.7, 0.73, 0.8 },
    ground_fill: [3]f32 = .{ 0.56, 0.59, 0.66 },
    haze: f32 = 0,
    cloud_horizon: f32 = 0.12,
    sky_blend: f32 = 0,
    clear_horizon: bool = false,
    sun_disk: f32 = 6,
    haze_color: [3]f32 = .{ 0, 0, 0 },
    aerial: [4]f32 = .{ 0, 0, 0, 0 },
    ground_xf: [3]f32 = .{ 0, 0, 0 },
    sea_time: f32 = 0,
    view_probe: c_uint = 0,
    fine: [2]c_uint = .{ 0, 0 },
    static_view: StaticView = .{},
    static_fbo: c_uint = 0,
    static_depth: c_uint = 0,
    static_texel: f32 = 1.0 / @as(f32, @floatFromInt(static_res)),
    static_size: c_int = static_res,
    static_metres: f32 = 0.1,
    static_range: f32 = 399,
    coarse: bool = false,
    static_shadow: bool = false,
    fog_color: [3]f32 = .{ 0.62, 0.80, 0.96 },
    post: bool = false,
    ssao: bool = true,
    bloom: bool = true,
    fxaa: bool = true,
    render_scale: f32 = if (assets.mobile) 0.75 else 1,
    bloom_strength: f32 = 0.06,
    ao_strength: f32 = 0.6,
    fx: Post = .{},
    cam_fovy: f32 = 70,
    vm_pass: bool = false,
    in_post: bool = false,
    environment: *const Environment.Preset = Environment.Id.midday.definition(),
    day_clouds: f32 = 0,
    lamps: @import("lamps.zig").Grid = .{},
    scene_light: ?Environment.Light = null,
    mr_ao: bool = true,
    armour: bool = false,
    sun_dir: Vec3,
    sun_color: [3]f32,
    env_scale: f32,
    exposure: f32 = 0.85,
    amb_sky: [3]f32 = .{ 0.96, 1.06, 1.32 },
    amb_ground: [3]f32 = .{ 0.67, 0.56, 0.44 },
    shade_tint: [3]f32 = .{ 0.88, 0.92, 1.06 },
    zenith: [3]f32 = .{ 0.06, 0.22, 0.66 },
    grade_tint: [3]f32 = .{ 1.02, 1.0, 0.97 },
    grade_sat: f32 = 1.06,
    fog: f32 = 0.004,
    fog_start: ?f32 = null,
    light_vp: rl.Matrix = .{},
    phase: Phase = .main,
    skip: bool = false,
    here: ?[9][3]f32 = null,
    here_at: Vec3 = .{},
    keep_color: bool = false,
    stage: ?Stage = null,
    fill_gain: f32 = 1,
    rim_gain: f32 = 0.28,
    world_batch: WorldBatch = .{},

    pub fn init(sky_path: [:0]const u8, sky_mesh: rl.Mesh) Renderer {
        const lit = fastShader(lit_vs, lit_fs);

        assets.pace();

        const lit_open = fastShader(lit_vs, lit_fs_open);

        assets.pace();

        if (matlib_tex == 0) matlib_tex = materials.load();

        assets.pace();

        const frontier_bake_on = assets.mobile and (@import("walkcam.zig").setting("DF_FRONTIERBANK", "debug.df.frontierbank") orelse 1) > 0;
        var lit_inst = fastShader(lit_inst_vs, lit_fs_plain);

        assets.pace();

        var lit_inst_cut = fastShader(lit_inst_vs, lit_fs_plain_cut);
        var cut_inst_locs: [inst_names.len]c_int = undefined;
        for (inst_names, &cut_inst_locs) |name, *location| location.* = rl.GetShaderLocation(lit_inst_cut, name);
        const matlib_unit = matlib_slot;
        rl.SetShaderValue(lit_inst_cut, rl.GetShaderLocation(lit_inst_cut, "matLib"), &matlib_unit, rl.SHADER_UNIFORM_INT);

        lit_inst_cut.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(lit_inst_cut, "instanceTransform");
        assets.pace();

        var lit_inst_eq = fastShader(lit_inst_vs, lit_fs_plain_eq);
        var eq_inst_locs: [inst_names.len]c_int = undefined;

        for (inst_names, &eq_inst_locs) |name, *location| location.* = rl.GetShaderLocation(lit_inst_eq, name);

        rl.SetShaderValue(lit_inst_eq, rl.GetShaderLocation(lit_inst_eq, "matLib"), &matlib_unit, rl.SHADER_UNIFORM_INT);
        lit_inst_eq.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(lit_inst_eq, "instanceTransform");
        assets.pace();

        const fade = fastShader(lit_inst_vs, prepass_fs);
        var prepass_inst = [2]rl.Shader{ if (assets.mobile) fastShader(lit_inst_vs, prepass_full_fs) else fade, fade };
        var prepass_sway: [2][2]c_int = undefined;
        for (&prepass_inst, &prepass_sway) |*sh, *locs| {
            if (sh.id == rlgl.rlGetShaderIdDefault()) sh.* = fade;
            sh.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(sh.*, "instanceTransform");
            locs.* = .{ rl.GetShaderLocation(sh.*, "sway"), rl.GetShaderLocation(sh.*, "swayTime") };
        }
        assets.pace();

        const depth = shader(depth_vs, depth_fs);

        assets.pace();

        var depth_inst = shader(depth_inst_vs, depth_fs);

        assets.pace();

        lit_inst.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(lit_inst, "instanceTransform");

        const lit_solid = fastShader(lit_rigid_vs, lit_fs_opaque);

        assets.pace();

        var lit_terrain: [terrain_program_count]rl.Shader = undefined;

        for (0..terrain_variants.len) |k| {
            lit_terrain[k] = if (assets.mobile) lit_solid else terrainShader(k, "");
            assets.pace();
        }
        lit_terrain[frontier_outside_terrain] = lit_terrain[frontier_terrain];
        lit_terrain[frontier_baking_terrain] = lit_terrain[frontier_terrain];
        lit_terrain[frontier_baked_terrain] = lit_terrain[frontier_terrain];
        lit_terrain[frontier_baked_detail_terrain] = lit_terrain[frontier_terrain];
        lit_terrain[open_baked_terrain] = lit_terrain[baked_terrain];
        lit_terrain[open_dry_baked_terrain] = lit_terrain[dry_baked_terrain];
        lit_terrain[open_sea] = lit_terrain[baked_terrain];
        lit_terrain[molten] = lit_terrain[baked_terrain];
        lit_terrain[page_terrain] = lit_terrain[dry_baked_terrain];

        inline for (.{ lit, lit_open, lit_inst, lit_inst_cut, lit_inst_eq, lit_solid }) |sh| attachSky(sh);

        for (lit_terrain[0..terrain_variants.len]) |sh| attachSky(sh);

        assets.pace();

        var solid_material = rl.LoadMaterialDefault();

        var terrain_material: [terrain_program_count]rl.Material = undefined;
        var terrain_locs: [terrain_program_count]Locs = undefined;

        for (&terrain_material, &terrain_locs, lit_terrain) |*m, *l, sh| {
            m.* = rl.LoadMaterialDefault();
            m.shader = sh;
            l.* = locsFor(sh);
        }

        solid_material.shader = lit_solid;
        depth_inst.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(depth_inst, "instanceTransform");

        const sky = shader(sky_vs, sky_fs);

        assets.pace();

        var lit_material = rl.LoadMaterialDefault();
        var sky_material = rl.LoadMaterialDefault();
        var image = rl.LoadImage(sky_path.ptr);

        assets.pace();

        const sun = findSun(image);
        const env_boost: f32 = if (assets.mobile) lowRange(&image) else 1;

        assets.pace();

        if (assets.mobile) rl.ImageMipmaps(&image);

        assets.pace();

        var env = rl.LoadTextureFromImage(image);

        rl.UnloadImage(image);

        if (!assets.mobile) rl.GenTextureMipmaps(&env);
        rl.SetTextureFilter(env, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(env, rl.TEXTURE_WRAP_REPEAT);

        lit_material.shader = lit;
        sky_material.shader = sky;

        var depth_material = rl.LoadMaterialDefault();

        depth_material.shader = shader(depth_vs, opaque_depth_fs);
        depth_material.maps[0].texture.id = 0;

        const reserved = early orelse Post{};

        early = null;

        return .{
            .fx = reserved,
            .post = !assets.mobile and !envOff("DF_POST") and std.c.getenv("DF_VIEW") == null,
            .ssao = std.c.getenv("DF_NOAO") == null,
            .bloom = std.c.getenv("DF_NOBLOOM") == null,
            .fxaa = std.c.getenv("DF_NOFXAA") == null,
            .lit = lit,
            .lit_open = lit_open,

            .open_locs = locsFor(lit_open),
            .lit_inst = lit_inst,
            .surface_fine = !strain.plain,
            .frontier_bake_on = frontier_bake_on,
            .lit_inst_cut = lit_inst_cut,
            .prepass_inst = prepass_inst,
            .prepass_sway = prepass_sway,
            .cut_locs = locsFor(lit_inst_cut),
            .cut_inst_locs = cut_inst_locs,
            .lit_inst_eq = lit_inst_eq,
            .eq_locs = locsFor(lit_inst_eq),
            .eq_inst_locs = eq_inst_locs,
            .scenery = Scenery.init(if (!assets.mobile) .weather else if (@import("race.zig").isRaceMap(shared.terrain.current)) .hazy else .clear),
            .lit_solid = lit_solid,
            .solid_locs = locsFor(lit_solid),
            .solid_material = solid_material,
            .lit_terrain = lit_terrain,
            .terrain_locs = terrain_locs,
            .terrain_material = terrain_material,
            .solid_generic = lit_solid,
            .terrain_generic = lit_terrain,
            .depth = depth,
            .depth_inst = depth_inst,
            .inst_locs = locsFor(lit_inst),
            .sky = sky,
            .lit_material = lit_material,
            .depth_material = depth_material,
            .sky_material = sky_material,
            .sky_mesh = sky_mesh,
            .photo_sky = if (assets.mobile) PhotoSky.load() else null,
            .locs = locsFor(lit),
            .sky_locs = .{
                .env_map = rl.GetShaderLocation(sky, "envMap"),
                .env_scale = rl.GetShaderLocation(sky, "envScale"),
                .exposure = rl.GetShaderLocation(sky, "exposure"),
                .grade_tint = rl.GetShaderLocation(sky, "gradeTint"),
                .grade_sat = rl.GetShaderLocation(sky, "gradeSat"),
                .sun_dir = rl.GetShaderLocation(sky, "sunDir"),
                .time = rl.GetShaderLocation(sky, "time"),
                .post = rl.GetShaderLocation(sky, "postFx"),
                .fog_color = rl.GetShaderLocation(sky, "fogColor"),
                .prism = rl.GetShaderLocation(sky, "prism"),
                .zenith = rl.GetShaderLocation(sky, "skyZenith"),
                .haze = rl.GetShaderLocation(sky, "atmosphere"),
                .haze_color = rl.GetShaderLocation(sky, "hazeCol"),
                .photo = rl.GetShaderLocation(sky, "skyMode"),
                .photo_sky = rl.GetShaderLocation(sky, "photoSky"),
                .photo_yaw = rl.GetShaderLocation(sky, "photoYaw"),
                .weather = rl.GetShaderLocation(sky, "weather"),
                .celestial = rl.GetShaderLocation(sky, "celestial"),
                .clouds = rl.GetShaderLocation(sky, "cloudTex"),
            },
            .env = env,
            .sun_dir = sun.dir,
            .sun_color = sun.color,
            .env_scale = sun.env_scale * env_boost,
        };
    }

    var tuned_environment: Environment.Preset = undefined;

    fn tunedEnvironment(base: *const Environment.Preset) *const Environment.Preset {
        const spec = std.c.getenv("DF_ENV") orelse return base;
        var pairs = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ';');

        tuned_environment = base.*;

        while (pairs.next()) |pair| {
            const eq = std.mem.indexOfScalar(u8, pair, '=') orelse continue;
            var values = std.mem.tokenizeScalar(u8, pair[eq + 1 ..], ',');

            inline for (.{ "direct", "fill", "top", "rim", "glow" }) |name| {
                if (std.mem.eql(u8, pair[0..eq], name)) {
                    for (&@field(tuned_environment, name)) |*v| v.* = std.fmt.parseFloat(f32, values.next() orelse break) catch v.*;
                }
            }

            inline for (.{ "angle", "azimuth", "ambient", "clouds", "lamps" }) |name| {
                if (std.mem.eql(u8, pair[0..eq], name)) @field(tuned_environment, name) = std.fmt.parseFloat(f32, values.next() orelse "") catch @field(tuned_environment, name);
            }
        }

        return &tuned_environment;
    }

    fn tunedPalette(base: shared.maps.Palette) shared.maps.Palette {
        var p = base;
        const spec = std.c.getenv("DF_PAL") orelse return p;
        var pairs = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ';');

        while (pairs.next()) |pair| {
            const eq = std.mem.indexOfScalar(u8, pair, '=') orelse continue;
            var values = std.mem.tokenizeScalar(u8, pair[eq + 1 ..], ',');

            inline for (.{ "sun_dir", "sun_tint", "grade_tint", "fog_color", "amb_sky", "amb_ground", "shade_tint", "zenith", "sun_light", "sky_fill", "ground_fill", "aerial" }) |name| {
                if (std.mem.eql(u8, pair[0..eq], name)) {
                    for (&@field(p, name)) |*v| v.* = std.fmt.parseFloat(f32, values.next() orelse break) catch v.*;
                }
            }

            inline for (.{ "grade_sat", "fog", "haze", "cloud_horizon", "sun_disk" }) |name| {
                if (std.mem.eql(u8, pair[0..eq], name)) @field(p, name) = std.fmt.parseFloat(f32, values.next() orelse "") catch @field(p, name);
            }

            if (std.mem.eql(u8, pair[0..eq], "fog_start")) p.fog_start = std.fmt.parseFloat(f32, values.next() orelse "") catch p.fog_start;
            if (std.mem.eql(u8, pair[0..eq], "sun_elevation")) p.sun_elevation = std.fmt.parseFloat(f32, values.next() orelse "") catch p.sun_elevation;
        }

        return p;
    }

    pub fn applyPalette(r: *Renderer, base: shared.maps.Palette) void {
        const p = tunedPalette(base);
        const mag = (r.sun_color[0] + r.sun_color[1] + r.sun_color[2]) / 3;

        r.sun_dir = (Vec3{ .x = p.sun_dir[0], .y = p.sun_dir[1], .z = p.sun_dir[2] }).normalize();
        r.sun_color = .{ mag * p.sun_tint[0], mag * p.sun_tint[1], mag * p.sun_tint[2] };
        r.grade_tint = p.grade_tint;
        r.grade_sat = if (shared.terrain.current == .desert and shared.maps.desert.noon) 0.92 else if (shared.terrain.current == .forest and shared.maps.forest.hour == .day) p.grade_sat else p.grade_sat * 0.9;
        r.fog = p.fog;
        r.fog_start = p.fog_start;
        r.fog_color = p.fog_color;
        r.amb_sky = p.amb_sky;
        r.amb_ground = p.amb_ground;
        r.shade_tint = p.shade_tint;
        r.zenith = p.zenith;
        r.sun_light = p.sun_light;
        r.sky_fill = p.sky_fill;
        r.ground_fill = p.ground_fill;
        r.haze = p.haze;
        r.cloud_horizon = p.cloud_horizon;
        r.sky_blend = p.sky_blend;
        r.sun_disk = p.sun_disk;
        r.aerial = p.aerial;
        photo.sky = skies.forMap(@tagName(shared.terrain.current));

        const sky = photo.sky orelse {
            photo.want(p.sky, p.sky_sun);

            return;
        };
        const flat = (Vec3{ .x = p.sun_dir[0], .z = p.sun_dir[2] }).normalize();
        const tint_luma = sky.sun_tint[0] * 0.2126 + sky.sun_tint[1] * 0.7152 + sky.sun_tint[2] * 0.0722;
        const light_luma = r.sun_light[0] * 0.2126 + r.sun_light[1] * 0.7152 + r.sun_light[2] * 0.0722;

        const elevation: f32 = p.sun_elevation orelse if (shared.terrain.current == .alpine) 0.36 else sky.sun_elevation;

        r.sun_dir = (Vec3{ .x = flat.x * @cos(elevation), .y = @sin(elevation), .z = flat.z * @cos(elevation) }).normalize();
        r.sun_color = .{ mag * sky.sun_tint[0], mag * sky.sun_tint[1], mag * sky.sun_tint[2] };

        for (&r.sun_light, sky.sun_tint) |*c, t| c.* = t * light_luma / tint_luma;

        if (!assets.mobile and shared.terrain.current == .forest and r.environment.id == .midday) {
            for (&r.sun_light, [3]f32{ 0.97, 1.0, 1.05 }) |*c, k| c.* *= k;
        }

        r.zenith = panoramaRadiance(r.exposure, sky.zenith);
        r.sky_blend = 0;
        photo.want(sky.name, sky.sun_u);
    }

    pub fn clearCombatAir(r: *Renderer) void {
        r.clear_horizon = true;
        r.fog = if (bigground.active()) bigground.map().look.haze else 0;
        r.fog_start = 1e9;
        r.haze = 0;
        r.aerial = @splat(0);
        r.sky_blend = 0;

        if (!assets.mobile) {
            const air: [2]f32 = switch (shared.terrain.current) {
                .desert => .{ 0.0033, 46 },
                .forest => .{ 0.0039, 39 },
                .islands => .{ 0.0031, 48 },
                .japan => .{ 0.0029, 45 },
                .construction => .{ 0.0034, 50 },
                else => .{ r.fog, 1e9 },
            };
            r.fog = air[0];
            r.fog_start = air[1];
        }

        if (shared.terrain.current == .alpine) {
            r.fog = 0.0042;
            r.fog_start = 75;
            r.fog_color = .{ 0.7, 0.77, 0.87 };
        }
    }

    fn loadNightField(id: Environment.Id) rl.Texture2D {
        const bytes: []const u8 = switch (id) {
            .dawn => @embedFile("baked/dawn.jpg"),
            .golden_hour => @embedFile("baked/golden_hour.jpg"),
            .rainy => @embedFile("baked/rainy.jpg"),
            .galaxy => @embedFile("baked/galaxy.jpg"),
            else => return .{},
        };
        const image = rl.LoadImageFromMemory(".jpg", bytes.ptr, @intCast(bytes.len));
        if (image.data == null) return .{};
        defer rl.UnloadImage(image);
        var texture = rl.LoadTextureFromImage(image);
        if (texture.id == 0) return .{};
        rl.GenTextureMipmaps(&texture);
        rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_REPEAT);
        return texture;
    }

    fn dayField(r: *const Renderer) f32 {
        return if (r.night_field.id != 0 and r.environment.night == 0) 1 else 0;
    }

    pub fn releaseEnvironment(r: *Renderer) void {
        if (r.rain_film.id != 0) {
            // Scene copies share the menu's material map storage.
            r.solid_material.maps[ground_lit_slot].texture = .{};
            inline for (.{ baked_terrain, dry_baked_terrain, open_baked_terrain, open_dry_baked_terrain, page_terrain, frontier_baked_terrain, frontier_baked_detail_terrain }) |k| {
                r.terrain_material[k].maps[ground_code_slot].texture = .{};
            }
            rl.UnloadTexture(r.rain_film);
        }
        r.rain_film = .{};
        r.lamps.release();
        aurora.release();
        if (!assets.mobile) peaks.release();
        if (r.night_field.id != 0) rl.UnloadTexture(r.night_field);
        r.night_field = .{};
    }

    // Called once on a fresh scene copy after map/sky setup, before baking
    // either shadow atlas. The retained menu renderer never inherits this state.
    pub fn applyEnvironment(r: *Renderer, id: Environment.Id) void {
        r.environment = tunedEnvironment(mapEnvironment(shared.terrain.current, id));
        // The clear panorama has only a handful of clouds at the horizon.
        // Preserve the existing cloud banks in the other daytime photographs.
        r.day_clouds = if (id == .midday and std.mem.eql(u8, skyName(), "alpine_day")) r.environment.clouds else 0;
        neoncity.mood = id;
        r.releaseEnvironment();
        r.night_field = loadNightField(r.environment.id);
        if (r.environment.curtain > 0) aurora.load();
        if (id == .galaxy and r.night_field.id == 0)
            r.environment = mapEnvironment(shared.terrain.current, .moonlight);
        r.lamps = .build(r.environment.lamps);
        // A map with no lamp fixtures can still have glowing windows.
        const daylight = r.environment.rain == 0 and r.lamps.params[3] == 0;
        const mode: SceneryMode = if (r.fog != 0)
            (if (daylight) .hazy else .weather)
        else if (daylight)
            .clear
        else if (r.environment.rain == 0)
            .night
        else if (r.environment.rain == 1)
            .rain
        else
            .weather;
        if (assets.mobile and mode != r.scenery.mode) {
            // Keep the last two sets for replay and weather toggles. A third
            // combination replaces the inactive set during scene loading.
            if (r.other_scenery) |*old| {
                if (old.mode != mode) {
                    old.release();
                    r.other_scenery = null;
                }
            }
            if (r.other_scenery == null) r.other_scenery = Scenery.init(mode);
            std.mem.swap(Scenery, &r.scenery, &r.other_scenery.?);
            r.terrain_uniforms_bound = false;
            r.leaf_bound = @splat(null);
            r.prop_bound = @splat(null);
        }
        soft_map = settings.soft_shadows;
        r.scenery.fill();
        r.terrain_uniforms_bound = false;

        if (r.scene_light == null) r.scene_light = .{
            .direction = r.sun_dir,
            .sun = r.sun_light,
            .sky = r.sky_fill,
            .ground = r.ground_fill,
            .horizon = r.fog_color,
            .zenith = r.zenith,
        };
        var lighting = r.environment.*;
        // Keep the circuit sunset aligned with the track. Rotating its
        // shadow frustum pulls extra rows of roadside trees into the pass.
        if (id == .golden_hour and !combatMap() and shared.terrain.current != .neon_race) {
            lighting.angle = -0.22;
            lighting.azimuth = 0;
        }
        const light = lighting.resolve(r.scene_light.?);
        r.sun_dir = light.direction;
        shadow_frame = if (shared.terrain.current == .desert_race) framed: {
            var scene = r.scene_light.?;
            scene.direction = frontier_frame.normalize();

            break :framed lighting.resolve(scene).direction;
        } else null;

        if (id != .midday) {
            if (shadow_frame) |frame| r.sun_dir = frame;
        }

        r.sun_light = light.sun;
        r.sky_fill = light.sky;
        r.ground_fill = light.ground;
        r.fog_color = light.horizon;
        r.zenith = light.zenith;

        if (!assets.mobile and id == .midday and shared.terrain.current == .forest) {
            for (&r.fog_color, [3]f32{ 1.03, 0.94, 1.02 }) |*c, k| c.* *= k;
        }

        if (!assets.mobile and id == .rainy) {
            if (shared.terrain.current == .islands) r.fog_color = .{ 0.27, 0.325, 0.385 };

            const veil: ?[2]f32 = switch (shared.terrain.current) {
                .alpine => .{ 0.0105, 34 },
                .construction => .{ 0.0068, 40 },
                .forest => .{ 0.0062, 42 },
                .desert => .{ 0.0058, 44 },
                .japan => .{ 0.0050, 45 },
                else => null,
            };

            if (veil) |v| {
                r.fog = v[0];
                r.fog_start = v[1];
                r.fog_color = .{ 0.265, 0.31, 0.35 };
            }
        }

        if (shared.terrain.current == .forest_race and id == .rainy) {
            // Keep the braking zone clear. Low cloud fills the hollows
            // between the pine stands, thinning rapidly above the valley.
            r.fog = 0.0076;
            r.fog_start = 16;
            r.fog_color = .{ 0.37, 0.415, 0.455 };
        }
        if (!assets.mobile) peaks.load(r);
    }

    pub fn beginDynamic(r: *Renderer, eye: Vec3, forward: Vec3, casters: ?[]const Vec3) void {
        if (r.dyn_targets[0][0] == 0) {
            if (@import("walkcam.zig").setting("DF_DYNRES", "debug.df.dynres")) |v| {
                if (v >= 256 and v <= 4096) dyn_res = @intFromFloat(v);
            }

            if (!assets.mobile) {
                const limit = @import("skygl.zig").getInt(0x0D33); // GL_MAX_TEXTURE_SIZE
                if (limit >= car_atlas_width + car_res) dyn_res = @min(dyn_res, limit - car_atlas_width);
            }
            atlas_w = dyn_res + car_atlas_width;
            for (&r.dyn_targets) |*atlas| {
                atlas_late = early_atlas[0] == 0 or dyn_res != default_dyn_res;
                atlas.* = if (atlas_late) depthAtlas(atlas_w, dyn_res) else early_atlas;
                early_atlas = .{ 0, 0 };
            }
            r.depth_skin = shader(depth_skin_vs, depth_fs);
            r.depth_skin.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEIDS)] = rl.GetShaderLocationAttrib(r.depth_skin, "vertexBoneIndices");
            r.depth_skin.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEWEIGHTS)] = rl.GetShaderLocationAttrib(r.depth_skin, "vertexBoneWeights");
            r.depth_bones = rl.GetShaderLocation(r.depth_skin, "boneMatrices");
        }

        r.dyn_target_index = (r.dyn_target_index + 1) % r.dyn_targets.len;
        const flat = Vec3{ .x = forward.x, .z = forward.z };
        const ahead = if (flat.length() > 0.01) flat.normalize() else Vec3{ .z = 1 };
        const focus = eye.add(ahead.scale(dyn_span * 0.3));
        const look = r.sun_dir.neg();
        const ref: Vec3 = if (@abs(r.sun_dir.y) > 0.97) .{ .z = 1 } else .{ .y = 1 };
        const side = look.cross(ref).normalize();
        const lift = side.cross(look);
        const snap = dyn_span / @as(f32, @floatFromInt(dyn_res));
        const a = @round(focus.dot(side) / snap) * snap;
        const b = @round(focus.dot(lift) / snap) * snap;
        const center = side.scale(a).add(lift.scale(b)).add(look.scale(focus.dot(look)));
        const at = center.add(r.sun_dir.scale(100));
        const light_cam: rl.Camera3D = .{
            .position = .{ .x = at.x, .y = at.y, .z = at.z },
            .target = .{ .x = center.x, .y = center.y, .z = center.z },
            .up = .{ .x = lift.x, .y = lift.y, .z = lift.z },
            .fovy = dyn_span,
            .projection = rl.CAMERA_ORTHOGRAPHIC,
        };

        dyn_focus = center;
        dyn_axes = .{ side, lift };
        cullOff();
        r.phase = .shadow;
        r.skip = false;
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlSetClipPlanes(1, 200);
        rlgl.rlEnableFramebuffer(r.dyn_targets[r.dyn_target_index][0]);
        if (casters == null) {
            rlgl.rlViewport(0, 0, atlas_w, dyn_res);
            rlgl.rlClearScreenBuffers();
        }

        rlgl.rlViewport(0, 0, dyn_res, dyn_res);
        rl.BeginMode3D(light_cam);
        lightOrtho(dyn_span / 2, dyn_span / 2);

        if (shadow_frame) |frame| {
            const rise = focus.y - shared.terrain.height(eye.x, eye.z);

            dyn_focus = focus.sub(frame.scale(rise / frame.y));
            dyn_axes = lightAxes(frame);
            frameView(r.sun_dir, dyn_axes, dyn_focus, 100, snap);
        }

        const view = retype(rm.Matrix, rlgl.rlGetMatrixModelview());
        const proj = retype(rm.Matrix, rlgl.rlGetMatrixProjection());

        r.dyn_vp = retype(rl.Matrix, rm.MatrixMultiply(view, proj));
        r.dyn_on = true;
        r.car_on = false;
        cast_open = combatMap();
        castReset(if (cast_open) cast_none else cast_all);

        if (casters) |spots| clearAround(spots);
    }

    fn clearAround(spots: []const Vec3) void {
        castReset(cast_none);

        for (spots) |spot| {
            if (inDynamic(spot, caster_radius + 1)) casts(spot, caster_radius);
        }

        const size: f32 = @floatFromInt(dyn_res);
        const low = [2]c_int{ @intFromFloat(@floor(@max(cast_rect[0], 0) * size)), @intFromFloat(@floor(@max(cast_rect[1], 0) * size)) };
        const high = [2]c_int{ @intFromFloat(@ceil(@max(cast_rect[2], 0) * size)), @intFromFloat(@ceil(@max(cast_rect[3], 0) * size)) };

        if (assets.mobile) glInvalidateFramebuffer(0x8D40, 1, &[_]c_uint{0x8D00});
        rlgl.rlEnableScissorTest();
        rlgl.rlScissor(@min(low[0], dyn_res), @min(low[1], dyn_res), @max(high[0] - low[0], 0), @max(high[1] - low[1], 0));
        rlgl.rlClearScreenBuffers();
    }

    pub fn beginCar(r: *Renderer, focus: Vec3) void {
        const look = r.sun_dir.neg();
        const ref: Vec3 = if (@abs(r.sun_dir.y) > 0.97) .{ .z = 1 } else .{ .y = 1 };
        const side = look.cross(ref).normalize();
        const lift = side.cross(look);
        const at = focus.add(r.sun_dir.scale(30));
        const light_cam: rl.Camera3D = .{
            .position = .{ .x = at.x, .y = at.y, .z = at.z },
            .target = .{ .x = focus.x, .y = focus.y, .z = focus.z },
            .up = .{ .x = lift.x, .y = lift.y, .z = lift.z },
            .fovy = car_span,
            .projection = rl.CAMERA_ORTHOGRAPHIC,
        };

        car_focus = focus;
        car_axes = .{ side, lift };
        cast_open = false;
        cullOff();
        rl.EndMode3D();
        r.phase = .shadow;
        r.skip = false;
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlSetClipPlanes(1, 60);
        rlgl.rlViewport(dyn_res, 0, car_res, car_res);
        rl.BeginMode3D(light_cam);
        lightOrtho(car_span / 2, car_span / 2);

        if (shadow_frame) |frame| {
            car_axes = lightAxes(frame);
            frameView(r.sun_dir, car_axes, focus, 30, 0.0001);
        }

        const view = retype(rm.Matrix, rlgl.rlGetMatrixModelview());
        const proj = retype(rm.Matrix, rlgl.rlGetMatrixProjection());

        r.car_vp = retype(rl.Matrix, rm.MatrixMultiply(view, proj));
        r.car_on = true;
    }

    pub fn sizeStatic(r: *Renderer) void {
        const side = staticSide();

        if (r.static_size == side) return;
        if (r.static_fbo != 0) freeTarget(.{ r.static_fbo, r.static_depth });

        r.static_fbo = 0;
        r.static_depth = 0;
        r.static_size = side;
    }

    fn staticTarget(r: *Renderer) void {
        if (r.static_fbo != 0) return;

        const t = depthTarget(staticSide());

        r.static_fbo = t[0];
        r.static_depth = t[1];
    }

    pub fn swapStatic(r: *Renderer, next: [2]c_uint) [2]c_uint {
        r.staticTarget();

        const old = [2]c_uint{ r.static_fbo, r.static_depth };

        r.static_fbo = next[0];
        r.static_depth = next[1];

        return old;
    }

    pub fn depthTarget(res: c_int) [2]c_uint {
        return depthAtlas(res, res);
    }

    fn depthAtlas(w: c_int, h: c_int) [2]c_uint {
        var tex: c_uint = 0;

        glGenTextures(1, &tex);
        glBindTexture(gl_texture_2d, tex);
        glTexImage2D(gl_texture_2d, 0, @intCast(gl_depth_component16), w, h, 0, gl_depth_component, gl_unsigned_short, null);
        glTexParameteri(gl_texture_2d, gl_texture_min_filter, @intCast(gl_linear));
        glTexParameteri(gl_texture_2d, gl_texture_mag_filter, @intCast(gl_linear));
        glTexParameteri(gl_texture_2d, gl_texture_wrap_s, @intCast(gl_clamp_to_edge));
        glTexParameteri(gl_texture_2d, gl_texture_wrap_t, @intCast(gl_clamp_to_edge));
        glTexParameteri(gl_texture_2d, gl_texture_compare_mode, @intCast(gl_compare_ref_to_texture));
        glTexParameteri(gl_texture_2d, gl_texture_compare_func, @intCast(gl_lequal));
        glBindTexture(gl_texture_2d, 0);

        const fbo = rlgl.rlLoadFramebuffer();

        rlgl.rlEnableFramebuffer(fbo);
        rlgl.rlFramebufferAttach(fbo, tex, rlgl.RL_ATTACHMENT_DEPTH, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
        _ = rlgl.rlFramebufferComplete(fbo);
        rlgl.rlDisableFramebuffer();

        return .{ fbo, tex };
    }

    pub fn secure(r: *Renderer, samples: c_int) void {
        r.fx.secure(samples);

        if (!atlas_late or r.dyn_targets[0][0] == 0 or !vram.wanted()) return;

        const next = depthAtlas(atlas_w, dyn_res);

        freeTarget(r.dyn_targets[0]);
        r.dyn_targets[0] = next;
        atlas_late = false;
    }

    pub fn freeTarget(t: [2]c_uint) void {
        rlgl.rlUnloadFramebuffer(t[0]);
        rlgl.rlUnloadTexture(t[1]);
    }

    pub fn beginFine(r: *Renderer, focus: Vec3, span: f32) void {
        if ((span > 400 and (assets.mobile or shared.terrain.current != .desert_race)) or r.static_size > static_res) return r.beginStatic(focus, span);

        r.fine = depthTarget(static_res * 2);
        glBindTexture(gl_texture_2d, r.fine[1]);
        glTexParameteri(gl_texture_2d, gl_texture_compare_mode, 0);
        glTexParameteri(gl_texture_2d, gl_texture_min_filter, @intCast(gl_nearest));
        glTexParameteri(gl_texture_2d, gl_texture_mag_filter, @intCast(gl_nearest));
        glBindTexture(gl_texture_2d, 0);

        rlgl.rlEnableFramebuffer(r.fine[0]);
        const usable = rlgl.rlFramebufferComplete(r.fine[0]);
        rlgl.rlDisableFramebuffer();

        if (!usable) {
            freeTarget(r.fine);
            r.fine = .{ 0, 0 };
        }

        r.beginStatic(focus, span);
    }

    pub fn endFine(r: *Renderer) void {
        r.endShadow();

        if (r.fine[0] == 0) return;

        const sift = shader(screen_vs, sift_fs);
        const rule = [3]f32{ 0.65 / r.static_range, 8, 0.05 / r.static_range };

        rl.SetShaderValue(sift, rl.GetShaderLocation(sift, "rule"), &rule, rl.SHADER_UNIFORM_VEC3);
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableFramebuffer(r.static_fbo);
        rlgl.rlViewport(0, 0, r.static_size, r.static_size);
        rlgl.rlEnableDepthTest();
        rlgl.rlEnableDepthMask();
        rlgl.rlClearScreenBuffers();
        rlgl.rlDisableBackfaceCulling();
        rlgl.rlEnableShader(sift.id);
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlEnableTexture(r.fine[1]);
        rlgl.rlLoadDrawQuad();
        rlgl.rlDisableTexture();
        rlgl.rlDisableShader();
        rlgl.rlEnableBackfaceCulling();
        rlgl.rlDisableDepthTest();
        rlgl.rlDisableFramebuffer();
        rlgl.rlViewport(0, 0, rl.GetRenderWidth(), rl.GetRenderHeight());
        rl.UnloadShader(sift);
        freeTarget(r.fine);
        r.fine = .{ 0, 0 };
    }

    pub fn beginStatic(r: *Renderer, focus: Vec3, span: f32) void {
        const look = r.sun_dir.neg();
        const up: Vec3 = if (@abs(r.sun_dir.y) > 0.97) .{ .z = 1 } else .{ .y = 1 };
        const side0 = look.cross(up).normalize();
        const lift0 = side0.cross(look);
        const half = span / 2;
        var low: f32 = std.math.floatMax(f32);
        var high: f32 = -std.math.floatMax(f32);
        var i: usize = 0;

        while (i <= 16) : (i += 1) {
            var j: usize = 0;

            while (j <= 16) : (j += 1) {
                const x = focus.x - half + span * @as(f32, @floatFromInt(i)) / 16;
                const z = focus.z - half + span * @as(f32, @floatFromInt(j)) / 16;
                const h = shared.terrain.height(x, z);

                low = @min(low, h);
                high = @max(high, h);
            }
        }

        low -= 2;
        high += 24;

        if (lava.active()) high = @max(high, bigground.peak() + 24);

        var corners: [8]Vec3 = undefined;

        for (&corners, 0..) |*p, k| {
            p.* = .{
                .x = focus.x + if (k & 1 == 0) -half else half,
                .y = if (k & 2 == 0) low else high,
                .z = focus.z + if (k & 4 == 0) -half else half,
            };
        }

        var best: f32 = std.math.floatMax(f32);
        var side = side0;
        var lift = lift0;
        var min_s: f32 = 0;
        var max_s: f32 = 0;
        var min_l: f32 = 0;
        var max_l: f32 = 0;

        for (0..90) |step| {
            const a = @as(f32, @floatFromInt(step)) * std.math.pi / 180;
            const s_axis = side0.scale(@cos(a)).add(lift0.scale(@sin(a)));
            const l_axis = s_axis.cross(look);
            var lo_s: f32 = std.math.floatMax(f32);
            var hi_s: f32 = -std.math.floatMax(f32);
            var lo_l: f32 = std.math.floatMax(f32);
            var hi_l: f32 = -std.math.floatMax(f32);

            for (corners) |p| {
                lo_s = @min(lo_s, p.dot(s_axis));
                hi_s = @max(hi_s, p.dot(s_axis));
                lo_l = @min(lo_l, p.dot(l_axis));
                hi_l = @max(hi_l, p.dot(l_axis));
            }

            const score = @max(hi_s - lo_s, hi_l - lo_l);

            if (score < best) {
                best = score;
                side = s_axis;
                lift = l_axis;
                min_s = lo_s;
                max_s = hi_s;
                min_l = lo_l;
                max_l = hi_l;
            }
        }

        var depth: f32 = 0;

        for (corners) |p| depth += p.dot(look) / 8;

        const hw = (max_s - min_s) / 2;
        const hh = (max_l - min_l) / 2;
        const center = side.scale((min_s + max_s) / 2).add(lift.scale((min_l + max_l) / 2)).add(look.scale(depth));

        var lo_d: f32 = std.math.floatMax(f32);
        var hi_d: f32 = -std.math.floatMax(f32);

        for (corners) |p| {
            lo_d = @min(lo_d, p.dot(look));
            hi_d = @max(hi_d, p.dot(look));
        }

        const reach = @max(200, (hi_d - lo_d) / 2 + 8);
        const eye = center.add(r.sun_dir.scale(reach));
        const light_cam: rl.Camera3D = .{
            .position = .{ .x = eye.x, .y = eye.y, .z = eye.z },
            .target = .{ .x = center.x, .y = center.y, .z = center.z },
            .up = .{ .x = lift.x, .y = lift.y, .z = lift.z },
            .fovy = span,
            .projection = rl.CAMERA_ORTHOGRAPHIC,
        };

        r.static_metres = @max(hw, hh) * 2 / @as(f32, @floatFromInt(r.static_size));
        r.static_range = reach * 2 - 1;
        r.static_view = .{ .cam = light_cam, .half = .{ hw, hh }, .reach = reach };
        r.staticTarget();
        r.enterStatic(true);
        r.static_texel = 1.0 / @as(f32, @floatFromInt(r.static_size));
        r.static_shadow = true;
    }

    pub fn resumeStatic(r: *Renderer) void {
        r.enterStatic(false);
    }

    fn enterStatic(r: *Renderer, fresh: bool) void {
        const reach = r.static_view.reach;

        cullOff();
        r.phase = .shadow;
        r.skip = false;
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlSetClipPlanes(1, reach * 2);
        const detail: c_int = if (r.fine[0] != 0) 2 else 1;
        rlgl.rlEnableFramebuffer(if (r.fine[0] != 0) r.fine[0] else r.static_fbo);
        rlgl.rlViewport(0, 0, r.static_size * detail, r.static_size * detail);
        if (fresh) rlgl.rlClearScreenBuffers();

        rl.BeginMode3D(r.static_view.cam);
        lightOrtho(r.static_view.half[0], r.static_view.half[1]);

        const view = retype(rm.Matrix, rlgl.rlGetMatrixModelview());
        const proj = retype(rm.Matrix, rlgl.rlGetMatrixProjection());

        r.light_vp = retype(rl.Matrix, rm.MatrixMultiply(view, proj));
    }

    pub fn holdStatic(r: *const Renderer) StaticSet {
        return .{ .target = .{ r.static_fbo, r.static_depth }, .vp = r.light_vp, .texel = r.static_texel, .metres = r.static_metres, .range = r.static_range, .view = r.static_view };
    }

    pub fn useStatic(r: *Renderer, set: StaticSet) void {
        r.static_fbo = set.target[0];
        r.static_depth = set.target[1];
        r.light_vp = set.vp;
        r.static_texel = set.texel;
        r.static_metres = set.metres;
        r.static_range = set.range;
        r.static_view = set.view;
    }

    pub fn endShadow(r: *Renderer) void {
        cast_open = false;
        rl.EndMode3D();
        rlgl.rlDisableScissorTest();
        rlgl.rlDisableFramebuffer();
        rlgl.rlViewport(0, 0, rl.GetRenderWidth(), rl.GetRenderHeight());
        r.phase = .main;
        r.skip = false;
    }

    pub fn carMotion(r: *Renderer, raw: *const shared.vehicle.Vehicle, own: bool, alpha: f32) void {
        const p = &r.fx;
        if (assets.mobile or !r.in_post or @abs(p.motion_axis[2]) <= 0.01 or (!own and p.flow_next >= p.car_flow.len)) return;

        const car = raw.eased(alpha);
        const spec = car.spec();
        const centre = car.pos.add(.{ .y = 0.12 + spec.height * 0.5 });
        const mv = rlgl.rlGetMatrixModelview();
        const x = mv.m0 * centre.x + mv.m4 * centre.y + mv.m8 * centre.z + mv.m12;
        const y = mv.m1 * centre.x + mv.m5 * centre.y + mv.m9 * centre.z + mv.m13;
        const z = -(mv.m2 * centre.x + mv.m6 * centre.y + mv.m10 * centre.z + mv.m14);
        if (z < -3 or z > 55 or @abs(x) + 3.2 < 0.36 * z * p.road_proj[0]) return;

        const i = if (own) 0 else p.flow_next;
        const axis = car.nose();
        const step = car.forward().scale(car.speed / 60).add(car.right().scale(car.side / 60));
        const velocity: [3]f32 = if (own) p.motion_axis else .{
            0.5 * (mv.m0 * step.x + mv.m8 * step.z) / p.road_proj[0],
            0.5 * (mv.m1 * step.x + mv.m9 * step.z) / p.road_proj[1],
            -(mv.m2 * step.x + mv.m10 * step.z),
        };
        p.car_flow[i] = .{ x, y, z, spec.width * 0.5 + 0.08 };
        p.car_flow[i + 1] = .{ mv.m0 * axis.x + mv.m8 * axis.z, mv.m1 * axis.x + mv.m9 * axis.z, -(mv.m2 * axis.x + mv.m10 * axis.z), spec.length * 0.5 + 0.1 };
        p.car_flow[i + 2] = .{ velocity[0], velocity[1], velocity[2], spec.height * 0.5 + 0.03 };
        if (!own) p.flow_next += 3;
    }

    pub fn begin(r: *Renderer, cam: rl.Camera3D, time: f32) void {
        inst_frame = (inst_frame + 1) % inst_vbos.len;
        inst_ring = 0;

        const view = [3]f32{ cam.position.x, cam.position.y, cam.position.z };
        const sun = [3]f32{ r.sun_dir.x, r.sun_dir.y, r.sun_dir.z };
        const texel: f32 = r.static_texel;
        const sky_at = retype(rl.Matrix, rm.MatrixTranslate(cam.position.x, cam.position.y, cam.position.z));

        occlude.ready = false;
        r.sea_time = time;
        r.terrain_wet = @splat(null);
        r.cam_fovy = cam.fovy;
        car_dirty = @splat(true);
        r.car_look_bound = @splat(null);
        r.cut_inst_bound = null;
        for (&r.prop_kinds) |*kind| kind.bound = null;
        for (&r.flora_fits) |*pair| {
            for (pair) |*kind| kind.bound = null;
        }
        r.inst_sent = @splat(null);
        r.eq_inst_bound = null;
        r.leaf_bound = @splat(null);
        r.prop_bound = @splat(null);
        car_eye = view;

        glproc.depthRange(0, 1);

        if (assets.mobile and r.phase == .main) programcache.frame();

        if (r.phase == .main and (r.terrain_wanted or r.ground_bake == .baking)) {
            r.wantTerrain(r.terrainIndex(false, false));
            if (shared.terrain.sea() != null) r.wantTerrain(r.terrainIndex(true, true));
            r.terrain_wanted = false;
        }

        if (r.phase == .shadow) cullOff() else setFrustum(cam, r.render_scale);
        r.vm_pass = false;
        depth_motion = false;
        r.in_post = r.post and r.fx.ensure(r.render_scale);

        if (r.in_post) r.fx.bindScene();

        battlesea.dive(.{ .x = view[0], .y = view[1], .z = view[2] }, r.fog_color);
        if (!r.keep_color) rl.ClearBackground(battlesea.clear());

        const planes: [2]f32 = @import("jetmode.zig").planes() orelse if (bigground.active()) bigground.clip(.{ .x = view[0], .y = view[1], .z = view[2] }) else .{ near_plane, far_plane };
        rlgl.rlSetClipPlanes(planes[0], planes[1]);
        rl.BeginMode3D(cam);
        if (!assets.mobile and r.in_post) {
            r.fx.planes = planes;
            r.fx.skyline = shared.terrain.current == .neon_race and !strain.plain;
            r.fx.reflect_road = r.fx.skyline and r.environment.rain > 0;
            const proj = rlgl.rlGetMatrixProjection();
            r.fx.focal_pixels = 0.5 * proj.m5 * @as(f32, @floatFromInt(r.fx.h));
            r.fx.motion_axis = .{ 0, 0, 0 };
            r.fx.car_flow = @splat(@splat(0));
            r.fx.flow_next = 3;
            const race_view = switch (shared.terrain.current) {
                .neon_race, .forest_race, .desert_race => speed_blur > 0,
                else => false,
            };
            if (r.fx.reflect_road or race_view) {
                const mv = rlgl.rlGetMatrixModelview();
                if (race_view) {
                    // Camera-space displacement during a short exposure.
                    const x = road_run[0];
                    const z = road_run[1];
                    r.fx.motion_axis = .{ 0.5 * proj.m0 * (mv.m0 * x + mv.m8 * z), 0.5 * proj.m5 * (mv.m1 * x + mv.m9 * z), -(mv.m2 * x + mv.m10 * z) };
                }
                r.fx.road_up = .{ mv.m4, mv.m5, -mv.m6 };
                r.fx.road_proj = .{ 1 / proj.m0, 1 / proj.m5 };
            }
        }
        // The clear basin uses the colour of the distant mesas below the
        // panorama. Its fog and aerial terms remain zero.
        const photo_haze = if (photo.sky) |s| s.haze else null;
        r.haze_color = if (r.environment.id != .midday) r.fog_color else if (photo_haze) |haze| haze else if (shared.terrain.current == .desert_race) .{ 0.596, 0.594, 0.593 } else hazeColor(r, cam);

        rlgl.rlActiveTextureSlot(env_slot);
        rlgl.rlEnableTexture(if (photo.tex.id != 0) photo.tex.id else r.env.id);

        if (!assets.mobile and r.environment.rain > 0) {
            rlgl.rlActiveTextureSlot(storm_slot);
            rlgl.rlEnableTexture(r.night_field.id);
        }

        // Texture creation unbinds GL_TEXTURE_2D on the active unit.
        // Keep the panorama bound for the very first cubemap bake.
        rlgl.rlActiveTextureSlot(cloud_slot);
        if (display_lut != 0) glBindTexture(gl_texture_3d, display_lut);
        if (cloud_tex == 0) cloud_tex = makeClouds();

        rlgl.rlEnableTexture(if (r.environment.id == .midday and photo.tex.id != 0 and r.day_clouds == 0) photo.tex.id else cloud_tex);

        if (matlib_tex == 0) matlib_tex = materials.load();

        rlgl.rlActiveTextureSlot(matlib_slot);
        glBindTexture(0x8C1A, matlib_tex);
        if (shared.terrain.current == .desert_race and r.ground_xf[2] > 0) uploadFrontierHeights();
        if (!assets.mobile) {
            groundpages.bind();
            surfaces.bind();
            rlgl.rlActiveTextureSlot(streak_slot);
            glBindTexture(0x0DE1, materials.streak(if (shared.terrain.current == .desert_race) .chipseal else .asphalt));
        }
        if (r.frontier_bank.id != 0) {
            rlgl.rlActiveTextureSlot(part_slot);
            rlgl.rlEnableTexture(r.frontier_bank.id);
        }
        rlgl.rlActiveTextureSlot(shadow_slot);
        rlgl.rlEnableTexture(r.static_depth);
        rlgl.rlActiveTextureSlot(dyn_slot);
        rlgl.rlEnableTexture(r.dyn_targets[r.dyn_target_index][1]);
        // The first bind creates fallback textures on the active unit.
        // Finish that work before binding the lamp grid for the terrain bake.
        rlgl.rlActiveTextureSlot(0);
        lightbake.bind();
        rlgl.rlActiveTextureSlot(probe_slot);
        r.view_probe = if (r.lamps.texture != 0) r.lamps.texture else lightbake.probeFor(.{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z });
        rlgl.rlEnableTexture(r.view_probe);
        rlgl.rlActiveTextureSlot(0);

        if (r.mats[3].id != 0) {
            rlgl.rlActiveTextureSlot(layer_slot);
            rlgl.rlEnableTexture(r.mats[3].id);
        }

        if (r.ground_detail.id != 0 and r.ground_map.id != 0) {
            rlgl.rlActiveTextureSlot(ground_detail_slot);
            rlgl.rlEnableTexture(r.ground_detail.id);
            rlgl.rlActiveTextureSlot(ground_map_slot);
            rlgl.rlEnableTexture(r.ground_map.id);
        }

        rlgl.rlActiveTextureSlot(terrain_slot);
        glBindTexture(0x8C1A, terrainlib.texture);
        rlgl.rlActiveTextureSlot(0);

        r.setSky(sun, time);
        r.sky_sun = sun;
        r.sky_clock = time * sky_rate;

        const lighting = r.lightingParams();
        const sky_table = if (assets.mobile) combatMap() and r.scenery.gun_programs[2] != null else strain.modest and shared.terrain.current == .neon_race;

        if (sky_table and r.phase == .main) {
            if (skycache.spec_shader == null) skycache.spec_shader = shader(skycache.bake_vs, skycache.spec_fs);
            const p = r.environment;
            skycache.bindReflection(sky_volume_slot, .{
                .photo = if (photo.tex.id != 0) photo.tex.id else r.env.id,
                .params = .{ lighting.yaw, lighting.pbr[1], lighting.pbr[3], env_desat },
                .air = .{ p.top[0], p.top[1], p.top[2], if (p.id == .midday) 0 else 1 },
                .horizon = if (p.id == .midday) .{ 0, 0, 0 } else r.fog_color,
                .tint = p.fill,
            });
        }

        r.bindTerrainUniforms();
        r.setLit(r.lit, r.locs, view, sun, texel, &lighting);
        r.setLit(r.lit_open, r.open_locs, view, sun, texel, &lighting);
        r.setLit(r.lit_solid, r.solid_locs, view, sun, texel, &lighting);
        if (r.road_surface) |road| {
            if (road.baking or road.lightmap.id != 0 or r.surfaceFilterMatches(road.soft)) r.setLit(road.shader, road.locs, view, sun, texel, &lighting);
            if (r.road_open) |plain| {
                if (road.lightmap.id != 0) r.setLit(plain.shader, plain.locs, view, sun, texel, &lighting);
            }
        }
        if (r.static_chunk) |program| {
            r.static_chunk_ready = r.chunkLightingReady(program.soft);
            if (r.static_chunk_ready) r.setLit(program.shader, program.locs, view, sun, texel, &lighting);
        }
        if (r.tier_fade) |program| r.setLit(program.shader, program.locs, view, sun, texel, &lighting);
        if (r.roadside) |program| {
            if (r.surfaceFilterMatches(program.soft)) r.setLit(program.shader, program.locs, view, sun, texel, &lighting);
        }
        const dry = r.terrainIndex(false, false);
        const wet = if (shared.terrain.sea() != null) r.terrainIndex(true, true) else dry;
        const outside = if (dry == frontier_terrain) r.frontierProgram(true) else dry;
        const baked_frontier = if (dry == frontier_terrain and r.ground_bake == .baked) frontier_baked_terrain else dry;
        const baked_detail = if (baked_frontier == frontier_baked_terrain) r.frontierDetailProgram() orelse dry else dry;
        const terrain_detail: f32 = if (shared.terrain.current == .forest_race) 1.25 else 1;
        const open_dry = openTerrain(dry);
        const open_wet = openTerrain(wet);

        for (r.lit_terrain, r.terrain_locs, 0..) |sh, l, k| {
            if (!(k == open_sea and (bigground.active() or deepwater.on())) and !(k == molten and lava.active()) and k != dry and k != wet and k != open_dry and k != open_wet and k != outside and k != baked_frontier and k != baked_detail and !(k == page_terrain and groundpages.painting)) continue;

            r.setLit(sh, l, view, sun, texel, &lighting);
            if (!assets.mobile and k != page_terrain) groundpages.send(sh);
            litUniform(l.detail, &terrain_detail, rl.SHADER_UNIFORM_FLOAT);
        }
        r.setLit(r.lit_inst, r.inst_locs, view, sun, texel, &lighting);
        const no_sediment: c_int = 0;
        litUniform(r.inst_locs.sediment_contact, &no_sediment, rl.SHADER_UNIFORM_INT);
        r.inst_sediment = false;
        r.setLit(r.lit_inst_cut, r.cut_locs, view, sun, texel, &lighting);
        r.setLit(r.lit_inst_eq, r.eq_locs, view, sun, texel, &lighting);
        r.inst_lighting = .{ .view = view, .sun = sun, .texel = texel, .params = lighting };
        r.here = null;
        r.standAt(.{ .x = view[0], .y = view[1], .z = view[2] });
        r.relightActors(1);
        r.setSurface(.{});

        r.sky_at = sky_at;

        if (r.phase != .shadow) r.blend(false);
    }

    fn setSky(r: *Renderer, sun: [3]f32, time: f32) void {
        const day_sky = if (r.environment.id == .midday) photo.sky else null;
        const soft = if (day_sky) |s| s.haze != null else false;
        const sky_mode: f32 = if (r.environment.id != .midday) -1 else if (photo.tex.id == 0) 0 else if (r.clear_horizon and !soft and shared.terrain.current != .alpine) 1 else 2;
        const island_noon = r.environment.id == .midday and shared.terrain.current == .islands;
        const bright_isle = r.environment.id == .midday and shared.terrain.current == .battle_island;
        const clear_alps = !assets.mobile and r.environment.id == .midday and shared.terrain.current == .alpine;
        const sky_tint: [3]f32 = if (clear_alps) .{ 0.72, 0.85, 0.95 } else if (bright_isle) .{ 0.98, 1.06, 0.99 } else if (day_sky) |s| s.tint orelse r.grade_tint else if (island_noon) islands_sky_tint else if (shared.terrain.current == .battle_volcano and r.environment.id == .midday) .{ 0.80, 0.93, 1.02 } else r.grade_tint;
        const sky_sat: f32 = if (bright_isle) 1.02 else r.grade_sat;
        const photo_yaw = photo.yaw(r.sun_dir);
        const prism_on: f32 = if (shared.terrain.current == .prism) 1 else 0;

        // Bake stationary clouds and celestial detail once. The curtain moves
        // independently behind the cached stars and lunar disk.
        if (assets.mobile and sky_mode < 0 and (force_cached_photo orelse true)) {
            if (cachedPhotoPrograms()) |programs| {
                const params = skycache.Params{
                    .photo = r.night_field.id,
                    .tint = sky_tint,
                    .saturation = r.grade_sat,
                    .clouds = r.environment.clouds,
                    .bake_yaw = 0,
                    .sky = .{ .zenith = r.zenith, .horizon = r.fog_color, .sun = sun, .rain = r.environment.rain, .sunset = r.environment.sunset, .night = r.environment.night, .curtain = r.environment.curtain, .dust = r.environment.dust, .field = r.dayField() },
                };
                if (programs.select(params, 0, r.haze_color, sky_mode)) {
                    r.sky_material.shader = programs.draw;
                    return;
                }
            }
        }
        if (r.photo_sky) |sky| {
            if (sky_mode > 0.5 and prism_on == 0 and r.sky_blend <= 0 and r.exposure >= 0.01 and !r.in_post) {
                const map = shared.terrain.current;
                if (assets.mobile and (force_cached_photo orelse (r.day_clouds > 0 or combatMap() or map == .desert_race))) {
                    if (cachedPhotoPrograms()) |programs| {
                        // Cloud coordinates are world-space. Bake the panorama rotation
                        // with them and keep only the view-dependent haze in the draw.
                        const params = skycache.Params{
                            .photo = photo.tex.id,
                            .tint = sky_tint,
                            .saturation = sky_sat,
                            .clouds = r.day_clouds,
                            .bake_yaw = if (r.day_clouds > 0) photo_yaw else 0,
                        };
                        if (programs.select(params, photo_yaw, r.haze_color, sky_mode)) {
                            r.sky_material.shader = programs.draw;
                            return;
                        }
                    }
                }
                if (r.day_clouds == 0) {
                    r.sky_material.shader = sky.shader;
                    rlgl.rlEnableShader(sky.shader.id);
                    litUniform(sky.yaw, &photo_yaw, rl.SHADER_UNIFORM_FLOAT);
                    litUniform(sky.mode, &sky_mode, rl.SHADER_UNIFORM_FLOAT);
                    litUniform(sky.haze, &r.haze_color, rl.SHADER_UNIFORM_VEC3);
                    litUniform(sky.tint, &sky_tint, rl.SHADER_UNIFORM_VEC3);
                    litUniform(sky.saturation, &sky_sat, rl.SHADER_UNIFORM_FLOAT);
                    return;
                }
            }
        }

        r.sky_material.shader = r.sky;
        rlgl.rlEnableShader(r.sky.id);
        rlgl.rlSetUniform(r.sky_locs.env_map, &env_slot, rl.SHADER_UNIFORM_INT, 1);
        rlgl.rlSetUniform(r.sky_locs.clouds, &cloud_slot, rl.SHADER_UNIFORM_INT, 1);
        rl.SetShaderValue(r.sky, r.sky_locs.env_scale, &r.env_scale, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.sky, r.sky_locs.exposure, &r.exposure, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.sky, r.sky_locs.grade_tint, &sky_tint, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(r.sky, r.sky_locs.grade_sat, &sky_sat, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.sky, r.sky_locs.sun_dir, &sun, rl.SHADER_UNIFORM_VEC3);
        const p = r.environment;
        const weather = [4]f32{ if (sky_mode < 0) p.clouds else r.day_clouds, p.night, p.curtain, p.rain };
        litUniform(r.sky_locs.weather, &weather, rl.SHADER_UNIFORM_VEC4);
        if (sky_mode < 0) {
            litUniform(r.sky_locs.celestial, &[3]f32{ p.dust, p.sunset, r.dayField() }, rl.SHADER_UNIFORM_VEC3);
        }
        const sky_time = time * sky_rate;

        rl.SetShaderValue(r.sky, r.sky_locs.time, &sky_time, rl.SHADER_UNIFORM_FLOAT);

        const post_on: f32 = 0;

        rl.SetShaderValue(r.sky, r.sky_locs.post, &post_on, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.sky, r.sky_locs.fog_color, &r.fog_color, rl.SHADER_UNIFORM_VEC3);
        const sky_blend = if (sky_mode > 0) r.sky_blend else 0;
        const zenith = if (sky_blend > 0) mapExposure(r.exposure, r.zenith) else r.zenith;
        const haze = if (sky_blend > 0) mapExposure(r.exposure, r.haze_color) else r.haze_color;
        const atmosphere = [4]f32{ r.haze, r.sun_disk, r.cloud_horizon, sky_blend };

        rl.SetShaderValue(r.sky, r.sky_locs.zenith, &zenith, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(r.sky, r.sky_locs.haze, &atmosphere, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValue(r.sky, r.sky_locs.haze_color, &haze, rl.SHADER_UNIFORM_VEC3);

        rl.SetShaderValue(r.sky, r.sky_locs.photo, &sky_mode, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.sky, r.sky_locs.photo_yaw, &photo_yaw, rl.SHADER_UNIFORM_FLOAT);
        // Night uses the sky mesh's albedo unit. Keep the reflection map bound.
        const field_slot: c_int = if (r.night_field.id != 0) 0 else env_slot;
        rlgl.rlSetUniform(r.sky_locs.photo_sky, &field_slot, rl.SHADER_UNIFORM_INT, 1);

        rl.SetShaderValue(r.sky, r.sky_locs.prism, &prism_on, rl.SHADER_UNIFORM_FLOAT);
    }

    pub fn viewProjection(r: *Renderer) rl.Matrix {
        _ = r;

        const view = retype(rm.Matrix, rlgl.rlGetMatrixModelview());
        const proj = retype(rm.Matrix, rlgl.rlGetMatrixProjection());

        return retype(rl.Matrix, rm.MatrixMultiply(view, proj));
    }

    pub fn blend(r: *Renderer, on: bool) void {
        _ = r;
        rlgl.rlDrawRenderBatchActive();

        if (on) rlgl.rlEnableColorBlend() else rlgl.rlDisableColorBlend();
    }

    pub fn dynBias(r: *const Renderer) [4]f32 {
        const t = dyn_span / @as(f32, @floatFromInt(dyn_res));

        const taps: f32 = if (assets.mobile) 1 else 2;

        const enabled = r.dyn_on and fx_off & 256 == 0;
        if (!assets.mobile) return .{ t * 1.05, t * 2.15, t * 0.45 / 199, if (enabled) taps else 0 };
        return .{ t * 1.5, t * 3, t * 0.5 / 199, if (enabled) taps else 0 };
    }

    pub fn carBias(r: *const Renderer) [4]f32 {
        const t = car_span / @as(f32, @floatFromInt(car_res));

        return .{ t * 1.5, t * 3, t * 1.0 / 59, if (r.car_on) 1 / @as(f32, @floatFromInt(atlas_w)) else 0 };
    }

    pub fn usePhoto(path: [:0]const u8, sun_u: f32) void {
        photo.release();
        photo.tex = rl.LoadTexture(path.ptr);

        if (photo.tex.id == 0) return;

        rl.GenTextureMipmaps(&photo.tex);
        rl.SetTextureFilter(photo.tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(photo.tex, rl.TEXTURE_WRAP_REPEAT);
        photo.sun_u = sun_u;
        photo.name_len = 1;
        photo.name[0] = '*';
    }

    pub fn envYaw(r: *const Renderer) f32 {
        return photo.yaw(r.sun_dir);
    }

    pub fn skyName() []const u8 {
        return photo.name[0..photo.name_len];
    }

    pub fn pbrLook(r: *const Renderer, sun_scale: f32) [4]f32 {
        const env_w: f32 = @floatFromInt(@max(if (photo.tex.id != 0) photo.tex.width else r.env.width, 4));

        const lod = std.math.log2(env_w * 0.25);

        if (!world_look) return .{ pbr_sun * pbr_exposure, lod, tone_desat - 0.15, pbr_env * pbr_exposure * pbr_amb };

        var sun_lum: f32 = 0;
        var sky_lum: f32 = 0;

        for ([3]f32{ 0.2126, 0.7152, 0.0722 }, 0..) |w, c| {
            sun_lum += std.math.pow(f32, @max(r.sun_light[c] * sun_scale, 0), 2.2) * w;
            sky_lum += std.math.pow(f32, r.sky_fill[c], 2.2) * w;
        }

        const day = middayLight(r);
        const key = sun_lum * sun_gain * @max(r.sun_dir.y, 0) + sky_lum * pbr_amb * day.sky * r.environment.ambient;
        const adapt = std.math.clamp(std.math.pow(f32, key_ref / @max(key, 0.01), 0.6), 0.6, 3);
        const shot = shotFor(shared.terrain.current, r.environment.id);
        // Keep the exposure adaptation from turning moonlight back into day.
        const exp = pbr_exposure * (if (r.environment.id == .midday) adapt else @min(adapt, 1.14)) * mapGain(shared.terrain.current) * weatherGain(shared.terrain.current, r.environment.id) * shot.gain;

        const contrast = weatherContrast(shared.terrain.current, r.environment.id);

        return .{ sun_gain * pbr_sun * day.sun * exp * contrast[0] * shot.sun, lod, tone_desat - 0.15, pbr_env * exp * pbr_amb * day.sky * r.environment.ambient * contrast[1] };
    }

    fn cachedFallback(r: *const Renderer) *const [9][3]f32 {
        const key = [6]f32{ r.fog_color[0], r.fog_color[1], r.fog_color[2], r.zenith[0], r.zenith[1], r.zenith[2] };

        if (fallback_key == null or !std.meta.eql(fallback_key.?, key)) {
            fallback_sh = skyFallback(r);
            fallback_key = key;
        }

        return &fallback_sh;
    }

    fn skyFallback(r: *const Renderer) [9][3]f32 {
        var out: [9][3]f32 = @splat(@splat(0));
        const rows = 16;
        const cols = 32;
        const d_theta = std.math.pi / 2.0 / @as(f32, rows);
        const d_phi = 2 * std.math.pi / @as(f32, cols);

        for (0..rows) |i| {
            const theta = (@as(f32, @floatFromInt(i)) + 0.5) * d_theta;
            const y = @cos(theta);
            const k = std.math.pow(f32, y, 0.42);

            for (0..cols) |j| {
                const phi = (@as(f32, @floatFromInt(j)) + 0.5) * d_phi;
                const basis = shBasis(@sin(theta) * @cos(phi), y, @sin(theta) * @sin(phi));
                const solid = @sin(theta) * d_theta * d_phi;

                for (0..3) |c| {
                    const l = std.math.pow(f32, r.fog_color[c] + (r.zenith[c] - r.fog_color[c]) * k, 2.2);

                    for (&out, basis) |*o, bv| o[c] += l * bv * solid;
                }
            }
        }

        return out;
    }

    fn irrDown(irr: [9][3]f32) [3]f32 {
        var out: [3]f32 = undefined;

        for (&out, 0..) |*o, i| o.* = @max(irr[0][i] - irr[2][i] + 2 * irr[7][i], 0);

        return out;
    }

    pub fn irradiance(r: *const Renderer, pbr: [4]f32, sun_scale: f32) [9][3]f32 {
        const fitted = if (r.dayField() > 0) daysh.find(@tagName(r.environment.id)) else null;
        const src: *const [9][3]f32 = if (fitted) |m| &m.sh else if (skysh.find(skyName())) |m| &m.sh else cachedFallback(r);
        const yaw = if (fitted != null) std.math.atan2(r.sun_dir.z, r.sun_dir.x) - 0.1875 else photo.yaw(r.sun_dir);
        const c1 = @cos(yaw);
        const s1 = @sin(yaw);
        const c2 = @cos(2 * yaw);
        const s2 = @sin(2 * yaw);
        const gain = pbr[3];
        const grey: f32 = if (r.environment.clouds > 0.8) 0.85 else if (shared.terrain.current == .forest_race) switch (r.environment.id) {
            .dawn => 0.75,
            .golden_hour => 0.65,
            .moonlight => 0.5,
            else => @max(sky_desat, 0),
        } else @max(sky_desat, middayLight(r).grey);
        const luma_w = [3]f32{ 0.2126, 0.7152, 0.0722 };
        var sky: [9][3]f32 = undefined;

        for (0..3) |c| {
            const v = src.*;

            sky[0][c] = v[0][c];
            sky[1][c] = v[1][c] * c1 - v[3][c] * s1;
            sky[3][c] = v[1][c] * s1 + v[3][c] * c1;
            sky[2][c] = v[2][c];
            sky[5][c] = v[5][c] * c1 - v[6][c] * s1;
            sky[6][c] = v[5][c] * s1 + v[6][c] * c1;
            sky[7][c] = v[7][c];
            sky[8][c] = v[8][c] * c2 - v[4][c] * s2;
            sky[4][c] = v[8][c] * s2 + v[4][c] * c2;
        }

        if (grey > 0) {
            for (&sky) |*k| {
                const l = k[0] * luma_w[0] + k[1] * luma_w[1] + k[2] * luma_w[2];

                for (k) |*v| v.* += (l - v.*) * grey;
            }
        }

        const band = [9]f32{ 1, 2.0 / 3.0, 2.0 / 3.0, 2.0 / 3.0, 0.25, 0.25, 0.25, 0.25, 0.25 };
        const norm = [9]f32{ 0.282095, 0.488603, 0.488603, 0.488603, 1.092548, 1.092548, 1.092548, 0.315392, 0.546274 };
        // Ground bounce follows the scene palette. Terrain slot zero is the grass
        // class even when the visible ground is snow, paving or compacted soil.
        const mean = r.ground_fill;
        const day = middayLight(r);
        var out: [9][3]f32 = undefined;

        for (0..9) |i| {
            for (0..3) |c| {
                const tint = r.environment.fill[c];
                out[i][c] = sky[i][c] * band[i] * norm[i] * gain * tint * tint * day.shade[c];
            }
        }

        const flat = (Vec3{ .x = r.sun_dir.x, .z = r.sun_dir.z }).normalize();

        var lits: [3]f32 = undefined;
        var grounds: [3]f32 = undefined;

        for (0..3) |c| {
            const sun_lin = std.math.pow(f32, @max(r.sun_light[c] * sun_scale, 0), 2.2) * pbr[0];
            const sky_down = out[0][c] + out[2][c] + 2 * out[7][c];
            const albedo = std.math.pow(f32, std.math.clamp(mean[c], 0, 1), 2.2) * ground_albedo * day.ground;

            lits[c] = albedo * sun_lin * @max(r.sun_dir.y, 0) * bounce_open;
            grounds[c] = lits[c] + albedo * sky_down;
        }

        for ([_]*[3]f32{ &lits, &grounds }) |band_rgb| {
            const l = band_rgb[0] * luma_w[0] + band_rgb[1] * luma_w[1] + band_rgb[2] * luma_w[2];

            for (band_rgb) |*v| v.* += (l - v.*) * bounce_grey;
        }

        const soil = if (r.scene_light) |scene| scene.ground else mean;
        const soil_lum = @max(soil[0] * luma_w[0] + soil[1] * luma_w[1] + soil[2] * luma_w[2], 0.01);
        var sky_lum: f32 = 0;

        for (luma_w, 0..) |w, c| sky_lum += (out[0][c] + out[2][c] + 2 * out[7][c]) * w;

        for (0..3) |c| {
            const lit = lits[c];
            const sky_down = out[0][c] + out[2][c] + 2 * out[7][c];
            const tint = std.math.pow(f32, soil[c] / soil_lum, 2.2);
            const night = day.bounce * (sky_down + sky_lum) * 0.5 * tint;
            const ground = grounds[c] + night;

            out[0][c] += ground * 0.5 + night * day.open;
            out[2][c] -= ground * 0.5;
            out[1][c] += lit * flat.x * bounce_lobe * day.lobe / 3;
            out[3][c] += lit * flat.z * bounce_lobe * day.lobe / 3;

            const glow = std.math.pow(f32, r.environment.glow[c], 2.2) * pbr[0];

            out[0][c] += glow * 0.25;
            out[1][c] -= glow * 0.5 * flat.x;
            out[3][c] -= glow * 0.5 * flat.z;
            out[4][c] += glow * 0.9375 * flat.x * flat.z;
            out[7][c] -= glow * 0.078125;
            out[8][c] += glow * 0.234375 * (flat.x * flat.x - flat.z * flat.z);
        }

        return out;
    }

    fn groundShade(r: *const Renderer, lighting: *const LightingParams) [3]f32 {
        const irr = &lighting.irradiance;
        var out: [3]f32 = undefined;

        for (&out, 0..) |*o, c| {
            const sky = @max(irr[0][c] + irr[2][c] + 2 * irr[7][c], 0) * 0.9;
            const sun = std.math.pow(f32, @max(r.sun_light[c] * lighting.look[1], 0), 2.2) * lighting.pbr[0] * @max(r.sun_dir.y, 0);

            o.* = @min(displayed(ground_mid * sky) / @max(displayed(ground_mid * (sky + sun)), 0.01), 1);
        }

        return out;
    }

    pub fn shadeFill(r: *const Renderer) [3]f32 {
        const sky = r.sky_fill;
        const lum = @max(sky[0] * 0.3 + sky[1] * 0.59 + sky[2] * 0.11, 0.01);
        var out: [3]f32 = undefined;

        for (&out, sky) |*o, c| o.* = amb_shape[2] * (1 - amb_shape[3] + amb_shape[3] * c / lum);

        return out;
    }

    fn litUniform(loc: c_int, value: *const anyopaque, kind: c_int) void {
        if (loc >= 0) rlgl.rlSetUniform(loc, value, kind, 1);
    }

    const LightingParams = struct {
        look: [4]f32,
        tone: [2]f32,
        pbr: [4]f32,
        irradiance: [9][3]f32,
        irradiance_down: [3]f32,
        shade: [3]f32,
        grade: [4]f32,
        yaw: f32,
    };

    const InstanceLighting = struct {
        view: [3]f32,
        sun: [3]f32,
        texel: f32,
        params: LightingParams,
    };

    fn setInstanceLighting(r: *Renderer, sh: rl.Shader, locs: Locs) void {
        if (r.inst_lighting) |*lighting| r.setLit(sh, locs, lighting.view, lighting.sun, lighting.texel, &lighting.params);
    }

    fn lightingParams(r: *Renderer) LightingParams {
        tuneOnce();

        const look = [4]f32{ light_look[0], if (fx_off & 8 != 0) -1 else light_look[1], if (fx_off & 512 != 0) -1 else light_look[2] * middayLight(r).sheen, if (bigground.active() and r.environment.night == 0 and r.environment.rain == 0) 1.13 else light_look[3] };
        const pbr = r.pbrLook(look[1]);
        const irradiance_sh = r.irradiance(pbr, look[1]);

        r.irr_last = irradiance_sh;

        return .{
            .look = look,
            .tone = .{ if (fx_off & 32 != 0) 0 else tone_look[0], tone_look[1] },
            .pbr = pbr,
            .irradiance = irradiance_sh,
            .irradiance_down = irrDown(irradiance_sh),
            .shade = r.shadeFill(),
            .grade = mapGrade(shared.terrain.current),
            .yaw = photo.yaw(r.sun_dir),
        };
    }

    fn sceneProbe(r: *const Renderer) f32 {
        if (assets.mobile or r.stage != null or r.lamps.texture != 0 or r.view_probe == 0 or lightbake.probe_count == 0 or envOff("DF_LITPROBE")) return 0;

        return if (r.environment.id == .midday) 1 else -1;
    }

    fn setLit(r: *Renderer, sh: rl.Shader, l: Locs, view: [3]f32, sun: [3]f32, texel: f32, lighting: *const LightingParams) void {
        rlgl.rlEnableShader(sh.id);
        if (!assets.mobile and surfaceaudit.enabled) surfaceaudit.bind(sh);
        const held = r.world_params != null;

        if (l.light_vp >= 0) rlgl.rlSetUniformMatrix(l.light_vp, asMat(rlgl.Matrix, if (held) shadeAt(r.light_vp, view) else r.light_vp));
        litUniform(l.sun_dir, &sun, rl.SHADER_UNIFORM_VEC3);
        const p = r.environment;
        const response = [4]f32{ p.fill[0], p.fill[1], p.fill[2], p.rain };
        litUniform(l.sky_response, &response, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.lamp_grid, &r.lamps.params, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.firing_light, &r.firing_light, rl.SHADER_UNIFORM_VEC4);
        const air = [4]f32{ p.top[0], p.top[1], p.top[2], if (p.id == .midday) 0 else 1 };
        litUniform(l.reflected_air, &air, rl.SHADER_UNIFORM_VEC4);
        if (p.rain > 0 and l.rain_time >= 0) {
            const run2 = road_run[0] * road_run[0] + road_run[1] * road_run[1];
            const rain = [2]f32{ clock orelse @floatCast(rl.GetTime()), 1 / (1 + 6 * run2) };
            litUniform(l.rain_time, &rain, rl.SHADER_UNIFORM_VEC2);
        }

        litUniform(l.amb_sky, &r.amb_sky, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.amb_ground, &r.amb_ground, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.shade_tint, &r.shade_tint, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.sun_color, &r.sun_color, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.view, &view, rl.SHADER_UNIFORM_VEC3);

        const hazy = r.haze > 0;
        const depth = depthLook(shared.terrain.current);
        const settle: f32 = if (p.id != .midday) 1 else switch (shared.terrain.current) {
            .alpine, .construction, .desert, .islands, .japan => 1.45,
            else => if (bigground.active()) 1.45 else 1,
        };
        const fog_density: f32 = if (battlesea.murk) |m| m.density else settle * fog_k * depth[0] * if (hazy) r.fog * (1 + 1.4 * r.haze) else r.fog;

        const fog_start = if (battlesea.murk != null) 0 else @min(r.fog_start orelse @as(f32, if (hazy) 10 else 60), depth[1]);
        const beam = battlesea.filter(r.sun_light);
        const sun_light = [4]f32{ beam[0], beam[1], beam[2], fog_start };
        const sky_fill = [4]f32{ r.sky_fill[0], r.sky_fill[1], r.sky_fill[2], r.ground_ao[1] };
        const ground_fill = [4]f32{ r.ground_fill[0], r.ground_fill[1], r.ground_fill[2], r.ground_ao[0] };

        litUniform(l.fog, &fog_density, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.sun_light, &sun_light, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.sky_fill, &sky_fill, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.ground_fill, &ground_fill, rl.SHADER_UNIFORM_VEC4);
        const soft_texel = texel * shadow_soft;

        litUniform(l.texel, &soft_texel, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.env_scale, &r.env_scale, rl.SHADER_UNIFORM_FLOAT);

        litUniform(l.env_yaw, &lighting.yaw, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.exposure, &r.exposure, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.grade_tint, &r.grade_tint, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.grade_sat, &r.grade_sat, rl.SHADER_UNIFORM_FLOAT);
        const aerial: [4]f32 = if (battlesea.murk) |m| m.aerial else if (shared.terrain.current == .forest_race and r.environment.id == .rainy)
            .{ view[1] - 2, 0.040, 0.028, 1 }
        else if (r.aerial[3] > 0.5 or depth[2] == 0) r.aerial else .{ view[1] - 4, 0.025, depth[2], 1 };

        litUniform(l.aerial, &aerial, rl.SHADER_UNIFORM_VEC4);

        const static_on = r.staticMode();
        const shadow_far = if (fx_off & 2048 != 0) [2]f32{ 60, 80 } else [2]f32{ 1e5, 1e6 };

        const bits: c_int = @intCast((fx_off >> 14) & 15);

        litUniform(l.shadow_far, &shadow_far, rl.SHADER_UNIFORM_VEC2);
        litUniform(l.fx_bits, &bits, rl.SHADER_UNIFORM_INT);
        const t = r.static_metres;
        const bias = [4]f32{ t * 1.2, t * 2.5, t * 0.6 / r.static_range, 0.05 };

        litUniform(l.static_on, &static_on, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.shadow_bias, &bias, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.shade_fill, &lighting.shade, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.light_look, &lighting.look, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.tone_look, &lighting.tone, rl.SHADER_UNIFORM_VEC2);
        litUniform(l.pbr_look, &lighting.pbr, rl.SHADER_UNIFORM_VEC4);

        if (l.irr_sh >= 0) rlgl.rlSetUniform(l.irr_sh, &lighting.irradiance, rl.SHADER_UNIFORM_VEC3, 9);

        litUniform(l.irr_down, &lighting.irradiance_down, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.rough_env, &rough_env, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.env_desat, &env_desat, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.map_grade, &lighting.grade, rl.SHADER_UNIFORM_VEC4);
        if (!assets.mobile and l.graded_ready >= 0) {
            const ready: c_int = @intFromBool(display_lut != 0 and graded_for != null and std.mem.eql(f32, &graded_for.?, &lighting.grade));
            litUniform(l.graded_ready, &ready, rl.SHADER_UNIFORM_INT);
        }
        const grain = wallGrain(shared.terrain.current);
        litUniform(l.wall_grain, &grain, rl.SHADER_UNIFORM_VEC3);
        if (!assets.mobile) {
            const full_grain: f32 = if (settings.map_detail >= settings.max_map_detail) 1 else 0;
            litUniform(l.full_grain, &full_grain, rl.SHADER_UNIFORM_FLOAT);
        }
        const gloss: f32 = 0;
        litUniform(l.road_gloss, &gloss, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.pbr_view, &pbr_view, rl.SHADER_UNIFORM_INT);

        const probe_on = if (l.probe_on >= 0) r.sceneProbe() else 0;

        litUniform(l.probe_on, &probe_on, rl.SHADER_UNIFORM_FLOAT);

        const dyn = if (held) @as(@TypeOf(r.dynBias()), @splat(0)) else r.dynBias();

        if (l.dyn_vp >= 0) rlgl.rlSetUniformMatrix(l.dyn_vp, asMat(rlgl.Matrix, r.dyn_vp));
        litUniform(l.dyn_bias, &dyn, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.dyn_rect, if (dyn[3] < 0.5) &cast_none else &cast_rect, rl.SHADER_UNIFORM_VEC4);

        if (l.ground_shade >= 0) {
            const shaded = r.groundShade(lighting);

            litUniform(l.ground_shade, &shaded, rl.SHADER_UNIFORM_VEC3);
        }

        const car = r.carBias();
        const atlas = shadowAtlas();

        if (l.car_vp >= 0) rlgl.rlSetUniformMatrix(l.car_vp, asMat(rlgl.Matrix, r.car_vp));
        litUniform(l.car_bias, &car, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.atlas, &atlas, rl.SHADER_UNIFORM_VEC4);

        const post_on: f32 = 0;
        const no_detail: f32 = 0;

        litUniform(l.post, &post_on, rl.SHADER_UNIFORM_FLOAT);
        if (l.headlamps >= 0) {
            const lamps = if (assets.mobile) lampColumns() else headlamps;

            rlgl.rlSetUniform(l.headlamps, &lamps, rl.SHADER_UNIFORM_VEC4, lamps.len);
        }

        const still = [2]f32{ 0, 0 };
        litUniform(l.road_motion, if (!assets.mobile and groundpages.painting) &still else &road_run, rl.SHADER_UNIFORM_VEC2);
        litUniform(l.road_anchor, &road_anchor, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.fog_color, if (battlesea.air(r.environment.id)) |c| c else if (hazy or photo.sky != null) &r.haze_color else &r.fog_color, rl.SHADER_UNIFORM_VEC3);
        litUniform(l.detail, &no_detail, rl.SHADER_UNIFORM_FLOAT);

        const prism_on: f32 = if (shared.terrain.current == .prism) 1 else 0;

        litUniform(l.prism, &prism_on, rl.SHADER_UNIFORM_FLOAT);

        const courtyard_on: f32 = if (shared.terrain.current == .courtyard) 1 else 0;

        litUniform(l.courtyard, &courtyard_on, rl.SHADER_UNIFORM_FLOAT);

        const xf: [3]f32 = if (r.ground_detail.id != 0 and r.ground_map.id != 0) r.ground_xf else .{ 0, 0, 0 };

        litUniform(l.ground_xf, &xf, rl.SHADER_UNIFORM_VEC3);
        if (!assets.mobile and surfaceaudit.enabled and r.flora_blade) surfaceaudit.bladeSource(r.ground_color, xf[1]);

        const ao_xf: [4]f32 = if (xf[2] > 0.5 and !lightbake.off) .{ xf[0], xf[1], r.ground_ao[0], r.ground_ao[1] } else .{ 0, 0, 0, 1 };

        litUniform(l.ao_xf, &ao_xf, rl.SHADER_UNIFORM_VEC4);

        const on: f32 = if (prism_on > 0.5 or courtyard_on > 0.5) 0 else r.mat_on;
        const auto_id: f32 = -1;

        litUniform(l.mat_on, &on, rl.SHADER_UNIFORM_FLOAT);
        litUniform(l.mat_id, &auto_id, rl.SHADER_UNIFORM_FLOAT);
    }

    fn applyTerrainUniforms(sh: rl.Shader, l: Locs, pick_means: *const [5][4]f32) void {
        if (l.terrain_pick < 0 and l.terrain_look < 0 and l.terrain_normal < 0 and
            l.terrain_snow < 0 and l.terrain_pave < 0 and l.terrain_even < 0 and
            l.terrain_scree < 0 and l.terrain_mean < 0 and l.terrain_inv_mean < 0 and l.terrain_pick_mean < 0) return;

        rlgl.rlEnableShader(sh.id);
        litUniform(l.terrain_pick, &terrainlib.pick, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.terrain_look, &terrainlib.look, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.terrain_normal, &terrainlib.normal, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.terrain_snow, &terrainlib.snow, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.terrain_pave, &terrainlib.pave, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.terrain_even, &terrainlib.even, rl.SHADER_UNIFORM_VEC4);
        litUniform(l.terrain_scree, &terrainlib.scree, rl.SHADER_UNIFORM_VEC4);
        if (l.terrain_mean >= 0) rlgl.rlSetUniform(l.terrain_mean, &terrainlib.means, rl.SHADER_UNIFORM_VEC4, terrainlib.means.len);
        if (l.terrain_inv_mean >= 0) {
            // Baked terrain uses the same three reciprocals for every fragment of a layer.
            var inv = terrainlib.means;
            for (&inv, 0..) |*mean, k| {
                for (mean[0..3]) |*channel| channel.* = 1.0 / @max(channel.*, 0.03);
                mean[3] = if (k == 0) 1 else terrainlib.crunch;
            }
            rlgl.rlSetUniform(l.terrain_inv_mean, &inv, rl.SHADER_UNIFORM_VEC4, inv.len);
        }

        if (l.terrain_pick_mean >= 0) rlgl.rlSetUniform(l.terrain_pick_mean, pick_means, rl.SHADER_UNIFORM_VEC4, pick_means.len);
    }

    fn bindTerrainUniforms(r: *Renderer) void {
        if (r.terrain_uniforms_bound) return;

        const pick_means = pickMeans();

        for ([_]rl.Shader{ r.lit, r.lit_open, r.lit_solid, r.lit_inst, r.lit_inst_cut, r.lit_inst_eq }, [_]Locs{ r.locs, r.open_locs, r.solid_locs, r.inst_locs, r.cut_locs, r.eq_locs }) |sh, l| {
            applyTerrainUniforms(sh, l, &pick_means);
        }
        if (shared.terrain.current == .japan) {
            if (r.road_surface) |road| applyTerrainUniforms(road.shader, road.locs, &pick_means);
        }
        for (r.lit_terrain, r.terrain_locs) |sh, l| applyTerrainUniforms(sh, l, &pick_means);
        for (r.scenery.leaf_programs, r.scenery.leaf_locs) |program, l| applyTerrainUniforms(program.shader, l, &pick_means);
        for (r.scenery.prop_programs, r.scenery.prop_locs) |program, l| applyTerrainUniforms(program.shader, l, &pick_means);

        r.terrain_uniforms_bound = true;
    }

    pub fn loadGround(r: *Renderer, dir: []const u8) void {
        var buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&buf, "{s}/ground.png", .{dir}, 0) catch return;

        r.useGround(mips.load(path.ptr));
    }

    pub fn groundPath(buf: []u8, dir: []const u8) [:0]const u8 {
        return std.fmt.bufPrintSentinel(buf, "{s}/ground.png", .{dir}, 0) catch "";
    }

    pub fn useGround(r: *Renderer, t: rl.Texture2D) void {
        if (t.id == 0) return;

        mips.surface(t);
        rl.SetTextureWrap(t, rl.TEXTURE_WRAP_REPEAT);
        r.ground_detail = t;
    }

    pub fn setGroundMap(r: *Renderer, map: ?rl.Texture2D, extent: f32) void {
        const t = map orelse {
            r.ground_xf = .{ 0, 0, 0 };

            return;
        };

        terrainlib.load(shared.terrain.current);
        bigground.dress();
        r.terrain_uniforms_bound = false;
        r.ground_map = t;
        r.ground_ao = .{ 0, 1 };
        r.ground_xf = .{ extent, 1 / (2 * extent), 1 };

        if (r.frontier_bake_on and shared.terrain.current == .desert_race) r.bakeFrontierBank();
    }

    fn bakeRainFilm() rl.Texture2D {
        if (matlib_tex == 0) matlib_tex = materials.load();
        if (matlib_tex == 0) return .{};
        const sh = fastShader(frontier_bank_vs, film_fs);
        if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return .{};
        defer rl.UnloadShader(sh);
        const tile = rl.LoadRenderTexture(film_size, film_size);
        if (tile.id == 0) return .{};
        if (tile.texture.id == 0 or !rlgl.rlFramebufferComplete(tile.id)) {
            rl.UnloadRenderTexture(tile);
            return .{};
        }
        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "matLib"), &matlib_slot, rl.SHADER_UNIFORM_INT);
        rl.BeginTextureMode(tile);
        rl.ClearBackground(rl.BLANK);
        rl.BeginShaderMode(sh);
        rlgl.rlDisableColorBlend();
        rlgl.rlActiveTextureSlot(matlib_slot);
        glBindTexture(0x8C1A, matlib_tex);
        rlgl.rlActiveTextureSlot(0);
        rl.DrawRectangle(0, 0, film_size, film_size, rl.WHITE);
        rl.EndShaderMode();
        rlgl.rlEnableColorBlend();
        rl.EndTextureMode();
        rlgl.rlFramebufferAttach(tile.id, 0, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
        rlgl.rlUnloadFramebuffer(tile.id);
        var film = tile.texture;
        rl.GenTextureMipmaps(&film);
        mips.surface(film);
        rl.SetTextureWrap(film, rl.TEXTURE_WRAP_REPEAT);
        return film;
    }

    fn bakeFrontierBank(r: *Renderer) void {
        const sh = fastShader(frontier_bank_vs, frontier_bank_fs);
        if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return;
        defer rl.UnloadShader(sh);

        const bank = rl.LoadRenderTexture(frontier_bank_size, frontier_bank_size);
        if (bank.id == 0) return;

        if (matlib_tex == 0) matlib_tex = materials.load();
        if (matlib_tex == 0) {
            rl.UnloadRenderTexture(bank);
            return;
        }

        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "matLib"), &matlib_slot, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "groundMap"), &ground_map_slot, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "groundXf"), &r.ground_xf, rl.SHADER_UNIFORM_VEC3);

        rl.BeginTextureMode(bank);
        rl.ClearBackground(rl.BLANK);
        rl.BeginShaderMode(sh);
        rlgl.rlDisableColorBlend();
        rlgl.rlActiveTextureSlot(matlib_slot);
        glBindTexture(0x8C1A, matlib_tex);
        uploadFrontierHeights();
        rlgl.rlActiveTextureSlot(ground_map_slot);
        rlgl.rlEnableTexture(r.ground_map.id);
        rlgl.rlActiveTextureSlot(0);
        rl.DrawRectangle(0, 0, frontier_bank_size, frontier_bank_size, rl.WHITE);
        rl.EndShaderMode();
        rlgl.rlEnableColorBlend();
        rl.EndTextureMode();

        rlgl.rlFramebufferAttach(bank.id, 0, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
        rlgl.rlUnloadFramebuffer(bank.id);
        r.frontier_bank = bank.texture;
        rl.GenTextureMipmaps(&r.frontier_bank);
        mips.surface(r.frontier_bank);
        rl.SetTextureWrap(r.frontier_bank, rl.TEXTURE_WRAP_CLAMP);
    }

    // Check once after world construction. With the standard decoLayer
    // mapping only these two tones can sample groundSurface through paint.
    // Custom layer callbacks and race roads retain the general shader.
    fn combatWithoutPaint() bool {
        if (!assets.mobile or !combatMap() or shared.terrain.current == .japan) return false;
        const def = shared.maps.current() orelse return false;
        if (def.route != null or def.deco_layer != null) return false;
        for (shared.world.structures) |st| {
            if (st.tone == .marking or st.tone == .paint_line) return false;
        }
        return true;
    }

    fn loadStaticChunk(r: *Renderer, comptime vs: [:0]const u8, flags: []const u8, soft: bool) void {
        var buf: [4352]u8 = undefined;
        const defines = std.fmt.bufPrint(&buf, "{s}#define STATIC_INTERIOR\n", .{flags}) catch unreachable;
        const sh = mapShader(vs, lit_fs_opaque, defines);
        if (sh.id == 0) return;
        attachSky(sh);
        r.static_chunk = .{ .shader = sh, .locs = locsFor(sh), .soft = soft };
    }

    fn loadTierFade(r: *Renderer, flags: []const u8) void {
        var buf: [4352]u8 = undefined;
        const defines = std.fmt.bufPrint(&buf, "{s}#define TIER_FADE\n#define TIER_HIDE\n", .{flags}) catch unreachable;
        const sh = mapShader(lit_rigid_vs, lit_fs_opaque, defines);

        if (sh.id == 0) return;

        attachSky(sh);
        r.tier_fade = .{ .shader = sh, .locs = locsFor(sh), .fade = rl.GetShaderLocation(sh, "tierFade"), .hide = rl.GetShaderLocation(sh, "tierHide"), .indoor = rl.GetShaderLocation(sh, "indoor") };
    }

    pub const TierFade = struct { from: f32, to: f32, inner: bool, lift: f32, indoor: bool, hide: f32 = 0 };

    pub fn drawTierFade(r: *Renderer, m: rl.Mesh, fade: TierFade) bool {
        const program = r.tier_fade orelse return false;

        if (r.skip or r.phase == .shadow) return false;

        const span = [4]f32{ fade.from, fade.to, if (fade.inner) -1 else 1, fade.lift * fade.lift };
        const detail: f32 = 5;
        const indoor: f32 = if (fade.indoor) 1 else 0;
        var material = r.solid_material;

        rlgl.rlEnableShader(program.shader.id);
        litUniform(program.fade, &span, rl.SHADER_UNIFORM_VEC4);

        if (program.hide >= 0) {
            const near = if (fade.hide > 0) [2]f32{ fade.hide * 0.8, fade.hide } else [2]f32{ -2, -1 };

            litUniform(program.hide, &near, rl.SHADER_UNIFORM_VEC2);
        }

        litUniform(program.locs.detail, &detail, rl.SHADER_UNIFORM_FLOAT);
        if (program.indoor >= 0) litUniform(program.indoor, &indoor, rl.SHADER_UNIFORM_FLOAT);

        if (r.surface) |s| {
            litUniform(program.locs.roughness, &s.roughness, rl.SHADER_UNIFORM_FLOAT);
            litUniform(program.locs.metallic, &s.metallic, rl.SHADER_UNIFORM_FLOAT);
        }

        material.shader = program.shader;
        tally(m, 1);
        rl.DrawMesh(m, material, @import("mesh.zig").identity);

        return true;
    }

    pub fn refine(r: *Renderer) void {
        const fine = !strain.plain;

        if (assets.mobile or r.surface_fine == fine) return;

        const old = &tuned_sets[@intFromBool(r.surface_fine)];
        const new = &tuned_sets[@intFromBool(fine)];

        if (old[0] == null) old.* = .{
            .{ .shader = r.lit_inst, .locs = r.inst_locs, .inst = instProgram(r.lit_inst).locs },
            .{ .shader = r.lit_inst_cut, .locs = r.cut_locs, .inst = r.cut_inst_locs },
            .{ .shader = r.lit_inst_eq, .locs = r.eq_locs, .inst = r.eq_inst_locs },
            .{ .shader = r.scenery.prop_programs[0].shader, .locs = r.scenery.prop_locs[0], .inst = r.scenery.prop_programs[0].locs },
        };

        for (new, 0..) |*slot, k| {
            if (slot.* == null) slot.* = Tuned.make(k);
        }

        r.lit_inst = new[0].?.shader;
        r.inst_locs = new[0].?.locs;
        r.lit_inst_cut = new[1].?.shader;
        r.cut_locs = new[1].?.locs;
        r.cut_inst_locs = new[1].?.inst;
        r.lit_inst_eq = new[2].?.shader;
        r.eq_locs = new[2].?.locs;
        r.eq_inst_locs = new[2].?.inst;
        r.scenery.prop_programs[0] = .{ .shader = new[3].?.shader, .locs = new[3].?.inst };
        r.scenery.prop_locs[0] = new[3].?.locs;

        r.dropPropKinds();
        r.inst_sent = @splat(null);
        r.inst_sediment = false;
        r.surface_fine = fine;
        r.surface = null;
        r.terrain_uniforms_bound = false;
        sway_loc = -2;
        layered_loc = -2;
    }

    fn dropPropKinds(r: *Renderer) void {
        for (&r.prop_kinds) |*kind| {
            if (kind.program) |program| rl.UnloadShader(program.shader);

            kind.* = .{};
        }

        for (&r.flora_fits) |*pair| {
            for (pair) |*kind| {
                if (kind.program) |program| rl.UnloadShader(program.shader);

                kind.* = .{};
            }
        }
    }

    fn floraFit(r: *Renderer, kind: usize) ?*PropKind {
        const length = r.prop_kind_length orelse return null;

        if (assets.mobile or r.flora_blade) return null;

        const slot: usize = switch (kind) {
            2 => 0,
            3 => 1,
            5 => 2,
            else => return null,
        };

        if (slot == 2 and r.scenery.leaf_programs[kind].shader.id == rlgl.rlGetShaderIdDefault()) return null;

        const lay = r.flora_lay > 0.5;
        const fit = &r.flora_fits[slot][@intFromBool(lay)];

        if (!fit.tried) {
            fit.tried = true;

            var buf: [1024]u8 = undefined;
            const defines = std.fmt.bufPrint(&buf, "{s}#define FLORA_PASS {s}\n{s}", .{ r.prop_kind_defines[0..length], if (lay) "1.0" else "0.0", if (lay or slot == 2) "" else "#define FLORA_LAID\n" }) catch return null;
            const sh = switch (slot) {
                0 => mapShader(flora_vs, flora_leaf_fs, defines),
                1 => mapShader(flora_card_vs, flora_card_fs, defines),
                else => mapShader(flora_bark_vs, flora_bark_fs, defines),
            };

            if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return null;

            attachSky(sh);
            fit.program = instProgram(sh);
            fit.locs = locsFor(fit.program.?.shader);

            const pick_means = pickMeans();

            applyTerrainUniforms(fit.program.?.shader, fit.locs, &pick_means);
        }

        return if (fit.program != null) fit else null;
    }

    pub fn warmKind(r: *Renderer, material: rl.Material, rigid: bool, bare: bool) void {
        const leafy = cutoutMaterial(material, true);

        if (leafy and r.flora) return;

        _ = r.propKind(material, rigid, bare, leafy);
        assets.pace();
    }

    pub fn warmFlora(r: *Renderer) void {
        const lay = r.flora_lay;

        for ([_]usize{ 2, 3, 5 }) |kind| {
            for ([_]f32{ 0, 1 }) |pass| {
                r.flora_lay = pass;
                _ = r.floraFit(kind);
                assets.pace();
            }
        }

        r.flora_lay = lay;
    }

    fn propKind(r: *Renderer, material: rl.Material, rigid: bool, bare: bool, leafy: bool) ?*PropKind {
        const length = r.prop_kind_length orelse return null;

        if (assets.mobile) return null;

        const alpha = material.maps[0].color.a;
        const tag: u8 = if (alpha >= 248) alpha else 255;
        const kind = &r.prop_kinds[@as(usize, @intFromBool(leafy)) * 32 + @as(usize, tag - 248) * 4 + @as(usize, @intFromBool(rigid)) * 2 + @intFromBool(bare)];

        if (!kind.tried) {
            kind.tried = true;

            var buf: [1024]u8 = undefined;
            const defines = std.fmt.bufPrint(&buf, "{s}#define PROP_TAG {d}.0\n{s}{s}", .{ r.prop_kind_defines[0..length], tag, if (rigid) "#define PROP_RIGID\n" else "", if (bare) "#define PROP_BARE\n" else "" }) catch return null;
            const sh = if (leafy) mapShader(lit_inst_vs, lit_fs_plain_eq, defines) else mapShader(lit_inst_vs, lit_fs_plain, defines);

            if (sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault()) return null;

            attachSky(sh);
            kind.program = instProgram(sh);
            kind.locs = locsFor(kind.program.?.shader);

            const pick_means = pickMeans();

            applyTerrainUniforms(kind.program.?.shader, kind.locs, &pick_means);
        }

        return if (kind.program != null) kind else null;
    }

    fn kindShader(r: *Renderer, material: rl.Material, leafy: bool) ?rl.Shader {
        const v = r.inst_vals;

        if (v[7] != 0) return null;

        const kind = r.propKind(material, v[0] == 0, v[3] == 0, leafy) orelse return null;
        const program = kind.program.?;

        if (kind.bound) |bound| {
            if (std.mem.eql(f32, &bound, &v)) return program.shader;
        } else r.setInstanceLighting(program.shader, kind.locs);

        rlgl.rlEnableShader(program.shader.id);
        for (program.locs, v) |location, x| litUniform(location, &x, rl.SHADER_UNIFORM_FLOAT);
        kind.bound = v;

        return program.shader;
    }

    pub fn useMapPrograms(r: *Renderer, on: bool) void {
        r.dropPropKinds();
        r.prop_kind_length = null;
        r.solid_material.maps[ground_lit_slot].texture = .{};
        r.useSolid(r.solid_generic);
        for (r.terrain_generic, 0..) |sh, k| r.useTerrain(k, sh);
        if (r.road_surface) |road| {
            rl.UnloadShader(road.shader);
            if (road.lightmap.id != 0) rl.UnloadTexture(road.lightmap);
        }
        r.road_surface = null;

        if (r.road_open) |road| rl.UnloadShader(road.shader);

        r.road_open = null;
        if (r.static_chunk) |program| rl.UnloadShader(program.shader);
        r.static_chunk = null;
        r.static_chunk_ready = false;
        if (r.tier_fade) |program| rl.UnloadShader(program.shader);
        r.tier_fade = null;
        if (r.roadside) |program| rl.UnloadShader(program.shader);
        r.roadside = null;

        if (!on) {
            if (r.frontier_bank.id != 0) rl.UnloadTexture(r.frontier_bank);
            r.frontier_bank = .{};
            return;
        }

        // Allow a desktop capture of the mobile film without changing normal desktop rendering.
        if (r.environment.rain > 0 and r.rain_film.id == 0 and (assets.mobile or std.c.getenv("DF_RAINFILM") != null))
            r.rain_film = bakeRainFilm();

        // Environment selection is fixed for the life of these map programs.
        // Keep the shared menu and fallback shaders fully dynamic.
        var flags: [224]u8 = undefined;
        const weather = std.fmt.bufPrint(&flags, "{s}{s}{s}", .{
            if (r.lamps.texture == 0) "#define NO_LAMPS\n" else "",
            if (r.environment.rain == 0) "#define NO_RAIN\n" else if (r.environment.rain == 1) "#define FULL_RAIN\n" else "",
            if (r.fog == 0) "#define NO_AIR_FOG\n" else "",
        }) catch unreachable;
        var buf: [768]u8 = undefined;
        const defines = mapDefines(&buf, weather) orelse return;

        if (!assets.mobile) {
            @memcpy(r.prop_kind_defines[0..defines.len], defines);
            r.prop_kind_length = defines.len;
        }

        const lean: usize = if (terrainLean()) 3 else 0;
        const wet = shared.terrain.sea() != null;

        const clear = assets.mobile and r.fog == 0 and r.environment.rain == 0 and r.lamps.texture == 0;
        const clear_suburb = clear and shared.terrain.current == .japan;
        const plain_structures = combatWithoutPaint();
        // Unbaked solids use the free lightmap slot. Their sky volume
        // already occupies the classifier unit with a 3D sampler.
        const film: []const u8 = if (r.rain_film.id != 0) "#define RAIN_FILM 1\n" else "";
        r.solid_material.maps[ground_lit_slot].texture = r.rain_film;
        var film_buf: [832]u8 = undefined;
        const highway = if (shared.terrain.current == .neon_race) "#define NEON_ROAD\n" else if (assets.mobile and shared.terrain.current == .desert_race) "#define FRONTIER_HIGHWAY\n" else if (!assets.mobile and shared.terrain.current == .forest_race) "#define FOREST_GRANITE\n" else "";
        const fixed = std.fmt.bufPrint(&film_buf, "{s}{s}{s}{s}{s}", .{ film, highway, if (bigground.active()) "#define INDOOR_FLAG\n" else "", if (if (shared.maps.battle.current()) |b| b.look.panes else false) "#define WARM_PANES\n" else "", defines }) catch unreachable;
        var solid_buf: [4096]u8 = undefined;
        const water = waterColor(shared.terrain.current, r.environment.id);
        const solid_flags = if (clear_suburb)
            std.fmt.bufPrint(&solid_buf, "{s}{s}#define SUBURB_DECOR\n", .{ fixed, water }) catch unreachable
        else if (plain_structures)
            std.fmt.bufPrint(&solid_buf, "{s}{s}#define COMBAT_NO_PAINT\n", .{ fixed, water }) catch unreachable
        else
            std.fmt.bufPrint(&solid_buf, "{s}{s}", .{ fixed, water }) catch unreachable;
        r.useSolid(mapShader(lit_rigid_vs, lit_fs_opaque, solid_flags));
        if (bigground.active()) {
            if (!deepwater.on()) r.useTerrain(open_sea, mapShader(lit_rigid_vs, lit_fs_open_sea, solid_flags));
            if (!assets.mobile and !strain.weak) r.loadTierFade(solid_flags);
        }
        if (deepwater.on()) {
            var deep_buf: [4096]u8 = undefined;

            r.useTerrain(open_sea, mapShader(lit_rigid_vs, lit_fs_deep_sea, std.fmt.bufPrint(&deep_buf, "{s}{s}#define WATER_PLACE {d}\n#define WATER_DULL {d:.2}\n", .{ fixed, water, deepwater.place(), deepwater.dull(r.environment.id) }) catch unreachable));
        }
        if (lava.active()) r.useTerrain(molten, if (assets.mobile) mapShader(lit_rigid_vs, lit_fs_molten, solid_flags) else mapShader(crust_vs, lit_fs_crust, solid_flags));

        // Chunk structures are opaque boxes with flat normals. Only Suburb
        // splits out paint. Other maps must have no paint or custom layers.
        // Keep the original general GGX evaluation outside Suburb.
        // Compile only the requested filter. A live settings change can
        // use the general shader until the next set of map programs loads.
        const soft = softShadows();
        const surface_flags = if (soft) "#define TERRAIN_DRY\n#define SOFT_STATIC\n" else "#define TERRAIN_DRY\n#define HARD_STATIC\n";
        if ((clear_suburb and r.lamps.params[3] == 0) or plain_structures) {
            var street_buf: [4224]u8 = undefined;
            // Night and rain retain ambient lift, wet surfaces and lamp pools.
            const unlit = if (r.lamps.params[3] == 0) "#define NO_WINDOW_LIGHT\n" else "";
            const street_flags = std.fmt.bufPrint(&street_buf, "{s}#define FLAT_STRUCTURE\n#define NO_LOGS\n{s}{s}", .{ solid_flags, unlit, surface_flags }) catch unreachable;
            const street_vs = "#version 330\n#define FLAT_STRUCTURE" ++ lit_rigid_vs["#version 330".len..];
            const sh = mapShader(street_vs, lit_fs_opaque, street_flags);
            if (sh.id != 0) {
                attachSky(sh);
                r.road_surface = .{ .shader = sh, .locs = locsFor(sh), .soft = soft };
                r.loadStaticChunk(street_vs, street_flags, soft);
            }
        }

        if (shared.terrain.current == .desert_race or shared.terrain.current == .forest_race or shared.terrain.current == .neon_race) {
            const generate = std.c.getenv("DF_GROUNDGEN") != null;
            // The asphalt and lane markings have a separate surface draw.
            // Keep fog, gravel, material detail and both shadow comparisons.
            if (assets.mobile and !generate) {
                var roadside_buf: [960]u8 = undefined;
                const unlit = if (r.lamps.params[3] == 0) "#define NO_WINDOW_LIGHT\n" else "";
                const flags_roadside = std.fmt.bufPrint(&roadside_buf, "{s}{s}#define ROADSIDE\n{s}{s}", .{ fixed, if (shared.terrain.current == .neon_race) "#define NO_LOGS\n" else "", unlit, surface_flags }) catch unreachable;
                const roadside = mapShader(lit_rigid_vs, lit_fs_opaque, flags_roadside);
                if (roadside.id != 0) {
                    attachSky(roadside);
                    r.roadside = .{ .shader = roadside, .locs = locsFor(roadside), .soft = soft };
                    r.loadStaticChunk(lit_rigid_vs, flags_roadside, soft);
                }
            }
            const use_lightmap = (assets.mobile or (r.environment.rain == 0 and std.c.getenv("DF_LITFILE") != null)) and std.c.getenv("DF_NOSTATIC") == null and
                (@import("walkcam.zig").setting("DF_NOBAKE", "debug.df.nobake") orelse 0) == 0;
            const runtime = use_lightmap and !generate and r.environment.id != .midday;
            const lightmap = if (use_lightmap and !generate and !runtime) @import("groundbake.zig").loadRoad() else null;
            const glint = shared.terrain.current == .forest_race and (@import("walkcam.zig").setting("DF_ROADGLINT", "debug.df.roadglint") orelse @as(f32, if (assets.mobile) 0 else 1)) > 0;
            var road_buf: [832]u8 = undefined;
            const road_flags = std.fmt.bufPrint(&road_buf, "{s}{s}{s}", .{ fixed, if (terrainlib.even[3] > 0.5) "#define ROAD_KIND 1.0\n" else "#define ROAD_KIND 0.0\n", if (glint) "#define ROAD_GLINT\n" else "" }) catch unreachable;
            var sh = if (generate)
                mapShader(lit_rigid_vs, lit_fs_road_bake, defines)
            else if (runtime or lightmap != null)
                mapShader(lit_rigid_vs, lit_fs_road_baked, road_flags)
            else
                std.mem.zeroes(rl.Shader);
            const lightmap_ok = sh.id != 0 and (runtime or lightmap != null);

            if (lightmap != null and !lightmap_ok) rl.UnloadTexture(lightmap.?);
            const soft_road = soft and !assets.mobile;
            if (sh.id == 0 and !generate and (assets.mobile or strain.weak or strain.modest or std.c.getenv("DF_LITFILE") != null)) {
                var plain_buf: [896]u8 = undefined;
                const plain_flags = std.fmt.bufPrint(&plain_buf, "{s}{s}", .{ fixed, if (soft_road) "#define SOFT_STATIC\n" else "" }) catch unreachable;
                sh = mapShader(lit_rigid_vs, lit_fs_race_surface, plain_flags);
            }
            if (sh.id != 0) {
                attachSky(sh);
                if (lightmap_ok) {
                    // The bake uses the selected sky. Evaluate its upward SH
                    // once per map, including toneLinear's dark-surface slope.
                    sendRoadSky(r, sh);
                }
                r.road_surface = .{ .shader = sh, .locs = locsFor(sh), .soft = soft_road and !lightmap_ok and !generate, .lightmap = if (lightmap_ok) lightmap orelse .{} else .{}, .baking = generate, .runtime = runtime and lightmap_ok };

                if (assets.mobile and lightmap_ok and shared.terrain.current == .neon_race) r.loadOpenRoad(road_flags);
            }
        }

        for (0..5) |k| {
            const wanted = if (terrainlib.even[3] > 0.5) k == frontier_terrain else k == lean or (wet and k == lean + 1);

            if (wanted) r.useTerrain(k, terrainShader(k, defines));
        }

        if (shared.terrain.current == .desert_race and terrainlib.even[3] > 0.5) {
            var frontier_flags: [896]u8 = undefined;
            const outside = std.fmt.bufPrint(&frontier_flags, "{s}#define LIT_TERRAIN\n#define FRONTIER_OUTSIDE_STUDY\n", .{defines}) catch unreachable;
            r.useTerrain(frontier_outside_terrain, mapShader(lit_rigid_vs, lit_fs_terrain, outside));
            if (std.c.getenv("DF_GROUNDGEN") != null or (assets.mobile and r.environment.id != .midday)) {
                const bake = std.fmt.bufPrint(&frontier_flags, "{s}#define LIT_TERRAIN\n#define TERRAIN_DRY\n#define TERRAIN_BAKE\n#define FRONTIER_BAKE\n#define FRONTIER_OUTSIDE_STUDY\n", .{defines}) catch unreachable;
                r.useTerrain(frontier_baking_terrain, mapShader(lit_rigid_vs, lit_fs_terrain, bake));
            }
            if (assets.mobile or std.c.getenv("DF_LITFILE") != null) {
                const receiver = std.fmt.bufPrint(&frontier_flags, "{s}{s}", .{ film, weather }) catch unreachable;
                r.useTerrain(frontier_baked_terrain, mapShader(lit_rigid_vs, frontier_baked_source, receiver));
                r.useTerrain(frontier_baked_detail_terrain, mapShader(lit_rigid_vs, frontier_baked_source, std.fmt.bufPrint(&frontier_flags, "{s}{s}#define FRONTIER_BAKED_DETAIL\n", .{ film, weather }) catch unreachable));
            }
        }

        if (terrainlib.even[3] <= 0.5) {
            ground_cast = (@import("walkcam.zig").setting("DF_GROUNDCAST", "debug.df.groundcast") orelse 1) > 0;
            cast_split = @intFromFloat(std.math.clamp(@import("walkcam.zig").setting("DF_CASTSPLIT", "debug.df.castsplit") orelse CastRuns.max, 0, CastRuns.max));
            cast_view = !assets.mobile and std.c.getenv("DF_CASTVIEW") != null;

            // The bake can only emit layer 14 or 15 when paving is enabled.
            var baked_buf: [512]u8 = undefined;
            const baked = std.fmt.bufPrint(&baked_buf, "{s}{s}{s}{s}{s}{s}{s}{s}{s}{s}", .{
                if (groundpages.wanted() and !strain.weak) "#define GROUND_CACHED\n" else "",
                if (if (shared.maps.battle.current()) |b| b.look.snowfield else false) "#define SNOWFIELD\n" else "",
                if (if (shared.maps.battle.current()) |b| b.look.cliffs else false) "#define CLIFFS\n" else "",
                if (r.rain_film.id != 0) "#define RAIN_FILM\n" else "",
                weather,
                // Only midday can load a separate classifier or expanded chroma.
                if (r.environment.id != .midday or bigground.active()) (if (bigground.active()) (if (lava.active()) "#define RUNTIME_GROUND\n#define BIG_GROUND\n#define CLIFF_ROCK\n" else "#define RUNTIME_GROUND\n#define BIG_GROUND\n") else "#define RUNTIME_GROUND\n") else "",
                if (terrainlib.even[1] <= 0) "#define BAKED_NO_PEBBLES\n" else "",
                if (shared.terrain.current == .desert) "#define NO_PAVEMENT\n#define STRATA\n" else if (terrainlib.normal[2] >= 1) "#define NO_PAVEMENT\n" else if (shared.terrain.current == .japan) "#define CITY_ROAD\n" else if (shared.terrain.current == .battle_island) "#define CLEAN_ROAD\n" else "",
                if (frayedGround() and (@import("walkcam.zig").setting("DF_GROUNDFRAY", "debug.df.groundfray") orelse 1) > 0) "#define GROUND_FRAY\n" else if (shared.terrain.current == .alpine) "#define SNOW_GROUND\n" else "",
                if (groundbake.warmth() > 0) "#define WARM_CHROMA\n" else "",
            }) catch unreachable;
            r.useTerrain(dry_baked_terrain, terrainShader(dry_baked_terrain, baked));
            if (wet) r.useTerrain(baked_terrain, terrainShader(baked_terrain, baked));

            r.ground_plain = assets.mobile and (r.lit_terrain[dry_baked_terrain].id == r.terrain_generic[dry_baked_terrain].id or
                (wet and r.lit_terrain[baked_terrain].id == r.terrain_generic[baked_terrain].id));
            r.wantTerrain(dry_baked_terrain);
            if (wet) r.wantTerrain(baked_terrain);

            var open_buf: [640]u8 = undefined;
            const open = std.fmt.bufPrint(&open_buf, "#define NO_CAST\n{s}{s}", .{ if (bigground.active()) "#define FAR_GROUND\n" else "", baked }) catch unreachable;

            r.useTerrain(open_dry_baked_terrain, terrainShader(dry_baked_terrain, open));
            if (wet) r.useTerrain(open_baked_terrain, terrainShader(baked_terrain, open));

            groundpages.drop();

            if (groundpages.wanted() and !strain.weak) {
                const page = std.fmt.bufPrint(&open_buf, "#define NO_CAST\n#define GROUND_PAGE\n{s}", .{baked["#define GROUND_CACHED\n".len..]}) catch unreachable;

                r.useTerrain(page_terrain, terrainShader(dry_baked_terrain, page));
            }
        }
    }

    fn useSolid(r: *Renderer, sh: rl.Shader) void {
        if (sh.id == 0 or sh.id == r.lit_solid.id) return;
        if (r.lit_solid.id != r.solid_generic.id) rl.UnloadShader(r.lit_solid);

        attachSky(sh);
        r.lit_solid = sh;
        r.solid_locs = locsFor(sh);
        r.solid_material.shader = sh;
        r.terrain_uniforms_bound = false;
    }

    // The phone starts without the general ground programs. Each map brings
    // its own, and this makes a general one when a map has none.
    fn wantTerrain(r: *Renderer, k: usize) void {
        if (!assets.mobile or k >= terrain_variants.len or r.terrain_tried[k] or r.lit_terrain[k].id != r.terrain_generic[k].id) return;

        r.terrain_tried[k] = true;
        r.useTerrain(k, terrainShader(k, ""));
    }

    fn useTerrain(r: *Renderer, k: usize, sh: rl.Shader) void {
        if (sh.id == 0 or sh.id == r.lit_terrain[k].id) return;
        if (r.lit_terrain[k].id != r.terrain_generic[k].id) rl.UnloadShader(r.lit_terrain[k]);

        attachSky(sh);
        groundpages.attach(sh);
        r.lit_terrain[k] = sh;
        r.terrain_locs[k] = locsFor(sh);
        r.terrain_material[k].shader = sh;
        r.terrain_uniforms_bound = false;
        r.terrain_surface[k] = null;
        r.terrain_wet[k] = null;
    }

    pub fn setGroundAo(r: *Renderer, ground: rl.Texture2D) void {
        r.ground_map = ground;
        r.ground_ao = .{ 255.0 / 43.0, 0 };
    }

    pub fn loadMaterials(r: *Renderer, dir: []const u8) void {
        for (&r.mats, 0..) |*m, i| {
            var buf: [512]u8 = undefined;
            const path = std.fmt.bufPrintSentinel(&buf, "{s}/mat{d}.png", .{ dir, i }, 0) catch return;
            const t = mips.load(path.ptr);

            if (t.id == 0) return;

            mips.surface(t);
            rl.SetTextureWrap(t, rl.TEXTURE_WRAP_REPEAT);
            m.* = t;
        }

        r.mat_on = 1;
    }

    pub fn setMatId(r: *Renderer, id: f32) void {
        if (r.phase == .shadow) return;

        if (sway_loc == -2) {
            sway_loc = rl.GetShaderLocation(r.lit_inst, "sway");
            sway_time_loc = rl.GetShaderLocation(r.lit_inst, "swayTime");
            mat_id_loc = rl.GetShaderLocation(r.lit_inst, "matId");
        }

        r.sendInst(2, mat_id_loc, id);
    }

    fn sendInst(r: *Renderer, comptime index: usize, location: c_int, value: f32) void {
        r.inst_vals[index] = value;

        if (r.inst_sent[index]) |sent| {
            if (sent == value) return;
        }

        r.inst_sent[index] = value;
        rl.SetShaderValue(r.lit_inst, location, &value, rl.SHADER_UNIFORM_FLOAT);
    }

    pub fn setDeco(r: *Renderer, on: bool) void {
        if (r.phase == .shadow) return;

        const d = shared.maps.current() orelse return;

        if (!d.layers) return;

        const v: f32 = if (on) 5 else 0;

        rl.SetShaderValue(r.lit_solid, r.solid_locs.detail, &v, rl.SHADER_UNIFORM_FLOAT);
    }

    pub fn setLayered(r: *Renderer, mode: f32) void {
        if (r.phase == .shadow) return;

        if (layered_loc == -2) {
            layered_loc = rl.GetShaderLocation(r.lit_inst, "layered");
            uv_scale_loc = rl.GetShaderLocation(r.lit_inst, "uvScale");
            contrast_loc = rl.GetShaderLocation(r.lit_inst, "layerContrast");
            macro_loc = rl.GetShaderLocation(r.lit_inst, "layerMacro");
        }

        const def = shared.maps.current();
        const scale: f32 = if (mode > @floor(mode)) 16 else if (def) |d| d.uv_scale else 1;
        const contrast: f32 = if (def) |d| d.street_contrast else 1.6;
        const macro: f32 = if (def) |d| d.street_macro else 0.26;

        r.sendInst(3, layered_loc, mode);
        r.sendInst(4, uv_scale_loc, scale);
        r.sendInst(5, contrast_loc, contrast);
        r.sendInst(10, macro_loc, macro);
    }

    pub fn setGlass(r: *Renderer, alpha: f32) void {
        if (r.phase == .shadow) return;

        rlgl.rlDrawRenderBatchActive();
        r.blend(alpha > 0);
        rl.SetShaderValue(r.lit_inst, r.inst_locs.glass, &alpha, rl.SHADER_UNIFORM_FLOAT);
        r.inst_vals[7] = alpha;

        if (alpha > 0) rlgl.rlDisableDepthMask() else rlgl.rlEnableDepthMask();
    }

    pub fn setDetailMode(r: *Renderer, v: f32) void {
        if (r.phase == .shadow) return;

        r.litPair("detail", &v, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_solid, r.solid_locs.detail, &v, rl.SHADER_UNIFORM_FLOAT);
    }

    fn seaUniform(r: *const Renderer, on: bool) ?[4]f32 {
        const s = shared.terrain.sea() orelse return null;
        const lit: f32 = if (s.pond) 3 else 1 + s.calm;
        const tone = if (s.harbour) -1.0 else s.tone + if (s.lake) @as(f32, 2) else 0;

        return .{ if (on) lit else 0, r.sea_time, s.top, tone };
    }

    pub fn setSea(r: *Renderer, on: bool) void {
        if (r.phase == .shadow) return;

        if (r.seaUniform(on)) |v| rl.SetShaderValue(r.lit_solid, r.solid_locs.sea, &v, rl.SHADER_UNIFORM_VEC4);

        if (assets.mobile or r.lamps.texture != 0 or r.environment.id != .midday or lightbake.probe_count == 0) return;
        const anchor: Vec3 = switch (shared.terrain.current) {
            .japan => .{ .x = -24.25, .y = 2, .z = -29.25 },
            .forest => .{ .x = 36, .y = 2, .z = 38 },
            else => return,
        };
        const lake_probe = lightbake.probeFor(anchor);
        if (lake_probe == r.view_probe) return;
        rlgl.rlActiveTextureSlot(probe_slot);
        rlgl.rlEnableTexture(if (on) lake_probe else r.view_probe);
        rlgl.rlActiveTextureSlot(0);
    }

    pub fn setPropDetail(r: *Renderer, on: bool) void {
        if (r.phase == .shadow) return;

        const v: f32 = if (on and shared.terrain.current != .prism and shared.terrain.current != .courtyard) 4 else 0;

        r.sendInst(6, r.inst_locs.detail, v);
    }

    pub fn setDetail(r: *Renderer, on: bool) void {
        if (r.phase == .shadow) return;

        const panel = shared.terrain.current == .facility;
        const v: f32 = if (!on or shared.terrain.current == .courtyard) 0 else if (shared.terrain.current == .prism) 3 else if (panel) 2 else 1;

        r.litPair("detail", &v, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_solid, r.solid_locs.detail, &v, rl.SHADER_UNIFORM_FLOAT);
    }

    pub fn setSurface(r: *Renderer, s: Surface) void {
        if (r.phase == .shadow) return;
        if (r.surface) |previous| {
            if (previous.roughness == s.roughness and previous.metallic == s.metallic) return;
        }

        r.surface = s;

        r.litPair("roughness", &s.roughness, rl.SHADER_UNIFORM_FLOAT);
        r.litPair("metallic", &s.metallic, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_inst, r.inst_locs.roughness, &s.roughness, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_inst, r.inst_locs.metallic, &s.metallic, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_solid, r.solid_locs.roughness, &s.roughness, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_solid, r.solid_locs.metallic, &s.metallic, rl.SHADER_UNIFORM_FLOAT);
        r.inst_vals[8] = s.roughness;
        r.inst_vals[9] = s.metallic;
    }

    // The fan and blade paths share one local grass impulse. The fan shader
    // also draws ordinary props, so clear the uniform before leaving the batch.
    pub fn endGrassContact(r: *Renderer) void {
        r.grass_contact = @splat(0);
        if (!r.grass_bound) return;
        rlgl.rlEnableShader(r.grass_program);
        litUniform(r.grass_location, &r.grass_contact, rl.SHADER_UNIFORM_VEC4);
        r.grass_bound = false;
    }

    fn bindGrassContact(r: *Renderer, sh: rl.Shader) void {
        if (r.grass_program != sh.id) {
            const impulse = r.grass_contact;
            r.endGrassContact();
            r.grass_contact = impulse;
            r.grass_location = rl.GetShaderLocation(sh, "grassContact");
            r.grass_program = sh.id;
        }
        if (r.grass_bound or r.grass_location < 0) return;
        rlgl.rlEnableShader(sh.id);
        litUniform(r.grass_location, &r.grass_contact, rl.SHADER_UNIFORM_VEC4);
        r.grass_bound = true;
    }

    pub fn setSway(r: *Renderer, amount: f32) void {
        const t: f32 = clock orelse @floatCast(rl.GetTime());

        if (sway_loc == -2) {
            sway_loc = rl.GetShaderLocation(r.lit_inst, "sway");
            sway_time_loc = rl.GetShaderLocation(r.lit_inst, "swayTime");
            mat_id_loc = rl.GetShaderLocation(r.lit_inst, "matId");
        }

        const boosted = if (amount < 0) amount else amount * sway_boost;

        r.sendInst(0, sway_loc, boosted);
        r.sendInst(1, sway_time_loc, t);
    }

    fn staticMode(r: *const Renderer) f32 {
        return if (!r.static_shadow or fx_off & 4 != 0) 0 else if (fx_off & 64 != 0) 2 else if (fx_off & 16 != 0) 3 else if (fx_off & 8192 != 0) 4 else if (softShadows()) 3 else if (!assets.mobile and shared.terrain.current == .neon_race) 4 else 1;
    }

    pub fn floraOn(r: *Renderer) void {
        r.flora = true;
        rlgl.rlDrawRenderBatchActive();
        glEnable(0x809E);
    }

    pub fn testBlade(r: *Renderer, dir: []const u8) void {
        var a: [512]u8 = undefined;
        var b: [512]u8 = undefined;
        const v = std.fmt.bufPrintSentinel(&a, "{s}/grass.vs", .{dir}, 0) catch return;
        const f = std.fmt.bufPrintSentinel(&b, "{s}/grass.fs", .{dir}, 0) catch return;
        const sh = rl.LoadShader(v, f);

        if (sh.id == rlgl.rlGetShaderIdDefault()) return;

        r.scenery.leaf_programs[4] = instProgram(sh);
        r.scenery.leaf_locs[4] = locsFor(r.scenery.leaf_programs[4].shader);
        r.leaf_bound[4] = null;
    }

    pub fn floraOff(r: *Renderer) void {
        r.flora = false;
        r.flora_card = null;
        rlgl.rlDrawRenderBatchActive();
        glDisable(0x809E);
    }

    pub fn floraCard(r: *Renderer, span: ?[4]f32) void {
        r.flora_card = span;
    }

    fn floraShader(r: *Renderer, cutout: bool) ?rl.Shader {
        const kind: usize = if (r.flora_blade) 4 else if (r.flora_card != null) 3 else if (cutout) 2 else 5;
        const fit = r.floraFit(kind);
        const program = if (fit) |f| f.program.? else r.scenery.leaf_programs[kind];
        const sh = program.shader;

        if (sh.id == rlgl.rlGetShaderIdDefault()) return null;

        const cache = if (fit) |f| &f.bound else &r.leaf_bound[kind];
        const v = r.inst_vals;

        if (cache.* == null) r.setInstanceLighting(sh, if (fit) |f| f.locs else r.scenery.leaf_locs[kind]);

        rlgl.rlEnableShader(sh.id);
        for (program.locs, v) |location, x| litUniform(location, &x, rl.SHADER_UNIFORM_FLOAT);
        cache.* = v;

        if (r.flora_blade) {
            litUniform(rl.GetShaderLocation(sh, "bladePick"), &r.blade_pick, rl.SHADER_UNIFORM_VEC4);
            litUniform(rl.GetShaderLocation(sh, "bladeKeep"), &r.blade_keep, rl.SHADER_UNIFORM_VEC4);
            litUniform(rl.GetShaderLocation(sh, "bladeLook"), &r.blade_look, rl.SHADER_UNIFORM_VEC4);
            litUniform(rl.GetShaderLocation(sh, "bladeTone"), &r.blade_tone, rl.SHADER_UNIFORM_VEC3);

            return sh;
        }

        const near = 1 / r.flora_zoom;

        litUniform(rl.GetShaderLocation(sh, "floraLay"), &r.flora_lay, rl.SHADER_UNIFORM_FLOAT);
        litUniform(rl.GetShaderLocation(sh, "floraZoom"), &near, rl.SHADER_UNIFORM_FLOAT);

        if (r.flora_card) |span| {
            const frames: f32 = 8;

            litUniform(rl.GetShaderLocation(sh, "cardSpan"), &span, rl.SHADER_UNIFORM_VEC4);
            litUniform(rl.GetShaderLocation(sh, "cardFrames"), &frames, rl.SHADER_UNIFORM_FLOAT);
        }

        return sh;
    }

    fn leafShader(r: *Renderer, material: rl.Material, covered: bool, cutout: bool) ?rl.Shader {
        const v = r.inst_vals;
        const mode = r.staticMode();
        const soft = assets.mobile and mode == 3;
        const half = r.scenery.soft;

        if (v[0] <= 0 or (v[3] > 0.5 and v[3] < 2.5) or v[7] != 0 or v[8] != 0.9 or v[9] != 0 or (mode > 1.5 and !soft)) return null;

        const has_normal = material.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture.id != 0;
        const pass: usize = @intFromBool(covered);
        const flat = assets.mobile and !has_normal;
        const use_bake = assets.mobile and race_leaf_diffuse and ((cutout and shared.terrain.current == .forest_race) or bigground.active());
        const unlayered = assets.mobile and covered and !use_bake and material.params[unlayered_material_param] == 1;
        const lean = use_bake and cutout and lean_leaf and bigground.active();
        const base: usize = if (lean) leaf_lean + @intFromBool(covered or r.leaf_solid) else if (unlayered) (if (flat) leaf_plain_flat else leaf_plain) else pass + @as(usize, if (use_bake) 4 else if (flat) 2 else 0);
        const kind = base + @as(usize, if (half) leaf_variants else 0);
        const program = r.scenery.leaf_programs[kind];
        const sh = program.shader;

        if (sh.id == rlgl.rlGetShaderIdDefault()) return null;

        const cache = &r.leaf_bound[kind];

        if (cache.*) |bound| {
            if (std.mem.eql(f32, &bound, &v)) return sh;
        } else r.setInstanceLighting(sh, r.scenery.leaf_locs[kind]);

        rlgl.rlEnableShader(sh.id);
        for (program.locs, v) |location, x| litUniform(location, &x, rl.SHADER_UNIFORM_FLOAT);
        cache.* = v;

        return sh;
    }

    fn propShader(r: *Renderer, material: rl.Material, two_sided: bool, sediment: bool, fading: bool, single: bool) ?rl.Shader {
        const v = r.inst_vals;
        const mode = r.staticMode();
        const soft = assets.mobile and mode == 3;
        const half = r.scenery.soft;

        if (v[7] != 0 or v[8] != 0.9 or v[9] != 0 or (mode > 1.5 and !soft)) return null;
        if (sediment and (!assets.mobile or r.frontier_bank.id == 0 or v[0] != 0 or material.params[sediment_material_param] < 1.5)) return null;

        const architecture = v[3] > 0.5 and v[3] <= 2.5;

        if (!fading and architecture and (!assets.mobile or v[0] != 0)) return null;

        const has_normal = material.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture.id != 0;
        // The vertex lighting path also applies to unlayered, stationary
        // opaque props. Exclude wind, cutouts, normal maps and terrain contacts.
        const flat_wall = assets.mobile and v[0] == 0 and !has_normal and !two_sided and
            (combatMap() or shared.terrain.current == .forest_race or shared.terrain.current == .desert_race) and (architecture or v[3] == 0);
        // The existing flat shader has no normal lookup or wind branch.
        const flat = assets.mobile and !has_normal and v[0] == 0;
        const base: usize = if (fading) (if (flat) 7 else 6) else if (sediment) (if (has_normal) 4 else 5) else if (flat_wall) 3 else if (flat) 2 else if (architecture) 1 else 0;
        const unlayered = assets.mobile and (base == 1 or base == 3) and material.params[unlayered_material_param] == 1;
        const variant: usize = if (unlayered) (if (base == 3) wall_plain else prop_plain) else base;
        var kind = variant + @as(usize, if (half) prop_variants else 0);
        if (assets.mobile and single and variant == 3) {
            const candidate: usize = wall_single + @as(usize, if (half) prop_variants else 0);
            const wall = r.scenery.prop_programs[candidate].shader;
            if (wall.id != 0 and wall.id != rlgl.rlGetShaderIdDefault() and
                wall.locs[@intCast(rl.SHADER_LOC_MATRIX_MODEL)] >= 0 and
                wall.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] < 0) kind = candidate;
        }
        const program = r.scenery.prop_programs[kind];
        const sh = program.shader;

        if (sh.id == rlgl.rlGetShaderIdDefault()) return null;

        if (assets.mobile and base != 1 and !unlayered) {
            if (has_normal != r.scenery.prop_normal[kind]) {
                const on: c_int = @intFromBool(has_normal);

                rl.SetShaderValue(sh, r.scenery.prop_locs[kind].has_normal_map, &on, rl.SHADER_UNIFORM_INT);
                r.scenery.prop_normal[kind] = has_normal;
            }
        }

        if (r.prop_bound[kind]) |bound| {
            if (std.mem.eql(f32, &bound, &v)) return sh;
        } else r.setInstanceLighting(sh, r.scenery.prop_locs[kind]);

        rlgl.rlEnableShader(sh.id);
        for (program.locs, v) |location, x| litUniform(location, &x, rl.SHADER_UNIFORM_FLOAT);
        r.prop_bound[kind] = v;

        return sh;
    }

    pub const PropSurface = enum { all, opaque_mesh, cutout };

    fn cutoutMaterial(material: rl.Material, two_sided: bool) bool {
        const t = material.maps[@intCast(rl.MATERIAL_MAP_DIFFUSE)].texture;
        const alpha = t.format == rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 or t.format == rl.PIXELFORMAT_COMPRESSED_ETC2_EAC_RGBA;
        return two_sided and alpha and t.id != rlgl.rlGetTextureIdDefault();
    }

    fn instShader(r: *Renderer, material: rl.Material, two_sided: bool, fading: bool, single: bool) rl.Shader {
        if (r.phase == .shadow) {
            if (cast_open) castAll();

            return r.depth_inst;
        }

        const cutout = cutoutMaterial(material, two_sided);
        if (!assets.mobile and r.flora) {
            if (r.floraShader(cutout)) |leaf| return leaf;
        }
        const equal = cutout and r.equal_cut;
        // Solid moving vegetation uses the same wind lighting as leaves.
        // Only real cutouts may use the race diffuse approximation.
        if (cutout or (assets.mobile and r.inst_vals[0] > 0)) {
            if (r.leafShader(material, if (cutout) equal else !fading, cutout)) |leaf| return leaf;
        }

        const is_opaque = !cutout and !fading;
        const sediment = is_opaque and shared.terrain.current == .desert_race and material.params[sediment_material_param] > 0.5 and frontier_contact_ready;
        if (!cutout and (assets.mobile or !fading)) {
            if (r.propShader(material, two_sided, sediment, fading, single)) |lean| return lean;
        }

        if ((is_opaque and !sediment) or equal) {
            if (r.kindShader(material, equal)) |kind| return kind;
        }

        const sh = if (equal) r.lit_inst_eq else if (cutout or fading) r.lit_inst_cut else r.lit_inst;

        if (assets.mobile) {
            const bound = &r.inst_normal[if (equal) 2 else @intFromBool(cutout or fading)];
            const has_normal = material.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture.id != 0;
            if (has_normal != bound.*) {
                const locs = if (equal) r.eq_locs else if (cutout or fading) r.cut_locs else r.inst_locs;
                const on: c_int = @intFromBool(has_normal);
                rl.SetShaderValue(sh, locs.has_normal_map, &on, rl.SHADER_UNIFORM_INT);
                bound.* = has_normal;
            }
        }

        if (is_opaque) {
            if (sediment != r.inst_sediment) {
                const use: c_int = @intFromBool(sediment);
                rl.SetShaderValue(sh, r.inst_locs.sediment_contact, &use, rl.SHADER_UNIFORM_INT);
                r.inst_sediment = sediment;
            }
            return sh;
        }
        const cache = if (equal) &r.eq_inst_bound else &r.cut_inst_bound;

        if (cache.*) |bound| {
            if (std.mem.eql(f32, &bound, &r.inst_vals)) return sh;
        }

        rlgl.rlEnableShader(sh.id);
        for (if (equal) r.eq_inst_locs else r.cut_inst_locs, r.inst_vals) |location, v| litUniform(location, &v, rl.SHADER_UNIFORM_FLOAT);
        cache.* = r.inst_vals;
        return sh;
    }

    pub fn drawInstanced(r: *Renderer, model: rl.Model, transforms: []const rl.Matrix, two_sided: bool) void {
        if (r.skip or transforms.len == 0) return;

        if (two_sided) rlgl.rlDisableBackfaceCulling();

        var i: usize = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];

            material.shader = r.instShader(material, two_sided, false, false);
            drawMeshBatch(model.meshes[i], material, transforms);
        }

        if (two_sided) rlgl.rlEnableBackfaceCulling();
    }

    pub fn drawStaticRange(r: *Renderer, model: rl.Model, vbo: c_uint, start: usize, count: usize, two_sided: bool, surface_filter: PropSurface) void {
        r.drawPropRange(model, vbo, start, count, two_sided, surface_filter, false, null);
    }

    pub fn drawPropRange(r: *Renderer, model: rl.Model, vbo: c_uint, start: usize, count: usize, two_sided: bool, surface_filter: PropSurface, fading: bool, single: ?*const [16]f32) void {
        if (r.skip or count == 0 or vbo == 0) return;

        if (two_sided) rlgl.rlDisableBackfaceCulling();

        var i: usize = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];
            if (surface_filter != .all and cutoutMaterial(material, two_sided) != (surface_filter == .cutout)) continue;

            const solid_shell = two_sided and material.params[one_sided_material_param] == 1;
            if (solid_shell) rlgl.rlEnableBackfaceCulling();
            material.shader = r.instShader(material, two_sided and !solid_shell, fading, single != null and count == 1);
            if (r.grass_contact[3] > 0) r.bindGrassContact(material.shader);
            drawFromStream(model.meshes[i], material, vbo, start * 64, count, single);
            if (solid_shell) rlgl.rlDisableBackfaceCulling();
        }

        if (two_sided) rlgl.rlEnableBackfaceCulling();
    }

    pub fn prepassRange(r: *Renderer, model: rl.Model, vbo: c_uint, start: usize, count: usize, amount: f32, only_cutout: bool, fading: bool) void {
        if (r.skip or count == 0 or vbo == 0) return;

        const sh = r.prepass_inst[@intFromBool(fading)];
        const sway = r.prepass_sway[@intFromBool(fading)];

        rlgl.rlEnableShader(sh.id);
        const boosted = amount * sway_boost;
        const time: f32 = clock orelse @floatCast(rl.GetTime());

        litUniform(sway[0], &boosted, rl.SHADER_UNIFORM_FLOAT);
        litUniform(sway[1], &time, rl.SHADER_UNIFORM_FLOAT);

        var i: usize = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];
            if (only_cutout and !cutoutMaterial(material, true)) continue;

            material.shader = sh;
            drawFromBuffer(model.meshes[i], material, vbo, start * 64, count);
        }
    }

    pub fn drawStatic(r: *Renderer, model: rl.Model, vbo: c_uint, count: usize, two_sided: bool) void {
        if (r.skip or count == 0 or vbo == 0) return;

        if (two_sided) rlgl.rlDisableBackfaceCulling();

        var i: usize = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];

            material.shader = r.instShader(material, two_sided, false, false);
            drawFromBuffer(model.meshes[i], material, vbo, 0, count);
        }

        if (two_sided) rlgl.rlEnableBackfaceCulling();
    }

    // drawChunks submits world-space VAOs with identity transforms and only
    // the default diffuse texture, baked light and optional ground code.
    // Reuse camera uniforms and bindings within this one pass only.
    const WorldBatch = struct {
        active: bool = false,
        programs: [24]c_uint = @splat(0),
        count: usize = 0,
        textures: [3]c_uint = @splat(0),
    };

    pub fn beginWorldBatch(r: *Renderer) void {
        if (!assets.mobile or r.phase != .main or rlgl.rlIsStereoRenderEnabled()) return;
        if (!combatMap() and !@import("race.zig").isRaceMap(shared.terrain.current)) return;
        r.world_batch = .{ .active = true };
    }

    pub fn endWorldBatch(r: *Renderer) void {
        if (!r.world_batch.active) return;
        r.world_batch.active = false;
        rlgl.rlDisableVertexArray();
        inline for (.{ 0, ground_lit_slot, ground_code_slot }, 0..) |slot, i| {
            if (r.world_batch.textures[i] != 0) {
                rlgl.rlActiveTextureSlot(slot);
                rlgl.rlDisableTexture();
            }
        }
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlDisableShader();
    }

    fn submitChunk(r: *Renderer, m: rl.Mesh, material: rl.Material, transform: rl.Matrix) void {
        r.submitRuns(m, material, transform, &.{.{ 0, m.triangleCount * 3 }});
    }

    fn submitRuns(r: *Renderer, m: rl.Mesh, material: rl.Material, transform: rl.Matrix, runs: []const [2]c_int) void {
        const sh = material.shader;
        const batch = &r.world_batch;

        if (!batch.active) {
            if (runs.len == 1 and runs[0][1] == m.triangleCount * 3) return rl.DrawMesh(m, material, transform);

            batch.* = .{ .active = true };
            r.submitRuns(m, material, transform, runs);
            r.endWorldBatch();

            return;
        }

        if (m.vaoId == 0 or sh.id == 0 or sh.id == rlgl.rlGetShaderIdDefault() or batch.count == batch.programs.len) {
            r.endWorldBatch();
            return rl.DrawMesh(m, material, transform);
        }

        rlgl.rlEnableShader(sh.id);
        if (std.mem.indexOfScalar(c_uint, batch.programs[0..batch.count], sh.id) == null) {
            batch.programs[batch.count] = sh.id;
            batch.count += 1;
            const view = rlgl.rlGetMatrixModelview();
            const proj = rlgl.rlGetMatrixProjection();
            const world = asMat(rm.Matrix, rlgl.rlGetMatrixTransform());
            const mvp = rm.MatrixMultiply(rm.MatrixMultiply(world, asMat(rm.Matrix, view)), asMat(rm.Matrix, proj));
            const loc = sh.locs;
            rlgl.rlSetUniformMatrix(loc[rl.SHADER_LOC_MATRIX_MVP], asMat(rlgl.Matrix, mvp));
            if (loc[rl.SHADER_LOC_MATRIX_MODEL] >= 0) rlgl.rlSetUniformMatrix(loc[rl.SHADER_LOC_MATRIX_MODEL], asMat(rlgl.Matrix, world));
            if (loc[rl.SHADER_LOC_MATRIX_NORMAL] >= 0) rlgl.rlSetUniformMatrix(loc[rl.SHADER_LOC_MATRIX_NORMAL], asMat(rlgl.Matrix, rm.MatrixTranspose(rm.MatrixInvert(world))));
            if (loc[rl.SHADER_LOC_MATRIX_VIEW] >= 0) rlgl.rlSetUniformMatrix(loc[rl.SHADER_LOC_MATRIX_VIEW], view);
            if (loc[rl.SHADER_LOC_MATRIX_PROJECTION] >= 0) rlgl.rlSetUniformMatrix(loc[rl.SHADER_LOC_MATRIX_PROJECTION], proj);
            if (loc[rl.SHADER_LOC_COLOR_DIFFUSE] >= 0) {
                const color = rl.ColorNormalize(material.maps[0].color);
                rlgl.rlSetUniform(loc[rl.SHADER_LOC_COLOR_DIFFUSE], &color, rl.SHADER_UNIFORM_VEC4, 1);
            }
        }
        inline for (.{ 0, ground_lit_slot, ground_code_slot }, 0..) |slot, i| {
            const id = material.maps[slot].texture.id;
            if (batch.textures[i] != id) {
                rlgl.rlActiveTextureSlot(slot);
                if (id != 0) rlgl.rlEnableTexture(id) else rlgl.rlDisableTexture();
                batch.textures[i] = id;
            }
        }
        _ = rlgl.rlEnableVertexArray(m.vaoId);

        for (runs) |run| {
            if (m.indices != null) rlgl.rlDrawVertexArrayElements(run[0], run[1], null) else rlgl.rlDrawVertexArray(run[0], run[1]);
        }
    }

    pub fn draw(r: *Renderer, m: rl.Mesh, transform: rl.Matrix, cast: bool) void {
        if (r.skip) return;

        if (r.phase == .shadow) {
            if (!cast) return;

            castMesh(m, transform);
            tally(m, 1);
            rl.DrawMesh(m, r.depth_material, transform);

            return;
        }

        tally(m, 1);
        if (r.person_hide > 0) return rl.DrawMesh(m, r.lit_material, transform);
        r.submitChunk(m, r.solid_material, transform);
    }

    fn surfaceFilterMatches(r: *const Renderer, soft: bool) bool {
        const mode = r.staticMode();
        return mode == 0 or (if (soft) mode == 3 else mode == 1);
    }

    fn chunkLightingReady(r: *const Renderer, soft: bool) bool {
        return r.ground_detail.id != 0 and r.ground_map.id != 0 and r.ground_xf[2] >= 0.5 and
            r.staticMode() == @as(f32, if (soft) 3 else 1);
    }

    // Called only for eligible, world-space chunk meshes. Never reject the
    // draw. Any uncertain boundary uses the original shadow comparisons.
    pub fn drawStaticChunk(r: *Renderer, m: rl.Mesh, bounds: rl.BoundingBox) bool {
        const program = r.static_chunk orelse return false;
        const surface = r.surface orelse return false;
        if (!r.static_chunk_ready or r.skip or r.phase != .main or surface.roughness != 1 or surface.metallic != 0) return false;
        // Bound the vertex normal offsets in setLit and dynBias, rounding up
        // from 1.2 + 2.5 and 1.5 + 3.0 texels respectively.
        const texel = dyn_span / @as(f32, @floatFromInt(dyn_res));
        if (!@import("shadowbounds.zig").staticOnly(bounds, r.light_vp, r.dyn_vp, r.dyn_on, 4 * r.static_metres, 5 * texel)) return false;
        var material = r.solid_material;
        material.shader = program.shader;
        tally(m, 1);
        r.submitChunk(m, material, @import("mesh.zig").identity);
        return true;
    }

    fn loadOpenRoad(r: *Renderer, flags: []const u8) void {
        var buf: [896]u8 = undefined;
        const sh = mapShader(lit_rigid_vs, lit_fs_road_baked, std.fmt.bufPrint(&buf, "{s}#define OPEN_ASPHALT\n", .{flags}) catch unreachable);

        if (sh.id == 0) return;

        attachSky(sh);
        sendRoadSky(r, sh);
        r.road_open = .{ .shader = sh, .locs = locsFor(sh) };
    }

    fn sendRoadSky(r: *Renderer, sh: rl.Shader) void {
        const irr = r.lightingParams().irradiance;
        var fill: [3]f32 = undefined;

        for (&fill, 0..) |*v, i| {
            const up = irr[0][i] + irr[2][i] + 2 * irr[7][i];

            v.* = std.math.pow(f32, @max(up * 0.8, 0), 1.0 / 2.2);
        }

        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "roadSky"), &fill, rl.SHADER_UNIFORM_VEC3);
    }

    // Keep the receiver separate until the complete texture is available.
    // The general surface path stays usable if the bake fails or is skipped.
    pub fn beginRoadBake(r: *Renderer) ?Road {
        const receiver = r.road_surface orelse return null;
        if (!receiver.runtime or receiver.lightmap.id != 0) return null;

        var buf: [768]u8 = undefined;
        const defines = mapDefines(&buf, if (softShadows()) "#define SOFT_STATIC\n" else "") orelse return null;
        const sh = mapShader(lit_rigid_vs, lit_fs_road_bake, defines);
        if (sh.id == 0) return null;
        attachSky(sh);
        r.road_surface = .{ .shader = sh, .locs = locsFor(sh), .baking = true };
        return receiver;
    }

    pub fn endRoadBake(r: *Renderer, receiver: Road, texture: rl.Texture2D) void {
        rl.UnloadShader(r.road_surface.?.shader);
        r.road_surface = receiver;
        r.road_surface.?.lightmap = texture;
    }

    pub fn drawRoadSurface(r: *Renderer, m: rl.Mesh, transform: rl.Matrix, cast: bool, box: ?rl.BoundingBox) void {
        if (r.skip) return;
        const road = r.road_surface orelse return r.draw(m, transform, cast);
        if (road.runtime and road.lightmap.id == 0) return r.draw(m, transform, cast);
        const surface = r.surface orelse return r.draw(m, transform, cast);
        if (assets.mobile and combatMap() and !r.chunkLightingReady(road.soft)) return r.draw(m, transform, cast);
        if (r.phase == .shadow or (!road.baking and (surface.roughness != 1 or surface.metallic != 0 or (road.lightmap.id == 0 and !r.surfaceFilterMatches(road.soft)))))
            return r.draw(m, transform, cast);

        var material = r.solid_material;
        material.shader = if (r.road_open != null and road.lightmap.id != 0 and openAsphalt(box)) r.road_open.?.shader else road.shader;
        const map = &material.maps[@intCast(ground_lit_slot)].texture;
        const old = map.*;

        // A baked road needs the lightmap slot, but no longer samples skyVol.
        const code = &material.maps[ground_code_slot].texture;
        const old_code = code.*;
        if (road.lightmap.id != 0) {
            map.* = road.lightmap;
            code.* = r.rain_film;
        }
        defer map.* = old;
        defer code.* = old_code;
        tally(m, 1);
        r.submitChunk(m, material, transform);
    }

    fn openAsphalt(at: ?rl.BoundingBox) bool {
        const box = at orelse return false;
        const tunnel = box.max.x > 315 and box.min.x < 345 and box.max.z > -145 and box.min.z < 145;
        const quay = box.max.x > -96 and box.min.x < 176 and box.max.z > -246 and box.min.z < -224;

        return !tunnel and !quay;
    }

    pub fn drawRoadside(r: *Renderer, m: rl.Mesh, transform: rl.Matrix, cast: bool) void {
        if (r.skip) return;
        const program = r.roadside orelse return r.draw(m, transform, cast);
        const surface = r.surface orelse return r.draw(m, transform, cast);
        if (r.phase != .main or surface.roughness != 1 or surface.metallic != 0 or !r.chunkLightingReady(program.soft))
            return r.draw(m, transform, cast);
        var material = r.solid_material;
        material.shader = program.shader;
        tally(m, 1);
        r.submitChunk(m, material, transform);
    }

    pub fn bakingRoad(r: *const Renderer) bool {
        return if (r.road_surface) |road| road.baking else false;
    }

    pub fn useGroundLit(r: *Renderer, color: rl.Texture2D, code: rl.Texture2D, expanded: bool) void {
        // Red or alpha selects the classifier. Green carries the chroma correction.
        const pick: [4]f32 = if (color.id != code.id) .{ 1, if (expanded) 2.0 / 3.0 else 0, groundbake.warmth(), 0 } else .{ 0, 0, 0, 1 };

        r.ground_color = color;
        r.ground_code = code;
        r.blade_pick = pick;
        if (!assets.mobile and color.mipmaps > 1) mips.exact(color);
        if (terrainlib.even[3] > 0.5) {
            for ([_]usize{ frontier_baked_terrain, frontier_baked_detail_terrain }) |k| {
                r.terrain_material[k].maps[@intCast(ground_lit_slot)].texture = color;
                r.terrain_material[k].maps[ground_code_slot].texture = r.rain_film;
            }
        } else {
            for ([_]usize{ baked_terrain, dry_baked_terrain, open_baked_terrain, open_dry_baked_terrain, page_terrain }) |k| {
                rl.SetShaderValue(r.lit_terrain[k], r.terrain_locs[k].code_pick, &pick, rl.SHADER_UNIFORM_VEC4);
                r.terrain_material[k].maps[@intCast(ground_lit_slot)].texture = color;
                // Runtime classification is in groundLit.a, leaving the code
                // sampler free for the film. A generic fallback still needs code.
                const film = r.rain_film.id != 0 and !r.ground_plain and r.lit_terrain[k].id != r.terrain_generic[k].id;
                r.terrain_material[k].maps[@intCast(ground_code_slot)].texture = if (film) r.rain_film else code;
            }
        }

        r.ground_bake = .baked;
        if (!assets.mobile) groundpages.drop();
        if (shared.terrain.current == .alpine and !assets.mobile and !strain.weak and color.id != 0) snowbake.make(color.id, r.ground_xf, r.sun_light) else snowbake.drop();
    }

    pub fn dropGround(r: *Renderer) void {
        if (!assets.mobile) snowbake.drop();
        // Runtime bakes store the classifier in the color texture's alpha.
        if (r.ground_code.id != 0 and r.ground_code.id != r.ground_color.id) rl.UnloadTexture(r.ground_code);
        if (r.ground_color.id != 0) rl.UnloadTexture(r.ground_color);

        r.ground_color = std.mem.zeroes(rl.Texture2D);
        r.ground_code = std.mem.zeroes(rl.Texture2D);
        r.ground_bake = .off;
        if (!assets.mobile) groundpages.drop();
    }

    fn terrainIndex(r: *const Renderer, below: bool, wet: bool) usize {
        if (terrainlib.even[3] > 0.5) return if (r.ground_bake == .baking) frontier_baking_terrain else frontier_terrain;

        const lean = terrainLean();
        const plain: usize = @as(usize, @intFromBool(below)) + @as(usize, if (lean) 3 else 0);

        return switch (r.ground_bake) {
            .off => plain,
            .baking => plain + @as(usize, if (lean) 2 else 8),
            .baked => if (below and wet) baked_terrain else dry_baked_terrain,
        };
    }

    pub fn canPage(r: *const Renderer) bool {
        return r.ground_bake == .baked and r.lit_terrain[page_terrain].id != r.terrain_generic[page_terrain].id;
    }

    pub fn drawPage(r: *Renderer, m: rl.Mesh, distance: f32) void {
        const sh = r.lit_terrain[page_terrain];

        rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "pageDistance"), &distance, rl.SHADER_UNIFORM_FLOAT);
        rl.DrawMesh(m, r.terrain_material[page_terrain], @import("mesh.zig").identity);
    }

    fn openProgram(r: *const Renderer, k: usize) usize {
        const open = openTerrain(k);

        return if (r.lit_terrain[open].id != r.terrain_generic[open].id) open else k;
    }

    fn frontierProgram(r: *const Renderer, outside_study: bool) usize {
        const slot = frontier_outside_terrain;

        return if (outside_study and r.lit_terrain[slot].id != r.terrain_generic[slot].id) slot else frontier_terrain;
    }

    pub fn canBakeFrontier(r: *const Renderer, offline: bool) bool {
        const slot = if (offline) frontier_baking_terrain else frontier_baked_terrain;
        return r.lit_terrain[slot].id != r.terrain_generic[slot].id;
    }

    fn frontierDetailProgram(r: *const Renderer) ?usize {
        const slot = frontier_baked_detail_terrain;

        return if (r.lit_terrain[slot].id != r.terrain_generic[slot].id) slot else null;
    }

    pub fn drawOpenSea(r: *Renderer, m: rl.Mesh, transform: rl.Matrix) void {
        if (r.skip or r.phase == .shadow) return;
        if (r.lit_terrain[open_sea].id == r.terrain_generic[open_sea].id) return r.draw(m, transform, false);

        if (r.seaUniform(true)) |v| rl.SetShaderValue(r.lit_terrain[open_sea], r.terrain_locs[open_sea].sea, &v, rl.SHADER_UNIFORM_VEC4);
        if (deepwater.on()) deepwater.send(r.lit_terrain[open_sea], viewProjectionGl());

        tally(m, 1);
        deepwater.note(m, transform);
        rl.DrawMesh(m, r.terrain_material[open_sea], transform);
    }

    pub fn captureSea(r: *const Renderer) void {
        if (r.lit_terrain[open_sea].id == r.terrain_generic[open_sea].id) return deepwater.drop();

        deepwater.capture(r.terrain_material[open_sea]);
    }

    pub fn crustSkin(r: *Renderer, t: rl.Texture2D) void {
        r.terrain_material[molten].maps[@intCast(rl.MATERIAL_MAP_ALBEDO)].texture = t;
    }

    pub fn drawMolten(r: *Renderer, m: rl.Mesh, transform: rl.Matrix) void {
        if (r.skip or r.phase == .shadow or r.lit_terrain[molten].id == r.terrain_generic[molten].id) return;
        if (r.seaUniform(true)) |v| rl.SetShaderValue(r.lit_terrain[molten], r.terrain_locs[molten].sea, &v, rl.SHADER_UNIFORM_VEC4);

        tally(m, 1);
        rl.DrawMesh(m, r.terrain_material[molten], transform);
    }

    pub fn drawTerrain(r: *Renderer, m: rl.Mesh, transform: rl.Matrix, cast: bool, floor: f32, wet: bool, outside_study: bool, distant: bool, shaded: bool) void {
        if (r.skip or r.phase == .shadow) return r.draw(m, transform, cast);

        const whole = [_][2]c_int{.{ 0, m.triangleCount * 3 }};
        const parts = if (shaded and cast_split > 0 and r.ground_bake == .baked) CastRuns.find(m) else null;

        if (parts) |runs| {
            var open: [CastRuns.max + 1][2]c_int = undefined;

            r.drawGround(m, transform, floor, wet, outside_study, distant, false, runs.rest(whole[0][1], &open));
            if (runs.n > 0 and !cast_view) r.drawGround(m, transform, floor, wet, outside_study, distant, true, runs.at[0..runs.n]);

            return;
        }

        if (!(shaded and cast_view)) r.drawGround(m, transform, floor, wet, outside_study, distant, shaded, &whole);
    }

    fn drawGround(r: *Renderer, m: rl.Mesh, transform: rl.Matrix, floor: f32, wet: bool, outside_study: bool, distant: bool, shaded: bool, runs: []const [2]c_int) void {
        if (runs.len == 0) return;

        const below = if (shared.terrain.sea()) |s| floor < s.top else false;
        const program = r.terrainIndex(below, wet);
        const k = if (program != frontier_terrain)
            if (shaded) program else r.openProgram(program)
        else if (r.ground_bake != .baked)
            r.frontierProgram(outside_study)
        else if (distant)
            frontier_baked_terrain
        else
            r.frontierDetailProgram() orelse r.frontierProgram(outside_study);
        if (k == baked_terrain or k == dry_baked_terrain or k == open_baked_terrain or k == open_dry_baked_terrain)
            std.debug.assert((r.surface orelse Surface{}).roughness == 1);
        const sh = r.lit_terrain[k];

        if (assets.mobile and sh.id == r.terrain_generic[k].id) r.terrain_wanted = true;

        const locs = &r.terrain_locs[k];
        var surface = r.terrain_surface[k] orelse Surface{ .roughness = -1, .metallic = -1 };

        materialSurface(sh, locs, &surface, r.surface orelse Surface{});
        r.terrain_surface[k] = surface;

        if (locs.sea >= 0 and r.terrain_wet[k] != wet) {
            if (r.seaUniform(wet)) |v| rl.SetShaderValue(sh, locs.sea, &v, rl.SHADER_UNIFORM_VEC4);
            r.terrain_wet[k] = wet;
        }

        for (runs) |run| draw_tris += @intCast(@divTrunc(run[1], 3));

        draw_calls += runs.len;
        r.submitRuns(m, r.terrain_material[k], transform, runs);
    }

    pub fn enableSkinning(r: *Renderer, model: *rl.Model) void {
        skinned_loc = .{ rl.GetShaderLocation(r.lit, "skinned"), rl.GetShaderLocation(r.lit_open, "skinned") };
        bones_loc = .{ rl.GetShaderLocation(r.lit, "boneMatrices"), rl.GetShaderLocation(r.lit_open, "boneMatrices") };

        for ([2]rl.Shader{ r.lit, r.lit_open }) |sh| {
            sh.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEIDS)] = rl.GetShaderLocationAttrib(sh, "vertexBoneIndices");
            sh.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEWEIGHTS)] = rl.GetShaderLocationAttrib(sh, "vertexBoneWeights");
        }

        r.lit_material.shader = r.lit;

        for (model.materials[0..@intCast(model.materialCount)]) |*m| m.shader = r.lit;
    }

    pub fn drawSky(r: *Renderer) void {
        if (r.phase == .shadow) return;

        rlgl.rlDisableBackfaceCulling();
        rlgl.rlDisableDepthMask();
        tally(r.sky_mesh, 1);
        // The material map array is shared with the retained menu renderer.
        const albedo = &r.sky_material.maps[rl.MATERIAL_MAP_ALBEDO].texture;
        const saved = albedo.*;
        if (r.night_field.id != 0) albedo.* = r.night_field;
        rl.DrawMesh(r.sky_mesh, r.sky_material, r.sky_at);
        albedo.* = saved;
        if (r.environment.curtain > 0) aurora.draw(r.sky_at, r.sky_sun, r.sky_clock);
        if (!assets.mobile) peaks.draw();
        rlgl.rlEnableDepthMask();
        rlgl.rlEnableBackfaceCulling();
    }

    fn litPair(r: *Renderer, comptime field: []const u8, value: *const anyopaque, kind: c_int) void {
        rl.SetShaderValue(r.lit, @field(r.locs, field), value, kind);
        rl.SetShaderValue(r.lit_open, @field(r.open_locs, field), value, kind);
    }

    pub fn readyVeil(r: *Renderer) *Veil {
        const mode = r.scenery.mode;

        const kept: ?rl.Material = if (r.veil) |old| old.material else null;

        if (r.veil) |old| {
            if (old.mode != mode) {
                rl.UnloadShader(old.shader);
                r.veil = null;
            }
        }

        if (r.veil == null) {
            const sh = if (assets.mobile) sceneShader(lean_veil_vs, lean_veil_fs, mode) else fastShader(veil_vs, veil_fs);

            attachSky(sh);

            var material = kept orelse rl.LoadMaterialDefault();

            material.shader = sh;
            r.veil = .{
                .mode = mode,
                .shader = sh,
                .locs = locsFor(sh),
                .material = material,
                .eye = rl.GetShaderLocation(sh, "veilEye"),
                .wind = rl.GetShaderLocation(sh, "veilWind"),
                .hit = rl.GetShaderLocation(sh, "veilHit"),
                .burn = rl.GetShaderLocation(sh, "veilBurn"),
                .across = rl.GetShaderLocation(sh, "veilAcross"),
                .along = rl.GetShaderLocation(sh, "veilAlong"),
            };
        }

        return &r.veil.?;
    }

    pub fn drawVeil(r: *Renderer, m: rl.Mesh, tex: rl.Texture2D, motion: VeilMotion) void {
        if (r.skip or r.phase == .shadow) return;

        const lighting = if (r.inst_lighting) |*l| l else return;
        const v = r.readyVeil();

        rlgl.rlDrawRenderBatchActive();
        r.setLit(v.shader, v.locs, lighting.view, lighting.sun, lighting.texel, &lighting.params);
        litUniform(v.eye, &lighting.view, rl.SHADER_UNIFORM_VEC3);
        litUniform(v.wind, &motion.wind, rl.SHADER_UNIFORM_VEC4);
        litUniform(v.hit, &motion.hit, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValueV(v.shader, v.burn, &motion.burns, rl.SHADER_UNIFORM_VEC4, 3);
        litUniform(v.across, &motion.across, rl.SHADER_UNIFORM_VEC3);
        litUniform(v.along, &motion.along, rl.SHADER_UNIFORM_VEC3);
        v.material.maps[0].texture = tex;
        rlgl.rlEnableBackfaceCulling();
        tally(m, 1);
        rl.DrawMesh(m, v.material, @import("mesh.zig").identity);
        rlgl.rlDisableBackfaceCulling();
    }

    pub fn drawPainted(r: *Renderer, m: rl.Mesh, tex: rl.Texture2D) void {
        if (r.skip or r.phase == .shadow) return;

        var material = r.readyVeil().material;

        material.shader = r.lit_open;
        material.maps[0].texture = tex;
        tally(m, 1);
        rl.DrawMesh(m, material, @import("mesh.zig").identity);
    }

    pub fn litFor(r: *const Renderer, material: rl.Material) rl.Shader {
        if (material.maps[0].color.a < 255) return r.lit;

        return switch (material.maps[0].texture.format) {
            rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8,
            rl.PIXELFORMAT_UNCOMPRESSED_R5G6B5,
            rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE,
            rl.PIXELFORMAT_COMPRESSED_ETC1_RGB,
            rl.PIXELFORMAT_COMPRESSED_ETC2_RGB,
            rl.PIXELFORMAT_COMPRESSED_DXT1_RGB,
            => r.lit_open,
            else => if (material.maps[0].texture.id == rlgl.rlGetTextureIdDefault() or material.maps[0].texture.id == 0) r.lit_open else r.lit,
        };
    }

    pub fn setParts(r: *Renderer, sh: rl.Shader, mask: ?rl.Texture2D, tints: [3][4]f32, mean: [3]f32) void {
        if (sh.id == r.lit_open.id) actor_parts = if (mask) |m| .{ .mask = m, .tints = tints, .mean = mean } else null;

        const loc = &part_locs[@intFromBool(sh.id == r.lit.id)];

        if (loc.shader != sh.id) {
            loc.* = .{
                .shader = sh.id,
                .mask = rl.GetShaderLocation(sh, "partMask"),
                .tint = rl.GetShaderLocation(sh, "partTint"),
                .mean = rl.GetShaderLocation(sh, "partMean"),
                .on = rl.GetShaderLocation(sh, "tinted"),
            };
        }

        const on: f32 = if (mask != null and r.phase != .shadow) 1 else 0;

        rl.SetShaderValue(sh, loc.on, &on, rl.SHADER_UNIFORM_FLOAT);

        if (on == 0) return;

        const unit = part_slot;

        rlgl.rlActiveTextureSlot(part_slot);
        rlgl.rlEnableTexture(mask.?.id);
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlEnableShader(sh.id);
        rlgl.rlSetUniform(loc.mask, &unit, rl.SHADER_UNIFORM_INT, 1);
        rlgl.rlSetUniform(loc.tint, &tints, rl.SHADER_UNIFORM_VEC4, 3);
        rl.SetShaderValue(sh, loc.mean, &mean, rl.SHADER_UNIFORM_VEC3);
    }

    pub fn drawHands(r: *Renderer, model: rl.Model, transform: rl.Matrix, bones: *const [3]rl.Matrix) bool {
        if (!assets.mobile or !r.drawing_viewmodel or r.phase != .main or r.skip or r.inst_lighting == null) return false;
        if (!combatMap() or !skycache.spec_ready) return false;

        // Validate the whole model before drawing so the generic path
        // can take over without submitting any mesh twice.
        const hands = if (r.scenery.hands) |*program| program else return false;
        const count: usize = @intCast(model.meshCount);

        for (model.meshMaterial[0..count]) |index| {
            const material = model.materials[@intCast(index)];
            if (material.maps[rl.MATERIAL_MAP_NORMAL].texture.id != 0 or r.litFor(material).id != r.lit_open.id) return false;
        }

        if (!hands.ready) {
            const lighting = &r.inst_lighting.?;
            const params = r.gloveParams(lighting.params);

            r.setLit(hands.shader, hands.locs, lighting.view, lighting.sun, lighting.texel, &params);
            hands.ready = true;
        }

        const surface = r.surface orelse Surface{};
        rlgl.rlEnableShader(hands.shader.id);
        litUniform(hands.locs.roughness, &surface.roughness, rl.SHADER_UNIFORM_FLOAT);
        litUniform(hands.locs.metallic, &surface.metallic, rl.SHADER_UNIFORM_FLOAT);

        var flat: [3][16]f32 = undefined;
        for (&flat, bones) |*out, matrix| out.* = flatMatrix(matrix);
        glUniformMatrix4fv(hands.bones, 3, 0, @ptrCast(&flat));

        const tinted: f32 = if (actor_parts != null) 1 else 0;
        litUniform(hands.tinted, &tinted, rl.SHADER_UNIFORM_FLOAT);

        if (actor_parts) |p| {
            const unit = part_slot;

            rlgl.rlActiveTextureSlot(part_slot);
            rlgl.rlEnableTexture(p.mask.id);
            rlgl.rlActiveTextureSlot(0);
            litUniform(hands.mask, &unit, rl.SHADER_UNIFORM_INT);
            litUniform(hands.mean, &p.mean, rl.SHADER_UNIFORM_VEC3);
            if (hands.tint >= 0) rlgl.rlSetUniform(hands.tint, &p.tints, rl.SHADER_UNIFORM_VEC4, 3);
        }

        for (model.meshes[0..count], model.meshMaterial[0..count]) |part, index| {
            var material = model.materials[@intCast(index)];
            material.shader = hands.shader;
            tally(part, 1);
            rl.DrawMesh(part, material, transform);
        }
        return true;
    }

    pub fn warmWounds(r: *Renderer) void {
        const sources = .{ wounded_fs, wounded_relief_fs, wounded_grain_fs };

        inline for (sources, 0..) |source, i| {
            if (r.scenery.actors[i] != null and r.scenery.actors[i + 3] == null) r.scenery.actors[i + 3] = ActorProgram.init(source, r.scenery.mode);
        }
    }

    fn relightActors(r: *Renderer, gain: f32) void {
        r.fill_gain = gain;

        for (&r.scenery.actors) |*slot| {
            if (slot.*) |*prog| prog.ready = false;
        }
    }

    pub fn spotlight(r: *Renderer, on: bool) void {
        const night = r.environment.night > 0;
        const rim: f32 = if (!on) 0.28 else if (night or neoncity.active()) 0.46 else 0.56;
        const fill: f32 = if (!on) 1 else if (night or neoncity.active()) 1.24 else 1.09;

        if (r.rim_gain == rim and r.fill_gain == fill) return;

        r.rim_gain = rim;
        r.relightActors(fill);
    }

    pub fn standAt(r: *Renderer, at: Vec3) void {
        if (r.phase != .main or !neoncity.active()) return;

        const lighting = if (r.inst_lighting) |*l| l else return;

        if (r.here != null and r.here_at.sub(at).length() < 0.35) return;

        rlgl.rlDrawRenderBatchActive();

        const irr = neoncity.stand(at);
        const down = irrDown(irr);

        r.here = irr;
        r.here_at = at;
        r.irr_last = irr;
        lighting.params.irradiance = irr;
        lighting.params.irradiance_down = down;
        r.relightActors(r.fill_gain);
        car_dirty = @splat(true);

        for (&r.scenery.gun_programs) |*slot| {
            if (slot.*) |*prog| prog.ready = false;
        }

        for ([3]rl.Shader{ r.lit, r.lit_open, r.lit_solid }, [3]Locs{ r.locs, r.open_locs, r.solid_locs }) |sh, l| {
            if (l.irr_sh >= 0) rl.SetShaderValueV(sh, l.irr_sh, &irr, rl.SHADER_UNIFORM_VEC3, 9);
            if (l.irr_down >= 0) rl.SetShaderValue(sh, l.irr_down, &down, rl.SHADER_UNIFORM_VEC3);
        }
    }

    fn actorSpan(r: *const Renderer, transform: rl.Matrix) f32 {
        const eye = r.inst_lighting.?.view;
        const x = transform.m12 - eye[0];
        const y = transform.m13 - eye[1];
        const z = transform.m14 - eye[2];
        const away = @max(@sqrt(x * x + y * y + z * z), 0.1);
        const tall: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferHeight()));

        return 1.8 * tall / (2 * away * @tan(r.cam_fovy * std.math.pi / 360));
    }

    pub fn hidePerson(r: *Renderer, fraction: f32) void {
        if (r.person_hide == fraction) return;
        if (r.person_loc == -2) r.person_loc = rl.GetShaderLocation(r.lit, "personHide");
        r.person_hide = fraction;
        rl.SetShaderValue(r.lit, r.person_loc, &fraction, rl.SHADER_UNIFORM_FLOAT);
    }

    fn drawActor(r: *Renderer, model: rl.Model, transform: rl.Matrix) bool {
        if (r.phase != .main or r.drawing_viewmodel or r.inst_lighting == null) return false;
        if (model.boneMatrices == null or model.skeleton.boneCount <= 0 or model.skeleton.boneCount > 56) return false;

        const parts: usize = @intCast(model.meshCount);
        var relief = false;

        for (model.meshMaterial[0..parts]) |index| {
            const material = model.materials[@intCast(index)];

            if (r.litFor(material).id != r.lit_open.id) return false;
            if (mips.pictured(material.maps[rl.MATERIAL_MAP_NORMAL].texture.id)) relief = true;
        }

        const span = r.actorSpan(transform);
        const strength = if (relief) std.math.clamp((span - 110) / 90, 0, 1) else 0;
        const level: usize = if (strength <= 0) 0 else if (span > actor_grain_span) 2 else 1;
        const hurt = r.wounds != null and r.scenery.actors[level + 3] != null;
        const prog = if (r.scenery.actors[if (hurt) level + 3 else level]) |*p| p else return false;

        rlgl.rlEnableShader(prog.shader.id);

        if (!prog.ready) {
            r.setInstanceLighting(prog.shader, prog.locs);
            r.actorLight(prog);
            prog.ready = true;
            prog.burst = r.actor_burst;
        } else if (!std.meta.eql(prog.burst, r.actor_burst)) {
            r.actorLight(prog);
            prog.burst = r.actor_burst;
        }

        const count: usize = @intCast(model.skeleton.boneCount);
        const calm = if (model.materialCount > 1) std.math.clamp(model.materials[1].maps[0].value, 0, 1) else 0;
        const look = [4]f32{ if (r.stage) |s| s.wrap else 0, strength, albedo_bias, calm };
        const tinted: f32 = if (actor_parts != null) 1 else 0;
        var flat: [56][16]f32 = undefined;

        for (flat[0..count], model.boneMatrices[0..count]) |*out, bone| out.* = flatMatrix(bone);

        glUniformMatrix4fv(prog.bones, @intCast(count), 0, @ptrCast(&flat));
        litUniform(prog.look, &look, rl.SHADER_UNIFORM_VEC4);
        if (hurt) rlgl.rlSetUniform(prog.mark_loc, r.wounds.?, rl.SHADER_UNIFORM_VEC4, 12);
        if (prog.last_hide != r.person_hide) {
            litUniform(prog.hide_loc, &r.person_hide, rl.SHADER_UNIFORM_FLOAT);
            prog.last_hide = r.person_hide;
        }
        litUniform(prog.tinted, &tinted, rl.SHADER_UNIFORM_FLOAT);

        if (actor_parts) |p| {
            const unit = part_slot;

            rlgl.rlActiveTextureSlot(part_slot);
            rlgl.rlEnableTexture(p.mask.id);
            rlgl.rlActiveTextureSlot(0);
            litUniform(prog.mask, &unit, rl.SHADER_UNIFORM_INT);
            litUniform(prog.mean, &p.mean, rl.SHADER_UNIFORM_VEC3);
            if (prog.tint >= 0) rlgl.rlSetUniform(prog.tint, &p.tints, rl.SHADER_UNIFORM_VEC4, 3);
        }

        var active_tint = tinted;
        for (model.meshes[0..parts], model.meshMaterial[0..parts]) |part, index| {
            var material = model.materials[@intCast(index)];

            material.shader = prog.shader;
            // DrawMesh releases the program. Bind it again on material
            // transitions so body paint never samples the outfit's UVs.
            const tint: f32 = if (index == @import("outfit.zig").slot) 0 else tinted;
            if (active_tint != tint) {
                rl.SetShaderValue(prog.shader, prog.tinted, &tint, rl.SHADER_UNIFORM_FLOAT);
                active_tint = tint;
            }
            tally(part, 1);
            rl.DrawMesh(part, material, transform);
        }

        return true;
    }

    fn balance(r: *const Renderer, key: *[3]f32, irr: *[9][3]f32, sun: f32, sky: f32) void {
        if (r.environment.id != .midday or sun <= 0) return;

        const lift = @max(1, sun / @max(luminance(key.*), 0.001));
        const fill = std.math.clamp(sky / @max(luminance(irr[0]), 0.001), 0.6, 1.6);

        for (key) |*v| v.* *= lift;
        for (irr) |*row| {
            for (row) |*v| v.* *= fill;
        }
    }

    fn luminance(c: [3]f32) f32 {
        return c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722;
    }

    fn raise(r: *const Renderer, p: *LightingParams, sun: f32, sky: f32) void {
        var key: [3]f32 = undefined;

        for (&key, 0..) |*k, c| k.* = std.math.pow(f32, @max(r.sun_light[c] * p.look[1], 0), 2.2) * p.pbr[0];

        const before = key[1];

        r.balance(&key, &p.irradiance, sun, sky);
        p.pbr[0] *= key[1] / @max(before, 0.001);
        p.irradiance_down = irrDown(p.irradiance);
    }

    fn heldLight(r: *Renderer, on: bool) void {
        const lighting = if (r.inst_lighting) |*l| l else return;

        if (on) {
            r.world_params = lighting.params;
            r.raise(&lighting.params, 10, 1);
        } else {
            lighting.params = r.world_params orelse return;
            r.world_params = null;
        }

        if (assets.mobile) return;

        for ([_]rl.Shader{ r.lit, r.lit_open }, [_]Locs{ r.locs, r.open_locs }) |sh, l| r.setLit(sh, l, lighting.view, lighting.sun, lighting.texel, &lighting.params);
    }

    const people_sun: f32 = 1.5;
    const people_fill: f32 = 0.45;
    const people_pale: f32 = 0.4;

    fn peopleGain(r: *const Renderer, sun: f32, sky: f32) struct { sun: f32, fill: f32 } {
        const key = people_sun / @max(sun, 0.001);
        const fill = people_fill / @max(sky, 0.001);

        if (r.environment.id == .midday) return .{ .sun = key, .fill = std.math.clamp(fill, 0.25, 1.6) };

        return .{ .sun = @min(key, 1), .fill = std.math.clamp(fill, 0.4, 1) };
    }

    fn gloveParams(r: *const Renderer, held: LightingParams) LightingParams {
        if (r.environment.night > 0) return held;

        var p = r.world_params orelse held;
        var key: [3]f32 = undefined;

        for (&key, 0..) |*k, c| k.* = std.math.pow(f32, @max(r.sun_light[c] * p.look[1], 0), 2.2) * p.pbr[0];

        const people = r.peopleGain(luminance(key), luminance(p.irradiance[0]));

        p.pbr[0] *= people.sun;

        for (&p.irradiance) |*row| {
            for (row) |*v| v.* *= people.fill;
        }

        p.irradiance_down = irrDown(p.irradiance);

        return p;
    }

    fn actorLight(r: *Renderer, prog: *const ActorProgram) void {
        const params = &r.inst_lighting.?.params;
        var irr = if (r.stage) |s| s.irradiance() else params.irradiance;
        var key: [3]f32 = undefined;
        var rim: [3]f32 = undefined;
        const night = r.environment.night > 0;
        const gain: f32 = if (night) 1.1 else 1.03 + 0.19 * r.environment.rain;
        var form = [4]f32{ 0.15, 1.5, 0.2, if (night) 1.2 else 1.6 };
        var side = [3]f32{ r.sun_dir.x, @max(r.sun_dir.y, 0) + 0.8, r.sun_dir.z };
        const length = @sqrt(side[0] * side[0] + side[1] * side[1] + side[2] * side[2]);

        for (&side) |*v| v.* /= length;

        for (&key, 0..) |*k, c| k.* = std.math.pow(f32, @max(r.sun_light[c] * params.look[1], 0), 2.2) * params.pbr[0] * gain;

        const city = r.stage == null and neoncity.active();
        const rain = r.environment.rain;
        if (r.stage == null and !night and !city) {
            const bright = luminance(key);
            const people = r.peopleGain(bright, luminance(irr[0]));
            const pale: f32 = if (r.environment.id == .midday) 0 else if (shared.terrain.current == .alpine and r.environment.id == .golden_hour) 0.72 else people_pale;

            for (&key) |*v| v.* = std.math.lerp(v.*, bright, pale) * people.sun;
            for (&irr) |*row| {
                for (row) |*v| v.* *= people.fill;
            }

            form[3] = 0.9;
        }

        if (city) {
            key = neoncity.look().moon;
            var axis = Vec3{ .x = luminance(irr[1]), .y = luminance(irr[2]), .z = luminance(irr[3]) };
            axis = axis.add(.{ .y = 0.065 });
            const dir = axis.scale(1 / @max(axis.length(), 0.06));
            side = .{ dir.x, dir.y, dir.z };
            form = .{ 0.55, 1.12, 0.12, 1.0 };
        } else if (r.stage == null and night) {
            form = .{ 0.55, 1.27, 0.16, 1.14 };
        }

        if (r.stage == null and shared.terrain.current == .alpine) {
            const snow = @max(0, luminance(irr[0]) - luminance(irrDown(irr)) * 0.5);
            for (&irr[0], &irr[2], [3]f32{ 0.72, 0.86, 1.0 }) |*ambient, *vertical, tint| {
                const reflected = snow * tint * 0.46;
                ambient.* += reflected;
                vertical.* -= reflected;
            }
        }

        const fill = r.fill_gain * (if (city) @as(f32, 0.88) else 1);
        const edge = r.rim_gain * (if (city) @as(f32, 0.50) else if (night) @as(f32, 0.64) else 1 - 0.28 * rain);
        for (&irr) |*row| {
            for (row) |*v| v.* *= fill;
        }

        for (&rim, 0..) |*v, c| v.* = @max(irr[0][c] + irr[2][c] + 2 * irr[7][c], 0) * edge;

        if (r.stage) |s| {
            const dir = [3]f32{ s.dir.x, s.dir.y, s.dir.z };

            form = .{ 0.5, 1.3, 0.7, 1.4 };
            side = dir;

            key = s.key;
            rim = s.rim;
            litUniform(prog.locs.sun_dir, &dir, rl.SHADER_UNIFORM_VEC3);
        }

        for (0..3) |c| {
            const extra = r.actor_burst[1][c];

            irr[0][c] += extra * 0.36;
            for (irr[1..4], r.actor_burst[0]) |*row, axis| row[c] += extra * 0.34 * axis;
        }

        const down = irrDown(irr);

        litUniform(prog.key, &key, rl.SHADER_UNIFORM_VEC3);
        litUniform(prog.rim, &rim, rl.SHADER_UNIFORM_VEC3);
        const indirect: f32 = if (r.stage != null) 0 else if (city) 0.08 else if (night) 0.3 else 1 - 0.6 * rain;
        const sky_side = [4]f32{ side[0], side[1], side[2], indirect };
        litUniform(prog.side, &sky_side, rl.SHADER_UNIFORM_VEC4);
        litUniform(prog.form, &form, rl.SHADER_UNIFORM_VEC4);
        litUniform(prog.locs.irr_down, &down, rl.SHADER_UNIFORM_VEC3);
        if (prog.locs.irr_sh >= 0) rlgl.rlSetUniform(prog.locs.irr_sh, &irr, rl.SHADER_UNIFORM_VEC3, 9);
    }

    pub fn drawModel(r: *Renderer, model: rl.Model, transform: rl.Matrix) void {
        r.drawModelSurface(model, transform, false);
    }

    pub fn drawAuthoredModel(r: *Renderer, model: rl.Model, transform: rl.Matrix) void {
        r.drawModelSurface(model, transform, true);
    }

    fn materialSurface(sh: rl.Shader, locs: *const Locs, active: *Surface, next: Surface) void {
        if (active.roughness != next.roughness)
            rl.SetShaderValue(sh, locs.roughness, &next.roughness, rl.SHADER_UNIFORM_FLOAT);
        if (active.metallic != next.metallic)
            rl.SetShaderValue(sh, locs.metallic, &next.metallic, rl.SHADER_UNIFORM_FLOAT);
        active.* = next;
    }

    fn airTint(r: *Renderer, prog: *const GunProgram) void {
        if (prog.air < 0) return;

        const lighting = if (r.inst_lighting) |*l| l else return;
        const sky = lighting.params.irradiance;
        const lum = luminance(sky[0]);
        var air: [4]f32 = .{ 0, 0, 0, lum };
        var mixed = sky;

        for (air[0..3], sky[0]) |*hue, c| hue.* = 0.65 + 0.35 * c / @max(lum, 0.0001);
        for (&mixed, sky) |*out, row| {
            for (out, row, air[0..3]) |*o, c, hue| o.* = 0.15 * c + 0.85 * hue * luminance(row);
        }

        litUniform(prog.air, &air, rl.SHADER_UNIFORM_VEC4);
        if (prog.locs.irr_sh >= 0) rlgl.rlSetUniform(prog.locs.irr_sh, &mixed, rl.SHADER_UNIFORM_VEC3, 9);
    }

    fn viewmodelMaterial(r: *Renderer, material: *rl.Material, previous: Surface, own_surface: bool) void {
        const open = material.shader.id == r.lit_open.id;
        const mr = material.maps[rl.MATERIAL_MAP_ROUGHNESS].texture;
        const sample_mr = mips.pictured(mr.id) and mr.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE;
        const occ = material.maps[rl.MATERIAL_MAP_OCCLUSION].texture.id;
        const mode: f32 = if (!sample_mr) 0 else if (gun_albedo >= 1) 2 else if (r.mr_ao or (occ > 1 and occ != rlgl.rlGetTextureIdDefault())) 1 else 3;
        const glow = emissionColor(material.maps[rl.MATERIAL_MAP_EMISSION]);
        // The packed shader consumes all three material channels. Preserve
        // the generic path for cutouts, emission, separate AO and debug views.
        const packed_view = open and mode == 1 and glow[0] + glow[1] + glow[2] <= 0 and
            combatMap() and skycache.spec_ready and r.scenery.gun_programs[2] != null;
        const index: usize = if (packed_view) 2 else @intFromBool(open);
        const prog = if (r.scenery.gun_programs[index]) |*gun| gun else return;
        if (!prog.ready) {
            r.setInstanceLighting(prog.shader, prog.locs);
            r.airTint(prog);
            prog.ready = true;
        }

        rlgl.rlEnableShader(prog.shader.id);
        litUniform(prog.mr, &mode, rl.SHADER_UNIFORM_FLOAT);
        const rough = if (own_surface) material.maps[rl.MATERIAL_MAP_ROUGHNESS].value else previous.roughness;
        const metal = if (own_surface) material.maps[rl.MATERIAL_MAP_METALNESS].value else previous.metallic;
        litUniform(prog.locs.roughness, &rough, rl.SHADER_UNIFORM_FLOAT);
        litUniform(prog.locs.metallic, &metal, rl.SHADER_UNIFORM_FLOAT);
        litUniform(prog.emission, &glow, rl.SHADER_UNIFORM_VEC3);
        material.shader = prog.shader;
    }

    fn drawModelSurface(r: *Renderer, model: rl.Model, transform: rl.Matrix, comptime authored: bool) void {
        if (r.skip) return;
        if (!r.drawing_viewmodel) r.standAt(.{ .x = transform.m12, .y = transform.m13 + 0.9, .z = transform.m14 });
        if (!authored and r.drawActor(model, transform)) return;

        const previous = r.surface orelse Surface{};
        var current = [2]Surface{ previous, previous };
        defer if (authored and r.phase == .main) {
            r.emissionOff();
            materialSurface(r.lit, &r.locs, &current[0], previous);
            materialSurface(r.lit_open, &r.open_locs, &current[1], previous);
        };
        const skin = r.phase != .shadow and bones_loc[0] >= 0 and model.boneMatrices != null and model.skeleton.boneCount > 0 and model.skeleton.boneCount <= 56;

        const skin_depth = r.phase == .shadow and r.depth_bones >= 0 and model.boneMatrices != null and model.skeleton.boneCount > 0 and model.skeleton.boneCount <= 56;
        var flat: [56][16]f32 = undefined;
        var uploaded = [2]bool{ false, false };
        if (skin or skin_depth) {
            const count: usize = @intCast(model.skeleton.boneCount);
            for (0..count) |b| flat[b] = flatMatrix(model.boneMatrices[b]);

            if (skin_depth) {
                if (cast_open) casts(.{ .x = transform.m12, .y = transform.m13 + 0.9, .z = transform.m14 }, 1.9);

                rlgl.rlEnableShader(r.depth_skin.id);
                glUniformMatrix4fv(r.depth_bones, @intCast(count), 0, @ptrCast(&flat));
            }
        }

        defer if (skin) {
            const off: f32 = 0;
            if (uploaded[0]) rl.SetShaderValue(r.lit, skinned_loc[0], &off, rl.SHADER_UNIFORM_FLOAT);
            if (uploaded[1]) rl.SetShaderValue(r.lit_open, skinned_loc[1], &off, rl.SHADER_UNIFORM_FLOAT);
        };

        var i: usize = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];

            const own = material.maps[0].texture;
            material.shader = if (skin_depth) r.depth_skin else if (r.phase == .shadow) r.depth else if (r.person_hide > 0) r.lit else r.litFor(material);
            // Most models use only one program. Upload the palette on its
            // first mesh and retain it for any later meshes in this draw.
            if (skin) {
                const k = @intFromBool(material.shader.id == r.lit_open.id);
                if (!uploaded[k]) {
                    const on: f32 = 1;
                    rlgl.rlEnableShader(material.shader.id);
                    glUniformMatrix4fv(bones_loc[k], @intCast(model.skeleton.boneCount), 0, @ptrCast(&flat));
                    litUniform(skinned_loc[k], &on, rl.SHADER_UNIFORM_FLOAT);
                    uploaded[k] = true;
                }
            }

            if (authored and r.phase == .main) {
                const open = material.shader.id == r.lit_open.id;
                const mr_id = material.maps[rl.MATERIAL_MAP_ROUGHNESS].texture.id;
                const unsampled_mr = !r.gun_mr and mr_id > 1 and mr_id != rlgl.rlGetTextureIdDefault();
                const surface: Surface = if (model.meshMaterial[i] > 0) .{
                    .roughness = material.maps[rl.MATERIAL_MAP_ROUGHNESS].value,
                    .metallic = if (unsampled_mr) 0 else material.maps[rl.MATERIAL_MAP_METALNESS].value,
                } else previous;
                materialSurface(material.shader, if (open) &r.open_locs else &r.locs, &current[@intFromBool(open)], surface);

                r.emission(material);

                if (r.gun_mr) {
                    const mr = material.maps[rl.MATERIAL_MAP_ROUGHNESS].texture;

                    const occ = material.maps[rl.MATERIAL_MAP_OCCLUSION].texture.id;

                    r.gunMrMode(if (mips.pictured(mr.id) and mr.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) mr.id else 0, r.mr_ao or (occ > 1 and occ != rlgl.rlGetTextureIdDefault()));
                }
            }

            if (skin_depth) material.maps[0].texture = .{ .id = rlgl.rlGetTextureIdDefault(), .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

            var part = model.meshes[i];

            if (assets.mobile and authored and r.drawing_viewmodel and r.gun_mr and !skin) {
                if (faceMesh(part)) |faced| {
                    part = faced;
                    r.viewmodelMaterial(&material, previous, model.meshMaterial[i] > 0);
                }
            }
            if (r.phase == .shadow and !skin_depth) castMesh(model.meshes[i], transform);

            tally(part, 1);
            rl.DrawMesh(part, material, transform);
            material.maps[0].texture = own;
        }
    }

    fn drawDepthModel(r: *Renderer, model: rl.Model, transform: rl.Matrix) bool {
        if (rlgl.rlIsStereoRenderEnabled() or depthFast() == 0) return false;

        for (model.meshes[0..@intCast(model.meshCount)]) |part| {
            if (part.vaoId == 0) return false;
        }

        const sh = r.depth_material.shader;
        const view = asMat(rm.Matrix, rlgl.rlGetMatrixModelview());
        const projection = asMat(rm.Matrix, rlgl.rlGetMatrixProjection());
        const parent = asMat(rm.Matrix, rlgl.rlGetMatrixTransform());
        const world = rm.MatrixMultiply(asMat(rm.Matrix, transform), parent);
        const mvp = rm.MatrixMultiply(rm.MatrixMultiply(world, view), projection);

        rlgl.rlEnableShader(sh.id);
        rlgl.rlSetUniformMatrix(sh.locs[rl.SHADER_LOC_MATRIX_MVP], asMat(rlgl.Matrix, mvp));

        for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
            if (model.materials[@intCast(model.meshMaterial[i])].maps[0].color.a < 250) continue;

            castMesh(part, transform);
            _ = rlgl.rlEnableVertexArray(part.vaoId);
            tally(part, 1);

            if (part.indices != null) {
                rlgl.rlDrawVertexArrayElements(0, part.triangleCount * 3, null);
            } else {
                rlgl.rlDrawVertexArray(0, part.vertexCount);
            }
        }

        rlgl.rlDisableVertexArray();
        rlgl.rlDisableShader();

        return true;
    }

    pub fn drawModelLit(r: *Renderer, model: rl.Model, transform: rl.Matrix) void {
        if (r.skip) return;

        if (r.phase == .shadow and r.drawDepthModel(model, transform)) return;

        var i: usize = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];

            if (material.maps[0].color.a < 250) continue;

            if (r.phase == .shadow) {
                r.draw(model.meshes[i], transform, true);
                continue;
            }

            if (r.phase == .main) r.setSurface(.{ .roughness = material.maps[rl.MATERIAL_MAP_ROUGHNESS].value, .metallic = material.maps[rl.MATERIAL_MAP_METALNESS].value });
            material.shader = r.litFor(material);
            tally(model.meshes[i], 1);
            rl.DrawMesh(model.meshes[i], material, transform);
        }

        if (r.phase == .shadow) return;

        var clear = false;

        for (0..@intCast(model.meshCount)) |k| {
            if (model.materials[@intCast(model.meshMaterial[k])].maps[0].color.a < 250) clear = true;
        }

        if (!clear) return;

        const loc = r.locs.glass;
        const solid: f32 = 0;

        r.blend(true);
        rlgl.rlDisableDepthMask();
        i = 0;

        while (i < @as(usize, @intCast(model.meshCount))) : (i += 1) {
            var material = model.materials[@intCast(model.meshMaterial[i])];
            const alpha = @as(f32, @floatFromInt(material.maps[0].color.a)) / 255;

            if (material.maps[0].color.a >= 250) continue;

            r.setSurface(.{ .roughness = material.maps[rl.MATERIAL_MAP_ROUGHNESS].value, .metallic = material.maps[rl.MATERIAL_MAP_METALNESS].value });
            rl.SetShaderValue(r.lit, loc, &alpha, rl.SHADER_UNIFORM_FLOAT);
            material.maps[0].color.a = 255;
            material.shader = r.lit;
            tally(model.meshes[i], 1);
            rl.DrawMesh(model.meshes[i], material, transform);
        }

        r.blend(false);
        rlgl.rlEnableDepthMask();
        rl.SetShaderValue(r.lit, loc, &solid, rl.SHADER_UNIFORM_FLOAT);
    }

    fn carPrograms(r: *Renderer) *[car_program_count]?CarShader {
        if (!assets.mobile or car_lab or r.scene_light == null) return &generic_car_shaders;
        return &r.scenery.car_programs;
    }

    // A car can enter the near group or switch to the combined distant
    // mesh at any point in a race. Link those programs during vehicle
    // warm-up, even if the grid initially needs only one paint family.
    pub fn warmRacePaint(r: *Renderer, classic: bool) void {
        if (bigground.active() and !car_lab and r.scene_light != null) {
            for ([_]usize{ 0, classic_offset }) |family| {
                for (0..if (assets.mobile) 2 else 1) |kind| {
                    _ = r.carShader(family + kind);

                    if (assets.mobile) _ = r.carShader(family + kind + wheel_offset);
                }
            }

            return;
        }

        if (!assets.mobile or !race_car_paint or car_lab or r.scene_light == null) return;
        if (shared.terrain.current != .forest_race and shared.terrain.current != .desert_race and shared.terrain.current != .neon_race) return;
        for (2..wheel_offset) |kind| {
            _ = r.carShader(kind);
            _ = r.carShader(kind + wheel_offset);

            if (!classic) continue;

            _ = r.carShader(kind + classic_offset);
            _ = r.carShader(kind + wheel_offset + classic_offset);
        }
    }

    fn carDusk(r: *const Renderer) f32 {
        const track = shared.terrain.current == .forest_race or shared.terrain.current == .desert_race or shared.terrain.current == .neon_race;

        return if (track) r.environment.night else 0;
    }

    fn carFill(r: *const Renderer) f32 {
        const day = if (shared.terrain.current == .desert_race and r.environment.id == .midday) canyon_fill orelse made: {
            const v = @import("walkcam.zig").setting("DF_CARFILL", "debug.df.carfill") orelse 0.4;
            canyon_fill = v;

            break :made v;
        } else 0;

        const fill: f32 = if (shared.terrain.current == .neon_race) 0.94 else car_night.fill;
        return 1 + fill * r.carDusk() + day;
    }

    fn carShader(r: *Renderer, kind: usize) CarShader {
        const car_shaders = r.carPrograms();
        const mode: SceneryMode = if (car_shaders == &generic_car_shaders) .weather else r.scenery.mode;
        const cs = car_shaders[kind] orelse made: {
            const classic = kind >= classic_offset;
            const wheels = kind % classic_offset >= wheel_offset;
            const wanted = if (phonePaint()) 2 else kind % classic_offset % wheel_offset;
            const sh = if (car_lab) fastShader(car_vs, lit_fs_car_lab) else switch (wanted) {
                inline 0...paint_defines.len - 1 => |family| if (classic) carProgram(paintFragment(family, true), wheels, mode) else carProgram(paintFragment(family, false), wheels, mode),
                else => unreachable,
            };

            attachSky(sh);

            const mask_unit: c_int = rl.MATERIAL_MAP_METALNESS;
            rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "texture1"), &mask_unit, rl.SHADER_UNIFORM_INT);

            car_shaders[kind] = .{
                .shader = sh,
                .locs = locsFor(sh),
                .sky = rl.GetShaderLocation(sh, "reflSky"),
                .horizon = rl.GetShaderLocation(sh, "reflHorizon"),
                .ground = rl.GetShaderLocation(sh, "reflGround"),
                .tune = rl.GetShaderLocation(sh, "carTune"),
                .line = rl.GetShaderLocation(sh, "carLine"),
                .shine = rl.GetShaderLocation(sh, "carShine"),
                .photo = rl.GetShaderLocation(sh, "photoSky"),
                .sh = rl.GetShaderLocation(sh, "carSH"),
                .fit = rl.GetShaderLocation(sh, "carFit"),
                .range = rl.GetShaderLocation(sh, "carRange"),
                .normal = rl.GetShaderLocation(sh, "texture2"),
                .nrm_ts = rl.GetShaderLocation(sh, "carNrmTs"),
                .wrap = rl.GetShaderLocation(sh, "wrapFit"),
                .coat = rl.GetShaderLocation(sh, "carCoat"),
                .probe = rl.GetShaderLocation(sh, "probeMap"),
                .probe_on = rl.GetShaderLocation(sh, "probeOn"),
            };

            if (std.c.getenv("DF_CARFIT")) |spec| setCarFit(std.mem.sliceTo(spec, 0));

            if (std.c.getenv("DF_CARLINE")) |spec| {
                var it = std.mem.splitScalar(u8, std.mem.sliceTo(spec, 0), ',');

                for (&car_line) |*t| t.* = std.fmt.parseFloat(f32, it.next() orelse break) catch t.*;
            }

            if (std.c.getenv("DF_CARTUNE")) |spec| {
                var it = std.mem.splitScalar(u8, std.mem.sliceTo(spec, 0), ',');

                for (&car_tune) |*t| t.* = std.fmt.parseFloat(f32, it.next() orelse break) catch t.*;
            }

            break :made car_shaders[kind].?;
        };

        const plain = kind - kind % classic_offset;

        if (kind != plain and cs.shader.id == rlgl.rlGetShaderIdDefault()) return r.carShader(plain);
        if (!car_dirty[kind]) return cs;

        car_dirty[kind] = false;

        const sun = [3]f32{ r.sun_dir.x, r.sun_dir.y, r.sun_dir.z };
        const hazy = r.haze > 0;
        const fog_tint = [3]f32{ 0.42, 0.62, 0.9 };
        var horizon: [3]f32 = undefined;
        var ground: [3]f32 = undefined;

        for (&horizon, &ground, 0..) |*h, *gr, i| {
            h.* = if (hazy) r.haze_color[i] * 1.08 + 0.03 else r.fog_color[i] + (fog_tint[i] - r.fog_color[i]) * 0.18;
            gr.* = h.* * 0.05 + 0.012;
        }

        const sky = if (r.environment.id != .midday) r.zenith else gradeColor(r, .{ r.zenith[0] * 0.8 + horizon[0] * 0.2, r.zenith[1] * 0.8 + horizon[1] * 0.2, r.zenith[2] * 0.8 + horizon[2] * 0.2 });
        const hor = if (r.environment.id != .midday) r.fog_color else gradeColor(r, horizon);
        const gnd = gradeColor(r, ground);

        const lift = r.carFill();
        var lighting = r.lightingParams();

        if (shared.terrain.current == .desert_race and r.environment.id == .midday) {
            for (&lighting.irradiance) |*band| {
                for (band) |*v| v.* *= lift;
            }

            for (&lighting.irradiance_down) |*v| v.* *= lift;
        }

        if (r.here) |h| {
            lighting.irradiance = h;
            lighting.irradiance_down = irrDown(h);
            r.irr_last = h;
        }

        if (combatMap()) r.raise(&lighting, 2.8, 0.9);

        r.setLit(cs.shader, cs.locs, car_eye, sun, r.static_texel, &lighting);

        const normal_unit: c_int = rl.MATERIAL_MAP_NORMAL;

        cs.shader.locs[@intCast(rl.SHADER_LOC_MAP_NORMAL)] = cs.normal;
        rlgl.rlSetUniform(cs.normal, &normal_unit, rl.SHADER_UNIFORM_INT, 1);
        var night_sky = sky;
        var night_horizon = hor;

        if (r.dayField() > 0) {
            if (daysh.find(@tagName(r.environment.id))) |field| {
                for (&night_sky, &night_horizon, field.sh[0], field.sh[2], field.sh[7]) |*top, *rim, mean, up, curve| {
                    top.* = @sqrt(@max(mean * 0.282095 + up * 0.325735 + curve * 0.157696, 0));
                    rim.* = @sqrt(@max(mean * 0.282095 - curve * 0.078848, 0));
                }
            }
        } else if (r.environment.night > 0) {
            const top_grey = luminance(sky);
            const rim_grey = luminance(hor);
            const neutral = 0.68 * r.environment.night;
            for (&night_sky, &night_horizon) |*top, *rim| {
                top.* = std.math.lerp(top.*, top_grey, neutral);
                rim.* = std.math.lerp(rim.*, rim_grey, neutral);
            }
        }

        if (lift > 1) {
            const ground_fill = [4]f32{ r.ground_fill[0] * lift, r.ground_fill[1] * lift, r.ground_fill[2] * lift, r.ground_ao[0] };

            litUniform(cs.locs.ground_fill, &ground_fill, rl.SHADER_UNIFORM_VEC4);
        }

        r.car_look_bound[kind] = null;
        rl.SetShaderValue(cs.shader, cs.sky, &night_sky, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(cs.shader, cs.horizon, &night_horizon, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(cs.shader, cs.ground, &gnd, rl.SHADER_UNIFORM_VEC3);
        if (cs.photo >= 0) car_photo = .{ 0, setCarStudio(cs, if (car_lab) 1 else car_env) };
        if (cs.photo < 0) rl.SetShaderValue(cs.shader, cs.tune, &car_tune, rl.SHADER_UNIFORM_VEC4);
        if (cs.photo < 0 and cs.line >= 0) rl.SetShaderValue(cs.shader, cs.line, &car_line, rl.SHADER_UNIFORM_VEC4);

        return cs;
    }

    pub fn drawCar(r: *Renderer, model: rl.Model, transform: rl.Matrix, maps: *const CarMaps) void {
        r.drawCarLayer(model, &.{transform}, maps, false, .{});
    }

    pub fn drawCarCopies(r: *Renderer, model: rl.Model, transforms: []const rl.Matrix, maps: *const CarMaps) void {
        r.drawCarLayer(model, transforms, maps, false, .{});
    }

    pub fn drawCarGlass(r: *Renderer, model: rl.Model, transform: rl.Matrix) void {
        if (r.skip or r.phase != .main) return;

        if (glass_maps == null) {
            const mask = rl.GenImageColor(4, 4, .{ .r = 8, .g = 0, .b = 255, .a = 255 });
            const flat = rl.GenImageColor(4, 4, .{ .r = 128, .g = 128, .b = 128, .a = 255 });

            glass_maps = .{ .mask = rl.LoadTextureFromImage(mask), .normal = rl.LoadTextureFromImage(flat) };
            rl.UnloadImage(mask);
            rl.UnloadImage(flat);
        }

        r.blend(true);
        rlgl.rlDisableDepthMask();
        r.drawCarLayer(model, &.{transform}, &glass_maps.?, true, .{});
        r.blend(false);
        rlgl.rlEnableDepthMask();
    }

    // Gameplay car paint samples the albedo and packed material mask. Bind the
    // program once for the body or axle and upload its matrices once per pose.
    fn carDepth(model: rl.Model, transform: rl.Matrix) void {
        if (car_depth == null) {
            const sh = shader(car_depth_vs, car_depth_fs);

            car_depth = .{ .shader = sh, .mvp = rl.GetShaderLocation(sh, "mvp") };
        }

        const view = asMat(rm.Matrix, rlgl.rlGetMatrixModelview());
        const projection = asMat(rm.Matrix, rlgl.rlGetMatrixProjection());
        const world = rm.MatrixMultiply(asMat(rm.Matrix, transform), asMat(rm.Matrix, rlgl.rlGetMatrixTransform()));
        const flat = flatMatrix(asMat(rl.Matrix, rm.MatrixMultiply(rm.MatrixMultiply(world, view), projection)));

        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableShader(car_depth.?.shader.id);
        glUniformMatrix4fv(car_depth.?.mvp, 1, 0, &flat);
        rlgl.rlColorMask(false, false, false, false);

        for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
            if (model.materials[@intCast(model.meshMaterial[i])].maps[rl.MATERIAL_MAP_ALBEDO].color.a != 255) continue;

            _ = rlgl.rlEnableVertexArray(part.vaoId);
            tally(part, 1);

            if (part.indices != null) rlgl.rlDrawVertexArrayElements(0, part.triangleCount * 3, null) else rlgl.rlDrawVertexArray(0, part.vertexCount);
        }

        rlgl.rlDisableVertexArray();
        rlgl.rlColorMask(true, true, true, true);
        rlgl.rlDisableShader();
    }

    fn drawCarMeshes(batched: bool, sh: rl.Shader, nrm_ts: c_int, coat_loc: c_int, model: rl.Model, transforms: []const rl.Matrix, maps: *const CarMaps, glass: bool, finish: @import("livery.zig").Finish, wrap_loc: c_int) void {
        const view = asMat(rm.Matrix, rlgl.rlGetMatrixModelview());
        const projection = asMat(rm.Matrix, rlgl.rlGetMatrixProjection());
        const parent = asMat(rm.Matrix, rlgl.rlGetMatrixTransform());
        var last_albedo: ?c_uint = null;
        var last_mask: ?c_uint = null;
        var last_normal: ?c_uint = null;
        var last_color: ?rl.Color = null;
        var last_index: ?c_int = null;
        rlgl.rlEnableShader(sh.id);

        const copies = if (batched) transforms.len else 1;
        var world_mats: [4][16]f32 = undefined;
        var normal_mats: [4][16]f32 = undefined;
        var mvp_mats: [4][16]f32 = undefined;
        var first: usize = 0;
        while (first < transforms.len) : (first += copies) {
            for (transforms[first..][0..copies], 0..) |transform, i| {
                const world = rm.MatrixMultiply(asMat(rm.Matrix, transform), parent);
                world_mats[i] = flatMatrix(asMat(rl.Matrix, world));
                normal_mats[i] = flatMatrix(asMat(rl.Matrix, rm.MatrixTranspose(rm.MatrixInvert(world))));
                mvp_mats[i] = flatMatrix(asMat(rl.Matrix, rm.MatrixMultiply(rm.MatrixMultiply(world, view), projection)));
            }
            glUniformMatrix4fv(sh.locs[rl.SHADER_LOC_MATRIX_MODEL], @intCast(copies), 0, &world_mats[0]);
            glUniformMatrix4fv(sh.locs[rl.SHADER_LOC_MATRIX_NORMAL], @intCast(copies), 0, &normal_mats[0]);
            glUniformMatrix4fv(sh.locs[rl.SHADER_LOC_MATRIX_MVP], @intCast(copies), 0, &mvp_mats[0]);

            for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
                const index = model.meshMaterial[i];

                if (finish.skin != 0 and wrap_loc >= 0 and last_index != index) {
                    const fit = finish.value(index);
                    rlgl.rlSetUniform(wrap_loc, &fit, rl.SHADER_UNIFORM_VEC4, 1);
                }
                if (coat_loc >= 0 and last_index != index) {
                    const coat = maps.coatFor(index);

                    rlgl.rlSetUniform(coat_loc, &coat, rl.SHADER_UNIFORM_VEC3, 1);
                    last_index = index;
                }

                const map = model.materials[@intCast(index)].maps[rl.MATERIAL_MAP_ALBEDO];
                if ((map.color.a < 250) != glass) continue;

                if (last_color == null or !std.meta.eql(last_color.?, map.color)) {
                    const color = rl.ColorNormalize(map.color);
                    rlgl.rlSetUniform(sh.locs[rl.SHADER_LOC_COLOR_DIFFUSE], &color, rl.SHADER_UNIFORM_VEC4, 1);
                    last_color = map.color;
                }
                if (last_albedo != map.texture.id) {
                    rlgl.rlActiveTextureSlot(0);
                    rlgl.rlEnableTexture(map.texture.id);
                    last_albedo = map.texture.id;
                }
                const mask = maps.maskFor(index).id;
                if (last_mask != mask) {
                    rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_METALNESS);
                    rlgl.rlEnableTexture(mask);
                    last_mask = mask;
                }

                if (sh.locs[rl.SHADER_LOC_MAP_NORMAL] >= 0) {
                    const normal = maps.normalFor(index).id;

                    if (last_normal != normal) {
                        const ts = maps.tangentFor(index);

                        rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_NORMAL);
                        rlgl.rlEnableTexture(normal);
                        if (nrm_ts >= 0) rlgl.rlSetUniform(nrm_ts, &ts, rl.SHADER_UNIFORM_FLOAT, 1);
                        last_normal = normal;
                    }
                }
                _ = rlgl.rlEnableVertexArray(part.vaoId);
                tally(part, copies);
                if (batched) {
                    if (part.indices != null)
                        rlgl.rlDrawVertexArrayElementsInstanced(0, part.triangleCount * 3, null, @intCast(copies))
                    else
                        rlgl.rlDrawVertexArrayInstanced(0, part.vertexCount, @intCast(copies));
                } else if (part.indices != null) {
                    rlgl.rlDrawVertexArrayElements(0, part.triangleCount * 3, null);
                } else {
                    rlgl.rlDrawVertexArray(0, part.vertexCount);
                }
            }
        }

        rlgl.rlDisableVertexArray();
        if (last_normal != null) {
            rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_NORMAL);
            rlgl.rlDisableTexture();
        }
        rlgl.rlActiveTextureSlot(rl.MATERIAL_MAP_METALNESS);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlDisableTexture();
        rlgl.rlDisableShader();
    }

    fn carMaterialsOpaque(model: rl.Model) bool {
        for (model.materials[0..@intCast(model.materialCount)]) |material| {
            const alpha = material.maps[rl.MATERIAL_MAP_ALBEDO].color.a;

            if (alpha >= 251 and alpha <= 254) return false;
        }

        return true;
    }

    pub fn drawCarBody(r: *Renderer, model: rl.Model, transform: rl.Matrix, maps: *const CarMaps, finish: @import("livery.zig").Finish) void {
        r.drawCarLayer(model, &.{transform}, maps, false, finish);
    }

    fn drawCarLayer(r: *Renderer, model: rl.Model, transforms: []const rl.Matrix, maps: *const CarMaps, glass: bool, finish: @import("livery.zig").Finish) void {
        if (r.skip) return;

        if (r.phase != .main) {
            for (transforms) |transform| r.drawModelLit(model, transform);
            return;
        }

        const cheap = assets.mobile and !car_lab and race_car_paint and race_vehicle and
            (shared.terrain.current == .forest_race or shared.terrain.current == .desert_race or shared.terrain.current == .neon_race);
        const opaque_kind: usize = @intFromBool(assets.mobile and !car_lab and if (glass) !cheap else carMaterialsOpaque(model));
        // Only per-material normal overrides use a tangent frame. The
        // default normal texture still gets the full normal matrix.
        const natural = opaque_kind + @as(usize, if (!cheap) 0 else if (race_car_distant) 4 else if (maps.has_tangent_maps) 2 else 6);
        const family: usize = if (cheap and carKindForce() == 1) 5 else if (cheap and carKindForce() == 2) natural | 1 else if (cheap and carKindForce() == 3) (if (race_car_distant) 5 else natural | 1) else natural;
        const fast = !car_lab and !rlgl.rlIsStereoRenderEnabled() and for (model.meshes[0..@intCast(model.meshCount)]) |part| {
            if (part.vaoId == 0) break false;
        } else true;
        const batch = assets.mobile and fast and !glass and transforms.len >= 2 and transforms.len <= 4;
        const plain: usize = if (car_classic) classic_offset else 0;
        const kind = plain + family + @as(usize, if (batch) wheel_offset else 0);
        const cs = r.carShader(kind);
        defer if (finish.skin != 0 and cs.wrap >= 0) rl.SetShaderValue(cs.shader, cs.wrap, &[4]f32{ 0, 0, 0, 0 }, rl.SHADER_UNIFORM_VEC4);
        const linked = cs.shader.id == r.carPrograms()[kind].?.shader.id;
        const bound = &r.car_look_bound[if (linked) kind else plain];
        const folded = cheap or phonePaint();
        const dusk = r.carDusk();
        const dim: f32 = switch (r.environment.id) {
            .dawn, .golden_hour, .overcast => 0.6,
            else => 0,
        };
        const darkness = @max(dusk, r.environment.rain * 0.7, dim);
        const lit_lamps = car_lamps * if (car_classic) darkness * car_night.classic else std.math.lerp(car_night.day, car_night.lamp, darkness) + car_brake * car_night.brake;
        const look = [4]f32{ car_look[0], car_look[1], car_look[2] * (1 - (if (dusk > 0) car_night.dim else 0.54) * r.environment.night) * @as(f32, if (folded and car_wheel) 0.86 else 1), if (cs.photo < 0) car_flake + @as(f32, if (car_wheel and !folded) 2 else 0) else if (studio.atlasActive()) car_photo[1] * car_look[3] else car_photo[1] };

        const state = [5]f32{ look[0], look[1], look[2], look[3], lit_lamps };

        if (bound.* == null or !std.mem.eql(f32, &bound.*.?, &state)) {
            rl.SetShaderValue(cs.shader, cs.shine, &look, rl.SHADER_UNIFORM_VEC4);
            {
                const lift = if (folded) r.carFill() else 1;
                const sky_fill = [4]f32{ r.sky_fill[0] * lift, r.sky_fill[1] * lift, r.sky_fill[2] * lift, lit_lamps };

                rlgl.rlEnableShader(cs.shader.id);
                litUniform(cs.locs.sky_fill, &sky_fill, rl.SHADER_UNIFORM_VEC4);
            }

            bound.* = state;

            const probe_unit = probe_slot;
            const probe_on: f32 = if (!assets.mobile) r.sceneProbe() else if (r.environment.id == .midday and lightbake.probe_count > 0) 1 else 0;

            if (cs.probe >= 0) rl.SetShaderValue(cs.shader, cs.probe, &probe_unit, rl.SHADER_UNIFORM_INT);
            if (cs.probe_on >= 0) rl.SetShaderValue(cs.shader, cs.probe_on, &probe_on, rl.SHADER_UNIFORM_FLOAT);

            const normal_unit: c_int = rl.MATERIAL_MAP_NORMAL;

            if (cs.normal >= 0) rl.SetShaderValue(cs.shader, cs.normal, &normal_unit, rl.SHADER_UNIFORM_INT);
        }

        if (cs.photo >= 0) {
            rlgl.rlActiveTextureSlot(cloud_slot);
            rlgl.rlEnableTexture(studio.tex.id);
            rlgl.rlActiveTextureSlot(0);
        }

        defer if (cs.photo >= 0) {
            rlgl.rlActiveTextureSlot(cloud_slot);
            rlgl.rlEnableTexture(if (r.environment.id == .midday and photo.tex.id != 0 and r.day_clouds == 0) photo.tex.id else cloud_tex);
            rlgl.rlActiveTextureSlot(0);
        };

        if (fast) {
            if (strain.modest and !glass and transforms.len == 1 and car_close) carDepth(model, transforms[0]);

            drawCarMeshes(batch and linked, cs.shader, cs.nrm_ts, cs.coat, model, transforms, maps, glass, finish, cs.wrap);
            return;
        }

        for (transforms) |transform| {
            for (0..@intCast(model.meshCount)) |i| {
                var material = model.materials[@intCast(model.meshMaterial[i])];

                if ((material.maps[0].color.a < 250) != glass) continue;

                material.shader = cs.shader;
                material.maps[rl.MATERIAL_MAP_METALNESS].texture = maps.maskFor(model.meshMaterial[i]);
                if (cs.normal >= 0) material.maps[rl.MATERIAL_MAP_NORMAL].texture = maps.normalFor(model.meshMaterial[i]);

                const ts = maps.tangentFor(model.meshMaterial[i]);

                if (cs.nrm_ts >= 0) rl.SetShaderValue(cs.shader, cs.nrm_ts, &ts, rl.SHADER_UNIFORM_FLOAT);

                if (finish.skin != 0 and cs.wrap >= 0) {
                    const fit = finish.value(model.meshMaterial[i]);
                    rl.SetShaderValue(cs.shader, cs.wrap, &fit, rl.SHADER_UNIFORM_VEC4);
                }
                const coat = maps.coatFor(model.meshMaterial[i]);

                if (cs.coat >= 0) rl.SetShaderValue(cs.shader, cs.coat, &coat, rl.SHADER_UNIFORM_VEC3);
                tally(model.meshes[i], 1);
                rl.DrawMesh(model.meshes[i], material, transform);
            }
        }
    }

    pub fn setSheen(r: *Renderer, k: f32) void {
        if (r.phase == .shadow) return;

        rlgl.rlDrawRenderBatchActive();
        if (sheen_loc[0] == -2) sheen_loc = .{ rl.GetShaderLocation(r.lit, "sheen"), rl.GetShaderLocation(r.lit_open, "sheen") };

        rl.SetShaderValue(r.lit, sheen_loc[0], &k, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_open, sheen_loc[1], &k, rl.SHADER_UNIFORM_FLOAT);
    }

    fn emissionColor(map: rl.MaterialMap) [3]f32 {
        const gain: f32 = if (map.value > 0) map.value else 1;
        return [3]f32{ @as(f32, @floatFromInt(map.color.r)) / 255 * gain, @as(f32, @floatFromInt(map.color.g)) / 255 * gain, @as(f32, @floatFromInt(map.color.b)) / 255 * gain };
    }

    fn emission(r: *Renderer, material: rl.Material) void {
        const map = material.maps[rl.MATERIAL_MAP_EMISSION];
        const glow = emissionColor(map);
        const lit = glow[0] + glow[1] + glow[2] > 0;

        if (emission_loc[0][0] == -2) {
            for ([2]rl.Shader{ r.lit, r.lit_open }, 0..) |sh, k| emission_loc[k] = .{ rl.GetShaderLocation(sh, "emissive"), rl.GetShaderLocation(sh, "emissionMap") };
        }

        if (!lit and !emission_on) return;

        const unit: c_int = emission_slot;
        const tex = if (map.texture.id > 1) map.texture.id else rlgl.rlGetTextureIdDefault();

        if (lit) {
            rlgl.rlActiveTextureSlot(emission_slot);
            rlgl.rlEnableTexture(tex);
            rlgl.rlActiveTextureSlot(0);
        }

        for ([2]rl.Shader{ r.lit, r.lit_open }, 0..) |sh, k| {
            rl.SetShaderValue(sh, emission_loc[k][0], &glow, rl.SHADER_UNIFORM_VEC3);
            if (lit) rl.SetShaderValue(sh, emission_loc[k][1], &unit, rl.SHADER_UNIFORM_INT);
        }

        emission_on = lit;
    }

    fn emissionOff(r: *Renderer) void {
        if (!emission_on) return;

        const off = [3]f32{ 0, 0, 0 };

        for ([2]rl.Shader{ r.lit, r.lit_open }, 0..) |sh, k| rl.SetShaderValue(sh, emission_loc[k][0], &off, rl.SHADER_UNIFORM_VEC3);
        emission_on = false;
    }

    pub fn gunMaps(r: *Renderer, on: bool) void {
        if (r.phase != .main) return;

        if (gun_mr_loc[0][0] == -2) {
            for ([2]rl.Shader{ r.lit, r.lit_open }, 0..) |sh, k| gun_mr_loc[k] = .{ rl.GetShaderLocation(sh, "gunMr"), rl.GetShaderLocation(sh, "partMask") };
        }

        r.gun_mr = on;

        if (!on) r.gunMr(0);
    }

    pub fn gloveLight(r: *Renderer, on: bool) void {
        if (assets.mobile or r.phase != .main or gun_mr_loc[1][0] < 0) return;

        const value: f32 = if (on) 0.25 else 0;
        rl.SetShaderValue(r.lit_open, gun_mr_loc[1][0], &value, rl.SHADER_UNIFORM_FLOAT);

        const held = if (r.inst_lighting) |lighting| lighting.params else return;
        const params = if (on) r.gloveParams(held) else held;

        rlgl.rlEnableShader(r.lit_open.id);
        litUniform(r.open_locs.pbr_look, &params.pbr, rl.SHADER_UNIFORM_VEC4);
        litUniform(r.open_locs.irr_down, &params.irradiance_down, rl.SHADER_UNIFORM_VEC3);

        if (r.open_locs.irr_sh >= 0) rlgl.rlSetUniform(r.open_locs.irr_sh, &params.irradiance, rl.SHADER_UNIFORM_VEC3, 9);
    }

    fn gunMr(r: *Renderer, texture: c_uint) void {
        r.gunMrMode(texture, true);
    }

    fn gunMrMode(r: *Renderer, texture: c_uint, ao_in_r: bool) void {
        const on: f32 = if (texture == 0) 0 else if (gun_albedo >= 1) 2 else if (r.forged_metal) 4 else if (ao_in_r) (if (r.armour) 1.25 else 1) else 3;
        const unit: c_int = part_slot;

        if (texture != 0) {
            rlgl.rlActiveTextureSlot(part_slot);
            rlgl.rlEnableTexture(texture);
            rlgl.rlActiveTextureSlot(0);
        }

        for ([2]rl.Shader{ r.lit, r.lit_open }, 0..) |sh, k| {
            rl.SetShaderValue(sh, gun_mr_loc[k][0], &on, rl.SHADER_UNIFORM_FLOAT);
            if (on > 0) rl.SetShaderValue(sh, gun_mr_loc[k][1], &unit, rl.SHADER_UNIFORM_INT);
        }
    }

    pub fn fillBoost(r: *Renderer, k: f32) void {
        if (r.phase != .main) return;

        rlgl.rlDrawRenderBatchActive();
        r.relightActors(k);

        var irr = r.irr_last;

        for (&irr) |*row| {
            for (row) |*v| v.* *= k;
        }

        const down = irrDown(irr);

        for ([2]rl.Shader{ r.lit, r.lit_open }, [2]Locs{ r.locs, r.open_locs }) |sh, l| {
            if (l.irr_sh >= 0) rl.SetShaderValueV(sh, l.irr_sh, &irr, rl.SHADER_UNIFORM_VEC3, 9);
            if (l.irr_down >= 0) rl.SetShaderValue(sh, l.irr_down, &down, rl.SHADER_UNIFORM_VEC3);
        }
    }

    pub fn ambientBoost(r: *Renderer, k: f32) void {
        if (r.phase == .shadow) return;

        rlgl.rlDrawRenderBatchActive();

        const v = r.env_scale * k;

        r.litPair("env_scale", &v, rl.SHADER_UNIFORM_FLOAT);
    }

    pub fn viewmodelProjection(r: *Renderer) void {
        if (r.phase == .shadow) return;

        rlgl.rlDrawRenderBatchActive();

        const w: f64 = @floatFromInt(@max(1, rlgl.rlGetFramebufferWidth()));
        const h: f64 = @floatFromInt(@max(1, rlgl.rlGetFramebufferHeight()));
        const scene = rlgl.rlGetMatrixProjection();
        const aspect: f64 = if (scene.m0 > 0.0001) scene.m5 / scene.m0 else w / h;
        const f = vmFrustum(aspect);
        const near: f64 = @max(0.02, vm_near);
        const sx = f.sx;
        const sy = f.sy;
        const top = near * f.tan_half / f.size;
        const right = top * aspect;

        rlgl.rlMatrixMode(rlgl.RL_PROJECTION);
        rlgl.rlLoadIdentity();
        rlgl.rlFrustum(-right * (1 + sx), right * (1 - sx), -top * (1 + sy), top * (1 - sy), near, 50);
        rlgl.rlMatrixMode(rlgl.RL_MODELVIEW);
    }

    pub fn clearDepth(r: *Renderer) void {
        if (r.phase == .shadow) {
            r.skip = true;

            return;
        }

        rlgl.rlDrawRenderBatchActive();

        const flat: f32 = 0;

        r.litPair("prism", &flat, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_inst, r.inst_locs.prism, &flat, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit, rl.GetShaderLocation(r.lit, "courtyard"), &flat, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_open, rl.GetShaderLocation(r.lit_open, "courtyard"), &flat, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(r.lit_inst, rl.GetShaderLocation(r.lit_inst, "courtyard"), &flat, rl.SHADER_UNIFORM_FLOAT);

        // Foreground depth is confined to the first 5% of the depth range.
        // Resolve once after it is drawn and reject it in the contact pass.
        if (r.in_post) r.vm_pass = true;

        r.drawing_viewmodel = true;
        r.heldLight(true);
        if (r.scenery.hands) |*hands| hands.ready = false;
        for (&r.scenery.gun_programs) |*slot| {
            if (slot.*) |*prog| prog.ready = false;
        }
        glproc.depthRange(0, 0.05);
    }

    pub fn resumeWorld(r: *Renderer, projection: rlgl.Matrix) void {
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlSetMatrixProjection(projection);
        glproc.depthRange(0, 1);
        r.drawing_viewmodel = false;
        r.heldLight(false);
    }

    pub fn end(r: *Renderer) void {
        r.drawing_viewmodel = false;
        if (r.phase == .shadow) return;

        r.heldLight(false);

        rlgl.rlDrawRenderBatchActive();
        glproc.depthRange(0, 1);
        rlgl.rlEnableColorBlend();
        rlgl.rlActiveTextureSlot(shadow_slot);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(dyn_slot);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(env_slot);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(0);
        rl.EndMode3D();

        if (!r.in_post) {
            if (!assets.mobile and surfaceaudit.enabled) surfaceaudit.capture(null);
            return;
        }

        if (!r.fx.resolve()) {
            r.in_post = false;
            speed_blur = 0;
            return;
        }
        if (!assets.mobile and surfaceaudit.enabled) surfaceaudit.capture(r.fx.scene_fbo);
        rlgl.rlDisableFramebuffer();

        // Sky and material shaders already applied the weather grade.
        var tint = [3]f32{ 1, 1, 1 };
        if (shared.terrain.sea()) |s| {
            if (cull_eye.y < s.level and shared.terrain.waterSurface(cull_eye.x, cull_eye.z) != null) {
                const k = shared.terrain.smooth(0, 0.28, s.level - cull_eye.y);
                tint[0] *= 1 - 0.49 * k;
                tint[1] *= 1 - 0.08 * k;
                tint[2] *= 1 + 0.05 * k;
            }
        }
        r.fx.finish(.{
            .water_tint = tint,
            .daylight = switch (r.environment.id) {
                .midday, .overcast, .golden_hour, .dawn => shared.terrain.current != .neon and shared.terrain.current != .neon_race,
                else => false,
            },
            .bloom = if (r.bloom) r.bloom_strength * bloom_k else 0,
            .ao = if (r.ssao) r.ao_strength else 0,
            .vm_mask = r.vm_pass,
            .fxaa = r.fxaa,
        });
        r.in_post = false;
    }
};

pub var haze_tint: [3]f32 = .{ 1, 1, 1 };

fn hazeColor(r: *const Renderer, cam: rl.Camera3D) [3]f32 {
    const delta = Vec3{ .x = cam.target.x - cam.position.x, .y = cam.target.y - cam.position.y, .z = cam.target.z - cam.position.z };
    const span = delta.length();
    const look = if (span > 1e-4 and std.math.isFinite(span)) delta.scale(1 / span) else Vec3{ .z = 1 };

    if (shared.terrain.current == .alpine and r.environment.id == .midday) return .{ 0.68, 0.84, 0.965 };

    if (photo.sky) |sky| {
        if (photo.tex.id != 0) {
            var c = gradeLinear(r, photo.horizon(sky, look, r.sun_dir));

            // The photographed horizon already contains sunlight. Leave room
            // for airFog's directional term without clipping the distant pines.
            if (shared.terrain.current == .forest_race) {
                const peak = @max(c[0], c[1], c[2]);
                const scale = 1 / (1 + 0.95 * @max(peak - 0.65, 0));
                for (&c) |*channel| channel.* *= scale;
            }

            for (&c, haze_tint) |*o, t| o.* *= t;

            return c;
        }
    }

    const s = std.math.clamp(look.dot(r.sun_dir) * 0.5 + 0.5, 0, 1);
    const cool = [3]f32{ 0.95, 0.98, 1.04 };
    const warm = [3]f32{ 1.07, 1.0, 0.9 };
    const blue = [3]f32{ 0.42, 0.62, 0.9 };
    const k = 0.18 + 0.1 * r.haze;
    var out: [3]f32 = undefined;

    for (&out, 0..) |*c, i| {
        const base = r.fog_color[i] + (blue[i] - r.fog_color[i]) * k;
        const tint = cool[i] + (warm[i] - cool[i]) * s * s;

        c.* = base * (1 + (tint - 1) * r.haze) * haze_tint[i];
    }

    return out;
}

const frontier_frame: Vec3 = .{ .x = -0.3812, .y = 0.3051, .z = 0.8727 };
var shadow_frame: ?Vec3 = null;

fn lightAxes(sun: Vec3) [2]Vec3 {
    const look = sun.neg();
    const side = look.cross(.{ .y = 1 }).normalize();

    return .{ side, side.cross(look) };
}

fn frameView(sun: Vec3, axes: [2]Vec3, focus: Vec3, back: f32, snap: f32) void {
    var rows: [2]Vec3 = undefined;
    var offsets: [2]f32 = undefined;

    for (axes, &rows, &offsets) |axis, *row, *offset| {
        row.* = axis.sub(.{ .y = axis.dot(sun) / sun.y });
        offset.* = @round(focus.dot(row.*) / snap) * snap;
    }

    rlgl.rlSetMatrixModelview(retype(rlgl.Matrix, rl.Matrix{
        .m0 = rows[0].x,
        .m4 = rows[0].y,
        .m8 = rows[0].z,
        .m12 = -offsets[0],
        .m1 = rows[1].x,
        .m5 = rows[1].y,
        .m9 = rows[1].z,
        .m13 = -offsets[1],
        .m2 = sun.x,
        .m6 = sun.y,
        .m10 = sun.z,
        .m14 = -sun.dot(focus) - back,
        .m3 = 0,
        .m7 = 0,
        .m11 = 0,
        .m15 = 1,
    }));
}

fn lightOrtho(hw: f32, hh: f32) void {
    rlgl.rlMatrixMode(rlgl.RL_PROJECTION);
    rlgl.rlLoadIdentity();
    rlgl.rlOrtho(-hw, hw, -hh, hh, rlgl.rlGetCullDistanceNear(), rlgl.rlGetCullDistanceFar());
    rlgl.rlMatrixMode(rlgl.RL_MODELVIEW);
}

fn retype(comptime T: type, value: anytype) T {
    const bytes = std.mem.toBytes(value);

    return std.mem.bytesToValue(T, &bytes);
}

const Sun = struct {
    dir: Vec3,
    color: [3]f32,
    env_scale: f32,
};

fn replaceAll(comptime src: []const u8, comptime from: []const u8, comptime to: []const u8) []const u8 {
    comptime {
        @setEvalBranchQuota(4_000_000);

        const at = findText(src, 0, from) orelse return src;
        const rest = at + from.len;

        if (findText(src, rest, from) == null) return src[0..at] ++ to ++ src[rest..];

        return src[0..at] ++ to ++ replaceAll(src[rest..], from, to);
    }
}

fn findText(comptime text: []const u8, comptime start: usize, comptime needle: []const u8) ?usize {
    comptime {
        const last = needle.len - 1;
        var skip: [256]usize = @splat(needle.len);

        for (needle[0..last], 0..) |byte, i| skip[byte] = last - i;

        const jump = skip;
        var from = start;

        while (from + last < text.len) {
            const block = text[from..][0..@min(text.len - from, 1024 + needle.len)].*;
            var at: usize = 0;

            while (at + last < block.len) : (at += jump[block[at + last]]) {
                if (block[at + last] == needle[last] and std.mem.eql(u8, block[at..][0..needle.len], needle)) return from + at;
            }

            from += at;
        }

        return null;
    }
}

pub fn shader(comptime vs: [:0]const u8, comptime fs: [:0]const u8) rl.Shader {
    return shaderPrecision(vs, fs, false);
}

pub fn mediumShader(comptime vs: [:0]const u8, comptime fs: [:0]const u8) rl.Shader {
    return shaderPrecision(vs, fs, true);
}

fn fastSource(comptime fs: [:0]const u8) [:0]const u8 {
    const defines = (if (assets.mobile) "\n#define SINGLE_DYNAMIC_TAP\n#define NO_PBR_VIEW\n#define MOBILE_ENV" else "\n#define GRADED_VOLUME") ++
        (if (@import("build_info").fx_switches) "\n#define FXSW" else "");
    return "#version 330" ++ defines ++ fs["#version 330".len..];
}

fn fastShader(comptime vs: [:0]const u8, comptime fs: [:0]const u8) rl.Shader {
    return shaderPrecision(vs, comptime fastSource(fs), true);
}

fn mapShader(comptime vs: [:0]const u8, comptime fs: [:0]const u8, defines: []const u8) rl.Shader {
    const es = assets.mobile or std.c.getenv("DF_ES_SHADERS") != null;
    const v: [:0]const u8 = if (es) essl.vertex(vs) else vs;
    const f: [:0]const u8 = if (es) essl.fragment(vs, comptime fastSource(fs), true) else comptime fastSource(fs);
    // Select the fallback before linking. There is no runtime branch
    // or analytic path in eligible daytime programs on supported devices.
    const use_volume = assets.mobile and (std.mem.indexOf(u8, defines, "#define NO_AIR_FOG") != null or
        std.mem.indexOf(u8, defines, "#define NO_RAIN") != null);
    if (use_volume and !display_attempted and tone_desat == display_desat) {
        display_attempted = true;
        display_lut = makeDisplayLut(.{ 0, 1, 0, 0 });
        glBindTexture(gl_texture_3d, 0);
    }
    var buf: [4096]u8 = undefined;
    const flags = if (use_volume and (display_lut == 0 or tone_desat != display_desat))
        std.fmt.bufPrint(&buf, "#define ANALYTIC_TONE\n{s}", .{defines}) catch return std.mem.zeroes(rl.Shader)
    else
        defines;
    const sh = linkShader(v, f, flags);

    if (sh.id == rlgl.rlGetShaderIdDefault()) return std.mem.zeroes(rl.Shader);

    return sh;
}

fn mapDefines(buf: []u8, weather: []const u8) ?[]const u8 {
    const t = terrainlib;
    const map = shared.terrain.current;
    const prism: f32 = if (map == .prism) 1 else 0;
    const courtyard: f32 = if (map == .courtyard) 1 else 0;
    const dry = if (shared.terrain.sea() == null) "#define MAP_DRY\n" else "";

    return std.fmt.bufPrint(buf, "{s}#define MAP_CONST\n{s}#define MAP_PRISM float({d})\n#define MAP_COURTYARD float({d})\n#define MAP_NORMAL vec4({d}, {d}, {d}, {d})\n#define MAP_SNOW vec4({d}, {d}, {d}, {d})\n#define MAP_PAVE vec4({d}, {d}, {d}, {d})\n#define MAP_EVEN vec4({d}, {d}, {d}, {d})\n", .{
        weather,
        dry,
        prism,
        courtyard,
        t.normal[0],
        t.normal[1],
        t.normal[2],
        t.normal[3],
        t.snow[0],
        t.snow[1],
        t.snow[2],
        t.snow[3],
        t.pave[0],
        t.pave[1],
        t.pave[2],
        t.pave[3],
        t.even[0],
        t.even[1],
        t.even[2],
        t.even[3],
    }) catch null;
}

fn terrainLean() bool {
    return terrainlib.pave[3] == 0 and terrainlib.even[0] == 0 and terrainlib.even[1] == 0 and terrainlib.normal[2] >= 1 and terrainlib.snow[3] == 0;
}

fn thrifty(text: [:0]const u8) ?[:0]u8 {
    if (!std.mem.startsWith(u8, text, "#version")) return null;

    const cut = (std.mem.indexOfScalar(u8, text, '\n') orelse return null) + 1;

    return std.mem.concatWithSentinel(std.heap.c_allocator, u8, &.{ text[0..cut], "#define THRIFT\n", text[cut..] }, 0) catch null;
}

fn thriftShader(v: [:0]const u8, f: [:0]const u8) rl.Shader {
    const vertex = thrifty(v) orelse return rl.LoadShaderFromMemory(v, f);
    defer std.heap.c_allocator.free(vertex);

    const fragment = thrifty(f) orelse return rl.LoadShaderFromMemory(v, f);
    defer std.heap.c_allocator.free(fragment);

    return rl.LoadShaderFromMemory(vertex, fragment);
}

fn loadProgram(v: [:0]const u8, f: [:0]const u8) rl.Shader {
    if (assets.mobile and f.len >= 4096) return programcache.load(v, f);

    const lean = if (assets.mobile) false else strain.plain or settings.map_detail < settings.max_map_detail;
    const sh = if (lean) thriftShader(v, f) else rl.LoadShaderFromMemory(v, f);

    @import("noiselib.zig").attach(sh);
    @import("leafgaps.zig").attach(sh);

    return sh;
}

pub fn surfaceOff() u32 {
    return @intFromFloat(@max(@import("walkcam.zig").setting("DF_SURF", "debug.df.surf") orelse 0, 0));
}

fn surfaceDefines(lit: bool) []const u8 {
    if (!lit) return "";

    const off = surfaceOff();
    const flags = struct {
        var buf: [512]u8 = undefined;
    };
    const grain = wallGrain(shared.terrain.current);

    return std.fmt.bufPrint(&flags.buf, "#define MAP_ROUGH float({d})\n#define MAP_DESAT float({d})\n#define MAP_GRAIN vec3({d}, {d}, {d})\n{s}{s}{s}{s}{s}{s}", .{
        rough_env,
        env_desat,
        grain[0],
        grain[1],
        grain[2],
        if (off & 128 != 0) "#define NO_DRESS\n" else "",
        if (assets.mobile or off & 2 != 0) "#define NO_SPEC_AA\n" else "",
        if (off & 8 != 0) "#define NO_SPEC_BOUNCE\n" else "",
        if (off & 32 != 0) "#define NO_GLASS_SKY\n" else "",
        if (off & 64 != 0) "#define OLD_WALL\n" else "",
        if (!assets.mobile and off & 256 == 0 and settings.map_detail < settings.max_map_detail) "#define SPARE\n" else "",
    }) catch "";
}

// The lighting library has no stage-dependent precision substitutions. Insert
// its single shared copy at link time, after the per-program declarations.
fn testTurf(f: [:0]const u8) ?[:0]u8 {
    const path = std.c.getenv("DF_TURF") orelse return null;
    const a = std.mem.indexOf(u8, f, "vec3 turfFloor(") orelse return null;
    const z = std.mem.indexOfPos(u8, f, a, "\n}\n") orelse return null;
    const text = rl.LoadFileText(path) orelse return null;

    defer rl.UnloadFileText(text);

    return std.mem.concatWithSentinel(std.heap.c_allocator, u8, &.{ f[0..a], std.mem.span(@as([*:0]const u8, @ptrCast(text))), f[z + 3 ..] }, 0) catch null;
}

const Tuned = struct {
    shader: rl.Shader,
    locs: Locs,
    inst: [inst_names.len]c_int,

    fn make(k: usize) Tuned {
        const program = instProgram(switch (k) {
            0 => fastShader(lit_inst_vs, lit_fs_plain),
            1 => fastShader(lit_inst_vs, lit_fs_plain_cut),
            2 => fastShader(lit_inst_vs, lit_fs_plain_eq),
            else => sceneryShader(prop_sources[0..prop_variants], 0, false, .weather),
        });

        attachSky(program.shader);

        return .{ .shader = program.shader, .locs = locsFor(program.shader), .inst = program.locs };
    }
};

var tuned_sets: [2][4]?Tuned = @splat(@splat(null));

fn linkShader(v_in: [:0]const u8, f_in: [:0]const u8, defines: []const u8) rl.Shader {
    const f: [:0]const u8 = testTurf(f_in) orelse f_in;
    const at = std.mem.indexOf(u8, f, library_marker);
    const stored = std.mem.indexOf(u8, defines, "#define GROUND_CACHED") != null or std.mem.indexOf(u8, defines, "#define GROUND_PAGE") != null;
    const foliage = std.mem.indexOf(u8, f[0..@min(f.len, 400)], "#define LIT_LEAF") != null;
    const soft = strain.modest or (strain.plain and foliage and !assets.mobile);
    const plain = if (strain.plain and !stored and !(foliage and !assets.mobile) and std.mem.indexOf(u8, defines, "#define WATER_PLACE") == null and std.mem.indexOf(u8, f, "WEAK_CARD") != null) (if (std.mem.indexOf(u8, defines, "#define STRATA") != null) "#define PLAIN_SURFACE\n" else "#define WEAK_CARD\n") else "";
    if (at == null and defines.len == 0 and plain.len == 0) {
        if (!assets.mobile and surfaceaudit.enabled and std.mem.indexOf(u8, f, "#define FLORA_BLADE") != null) {
            const measured = surfaceaudit.bladeShader(f) catch return loadProgram(v_in, f);
            defer std.heap.c_allocator.free(measured);
            return loadProgram(v_in, measured);
        }
        return loadProgram(v_in, f);
    }
    const cut = (std.mem.indexOfScalar(u8, f, '\n') orelse return std.mem.zeroes(rl.Shader)) + 1;
    const end = at orelse f.len;
    const tail = if (at) |offset| f[offset + library_marker.len ..] else "";
    const leafy = soft and at != null and foliage and std.mem.indexOf(u8, f[0..@min(f.len, 400)], "#define FLORA") == null and std.mem.indexOf(u8, v_in, "#ifdef LEAF_VERTEX") != null;
    const spare = if ((strain.plain or settings.map_detail < settings.max_map_detail) and stored and !assets.mobile) "#define LOW_GROUND\n" else "";
    const modest = if (leafy) "#define MODEST\n#define LEAF_VERTEX\n" else if ((soft or (strain.plain and stored)) and at != null) "#define MODEST\n" else "";
    const first = (std.mem.indexOfScalar(u8, v_in, '\n') orelse 0) + 1;
    const raised = if (leafy) std.mem.concatWithSentinel(std.heap.c_allocator, u8, &.{ v_in[0..first], "#define LEAF_VERTEX\n", v_in[first..] }, 0) catch return std.mem.zeroes(rl.Shader) else null;
    defer if (raised) |text| std.heap.c_allocator.free(text);
    const v = raised orelse v_in;
    const src = std.mem.concatWithSentinel(std.heap.c_allocator, u8, &.{ f[0..cut], plain, modest, spare, surfaceDefines(at != null), defines, f[cut..end], if (at != null) light_library else "", tail }, 0) catch return std.mem.zeroes(rl.Shader);
    defer std.heap.c_allocator.free(src);
    if (!assets.mobile and surfaceaudit.enabled) {
        if (surfaceaudit.instrument(src) catch null) |measured| {
            defer std.heap.c_allocator.free(measured);
            return loadProgram(v, measured);
        }
    }
    return loadProgram(v, src);
}

fn shaderPrecision(comptime vs: [:0]const u8, comptime fs: [:0]const u8, comptime fast: bool) rl.Shader {
    if (assets.mobile or std.c.getenv("DF_ES_SHADERS") != null) return linkShader(essl.vertex(vs), essl.fragment(vs, fs, fast), "");

    return linkShader(vs, fs, "");
}

fn lowRange(image: *rl.Image) f32 {
    const range: f32 = 4;

    if (image.format != rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32 or image.data == null) return 1;

    const n: usize = @intCast(image.width * image.height * 3);
    const px: [*]f32 = @ptrCast(@alignCast(image.data));

    for (px[0..n]) |*v| v.* = @min(v.* / range, 1);

    rl.ImageFormat(image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    return range;
}

fn findSun(image: rl.Image) Sun {
    const fallback: Sun = .{ .dir = (Vec3{ .x = 0.45, .y = 0.8, .z = 0.35 }).normalize(), .color = .{ 3.2, 3.0, 2.7 }, .env_scale = 1 };

    if (image.format != rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32 or image.data == null) return fallback;

    const w: usize = @intCast(image.width);
    const h: usize = @intCast(image.height);
    const px: [*]const f32 = @ptrCast(@alignCast(image.data));
    var best: f32 = 0;
    var best_x: usize = 0;
    var best_y: usize = 0;
    var total: f64 = 0;
    var count: f64 = 0;
    var y: usize = 0;

    while (y < h / 2) : (y += 1) {
        var x: usize = 0;

        while (x < w) : (x += 1) {
            const i = (y * w + x) * 3;
            const lum = px[i] * 0.2126 + px[i + 1] * 0.7152 + px[i + 2] * 0.0722;

            if (lum > best) {
                best = lum;
                best_x = x;
                best_y = y;
            }

            if (lum < 50) {
                total += lum;
                count += 1;
            }
        }
    }

    const u = (@as(f32, @floatFromInt(best_x)) + 0.5) / @as(f32, @floatFromInt(w));
    const v = (@as(f32, @floatFromInt(best_y)) + 0.5) / @as(f32, @floatFromInt(h));
    const theta = v * std.math.pi;
    const phi = (u - 0.5) * 2 * std.math.pi;
    var dir: Vec3 = .{ .x = @sin(theta) * @cos(phi), .y = @cos(theta), .z = @sin(theta) * @sin(phi) };

    if (dir.y < 0.25) dir = (Vec3{ .x = dir.x, .y = 0.25, .z = dir.z }).normalize();

    const i = (best_y * w + best_x) * 3;
    const peak = @max(px[i], @max(px[i + 1], px[i + 2]));
    const avg: f32 = if (count > 0) @floatCast(total / count) else 1;

    return .{
        .dir = dir.normalize(),
        .color = .{ px[i] / peak * 2.0, px[i + 1] / peak * 2.0, px[i + 2] / peak * 2.0 },
        .env_scale = 0.5 / @max(avg, 0.01),
    };
}

const post_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\out vec2 uv;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    gl_Position = vec4(vertexPosition.xy, 0.0, 1.0);
    \\}
;

const down_fs =
    \\#version 330
    \\in vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D src;
    \\uniform vec2 texel;
    \\uniform float prefilter;
    \\uniform float threshold;
    \\void main() {
    \\    vec3 s0 = texture(src, uv).rgb;
    \\    vec3 s1 = texture(src, uv + vec2(-1.0, -1.0) * texel).rgb;
    \\    vec3 s2 = texture(src, uv + vec2(1.0, -1.0) * texel).rgb;
    \\    vec3 s3 = texture(src, uv + vec2(-1.0, 1.0) * texel).rgb;
    \\    vec3 s4 = texture(src, uv + vec2(1.0, 1.0) * texel).rgb;
    \\    vec3 c;
    \\    if (prefilter > 0.5) {
    \\        // A weighted mean cannot exceed its largest input. Below the soft
    \\        // knee the result is zero, including the entire downsample footprint.
    \\        vec3 peak = max(max(max(s0, s1), max(s2, s3)), s4);
    \\        if (max(peak.r, max(peak.g, peak.b)) < pow(0.5 * threshold, 1.0 / 2.2)) {
    \\            finalColor = vec4(0.0, 0.0, 0.0, 1.0);
    \\            return;
    \\        }
    \\        s0 = pow(clamp(s0, 0.0, 1.0), vec3(2.2));
    \\        s1 = pow(clamp(s1, 0.0, 1.0), vec3(2.2));
    \\        s2 = pow(clamp(s2, 0.0, 1.0), vec3(2.2));
    \\        s3 = pow(clamp(s3, 0.0, 1.0), vec3(2.2));
    \\        s4 = pow(clamp(s4, 0.0, 1.0), vec3(2.2));
    \\        vec3 lw = vec3(0.2126, 0.7152, 0.0722);
    \\        float w0 = 2.0 / (1.0 + dot(min(s0, vec3(24.0)), lw));
    \\        float w1 = 0.5 / (1.0 + dot(min(s1, vec3(24.0)), lw));
    \\        float w2 = 0.5 / (1.0 + dot(min(s2, vec3(24.0)), lw));
    \\        float w3 = 0.5 / (1.0 + dot(min(s3, vec3(24.0)), lw));
    \\        float w4 = 0.5 / (1.0 + dot(min(s4, vec3(24.0)), lw));
    \\        c = (s0 * w0 + s1 * w1 + s2 * w2 + s3 * w3 + s4 * w4) / (w0 + w1 + w2 + w3 + w4);
    \\    } else {
    \\        c = s0 * 0.5 + (s1 + s2 + s3 + s4) * 0.125;
    \\    }
    \\    if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0);
    \\    if (prefilter > 0.5) {
    \\        c = clamp(c, vec3(0.0), vec3(24.0));
    \\        float br = max(c.r, max(c.g, c.b));
    \\        float knee = threshold * 0.5;
    \\        float soft = clamp(br - threshold + knee, 0.0, 2.0 * knee);
    \\        soft = soft * soft / (4.0 * knee + 1e-4);
    \\        c *= max(soft, br - threshold) / max(br, 1e-4);
    \\        c = min(c, vec3(40.0));
    \\    }
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const up_fs =
    \\#version 330
    \\in vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D src;
    \\uniform vec2 texel;
    \\void main() {
    \\    // The [1,2,1] tent spans four source texels at fractional phase f.
    \\    // Pair (1-f,2-f) and (1+f,f) on each axis using bilinear interpolation.
    \\    // This also covers the odd-sized levels of the pyramid.
    \\    vec2 f = fract(uv / texel - 0.5);
    \\    vec2 a = 3.0 - 2.0 * f, b = 1.0 + 2.0 * f;
    \\    vec2 lo = uv + ((2.0 - f) / a - 1.0 - f) * texel;
    \\    vec2 hi = uv + (1.0 + f / b - f) * texel;
    \\    vec3 c = texture(src, lo).rgb * (a.x * a.y);
    \\    c += texture(src, hi).rgb * (b.x * b.y);
    \\    c += texture(src, vec2(lo.x, hi.y)).rgb * (a.x * b.y);
    \\    c += texture(src, vec2(hi.x, lo.y)).rgb * (b.x * a.y);
    \\    finalColor = vec4(c / 16.0, 1.0);
    \\}
;

const contact_lin =
    \\float lin(float d) {
    \\    float z = d * 2.0 - 1.0;
    \\    return 2.0 * clip.x * clip.y / (clip.y + clip.x - z * (clip.y - clip.x));
    \\}
;

const contact_source =
    \\// A depth ramp on a flat wall cancels between opposite taps. Only
    \\// nearby concavities shade the receiver. Never sample across the gun.
    \\float contactTap(vec2 q, float z, float radius) {
    \\    float d = texture(depthTex, q).r;
    \\    float v = (z - lin(d)) / radius;
    \\    return clamp(v, -1.0, 1.0) * (1.0 - smoothstep(0.6, 1.4, abs(v))) * step(0.055, d);
    \\}
    \\float contactShade() {
    \\    float d = texture(depthTex, uv).r;
    \\    float z = lin(d);
    \\    if (z > 70.0 || (vmMask > 0.5 && d <= 0.055)) return 1.0;
    \\    vec2 px = 1.0 / vec2(textureSize(depthTex, 0));
    \\    float r = clamp(contactParams.x * contactParams.y / max(z, 0.5), 2.0, 17.0);
    \\    float sum = 0.0;
    \\    const vec2 taps[4] = vec2[4](vec2(0.39,0.0), vec2(0.0,0.39), vec2(0.71,0.71), vec2(0.71,-0.71));
    \\    for (int i=0; i<4; ++i) {
    \\        if (float(i) >= contactPairs) break;
    \\        vec2 o = taps[i] * px * r;
    \\        float pair = contactTap(uv + o, z, contactParams.x) + contactTap(uv - o, z, contactParams.x);
    \\        sum += max(pair - 0.032, 0.0);
    \\    }
    \\    return 1.0 - min(sum * (0.42 / contactPairs * contactParams.z), 0.58) * (1.0 - smoothstep(26.0,70.0,z));
    \\}
;

const contact_fs =
    \\#version 330
    \\vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D depthTex;
    \\uniform vec3 contactParams;
    \\uniform float contactPairs;
    \\uniform float vmMask;
    \\uniform vec2 clip;
    \\
++ "\n" ++ contact_lin ++ "\n" ++ contact_source ++ "\n" ++
    \\void main() {
    \\    uv = (floor(gl_FragCoord.xy) * 2.0 + 0.5) / vec2(textureSize(depthTex, 0));
    \\    float depth = lin(texture(depthTex, uv).r);
    \\    finalColor = vec4(contactShade(), depth, 0.0, 1.0);
    \\}
;

const composite_fs =
    \\in vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform sampler2D depthTex;
    \\uniform vec3 contactParams;
    \\uniform float contactPairs;
    \\uniform sampler2D bloomTex;
    \\uniform sampler2D streetGlow;
    \\uniform vec3 waterTint;
    \\uniform float bloomStrength;
    \\uniform float aoStrength;
    \\uniform float rawOut;
    \\uniform float vmMask;
    \\uniform float sharpen;
    \\uniform float speedBlur;
    \\uniform vec3 motionAxis;
    \\uniform vec2 flowProj;
    \\uniform vec4 carFlow[12];
    \\uniform vec3 roadUp;
    \\uniform vec2 roadProj;
    \\uniform vec2 clip;
    \\uniform float modest;
    \\uniform sampler2D contactTex;
    \\uniform float contactReady;
    \\uniform float smoothing;
    \\
++ "\n" ++ contact_lin ++ "\n" ++
    \\vec3 streetReflection(float film) {
    \\    float z = lin(texture(depthTex, uv).r);
    \\    vec3 incident = vec3((uv * 2.0 - 1.0) * roadProj, 1.0);
    \\    vec3 ray = reflect(incident, roadUp);
    \\    if (z > 68.0 || ray.z < 0.05) return vec3(0.0);
    \\    vec2 end = 0.5 + 0.5 * ray.xy / (ray.z * roadProj);
    \\    vec2 stepUV = end - uv;
    \\    // Integrate a broad band around the horizon. A single ray hit would
    \\    // stamp the silhouettes of signs and pickups into the asphalt.
    \\    vec3 light = vec3(0.0);
    \\    for (int k = -2; k <= 2; ++k) {
    \\        float t = 0.51 + float(k) * 0.093;
    \\        vec2 q = uv + stepUV * t;
    \\        float border = 0.5 - max(abs(q.x - 0.5), abs(q.y - 0.5));
    \\        float weight = (3.0 - abs(float(k))) * smoothstep(0.0, 0.055, border);
    \\        light += texture(streetGlow, q).rgb * weight;
    \\    }
    \\    float incidence = abs(dot(roadUp, normalize(incident)));
    \\    float fade = (1.0 - smoothstep(0.24, 0.72, incidence)) * (1.0 - smoothstep(42.0, 68.0, z));
    \\    return light * (film * fade * (1.45 / 9.0));
    \\}
    \\
++ "\n" ++ contact_source ++ "\n" ++
    \\#ifdef LEAN
    \\float contactSpread(float z) {
    \\    if (z > 70.0) return 1.0;
    \\    highp vec2 at = uv + 0.5 / vec2(textureSize(depthTex, 0));
    \\    vec2 one = textureLod(contactTex, at, 0.0).rg;
    \\    if (abs(one.y - z) < 0.012 * z) return one.x;
    \\    vec4 gap = abs(textureGather(contactTex, at, 1) - z);
    \\    vec4 shade = textureGather(contactTex, at, 0);
    \\    vec4 w = 1.0 / (0.01 * z + gap);
    \\    return dot(shade, w) / dot(w, vec4(1.0));
    \\}
    \\#else
    \\float contactSpread() {
    \\    float z = lin(texture(depthTex, uv).r);
    \\    if (z > 70.0) return 1.0;
    \\    ivec2 size = textureSize(contactTex, 0) - 1;
    \\    vec2 at = max(uv * vec2(textureSize(depthTex, 0)) - 0.5, 0.0) * 0.5;
    \\    vec2 one = textureLod(contactTex, (at + 0.5) / vec2(size + 1), 0.0).rg;
    \\    if (abs(one.y - z) < 0.012 * z) return one.x;
    \\    ivec2 low = min(ivec2(at), size);
    \\    ivec2 high = min(low + 1, size);
    \\    vec2 f = fract(at);
    \\    vec2 a = texelFetch(contactTex, low, 0).rg;
    \\    vec2 b = texelFetch(contactTex, ivec2(high.x, low.y), 0).rg;
    \\    vec2 c = texelFetch(contactTex, ivec2(low.x, high.y), 0).rg;
    \\    vec2 d = texelFetch(contactTex, high, 0).rg;
    \\    vec4 gap = abs(vec4(a.y, b.y, c.y, d.y) - z);
    \\    vec4 w = vec4((1.0 - f.x) * (1.0 - f.y), f.x * (1.0 - f.y), (1.0 - f.x) * f.y, f.x * f.y) + 0.02;
    \\    w /= 0.01 * z + gap;
    \\    return dot(vec4(a.x, b.x, c.x, d.x), w) / dot(w, vec4(1.0));
    \\}
    \\#endif
    \\vec3 decoded(vec3 c) {
    \\    return c * c * (0.541598 + c * (1.071995 + c * ((-1.027366) + c * 0.416554)));
    \\}
    \\vec3 smoothEdge(vec2 px, float least, float most) {
    \\    const vec3 grey = vec3(0.299, 0.587, 0.114);
    \\    float nw = dot(min(texture(texture0, uv - px).rgb, 1.0), grey);
    \\    float ne = dot(min(texture(texture0, uv + vec2(px.x, -px.y)).rgb, 1.0), grey);
    \\    float sw = dot(min(texture(texture0, uv + vec2(-px.x, px.y)).rgb, 1.0), grey);
    \\    float se = dot(min(texture(texture0, uv + px).rgb, 1.0), grey);
    \\    vec2 d = vec2((sw + se) - (nw + ne), (nw + sw) - (ne + se));
    \\    float sum = nw + ne + sw + se;
    \\    least = min(least, min(min(nw, ne), min(sw, se)));
    \\    most = max(most, max(max(nw, ne), max(sw, se)));
    \\    d = clamp(d / (min(abs(d.x), abs(d.y)) + max(sum * 0.03125, 1.0 / 128.0)), vec2(-8.0), vec2(8.0)) * px;
    \\    vec3 a = min(texture(texture0, uv - d / 6.0).rgb, 1.0) + min(texture(texture0, uv + d / 6.0).rgb, 1.0);
    \\    vec3 b = a * 0.25 + 0.25 * (min(texture(texture0, uv - d * 0.5).rgb, 1.0) + min(texture(texture0, uv + d * 0.5).rgb, 1.0));
    \\    float value = dot(b, vec3(0.299, 0.587, 0.114));
    \\    return value < least || value > most ? a * 0.5 : b;
    \\}
    \\void main() {
    \\    vec3 c = texture(texture0, uv).rgb;
    \\    if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0);
    \\    c = clamp(c, vec3(0.0), vec3(24.0));
    \\#if !defined(PLAIN) && !defined(LEAN)
    \\    if (rawOut > 0.5) { finalColor = vec4(min(c, vec3(1.0)), 1.0); return; }
    \\#endif
    \\    float detailGain = sharpen;
    \\#ifdef LEAN
    \\    vec2 px = 1.0 / vec2(textureSize(texture0, 0));
    \\    float depth = lin(texture(depthTex, uv).r);
    \\    vec3 n = texture(texture0, uv + vec2(0.0, px.y)).rgb;
    \\    vec3 so = texture(texture0, uv - vec2(0.0, px.y)).rgb;
    \\    vec3 e = texture(texture0, uv + vec2(px.x, 0.0)).rgb;
    \\    vec3 w = texture(texture0, uv - vec2(px.x, 0.0)).rgb;
    \\    const vec3 grey = vec3(0.299, 0.587, 0.114);
    \\    float here = min(dot(c, grey), 1.0);
    \\    vec4 beside = min(vec4(dot(n, grey), dot(so, grey), dot(e, grey), dot(w, grey)), 1.0);
    \\    float least = min(min(here, beside.x), min(min(beside.y, beside.z), beside.w));
    \\    float most = max(max(here, beside.x), max(max(beside.y, beside.z), beside.w));
    \\    if (smoothing > 0.5 && most - least >= max(0.03, most * 0.10)) {
    \\        c = smoothEdge(px, least, most);
    \\    } else {
    \\#ifndef PLAIN
    \\        float flank = smoothstep(0.184, 0.36, abs(uv.x - 0.5));
    \\        float span = 0.0;
    \\        if (flank > 0.0) {
    \\            vec3 relative = motionAxis;
    \\            if (depth < 59.0) {
    \\                vec3 point = vec3((uv * 2.0 - 1.0) * flowProj, 1.0) * depth;
    \\                for (int i = 0; i < 12; i += 3) {
    \\                    vec4 centre = carFlow[i];
    \\                    if (centre.w <= 0.0 || abs(depth - centre.z) > 3.6) continue;
    \\                    vec3 d = point - centre.xyz;
    \\                    vec4 axis = carFlow[i + 1];
    \\                    vec4 velocity = carFlow[i + 2];
    \\                    if (abs(dot(d, roadUp)) > velocity.w || abs(dot(d, axis.xyz)) > axis.w) continue;
    \\                    if (abs(dot(d, cross(roadUp, axis.xyz))) > centre.w) continue;
    \\                    relative -= velocity.xyz;
    \\                    break;
    \\                }
    \\            }
    \\            vec2 travel = (uv - 0.5) * relative.z - relative.xy;
    \\            vec2 trail = travel * (0.61 * flank * speedBlur / max(depth, 1.0));
    \\            float pixels = length(trail / px);
    \\            span = min(13.0, pixels);
    \\            if (span > 0.6) {
    \\                float taps = ceil(span * 0.45);
    \\                vec2 delta = trail * (span / (pixels * taps));
    \\                vec3 acc = c;
    \\                for (float i = 1.0; i <= taps; i += 1.0) acc += texture(texture0, uv - delta * i).rgb;
    \\                acc /= taps + 1.0;
    \\                float soft = dot(acc, grey);
    \\                if (max(most, soft) - min(least, soft) < max(0.03, max(most, soft) * 0.10)) { c = acc; detailGain *= 1.0 - smoothstep(0.6, 2.8, span); }
    \\            }
    \\        }
    \\#endif
    \\        if (detailGain > 0.0) {
    \\            vec3 lo = min(min(c, n), min(min(so, e), w));
    \\            vec3 hi = max(max(c, n), max(max(so, e), w));
    \\            float top = max(hi.r, max(hi.g, hi.b)), foot = min(lo.r, min(lo.g, lo.b));
    \\            float wgt = -sqrt(clamp(min(foot, 2.0 - top) / max(top, 1e-4), 0.0, 1.0)) * detailGain;
    \\            vec3 sh = (c + (n + so + e + w) * wgt) / (1.0 + 4.0 * wgt);
    \\            vec3 limit = min(0.10 * (hi - lo), vec3(0.018));
    \\            c = clamp(sh, lo - limit, hi + limit);
    \\        }
    \\    }
    \\#else
    \\#ifndef PLAIN
    \\    if (speedBlur > 0.0) {
    \\        if (dot(motionAxis, motionAxis) > 0.0001) {
    \\            float flank = smoothstep(0.184, 0.36, abs(uv.x - 0.5));
    \\            if (flank > 0.0) {
    \\                float depth = lin(texture(depthTex, uv).r);
    \\                vec3 relative = motionAxis;
    \\                if (depth < 59.0) {
    \\                    vec3 point = vec3((uv * 2.0 - 1.0) * flowProj, 1.0) * depth;
    \\                    for (int i = 0; i < 12; i += 3) {
    \\                        vec4 centre = carFlow[i];
    \\                        if (centre.w <= 0.0 || abs(depth - centre.z) > 3.6) continue;
    \\                        vec3 d = point - centre.xyz;
    \\                        vec4 axis = carFlow[i + 1];
    \\                        vec4 velocity = carFlow[i + 2];
    \\                        if (abs(dot(d, roadUp)) > velocity.w || abs(dot(d, axis.xyz)) > axis.w) continue;
    \\                        if (abs(dot(d, cross(roadUp, axis.xyz))) > centre.w) continue;
    \\                        relative -= velocity.xyz;
    \\                        break;
    \\                    }
    \\                }
    \\                vec2 travel = (uv - 0.5) * relative.z - relative.xy;
    \\                vec2 trail = travel * (0.61 * flank * speedBlur / max(depth, 1.0));
    \\                float pixels = length(trail * vec2(textureSize(texture0, 0)));
    \\                float span = min(13.0, pixels);
    \\                if (span > 0.6) {
    \\                    float taps = ceil(span * (modest > 0.5 ? 0.45 : 0.8));
    \\                    vec2 delta = trail * (span / (pixels * taps));
    \\                    vec3 acc = c;
    \\                    for (int i = 1; i <= 11; i++) {
    \\                        if (float(i) > taps) break;
    \\                        acc += clamp(texture(texture0, uv - delta * float(i)).rgb, 0.0, 24.0);
    \\                    }
    \\                    c = acc / (taps + 1.0);
    \\                    detailGain *= 1.0 - smoothstep(0.6, 2.8, span);
    \\                }
    \\            }
    \\        } else {
    \\            vec2 d = uv - vec2(0.5, 0.55);
    \\            float edge = smoothstep(0.2, 0.65, length(d * vec2(1.5, 1.0))) * speedBlur;
    \\            if (edge > 0.01) {
    \\                vec2 trail = d * (0.015 * edge);
    \\                vec3 acc = c;
    \\                for (int i = 1; i < 6; i++) acc += clamp(texture(texture0, uv - trail * (float(i) * 0.2)).rgb, 0.0, 24.0);
    \\                c = acc / 6.0;
    \\            }
    \\        }
    \\    }
    \\#endif
    \\    if (max(detailGain, smoothing) > 0.0) {
    \\        vec2 px = 1.0 / vec2(textureSize(texture0, 0));
    \\        vec3 n = clamp(texture(texture0, uv + vec2(0.0, px.y)).rgb, 0.0, 24.0);
    \\        vec3 so = clamp(texture(texture0, uv - vec2(0.0, px.y)).rgb, 0.0, 24.0);
    \\        vec3 e = clamp(texture(texture0, uv + vec2(px.x, 0.0)).rgb, 0.0, 24.0);
    \\        vec3 w = clamp(texture(texture0, uv - vec2(px.x, 0.0)).rgb, 0.0, 24.0);
    \\        vec3 lo = min(c, min(min(n, so), min(e, w)));
    \\        vec3 hi = max(c, max(max(n, so), max(e, w)));
    \\        const vec3 grey = vec3(0.299, 0.587, 0.114);
    \\        float here = dot(min(c, 1.0), grey);
    \\        vec4 beside = vec4(dot(min(n, 1.0), grey), dot(min(so, 1.0), grey), dot(min(e, 1.0), grey), dot(min(w, 1.0), grey));
    \\        float least = min(here, min(min(beside.x, beside.y), min(beside.z, beside.w)));
    \\        float most = max(here, max(max(beside.x, beside.y), max(beside.z, beside.w)));
    \\        if (smoothing > 0.5 && most - least >= max(0.03, most * 0.10)) {
    \\            c = smoothEdge(px, least, most);
    \\            detailGain = 0.0;
    \\        }
    \\        float top = max(hi.r, max(hi.g, hi.b)), foot = min(lo.r, min(lo.g, lo.b));
    \\        float wgt = -sqrt(clamp(min(foot, 2.0 - top) / max(top, 1e-4), 0.0, 1.0)) * detailGain;
    \\        vec3 luma = vec3(0.25, 0.625, 0.125);
    \\        vec2 slope = abs(vec2(dot(n - so, luma), dot(e - w, luma)));
    \\        float oblique = smoothstep(0.08, 0.28, min(slope.x, slope.y));
    \\        wgt = mix(wgt, 0.046, oblique);
    \\        vec3 sh = (c + (n + so + e + w) * wgt) / (1.0 + 4.0 * wgt);
    \\        vec3 limit = min(0.10 * (hi - lo), vec3(0.018));
    \\        if (detailGain > 0.0 && !any(isnan(sh))) c = clamp(sh, max(lo - limit, vec3(0.0)), hi + limit);
    \\    }
    \\#endif
    \\    vec3 lin = decoded(clamp(c, 0.0, 1.0));
    \\    if (aoStrength > 0.0) {
    \\#if defined(LEAN)
    \\        float a = contactSpread(depth);
    \\#elif defined(PLAIN)
    \\        float a = contactSpread();
    \\#else
    \\        float a = contactReady > 0.5 ? contactSpread() : contactShade();
    \\#endif
    \\        float lum = dot(lin, vec3(0.2126, 0.7152, 0.0722));
    \\        lin *= mix(1.0, a, aoStrength * (1.0 - 0.75 * smoothstep(0.12, 0.55, lum)));
    \\    }
    \\#if !defined(PLAIN) && !defined(LEAN)
    \\    if (roadProj.x > 0.0) {
    \\        float film = texture(texture0, uv).a - 1.0;
    \\        if (film > 0.01) lin += streetReflection(min(film, 1.0));
    \\    }
    \\#endif
    \\    // A soft shoulder keeps bright surfaces textured under the glare.
    \\    float value = dot(lin, vec3(0.2126, 0.7152, 0.0722));
    \\    float mid = smoothstep(0.024, 0.36, value);
    \\    vec3 balance = mix(vec3(0.89, 0.96, 1.08), vec3(1.045, 1.007, 0.954), mid);
    \\    lin *= mix(balance, vec3(1.0), smoothstep(0.42, 0.92, value));
    \\    lin *= 0.89 + 0.28 * mid - 0.21 * smoothstep(0.34, 0.96, value);
    \\    if (bloomStrength > 0.0) lin += texture(bloomTex, uv).rgb * bloomStrength * (1.0 - 0.78 * lin);
    \\    c = pow(max(lin * waterTint, vec3(0.0)), vec3(1.0 / 2.2));
    \\    c += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const tone_fs =
    \\#version 330
    \\in vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform vec3 waterTint;
    \\void main() {
    \\    vec3 c = clamp(texture(texture0, uv).rgb, 0.0, 1.0);
    \\    vec3 lin = c * c * (0.541598 + c * (1.071995 + c * ((-1.027366) + c * 0.416554)));
    \\    float value = dot(lin, vec3(0.2126, 0.7152, 0.0722));
    \\    float mid = smoothstep(0.024, 0.36, value);
    \\    vec3 balance = mix(vec3(0.89, 0.96, 1.08), vec3(1.045, 1.007, 0.954), mid);
    \\    lin *= mix(balance, vec3(1.0), smoothstep(0.42, 0.92, value));
    \\    lin *= 0.89 + 0.28 * mid - 0.21 * smoothstep(0.34, 0.96, value);
    \\    c = pow(max(lin * waterTint, vec3(0.0)), vec3(1.0 / 2.2));
    \\    c += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const Target = struct {
    fbo: c_uint = 0,
    tex: c_uint = 0,
    w: c_int = 0,
    h: c_int = 0,
};

pub const Finish = struct {
    water_tint: [3]f32,
    daylight: bool,
    bloom: f32,
    ao: f32,
    vm_mask: bool,
    fxaa: bool,
};

const bloom_levels = 5;

fn leanShader(comptime defines: []const u8) ?rl.Shader {
    const sh = shader(post_vs, "#version 330\n#extension GL_ARB_texture_gather : require\n#extension GL_ARB_gpu_shader5 : require\n#define LEAN\n" ++ defines ++ composite_fs);

    return if (sh.id == rlgl.rlGetShaderIdDefault()) null else sh;
}

var early: ?Post = null;
var early_atlas: [2]c_uint = .{ 0, 0 };
var atlas_late = false;

pub fn reserveTargets(samples: c_int) void {
    if (!vram.wanted()) return;

    var p: Post = .{};

    p.reserve(samples);
    early = p;
    early_atlas = Renderer.depthAtlas(atlas_w, dyn_res);
    vram.fillRoom(rl.GetRenderWidth(), rl.GetRenderHeight());
}

pub const Post = struct {
    late: bool = false,
    settle_at: f64 = 0,
    focal_pixels: f32 = 0,
    destination: c_uint = 0,
    size: ?[2]c_int = null,
    planes: [2]f32 = .{ near_plane, far_plane },
    active_samples: c_int = 0,
    packed_hdr: bool = !assets.mobile,
    target_failed: bool = false,
    motion_axis: [3]f32 = .{ 0, 0, 0 },
    car_flow: [12][4]f32 = @splat(@splat(0)),
    flow_next: usize = 3,
    skyline: bool = false,
    reflect_road: bool = false,
    road_up: [3]f32 = .{ 0, 1, 0 },
    road_proj: [2]f32 = .{ 0, 0 },
    loaded: bool = false,
    w: c_int = 0,
    h: c_int = 0,
    sw: c_int = 0,
    sh: c_int = 0,
    scale: f32 = 0,
    scene_fbo: c_uint = 0,
    scene_color: c_uint = 0,
    scene_depth: c_uint = 0,
    ms_fbo: c_uint = 0,
    ms_color: c_uint = 0,
    ms_depth: c_uint = 0,
    samples: c_int = 4,
    blooms: [bloom_levels]Target = @splat(.{}),
    contact: Target = .{},
    contact_sh: rl.Shader = undefined,
    down_sh: rl.Shader = undefined,
    up_sh: rl.Shader = undefined,
    comp_sh: rl.Shader = undefined,
    tone_sh: rl.Shader = undefined,
    basic: bool = false,
    full_sh: rl.Shader = undefined,
    plain_sh: rl.Shader = undefined,
    lean_sh: ?rl.Shader = null,
    swift_sh: ?rl.Shader = null,

    pub fn ensure(p: *Post, wanted: f32) bool {
        const sw = if (p.size) |s| s[0] else rl.GetRenderWidth();
        const sh = if (p.size) |s| s[1] else rl.GetRenderHeight();
        const scale: f32 = if (p.size == null) wanted else 1;

        if (sw < 8 or sh < 8) return false;

        if (!p.loaded) {
            p.down_sh = shader(post_vs, down_fs);
            p.up_sh = shader(post_vs, up_fs);
            p.full_sh = shader(post_vs, "#version 330\n" ++ composite_fs);
            p.plain_sh = shader(post_vs, "#version 330\n#define PLAIN\n" ++ composite_fs);
            p.tone_sh = shader(post_vs, tone_fs);
            p.comp_sh = p.plain_sh;

            if (!assets.mobile) {
                p.lean_sh = leanShader("#define PLAIN\n");
                p.swift_sh = leanShader("");
            }

            p.contact_sh = shader(post_vs, contact_fs);
            p.loaded = true;
        }

        if (sw == p.sw and sh == p.sh and scale == p.scale and (p.samples == p.active_samples or p.scene_fbo != 0)) {
            if (p.target_failed) return false;
            if (p.samples != p.active_samples) p.resample();

            if (p.scene_fbo != 0) {
                if (p.settle_at != 0 and rl.GetTime() > p.settle_at) p.renew();

                return p.scene_fbo != 0;
            }
        }

        p.release();

        p.late = true;

        if (vram.wanted()) {
            p.settle_at = rl.GetTime() + vram.settle_time;
            vram.openRoom();
        }

        return p.build(sw, sh, scale);
    }

    fn resample(p: *Post) void {
        p.dropMultisample();
        p.active_samples = p.samples;

        if (p.samples > 1) p.loadMultisample();
    }

    pub fn secure(p: *Post, samples: c_int) void {
        if (!vram.wanted()) return;

        if (p.scene_fbo == 0) return p.reserve(samples);

        p.samples = samples;

        if (p.samples != p.active_samples) p.resample();
        if (!p.late) return;

        vram.openRoom();
        vram.settle(1);
        p.renew();
    }

    fn reserve(p: *Post, samples: c_int) void {
        p.samples = samples;

        if (!p.ensure(1)) return;

        p.late = false;
        p.settle_at = 0;
    }

    fn renew(p: *Post) void {
        p.settle_at = 0;

        if (!vram.wanted()) return;

        vram.settle(0);

        const before = vram.left();
        var next = p.*;

        next.scene_fbo = 0;
        next.scene_color = 0;
        next.scene_depth = 0;
        next.ms_fbo = 0;
        next.ms_color = 0;
        next.ms_depth = 0;
        next.blooms = @splat(.{});
        next.contact = .{};

        if (!next.build(p.sw, p.sh, p.scale)) return;

        next.late = !vram.placed(before, p.w, p.h, 10);
        p.release();
        p.* = next;
        vram.fillRoom(p.w, p.h);
    }

    fn build(p: *Post, sw: c_int, sh: c_int, scale: f32) bool {
        p.sw = sw;
        p.sh = sh;
        p.scale = scale;
        p.w = @max(8, @as(c_int, @intFromFloat(@as(f32, @floatFromInt(sw)) * scale)));
        p.h = @max(8, @as(c_int, @intFromFloat(@as(f32, @floatFromInt(sh)) * scale)));

        const hdr = rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16;

        p.scene_fbo = rlgl.rlLoadFramebuffer();
        rlgl.rlEnableFramebuffer(p.scene_fbo);
        p.scene_color = rlgl.rlLoadTexture(null, p.w, p.h, hdr, 1);
        filter(p.scene_color);

        if (p.packed_hdr) {
            glBindTexture(gl_texture_2d, p.scene_color);
            glTexImage2D(gl_texture_2d, 0, gl_r11g11b10f, p.w, p.h, 0, 0x1907, 0x1406, null);
        }

        glGenTextures(1, &p.scene_depth);
        glBindTexture(gl_texture_2d, p.scene_depth);
        glTexImage2D(gl_texture_2d, 0, @intCast(gl_depth_component24), p.w, p.h, 0, gl_depth_component, gl_unsigned_int, null);
        glTexParameteri(gl_texture_2d, 0x2801, @intCast(gl_nearest));
        glTexParameteri(gl_texture_2d, 0x2800, @intCast(gl_nearest));
        glTexParameteri(gl_texture_2d, 0x2802, 0x812F);
        glTexParameteri(gl_texture_2d, 0x2803, 0x812F);
        glBindTexture(gl_texture_2d, 0);
        rlgl.rlFramebufferAttach(p.scene_fbo, p.scene_color, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
        glBindFramebuffer(gl_framebuffer, p.scene_fbo);
        glFramebufferTexture2D(gl_framebuffer, gl_depth_attachment, gl_texture_2d, p.scene_depth, 0);
        const complete = rlgl.rlFramebufferComplete(p.scene_fbo);
        rlgl.rlDisableFramebuffer();

        p.active_samples = p.samples;
        p.target_failed = false;
        if (!complete or p.scene_depth == 0 or p.scene_color == 0 or p.scene_fbo == 0) return p.failTarget();
        if (p.samples > 1) p.loadMultisample();

        var bw = @divTrunc(p.w, 2);
        var bh = @divTrunc(p.h, 2);

        for (&p.blooms) |*t| {
            t.* = target(@max(bw, 2), @max(bh, 2), hdr) orelse return p.failTarget();

            if (p.packed_hdr) {
                glBindTexture(gl_texture_2d, t.tex);
                glTexImage2D(gl_texture_2d, 0, gl_r11g11b10f, t.w, t.h, 0, 0x1907, 0x1406, null);
            }

            bw = @divTrunc(bw, 2);
            bh = @divTrunc(bh, 2);
        }

        if (vram.wanted()) p.contact = p.contactSized() orelse .{};

        return true;
    }

    fn contactSized(p: *const Post) ?Target {
        return contactTarget(@max(8, @divTrunc(p.w + 1, 2)), @max(8, @divTrunc(p.h + 1, 2)));
    }

    fn failTarget(p: *Post) bool {
        std.log.warn("Incomplete post-process target at {d}x{d}, drawing directly", .{ p.w, p.h });
        p.release();
        p.target_failed = true;
        glBindFramebuffer(gl_framebuffer, p.destination);
        return false;
    }

    fn loadMultisample(p: *Post) void {
        glGenFramebuffers(1, &p.ms_fbo);
        glBindFramebuffer(gl_framebuffer, p.ms_fbo);
        glGenRenderbuffers(1, &p.ms_color);
        glBindRenderbuffer(gl_renderbuffer, p.ms_color);
        glRenderbufferStorageMultisample(gl_renderbuffer, p.samples, if (p.packed_hdr) gl_r11g11b10f else gl_rgba16f, p.w, p.h);
        glFramebufferRenderbuffer(gl_framebuffer, gl_color_attachment0, gl_renderbuffer, p.ms_color);
        glGenRenderbuffers(1, &p.ms_depth);
        glBindRenderbuffer(gl_renderbuffer, p.ms_depth);
        glRenderbufferStorageMultisample(gl_renderbuffer, p.samples, gl_depth_component24, p.w, p.h);
        glFramebufferRenderbuffer(gl_framebuffer, gl_depth_attachment, gl_renderbuffer, p.ms_depth);
        glBindRenderbuffer(gl_renderbuffer, 0);

        const ok = glCheckFramebufferStatus(gl_framebuffer) == gl_framebuffer_complete;

        glBindFramebuffer(gl_framebuffer, 0);

        if (!ok) p.dropMultisample();
    }

    fn dropMultisample(p: *Post) void {
        if (p.ms_fbo != 0) glDeleteFramebuffers(1, &p.ms_fbo);
        if (p.ms_color != 0) glDeleteRenderbuffers(1, &p.ms_color);
        if (p.ms_depth != 0) glDeleteRenderbuffers(1, &p.ms_depth);

        p.ms_fbo = 0;
        p.ms_color = 0;
        p.ms_depth = 0;
    }

    pub fn resolve(p: *Post) bool {
        if (p.ms_fbo == 0) return true;

        rlgl.rlDrawRenderBatchActive();
        // Only a failure of this resolve should disable multisampling.
        while (glGetError() != 0) {}
        glBindFramebuffer(gl_read_framebuffer, p.ms_fbo);
        glBindFramebuffer(gl_draw_framebuffer, p.scene_fbo);
        glBlitFramebuffer(0, 0, p.w, p.h, 0, 0, p.w, p.h, gl_color_buffer_bit | gl_depth_buffer_bit, gl_nearest);

        const err = glGetError();
        if (err != 0) {
            // A depth resolve can fail even when colour works. Present this
            // frame directly instead of compositing last frame's textures.
            glBindFramebuffer(gl_draw_framebuffer, p.destination);
            glBlitFramebuffer(0, 0, p.w, p.h, 0, 0, p.w, p.h, gl_color_buffer_bit, gl_nearest);
            std.log.warn("MSAA resolve failed (0x{x}), colour fallback status 0x{x}", .{ err, glGetError() });
            glBindFramebuffer(gl_framebuffer, 0);
            p.dropMultisample();
            rlgl.rlViewport(0, 0, p.sw, p.sh);
            return false;
        }

        glBindFramebuffer(gl_framebuffer, 0);
        return true;
    }

    fn release(p: *Post) void {
        p.dropMultisample();

        // rlUnloadFramebuffer owns its attached depth texture.
        if (p.scene_fbo != 0) rlgl.rlUnloadFramebuffer(p.scene_fbo) else if (p.scene_depth != 0) rlgl.rlUnloadTexture(p.scene_depth);
        if (p.scene_color != 0) rlgl.rlUnloadTexture(p.scene_color);
        p.scene_color = 0;
        p.scene_depth = 0;

        for (&p.blooms) |*t| drop(t);

        drop(&p.contact);
        p.scene_fbo = 0;
    }

    pub fn bindScene(p: *Post) void {
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableFramebuffer(if (p.ms_fbo != 0) p.ms_fbo else p.scene_fbo);
        rlgl.rlViewport(0, 0, p.w, p.h);
    }

    fn contactUniforms(p: *const Post, sh: rl.Shader, f: Finish) void {
        vec3(sh, "contactParams", .{ @max(0.02, ao_radius * 0.43), p.focal_pixels, ao_gain });
        float(sh, "contactPairs", if (@import("settings.zig").map_detail >= @import("settings.zig").max_map_detail) 4 else 2);
        float(sh, "vmMask", if (f.vm_mask) 1 else 0);
        vec2(sh, "clip", p.planes);
    }

    fn drawContact(p: *Post, f: Finish) bool {
        if (assets.mobile) return false;
        if (p.contact.fbo == 0) p.contact = p.contactSized() orelse return false;

        begin(p.contact_sh, p.contact);
        sampler(p.contact_sh, "depthTex", p.scene_depth);
        p.contactUniforms(p.contact_sh, f);
        quad();

        return true;
    }

    pub fn finish(p: *Post, f: Finish) void {
        if (f.bloom > 0) {
            var src_tex = p.scene_color;
            var src_w = p.w;
            var src_h = p.h;

            for (p.blooms, 0..) |t, i| {
                begin(p.down_sh, t);
                sampler(p.down_sh, "src", src_tex);
                vec2(p.down_sh, "texel", .{ 1 / @as(f32, @floatFromInt(src_w)), 1 / @as(f32, @floatFromInt(src_h)) });
                float(p.down_sh, "prefilter", if (i == 0) 1 else 0);
                float(p.down_sh, "threshold", if (p.skyline) 0.44 * bloom_threshold else if (f.daylight) 1.14 * bloom_threshold else 0.82 * bloom_threshold);
                quad();
                src_tex = t.tex;
                src_w = t.w;
                src_h = t.h;
            }

            additive = true;
            rlgl.rlEnableColorBlend();
            rlgl.rlSetBlendMode(rlgl.RL_BLEND_ADDITIVE);

            var i: usize = bloom_levels - 1;

            while (i > 0) : (i -= 1) {
                const src = p.blooms[i];

                begin(p.up_sh, p.blooms[i - 1]);
                sampler(p.up_sh, "src", src.tex);
                vec2(p.up_sh, "texel", .{ 1 / @as(f32, @floatFromInt(src.w)), 1 / @as(f32, @floatFromInt(src.h)) });
                quad();
            }

            additive = false;
            rlgl.rlDisableColorBlend();
        }

        const halved = f.ao > 0 and p.drawContact(f);

        const wet_road = p.reflect_road and f.bloom > 0;

        depth_motion = speed_blur > 0 and @abs(p.motion_axis[2]) > 0.01 and @import("nitroview.zig").cruiseMotion();

        const moving = speed_blur > 0 and (p.destination == 0 or depth_motion);

        const spare = halved and f.fxaa and gun_albedo < 2 and p.packed_hdr and @import("settings.zig").map_detail < @import("settings.zig").max_map_detail;
        const streaming = @abs(p.motion_axis[2]) > 0.01;

        p.comp_sh = if (p.basic) p.tone_sh else if (spare and !moving and p.lean_sh != null) p.lean_sh.? else if (spare and moving and streaming and p.swift_sh != null) p.swift_sh.? else if (wet_road or moving or gun_albedo >= 2 or (f.ao > 0 and !halved)) p.full_sh else p.plain_sh;

        begin(p.comp_sh, .{ .fbo = p.destination, .w = p.sw, .h = p.sh });
        float(p.comp_sh, "smoothing", if (f.fxaa) 1 else 0);
        float(p.comp_sh, "contactReady", if (halved) 1 else 0);
        if (halved) sampler(p.comp_sh, "contactTex", p.contact.tex);
        main_tex = p.scene_color;
        sampler(p.comp_sh, "depthTex", p.scene_depth);
        sampler(p.comp_sh, "bloomTex", p.blooms[0].tex);
        const lift: [3]f32 = if (p.packed_hdr) .{ 1.009, 1.009, 1.018 } else @splat(1);

        vec3(p.comp_sh, "waterTint", .{ f.water_tint[0] * lift[0], f.water_tint[1] * lift[1], f.water_tint[2] * lift[2] });
        if (wet_road) sampler(p.comp_sh, "streetGlow", p.blooms[3].tex);
        vec2(p.comp_sh, "roadProj", if (wet_road) p.road_proj else .{ 0, 0 });
        if (p.reflect_road) vec3(p.comp_sh, "roadUp", p.road_up);
        float(p.comp_sh, "bloomStrength", if (p.skyline) 5.0 * f.bloom else if (f.daylight) f.bloom else 1.65 * f.bloom);
        float(p.comp_sh, "aoStrength", f.ao);
        p.contactUniforms(p.comp_sh, f);
        float(p.comp_sh, "rawOut", if (gun_albedo >= 2) 1 else 0);
        if (gun_albedo >= 1 and !albedo_logged) {
            albedo_logged = true;
            std.debug.print("GUNALBEDO water tint {d:.3} {d:.3} {d:.3} bloom {d:.3} ao {d:.3}\n", .{ f.water_tint[0], f.water_tint[1], f.water_tint[2], f.bloom, f.ao });
        }
        float(p.comp_sh, "sharpen", @min(0.14, sharpen_amount));
        float(p.comp_sh, "speedBlur", if (p.destination == 0 or depth_motion) speed_blur else 0);
        if (speed_blur > 0) vec3(p.comp_sh, "motionAxis", p.motion_axis);
        if (speed_blur > 0 and @abs(p.motion_axis[2]) > 0.01) {
            vec2(p.comp_sh, "flowProj", p.road_proj);
            if (!p.reflect_road) vec3(p.comp_sh, "roadUp", p.road_up);
            const flow = rl.GetShaderLocation(p.comp_sh, "carFlow[0]");
            if (flow >= 0) rlgl.rlSetUniform(flow, &p.car_flow, rl.SHADER_UNIFORM_VEC4, p.car_flow.len);
        }

        speed_blur = 0;
        float(p.comp_sh, "modest", if (assets.mobile) 0 else 1);
        quad();

        done();
        for (1..3) |slot| {
            rlgl.rlActiveTextureSlot(@intCast(slot));
            rlgl.rlDisableTexture();
        }
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlDisableFramebuffer();
        rlgl.rlViewport(0, 0, p.sw, p.sh);
    }
};

fn filter(tex: c_uint) void {
    rlgl.rlTextureParameters(tex, rlgl.RL_TEXTURE_MIN_FILTER, rlgl.RL_TEXTURE_FILTER_LINEAR);
    rlgl.rlTextureParameters(tex, rlgl.RL_TEXTURE_MAG_FILTER, rlgl.RL_TEXTURE_FILTER_LINEAR);
    rlgl.rlTextureParameters(tex, rlgl.RL_TEXTURE_WRAP_S, rlgl.RL_TEXTURE_WRAP_CLAMP);
    rlgl.rlTextureParameters(tex, rlgl.RL_TEXTURE_WRAP_T, rlgl.RL_TEXTURE_WRAP_CLAMP);
}

fn target(w: c_int, h: c_int, format: c_int) ?Target {
    const fbo = rlgl.rlLoadFramebuffer();

    rlgl.rlEnableFramebuffer(fbo);

    const tex = rlgl.rlLoadTexture(null, w, h, format, 1);

    filter(tex);
    rlgl.rlFramebufferAttach(fbo, tex, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    const complete = rlgl.rlFramebufferComplete(fbo);
    rlgl.rlDisableFramebuffer();

    var t = Target{ .fbo = fbo, .tex = tex, .w = w, .h = h };
    if (!complete or fbo == 0 or tex == 0) {
        drop(&t);
        return null;
    }
    return t;
}

fn contactTarget(w: c_int, h: c_int) ?Target {
    var t: Target = .{ .fbo = rlgl.rlLoadFramebuffer(), .w = w, .h = h };

    glGenTextures(1, &t.tex);
    glBindTexture(gl_texture_2d, t.tex);
    glTexImage2D(gl_texture_2d, 0, 0x822F, w, h, 0, 0x8227, 0x1406, null);
    glTexParameteri(gl_texture_2d, 0x2801, 0x2601);
    glTexParameteri(gl_texture_2d, 0x2800, 0x2601);
    glTexParameteri(gl_texture_2d, 0x2802, 0x812F);
    glTexParameteri(gl_texture_2d, 0x2803, 0x812F);
    glBindTexture(gl_texture_2d, 0);
    rlgl.rlEnableFramebuffer(t.fbo);
    rlgl.rlFramebufferAttach(t.fbo, t.tex, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);

    const complete = rlgl.rlFramebufferComplete(t.fbo);
    rlgl.rlDisableFramebuffer();

    if (!complete or t.fbo == 0 or t.tex == 0) {
        drop(&t);
        return null;
    }

    return t;
}

fn drop(t: *Target) void {
    if (t.fbo != 0) rlgl.rlUnloadFramebuffer(t.fbo);

    if (t.tex != 0) rlgl.rlUnloadTexture(t.tex);

    t.* = .{};
}

var additive = false;

fn begin(sh: rl.Shader, t: Target) void {
    rlgl.rlDrawRenderBatchActive();

    if (t.fbo != 0) rlgl.rlEnableFramebuffer(t.fbo) else rlgl.rlDisableFramebuffer();

    rlgl.rlViewport(0, 0, t.w, t.h);
    rlgl.rlDisableDepthTest();
    rlgl.rlDisableBackfaceCulling();

    if (!additive) rlgl.rlDisableColorBlend();

    rlgl.rlSetShader(sh.id, sh.locs);
    rlgl.rlEnableShader(sh.id);
}

fn sampler(sh: rl.Shader, name: [:0]const u8, tex: c_uint) void {
    rlgl.rlSetUniformSampler(rl.GetShaderLocation(sh, name.ptr), tex);
}

fn float(sh: rl.Shader, name: [:0]const u8, v: f32) void {
    rlgl.rlSetUniform(rl.GetShaderLocation(sh, name.ptr), &v, rl.SHADER_UNIFORM_FLOAT, 1);
}

fn vec2(sh: rl.Shader, name: [:0]const u8, v: [2]f32) void {
    rlgl.rlSetUniform(rl.GetShaderLocation(sh, name.ptr), &v, rl.SHADER_UNIFORM_VEC2, 1);
}

fn vec3(sh: rl.Shader, name: [:0]const u8, v: [3]f32) void {
    rlgl.rlSetUniform(rl.GetShaderLocation(sh, name.ptr), &v, rl.SHADER_UNIFORM_VEC3, 1);
}

var main_tex: c_uint = 0;

fn quad() void {
    rlgl.rlSetTexture(if (main_tex != 0) main_tex else rlgl.rlGetTextureIdDefault());
    main_tex = 0;
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(255, 255, 255, 255);
    rlgl.rlTexCoord2f(0, 0);
    rlgl.rlVertex2f(-1, -1);
    rlgl.rlTexCoord2f(1, 0);
    rlgl.rlVertex2f(1, -1);
    rlgl.rlTexCoord2f(1, 1);
    rlgl.rlVertex2f(1, 1);
    rlgl.rlTexCoord2f(0, 1);
    rlgl.rlVertex2f(-1, 1);
    rlgl.rlEnd();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetTexture(0);
}

fn done() void {
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetShader(rlgl.rlGetShaderIdDefault(), rlgl.rlGetShaderLocsDefault());
    rlgl.rlEnableColorBlend();
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_ALPHA);
    rlgl.rlEnableBackfaceCulling();
}

const glow_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\out vec2 uv;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const glow_bright_fs =
    \\#version 330
    \\in vec2 uv;
    \\uniform sampler2D texture0;
    \\uniform vec2 texel;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec3 c = texture(texture0, uv).rgb * 0.25;
    \\    c += texture(texture0, uv + vec2(texel.x, 0.0)).rgb * 0.25;
    \\    c += texture(texture0, uv + vec2(0.0, texel.y)).rgb * 0.25;
    \\    c += texture(texture0, uv + texel).rgb * 0.25;
    \\    float l = max(max(c.r, c.g), c.b);
    \\    finalColor = vec4(c * smoothstep(0.84, 0.99, l), 1.0);
    \\}
;

const glow_blur_fs =
    \\#version 330
    \\in vec2 uv;
    \\uniform sampler2D texture0;
    \\uniform vec2 dirStep;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec3 c = texture(texture0, uv).rgb * 0.227;
    \\    c += texture(texture0, uv + dirStep * 1.385).rgb * 0.316;
    \\    c += texture(texture0, uv - dirStep * 1.385).rgb * 0.316;
    \\    c += texture(texture0, uv + dirStep * 3.231).rgb * 0.07;
    \\    c += texture(texture0, uv - dirStep * 3.231).rgb * 0.07;
    \\    finalColor = vec4(c, 1.0);
    \\}
;

pub const Glow = struct {
    bright: ?rl.Shader = null,
    blur: rl.Shader = undefined,
    a: ?rl.RenderTexture2D = null,
    b: rl.RenderTexture2D = undefined,
    strength: f32 = 0.8,

    fn pass(sh: rl.Shader, src: rl.Texture2D, dst: rl.RenderTexture2D) void {
        const from: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(src.width), .height = @floatFromInt(-src.height) };
        const to: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(dst.texture.width), .height = @floatFromInt(dst.texture.height) };

        rl.BeginTextureMode(dst);
        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 255 });
        rl.BeginShaderMode(sh);
        rl.DrawTexturePro(src, from, to, .{}, 0, rl.WHITE);
        rl.EndShaderMode();
        rl.EndTextureMode();
    }

    pub fn process(g: *Glow, scene: rl.Texture2D) void {
        if (g.bright == null) {
            g.bright = shader(glow_vs, glow_bright_fs);
            g.blur = shader(glow_vs, glow_blur_fs);
        }

        const w = @max(16, @divTrunc(scene.width, 4));
        const h = @max(16, @divTrunc(scene.height, 4));

        if (g.a) |t| {
            if (t.texture.width != w or t.texture.height != h) {
                rl.UnloadRenderTexture(t);
                rl.UnloadRenderTexture(g.b);
                g.a = null;
            }
        }

        if (g.a == null) {
            g.a = rl.LoadRenderTexture(w, h);
            g.b = rl.LoadRenderTexture(w, h);
            rl.SetTextureFilter(g.a.?.texture, rl.TEXTURE_FILTER_BILINEAR);
            rl.SetTextureFilter(g.b.texture, rl.TEXTURE_FILTER_BILINEAR);
        }

        const a = g.a.?;
        const bright = g.bright.?;
        const texel = [2]f32{ 1.0 / @as(f32, @floatFromInt(scene.width)), 1.0 / @as(f32, @floatFromInt(scene.height)) };
        const step_loc = rl.GetShaderLocation(g.blur, "dirStep");
        const tx = 1.0 / @as(f32, @floatFromInt(w));
        const ty = 1.0 / @as(f32, @floatFromInt(h));

        rl.SetShaderValue(bright, rl.GetShaderLocation(bright, "texel"), &texel, rl.SHADER_UNIFORM_VEC2);
        pass(bright, scene, a);

        for ([_]f32{ 1, 2.2 }) |k| {
            const hs = [2]f32{ tx * k, 0 };
            const vs = [2]f32{ 0, ty * k };

            rl.SetShaderValue(g.blur, step_loc, &hs, rl.SHADER_UNIFORM_VEC2);
            pass(g.blur, a.texture, g.b);
            rl.SetShaderValue(g.blur, step_loc, &vs, rl.SHADER_UNIFORM_VEC2);
            pass(g.blur, g.b.texture, a);
        }
    }

    pub fn composite(g: *Glow) void {
        const a = g.a orelse return;
        const from: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(a.texture.width), .height = @floatFromInt(-a.texture.height) };
        const to: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(rl.GetScreenWidth()), .height = @floatFromInt(rl.GetScreenHeight()) };
        const k: u8 = @intFromFloat(std.math.clamp(g.strength, 0, 1) * 255);

        rl.BeginBlendMode(rl.BLEND_ADDITIVE);
        rl.DrawTexturePro(a.texture, from, to, .{}, 0, .{ .r = k, .g = k, .b = k, .a = 255 });
        rl.EndBlendMode();
    }
};
