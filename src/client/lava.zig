const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const fx = @import("guidedfx.zig");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const lavacrust = @import("lavacrust.zig");

const Vec3 = shared.math.Vec3;
const flow = shared.maps.battle_volcano.lava;
const smooth = shared.terrain.smooth;
const across = 7;
const spokes = 40;
const rings = 5;
const identity: rl.Matrix = .{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1 };

const Cone = struct { x: f32, y: f32, z: f32, wide: f32, rise: f32, from: f32, to: f32, tint: [3]f32, alpha: f32, life: f32, puffs: u8 };

const ash = 2;
const white = [3]f32{ 0.93, 0.95, 0.97 };
const smoke = [3]f32{ 0.36, 0.34, 0.34 };

const cones = [_]Cone{
    .{ .x = 284, .y = 1, .z = 916, .wide = if (assets.mobile) 13 else 17, .rise = if (assets.mobile) 31 else 24, .from = if (assets.mobile) 9 else 7, .to = if (assets.mobile) 23 else 19, .tint = white, .alpha = if (assets.mobile) 0.72 else 0.62, .life = if (assets.mobile) 9 else 11, .puffs = if (assets.mobile) 8 else 14 },
    .{ .x = 30, .y = 1, .z = 896, .wide = 10, .rise = 24, .from = 7, .to = 18, .tint = white, .alpha = 0.64, .life = 8, .puffs = 6 },
    .{ .x = flow.pool.x, .y = flow.pool.y + 6, .z = flow.pool.z, .wide = 15, .rise = 165, .from = 14, .to = 50, .tint = smoke, .alpha = 0.55, .life = 27, .puffs = 9 },
    .{ .x = -595, .y = 36.5, .z = -540, .wide = 2.4, .rise = 36, .from = 3, .to = 13, .tint = white, .alpha = 0.5, .life = 11, .puffs = 5 },
    .{ .x = -585, .y = 36.5, .z = -540, .wide = 2.4, .rise = 32, .from = 3, .to = 12, .tint = white, .alpha = 0.45, .life = 10, .puffs = 5 },
    .{ .x = -575, .y = 36.5, .z = -540, .wide = 2.4, .rise = 38, .from = 3, .to = 13, .tint = white, .alpha = 0.5, .life = 12, .puffs = 5 },
    .{ .x = -598.4, .y = 31.8, .z = -572, .wide = 1.6, .rise = 20, .from = 1.6, .to = 6, .tint = white, .alpha = 0.42, .life = 7, .puffs = 4 },
    .{ .x = 566, .y = 30, .z = 452, .wide = 5, .rise = 13, .from = 1.6, .to = 5.5, .tint = white, .alpha = 0.26, .life = 9, .puffs = 4 },
    .{ .x = 503, .y = 27, .z = 508, .wide = 5, .rise = 12, .from = 1.6, .to = 5, .tint = white, .alpha = 0.24, .life = 10, .puffs = 4 },
};

var body: ?rl.Mesh = null;

pub fn active() bool {
    return shared.terrain.current == .battle_volcano;
}

pub const sear_step: f32 = 0.5;
pub const sear_share: f32 = 0.16;
const landing_room: f32 = 10;

pub fn touches(at: shared.math.Vec3) bool {
    return active() and shared.maps.battle_volcano.lava.burning(at.x, at.y, at.z);
}

pub fn beside(x: f32, z: f32) bool {
    return active() and shared.maps.battle_volcano.lava.away(x, z) < landing_room;
}

pub fn under(x: f32, z: f32) bool {
    return active() and shared.maps.battle_volcano.lava.away(x, z) < 0;
}

pub fn closes(x: f32, z: f32) bool {
    return active() and shared.maps.battle_volcano.lava.away(x, z) < 1.5;
}

pub fn unload() void {
    if (!assets.mobile) lavacrust.unload();

    if (body) |m| {
        var gone = m;

        gone.indices = null;
        rl.UnloadMesh(gone);
    }

    body = null;
}

const Sheet = struct {
    v: std.ArrayList(f32) = .empty,
    n: std.ArrayList(f32) = .empty,
    t: std.ArrayList(f32) = .empty,
    c: std.ArrayList(u8) = .empty,
    i: std.ArrayList(u16) = .empty,

    const gpa = std.heap.c_allocator;

    fn point(s: *Sheet, at: Vec3, uv: [2]f32, core: f32, steep: f32) void {
        s.v.appendSlice(gpa, &.{ at.x, at.y, at.z }) catch @panic("lava");
        s.n.appendSlice(gpa, &.{ 0, 1, 0 }) catch @panic("lava");
        s.t.appendSlice(gpa, &uv) catch @panic("lava");
        s.c.appendSlice(gpa, &.{ byte(core), byte(steep), 0, 255 }) catch @panic("lava");
    }

    fn count(s: *const Sheet) u16 {
        return @intCast(s.v.items.len / 3);
    }

    fn face(s: *Sheet, corners: [3]u16) void {
        s.i.appendSlice(gpa, &corners) catch @panic("lava");
    }

    fn drop(s: *Sheet) void {
        inline for (.{ &s.v, &s.n, &s.t, &s.c, &s.i }) |list| list.deinit(gpa);
    }
};

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255);
}

fn ribbon(s: *Sheet, nodes: []const flow.Node) void {
    for (nodes, 0..) |p, k| {
        const a = nodes[k -| 1];
        const b = nodes[@min(k + 1, nodes.len - 1)];
        const run = @max(0.1, @sqrt((b.x - a.x) * (b.x - a.x) + (b.z - a.z) * (b.z - a.z)));
        const side = [2]f32{ -(b.z - a.z) / run, (b.x - a.x) / run };
        const steep = smooth(0.12, 0.62, (a.y - b.y) / run);
        const cooled = 0.3 + 0.7 * smooth(6, 78, nodes[nodes.len - 1].run - p.run);
        const first = s.count();
        const banks = lavacrust.margins(p.run);

        for (0..across) |j| {
            const u = @as(f32, @floatFromInt(j)) / (across - 1) * 2 - 1;
            const off = u * (p.wide + 1.4);
            const fringe = lavacrust.shoulder(banks, u);
            const displace = off + fringe[0];
            // Roll cooled banks up in uneven folds with the existing seven
            // vertices across each section. The flow and damage masks stay put.
            const ridge = (1 - @abs(3 * @abs(u) - 2)) * (1 - steep);
            const crust = @max(0, ridge) * (0.23 + 0.21 * @sin(1.27 * off + p.run * 0.58));

            s.point(.{ .x = p.x + side[0] * displace, .y = p.y + 0.5 * (1 - u * u) - 0.1 + crust + fringe[1], .z = p.z + side[1] * displace }, .{ off, p.run }, (1 - u * u) * cooled, steep);
        }

        if (k == 0 or (p.roofed and a.roofed)) continue;

        const before = first - across;

        for (0..across - 1) |j| {
            const n: u16 = @intCast(j);

            s.face(.{ before + n, first + n, first + n + 1 });
            s.face(.{ before + n, first + n + 1, before + n + 1 });
        }
    }
}

fn caldera(s: *Sheet) void {
    const middle = s.count();

    s.point(.{ .x = flow.pool.x, .y = flow.pool.y, .z = flow.pool.z }, .{ 0, 0 }, 1, 0.12);

    for (1..rings + 1) |k| {
        const reach = @as(f32, @floatFromInt(k)) / rings;

        for (0..spokes) |j| {
            const turn = @as(f32, @floatFromInt(j)) / spokes * std.math.tau;
            const x = @cos(turn) * reach * (flow.pool.r + 5);
            const z = @sin(turn) * reach * (flow.pool.r + 5);

            s.point(.{ .x = flow.pool.x + x, .y = flow.pool.y, .z = flow.pool.z + z }, .{ x, z }, (1 - reach) * 1.6, 0.12);
        }
    }

    for (0..spokes) |j| {
        const n: u16 = @intCast(j);
        const m: u16 = @intCast((j + 1) % spokes);

        s.face(.{ middle, middle + 1 + m, middle + 1 + n });

        for (0..rings - 1) |k| {
            const inner = middle + 1 + @as(u16, @intCast(k * spokes));
            const outer = inner + spokes;

            s.face(.{ inner + n, inner + m, outer + n });
            s.face(.{ inner + m, outer + m, outer + n });
        }
    }
}

fn build() rl.Mesh {
    var s: Sheet = .{};

    defer s.drop();

    for (&flow.arms) |*arm| ribbon(&s, arm.nodes());

    caldera(&s);

    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = s.count();
    m.triangleCount = @intCast(s.i.items.len / 3);
    m.vertices = s.v.items.ptr;
    m.normals = s.n.items.ptr;
    m.texcoords = s.t.items.ptr;
    m.colors = s.c.items.ptr;
    m.indices = s.i.items.ptr;
    rl.UploadMesh(&m, false);
    m.vertices = null;
    m.normals = null;
    m.texcoords = null;
    m.colors = null;
    m.indices = &held;

    return m;
}

var held: [1]u16 = .{0};

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!active() or r.phase == .shadow) return;

    if (!assets.mobile) {
        rlgl.rlDisableBackfaceCulling();
        lavacrust.draw(r, eye);
        rlgl.rlEnableBackfaceCulling();

        return;
    }

    if (body == null) body = build();

    rlgl.rlDisableBackfaceCulling();
    r.drawMolten(body.?, identity);
    rlgl.rlEnableBackfaceCulling();
}

fn strength(r: *const gfx.Renderer) f32 {
    return switch (r.environment.id) {
        .moonlight, .aurora, .galaxy => 0.5,
        .dawn, .golden_hour => 0.14,
        .rainy, .overcast => 0.09,
        .midday => 0.022,
    };
}

pub fn glow(r: *const gfx.Renderer, cam: rl.Camera3D, target: rl.RenderTexture2D) void {
    if (!active()) return;

    const full = strength(r);

    rl.BeginTextureMode(target);
    rl.BeginMode3D(cam);
    rlgl.rlDisableDepthTest();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetBlendFactorsSeparate(1, 1, 0, 1, 0x8006, 0x8006);
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_CUSTOM_SEPARATE);
    rlgl.rlSetTexture(rlgl.rlGetTextureIdDefault());
    rlgl.rlBegin(rlgl.RL_QUADS);

    var z: f32 = -330;

    while (z < 920) : (z += 6) {
        var x: f32 = -150;

        while (x < 340) : (x += 6) {
            const near = [4][2]f32{ .{ x, z }, .{ x, z + 6 }, .{ x + 6, z + 6 }, .{ x + 6, z } };
            var warm: [4]f32 = undefined;

            for (near, &warm) |p, *w| w.* = warmth(p[0], p[1]);

            if (warm[0] + warm[1] + warm[2] + warm[3] <= 0) continue;

            _ = rlgl.rlCheckRenderBatchLimit(4);

            for (near, warm) |p, w| {
                rlgl.rlColor4ub(byte(full * w), byte(full * 0.4 * w), 0, 255);
                rlgl.rlVertex3f(p[0], 0, p[1]);
            }
        }
    }

    rlgl.rlEnd();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rlgl.rlSetTexture(0);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthTest();
    rl.EndMode3D();
    rl.EndTextureMode();
}

fn warmth(x: f32, z: f32) f32 {
    const river = flow.at(x, z);
    const lake = @sqrt((x - flow.pool.x) * (x - flow.pool.x) + (z - flow.pool.z) * (z - flow.pool.z)) - flow.pool.r;
    const gap = @min(if (river.roofed) river.gap + 24 else river.gap, lake);
    const k = 1 - smooth(-4, 46, gap);

    return k * k;
}

fn steamOrigin(c: Cone, n: usize) Vec3 {
    // The first two vents follow the last exposed stretch of each arm.
    // The authored endpoints are submerged beyond the breaking water.
    if (n < flow.arms.len) {
        const nodes = flow.arms[n].nodes();
        var i = nodes.len;
        while (i > 0) {
            i -= 1;
            const node = nodes[i];
            if (node.y >= shared.maps.battle_volcano.sea_level) return .{ .x = node.x, .y = c.y, .z = node.z };
        }
    }
    return .{ .x = c.x, .y = c.y, .z = c.z };
}

pub fn steam(clock: f32) void {
    if (!active()) return;

    if (!assets.mobile) {
        column(clock);
        dust(clock);
    }

    for (cones, 0..) |c, n| {
        if (!assets.mobile and n == ash) continue;
        const origin = steamOrigin(c, n);
        const floor = if (n < flow.arms.len) shared.maps.battle_volcano.sea_level else fx.nowhere;

        for (0..c.puffs) |i| {
            const seed: f32 = @floatFromInt(n * 17 + i * 5);
            const turn = clock / c.life + @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(c.puffs));
            const k = turn - @floor(turn);
            const lap = seed + @floor(turn) * 3.7;
            const drift = c.rise * (if (n == ash) @as(f32, 0.98) else 0.42) * k * k;
            const at = Vec3{
                .x = origin.x + @sin(lap * 2.3) * c.wide * (0.5 + k * 0.5) + drift,
                .y = origin.y + c.rise * k * (1.25 - 0.25 * k),
                .z = origin.z + @cos(lap * 1.7) * c.wide * (0.5 + k * 0.5) + drift * 0.35,
            };
            const alpha = c.alpha * smooth(0, 0.14, k) * (1 - smooth(0.38, 1, k));

            fx.putOver(at, c.from + (c.to - c.from) * @sqrt(k), seed + k * 0.5, .{ c.tint[0], c.tint[1], c.tint[2], alpha }, @fromBackingInt(@as(u8, @intCast((n + i) % 4))), 0.85, floor);
        }
    }
}

const gusts = 11;

fn dust(clock: f32) void {
    for (0..gusts) |i| {
        const own: f32 = @floatFromInt(i);
        const turn = clock / 13 + own / @as(f32, gusts);
        const k = turn - @floor(turn);
        const lap = own * 3.1 + @floor(turn) * 5.3;
        const x = 362 + 46 * k + 9 * part(lap);
        const z = 236 + 12 * part(lap + 2) - 10 * k;
        const alpha = 0.26 * smooth(0, 0.2, k) * (1 - smooth(0.45, 1, k));

        fx.put(.{ .x = x, .y = shared.terrain.height(x, z) + 1.2 + 3.4 * k * part(lap + 4), .z = z }, 4 + 9 * @sqrt(k), .{}, lap + k * 0.4, .{ 0.74, 0.65, 0.54, alpha }, @fromBackingInt(@as(u8, @intCast(i % 4))), 0, 0.85, 0);
    }
}

const billows = 46;
const bombs = 46;

fn part(seed: f32) f32 {
    const v = @sin(seed * 12.9898) * 43758.547;

    return v - @floor(v);
}

fn column(clock: f32) void {
    const base = Vec3{ .x = flow.pool.x, .y = flow.pool.y + 6, .z = flow.pool.z };

    for (0..billows) |i| {
        const own: f32 = @floatFromInt(i);
        const turn = clock / 28 + own / billows;
        const k = turn - @floor(turn);
        const lap = own * 7.31 + @floor(turn) * 3.17;
        // A compact warm column bends downwind as the rising ash cools.
        // Older billows separate and disperse instead of merging overhead.
        const rise = 285 * k * (1.46 - 0.46 * k);
        const drift = k * (26 + 210 * k);
        const wide = 8 + 62 * k;
        const spin = lap * 2.4 + k * 1.6;
        const out = wide * (0.25 + 0.75 * part(lap));
        const lit = 1 - smooth(0.0, 0.13, k);
        const aged = smooth(0.1, 0.9, k);
        const facing = @cos(spin) * 0.62 + @sin(spin) * 0.35;
        const tone = 0.36 + 0.24 * aged + 0.11 * part(lap + 4.2) + 0.11 * facing * out / wide;
        const at = base.add(.{ .x = @cos(spin) * out + drift, .y = rise, .z = @sin(spin) * out + drift * 0.32 });
        const alpha = (0.21 + 0.16 * part(lap + 2.8)) * smooth(0, 0.046, k) * (1 - smooth(0.24, 0.98, k));

        fx.put(at, 10 + 66 * @sqrt(k), .{}, lap + k * 0.7, .{ tone + 0.22 * lit, tone * 0.98 + 0.07 * lit, tone, alpha }, @fromBackingInt(@as(u8, @intCast(i % 4))), 0, 0.6, 0);
    }

    for (0..bombs) |i| {
        const own: f32 = @floatFromInt(i);
        const life = 2.6 + 2.2 * part(own + 0.7);
        const turn = clock / life + part(own + 9.1);
        const t = (turn - @floor(turn)) * life;
        const lap = own * 5.7 + @floor(turn) * 2.9;
        const way = part(lap) * std.math.tau;
        const push = 3 + 10 * part(lap + 1.3);
        const up = 26 + 22 * part(lap + 2.9);
        const at = base.add(.{ .x = @cos(way) * push * (0.6 + t), .y = up * t - 9.8 * t * t - 6, .z = @sin(way) * push * (0.6 + t) });

        if (at.y < flow.pool.y - 1) continue;

        const speed = Vec3{ .x = @cos(way) * push, .y = up - 19.6 * t, .z = @sin(way) * push };

        fx.streak(at, speed.scale(0.035), 0.34 + 0.5 * part(lap + 5.1), .{ 1, 0.42, 0.10 }, 1);
    }
}
