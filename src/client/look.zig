const std = @import("std");
const shared = @import("shared");
const rlgl = @import("rlgl");

pub const Look = shared.maps.api.Look;

pub const glsl =
    \\uniform vec4 cg[5];
    \\#ifdef RACE_GRADE_LUT
    \\uniform mediump sampler3D raceGradeLut;
    \\#endif
    \\#ifdef RACE_VIOLET_LUT
    \\uniform mediump sampler3D raceVioletLut;
    \\#endif
    \\vec3 colorGrade(vec3 c, vec2 q) {
    \\    if (cg[1].w < 0.5) return c;
    \\#ifdef RACE_GRADE_LUT
    \\    c = textureLod(raceGradeLut, c * (31.0 / 32.0) + (0.5 / 32.0), 0.0).rgb;
    \\#else
    \\    vec3 graded = max(c * cg[2].rgb + cg[1].rgb * (1.0 - c), 0.0);
    \\    if (cg[1].w > 1.5) {
    \\        float white = smoothstep(0.68, 0.98, min(c.r, min(c.g, c.b)));
    \\        return min(mix(graded, c, white), 1.0);
    \\    }
    \\    c = graded;
    \\    if (cg[0].z != 1.0) c = pow(c, vec3(cg[0].z));
    \\    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    \\    c = clamp(mix(vec3(l), c, cg[0].y), 0.0, 1.0);
    \\    c = mix(c, c * c * (3.0 - 2.0 * c), cg[0].x);
    \\    l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    \\    c += cg[3].rgb * (1.0 - smoothstep(0.0, 0.5, l)) + cg[4].rgb * smoothstep(0.4, 1.0, l);
    \\    c += max(c - 0.72, 0.0) * cg[2].w;
    \\    float top = max(c.r, max(c.g, c.b));
    \\    float vivid = (top - min(c.r, min(c.g, c.b))) / max(top, 0.001);
    \\    float leaf = smoothstep(0.0, 0.05, c.g - c.b) * smoothstep(-0.06, 0.0, c.g - c.r) * (1.0 - smoothstep(0.32, 0.55, top)) * (1.0 - smoothstep(0.52, 0.72, vivid));
    \\    c = mix(c, vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), leaf * cg[3].w);
    \\#endif
    \\    vec2 d = (q - 0.5) * vec2(1.0, 0.75);
    \\    c *= 1.0 - cg[0].w * smoothstep(0.08, 0.42, dot(d, d) * 2.0);
    \\    return clamp(c, 0.0, 1.0);
    \\}
    \\
;

extern fn glGenTextures(n: c_int, texture: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, texture: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, key: c_uint, value: c_int) callconv(.c) void;
extern fn glGetError() callconv(.c) c_uint;

const lut_target: c_uint = 0x806F;
const lut_slot: c_int = 1;
const lut_size = 32;
const Rgb = @Vector(3, f32);
const luminance: Rgb = .{ 0.2126, 0.7152, 0.0722 };
const violet_slot: c_int = 2;
pub const violet_peak: f32 = 0.72;
var lut_id: c_uint = 0;
var violet_id: c_uint = 0;

pub fn dropRaceLut() void {
    if (lut_id != 0) rlgl.rlUnloadTexture(lut_id);
    if (violet_id != 0) rlgl.rlUnloadTexture(violet_id);

    lut_id = 0;
    violet_id = 0;
}

pub fn violet(grade: *[5][4]f32, wash: f32) void {
    grade[1][0] += 0.10 * wash;
    grade[1][2] += 0.14 * wash;
    grade[2][0] *= 1 - 0.12 * wash;
    grade[2][1] *= 1 - 0.46 * wash;
    grade[2][2] *= 1 + 0.10 * wash;
}

pub fn bakeRaceLut(grade: [5][4]f32) bool {
    if (grade[1][3] != 1) return false;

    lut_id = bakeLut(grade, lut_slot);

    return lut_id != 0;
}

pub fn bakeVioletLut(grade: [5][4]f32) bool {
    var strong = grade;

    violet(&strong, violet_peak);
    violet_id = bakeLut(strong, violet_slot);

    return violet_id != 0;
}

fn bakeLut(grade: [5][4]f32, slot: c_int) c_uint {
    const pixels = std.heap.page_allocator.alloc([4]f16, lut_size * lut_size * lut_size) catch return 0;
    defer std.heap.page_allocator.free(pixels);

    var curve: [3][lut_size]f32 = undefined;
    for (&curve, 0..) |*channel, i| {
        for (channel, 0..) |*sample, x| {
            const c = @as(f32, @floatFromInt(x)) / (lut_size - 1);
            const lifted = @max(c * grade[2][i] + grade[1][i] * (1 - c), 0);
            sample.* = if (grade[0][2] == 1) lifted else std.math.pow(f32, lifted, grade[0][2]);
        }
    }

    const shadows: Rgb = grade[3][0..3].*;
    const highlights: Rgb = grade[4][0..3].*;
    const saturation: Rgb = @splat(grade[0][1]);
    const contrast: Rgb = @splat(grade[0][0]);
    const glow: Rgb = @splat(grade[2][3]);
    const zero: Rgb = @splat(0);
    const one: Rgb = @splat(1);
    const two: Rgb = @splat(2);
    const three: Rgb = @splat(3);

    for (pixels, 0..) |*pixel, i| {
        var c: Rgb = .{ curve[0][i % lut_size], curve[1][(i / lut_size) % lut_size], curve[2][i / (lut_size * lut_size)] };
        const gray: Rgb = @splat(@reduce(.Add, c * luminance));
        c = @min(one, @max(zero, gray + (c - gray) * saturation));
        c += (c * c * (three - two * c) - c) * contrast;
        const value = @reduce(.Add, c * luminance);
        c += shadows * @as(Rgb, @splat(1 - shared.terrain.smooth(0, 0.5, value)));
        c += highlights * @as(Rgb, @splat(shared.terrain.smooth(0.4, 1, value)));
        c += @max(c - @as(Rgb, @splat(0.72)), zero) * glow;

        const smooth = shared.terrain.smooth;
        const top = @reduce(.Max, c);
        const vivid = (top - @reduce(.Min, c)) / @max(top, 0.001);
        const leaf = smooth(0, 0.05, c[1] - c[2]) * smooth(-0.06, 0, c[1] - c[0]) * (1 - smooth(0.32, 0.55, top)) * (1 - smooth(0.52, 0.72, vivid));
        const plain: Rgb = @splat(@reduce(.Add, c * luminance));

        c += (plain - c) * @as(Rgb, @splat(leaf * grade[3][3]));
        const least: f32 = @floatFromInt(@min(i % lut_size, @min((i / lut_size) % lut_size, i / (lut_size * lut_size))));

        pixel.* = .{ @floatCast(c[0]), @floatCast(c[1]), @floatCast(c[2]), @floatCast(smooth(0.9, 1, least / (lut_size - 1))) };
    }

    var id: c_uint = 0;

    glGenTextures(1, &id);
    if (id == 0) return 0;

    rlgl.rlActiveTextureSlot(slot);
    glBindTexture(lut_target, id);
    @import("glproc.zig").texImage3D(lut_target, 0, 0x881A, lut_size, lut_size, lut_size, 0, 0x1908, 0x140B, pixels.ptr);
    glTexParameteri(lut_target, 0x2800, 0x2601);
    glTexParameteri(lut_target, 0x2801, 0x2601);
    glTexParameteri(lut_target, 0x2802, 0x812F);
    glTexParameteri(lut_target, 0x2803, 0x812F);
    glTexParameteri(lut_target, 0x8072, 0x812F);
    glBindTexture(lut_target, 0);
    rlgl.rlActiveTextureSlot(0);

    if (glGetError() == 0) return id;

    rlgl.rlUnloadTexture(id);
    return 0;
}

pub fn bindRaceLut(shader: @import("raylib").Shader) void {
    const rl = @import("raylib");
    rl.SetShaderValue(shader, rl.GetShaderLocation(shader, "raceGradeLut"), &lut_slot, rl.SHADER_UNIFORM_INT);

    const second = rl.GetShaderLocation(shader, "raceVioletLut");

    if (second >= 0) rl.SetShaderValue(shader, second, &violet_slot, rl.SHADER_UNIFORM_INT);
}

pub fn useVioletLut() void {
    rlgl.rlActiveTextureSlot(violet_slot);
    glBindTexture(lut_target, violet_id);
    rlgl.rlActiveTextureSlot(0);
}

pub fn useRaceLut() void {
    rlgl.rlActiveTextureSlot(lut_slot);
    glBindTexture(lut_target, lut_id);
    rlgl.rlActiveTextureSlot(0);
}

var override: ?Look = null;
var override_read = false;

pub fn current() Look {
    if (!override_read) {
        override_read = true;
        override = parse();
    }

    if (override) |o| return o;

    const def = shared.maps.current() orelse return .{};

    var look = def.palette.look;

    if (shared.terrain.current == .forest_race and shared.maps.forest_race.noon) {
        look.gamma = 1.05;
        look.sat = 0.80;
        look.lift = .{ 0, 0, 0 };
        look.shadow = .{ 0, 0.004, 0.006 };
    }

    if (shared.terrain.current == .desert_race) look.sat = if (shared.maps.forest_race.noon) 0.74 else if (shared.maps.forest_race.dusk) look.sat * 0.80 else look.sat * 1.05;

    if (shared.terrain.current == .forest_race) {
        look.mute = if (shared.maps.forest_race.noon) 0.55 else 0.35;

        if (shared.maps.forest_race.dusk) look.sat *= 0.76;

        if (shared.maps.forest_race.dawn) look.sat *= 0.86;

        look.lift = .{ 0, 0, 0 };
        look.shadow = .{ 0, 0.004, 0.006 };
    }

    return look;
}

fn parse() ?Look {
    const spec = std.c.getenv("DF_LOOK") orelse return null;
    var v: [21]f32 = @splat(0);
    var n: usize = 0;
    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');

    while (it.next()) |part| : (n += 1) {
        if (n >= v.len) break;

        v[n] = std.fmt.parseFloat(f32, part) catch 0;
    }

    if (n < 20) return null;

    if (n < 21) v[20] = 1;

    return .{
        .on = true,
        .contrast = v[0],
        .sat = v[1],
        .gamma = v[2],
        .vignette = v[3],
        .lift = .{ v[4], v[5], v[6] },
        .gain = .{ v[7], v[8], v[9] },
        .glow = v[10],
        .shadow = .{ v[11], v[12], v[13] },
        .high = .{ v[14], v[15], v[16] },
        .gloss = v[17],
        .wet = v[18],
        .rim = v[19],
        .road = v[20],
    };
}

pub fn uniforms() [5][4]f32 {
    const l = current();

    return .{
        .{ l.contrast, l.sat, l.gamma, l.vignette },
        .{ l.lift[0], l.lift[1], l.lift[2], if (l.on) 1 else 0 },
        .{ l.gain[0], l.gain[1], l.gain[2], l.glow },
        .{ l.shadow[0], l.shadow[1], l.shadow[2], l.mute },
        .{ l.high[0], l.high[1], l.high[2], 0 },
    };
}
