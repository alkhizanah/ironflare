const std = @import("std");
const shared = @import("shared");
const gl = @import("skygl.zig");
const clouds = @import("clouds.zig");
const land = @import("airland.zig");
const jobs = @import("jobs.zig");

const Vec3 = shared.math.Vec3;
const places = shared.maps.airspace_places;
const map = shared.maps.airspace;
const mass = shared.maps.airspace_clouds;
const View = clouds.View;
const Air = clouds.Air;
const smooth = shared.terrain.smooth;
const lerp = std.math.lerp;

const side = 256;
const Layer = enum(u8) { runway, threshold, aim, touch, taxi, slab, road, metal, windows, roof, plain, door, apron };
const layers = @typeInfo(Layer).@"enum".field_names.len;
const runway_piece: f32 = 65;

const Slot = struct {
    const shade: c_uint = 1;
    const skin: c_uint = 4;
    const grit: c_uint = 5;
};

const vs =
    \\layout(location = 0) in highp vec3 spot;
    \\layout(location = 1) in highp vec3 uv;
    \\layout(location = 2) in vec4 paint;
    \\uniform highp mat4 project;
    \\uniform highp vec4 lens[4];
    \\uniform highp vec4 land[3];
    \\out highp vec3 at;
    \\out highp vec2 dark;
    \\out highp float dist;
    \\out vec4 tint;
    \\out vec4 mist;
    \\out highp vec4 rub;
    \\void main() {
    \\    highp vec3 away = vec3(spot.x + land[0].x, spot.y - lens[0].y, spot.z + land[0].z);
    \\    dist = length(away);
    \\    at = uv;
    \\    tint = paint;
    \\    dark = spot.xz * land[1].z + land[1].xy;
    \\    rub = vec4(spot.xz * 0.54, vec2(spot.x * 0.8 + spot.z * 0.6, spot.z * 0.8 - spot.x * 0.6) * 0.071);
    \\    vec3 d = away / dist;
    \\    mist = vec4(skyTone(normalize(vec3(d.x, max(d.y, 0.0), d.z))), hazeOver(lens[0].y, spot.y, dist));
    \\    gl_Position = project * vec4(away, 1.0);
    \\    gl_Position.z -= gl_Position.w * 0.000004 * (1.0 - paint.a);
    \\}
    \\
;

const fs =
    \\in highp vec3 at;
    \\in highp vec2 dark;
    \\in highp float dist;
    \\in vec4 tint;
    \\in vec4 mist;
    \\layout(location = 0) out vec4 color;
    \\in highp vec4 rub;
    \\uniform mediump sampler2DArray skin;
    \\uniform sampler2D shade;
    \\uniform sampler2D grit;
    \\uniform highp vec4 land[3];
    \\void main() {
    \\    vec4 g = texture(skin, at);
    \\    float lit = texture(shade, dark).r;
    \\    float chips = texture(grit, rub.xy).r - 0.5;
    \\    float wear = texture(grit, rub.zw).r - 0.5;
    \\    float strip = step(tint.a, 0.75);
    \\    float edge = clamp((g.a - 0.5) / max(fwidth(g.a), 0.01) + 0.5, 0.0, 1.0);
    \\    float line = mix(g.g, edge, clamp(2.0 - dist * 0.02, 0.0, 1.0)) * clamp(0.86 + chips * 1.6 + wear, 0.0, 1.0);
    \\    vec3 mark = abs(at.z - 4.0) < 0.5 ? vec3(0.80, 0.60, 0.15) : vec3(0.80, 0.80, 0.77);
    \\    vec3 tar = mix(vec3(g.r) * (1.0 + chips * 2.6 + wear * 0.9), mark, line);
    \\    vec3 tone = mix(g.rgb, tar, strip) * tint.rgb * 1.6 * mix(land[2].rgb, vec3(1.0), lit);
    \\    tone += mix(1.0 - g.a, g.b * g.r, strip) * land[2].w * vec3(1.0, 0.74, 0.42);
    \\    tone = mix(tone, mist.rgb, mist.w);
    \\    vec4 over = cloudAt(dist);
    \\    color = vec4(min(tone, vec3(1.0)) * (1.0 - over.a) + over.rgb, 1.0);
    \\}
    \\
;

const dusk_fs =
    \\in highp vec3 at;
    \\in highp vec2 dark;
    \\in highp float dist;
    \\in vec4 tint;
    \\in vec4 mist;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D shade;
    \\uniform highp vec4 land[3];
    \\void main() {
    \\    float lit = texture(shade, dark).r * (1.0 - mist.w);
    \\    float over = cloudAt(dist).a;
    \\    color = vec4(mix(vec3(1.0), land[2].rgb, lit * (1.0 - over)), 1.0);
    \\}
    \\
;

const lamp_vs =
    \\layout(location = 0) in highp vec4 spot;
    \\layout(location = 1) in vec4 paint;
    \\uniform highp mat4 project;
    \\uniform highp vec4 lens[4];
    \\uniform highp vec4 screen;
    \\out highp float dist;
    \\out vec3 tint;
    \\out vec2 way;
    \\void main() {
    \\    int k = gl_VertexID % 6;
    \\    way = vec2(k == 1 || k == 2 || k == 4 ? 1.0 : -1.0, k == 2 || k == 4 || k == 5 ? 1.0 : -1.0);
    \\    highp vec3 away = spot.xyz - lens[0].xyz;
    \\    dist = length(away);
    \\    highp float wide = spot.w * lens[1].x / dist;
    \\    highp float shown = max(wide, 1.5);
    \\    float side = paint.a > 0.75 ? 1.0 : clamp((paint.a > 0.4 ? -away.z : away.z) * 0.1, 0.0, 1.0);
    \\    float haze = exp2(-dist * air[0].w * 1.2);
    \\    tint = paint.rgb * (side * haze * lens[1].y * mix(1.0, wide / shown, 0.45));
    \\    gl_Position = project * vec4(away * (1.0 - min(1.5 / dist, 0.2)), 1.0);
    \\    gl_Position.xy += way * shown * 2.0 * screen.xy * gl_Position.w;
    \\}
    \\
;

const lamp_fs =
    \\in highp float dist;
    \\in vec3 tint;
    \\in vec2 way;
    \\layout(location = 0) out vec4 color;
    \\void main() {
    \\    float d = max(1.0 - dot(way, way), 0.0);
    \\    float core = d * d;
    \\    color = vec4((tint * (0.35 * d + core) + core * core * 0.25 * dot(tint, vec3(0.333))) * (1.0 - cloudAt(dist).a), 0.0);
    \\}
    \\
;

const Lamp = extern struct { x: f32, y: f32, z: f32, size: f32, paint: [4]u8 };

const Vertex = extern struct { x: f32, y: f32, z: f32, u: f32, v: f32, layer: f32, paint: [4]u8 };

const Mesh = struct { list: gl.Id = 0, data: gl.Id = 0, count: c_int = 0, dusk: c_int = 0 };

const Program = struct { id: gl.Id = 0, air: c_int = -1, lens: c_int = -1, screen: c_int = -1, project: c_int = -1, land: c_int = -1 };

var meshes: [places.all.len]Mesh = @splat(.{});
var skin_tex: gl.Id = 0;
var paints: Program = .{};
var dusk: Program = .{};
var shade_ratio: [3]f32 = @splat(1);
var glow: f32 = 0;
var grit_tex: gl.Id = 0;
var lamps: Program = .{};
var lamp_list: gl.Id = 0;
var lamp_data: gl.Id = 0;
var lamp_count: c_int = 0;
var lamp_power: f32 = 0;

const Shape = struct {
    gpa: std.mem.Allocator,
    list: std.ArrayList(Vertex) = .empty,
    air: *const Air,
    hub: [2]f32 = .{ 0, 0 },
    turn: [2]f32 = .{ 1, 0 },

    fn turned(s: *const Shape, p: Vec3) Vec3 {
        const dx = p.x - s.hub[0];
        const dz = p.z - s.hub[1];

        return .{ .x = s.hub[0] + dx * s.turn[0] - dz * s.turn[1], .y = p.y, .z = s.hub[1] + dx * s.turn[1] + dz * s.turn[0] };
    }

    fn face(s: *Shape, b: anytype) void {
        s.hub = .{ b.x, b.z };
        s.turn = b.turn;
    }

    fn lightOf(s: *const Shape, tint: [3]f32, n: Vec3, open: f32) [4]u8 {
        const sun = Vec3{ .x = s.air[0][0], .y = s.air[0][1], .z = s.air[0][2] };
        const ndl = @max(n.dot(sun), 0);
        const ambient = 0.62 * (0.78 + 0.22 * n.y) * open;
        const moon = 1 - 0.6 * glow * (1 - @abs(n.y));
        var out: [4]u8 = .{ 0, 0, 0, 255 };

        var c = tint;

        for (&c, 0..) |*v, i| v.* *= s.air[5][i] * ambient + s.air[4][i] / 0.62 * 1.02 * ndl * moon;

        for (out[0..3], land.held(c, 0.7, 1.15)) |*o, v| o.* = @intFromFloat(std.math.clamp(v / 1.6, 0, 1) * 255);

        return out;
    }

    fn quad(s: *Shape, flat_p: [4]Vec3, uv: [4][2]f32, layer: Layer, tint: [3]f32, decal: bool, grounded: bool) !void {
        var p = flat_p;

        for (&p) |*q| q.* = s.turned(q.*);

        const n = p[1].sub(p[0]).cross(p[3].sub(p[0])).normalize();
        const base = @min(@min(p[0].y, p[1].y), @min(p[2].y, p[3].y));
        const wall = @abs(n.y) < 0.3 and grounded;

        for ([_]usize{ 0, 1, 2, 0, 2, 3 }) |k| {
            var hue = s.lightOf(tint, n, if (wall and p[k].y < base + 0.5) 0.55 else 1);

            if (decal) hue[3] = 128;

            try s.list.append(s.gpa, .{ .x = p[k].x, .y = p[k].y, .z = p[k].z, .u = uv[k][0], .v = uv[k][1], .layer = @floatFromInt(@backingInt(layer)), .paint = hue });
        }
    }

    fn flat(s: *Shape, x: f32, z: f32, hx: f32, hz: f32, y: f32, layer: Layer, tint: [3]f32, scale: f32, decal: bool) !void {
        try s.quad(
            .{ .{ .x = x - hx, .y = y, .z = z - hz }, .{ .x = x - hx, .y = y, .z = z + hz }, .{ .x = x + hx, .y = y, .z = z + hz }, .{ .x = x + hx, .y = y, .z = z - hz } },
            .{ .{ 0, 0 }, .{ 0, 2 * hz / scale }, .{ 2 * hx / scale, 2 * hz / scale }, .{ 2 * hx / scale, 0 } },
            layer,
            tint,
            decal,
            false,
        );
    }

    fn wallsOf(s: *Shape, x: f32, z: f32, hx: f32, hz: f32, y: f32, tall: f32, layer: Layer, tint: [3]f32, scale: f32) !void {
        const c = [4][2]f32{ .{ x - hx, z - hz }, .{ x + hx, z - hz }, .{ x + hx, z + hz }, .{ x - hx, z + hz } };

        for (0..4) |i| {
            const a = c[i];
            const b = c[(i + 1) % 4];
            const long = @max(@round((if (i % 2 == 0) 2 * hx else 2 * hz) / scale), 1);
            const high = @max(@round(tall / scale), 1);

            try s.quad(
                .{ .{ .x = a[0], .y = y, .z = a[1] }, .{ .x = a[0], .y = y + tall, .z = a[1] }, .{ .x = b[0], .y = y + tall, .z = b[1] }, .{ .x = b[0], .y = y, .z = b[1] } },
                .{ .{ 0, high }, .{ 0, 0 }, .{ long, 0 }, .{ long, high } },
                layer,
                tint,
                false,
                true,
            );
        }
    }

    fn box(s: *Shape, x: f32, z: f32, hx: f32, hz: f32, y: f32, tall: f32, walls: Layer, roof: Layer, tint: [3]f32, scale: f32) !void {
        try s.wallsOf(x, z, hx, hz, y, tall, walls, tint, scale);
        try s.flat(x, z, hx, hz, y + tall, roof, tint, scale, false);
    }

    fn gable(s: *Shape, b: places.Block, eaves: f32, walls: Layer, roof: Layer, tint: [3]f32, cap: [3]f32, scale: f32) !void {
        const top = b.y + b.tall;
        const low = b.y + eaves;
        const o: f32 = 0.6;

        try s.wallsOf(b.x, b.z, b.hx, b.hz, b.y, eaves, walls, tint, scale);

        for ([_]f32{ -1, 1 }) |d| {
            const e = b.x + d * (b.hx + o);
            const z0 = b.z - d * (b.hz + o);
            const z1 = b.z + d * (b.hz + o);
            const run = 2 * b.hz / 6;
            const up = b.hx / 6;

            try s.quad(.{ .{ .x = e, .y = low - 0.3, .z = z0 }, .{ .x = b.x, .y = top, .z = z0 }, .{ .x = b.x, .y = top, .z = z1 }, .{ .x = e, .y = low - 0.3, .z = z1 } }, .{ .{ 0, up }, .{ 0, 0 }, .{ run, 0 }, .{ run, up } }, roof, cap, false, false);

            const z = b.z + d * b.hz;

            try s.quad(.{ .{ .x = b.x + d * b.hx, .y = low, .z = z }, .{ .x = b.x, .y = top, .z = z }, .{ .x = b.x, .y = top, .z = z }, .{ .x = b.x - d * b.hx, .y = low, .z = z } }, .{ .{ 0, 1 }, .{ 0.5, 0 }, .{ 0.5, 0 }, .{ 1, 1 } }, .plain, tint, false, false);
        }
    }

    fn hangar(s: *Shape, b: places.Block, tint: [3]f32) !void {
        const steps = 10;
        const foot = b.tall * 0.42;
        var last = [2]f32{ -b.hz, foot };

        for ([_]f32{ -1, 1 }) |d| {
            const z = b.z + d * b.hz;

            try s.quad(.{ .{ .x = b.x + d * b.hx, .y = b.y, .z = z }, .{ .x = b.x + d * b.hx, .y = b.y + foot, .z = z }, .{ .x = b.x - d * b.hx, .y = b.y + foot, .z = z }, .{ .x = b.x - d * b.hx, .y = b.y, .z = z } }, .{ .{ 0, 1 }, .{ 0, 0 }, .{ 8, 0 }, .{ 8, 1 } }, .metal, tint, false, true);
        }

        for (1..steps + 1) |i| {
            const a = std.math.pi * (1 - @as(f32, @floatFromInt(i)) / steps);
            const next = [2]f32{ @cos(a) * b.hz, foot + @sin(a) * (b.tall - foot) };

            try s.quad(.{ .{ .x = b.x + b.hx, .y = b.y + last[1], .z = b.z + last[0] }, .{ .x = b.x - b.hx, .y = b.y + last[1], .z = b.z + last[0] }, .{ .x = b.x - b.hx, .y = b.y + next[1], .z = b.z + next[0] }, .{ .x = b.x + b.hx, .y = b.y + next[1], .z = b.z + next[0] } }, .{ .{ 0, 0 }, .{ 8, 0 }, .{ 8, 1 }, .{ 0, 1 } }, .metal, tint, false, false);

            for ([_]f32{ -1, 1 }) |d| {
                const x = b.x + d * b.hx;
                const p = if (d > 0) last else next;
                const q = if (d > 0) next else last;

                try s.quad(.{ .{ .x = x, .y = b.y, .z = b.z + p[0] }, .{ .x = x, .y = b.y + p[1], .z = b.z + p[0] }, .{ .x = x, .y = b.y + q[1], .z = b.z + q[0] }, .{ .x = x, .y = b.y, .z = b.z + q[0] } }, .{ .{ p[0] / 8, 1 }, .{ p[0] / 8, 0 }, .{ q[0] / 8, 0 }, .{ q[0] / 8, 1 } }, .metal, tint, false, false);
            }

            last = next;
        }

        const x = b.x + b.hx + 0.3;
        const w = b.hz * 0.78;
        const h = b.tall * 0.66;

        try s.quad(.{ .{ .x = x, .y = b.y, .z = b.z - w }, .{ .x = x, .y = b.y + h, .z = b.z - w }, .{ .x = x, .y = b.y + h, .z = b.z + w }, .{ .x = x, .y = b.y, .z = b.z + w } }, .{ .{ 0, 1 }, .{ 0, 0 }, .{ 1, 0 }, .{ 1, 1 } }, .door, .{ 0.9, 0.9, 0.9 }, false, false);
    }

    fn round(s: *Shape, x: f32, z: f32, low_r: f32, high_r: f32, y: f32, tall: f32, layer: Layer, tint: [3]f32, cap: bool) !void {
        const n = 14;

        for (0..n) |i| {
            const a0 = std.math.tau * @as(f32, @floatFromInt(i)) / n;
            const a1 = std.math.tau * @as(f32, @floatFromInt(i + 1)) / n;
            const d0 = [2]f32{ @cos(a0), @sin(a0) };
            const d1 = [2]f32{ @cos(a1), @sin(a1) };
            const top0 = Vec3{ .x = x + d0[0] * high_r, .y = y + tall, .z = z + d0[1] * high_r };
            const top1 = Vec3{ .x = x + d1[0] * high_r, .y = y + tall, .z = z + d1[1] * high_r };
            const ua = @as(f32, @floatFromInt(i)) * 0.5;

            try s.quad(.{ .{ .x = x + d0[0] * low_r, .y = y, .z = z + d0[1] * low_r }, top0, top1, .{ .x = x + d1[0] * low_r, .y = y, .z = z + d1[1] * low_r } }, .{ .{ ua, 1 }, .{ ua, 0 }, .{ ua + 0.5, 0 }, .{ ua + 0.5, 1 } }, layer, tint, false, true);

            if (cap) try s.quad(.{ .{ .x = x, .y = y + tall + high_r * 0.12, .z = z }, top1, top0, top0 }, .{ .{ 0, 0 }, .{ 1, 0 }, .{ 1, 1 }, .{ 1, 1 } }, .plain, tint, false, false);
        }
    }

    fn block(s: *Shape, b: places.Block) !void {
        s.face(b);

        const plaster = [_][3]f32{ .{ 0.98, 0.94, 0.85 }, .{ 0.90, 0.88, 0.84 }, .{ 0.96, 0.84, 0.70 }, .{ 0.84, 0.86, 0.84 } };
        const tiles = [_][3]f32{ .{ 0.78, 0.42, 0.29 }, .{ 0.68, 0.45, 0.33 }, .{ 0.56, 0.54, 0.52 }, .{ 0.84, 0.50, 0.32 } };
        const sheets = [_][3]f32{ .{ 0.80, 0.83, 0.84 }, .{ 0.70, 0.73, 0.64 }, .{ 0.84, 0.78, 0.68 } };
        const boxes = [_][3]f32{ .{ 0.58, 0.20, 0.13 }, .{ 0.14, 0.29, 0.44 }, .{ 0.68, 0.66, 0.62 }, .{ 0.20, 0.38, 0.27 }, .{ 0.72, 0.42, 0.14 }, .{ 0.36, 0.37, 0.39 } };
        const steel = [3]f32{ 0.82, 0.46, 0.16 };
        const concrete = [3]f32{ 0.66, 0.64, 0.60 };

        switch (b.kind) {
            .hangar => try s.hangar(b, sheets[b.tint % sheets.len]),
            .hall => try s.gable(b, b.tall * 0.74, .metal, .metal, sheets[b.tint % sheets.len], sheets[(b.tint + 1) % sheets.len], 6),
            .house => try s.gable(b, b.tall * 0.62, .windows, .roof, plaster[b.tint % plaster.len], tiles[b.tint % tiles.len], 6),
            .office => {
                try s.box(b.x, b.z, b.hx, b.hz, b.y, b.tall, .windows, .slab, plaster[b.tint % plaster.len], 7);
                try s.box(b.x + b.hx * 0.3, b.z, b.hx * 0.3, b.hz * 0.25, b.y + b.tall, 3, .plain, .plain, concrete, 7);
            },
            .tower => {
                try s.round(b.x, b.z, 4.2, 3.6, b.y, b.tall * 0.78, .plain, concrete, false);
                try s.round(b.x, b.z, 3.8, 7.4, b.y + b.tall * 0.72, b.tall * 0.08, .plain, concrete, false);
                try s.round(b.x, b.z, 6.4, 7.6, b.y + b.tall * 0.80, b.tall * 0.12, .windows, .{ 0.5, 0.56, 0.6 }, false);
                try s.round(b.x, b.z, 8.2, 8.0, b.y + b.tall * 0.92, b.tall * 0.05, .plain, concrete, true);
            },
            .tank => try s.round(b.x, b.z, b.hx, b.hx, b.y, b.tall, .plain, .{ 0.78, 0.77, 0.73 }, true),
            .stack => try s.box(b.x, b.z, b.hx, b.hz, b.y, b.tall, .metal, .metal, boxes[b.tint % boxes.len], 2.6),
            .slab => try s.box(b.x, b.z, b.hx, b.hz, b.y, b.tall, .slab, .slab, concrete, 20),
            .crane => {
                for ([_]f32{ -1, 1 }) |i| {
                    for ([_]f32{ -1, 1 }) |k| try s.box(b.x + i * 8, b.z + k * 11, 0.9, 0.9, b.y, 30, .plain, .plain, steel, 6);

                    try s.box(b.x + i * 8, b.z, 0.8, 11, b.y + 12, 1.6, .plain, .plain, steel, 6);
                    try s.box(b.x + i * 2.2, b.z, 0.8, 42, b.y + 30, 2.2, .plain, .plain, steel, 6);
                }

                try s.box(b.x, b.z + 11, 9, 0.9, b.y + 28.5, 1.6, .plain, .plain, steel, 6);
                try s.box(b.x, b.z - 11, 9, 0.9, b.y + 28.5, 1.6, .plain, .plain, steel, 6);
                try s.box(b.x, b.z - 8, 4, 6, b.y + 32, 5, .metal, .plain, .{ 0.75, 0.74, 0.70 }, 3);
                try s.box(b.x, b.z + 4, 0.8, 0.8, b.y + 32, 14, .plain, .plain, steel, 6);
            },
        }
    }

    fn shadow(s: *Shape, b: places.Block) !void {
        if (b.kind == .slab or b.kind == .crane) return;

        const tall = switch (b.kind) {
            .hall, .house, .hangar => b.tall * 0.82,
            else => b.tall,
        };
        const run = tall / @max(s.air[0][1], 0.25);
        const dx = -(s.air[0][0] * b.turn[0] + s.air[0][2] * b.turn[1]) * run;
        const dz = -(s.air[0][2] * b.turn[0] - s.air[0][0] * b.turn[1]) * run;
        const sx: f32 = if (dx < 0) -1 else 1;
        const sz: f32 = if (dz < 0) -1 else 1;
        const y = b.y;
        var p = [6]Vec3{
            .{ .x = b.x - sx * b.hx, .y = y, .z = b.z - sz * b.hz },
            .{ .x = b.x + sx * b.hx, .y = y, .z = b.z - sz * b.hz },
            .{ .x = b.x + sx * b.hx + dx, .y = y, .z = b.z - sz * b.hz + dz },
            .{ .x = b.x + sx * b.hx + dx, .y = y, .z = b.z + sz * b.hz + dz },
            .{ .x = b.x - sx * b.hx + dx, .y = y, .z = b.z + sz * b.hz + dz },
            .{ .x = b.x - sx * b.hx, .y = y, .z = b.z + sz * b.hz },
        };

        s.face(b);

        for (&p) |*q| {
            q.* = s.turned(q.*);

            if (b.kind != .tower and b.turn[1] != 0) q.y = @max(q.y, groundAt(q.x, q.z, q.y));
        }

        for (1..5) |k| {
            for ([_]usize{ 0, k, k + 1 }) |i| try s.list.append(s.gpa, .{ .x = p[i].x, .y = p[i].y, .z = p[i].z, .u = 0, .v = 0, .layer = 0, .paint = .{ 0, 0, 0, 0 } });
        }
    }

    fn street(s: *Shape, r: places.Strip) !void {
        const n: usize = @intFromFloat(@ceil(2 * r.hz / 10));
        const step = 2 * r.hz / @as(f32, @floatFromInt(n));

        for (0..n) |i| {
            const z0 = r.z - r.hz + @as(f32, @floatFromInt(i)) * step;
            const v0 = @as(f32, @floatFromInt(i)) * step / 8;
            const v1 = v0 + step / 8;
            var p = [4]Vec3{ .{ .x = r.x - r.hx, .z = z0 }, .{ .x = r.x - r.hx, .z = z0 + step }, .{ .x = r.x + r.hx, .z = z0 + step }, .{ .x = r.x + r.hx, .z = z0 } };

            for (&p) |*q| {
                const spot = s.turned(q.*);

                q.y = groundAt(spot.x, spot.z, r.y) + 0.05;
            }

            try s.quad(p, .{ .{ 0, v0 }, .{ 0, v1 }, .{ 1, v1 }, .{ 1, v0 } }, .road, .{ 1, 1, 1 }, true, false);
        }
    }

    fn strip(s: *Shape, r: places.Strip) !void {
        const white = [3]f32{ 1, 1, 1 };

        s.face(r);

        if (r.turn[1] != 0) return s.street(r);

        switch (r.kind) {
            .runway => {
                const pieces: usize = @intFromFloat(@round(2 * r.hz / runway_piece));

                for (0..pieces) |i| {
                    const near = @min(i, pieces - 1 - i);
                    const layer: Layer = switch (near) {
                        0 => .threshold,
                        2, 7 => .touch,
                        4 => .aim,
                        else => .runway,
                    };
                    const z0 = r.z - r.hz + @as(f32, @floatFromInt(i)) * runway_piece;
                    const v0: f32 = if (i < pieces / 2) 0 else 1;

                    try s.quad(
                        .{ .{ .x = r.x - r.hx, .y = r.y, .z = z0 }, .{ .x = r.x - r.hx, .y = r.y, .z = z0 + runway_piece }, .{ .x = r.x + r.hx, .y = r.y, .z = z0 + runway_piece }, .{ .x = r.x + r.hx, .y = r.y, .z = z0 } },
                        .{ .{ 0, v0 }, .{ 0, 1 - v0 }, .{ 1, 1 - v0 }, .{ 1, v0 } },
                        layer,
                        white,
                        true,
                        false,
                    );
                }
            },
            .apron => try s.flat(r.x, r.z, r.hx, r.hz, r.y, .apron, white, 30, true),
            .taxi, .road => {
                const layer: Layer = if (r.kind == .taxi) .taxi else .road;
                const wide = 2 * @min(r.hx, r.hz);
                const n: usize = @intFromFloat(@ceil(2 * @max(r.hx, r.hz) / 80));
                const along_x = r.hx > r.hz;
                const len = 2 * @max(r.hx, r.hz) / @as(f32, @floatFromInt(n));
                const v = len / wide;

                for (0..n) |i| {
                    const at = (@as(f32, @floatFromInt(i)) + 0.5) * len - @max(r.hx, r.hz);
                    const x = if (along_x) r.x + at else r.x;
                    const z = if (along_x) r.z else r.z + at;
                    const hx = if (along_x) len / 2 else r.hx;
                    const hz = if (along_x) r.hz else len / 2;
                    const uv: [4][2]f32 = if (along_x) .{ .{ 0, 0 }, .{ 1, 0 }, .{ 1, v }, .{ 0, v } } else .{ .{ 0, 0 }, .{ 0, v }, .{ 1, v }, .{ 1, 0 } };

                    try s.quad(.{ .{ .x = x - hx, .y = r.y, .z = z - hz }, .{ .x = x - hx, .y = r.y, .z = z + hz }, .{ .x = x + hx, .y = r.y, .z = z + hz }, .{ .x = x + hx, .y = r.y, .z = z - hz } }, uv, layer, white, true, false);
                }
            },
        }
    }
};

fn groundAt(x: f32, z: f32, other: f32) f32 {
    const spot = land.standing(x, z) orelse return other;

    return spot.y;
}

const Look = struct { grain: f32, broad: f32, fine: f32 };

fn band(v: f32, from: f32, to: f32, soft: f32) f32 {
    return smooth(from - soft, from + soft, v) * (1 - smooth(to - soft, to + soft, v));
}

fn stripes(layer: Layer, x: f32, z: f32, s: f32) f32 {
    const line = band(x, 25.2, 26.2, s);

    return @max(line, switch (layer) {
        .threshold => @max(band(z, 6, 46, s) * band(@mod(x, 4), 1.0, 3.0, s) * smooth(1, 1.2, x) * (1 - smooth(24, 24.4, x)), band(z, 0.5, 2.5, s) * (1 - smooth(25, 25.4, x))),
        .aim => @max(band(x, 6, 13, s) * band(z, 8, 56, s), (1 - smooth(0.45 - s, 0.45 + s, x)) * band(z, 10, 48, s)),
        .touch => @max(band(z, 14, 37, s) * band(@mod(x - 6, 3.2), 0.5, 2.4, s) * band(x, 6, 15.4, s), (1 - smooth(0.45 - s, 0.45 + s, x)) * band(z, 10, 48, s)),
        else => (1 - smooth(0.45 - s, 0.45 + s, x)) * band(z, 10, 48, s),
    });
}

fn texel(layer: Layer, u: f32, v: f32, q: Look) [4]f32 {
    const grain = 0.86 + 0.28 * q.grain;
    const worn = 0.72 + 0.5 * q.broad;

    switch (layer) {
        .runway, .threshold, .aim, .touch => {
            const x = @abs(u - 0.5) * 56;
            const z = v * runway_piece;
            const landed: f32 = if (layer == .aim or layer == .touch) 0.24 * smooth(0, 26, z) * (1 - smooth(runway_piece - 26, runway_piece, z)) else 0;
            const rubber = band(x, 2.5, 9, 2.4) * (0.14 + landed);
            const off = [2]f32{ x - 27.2, @mod(z, 32.5) - 16.25 };
            const join = 1 - smooth(0.12, 0.67, @min(z, runway_piece - z));
            const shoulder = smooth(25.9, 27.3, x);
            const paving = 1 - 0.15 * join - 0.20 * shoulder;

            return .{ 0.40 * grain * worn * paving * (1 - rubber), stripes(layer, x, z, 0.16), @exp(-(off[0] * off[0] + off[1] * off[1]) / 34), stripes(layer, x, z, 0.44) };
        },
        .taxi => {
            const x = @abs(u - 0.5) * 24;

            return .{ 0.45 * grain * worn, @max(1 - smooth(0.2, 0.42, x), band(x, 10.6, 10.95, 0.1)), 0, @max(1 - smooth(0.03, 0.59, x), band(x, 10.6, 10.95, 0.17)) };
        },
        .road => {
            const x = @abs(u - 0.5) * 8;

            return .{ 0.44 * grain * worn, (1 - smooth(0.08, 0.16, x)) * band(v, 0.2, 0.7, 0.02), 0, (1 - smooth(0.04, 0.20, x)) * band(v, 0.2, 0.7, 0.02) };
        },
        .apron => {
            const e = @min(@min(@mod(u * 4, 1), 1 - @mod(u * 4, 1)), @min(@mod(v * 4, 1), 1 - @mod(v * 4, 1)));

            return .{ 0.76 * grain * worn * (0.66 + 0.34 * smooth(0.004, 0.022, e)), 0, 0, 0 };
        },
        .slab => {
            const e = @min(@min(@mod(u * 4, 1), 1 - @mod(u * 4, 1)), @min(@mod(v * 4, 1), 1 - @mod(v * 4, 1)));
            const c = 0.80 * grain * worn * (0.72 + 0.28 * smooth(0.005, 0.035, e));

            return .{ c, c * 0.985, c * 0.94, 1 };
        },
        .metal => {
            const wave = 0.5 + 0.5 * @sin(u * std.math.tau * 10);
            const seam = 1 - 0.3 * band(v, 0.485, 0.5, 0.004);
            const streak = 0.84 + 0.32 * q.broad;
            const c = (0.78 + 0.3 * wave) * seam * streak * (0.94 + 0.12 * q.grain);

            return .{ c, c, c, 1 };
        },
        .windows => {
            const x = @mod(u * 2, 1);
            const z = @mod(v * 2, 1);
            const frame = band(x, 0.24, 0.76, 0.02) * band(z, 0.22, 0.74, 0.02);
            const pane = band(x, 0.29, 0.71, 0.015) * band(z, 0.27, 0.69, 0.015) * (1 - band(x, 0.485, 0.515, 0.008));
            const sill = band(x, 0.20, 0.80, 0.02) * band(z, 0.745, 0.79, 0.01);
            const wall = lerp(0.96 * worn * grain, 1.15, @max(frame, sill) * 0.8);
            const sky = 0.16 + 0.26 * (1 - z);
            const cell = @floor(u * 2) + 2 * @floor(v * 2);
            const lamp: f32 = if (cell == 0 or cell == 3) 0.85 else 0.1;

            return .{ lerp(wall, sky * 0.8, pane), lerp(wall, sky, pane), lerp(wall, sky * 1.2, pane), 1 - pane * lamp };
        },
        .roof => {
            const row = v * 14;
            const shift = if (@mod(@floor(row), 2) == 0) @as(f32, 0) else 0.5;
            const lap = 0.66 + 0.4 * smooth(0, 0.7, @mod(row, 1));
            const tile = 0.86 + 0.2 * @abs(@sin((u * 14 + shift) * std.math.pi));
            const c = lap * tile * (0.8 + 0.4 * q.broad) * (0.9 + 0.2 * q.grain);

            return .{ c, c, c, 1 };
        },
        .plain => {
            const c = (0.8 + 0.4 * q.broad) * (0.92 + 0.16 * q.grain);

            return .{ c, c, c, 1 };
        },
        .door => {
            const leaf = @mod(u * 6, 1);
            const gap = 1 - 0.55 * (1 - smooth(0.01, 0.04, @min(leaf, 1 - leaf)));
            const glass = band(v, 0.12, 0.24, 0.01) * band(leaf, 0.1, 0.9, 0.02);
            const c = 0.34 * gap * (0.86 + 0.28 * q.broad);

            return .{ lerp(c, 0.2, glass), lerp(c * 1.04, 0.26, glass), lerp(c * 1.08, 0.32, glass), 1 - glass * 0.8 };
        },
    }
}

fn noise(u: f32, v: f32, first: usize) f32 {
    return land.loopNoise(u, v, first, 7);
}

const Skin = struct { pixels: []u8, look: []Look };

fn lookRow(k: *const Skin, j: usize) void {
    const v = (@as(f32, @floatFromInt(j)) + 0.5) / side;

    for (0..side) |i| {
        const u = (@as(f32, @floatFromInt(i)) + 0.5) / side;

        k.look[j * side + i] = .{ .grain = noise(u, v, 64), .broad = noise(u, v, 4), .fine = noise(u, v, 24) };
    }
}

fn skinRow(k: *const Skin, at: usize) void {
    const j = at % side;
    const v = (@as(f32, @floatFromInt(j)) + 0.5) / side;

    for (0..side) |i| {
        const u = (@as(f32, @floatFromInt(i)) + 0.5) / side;
        const out = k.pixels[(at * side + i) * 4 ..][0..4];

        for (out, texel(@fromBackingInt(@intCast(at / side)), u, v, k.look[j * side + i])) |*o, q| o.* = @intFromFloat(std.math.clamp(q, 0, 1) * 255);
    }
}

fn makeSkin(k: *const Skin) void {
    jobs.each(side, k, lookRow);
    jobs.each(side * layers, k, skinRow);
}

fn buildSkin(gpa: std.mem.Allocator) !void {
    const pixels = try gpa.alloc(u8, side * side * layers * 4);

    defer gpa.free(pixels);

    const look = try gpa.alloc(Look, side * side);

    defer gpa.free(look);

    const skin: *const Skin = &.{ .pixels = pixels, .look = look };

    gl.aside(skin, makeSkin);
    skin_tex = gl.genTexture();
    gl.bind(0, gl.stack, skin_tex);
    gl.imageStack(gl.rgba8, side, side, layers, gl.rgba, pixels.ptr);
    gl.filter(gl.stack, true, true);
    gl.mipmaps(gl.stack);
    if (gl.mobile) gl.param(gl.stack, 0x84fe, 2) else @import("glproc.zig").surfaceAnisotropy(gl.stack);
    gl.bind(0, gl.stack, 0);
}

fn build(gpa: std.mem.Allocator, air: *const Air) !void {
    for (places.all, &meshes) |p, *m| {
        gl.rest();

        var s = Shape{ .gpa = gpa, .air = air };

        defer s.list.deinit(gpa);

        for (p.blocks) |b| try s.block(b);
        for (p.strips) |r| try s.strip(r);

        const solid = s.list.items.len;

        for (p.blocks) |b| try s.shadow(b);
        for (s.list.items) |*v| {
            v.x -= p.x;
            v.z -= p.z;
        }

        m.list = gl.genArray();
        gl.array(m.list);
        m.data = gl.buffer(gl.vertices, std.mem.sliceAsBytes(s.list.items));
        gl.attribute(0, 3, 0x1406, false, @sizeOf(Vertex), 0);
        gl.attribute(1, 3, 0x1406, false, @sizeOf(Vertex), 12);
        gl.attribute(2, 4, gl.byte, true, @sizeOf(Vertex), 24);
        gl.array(0);
        gl.bindBuffer(gl.vertices, 0);
        m.count = @intCast(solid);
        m.dusk = @intCast(s.list.items.len - solid);
    }

    try buildSkin(gpa);
}

const Lamps = struct {
    gpa: std.mem.Allocator,
    list: std.ArrayList(Lamp) = .empty,

    fn put(s: *Lamps, x: f32, y: f32, z: f32, size: f32, paint_of: [4]u8) !void {
        for (0..6) |_| try s.list.append(s.gpa, .{ .x = x, .y = y, .z = z, .size = size, .paint = paint_of });
    }

    fn field(s: *Lamps) !void {
        const r = map.runway;
        const half = r.length / 2;
        const white = [4]u8{ 255, 232, 190, 255 };
        const blue = [4]u8{ 60, 110, 255, 255 };
        const red = [4]u8{ 255, 40, 24, 255 };
        const y = r.y + 0.5;
        const n: usize = @intFromFloat(r.length / 32.5);

        for (0..n) |i| {
            const z = r.z - half + (@as(f32, @floatFromInt(i)) + 0.5) * 32.5;

            for ([_]f32{ -27.2, 27.2 }) |x| try s.put(r.x + x, y, z, 0.5, white);

            try s.put(r.x, y - 0.4, z, 0.22, .{ 235, 240, 255, 255 });
        }

        for (0..14) |i| {
            const x = r.x - 26 + @as(f32, @floatFromInt(i)) * 4;

            for ([_]f32{ -1, 1 }) |end| {
                const z = r.z + end * (half + 1.5);

                try s.put(x, y, z, 0.5, .{ 40, 255, 110, if (end < 0) 0 else 128 });
                try s.put(x, y, z - end * 1.2, 0.42, .{ 255, 40, 24, if (end < 0) 128 else 0 });
            }
        }

        for ([_]f32{ -1, 1 }) |end| {
            for (1..9) |i| {
                const z = r.z + end * (half + @as(f32, @floatFromInt(i)) * 30);
                const spot = land.standing(r.x, z) orelse continue;
                const wide: i32 = if (i == 5) 6 else 1;
                var k: i32 = -wide;

                while (k <= wide) : (k += 1) try s.put(r.x + @as(f32, @floatFromInt(k)) * 2.4, @max(spot.y, 1) + 1.2, z, 0.5, white);
            }

            for (0..4) |i| try s.put(r.x - end * (42 + @as(f32, @floatFromInt(i)) * 8), y, r.z + end * (half - 300), 0.8, if (i < 2) red else white);
        }

        for (places.all[0].strips) |t| {
            if (t.kind != .taxi) continue;

            const along_x = t.hx > t.hz;
            const long = @max(t.hx, t.hz);
            const count: usize = @intFromFloat(@max(@floor(long / 20), 1));

            for (0..count) |i| {
                const v = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(count)) * 2 * long - long;

                for ([_]f32{ -12.4, 12.4 }) |e| try s.put(t.x + (if (along_x) v else e), t.y + 0.4, t.z + (if (along_x) e else v), 0.3, blue);
            }
        }
    }

    fn streets(s: *Lamps) !void {
        const warm = [4]u8{ 255, 176, 92, 255 };
        const red = [4]u8{ 255, 40, 24, 255 };

        for (places.all) |p| {
            for (p.strips) |r| {
                if (r.kind != .road) continue;

                const long = r.hz;
                const n: usize = @intFromFloat(@max(@floor(long / 22), 1));

                for (0..n) |i| {
                    const v = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n)) * 2 * long - long;
                    const e: f32 = if (i % 2 == 0) 4.6 else -4.6;

                    const x = r.x + e * r.turn[0] - v * r.turn[1];
                    const z = r.z + e * r.turn[1] + v * r.turn[0];

                    try s.put(x, groundAt(x, z, r.y) + 6.5, z, 0.55, warm);
                }
            }

            for (p.blocks) |b| switch (b.kind) {
                .tower => try s.put(b.x, b.y + b.tall + 2, b.z, 1.1, red),
                .crane => for ([_]f32{ -41, 41 }) |z| try s.put(b.x, b.y + 33, b.z + z, 0.9, red),
                .hangar => for ([_]f32{ -0.6, 0.6 }) |k| try s.put(b.x + b.hx + 2, b.y + b.tall * 0.78, b.z + b.hz * k, 1.0, warm),
                .hall => try s.put(b.x + b.hx + 1.5, b.y + b.tall * 0.6, b.z, 0.8, warm),
                else => {},
            };
        }
    }
};

fn buildLamps(gpa: std.mem.Allocator) !void {
    var s = Lamps{ .gpa = gpa };

    defer s.list.deinit(gpa);

    try s.field();
    try s.streets();
    lamp_list = gl.genArray();
    gl.array(lamp_list);
    lamp_data = gl.buffer(gl.vertices, std.mem.sliceAsBytes(s.list.items));
    gl.attribute(0, 4, 0x1406, false, @sizeOf(Lamp), 0);
    gl.attribute(1, 4, gl.byte, true, @sizeOf(Lamp), 16);
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    lamp_count = @intCast(s.list.items.len);
}

fn programOf(id: gl.Id) Program {
    if (id == 0) return .{};

    gl.use(id);
    gl.set1i(gl.locate(id, "cover"), clouds.Slot.cover);
    gl.set1i(gl.locate(id, "reach"), clouds.Slot.reach);
    gl.set1i(gl.locate(id, "shade"), Slot.shade);
    gl.set1i(gl.locate(id, "skin"), Slot.skin);
    gl.set1i(gl.locate(id, "grit"), Slot.grit);
    gl.use(0);

    return .{ .id = id, .air = gl.locate(id, "air"), .lens = gl.locate(id, "lens"), .screen = gl.locate(id, "screen"), .project = gl.locate(id, "project"), .land = gl.locate(id, "land") };
}

pub fn load(gpa: std.mem.Allocator, air: *const Air, cover_lib: []const u8, ratio: [3]f32, night: f32, power: f32) bool {
    drop();
    lamp_power = power;
    shade_ratio = ratio;
    glow = night;
    build(gpa, air) catch return false;
    grit_tex = land.scan(@embedFile("assets/textures/forest_asphalt.r8"));

    if (power > 0) buildLamps(gpa) catch return false;

    const id = gl.program(&.{ clouds.sky_lib, vs }, &.{ cover_lib, fs });

    gl.rest();

    const under = gl.program(&.{ clouds.sky_lib, vs }, &.{ cover_lib, dusk_fs });

    paints = programOf(id);
    dusk = programOf(under);

    if (power > 0) {
        gl.rest();
        lamps = programOf(gl.program(&.{ clouds.sky_lib, lamp_vs }, &.{ cover_lib, lamp_fs }));
    }

    if (id == 0 or under == 0) return false;

    return true;
}

pub fn drop() void {
    for (&meshes) |*m| {
        gl.dropArray(&m.list);
        gl.dropBuffer(&m.data);
        m.count = 0;
    }

    gl.dropTexture(&skin_tex);
    gl.dropTexture(&grit_tex);
    gl.dropArray(&lamp_list);
    gl.dropBuffer(&lamp_data);
    gl.dropProgram(&lamps.id);
    gl.dropProgram(&paints.id);
    gl.dropProgram(&dusk.id);
}

const seen_from: f32 = 26000;
const shadows_from: f32 = 9000;

pub const Pass = enum { solid, shadow };

pub fn paint(pass: Pass, view: View, project: *const [16]f32, air: *const Air, screen: [2]f32) usize {
    const with = if (pass == .solid) paints else dusk;
    const reach = if (pass == .solid) seen_from else shadows_from;

    if (with.id == 0) return 0;

    var drawn: usize = 0;

    for (places.all, meshes) |p, m| {
        const mid = Vec3{ .x = p.x - view.eye.x, .y = 15 - view.eye.y, .z = p.z - view.eye.z };
        const r = p.reach * 1.42;
        const ahead = mid.dot(view.forward);

        if (ahead < -r or ahead > reach) continue;

        if (@abs(mid.dot(view.right)) > ahead * view.wide + r * @sqrt(1 + view.wide * view.wide)) continue;

        if (@abs(mid.dot(view.up)) > ahead * view.tall + r * @sqrt(1 + view.tall * view.tall)) continue;

        if (drawn == 0) {
            if (pass == .shadow) {
                gl.enable(gl.blending, true);
                gl.darken();
                gl.depthWrites(false);
            }

            gl.use(with.id);
            gl.set4(with.air, air);
            gl.set4(with.lens, &.{ .{ view.eye.x, view.eye.y, view.eye.z, 0 }, @splat(0), @splat(0), @splat(0) });
            gl.set4(with.screen, &.{.{ 1 / screen[0], 1 / screen[1], 0, 0 }});
            gl.setMatrix(with.project, project);
            gl.bind(Slot.shade, gl.flat, clouds.shade_tex);
            gl.bind(Slot.skin, gl.stack, skin_tex);
            gl.bind(Slot.grit, gl.flat, grit_tex);
        }

        const lift = mass.floor_y / @max(air[0][1], 0.2);
        const k = 1 / mass.tile;
        const at = [2]f32{ (p.x + air[0][0] * lift) * k, (p.z + air[0][2] * lift) * k };

        gl.set4(with.land, &.{
            .{ mid.x, 0, mid.z, 0 },
            .{ at[0] - @floor(at[0]), at[1] - @floor(at[1]), k, 0 },
            .{ shade_ratio[0], shade_ratio[1], shade_ratio[2], glow },
        });
        gl.array(m.list);

        const n = if (pass == .solid) m.count else m.dusk;

        gl.drawFrom(if (pass == .solid) 0 else m.count, n);
        drawn += @intCast(@divTrunc(n, 3));
    }

    if (drawn > 0) {
        if (pass == .shadow) {
            gl.enable(gl.blending, false);
            gl.blendNormal();
            gl.depthWrites(true);
        }

        gl.array(0);
        gl.bind(Slot.skin, gl.stack, 0);
        gl.bind(Slot.grit, gl.flat, 0);
    }

    return drawn;
}

pub fn shine(view: View, project: *const [16]f32, air: *const Air, screen: [2]f32) void {
    if (lamps.id == 0 or lamp_count == 0) return;

    gl.enable(gl.blending, true);
    gl.blendAdd();
    gl.depthWrites(false);
    gl.use(lamps.id);
    gl.set4(lamps.air, air);
    gl.set4(lamps.lens, &.{ .{ view.eye.x, view.eye.y, view.eye.z, 0 }, .{ screen[1] * 0.5 / view.tall, lamp_power, 0, 0 }, @splat(0), @splat(0) });
    gl.set4(lamps.screen, &.{.{ 1 / screen[0], 1 / screen[1], 0, 0 }});
    gl.setMatrix(lamps.project, project);
    gl.array(lamp_list);
    gl.drawFrom(0, lamp_count);
    gl.array(0);
    gl.enable(gl.blending, false);
    gl.blendNormal();
    gl.depthWrites(true);
}
