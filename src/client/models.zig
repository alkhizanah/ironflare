const std = @import("std");
const memlog = @import("memlog.zig");
const rl = @import("raylib");
const mips = @import("mips.zig");
const assets = @import("assets.zig");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const palette = @import("palette.zig");
const track = @import("track.zig");
const bigground = @import("bigground.zig");
const neoncity = @import("neoncity.zig");
const matlib = @import("matlib.zig");
const raceside = @import("raceside.zig");
const gfx = @import("gfx.zig");
const bendsign = @import("bendsign.zig");
const settings = @import("settings.zig");
const hardware = @import("racehardware.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const map = shared.map;
const weapons = shared.weapons;
const Paint = map.Paint;
const Builder = mesh.Builder;
const Basis = mesh.Basis;
pub const race_asphalt_lift: f32 = 0.065;

pub const Chunk = struct {
    hi: rl.Mesh,
    lo: rl.Mesh,
    hi_bounds: rl.BoundingBox,
    lo_bounds: rl.BoundingBox,
    things: [6]rl.Mesh = undefined,
    things_bounds: [6]rl.BoundingBox = undefined,
    painted: [6]bool = @splat(false),
    roadside: [6]bool = @splat(false),
    logged: [6]bool = @splat(false),
    things_n: usize = 0,
    road_surface: bool = false,
    wet: bool = true,
    outside_study: bool = false,
    whole: bool = false,
    cx: f32,
    cz: f32,
    r: f32,
};

// Rows across complete, fine-resolution terrain patches, in draw order.
const RidgeSections = [2][5][29]f32;
pub var ridge_sections: [512]RidgeSections = undefined;

pub var chunks: []Chunk = &.{};
pub var hi_focus: ?[3]f32 = null;

pub const Scenery = struct {
    world: rl.Mesh,
    backdrop: rl.Mesh,
    sky: rl.Mesh,
};

pub fn buildScenery() Scenery {
    buildBlobs();

    if (shared.maps.current() != null) buildChunks();

    return sceneryFinish();
}

const ChunkCrew = struct {
    next: std.atomic.Value(usize) = .init(0),
    ready: []std.atomic.Value(bool),

    fn work(crew: *ChunkCrew) void {
        @import("jobs.zig").background();
        mesh.hold_uploads = true;

        defer {
            mesh.hold_uploads = false;
            mesh.releaseScratch();
        }

        while (true) {
            const i = crew.next.fetchAdd(1, .monotonic);

            if (i >= pending.len) return;

            pending[i] = chunkAt(i / pending_n, i % pending_n);
            crew.ready[i].store(true, .release);
        }
    }
};

fn buildChunks() void {
    if (!chunksBegin()) return;

    if (buildChunksTogether()) return;

    while (true) {
        assets.pace();

        if (!chunksStep()) break;
    }
}

fn buildChunksTogether() bool {
    const cpus = std.Thread.getCpuCount() catch 1;

    if (!@import("jobs.zig").enabled or cpus < 2) return false;

    const gpa = std.heap.page_allocator;
    const ready = gpa.alloc(std.atomic.Value(bool), pending.len) catch return false;

    defer gpa.free(ready);

    for (ready) |*flag| flag.* = .init(false);

    for (0..17) |i| {
        for (0..17) |j| {
            const x = (@as(f32, @floatFromInt(i)) / 8 - 1) * shared.terrain.half * 0.99;
            const z = (@as(f32, @floatFromInt(j)) / 8 - 1) * shared.terrain.half * 0.99;

            _ = groundColor(x, z);
        }
    }

    var crew: ChunkCrew = .{ .ready = ready };
    var hands: [8]std.Thread = undefined;
    var hired: usize = 0;

    for (0..@min(cpus, hands.len)) |_| {
        hands[hired] = std.Thread.spawn(.{}, ChunkCrew.work, .{&crew}) catch break;
        hired += 1;
    }

    if (hired == 0) return false;

    while (pending_next < pending.len) {
        if (!ready[pending_next].load(.acquire)) {
            assets.pace();
            rl.WaitTime(0.0005);

            continue;
        }

        const chunk = &pending[pending_next];

        mesh.uploadHeld(&chunk.hi);
        mesh.uploadHeld(&chunk.lo);

        for (chunk.things[0..chunk.things_n]) |*thing| mesh.uploadHeld(thing);

        pending_next += 1;
        assets.pace();
    }

    for (hands[0..hired]) |hand| hand.join();

    chunks = pending;
    pending = &.{};

    return true;
}

const GroundPoint = struct {
    x: f32 = 0,
    z: f32 = 0,
    e: f32 = 0,
    round: u32 = 0,
    normal: Vec3 = .{},
    color: palette.Rgb = .{ 0, 0, 0 },
    corner: Vec3 = .{},
};

threadlocal var known_points: [2048]GroundPoint = @splat(.{});
threadlocal var known_round: u32 = 1;

fn pointAt(x: f32, z: f32, e: f32) GroundPoint {
    const hash = (@as(u32, @bitCast(x)) *% 0x9e3779b1) ^ (@as(u32, @bitCast(z)) *% 0x85ebca77) ^ (@as(u32, @bitCast(e)) *% 0xc2b2ae3d);
    const known = &known_points[(hash ^ (hash >> 15)) >> 5 & (known_points.len - 1)];

    if (known.round != known_round or known.x != x or known.z != z or known.e != e) {
        known.* = .{
            .x = x,
            .z = z,
            .e = e,
            .round = known_round,
            .normal = smoothNormal(x, z, e),
            .color = smoothCorner(x, z),
            .corner = terrainCorner(x, z),
        };
    }

    return known.*;
}

pub fn sceneryBegin() bool {
    buildBlobs();

    return shared.maps.current() != null and chunksBegin();
}

pub fn sceneryFinish() Scenery {
    return .{ .world = buildWorld(), .backdrop = buildBackdrop(), .sky = buildSky() };
}

pub fn dropScenery(s: Scenery) void {
    rl.UnloadMesh(s.world);
    rl.UnloadMesh(s.backdrop);
    rl.UnloadMesh(s.sky);
    dropMap();
}

pub fn dropModels(m: Models) void {
    const info = @typeInfo(Models).@"struct";

    inline for (info.field_names, info.field_types) |name, T| {
        const v = @field(m, name);

        if (T == rl.Mesh) rl.UnloadMesh(v) else for (v) |x| rl.UnloadMesh(x);
    }

    dropMap();
}

pub fn dropMap() void {
    const gpa = std.heap.page_allocator;

    track.unload();
    bigground.unload();
    neoncity.unload();
    @import("skyline.zig").deinit();

    for (chunks) |c| {
        rl.UnloadMesh(c.hi);
        rl.UnloadMesh(c.lo);

        for (c.things[0..c.things_n]) |t| rl.UnloadMesh(t);
    }

    gpa.free(chunks);
    chunks = &.{};
    covering = null;

    for (extra[0..extra_n]) |e| rl.UnloadMesh(e);

    extra_n = 0;
    gpa.free(blob);
    blob = &.{};
    blob_n = 0;

    if (ground_map) |t| rl.UnloadTexture(t);

    ground_map = null;
    gpa.free(ground_pixels);
    ground_pixels = &.{};
    ground_n = 0;
}

pub const Models = struct {
    world: rl.Mesh,
    backdrop: rl.Mesh,
    clouds: rl.Mesh,
    guns: [weapons.count]rl.Mesh,
    bands: [5]rl.Mesh,
    beams: [5]rl.Mesh,
    drone_body: rl.Mesh,
    drone_rotor: rl.Mesh,
    rocket: rl.Mesh,
    rocket_motor: rl.Mesh,
    grenade: rl.Mesh,
    orb: rl.Mesh,
    blast: rl.Mesh,
    sky: rl.Mesh,
    sleeve: rl.Mesh,
    block_sleeve: rl.Mesh,
    block_glove: rl.Mesh,
    cuff: rl.Mesh,
    glove: rl.Mesh,

    pub fn build() Models {
        var models: Models = undefined;

        buildBlobs();
        assets.pace();
        memlog.at("blobs");

        if (shared.maps.current() != null or shared.terrain.current == .conquest or shared.terrain.current == .valley or shared.terrain.current == .facility) buildChunks();

        assets.pace();
        memlog.at("chunks");
        models.world = buildWorld();
        memlog.at("world mesh");
        assets.pace();
        models.backdrop = buildBackdrop();
        assets.pace();
        models.clouds = buildClouds();
        assets.pace();

        memlog.at("clouds");

        for (&models.guns, weapons.specs) |*g, s| {
            g.* = buildGun(s);
        }

        memlog.at("gun meshes");

        for (&models.bands, &models.beams, palette.rarity_paint) |*band, *beam, p| {
            band.* = buildBand(p);
            beam.* = buildBeam(p);
        }

        models.drone_body = buildDroneBody();
        models.drone_rotor = buildDroneRotor();
        models.rocket = buildRocket();
        models.rocket_motor = buildRocketMotor();
        models.grenade = buildGrenade();
        models.orb = buildOrb(.orange, 255);
        models.blast = buildOrb(.yellow, 200);
        models.sky = buildSky();
        models.sleeve = buildLimb(.glove, 14);
        models.cuff = buildLimb(.glove, 14);
        models.glove = buildGlove();
        models.block_sleeve = buildLimb(.olive, 4);
        models.block_glove = buildBlockGlove();

        return models;
    }
};

fn shade(base: [3]f32, k: f32) palette.Rgb {
    return .{ @intFromFloat(@min(255, base[0] * k)), @intFromFloat(@min(255, base[1] * k)), @intFromFloat(@min(255, base[2] * k)) };
}

fn conquestColor(x: f32, z: f32) palette.Rgb {
    const t = shared.terrain;
    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const h = t.height(x, z);
    const vary = 0.96 + t.fbm(x * 0.08, z * 0.08) * 0.08;
    const light = vary + n.x * 0.02 - n.z * 0.015;
    const rd = t.roadDistance(x, z);
    const patch = t.fbm(x * 0.03 + 17, z * 0.03 - 4);
    const od = t.oasisDistance(x, z);
    var c: [3]f32 = mix3(.{ 138, 135, 89 }, .{ 147, 144, 96 }, t.smooth(0.25, 0.42, patch));

    c = mix3(c, .{ 153, 155, 106 }, t.smooth(0.6, 0.76, patch));
    c = mix3(c, .{ 143, 143, 97 }, t.districtMask(x, z) * 0.7);
    c = mix3(c, .{ 132, 131, 90 }, (1 - t.smooth(8, 18, t.riverDistance(x, z))) * 0.6);
    c = mix3(c, .{ 129, 120, 79 }, t.smooth(0.2, 0.4, slope));
    c = mix3(c, .{ 141, 135, 92 }, t.smooth(14, 30, h) * 0.6);
    c = mix3(c, .{ 123, 120, 80 }, (1 - t.smooth(t.road_half - 1, t.road_half + 5, rd)) * 0.7);
    c = mix3(c, .{ 125, 120, 65 }, 1 - t.smooth(16, 24, od));

    if (od < 13 and h > water_level - 0.2) c = .{ 86, 120, 51 };

    return shade(c, light);
}

var blob: []f32 = &.{};
var blob_n: usize = 0;

fn blobAt(x: f32, z: f32) f32 {
    if (blob_n == 0) return 0;

    const fx = x + shared.terrain.half;
    const fz = z + shared.terrain.half;

    if (fx < 0 or fz < 0) return 0;

    const i: usize = @intFromFloat(fx);
    const j: usize = @intFromFloat(fz);

    if (i >= blob_n or j >= blob_n) return 0;

    return blob[j * blob_n + i];
}

fn splat(x: f32, z: f32, r: f32, strength: f32) void {
    const t = shared.terrain;
    const x0: i32 = @intFromFloat(@floor(x + t.half - r));
    const x1: i32 = @intFromFloat(@ceil(x + t.half + r));
    const z0: i32 = @intFromFloat(@floor(z + t.half - r));
    const z1: i32 = @intFromFloat(@ceil(z + t.half + r));
    var j = @max(z0, 0);

    while (j <= @min(z1, @as(i32, @intCast(blob_n)) - 1)) : (j += 1) {
        var i = @max(x0, 0);

        while (i <= @min(x1, @as(i32, @intCast(blob_n)) - 1)) : (i += 1) {
            const cx = @as(f32, @floatFromInt(i)) + 0.5 - t.half;
            const cz = @as(f32, @floatFromInt(j)) + 0.5 - t.half;
            const d = @sqrt((cx - x) * (cx - x) + (cz - z) * (cz - z)) / r;

            if (d >= 1) continue;

            const k: usize = @intCast(j * @as(i32, @intCast(blob_n)) + i);

            blob[k] = @max(blob[k], (1 - d) * (1 - d) * strength);
        }
    }
}

fn buildBlobs() void {
    const t = shared.terrain;

    if (t.current != .valley and t.current != .islands and shared.maps.current() == null) return;
    if (bigground.active()) return;

    blob_n = @intFromFloat(@ceil(t.half * 2));
    blob = std.heap.page_allocator.alloc(f32, blob_n * blob_n) catch {
        blob_n = 0;

        return;
    };
    @memset(blob, 0);

    for (shared.world.placements) |pl| {
        const name = shared.props.name(pl.kind);

        if (std.mem.startsWith(u8, name, "iv_ridge") or std.mem.startsWith(u8, name, "iv_range") or std.mem.startsWith(u8, name, "iv_under") or std.mem.startsWith(u8, name, "iv_cloud") or std.mem.startsWith(u8, name, "iv_waterfall") or std.mem.startsWith(u8, name, "grass")) continue;

        const info = shared.props.info(pl.kind);
        const ext = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale;
        const r = std.math.clamp(ext * 0.62, 0.9, 12);
        const strength: f32 = if (info.group == .tree) 0.55 else 0.45;

        if (@abs(pl.pos.y - t.height(pl.pos.x, pl.pos.z)) > 3) continue;

        splat(pl.pos.x, pl.pos.z, r, strength);
        if (t.current == .forest_race and info.group == .tree) {
            // Neighboring crown footprints overlap beneath each actual stand.
            splat(pl.pos.x + ext * 0.12, pl.pos.z - ext * 0.18, r * 2.0, 0.85);
        }
    }

    // Race vegetation is mostly render-only. Ground it in the same contact
    // field as the collidable props, once before the terrain bake.
    if (t.current == .forest_race or t.current == .desert_race) {
        for (shared.world.scenery) |pl| {
            const info = shared.props.info(pl.kind);
            const tree = info.group == .tree;
            if (!tree and info.group != .bush and info.group != .ground and !info.foliage) continue;

            const span = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale;
            const radius = std.math.clamp(span * 0.72, 1.1, 9);
            splat(pl.pos.x, pl.pos.z, radius, if (tree) 0.77 else 0.53);
        }
    }

    for (shared.world.vehicle_spots) |v| splat(v.pos.x, v.pos.z, 3.2, 0.5);
}

fn grounded(c: palette.Rgb, x: f32, z: f32, tri: u32) palette.Rgb {
    _ = tri;
    const k = 1 - 0.42 * blobAt(x, z);
    var out: palette.Rgb = undefined;

    for (0..3) |i| out[i] = @intFromFloat(@min(255, @as(f32, @floatFromInt(c[i])) * k));

    return out;
}

fn faceMix(a: palette.Rgb, c: palette.Rgb, e: palette.Rgb) palette.Rgb {
    var out: palette.Rgb = undefined;

    for (0..3) |i| {
        const sum = @as(u32, a[i]) + c[i] + e[i];

        out[i] = @intCast(sum / 3);
    }

    return out;
}

fn smoothNormal(x: f32, z: f32, e: f32) Vec3 {
    const t = shared.terrain;
    const dx = t.height(x + e, z) - t.height(x - e, z);
    const dz = t.height(x, z + e) - t.height(x, z - e);

    return (Vec3{ .x = -dx, .y = 2 * e, .z = -dz }).normalize();
}

fn smoothCorner(x: f32, z: f32) palette.Rgb {
    return grounded(groundColor(x, z), x, z, 0);
}

fn smoothTerrain() bool {
    if (shared.maps.current() != null) return true;

    return switch (shared.terrain.current) {
        .desert, .valley, .islands, .conquest, .facility => true,
        else => false,
    };
}

fn openSea(x: f32, z: f32, cell: f32) bool {
    const t = shared.terrain;

    const s = t.sea() orelse return false;

    return s.open and t.offshore(x + cell * 0.5, z + cell * 0.5) > cell * 0.75 + 3;
}

fn shoreByte(x: f32, z: f32) u8 {
    const t = shared.terrain;
    const s = t.sea() orelse return 255;
    // Share one channel between dry shoreline distance and submerged
    // thickness. The offshore cut has no visible substrate to blend with.
    const distance = s.offshore(x, z);
    const depth = if (distance > 0) @max(0, s.level - t.height(x, z)) else 0;
    const off = if (distance <= 0) distance else 4 * depth + if (s.open) 10 * t.smooth(0.5, 3.0, distance) else 0;
    const code = if (off < 6) (off + 4) * 0.08 else 0.8 + (off - 6) / 110;

    return @intFromFloat(std.math.clamp(code, 0, 1) * 255 + 0.5);
}

fn terrainCorner(x: f32, z: f32) Vec3 {
    const t = shared.terrain;
    const bed = if (t.current == .desert_race)
        0.10 * (1 - t.smooth(8.6, 11.0, t.roadDistance(x, z)))
    else
        0;

    return vec(x, t.height(x, z) - bed, z);
}

fn terrainCell(b: *Builder, x: f32, z: f32, cell: f32) void {
    const t = shared.terrain;

    if (openSea(x, z, cell)) return;

    if (smoothTerrain()) {
        const e = @max(cell * 0.8, 1.2);
        const a = pointAt(x, z, e);
        const d = pointAt(x + cell, z, e);
        const g = pointAt(x, z + cell, e);
        const f = pointAt(x + cell, z + cell, e);
        const low = t.void_floor + 1;
        const skip_low = t.current == .islands or t.current == .valley;

        if (!skip_low or (a.corner.y > low and g.corner.y > low and f.corner.y > low)) b.smoothTri(.{ a.corner, g.corner, f.corner }, .{ a.normal, g.normal, f.normal }, .{ a.color, g.color, f.color });

        if (!skip_low or (a.corner.y > low and f.corner.y > low and d.corner.y > low)) b.smoothTri(.{ a.corner, f.corner, d.corner }, .{ a.normal, f.normal, d.normal }, .{ a.color, f.color, d.color });

        return;
    }

    const p00 = terrainCorner(x, z);
    const p10 = terrainCorner(x + cell, z);
    const p01 = terrainCorner(x, z + cell);
    const p11 = terrainCorner(x + cell, z + cell);

    if (t.current == .islands or t.current == .valley) {
        const low = t.void_floor + 1;
        const c00 = groundColor(x, z);
        const c10 = groundColor(x + cell, z);
        const c01 = groundColor(x, z + cell);
        const c11 = groundColor(x + cell, z + cell);

        if (p00.y > low and p01.y > low and p11.y > low) {
            b.style = .{ .color = grounded(faceMix(c00, c01, c11), x + cell * 0.3, z + cell * 0.7, 0) };
            b.flat(p00, p01, p11, .{ .y = 1 });
        }

        if (p00.y > low and p11.y > low and p10.y > low) {
            b.style = .{ .color = grounded(faceMix(c00, c11, c10), x + cell * 0.7, z + cell * 0.3, 1) };
            b.flat(p00, p11, p10, .{ .y = 1 });
        }

        return;
    }

    b.style = .{ .color = groundColor(x + cell * 0.3, z + cell * 0.7) };
    b.flat(p00, p01, p11, .{ .y = 1 });
    b.style = .{ .color = groundColor(x + cell * 0.7, z + cell * 0.3) };
    b.flat(p00, p11, p10, .{ .y = 1 });
}

fn skirt(b: *Builder, a: Vec3, c: Vec3, out: Vec3) void {
    if (shared.terrain.current == .islands and @min(a.y, c.y) < shared.terrain.void_floor + 1) return;

    b.style = .{ .color = groundColor((a.x + c.x) / 2, (a.z + c.z) / 2) };
    b.quad(a, c, c.sub(.{ .y = 6 }), a.sub(.{ .y = 6 }), out);
}

var pending: []Chunk = &.{};
var pending_n: usize = 0;
var pending_next: usize = 0;

fn chunksBegin() bool {
    raceside.prepare();
    @import("ridgeline.zig").survey();
    if (shared.maps.current()) |d| {
        if (d.route) |route| measureRaceRoad(route);
        if (d.scan) {
            track.load(@tagName(shared.terrain.current));

            return false;
        }
    }

    if (bigground.active()) {
        bigground.load();

        return false;
    }

    if (neoncity.active()) {
        neoncity.load();

        return false;
    }

    if (shared.terrain.current == .neon_race) @import("skyline.zig").init();

    const t = shared.terrain;
    const per: f32 = t.facet * 28;

    pending_n = @intFromFloat(@ceil(t.half * 2 / per));
    pending = std.heap.page_allocator.alloc(Chunk, pending_n * pending_n) catch return false;
    pending_next = 0;
    water_level = t.rawHeight(t.oasis[0] + 12, t.oasis[1]) - 0.6;

    return true;
}

pub fn chunksStep() bool {
    if (pending_next < pending.len) {
        pending[pending_next] = chunkAt(pending_next / pending_n, pending_next % pending_n);
        pending_next += 1;
    }

    if (pending_next < pending.len) return true;

    chunks = pending;
    pending = &.{};

    return false;
}

pub fn chunksCancel() void {
    for (pending[0..pending_next]) |c| {
        rl.UnloadMesh(c.hi);
        rl.UnloadMesh(c.lo);

        for (c.things[0..c.things_n]) |m| rl.UnloadMesh(m);
    }

    std.heap.page_allocator.free(pending);
    pending = &.{};
    pending_next = 0;
}

const Crags = struct {
    const most = 4;
    x0: f32,
    z0: f32,
    parts: usize,
    side: usize,
    lift: []f32,

    fn over(x0: f32, z0: f32) ?Crags {
        const t = shared.terrain;

        if (t.current != .alpine) return null;

        const detail = @import("propart.zig").nearDetail();

        if (assets.mobile or @max(@abs(x0 + 14 * t.facet), @abs(z0 + 14 * t.facet)) + 14 * t.facet < t.play * 0.64) return null;

        const parts: usize = if (detail > 1) most else 2;
        const side = 28 * parts + 3;
        const lift = std.heap.page_allocator.alloc(f32, side * side) catch return null;
        const step = t.facet / @as(f32, @floatFromInt(parts));

        for (0..side) |i| {
            for (0..side) |j| {
                const x = x0 + (@as(f32, @floatFromInt(i)) - 1) * step;
                const z = z0 + (@as(f32, @floatFromInt(j)) - 1) * step;

                lift[i * side + j] = shared.maps.alpine.crag(x, z);
            }
        }

        return .{ .x0 = x0, .z0 = z0, .parts = parts, .side = side, .lift = lift };
    }

    fn cell(c: *const Crags, b: *Builder, x: f32, z: f32) bool {
        const f = shared.terrain.facet;
        const n = c.parts;
        const row0 = @as(usize, @intFromFloat(@round((x - c.x0) / f))) * n + 1;
        const col0 = @as(usize, @intFromFloat(@round((z - c.z0) / f))) * n + 1;
        var most_lift: f32 = 0;

        for (0..n + 1) |i| {
            for (0..n + 1) |j| most_lift = @max(most_lift, @abs(c.lift[(row0 + i) * c.side + col0 + j]));
        }

        if (most_lift < 0.0001) return false;

        const e = @max(f * 0.8, 1.2);
        const corner = [4]GroundPoint{ pointAt(x, z, e), pointAt(x, z + f, e), pointAt(x + f, z + f, e), pointAt(x + f, z, e) };
        const step = f / @as(f32, @floatFromInt(n));
        var grid: [(most + 1) * (most + 1)]GroundPoint = undefined;

        for (0..n + 1) |i| {
            for (0..n + 1) |j| {
                const u = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n));
                const v = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(n));
                const k = (row0 + i) * c.side + col0 + j;
                const w = if (v >= u) [4]f32{ 1 - v, v - u, u, 0 } else [4]f32{ 1 - u, 0, v, u - v };
                var normal: Vec3 = .{};
                var y = c.lift[k];

                for (corner, w) |p, share| {
                    normal = normal.add(p.normal.scale(share));
                    y += p.corner.y * share;
                }

                const tilt = vec(c.lift[k - c.side] - c.lift[k + c.side], 0, c.lift[k - 1] - c.lift[k + 1]).scale(0.5 / step);

                grid[i * (most + 1) + j] = .{
                    .corner = vec(x + u * f, y, z + v * f),
                    .normal = normal.add(tilt.scale(normal.y)).normalize(),
                    .color = if (u + v < 1) corner[0].color else corner[2].color,
                };
            }
        }

        for (0..n) |i| {
            for (0..n) |j| {
                const k = i * (most + 1) + j;
                const a = grid[k];
                const d = grid[k + 1];
                const g = grid[k + most + 2];
                const h = grid[k + most + 1];

                if (@abs(a.corner.y - g.corner.y) <= @abs(d.corner.y - h.corner.y)) {
                    emit(b, a, d, g);
                    emit(b, a, g, h);
                } else {
                    emit(b, a, d, h);
                    emit(b, d, g, h);
                }
            }
        }

        return true;
    }

    fn raised(c: *const Crags, x: f32, z: f32) GroundPoint {
        const f = shared.terrain.facet;
        const row = @as(usize, @intFromFloat(@round((x - c.x0) / f))) * c.parts + 1;
        const col = @as(usize, @intFromFloat(@round((z - c.z0) / f))) * c.parts + 1;
        const k = row * c.side + col;
        const step = f / @as(f32, @floatFromInt(c.parts));
        const tilt = vec(c.lift[k - c.side] - c.lift[k + c.side], 0, c.lift[k - 1] - c.lift[k + 1]).scale(0.5 / step);
        var p = pointAt(x, z, @max(f * 0.8, 1.2));

        p.corner.y += c.lift[k];
        p.normal = p.normal.add(tilt.scale(p.normal.y)).normalize();

        return p;
    }

    fn far(c: *const Crags, b: *Builder, x: f32, z: f32, size: f32) void {
        const f = shared.terrain.facet;
        var cx = x;

        while (cx < x + size - 0.01) : (cx += f) {
            var cz = z;

            while (cz < z + size - 0.01) : (cz += f) {
                const a = c.raised(cx, cz);
                const g = c.raised(cx, cz + f);
                const d = c.raised(cx + f, cz);
                const h = c.raised(cx + f, cz + f);

                if (@abs(a.corner.y - h.corner.y) <= @abs(g.corner.y - d.corner.y)) {
                    emit(b, a, g, h);
                    emit(b, a, h, d);
                } else {
                    emit(b, a, g, d);
                    emit(b, g, h, d);
                }
            }
        }
    }

    fn hem(c: *const Crags, b: *Builder, x1: f32, z1: f32) void {
        const f = shared.terrain.facet;
        var x = c.x0;

        while (x < x1 - 0.01) : (x += f) {
            skirt(b, c.raised(x, c.z0).corner, c.raised(x + f, c.z0).corner, .{ .z = -1 });
            skirt(b, c.raised(x, z1).corner, c.raised(x + f, z1).corner, .{ .z = 1 });
        }

        var z = c.z0;

        while (z < z1 - 0.01) : (z += f) {
            skirt(b, c.raised(c.x0, z).corner, c.raised(c.x0, z + f).corner, .{ .x = -1 });
            skirt(b, c.raised(x1, z).corner, c.raised(x1, z + f).corner, .{ .x = 1 });
        }
    }

    fn emit(b: *Builder, a: GroundPoint, d: GroundPoint, f: GroundPoint) void {
        b.smoothTri(.{ a.corner, d.corner, f.corner }, .{ a.normal, d.normal, f.normal }, .{ a.color, d.color, f.color });
    }
};

fn chunkAt(ci: usize, cj: usize) Chunk {
    const t = shared.terrain;

    known_round +%= 1;

    const per: f32 = t.facet * 28;
    const x0 = -t.half + @as(f32, @floatFromInt(ci)) * per;
    const z0 = -t.half + @as(f32, @floatFromInt(cj)) * per;
    const x1 = @min(x0 + per, t.half);
    const z1 = @min(z0 + per, t.half);
    const road = if (shared.maps.current()) |d| d.route else null;
    const keep_hi = if (hi_focus) |f| @sqrt((f[0] - (x0 + x1) / 2) * (f[0] - (x0 + x1) / 2) + (f[1] - (z0 + z1) / 2) * (f[1] - (z0 + z1) / 2)) < f[2] + per * 0.72 else if (road != null and t.half > 300) t.roadDistance((x0 + x1) / 2, (z0 + z1) / 2) < per * 0.72 + 90 else true;
    var b: Builder = .{};
    var crags = Crags.over(x0, z0);
    defer if (crags) |c| std.heap.page_allocator.free(c.lift);
    var x = x0;

    while (keep_hi and x < x1 - 0.01) : (x += t.facet) {
        var z = z0;

        while (z < z1 - 0.01) : (z += t.facet) {
            if (crags) |*c| {
                if (c.cell(&b, x, z)) continue;
            }

            if (!underHangar(x, z, t.facet) and !underRaceway(x, z, t.facet)) terrainCell(&b, x, z, t.facet);
        }
    }

    const hi_bounds = b.bounds();
    const hi: rl.Mesh = if (keep_hi) b.finishIndexed() else std.mem.zeroes(rl.Mesh);
    var lb: Builder = .{};
    const id = ci * pending_n + cj;
    var whole = false;
    if (assets.mobile and t.current == .forest_race and t.facet == 3 and id < ridge_sections.len and hi.triangleCount > 0) {
        whole = true;
        for (0..5) |k| for (0..29) |j| {
            const a: f32 = @floatFromInt(21 * k);
            const across: f32 = @floatFromInt(3 * j);
            ridge_sections[id][0][k][j] = terrainCorner(x0 + a, z0 + across).y;
            ridge_sections[id][1][k][j] = terrainCorner(x0 + across, z0 + a).y;
        };
    }
    const coarse = t.facet * 4;
    const steep: ?*const Crags = if (assets.mobile) null else if (crags) |*c| c else null;

    x = x0;

    while (x < x1 - 0.01) : (x += coarse) {
        var z = z0;

        while (z < z1 - 0.01) : (z += coarse) {
            const step = @min(coarse, @min(x1 - x, z1 - z));

            if (steep) |c| {
                c.far(&lb, x, z, step);
            } else if (road != null and t.roadDistance(x + step / 2, z + step / 2) < step * 0.72 + 10) {
                var cx = x;
                while (cx < x + step - 0.01) : (cx += t.facet) {
                    var cz = z;
                    while (cz < z + step - 0.01) : (cz += t.facet) terrainCell(&lb, cx, cz, t.facet);
                }
            } else if (!underHangar(x, z, coarse)) terrainCell(&lb, x, z, step);
        }
    }

    if (steep) |c| c.hem(&lb, x1, z1);

    x = x0;

    while (steep == null and x < x1 - 0.01) : (x += coarse) {
        const xe = @min(x + coarse, x1);

        skirt(&lb, terrainCorner(x, z0), terrainCorner(xe, z0), .{ .z = -1 });
        skirt(&lb, terrainCorner(x, z1), terrainCorner(xe, z1), .{ .z = 1 });
    }

    var z = z0;

    while (steep == null and z < z1 - 0.01) : (z += coarse) {
        const ze = @min(z + coarse, z1);

        skirt(&lb, terrainCorner(x0, z), terrainCorner(x0, ze), .{ .x = -1 });
        skirt(&lb, terrainCorner(x1, z), terrainCorner(x1, ze), .{ .x = 1 });
    }

    const lo_bounds = lb.bounds();
    var ch: Chunk = .{
        .hi = hi,
        .lo = lb.finishIndexed(),
        .hi_bounds = hi_bounds,
        .lo_bounds = lo_bounds,
        .cx = (x0 + x1) / 2,
        .cz = (z0 + z1) / 2,
        .r = per * 0.72 + if (road != null) @as(f32, 10) else 0,
        .whole = whole,
    };

    if (t.current == .desert_race) {
        ch.outside_study = true;
    }

    if (t.sea()) |sea| {
        ch.wet = false;

        var wx = x0;

        while (wx <= x1 and !ch.wet) : (wx += t.facet * 2) {
            var wz = z0;

            while (wz <= z1 and !ch.wet) : (wz += t.facet * 2) {
                if (sea.offshore(wx, wz) > -3) ch.wet = true;
            }
        }
    }

    buildThings(&ch, x0, z0, x1, z1);

    return ch;
}

fn buildThings(ch: *Chunk, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const t = shared.terrain;
    const road = if (shared.maps.current()) |d| d.route else null;
    var sb: Builder = .{};

    if (road) |route| {
        if (t.current == .desert_race or t.current == .forest_race or t.current == .neon_race) {
            raceRoad(&sb, route, x0, z0, x1, z1, .surface);
            if (sb.count != 0) {
                finishChunkPiece(ch, &sb);
                ch.road_surface = true;
            }
            raceRoad(&sb, route, x0, z0, x1, z1, .details);
        } else raceRoad(&sb, route, x0, z0, x1, z1, .all);
    }

    // Only markings sample the ground through the paint. Keep those
    // triangles together so the rest can use the simpler surface program.
    const separate_paint = assets.mobile and t.current == .japan;
    for (0..if (separate_paint) @as(usize, 2) else 1) |pass| {
        const paint = pass == 1;
        for (shared.world.structures, 0..) |st, i| {
            const cx = (st.min.x + st.max.x) / 2;
            const cz = (st.min.z + st.max.z) / 2;

            if (cx < x0 or cx >= x1 or cz < z0 or cz >= z1) continue;

            if (indoor(cx, cz)) continue;

            if (separate_paint and (decoLayer(st, st.max.sub(st.min)) == 13) != paint) continue;

            if ((sb.full() or (sb.count > 0 and railed(st))) and ch.things_n < ch.things.len - 1) {
                finishChunkPiece(ch, &sb);
            }

            if (sharpMap() and outreaches(st)) continue;

            if (paint) ch.painted[ch.things_n] = true;

            const left = uncovered(st);

            for (left.parts[0..left.n]) |piece| chunkPiece(&sb, i, piece);
        }

        if (sb.count > 0 and (paint or !separate_paint or ch.things_n < ch.things.len - 1)) {
            finishChunkPiece(ch, &sb);
        }
    }
}

pub const Cover = struct { at: Vec3, along: Vec3, across: Vec3, wide: f32, long: f32 };

var covering: ?Cover = null;

const Left = struct { parts: [2]shared.world.Structure = undefined, n: usize = 0 };

fn flatPaint(st: shared.world.Structure) bool {
    return switch (st.tone) {
        .marking, .paint_line, .scuff, .f_stain, .f_line => true,
        else => false,
    };
}

fn uncovered(st: shared.world.Structure) Left {
    return if (covering) |c| cutPaint(c, st) else all(st);
}

fn all(st: shared.world.Structure) Left {
    var left: Left = .{ .n = 1 };

    left.parts[0] = st;

    return left;
}

fn cutPaint(c: Cover, st: shared.world.Structure) Left {
    if (!flatPaint(st)) return all(st);

    const mid = st.min.add(st.max).scale(0.5);
    const half = st.max.sub(st.min).scale(0.5);

    if (@abs(mid.y - c.at.y) > 1.5) return all(st);

    const by_x = half.x > half.z;
    const long = if (by_x) half.x else half.z;
    const thin = if (by_x) half.z else half.x;
    const from = mid.sub(c.at);
    var t0 = -long;
    var t1 = long;

    for ([_]Vec3{ c.across, c.along }, [_]f32{ c.wide, c.long }) |axis, reach| {
        const start = from.x * axis.x + from.z * axis.z;
        const step = if (by_x) axis.x else axis.z;
        const room = reach + thin * @abs(if (by_x) axis.z else axis.x);

        if (@abs(step) < 0.001) {
            if (@abs(start) > room) return all(st);

            continue;
        }

        const a = (-room - start) / step;
        const b = (room - start) / step;

        t0 = @max(t0, @min(a, b));
        t1 = @min(t1, @max(a, b));
    }

    if (t0 >= t1) return all(st);

    var left: Left = .{};

    for ([_][2]f32{ .{ -long, t0 }, .{ t1, long } }) |span| {
        if (span[1] - span[0] < 0.05) continue;

        var piece = st;

        if (by_x) {
            piece.min.x = mid.x + span[0];
            piece.max.x = mid.x + span[1];
        } else {
            piece.min.z = mid.z + span[0];
            piece.max.z = mid.z + span[1];
        }

        left.parts[left.n] = piece;
        left.n += 1;
    }

    return left;
}

pub fn covered() bool {
    return covering != null;
}

pub fn coverPaint(next: ?Cover) void {
    const was = covering;

    covering = next;

    if (chunks.len == 0) return;
    if (shared.maps.current()) |d| if (d.route != null) return;

    const t = shared.terrain;
    const per: f32 = t.facet * 28;
    const n: usize = @intFromFloat(@ceil(t.half * 2 / per));

    if (chunks.len != n * n) return;

    var stale: [1024]bool = @splat(false);

    for (shared.world.structures) |st| {
        const touched = for ([_]?Cover{ was, next }) |c| {
            const k = cutPaint(c orelse continue, st);

            if (k.n != 1 or k.parts[0].min.distance(st.min) + k.parts[0].max.distance(st.max) > 0.001) break true;
        } else false;

        if (!touched) continue;

        const i: usize = @intFromFloat(std.math.clamp(@floor(((st.min.x + st.max.x) / 2 + t.half) / per), 0, @as(f32, @floatFromInt(n - 1))));
        const j: usize = @intFromFloat(std.math.clamp(@floor(((st.min.z + st.max.z) / 2 + t.half) / per), 0, @as(f32, @floatFromInt(n - 1))));

        if (i * n + j < stale.len) stale[i * n + j] = true;
    }

    for (chunks, 0..) |*c, id| {
        if (id >= stale.len or !stale[id]) continue;

        for (c.things[0..c.things_n]) |m| rl.UnloadMesh(m);

        c.things_n = 0;
        c.painted = @splat(false);

        const x0 = -t.half + @as(f32, @floatFromInt(id / n)) * per;
        const z0 = -t.half + @as(f32, @floatFromInt(id % n)) * per;

        buildThings(c, x0, z0, @min(x0 + per, t.half), @min(z0 + per, t.half));
    }
}

test "street paint stops at the edge of the court" {
    const c: Cover = .{ .at = .{}, .along = .{ .z = 1 }, .across = .{ .x = 1 }, .wide = 4, .long = 7 };
    const inside = cutPaint(c, .{ .min = vec(-0.2, 0, -1.5), .max = vec(0.2, 0.04, 1.5), .tone = .marking });
    const through = cutPaint(c, .{ .min = vec(-20, 0, 1), .max = vec(20, 0.04, 1.2), .tone = .marking });
    const beside = cutPaint(c, .{ .min = vec(6, 0, -9), .max = vec(6.2, 0.04, 9), .tone = .marking });
    const crate = cutPaint(c, .{ .min = vec(-0.2, 0, -1.5), .max = vec(0.2, 0.04, 1.5), .tone = .wood });

    try std.testing.expectEqual(@as(usize, 0), inside.n);
    try std.testing.expectEqual(@as(usize, 2), through.n);
    try std.testing.expectApproxEqAbs(@as(f32, -4), through.parts[0].max.x, 0.001);
    try std.testing.expectApproxEqAbs(@as(f32, 4), through.parts[1].min.x, 0.001);
    try std.testing.expectEqual(@as(usize, 1), beside.n);
    try std.testing.expectEqual(@as(usize, 1), crate.n);
}

fn finishChunkPiece(chunk: *Chunk, builder: *Builder) void {
    const slot = chunk.things_n;
    chunk.things_bounds[slot] = builder.bounds();
    if (assets.mobile and (shared.terrain.current == .forest_race or shared.terrain.current == .desert_race or shared.terrain.current == .neon_race)) {
        chunk.roadside[slot] = builder.roadsideLayers() and !(shared.terrain.current == .neon_race and builder.logged());
    }

    if (assets.mobile and gfx.combatMap()) chunk.logged[slot] = builder.logged();

    // Share identical vertices without changing UV seams or triangle order.
    // On the A21s this also helped Forest Camp's roads over a complete race.
    const indexed = assets.mobile and (gfx.combatMap() or shared.terrain.current == .forest_race or shared.terrain.current == .neon_race);
    chunk.things[slot] = if (indexed) builder.finishIndexed() else builder.finish();
    chunk.things_n += 1;
}

const RaceRoadFrame = struct {
    sample: shared.maps.api.RouteSample,
    right: Vec3,

    fn at(route: *const shared.maps.api.Route, index: usize) RaceRoadFrame {
        const samples = route.samples;
        const prev = samples[(index + samples.len - 1) % samples.len];
        const next = samples[(index + 1) % samples.len];

        return .{ .sample = samples[index], .right = vec(next.z - prev.z, 0, prev.x - next.x).normalize() };
    }

    // Paint has to follow the actual triangle edge across the deck. The
    // terrain can be a few centimetres above or below that chord on a bank.
    fn painted(frame: RaceRoadFrame, offset: f32, lift: f32) Vec3 {
        const width = @min(frame.sample.left, frame.sample.right);
        if (@abs(offset) >= width) return frame.point(offset, lift);
        const split = shared.terrain.current == .desert_race;
        const lo = if (split and offset >= 0) 0 else -width;
        const hi = if (split and offset < 0) 0 else width;
        const from = frame.point(lo, lift);
        return from.add(frame.point(hi, lift).sub(from).scale((offset - lo) / (hi - lo)));
    }

    pub fn point(frame: RaceRoadFrame, offset: f32, lift: f32) Vec3 {
        const t = shared.terrain;
        const x = frame.sample.x + frame.right.x * offset;
        const z = frame.sample.z + frame.right.z * offset;
        // Keep the paved deck on its centreline grade where the riverbank cuts down beside it.
        const river_straight = t.current == .forest_race and frame.sample.zone == .open;
        const on_deck = offset <= frame.sample.right + 1.56 and offset >= -frame.sample.left - 1.56;
        const y = if (river_straight and on_deck) t.height(frame.sample.x, frame.sample.z) else t.height(x, z);

        return vec(x, y + lift, z);
    }
};

fn roadNormal(p: Vec3) Vec3 {
    const t = shared.terrain;
    const radius: f32 = 2;
    return vec(t.height(p.x - radius, p.z) - t.height(p.x + radius, p.z), 2 * radius, t.height(p.x, p.z - radius) - t.height(p.x, p.z + radius)).normalize();
}

fn raceStrip(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, lo: f32, hi: f32, lift: f32) void {
    const p0 = a.point(lo, lift);
    const p1 = next.point(lo, lift);
    const p2 = next.point(hi, lift);
    const p3 = a.point(hi, lift);
    const n0 = roadNormal(p0);
    const n1 = roadNormal(p1);
    const n2 = roadNormal(p2);
    const n3 = roadNormal(p3);
    const up: Vec3 = .{ .y = 1 };

    b.tri(p0, p1, p2, n0, n1, n2, up);
    b.tri(p0, p2, p3, n0, n2, n3, up);
}

fn raceCharcoal(p: Vec3, edge: bool) palette.Rgb {
    const t = shared.terrain;
    const wear = t.fbm(p.x * 0.055, p.z * 0.055);
    const patch = t.fbm(p.x * 0.021 + 11, p.z * 0.026 - 9);
    const tone: [3]f32 = switch (t.current) {
        .desert_race => if (shared.maps.forest_race.noon) .{ 36.5, 36.4, 36.3 } else if (shared.maps.forest_race.dusk) .{ 46, 45.4, 45 } else if (shared.maps.forest_race.dawn) .{ 49, 48.4, 48 } else .{ 62, 61, 60 },
        .forest_race => if (shared.maps.forest_race.noon) .{ 29.4, 29.4, 29.2 } else if (shared.maps.forest_race.dusk) .{ 45, 45, 47 } else if (shared.maps.forest_race.dawn) .{ 39.5, 39.5, 42 } else if (shared.maps.desert.rain) .{ 45, 45, 46 } else .{ 33, 33, 34 },
        .neon_race => .{ 38, 41, 47 },
        else => .{ 84, 82, 84 },
    };

    const along = t.fbm(p.x * 0.009 - 31, p.z * 0.011 + 17);
    const relaid = t.smooth(0.56, 0.6, along) * (1 - t.smooth(0.74, 0.78, along));
    const bleached = t.smooth(0.3, 0.46, 1 - along);

    const resurfacing: f32 = if (t.current == .desert_race) 0.12 else 0.155;
    const mottle: f32 = if (t.current == .desert_race and shared.maps.forest_race.noon) 0.30 else 0.2;

    const gain = 1 - mottle + wear * mottle + patch * mottle + bleached * 0.02 - relaid * resurfacing;
    if (t.current == .desert_race and shared.maps.forest_race.noon and edge) {
        // Drift from the exposed sand onto the outer lanes. Leave the
        // resurfaced strips and centre seam in the original asphalt.
        const dust = (1 - relaid) * t.smooth(0.29, 0.67, patch * 0.6 + wear * 0.4);
        return shade(mix3(tone, .{ 43, 39, 35 }, dust), gain);
    }
    return shade(tone, gain);
}

fn raceAsphalt(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, lo: f32, hi: f32, width: f32, road_uv: ?[2]f32, dim: [2]f32, lamp: [2]f32) void {
    const points = [4]Vec3{ a.point(lo, race_asphalt_lift), next.point(lo, race_asphalt_lift), next.point(hi, race_asphalt_lift), a.point(hi, race_asphalt_lift) };
    var colors: [4]palette.Rgb = undefined;
    var normals: [4]Vec3 = undefined;

    for (points, &colors, &normals, [4]f32{ dim[0], dim[1], dim[1], dim[0] }, [4]f32{ lamp[0], lamp[1], lamp[1], lamp[0] }, [4]f32{ lo, lo, hi, hi }) |p, *color, *normal, k, glow, offset| {
        color.* = raceCharcoal(p, @abs(offset) == width);
        if (k != 1) color.* = shade(.{ @floatFromInt(color[0]), @floatFromInt(color[1]), @floatFromInt(color[2]) }, k);
        if (shared.terrain.current == .neon_race) {
            // Green carries the charcoal value, red and blue the two light sources.
            color[0] = @intFromFloat(128 + 127 * glow);
            color[2] = @import("skyline.zig").arcadeSpill(p);
        } else if (glow > 0) color.* = galleryTone(@floatFromInt(color[1]), gallery_light.road * glow);
        normal.* = roadNormal(p);
    }

    if (road_uv) |along| {
        const left_uv = (lo / width + 1) * 0.5;
        const right_uv = (hi / width + 1) * 0.5;
        const from = [2]f32{ left_uv, along[0] };
        const to = [2]f32{ left_uv, along[1] };
        const across_to = [2]f32{ right_uv, along[1] };
        const across_from = [2]f32{ right_uv, along[0] };
        b.style = .{ .layer = switch (shared.terrain.current) {
            .forest_race, .desert_race, .neon_race => matlib.highway_asphalt_layer,
            else => matlib.road_wear_layer,
        } };
        b.smoothUvTri(.{ points[0], points[1], points[2] }, .{ normals[0], normals[1], normals[2] }, .{ colors[0], colors[1], colors[2] }, .{ from, to, across_to });
        b.smoothUvTri(.{ points[0], points[2], points[3] }, .{ normals[0], normals[2], normals[3] }, .{ colors[0], colors[2], colors[3] }, .{ from, across_to, across_from });
    } else {
        b.style = .{ .layer = matlib.asphalt_layer };
        b.smoothTri(.{ points[0], points[1], points[2] }, .{ normals[0], normals[1], normals[2] }, .{ colors[0], colors[1], colors[2] });
        b.smoothTri(.{ points[0], points[2], points[3] }, .{ normals[0], normals[2], normals[3] }, .{ colors[0], colors[2], colors[3] });
    }
}

const RaceSign = struct {
    center: Vec3,
    across: Vec3,

    fn facing(center: Vec3, outward: Vec3) RaceSign {
        return .{ .center = center, .across = vec(outward.z, 0, -outward.x) };
    }

    fn point(s: RaceSign, x: f32, y: f32) Vec3 {
        return s.center.add(s.across.scale(x)).add(.{ .y = y });
    }

    fn normal(s: RaceSign) Vec3 {
        return vec(-s.across.z, 0, s.across.x);
    }

    fn raised(s: RaceSign, distance: f32) RaceSign {
        return .{ .center = s.center.add(s.normal().scale(distance)), .across = s.across };
    }

    fn rect(s: RaceSign, b: *Builder, x: f32, y: f32, w: f32, h: f32) void {
        b.quad(s.point(x, y), s.point(x + w, y), s.point(x + w, y + h), s.point(x, y + h), s.normal());
    }

    fn stroke(s: RaceSign, b: *Builder, x: f32, y: f32, dx: f32, dy: f32, weight: f32) void {
        const k = weight * 0.5 / @sqrt(dx * dx + dy * dy);
        const ex = dx * k;
        const ey = dy * k;
        b.quad(s.point(x - ex - ey, y - ey + ex), s.point(x - ex + ey, y - ey - ex), s.point(x + dx + ex + ey, y + dy + ey - ex), s.point(x + dx + ex - ey, y + dy + ey + ex), s.normal());
    }
};

// A bound stack exposes its tread and open rim. Omit the bottom and internal sidewalls.
fn forestTires(b: *Builder, base: Vec3) void {
    const radius: f32 = 0.48;
    for (0..8) |i| {
        const angle = std.math.tau * @as(f32, @floatFromInt(i)) / 8;
        const end = angle + std.math.tau / 8.0;
        const n = vec(@cos(angle), 0, @sin(angle));
        const m = vec(@cos(end), 0, @sin(end));
        const p = base.add(n.scale(radius));
        const q = base.add(m.scale(radius));
        const seam = vec(0, 0.25, 0);
        const up = vec(0, 0.49, 0);
        b.style = .{ .color = .{ 50, 52, 48 }, .layer = 3 };
        b.quad(p, q, q.add(seam), p.add(seam), n);
        b.style = .{ .color = .{ 40, 43, 42 }, .layer = 3 };
        b.quad(p.add(seam), q.add(seam), q.add(up), p.add(up), n);
        b.style = .{ .color = .{ 63, 64, 57 }, .layer = 15 };
        b.quad(p.add(up), q.add(up), base.add(m.scale(radius * 0.53)).add(up), base.add(n.scale(radius * 0.53)).add(up), .{ .y = 1 });
    }
}

fn forestGantry(b: *Builder, a: RaceRoadFrame, width: f32) void {
    const forward = vec(-a.right.z, 0, a.right.x);
    const basis: Basis = .{ .x = a.right, .y = .{ .y = 1 }, .z = forward };
    const end = width + 1.46;
    const top = a.point(0, 4.98);
    for ([_]f32{ -1, 1 }) |side| {
        const base = a.point(side * end, -0.36);
        const height = top.y + 0.62 - base.y;
        b.style = .{ .color = .{ 38, 40, 43 }, .layer = 3 };
        b.box(base.add(.{ .y = height * 0.5 }), basis, vec(0.45, height * 0.5, 0.46));
        b.style = .{ .color = .{ 88, 87, 78 }, .layer = 13 };
        b.box(base.add(.{ .y = 0.43 }), basis, vec(0.55, 0.47, 0.62));
        for ([_]f32{ -0.51, 0.51 }) |along| {
            forestTires(b, a.point(side * (end - 0.66), 0.068).add(forward.scale(along)));
        }
        const blade = RaceSign.facing(base.add(.{ .y = height * 0.52 }).sub(forward.scale(0.475)), forward.neg());
        b.style = .{ .color = .{ 210, 201, 172 }, .layer = 15 };
        blade.rect(b, -0.32, -1.41, 0.64, 2.82);
        b.style = .{ .color = .{ 178, 64, 35 } };
        for (0..3) |i| blade.raised(0.012).stroke(b, -0.19, 0.87 - @as(f32, @floatFromInt(i)) * 0.38, 0.37, 0.24, 0.14);
    }
    b.style = .{ .color = .{ 30, 32, 36 }, .layer = 15 };
    b.box(top, basis, vec(end + 0.46, 0.65, 0.42));
    b.style = .{ .color = .{ 24, 32, 31 }, .layer = 15 };
    b.box(top.add(.{ .y = -0.85 }), basis, vec(0.91, 0.20, 0.25));
    b.style = .{ .color = .{ 98, 43, 36 }, .layer = 10 };
    const lamps = RaceSign.facing(top.add(.{ .y = -0.86 }).sub(forward.scale(0.26)), forward.neg());
    for (0..5) |i| lamps.rect(b, -0.79 + @as(f32, @floatFromInt(i)) * 0.33, -0.10, 0.22, 0.20);
}

fn forestBend(route: *const shared.maps.api.Route, i: usize) bool {
    return shared.maps.forest_race.dress.bend(@as(f32, @floatFromInt(i)) * route.spacing);
}

fn raceVerge(b: *Builder, a: RaceRoadFrame, shoulder: f32, i: usize) void {
    const t = shared.terrain;
    const side: f32 = if (shoulder < 0) -1 else 1;
    const variation = t.fbm(a.sample.x * 0.27, a.sample.z * 0.31);
    const at = a.point(shoulder + side * (0.52 + variation * 1.55), -0.06);
    if (at.y < 0 or t.normal(at.x, at.z).y < 0.57) return;

    const forward = vec(-a.right.z, 0, a.right.x);
    if (variation < 0.30 or i % 7 == 4) return;
    const cover = t.fbm(at.x * 0.16 + 17, at.z * 0.15 - 9);
    const root = shade(mix3(.{ 35, 41, 23 }, .{ 62, 68, 35 }, cover), 1);
    const tip = shade(mix3(.{ 105, 125, 68 }, .{ 174, 155, 99 }, cover), 1);
    b.style = .{ .layer = 32 };
    for ([_]f32{ -1.0, -0.62, -0.26, 0.15, 0.52, 0.89 }, 0..) |spread, blade| {
        const direction = a.right.scale(side).add(forward.scale(spread + (variation - 0.5) * 0.9)).normalize();
        const start = at.add(forward.scale(spread * (0.48 + cover * 0.45))).add(a.right.scale(side * @abs(spread) * 0.32));
        const base = vec(start.x, t.height(start.x, start.z) - 0.035, start.z);
        const width = vec(-direction.z, 0, direction.x).scale(0.024 + cover * 0.035);
        const reach = [_]f32{ 0.48, 0.93, 0.73, 1.0, 0.56, 0.81 };
        const height = (0.29 + cover * 0.34) * reach[blade];
        const peak = base.add(direction.scale(height * (0.15 + variation * 0.41 + @abs(spread) * 0.63))).add(.{ .y = height });
        const normal = t.normal(base.x, base.z);
        b.smoothTri(.{ base.sub(width), base.add(width), peak }, .{ normal, normal, normal }, .{ root, root, tip });
    }
}

fn forestMarker(b: *Builder, a: RaceRoadFrame, shoulder: f32) void {
    const side: f32 = if (shoulder < 0) -1 else 1;
    const forward = vec(-a.right.z, 0, a.right.x);
    const foot = a.point(shoulder + side * 0.22, 0);
    hardware.reflector(b, foot, forward, a.right.scale(-side), true, if (side < 0) .{ 183, 53, 22 } else .{ 210, 114, 24 });
}

fn raceRockCut(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, shoulder: f32, end: usize) void {
    const side: f32 = if (shoulder < 0) -1 else 1;
    const depth = shoulder + side * 2.8;
    const p = a.point(depth, -0.38);
    const q = next.point(depth, -0.38);
    const ph = std.math.clamp((a.point(depth + side * 3, 0).y - p.y) * 0.72, 0.09, 1.38);
    const qh = std.math.clamp((next.point(depth + side * 3, 0).y - q.y) * 0.72, 0.09, 1.38);
    const taper = @as(f32, @floatFromInt(end)) / 6;
    const t = shared.terrain;
    // Give both ends a shared fracture profile so neighbouring strips meet.
    const pf = t.fbm(p.x * 0.14, p.z * 0.16);
    const qf = t.fbm(q.x * 0.14, q.z * 0.16);
    const up = p.add(.{ .y = ph * taper * (0.74 + pf * 0.81) }).add(a.right.scale(side * pf * 0.64));
    const uq = q.add(.{ .y = qh * taper * (0.74 + qf * 0.81) }).add(next.right.scale(side * qf * 0.64));
    const retreat = a.right.scale(side * 0.52);
    const low = shade(mix3(.{ 32, 34, 31 }, .{ 73, 80, 75 }, pf), 1);
    const high = shade(mix3(.{ 98, 109, 111 }, .{ 142, 138, 116 }, t.fbm(q.x * 0.22, q.z * 0.19)), 1);
    const normal = a.right.scale(-side);
    b.style = .{ .layer = 24 };
    if (settings.map_detail != 0) {
        const ledge = p.add(up.sub(p).scale(0.38 + pf * 0.28)).add(normal.scale(0.13));
        const nose = q.add(uq.sub(q).scale(0.38 + qf * 0.28)).add(next.right.scale(-side * 0.13));
        const shadow = shade(.{ 56, 54, 48 }, 0.75 + pf * 0.47);
        b.shadedQuad(.{ p, q, nose, ledge }, @splat(normal), .{ low, low, shadow, shadow }, normal);
        b.flatBlend(.{ ledge, nose, uq }, .{ low, high, high }, normal);
        b.flatBlend(.{ ledge, uq, up }, .{ low, high, high }, normal);
    } else {
        b.flatBlend(.{ p, q, uq }, .{ low, low, high }, normal);
        b.flatBlend(.{ p, uq, up }, .{ low, high, high }, normal);
    }
    b.style = .{ .color = high, .layer = 31 };
    b.quad(up, uq, uq.add(retreat), up.add(retreat), .{ .y = 1 });
}

fn raceFlag(b: *Builder, a: RaceRoadFrame, offset: f32) void {
    const side: f32 = if (offset < 0) -1 else 1;
    const forward = vec(-a.right.z, 0, a.right.x);
    const face = RaceSign.facing(a.point(offset, 0), forward.neg().sub(a.right.scale(side * 0.42)).normalize());
    b.style = .{ .color = .{ 121, 128, 119 }, .layer = 3 };
    face.rect(b, -0.035, -0.15, 0.07, 4.1);
    b.style = .{ .color = .{ 196, 52, 40 }, .layer = 7 };
    face.rect(b, 0.03, 2.56, 0.94, 1.36);
}

// Run each folded steel beam across two road samples. Its open channel and post flange are
// visible at driving height and leave a gap below the rail for the lake and valley views.
fn forestRail(b: *Builder, route: *const shared.maps.api.Route, i: usize, a: RaceRoadFrame, shoulder: f32) void {
    if (i % 2 != 0) return;
    const samples = route.samples;
    const index = @min(i + 2, samples.len) % samples.len;
    const next = RaceRoadFrame.at(route, index);
    const side: f32 = if (shoulder < 0) -1 else 1;
    const normal = a.right.scale(-side);
    const lo = a.point(shoulder, 0.51);
    const hi = next.point(shoulder, 0.51);
    const paddock = a.sample.zone == .town;
    const wall = a.sample.zone == .cut;
    const painted = paddock and ((i / 6 + @intFromBool(side > 0)) % 3 != 0);

    if (painted or wall) {
        const up = vec(0, if (painted) 0.74 else 0.65, 0);
        const base = vec(0, -0.47, 0);
        b.style = .{ .color = if (painted) .{ 128, 127, 122 } else .{ 116, 114, 106 }, .layer = 5 };
        b.quad(lo.add(base), hi.add(base), hi.add(base).add(up), lo.add(base).add(up), normal);
        return;
    }

    const timber = a.sample.zone == .yard;
    const joined = !timber and i % 4 == 0 and forestSteelRun(route, i, shoulder);

    if (!timber and i % 4 == 2 and forestSteelRun(route, i - 2, shoulder)) return;

    const last = if (joined) RaceRoadFrame.at(route, (i + 4) % samples.len) else next;

    if (raceside.rich()) return;

    if (timber) forestTimber(b, a, next, shoulder, normal) else forestSteel(b, a, last, shoulder, normal);
    if (i % 4 == 0) forestPost(b, a, shoulder, normal, timber);
}

pub fn forestRailItems(route: *const shared.maps.api.Route, i: usize, side: f32) void {
    const samples = route.samples;
    const sample = samples[i];

    if (i % 2 != 0 or sample.zone == .cut) return;
    if (sample.zone == .town and (i / 6 + @intFromBool(side > 0)) % 3 != 0) return;
    if (forestZoneReach(route, i, .cut, 16) >= forest_gallery) return;

    const a = RaceRoadFrame.at(route, i);
    const shoulder = side * (@min(sample.left, sample.right) + 1.55);
    const timber = sample.zone == .yard or @import("racewoods.zig").shaded(@as(f32, @floatFromInt(i & ~@as(usize, 1))) * route.spacing, side);
    const joined = !timber and i % 4 == 0 and forestSteelRun(route, i, shoulder);

    if (!timber and i % 4 == 2 and forestSteelRun(route, i - 2, shoulder)) return;

    const last = RaceRoadFrame.at(route, @min(i + @as(usize, if (joined) 4 else 2), samples.len) % samples.len);
    const from = a.point(shoulder, 0);
    const to = last.point(shoulder, 0);
    const run = to.sub(from);
    const inward = vec(-run.z, 0, run.x).normalize().scale(side);
    const foot: ?Vec3 = if (i % 4 == 0) from else null;

    if (side > 0) raceside.rail(from, to, inward, timber, foot) else raceside.rail(to, from, inward, timber, foot);
}

fn forestSteelRun(route: *const shared.maps.api.Route, i: usize, shoulder: f32) bool {
    const samples = route.samples;

    if (i + 4 >= samples.len) return false;

    for (samples[i .. i + 5]) |sample| {
        if (sample.zone == .town or sample.zone == .cut or sample.zone == .yard) return false;
    }

    const from = RaceRoadFrame.at(route, i).point(shoulder, 0);
    const middle = RaceRoadFrame.at(route, i + 2).point(shoulder, 0);
    const to = RaceRoadFrame.at(route, i + 4).point(shoulder, 0);

    return from.add(to).scale(0.5).sub(middle).length() < 0.16;
}

fn railTone(c: [3]f32) palette.Rgb {
    return shade(c, if (shared.maps.forest_race.noon) 1 else 1.22);
}

fn forestSteel(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, shoulder: f32, normal: Vec3) void {
    const far = next.right.scale(if (shoulder < 0) 1 else -1);
    const rows = [5][2]f32{ .{ 0.46, 0.015 }, .{ 0.545, 0.095 }, .{ 0.625, 0.010 }, .{ 0.705, 0.095 }, .{ 0.79, 0.015 } };
    const tones = [4][2][3]f32{
        .{ .{ 62, 64, 65 }, .{ 94, 97, 98 } },
        .{ .{ 136, 140, 140 }, .{ 84, 87, 88 } },
        .{ .{ 58, 60, 61 }, .{ 100, 103, 104 } },
        .{ .{ 131, 136, 138 }, .{ 109, 113, 115 } },
    };

    b.style = .{ .layer = 15 };

    for (tones, rows[0..4], rows[1..5]) |tone, low, high| {
        const tilt = vec(0, if (high[1] > low[1]) -0.7 else 0.9, 0);
        const n = normal.add(tilt).normalize();
        const m = far.add(tilt).normalize();
        const foot = railTone(tone[0]);
        const head = railTone(tone[1]);

        b.shadedQuad(.{
            a.point(shoulder, low[0]).add(normal.scale(low[1])),
            next.point(shoulder, low[0]).add(far.scale(low[1])),
            next.point(shoulder, high[0]).add(far.scale(high[1])),
            a.point(shoulder, high[0]).add(normal.scale(high[1])),
        }, .{ n, m, m, n }, .{ foot, foot, head, head }, normal);
    }
}

fn forestTimber(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, shoulder: f32, normal: Vec3) void {
    const far = next.right.scale(if (shoulder < 0) 1 else -1);
    const p = a.point(shoulder, 0.47).add(normal.scale(0.07));
    const q = next.point(shoulder, 0.47).add(far.scale(0.07));
    const tall = vec(0, 0.29, 0);
    const low = railTone(.{ 44, 33, 23 });
    const high = railTone(.{ 92, 71, 49 });

    b.style = .{ .layer = 11 };
    b.flatBlend(.{ p, q, q.add(tall) }, .{ low, low, high }, normal);
    b.flatBlend(.{ p, q.add(tall), p.add(tall) }, .{ low, high, high }, normal);
    b.style.color = railTone(.{ 104, 85, 63 });
    b.quad(p.add(tall), q.add(tall), q.add(tall).sub(far.scale(0.15)), p.add(tall).sub(normal.scale(0.15)), .{ .y = 1 });
}

fn forestPost(b: *Builder, a: RaceRoadFrame, shoulder: f32, normal: Vec3, timber: bool) void {
    const foot_at = a.point(shoulder, -0.08);
    const front = vec(-a.right.z, 0, a.right.x).scale(0.095);
    const height = vec(0, 0.78, 0);
    const foot = railTone(if (timber) .{ 40, 33, 25 } else .{ 34, 34, 31 });
    const head = railTone(if (timber) .{ 74, 56, 39 } else .{ 62, 65, 66 });
    const back = foot_at.add(front).sub(normal.scale(0.15));

    b.style = .{ .layer = if (timber) 11 else 15 };
    b.flatBlend(.{ foot_at.sub(front), foot_at.add(front), foot_at.add(front).add(height) }, .{ foot, foot, head }, normal);
    b.flatBlend(.{ foot_at.sub(front), foot_at.add(front).add(height), foot_at.sub(front).add(height) }, .{ foot, head, head }, normal);
    b.flatBlend(.{ foot_at.add(front), back, back.add(height) }, .{ foot, foot, head }, front);
    b.flatBlend(.{ foot_at.add(front), back.add(height), foot_at.add(front).add(height) }, .{ foot, head, head }, front);

    if (timber or (shared.terrain.current == .desert_race and settings.map_detail == 0)) return;

    const plate = foot_at.add(.{ .y = 0.705 }).add(normal.scale(0.037));
    const wide = front.scale(1.64);
    const tall = vec(0, 0.022, 0);
    b.style.color = railTone(.{ 43, 46, 45 });
    b.quad(plate.sub(wide).sub(tall), plate.add(wide).sub(tall), plate.add(wide).add(tall), plate.sub(wide).add(tall), normal);
    if (settings.map_detail == 0) return;
    const cap = foot_at.add(height);
    b.style.color = railTone(.{ 95, 98, 97 });
    b.quad(cap.sub(front), cap.add(front), cap.add(front).sub(normal.scale(0.15)), cap.sub(front).sub(normal.scale(0.15)), .{ .y = 1 });
    if (settings.map_detail < 2) return;
    for ([_]f32{ -1, 1 }) |end| {
        hardware.stud(b, plate.add(wide.scale(end * 0.67)), front.scale(0.22), tall, normal);
    }
}

fn frontierRail(b: *Builder, route: *const shared.maps.api.Route, i: usize, a: RaceRoadFrame, shoulder: f32, side: f32) void {
    // One folded section between driven posts. Keep the short pieces at
    // the ends of the run so neither the rail nor a post straddles a joint.
    const count = route.samples.len;
    const previous = route.samples[(i + count - 1) % count];
    if (i % 4 != 0 and previous.zone == a.sample.zone) return;
    var span: usize = 1;
    while (span < 4 - i % 4 and route.samples[(i + span) % count].zone == a.sample.zone) : (span += 1) {}
    const next = RaceRoadFrame.at(route, (i + span) % count);
    const normal = a.right.scale(-side);
    forestSteel(b, a, next, shoulder, normal);
    forestPost(b, a, shoulder, normal, false);

    if (i % 24 == 0 or (settings.map_detail > 0 and i % 12 == 0)) {
        const inward = a.right.scale(-side);
        const tab = RaceSign.facing(a.point(shoulder, 0).add(inward.scale(0.105)), inward);
        b.style = .{ .color = if (side < 0) .{ 214, 148, 50 } else .{ 224, 222, 208 }, .layer = 15 };
        tab.rect(b, -0.05, 0.56, 0.10, 0.11);
    }
}

fn forestZoneReach(route: *const shared.maps.api.Route, i: usize, zone: shared.maps.api.Zone, reach: usize) usize {
    const samples = route.samples;
    if (samples[i].zone != zone) return 0;

    for (1..reach + 1) |step| {
        if (samples[(i + step) % samples.len].zone != zone or samples[(i + samples.len - step) % samples.len].zone != zone) return step;
    }

    return reach;
}

fn forestCourse(b: *Builder, route: *const shared.maps.api.Route, i: usize, a: RaceRoadFrame, next: RaceRoadFrame, width: f32) void {
    _ = next;
    switch (i) {
        5, 23 => raceFlag(b, a, -(width + 5)),
        14, 30 => raceFlag(b, a, width + 5),
        else => {},
    }

    if (forestZoneReach(route, i, .cut, 16) >= forest_gallery) forestGallery(b, route, i, a, width);

    if (a.sample.zone == .yard and i % 11 == 3 and forestZoneReach(route, i, .yard, 5) >= 5) forestLogDeck(b, a, width + 8.5, i);
    if (a.sample.zone == .yard and i % 11 == 8 and forestZoneReach(route, i, .yard, 5) >= 5) forestLogDeck(b, a, -(width + 9.5), i);
}

const forest_gallery: usize = 8;
const gallery_roof: f32 = 6.4;

const gallery_light = struct {
    const road: f32 = 0.24;
    const wall: f32 = 0.36;
    const roof: f32 = 0.24;
};

fn galleryGlow(route: *const shared.maps.api.Route, i: usize) f32 {
    const reach = forestZoneReach(route, i, .cut, 16);
    if (reach <= forest_gallery) return 0;

    const inside = std.math.clamp(@as(f32, @floatFromInt(reach - forest_gallery)) / 3, 0, 1);
    const falloff = [6]f32{ 0.7, 1, 1, 0.7, 0.42, 0.42 };

    return inside * falloff[i % 6];
}

fn forestGridLift(route: *const shared.maps.api.Route, i: usize) f32 {
    const from_line: f32 = @floatFromInt(@min(i, route.samples.len - i));

    return 1 + 0.3 * (1 - shared.terrain.smooth(24, 40, from_line));
}

fn galleryTone(grey: f32, light: f32) palette.Rgb {
    const tone: u8 = @intFromFloat(grey);

    return .{ @intFromFloat(@min(255, grey + light * 255)), tone, tone };
}

fn forestGallery(b: *Builder, route: *const shared.maps.api.Route, i: usize, a: RaceRoadFrame, width: f32) void {
    const n = route.samples.len;
    const next = RaceRoadFrame.at(route, (i + 1) % n);
    const forward = vec(-a.right.z, 0, a.right.x);
    const span = width + 2.3;
    const light = gallery_light;
    const glow = [2]f32{ galleryGlow(route, i), galleryGlow(route, (i + 1) % n) };
    const crown = [2]f32{ a.point(0, 0).y + gallery_roof, next.point(0, 0).y + gallery_roof };
    const lamp = i % 6 == 1 and glow[0] > 0;

    for ([_]f32{ -1, 1 }) |side| {
        const lo = a.point(side * span, 0);
        const hi = next.point(side * span, 0);
        const inward = a.right.scale(-side);
        const far = next.right.scale(-side);

        if (lamp) {
            const mid = lo.lerp(hi, 0.5);
            const low = vec(mid.x, crown[0] - 0.62, mid.z).add(inward.scale(0.04));
            const high = vec(mid.x, crown[0] - 0.03, mid.z).add(inward.scale(0.62));
            const reach = forward.scale(1.4);

            b.style = .{ .color = .{ 255, 0, 0 }, .layer = 0 };
            b.quad(low.sub(reach), low.add(reach), high.add(reach), high.sub(reach), inward.sub(.{ .y = 1 }));
        }

        if (side > 0) {
            const base = @min(lo.y, hi.y) - 0.6;
            const depth = a.right.scale(0.55);
            const rim = [2]Vec3{ lo.add(.{ .y = 0.95 }), hi.add(.{ .y = 0.95 }) };
            const foot = [2]palette.Rgb{ galleryTone(60, light.wall * glow[0] * 0.5), galleryTone(60, light.wall * glow[1] * 0.5) };
            const head = [2]palette.Rgb{ galleryTone(102, light.wall * glow[0] * 0.75), galleryTone(102, light.wall * glow[1] * 0.75) };

            b.style = .{ .layer = 0 };
            b.flatBlend(.{ vec(lo.x, base, lo.z), vec(hi.x, base, hi.z), rim[1] }, .{ foot[0], foot[1], head[1] }, inward);
            b.flatBlend(.{ vec(lo.x, base, lo.z), rim[1], rim[0] }, .{ foot[0], head[1], head[0] }, inward);
            b.style = .{ .color = .{ 118, 116, 109 }, .layer = 5 };
            b.quad(rim[0], rim[1], rim[1].add(depth), rim[0].add(depth), .{ .y = 1 });

            const drop = vec(0, -0.9, 0);
            const beam = [2]Vec3{ vec(lo.x, crown[0], lo.z), vec(hi.x, crown[1], hi.z) };
            const tone = [2]palette.Rgb{ galleryTone(100, light.wall * glow[0]), galleryTone(100, light.wall * glow[1]) };

            b.style = .{ .layer = 0 };
            b.flatBlend(.{ beam[0].add(drop), beam[1].add(drop), beam[1] }, .{ tone[0], tone[1], tone[1] }, inward);
            b.flatBlend(.{ beam[0].add(drop), beam[1], beam[0] }, .{ tone[0], tone[1], tone[0] }, inward);

            if (i % 3 != 0) continue;

            const tall = crown[0] - lo.y - 0.95;
            const root = rim[0].add(depth.scale(0.5));

            b.style = .{ .color = .{ 122, 120, 113 }, .layer = 5 };
            galleryPost(b, root, a.right, forward, vec(0.42, tall, 0.42));
            continue;
        }

        const rows = [4]f32{ 0.04, 0.86, 3.1, gallery_roof };
        const set = [4]f32{ 0.62, 0.16, 0, 0 };
        const tones = [3][2]f32{ .{ 42, 114 }, .{ 74, 98 }, .{ 98, 108 } };
        const levels = [4]f32{ 0.42, 0.62, 0.84, 1 };

        b.style = .{ .layer = 0 };

        for (tones, 0..) |tone, row| {
            const p = [4]Vec3{
                vec(lo.x, if (row == 0) lo.y - 0.3 else crown[0] - gallery_roof + rows[row], lo.z).add(inward.scale(set[row])),
                vec(hi.x, if (row == 0) hi.y - 0.3 else crown[1] - gallery_roof + rows[row], hi.z).add(far.scale(set[row])),
                vec(hi.x, crown[1] - gallery_roof + rows[row + 1], hi.z).add(far.scale(set[row + 1])),
                vec(lo.x, crown[0] - gallery_roof + rows[row + 1], lo.z).add(inward.scale(set[row + 1])),
            };
            const c = [4]palette.Rgb{
                galleryTone(tone[0], light.wall * glow[0] * levels[row]),
                galleryTone(tone[0], light.wall * glow[1] * levels[row]),
                galleryTone(tone[1], light.wall * glow[1] * levels[row + 1]),
                galleryTone(tone[1], light.wall * glow[0] * levels[row + 1]),
            };

            b.flatBlend(.{ p[0], p[1], p[2] }, .{ c[0], c[1], c[2] }, inward);
            b.flatBlend(.{ p[0], p[2], p[3] }, .{ c[0], c[2], c[3] }, inward);
        }
    }

    const slab: f32 = 90;
    const rails = [3]f32{ -span, 0, span };
    const levels = [3]f32{ 1, 0.6, 1 };

    b.style = .{ .layer = 0 };

    for (0..2) |half| {
        var p: [4]Vec3 = undefined;
        var c: [4]palette.Rgb = undefined;

        for (&p, &c, [4]usize{ 0, 1, 1, 0 }, [4]usize{ half, half, half + 1, half + 1 }) |*corner, *tone, end, rail| {
            const at = (if (end == 0) a else next).point(rails[rail], 0);

            corner.* = vec(at.x, crown[end], at.z);
            tone.* = galleryTone(slab, light.roof * glow[end] * levels[rail]);
        }

        b.flatBlend(.{ p[0], p[1], p[2] }, .{ c[0], c[1], c[2] }, .{ .y = -1 });
        b.flatBlend(.{ p[0], p[2], p[3] }, .{ c[0], c[2], c[3] }, .{ .y = -1 });
    }

    var deck: [4]Vec3 = undefined;

    for (&deck, [4]usize{ 0, 1, 1, 0 }, [4]f32{ -1, -1, 1, 1 }) |*corner, end, side| {
        const at = (if (end == 0) a else next).point(side * (span + 0.6), 0);

        corner.* = vec(at.x, crown[end] + 0.8, at.z);
    }

    const lip = vec(0, -0.8, 0);

    b.style = .{ .color = .{ 96, 95, 89 }, .layer = 5 };
    b.quad(deck[0], deck[1], deck[2], deck[3], .{ .y = 1 });
    b.style.color = .{ 126, 124, 116 };
    b.quad(deck[3], deck[2], deck[2].add(lip), deck[3].add(lip), a.right);

    if (i % 3 == 0 and glow[0] > 0) {
        const rib = [2]Vec3{ a.point(-span, 0), a.point(span, 0) };
        const thick = forward.scale(0.28);
        const ends = [2]Vec3{ vec(rib[0].x, crown[0] - 0.3, rib[0].z), vec(rib[1].x, crown[0] - 0.3, rib[1].z) };
        const up = vec(0, 0.3, 0);

        b.style = .{ .color = galleryTone(slab, light.roof * glow[0] * 0.35), .layer = 0 };
        b.quad(ends[0].sub(thick), ends[1].sub(thick), ends[1].sub(thick).add(up), ends[0].sub(thick).add(up), forward.neg());
        b.style.color = galleryTone(slab, light.roof * glow[0] * 1.15);
        b.quad(ends[0].sub(thick), ends[1].sub(thick), ends[1].add(thick), ends[0].add(thick), .{ .y = -1 });
    }

    if (forestZoneReach(route, i, .cut, 16) != forest_gallery) return;

    if (forestZoneReach(route, (i + 1) % n, .cut, 16) > forest_gallery)
        galleryPortal(b, route, i, -1, span)
    else
        galleryPortal(b, route, (i + 1) % n, 1, span);
}

fn galleryPost(b: *Builder, root: Vec3, right: Vec3, forward: Vec3, size: Vec3) void {
    const up = vec(0, size.y, 0);

    for ([4][2]f32{ .{ 1, 0 }, .{ -1, 0 }, .{ 0, 1 }, .{ 0, -1 } }) |way| {
        const normal = right.scale(way[0]).add(forward.scale(way[1]));
        const face = root.add(right.scale(way[0] * size.x)).add(forward.scale(way[1] * size.z));
        const across = right.scale(way[1] * size.x).add(forward.scale(way[0] * size.z));

        b.quad(face.sub(across), face.add(across), face.add(across).add(up), face.sub(across).add(up), normal);
    }
}

fn galleryPortal(b: *Builder, route: *const shared.maps.api.Route, i: usize, way: f32, span: f32) void {
    const n = route.samples.len;
    const a = RaceRoadFrame.at(route, i);
    const out = vec(-a.right.z, 0, a.right.x).scale(way);
    const basis: Basis = .{ .x = a.right, .y = .{ .y = 1 }, .z = out };
    const middle = a.point(0, 0);
    const top = middle.y + gallery_roof;

    b.style = .{ .color = .{ 112, 110, 103 }, .layer = 5 };
    b.box(vec(middle.x, top + 0.5, middle.z), basis, vec(span + 0.3, 1.1, 1.2));
    b.style.color = .{ 146, 143, 133 };
    b.box(vec(middle.x, top + 1.78, middle.z), basis, vec(span + 0.5, 0.18, 1.45));

    for ([_]f32{ -1, 1 }) |side| {
        const foot = a.point(side * (span + 0.75), 0);
        const base = foot.y - 1.6;
        const tall = top + 2.3 - base;

        b.style.color = .{ 128, 126, 117 };
        galleryPost(b, vec(foot.x, base, foot.z), a.right, out, vec(0.95, tall, 1.65));
        b.style.color = .{ 152, 149, 138 };
        b.box(vec(foot.x, base + tall + 0.14, foot.z), basis, vec(1.12, 0.14, 1.82));

        const sign = RaceSign.facing(vec(foot.x, foot.y, foot.z).add(out.scale(1.67)), out);

        b.style = .{ .color = .{ 205, 150, 38 }, .layer = 15 };
        sign.rect(b, -0.34, 1.1, 0.68, 2.6);
        b.style.color = .{ 28, 28, 28 };
        for (0..4) |k| sign.raised(0.012).stroke(b, -0.24, 1.3 + @as(f32, @floatFromInt(k)) * 0.62, 0.48, 0.3, 0.2);
        b.style = .{ .layer = 5 };
    }

    const step: usize = if (way > 0) 1 else n - 1;
    const heights = [4]f32{ gallery_roof - 0.6, 4.1, 2.3, 0.9 };
    var from = i;

    for (heights[0..3], heights[1..4]) |high, low| {
        const to = (from + step) % n;
        const p = RaceRoadFrame.at(route, from).point(-span, 0);
        const q = RaceRoadFrame.at(route, to).point(-span, 0);
        const back = a.right.scale(-0.5);
        const rim = [2]Vec3{ p.add(.{ .y = high }), q.add(.{ .y = low }) };

        b.style.color = .{ 118, 116, 108 };
        b.quad(p.sub(.{ .y = 0.6 }), q.sub(.{ .y = 0.6 }), rim[1], rim[0], a.right);
        b.style.color = .{ 146, 143, 133 };
        b.quad(rim[0], rim[1], rim[1].add(back), rim[0].add(back), .{ .y = 1 });
        from = to;
    }
}

fn forestLogDeck(b: *Builder, a: RaceRoadFrame, offset: f32, i: usize) void {
    const t = shared.terrain;
    const forward = vec(-a.right.z, 0, a.right.x);
    const base = a.point(offset, 0);
    const ground = t.height(base.x, base.z);
    if (@abs(ground - a.point(0, 0).y) > 2.5) return;

    const length: f32 = 7.5 + @as(f32, @floatFromInt(i % 3)) * 0.8;
    var y = ground + 0.05;
    var count: usize = 5 + i % 2;
    var layer: usize = 0;
    while (count > 1 and layer < 3) : ({
        count -= 1;
        layer += 1;
    }) {
        const radius: f32 = 0.34 - @as(f32, @floatFromInt(layer)) * 0.02;
        y += radius;
        for (0..count) |k| {
            const spread = (@as(f32, @floatFromInt(k)) - @as(f32, @floatFromInt(count - 1)) * 0.5) * 0.7;
            const jitter = t.fbm(base.x * 3.1 + @as(f32, @floatFromInt(k * 7 + layer)), base.z * 2.7);
            const center = vec(base.x, y, base.z).add(a.right.scale(spread)).add(forward.scale((jitter - 0.5) * 0.9));
            const half = forward.scale((length + (jitter - 0.5) * 0.8) * 0.5);
            @import("forest_roadside.zig").trunk(b, center.sub(half), center.add(half), radius * (0.9 + jitter * 0.22), true, true);
        }
        y += radius * 0.72;
    }
}

fn bridgePanel(route: *const shared.maps.api.Route, i: usize, width: f32) bool {
    const a = RaceRoadFrame.at(route, i);
    if (a.sample.zone != .open) return false;
    // One bank may drop away first. Build the two trusses in pairs so the
    // opposite end of every overhead beam lands on a vertical member.
    const height = a.point(0, 0).y;
    for ([_]f32{ -1, 1 }) |side| {
        if (height - a.point(side * (width + 7), 0).y >= 2.6) return true;
    }
    return false;
}

fn forestBridge(b: *Builder, route: *const shared.maps.api.Route, i: usize, a: RaceRoadFrame, side: f32, width: f32) void {
    if (i % 2 != 0 or !bridgePanel(route, i, width)) return;
    const count = route.samples.len;
    const begin = !bridgePanel(route, (i + count - 2) % count, width);
    const end = !bridgePanel(route, (i + 2) % count, width);
    const next = RaceRoadFrame.at(route, (i + 2) % count);
    const rail = width + 1.96;
    const out = a.right.scale(side);
    const across = out.neg();
    const forward = vec(-a.right.z, 0, a.right.x);
    const basis: Basis = .{ .x = a.right, .y = .{ .y = 1 }, .z = forward };
    const lo = a.point(0, 0).add(out.scale(rail));
    const hi = next.point(0, 0).add(next.right.scale(side * rail));
    const rise = vec(0, 5.85, 0);
    const foot = vec(0, 0.34, 0);
    const head = lo.add(rise);
    const far = hi.add(rise);

    b.style = .{ .color = .{ 55, 62, 60 }, .layer = 27 };
    b.quad(lo, hi, hi.sub(.{ .y = 1.6 }), lo.sub(.{ .y = 1.6 }), out);
    b.style = .{ .color = .{ 92, 90, 82 }, .layer = 5 };
    b.quad(a.point(side * (width + 1.55), 0.051), next.point(side * (width + 1.55), 0.051), hi.add(next.right.scale(side * 0.16)), lo.add(out.scale(0.16)), .{ .y = 1 });
    // The straight upper chord spans two bays, with a short end piece at
    // each abutment. The verticals and diagonals still meet at every node.
    if (begin or i % 4 == 0) {
        const last = if (i % 4 == 0 and !end) RaceRoadFrame.at(route, (i + 4) % count) else next;
        hardware.girder(b, head, last.point(0, 0).add(last.right.scale(side * rail)).add(rise), across, 0.23, true);
    }
    hardware.girder(b, lo, head, across, 0.17, true);
    if (i % 4 == 0) {
        hardware.girder(b, lo.add(foot), far, across, 0.14, true);
    } else hardware.girder(b, head, hi.add(foot), across, 0.14, true);

    const plate = RaceSign.facing(head.add(across.scale(0.2)), across);
    b.style = .{ .color = .{ 76, 82, 76 }, .layer = 27 };
    plate.rect(b, -0.32, -0.39, 0.64, 0.59);
    if (settings.map_detail >= 1) {
        const shoe = RaceSign.facing(lo.add(foot).add(across.scale(0.15)), across);
        shoe.rect(b, -0.30, -0.20, 0.6, 0.51);
    }
    if (settings.map_detail >= 2) {
        for ([_]f32{ -0.20, 0.20 }) |x| {
            hardware.stud(b, plate.point(x, -0.09), forward.scale(0.043), vec(0, 0.043, 0), across);
        }
    }
    if (side > 0 and (begin or i % 4 == 0)) {
        hardware.girder(b, head.sub(out.scale(rail * 2)), head, forward.neg(), 0.18, false);
    }
    if (begin) hardware.bearing(b, lo, basis);
    if (end) {
        hardware.girder(b, hi, far, across, 0.17, true);
        hardware.bearing(b, hi, basis);
        if (side > 0) hardware.girder(b, far.sub(next.right.scale(rail * 2)), far, forward.neg(), 0.18, false);
    }
}

const PoleLine = struct {
    side: f32 = 0,
    span: usize = 22,
    phase: usize = 0,
    setback: f32 = 4.6,
    height: f32 = 8.6,
    skip: []const shared.maps.api.Zone = &.{},
    wood: [3]f32 = .{ 92, 78, 62 },
};

fn poleLine(map_tag: shared.terrain.Map) PoleLine {
    return switch (map_tag) {
        .forest_race => .{ .side = 1, .span = 23, .skip = &.{ .town, .cut, .open }, .wood = if (shared.maps.forest_race.noon) .{ 70, 64, 57 } else .{ 66, 58, 50 } },
        else => .{},
    };
}

fn polePoint(route: *const shared.maps.api.Route, j: usize, line: PoleLine) ?Vec3 {
    const t = shared.terrain;
    const a = RaceRoadFrame.at(route, j);
    for (line.skip) |zone| {
        if (a.sample.zone == zone) return null;
    }

    const width = @min(a.sample.left, a.sample.right);
    const reach = 1.55 + line.setback;
    const p = a.point(line.side * (width + reach), 0);
    const road = a.point(0, 0);
    if (t.roadDistance(p.x, p.z) - 7 < reach - 1.2) return null;
    if (@abs(p.y - road.y) > 3.2 or t.normal(p.x, p.z).y < 0.72) return null;
    if (t.sea() != null and p.y < road.y - 1.6) return null;

    return p;
}

fn raceWire(b: *Builder, from: Vec3, to: Vec3, sag: f32, facing: Vec3) void {
    const segments: usize = 5 + @as(usize, settings.map_detail);
    var prev = from;
    for (1..segments + 1) |s| {
        const k = @as(f32, @floatFromInt(s)) / @as(f32, @floatFromInt(segments));
        const p = from.add(to.sub(from).scale(k)).sub(.{ .y = 4 * sag * k * (1 - k) });
        b.quad(prev.sub(.{ .y = 0.026 }), p.sub(.{ .y = 0.026 }), p.add(.{ .y = 0.026 }), prev.add(.{ .y = 0.026 }), facing);
        prev = p;
    }
}

fn racePole(b: *Builder, route: *const shared.maps.api.Route, i: usize, line: PoleLine) void {
    const utility = @import("race_utility.zig");
    const base = polePoint(route, i, line) orelse return;
    const next = polePoint(route, (i + line.span) % route.samples.len, line);
    const a = RaceRoadFrame.at(route, i);
    const toward = if (next) |q| vec(q.x - base.x, 0, q.z - base.z).normalize() else vec(-a.right.z, 0, a.right.x);
    const across = vec(toward.z, 0, -toward.x);
    const basis: Basis = .{ .x = across, .y = .{ .y = 1 }, .z = toward };
    const h = line.height + shared.terrain.fbm(base.x * 0.3, base.z * 0.3) * 0.8;
    const grain = shared.terrain.fbm(base.x * 0.7, base.z * 0.7);

    b.style = .{ .color = shade(line.wood, 0.9 + grain * 0.2), .layer = 11 };
    utility.pole(b, base, basis, h, 6);
    b.style = .{ .color = shade(line.wood, 0.78), .layer = 11 };
    b.box(base.add(.{ .y = h - 0.62 }), basis, vec(1.18, 0.065, 0.075));
    b.style = .{ .color = .{ 70, 70, 66 }, .layer = 3 };
    for ([_]f32{ -1, 1 }) |s| b.box(base.add(across.scale(s * 0.445)).add(.{ .y = h - 0.995 }), .{ .x = across.scale(s).add(.{ .y = 1 }).normalize(), .y = vec(0, 1, 0).sub(across.scale(s)).normalize(), .z = toward }, vec(0.43, 0.025, 0.025));
    const tops = [_]f32{ -1.0, -0.38, 1.0 };
    for (tops) |x| utility.insulator(b, base.add(across.scale(x)).add(.{ .y = h - 0.56 }), basis, 0.20, true);
    b.style = .{ .color = .{ 58, 58, 54 }, .layer = 3 };
    b.box(base.add(across.scale(0.17)).add(.{ .y = h - 2.1 }), basis, vec(0.06, 0.05, 0.05));

    if ((i / line.span) % 4 == 1 or !assets.mobile and shared.terrain.current == .forest_race and (i / line.span) % 4 == 3) {
        utility.transformer(b, base.add(across.scale(-0.38)).add(.{ .y = h - 2.15 }), 1.05, 8);
    }

    const q = next orelse return;
    const qh = line.height + shared.terrain.fbm(q.x * 0.3, q.z * 0.3) * 0.8;
    const sag = 0.017 * vec(q.x - base.x, 0, q.z - base.z).length() + 0.15;
    // The next cross-arm turns with the road. Terminate the four wires on
    // that arm instead of projecting this pole's frame through a bend.
    const j = (i + line.span) % route.samples.len;
    const next_across = if (polePoint(route, (j + line.span) % route.samples.len, line)) |r|
        vec(r.z - q.z, 0, q.x - r.x).normalize()
    else
        RaceRoadFrame.at(route, j).right;
    const toward_road = a.right.scale(-line.side);
    b.style = .{ .color = .{ 34, 35, 33 }, .layer = 3 };
    for (tops) |x| raceWire(b, base.add(across.scale(x)).add(.{ .y = h - 0.36 }), q.add(next_across.scale(x)).add(.{ .y = qh - 0.36 }), sag, toward_road);
    raceWire(b, base.add(across.scale(0.2)).add(.{ .y = h - 2.1 }), q.add(next_across.scale(0.2)).add(.{ .y = qh - 2.1 }), sag * 1.2, toward_road);
}

// Distance along the graded centreline, measured once before chunk workers
// start. Choose an integer number of texture repeats to close the lap seam.
const course_capacity = @max(shared.maps.get(.forest_race).?.route.?.samples.len, shared.maps.get(.desert_race).?.route.?.samples.len, shared.maps.get(.neon_race).?.route.?.samples.len);
var race_phase: [course_capacity + 1]f32 = undefined;

fn measureRaceRoad(route: *const shared.maps.api.Route) void {
    const samples = route.samples;
    race_phase[0] = 0;
    var distance: f64 = 0;
    var prev = RaceRoadFrame.at(route, 0).point(0, 0);
    for (1..samples.len + 1) |i| {
        const p = RaceRoadFrame.at(route, i % samples.len).point(0, 0);
        distance += p.sub(prev).length();
        race_phase[i] = @floatCast(distance);
        prev = p;
    }
    const repeat: f64 = if (shared.terrain.current == .desert_race) matlib.road_repeat else matlib.forest_repeat;
    const tiles = @max(1, @round(distance / repeat));
    for (race_phase[1..samples.len]) |*phase| phase.* = @floatCast(phase.* * tiles / distance);
    race_phase[samples.len] = @floatCast(tiles);
}

fn raceWearPhase(i: usize, span: usize) [2]f32 {
    // Subtract the same integer from both ends to keep V precise on mediump.
    const base = @floor(race_phase[i]);
    return .{ race_phase[i] - base, race_phase[i + span] - base };
}

fn frontierPhase(along: [2]f32, lo: f32) [2]f32 {
    if (shared.terrain.current != .desert_race or lo < 0) return along;

    return .{ along[0] + 0.43, along[1] + 0.43 };
}

fn raceStripUv(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, lo: f32, hi: f32, width: f32, phase: [2]f32, lift: f32) void {
    const along = frontierPhase(phase, lo);
    const points = [4]Vec3{ a.painted(lo, lift), next.painted(lo, lift), next.painted(hi, lift), a.painted(hi, lift) };
    const n = [4]Vec3{ roadNormal(points[0]), roadNormal(points[1]), roadNormal(points[2]), roadNormal(points[3]) };
    const c = b.style.color;
    const left = (lo / width + 1) * 0.5;
    const right = (hi / width + 1) * 0.5;

    b.smoothUvTri(.{ points[0], points[1], points[2] }, .{ n[0], n[1], n[2] }, .{ c, c, c }, .{ .{ left, along[0] }, .{ left, along[1] }, .{ right, along[1] } });
    b.smoothUvTri(.{ points[0], points[2], points[3] }, .{ n[0], n[2], n[3] }, .{ c, c, c }, .{ .{ left, along[0] }, .{ right, along[1] }, .{ right, along[0] } });
}

fn gravelTone(i: usize, row: f32) f32 {
    const at: f32 = @floatFromInt(i);

    return 1 + (shared.terrain.fbm(at * 0.83 + row * 37.1, row * 11.7 + 4.3) - 0.47) * 1.15;
}

fn gravelPoint(a: RaceRoadFrame, offset: f32, width: f32) Vec3 {
    const t = shared.terrain;

    if (assets.mobile or t.current != .forest_race or a.sample.zone != .shelf) return a.point(offset, 0.051);
    if (@abs(offset) <= width) return a.point(offset, race_asphalt_lift);

    const edge = a.point(if (offset < 0) -width else width, 0);
    var p = a.point(offset, 0);
    const dx = a.right.z * 0.86;
    const dz = a.right.x * 0.86;
    const bank = @max(t.height(p.x - dx, p.z + dz), t.height(p.x + dx, p.z - dz));
    const rise = std.math.clamp((bank - p.y) * 1.1, 0, 0.158);
    const grade = edge.y + 0.037 + 0.17 * @min(0, p.y - edge.y);

    p.y = @max(grade, p.y + 0.067 + rise);
    return p;
}

fn raceGravel(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, i: usize, lo: f32, hi: f32, width: f32, along: [2]f32, gravel: [3]f32) void {
    const points = [4]Vec3{ gravelPoint(a, lo, width), gravelPoint(next, lo, width), gravelPoint(next, hi, width), gravelPoint(a, hi, width) };
    const n = [4]Vec3{ roadNormal(points[0]), roadNormal(points[1]), roadNormal(points[2]), roadNormal(points[3]) };
    const inner = @floor(lo) + 40;
    const outer = @floor(hi) + 40;
    const c = [4]palette.Rgb{ shade(gravel, gravelTone(i, inner)), shade(gravel, gravelTone(i + 1, inner)), shade(gravel, gravelTone(i + 1, outer)), shade(gravel, gravelTone(i, outer)) };
    const left = (lo / width + 1) * 0.5;
    const right = (hi / width + 1) * 0.5;

    b.smoothUvTri(.{ points[0], points[1], points[2] }, .{ n[0], n[1], n[2] }, .{ c[0], c[1], c[2] }, .{ .{ left, along[0] }, .{ left, along[1] }, .{ right, along[1] } });
    b.smoothUvTri(.{ points[0], points[2], points[3] }, .{ n[0], n[2], n[3] }, .{ c[0], c[2], c[3] }, .{ .{ left, along[0] }, .{ right, along[1] }, .{ right, along[0] } });
}

// The edges and centre cross different heights on a bank. Merge each
// stripe independently, only when the chord stays on the paved surface.
fn paintJoined(route: *const shared.maps.api.Route, i: usize, span: usize, offset: f32) bool {
    if (i < 2 or i + span >= route.samples.len) return false;
    const from = RaceRoadFrame.at(route, i).painted(offset, 0);
    const to = RaceRoadFrame.at(route, i + span).painted(offset, 0);
    const step = to.sub(from).scale(1 / @as(f32, @floatFromInt(span)));
    for (1..span) |j| {
        const middle = RaceRoadFrame.at(route, i + j).painted(offset, 0);
        const drift = from.add(step.scale(@floatFromInt(j))).sub(middle);
        if (@abs(drift.y) > 0.009 or drift.flatLength() > 0.03) return false;
    }
    return true;
}

fn paintSpan(route: *const shared.maps.api.Route, i: usize, offset: f32) usize {
    if (offset == 0 and paintJoined(route, i - i % 4, 4, offset)) return if (i % 4 == 0) 4 else 0;
    if (paintJoined(route, i - i % 2, 2, offset)) return if (i % 2 == 0) 2 else 0;
    return 1;
}

fn paintStrip(b: *Builder, route: *const shared.maps.api.Route, i: usize, a: RaceRoadFrame, lo: f32, hi: f32, width: f32, lift: f32, span: usize) void {
    if (span == 0) return;
    const next = RaceRoadFrame.at(route, (i + span) % route.samples.len);
    raceStripUv(b, a, next, lo, hi, width, raceWearPhase(i, span), lift);
}

fn raceCentreLine(b: *Builder, route: *const shared.maps.api.Route, a: RaceRoadFrame, i: usize, variation: u8, width: f32) void {
    const forest = shared.terrain.current == .forest_race;
    b.style = .{
        .color = if (forest and shared.maps.forest_race.noon) .{ 158 - variation, 116 - variation, 9 } else if (forest) .{ 196 - variation, 149 - variation, 45 } else .{ 176 - variation, 128 - variation, 34 },
        .layer = matlib.highway_paint_layer,
    };
    const span = paintSpan(route, i, 0);
    const outer: f32 = if (forest) 0.205 else 0.184;
    paintStrip(b, route, i, a, -outer, -0.060, width, 0.086, span);
    paintStrip(b, route, i, a, 0.060, outer, width, 0.086, span);
    if (i % 6 >= 2) return;

    b.style.color = if (forest and shared.maps.forest_race.noon) (if (assets.mobile) .{ 160 + variation, 161 + variation, 160 + variation } else .{ 98 + variation * 2, 98 + variation * 2, 95 + variation * 2 }) else .{ 192 + variation, 191 + variation, 182 + variation };
    const glow = if (forest) galleryGlow(route, i) else 0;
    if (glow > 0) b.style.color = galleryTone(160, 0.3 * glow);
    for ([_]f32{ -0.5, 0.5 }) |lane| {
        const offset = width * lane;
        paintStrip(b, route, i, a, offset - 0.08, offset + 0.08, width, 0.086, paintSpan(route, i, offset));
    }
}

const RoadPart = enum { all, surface, details };

fn skylineKerb(b: *Builder, a: RaceRoadFrame, next: RaceRoadFrame, i: usize, width: f32, side: f32) void {
    const up: Vec3 = .{ .y = 1 };
    const end = (width + 1.55) * side;
    const toe = width * side;
    const lip = (width + 0.44) * side;
    const top = if (assets.mobile) toe else (width + 0.09) * side;
    const raised: f32 = if (assets.mobile) race_asphalt_lift else 0.14;
    const ink: palette.Rgb = if (i % 6 < 2) .{ 174, 180, 184 } else if (i % 18 == 9) .{ 46, 146, 166 } else .{ 46, 51, 60 };
    if (!assets.mobile) {
        b.style = .{ .color = shade(.{ @floatFromInt(ink[0]), @floatFromInt(ink[1]), @floatFromInt(ink[2]) }, 0.66), .layer = 15 };
        b.quad(a.point(toe, race_asphalt_lift), next.point(toe, race_asphalt_lift), next.point(top, raised), a.point(top, raised), up);
    }
    b.style = .{ .color = ink, .layer = 15 };
    b.quad(a.point(top, raised), next.point(top, raised), next.point(lip, 0.14), a.point(lip, 0.14), up);
    const apron: palette.Rgb = if (i % 9 == 0) .{ 56, 61, 71 } else .{ 69, 73, 81 };
    const foot: palette.Rgb = .{ 33, 36, 45 };
    const normal = a.right.add(next.right).scale(side * 0.038).add(up).normalize();
    b.style = .{ .layer = 5 };
    b.shadedQuad(.{ a.point(lip, 0.14), next.point(lip, 0.14), next.point(end, 0.055), a.point(end, 0.055) }, @splat(normal), .{ apron, apron, foot, foot }, up);
}

fn skylineLamp(route: *const shared.maps.api.Route, i: usize) f32 {
    // The first boulevard lamp is eight metres past the line. Its pool
    // extends onto the final straight as well as the opening road segment.
    const candidate = (i + 4) / 16 * 16 + 4;
    const nearest = if (candidate < route.samples.len) candidate else 4;
    const distance = @as(f32, @floatFromInt(nearest)) * route.spacing;
    if (distance >= 540 and distance <= 770) return 0;
    const sample = route.samples[nearest];
    if (sample.zone == .cut) return 0;
    const side: f32 = if (sample.zone == .water or nearest % 32 == 4) -1 else 1;
    const gap = @max(nearest, i) - @min(nearest, i);
    const delta = @as(f32, @floatFromInt(@min(gap, route.samples.len - gap))) * route.spacing;
    return side * (1 - shared.terrain.smooth(0, 13, delta));
}

fn skylineStart(b: *Builder, a: RaceRoadFrame, width: f32) void {
    const along = vec(-a.right.z, 0, a.right.x).scale(0.66);
    for (0..24) |k| {
        const offset = (@as(f32, @floatFromInt(k)) - 12) * (width - 0.5) / 12;
        const l = a.point(offset, 0.090);
        const r = a.point(offset + (width - 0.5) / 12, 0.090);
        for (0..2) |row| {
            const shift = along.scale(@floatFromInt(row));
            b.style = .{ .color = if ((k + row) % 2 == 0) .{ 180, 184, 188 } else .{ 40, 44, 53 }, .layer = 15 };
            b.quad(l.add(shift), r.add(shift), r.add(shift).add(along), l.add(shift).add(along), .{ .y = 1 });
        }
    }
}

fn skylineRoad(b: *Builder, route: *const shared.maps.api.Route, x0: f32, z0: f32, x1: f32, z1: f32, comptime road_part: RoadPart) void {
    for (route.samples, 0..) |sample, i| {
        if (sample.x < x0 or sample.x >= x1 or sample.z < z0 or sample.z >= z1) continue;
        const a = RaceRoadFrame.at(route, i);
        const next = RaceRoadFrame.at(route, (i + 1) % route.samples.len);
        const width = @min(sample.left, sample.right);
        if (road_part != .surface) {
            for ([_]f32{ -1, 1 }) |side| skylineKerb(b, a, next, i, width, side);
            if (i == 0) skylineStart(b, a, width);
        }
        if (road_part == .details) continue;
        const pools = [2]f32{ skylineLamp(route, i), skylineLamp(route, (i + 1) % route.samples.len) };
        raceAsphalt(b, a, next, -width, width, width, raceWearPhase(i, 1), .{ 1, 1 }, pools);
        const middle = if (i == 0) 0 else paintSpan(route, i, 0);
        for ([_]f32{ -1, 1 }) |side| {
            const kerb = side * (width - 0.4);
            b.style = .{ .color = .{ 173, 181, 188 }, .layer = matlib.highway_paint_layer };
            paintStrip(b, route, i, a, kerb - 0.085, kerb + 0.085, width, 0.082, paintSpan(route, i, kerb));
            if (i == 0) continue;
            if (i % 6 < 2) {
                const lane = side * width * 0.5;
                paintStrip(b, route, i, a, lane - 0.08, lane + 0.08, width, 0.082, paintSpan(route, i, lane));
            }
            b.style.color = .{ 195, 139, 48 };
            const line = side * 0.1325;
            paintStrip(b, route, i, a, line - 0.0725, line + 0.0725, width, 0.082, middle);
        }
    }
    if (road_part != .surface) @import("skyline_roadside.zig").build(b, route, x0, z0, x1, z1);
}

fn raceRoad(b: *Builder, route: *const shared.maps.api.Route, x0: f32, z0: f32, x1: f32, z1: f32, comptime road_part: RoadPart) void {
    if (shared.terrain.current == .neon_race) return skylineRoad(b, route, x0, z0, x1, z1, road_part);
    const frontier = shared.terrain.current == .desert_race;
    const frontier_road = @import("frontier_circuit.zig");
    const frontier_roadside = @import("frontier_roadside.zig");
    const forest = shared.terrain.current == .forest_race;
    const pole_line = poleLine(shared.terrain.current);
    var zoned = false;
    for (route.samples) |sample| zoned = zoned or sample.zone != .open;
    const course = if (zoned and road_part != .surface) shared.bends.Course.scan(route) else shared.bends.Course{};
    for (route.samples, 0..) |sample, i| {
        if (sample.x < x0 or sample.x >= x1 or sample.z < z0 or sample.z >= z1) continue;

        const a = RaceRoadFrame.at(route, i);
        const next = RaceRoadFrame.at(route, (i + 1) % route.samples.len);
        const width = @min(sample.left, sample.right);
        const variation: u8 = @intFromFloat(shared.terrain.fbm(sample.x * 0.09, sample.z * 0.09) * 10);

        const lamp: [2]f32 = if (forest) .{ galleryGlow(route, i), galleryGlow(route, (i + 1) % route.samples.len) } else .{ 0, 0 };
        const along = raceWearPhase(i, 1);
        const lift: [2]f32 = if (forest and shared.maps.forest_race.noon) .{ forestGridLift(route, i), forestGridLift(route, (i + 1) % route.samples.len) } else .{ 1, 1 };
        if (road_part != .details) {
            if (frontier) {
                raceAsphalt(b, a, next, -width, 0, width, along, .{ 1, 1 }, lamp);
                raceAsphalt(b, a, next, 0, width, width, frontierPhase(along, 0), .{ 1, 1 }, lamp);
            } else raceAsphalt(b, a, next, -width, width, width, along, lift, lamp);
        }

        if (forest and road_part != .surface) forestCourse(b, route, i, a, next, width);

        for ([_]f32{ -1, 1 }) |side| {
            const edge = side * width;
            const shoulder = side * (width + 1.55);
            const paint = edge - side * (if (frontier) @as(f32, 0.16) else 0.4);
            const stripe: f32 = if (forest) 0.085 else 0.07;
            const race_curb = forest and (i < 31 or i >= route.samples.len - 26);
            if (frontier and road_part != .surface) {
                const seal = edge + side * 0.48;
                const gravel: [3]f32 = if (sample.zone == .cut) .{ 123, 96, 72 } else .{ 135, 108, 83 };
                const color = shade(gravel, 0.89 + @as(f32, @floatFromInt(variation)) * 0.022);
                // The opening has its own bank shader. Elsewhere both strips
                // share the same gravel ramp from the white line to the soil.
                const opening = sample.x >= 15 and sample.x <= 96 and @abs(sample.z + 120) < 20;
                b.style = .{
                    .color = if (opening) .{ 63, 59, 54 } else color,
                    .layer = if (opening) matlib.asphalt_layer else matlib.forest_shoulder_layer,
                };
                const split = if (opening) seal else edge;
                if (opening) raceStripUv(b, a, next, @min(edge, seal), @max(edge, seal), width, along, 0.051);
                b.style.color = color;
                raceGravel(b, a, next, i, @min(split, shoulder), @max(split, shoulder), width, along, gravel);
            } else if (!frontier and road_part != .surface and forest and !race_curb) {
                b.style = .{ .layer = matlib.forest_shoulder_layer };
                raceGravel(b, a, next, i, @min(edge, shoulder), @max(edge, shoulder), width, along, if (shared.maps.forest_race.noon) .{ 58, 52, 44 } else .{ 125, 118, 103 });
            } else if (!frontier and road_part != .surface) {
                b.style = .{ .color = if (i % 2 == 0) .{ 125, 120, 110 } else .{ 106, 104, 98 }, .layer = 5 };
                raceStrip(b, a, next, @min(edge, shoulder), @max(edge, shoulder), 0.051);
            }

            if (road_part != .details) {
                b.style = .{ .color = if (forest and shared.maps.forest_race.noon) (if (assets.mobile) .{ 160 + variation, 161 + variation, 160 + variation } else .{ 98 + variation * 2, 98 + variation * 2, 95 + variation * 2 }) else .{ 194 + variation, 192 + variation, 178 + variation }, .layer = matlib.highway_paint_layer };
                if (lamp[0] > 0) b.style.color = galleryTone(160, 0.3 * lamp[0]);
                paintStrip(b, route, i, a, paint - stripe, paint + stripe, width, 0.082, paintSpan(route, i, paint));
            }
            if (road_part == .surface) continue;

            if (pole_line.side == side and (i + pole_line.phase) % pole_line.span == 0) racePole(b, route, i, pole_line);

            if (forest) {
                const cut = forestZoneReach(route, i, .cut, 16);
                const roofed = cut >= forest_gallery;
                if (!roofed) forestRail(b, route, i, a, shoulder);
                if (cut > 0 and !(roofed and side < 0)) raceRockCut(b, a, next, shoulder, @min(cut, 6));
                if (sample.zone == .open) forestBridge(b, route, i, a, side, width);
                const paddock = i < 34 or i >= route.samples.len - 27;
                const phase: usize = if (side < 0) 0 else 2;
                if (!paddock and sample.zone != .open and sample.zone != .cut and (i + phase) % 4 == 0 and !raceside.rich() and !forestBend(route, i)) raceVerge(b, a, shoulder, i + phase);
                if (!paddock and sample.zone != .open and sample.zone != .cut and i % 5 == 0 and !bendsign.posted(&course, i, side)) forestMarker(b, a, shoulder);
                continue;
            }

            if (frontier_road.barrier(sample.zone, side)) {
                if (shared.maps.desert_roadside.barrier(sample.zone)) |kind| {
                    frontier_roadside.barrier(b, route, i, side, kind);
                } else frontierRail(b, route, i, a, shoulder, side);
            } else if (!frontier and (i + @as(usize, if (side < 0) 0 else 6)) % 13 == 0) {
                const marker = a.point(shoulder + side * 0.7, 0);
                b.style = .{ .color = .{ 176, 169, 145 }, .layer = 15 };
                b.box(marker.add(.{ .y = 0.32 }), Basis.world, .{ .x = 0.032, .y = 0.32, .z = 0.032 });
            }
        }

        if (i != 0 and road_part != .details) raceCentreLine(b, route, a, i, variation, width);
        if (road_part == .surface) continue;

        if (i == 0) {
            for (0..16) |tile| {
                const offset = -width + 2 * width * @as(f32, @floatFromInt(tile)) / 16;
                const scuff: u8 = @intCast((tile * 7) % 13);
                const light: palette.Rgb = .{ 190 - scuff, 188 - scuff, 176 - scuff };
                const dark: palette.Rgb = .{ 42 - scuff / 2, 43 - scuff / 2, 43 - scuff / 2 };
                b.style = .{ .color = if (tile % 2 == 0) light else dark, .layer = 15 };
                if (forest) {
                    const l = a.point(offset, 0.092);
                    const r = a.point(offset + width / 8, 0.092);
                    const half_row = vec(-a.right.z, 0, a.right.x).scale(0.55);
                    b.quad(l, r, r.add(half_row), l.add(half_row), .{ .y = 1 });
                    b.style.color = if (tile % 2 == 0) dark else light;
                    b.quad(l.add(half_row), r.add(half_row), r.add(half_row.scale(2)), l.add(half_row.scale(2)), .{ .y = 1 });
                } else raceStrip(b, a, next, offset, offset + width / 8, 0.09);
            }

            if (forest) forestGantry(b, a, width);
        }

        const walled = if (zoned) false else i < 36 or (i >= 302 and i < 347) or (i >= 450 and i < 478) or i + 14 >= route.samples.len;
        if (!forest and walled) {
            for ([_]f32{ -1, 1 }) |side| {
                const offset = side * (width + 1.52);
                const lo = a.point(offset, 0.15);
                const hi = next.point(offset, 0.15);
                const up = Vec3{ .y = 0.81 };

                b.style = .{ .color = if (i % 7 < 4) .{ 43, 58, 55 } else .{ 176, 169, 141 }, .layer = 15 };
                b.quad(lo, hi, hi.add(up), lo.add(up), a.right.scale(-side));
            }
        }
    }

    if (zoned and road_part != .surface) bendsign.boards(b, &course, route, x0, z0, x1, z1);
    if (frontier and road_part != .surface) frontier_roadside.build(b, route, x0, z0, x1, z1);
    if (forest and road_part != .surface) @import("forest_roadside.zig").build(b, route, x0, z0, x1, z1);

    b.style = .{};
}

fn sharpMap() bool {
    return shared.maps.current() != null and shared.terrain.current != .desert and shared.terrain.current != .islands;
}

fn outreaches(st: shared.world.Structure) bool {
    const t = shared.terrain;
    const per = t.facet * 28;
    const mid = st.min.add(st.max).scale(0.5);

    if (@abs(mid.x) >= t.half or @abs(mid.z) >= t.half) return true;

    for ([_][3]f32{ .{ mid.x, st.min.x, st.max.x }, .{ mid.z, st.min.z, st.max.z } }) |axis| {
        const from = -t.half + @floor((axis[0] + t.half) / per) * per;
        const centre = (from + @min(from + per, t.half)) / 2;

        if (axis[1] < centre - per * 0.72 or axis[2] > centre + per * 0.72) return true;
    }

    return st.max.y > t.height(mid.x, mid.z) + 12;
}

fn railed(st: shared.world.Structure) bool {
    if (shared.terrain.current != .japan or st.tone != .f_floor) return false;
    if (@import("propart.zig").nearDetail() == 0) return false;

    const size = st.max.sub(st.min);

    return @abs(size.y - 1.1) < 0.01 and @abs(@min(size.x, size.z) - 0.12) < 0.01 and @max(size.x, size.z) > 2;
}

fn railing(b: *Builder, st: shared.world.Structure) void {
    const along_z = st.max.z - st.min.z > st.max.x - st.min.x;
    const from = if (along_z) st.min.z else st.min.x;
    const to = if (along_z) st.max.z else st.max.x;
    // Return both lips of the folded cap to the existing solid parapet.
    // Six additional triangles on Medium, ten on High.
    b.grime = null;
    b.style = .{ .color = rail_steel, .layer = 15 };
    const lip: f32 = 0.026;
    const dx = if (along_z) lip else 0;
    const dz = if (along_z) 0 else lip;
    const y = st.max.y + 0.014;
    railFace(b, .{ .{ st.min.x - dx, y, st.min.z - dz }, .{ st.max.x + dx, y, st.min.z - dz }, .{ st.max.x + dx, y, st.max.z + dz }, .{ st.min.x - dx, y, st.max.z + dz } }, .{ 0, 1, 0 });
    for ([_]f32{ -1, 1 }) |out| {
        const face = if (along_z) (if (out < 0) st.min.x else st.max.x) else (if (out < 0) st.min.z else st.max.z);
        const side = RailSide{ .along_z = along_z, .out = out, .face = face, .floor = st.min.y };
        side.front(b, from, to, 1.035, 1.114, lip);
        if (settings.map_detail == 2) side.shelf(b, from, to, 1.035, -1, lip);
    }
}

const rail_steel: palette.Rgb = .{ 158, 161, 163 };

const RailSide = struct {
    along_z: bool,
    out: f32,
    face: f32,
    floor: f32,

    fn at(s: RailSide, along: f32, up: f32, off: f32) [3]f32 {
        const across = s.face + s.out * off;

        return if (s.along_z) .{ across, s.floor + up, along } else .{ along, s.floor + up, across };
    }

    fn front(s: RailSide, b: *Builder, a: f32, z: f32, low: f32, top: f32, off: f32) void {
        railFace(b, .{ s.at(a, low, off), s.at(z, low, off), s.at(z, top, off), s.at(a, top, off) }, if (s.along_z) .{ s.out, 0, 0 } else .{ 0, 0, s.out });
    }

    fn shelf(s: RailSide, b: *Builder, a: f32, z: f32, up: f32, way: f32, off: f32) void {
        railFace(b, .{ s.at(a, up, 0), s.at(z, up, 0), s.at(z, up, off), s.at(a, up, off) }, .{ 0, way, 0 });
    }
};

fn railFace(b: *Builder, p: [4][3]f32, n: [3]f32) void {
    b.quad(vec(p[0][0], p[0][1], p[0][2]), vec(p[1][0], p[1][1], p[1][2]), vec(p[2][0], p[2][1], p[2][2]), vec(p[3][0], p[3][1], p[3][2]), vec(n[0], n[1], n[2]));
}

fn streetPlanter(b: *Builder, lo: Vec3, hi: Vec3) void {
    const lip = [_]Vec3{
        vec(lo.x, hi.y, lo.z), vec(lo.x, hi.y, hi.z),
        vec(hi.x, hi.y, hi.z), vec(hi.x, hi.y, lo.z),
    };
    const centre = lo.add(hi).scale(0.5);
    const up = Vec3{ .y = 1 };
    const drop = up.scale(hi.y - lo.y);
    var earth: [4]Vec3 = undefined;
    for (lip, 0..) |p, i| {
        const inset = vec(if (centre.x > p.x) 0.135 else -0.135, -shared.maps.japan.soil_depth, if (centre.z > p.z) 0.135 else -0.135);
        earth[i] = p.add(inset);
    }
    b.style.layer = 5;
    for (lip, 0..) |p, i| {
        const j = (i + 1) % lip.len;
        const q = lip[j];
        b.quad(p, q, q.sub(drop), p.sub(drop), p.sub(centre));
        b.quad(p, q, earth[j], earth[i], up);
    }
    b.style = .{ .color = .{ 70, 51, 35 }, .layer = 18 };
    b.quad(earth[0], earth[1], earth[2], earth[3], up);
}

fn shopFace(b: *Builder, x: f32, y0: f32, y1: f32, z0: f32, z1: f32, bottom: palette.Rgb, top: palette.Rgb) void {
    const a = vec(x, y0, z0);
    const c = vec(x, y1, z1);
    const n: [3]Vec3 = @splat(.{ .x = -1 });

    b.rawTri(.{ a, vec(x, y0, z1), c }, n, .{ bottom, bottom, top });
    b.rawTri(.{ a, c, vec(x, y1, z0) }, n, .{ bottom, top, top });
}

fn shopDoor(b: *Builder, st: shared.world.Structure) void {
    const lo = st.min;
    const hi = st.max;
    const oak = palette.Rgb{ 128, 82, 48 };
    const end = palette.Rgb{ 73, 43, 29 };

    b.style.layer = 17;
    if (st.tone == .frame) {
        shopFace(b, lo.x, lo.y, hi.y, lo.z, hi.z, .{ 94, 58, 34 }, oak);
        b.style.color = end;
        for ([_]f32{ lo.z, hi.z }, [_]f32{ -1, 1 }) |z, sign| {
            b.quad(vec(lo.x, lo.y, z), vec(lo.x, hi.y, z), vec(hi.x, hi.y, z), vec(hi.x, lo.y, z), .{ .z = sign });
        }
        for ([_]f32{ lo.y, hi.y }, [_]f32{ -1, 1 }) |y, sign| {
            b.quad(vec(lo.x, y, lo.z), vec(lo.x, y, hi.z), vec(hi.x, y, hi.z), vec(hi.x, y, lo.z), .{ .y = sign });
        }

        return;
    }

    const glass = st.tone == .f_screen;
    if (glass) {
        const middle = lo.y + (hi.y - lo.y) * 0.58;
        const street = palette.Rgb{ 63, 78, 78 };
        const sky = palette.Rgb{ 106, 128, 135 };
        b.style.layer = null;
        shopFace(b, hi.x - 0.002, lo.y, middle, lo.z, hi.z, .{ 87, 94, 88 }, street);
        shopFace(b, hi.x - 0.002, middle, middle + 0.15, lo.z, hi.z, street, sky);
        shopFace(b, hi.x - 0.002, middle + 0.15, hi.y, lo.z, hi.z, sky, .{ 64, 88, 98 });
        b.style.layer = 15;
    } else {
        shopFace(b, hi.x - 0.002, lo.y, hi.y, lo.z, hi.z, oak, end);
    }

    for ([_]f32{ 1.0 / 3.0, 2.0 / 3.0 }) |t| {
        const z = lo.z + (hi.z - lo.z) * t;
        if (glass) shopFace(b, lo.x + 0.003, lo.y, hi.y, z - 0.023, z + 0.017, .{ 28, 24, 21 }, end);
        shopFace(b, lo.x, lo.y, hi.y, z - 0.014, z + 0.014, end, .{ 157, 108, 64 });
    }
    b.style.layer = 4;
    const bar = if (glass) hi.y - 0.29 else lo.y;
    shopFace(b, lo.x - 0.002, bar, bar + 0.032, lo.z, hi.z, end, oak);
    if (!glass) shopFace(b, lo.x - 0.002, hi.y - 0.024, hi.y, lo.z, hi.z, oak, end);
}

fn chunkPiece(b: *Builder, i: usize, st: shared.world.Structure) void {
    if (st.tone == .tarmac and shared.terrain.current == .japan) return;

    const gc = groundColor((st.min.x + st.max.x) / 2, (st.min.z + st.max.z) / 2);
    const gk: f32 = if (st.tone == .blob) 0.72 else 0.86;
    const base = if (st.tone == .blob or st.tone == .blob_soft) [3]f32{ @as(f32, @floatFromInt(gc[0])) * gk, @as(f32, @floatFromInt(gc[1])) * gk, @as(f32, @floatFromInt(gc[2])) * gk } else decoColor(st);
    const h = (i *% 2654435761) % 1000;
    const vary = 0.98 + @as(f32, @floatFromInt(h)) / 1000.0 * 0.04;
    const size = st.max.sub(st.min);
    const glow: u8 = switch (st.tone) {
        .cap_ring, .marking => 30,
        .f_light => 140,
        else => 0,
    };
    const big = @min(size.x, @min(size.y, size.z));

    if (shared.terrain.current == .desert) {
        desertPiece(b, st, base);

        return;
    }

    b.style = .{ .color = shade(base, vary), .glow = glow, .layer = decoLayer(st, size) };
    b.grime = if (size.y > 0.5) .{ .floor = st.min.y } else null;
    defer b.grime = null;

    if (shared.terrain.current == .japan) switch (st.tone) {
        .pot => return streetPlanter(b, st.min, st.max),
        .frame, .beam, .f_screen => return shopDoor(b, st),
        else => {},
    };

    if (shared.terrain.current == .japan and size.y < 0.05 and st.min.y < 0.02) {
        const y = st.max.y;

        b.quad(vec(st.min.x, y, st.min.z), vec(st.min.x, y, st.max.z), vec(st.max.x, y, st.max.z), vec(st.max.x, y, st.min.z), .{ .y = 1 });

        return;
    }

    if (big > 0.12) b.bevelBox(st.min, st.max, if (sharpMap()) 0 else @min(0.08, big * 0.2)) else b.box(st.min.add(st.max).scale(0.5), Basis.world, size.scale(0.5));

    if (railed(st)) railing(b, st);
}

fn hookColor(st: shared.world.Structure) ?[3]f32 {
    const d = shared.maps.current() orelse return null;
    const f = d.deco_color orelse return null;
    const c = f(st) orelse return null;

    return .{ @floatFromInt(c[0]), @floatFromInt(c[1]), @floatFromInt(c[2]) };
}

fn decoColor(st: shared.world.Structure) [3]f32 {
    return hookColor(st) orelse toneBase(st.tone);
}

fn decoLayer(st: shared.world.Structure, size: Vec3) ?u8 {
    const d = shared.maps.current() orelse return null;

    if (!d.layers) return null;

    if (d.deco_layer) |f| {
        if (f(st)) |l| return l;
    }

    const slab = size.y < 0.1;

    return switch (st.tone) {
        .blob, .blob_soft => null,
        .marking, .paint_line => 13,
        .mud, .sandbag => 11,
        .concrete, .f_floor => if (slab) 12 else 5,
        .f_grey, .f_grey_dark, .tarmac => 5,
        .f_metal, .pole, .f_rail, .f_pipe => 15,
        .wood, .beam, .frame, .f_crate, .f_wood_pallet => 4,
        .cloth_red, .cloth_blue, .cloth_yellow, .tent, .flag_cloth => 7,
        .shutter => 6,
        else => 0,
    };
}

fn ribbon(b: *Builder, sg: [4]f32, off: f32, w: f32, lift: f32, color: palette.Rgb) void {
    const t = shared.terrain;
    const dx = sg[2] - sg[0];
    const dz = sg[3] - sg[1];
    const len = @sqrt(dx * dx + dz * dz);
    const ux = dx / len;
    const uz = dz / len;
    const px = -uz;
    const pz = ux;
    const steps: u32 = @intFromFloat(@ceil(len / 3));
    var i: u32 = 0;

    b.style = .{ .color = color };

    while (i < steps) : (i += 1) {
        const a = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(steps)) * len;
        const c = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(steps)) * len;
        var q: [4]Vec3 = undefined;

        for ([_]f32{ a, c }, 0..) |d, k| {
            for ([_]f32{ -1, 1 }, 0..) |sd, m| {
                const x = sg[0] + ux * d + px * (off + sd * w);
                const z = sg[1] + uz * d + pz * (off + sd * w);

                q[k * 2 + m] = vec(x, t.height(x, z) + lift, z);
            }
        }

        b.flat(q[0], q[2], q[3], .{ .y = 1 });
        b.flat(q[0], q[3], q[1], .{ .y = 1 });
    }
}

fn capRing(b: *Builder, cx: f32, cz: f32, r: f32) void {
    const t = shared.terrain;
    const n: u32 = 64;
    var i: u32 = 0;

    b.style = .{ .color = .{ 226, 220, 200 }, .glow = 30 };

    while (i < n) : (i += 1) {
        if (i % 4 == 3) continue;

        const a0 = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n)) * std.math.tau;
        const a1 = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(n)) * std.math.tau;
        var q: [4]Vec3 = undefined;

        for ([_]f32{ a0, a1 }, 0..) |a, k| {
            for ([_]f32{ r - 0.35, r + 0.35 }, 0..) |rr, m| {
                const x = cx + @cos(a) * rr;
                const z = cz + @sin(a) * rr;

                q[k * 2 + m] = vec(x, t.height(x, z) + 0.1, z);
            }
        }

        b.flat(q[0], q[2], q[3], .{ .y = 1 });
        b.flat(q[0], q[3], q[1], .{ .y = 1 });
    }
}

fn roadRibbon(b: *Builder, sg: [4]f32) void {
    ribbon(b, sg, 0, 5.6, 0.12, .{ 158, 138, 108 });
    ribbon(b, sg, -2.4, 0.55, 0.15, .{ 128, 110, 86 });
    ribbon(b, sg, 2.4, 0.55, 0.15, .{ 128, 110, 86 });
}

fn indoor(x: f32, z: f32) bool {
    return shared.terrain.current == .facility and @abs(x) < 57 and @abs(z) < 45;
}

fn underHangar(x: f32, z: f32, cell: f32) bool {
    return indoor(x, z) and indoor(x + cell, z + cell);
}

const buried_road: f32 = 5.6;

fn underRaceway(x: f32, z: f32, cell: f32) bool {
    const t = shared.terrain;

    if (t.current != .forest_race and t.current != .desert_race and t.current != .neon_race) return false;

    return t.roadDistance(x, z) < buried_road and
        t.roadDistance(x + cell, z) < buried_road and
        t.roadDistance(x, z + cell) < buried_road and
        t.roadDistance(x + cell, z + cell) < buried_road;
}

pub fn racewayBed() ?rl.Mesh {
    const t = shared.terrain;

    if (t.current != .forest_race and t.current != .desert_race and t.current != .neon_race) return null;

    known_round +%= 1;

    const cells: usize = @intFromFloat(@ceil(t.half * 2 / t.facet));
    var b: Builder = .{};

    for (0..cells) |i| {
        const x = -t.half + @as(f32, @floatFromInt(i)) * t.facet;

        for (0..cells) |j| {
            const z = -t.half + @as(f32, @floatFromInt(j)) * t.facet;

            if (underRaceway(x, z, t.facet)) terrainCell(&b, x, z, t.facet);
        }
    }

    return b.finish();
}

fn prismColor(x: f32, z: f32) palette.Rgb {
    const r = @sqrt(x * x + z * z);
    const centre = 1 - std.math.clamp(r / 120, 0, 1);
    const cell = @mod(@floor(x / 7) + @floor(z / 7), 2);
    const k = 0.58 + centre * centre * 0.5 + cell * 0.02;

    return .{
        @intFromFloat(std.math.clamp(112 * k, 0, 255)),
        @intFromFloat(std.math.clamp(176 * k, 0, 255)),
        @intFromFloat(std.math.clamp(182 * k, 0, 255)),
    };
}

fn facilityColor(x: f32, z: f32) palette.Rgb {
    const t = shared.terrain;
    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const h = t.height(x, z);
    const vary = 0.95 + t.fbm(x * 0.09, z * 0.09) * 0.1;
    const light = vary + n.x * 0.05 - n.z * 0.03;
    const patch = t.fbm(x * 0.025 + 9, z * 0.025 - 31);
    const yard = @abs(x) < t.compound[0] + 4 and @abs(z) < t.compound[1] + 4;

    if (slope > 0.4 or h > 26) {
        const top = std.math.clamp((h - 20) / 40, 0, 1);

        return shade(.{ 150 + top * 36, 128 + top * 32, 104 + top * 28 }, light);
    }

    if (slope > 0.22 or h > 10) return shade(.{ 158, 142, 110 }, light);

    if (yard) {
        if (patch > 0.62) return shade(.{ 122, 118, 104 }, vary);

        return shade(.{ 132, 127, 112 }, vary);
    }

    if (patch > 0.6) return shade(.{ 156, 142, 108 }, light);

    if (patch < 0.32) return shade(.{ 150, 142, 104 }, light);

    return shade(.{ 166, 150, 116 }, light);
}

var water_level: f32 = 0;

fn mix3(a: [3]f32, c: [3]f32, k: f32) [3]f32 {
    const q = std.math.clamp(k, 0, 1);

    return .{ a[0] + (c[0] - a[0]) * q, a[1] + (c[1] - a[1]) * q, a[2] + (c[2] - a[2]) * q };
}

fn valleyColor(x: f32, z: f32) palette.Rgb {
    const t = shared.terrain;
    const n = t.normal(x, z);
    const h = t.height(x, z);
    const rel = h - t.valleyFloor(x, z);
    const vary = 0.95 + t.fbm(x * 0.09, z * 0.09) * 0.1;
    const light = vary + n.x * 0.05 - n.z * 0.02;
    const d = t.roadDistance(x, z);
    const rd = @abs(x - t.riverLine(z));
    const wet = t.riverSpan(z) > 0.3;

    if (d < t.road_half - 2) return shade(.{ 136, 118, 92 }, light);

    if (d < t.road_half) return shade(.{ 140, 132, 92 }, light);

    if (t.baseMask(x, z) > 0.5) return shade(if (t.fbm(x * 0.05, z * 0.05) > 0.55) .{ 154, 148, 104 } else .{ 122, 132, 84 }, light);

    if (h > 66 + t.fbm(x * 0.04, z * 0.04) * 14 and n.y > 0.5) return shade(.{ 220, 221, 218 }, 0.98 + vary * 0.04);

    if (rel > 2.2) {
        const k = rel / 70;
        const band = @mod(@floor(rel / 6), 2);
        const rock = if (k < 0.5) mix3(.{ 150, 116, 88 }, .{ 128, 124, 116 }, k * 2) else mix3(.{ 128, 124, 116 }, .{ 112, 120, 132 }, k * 2 - 1);
        const banded = if (band > 0.5) mix3(rock, .{ 176, 160, 132 }, 0.22) else rock;

        if ((n.y > 0.86 and rel < 52) or (n.y > 0.7 and rel < 14)) return shade(if (t.fbm(x * 0.05 + 3, z * 0.05) > 0.62) .{ 154, 148, 104 } else mix3(.{ 96, 118, 72 }, .{ 118, 132, 82 }, rel / 30), light);

        return shade(if (n.y < 0.55) mix3(banded, .{ 79, 81, 84 }, 0.45) else banded, light);
    }

    if (wet and rd < 8) return shade(.{ 169, 156, 126 }, light);

    const fields = [_][3]f32{ .{ 107, 127, 79 }, .{ 92, 116, 70 }, .{ 128, 140, 86 }, .{ 154, 148, 104 }, .{ 116, 132, 80 } };
    const along = z - t.roadLine(z) * 0.2;
    const fx: i32 = @intFromFloat(@floor((x - t.roadLine(z)) / 16));
    const fz: i32 = @intFromFloat(@floor(along / 22));
    const pick: usize = @intCast(@mod(fx * 7 + fz * 13 + @divFloor(fz * fx, 3), 5));

    const verge = mix3(.{ 128, 134, 86 }, fields[pick], t.smooth(t.road_half + 1.0, t.road_half + 4.0, d));

    return shade(mix3(.{ 158, 138, 108 }, verge, t.smooth(t.road_half - 1.5, t.road_half + 1.0, d)), light);
}

fn ivWorld(b: *Builder) void {
    const t = shared.terrain;

    if (t.current == .islands) return;

    var z: f32 = -190;
    var k: u32 = 0;

    while (z < 238) : ({
        z += 4;
        k += 1;
    }) {
        const s0 = t.riverSpan(z);
        const s1 = t.riverSpan(z + 4);

        if (s0 < 0.05 and s1 < 0.05) continue;

        const x0 = t.riverLine(z);
        const x1 = t.riverLine(z + 4);
        const y0 = t.valleyFloor(x0, z) - 1.0;
        const y1 = t.valleyFloor(x1, z + 4) - 1.0;
        const w0 = 5.0 * s0;
        const w1 = 5.0 * s1;
        const cuts = [_]f32{ -1, -0.55, 0.55, 1 };

        for (0..3) |j| {
            const a0 = cuts[j];
            const a1 = cuts[j + 1];
            const edge = j != 1;

            b.style = .{ .color = if (edge) .{ 94, 154, 148 } else .{ 47, 94, 104 }, .glow = if (edge) 30 else 20 };
            b.flat(vec(x0 + w0 * a0, y0, z), vec(x1 + w1 * a0, y1, z + 4), vec(x1 + w1 * a1, y1, z + 4), .{ .y = 1 });
            b.flat(vec(x0 + w0 * a0, y0, z), vec(x1 + w1 * a1, y1, z + 4), vec(x0 + w0 * a1, y0, z), .{ .y = 1 });
        }

        if (k % 3 == 0) {
            const off = @sin(z * 0.7) * w0 * 0.3;

            b.style = .{ .color = .{ 176, 206, 200 }, .glow = 50 };
            b.flat(vec(x0 + off - 0.5, y0 + 0.02, z + 0.6), vec(x0 + off - 0.2, y0 + 0.02, z + 2.6), vec(x0 + off + 0.5, y0 + 0.02, z + 2.4), .{ .y = 1 });
        }
    }

    flush(b);
}

pub fn groundColor(x: f32, z: f32) palette.Rgb {
    const t = shared.terrain;

    if (shared.maps.current()) |d| return d.ground(x, z);

    switch (t.current) {
        .town => {},
        .valley => return valleyColor(x, z),
        .facility => return facilityColor(x, z),
        .conquest => return conquestColor(x, z),
        .prism => return prismColor(x, z),
        .courtyard => return .{ 228, 228, 224 },
        else => {},
    }

    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const box = @max(@abs(x), @abs(z));
    const paved = box < t.town - 1;
    const vary = t.fbm(x * 0.09, z * 0.09);
    const dirt = t.fbm(x * 0.035 + 31, z * 0.035 - 17);

    if (paved) {
        const g: u8 = @intFromFloat(150 + vary * 30);

        return .{ g, g, @intFromFloat(@as(f32, @floatFromInt(g)) * 0.97) };
    }

    if (slope > 0.42 or t.height(x, z) > 24) return .{ @intFromFloat(92 + vary * 24), @intFromFloat(90 + vary * 22), @intFromFloat(84 + vary * 20) };

    if (slope > 0.25 or t.height(x, z) > 12) return .{ @intFromFloat(88 + vary * 30), @intFromFloat(110 + vary * 30), @intFromFloat(62 + vary * 20) };

    if (dirt > 0.62) return .{ @intFromFloat(140 + vary * 25), @intFromFloat(108 + vary * 20), @intFromFloat(72 + vary * 15) };

    return .{ @intFromFloat(84 + vary * 46), @intFromFloat(136 + vary * 42), @intFromFloat(52 + vary * 24) };
}

fn buildWorld() rl.Mesh {
    const t = shared.terrain;
    var b: Builder = .{};

    if (t.current == .courtyard) {
        b.style = .{ .color = .{ 226, 204, 168 } };
        b.flat(vec(0, -40, 0), vec(0, -40, 1), vec(1, -40, 1), .{ .y = 1 });

        return b.finish();
    }

    if (t.current == .valley or t.current == .islands) {
        ivWorld(&b);

        return b.finish();
    }

    if (t.current == .desert) return b.finish();

    if (t.current == .conquest) {
        b.style = .{ .color = .{ 52, 150, 168 }, .glow = 40 };
        b.cylinder(vec(t.oasis[0], water_level - 0.4, t.oasis[1]), vec(t.oasis[0], water_level, t.oasis[1]), 12.5, 24, true);

        for (t.conquestSegments()) |sg| roadRibbon(&b, sg);

        for (shared.world.capture_points) |cp| capRing(&b, cp.pos.x, cp.pos.z, cp.radius);

        return b.finish();
    }

    if (shared.maps.current() != null) {
        for (shared.world.structures, 0..) |st, i| {
            if (!outreaches(st)) continue;

            assets.pace();
            flush(&b);
            chunkPiece(&b, i, st);
        }

        return b.finish();
    }

    const faceted = t.current != .town;
    const cell: f32 = if (faceted) t.facet else 2;

    water_level = t.rawHeight(t.oasis[0] + 12, t.oasis[1]) - 0.6;
    var x: f32 = -t.half;

    if (t.current == .facility) x = t.half;

    while (x < t.half) : (x += cell) {
        var z: f32 = -t.half;

        assets.pace();

        while (z < t.half) : (z += cell) {
            const p00 = vec(x, t.height(x, z), z);
            const p10 = vec(x + cell, t.height(x + cell, z), z);
            const p01 = vec(x, t.height(x, z + cell), z + cell);
            const p11 = vec(x + cell, t.height(x + cell, z + cell), z + cell);
            const n00 = t.normal(x, z);
            const n10 = t.normal(x + cell, z);
            const n01 = t.normal(x, z + cell);
            const n11 = t.normal(x + cell, z + cell);

            if (t.current == .islands) {
                const low = t.void_floor + 1;

                if (p00.y > low and p01.y > low and p11.y > low) {
                    b.style = .{ .color = groundColor(x + cell * 0.3, z + cell * 0.7) };
                    b.flat(p00, p01, p11, .{ .y = 1 });
                }

                if (p00.y > low and p11.y > low and p10.y > low) {
                    b.style = .{ .color = groundColor(x + cell * 0.7, z + cell * 0.3) };
                    b.flat(p00, p11, p10, .{ .y = 1 });
                }

                continue;
            }

            if (faceted) {
                b.style = .{ .color = groundColor(x + cell * 0.3, z + cell * 0.7) };
                b.flat(p00, p01, p11, .{ .y = 1 });
                b.style = .{ .color = groundColor(x + cell * 0.7, z + cell * 0.3) };
                b.flat(p00, p11, p10, .{ .y = 1 });

                continue;
            }

            b.style = .{ .color = groundColor(x + cell * 0.5, z + cell * 0.5) };
            b.tri(p00, p01, p11, n00, n01, n11, .{ .y = 1 });
            b.tri(p00, p11, p10, n00, n11, n10, .{ .y = 1 });
        }
    }

    structures(&b);

    if (t.current == .desert) {
        b.style = .{ .color = .{ 52, 150, 168 }, .glow = 40 };
        b.cylinder(vec(t.oasis[0], water_level - 0.4, t.oasis[1]), vec(t.oasis[0], water_level, t.oasis[1]), 12.5, 24, true);
    }

    return b.finish();
}

fn toneBase(tone: shared.world.Tone) [3]f32 {
    return switch (tone) {
        .mud => .{ 172, 136, 98 },
        .house => .{ 184, 150, 108 },
        .roof => .{ 118, 94, 70 },
        .ruin => .{ 214, 156, 100 },
        .adobe => .{ 226, 196, 142 },
        .floor => .{ 178, 146, 100 },
        .stair => .{ 206, 176, 118 },
        .beam => .{ 112, 74, 44 },
        .wood => .{ 122, 80, 46 },
        .cloth_red => .{ 196, 98, 62 },
        .cloth_blue => .{ 70, 128, 132 },
        .cloth_yellow => .{ 214, 164, 72 },
        .f_floor => .{ 142, 140, 134 },
        .f_floor_dark => .{ 124, 122, 116 },
        .f_line => .{ 196, 176, 110 },
        .f_mint => .{ 172, 172, 164 },
        .f_mint_dark => .{ 146, 152, 140 },
        .f_grey => .{ 172, 170, 164 },
        .f_grey_dark => .{ 140, 140, 136 },
        .f_hazard => .{ 184, 152, 72 },
        .f_black => .{ 98, 100, 100 },
        .f_rail => .{ 184, 152, 72 },
        .f_light => .{ 236, 226, 196 },
        .f_screen => .{ 58, 80, 86 },
        .f_metal => .{ 142, 144, 140 },
        .f_ceiling => .{ 156, 154, 146 },
        .f_crate => .{ 150, 124, 84 },
        .f_crate_teal => .{ 88, 112, 112 },
        .f_container_red => .{ 150, 86, 58 },
        .f_container_blue => .{ 74, 112, 116 },
        .f_vault => .{ 120, 128, 132 },
        .f_red_light => .{ 200, 70, 54 },
        .f_pipe => .{ 120, 124, 122 },
        .f_pipe_red => .{ 150, 70, 52 },
        .f_barrel => .{ 90, 110, 116 },
        .f_barrel_red => .{ 140, 70, 50 },
        .f_rubber => .{ 44, 44, 46 },
        .f_sign => .{ 214, 208, 192 },
        .f_stain => .{ 70, 72, 70 },
        .f_wood_pallet => .{ 150, 112, 70 },
        .f_panel => .{ 110, 128, 118 },
        .olive => .{ 112, 118, 74 },
        .sandbag => .{ 186, 164, 116 },
        .concrete => .{ 168, 164, 154 },
        .tarmac => .{ 70, 72, 74 },
        .marking => .{ 236, 232, 214 },
        .cap_ring => .{ 250, 250, 245 },
        .flag_cloth => .{ 236, 236, 230 },
        .pole => .{ 92, 96, 100 },
        .rust => .{ 150, 84, 46 },
        .char => .{ 44, 40, 38 },
        .tent => .{ 150, 140, 98 },
        .sign => .{ 46, 120, 70 },
        .trim => .{ 238, 220, 180 },
        .plinth => .{ 168, 132, 92 },
        .shutter => .{ 92, 138, 136 },
        .frame => .{ 120, 82, 50 },
        .tank => .{ 150, 156, 150 },
        .rug => .{ 168, 82, 60 },
        .leaf => .{ 112, 146, 70 },
        .pot => .{ 186, 108, 70 },
        .scuff => .{ 112, 108, 96 },
        .scuff_soft => .{ 122, 118, 104 },
        .paint_line => .{ 196, 176, 110 },
        .blob => .{ 0, 0, 0 },
        .blob_soft => .{ 0, 0, 0 },
    };
}

fn structures(b: *Builder) void {
    for (shared.world.structures, 0..) |st, i| {
        const base = if (st.tone == .blob or st.tone == .blob_soft) toneBase(.f_floor_dark) else toneBase(st.tone);
        const k: f32 = switch (st.tone) {
            .mud, .house, .roof, .ruin => 0.94 + @as(f32, @floatFromInt(i % 5)) * 0.03,
            else => 1,
        };

        const glow: u8 = switch (st.tone) {
            .f_light => 140,
            .f_ceiling => 40,
            .f_screen => 80,
            .f_red_light => 110,
            else => 0,
        };

        if (shared.terrain.current == .facility) {
            const c = st.min.add(st.max).scale(0.5);

            if (!indoor(c.x, c.z)) continue;

            facilityPiece(b, st, base, glow, i);

            continue;
        }

        if (shared.terrain.current == .desert) {
            flush(b);
            desertPiece(b, st, base);

            continue;
        }

        b.style = .{ .color = shade(base, k), .glow = glow };
        b.box(st.min.add(st.max).scale(0.5), Basis.world, st.max.sub(st.min).scale(0.5));
    }
}

var extra: [24]rl.Mesh = undefined;
var extra_n: usize = 0;

pub fn extraMeshes() []const rl.Mesh {
    return extra[0..extra_n];
}

fn flush(b: *Builder) void {
    if (!b.full() or extra_n >= extra.len) return;

    extra[extra_n] = b.finish();
    extra_n += 1;
}

const plasters = [_][3]f32{
    .{ 226, 196, 142 },
    .{ 232, 208, 162 },
    .{ 214, 178, 128 },
    .{ 222, 186, 150 },
    .{ 206, 184, 140 },
};

const shutters = [_][3]f32{
    .{ 92, 138, 136 },
    .{ 112, 124, 92 },
    .{ 150, 104, 72 },
    .{ 96, 118, 140 },
    .{ 132, 120, 90 },
};

fn desertPiece(b: *Builder, st: shared.world.Structure, base: [3]f32) void {
    const size = st.max.sub(st.min);
    const t = @min(st.tint, plasters.len - 1);
    const col: [3]f32 = if (hookColor(st)) |c| c else switch (st.tone) {
        .adobe => plasters[t],
        .trim => .{ @min(255, plasters[t][0] * 1.06), @min(255, plasters[t][1] * 1.06), @min(255, plasters[t][2] * 1.07) },
        .plinth => .{ plasters[t][0] * 0.76, plasters[t][1] * 0.72, plasters[t][2] * 0.68 },
        .shutter => shutters[t],
        else => base,
    };
    const m = @min(size.x, @min(size.y, size.z));
    const flat_face = st.tone == .adobe or st.tone == .floor or st.tone == .plinth;
    const bevel: f32 = if (flat_face) 0 else if (m > 0.2) 0.03 else 0.0;
    const ground = shared.terrain.height((st.min.x + st.max.x) / 2, (st.min.z + st.max.z) / 2);

    b.style = .{ .color = .{ @intFromFloat(col[0]), @intFromFloat(col[1]), @intFromFloat(col[2]) }, .layer = decoLayer(st, size) };
    b.grime = if (flat_face or size.y > 0.6) .{ .floor = ground, .dark = 0.16, .span = 9 } else null;
    defer b.grime = null;

    if (bevel > 0) b.bevelBox(st.min, st.max, bevel) else b.box(st.min.add(st.max).scale(0.5), Basis.world, size.scale(0.5));
}

fn facilityPiece(b: *Builder, st: shared.world.Structure, base: [3]f32, glow: u8, i: usize) void {
    flush(b);

    const h = (i *% 2654435761) % 1000;
    const vary = 0.95 + @as(f32, @floatFromInt(h)) / 1000.0 * 0.1;
    const size = st.max.sub(st.min);
    const lo = st.min;
    const hi = st.max;

    b.style = .{ .color = shade(base, vary), .glow = glow };
    b.grime = if (glow > 0) null else .{ .ceiling = 16 };
    defer b.grime = null;

    switch (st.tone) {
        .f_pipe, .f_pipe_red => {
            const c = lo.add(hi).scale(0.5);
            const r = @min(size.x, @min(size.y, size.z)) * 0.5;
            var a = c;
            var z = c;

            if (size.x >= size.y and size.x >= size.z) {
                a.x = lo.x;
                z.x = hi.x;
            } else if (size.y >= size.z) {
                a.y = lo.y;
                z.y = hi.y;
            } else {
                a.z = lo.z;
                z.z = hi.z;
            }

            b.cylinder(a, z, r, 12, true);
        },
        .f_barrel, .f_barrel_red => {
            const c = lo.add(hi).scale(0.5);
            const r = @min(size.x, size.z) * 0.5;

            b.cylinder(vec(c.x, lo.y, c.z), vec(c.x, hi.y, c.z), r, 16, true);
            b.style = .{ .color = shade(base, 0.7) };
            b.cylinder(vec(c.x, lo.y + size.y * 0.3, c.z), vec(c.x, lo.y + size.y * 0.34, c.z), r * 1.03, 16, false);
            b.cylinder(vec(c.x, lo.y + size.y * 0.66, c.z), vec(c.x, lo.y + size.y * 0.7, c.z), r * 1.03, 16, false);
        },
        .f_stain, .f_line, .f_sign => b.box(lo.add(hi).scale(0.5), Basis.world, size.scale(0.5)),
        else => {
            const m = @min(size.x, @min(size.y, size.z));
            const bevel: f32 = if (m > 2) 0.07 else if (m > 0.5) 0.04 else 0.012;

            b.bevelBox(lo, hi, bevel);
        },
    }
}

fn floorTiles(b: *Builder, min: Vec3, max: Vec3) void {
    const tile: f32 = 4;
    var z = min.z;
    var row: u32 = 0;

    while (z < max.z) : ({
        z += tile;
        row += 1;
    }) {
        var x = min.x;
        var col: u32 = 0;

        while (x < max.x) : ({
            x += tile;
            col += 1;
        }) {
            b.paint(if ((row + col) % 2 == 0) .floor else .floor_alt);
            b.quad(vec(x, max.y, z), vec(x, max.y, z + tile), vec(x + tile, max.y, z + tile), vec(x + tile, max.y, z), .{ .y = 1 });
        }
    }
}

pub var floor_level: f32 = -1e9;
const horizon_reach: f32 = 4000;

fn buildBackdrop() rl.Mesh {
    var b: Builder = .{};
    const hill_paints = [_]Paint{ .green, .mint, .teal, .lavender, .grass };
    var i: u32 = 0;

    const def = shared.maps.current();

    b.style = .{ .color = if (def) |d| d.backdrop else switch (shared.terrain.current) {
        .town => .{ 120, 196, 110 },
        .valley => .{ 150, 128, 100 },
        .facility => .{ 150, 148, 120 },
        .conquest => .{ 214, 168, 112 },
        .prism => .{ 120, 190, 196 },
        .courtyard => .{ 226, 204, 168 },
        else => .{ 150, 140, 120 },
    } };

    // On wet maps the backdrop is the actual water surface. A single
    // horizontal sheet replaces the capped cylinder and its buried sides.
    if (shared.terrain.sea()) |s| {
        const radius = if (s.open) horizon_reach else shared.terrain.half;
        const y = s.level;
        floor_level = y;
        b.quad(vec(-radius, y, -radius), vec(-radius, y, radius), vec(radius, y, radius), vec(radius, y, -radius), .{ .y = 1 });
        return b.finish();
    }

    const floor_y: f32 = if (def) |d| shared.maps.api.floorBelow(d) else switch (shared.terrain.current) {
        .valley => -8,
        else => -0.2,
    };

    floor_level = floor_y + 0.15;

    const sea_radius: f32 = @max(260, shared.terrain.half * 2.4);

    if (def != null and def.?.mode == .combat) {
        const edge = shared.terrain.half;

        b.quad(vec(-edge, floor_level, -edge), vec(-edge, floor_level, edge), vec(edge, floor_level, edge), vec(edge, floor_level, -edge), .{ .y = 1 });
    } else b.cylinder(vec(0, floor_y, 0), vec(0, floor_y + 0.15, 0), sea_radius, 48, true);

    while (i < 0) : (i += 1) {
        const fi: f32 = @floatFromInt(i);
        const ang = fi * 0.1428 + @sin(fi * 2.3) * 0.05;
        const dist = 85 + @mod(fi * 37, 70);
        const height = 14 + @mod(fi * 23, 26);
        const radius = 18 + @mod(fi * 13, 22);
        const base = vec(@sin(ang) * dist, -0.1, @cos(ang) * dist);

        b.paint(hill_paints[i % hill_paints.len]);
        b.cone(base, base.add(.{ .y = height }), radius, 9);
    }

    return b.finish();
}

fn buildClouds() rl.Mesh {
    var b: Builder = .{};
    var i: u32 = 0;

    b.glowing(.white, 120);

    while (i < 14) : (i += 1) {
        const fi: f32 = @floatFromInt(i);
        const ang = fi * 0.449 + 0.3;
        const dist = 60 + @mod(fi * 31, 70);
        const center = vec(@sin(ang) * dist, 34 + @mod(fi * 7, 14), @cos(ang) * dist);
        var k: u32 = 0;

        while (k < 4) : (k += 1) {
            const fk: f32 = @floatFromInt(k);
            const off = vec((fk - 1.5) * 4.5, @sin(fk * 2.1) * 1.2, @cos(fk * 1.7) * 2);

            b.sphere(center.add(off), 4 + @mod(fk * 1.7 + fi, 2.5), 8, 12);
        }
    }

    return b.finish();
}

const body_paint: Paint = .dark;
const metal: Paint = .steel;

fn classPaint(c: weapons.Class) Paint {
    return switch (c) {
        .pistol => .orange,
        .smg => .teal,
        .rifle => .coral,
        .dmr => .mint,
        .sniper => .blue,
        .shotgun => .red,
        .lmg => .yellow,
        .launcher => .orange,
        .special => .purple,
        .melee => .red,
    };
}

fn part(b: *Builder, p: Paint, x: f32, y: f32, z: f32, hx: f32, hy: f32, hz: f32) void {
    b.paint(p);
    b.box(vec(x, y, z), Basis.world, vec(hx, hy, hz));
}

fn tube(b: *Builder, p: Paint, z0: f32, z1: f32, y: f32, radius: f32) void {
    b.paint(p);
    b.cylinder(vec(0, y, z0), vec(0, y, z1), radius, 12, true);
}

fn rod(b: *Builder, p: Paint, a: Vec3, c: Vec3, radius: f32) void {
    b.paint(p);
    b.cylinder(a, c, radius, 10, true);
}

fn shape(b: *Builder, p: Paint, half: f32, pts: []const [2]f32) void {
    b.paint(p);
    b.slab(0, pts, half, @min(half * 0.45, 0.006));
}

fn grip(b: *Builder, p: Paint, z: f32, y: f32) void {
    shape(b, p, 0.016, &.{ .{ z - 0.02, y }, .{ z + 0.022, y }, .{ z + 0.046, y - 0.1 }, .{ z + 0.034, y - 0.112 }, .{ z + 0.004, y - 0.106 } });
}

fn trigger(b: *Builder, z: f32, y: f32) void {
    shape(b, .dark, 0.006, &.{ .{ z - 0.07, y - 0.032 }, .{ z - 0.016, y - 0.032 }, .{ z - 0.016, y - 0.04 }, .{ z - 0.07, y - 0.04 } });
    shape(b, .dark, 0.006, &.{ .{ z - 0.074, y }, .{ z - 0.066, y }, .{ z - 0.066, y - 0.04 }, .{ z - 0.074, y - 0.036 } });
    shape(b, .steel, 0.004, &.{ .{ z - 0.046, y }, .{ z - 0.038, y }, .{ z - 0.034, y - 0.026 }, .{ z - 0.042, y - 0.024 } });
}

fn optic(b: *Builder, o: weapons.Optic, h: f32, body: f32) void {
    const top = h + 0.004;

    switch (o) {
        .iron => {
            part(b, body_paint, 0, top + 0.01, -body * 0.9, 0.004, 0.01, 0.004);
            part(b, body_paint, 0, top + 0.008, body * 0.6, 0.012, 0.008, 0.004);
        },
        .dot => {
            part(b, body_paint, 0, top + 0.016, -body * 0.15, 0.013, 0.016, 0.024);
            b.glowing(.red, 255);
            b.box(vec(0, top + 0.02, -body * 0.15 - 0.025), Basis.world, vec(0.008, 0.008, 0.002));
        },
        .holo => {
            part(b, body_paint, 0, top + 0.008, -body * 0.15, 0.016, 0.008, 0.03);
            part(b, body_paint, 0.014, top + 0.03, -body * 0.15 - 0.022, 0.003, 0.018, 0.004);
            part(b, body_paint, -0.014, top + 0.03, -body * 0.15 - 0.022, 0.003, 0.018, 0.004);
            part(b, body_paint, 0, top + 0.046, -body * 0.15 - 0.022, 0.016, 0.003, 0.004);
        },
        .scope2, .scope4, .scope8, .scope12 => {
            const len: f32 = switch (o) {
                .scope2 => 0.07,
                .scope4 => 0.1,
                else => 0.14,
            };
            const r: f32 = switch (o) {
                .scope2 => 0.017,
                .scope4 => 0.02,
                else => 0.023,
            };
            const y = top + r + 0.012;

            part(b, body_paint, 0, top + 0.006, -body * 0.1, 0.008, 0.008, len * 0.6);
            tube(b, body_paint, -body * 0.1 + len, -body * 0.1 - len, y, r);
            tube(b, metal, -body * 0.1 - len, -body * 0.1 - len - 0.03, y, r * 1.35);
            tube(b, metal, -body * 0.1 + len, -body * 0.1 + len + 0.02, y, r * 1.15);
            b.glowing(.blue, 180);
            b.cylinder(vec(0, y, -body * 0.1 - len - 0.03), vec(0, y, -body * 0.1 - len - 0.032), r * 1.2, 12, true);
        },
    }
}

fn magazine(b: *Builder, m: weapons.Mag, h: f32, body: f32, accent: Paint) void {
    const z = -body * 0.3;
    const y = -h;

    switch (m) {
        .none => {},
        .box => shape(b, body_paint, 0.013, &.{ .{ z - 0.022, y }, .{ z + 0.02, y }, .{ z + 0.028, y - 0.09 }, .{ z + 0.022, y - 0.096 }, .{ z - 0.016, y - 0.096 }, .{ z - 0.022, y - 0.09 } }),
        .curved => shape(b, body_paint, 0.013, &.{ .{ z - 0.022, y }, .{ z + 0.02, y }, .{ z + 0.03, y - 0.05 }, .{ z + 0.02, y - 0.11 }, .{ z - 0.026, y - 0.1 }, .{ z - 0.032, y - 0.05 } }),
        .drum => {
            b.paint(accent);
            b.cylinder(vec(-0.026, y - 0.045, z), vec(0.026, y - 0.045, z), 0.048, 24, true);
            b.paint(body_paint);
            b.cylinder(vec(-0.03, y - 0.045, z), vec(0.03, y - 0.045, z), 0.018, 16, true);
        },
        .tube => tube(b, metal, -body, -body - 0.2, -h * 0.6, 0.012),
        .belt => {
            shape(b, body_paint, 0.024, &.{ .{ z - 0.04, y + 0.01 }, .{ z + 0.04, y + 0.01 }, .{ z + 0.044, y - 0.07 }, .{ z - 0.044, y - 0.07 } });
            part(b, .yellow, -0.03, y + 0.02, z - 0.01, 0.01, 0.012, 0.03);
        },
    }
}

fn firearm(b: *Builder, s: weapons.Spec) void {
    const l = s.look;
    const h = l.height;
    const body = l.body;
    const accent = classPaint(s.class);
    const gz = body * 0.45;
    const radius: f32 = switch (s.class) {
        .shotgun => 0.016,
        .lmg => 0.013,
        .sniper => 0.011,
        else => 0.01,
    };

    if (s.class == .pistol) {
        shape(b, body_paint, 0.018, &.{ .{ -body, -h }, .{ body, -h }, .{ body, h * 0.3 }, .{ -body, h * 0.3 } });
        shape(b, accent, 0.021, &.{ .{ -body, h * 0.3 }, .{ body, h * 0.3 }, .{ body, h + 0.016 }, .{ body * 0.82, h + 0.026 }, .{ -body * 0.9, h + 0.026 }, .{ -body, h + 0.012 } });
        grip(b, body_paint, body * 0.5, -h + 0.01);
        trigger(b, body * 0.5, -h);
    } else {
        shape(b, body_paint, 0.022, &.{ .{ -body, -h }, .{ body * 0.9, -h }, .{ body, -h * 0.3 }, .{ body, h * 0.7 }, .{ body * 0.85, h }, .{ -body * 0.8, h }, .{ -body, h * 0.55 } });
        shape(b, accent, 0.0232, &.{ .{ -body * 0.7, h * 0.1 }, .{ body * 0.7, h * 0.1 }, .{ body * 0.76, h * 0.45 }, .{ -body * 0.76, h * 0.45 } });
        shape(b, metal, 0.009, &.{ .{ -body * 0.75, h }, .{ body * 0.7, h }, .{ body * 0.66, h + 0.012 }, .{ -body * 0.71, h + 0.012 } });
        grip(b, body_paint, gz, -h + 0.01);
        trigger(b, gz, -h);
    }

    if (s.spinup > 0) {
        var i: u32 = 0;

        while (i < 6) : (i += 1) {
            const ang = @as(f32, @floatFromInt(i)) * 1.0472;
            const off = vec(@cos(ang) * 0.022, @sin(ang) * 0.022, 0);

            rod(b, metal, vec(off.x, off.y, -body), vec(off.x, off.y, -body - l.barrel), 0.008);
        }

        b.paint(accent);
        b.cylinder(vec(0, 0, -body - l.barrel * 0.4), vec(0, 0, -body - l.barrel * 0.5), 0.036, 20, true);
        b.cylinder(vec(0, 0, -body - l.barrel * 0.9), vec(0, 0, -body - l.barrel * 0.95), 0.034, 20, true);
    } else {
        b.paint(metal);
        b.cylinder(vec(0, h * 0.25, -body), vec(0, h * 0.25, -body - l.barrel), radius, 16, true);
        b.paint(body_paint);
        b.cylinder(vec(0, h * 0.25, -body - l.barrel + 0.03), vec(0, h * 0.25, -body - l.barrel), radius * 1.45, 16, true);
        b.cone(vec(0, h * 0.25, -body - l.barrel + 0.03), vec(0, h * 0.25, -body - l.barrel + 0.05), radius * 1.45, 16);
    }

    if (s.class == .shotgun and s.mag == 2) {
        b.paint(metal);
        b.cylinder(vec(0, -h * 0.4, -body), vec(0, -h * 0.4, -body - l.barrel), radius, 16, true);
    }

    if (s.class == .shotgun and s.mag != 2) {
        b.paint(accent);
        b.cylinder(vec(0, -h * 0.45, -body - l.barrel * 0.25), vec(0, -h * 0.45, -body - l.barrel * 0.6), 0.02, 12, true);
    }

    if (l.guard) {
        b.paint(accent);
        b.cylinder(vec(0, h * 0.1, -body + 0.005), vec(0, h * 0.1, -body - l.barrel * 0.6), h * 0.95, 8, true);
        b.paint(metal);
        b.cylinder(vec(0, h * 0.1 + h * 0.9, -body), vec(0, h * 0.1 + h * 0.9, -body - l.barrel * 0.55), 0.006, 8, true);
    }

    if (l.stock > 0) {
        const st = l.stock;

        shape(b, accent, 0.017, &.{ .{ body - 0.005, h * 0.65 }, .{ body + st, h * 0.45 }, .{ body + st, -h * 1.6 }, .{ body + st * 0.7, -h * 1.7 }, .{ body - 0.005, -h * 0.5 } });
        shape(b, body_paint, 0.019, &.{ .{ body + st, h * 0.5 }, .{ body + st + 0.012, h * 0.5 }, .{ body + st + 0.012, -h * 1.65 }, .{ body + st, -h * 1.65 } });
    }

    magazine(b, l.mag, h, body, accent);
    if (!l.irons) optic(b, l.optic, h, body);
}

fn knife(b: *Builder) void {
    shape(b, .white, 0.004, &.{ .{ -0.015, 0.018 }, .{ -0.2, 0.018 }, .{ -0.27, 0.0 }, .{ -0.22, -0.016 }, .{ -0.015, -0.022 } });
    shape(b, .dark, 0.02, &.{ .{ -0.02, 0.032 }, .{ -0.008, 0.032 }, .{ -0.008, -0.034 }, .{ -0.02, -0.034 } });
    shape(b, .red, 0.013, &.{ .{ -0.008, 0.016 }, .{ 0.09, 0.012 }, .{ 0.1, 0.0 }, .{ 0.09, -0.018 }, .{ -0.008, -0.02 } });
}

fn launcher(b: *Builder, s: weapons.Spec) void {
    if (s.fire == .rocket) {
        tube(b, .mint, 0.32, -0.36, 0.02, 0.055);
        tube(b, .orange, -0.36, -0.42, 0.02, 0.065);
        tube(b, .dark, 0.32, 0.36, 0.02, 0.062);
        part(b, .dark, 0, -0.06, -0.06, 0.014, 0.05, 0.02);
        grip(b, .dark, 0.05, -0.02);
        part(b, .yellow, -0.07, 0.04, -0.12, 0.012, 0.025, 0.035);

        return;
    }

    tube(b, .dark, 0.1, -0.24, 0.0, 0.045);
    b.paint(.green);
    b.cylinder(vec(-0.05, -0.02, -0.06), vec(0.05, -0.02, -0.06), 0.06, 16, true);
    tube(b, .orange, -0.24, -0.28, 0.0, 0.05);
    grip(b, .dark, 0.06, -0.03);
    part(b, .green, 0, -0.02, 0.16, 0.018, 0.04, 0.07);
}

fn buildGun(s: weapons.Spec) rl.Mesh {
    var b: Builder = .{};

    switch (s.class) {
        .melee => knife(&b),
        .launcher => launcher(&b, s),
        else => firearm(&b, s),
    }

    return b.finish();
}

fn buildBand(p: Paint) rl.Mesh {
    var b: Builder = .{};

    b.glowing(p, 90);
    b.box(.{}, Basis.world, vec(0.024, 0.012, 0.03));

    return b.finish();
}

fn buildBeam(p: Paint) rl.Mesh {
    var b: Builder = .{};

    const segs: usize = 28;

    b.glowing(p, 70);

    for (0..segs) |i| {
        const a0 = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(segs)) * std.math.tau;
        const a1 = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(segs)) * std.math.tau;
        const r0: f32 = 0.38;
        const r1: f32 = 0.42;
        const y: f32 = -0.47;

        b.quad(vec(@cos(a0) * r0, y, @sin(a0) * r0), vec(@cos(a1) * r0, y, @sin(a1) * r0), vec(@cos(a1) * r1, y, @sin(a1) * r1), vec(@cos(a0) * r1, y, @sin(a0) * r1), .{ .y = 1 });
    }

    b.glowing(p, 25);
    b.cylinder(vec(0, -0.47, 0), vec(0, -0.05, 0), 0.006, 5, false);

    return b.finish();
}

fn buildDroneBody() rl.Mesh {
    var b: Builder = .{};

    b.paint(.white);
    b.sphere(.{}, 0.45, 12, 16);
    b.paint(.red);
    b.cylinder(vec(0, -0.12, 0), vec(0, 0.12, 0), 0.47, 20, true);
    b.paint(.dark);
    b.cylinder(vec(0, -0.05, -0.3), vec(0, -0.05, -0.5), 0.16, 16, true);
    b.glowing(.yellow, 255);
    b.sphere(vec(0, -0.05, -0.5), 0.1, 8, 12);

    b.paint(.dark);
    b.box(vec(0, 0.28, 0), Basis.world, vec(0.75, 0.035, 0.06));
    b.box(vec(0, 0.28, 0), Basis.world, vec(0.06, 0.035, 0.75));
    b.paint(.red);

    const tips = [_]Vec3{ vec(0.75, 0.28, 0), vec(-0.75, 0.28, 0), vec(0, 0.28, 0.75), vec(0, 0.28, -0.75) };

    for (tips) |t| b.cylinder(t, t.add(.{ .y = 0.1 }), 0.06, 12, true);

    return b.finish();
}

fn buildDroneRotor() rl.Mesh {
    var b: Builder = .{};

    b.paint(.steel);
    b.box(.{}, Basis.world, vec(0.28, 0.01, 0.035));
    b.box(.{}, Basis.world, vec(0.035, 0.01, 0.28));

    return b.finish();
}

fn buildRocket() rl.Mesh {
    var b: Builder = .{};

    b.paint(.white);
    b.cylinder(vec(0, 0, 0.25), vec(0, 0, -0.15), 0.07, 12, true);
    b.paint(.red);
    b.cone(vec(0, 0, -0.15), vec(0, 0, -0.32), 0.07, 12);
    b.paint(.orange);
    b.box(vec(0, 0, 0.22), Basis.world, vec(0.13, 0.008, 0.05));
    b.box(vec(0, 0, 0.22), Basis.world, vec(0.008, 0.13, 0.05));
    b.glowing(.yellow, 255);
    b.sphere(vec(0, 0, 0.3), 0.06, 6, 8);

    return b.finish();
}

fn buildRocketMotor() rl.Mesh {
    var b: Builder = .{};

    b.paint(.olive);
    b.cylinder(vec(0, 0, 0.1), vec(0, 0, 0.3), 0.021, 10, false);
    b.paint(.dark);
    b.cylinder(vec(0, 0, 0.3), vec(0, 0, 0.37), 0.017, 10, true);
    b.paint(.steel);
    b.box(vec(0, 0, 0.345), Basis.world, vec(0.045, 0.003, 0.03));
    b.box(vec(0, 0, 0.345), Basis.world, vec(0.003, 0.045, 0.03));

    return b.finish();
}

fn buildGrenade() rl.Mesh {
    var b: Builder = .{};

    b.paint(.green);
    b.sphere(.{}, 0.12, 8, 12);
    b.paint(.dark);
    b.cylinder(vec(0, 0.1, 0), vec(0, 0.17, 0), 0.04, 10, true);
    b.glowing(.red, 255);
    b.sphere(vec(0, 0.17, 0), 0.025, 4, 6);

    return b.finish();
}

fn buildOrb(p: Paint, glow: u8) rl.Mesh {
    var b: Builder = .{};

    b.glowing(p, glow);
    b.sphere(.{}, 0.16, 8, 12);

    return b.finish();
}

pub fn buildSky() rl.Mesh {
    // The camera is at the center. Normalizing the interpolated ray gives the
    // same sky direction on any enclosing surface, including these flat caps.
    const sides = 48;
    const radius = 500;
    const order = [_]usize{ 0, 2, 1, 1, 2, 4, 1, 4, 3, 3, 4, 5 };
    const vertices = sides * order.len;
    var positions: [vertices][3]f32 = undefined;
    var coords: [vertices][2]f32 = undefined;

    for (0..sides) |i| {
        const start_turn = @as(f32, @floatFromInt(i)) / sides;
        const end_turn = @as(f32, @floatFromInt(i + 1)) / sides;
        const a = 2 * std.math.pi * start_turn;
        const b = if (i + 1 == sides) 0 else 2 * std.math.pi * end_turn;
        const x0 = radius * @cos(a);
        const x1 = radius * @cos(b);
        const z0 = radius * @sin(a);
        const z1 = radius * @sin(b);
        const corners = [6][3]f32{ .{ 0, -radius, 0 }, .{ x0, -radius, z0 }, .{ x1, -radius, z1 }, .{ x0, radius, z0 }, .{ x1, radius, z1 }, .{ 0, radius, 0 } };
        const middle = (start_turn + end_turn) * 0.5;
        const longitude = [6]f32{ middle, start_turn, end_turn, start_turn, end_turn, middle };
        for (order, 0..) |corner, j| {
            positions[i * order.len + j] = corners[corner];
            coords[i * order.len + j] = .{ longitude[corner] + 0.5, 0 };
        }
    }

    var out = std.mem.zeroes(rl.Mesh);
    out.triangleCount = vertices / 3;
    out.vertexCount = vertices;
    out.vertices = @ptrCast(&positions);
    out.texcoords = @ptrCast(&coords);
    rl.UploadMesh(&out, false);
    out.vertices = null;
    out.texcoords = null;
    return out;
}

fn buildLimb(p: Paint, segments: u32) rl.Mesh {
    var b: Builder = .{};

    b.paint(p);
    b.cylinder(.{}, vec(0, 1, 0), 1, segments, true);

    return b.finish();
}

fn buildBlockGlove() rl.Mesh {
    var b: Builder = .{};

    b.paint(.glove);
    b.bevelBox(vec(-0.044, -0.04, -0.05), vec(0.044, 0.034, 0.042), 0.012);
    b.paint(.steel);
    b.bevelBox(vec(-0.046, 0.016, -0.056), vec(0.046, 0.04, -0.022), 0.007);
    b.paint(.glove);
    b.bevelBox(vec(-0.04, -0.034, -0.068), vec(0.04, 0.012, -0.046), 0.008);
    b.paint(.olive);
    b.bevelBox(vec(-0.048, -0.045, 0.038), vec(0.048, 0.04, 0.066), 0.008);

    return b.finish();
}

fn buildGlove() rl.Mesh {
    var b: Builder = .{};

    b.paint(.glove);
    b.sphere(vec(0, 0.004, 0.012), 0.036, 6, 12);
    b.cylinder(vec(-0.034, -0.006, -0.022), vec(0.034, -0.006, -0.022), 0.024, 12, true);
    b.sphere(vec(-0.034, -0.006, -0.022), 0.024, 5, 10);
    b.sphere(vec(0.034, -0.006, -0.022), 0.024, 5, 10);
    b.cylinder(vec(0.03, 0.02, 0.01), vec(0.02, 0.028, -0.03), 0.013, 10, true);
    b.paint(.olive);
    b.cylinder(vec(0, -0.012, 0.022), vec(0, -0.05, 0.045), 0.024, 14, true);

    return b.finish();
}

pub var ground_map: ?rl.Texture2D = null;
pub var ground_extent: f32 = 0;
pub var ground_pixels: []u8 = &.{};
pub var ground_n: usize = 0;

pub fn groundTexel(x: f32, z: f32) ?usize {
    if (ground_n == 0) return null;

    const s: f32 = @floatFromInt(ground_n);
    const fx = (x + ground_extent) / (2 * ground_extent) * s;
    const fz = (z + ground_extent) / (2 * ground_extent) * s;

    if (fx < 0 or fz < 0 or fx >= s or fz >= s) return null;

    return @as(usize, @intFromFloat(fz)) * ground_n + @as(usize, @intFromFloat(fx));
}

pub fn groundAt(x: f32, z: f32) ?palette.Rgb {
    const o = (groundTexel(x, z) orelse return null) * 4;

    return .{ ground_pixels[o], ground_pixels[o + 1], ground_pixels[o + 2] };
}

fn blobSmooth(x: f32, z: f32) f32 {
    if (blob_n == 0) return 0;

    const fx = x + shared.terrain.half - 0.5;
    const fz = z + shared.terrain.half - 0.5;
    const x0 = @floor(fx);
    const z0 = @floor(fz);
    const kx = fx - x0;
    const kz = fz - z0;
    const a = blobAt(x0 - shared.terrain.half + 0.5, z0 - shared.terrain.half + 0.5);
    const b = blobAt(x0 - shared.terrain.half + 1.5, z0 - shared.terrain.half + 0.5);
    const c = blobAt(x0 - shared.terrain.half + 0.5, z0 - shared.terrain.half + 1.5);
    const d = blobAt(x0 - shared.terrain.half + 1.5, z0 - shared.terrain.half + 1.5);

    return (a * (1 - kx) + b * kx) * (1 - kz) + (c * (1 - kx) + d * kx) * kz;
}

const GroundGrid = struct {
    coarse: []f32,
    cn: usize,
    raw: []f32,
    out: []u8,
    n: usize,
    extent: f32,
    texel: f32,
    reach: f32,
    direct_paint: bool,

    fn at(g: *const GroundGrid, i: i32, j: i32) [3]f32 {
        const m: i32 = @intCast(g.n - 1);
        const ci: usize = @intCast(std.math.clamp(i, 0, m));
        const cj: usize = @intCast(std.math.clamp(j, 0, m));
        const k = (cj * g.n + ci) * 3;

        return .{ g.raw[k], g.raw[k + 1], g.raw[k + 2] };
    }

    fn sample(g: *const GroundGrid, fi: f32, fj: f32) [3]f32 {
        const x0 = @floor(fi);
        const z0 = @floor(fj);
        const kx = fi - x0;
        const kz = fj - z0;
        const ix: i32 = @intFromFloat(x0);
        const iz: i32 = @intFromFloat(z0);
        const a = g.at(ix, iz);
        const b = g.at(ix + 1, iz);
        const c = g.at(ix, iz + 1);
        const d = g.at(ix + 1, iz + 1);
        var out: [3]f32 = undefined;

        for (0..3) |q| out[q] = (a[q] * (1 - kx) + b[q] * kx) * (1 - kz) + (c[q] * (1 - kx) + d[q] * kx) * kz;

        return out;
    }

    fn pos(g: *const GroundGrid, i: usize) f32 {
        return -g.extent + (@as(f32, @floatFromInt(i)) + 0.5) * g.texel;
    }

    fn coarsePos(g: *const GroundGrid, i: usize) f32 {
        return -g.extent + @as(f32, @floatFromInt(i)) * (g.extent * 2 / @as(f32, @floatFromInt(g.cn - 1)));
    }

    fn rawRows(g: *GroundGrid, r0: usize, r1: usize) void {
        for (r0..r1) |j| {
            const z = if (g.direct_paint) g.pos(j) else g.coarsePos(j);

            for (0..g.cn) |i| {
                const x = if (g.direct_paint) g.pos(i) else g.coarsePos(i);
                const c = groundColor(x, z);
                const k = (j * g.cn + i) * 3;

                for (0..3) |q| g.coarse[k + q] = @as(f32, @floatFromInt(c[q])) / 255.0;
            }
        }
    }

    fn upRows(g: *GroundGrid, r0: usize, r1: usize) void {
        const scale = @as(f32, @floatFromInt(g.cn - 1)) / (g.extent * 2);

        for (r0..r1) |j| {
            const fz = (g.pos(j) + g.extent) * scale;
            const z0: usize = @min(g.cn - 2, @as(usize, @intFromFloat(@max(0, @floor(fz)))));
            const kz = std.math.clamp(fz - @as(f32, @floatFromInt(z0)), 0, 1);

            for (0..g.n) |i| {
                const fx = (g.pos(i) + g.extent) * scale;
                const x0: usize = @min(g.cn - 2, @as(usize, @intFromFloat(@max(0, @floor(fx)))));
                const kx = std.math.clamp(fx - @as(f32, @floatFromInt(x0)), 0, 1);
                const a = (z0 * g.cn + x0) * 3;
                const b = a + 3;
                const c = a + g.cn * 3;
                const d = c + 3;
                const k = (j * g.n + i) * 3;

                for (0..3) |q| g.raw[k + q] = (g.coarse[a + q] * (1 - kx) + g.coarse[b + q] * kx) * (1 - kz) + (g.coarse[c + q] * (1 - kx) + g.coarse[d + q] * kx) * kz;
            }
        }
    }

    fn crispRows(g: *GroundGrid, r0: usize, r1: usize) void {
        const reach: f32 = g.reach / g.texel;
        const k: i32 = @max(2, @as(i32, @intFromFloat(@round(reach * 0.5))));
        const fine = shared.terrain.current == .alpine or shared.terrain.current == .japan;
        const texture_detail = shared.terrain.current != .desert and shared.terrain.current != .forest and shared.terrain.current != .forest_race;

        for (r0..r1) |j| {
            const z = g.pos(j);
            const jj: i32 = @intCast(j);

            for (0..g.n) |i| {
                const x = g.pos(i);
                const ii: i32 = @intCast(i);
                const c = g.at(ii, jj);
                var out = c;
                const xa = g.at(ii + k, jj);
                const xb = g.at(ii - k, jj);
                const za = g.at(ii, jj + k);
                const zb = g.at(ii, jj - k);
                const gx = sub3(xa, xb);
                const gz = sub3(za, zb);
                const e = if (dot3(gx, gz) >= 0) add3(gx, gz) else sub3(gx, gz);

                if (l1(e) > 0.05 and !fine and std.c.getenv("DF_GROUNDRAW") == null) {
                    var dx = dot3(gx, e);
                    var dz = dot3(gz, e);
                    const len = @sqrt(dx * dx + dz * dz);

                    if (len > 1e-5) {
                        dx /= len;
                        dz /= len;

                        const fi: f32 = @floatFromInt(i);
                        const fj: f32 = @floatFromInt(j);
                        const ca = g.sample(fi - dx * reach, fj - dz * reach);
                        const cb = g.sample(fi + dx * reach, fj + dz * reach);
                        const ca2 = g.sample(fi - dx * reach * 1.7, fj - dz * reach * 1.7);
                        const cb2 = g.sample(fi + dx * reach * 1.7, fj + dz * reach * 1.7);
                        const diff = sub3(cb, ca);
                        const len2 = dot3(diff, diff);
                        const span = l1(diff) + 0.02;
                        const plateau = 1 - shared.terrain.smooth(0.2, 0.45, (l1(sub3(ca2, ca)) + l1(sub3(cb2, cb))) / span);
                        const strength = plateau * @max(shared.terrain.smooth(0.16, 0.36, l1(sub3(chroma(ca), chroma(cb)))), shared.terrain.smooth(0.4, 0.7, @abs(@log((luma(ca) + 0.02) / (luma(cb) + 0.02)))));

                        if (len2 > 1e-5 and strength > 0) {
                            const t = std.math.clamp(dot3(sub3(c, ca), diff) / len2, 0, 1);
                            const th = 0.5 + (shared.terrain.fbm(x * 0.55 + 13.1, z * 0.55 - 7.7) - 0.5) * 0.55 + (shared.terrain.fbm(x * 2.1, z * 2.1) - 0.5) * 0.18;
                            const s = shared.terrain.smooth(th - 0.07, th + 0.07, t);
                            const rim = 1 - 0.12 * (1 - shared.terrain.smooth(0.0, 0.09, @abs(t - th)));

                            for (0..3) |q| {
                                const crisp = (ca[q] + diff[q] * s) * rim;

                                out[q] = c[q] + (crisp - c[q]) * strength;
                            }
                        }
                    }
                }

                if (shared.terrain.current == .forest_race and shared.maps.forest_race.noon) out = shared.maps.forest_race.turf(x, z, out);
                if (fresh_snow and shared.terrain.current == .alpine) out = snowfall(x, z, out);

                const ao = 1 - 0.42 * blobSmooth(x, z);
                const detail = if (texture_detail) (shared.terrain.fbm(x * 0.36 + z * 0.14, z * 0.64) - 0.46875) * 0.26 else 0;
                const o = (j * g.n + i) * 4;

                for (0..3) |q| g.out[o + q] = @intFromFloat(std.math.clamp(out[q] * (1 + detail) * ao * 255.0, 0, 255));

                g.out[o + 3] = shoreByte(x, z);
            }
        }
    }
};

fn sub3(a: [3]f32, b: [3]f32) [3]f32 {
    return .{ a[0] - b[0], a[1] - b[1], a[2] - b[2] };
}

fn add3(a: [3]f32, b: [3]f32) [3]f32 {
    return .{ a[0] + b[0], a[1] + b[1], a[2] + b[2] };
}

fn dot3(a: [3]f32, b: [3]f32) f32 {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

fn l1(a: [3]f32) f32 {
    return @abs(a[0]) + @abs(a[1]) + @abs(a[2]);
}

fn luma(a: [3]f32) f32 {
    return a[0] * 0.3 + a[1] * 0.59 + a[2] * 0.11;
}

fn chroma(a: [3]f32) [3]f32 {
    const s = a[0] + a[1] + a[2] + 0.03;

    return .{ a[0] * 3 / s, a[1] * 3 / s, a[2] * 3 / s };
}

fn groundRaw(g: *GroundGrid, r0: usize, r1: usize) void {
    g.rawRows(r0, r1);
}

fn groundUp(g: *GroundGrid, r0: usize, r1: usize) void {
    g.upRows(r0, r1);
}

fn groundCrisp(g: *GroundGrid, r0: usize, r1: usize) void {
    g.crispRows(r0, r1);
}

fn runRows(g: *GroundGrid, rows: usize, comptime f: fn (*GroundGrid, usize, usize) void) void {
    const cpus = std.Thread.getCpuCount() catch 1;
    const workers = std.math.clamp(cpus, 1, 8);
    var threads: [8]?std.Thread = @splat(null);
    const per = (rows + workers - 1) / workers;

    for (1..workers) |w| {
        const r0 = @min(rows, w * per);
        const r1 = @min(rows, r0 + per);

        threads[w] = std.Thread.spawn(.{}, f, .{ g, r0, r1 }) catch blk: {
            f(g, r0, r1);

            break :blk null;
        };
    }

    f(g, 0, @min(rows, per));

    for (threads) |t| {
        if (t) |th| th.join();
    }
}

pub var fresh_snow = false;
pub var low_sun = false;
pub var dull_sky = false;

pub fn configureWeather(selected: shared.environment.Id) void {
    shared.maps.forest_race.noon = selected == .midday;
    shared.maps.forest_race.dusk = selected == .golden_hour;
    shared.maps.forest_race.dawn = selected == .dawn;
    shared.maps.forest_race.night = selected.definition().night > 0;
    fresh_snow = selected == .aurora;
    low_sun = selected == .golden_hour;
    dull_sky = selected == .overcast;
    shared.maps.construction.noon = selected == .midday;
    shared.maps.islands.noon = selected == .midday;
    shared.maps.japan.noon = selected == .midday;
    shared.maps.desert.noon = selected == .midday;
    shared.maps.desert.rain = selected == .rainy;
    shared.maps.desert.house_shade = switch (selected) {
        .midday, .golden_hour => 255,
        .dawn => 228,
        .overcast => 184,
        .rainy => 188,
        .galaxy => 184,
        .aurora => 172,
        .moonlight => 156,
    };
    shared.maps.desert.shed_shade = switch (selected) {
        .midday => 255,
        .golden_hour => 184,
        .dawn => 212,
        .overcast => 156,
        .rainy => 184,
        .galaxy => 200,
        .aurora => 92,
        .moonlight => 80,
    };
    shared.maps.desert.mesa_shade = switch (selected) {
        .midday => .{ 224, 233, 245 },
        .golden_hour, .dawn => .{ 235, 240, 248 },
        .overcast => .{ 244, 245, 249 },
        .rainy => .{ 184, 186, 192 },
        .galaxy, .aurora, .moonlight => .{ 213, 217, 225 },
    };
    shared.maps.forest.hour = switch (selected) {
        .midday => .day,
        .golden_hour => .dusk,
        else => .dim,
    };
}

fn snowfall(x: f32, z: f32, c: [3]f32) [3]f32 {
    const smooth = shared.terrain.smooth;
    const light = luma(c);
    const soil = smooth(0, 0.03, c[0] - c[2]) * (1 - smooth(0.52, 0.66, light)) * smooth(0.86, 0.93, shared.terrain.normal(x, z).y);

    if (soil <= 0) return c;

    const drift = shared.terrain.fbm(x * 0.16 + 3.1, z * 0.21 - 8.4) - 0.47;
    const tone = std.math.clamp(1 + drift * 0.18 + (light - 0.38) * 0.45, 0.78, 1.12);
    const snow = [3]f32{ 0.76 * tone, 0.785 * tone, 0.835 * tone };
    var out = c;

    for (&out, snow) |*v, s| v.* += (s - v.*) * soil;

    return out;
}

pub fn dropGroundMap() void {
    if (ground_map) |m| rl.UnloadTexture(m);

    ground_map = null;
}

pub fn groundBake() bool {
    const t = shared.terrain;

    if (bigground.active()) {
        const paint = bigground.paintMap() orelse return false;

        if (ground_pixels.len > 0) std.heap.page_allocator.free(ground_pixels);

        ground_pixels = paint.pixels;
        ground_n = paint.n;
        ground_extent = paint.extent;

        return true;
    }

    if (chunks.len == 0 or t.current == .prism or t.current == .courtyard) return false;

    const extent = t.half + 2;
    const fine = t.current == .alpine or t.current == .japan;
    const n: usize = @intFromFloat(@min(@as(f32, if (t.half > 300) 1536 else 1024), @ceil(extent * 2 / if (fine) @as(f32, 0.25) else if (t.current == .desert) @as(f32, 0.3) else 0.48)));
    const gpa = std.heap.page_allocator;
    const raw = gpa.alloc(f32, n * n * 3) catch return false;
    defer gpa.free(raw);
    // Frontier already has a world-space pigment bake. Sample it on the
    // output grid so compacted tracks and wet edges survive the ground bake.
    const direct_paint = (t.current == .desert_race and !assets.mobile) or t.current == .desert or t.current == .construction or t.current == .forest or t.current == .alpine or fine;
    const cn = if (direct_paint) n else n / 2 + 1;
    const coarse = if (direct_paint) raw else gpa.alloc(f32, cn * cn * 3) catch return false;
    defer if (!direct_paint) gpa.free(coarse);
    if (ground_pixels.len > 0) gpa.free(ground_pixels);

    ground_pixels = &.{};
    ground_n = 0;

    const out = gpa.alloc(u8, n * n * 4) catch return false;
    var g: GroundGrid = .{
        .coarse = coarse,
        .cn = cn,
        .raw = raw,
        .out = out,
        .n = n,
        .extent = extent,
        .texel = extent * 2 / @as(f32, @floatFromInt(n)),
        .reach = 3.2,
        .direct_paint = direct_paint,
    };

    runRows(&g, cn, groundRaw);
    if (!direct_paint) runRows(&g, n, groundUp);
    runRows(&g, n, groundCrisp);
    if (t.current == .desert_race) @import("frontier_circuit.zig").bakeSediment(out, n, extent);

    ground_pixels = out;
    ground_n = n;
    ground_extent = extent;

    return true;
}

pub fn groundSample(out: []u8, n: usize) void {
    const texel = ground_extent * 2 / @as(f32, @floatFromInt(n));

    for (0..n) |j| {
        const z = (@as(f32, @floatFromInt(j)) + 0.5) * texel - ground_extent;

        for (0..n) |i| {
            const x = (@as(f32, @floatFromInt(i)) + 0.5) * texel - ground_extent;
            const o = (j * n + i) * 4;

            out[o..][0..3].* = groundColor(x, z);
            out[o + 3] = 255;
        }
    }

    @import("frontier_circuit.zig").bakeSediment(out, n, ground_extent);
}

pub fn groundUpload() void {
    const n = ground_n;
    const img: rl.Image = .{ .data = ground_pixels.ptr, .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    if (std.c.getenv("DF_GROUNDDUMP")) |p| _ = rl.ExportImage(img, p);
    // Battle vegetation reads the separate growth grid. Island lighting
    // samples the GPU texture, so no second 2048² CPU image is needed.
    const disposable = assets.mobile and !bigground.relight and switch (shared.terrain.current) {
        .battle_island, .battle_volcano => true,
        else => false,
    };
    const tex = if (disposable) blk: {
        const pixels = ground_pixels;
        ground_pixels = &.{};
        ground_n = 0;
        break :blk mips.uploadOwned(img, pixels);
    } else mips.upload(img);

    if (tex.id == 0) return;

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    ground_map = tex;
}
