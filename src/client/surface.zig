const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const packs = @import("pack.zig");
const jobs = @import("jobs.zig");

const terrain = shared.terrain;
const world = shared.world;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const Json = std.json.Value;

const gpa = std.heap.page_allocator;
const bunch = 24;
const cell: f32 = 8;
const steps: f32 = 65535;
pub const Material = enum(u2) { concrete, metal, wood, glass };
pub const Spot = struct { t: f32, normal: Vec3, material: ?Material = null };

fn propMaterial(w: Wanted) Material {
    if (w.group == .tree) return .wood;
    if (w.group == .car) return .metal;

    if (!shared.props.isNamed(w.kind)) {
        const name = std.fs.path.stem(w.file);
        if (std.mem.eql(u8, name, "pane")) return .glass;
        if (std.mem.eql(u8, name, "fence")) return if (std.mem.startsWith(u8, w.file, "construction/")) .metal else .wood;
        const timber = [_][]const u8{ "aframe", "barn", "bench", "box", "bridge", "cabin", "chalet", "chest", "cordwood", "crate", "crates", "dead", "deadtree", "dock", "fallen", "firewood", "leanto", "logcabin", "logpile", "logs", "lookout", "outhouse", "pallet", "picnic", "planks", "platform", "porch", "ranger", "refuge", "skirack", "stool", "stump", "table", "timber", "trestle", "trestle_ramp", "trough", "walk", "washhouse", "woodshed" };
        const steel = [_][]const u8{ "ac", "bikerack", "bollard", "box_blue", "box_green", "box_red", "cannon", "crane", "drum", "drums", "flood", "genset", "gondola", "grate", "guardrail", "guardrail_black", "guardrail_white", "lamp", "lantern", "manhole", "mast", "mixer", "pedbar", "pipe", "pipes", "postbox", "pylon", "rails", "rebar", "rebarmat", "rollup", "rooftank", "scaffold", "scafstack", "shutter", "signal", "silo", "skip", "tank", "tplate", "tubes", "vending", "winch" };
        for (timber) |key| if (std.mem.eql(u8, name, key)) return .wood;
        for (steel) |key| if (std.mem.eql(u8, name, key)) return .metal;
    }

    return switch (w.kind) {
        .arena_crate_large, .arena_crate_small, .iv_logs, .iv_fence, .iv_stall, .iv_cart, .iv_platform, .mil_pallets, .mil_cable_drum, .int_crate, .sv_bench, .kd_stall_2, .kd_bench, .kd_crate, .kd_box, .kd_fence => .wood,
        .mil_container_rust, .mil_container_teal, .mil_container_olive, .mil_container_sand, .mil_fueltank, .mil_fence, .mil_mast, .mil_lamp, .mil_drums, .mil_generator, .mil_pipe_rack, .mil_forklift, .mil_light_tower, .mil_wreck, .mil_stairs, .int_truss, .int_gantry, .int_lathe, .int_cnc, .int_compressor, .int_cabinet, .int_shelving, .int_carlift, .int_drum, .int_wallpipes, .int_wallvent, .sv_fuel, .fc_pipebridge, .light_square, .traffic_light => .metal,
        .prism_glass_pane => .glass,
        else => .concrete,
    };
}

fn inside(at: Vec3, lo: Vec3, hi: Vec3) bool {
    const e = 0.008;
    return at.x >= lo.x - e and at.x <= hi.x + e and at.y >= lo.y - e and at.y <= hi.y + e and at.z >= lo.z - e and at.z <= hi.z + e;
}

pub fn structureMaterial(at: Vec3, normal: Vec3) Material {
    if (terrain.current == .neon and @abs(normal.y) < 0.2) {
        for (shared.maps.neon.parts()) |p| {
            if (!inside(at, p.min, p.max)) continue;
            const y = at.y - p.min.y;
            const x = @abs(if (p.face == 0 or p.face == 2) at.x - p.min.x - 2 else at.z - p.min.z - 2);
            const facing = switch (p.face) {
                0 => normal.z,
                1 => normal.x,
                2 => -normal.z,
                3 => -normal.x,
            };
            switch (p.skin) {
                .shop, .diner => {
                    if (facing < 0.9) return .wood;
                    if (x < 1.75 and y > 0.55 and y < 2.55) return if (@abs(x - 0.58) < 0.035) .metal else .glass;
                    if (x < 1.95 and y > 0.26 and y < 0.42) return .wood;
                    if (x < 1.89 and y > 0.41 and y < 2.69) return .metal;
                },
                .shutter, .grille, .pipes, .vent, .vending, .rail, .container => return .metal,
                else => {},
            }
        }
    }
    for (world.structures) |s| {
        if (!inside(at, s.min, s.max)) continue;
        switch (s.tone) {
            .beam, .wood, .f_wood_pallet, .f_crate => return .wood,
            .pole, .tank, .rust, .shutter, .f_rail, .f_container_blue, .f_container_red, .f_metal, .f_vault, .f_pipe, .f_pipe_red, .f_barrel, .f_barrel_red, .f_panel => return .metal,
            else => {},
        }
    }

    return .concrete;
}

const Corners = struct { v: [3]u16 };

const Bunch = struct { lo: [3]u16, hi: [3]u16 };

const Shape = struct {
    material: ?Material = null,
    lo: Vec3,
    step: Vec3,
    points: [][3]u16,
    faces: []Corners,
    bunches: []Bunch,
    mid: Vec3,
    radius: f32,

    fn at(s: *const Shape, i: u16) Vec3 {
        return s.lo.add(real(s.points[i]).mul(s.step));
    }

    fn cast(s: *const Shape, from: Vec3, way: Vec3, best: *f32) ?u32 {
        const o = from.sub(s.lo).mul(flip(s.step));
        const d = way.mul(flip(s.step));
        const slope = flip(vec(solid(d.x), solid(d.y), solid(d.z)));
        var found: ?u32 = null;

        for (s.bunches, 0..) |b, k| {
            if (!crosses(o, slope, real(b.lo), real(b.hi), best.*)) continue;

            const first = k * bunch;

            for (s.faces[first..@min(first + bunch, s.faces.len)], first..) |f, i| {
                const a = real(s.points[f.v[0]]);
                const t = strike(o, d, a, real(s.points[f.v[1]]).sub(a), real(s.points[f.v[2]]).sub(a)) orelse continue;

                if (t >= best.*) continue;

                best.* = t;
                found = @intCast(i);
            }
        }

        return found;
    }
};

const Thing = struct {
    shape: u32,
    pos: Vec3,
    cos: f32,
    sin: f32,
    scale: f32,
    mid: Vec3,
    radius: f32,

    fn turned(t: Thing, q: Vec3) Vec3 {
        return vec(q.x * t.cos - q.z * t.sin, q.y, q.x * t.sin + q.z * t.cos);
    }

    fn outward(t: Thing, q: Vec3) Vec3 {
        return vec(q.x * t.cos + q.z * t.sin, q.y, q.z * t.cos - q.x * t.sin);
    }
};

const Wanted = struct { kind: shared.props.Kind, group: shared.props.Group, file: []const u8, pos: Vec3, yaw: f32, scale: f32 };

const Scene = struct {
    block: []align(16) u8 = &.{},
    shapes: []Shape = &.{},
    things: []Thing = &.{},
    stamps: []u32 = &.{},
    stamp: u32 = 0,
    starts: []u32 = &.{},
    members: []u32 = &.{},
    side: usize = 0,

    fn pack(s: *Scene) !void {
        var total = 16 * (5 + s.shapes.len * 3) + std.mem.sliceAsBytes(s.shapes).len + std.mem.sliceAsBytes(s.things).len + std.mem.sliceAsBytes(s.stamps).len + std.mem.sliceAsBytes(s.starts).len + std.mem.sliceAsBytes(s.members).len;

        for (s.shapes) |shape| total += std.mem.sliceAsBytes(shape.points).len + std.mem.sliceAsBytes(shape.faces).len + std.mem.sliceAsBytes(shape.bunches).len;

        s.block = try gpa.alignedAlloc(u8, .@"16", total);

        var fixed: std.heap.FixedBufferAllocator = .init(s.block);
        const a = fixed.allocator();

        s.shapes = try a.dupe(Shape, s.shapes);
        s.things = try a.dupe(Thing, s.things);
        s.stamps = try a.dupe(u32, s.stamps);
        s.starts = try a.dupe(u32, s.starts);
        s.members = try a.dupe(u32, s.members);

        for (s.shapes) |*shape| {
            shape.points = try a.dupe([3]u16, shape.points);
            shape.faces = try a.dupe(Corners, shape.faces);
            shape.bunches = try a.dupe(Bunch, shape.bunches);
        }
    }

    fn span(s: *const Scene, lo: f32, hi: f32) [2]usize {
        const last: f32 = @floatFromInt(s.side - 1);
        const half = @as(f32, @floatFromInt(s.side)) * cell / 2;

        return .{ @intFromFloat(std.math.clamp(@floor((lo + half) / cell), 0, last)), @intFromFloat(std.math.clamp(@floor((hi + half) / cell), 0, last)) };
    }
};

const Order = struct {
    scene: *Scene,
    wanted: []Wanted,
    boxes: [][2]Vec3,
    root: []const u8,
    half: f32,
    done: std.atomic.Value(bool) = .init(false),
    good: bool = false,
};

var scene: ?*Scene = null;
var order: ?*Order = null;
var laid: struct { ptr: usize = 0, len: usize = 0, map: ?terrain.Map = null } = .{};

fn real(q: [3]u16) Vec3 {
    return vec(@floatFromInt(q[0]), @floatFromInt(q[1]), @floatFromInt(q[2]));
}

fn flip(v: Vec3) Vec3 {
    return vec(1 / v.x, 1 / v.y, 1 / v.z);
}

fn solid(x: f32) f32 {
    return if (@abs(x) < 1e-9) 1e-9 else x;
}

fn low(a: Vec3, b: Vec3) Vec3 {
    return vec(@min(a.x, b.x), @min(a.y, b.y), @min(a.z, b.z));
}

fn high(a: Vec3, b: Vec3) Vec3 {
    return vec(@max(a.x, b.x), @max(a.y, b.y), @max(a.z, b.z));
}

fn crosses(o: Vec3, slope: Vec3, lo: Vec3, hi: Vec3, best: f32) bool {
    const a = lo.sub(o).mul(slope);
    const b = hi.sub(o).mul(slope);
    const near = low(a, b);
    const far = high(a, b);
    const in = @max(near.x, @max(near.y, near.z));
    const out = @min(far.x, @min(far.y, far.z));

    return out >= @max(in, 0) and in < best;
}

fn strike(o: Vec3, d: Vec3, a: Vec3, ab: Vec3, ac: Vec3) ?f32 {
    const p = d.cross(ac);
    const det = ab.dot(p);

    if (det <= 0) return null;

    const s = o.sub(a);
    const u = s.dot(p);

    if (u < 0 or u > det) return null;

    const q = s.cross(ab);
    const v = d.dot(q);

    if (v < 0 or u + v > det) return null;

    const t = ac.dot(q) / det;

    return if (t > 0) t else null;
}

pub fn follow() void {
    if (order) |o| {
        if (!o.done.load(.acquire)) return;

        order = null;

        if (o.good) scene = o.scene else drop(o.scene);

        gpa.free(o.wanted);
        gpa.free(o.boxes);
        gpa.free(o.root);
        gpa.destroy(o);
    }

    if (laid.ptr == @intFromPtr(world.placements.ptr) and laid.len == world.placements.len + world.scenery.len and laid.map == terrain.current) return;

    if (scene) |s| drop(s);

    scene = null;
    laid = .{ .ptr = @intFromPtr(world.placements.ptr), .len = world.placements.len + world.scenery.len, .map = terrain.current };

    if (laid.len > 0) ask() catch return;
}

fn drop(s: *Scene) void {
    gpa.free(s.block);
    gpa.destroy(s);
}

fn ask() !void {
    const wanted = try gpa.alloc(Wanted, laid.len);
    errdefer gpa.free(wanted);

    for (world.placements, wanted[0..world.placements.len]) |p, *w| w.* = .{ .kind = p.kind, .group = shared.props.info(p.kind).group, .file = shared.props.info(p.kind).file, .pos = p.pos, .yaw = p.yaw, .scale = p.scale };
    for (world.scenery, wanted[world.placements.len..]) |p, *w| w.* = .{ .kind = p.kind, .group = shared.props.info(p.kind).group, .file = shared.props.info(p.kind).file, .pos = p.pos, .yaw = p.yaw, .scale = p.scale };

    const boxes = try gpa.alloc([2]Vec3, world.structures.len);
    errdefer gpa.free(boxes);

    for (world.structures, boxes) |s, *b| b.* = .{ s.min, s.max };

    var buf: [1024]u8 = undefined;
    const root = try gpa.dupe(u8, assets.dir(&buf, "props"));
    errdefer gpa.free(root);

    const made = try gpa.create(Scene);
    errdefer gpa.destroy(made);

    made.* = .{};

    const o = try gpa.create(Order);
    errdefer gpa.destroy(o);

    o.* = .{ .scene = made, .wanted = wanted, .boxes = boxes, .root = root, .half = terrain.half };

    const thread = try std.Thread.spawn(.{ .stack_size = 1024 * 1024 }, work, .{o});

    thread.detach();
    order = o;
}

fn work(o: *Order) void {
    jobs.background();
    o.good = if (build(o)) true else |_| false;
    o.done.store(true, .release);
}

fn folder(file: []const u8) []const u8 {
    return file[0 .. std.mem.lastIndexOfScalar(u8, file, '/') orelse 0];
}

fn build(o: *Order) !void {
    const s = o.scene;
    var rough: std.heap.ArenaAllocator = .init(gpa);

    defer rough.deinit();

    const a = rough.allocator();
    var shapes: std.ArrayList(Shape) = .empty;
    var things: std.ArrayList(Thing) = .empty;
    var known: std.AutoHashMapUnmanaged(shared.props.Kind, ?u32) = .empty;
    var kit: Kit = .{ .root = o.root };

    defer {
        shapes.deinit(gpa);
        things.deinit(gpa);
        known.deinit(gpa);
        kit.close();
    }

    const order_by_kit = try gpa.alloc(u32, o.wanted.len);

    defer gpa.free(order_by_kit);

    for (order_by_kit, 0..) |*id, i| id.* = @intCast(i);

    std.mem.sort(u32, order_by_kit, o.wanted, struct {
        fn less(wanted: []const Wanted, x: u32, y: u32) bool {
            return std.mem.lessThan(u8, folder(wanted[x].file), folder(wanted[y].file));
        }
    }.less);

    for (order_by_kit) |i| {
        const w = o.wanted[i];
        const slot = try known.getOrPut(gpa, w.kind);

        if (slot.found_existing) continue;

        slot.value_ptr.* = null;

        const bytes = kit.read(w.file) orelse kit.painted(w.file) orelse continue;

        defer bytes.free();

        var labelled = parse(a, bytes.data) catch null orelse continue;

        slot.value_ptr.* = @intCast(shapes.items.len);
        labelled.material = propMaterial(w);
        try shapes.append(gpa, labelled);
    }

    kit.close();

    for (o.wanted) |w| {
        const id = known.get(w.kind) orelse continue orelse continue;
        const shape = shapes.items[id];
        var t: Thing = .{ .shape = id, .pos = w.pos, .cos = @cos(w.yaw), .sin = @sin(w.yaw), .scale = w.scale, .mid = .{}, .radius = shape.radius * w.scale };

        t.mid = w.pos.add(t.outward(shape.mid.scale(w.scale)));
        try things.append(gpa, t);
    }

    if (o.boxes.len > 0) {
        const shape = try boxed(a, o.boxes);

        try things.append(gpa, .{ .shape = @intCast(shapes.items.len), .pos = .{}, .cos = 1, .sin = 0, .scale = 1, .mid = shape.mid, .radius = shape.radius });
        try shapes.append(gpa, shape);
    }

    if (things.items.len == 0) return error.Nothing;

    s.shapes = shapes.items;
    s.things = things.items;
    s.side = @intFromFloat(@ceil(o.half * 2 / cell) + 4);
    s.stamps = try a.alloc(u32, s.things.len);
    @memset(s.stamps, 0);
    s.starts = try a.alloc(u32, s.side * s.side + 1);
    @memset(s.starts, 0);

    for (s.things) |t| {
        const xs = s.span(t.mid.x - t.radius, t.mid.x + t.radius);
        const zs = s.span(t.mid.z - t.radius, t.mid.z + t.radius);

        for (zs[0]..zs[1] + 1) |z| {
            for (xs[0]..xs[1] + 1) |x| s.starts[z * s.side + x + 1] += 1;
        }
    }

    for (1..s.starts.len) |i| s.starts[i] += s.starts[i - 1];

    s.members = try a.alloc(u32, s.starts[s.starts.len - 1]);

    const filled = try gpa.dupe(u32, s.starts);

    defer gpa.free(filled);

    for (s.things, 0..) |t, i| {
        const xs = s.span(t.mid.x - t.radius, t.mid.x + t.radius);
        const zs = s.span(t.mid.z - t.radius, t.mid.z + t.radius);

        for (zs[0]..zs[1] + 1) |z| {
            for (xs[0]..xs[1] + 1) |x| {
                const at = &filled[z * s.side + x];

                s.members[at.*] = @intCast(i);
                at.* += 1;
            }
        }
    }

    try s.pack();
}

const Bytes = struct {
    data: []u8,
    owned: bool,

    fn free(b: Bytes) void {
        if (b.owned) rl.MemFree(b.data.ptr);
    }
};

const Kit = struct {
    root: []const u8,
    dir: [64]u8 = undefined,
    dir_len: usize = 0,
    data: []u8 = &.{},

    fn close(k: *Kit) void {
        if (k.data.len > 0) rl.MemFree(k.data.ptr);

        k.data = &.{};
        k.dir_len = 0;
    }

    fn painted(k: *Kit, name: []const u8) ?Bytes {
        const file = std.mem.sliceTo(name, 0);
        if (!std.mem.endsWith(u8, file, ".glb")) return null;
        var buf: [512]u8 = undefined;
        const stem = file[0 .. file.len - 4];
        const tag: []const u8 = if (assets.mobile) ".ph" else ".hd";
        return k.read(std.fmt.bufPrint(&buf, "{s}{s}.glb", .{ stem, tag }) catch return null);
    }

    fn read(k: *Kit, name: []const u8) ?Bytes {
        const file = std.mem.sliceTo(name, 0);

        if (!std.mem.endsWith(u8, file, ".glb")) return null;

        const slash = std.mem.lastIndexOfScalar(u8, file, '/') orelse return null;
        const dir = file[0..slash];

        if (dir.len > k.dir.len) return null;

        var buf: [1024]u8 = undefined;

        if (k.dir_len == 0 or !std.mem.eql(u8, k.dir[0..k.dir_len], dir)) {
            k.close();
            @memcpy(k.dir[0..dir.len], dir);
            k.dir_len = dir.len;
            k.data = packs.unpackKit(std.fmt.bufPrint(&buf, "{s}/{s}", .{ k.root, dir }) catch return null) orelse &.{};
        }

        if (k.data.len > 0) if (find(k.data, file[slash + 1 ..])) |entry| {
            const bytes = packs.restoreAsset(file, entry) orelse return null;

            return .{ .data = bytes, .owned = false };
        };

        const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}", .{ k.root, file }, 0) catch return null;

        return .{ .data = packs.fetchLoose(path) orelse return null, .owned = true };
    }

    fn find(data: []u8, name: []const u8) ?[]u8 {
        var in: std.Io.Reader = .fixed(data);
        var name_buf: [std.fs.max_path_bytes]u8 = undefined;
        var link_buf: [std.fs.max_path_bytes]u8 = undefined;
        var it: std.tar.Iterator = .init(&in, .{ .file_name_buffer = &name_buf, .link_name_buffer = &link_buf });

        while (it.next() catch null) |entry| {
            const len: usize = @intCast(entry.size);

            if (in.seek > data.len or len > data.len - in.seek) return null;
            if (entry.kind == .file and std.mem.eql(u8, entry.name, name)) return data[in.seek..][0..len];
        }

        return null;
    }
};

fn boxed(a: std.mem.Allocator, boxes: []const [2]Vec3) !Shape {
    const corners = [_][3]u16{ .{ 0, 4, 6 }, .{ 0, 6, 2 }, .{ 1, 3, 7 }, .{ 1, 7, 5 }, .{ 0, 1, 5 }, .{ 0, 5, 4 }, .{ 2, 6, 7 }, .{ 2, 7, 3 }, .{ 0, 2, 3 }, .{ 0, 3, 1 }, .{ 4, 5, 7 }, .{ 4, 7, 6 } };
    var points: std.ArrayList(Vec3) = .empty;
    var faces: std.ArrayList(Corners) = .empty;

    defer {
        points.deinit(gpa);
        faces.deinit(gpa);
    }

    for (boxes) |b| {
        const end = std.math.cast(u16, points.items.len + 8) orelse break;
        const first = end - 8;

        for (0..8) |i| try points.append(gpa, vec(if (i & 1 != 0) b[1].x else b[0].x, if (i & 2 != 0) b[1].y else b[0].y, if (i & 4 != 0) b[1].z else b[0].z));
        for (corners) |c| try faces.append(gpa, .{ .v = .{ first + c[0], first + c[1], first + c[2] } });
    }

    return settle(a, points.items, faces.items);
}

fn settle(a: std.mem.Allocator, points: []const Vec3, faces: []const Corners) !Shape {
    if (points.len == 0 or faces.len == 0 or points.len > std.math.maxInt(u16)) return error.Empty;

    var lo = points[0];
    var hi = points[0];

    for (points) |p| {
        lo = low(lo, p);
        hi = high(hi, p);
    }

    const size = high(hi.sub(lo), vec(1e-3, 1e-3, 1e-3));
    const joined = try gpa.alloc(u16, points.len);

    defer gpa.free(joined);

    var kept: std.AutoArrayHashMapUnmanaged([3]u16, void) = .empty;

    defer kept.deinit(gpa);

    for (points, joined) |p, *j| {
        const at = p.sub(lo).mul(flip(size)).scale(steps);
        const slot = try kept.getOrPut(gpa, .{ @intFromFloat(@round(at.x)), @intFromFloat(@round(at.y)), @intFromFloat(@round(at.z)) });

        j.* = @intCast(slot.index);
    }

    const s: Shape = .{ .lo = lo, .step = size.scale(1 / steps), .points = try a.dupe([3]u16, kept.keys()), .faces = try a.dupe(Corners, faces), .bunches = try a.alloc(Bunch, (faces.len + bunch - 1) / bunch), .mid = lo.add(hi).scale(0.5), .radius = hi.distance(lo) * 0.5 };

    for (s.faces) |*f| {
        for (&f.v) |*v| v.* = joined[v.*];
    }

    std.mem.sort(Corners, s.faces, s.points, struct {
        fn code(all: []const [3]u16, f: Corners) u64 {
            var out: u64 = 0;

            for (0..3) |k| {
                const mid = (@as(u64, all[f.v[0]][k]) + all[f.v[1]][k] + all[f.v[2]][k]) / 3;

                for (0..16) |bit| out |= ((mid >> @intCast(bit)) & 1) << @intCast(bit * 3 + k);
            }

            return out;
        }

        fn before(all: [][3]u16, f: Corners, g: Corners) bool {
            return code(all, f) < code(all, g);
        }
    }.before);

    for (s.bunches, 0..) |*b, k| {
        b.* = .{ .lo = @splat(std.math.maxInt(u16)), .hi = @splat(0) };

        for (s.faces[k * bunch .. @min((k + 1) * bunch, s.faces.len)]) |f| {
            for (f.v) |i| {
                for (0..3) |axis| {
                    b.lo[axis] = @min(b.lo[axis], s.points[i][axis]);
                    b.hi[axis] = @max(b.hi[axis], s.points[i][axis]);
                }
            }
        }
    }

    return s;
}

const Turn = struct {
    x: Vec3 = .{ .x = 1 },
    y: Vec3 = .{ .y = 1 },
    z: Vec3 = .{ .z = 1 },
    at: Vec3 = .{},

    fn point(t: Turn, p: Vec3) Vec3 {
        return t.along(p).add(t.at);
    }

    fn along(t: Turn, p: Vec3) Vec3 {
        return t.x.scale(p.x).add(t.y.scale(p.y)).add(t.z.scale(p.z));
    }

    fn then(t: Turn, inner: Turn) Turn {
        return .{ .x = t.along(inner.x), .y = t.along(inner.y), .z = t.along(inner.z), .at = t.point(inner.at) };
    }
};

const Glb = struct {
    root: Json,
    bin: []const u8,
    points: std.ArrayList(Vec3) = .empty,
    faces: std.ArrayList(Corners) = .empty,

    fn walk(g: *Glb, index: usize, outer: Turn, depth: u32) !void {
        if (depth > 16) return error.Deep;

        const node = (try list(g.root, "nodes", index));
        const turn = outer.then(try placed(node));

        if (field(node, "mesh")) |m| {
            const prims = field(try list(g.root, "meshes", try whole(m)), "primitives") orelse return error.Bad;

            if (prims != .array) return error.Bad;

            for (prims.array.items) |p| try g.take(p, turn);
        }

        const children = field(node, "children") orelse return;

        if (children != .array) return error.Bad;

        for (children.array.items) |c| try g.walk(try whole(c), turn, depth + 1);
    }

    fn take(g: *Glb, prim: Json, turn: Turn) !void {
        if (field(prim, "material")) |m| {
            const material = try list(g.root, "materials", try whole(m));

            if (field(material, "alphaMode")) |mode| if (mode == .string and !std.mem.eql(u8, mode.string, "OPAQUE")) return;
        }

        const attributes = field(prim, "attributes") orelse return error.Bad;
        const spots = try g.view(try whole(field(attributes, "POSITION") orelse return error.Bad));
        const first = g.points.items.len;

        for (0..spots.count) |i| {
            const at = spots.data[i * spots.stride ..];
            var p: [3]f32 = undefined;

            for (&p, 0..) |*v, k| v.* = try spots.number(at, k);

            try g.points.append(gpa, turn.point(vec(p[0], p[1], p[2])));
        }

        const order_at = field(prim, "indices") orelse return error.Bad;
        const ids = try g.view(try whole(order_at));

        for (0..ids.count / 3) |i| {
            var f: Corners = .{ .v = undefined };

            for (&f.v, 0..) |*v, k| {
                const at = try ids.index((i * 3 + k) * ids.stride);

                if (at >= spots.count) return error.Bad;

                v.* = std.math.cast(u16, first + at) orelse return error.Big;
            }

            try g.faces.append(gpa, f);
        }
    }

    fn view(g: *Glb, index: usize) !View {
        const a = try list(g.root, "accessors", index);
        const b = try list(g.root, "bufferViews", try whole(field(a, "bufferView") orelse return error.Bad));
        const kind = try whole(field(a, "componentType") orelse return error.Bad);
        const count = try whole(field(a, "count") orelse return error.Bad);
        const size: usize = switch (kind) {
            5120, 5121 => 1,
            5122, 5123 => 2,
            5125, 5126 => 4,
            else => return error.Bad,
        };
        const type_name = field(a, "type") orelse return error.Bad;
        const wide: usize = if (type_name != .string) return error.Bad else if (std.mem.eql(u8, type_name.string, "VEC3")) 3 else if (std.mem.eql(u8, type_name.string, "VEC4")) 4 else 1;
        const stride = if (field(b, "byteStride")) |s| try whole(s) else size * wide;
        const start = (if (field(a, "byteOffset")) |o| try whole(o) else 0) + (if (field(b, "byteOffset")) |o| try whole(o) else 0);

        if (count == 0 or start > g.bin.len or (count - 1) * stride + size * wide > g.bin.len - start) return error.Bad;

        const normal = if (field(a, "normalized")) |n| n == .bool and n.bool else false;

        return .{ .data = g.bin[start..], .count = count, .stride = stride, .kind = kind, .normal = normal };
    }
};

const View = struct {
    data: []const u8,
    count: usize,
    stride: usize,
    kind: usize,
    normal: bool,

    fn number(v: View, at: []const u8, k: usize) !f32 {
        return switch (v.kind) {
            5126 => @bitCast(std.mem.readInt(u32, at[k * 4 ..][0..4], .little)),
            5122 => {
                const raw: f32 = @floatFromInt(std.mem.readInt(i16, at[k * 2 ..][0..2], .little));

                return if (v.normal) @max(raw / 32767, -1) else raw;
            },
            5123 => {
                const raw: f32 = @floatFromInt(std.mem.readInt(u16, at[k * 2 ..][0..2], .little));

                return if (v.normal) raw / 65535 else raw;
            },
            else => error.Bad,
        };
    }

    fn index(v: View, at: usize) !u32 {
        return switch (v.kind) {
            5121 => v.data[at],
            5123 => std.mem.readInt(u16, v.data[at..][0..2], .little),
            5125 => std.mem.readInt(u32, v.data[at..][0..4], .little),
            else => error.Bad,
        };
    }
};

fn field(v: Json, key: []const u8) ?Json {
    return if (v == .object) v.object.get(key) else null;
}

fn list(root: Json, key: []const u8, index: usize) !Json {
    const all = field(root, key) orelse return error.Bad;

    if (all != .array or index >= all.array.items.len) return error.Bad;

    return all.array.items[index];
}

fn whole(v: Json) !usize {
    return if (v == .integer and v.integer >= 0) @intCast(v.integer) else error.Bad;
}

fn floats(comptime n: usize, node: Json, key: []const u8, default: [n]f32) ![n]f32 {
    const v = field(node, key) orelse return default;

    if (v != .array or v.array.items.len != n) return error.Bad;

    var out: [n]f32 = undefined;

    for (&out, v.array.items) |*o, item| o.* = switch (item) {
        .integer => |i| @floatFromInt(i),
        .float => |f| @floatCast(f),
        else => return error.Bad,
    };

    return out;
}

fn placed(node: Json) !Turn {
    if (field(node, "matrix") != null) {
        const m = try floats(16, node, "matrix", @splat(0));

        return .{ .x = vec(m[0], m[1], m[2]), .y = vec(m[4], m[5], m[6]), .z = vec(m[8], m[9], m[10]), .at = vec(m[12], m[13], m[14]) };
    }

    const t = try floats(3, node, "translation", @splat(0));
    const q = try floats(4, node, "rotation", .{ 0, 0, 0, 1 });
    const s = try floats(3, node, "scale", @splat(1));
    const x, const y, const z, const w = q;

    return .{
        .x = vec(1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)).scale(s[0]),
        .y = vec(2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)).scale(s[1]),
        .z = vec(2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)).scale(s[2]),
        .at = vec(t[0], t[1], t[2]),
    };
}

fn parse(a: std.mem.Allocator, data: []const u8) !Shape {
    if (data.len < 28 or !std.mem.startsWith(u8, data, "glTF")) return error.Bad;

    const size: usize = std.mem.readInt(u32, data[12..16], .little);

    if (size > data.len - 28) return error.Bad;

    const tree = try std.json.parseFromSlice(Json, gpa, data[20 .. 20 + size], .{});

    defer tree.deinit();

    var g: Glb = .{ .root = tree.value, .bin = data[28 + size ..] };

    defer {
        g.points.deinit(gpa);
        g.faces.deinit(gpa);
    }

    const roots = field(try list(g.root, "scenes", 0), "nodes") orelse return error.Bad;

    if (roots != .array) return error.Bad;

    for (roots.array.items) |r| try g.walk(try whole(r), .{}, 0);

    return settle(a, g.points.items, g.faces.items);
}

pub fn ready() bool {
    return scene != null;
}

pub fn trace(from: Vec3, way: Vec3, reach: f32) ?Spot {
    const s = scene orelse return null;
    var best = reach;
    var spot: ?Spot = null;
    var a: f32 = 0;

    s.stamp +%= 1;

    while (a < best) : (a += cell) {
        const p = from.add(way.scale(a));
        const q = from.add(way.scale(@min(a + cell, best)));
        const xs = s.span(@min(p.x, q.x), @max(p.x, q.x));
        const zs = s.span(@min(p.z, q.z), @max(p.z, q.z));

        for (zs[0]..zs[1] + 1) |z| {
            for (xs[0]..xs[1] + 1) |x| {
                const c = z * s.side + x;

                for (s.members[s.starts[c]..s.starts[c + 1]]) |i| {
                    if (s.stamps[i] == s.stamp) continue;

                    s.stamps[i] = s.stamp;

                    const t = s.things[i];
                    const to = t.mid.sub(from);
                    const along = to.dot(way);

                    if (along < -t.radius or along - t.radius > best or to.dot(to) - along * along > t.radius * t.radius) continue;

                    const shape = &s.shapes[t.shape];
                    const f = shape.faces[shape.cast(t.turned(from.sub(t.pos)).scale(1 / t.scale), t.turned(way).scale(1 / t.scale), &best) orelse continue];
                    const corner = shape.at(f.v[0]);

                    spot = .{ .t = best, .material = shape.material, .normal = t.outward(shape.at(f.v[1]).sub(corner).cross(shape.at(f.v[2]).sub(corner))).normalize() };
                }
            }
        }
    }

    return spot;
}

pub const Patch = struct {
    faces: [2048]Flat = undefined,
    kept: [512]u16 = undefined,
    bits: [2][384]Rim = undefined,
    pieces: [1024]Piece = undefined,
    cover: f32 = 0.25,
    half: f32 = 0,
    count: usize = 0,
    held: usize = 0,
    turn: usize = 0,
    made: usize = 0,
    work: usize = 0,

    const Flat = struct {
        lo: [2]f32,
        hi: [2]f32,
        spots: [3][2]f32,
        ab: [2]f32,
        ac: [2]f32,
        level: f32,
        climb: [2]f32,

        fn slope(f: Flat) [2]f32 {
            return .{ f.climb[0] * f.ac[0] + f.climb[1] * f.ab[0], f.climb[0] * f.ac[1] + f.climb[1] * f.ab[1] };
        }

        fn over(f: Flat, at: [2]f32) f32 {
            const lean = f.slope();

            return f.level + (at[0] - f.spots[0][0]) * lean[0] + (at[1] - f.spots[0][1]) * lean[1];
        }

        fn within(f: Flat, half: f32) Rim {
            const box = [4][2]f32{ .{ -half, -half }, .{ half, -half }, .{ half, half }, .{ -half, half } };
            var rim: Rim = .{ .n = 3 };

            for (f.spots, rim.at[0..3]) |spot, *r| r.* = spot;

            for (box, 0..) |corner, i| rim = rim.side(corner, box[(i + 1) % 4], true);

            return rim;
        }

        fn hides(g: Flat, f: *const Flat, rim: Rim, crumb: f32, cover: f32, first: bool) ?Edges {
            var both = rim;
            var edges: Edges = .{ .n = 3 };

            for (0..3) |edge| {
                edges.at[edge] = .{ g.spots[edge], g.spots[(edge + 1) % 3] };
                both = both.side(edges.at[edge][0], edges.at[edge][1], true);
            }

            if (both.area() < crumb) return null;

            var least: f32 = 1e9;
            var most: f32 = -1e9;

            for (both.at[0..both.n]) |at| {
                const gap = g.over(at) - f.over(at);

                least = @min(least, gap);
                most = @max(most, gap);
            }

            if (least > -0.001 and most < 0.001) return if (first) edges else null;
            if (most <= 0 or least >= cover) return null;
            if (least >= 0) return edges;

            const a = g.slope();
            const b = f.slope();
            const lean = [2]f32{ a[0] - b[0], a[1] - b[1] };
            const steep = lean[0] * lean[0] + lean[1] * lean[1];

            if (steep < 1e-12) return if (most + least > 0) edges else null;

            const mid = both.mid();
            const push = -(g.over(mid) - f.over(mid)) / steep;
            const from = [2]f32{ mid[0] + lean[0] * push, mid[1] + lean[1] * push };
            const size = @sqrt(steep);

            edges.at[3] = .{ from, .{ from[0] + lean[1] / size, from[1] - lean[0] / size } };
            edges.n = 4;

            return edges;
        }

        fn holds(f: Flat, at: [2]f32) bool {
            const slack = 2e-3;
            const x = at[0] - f.spots[0][0];
            const y = at[1] - f.spots[0][1];
            const u = x * f.ac[0] + y * f.ac[1];
            const v = x * f.ab[0] + y * f.ab[1];

            return u >= -slack and v >= -slack and u + v <= 1 + slack;
        }
    };

    const Piece = struct { face: u16, share: f32, rim: Rim };
    const Edges = struct { at: [4][2][2]f32 = undefined, n: usize };
    const Frame = struct { at: Vec3, side: [2]Vec3, normal: Vec3, half: f32, depth: f32 };

    pub fn gather(p: *Patch, at: Vec3, side: [2]Vec3, normal: Vec3, half: f32, depth: f32) void {
        p.count = 0;
        p.cover = if (@abs(normal.y) < 0.6) 2 * depth else 0.25;

        const reach = half * 1.42 + depth;
        const frame: Frame = .{ .at = at, .side = side, .normal = normal, .half = half, .depth = depth };

        p.ground(frame, reach);

        const s = scene orelse return;
        const xs = s.span(at.x - reach, at.x + reach);
        const zs = s.span(at.z - reach, at.z + reach);

        s.stamp +%= 1;

        for (zs[0]..zs[1] + 1) |z| {
            for (xs[0]..xs[1] + 1) |x| {
                const c = z * s.side + x;

                for (s.members[s.starts[c]..s.starts[c + 1]]) |i| {
                    if (s.stamps[i] == s.stamp) continue;

                    s.stamps[i] = s.stamp;

                    const t = s.things[i];

                    if (t.mid.distance(at) < t.radius + reach) p.add(&s.shapes[t.shape], t, frame, reach);
                }
            }
        }
    }

    fn add(p: *Patch, s: *const Shape, t: Thing, frame: Frame, reach: f32) void {
        const mid = t.turned(frame.at.sub(t.pos)).scale(1 / t.scale).sub(s.lo).mul(flip(s.step));
        const wide = flip(s.step).scale(reach / t.scale);
        const lo = mid.sub(wide);
        const hi = mid.add(wide);

        for (s.bunches, 0..) |b, k| {
            if (apart(lo, hi, real(b.lo), real(b.hi))) continue;

            const first = k * bunch;

            for (s.faces[first..@min(first + bunch, s.faces.len)]) |f| {
                const q = [3]Vec3{ real(s.points[f.v[0]]), real(s.points[f.v[1]]), real(s.points[f.v[2]]) };

                if (apart(lo, hi, low(q[0], low(q[1], q[2])), high(q[0], high(q[1], q[2])))) continue;
                if (p.count == p.faces.len) return;

                var corners: [3]Vec3 = undefined;

                for (f.v, &corners) |v, *corner| corner.* = t.pos.add(t.outward(s.at(v).scale(t.scale)));

                p.faces[p.count] = flatten(corners, frame) orelse continue;
                p.count += 1;
            }
        }
    }

    fn ground(p: *Patch, frame: Frame, reach: f32) void {
        const last = @ceil(terrain.half * 2 / terrain.facet);
        const x0 = @max(0, @floor((frame.at.x - reach + terrain.half) / terrain.facet));
        const z0 = @max(0, @floor((frame.at.z - reach + terrain.half) / terrain.facet));
        const x1 = @min(last, @ceil((frame.at.x + reach + terrain.half) / terrain.facet));
        const z1 = @min(last, @ceil((frame.at.z + reach + terrain.half) / terrain.facet));
        var z = z0;

        while (z < z1) : (z += 1) {
            var x = x0;

            while (x < x1) : (x += 1) {
                const c = [4]Vec3{ knoll(x, z), knoll(x, z + 1), knoll(x + 1, z + 1), knoll(x + 1, z) };

                for ([_][3]Vec3{ .{ c[0], c[1], c[2] }, .{ c[0], c[2], c[3] } }) |corners| {
                    if (p.count == p.faces.len) return;

                    p.faces[p.count] = flatten(corners, frame) orelse continue;
                    p.count += 1;
                }
            }
        }
    }

    fn knoll(gx: f32, gz: f32) Vec3 {
        const x = gx * terrain.facet - terrain.half;
        const z = gz * terrain.facet - terrain.half;

        return vec(x, terrain.height(x, z), z);
    }

    fn flatten(corners: [3]Vec3, frame: Frame) ?Flat {
        var spots: [3][2]f32 = undefined;
        var levels: [3]f32 = undefined;

        for (corners, &spots, &levels) |corner, *spot, *level| {
            const rel = corner.sub(frame.at);

            spot.* = .{ rel.dot(frame.side[0]), rel.dot(frame.side[1]) };
            level.* = rel.dot(frame.normal);
        }

        const lo = [2]f32{ @min(spots[0][0], spots[1][0], spots[2][0]), @min(spots[0][1], spots[1][1], spots[2][1]) };
        const hi = [2]f32{ @max(spots[0][0], spots[1][0], spots[2][0]), @max(spots[0][1], spots[1][1], spots[2][1]) };

        if (lo[0] > frame.half or lo[1] > frame.half or hi[0] < -frame.half or hi[1] < -frame.half) return null;
        if (@min(levels[0], levels[1], levels[2]) > frame.depth or @max(levels[0], levels[1], levels[2]) < -frame.depth) return null;

        const ab = [2]f32{ spots[1][0] - spots[0][0], spots[1][1] - spots[0][1] };
        const ac = [2]f32{ spots[2][0] - spots[0][0], spots[2][1] - spots[0][1] };
        const area = ab[0] * ac[1] - ab[1] * ac[0];

        if (area < 1e-8) return null;

        return .{ .lo = lo, .hi = hi, .spots = spots, .ab = .{ -ab[1] / area, ab[0] / area }, .ac = .{ ac[1] / area, -ac[0] / area }, .level = levels[0], .climb = .{ levels[1] - levels[0], levels[2] - levels[0] } };
    }

    pub fn rise(p: *const Patch, a: f32, b: f32, depth: f32) ?f32 {
        const slack = 1e-3;
        var best = -depth;
        var found = false;

        for (p.faces[0..p.count]) |f| {
            if (a < f.lo[0] or a > f.hi[0] or b < f.lo[1] or b > f.hi[1]) continue;

            const x = a - f.spots[0][0];
            const y = b - f.spots[0][1];
            const u = x * f.ac[0] + y * f.ac[1];
            const v = x * f.ab[0] + y * f.ab[1];

            if (u < -slack or v < -slack or u + v > 1 + slack) continue;

            const level = f.level + u * f.climb[0] + v * f.climb[1];

            if (level > depth or level < best) continue;

            best = level;
            found = true;
        }

        return if (found) best else null;
    }

    pub fn begin(p: *Patch, half: f32) void {
        p.half = half;
        p.held = p.keep(half).len;
        p.turn = 0;
        p.made = 0;
    }

    pub fn split(p: *Patch, budget: usize) bool {
        const all = p.kept[0..p.held];

        const crumb: f32 = if (all.len > 128) p.half * p.half * 0.0005 else sliver;

        p.work = 0;

        while (p.turn < all.len and p.work < budget) : (p.turn += 1) {
            const i = all[p.turn];

            for (p.bare(all, i, p.half, crumb)) |rim| {
                if (rim.n < 3) continue;
                if (p.made == p.pieces.len) return true;

                p.pieces[p.made] = .{ .face = i, .share = rim.area() / outward(rim.at[0..rim.n], p.half), .rim = rim };
                p.made += 1;
            }
        }

        return p.turn == all.len;
    }

    pub fn finish(p: *const Patch, out: [][4][3]f16) usize {
        const all = p.kept[0..p.held];
        const pieces = p.pieces[0..p.made];

        for ([_]f32{ 0, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1 }) |least| {
            var need: usize = 0;

            for (pieces) |piece| {
                if (piece.share >= least) need += (piece.rim.n - 1) / 2;
            }

            if (need > out.len) continue;

            var count: usize = 0;

            for (pieces) |piece| {
                if (piece.share >= least) count = p.lay(all, p.faces[piece.face], piece.rim, out, count) orelse return count;
            }

            return count;
        }

        return 0;
    }

    fn keep(p: *Patch, half: f32) []const u16 {
        const steep = 8;
        var count: usize = 0;

        for (p.faces[0..p.count], 0..) |f, i| {
            const lean = f.slope();

            if (lean[0] * lean[0] + lean[1] * lean[1] > steep) continue;

            const rim = f.within(half);

            if (rim.n < 3 or rim.area() < half * half * 0.0002) continue;
            if (count == p.kept.len) break;

            p.kept[count] = @intCast(i);
            count += 1;
        }

        std.mem.sort(u16, p.kept[0..count], p, wider);

        return p.kept[0..count];
    }

    fn wider(p: *Patch, a: u16, b: u16) bool {
        const x = spread(&p.faces[a].spots);
        const y = spread(&p.faces[b].spots);

        return if (x == y) a < b else x > y;
    }

    fn bare(p: *Patch, all: []const u16, i: u16, half: f32, crumb: f32) []const Rim {
        const f = &p.faces[i];
        const full = f.within(half);
        var bits = &p.bits[0];
        var next = &p.bits[1];
        var n: usize = 1;

        bits[0] = full;

        covers: for (all) |j| {
            const g = &p.faces[j];

            if (n == 0) break;

            p.work += 1;

            if (j == i) continue;
            if (g.lo[0] >= f.hi[0] or g.hi[0] <= f.lo[0] or g.lo[1] >= f.hi[1] or g.hi[1] <= f.lo[1]) continue;

            const edges = g.hides(f, full, crumb, p.cover, j < i) orelse continue;

            var made: usize = 0;

            p.work += n * 16;

            for (bits[0..n]) |*bit| {
                var rest = bit.*;

                if (all.len > 128 and !bit.meets(g, edges)) {
                    if (made == next.len) continue :covers;

                    next[made] = bit.*;
                    made += 1;

                    continue;
                }

                for (edges.at[0..edges.n]) |edge| {
                    const off = rest.side(edge[0], edge[1], false);

                    if (off.area() > sliver) {
                        if (made == next.len) continue :covers;

                        next[made] = off;
                        made += 1;
                    }

                    rest = rest.side(edge[0], edge[1], true);

                    if (rest.n < 3) break;
                }
            }

            std.mem.swap(*[384]Rim, &bits, &next);
            n = made;
        }

        return bits[0..n];
    }

    fn lay(p: *const Patch, all: []const u16, f: Flat, rim: Rim, out: [][4][3]f16, from: usize) ?usize {
        var levels: [14]f32 = undefined;
        var count = from;
        var i: usize = 1;

        const box = rim.bounds();
        var near: [96]u16 = undefined;
        var found: usize = 0;

        for (all) |j| {
            const g = &p.faces[j];

            if (box[0][0] > g.hi[0] + 0.002 or box[1][0] < g.lo[0] - 0.002 or box[0][1] > g.hi[1] + 0.002 or box[1][1] < g.lo[1] - 0.002) continue;
            if (found == near.len) break;

            near[found] = j;
            found += 1;
        }

        for (rim.at[0..rim.n], levels[0..rim.n]) |at, *level| level.* = p.hem(near[0..found], at, f.over(at));

        while (i + 1 < rim.n) : (i += 2) {
            if (count == out.len) return null;

            for ([_]usize{ 0, i, i + 1, @min(i + 2, rim.n - 1) }, &out[count]) |k, *o| o.* = .{ @floatCast(rim.at[k][0]), @floatCast(rim.at[k][1]), @floatCast(levels[k]) };

            count += 1;
        }

        return count;
    }

    fn hem(p: *const Patch, all: []const u16, at: [2]f32, level: f32) f32 {
        var top = level;

        for (all) |j| {
            const g = &p.faces[j];

            if (at[0] < g.lo[0] - 0.002 or at[0] > g.hi[0] + 0.002 or at[1] < g.lo[1] - 0.002 or at[1] > g.hi[1] + 0.002) continue;
            if (!g.holds(at)) continue;

            const other = g.over(at);

            if (other < level + seam) top = @max(top, other);
        }

        return top;
    }

    const seam: f32 = 0.08;
    const sliver: f32 = 1e-4;

    const Rim = struct {
        at: [14][2]f32 = undefined,
        n: usize = 0,

        fn area(r: Rim) f32 {
            return if (r.n < 3) 0 else spread(r.at[0..r.n]);
        }

        fn bounds(r: *const Rim) [2][2]f32 {
            var lo = r.at[0];
            var hi = r.at[0];

            for (r.at[1..r.n]) |a| {
                lo = .{ @min(lo[0], a[0]), @min(lo[1], a[1]) };
                hi = .{ @max(hi[0], a[0]), @max(hi[1], a[1]) };
            }

            return .{ lo, hi };
        }

        fn meets(r: *const Rim, g: *const Flat, edges: Edges) bool {
            const box = r.bounds();

            if (box[0][0] >= g.hi[0] or box[1][0] <= g.lo[0] or box[0][1] >= g.hi[1] or box[1][1] <= g.lo[1]) return false;

            var both = r.*;

            for (edges.at[0..edges.n]) |edge| {
                both = both.side(edge[0], edge[1], true);

                if (both.n < 3) return false;
            }

            return both.area() > sliver;
        }

        fn mid(r: Rim) [2]f32 {
            var sum: [2]f32 = .{ 0, 0 };

            for (r.at[0..r.n]) |a| sum = .{ sum[0] + a[0], sum[1] + a[1] };

            const share = 1 / @as(f32, @floatFromInt(r.n));

            return .{ sum[0] * share, sum[1] * share };
        }

        fn side(r: Rim, from: [2]f32, to: [2]f32, inner: bool) Rim {
            const way = [2]f32{ to[0] - from[0], to[1] - from[1] };
            var out: Rim = .{};

            for (r.at[0..r.n], 0..) |a, i| {
                const b = r.at[(i + 1) % r.n];
                const here = way[0] * (a[1] - from[1]) - way[1] * (a[0] - from[0]);
                const next = way[0] * (b[1] - from[1]) - way[1] * (b[0] - from[0]);
                const in = if (inner) here >= 0 else here <= 0;

                if (in and out.n < out.at.len) {
                    out.at[out.n] = a;
                    out.n += 1;
                }

                if (here * next < 0 and out.n < out.at.len) {
                    const k = here / (here - next);

                    out.at[out.n] = .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k };
                    out.n += 1;
                }
            }

            return out;
        }
    };

    fn outward(rim: []const [2]f32, half: f32) f32 {
        var nearest: f32 = 2;

        for (rim) |r| nearest = @min(nearest, (r[0] * r[0] + r[1] * r[1]) / (half * half));

        return 0.1 + 2 * nearest;
    }

    fn spread(rim: []const [2]f32) f32 {
        var sum: f32 = 0;

        for (rim, 0..) |a, i| {
            const b = rim[(i + 1) % rim.len];

            sum += a[0] * b[1] - a[1] * b[0];
        }

        return sum * 0.5;
    }
};

fn apart(lo: Vec3, hi: Vec3, a: Vec3, b: Vec3) bool {
    return a.x > hi.x or b.x < lo.x or a.y > hi.y or b.y < lo.y or a.z > hi.z or b.z < lo.z;
}
