const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");

const Vec3 = shared.math.Vec3;
const Rgb = [3]f32;

const away = 4300;
const eye_height = 28;
const low = -3.0;
const high = 19.5;
const sides = 128;
const rows = 4;

const Range = struct { file: []const u8, suns: [3]f32, mute: f32 = 0 };
const Mood = struct { sun: Rgb, fill: Rgb, haze: Rgb, near: f32, far: f32, valley: bool = false };

fn rangeOf() ?Range {
    return switch (shared.terrain.current) {
        .forest_race => .{ .file = "peaks/forest.jpg", .suns = .{ -0.589, 3.4727, 0.331 } },
        .desert_race => .{ .file = "peaks/desert.jpg", .suns = .{ 0.0862, 2.7299, -0.4117 }, .mute = 0.30 },
        else => null,
    };
}

pub fn skyFile(name: []const u8) ?[]const u8 {
    if (assets.mobile) return null;

    return if (std.mem.eql(u8, name, "forest_range")) "peaks/forest_sky" else null;
}

fn moodOf(r: *const gfx.Renderer) Mood {
    if (r.environment.id == .rainy and shared.terrain.current == .forest_race) return .{
        .sun = .{ 0.20, 0.21, 0.24 },
        .fill = .{ 0.24, 0.27, 0.31 },
        .haze = .{ 0.32, 0.36, 0.40 },
        .near = 0.16,
        .far = 0.30,
        .valley = true,
    };

    if (r.environment.id == .midday and shared.terrain.current == .forest_race) return .{
        .sun = .{ 2.55, 2.30, 1.96 },
        .fill = .{ 0.33, 0.42, 0.56 },
        .haze = .{ 0.54, 0.65, 0.79 },
        .near = 0.12,
        .far = 0.36,
    };

    return switch (r.environment.id) {
        .midday => if (shared.terrain.current == .desert_race) .{ .sun = .{ 2.35, 2.12, 1.80 }, .fill = .{ 0.44, 0.47, 0.54 }, .haze = .{ 0.655, 0.63, 0.61 }, .near = 0.265, .far = 0.47 } else .{ .sun = .{ 2.3, 2.12, 1.86 }, .fill = .{ 0.40, 0.49, 0.62 }, .haze = .{ 0.56, 0.66, 0.79 }, .near = 0.17, .far = 0.48 },
        .golden_hour => if (shared.terrain.current == .desert_race) .{ .sun = .{ 3.7, 1.95, 0.95 }, .fill = .{ 0.46, 0.33, 0.36 }, .haze = .{ 0.86, 0.50, 0.38 }, .near = 0.23, .far = 0.46 } else .{ .sun = .{ 2.6, 1.5, 0.76 }, .fill = .{ 0.26, 0.31, 0.44 }, .haze = .{ 0.80, 0.60, 0.47 }, .near = 0.12, .far = 0.37 },
        .dawn => if (shared.terrain.current == .desert_race) .{ .sun = .{ 1.9, 1.28, 0.88 }, .fill = .{ 0.42, 0.38, 0.44 }, .haze = .{ 0.80, 0.73, 0.74 }, .near = 0.27, .far = 0.44 } else .{ .sun = .{ 1.7, 1.2, 0.86 }, .fill = .{ 0.34, 0.42, 0.52 }, .haze = .{ 0.68, 0.74, 0.74 }, .near = 0.07, .far = 0.40 },
        .overcast => .{ .sun = .{ 0.42, 0.44, 0.47 }, .fill = .{ 0.50, 0.53, 0.58 }, .haze = .{ 0.56, 0.58, 0.61 }, .near = 0.10, .far = 0.42 },
        .rainy => .{ .sun = .{ 0.20, 0.21, 0.24 }, .fill = .{ 0.24, 0.27, 0.31 }, .haze = .{ 0.37, 0.39, 0.41 }, .near = 0.18, .far = 0.52 },
        .moonlight => if (shared.terrain.current == .desert_race) .{ .sun = .{ 0.085, 0.145, 0.27 }, .fill = .{ 0.012, 0.028, 0.062 }, .haze = .{ 0.055, 0.14, 0.25 }, .near = 0.34, .far = 0.34 } else .{ .sun = .{ 0.105, 0.145, 0.23 }, .fill = .{ 0.016, 0.026, 0.050 }, .haze = .{ 0.055, 0.14, 0.25 }, .near = 0.04, .far = 0.30 },
        .aurora => if (shared.terrain.current == .desert_race) .{ .sun = .{ 0.050, 0.105, 0.17 }, .fill = .{ 0.010, 0.026, 0.048 }, .haze = .{ 0.030, 0.105, 0.19 }, .near = 0.34, .far = 0.34 } else .{ .sun = .{ 0.060, 0.115, 0.17 }, .fill = .{ 0.012, 0.026, 0.044 }, .haze = .{ 0.025, 0.095, 0.17 }, .near = 0.04, .far = 0.30 },
        .galaxy => if (shared.terrain.current == .desert_race) .{ .sun = .{ 0.070, 0.095, 0.15 }, .fill = .{ 0.015, 0.024, 0.046 }, .haze = .{ 0.09, 0.14, 0.24 }, .near = 0.30, .far = 0.34 } else .{ .sun = .{ 0.080, 0.098, 0.15 }, .fill = .{ 0.018, 0.024, 0.042 }, .haze = .{ 0.09, 0.14, 0.24 }, .near = 0.04, .far = 0.30 },
    };
}

const vertex_source =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\uniform mat4 mvp;
    \\out vec2 uv;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    vec4 p = mvp * vec4(vertexPosition, 1.0);
    \\    gl_Position = p.xyww;
    \\}
;

const fragment_source =
    \\#version 330
    \\in vec2 uv;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\void main() {
    \\    finalColor = texture(texture0, uv);
    \\}
;

const Kit = struct { ring: rl.Mesh, material: rl.Material };

var kit: ?Kit = null;

fn buildRing() !rl.Mesh {
    const verts = (sides + 1) * (rows + 1);
    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = verts;
    m.triangleCount = sides * rows * 2;
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(verts * 12) orelse return error.OutOfMemory));
    errdefer rl.MemFree(m.vertices);
    m.texcoords = @ptrCast(@alignCast(rl.MemAlloc(verts * 8) orelse return error.OutOfMemory));
    errdefer rl.MemFree(m.texcoords);
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(sides * rows * 12) orelse return error.OutOfMemory));

    for (0..sides + 1) |x| {
        const u = @as(f32, @floatFromInt(x)) / sides;
        const a = u * 2 * std.math.pi;

        for (0..rows + 1) |y| {
            const v = @as(f32, @floatFromInt(y)) / rows;
            const elevation = low + (high - low) * v;
            const angle = if (shared.terrain.current == .forest_race) elevation + 3.7 * between(low, 5, elevation) else elevation * 0.68;
            const tilt = std.math.degreesToRadians(angle);
            const at = x * (rows + 1) + y;

            m.vertices[at * 3 ..][0..3].* = .{ @sin(a) * away, eye_height + @tan(tilt) * away, @cos(a) * away };
            m.texcoords[at * 2 ..][0..2].* = .{ u, 1 - v };
        }
    }

    for (0..sides) |x| {
        for (0..rows) |y| {
            const a: u16 = @intCast(x * (rows + 1) + y);
            const b: u16 = a + rows + 1;

            m.indices[(x * rows + y) * 6 ..][0..6].* = .{ a, b, a + 1, a + 1, b, b + 1 };
        }
    }

    rl.UploadMesh(&m, false);

    return m;
}

fn between(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

fn light(range: Range, mood: Mood, sun: Vec3) ?rl.Texture2D {
    var buf: [512]u8 = undefined;
    var source = rl.LoadImage(assets.file(&buf, range.file).ptr);

    if (source.data == null) return null;

    defer rl.UnloadImage(source);

    rl.ImageFormat(&source, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8);

    const w = 8192;
    const h = 512;

    if (source.width != w or source.height != h * 3) return null;

    const from: [*]const u8 = @ptrCast(source.data.?);
    const out: [*]u8 = @ptrCast(rl.MemAlloc(@intCast(w * h * 4)) orelse return null);

    defer rl.MemFree(out);

    var linear: [256]f32 = undefined;
    var shown: [1025]f32 = undefined;

    for (&linear, 0..) |*v, k| v.* = std.math.pow(f32, @as(f32, @floatFromInt(k)) / 255, 2.2);
    for (&shown, 0..) |*v, k| v.* = std.math.pow(f32, @as(f32, @floatFromInt(k)) / 1024, 1.0 / 2.2);

    const heading = std.math.atan2(sun.x, sun.z);
    var shade: usize = 0;
    var best: f32 = 9;

    for (range.suns, 0..) |a, k| {
        const apart = @abs(@mod(a - heading + std.math.pi, 2 * std.math.pi) - std.math.pi);

        if (apart < best) {
            best = apart;
            shade = k;
        }
    }

    const cast = 1 - between(0.5, 1.1, best);

    var directions: [w][2]f32 = undefined;

    for (&directions, 0..) |*d, x| {
        const a = (@as(f32, @floatFromInt(x)) + 0.5) * (@as(f32, std.math.tau) / w);
        const dx = @sin(a);
        const dz = @cos(a);

        d.* = .{ sun.x * dz - sun.z * dx, sun.x * dx + sun.z * dz };
    }

    for (0..h) |y| {
        const tilt = high - (high - low) * (@as(f32, @floatFromInt(y)) + 0.5) / h;
        const fog = mood.near + if (mood.valley) 0.57 * between(11, 0.5, tilt) else 0.45 * between(1.2, -1.4, tilt);

        for (directions, 0..) |dir, x| {
            const paint = from[(y * w + x) * 3 ..][0..3];
            const form = from[((y + h) * w + x) * 3 ..][0..3];
            const dark = from[((y + 2 * h) * w + x) * 3 ..][0..3];
            const mark = @as(f32, @floatFromInt(form[2])) / 255;
            const cover = between(0.12, 0.48, mark);
            const to = out[(y * w + x) * 4 ..][0..4];

            if (cover <= 0) {
                to.* = @splat(0);
                continue;
            }

            const side = @as(f32, @floatFromInt(form[0])) / 127.5 - 1;
            const up = @as(f32, @floatFromInt(form[1])) / 255;
            const front = -@sqrt(@max(0, 1 - side * side - up * up));
            const open = 1 - cast + cast * @as(f32, @floatFromInt(dark[shade])) / 255;
            const direct = @max(0, side * dir[0] + up * sun.y + front * dir[1]) * open;
            const distance = 1 - std.math.clamp((mark - 0.6) / 0.4, 0, 1);
            const veil = @min(1, fog + mood.far * distance);
            const grey = 0.3 * linear[paint[0]] + 0.6 * linear[paint[1]] + 0.1 * linear[paint[2]];

            for (0..3) |k| {
                const lin = (linear[paint[k]] + (grey - linear[paint[k]]) * range.mute) * (direct * mood.sun[k] + (0.55 + 0.45 * up) * mood.fill[k]);
                const v = shown[@intFromFloat(std.math.clamp(lin / (1 + 0.18 * lin), 0, 1) * 1024)];

                to[k] = @intFromFloat(std.math.clamp((v + (mood.haze[k] - v) * veil) * cover, 0, 1) * 255);
            }

            to[3] = @intFromFloat(cover * 255);
        }
    }

    var made = rl.LoadTextureFromImage(.{ .data = out, .width = @intCast(w), .height = @intCast(h), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });

    if (made.id == 0) return null;

    rl.GenTextureMipmaps(&made);
    if (assets.mobile) rl.SetTextureFilter(made, rl.TEXTURE_FILTER_ANISOTROPIC_8X) else @import("mips.zig").surface(made);
    rlgl.rlTextureParameters(made.id, rlgl.RL_TEXTURE_WRAP_S, rlgl.RL_TEXTURE_WRAP_REPEAT);
    rlgl.rlTextureParameters(made.id, rlgl.RL_TEXTURE_WRAP_T, rlgl.RL_TEXTURE_WRAP_CLAMP);

    return made;
}

pub fn load(r: *const gfx.Renderer) void {
    const range = rangeOf() orelse return;
    const shader = gfx.shader(vertex_source, fragment_source);

    if (shader.id == 0 or shader.id == rlgl.rlGetShaderIdDefault()) return;

    const ring = buildRing() catch {
        rl.UnloadShader(shader);

        return;
    };
    const picture = light(range, moodOf(r), r.sun_dir) orelse {
        rl.UnloadMesh(ring);
        rl.UnloadShader(shader);

        return;
    };
    var material = rl.LoadMaterialDefault();

    material.shader = shader;
    material.maps[rl.MATERIAL_MAP_ALBEDO].texture = picture;
    kit = .{ .ring = ring, .material = material };
}

pub fn release() void {
    const k = kit orelse return;

    rl.UnloadMesh(k.ring);
    rl.UnloadMaterial(k.material);
    kit = null;
}

pub fn draw() void {
    const k = kit orelse return;

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableColorBlend();
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_ALPHA_PREMULTIPLY);
    gfx.tally(k.ring, 1);
    rl.DrawMesh(k.ring, k.material, mesh.identity);
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_ALPHA);
    rlgl.rlDisableColorBlend();
}
