const std = @import("std");
const shared = @import("shared");
const gl = @import("skygl.zig");
const jobs = @import("jobs.zig");
const clouds = @import("clouds.zig");
const files = @import("airfiles.zig");

const Vec3 = shared.math.Vec3;
const map = shared.maps.airspace;
const places = shared.maps.airspace_places;
const mass = shared.maps.airspace_clouds;
const View = clouds.View;
const Air = clouds.Air;
const smooth = shared.terrain.smooth;
const fbm = shared.terrain.fbm;
const lerp = std.math.lerp;

const cells = 32;
const chunk_size: f32 = map.cell * cells;
const strides = [_]usize{ 1, 2, 4, 8 };
const steps = [_]f32{ 3400, 7500, 15000 };
const height_scale: f32 = 32;
const height_floor: f32 = 100;
const depth_reach: f32 = 45;
const detail_from: f32 = if (@import("assets.zig").mobile) 420 else 1500;

const near_head = std.fmt.comptimePrint("#define NEAR\n#define FAR {d:.1}\n", .{detail_from});

pub const shore_side = 1024;

pub const Slot = struct {
    pub const shade: c_uint = 1;
    pub const base: c_uint = 4;
    pub const bits: c_uint = 5;
    pub const shore: c_uint = 6;
    pub const turf: c_uint = 7;
    pub const grit: c_uint = 8;
    pub const cliff: c_uint = 9;
};

const land_vs =
    \\layout(location = 0) in highp vec4 seat;
    \\layout(location = 1) in highp float tall;
    \\uniform highp mat4 project;
    \\uniform highp vec4 lens[4];
    \\uniform highp vec4 land[8];
    \\out highp vec2 base;
    \\out highp vec4 fine;
    \\#ifdef NEAR
    \\out highp vec4 close;
    \\out highp vec3 spot;
    \\#endif
    \\out highp vec2 dark;
    \\out highp float dist;
    \\out vec4 mist;
    \\void main() {
    \\    highp vec2 at = seat.xy * 40.0;
    \\    highp float h = tall / 32.0 - 100.0 - seat.z * 90.0;
    \\    highp vec3 away = vec3(at.x + land[0].x, h - lens[0].y, at.y + land[0].z);
    \\    dist = length(away);
    \\    base = (at + land[1].xy) * land[1].z;
    \\    highp vec2 turn = vec2(dot(at, vec2(0.8, 0.6)), dot(at, vec2(-0.6, 0.8)));
    \\    fine = vec4(at * land[2].z + land[2].xy, turn * land[3].z + land[3].xy);
    \\#ifdef NEAR
    \\    spot = vec3(at.x, h, at.y);
    \\    close = vec4(at * land[6].z + land[6].xy, turn * land[7].z + land[7].xy);
    \\#endif
    \\    dark = (at - air[0].xz / max(air[0].y, 0.2) * max(h, 0.0)) * land[4].z + land[4].xy;
    \\    vec3 d = away / dist;
    \\    mist = vec4(skyTone(normalize(vec3(d.x, max(d.y, 0.0), d.z))), hazeOver(lens[0].y, h, dist));
    \\    gl_Position = project * vec4(away, 1.0);
    \\}
    \\
;

const land_fs =
    \\in highp vec2 base;
    \\in highp vec4 fine;
    \\in highp vec2 dark;
    \\in highp float dist;
    \\in vec4 mist;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D ground;
    \\uniform sampler2D bits;
    \\uniform sampler2D shade;
    \\uniform highp vec4 land[8];
    \\#ifdef NEAR
    \\in highp vec4 close;
    \\in highp vec3 spot;
    \\uniform sampler2D turf;
    \\uniform sampler2D grit;
    \\uniform sampler2D cliff;
    \\#endif
    \\void main() {
    \\    vec4 g = texture(ground, base);
    \\    vec4 a = texture(bits, fine.xy);
    \\    vec4 b = texture(bits, fine.zw);
    \\    float lit = texture(shade, dark).r;
    \\    float crown = a.r * 2.0 * (0.72 + 0.56 * b.r);
    \\    float soil = 0.55 + 0.5 * a.g + 0.4 * b.g;
    \\    float w = clamp((g.a + a.a * 0.7 - 0.85) * 5.0 + 0.5, 0.0, 1.0);
    \\#ifdef NEAR
    \\    float under = clamp(1.5 - dist * 0.006, 0.0, 1.0);
    \\    crown = mix(crown, 0.62 + 0.16 * a.r, under);
    \\#endif
    \\    vec3 tone = g.rgb * mix(soil, crown, w) * (0.42 - 0.2 * w) / (0.42 - 0.2 * g.a);
    \\    tone *= mix(vec3(1.0), vec3(1.34, 1.08, 0.76), (a.b - 0.5) * w);
    \\#ifdef NEAR
    \\    vec3 blades = texture(turf, close.xy).rgb * vec3(2.65, 2.335, 5.28);
    \\    float clump = texture(turf, close.zw).g * 2.335;
    \\    float stone = texture(grit, close.zw).r * 2.04;
    \\    highp vec3 face = cross(dFdx(spot), dFdy(spot));
    \\    float steep = clamp((0.86 - abs(face.y) / max(length(face), 0.000001)) * 5.0, 0.0, 1.0);
    \\    highp vec2 wall = vec2(abs(face.x) > abs(face.z) ? spot.z : spot.x, spot.y);
    \\    float slabs = texture(cliff, wall * 0.0039).r * 2.04;
    \\    float rough = 1.0 - smoothstep(FAR * 0.5, FAR, dist);
    \\    float chips = texture(cliff, wall.yx * 0.017).r * 2.04;
    \\    float green = clamp((land[7].w - g.b / max(g.r, 0.02)) * 9.0, 0.0, 1.0) * (1.0 - steep) * (1.0 - 0.7 * w * under);
    \\    blades = mix(vec3(blades.g), blades, 0.45) * (0.3 + 0.7 * clump);
    \\    tone *= mix(vec3(mix(0.25 + 0.75 * stone * stone, mix(1.0, 0.3 + 0.7 * slabs * (0.45 + 0.55 * chips), rough), steep)), blades, green);
    \\#endif
    \\    tone *= mix(land[5].rgb, vec3(1.0), lit);
    \\    tone = mix(tone, mist.rgb, mist.w);
    \\    vec4 over = cloudAt(dist);
    \\    color = vec4(min(tone, vec3(1.0)) * (1.0 - over.a) + over.rgb, 1.0);
    \\}
    \\
;

pub const Vertex = extern struct { x: u8, z: u8, skirt: u8, spare: u8 = 0, tall: u16, more: u16 = 0 };

pub const Chunk = struct {
    x: f32,
    z: f32,
    cx: f32,
    cz: f32,
    low: f32,
    high: f32,
    island: u8,
    list: gl.Id,
    data: gl.Id,
};

const Ground = struct {
    x: f32,
    z: f32,
    size: f32,
    side: usize,
    tex: gl.Id = 0,
};

const Program = struct { id: gl.Id = 0, air: c_int = -1, lens: c_int = -1, screen: c_int = -1, project: c_int = -1, land: c_int = -1 };

var grounds: [map.islands.len]Ground = undefined;
pub var chunks: std.ArrayList(Chunk) = .empty;
var index: gl.Id = 0;
var ranges: [strides.len][2]usize = undefined;
var bits_tex: gl.Id = 0;
pub var shore_tex: gl.Id = 0;
var paints: Program = .{};
var details: Program = .{};
var turf_tex: gl.Id = 0;
var grit_tex: gl.Id = 0;
var cliff_tex: gl.Id = 0;
var green_from: f32 = 0.7;
var kept: [map.islands.len]Kept = @splat(.{});
pub var shade_ratio: [3]f32 = @splat(1);
var ready = false;

const Kept = struct {
    x: f32 = 0,
    z: f32 = 0,
    side: usize = 0,
    tall: []u16 = &.{},
    marks: [][2]u8 = &.{},
    mark_side: usize = 0,
    texel: f32 = 1,
};

const Field = struct {
    ground: Ground,
    which: usize,
    coarse: []f32,
    tall: []f32,
    cover: []f32,
    pixels: []u8,
    marks: [][2]u8,
    texel: f32,
    paint: usize,
    sun: Vec3,
    direct: [3]f32,
    sky: [3]f32,
};

fn coarseRow(f: *const Field, j: usize) void {
    const n = f.ground.side + 3;
    const z = f.ground.z + (@as(f32, @floatFromInt(j)) - 1) * map.cell;

    for (0..n) |i| f.coarse[j * n + i] = map.own(f.which, f.ground.x + (@as(f32, @floatFromInt(i)) - 1) * map.cell, z);
}

fn spline(t: f32) [3]f32 {
    return .{ 0.5 * (1 - t) * (1 - t), 0.5 + t * (1 - t), 0.5 * t * t };
}

fn softHeight(f: *const Field, x: f32, z: f32) f32 {
    const n = f.ground.side + 3;
    const gx = x / map.cell + 1.5;
    const gz = z / map.cell + 1.5;
    const xi: usize = @intFromFloat(std.math.clamp(gx, 1, @as(f32, @floatFromInt(n - 2))));
    const zi: usize = @intFromFloat(std.math.clamp(gz, 1, @as(f32, @floatFromInt(n - 2))));
    const wx = spline(gx - @floor(gx));
    const wz = spline(gz - @floor(gz));
    var sum: f32 = 0;

    for (0..3) |b| {
        const row = f.coarse[(zi + b - 1) * n + xi - 1 ..][0..3];

        sum += wz[b] * (wx[0] * row[0] + wx[1] * row[1] + wx[2] * row[2]);
    }

    return sum;
}

fn tallRow(f: *const Field, j: usize) void {
    const z = (@as(f32, @floatFromInt(j)) + 0.5) * f.texel;

    for (0..f.paint) |i| {
        const x = (@as(f32, @floatFromInt(i)) + 0.5) * f.texel;
        const h = softHeight(f, x, z);
        var extra: f32 = 0;

        if (h > 6) {
            const wx = f.ground.x + x;
            const wz = f.ground.z + z;
            const gully = 1 - @abs(fbm(wx * 0.0052, wz * 0.0052) * 2.13 - 1);

            extra = ((gully - 0.72) * 58 + (fbm(wx * 0.021 + 7, wz * 0.021) - 0.47) * 15) * smooth(20, 240, h);

            for (map.pads) |p| extra *= 1 - map.padMask(p, wx, wz);
        }

        f.tall[j * f.paint + i] = h + extra;
    }
}

fn sweepShadow(f: *const Field) void {
    const n = f.paint;
    const sx = f.sun.x;
    const sz = f.sun.z;
    const along_z = @abs(sz) >= @abs(sx);
    const lead = if (along_z) sz else sx;
    const side = (if (along_z) sx else sz) / @max(@abs(lead), 0.001);
    const drop_by = f.sun.y / @max(@abs(lead), 0.001) * f.texel;
    const last: f32 = @floatFromInt(n - 1);

    for (0..n) |step| {
        const row = if (lead > 0) n - 1 - step else step;

        for (0..n) |k| {
            const here = if (along_z) row * n + k else k * n + row;

            if (step == 0) {
                f.cover[here] = -1000;

                continue;
            }

            const before = if (lead > 0) row + 1 else row - 1;
            const at = std.math.clamp(@as(f32, @floatFromInt(k)) + side, 0, last);
            const a: usize = @intFromFloat(at);
            const b = @min(a + 1, n - 1);
            const pa = if (along_z) before * n + a else a * n + before;
            const pb = if (along_z) before * n + b else b * n + before;
            const top = lerp(@max(f.cover[pa], f.tall[pa]), @max(f.cover[pb], f.tall[pb]), at - @floor(at));

            f.cover[here] = top - drop_by;
        }
    }
}

fn mix3(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k) };
}

pub fn held(c: [3]f32, from: f32, most: f32) [3]f32 {
    const top = @max(c[0], @max(c[1], c[2]));

    if (top <= from) return c;

    const k = (from + (most - from) * (1 - @exp(-(top - from) / (most - from)))) / top;

    return .{ c[0] * k, c[1] * k, c[2] * k };
}

fn paintRow(f: *const Field, j: usize) void {
    const n = f.paint;
    const span: f32 = 2 * f.texel;
    const up = if (j + 1 < n) j + 1 else j;
    const down = if (j > 0) j - 1 else j;
    const wide = @max(1, @as(usize, @intFromFloat(70 / f.texel)));

    for (0..n) |i| {
        const h = f.tall[j * n + i];
        const out = f.pixels[(j * n + i) * 4 ..][0..4];
        const right = @min(i + 1, n - 1);
        const left = i -| 1;
        const dx = (f.tall[j * n + right] - f.tall[j * n + left]) / span;
        const dz = (f.tall[up * n + i] - f.tall[down * n + i]) / span;
        const slope = @sqrt(dx * dx + dz * dz);
        const len = @sqrt(1 + slope * slope);
        const ndl = @max((f.sun.y - dx * f.sun.x - dz * f.sun.z) / len, 0);
        const round = (f.tall[j * n + @min(i + wide, n - 1)] + f.tall[j * n + (i -| wide)] + f.tall[@min(j + wide, n - 1) * n + i] + f.tall[(j -| wide) * n + i]) * 0.25;
        const hollow = std.math.clamp((h - round) * 0.02, -0.34, 0.2);
        const open = 1 - smooth(-3, 12, f.cover[j * n + i] - h);
        const x = f.ground.x + (@as(f32, @floatFromInt(i)) + 0.5) * f.texel;
        const z = f.ground.z + (@as(f32, @floatFromInt(j)) + 0.5) * f.texel;
        const broad = if (h > -3) fbm(x * 0.0016 + 40, z * 0.0016 - 13) else 0.47;
        const patch = if (h > -3) fbm(x * 0.0088 - 5, z * 0.0088 + 21) else 0.47;
        const sand = [3]f32{ 0.86, 0.79, 0.62 };
        const wet = [3]f32{ 0.62, 0.57, 0.45 };
        const grass = mix3(.{ 0.36, 0.41, 0.20 }, .{ 0.52, 0.49, 0.29 }, smooth(0.40, 0.62, patch));
        const wood = mix3(.{ 0.185, 0.275, 0.105 }, .{ 0.30, 0.37, 0.15 }, smooth(0.32, 0.62, broad * 0.6 + patch * 0.4));
        const rock = mix3(.{ 0.47, 0.44, 0.40 }, .{ 0.62, 0.58, 0.52 }, smooth(0.3, 0.65, patch));
        const inland = smooth(3.0, 7.0, h + (patch - 0.47) * 6);
        const cliff = smooth(0.72, 1.12, slope + (patch - 0.47) * 0.5 + smooth(700, 1500, h) * 0.35);
        const cleared = smooth(0.50, 0.56, patch * 0.65 + broad * 0.35) * (1 - smooth(260, 520, h)) * (1 - smooth(0.25, 0.5, slope));
        const tree_line = 1 - smooth(1000, 1350, h + (patch - 0.47) * 700);
        var forest = smooth(7, 13, h + (patch - 0.47) * 10) * (1 - cliff) * (1 - cleared) * tree_line;

        for (map.pads, 0..) |p, k| {
            const bare = smooth(0.55, 0.92, map.padMask(p, x, z));

            if (bare <= 0) continue;

            forest *= if (k == map.town_pad) 1 - bare * (1 - smooth(9, 22, places.clearance(x, z))) else 1 - bare;
        }

        var c = mix3(wet, sand, smooth(0.2, 1.4, h));

        c = mix3(c, grass, inland);
        c = mix3(c, rock, cliff * smooth(1.5, 9, h));
        c = mix3(c, wood, forest);

        const ambient = 0.62 * (0.92 + hollow);
        const beam = 1.02 * ndl * open * (1 + hollow * 0.5);

        for (&c, f.sky, f.direct) |*a, s, d| a.* *= s * ambient + d * beam;

        c = held(c, 0.55, 0.92);

        for (out[0..3], c) |*o, a| o.* = @intFromFloat(std.math.clamp(a, 0, 1) * 255);

        out[3] = @intFromFloat(forest * 255);

        if (i % 2 == 0 and j % 2 == 0) f.marks[j / 2 * (n / 2) + i / 2] = .{ out[3], @intFromFloat(open * 255) };
    }
}

const bits_side = 512;
const Bits = struct { out: []u8, tall: []f32, hue: []f32, sun: Vec3 };

fn dice(x: usize, z: usize, period: usize, salt: u32) f32 {
    var h: u32 = @intCast((x % period) * 7919 + (z % period) * 104729);

    h = (h +% salt) *% 2654435761;
    h ^= h >> 15;
    h *%= 2246822519;
    h ^= h >> 13;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

pub fn loopNoise(u: f32, v: f32, first: usize, salt: u32) f32 {
    var sum: f32 = 0;
    var size: f32 = 0.5;
    var period = first;

    for (0..4) |o| {
        const x = u * @as(f32, @floatFromInt(period));
        const z = v * @as(f32, @floatFromInt(period));
        const xi: usize = @intFromFloat(x);
        const zi: usize = @intFromFloat(z);
        const fx = smooth(0, 1, x - @floor(x));
        const fz = smooth(0, 1, z - @floor(z));
        const s = salt + @as(u32, @intCast(o));
        const top = lerp(dice(xi, zi, period, s), dice(xi + 1, zi, period, s), fx);
        const low = lerp(dice(xi, zi + 1, period, s), dice(xi + 1, zi + 1, period, s), fx);

        sum += lerp(top, low, fz) * size;
        size *= 0.5;
        period *= 2;
    }

    return sum / 0.9375;
}

fn crownRow(b: *const Bits, j: usize) void {
    const grid = 26;
    const v = @as(f32, @floatFromInt(j)) / bits_side;

    for (0..bits_side) |i| {
        const u = @as(f32, @floatFromInt(i)) / bits_side;
        const gx = u * grid + (loopNoise(u, v, 48, 71) - 0.5) * 0.9;
        const gz = v * grid + (loopNoise(u, v, 48, 83) - 0.5) * 0.9;
        const fx: i32 = @intFromFloat(@floor(gx));
        const fz: i32 = @intFromFloat(@floor(gz));
        var best: f32 = 0;
        var hue: f32 = 0.5;

        for (0..5) |n| {
            for (0..5) |m| {
                const ix = fx + @as(i32, @intCast(m)) - 2;
                const iz = fz + @as(i32, @intCast(n)) - 2;
                const cx: usize = @intCast(@mod(ix, grid));
                const cz: usize = @intCast(@mod(iz, grid));
                const big = dice(cx, cz, grid, 37);
                const r = 0.42 + 0.85 * big * big;
                const dx = (gx - @as(f32, @floatFromInt(ix)) - dice(cx, cz, grid, 11)) / r;
                const dz = (gz - @as(f32, @floatFromInt(iz)) - dice(cx, cz, grid, 23)) / r;
                const d2 = dx * dx + dz * dz;

                if (d2 >= 1) continue;

                const top = @sqrt(1 - d2) * (0.35 + 0.65 * r) + dice(cx, cz, grid, 41) * 0.45;

                if (top > best) {
                    best = top;
                    hue = dice(cx, cz, grid, 59);
                }
            }
        }

        b.tall[j * bits_side + i] = best + (loopNoise(u, v, 80, 90) - 0.5) * 0.75 * smooth(0, 0.4, best);
        b.hue[j * bits_side + i] = hue;
    }
}

fn bitsRow(b: *const Bits, j: usize) void {
    const n = bits_side;
    const v = @as(f32, @floatFromInt(j)) / n;
    const up = (j + 1) % n;
    const down = (j + n - 1) % n;

    for (0..n) |i| {
        const u = @as(f32, @floatFromInt(i)) / n;
        const h = b.tall[j * n + i];
        const right = (i + 1) % n;
        const left = (i + n - 1) % n;
        const dx = (b.tall[j * n + right] - b.tall[j * n + left]) * 6;
        const dz = (b.tall[up * n + i] - b.tall[down * n + i]) * 6;
        const lit = @max((b.sun.y - dx * b.sun.x - dz * b.sun.z) / @sqrt(1 + dx * dx + dz * dz), 0);
        const deep = smooth(0.05, 1.15, h);
        const crown = 0.05 + (0.30 + 0.70 * lit) * (0.18 + 0.82 * deep);
        const crack = 1 - @abs(loopNoise(u, v, 10, 5) * 2 - 1);
        const soil = 0.5 + (loopNoise(u, v, 60, 15) - 0.5) * 2.1 + (loopNoise(u, v, 12, 27) - 0.5) * 0.6 - (crack * crack * crack - 0.35) * 0.35;
        const out = b.out[(j * n + i) * 4 ..][0..4];

        for (out, [4]f32{ crown * 0.7, soil, b.hue[j * n + i], h * 0.6 }) |*o, q| o.* = @intFromFloat(std.math.clamp(q, 0, 1) * 255);
    }
}

fn level(pixels: []u8, channel: usize, want: f32) void {
    var sum: f64 = 0;
    var at = channel;

    while (at < pixels.len) : (at += 4) sum += @floatFromInt(pixels[at]);

    const k: f32 = @floatCast(want * 255 / (sum / @as(f64, @floatFromInt(pixels.len / 4))));

    at = channel;

    while (at < pixels.len) : (at += 4) pixels[at] = @intFromFloat(@min(@as(f32, @floatFromInt(pixels[at])) * k, 255));
}

fn picture(wrap: bool, internal: c_int, w: usize, format: c_uint, data: []const u8) gl.Id {
    const id = gl.genTexture();

    gl.bind(0, gl.flat, id);
    gl.image2(gl.flat, internal, @intCast(w), @intCast(w), format, gl.byte, data.ptr);
    gl.filter(gl.flat, true, wrap);
    gl.mipmaps(gl.flat);

    @import("glproc.zig").surfaceAnisotropy(gl.flat);

    gl.bind(0, gl.flat, 0);

    return id;
}

const row_count = cells + 1;
pub const vertex_count = row_count * row_count + 4 * row_count;

fn edgeCell(e: usize, k: usize) [2]usize {
    return switch (e) {
        0 => .{ k, 0 },
        1 => .{ cells, k },
        2 => .{ cells - k, cells },
        else => .{ 0, cells - k },
    };
}

fn buildIndex(gpa: std.mem.Allocator) !void {
    var list: std.ArrayList(u16) = .empty;

    defer list.deinit(gpa);

    for (strides, &ranges) |s, *range| {
        range[0] = list.items.len;

        var z: usize = 0;

        while (z < cells) : (z += s) {
            var x: usize = 0;

            while (x < cells) : (x += s) {
                const a = z * row_count + x;
                const c = a + s * row_count;

                for ([_]usize{ a, c, c + s, a, c + s, a + s }) |v| try list.append(gpa, @intCast(v));
            }
        }

        for (0..4) |e| {
            var k: usize = 0;

            while (k < cells) : (k += s) {
                const p = edgeCell(e, k);
                const q = edgeCell(e, k + s);
                const a = p[1] * row_count + p[0];
                const b = q[1] * row_count + q[0];
                const c = row_count * row_count + e * row_count + k;

                for ([_]usize{ a, b, c + s, a, c + s, c }) |v| try list.append(gpa, @intCast(v));
            }
        }

        range[1] = list.items.len - range[0];
    }

    index = gl.buffer(gl.indices, std.mem.sliceAsBytes(list.items));
    gl.bindBuffer(gl.indices, 0);
}

fn packTall(h: f32) u16 {
    return @intFromFloat(@round(std.math.clamp((h + height_floor) * height_scale, 0, 65535)));
}

pub const Spot = struct { y: f32, slope: f32, wood: f32, sun: f32 };

pub fn standing(x: f32, z: f32) ?Spot {
    var best: ?Spot = null;

    for (&kept) |*k| {
        const last: f32 = @floatFromInt(k.side);
        const gx = (x - k.x) / map.cell;
        const gz = (z - k.z) / map.cell;

        if (gx < 0 or gz < 0 or gx >= last or gz >= last) continue;

        const i: usize = @intFromFloat(gx);
        const j: usize = @intFromFloat(gz);
        const fx = gx - @floor(gx);
        const fz = gz - @floor(gz);
        const row = k.side + 1;
        var c: [4]f32 = undefined;

        for (&c, [_]usize{ j * row + i, j * row + i + 1, (j + 1) * row + i, (j + 1) * row + i + 1 }) |*o, q| o.* = @as(f32, @floatFromInt(k.tall[q])) / height_scale - height_floor;

        const dx = if (fz >= fx) c[3] - c[2] else c[1] - c[0];
        const dz = if (fz >= fx) c[2] - c[0] else c[3] - c[1];
        const y = c[0] + dx * fx + dz * fz;

        if (y <= 0 or (best != null and best.?.y >= y)) continue;

        const m = k.marks[@min(@as(usize, @intFromFloat((z - k.z) / k.texel)), k.mark_side - 1) * k.mark_side + @min(@as(usize, @intFromFloat((x - k.x) / k.texel)), k.mark_side - 1)];

        best = .{ .y = y, .slope = @sqrt(dx * dx + dz * dz) / map.cell, .wood = @as(f32, @floatFromInt(m[0])) / 255, .sun = @as(f32, @floatFromInt(m[1])) / 255 };
    }

    return best;
}

pub fn shadeOver(air: *const Air, x: f32, y: f32, z: f32) f32 {
    const lift = (mass.floor_y - y) / @max(air[0][1], 0.2);
    const n: usize = mass.side;
    const u = (x + air[0][0] * lift) / mass.tile;
    const v = (z + air[0][2] * lift) / mass.tile;
    const i: usize = @intFromFloat((u - @floor(u)) * @as(f32, @floatFromInt(n)));
    const j: usize = @intFromFloat((v - @floor(v)) * @as(f32, @floatFromInt(n)));

    return @as(f32, @floatFromInt(mass.shade[@min(j, n - 1) * n + @min(i, n - 1)])) / 255;
}

fn buildChunks(gpa: std.mem.Allocator, f: *const Field) !void {
    const n = f.ground.side + 3;
    const across = f.ground.side / cells;

    for (0..across) |cz| {
        gl.rest();

        for (0..across) |cx| {
            var list: [vertex_count]Vertex = undefined;
            var low: f32 = 1e9;
            var high: f32 = -1e9;

            for (0..row_count) |z| {
                for (0..row_count) |x| {
                    const h = f.coarse[(cz * cells + z + 1) * n + cx * cells + x + 1];

                    low = @min(low, h);
                    high = @max(high, h);
                    list[z * row_count + x] = .{ .x = @intCast(x), .z = @intCast(z), .skirt = 0, .tall = packTall(h) };
                }
            }

            if (high < 0) continue;

            for (0..4) |e| {
                for (0..row_count) |k| {
                    const at = edgeCell(e, k);
                    var v = list[at[1] * row_count + at[0]];

                    v.skirt = 1;
                    list[row_count * row_count + e * row_count + k] = v;
                }
            }

            const vao = gl.genArray();

            gl.array(vao);

            const data = gl.buffer(gl.vertices, std.mem.sliceAsBytes(&list));

            gl.attribute(0, 4, 0x1401, false, @sizeOf(Vertex), 0);
            gl.attribute(1, 1, 0x1403, false, @sizeOf(Vertex), 4);
            gl.bindBuffer(gl.indices, index);
            gl.array(0);

            const ox = @as(f32, @floatFromInt(cx)) * chunk_size;
            const oz = @as(f32, @floatFromInt(cz)) * chunk_size;

            try chunks.append(gpa, .{ .x = f.ground.x + ox, .z = f.ground.z + oz, .cx = ox, .cz = oz, .low = @max(low, -10), .high = high, .island = @intCast(f.which), .list = vao, .data = data });
        }
    }

    gl.bindBuffer(gl.vertices, 0);
}

fn markShore(f: *const Field, shore: []u8) void {
    const n = f.ground.side + 3;
    const from_x: i32 = @intFromFloat((f.ground.x + map.reach) / map.cell);
    const from_z: i32 = @intFromFloat((f.ground.z + map.reach) / map.cell);

    for (0..f.ground.side + 1) |j| {
        const z = from_z + @as(i32, @intCast(j));

        if (z < 0 or z >= shore_side) continue;

        for (0..f.ground.side + 1) |i| {
            const x = from_x + @as(i32, @intCast(i));

            if (x < 0 or x >= shore_side) continue;

            const h = f.coarse[(j + 1) * n + i + 1];
            const at = &shore[@as(usize, @intCast(z)) * shore_side + @as(usize, @intCast(x))];

            at.* = @max(at.*, @as(u8, @intFromFloat(std.math.clamp(1 + h / depth_reach, 0, 1) * 255)));
        }
    }
}

fn make(f: *const Field) void {
    jobs.each(f.ground.side + 3, f, coarseRow);
    jobs.each(f.paint, f, tallRow);
    sweepShadow(f);
    jobs.each(f.paint, f, paintRow);
}

fn island(gpa: std.mem.Allocator, which: usize, air: *const Air, shore: []u8) !void {
    const o = map.islands[which];
    const half = map.span(o);
    const side: usize = @intFromFloat(2 * half / map.cell);
    const paint_side: usize = if (which <= map.harbour) 1024 else 512;
    const n = side + 3;
    const coarse = try gpa.alloc(f32, n * n);

    defer gpa.free(coarse);

    const tall = try gpa.alloc(f32, paint_side * paint_side);

    defer gpa.free(tall);

    const cover = try gpa.alloc(f32, paint_side * paint_side);

    defer gpa.free(cover);

    const pixels = try gpa.alloc(u8, paint_side * paint_side * 4);

    defer gpa.free(pixels);

    const keep = &kept[which];

    keep.tall = try gpa.alloc(u16, (side + 1) * (side + 1));
    keep.marks = try gpa.alloc([2]u8, paint_side * paint_side / 4);

    const f: *const Field = &.{
        .ground = .{ .x = @floor((o.x - half) / map.cell) * map.cell, .z = @floor((o.z - half) / map.cell) * map.cell, .size = 2 * half, .side = side },
        .which = which,
        .coarse = coarse,
        .tall = tall,
        .cover = cover,
        .pixels = pixels,
        .marks = keep.marks,
        .texel = 2 * half / @as(f32, @floatFromInt(paint_side)),
        .paint = paint_side,
        .sun = .{ .x = air[0][0], .y = air[0][1], .z = air[0][2] },
        .direct = .{ air[4][0] / 0.62, air[4][1] / 0.62, air[4][2] / 0.62 },
        .sky = .{ air[5][0], air[5][1], air[5][2] },
    };

    gl.aside(f, make);

    for (0..side + 1) |j| {
        for (0..side + 1) |i| keep.tall[j * (side + 1) + i] = packTall(coarse[(j + 1) * n + i + 1]);
    }

    keep.x = f.ground.x;
    keep.z = f.ground.z;
    keep.side = side;
    keep.mark_side = paint_side / 2;
    keep.texel = f.texel * 2;
    markShore(f, shore);
    try buildChunks(gpa, f);
    gl.rest();
    grounds[which] = f.ground;
    grounds[which].tex = picture(false, gl.rgba8, paint_side, gl.rgba, pixels);
}

fn makeBits(b: *const Bits) void {
    jobs.each(bits_side, b, crownRow);
    jobs.each(bits_side, b, bitsRow);

    for (0..4) |k| level(b.out, k, 0.5);
}

fn build(gpa: std.mem.Allocator, air: *const Air) !void {
    const shore = try gpa.alloc(u8, shore_side * shore_side);

    defer gpa.free(shore);

    @memset(shore, 0);
    try buildIndex(gpa);

    for (0..map.islands.len) |k| try island(gpa, k, air, shore);

    shore_tex = picture(false, gl.r8, shore_side, gl.red, shore);

    const bits = try gpa.alloc(u8, bits_side * bits_side * 4);

    defer gpa.free(bits);

    const tall = try gpa.alloc(f32, bits_side * bits_side);

    defer gpa.free(tall);

    const hue = try gpa.alloc(f32, bits_side * bits_side);

    defer gpa.free(hue);

    const b: *const Bits = &.{ .out = bits, .tall = tall, .hue = hue, .sun = .{ .x = air[0][0], .y = air[0][1], .z = air[0][2] } };

    gl.aside(b, makeBits);

    bits_tex = picture(true, gl.rgba8, bits_side, gl.rgba, bits);
}

fn programOf(id: gl.Id) Program {
    if (id == 0) return .{};

    gl.use(id);
    gl.set1i(gl.locate(id, "cover"), clouds.Slot.cover);
    gl.set1i(gl.locate(id, "reach"), clouds.Slot.reach);
    gl.set1i(gl.locate(id, "shade"), Slot.shade);
    gl.set1i(gl.locate(id, "ground"), Slot.base);
    gl.set1i(gl.locate(id, "bits"), Slot.bits);
    gl.set1i(gl.locate(id, "turf"), Slot.turf);
    gl.set1i(gl.locate(id, "grit"), Slot.grit);
    gl.set1i(gl.locate(id, "cliff"), Slot.cliff);
    gl.use(0);

    return .{ .id = id, .air = gl.locate(id, "air"), .lens = gl.locate(id, "lens"), .screen = gl.locate(id, "screen"), .project = gl.locate(id, "project"), .land = gl.locate(id, "land") };
}

pub fn scan(data: []const u8) gl.Id {
    return picture(true, gl.r8, std.math.sqrt(data.len), gl.red, data);
}

pub fn load(gpa: std.mem.Allocator, air: *const Air, cover_lib: []const u8) bool {
    drop(gpa);

    for (&grounds) |*g| g.* = .{ .x = 0, .z = 0, .size = 1, .side = 0 };

    ready = true;

    build(gpa, air) catch {
        drop(gpa);

        return false;
    };

    gl.rest();

    const id = gl.program(&.{ clouds.sky_lib, land_vs }, &.{ cover_lib, land_fs });

    if (id == 0) {
        drop(gpa);

        return false;
    }

    paints = programOf(id);
    gl.rest();
    turf_tex = files.ground("grass_a");
    gl.rest();
    grit_tex = scan(@embedFile("assets/textures/forest_floor.r8"));
    cliff_tex = scan(@embedFile("assets/textures/cliff.r8"));

    if (turf_tex != 0) details = programOf(gl.program(&.{ "#define NEAR\n", clouds.sky_lib, land_vs }, &.{ near_head, cover_lib, land_fs }));

    green_from = 0.7 * (air[5][2] * 0.57 + air[4][2] * 0.9) / @max(air[5][0] * 0.57 + air[4][0] * 0.9, 0.01);

    for (&shade_ratio, air[4][0..3], air[5][0..3]) |*r, d, s| r.* = lerp(s * 0.57 / (s * 0.57 + d / 0.62 * 1.02 * @max(air[0][1], 0.15)), 1, 0.34);

    return true;
}

pub fn drop(gpa: std.mem.Allocator) void {
    if (ready) {
        for (&grounds) |*g| gl.dropTexture(&g.tex);
    }

    ready = false;

    for (chunks.items) |*c| {
        gl.dropArray(&c.list);
        gl.dropBuffer(&c.data);
    }

    chunks.clearAndFree(gpa);
    gl.dropBuffer(&index);
    gl.dropTexture(&bits_tex);
    gl.dropTexture(&shore_tex);
    gl.dropTexture(&turf_tex);
    gl.dropTexture(&grit_tex);
    gl.dropTexture(&cliff_tex);
    gl.dropProgram(&paints.id);
    gl.dropProgram(&details.id);

    for (&kept) |*k| {
        gpa.free(k.tall);
        gpa.free(k.marks);
        k.* = .{};
    }
}

fn shift(at: f64, k: f64) f32 {
    const v = at * k;

    return @floatCast(v - @floor(v));
}

const Seen = struct {
    at: u16,
    far: f32,

    fn less(_: void, a: Seen, b: Seen) bool {
        return a.far < b.far;
    }
};

fn visible(view: View, c: Chunk) ?f32 {
    const mid = Vec3{ .x = c.x + chunk_size / 2 - view.eye.x, .y = (c.low + c.high) / 2 - view.eye.y, .z = c.z + chunk_size / 2 - view.eye.z };
    const tall = (c.high - c.low) / 2;
    const r = @sqrt(chunk_size * chunk_size / 2 + tall * tall);
    const ahead = mid.dot(view.forward);

    if (ahead < -r) return null;

    if (@abs(mid.dot(view.right)) > ahead * view.wide + r * @sqrt(1 + view.wide * view.wide)) return null;

    if (@abs(mid.dot(view.up)) > ahead * view.tall + r * @sqrt(1 + view.tall * view.tall)) return null;

    return @max(mid.length() - r, 0);
}

pub var drawn: struct { chunks: usize = 0, triangles: usize = 0 } = .{};

pub fn paint(view: View, project: *const [16]f32, air: *const Air, screen: [2]f32) void {
    if (!ready) return;

    var seen: [512]Seen = undefined;
    var n: usize = 0;

    for (chunks.items, 0..) |c, i| {
        const far = visible(view, c) orelse continue;

        if (n == seen.len) break;

        seen[n] = .{ .at = @intCast(i), .far = far };
        n += 1;
    }

    drawn = .{ .chunks = n };

    if (n == 0) return;

    std.mem.sort(Seen, seen[0..n], {}, Seen.less);
    gl.bind(Slot.shade, gl.flat, clouds.shade_tex);
    gl.bind(Slot.bits, gl.flat, bits_tex);

    const lift = mass.floor_y / @max(air[0][1], 0.2);
    const near_k: f32 = 1.0 / 170.0;
    const wide_k: f32 = 1.0 / 1370.0;
    const turf_k: f32 = 1.0 / 4.1;
    const clump_k: f32 = 1.0 / 23.0;
    const cloud_k: f32 = 1 / mass.tile;
    var bound: usize = grounds.len;
    var with: Program = .{};

    for (seen[0..n]) |s| {
        const c = chunks.items[s.at];
        const wanted = if (s.far < detail_from and details.id != 0) details else paints;

        if (wanted.id != with.id) {
            with = wanted;
            gl.use(with.id);
            gl.set4(with.air, air);
            gl.set4(with.lens, &.{ .{ view.eye.x, view.eye.y, view.eye.z, 0 }, @splat(0), @splat(0), @splat(0) });
            gl.set4(with.screen, &.{.{ 1 / screen[0], 1 / screen[1], 0, 0 }});
            gl.setMatrix(with.project, project);

            if (with.id == details.id) {
                gl.bind(Slot.turf, gl.flat, turf_tex);
                gl.bind(Slot.grit, gl.flat, grit_tex);
                gl.bind(Slot.cliff, gl.flat, cliff_tex);
            }
        }

        const g = grounds[c.island];

        if (bound != c.island) {
            gl.bind(Slot.base, gl.flat, g.tex);
            bound = c.island;
        }

        const x: f64 = c.x;
        const z: f64 = c.z;

        const parts = [_][4]f32{
            .{ @floatCast(x - view.eye.x), 0, @floatCast(z - view.eye.z), 0 },
            .{ c.cx, c.cz, 1 / g.size, 0 },
            .{ shift(x, near_k), shift(z, near_k), near_k, 0 },
            .{ shift(x * 0.8 + z * 0.6, wide_k), shift(z * 0.8 - x * 0.6, wide_k), wide_k, 0 },
            .{ shift(x + air[0][0] * lift, cloud_k), shift(z + air[0][2] * lift, cloud_k), cloud_k, 0 },
            .{ shade_ratio[0], shade_ratio[1], shade_ratio[2], 0 },
            .{ shift(x, turf_k), shift(z, turf_k), turf_k, 0 },
            .{ shift(x * 0.8 + z * 0.6, clump_k), shift(z * 0.8 - x * 0.6, clump_k), clump_k, green_from },
        };

        gl.set4(with.land, parts[0..if (with.id == details.id) 8 else 6]);

        var k: usize = 0;

        while (k < steps.len and s.far > steps[k]) k += 1;

        gl.array(c.list);
        gl.drawElements(ranges[k][0], @intCast(ranges[k][1]), false);
        drawn.triangles += ranges[k][1] / 3;
    }

    gl.array(0);
    gl.bind(Slot.turf, gl.flat, 0);
    gl.bind(Slot.grit, gl.flat, 0);
    gl.bind(Slot.base, gl.flat, 0);
    gl.bind(Slot.bits, gl.flat, 0);
}
