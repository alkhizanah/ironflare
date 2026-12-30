const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const gfx = @import("gfx.zig");
const cfg = @import("dronecfg.zig");

const barrel: f32 = 0.42;
const widest: f32 = 2.2;
const columns = 28;
const rows = 18;
const readout: f32 = 0.014;
const buzz: f32 = 0.0008;
const grain_side = 128;

pub const Motion = struct {
    yaw: f32 = 0,
    pitch: f32 = 0,
    rush: f32 = 0,
    throttle: f32 = 0,
    gain: f32 = 1,
    signal: f32 = 1,
    static: f32 = 0,
};

pub var on = false;
pub var motion: Motion = .{};

var clock: f64 = 0;

const Uniforms = struct { shader: rl.Shader, tune: c_int, seed: c_int, res: c_int, grain: c_int };

var programs: [8]?Uniforms = @splat(null);
var grain: ?rl.Texture2D = null;

const vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform vec2 res;
    \\out highp vec2 uv;
    \\out highp vec2 at;
    \\out float shade;
    \\out vec2 drag;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    at = vertexPosition.xy / res;
    \\    shade = vertexColor.r;
    \\    drag = (vertexColor.gb - vec2(0.50196)) * 0.12;
    \\    gl_Position = mvp * vec4(vertexPosition.xy, 0.0, 1.0);
    \\}
;

const fs =
    \\
    \\in highp vec2 uv;
    \\in highp vec2 at;
    \\in float shade;
    \\in vec2 drag;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform sampler2D grain;
    \\uniform highp vec4 tune;
    \\uniform highp vec4 seed;
    \\uniform highp vec2 res;
    \\void main() {
    \\    highp vec2 p = uv;
    \\#ifdef BLOCKS
    \\    highp vec2 cell = floor(at * vec2(24.0, 14.0));
    \\    vec4 pick = texture(grain, (cell + seed.zw) / 128.0);
    \\    vec4 strip = texture(grain, vec2(seed.z, cell.y + seed.w) / 128.0);
    \\    float torn = step(1.0 - tune.z, max(pick.r, strip.g * 0.985));
    \\    highp vec2 fine = vec2(200.0, 112.0) / (1.0 + floor(pick.g * 2.0));
    \\    p = mix(p, (floor(p * fine) + 0.5) / fine + (pick.ba - 0.5) * vec2(0.05, 0.02), torn);
    \\#endif
    \\#ifdef BLUR
    \\    highp float stir = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    \\    highp vec2 leg = drag * 0.25;
    \\    highp vec2 first = p + leg * (stir - 0.5);
    \\    vec3 c = (texture(texture0, first).rgb + texture(texture0, first + leg).rgb + texture(texture0, first + leg * 2.0).rgb + texture(texture0, first + leg * 3.0).rgb) * 0.25;
    \\#else
    \\    vec3 c = texture(texture0, p).rgb;
    \\#endif
    \\    c *= shade * tune.x;
    \\#ifdef NOISE
    \\    vec4 g = texture(grain, at * res / 256.0 + seed.xy);
    \\    float lum = dot(c, vec3(0.3, 0.59, 0.11));
    \\    c += (g.r - 0.5 + (g.gba - 0.5) * 0.35) * tune.y * (1.0 - 0.5 * min(lum, 1.0));
    \\    c = mix(c, vec3(g.g * 0.75), tune.w);
    \\#endif
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const Kind = packed struct(u3) { noise: bool, blocks: bool, blur: bool };

fn defines(comptime i: u3) []const u8 {
    const k: Kind = @bitCast(i);

    return "#version 330\n" ++ (if (k.noise) "#define NOISE\n" else "") ++ (if (k.blocks) "#define BLOCKS\n" else "") ++ (if (k.blur) "#define BLUR\n" else "");
}

fn program(kind: Kind) *const Uniforms {
    const i: u3 = @bitCast(kind);
    const slot = &programs[i];

    if (slot.*) |*ready| return ready;

    const sh = switch (i) {
        inline else => |k| gfx.mediumShader(vs, comptime defines(k) ++ fs),
    };

    slot.* = .{ .shader = sh, .tune = rl.GetShaderLocation(sh, "tune"), .seed = rl.GetShaderLocation(sh, "seed"), .res = rl.GetShaderLocation(sh, "res"), .grain = rl.GetShaderLocation(sh, "grain") };

    return &slot.*.?;
}

fn grainTexture() rl.Texture2D {
    if (grain) |t| return t;

    var pixels: [grain_side * grain_side * 4]u8 = undefined;
    var prng = std.Random.DefaultPrng.init(41);

    prng.random().bytes(&pixels);

    const img: rl.Image = .{ .data = &pixels, .width = grain_side, .height = grain_side, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const t = rl.LoadTextureFromImage(img);

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_POINT);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_REPEAT);
    grain = t;

    return t;
}

pub fn wanted() bool {
    const v = cfg.v;

    return on and (v.distortion > 0.01 or v.rolling > 0.01 or v.vibration > 0.01 or v.exposure > 0.01 or v.noise > 0.01 or v.blocks > 0.01 or v.blur > 0.01);
}

fn aspect() f32 {
    return @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(rl.GetScreenHeight(), 1)));
}

fn bend() f32 {
    return if (on) barrel * cfg.v.distortion else 0;
}

fn inset() f32 {
    return if (on) 1 - 0.012 * cfg.v.rolling - 0.006 * cfg.v.vibration else 1;
}

pub fn fovy(extra: f32) f32 {
    const base = std.math.degreesToRadians(cfg.v.fov + extra);
    const tall = @min(@tan(base / 2) * (1 + bend()) / inset(), widest / aspect());

    return std.math.radiansToDegrees(2 * std.math.atan(tall));
}

pub fn place(p: rl.Vector2) rl.Vector2 {
    const k = bend();

    if (k <= 0) return p;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const a = w / h;
    const x = p.x / w * 2 - 1;
    const y = p.y / h * 2 - 1;
    const far = unbend(@sqrt((x * x * a * a + y * y) / (a * a + 1)), k, inset());

    return .{ .x = (x * far + 1) * 0.5 * w, .y = (y * far + 1) * 0.5 * h };
}

fn unbend(source: f32, k: f32, m: f32) f32 {
    var r = source;

    for (0..6) |_| {
        const f = r * (1 + k * r * r) / (1 + k) * m - source;
        const slope = (1 + 3 * k * r * r) / (1 + k) * m;

        r -= f / slope;
    }

    return if (source > 1e-4) r / source else (1 + k) / m;
}

const Vertex = struct { x: f32, y: f32, u: f32, v: f32, shade: u8, dx: u8, dy: u8 };

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255 + 0.5);
}

fn wobble(t: f32) [2]f32 {
    return .{ @sin(t * 233) * 0.6 + @sin(t * 401 + 1.3) * 0.4, @sin(t * 271 + 0.7) * 0.6 + @sin(t * 367) * 0.4 };
}

const Lens = struct {
    w: f32,
    h: f32,
    a: f32,
    k: f32,
    m: f32,
    across: f32,
    down: f32,
    t: f32,
    hum: f32,
};

const Row = struct { skew_x: f32, skew_y: f32, clear: f32 };

fn lens(w: f32, h: f32, t: f32) Lens {
    const half = @tan(std.math.degreesToRadians(fovy(0)) / 2);

    return .{ .w = w, .h = h, .a = w / h, .k = bend(), .m = inset(), .across = 1 / (2 * half * w / h), .down = 1 / (2 * half), .t = t, .hum = buzz * cfg.v.vibration * (0.25 + 0.75 * motion.throttle) };
}

fn rowAt(l: Lens, fy: f32) Row {
    const late = (fy - 0.5) * readout * cfg.v.rolling * 2;
    const shaken = wobble(l.t + fy * readout * cfg.v.rolling);

    return .{ .skew_x = motion.yaw * late * l.across + shaken[0] * l.hum / l.a, .skew_y = motion.pitch * late * l.down + shaken[1] * l.hum, .clear = 1 - 0.75 * std.math.clamp((fy - 0.6) / 0.25, 0, 1) };
}

fn vertex(l: Lens, row: Row, fx: f32, fy: f32) Vertex {
    const x = fx * 2 - 1;
    const y = fy * 2 - 1;
    const r = (x * x * l.a * l.a + y * y) / (l.a * l.a + 1);
    const s = (1 + l.k * r) / (1 + l.k) * l.m;
    const u = std.math.clamp((x * s + 1) * 0.5 + row.skew_x, 0, 1);
    const v = std.math.clamp((y * s + 1) * 0.5 + row.skew_y, 0, 1);
    const shut = 0.011 * cfg.v.blur;
    const pull = motion.rush * r * 0.034 * cfg.v.blur;
    const dx = std.math.clamp((motion.yaw * shut * l.across - x * pull) * row.clear, -0.055, 0.055);
    const dy = std.math.clamp((motion.pitch * shut * l.down - y * pull) * row.clear, -0.055, 0.055);

    return .{ .x = fx * l.w, .y = fy * l.h, .u = u, .v = 1 - v, .shade = byte(1 - 0.32 * cfg.v.distortion * r * r), .dx = byte(dx / 0.12 + 0.50196), .dy = byte(-dy / 0.12 + 0.50196) };
}

fn fill(l: Lens, line: *[columns + 1]Vertex, j: usize) void {
    const fy = @as(f32, @floatFromInt(j)) / rows;
    const row = rowAt(l, fy);

    for (line, 0..) |*q, i| q.* = vertex(l, row, @as(f32, @floatFromInt(i)) / columns, fy);
}

fn put(v: Vertex) void {
    rlgl.rlColor4ub(v.shade, v.dx, v.dy, 255);
    rlgl.rlTexCoord2f(v.u, v.v);
    rlgl.rlVertex2f(v.x, v.y);
}

pub fn present(scene: rl.Texture2D) bool {
    if (!wanted()) return false;

    const v = cfg.v;
    const weak = 1 - motion.signal;
    const grit = v.noise * (0.035 + 0.175 * weak * weak) + v.noise * motion.static * 0.5;
    const torn = v.blocks * std.math.clamp((weak - 0.45) * 0.22, 0, 0.12) + v.blocks * motion.static * 0.35;
    const kind: Kind = .{ .noise = v.noise > 0.01, .blocks = v.blocks > 0.01 and torn > 0.0005, .blur = v.blur > 0.01 };
    const p = program(kind);
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());

    clock += rl.GetFrameTime();

    const t: f32 = @floatCast(@mod(clock, 60));
    const beat = @floor(t * 24);
    const slow = @floor(t * 9);
    const tune: [4]f32 = .{ motion.gain, grit, torn, std.math.clamp(motion.static * v.noise, 0, 0.8) };
    const seed: [4]f32 = .{ @mod(beat * 0.6180339, 1), @mod(beat * 0.7548776, 1), @floor(@mod(slow * 37.7, 100)), @floor(@mod(slow * 61.3, 110)) };
    const res: [2]f32 = .{ w, h };

    const l = lens(w, h, t);
    var line: [2][columns + 1]Vertex = undefined;

    rl.SetTextureWrap(scene, rl.TEXTURE_WRAP_CLAMP);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableColorBlend();
    rl.BeginShaderMode(p.shader);
    rl.SetShaderValue(p.shader, p.tune, &tune, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.res, &res, rl.SHADER_UNIFORM_VEC2);

    if (kind.noise or kind.blocks) {
        rl.SetShaderValue(p.shader, p.seed, &seed, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValueTexture(p.shader, p.grain, grainTexture());
    }

    fill(l, &line[0], 0);

    rlgl.rlSetTexture(scene.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (1..rows + 1) |j| {
        const above = &line[(j - 1) % 2];
        const below = &line[j % 2];

        fill(l, below, j);

        for (0..columns) |i| {
            put(above[i]);
            put(below[i]);
            put(below[i + 1]);
            put(above[i + 1]);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rl.EndShaderMode();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableColorBlend();

    return true;
}

test "the lens keeps the centre and the corners where they are and undoes itself" {
    const k: f32 = 0.3;

    for ([_]f32{ 0.05, 0.3, 0.6, 0.9, 1 }) |r| {
        const source = r * (1 + k * r * r) / (1 + k);

        try std.testing.expectApproxEqAbs(r, source * unbend(source, k, 1), 1e-4);
    }

    try std.testing.expectApproxEqAbs(@as(f32, 1), unbend(1, k, 1), 1e-4);
}
