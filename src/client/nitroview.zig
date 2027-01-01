const std = @import("std");
const nitro = @import("nitro.zig");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const bendsign = @import("bendsign.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const grading = @import("look.zig");
const game_mod = @import("game.zig");

const Game = game_mod.Game;
const rush = shared.rush;
const race = shared.race;
const Tier = rush.Tier;

pub const Call = enum { knockdown, knocked, wrecked, near, roll, spin, flip, whip, perfect };
pub const Run = enum { drift, slip, air };

const Tally = struct { kind: Run = .drift, value: f32 = 0, age: f32 = 9 };

const tally_hold: f32 = 1.2;

const Note = struct { kind: Call = .near, value: f32 = 0, age: f32 = 9 };

const note_cap = 4;
const note_life: f32 = 1.9;

var notes: [note_cap]Note = @splat(.{});
var tally: Tally = .{};
var flash_age: f32 = 9;
pub var gauge_bottom: f32 = 0;
var flash_tier: Tier = .off;
var fill_age: f32 = 9;
var knock_age: f32 = 9;
var clock: f32 = 0;
var baked_grade = false;
var baked_violet = false;

pub fn reset() void {
    grading.dropRaceLut();
    baked_grade = (@import("walkcam.zig").setting("DF_RACELUT", "debug.df.racelut") orelse 1) > 0 and grading.bakeRaceLut(grading.uniforms());
    if (baked_grade) {
        _ = passer(.plain, .whole, .day);
        _ = passer(.smear, .whole, .day);
    }

    baked_violet = @import("assets.zig").mobile and baked_grade and grading.bakeVioletLut(grading.uniforms());

    if (@import("assets.zig").mobile) {
        // A boost can reach all four
        // variants in consecutive frames, including the first visible dome.
        for ([_]Kind{ .plain, .smear, .shock, .dome }) |kind| {
            _ = passer(kind, .whole, if (baked_violet) .violet else .none);
        }
        _ = flarer();
    }
    notes = @splat(.{});
    tally = .{};
    racing = false;
    smear_level = 0;
    burst_level = 0;
    speed_level = 0;
    feel = 0;
    calm_feel = 0;
    cruise = 0;
    flash_age = 9;
    fill_age = 9;
    knock_age = 9;
}

pub fn activated(t: Tier) void {
    flash_age = 0;
    flash_tier = t;
}

pub fn filled() void {
    fill_age = 0;
}

pub fn callout(kind: Call, value: f32) void {
    if (kind == .knockdown) knock_age = 0;

    for (&notes) |*n| {
        if (n.kind == kind and n.age < note_life) {
            n.value = if (kind == .knockdown) n.value + 1 else value;
            n.age = @min(n.age, 0.12);

            return;
        }
    }

    var oldest: usize = 0;

    for (notes, 0..) |n, i| {
        if (n.age > notes[oldest].age) oldest = i;
    }

    notes[oldest] = .{ .kind = kind, .value = if (kind == .knockdown) 1 else value, .age = 0 };
}

pub fn tallyUp(kind: Run, value: f32) void {
    tally = .{ .kind = kind, .value = value, .age = 0 };
}

pub fn counter(left: f32, right: f32, line: f32) void {
    if (tally.age >= tally_hold) return;

    const v = theme.view();
    const pad = v.sp(16);
    const high = pad * 2 + theme.capHeight(theme.heavy, v.fs(24));
    const plate: rl.Rectangle = .{ .x = left - pad, .y = @round(line + v.sp(10) - high), .width = right - left + pad * 2, .height = high };
    const cy = plate.y + high / 2;
    const a = std.math.clamp((tally_hold - tally.age) / 0.3, 0, 1);
    const big = v.fs(24);
    const small = v.fs(16);
    const base = cy + theme.capHeight(theme.heavy, big) / 2 - theme.capHeight(theme.body, small) / 2;
    const unit_right = right - theme.inkWidth(theme.body, "M", small) - v.sp(6);
    const timed = tally.kind == .air;
    var buf: [16]u8 = undefined;
    const text = (if (timed) std.fmt.bufPrintSentinel(&buf, "{d:.1}", .{tally.value}, 0) else std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @intFromFloat(tally.value))}, 0)) catch return;
    const label: [:0]const u8 = switch (tally.kind) {
        .drift => "DRIFT",
        .slip => "SLIPSTREAM",
        .air => "AIR TIME",
    };

    theme.round(plate, v.sp(12), theme.fade(kit.navy, 0.66 * a));
    theme.writeInk(theme.body, label, left, base, small, theme.fade(kit.cream, 0.9 * a));
    theme.writeInkRight(theme.heavy, text, unit_right, cy, big, theme.fade(kit.cream, a));
    theme.writeInkRight(theme.body, if (timed) "S" else "M", right, base, small, theme.fade(kit.cream, 0.9 * a));
}

pub fn update(dt: f32) void {
    clock += dt;
    tally.age += dt;
    flash_age += dt;
    fill_age += dt;
    tap_age += dt;
    denied_age += dt;
    knock_age += dt;

    for (&notes) |*n| n.age += dt;
}

fn rgb(r: u8, g: u8, b: u8, a: f32) rl.Color {
    return .{ .r = r, .g = g, .b = b, .a = @intFromFloat(std.math.clamp(a, 0, 1) * 255) };
}

fn hue(t: Tier, a: f32) rl.Color {
    return switch (t) {
        .off, .yellow => rgb(255, 196, 36, a),
        .blue => rgb(40, 196, 255, a),
        .orange => rgb(255, 112, 22, a),
        .shock => rgb(232, 44, 240, a),
    };
}

fn pale(t: Tier, a: f32) rl.Color {
    return switch (t) {
        .off, .yellow => rgb(255, 238, 150, a),
        .blue => rgb(190, 244, 255, a),
        .orange => rgb(255, 206, 110, a),
        .shock => rgb(255, 176, 255, a),
    };
}

fn point(x: f32, y: f32) rl.Vector2 {
    return .{ .x = x, .y = y };
}

fn streaks(g: *const Game, v: theme.View) void {
    const car = g.vehicles[race.player_slot];
    const s = car.rush;

    if (s.wrecked() or (s.tier == .off and speed_level < 0.1)) return;

    const count: usize = switch (s.tier) {
        .off => 22,
        .yellow => 26,
        .blue => 28,
        .orange => 30,
        .shock => 18,
    };
    const strength: f32 = switch (s.tier) {
        .off => 0.22 * speed_level,
        .yellow => 0.6,
        .blue => 0.62,
        .orange => 0.66,
        .shock => 0.85 * smear_level,
    };
    const surge: f32 = if (s.tier == .off) 1 else (1 + 0.8 * @exp(-s.since * 4)) * std.math.clamp(s.since / 0.12, 0, 1);
    const cx = focus_x * v.w;
    const cy = focus_y * v.h;
    const total: f32 = @floatFromInt(count);

    for (0..count) |i| {
        const fi: f32 = @floatFromInt(i);
        const seed = @sin(fi * 12.9898) * 43758.5453;
        const r0 = seed - @floor(seed);
        const seed1 = @sin(fi * 78.233) * 24634.6345;
        const r1 = seed1 - @floor(seed1);
        const ang = (fi + r0) / total * std.math.tau;
        const dx = @cos(ang);
        const dy = @sin(ang);

        if (dy < (if (s.tier == .shock) @as(f32, -0.92) else -0.45)) continue;

        const tx = if (dx > 0.001) (v.w - cx) / dx else if (dx < -0.001) -cx / dx else 1e9;
        const ty = if (dy > 0.001) (v.h - cy) / dy else if (dy < -0.001) -cy / dy else 1e9;
        const edge = @min(tx, ty);
        const phase = @mod(clock * (1.6 + r0 * 1.6) + r1 * 7, 1);
        const start = edge * (0.68 + phase * 0.3);
        const shock: f32 = if (s.tier == .shock) 1 else 0;
        const len = edge * (0.07 + 0.08 * r1 + (if (s.tier == .off) @as(f32, 0) else 0.08 + 0.12 * r0) + shock * (0.08 + 0.04 * r0)) * @min(surge, 1.4);
        const wide = v.sp((0.8 + r0 * 1.2) * (if (s.tier == .off) @as(f32, 1) else 0.75));
        const a = @min(1, (1 - phase) * phase * 3.4) * strength * @min(surge, 1.3);
        const color = if (s.tier == .off) rgb(255, 250, 244, a) else if (s.tier == .shock) (if (r1 > 0.45) rgb(255, 236, 250, a) else rgb(255, 110, 205, a)) else if (r1 > 0.66) rgb(250, 244, 255, a) else if (r1 > 0.33) rgb(190, 150, 255, a) else rgb(255, 130, 230, a);
        const tip = point(cx + dx * start, cy + dy * start);
        const end = cx + dx * (start + len);
        const end_y = cy + dy * (start + len);

        rl.DrawTriangle(tip, point(end - dy * wide, end_y + dx * wide), point(end + dy * wide, end_y - dx * wide), color);
        rl.DrawTriangle(tip, point(end + dy * wide, end_y - dx * wide), point(end - dy * wide, end_y + dx * wide), color);
    }

    if (s.tier != .shock) return;

    for ([_]f32{ 2.5, 2.66, 2.36, 0.62, 0.47 }, 0..) |ang, i| {
        const fi: f32 = @floatFromInt(i);
        const dx = @cos(ang);
        const dy = @sin(ang);
        const tx = if (dx > 0) (v.w - cx) / dx else -cx / dx;
        const edge = @min(tx, (v.h - cy) / dy);
        const phase = @mod(clock * (0.9 + fi * 0.23) + fi * 0.37, 1);
        const start = edge * (0.45 + phase * 0.4);
        const len = edge * (0.22 + 0.06 * fi / 4);
        const a = @min(1, (1 - phase) * phase * 4) * strength * @min(surge, 1.3);
        const wide = v.sp(1.1 + 0.4 * phase);
        const tip = point(cx + dx * start, cy + dy * start);
        const end = cx + dx * (start + len);
        const end_y = cy + dy * (start + len);

        rl.DrawTriangle(tip, point(end - dy * wide * 2.4, end_y + dx * wide * 2.4), point(end + dy * wide * 2.4, end_y - dx * wide * 2.4), rgb(255, 120, 210, a * 0.3));
        rl.DrawTriangle(tip, point(end + dy * wide * 2.4, end_y - dx * wide * 2.4), point(end - dy * wide * 2.4, end_y + dx * wide * 2.4), rgb(255, 120, 210, a * 0.3));
        rl.DrawTriangle(tip, point(end - dy * wide, end_y + dx * wide), point(end + dy * wide, end_y - dx * wide), rgb(255, 240, 250, a));
        rl.DrawTriangle(tip, point(end + dy * wide, end_y - dx * wide), point(end - dy * wide, end_y + dx * wide), rgb(255, 240, 250, a));
    }
}

fn rays(g: *const Game, v: theme.View) void {
    const car = g.vehicles[race.player_slot];

    if (car.rush.wrecked() or car.rush.tier != .shock or smear_since > 0.5) return;

    const t = smear_since;
    const env = smoothstep(0.1, 0.18, t) * (1 - smoothstep(0.32, 0.5, t)) * burst_level;

    if (env <= 0.01) return;

    const cx = focus_x * v.w;
    const cy = focus_y * v.h;
    const count = 8;

    for (0..count) |i| {
        const fi: f32 = @floatFromInt(i);
        const seed = @sin(fi * 41.17 + 3.1) * 15731.743;
        const r0 = seed - @floor(seed);
        const ang = std.math.pi * (1.06 + 0.88 * (fi + 0.2 + r0 * 0.6) / count);
        const dx = @cos(ang);
        const dy = @sin(ang);
        const tx = if (dx > 0.001) (v.w - cx) / dx else if (dx < -0.001) -cx / dx else 1e9;
        const ty = if (dy < -0.001) -cy / dy else 1e9;
        const edge = @min(tx, ty);
        const start = edge * (0.58 + 0.2 * smoothstep(0.1, 0.5, t) + 0.05 * r0);
        const len = edge * (0.2 + 0.1 * r0);
        const wide = v.sp(0.5 + r0 * 0.5);
        const a = env * (0.2 + 0.15 * r0);
        const color = if (i % 3 == 1) rgb(255, 150, 226, a) else rgb(255, 246, 255, a);
        const tip = point(cx + dx * start, cy + dy * start);
        const mid = start + len * 0.55;
        const end = start + len;
        const left = point(cx + dx * mid - dy * wide, cy + dy * mid + dx * wide);
        const right = point(cx + dx * mid + dy * wide, cy + dy * mid - dx * wide);
        const tail = point(cx + dx * end, cy + dy * end);

        rl.DrawTriangle(tip, left, right, color);
        rl.DrawTriangle(tip, right, left, color);
        rl.DrawTriangle(tail, right, left, color);
        rl.DrawTriangle(tail, left, right, color);
    }
}

var violet_now: f32 = 0;
var sun_side: f32 = 0;
var smear_level: f32 = 0;
var burst_level: f32 = 0;
var smear_since: f32 = 9;
var speed_level: f32 = 0;
var calm_cap: f32 = 0.4;
var focus_x: f32 = 0.5;
var focus_y: f32 = 0.42;

const Pass = struct { shader: rl.Shader, cg: c_int, aim: c_int, look: c_int, dome: c_int, bowl: c_int, pace: c_int, fo: c_int, bx: c_int, lv: c_int, ef: c_int, hero: c_int, hero_on: c_int };
const Flare = struct { shader: rl.Shader, sun: c_int, hero: c_int, cover: c_int };

const Kind = enum { plain, smear, shock, dome };

var passes: [3][4]?Pass = @splat(@splat(null));
var flare_state: ?Flare = null;

const flare_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\out vec2 sp;
    \\out vec4 tint;
    \\void main() {
    \\    sp = vertexTexCoord;
    \\    tint = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const pass_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform vec2 aim;
    \\uniform vec4 look;
    \\uniform float pace;
    \\out vec2 uv;
    \\out vec4 fld;
    \\out highp vec2 pv;
    \\out highp vec2 t0;
    \\out highp vec2 t1;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    fld = vertexColor;
    \\    vec2 pull = (aim - vertexTexCoord) * vertexPosition.z;
    \\    pv = pull * pace;
    \\    t0 = vertexTexCoord + pull * (1.0 - pace * 0.5);
    \\    t1 = vertexTexCoord + pull * (1.12 + pace * 0.1) - (aim - vertexTexCoord) * look.x * vertexColor.r * 0.022;
    \\    gl_Position = mvp * vec4(vertexPosition.xy, 0.0, 1.0);
    \\}
;

const hero_vs =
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

const hero_fs =
    \\#version 330
    \\in vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\
++ grading.glsl ++
    \\void main() {
    \\    vec4 a = texture(texture0, uv);
    \\    vec3 c = a.rgb;
    \\    if (a.a > 0.004) c = colorGrade(c / a.a, vec2(uv.x, 1.0 - uv.y)) * a.a;
    \\    finalColor = vec4(c, a.a);
    \\}
;

var hero_rt: ?rl.RenderTexture2D = null;
var hero_shader: ?rl.Shader = null;
var hero_cg: c_int = -1;

pub fn heroTarget(w: c_int, h: c_int) rl.RenderTexture2D {
    if (hero_rt) |rt| {
        if (rt.texture.width == w and rt.texture.height == h) return rt;

        rl.UnloadRenderTexture(rt);
    }

    const rt = rl.LoadRenderTexture(w, h);

    rl.SetTextureFilter(rt.texture, rl.TEXTURE_FILTER_BILINEAR);
    hero_rt = rt;

    return rt;
}

fn heroTexture() ?rl.Texture2D {
    const rt = hero_rt orelse return null;

    return rt.texture;
}

pub fn heroComposite() void {
    const rt = hero_rt orelse return;

    if (hero_shader == null) {
        hero_shader = @import("gfx.zig").mediumShader(hero_vs, hero_fs);
        hero_cg = rl.GetShaderLocation(hero_shader.?, "cg");
    }

    const sh = hero_shader.?;
    const src = rl.Rectangle{ .x = 0, .y = 0, .width = @floatFromInt(rt.texture.width), .height = @floatFromInt(-rt.texture.height) };
    const dst = rl.Rectangle{ .x = 0, .y = 0, .width = @floatFromInt(rl.GetScreenWidth()), .height = @floatFromInt(rl.GetScreenHeight()) };

    const grade = grading.uniforms();

    rl.SetShaderValueV(sh, hero_cg, &grade, rl.SHADER_UNIFORM_VEC4, 5);
    rl.BeginShaderMode(sh);
    rl.BeginBlendMode(rl.BLEND_ALPHA_PREMULTIPLY);
    rl.DrawTexturePro(rt.texture, src, dst, .{}, 0, rl.WHITE);
    rl.EndBlendMode();
    rl.EndShaderMode();
}

const Stage = enum { whole, early, late };

fn passSource(comptime kind: Kind, comptime stage: Stage) [:0]const u8 {
    const head =
        \\#version 330
        \\in highp vec2 uv;
        \\in vec4 fld;
        \\in highp vec2 pv;
        \\in highp vec2 t0;
        \\in highp vec2 t1;
        \\out vec4 finalColor;
        \\uniform sampler2D texture0;
        \\uniform highp vec2 aim;
        \\uniform highp vec4 look;
        \\uniform vec4 dome;
        \\uniform vec4 bowl;
        \\uniform highp float pace;
        \\uniform vec4 fo;
        \\uniform vec4 bx;
        \\uniform vec4 lv;
        \\uniform vec4 ef;
        \\uniform sampler2D hero;
        \\uniform float heroOn;
        \\
    ++ grading.glsl ++
        \\void main() {
        \\
    ;
    const field = if (kind != .plain)
        \\    highp vec2 p = vec2(uv.x, 1.0 - uv.y);
        \\    float keep = fld.g;
        \\    float tr = fld.r;
        \\    float tb = fld.b;
        \\    float ta = fld.a;
        \\    highp vec2 dd = t1 - uv;
        \\
    else
        "";
    const coverage = if (kind == .shock or kind == .dome)
        \\    float wash = smoothstep(0.012, 0.08, max(tr, tb));
        \\    float haze = ta * smoothstep(0.004, 0.08, ta);
        \\
    else
        "";
    const lens = if (kind == .dome)
        \\    highp vec2 dv = (uv - dome.xy) / vec2(dome.z, uv.y > dome.y ? bowl.x : bowl.y);
        \\    float r = length(dv);
        \\    float hull = (1.0 - smoothstep(0.985, 1.0, r)) * dome.w * keep;
        \\    highp vec2 base = uv + (dome.xy - uv) * hull * bowl.w * (0.34 * (1.0 - r * r) + 0.2 * smoothstep(0.72, 0.99, r));
        \\
    else
        \\    highp vec2 base = uv;
        \\
    ;
    const bend = if (kind == .shock or kind == .dome)
        \\    vec4 a = texture(texture0, base + dd * (0.28 * keep));
        \\    vec3 c = a.rgb * a.a;
        \\
    else if (kind == .smear and @import("assets.zig").mobile)
        \\    vec4 a = texture(texture0, uv);
        \\    vec3 c = mix(a.rgb, texture(texture0, uv + dd * 0.65).rgb, 0.38) * a.a;
        \\
    else if (kind == .smear)
        \\    vec4 a0 = texture(texture0, uv);
        \\    vec3 na = a0.rgb;
        \\    vec3 fa = vec3(0.0);
        \\    float wn = 1.0;
        \\    float wf = 0.0;
        \\    highp vec2 span = dd * vec2(textureSize(texture0, 0));
        \\    float taps = clamp(ceil(length(span) * 0.5), 2.0, 11.0);
        \\    float jit = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
        \\    for (int i = 1; i < 12; i++) {
        \\        if (float(i) > taps) break;
        \\        float k = (float(i) - jit) / taps;
        \\        float w = 1.0 - 0.5 * k;
        \\        vec3 t = texture(texture0, uv + dd * k).rgb * w;
        \\        if (k < 0.5) {
        \\            na += t;
        \\            wn += w;
        \\        } else {
        \\            fa += t;
        \\            wf += w;
        \\        }
        \\    }
        \\    vec4 a = vec4(na / wn, a0.a);
        \\    vec3 b = fa / wf;
        \\    vec3 c = (na + fa) / (wn + wf) * a0.a;
        \\
    else
        \\    vec4 a = texture(texture0, uv);
        \\    vec3 c = a.rgb * a.a;
        \\
    ;
    const split = if (kind == .shock or kind == .dome)
        \\    float horizon = 1.0 - smoothstep(0.04, 0.46, p.y);
        \\    vec3 tint = mix(vec3(1.08, 0.89, 1.11), vec3(0.64, 0.74, 0.96), horizon);
        \\    c *= mix(vec3(1.0), tint, (look.y + look.x * tr * 0.10) * wash);
        \\    float sunw = smoothstep(0.15, 0.85, ef.x > 0.0 ? p.x : 1.0 - p.x) * abs(ef.x) * clamp(tr * 1.6, 0.0, 1.0);
        \\    c += (1.0 - c) * vec3(0.51, 0.34, 0.29) * (sunw * ef.w * wash);
        \\
    else
        "";
    const dots = if (kind == .shock or kind == .dome)
        \\    highp vec2 cell = gl_FragCoord.xy / look.w;
        \\    vec2 q = fract(vec2(cell.x + cell.y, cell.y - cell.x) * 0.7071) - 0.5;
        \\    float dots = (1.0 - smoothstep(0.08, 0.15, length(q))) * tb * ef.w * wash;
        \\    c += (vec3(1.0, 0.5, 0.95) - c) * dots * 0.2;
        \\    vec3 lit = c * 1.22 + vec3(0.07, 0.045, 0.0);
        \\    c = mix(c, lit + max(lit - 0.72, 0.0) * vec3(0.9, 0.75, 0.5), look.z * (0.6 + 0.4 * keep) * wash);
        \\
    else
        "";
    const glass = if (kind == .dome)
        \\    float q1 = (r - 1.0) * dome.z * 95.0;
        \\    highp float r2 = length(vec2(dv.x, (uv.y - dome.y) / bowl.z));
        \\    float q2 = (r2 - 1.0) * dome.z * 240.0;
        \\    float back = uv.y > dome.y ? exp(-q2 * q2) * (1.0 - smoothstep(0.9, 1.0, r)) : 0.0;
        \\    float inside = (1.0 - smoothstep(0.985, 1.0, r)) * (0.3 + 0.7 * keep);
        \\    float mist = inside * (0.4 + 0.42 * smoothstep(0.1, 1.0, r)) * (0.7 + 0.3 * smoothstep(-0.2, 0.6, (uv.y - dome.y) / bowl.x));
        \\    float glass = exp(-q1 * q1) * 0.75 + back * 0.32;
        \\    float lens = smoothstep(0.86, 0.95, r) * (1.0 - smoothstep(0.95, 0.985, r)) * hull;
        \\    c *= 1.0 - lens * vec3(0.3, 0.26, 0.18);
        \\    c = mix(c, vec3(0.95, 0.96, 1.0), dome.w * clamp(keep * glass + mist, 0.0, 1.0));
        \\
    else
        "";
    const out = if (kind == .shock or kind == .dome)
        \\    vec3 outc = mix(clamp(c, 0.0, 1.0), vec3(0.95, 0.96, 1.0), haze);
        \\
    else
        \\    vec3 outc = c;
        \\
    ;
    const tail = if (stage == .late)
        \\    vec4 hh = texture(hero, uv) * heroOn;
        \\    vec3 hc = hh.rgb;
        \\
    ++
        \\    finalColor = vec4(colorGrade(hc + clamp(outc, 0.0, 1.0) * (1.0 - hh.a), uv), 1.0);
        \\}
    else
        \\#ifdef RACE_VIOLET_LUT
        \\    vec3 spot = outc * (31.0 / 32.0) + (0.5 / 32.0);
        \\    vec3 deep = textureLod(raceVioletLut, spot, 0.0).rgb;
        \\    vec3 graded = mix(textureLod(raceGradeLut, spot, 0.0).rgb, deep, cg[3].x);
        \\    vec2 corner = (uv - 0.5) * vec2(1.0, 0.75);
        \\    graded = clamp(graded * (1.0 - cg[0].w * smoothstep(0.08, 0.42, dot(corner, corner) * 2.0)), 0.0, 1.0);
        \\#else
        \\    vec3 graded = colorGrade(outc, uv);
        \\#endif
        \\    finalColor = vec4(graded, 1.0);
        \\}
    ;
    const early_out =
        \\    finalColor = vec4(c, 1.0);
        \\}
    ;
    const late_in =
        \\    vec3 c = texture(texture0, uv).rgb;
        \\
    ;

    return switch (stage) {
        .whole => head ++ field ++ coverage ++ lens ++ bend ++ split ++ dots ++ glass ++ out ++ tail,
        .early => head ++ field ++ coverage ++ lens ++ bend ++ split ++ glass ++ early_out,
        .late => head ++ field ++ coverage ++ late_in ++ dots ++ out ++ tail,
    };
}

const Lut = enum { none, day, violet };

var lut_passes: [2]?Pass = @splat(null);
var violet_passes: [4]?Pass = @splat(null);

fn passer(kind: Kind, stage: Stage, lut: Lut) Pass {
    const slot = switch (lut) {
        .none => &passes[@backingInt(stage)][@backingInt(kind)],
        .day => &lut_passes[@backingInt(kind)],
        .violet => &violet_passes[@backingInt(kind)],
    };

    if (slot.*) |p| return p;

    const sh = if (lut == .violet) switch (kind) {
        inline else => |k| @import("gfx.zig").mediumShader(pass_vs, comptime "#version 330\n#define RACE_GRADE_LUT\n#define RACE_VIOLET_LUT" ++ passSource(k, .whole)["#version 330".len..]),
    } else if (lut == .day) switch (kind) {
        inline .plain, .smear => |k| @import("gfx.zig").mediumShader(pass_vs, comptime "#version 330\n#define RACE_GRADE_LUT" ++ passSource(k, .whole)["#version 330".len..]),
        else => unreachable,
    } else switch (kind) {
        inline else => |k| switch (stage) {
            inline else => |st| @import("gfx.zig").mediumShader(pass_vs, comptime passSource(k, st)),
        },
    };

    if (lut != .none) grading.bindRaceLut(sh);

    slot.* = .{ .shader = sh, .cg = rl.GetShaderLocation(sh, "cg"), .aim = rl.GetShaderLocation(sh, "aim"), .look = rl.GetShaderLocation(sh, "look"), .dome = rl.GetShaderLocation(sh, "dome"), .bowl = rl.GetShaderLocation(sh, "bowl"), .pace = rl.GetShaderLocation(sh, "pace"), .fo = rl.GetShaderLocation(sh, "fo"), .bx = rl.GetShaderLocation(sh, "bx"), .lv = rl.GetShaderLocation(sh, "lv"), .ef = rl.GetShaderLocation(sh, "ef"), .hero = rl.GetShaderLocation(sh, "hero"), .hero_on = rl.GetShaderLocation(sh, "heroOn") };

    return slot.*.?;
}

const flare_fs =
    \\#version 330
    \\in vec2 sp;
    \\in vec4 tint;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform vec4 sun;
    \\uniform sampler2D hero;
    \\uniform vec3 cover;
    \\void main() {
    \\    vec2 at = vec2(sun.x, 1.0 - sun.y);
    \\    vec2 o = vec2(sun.z, 0.0);
    \\    vec2 q = vec2(0.0, sun.z);
    \\    vec3 s = texture(texture0, at).rgb + texture(texture0, at + o).rgb + texture(texture0, at - o).rgb + texture(texture0, at + q).rgb;
    \\    float seen = smoothstep(2.6, 3.6, dot(s, vec3(0.3333)));
    \\    vec2 u = sp * 2.0 - 1.0;
    \\    float r = length(u);
    \\    float a = exp(-r * r * 4.0) * (1.0 - smoothstep(0.85, 1.0, r)) + sun.w * exp(-(r - 0.82) * (r - 0.82) * 300.0);
    \\    float under = 1.0 - texture(hero, gl_FragCoord.xy / cover.xy).a * cover.z;
    \\    finalColor = vec4(tint.rgb * a * tint.a * seen * under, 1.0);
    \\}
;

fn flarer() Flare {
    if (flare_state) |s| return s;

    const sh = @import("gfx.zig").shader(flare_vs, flare_fs);

    flare_state = .{ .shader = sh, .sun = rl.GetShaderLocation(sh, "sun"), .hero = rl.GetShaderLocation(sh, "hero"), .cover = rl.GetShaderLocation(sh, "cover") };

    return flare_state.?;
}

pub fn feed(t: Tier, since: f32, fill: f32, pace: f32, racing_now: bool, dt: f32) void {
    const ending = smoothstep(0, 0.8, fill * rush.tune(t).burn);
    const want: f32 = if (t == .shock) @import("nitrofx.zig").ebbing(fill) * smoothstep(0, 0.25, since) * ending else 0;
    const rate: f32 = if (want > smear_level) 12 else 5;
    const rise = smoothstep(0.4, 1.0, pace);
    const over = std.math.clamp((pace - 1) / 0.48, 0, 1);

    cruise = if (racing_now and pace > 0.93) @min(1, cruise + dt / cruise_build) else @max(0, cruise - dt * 0.4);
    calm_feel += ((if (racing_now) rise * 0.8 + smoothstep(0, 1, cruise) * 0.2 else 0) - calm_feel) * @min(1, dt * 3);
    feel = if (racing_now) @min(1, calm_feel * 0.75 + over * 0.4) else 0;

    const fast: f32 = if (racing_now and nitro.skip & 16384 == 0) @min(1.2, rise * 0.75 + smoothstep(0, 1, cruise) * 0.2 + over * 0.45) else 0;

    racing = racing_now;
    smear_level += (want - smear_level) * @min(1, dt * rate);
    burst_level += ((if (t == .shock) @import("nitrofx.zig").ebbing(fill) * ending else 0) - burst_level) * @min(1, dt * (if (t == .shock and since < 1.9) @as(f32, 30) else 4));
    speed_level += (fast - speed_level) * @min(1, dt * 4);
    calm_cap += ((if (t == .yellow or t == .blue or t == .orange) @as(f32, 0.65) else 0.4) - calm_cap) * @min(1, dt * 4);
    smear_since = if (t == .shock) since else smear_since + dt;

    if (smear_level < 0.004) smear_level = 0;
    if (burst_level < 0.004) burst_level = 0;
    if (speed_level < 0.004) speed_level = 0;
}

const cruise_build: f32 = 8;

pub var racing = false;
pub var feel: f32 = 0;
pub var calm_feel: f32 = 0;
var cruise: f32 = 0;

pub fn heroWanted() bool {
    return smear_level > 0 or burst_level > 0 or smear_since < 3.6;
}

pub fn cruiseMotion() bool {
    return racing and nitro.skip & (8192 | 16384) == 0 and !heroWanted();
}

fn smearing() bool {
    return smear_level > 0 or speed_level > 0;
}

const tall: f32 = 0.8;

fn carBox(g: *const Game, cam: rl.Camera3D, w: f32, h: f32) [4]f32 {
    const car = g.vehicles[race.player_slot];

    if (car.rush.wrecked()) return .{ -2, -2, -2, -2 };

    const s = car.spec();
    const alpha = g.accumulator / shared.movement.dt;
    const pos = car.prev.lerp(car.pos, alpha);
    const fwd = car.forward().scale(s.length * 0.5 + 0.05);
    const side = car.right().scale(s.width * 0.5 + 0.08);
    var lo = [2]f32{ 1, 1 };
    var hi = [2]f32{ 0, 0 };

    for ([_]f32{ -1, 1 }) |a| {
        for ([_]f32{ -1, 1 }) |b| {
            for ([_]f32{ 0.0, s.height + 0.05 }) |up| {
                const p = pos.add(fwd.scale(a)).add(side.scale(b)).add(.{ .y = up });
                const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);

                lo = .{ @min(lo[0], at.x / w), @min(lo[1], at.y / h) };
                hi = .{ @max(hi[0], at.x / w), @max(hi[1], at.y / h) };
            }
        }
    }

    return .{ lo[0], lo[1], hi[0], hi[1] };
}

fn quad(x: f32, y: f32, half: f32, w: f32, h: f32, col: [4]u8) void {
    rlgl.rlColor4ub(col[0], col[1], col[2], col[3]);
    rlgl.rlTexCoord2f(0, 0);
    rlgl.rlVertex2f((x - half) * w, y * h - half * w);
    rlgl.rlTexCoord2f(0, 1);
    rlgl.rlVertex2f((x - half) * w, y * h + half * w);
    rlgl.rlTexCoord2f(1, 1);
    rlgl.rlVertex2f((x + half) * w, y * h + half * w);
    rlgl.rlTexCoord2f(1, 0);
    rlgl.rlVertex2f((x + half) * w, y * h - half * w);
}

fn flare(scene: rl.Texture2D, cam: rl.Camera3D, sun: shared.math.Vec3, w: f32, h: f32, hero: ?rl.Texture2D) void {
    const look = shared.math.Vec3{ .x = cam.target.x - cam.position.x, .y = cam.target.y - cam.position.y, .z = cam.target.z - cam.position.z };

    if (look.normalize().dot(sun) < 0.3 or nitro.skip & 32768 != 0) return;

    const far = rl.Vector3{ .x = cam.position.x + sun.x * 500, .y = cam.position.y + sun.y * 500, .z = cam.position.z + sun.z * 500 };
    const at = rl.GetWorldToScreen(far, cam);
    const x = at.x / w;
    const y = at.y / h;

    if (x < -0.1 or x > 1.1 or y < -0.1 or y > 1.1) return;

    const edge = std.math.clamp(@min(@min(x, 1 - x), @min(y, 1 - y)) * 6 + 0.4, 0, 1);
    const fl = flarer();
    const values = [4]f32{ std.math.clamp(x, 0.01, 0.99), std.math.clamp(y, 0.01, 0.99), 0.006, 0 };
    const ghosts = [_]struct { t: f32, size: f32, col: [4]u8 }{
        .{ .t = 0, .size = 0.2, .col = .{ 255, 236, 200, 110 } },
        .{ .t = 0.45, .size = 0.025, .col = .{ 255, 170, 90, 60 } },
        .{ .t = 0.8, .size = 0.05, .col = .{ 150, 255, 170, 40 } },
        .{ .t = 1.25, .size = 0.035, .col = .{ 120, 170, 255, 50 } },
        .{ .t = 1.6, .size = 0.09, .col = .{ 210, 140, 255, 30 } },
    };

    const cover = [3]f32{ w, h, if (hero != null) 1 else 0 };

    rl.SetShaderValue(fl.shader, fl.sun, &values, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(fl.shader, fl.cover, &cover, rl.SHADER_UNIFORM_VEC3);
    rl.BeginShaderMode(fl.shader);
    rl.SetShaderValueTexture(fl.shader, fl.hero, hero orelse scene);
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlSetTexture(scene.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (ghosts) |gh| {
        const a: u8 = @intFromFloat(@as(f32, @floatFromInt(gh.col[3])) * edge);

        quad(x + (0.5 - x) * 2 * gh.t, y + (0.5 - y) * 2 * gh.t, gh.size, w, h, .{ gh.col[0], gh.col[1], gh.col[2], a });
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rl.EndBlendMode();
    rl.EndShaderMode();
}

const grid_x = 32;
const grid_y = 18;
const smear_inner: f32 = 0.3;
const smear_outer: f32 = 0.85;
const smear_pull: f32 = 0.27;
const calm_inner: f32 = 0.36;
const calm_outer: f32 = 0.72;

const Node = struct { x: f32, y: f32, spread: f32, reach: f32, edge: f32, dots: f32, haze: f32, keep: f32, d: f32 };

const Field = struct { focus: [2]f32, box: [4]f32, level: f32, share: f32, edge: f32, haze: f32, front: f32, dots: f32, look: [4]f32, dome: [4]f32, bowl: [4]f32, pace: f32, outer: bool };

fn node(f: Field, x: f32, y: f32) Node {
    const d = std.math.hypot(x - f.focus[0], (y - f.focus[1]) * tall);
    const mid = [2]f32{ (f.box[0] + f.box[2]) * 0.5, (f.box[1] + f.box[3]) * 0.5 };
    const half = [2]f32{ @max((f.box[2] - f.box[0]) * 0.62, 0.01), @max((f.box[3] - f.box[1]) * 0.62, 0.01) };
    const body = smoothstep(0.95, 1.12, std.math.hypot((x - mid[0]) / (half[0] * 0.95), (y - mid[1]) / (half[1] * 0.95)));
    const plume = (1 - smoothstep(0.55, 0.8, @abs(x - mid[0]) / half[0])) * smoothstep(mid[1], f.box[3], y);
    const keep = @min(body, 1 - plume);
    const inner = calm_inner + (smear_inner - calm_inner) * f.share;
    const outside = calm_outer + (smear_outer - calm_outer) * f.share;
    const u = @max(0, (d - inner) / (outside - inner));
    const road_hold: f32 = if (@import("assets.zig").mobile) 0.65 else 0.46;
    const ground = 1 - road_hold * (1 - f.share) * smoothstep(f.focus[1] - 0.02, f.focus[1] + 0.12, y);
    const below = smoothstep(f.focus[1] - 0.01, f.focus[1] + 0.08, y);
    const flank = smoothstep(0.2, 0.4, @abs(x - f.focus[0])) * (1 - smoothstep(f.focus[1] - 0.25, f.focus[1] - 0.45, y)) * (0.45 + 0.55 * smoothstep(f.focus[1], f.focus[1] + 0.12, y));
    const depth = @max(0.07 + 0.08 * smoothstep(f.focus[1] - 0.12, f.focus[1] - 0.02, y) + 0.85 * below, flank);
    const radial = f.level * @min(if (u < 1) 0.12 * u + 0.88 * u * u else 2 * u - 1, 1.25) * ground * depth * smear_pull * (1 - 0.45 * f.share);
    const reach = if (@import("assets.zig").mobile) radial else radial * keep * (1 - (1 - f.share) * 0.78 * (1 - below) * (1 - flank));
    const outer = smoothstep(0.3, 0.8, d);
    const rim = smoothstep(0.2, 0.78, d);
    const band = smoothstep(f.front - 0.34, f.front - 0.04, d) * (1 - smoothstep(f.front + 0.02, f.front + 0.16, d));

    return .{
        .x = x,
        .y = y,
        .spread = reach / @max(d, 0.05),
        .reach = reach,
        .edge = outer * (0.3 + 0.7 * outer) * (0.35 + 0.65 * keep) * f.edge,
        .dots = f.dots * (0.45 + 0.55 * rim),
        .haze = std.math.clamp(f.haze * band * (0.4 + 0.6 * outer), 0, 0.7),
        .keep = keep,
        .d = d,
    };
}

fn kindOf(nodes: [4]Node, round: bool) Kind {
    if (round) return .dome;

    var tinted = false;
    var moved = false;

    for (nodes) |n| {
        if (n.edge > 0.01 or n.dots > 0.01 or n.haze > 0.003) tinted = true;
        if (n.reach > 0.002) moved = true;
    }

    return if (tinted) .shock else if (moved) .smear else .plain;
}

fn covered(f: Field, i: usize, j: usize) bool {
    const x0 = @as(f32, @floatFromInt(i)) / grid_x;
    const x1 = @as(f32, @floatFromInt(i + 1)) / grid_x;
    const y0 = 1 - @as(f32, @floatFromInt(j + 1)) / grid_y;
    const y1 = 1 - @as(f32, @floatFromInt(j)) / grid_y;
    const pad: f32 = 0.02;

    return x1 > f.dome[0] - f.dome[2] - pad and x0 < f.dome[0] + f.dome[2] + pad and y1 > f.dome[1] - f.bowl[1] - pad and y0 < f.dome[1] + f.bowl[0] + pad;
}

fn corner(n: Node, w: f32, h: f32) void {
    rlgl.rlColor4ub(@intFromFloat(@min(n.edge, 1) * 255), @intFromFloat(std.math.clamp(n.keep, 0, 1) * 255), @intFromFloat(@min(n.dots, 1) * 255), @intFromFloat(n.haze * 255));
    rlgl.rlTexCoord2f(n.x, 1 - n.y);
    rlgl.rlVertex3f(n.x * w, n.y * h, n.spread);
}

fn flat(x: f32, y: f32) Node {
    return .{ .x = x, .y = y, .spread = 0, .reach = 0, .edge = 0, .dots = 0, .haze = 0, .keep = 1, .d = 0 };
}

fn screen(scene: rl.Texture2D, f: Field, w: f32, h: f32, stage: Stage, hero: ?rl.Texture2D) void {
    var nodes: [grid_y + 1][grid_x + 1]Node = undefined;
    var kinds: [grid_y][grid_x]Kind = @splat(@splat(.plain));
    var used = [4]bool{ true, false, false, false };
    const moving = fieldMoving(f);

    if (moving) {
        used[0] = false;

        for (&nodes, 0..) |*row, j| {
            for (row, 0..) |*n, i| n.* = node(f, @as(f32, @floatFromInt(i)) / grid_x, @as(f32, @floatFromInt(j)) / grid_y);
        }

        for (&kinds, 0..) |*row, j| {
            for (row, 0..) |*k, i| {
                k.* = kindOf(.{ nodes[j][i], nodes[j + 1][i], nodes[j + 1][i + 1], nodes[j][i + 1] }, f.dome[3] > 0.003 and covered(f, i, j));
                used[@backingInt(k.*)] = true;
            }
        }
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableColorBlend();

    var grade = grading.uniforms();

    if (stage != .early and violet_now > 0) {
        const wash = violet_now * 2.4;

        grading.violet(&grade, wash);

        if (grade[1][3] == 0) grade[1][3] = 2;
    }

    const lut: Lut = if (!baked_grade or stage != .whole) .none else if (violet_now == 0) .day else if (baked_violet) .violet else .none;

    if (lut != .none) grading.useRaceLut();

    if (lut != .none and baked_violet) {
        grading.useVioletLut();
        grade[3][0] = violet_now * 2.4 / grading.violet_peak;
    }

    for ([_]Kind{ .plain, .smear, .shock, .dome }, used) |kind, active| {
        if (!active) continue;

        const p = passer(kind, stage, if (lut == .day and kind != .plain and kind != .smear) (if (baked_violet) .violet else .none) else lut);

        const aim = [2]f32{ f.focus[0], 1 - f.focus[1] };

        rl.SetShaderValue(p.shader, p.aim, &aim, rl.SHADER_UNIFORM_VEC2);
        rl.SetShaderValueV(p.shader, p.cg, &grade, rl.SHADER_UNIFORM_VEC4, 5);

        const look = if (kind == .shock or kind == .dome) f.look else [4]f32{ 0, 0, 0, f.look[3] };
        const pace: f32 = if (kind != .plain) f.pace else 0;

        rl.SetShaderValue(p.shader, p.look, &look, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValue(p.shader, p.pace, &pace, rl.SHADER_UNIFORM_FLOAT);

        if (kind != .plain) {
            const inner = calm_inner + (smear_inner - calm_inner) * f.share;
            const outside = calm_outer + (smear_outer - calm_outer) * f.share;
            const mid = [2]f32{ (f.box[0] + f.box[2]) * 0.5, (f.box[1] + f.box[3]) * 0.5 };
            const fo = [4]f32{ f.focus[0], f.focus[1], inner, outside - inner };
            const bx = [4]f32{ mid[0], mid[1], @max((f.box[2] - f.box[0]) * 0.62, 0.01), @max((f.box[3] - f.box[1]) * 0.62, 0.01) };
            const lv = [4]f32{ f.level, 0.65 * (1 - f.share), f.front, smear_pull };
            const ef = [4]f32{ sun_side, f.dots, f.haze, if (kind == .shock or kind == .dome) violet_now else 0 };

            rl.SetShaderValue(p.shader, p.fo, &fo, rl.SHADER_UNIFORM_VEC4);
            rl.SetShaderValue(p.shader, p.bx, &bx, rl.SHADER_UNIFORM_VEC4);
            rl.SetShaderValue(p.shader, p.lv, &lv, rl.SHADER_UNIFORM_VEC4);
            rl.SetShaderValue(p.shader, p.ef, &ef, rl.SHADER_UNIFORM_VEC4);
        }

        if (kind == .dome) {
            rl.SetShaderValue(p.shader, p.dome, &f.dome, rl.SHADER_UNIFORM_VEC4);
            rl.SetShaderValue(p.shader, p.bowl, &f.bowl, rl.SHADER_UNIFORM_VEC4);
        }

        rl.BeginShaderMode(p.shader);

        if (stage == .late) {
            const on: f32 = if (hero != null) 1 else 0;

            rl.SetShaderValue(p.shader, p.hero_on, &on, rl.SHADER_UNIFORM_FLOAT);
            rl.SetShaderValueTexture(p.shader, p.hero, hero orelse scene);
        }

        rlgl.rlSetTexture(scene.id);
        rlgl.rlBegin(rlgl.RL_QUADS);

        if (!moving) {
            for ([_]Node{ flat(0, 0), flat(0, 1), flat(1, 1), flat(1, 0) }) |n| corner(n, w, h);
        } else {
            for (0..grid_y) |j| {
                var i: usize = 0;

                while (i < grid_x) : (i += 1) {
                    if (kinds[j][i] != kind) continue;

                    _ = rlgl.rlCheckRenderBatchLimit(4);

                    if (kind != .plain) {
                        for ([_]Node{ nodes[j][i], nodes[j + 1][i], nodes[j + 1][i + 1], nodes[j][i + 1] }) |n| corner(n, w, h);

                        continue;
                    }

                    const first = i;

                    while (i + 1 < grid_x and kinds[j][i + 1] == .plain) i += 1;

                    const left = @as(f32, @floatFromInt(first)) / grid_x;
                    const right = @as(f32, @floatFromInt(i + 1)) / grid_x;
                    const top = @as(f32, @floatFromInt(j)) / grid_y;
                    const low = @as(f32, @floatFromInt(j + 1)) / grid_y;

                    for ([_]Node{ flat(left, top), flat(left, low), flat(right, low), flat(right, top) }) |n| corner(n, w, h);
                }
            }
        }

        rlgl.rlEnd();
        rlgl.rlSetTexture(0);
        rl.EndShaderMode();
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableColorBlend();
}

fn fieldFor(cam: rl.Camera3D, g: *const Game, sun: shared.math.Vec3, w: f32, h: f32) Field {
    const lx = cam.target.x - cam.position.x;
    const lz = cam.target.z - cam.position.z;
    const span = @max(@sqrt(lx * lx + lz * lz), 0.001);
    const ahead = rl.Vector3{ .x = cam.position.x + lx / span * 400, .y = cam.position.y, .z = cam.position.z + lz / span * 400 };
    const vp = rl.GetWorldToScreen(ahead, cam);

    focus_x = std.math.clamp(vp.x / w, 0.3, 0.7);
    focus_y = std.math.clamp(vp.y / h, 0.25, 0.6);

    const punch = nitro.shockPulse();
    const since = smear_since;
    const smear_on = nitro.skip & 16384 == 0;
    const grade_on = nitro.skip & 131072 == 0;
    const live = burst_level;
    const peak = smoothstep(0.05, 0.3, since) * (1 - 0.35 * smoothstep(0.7, 1.7, since));
    const strong = smear_level * (0.85 + 0.15 * punch) * (1 + 0.3 * peak);
    const calm = if (@import("gfx.zig").depth_motion) 0 else speed_level * 0.85 * calm_cap;
    const level = if (smear_on) @max(strong, calm) else 0;
    const grade = if (grade_on) live * smoothstep(0.04, 0.3, since) * (1 - 0.45 * smoothstep(1.2, 2.6, since)) else 0;
    const dome = if (nitro.skip & 262144 == 0 and since < 0.26) live * smoothstep(0.03, 0.06, since) * (1 - smoothstep(0.17, 0.24, since)) else 0;
    const shell = bubble(g, cam, w, h, since, dome);

    const sd = (sun.x * -lz + sun.z * lx) / span;

    sun_side = std.math.clamp(sd * 2.5, -1, 1);
    violet_now = if (grade_on) live * smoothstep(0.0, 0.17, since) * (1 - smoothstep(0.52, 1.55, since)) * 0.3 else 0;
    const field = Field{
        .focus = .{ focus_x, focus_y },
        .box = if (level > 0 or grade > 0 or dome > 0) carBox(g, cam, w, h) else .{ -2, -2, -2, -2 },
        .level = level,
        .share = smoothstep(0, 0.12, strong - calm) * smoothstep(0, 0.6, smear_level),
        .edge = if (grade_on) live * smoothstep(0.06, 0.25, since) * (1 - 0.3 * smoothstep(0.8, 1.7, since)) else 0,
        .haze = if (grade_on) live * smoothstep(0.1, 0.18, since) * (1 - smoothstep(0.28, 0.42, since)) * 1.1 else 0,
        .front = 0.1 + 0.75 * smoothstep(0.1, 0.36, since),
        .dots = if (nitro.skip & 524288 == 0) live * smoothstep(0.25, 0.45, since) * (1 - 0.6 * smoothstep(0.7, 1.4, since)) * violet_now else 0,
        .look = .{ if (grade_on) live * smoothstep(0.08, 0.3, since) * (1 - 0.4 * smoothstep(0.9, 1.6, since)) else 0, grade * 0.4, 0.25 * live * smoothstep(0.9, 1.5, since) * (1 - smoothstep(2.2, 2.9, since)), @max(w * 0.0062, 5) },
        .dome = shell[0],
        .bowl = shell[1],
        .pace = if (nitro.skip & 268435456 == 0) live * smoothstep(0.03, 0.2, since) else 0,
        .outer = false,
    };

    return field;
}

fn fieldMoving(f: Field) bool {
    return f.level > 0 or f.edge > 0 or f.haze > 0 or f.dots > 0 or f.dome[3] > 0;
}

var post_rt: ?rl.RenderTexture2D = null;
var posted: ?Field = null;
var pending: ?Field = null;

fn postTarget(w: c_int, h: c_int) rl.RenderTexture2D {
    if (post_rt) |rt| {
        if (rt.texture.width == w and rt.texture.height == h) return rt;

        rl.UnloadRenderTexture(rt);
    }

    const rt = rl.LoadRenderTexture(w, h);

    rl.SetTextureFilter(rt.texture, rl.TEXTURE_FILTER_BILINEAR);
    post_rt = rt;

    return rt;
}

pub fn process(scene: rl.Texture2D, cam: rl.Camera3D, g: *const Game, sun: shared.math.Vec3, on: bool, whole: bool) void {
    posted = null;
    pending = null;

    if (!on or !g.racing or nitro.skip & 8192 != 0) return;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const field = fieldFor(cam, g, sun, w, h);

    if (@import("assets.zig").mobile) {
        pending = field;
        return;
    }

    for ([_]Kind{ .plain, .smear, .shock }) |kind| {
        _ = passer(kind, .early, .none);
        _ = passer(kind, .late, .none);
    }

    if (whole or !fieldMoving(field) or scene.width >= rl.GetRenderWidth()) {
        pending = field;

        return;
    }

    const rt = postTarget(scene.width, scene.height);
    const rw: f32 = @floatFromInt(rt.texture.width);
    const rh: f32 = @floatFromInt(rt.texture.height);

    rl.BeginTextureMode(rt);
    rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 255 });
    screen(scene, field, rw, rh, .early, null);
    rl.EndTextureMode();
    posted = field;
}

pub fn folded() bool {
    return posted != null;
}

pub fn blit(scene: rl.Texture2D, cam: rl.Camera3D, g: *const Game, sun: shared.math.Vec3, hero: bool) bool {
    if (!g.racing) {
        racing = false;

        return false;
    }

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());

    if (posted) |field| {
        const cover = if (hero) heroTexture() else null;

        if (post_rt) |rt| screen(rt.texture, field, w, h, .late, cover);

        flare(scene, cam, sun, w, h, cover);

        return true;
    }

    if (pending) |field| {
        screen(scene, field, w, h, .whole, null);
    } else {
        const src = rl.Rectangle{ .x = 0, .y = 0, .width = @floatFromInt(scene.width), .height = @floatFromInt(-scene.height) };

        rl.DrawTexturePro(scene, src, .{ .x = 0, .y = 0, .width = w, .height = h }, .{}, 0, rl.WHITE);
    }

    flare(scene, cam, sun, w, h, null);

    return true;
}

fn bubble(g: *const Game, cam: rl.Camera3D, w: f32, h: f32, since: f32, strength: f32) [2][4]f32 {
    const car = g.vehicles[race.player_slot];

    if (strength <= 0 or car.rush.wrecked()) return .{ .{ 0, 0, 1, 0 }, .{ 1, 1, 1, 0 } };

    const alpha = g.accumulator / shared.movement.dt;
    const pos = car.prev.lerp(car.pos, alpha);
    const radius = 3 + 70 * @max(0, since - 0.03) + 900 * std.math.pow(f32, @max(0, since - 0.09), 2);
    const head = car.forward();
    const run = @max(std.math.hypot(head.x, head.z), 0.001);
    const ahead = radius + car.spec().length * 0.5 + 1.0;
    const cx = pos.x + head.x / run * ahead;
    const cz = pos.z + head.z / run * ahead;
    const centre = rl.Vector3{ .x = cx, .y = shared.terrain.height(cx, cz), .z = cz };
    const lx = cam.target.x - cam.position.x;
    const lz = cam.target.z - cam.position.z;
    const ll = @max(std.math.hypot(lx, lz), 0.001);
    const fx = lx / ll * radius;
    const fz = lz / ll * radius;
    const c = rl.GetWorldToScreen(centre, cam);
    const top = rl.GetWorldToScreen(.{ .x = centre.x, .y = centre.y + radius, .z = centre.z }, cam);
    const side = rl.GetWorldToScreen(.{ .x = centre.x - fz, .y = centre.y, .z = centre.z + fx }, cam);
    const front = rl.GetWorldToScreen(.{ .x = centre.x - fx, .y = centre.y, .z = centre.z - fz }, cam);
    const back = rl.GetWorldToScreen(.{ .x = centre.x + fx, .y = centre.y, .z = centre.z + fz }, cam);
    const bend: f32 = if (nitro.skip & 16777216 == 0) 1 else 0;

    return .{
        .{ c.x / w, 1 - c.y / h, @max(@abs(side.x - c.x) / w, 0.001), strength },
        .{ @max((c.y - top.y) / h, 0.001), @max((front.y - c.y) / h, 0.001), @max((c.y - back.y) / h, 0.0005), bend },
    };
}

fn smoothstep(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

var sheet: ?rl.Texture2D = null;
var seen_taps: u8 = 0;
var seen_denied: u8 = 0;
var tap_age: f32 = 9;
var denied_age: f32 = 9;

const sheet_w = 160;
const sheet_h = 32;

fn texture() rl.Texture2D {
    if (sheet) |t| return t;

    var pixels: [sheet_w * sheet_h]rl.Color = undefined;

    for (0..sheet_h) |y| {
        for (0..sheet_w) |x| {
            const v = (@as(f32, @floatFromInt(y)) + 0.5) / sheet_h * 2 - 1;
            const a: f32 = if (x < 128) glow: {
                const u = (@as(f32, @floatFromInt(x)) + 0.5) / 128;
                const ends = std.math.clamp(@min(u, 1 - u) / 0.09, 0, 1);

                break :glow @exp(-v * v * 5.5) * ends * ends * (1 - v * v);
            } else blob: {
                const u = (@as(f32, @floatFromInt(x - 128)) + 0.5) / 32 * 2 - 1;

                break :blob std.math.clamp(1 - u * u, 0, 1) * std.math.clamp(1 - u * u, 0, 1) * (1 - v * v * 0.5);
            };

            pixels[y * sheet_w + x] = .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(std.math.clamp(a, 0, 1) * 255) };
        }
    }

    const image: rl.Image = .{ .data = &pixels, .width = sheet_w, .height = sheet_h, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const t = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
    sheet = t;

    return t;
}

fn halo(x: f32, y: f32, w: f32, h: f32, color: rl.Color) void {
    rl.DrawTexturePro(texture(), .{ .x = 0, .y = 0, .width = 128, .height = sheet_h }, .{ .x = x, .y = y, .width = w, .height = h }, .{}, 0, color);
}

fn sweep(x0: f32, x1: f32, at: f32, wide: f32, y: f32, h: f32, color: rl.Color) void {
    const left = @max(x0, at - wide / 2);
    const right = @min(x1, at + wide / 2);

    if (right - left < 0.5) return;

    const k = 32 / wide;

    rl.DrawTexturePro(texture(), .{ .x = 128 + (left - (at - wide / 2)) * k, .y = 0, .width = (right - left) * k, .height = sheet_h }, .{ .x = left, .y = y, .width = right - left, .height = h }, .{}, 0, color);
}

fn bar(x: f32, y: f32, w: f32, h: f32, color: rl.Color) void {
    if (w <= 0) return;

    rl.DrawRectangleRec(.{ .x = x, .y = y, .width = w, .height = h }, color);
}

fn flicker(x0: f32, x1: f32, y: f32, amp: f32, thick: f32, color: rl.Color) void {
    if (x1 - x0 < 4) return;

    const step = @floor(clock * 22);
    const parts: usize = 22;
    var last = point(x0, y);

    for (1..parts + 1) |i| {
        const k = @as(f32, @floatFromInt(i)) / parts;
        const n = @sin((step * 13.1 + @as(f32, @floatFromInt(i))) * 91.7) * 4375.5;
        const jag = (n - @floor(n) - 0.5) * 2 * amp * @sin(k * std.math.pi);
        const next = point(x0 + (x1 - x0) * k, y + jag);

        rl.DrawLineEx(last, next, thick, color);
        last = next;
    }
}

pub fn gauge(g: *const Game, left: rl.Rectangle, right: rl.Rectangle, fill_row: bool) void {
    if (nitro.skip & 64 != 0) return;

    const v = theme.view();
    const car = g.vehicles[race.player_slot];
    const s = car.rush;
    const fill = std.math.clamp(car.nitro, 0, 1);
    const full = fill >= rush.shock_need and s.tier == .off;
    const lit = s.perfectReady(car.nitro);
    const active = s.tier != .off;
    const pulse = 0.5 + 0.5 * @sin(clock * 9);

    if (s.taps != seen_taps) tap_age = 0;
    if (s.denied != seen_denied) denied_age = 0;

    seen_taps = s.taps;
    seen_denied = s.denied;

    const gap = v.sp(if (fill_row) 12 else 14);
    const lo = left.x + left.width + gap;
    const hi = right.x - gap;
    const available = hi - lo;
    const fits = available >= v.sp(if (fill_row) 220 else 290);
    const w = @round(if (!fits) v.sp(430) else if (fill_row) available else @min(v.sp(430), available));
    const h = left.height;
    const x = @round(if (!fits) v.cx() - w / 2 else if (fill_row) lo else std.math.clamp(v.cx() - w / 2, lo, hi - w));
    const y = @round(if (fits) left.y else @max(left.y + left.height, right.y + right.height) + v.sp(10));

    gauge_bottom = y + h;
    const tone: Tier = if (active) s.tier else if (full) .shock else .yellow;
    const pad = v.sp(16);
    const tx = x + pad;
    const tw = w - pad * 2;
    const th = @max(4, @round(v.sp(8)));
    const ty = @round(y + h * 0.65 - th / 2);
    const end = tx + tw * fill;
    const px = @max(1, @round(v.sp(1.2)));

    theme.round(.{ .x = x, .y = y, .width = w, .height = h }, v.sp(12), theme.fade(kit.navy, 0.66));

    if (active or full) {
        const strength: f32 = if (s.tier == .shock or full) 0.5 + 0.28 * pulse else 0.46;

        halo(tx - th, ty - th * 1.5, @max(th * 3, end - tx + th * 2), th * 4, hue(tone, strength));
    }

    bar(tx, ty, tw, th, theme.fade(kit.dusk, 0.72));
    bar(tx, ty + th, tw, px, rgb(255, 255, 255, 0.1));

    const charging = s.tier == .yellow and s.tap_full and s.since < rush.tap_window;
    const body = if (charging) theme.mix(pale(.shock, 1), hue(.shock, 1), s.since / rush.tap_window) else if (lit) rgb(46, 176, 245, 1) else if (active or full) hue(tone, 1) else rgb(214, 166, 74, 1);

    if (fill > 0.002) {
        rl.DrawRectangleGradientH(@intFromFloat(tx), @intFromFloat(ty), @intFromFloat(@round(end - tx)), @intFromFloat(th), if (s.tier == .shock) rgb(112, 30, 246, 1) else theme.mix(body, kit.navy, 0.42), if (s.tier == .shock) rgb(255, 44, 178, 1) else body);
        bar(tx, ty, end - tx, px, theme.fade(pale(if (lit) .blue else tone, 1), 0.6));
    }

    if (fill > 0.03 and (active or full or s.idle < 0.2)) {
        const speed: f32 = switch (s.tier) {
            .off => 0.55,
            .yellow => 0.9,
            .blue => 1.25,
            .orange => 1.6,
            .shock => 2.1,
        };

        for (0..2) |k| {
            const at = tx + @mod(clock * speed + @as(f32, @floatFromInt(k)) * 0.5, 1) * (end - tx);

            sweep(tx, end, at, v.sp(58), ty, th, theme.fade(pale(tone, 1), if (active) 0.75 else 0.4));
        }
    }

    var tick: usize = 1;

    while (tick < 20) : (tick += 1) {
        const at = @round(tx + tw * @as(f32, @floatFromInt(tick)) / 20);

        bar(at, ty, px, th, theme.fade(kit.navy, 0.78));
    }

    for (0..5) |k| {
        const at = @round(tx + (tw - px) * @as(f32, @floatFromInt(k)) / 4);

        bar(at, ty + th + v.sp(3), px, v.sp(3), theme.fade(kit.muted, 0.55));
    }

    if (s.tier == .yellow and s.zone_hi > 0) {
        const a = @round(tx + tw * @max(0, s.zone_lo));
        const b = @round(tx + tw * s.zone_hi);
        const blue = rgb(90, 214, 255, if (lit) 0.75 + 0.25 * pulse else 0.95);

        bar(a, ty, b - a, th, rgb(60, 190, 255, if (lit) 0.18 else 0.34));

        for ([_]f32{ a, b }) |at| bar(at - px / 2, ty - v.sp(5), px * 1.5, th + v.sp(10), blue);

        bar(a, ty - v.sp(5), b - a, px, blue);

        if (lit) halo(a - th, ty - th, b - a + th * 2, th * 3, rgb(70, 200, 255, 0.35 + 0.3 * pulse));
    }

    if (s.tier == .shock and fill > 0.01) {
        const lick = v.sp(5) * @sin(clock * 47) + v.sp(3) * @sin(clock * 71);
        const near = @min(v.sp(46), end - tx);

        rl.BeginBlendMode(rl.BLEND_ADDITIVE);
        halo(end - near - lick, ty - th * 1.1, near + v.sp(16) + lick, th * 3.2, rgb(255, 40, 190, 0.9));
        halo(end - near * 0.6, ty - th * 0.5, near * 0.6 + v.sp(9) + lick * 0.5, th * 2, rgb(255, 236, 250, 1));
        rl.EndBlendMode();
    }

    if (active and fill > 0.01) bar(end - px, ty - v.sp(3), px * 2, th + v.sp(6), rgb(255, 255, 255, 0.95));

    bar(tx + tw, ty - v.sp(4), px * 1.5, th + v.sp(8), if (full or s.tier == .shock) pale(.shock, 1) else theme.fade(kit.muted, 0.8));

    if (full or s.tier == .shock) {
        flicker(tx, @max(end, tx + v.sp(30)), ty + th / 2, th * 0.85, px, pale(.shock, 0.8));
    } else if (active and s.tier != .yellow) {
        flicker(@max(tx, end - v.sp(70)), end, ty + th / 2, th * 0.6, px, pale(tone, 0.7));
    }

    if (fill_age < 0.4) bar(tx, ty, end - tx, th, rgb(170, 232, 255, 0.8 * (1 - fill_age / 0.4)));
    if (tap_age < 0.16) bar(x + v.sp(12), y + h - px * 2, w - v.sp(24), px * 2, theme.fade(pale(tone, 1), 1 - tap_age / 0.16));
    if (denied_age < 0.35) {
        const red = theme.fade(kit.red, 1 - denied_age / 0.35);

        bar(tx, ty - px * 2, tw, px, red);
        bar(tx, ty + th + px, tw, px, red);
        bar(tx - px * 2, ty - px * 2, px, th + px * 4, red);
        bar(tx + tw + px, ty - px * 2, px, th + px * 4, red);
    }

    var buf: [16]u8 = undefined;
    const text: [:0]const u8 = switch (s.tier) {
        .off => if (full) "DOUBLE TAP" else std.fmt.bufPrintSentinel(&buf, "{d}%", .{@as(u32, @intFromFloat(fill * 100))}, 0) catch "",
        .yellow => if (lit) "TAP NOW" else "BOOST",
        .blue => "PERFECT",
        .orange => "SUPER",
        .shock => "SHOCKWAVE",
    };
    const label: [:0]const u8 = if (full) "SHOCKWAVE" else "NITRO";
    const ink = if (lit) rgb(150, 232, 255, 0.7 + 0.3 * pulse) else if (full) pale(.shock, 0.72 + 0.28 * pulse) else if (active) pale(s.tier, 1) else kit.cream;
    const mid = y + h * 0.31;
    const beat: f32 = if (active and s.since < 0.2) 1 + (1 - s.since / 0.2) * 0.22 else 1;

    theme.write(theme.body, label, tx, mid, v.fs(17), theme.fade(kit.muted, 0.95));
    theme.writeRight(theme.heavy, text, tx + tw, mid, v.fs(20) * beat, ink);
}

fn calls(v: theme.View) void {
    var row: f32 = 0;
    var buf: [48]u8 = undefined;

    for (notes) |n| {
        if (n.age >= note_life) continue;

        const text: [:0]const u8 = switch (n.kind) {
            .knockdown => if (n.value > 1) (std.fmt.bufPrintSentinel(&buf, "KNOCKDOWN  x{d}", .{@as(u32, @intFromFloat(n.value))}, 0) catch "KNOCKDOWN") else "KNOCKDOWN",
            .knocked => "KNOCKED",
            .wrecked => "WRECKED",
            .near => "NEAR MISS",
            .roll => if (n.value > 1) (std.fmt.bufPrintSentinel(&buf, "BARREL ROLL  x{d}", .{@as(u32, @intFromFloat(n.value))}, 0) catch "BARREL ROLL") else "BARREL ROLL",
            .spin => if (n.value > 1) (std.fmt.bufPrintSentinel(&buf, "360 SPIN  x{d}", .{@as(u32, @intFromFloat(n.value))}, 0) catch "360 SPIN") else "360 SPIN",
            .flip => if (n.value > 1) "DOUBLE BACKFLIP" else "BACKFLIP",
            .whip => "WHIP",
            .perfect => "PERFECT DRIFT",
        };
        const accent = switch (n.kind) {
            .knockdown => hue(.shock, 1),
            .knocked, .wrecked => kit.red,
            .near => kit.yellow,
            .roll, .flip => hue(.orange, 1),
            .spin, .whip => kit.yellow,
            .perfect => hue(.blue, 1),
        };
        const in = std.math.clamp(n.age / 0.14, 0, 1);
        const out = std.math.clamp((note_life - n.age) / 0.3, 0, 1);
        const size = v.fs(22);
        const wide = theme.measure(theme.heavy, text, size) + v.sp(36);
        const height = v.sp(38);
        const x = v.right - wide + (1 - in * (2 - in)) * v.sp(90);
        const y = @round(v.h * 0.3 + row * (height + v.sp(8)));

        theme.round(.{ .x = x, .y = y, .width = wide, .height = height }, v.sp(10), theme.fade(kit.navy, 0.66 * out * in));
        bar(x + wide - v.sp(7), y + v.sp(8), v.sp(3), height - v.sp(16), theme.fade(accent, out * in));
        theme.writeRight(theme.heavy, text, x + wide - v.sp(18), y + height / 2, size, theme.fade(kit.cream, out * in));

        if (n.age < 0.25) halo(x - v.sp(6), y - v.sp(6), wide + v.sp(12), height + v.sp(12), theme.fade(accent, 0.55 * (1 - n.age / 0.25)));

        row += 1;
    }

    if (knock_age < 1.1) {
        const grow = 1 + 0.7 * @exp(-knock_age * 14);
        const a = std.math.clamp((1.1 - knock_age) / 0.3, 0, 1);
        const y = @max(v.h * 0.27, bendsign.bottom);
        const half = v.sp(230) * std.math.clamp(knock_age / 0.12, 0, 1);

        halo(v.cx() - half, y - v.sp(6), half * 2, v.sp(12), hue(.shock, a));
        bar(v.cx() - half * 0.7, y, half * 1.4, v.sp(2), theme.fade(pale(.shock, 1), a));
        halo(v.cx() - half, y + v.sp(44), half * 2, v.sp(12), hue(.shock, a));
        bar(v.cx() - half * 0.7, y + v.sp(50), half * 1.4, v.sp(2), theme.fade(pale(.shock, 1), a));
        theme.center(theme.heavy, "KNOCKDOWN", v.cx() + v.sp(3), y + v.sp(26), v.fs(46) * grow, theme.fade(hue(.shock, 1), a));
        theme.center(theme.heavy, "KNOCKDOWN", v.cx(), y + v.sp(23), v.fs(46) * grow, theme.fade(kit.cream, a));
    }
}

pub fn under(g: *const Game) void {
    const v = theme.view();

    if (g.race.phase == .results or nitro.skip & 64 != 0) return;

    rl.BeginBlendMode(rl.BLEND_ADDITIVE);

    if (nitro.skip & 2097152 == 0) rays(g, v);

    streaks(g, v);
    rl.EndBlendMode();
    calls(v);
}
