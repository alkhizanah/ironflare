const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const lamps = @import("lamps.zig");
const models = @import("models.zig");

const Vec3 = shared.math.Vec3;
const smooth = shared.terrain.smooth;
const cells = 192;
const edge: f32 = 2;
const coarse = 24;
const stride = cells / coarse;

const Floor = [(coarse + 1) * (coarse + 1)]f32;

const Glow = struct { reach: f32, power: f32 };

const Post = struct { x: f32, z: f32, r: f32, top: f32 };
const Block = struct { x: f32, z: f32, c: f32, s: f32, hx: f32, hz: f32, top: f32 };

const Casters = struct {
    posts: [48]Post = undefined,
    blocks: [24]Block = undefined,
    post_n: usize = 0,
    block_n: usize = 0,

    fn post(c: *Casters, at: Vec3, r: f32, tall: f32) void {
        if (c.post_n == c.posts.len) return;

        c.posts[c.post_n] = .{ .x = at.x, .z = at.z, .r = r, .top = at.y + tall };
        c.post_n += 1;
    }

    fn block(c: *Casters, at: Vec3, yaw: f32, hx: f32, hz: f32, tall: f32) void {
        if (c.block_n == c.blocks.len) return;

        c.blocks[c.block_n] = .{ .x = at.x, .z = at.z, .c = @cos(yaw), .s = @sin(yaw), .hx = hx, .hz = hz, .top = at.y + tall };
        c.block_n += 1;
    }

    fn gather(c: *Casters, light: Vec3, reach: f32, streaks: *const Streaks) void {
        for (shared.world.placements) |p| {
            const dx = p.pos.x - light.x;
            const dz = p.pos.z - light.z;

            if (dx * dx + dz * dz > (reach + 8) * (reach + 8) or streaks.covers(p.pos)) continue;

            c.stand(p, light);
        }
    }

    fn stand(c: *Casters, p: shared.world.Placement, light: Vec3) void {
        const info = shared.props.info(p.kind);
        const name = std.fs.path.stem(info.file);
        const tall = info.max[1] * p.scale;

        if (std.mem.eql(u8, name, "base")) return c.station(p);
        if (one(name, &.{ "top", "lookout" })) return;

        if (one(name, &.{ "flood", "finger", "wayfinder", "trailsign", "marker", "mast" })) {
            if (dist2(p.pos, light) > 4) c.post(p.pos, @as(f32, if (std.mem.eql(u8, name, "flood")) 0.24 else 0.15) * p.scale, tall);

            return;
        }

        const hx = (info.max[0] - info.min[0]) * 0.5 * p.scale;
        const hz = (info.max[2] - info.min[2]) * 0.5 * p.scale;

        if (one(name, &.{ "skirack", "boards", "skis", "bench", "picnic", "cordwood", "drum", "logs" })) {
            return c.block(p.pos, p.yaw, hx * 0.8, @min(hz, 0.3), tall * 0.8);
        }

        if (info.group == .building) c.block(p.pos, p.yaw, hx * 0.82, hz * 0.74, tall);
    }

    fn station(c: *Casters, p: shared.world.Placement) void {
        for ([_]f32{ -6.2, 6.2 }) |x| {
            for ([_]f32{ -3.8, 0, 3.8 }) |z| c.post(local(p, x, z), 0.26 * p.scale, 3.6 * p.scale);

            c.block(local(p, x, -2), p.yaw, 0.2 * p.scale, 1.7 * p.scale, 2.6 * p.scale);
            c.block(local(p, x, 2), p.yaw, 0.2 * p.scale, 1.7 * p.scale, 1.15 * p.scale);
        }

        for ([_]f32{ -4, -2.8, 2.8, 4 }) |x| {
            for ([_]f32{ 2.2, 4 }) |z| c.post(local(p, x, z), 0.035 * p.scale, 1.05 * p.scale);
        }
    }

    fn open(c: *const Casters, at: Vec3, light: Vec3) f32 {
        const dx = light.x - at.x;
        const dz = light.z - at.z;
        const len2 = @max(dx * dx + dz * dz, 0.0001);
        const len = @sqrt(len2);
        const climb = light.y - at.y;
        var clear: f32 = 1;

        for (c.posts[0..c.post_n]) |p| {
            const u = ((p.x - at.x) * dx + (p.z - at.z) * dz) / len2;

            if (u <= 0 or u >= 1) continue;

            const off = @abs((p.x - at.x) * dz - (p.z - at.z) * dx) / len;
            const fade = 0.05 + 0.035 * u * len;

            if (off >= p.r + fade) continue;

            const under = 1 - smooth(p.top - 0.12, p.top + 0.12, at.y + climb * u);
            const core = p.r / (p.r + fade * 0.35);

            clear *= 1 - under * core * (1 - smooth(@max(p.r - fade, 0), p.r + fade, off));
        }

        for (c.blocks[0..c.block_n]) |b| {
            const px = at.x - b.x;
            const pz = at.z - b.z;
            const span = slab(px * b.c - pz * b.s, dx * b.c - dz * b.s, b.hx, slab(px * b.s + pz * b.c, dx * b.s + dz * b.c, b.hz, .{ 0, 1 }));
            const chord = (span[1] - span[0]) * len;

            if (chord <= 0) continue;

            const under = 1 - smooth(b.top - 0.15, b.top + 0.15, at.y + climb * span[0]);

            clear *= 1 - 0.92 * under * smooth(0, 0.3 + 0.05 * span[0] * len, chord);
        }

        return clear;
    }
};

const Streaks = struct {
    post: Casters = .{},
    at: ?Vec3 = null,
    lights: [2]Vec3 = undefined,

    fn find(s: *Streaks, lamp: lamps.Source) void {
        const all = lamps.found[0..lamps.found_n];

        for (all) |f| {
            if (f.kind != 3 or dist2(f.pos, lamp.pos) > @as(f32, if (lamp.kind == 3) 0.1 else 14 * 14)) continue;

            var hall: Vec3 = .{};
            var bays: f32 = 0;

            for (all) |b| {
                if (b.kind != 4 or dist2(b.pos, f.pos) > 18 * 18) continue;

                hall = hall.add(b.pos);
                bays += 1;
            }

            if (bays != 4) continue;

            const from = hall.scale(0.25).sub(f.pos);

            for (&s.lights, [_]f32{ 1.44, 1.13 }) |*light, turn| {
                light.* = f.pos.add(.{ .x = from.x * @cos(turn) - from.z * @sin(turn), .y = from.y, .z = from.x * @sin(turn) + from.z * @cos(turn) });
            }

            s.at = f.pos;
            s.post.post(f.pos.add(.{ .y = -6 }), 0.2, 6);

            return;
        }
    }

    fn covers(s: *const Streaks, at: Vec3) bool {
        return if (s.at) |post| dist2(post, at) < 1 else false;
    }

    fn open(s: *const Streaks, at: Vec3) f32 {
        if (s.at == null) return 1;

        var clear: f32 = 1;

        for (s.lights) |light| clear *= 0.15 + 0.85 * s.post.open(at, light);

        return clear;
    }
};

fn slab(from: f32, dir: f32, half: f32, span: [2]f32) [2]f32 {
    if (@abs(dir) < 0.00001) return if (@abs(from) < half) span else .{ 0, 0 };

    const a = (-half - from) / dir;
    const b = (half - from) / dir;

    return .{ @max(span[0], @min(a, b)), @min(span[1], @max(a, b)) };
}

fn local(p: shared.world.Placement, x: f32, z: f32) Vec3 {
    const c = @cos(p.yaw);
    const s = @sin(p.yaw);

    return .{ .x = p.pos.x + (x * c + z * s) * p.scale, .y = p.pos.y, .z = p.pos.z + (z * c - x * s) * p.scale };
}

fn dist2(a: Vec3, b: Vec3) f32 {
    return (a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z);
}

fn one(name: []const u8, list: []const []const u8) bool {
    for (list) |item| if (std.mem.eql(u8, name, item)) return true;

    return false;
}

fn glow(kind: u8) Glow {
    return switch (kind) {
        1 => .{ .reach = 4, .power = 0.4 },
        2 => .{ .reach = 8, .power = 0.6 },
        3 => .{ .reach = 11, .power = 0.62 },
        4 => .{ .reach = 15.5, .power = 0.72 },
        5 => .{ .reach = 8, .power = 0.62 },
        else => .{ .reach = 7.5, .power = 0.7 },
    };
}

pub fn wanted(r: *const gfx.Renderer) bool {
    return r.environment.id == .aurora and shared.terrain.current == .alpine and lamps.found_n > 0;
}

pub fn pour(target: rl.RenderTexture2D, cam: rl.Camera3D) void {
    const pixels = std.heap.page_allocator.alloc([3]u8, cells * cells) catch return;

    defer std.heap.page_allocator.free(pixels);

    var i: usize = 0;

    while (i < lamps.found_n) : (i += 1) {
        var lamp = lamps.found[i];
        const g = glow(lamp.kind);

        if (lamp.kind == 4 and i + 1 < lamps.found_n) {
            lamp.pos = lamp.pos.add(lamps.found[i + 1].pos).scale(0.5);
            i += 1;
        }

        const half = g.reach + edge;

        shine(pixels, lamp, g, half);

        const image: rl.Image = .{ .data = pixels.ptr, .width = cells, .height = cells, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8 };
        const texture = rl.LoadTextureFromImage(image);

        if (texture.id == 0) continue;

        rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);
        stampQuad(target, cam, texture, lamp.pos, half);
        rl.UnloadTexture(texture);
    }
}

fn stampQuad(target: rl.RenderTexture2D, cam: rl.Camera3D, texture: rl.Texture2D, at: Vec3, half: f32) void {
    rl.BeginTextureMode(target);
    rl.BeginMode3D(cam);
    rlgl.rlDisableDepthTest();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetBlendFactorsSeparate(rlgl.RL_ONE, rlgl.RL_ONE, rlgl.RL_ZERO, rlgl.RL_ONE, rlgl.RL_FUNC_ADD, rlgl.RL_FUNC_ADD);
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_CUSTOM_SEPARATE);
    rlgl.rlSetTexture(texture.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(255, 255, 255, 255);

    for ([_][2]f32{ .{ 0, 0 }, .{ 0, 1 }, .{ 1, 1 }, .{ 1, 0 } }) |uv| {
        rlgl.rlTexCoord2f(uv[0], uv[1]);
        rlgl.rlVertex3f(at.x + (uv[0] * 2 - 1) * half, 200, at.z + (uv[1] * 2 - 1) * half);
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_ALPHA);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthTest();
    rl.EndMode3D();
    rl.EndTextureMode();
}

fn shine(out: [][3]u8, lamp: lamps.Source, g: Glow, half: f32) void {
    var casters: Casters = .{};
    var streaks: Streaks = .{};

    if (lamp.kind == 3 or lamp.kind == 4) streaks.find(lamp);

    casters.gather(lamp.pos, g.reach, &streaks);

    const texel = half * 2 / @as(f32, cells);
    var ground: Floor = undefined;

    for (&ground, 0..) |*h, n| {
        const x = lamp.pos.x - half + @as(f32, @floatFromInt(n % (coarse + 1) * stride)) * texel;
        const z = lamp.pos.z - half + @as(f32, @floatFromInt(n / (coarse + 1) * stride)) * texel;

        h.* = shared.terrain.height(x, z);
    }

    for (0..cells) |j| {
        const z = lamp.pos.z - half + (@as(f32, @floatFromInt(j)) + 0.5) * texel;

        for (0..cells) |i| {
            const x = lamp.pos.x - half + (@as(f32, @floatFromInt(i)) + 0.5) * texel;

            out[j * cells + i] = shade(&casters, &streaks, lamp, g, .{ .x = x, .y = level(&ground, i, j), .z = z });
        }
    }
}

fn level(ground: *const Floor, i: usize, j: usize) f32 {
    const u = (@as(f32, @floatFromInt(i % stride)) + 0.5) / stride;
    const v = (@as(f32, @floatFromInt(j % stride)) + 0.5) / stride;
    const at = j / stride * (coarse + 1) + i / stride;
    const near = ground[at] + (ground[at + 1] - ground[at]) * u;
    const far = ground[at + coarse + 1] + (ground[at + coarse + 2] - ground[at + coarse + 1]) * u;

    return near + (far - near) * v;
}

fn shade(casters: *const Casters, streaks: *const Streaks, lamp: lamps.Source, g: Glow, at: Vec3) [3]u8 {
    const dx = at.x - lamp.pos.x;
    const dz = at.z - lamp.pos.z;
    const far = (dx * dx + dz * dz) / (g.reach * g.reach);

    if (far >= 1) return .{ 0, 0, 0 };

    const drop = lamp.pos.y - at.y;

    if (drop <= 0) return .{ 0, 0, 0 };

    const cone = std.math.pow(f32, 1 - far, 2.4) * (1 - smooth(7, 11, drop)) * smooth(0, 0.4, drop);
    const paint = models.groundAt(at.x, at.z) orelse return .{ 0, 0, 0 };
    const tone = 0.3 + 0.7 * (0.3 * @as(f32, @floatFromInt(paint[0])) + 0.59 * @as(f32, @floatFromInt(paint[1])) + 0.11 * @as(f32, @floatFromInt(paint[2]))) / 190;
    const v = cone * g.power * tone * casters.open(at, lamp.pos) * streaks.open(at);

    return .{ byte(v), byte(v * (0.36 + 0.14 * v)), byte(v * v * 0.08) };
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v * 255 + 0.5, 0, 255));
}
