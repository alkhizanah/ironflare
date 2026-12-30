const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");

const Vec3 = shared.math.Vec3;
const flow = shared.maps.battle_volcano.lava;
const smooth = shared.terrain.smooth;

const gpa = std.heap.c_allocator;
const levels = 5;
const span: f32 = 32;
const fine: f32 = 0.25;
const reach = [levels]f32{ 62, 125, 250, 560, 1e9 };
const identity: rl.Matrix = .{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1 };
const texels = 1024;

const Place = union(enum) { river: struct { arm: u8, from: f32 }, lake: [2]f32 };

const Chunk = struct {
    place: Place,
    low: Vec3,
    high: Vec3,
    wide: f32,
    mesh: [levels]?rl.Mesh = @splat(null),
};

const Point = struct { at: Vec3, uv: [2]f32, edge: f32, steep: f32, warm: f32 };

var chunks: std.ArrayList(Chunk) = .empty;
var skin: c_uint = 0;
var empty: [1]u16 = .{0};

pub const vs_head =
    \\in vec2 vertexTexCoord2;
    \\uniform sampler2D texture0;
    \\uniform highp vec3 viewPos;
    \\uniform highp vec4 sea;
    \\
++ shape;

pub const vs_move =
    \\    highp vec4 p = vec4(vertexPosition, 1.0);
    \\    vec3 n = vec3(0.0, 1.0, 0.0);
    \\    int step = int(vertexColor.a * 255.0 + 0.5);
    \\    float limit = step == 0 ? 62.0 : step == 1 ? 125.0 : step == 2 ? 250.0 : 560.0;
    \\    float turn = step > 3 ? 0.0 : clamp((length(p.xyz - viewPos) / limit - 0.68) / 0.27, 0.0, 1.0);
    \\    highp vec2 spot = mix(vertexTexCoord, vertexTexCoord2, turn);
    \\    p.xyz += vertexNormal * turn;
    \\    p.y += crustLift(crust(spot, vertexColor.rgb, 2.4 + float(step) + turn), vertexColor.rgb);
    \\
;

const shape =
    \\const float crustTile = 1.0 / 22.0;
    \\vec4 crustTap(highp vec2 q, float lod) {
    \\#ifdef CRUST_PIXEL
    \\    return texture(texture0, q * crustTile);
    \\#else
    \\    return textureLod(texture0, q * crustTile, lod);
    \\#endif
    \\}
    \\highp vec2 crustRun(highp vec2 q) {
    \\    return q - vec2(0.0, fract(sea.y * 0.5 * crustTile) / crustTile);
    \\}
    \\float crustMid(highp vec2 q, float edge) {
    \\    float wander = textureLod(texture0, q * 0.0137, 4.0).b + 0.5 * textureLod(texture0, q.yx * 0.041, 4.0).b - 0.75;
    \\    return smoothstep(0.15, 0.24, edge + wander * 0.30);
    \\}
    \\// height, gap to the nearest crack, grain, how open the crust is
    \\vec4 crust(highp vec2 q, vec3 kind, float lod) {
    \\    float mid = crustMid(q, kind.r);
    \\    highp vec2 run = crustRun(q);
    \\    vec4 still = crustTap(q.yx + vec2(3.7, 9.1), lod);
    \\    vec4 moving = crustTap(run * vec2(1.15, 0.42), lod);
    \\    float broad = textureLod(texture0, run * vec2(0.0171, 0.0113), 3.0).b + 0.6 * textureLod(texture0, run.yx * 0.0331 + 0.31, 3.0).b - 0.8;
    \\    vec4 s = mix(still, moving, mid);
    \\    float bank = smoothstep(0.0, 0.06, kind.r) * (1.0 - smoothstep(0.13, 0.27, kind.r));
    \\    float heap = crustTap(q.yx * 2.3 + 0.37, max(lod + 1.2, 0.0)).r;
    \\    s.r += bank * (heap * 1.14 - 0.46);
    \\    float shear = 1.0 - abs(mid * 2.0 - 1.0);
    \\    float open = mid * (0.27 + 0.20 * kind.b + 0.20 * kind.g + 0.46 * kind.r * kind.r + broad * (0.36 + 0.20 * kind.b)) + shear * 0.077 + 0.004;
    \\    return vec4(s.r, s.g, s.b, max(open, 0.002 + 0.012 * mid));
    \\}
    \\float crustLift(vec4 s, vec3 kind) {
    \\    float solid = smoothstep(s.a * 0.55, s.a * 1.15 + 0.05, s.g);
    \\    return (s.r * 0.86 * solid - 0.10) * smoothstep(0.0, 0.05, kind.r);
    \\}
    \\
;

pub const fs = "#define CRUST_PIXEL\n" ++ shape ++
    \\void main() {
    \\    highp float dist = length(viewPos - worldPos);
    \\    vec3 kind = tint.rgb;
    \\    vec4 s = crust(uv, kind, 0.0);
    \\    float lift = crustLift(s, kind);
    \\    highp vec3 px = dFdx(worldPos);
    \\    highp vec3 py = dFdy(worldPos);
    \\    highp vec2 ux = dFdx(uv);
    \\    highp vec2 uy = dFdy(uv);
    \\    highp float turn = ux.x * uy.y - ux.y * uy.x;
    \\    vec3 across = normalize(px * uy.y - py * ux.y) * sign(turn);
    \\    vec3 along = normalize(py * ux.x - px * uy.x) * sign(turn);
    \\    across = normalize(vec3(across.x, 0.0, across.z) + vec3(1e-5, 0.0, 0.0));
    \\    along = normalize(vec3(along.x, 0.0, along.z) + vec3(0.0, 0.0, 1e-5));
    \\    float e = clamp(dist * 0.0014, 0.022, 0.6);
    \\    float hx = crustLift(crust(uv + vec2(e, 0.0), kind, 0.0), kind);
    \\    float hy = crustLift(crust(uv + vec2(0.0, e), kind, 0.0), kind);
    \\    vec3 n = normalize(vec3(0.0, 1.0, 0.0) - across * ((hx - lift) / e) - along * ((hy - lift) / e));
    \\    vec3 toEye = (viewPos - worldPos) / dist;
    \\    float solid = smoothstep(s.a * 0.55, s.a * 1.15 + 0.05, s.g);
    \\    float sun = max(dot(n, sunDir), 0.0);
    \\    float sheen = pow(max(dot(reflect(-toEye, n), sunDir), 0.0), 18.0);
    \\    float rim = pow(1.0 - max(dot(n, toEye), 0.0), 4.0);
    \\    vec3 light = waterLight();
    \\    vec3 rock = mix(vec3(0.061, 0.061, 0.069), vec3(0.184, 0.165, 0.149), s.b * s.b) * (0.34 + 0.92 * min(s.r, 1.1));
    \\    vec3 c = rock * light * (0.50 + 0.95 * sun) + sunLight.rgb * sheen * 0.19 * (1.1 - 0.52 * s.b) + light * rim * 0.064;
    \\    float deep = 1.0 - smoothstep(0.0, s.a + 0.002, s.g);
    \\    float hot = (1.0 - solid) * (0.48 + 0.34 * kind.b + 0.22 * kind.g + 0.24 * deep + 0.22 * kind.r) * (0.72 + 0.5 * s.b);
    \\    hot *= smoothstep(0.0, 0.06, kind.r) * mix(0.62, 1.0, smoothstep(0.10, 0.3, kind.r));
    \\    float halo = exp(-max(s.g - s.a, 0.0) * 15.0) * smoothstep(0.004, 0.05, s.a) * (0.35 + 0.5 * kind.b) * solid;
    \\    vec3 fire = vec3(0.78, 0.048, 0.004) * smoothstep(0.10, 0.53, hot) + vec3(0.22, 0.36, 0.018) * smoothstep(0.45, 0.93, hot) + vec3(0.0, 0.40, 0.23) * smoothstep(0.90, 1.33, hot);
    \\    fire *= mix(vec3(1.0), vec3(1.16, 0.66, 0.36), smoothstep(90.0, 340.0, dist));
    \\    c = mix(c, fire, 1.0 - solid) + vec3(0.66, 0.105, 0.010) * halo;
    \\    finalColor = vec4(airFog(clamp(c, 0.0, 1.0), dist), 1.0);
    \\}
;

const bake_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\uniform mat4 mvp;
    \\out vec2 at;
    \\void main() {
    \\    at = vertexTexCoord;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const bake_fs =
    \\#version 330
    \\in vec2 at;
    \\out vec4 finalColor;
    \\vec2 dice(vec2 p, float size, float salt) {
    \\    p = mod(p, size) + salt;
    \\    return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453);
    \\}
    \\float value(vec2 p, float size, float salt) {
    \\    vec2 i = floor(p);
    \\    vec2 f = fract(p);
    \\    f = f * f * (3.0 - 2.0 * f);
    \\    return mix(mix(dice(i, size, salt).x, dice(i + vec2(1, 0), size, salt).x, f.x), mix(dice(i + vec2(0, 1), size, salt).x, dice(i + 1.0, size, salt).x, f.x), f.y);
    \\}
    \\float cloud(vec2 p, float size, float salt) {
    \\    float sum = 0.0;
    \\    float part = 0.5;
    \\    for (int i = 0; i < 6; i++) {
    \\        sum += part * value(p * size, size, salt + float(i) * 7.0);
    \\        size *= 2.0;
    \\        part *= 0.5;
    \\    }
    \\    return sum;
    \\}
    \\vec4 plates(vec2 p, float size, float salt) {
    \\    vec2 cell = floor(p * size);
    \\    vec2 f = p * size - cell;
    \\    vec2 best = vec2(0.0);
    \\    vec2 own = vec2(0.0);
    \\    float near = 9.0;
    \\    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    \\        vec2 g = vec2(x, y);
    \\        vec2 r = g + 0.1 + 0.8 * dice(cell + g, size, salt) - f;
    \\        float d = dot(r, r);
    \\        if (d < near) { near = d; best = r; own = g; }
    \\    }
    \\    float edge = 9.0;
    \\    for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {
    \\        vec2 g = own + vec2(x, y);
    \\        vec2 r = g + 0.1 + 0.8 * dice(cell + g, size, salt) - f;
    \\        if (dot(r - best, r - best) > 1e-5) edge = min(edge, dot(0.5 * (best + r), normalize(r - best)));
    \\    }
    \\    return vec4(edge / size, best / size, dice(cell + own, size, salt + 31.0).x);
    \\}
    \\void main() {
    \\    vec2 bend = vec2(cloud(at, 6.0, 1.0), cloud(at, 6.0, 5.0)) - 0.5;
    \\    vec2 fray = vec2(cloud(at, 40.0, 11.0), cloud(at, 40.0, 17.0)) - 0.5;
    \\    vec2 p = at + bend * 0.11 + fray * 0.014;
    \\    vec4 slab = plates(p, 9.0, 3.0);
    \\    vec4 bit = plates(p + bend * 0.02, 26.0, 9.0);
    \\    float broken = smoothstep(0.52, 0.60, cloud(at, 5.0, 23.0));
    \\    float gap = slab.x * 22.0;
    \\    float small = bit.x * 22.0;
    \\    float crack = mix(gap, min(gap, small + 0.035), broken);
    \\    vec2 lean = dice(vec2(slab.w * 97.0, slab.w * 41.0), 97.0, 2.0) - 0.5;
    \\    float high = 0.38 + 0.40 * slab.w + dot(slab.yz * 22.0, lean) * 0.38;
    \\    high += 0.12 * exp(-gap * 7.0);
    \\    vec2 away = normalize(lean + 1e-3);
    \\    float fold = dot(slab.yz * 22.0, away);
    \\    float swirl = cloud(at + bend * 0.2, 14.0, 41.0);
    \\    float rope = 0.5 + 0.5 * sin(fold * 13.0 + swirl * 17.0 + slab.w * 9.0);
    \\    high += (rope * rope - 0.30) * 0.21 * (1.0 - broken) * smoothstep(0.05, 0.32, gap);
    \\    high += broken * ((bit.w - 0.5) * 0.34 - 0.10 * exp(-small * 16.0));
    \\    float grit = cloud(at, 64.0, 51.0);
    \\    high += (grit - 0.5) * 0.10 + (cloud(at, 10.0, 61.0) - 0.5) * 0.22;
    \\    float tone = clamp(0.5 + (cloud(at, 8.0, 71.0) - 0.5) * 1.72 + (grit - 0.5) * 0.73 + (slab.w - 0.5) * 0.38, 0.0, 1.0);
    \\    finalColor = vec4(clamp(high, 0.0, 1.2), min(crack, 1.0), tone, 1.0);
    \\}
;

fn bake() void {
    const sh = rl.LoadShaderFromMemory(bake_vs, bake_fs);

    defer rl.UnloadShader(sh);

    const frame = rlgl.rlLoadFramebuffer();

    skin = rlgl.rlLoadTexture(null, texels, texels, rlgl.RL_PIXELFORMAT_UNCOMPRESSED_R16G16B16A16, 1);
    rlgl.rlFramebufferAttach(frame, skin, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);

    const target: rl.RenderTexture2D = .{ .id = frame, .texture = .{ .id = skin, .width = texels, .height = texels, .mipmaps = 1, .format = rlgl.RL_PIXELFORMAT_UNCOMPRESSED_R16G16B16A16 }, .depth = .{} };

    rl.BeginTextureMode(target);
    rlgl.rlDisableColorBlend();
    rl.BeginShaderMode(sh);
    rl.DrawTexturePro(.{ .id = rlgl.rlGetTextureIdDefault(), .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 }, .{ .x = 0, .y = 0, .width = 1, .height = 1 }, .{ .x = 0, .y = 0, .width = texels, .height = texels }, .{ .x = 0, .y = 0 }, 0, rl.WHITE);
    rl.EndShaderMode();
    rlgl.rlEnableColorBlend();
    rl.EndTextureMode();
    rlgl.rlFramebufferAttach(frame, 0, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    rlgl.rlUnloadFramebuffer(frame);

    var t = texture();

    rl.GenTextureMipmaps(&t);
    if (@import("assets.zig").mobile) rl.SetTextureFilter(t, rl.TEXTURE_FILTER_ANISOTROPIC_8X) else @import("mips.zig").surface(t);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_REPEAT);
}

fn texture() rl.Texture2D {
    return .{ .id = skin, .width = texels, .height = texels, .mipmaps = 11, .format = rlgl.RL_PIXELFORMAT_UNCOMPRESSED_R16G16B16A16 };
}

fn curve(a: f32, b: f32, c: f32, d: f32, t: f32) f32 {
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
}

// Sample the same two broken margins for each LOD and the phone ribbon.
// The largest inset stays inside the 1.4 m overlap beyond the hot channel.
pub fn margins(run: f32) [2]f32 {
    var result: [2]f32 = undefined;
    for (&result, [_]f32{ 1.6, 9.3 }) |*v, phase| {
        const lobe = @sin(run * 0.39 + phase);
        v.* = 0.62 * lobe + 0.29 * @sin(run * 1.47 + phase * 4.3) + 0.17 * @sin(run * 3.83 + phase);
    }
    return result;
}

pub fn shoulder(banks: [2]f32, u: f32) [2]f32 {
    const side = banks[@intFromBool(u > 0)];
    const edge = smooth(0.52, 1.0, @abs(u));
    // Seat the outermost row below the terrain. Broad lobes spill lower
    // than the narrow, folded crests that have cooled against the levee.
    return .{ std.math.sign(u) * edge * side, edge * (0.21 - 0.19 * side) - 0.81 * edge * edge };
}

const Bend = struct { x: f32, y: f32, z: f32, wide: f32, side: [2]f32, steep: f32, warm: f32, roofed: bool, banks: [2]f32 };

fn bendAt(arm: usize, run: f32) Bend {
    const nodes = flow.arms[arm].nodes();
    var low: usize = 0;
    var high: usize = nodes.len - 1;

    while (high - low > 1) {
        const mid = (low + high) / 2;

        if (nodes[mid].run <= run) low = mid else high = mid;
    }

    const a = nodes[low -| 1];
    const b = nodes[low];
    const c = nodes[low + 1];
    const d = nodes[@min(low + 2, nodes.len - 1)];
    const t = std.math.clamp((run - b.run) / @max(c.run - b.run, 0.01), 0, 1);
    const lead = @min(t + 0.05, 1.05);
    const back = lead - 0.1;
    const dx = curve(a.x, b.x, c.x, d.x, lead) - curve(a.x, b.x, c.x, d.x, back);
    const dz = curve(a.z, b.z, c.z, d.z, lead) - curve(a.z, b.z, c.z, d.z, back);
    const long = @max(@sqrt(dx * dx + dz * dz), 0.001);
    const fall = (b.y - c.y) / @max(c.run - b.run, 0.1);

    return .{
        .x = curve(a.x, b.x, c.x, d.x, t),
        .y = std.math.lerp(b.y, c.y, t),
        .z = curve(a.z, b.z, c.z, d.z, t),
        .wide = std.math.lerp(b.wide, c.wide, t),
        .side = .{ -dz / long, dx / long },
        .banks = margins(run),
        .steep = smooth(0.16, 0.75, fall),
        .warm = (1 - 0.4 * smooth(300, 1150, run)) * smooth(2, 60, nodes[nodes.len - 1].run - run),
        .roofed = b.roofed and c.roofed,
    };
}

fn riverPoint(b: Bend, run: f32, off: f32) Point {
    const wide = b.wide + 1.4;
    const at = std.math.clamp(off, -wide, wide);
    const u = at / wide;
    const fringe = shoulder(b.banks, u);
    const displace = at + fringe[0];

    return .{
        .at = .{ .x = b.x + b.side[0] * displace, .y = b.y + 0.5 * (1 - u * u) - 0.1 + fringe[1], .z = b.z + b.side[1] * displace },
        .uv = .{ at, run },
        .edge = 1 - @abs(u),
        .steep = b.steep,
        .warm = b.warm,
    };
}

fn lakePoint(x: f32, z: f32) Point {
    const wide = flow.pool.r + 5;
    const gap = @sqrt(x * x + z * z);
    const k = if (gap > wide) wide / gap else 1;

    return .{
        .at = .{ .x = flow.pool.x + x * k, .y = flow.pool.y, .z = flow.pool.z + z * k },
        .uv = .{ x * k, z * k },
        .edge = 1 - @min(gap / wide, 1),
        .steep = 0.12,
        .warm = 1,
    };
}

fn plan() void {
    for (&flow.arms, 0..) |*arm, k| {
        const nodes = arm.nodes();

        if (nodes.len < 3) continue;

        var from: f32 = 0;

        while (from < nodes[nodes.len - 1].run) : (from += span) {
            var c: Chunk = .{ .place = .{ .river = .{ .arm = @intCast(k), .from = from } }, .low = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, .high = .{ .x = -1e9, .y = -1e9, .z = -1e9 }, .wide = 0 };

            for (0..9) |i| {
                const b = bendAt(k, from + span * @as(f32, @floatFromInt(i)) / 8);
                const w = b.wide + 3;

                c.wide = @max(c.wide, b.wide * 1.05 + 1.4);
                c.low = .{ .x = @min(c.low.x, b.x - w), .y = @min(c.low.y, b.y - 1), .z = @min(c.low.z, b.z - w) };
                c.high = .{ .x = @max(c.high.x, b.x + w), .y = @max(c.high.y, b.y + 2), .z = @max(c.high.z, b.z + w) };
            }

            chunks.append(gpa, c) catch @panic("lava");
        }
    }

    for (0..4) |j| {
        for (0..4) |i| {
            const x = (@as(f32, @floatFromInt(i)) - 2) * span;
            const z = (@as(f32, @floatFromInt(j)) - 2) * span;

            chunks.append(gpa, .{
                .place = .{ .lake = .{ x, z } },
                .low = .{ .x = flow.pool.x + x, .y = flow.pool.y - 1, .z = flow.pool.z + z },
                .high = .{ .x = flow.pool.x + x + span, .y = flow.pool.y + 2, .z = flow.pool.z + z + span },
                .wide = span,
            }) catch @panic("lava");
        }
    }
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255 + 0.5);
}

fn weave(c: *const Chunk, level: usize) ?rl.Mesh {
    const cell = fine * @as(f32, @floatFromInt(@as(u32, 1) << @intCast(level)));
    const rows: usize = @as(usize, @intFromFloat(span / cell)) + 1;
    const half: usize = if (c.place == .river) @as(usize, @intFromFloat(@ceil(c.wide / (cell * 2)))) * 2 else 0;
    const cols = if (c.place == .river) half * 2 + 1 else rows;
    const n = rows * cols;

    if (n > 65535) return null;

    var m = std.mem.zeroes(rl.Mesh);
    const at = gpa.alloc([3]f32, n) catch return null;
    const lean = gpa.alloc([3]f32, n) catch return null;
    const uv = gpa.alloc([2]f32, n) catch return null;
    const next = gpa.alloc([2]f32, n) catch return null;
    const tone = gpa.alloc([4]u8, n) catch return null;
    const order = gpa.alloc(u16, (rows - 1) * (cols - 1) * 6) catch return null;
    var used: usize = 0;

    defer {
        gpa.free(at);
        gpa.free(lean);
        gpa.free(uv);
        gpa.free(next);
        gpa.free(tone);
        gpa.free(order);
    }

    var before: Bend = undefined;

    for (0..rows) |j| {
        const run = @as(f32, @floatFromInt(j)) * cell;
        const even = @as(f32, @floatFromInt(j & ~@as(usize, 1))) * cell;
        const here = if (c.place == .river) bendAt(c.place.river.arm, c.place.river.from + run) else undefined;
        const parent = if (c.place == .river) bendAt(c.place.river.arm, c.place.river.from + even) else undefined;

        for (0..cols) |i| {
            const k = j * cols + i;
            const off = (@as(f32, @floatFromInt(i)) - @as(f32, @floatFromInt(half))) * cell;
            const kept = (@as(f32, @floatFromInt(i & ~@as(usize, 1))) - @as(f32, @floatFromInt(half))) * cell;
            const p, const q = switch (c.place) {
                .river => |r| .{ riverPoint(here, r.from + run, off), riverPoint(parent, r.from + even, kept) },
                .lake => |l| .{ lakePoint(l[0] + off, l[1] + run), lakePoint(l[0] + kept, l[1] + even) },
            };

            at[k] = .{ p.at.x, p.at.y, p.at.z };
            lean[k] = .{ q.at.x - p.at.x, q.at.y - p.at.y, q.at.z - p.at.z };
            uv[k] = p.uv;
            next[k] = q.uv;
            tone[k] = .{ byte(p.edge), byte(p.steep), byte(p.warm), @intCast(level) };
        }

        defer before = here;

        if (j == 0 or (c.place == .river and here.roofed and before.roofed)) continue;

        for (0..cols - 1) |i| {
            const a: u16 = @intCast((j - 1) * cols + i);
            const b: u16 = @intCast(j * cols + i);

            if (uv[a][0] == uv[a + 1][0] and uv[b][0] == uv[b + 1][0] and uv[a][1] == uv[a + 1][1]) continue;

            order[used..][0..6].* = .{ a, b, b + 1, a, b + 1, a + 1 };
            used += 6;
        }
    }

    if (used == 0) return null;

    m.vertexCount = @intCast(n);
    m.triangleCount = @intCast(used / 3);
    m.vertices = @ptrCast(at.ptr);
    m.normals = @ptrCast(lean.ptr);
    m.texcoords = @ptrCast(uv.ptr);
    m.texcoords2 = @ptrCast(next.ptr);
    m.colors = @ptrCast(tone.ptr);
    m.indices = order.ptr;
    rl.UploadMesh(&m, false);
    m.vertices = null;
    m.normals = null;
    m.texcoords = null;
    m.texcoords2 = null;
    m.colors = null;
    m.indices = &empty;

    return m;
}

fn gapTo(c: *const Chunk, eye: Vec3) f32 {
    const x = @max(0, c.low.x - eye.x, eye.x - c.high.x);
    const y = @max(0, c.low.y - eye.y, eye.y - c.high.y);
    const z = @max(0, c.low.z - eye.z, eye.z - c.high.z);

    return @sqrt(x * x + y * y + z * z);
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (chunks.items.len == 0) {
        plan();
        bake();
    }

    r.crustSkin(texture());

    var fresh: usize = 0;

    for (chunks.items) |*c| {
        const gap = gapTo(c, eye);
        var level: usize = 0;

        while (level < levels - 1 and gap >= reach[level]) level += 1;

        const early = if (level > 0 and gap < reach[level - 1] * 1.25) level - 1 else level;

        for ([_]usize{ level, early }) |want| {
            if (c.mesh[want] != null or (fresh >= 3 and want < levels - 2)) continue;

            c.mesh[want] = weave(c, want);
            fresh += 1;
        }

        if (!gfx.boxVisible(.{ .min = .{ .x = c.low.x, .y = c.low.y, .z = c.low.z }, .max = .{ .x = c.high.x, .y = c.high.y, .z = c.high.z } })) continue;

        while (level < levels - 1 and c.mesh[level] == null) level += 1;

        if (c.mesh[level]) |m| r.drawMolten(m, identity);
    }
}

pub fn unload() void {
    for (chunks.items) |*c| {
        for (c.mesh) |mesh| {
            if (mesh) |m| {
                var gone = m;

                gone.indices = null;
                rl.UnloadMesh(gone);
            }
        }
    }

    chunks.clearAndFree(gpa);

    if (skin != 0) rlgl.rlUnloadTexture(skin);

    skin = 0;
}
