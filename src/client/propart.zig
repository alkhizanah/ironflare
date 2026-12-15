const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const settings = @import("settings.zig");
const mesh = @import("mesh.zig");

const props = shared.props;
const world = shared.world;
const Vec3 = shared.math.Vec3;
const pvs = @import("pvs.zig");
const assets = @import("assets.zig");
const occlude = @import("occlude.zig");
const etc = @import("etc.zig");
const buildingfinish = @import("buildingfinish.zig");
const propao = @import("propao.zig");
const jobs = @import("jobs.zig");

const glGenQueries = @import("glproc.zig").genQueries;
const glBeginQuery = @import("glproc.zig").beginQuery;
const glEndQuery = @import("glproc.zig").endQuery;
const glGetQueryObjectuiv = @import("glproc.zig").getQueryObjectuiv;
extern fn glColorMask(r: u8, g: u8, b: u8, a: u8) void;
extern fn glDepthMask(f: u8) void;
extern fn glDepthFunc(f: c_uint) void;

const kind_count = props.kind_capacity;
const max_steps = 7;
pub var steps_allowed: usize = 5;
const far_level = max_steps + 1;
const distant_level = far_level + 1;
const level_count = distant_level + 1;

const Slot = struct {
    model: ?rl.Model = null,
    lod: ?rl.Model = null,
    distant: ?rl.Model = null,
    impostor_pixels: f32 = 0,
    steps: [max_steps]u16 = @splat(0),
    step_err: [max_steps]f32 = @splat(0),
    card_step: [max_steps + 1]u8 = @splat(0),
    chain: bool = false,
    soft: bool = false,
    leafy: bool = false,
    all: []rl.Matrix = &.{},
    spots: []Vec3 = &.{},
    visible: []rl.Matrix = &.{},
    count: usize = 0,
    vbo: c_uint = 0,
    cells: []Cell = &.{},
    size: f32 = 0,
    extent: f32 = 0,
};

const Bounds = struct {
    spheres: []Sphere = &.{},
    flat: [][16]f32 = &.{},
    min: Vec3 = .{},
    max: Vec3 = .{},
    rects: [level_count][]occlude.Box = @splat(&.{}),
};

const small_cast: f32 = 0.6;
var bounds: [kind_count]Bounds = @splat(.{});

const Sphere = struct {
    center: Vec3,
    radius: f32,
    scale: f32,
};

const Batch = struct {
    kind: u16,
    level: u8,
    fading: bool = false,
    start: u32,
    count: u32,
};

var stage: [][16]f32 = &.{};
var stream: [3]c_uint = @splat(0);
var stream_frame: usize = 0;
pub var reuse_every: u32 = 1;
var reuse_tick: u32 = 0;

const Batches = struct { list: [kind_count * level_count]Batch = undefined, n: usize = 0 };

var batches: [2]Batches = @splat(.{});
var batches_ready = false;

const NearBatch = struct {
    batch: Batch,
    depth: f32,

    fn nearer(_: void, a: NearBatch, b: NearBatch) bool {
        if (a.depth == b.depth) return a.batch.start < b.batch.start;
        return a.depth < b.depth;
    }
};
var opaque_order: [kind_count * level_count]NearBatch = undefined;
const Picks = struct {
    index: []u32 = &.{},
    level: []u8 = &.{},
    coverage: []f32 = &.{},

    fn alloc(gpa: std.mem.Allocator, total: usize) Picks {
        const index = gpa.alloc(u32, total) catch return .{};
        const level = gpa.alloc(u8, total) catch {
            gpa.free(index);

            return .{};
        };
        const coverage = gpa.alloc(f32, total) catch {
            gpa.free(index);
            gpa.free(level);

            return .{};
        };

        return .{ .index = index, .level = level, .coverage = coverage };
    }

    fn free(list: *Picks, gpa: std.mem.Allocator) void {
        gpa.free(list.index);
        gpa.free(list.level);
        gpa.free(list.coverage);
        list.* = .{};
    }
};

const none: u8 = 255;

const Shown = struct {
    level: u8 = none,
    seen: u32 = 0,
};

var shown: []Shown = &.{};
var shown_frame: u32 = 1;
pub var hysteresis: f32 = 0.12;
pub var coarse: f32 = 1;
pub var coarse_from: f32 = 10;
pub var coarse_ramp: f32 = 20;
pub var near_start: f32 = 10;
pub var near_ramp: f32 = 8;
pub var shrink_band: f32 = 0.25;
pub var reach_scale: f32 = 1;
pub var far_cap: f32 = 1e9;

const Pass = struct {
    p: *Props,
    eye: Vec3,
    visibility: pvs.View,
    seen: ?usize,
    occluder_reach: f32,
};

var picks: Picks = .{};
var occluders: Picks = .{};
var picked: [kind_count]u32 = @splat(0);
var blends: [kind_count]u32 = @splat(0);
var occluder_count: [kind_count]u32 = @splat(0);
var level_counts: [kind_count][level_count]u32 = undefined;
const max_cells = 1600;
var chosen: [kind_count][max_cells]u8 = undefined;

const Cell = struct {
    start: u32,
    count: u32,
    center: Vec3,
    radius: f32,
    bound: Vec3,
    bound_radius: f32,
};

const cell_size: f32 = 32;
const min_pixels: f32 = 5;
pub var lod_pixels: f32 = 100;
pub var prepass_on = true;
const distant_card_pixels: f32 = 20;
pub var lod_tolerance: f32 = 1;
pub var far_tolerance: f32 = 8;
pub var chain_min_pixels: f32 = 24;
pub var lod_ref = false;
const forest_tree_lod_start: f32 = 0.45;
pub const default_race_foliage_lod: f32 = 2.4;
pub const default_race_detail_radius: f32 = 36;
pub var race_foliage_lod = default_race_foliage_lod;
pub var race_detail_radius = default_race_detail_radius;
const keep_near: f32 = 15;
const near_occluders: f32 = 40;

var step_pool: [kind_count * max_steps]rl.Model = undefined;
var first_id: [kind_count]u32 = @splat(0);
var seen_cell: ?usize = null;

const Seen = struct {
    const cell: f32 = 8;
    const magic: u32 = 0x31495650;
    const top: f32 = 3.2;
    const heights = [_]f32{ 1.0, 1.7, 2.9 };
    const Header = extern struct { magic: u32, n: u32, origin: f32, count: u32, hash: u64 };

    var n: usize = 0;
    var origin: f32 = 0;
    var words: usize = 0;
    var bits: []u64 = &.{};
    var ready = false;

    fn layout(count: usize) void {
        origin = -shared.terrain.play;
        n = @intFromFloat(@ceil(shared.terrain.play * 2 / cell));
        words = (count + 63) / 64;
    }

    fn at(eye: Vec3) ?usize {
        if (!ready or eye.y > shared.terrain.height(eye.x, eye.z) + top) return null;

        const fx = @floor((eye.x - origin) / cell);
        const fz = @floor((eye.z - origin) / cell);

        if (fx < 0 or fz < 0 or fx >= @as(f32, @floatFromInt(n)) or fz >= @as(f32, @floatFromInt(n))) return null;

        return @as(usize, @intFromFloat(fz)) * n + @as(usize, @intFromFloat(fx));
    }

    fn has(c: usize, id: usize) bool {
        return bits[c * words + id / 64] & (@as(u64, 1) << @intCast(id % 64)) != 0;
    }
};

fn toRl(v: Vec3) rl.Vector3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn mark(row: []u64, id: u32) void {
    row[id / 64] |= @as(u64, 1) << @intCast(id % 64);
}

fn kindOf(p: *const Props, firsts: [kind_count]u32, id: u32) usize {
    var best: usize = 0;

    for (&p.slots, 0..) |*slot, i| {
        if (slot.model == null or glassy(i)) continue;

        if (firsts[i] <= id and firsts[i] >= firsts[best]) best = i;
    }

    return best;
}

fn drawWith(model: rl.Model, shader: rl.Shader, vbo: c_uint, start: usize, count: usize) void {
    for (0..@intCast(model.meshCount)) |m| {
        var material = model.materials[@intCast(model.meshMaterial[m])];

        material.shader = shader;
        gfx.drawFromBuffer(model.meshes[m], material, vbo, start * 64, count);
    }
}

fn placementHash(p: *const Props) u64 {
    var h = std.hash.Wyhash.init(11);

    for (&p.slots, 0..) |*slot, i| {
        if (slot.model == null or glassy(i)) continue;

        h.update(std.mem.asBytes(&i));
        h.update(std.mem.sliceAsBytes(slot.spots[0..slot.count]));
    }

    return h.final();
}

fn seenPath(buf: []u8) [:0]const u8 {
    var rel: [96]u8 = undefined;
    const sub = std.fmt.bufPrint(&rel, "pvs/{s}.props", .{@tagName(shared.terrain.current)}) catch return "";

    return assets.file(buf, sub);
}

fn loadSeen(p: *const Props, total: usize) void {
    Seen.ready = false;

    if (std.c.getenv("DF_NOSEEN") != null) return;

    var buf: [512]u8 = undefined;
    const path = seenPath(&buf);

    if (path.len == 0 or !assets.exists(path)) return;

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return;

    defer rl.UnloadFileData(raw);

    const len: usize = @intCast(size);

    if (len < @sizeOf(Seen.Header)) return;

    const head = std.mem.bytesToValue(Seen.Header, raw[0..@sizeOf(Seen.Header)]);

    Seen.layout(total);

    if (head.magic != Seen.magic or head.n != Seen.n or head.count != total or head.hash != placementHash(p)) return;

    if (len != @sizeOf(Seen.Header) + Seen.n * Seen.n * Seen.words * 8) return;

    const gpa = std.heap.page_allocator;

    const next = gpa.alloc(u64, Seen.n * Seen.n * Seen.words) catch return;

    @memcpy(std.mem.sliceAsBytes(next), raw[@sizeOf(Seen.Header)..len]);
    gpa.free(Seen.bits);
    Seen.bits = next;
    Seen.ready = true;
    rl.TraceLog(rl.LOG_INFO, "Prop visibility loaded (%u instances)", head.count);
}

const id_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in mat4 instanceTransform;
    \\uniform mat4 mvp;
    \\flat out int vid;
    \\void main() {
    \\    mat4 m = instanceTransform;
    \\    vid = int(m[0][3] + 0.5);
    \\    m[0][3] = 0.0;
    \\    gl_Position = mvp * m * vec4(vertexPosition, 1.0);
    \\}
;

const id_fs =
    \\#version 330
    \\flat in int vid;
    \\out vec4 finalColor;
    \\void main() {
    \\    finalColor = vec4(float(vid & 255), float((vid >> 8) & 255), float((vid >> 16) & 255), 255.0) / 255.0;
    \\}
;
var step_used: usize = 0;

pub var tri_count: [kind_count]u64 = @splat(0);

fn modelTris(m: rl.Model) u64 {
    var t: u64 = 0;

    for (m.meshes[0..@intCast(m.meshCount)]) |me| t += @intCast(me.triangleCount);

    return t;
}

pub fn dumpTris() void {
    var order: [kind_count]usize = undefined;

    for (&order, 0..) |*o, i| o.* = i;

    std.mem.sort(usize, &order, {}, struct {
        fn less(_: void, a: usize, b: usize) bool {
            return tri_count[a] > tri_count[b];
        }
    }.less);

    var total: u64 = 0;

    for (tri_count) |t| total += t;

    std.debug.print("props tris total {d}\n", .{total});

    for (order[0..12]) |k| std.debug.print("  {s} {d}\n", .{ props.info(@fromBackingInt(@intCast(k))).file, tri_count[k] });
}

fn cellKey(p: Vec3) i64 {
    const cx: i64 = @intFromFloat(@floor(p.x / cell_size));
    const cz: i64 = @intFromFloat(@floor(p.z / cell_size));

    return (cz + 4096) * 8192 + (cx + 4096);
}

fn buildCells(gpa: std.mem.Allocator, slot: *Slot, scales: []const f32) void {
    const n = slot.count;

    if (n == 0) return;

    const order = gpa.alloc(u32, n) catch return;

    defer gpa.free(order);

    for (order, 0..) |*o, i| o.* = @intCast(i);

    const Ctx = struct {
        spots: []const Vec3,

        fn less(ctx: @This(), a: u32, b: u32) bool {
            return cellKey(ctx.spots[a]) < cellKey(ctx.spots[b]);
        }
    };

    std.mem.sort(u32, order, Ctx{ .spots = slot.spots[0..n] }, Ctx.less);

    const all = gpa.dupe(rl.Matrix, slot.all[0..n]) catch return;
    const spots = gpa.dupe(Vec3, slot.spots[0..n]) catch return;

    defer gpa.free(all);
    defer gpa.free(spots);

    var max_scale: f32 = 0;

    for (order, 0..) |o, i| {
        slot.all[i] = all[o];
        slot.spots[i] = spots[o];
        max_scale = @max(max_scale, scales[o]);
    }

    const margin = slot.extent * max_scale;

    slot.size = margin;
    var cells: std.ArrayList(Cell) = .empty;
    var i: usize = 0;

    while (i < n) {
        const key = cellKey(slot.spots[i]);
        var j = i;
        var lo_y: f32 = 1e9;
        var hi_y: f32 = -1e9;
        var lo_x: f32 = 1e9;
        var hi_x: f32 = -1e9;
        var lo_z: f32 = 1e9;
        var hi_z: f32 = -1e9;

        while (j < n and cellKey(slot.spots[j]) == key) : (j += 1) {
            lo_x = @min(lo_x, slot.spots[j].x);
            hi_x = @max(hi_x, slot.spots[j].x);
            lo_y = @min(lo_y, slot.spots[j].y);
            hi_y = @max(hi_y, slot.spots[j].y);
            lo_z = @min(lo_z, slot.spots[j].z);
            hi_z = @max(hi_z, slot.spots[j].z);
        }

        const cx = (@floor(slot.spots[i].x / cell_size) + 0.5) * cell_size;
        const cz = (@floor(slot.spots[i].z / cell_size) + 0.5) * cell_size;
        const half_y = (hi_y - lo_y) / 2;
        const half_x = (hi_x - lo_x) / 2;
        const half_z = (hi_z - lo_z) / 2;
        const center: Vec3 = .{ .x = cx, .y = (lo_y + hi_y) / 2, .z = cz };
        const radius = @sqrt(cell_size * cell_size / 2 + half_y * half_y) + margin;
        const bound: Vec3 = .{ .x = (lo_x + hi_x) / 2, .y = center.y, .z = (lo_z + hi_z) / 2 };
        const bound_radius = @sqrt(half_x * half_x + half_y * half_y + half_z * half_z) + margin;

        cells.append(gpa, .{
            .start = @intCast(i),
            .count = @intCast(j - i),
            .center = center,
            .radius = radius,
            .bound = bound,
            .bound_radius = bound_radius,
        }) catch return;
        i = j;
    }

    slot.cells = cells.toOwnedSlice(gpa) catch &.{};
}

fn buildSpheres(gpa: std.mem.Allocator, slot: *const Slot, bound: *Bounds, finish: ?buildingfinish.Finish) void {
    const spheres = gpa.alloc(Sphere, slot.count) catch return;
    const flat = gpa.alloc([16]f32, slot.count) catch return gpa.free(spheres);

    const c = bound.min.add(bound.max).scale(0.5);
    const radius = bound.max.sub(bound.min).length() / 2 + slot.extent * 0.021;

    for (slot.all[0..slot.count], spheres, flat) |m, *s, *f| {
        const scale = (Vec3{ .x = m.m0, .y = m.m1, .z = m.m2 }).length();

        s.* = .{
            .center = .{
                .x = m.m0 * c.x + m.m4 * c.y + m.m8 * c.z + m.m12,
                .y = m.m1 * c.x + m.m5 * c.y + m.m9 * c.z + m.m13,
                .z = m.m2 * c.x + m.m6 * c.y + m.m10 * c.z + m.m14,
            },
            .radius = radius * scale + 0.1,
            .scale = scale,
        };
        f.* = .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };
        if (finish) |palette| {
            // The lit instance shader uses the unused last row of the affine basis.
            if (slot.count > 1) f[3] = buildingfinish.pigment(m.m12, m.m14);
            f[7] = @floatFromInt(palette.surfaces);
            f[11] = if (palette.pane) |cell| -3 - @as(f32, @floatFromInt(cell)) else palette.rows;
        }
    }

    bound.spheres = spheres;
    bound.flat = flat;
}

fn widen(bound: *Bounds, model: rl.Model) void {
    const box = rl.GetModelBoundingBox(model);

    bound.min = .{ .x = @min(bound.min.x, box.min.x), .y = @min(bound.min.y, box.min.y), .z = @min(bound.min.z, box.min.z) };
    bound.max = .{ .x = @max(bound.max.x, box.max.x), .y = @max(bound.max.y, box.max.y), .z = @max(bound.max.z, box.max.z) };
}

fn occluder(i: usize) bool {
    const info = props.info(@fromBackingInt(@intCast(i)));
    const own = if (shared.maps.current()) |d| d.occluders and isLocal(info.file, d.props) else false;

    return !info.foliage and !glassy(i) and (own or std.mem.startsWith(u8, info.file, "japan/")) and switch (info.group) {
        .tree, .bush, .ground => false,
        else => true,
    };
}

fn isLocal(file: []const u8, local: []const props.Info) bool {
    for (local) |l| {
        if (std.mem.eql(u8, l.file, file)) return true;
    }

    return false;
}

fn deepLods(stem: []const u8) bool {
    for ([_][]const u8{ "tower", "apartment", "corner", "shop2", "shop3", "wide", "parlour" }) |name| {
        if (std.mem.eql(u8, stem, name)) return true;
    }

    return false;
}

fn borrowTextures(step: rl.Model, owner: rl.Model) void {
    if (step.materialCount != owner.materialCount) return;

    const default = rlgl.rlGetTextureIdDefault();

    for (step.materials[1..@intCast(step.materialCount)], owner.materials[1..@intCast(owner.materialCount)]) |*mine, theirs| {
        const albedo = theirs.maps[@intCast(rl.MATERIAL_MAP_ALBEDO)].texture;

        if (albedo.id == 0 or albedo.id == default) continue;

        if (mine.maps[@intCast(rl.MATERIAL_MAP_ALBEDO)].texture.id != default) continue;

        mine.maps[@intCast(rl.MATERIAL_MAP_ALBEDO)].texture = albedo;
        mine.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture = theirs.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture;
    }
}

fn loadDistantCard(dir: []const u8, stem: []const u8, impostor: rl.Model) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.distant.glb", .{ dir, stem }, 0) catch return null;
    if (!assets.exists(path)) return null;

    const model = rl.LoadModel(path.ptr);
    if (model.meshCount == 0) return null;

    borrowTextures(model, impostor);
    mesh.dropCpu(model);
    return model;
}

fn faceCard(transform: *[16]f32, eye: Vec3, scale: f32) void {
    const x = eye.x - transform[12];
    const z = eye.z - transform[14];
    const k = scale / @sqrt(x * x + z * z);

    transform[0] = z * k;
    transform[2] = -x * k;
    transform[8] = x * k;
    transform[10] = z * k;
}

fn loadSteps(slot: *Slot, dir: []const u8, stem: []const u8, info: props.Info, bound: *Bounds, solid: bool, ao: ?*propao.Source, owner: rl.Model) void {
    const file = info.file;
    var buf: [512]u8 = undefined;
    const errs_path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.lods", .{ dir, stem }, 0) catch return;

    if (!assets.exists(errs_path)) return;

    const text = rl.LoadFileText(errs_path.ptr);

    if (text == null) return;

    defer rl.UnloadFileText(text);

    slot.leafy = std.mem.indexOf(u8, std.mem.sliceTo(text, 0), "foliage") != null;

    var it = std.mem.tokenizeAny(u8, std.mem.sliceTo(text, 0), " \n");
    var k: usize = 0;

    while (it.next()) |tok| : (k +%= 1) {
        if (std.mem.eql(u8, tok, "foliage")) {
            slot.leafy = true;
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "impostor")) {
            const pixels = std.fmt.parseFloat(f32, it.next() orelse "") catch 0;

            slot.impostor_pixels = @max(info.impostor_pixels, pixels);
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "chain")) {
            slot.chain = true;
            slot.soft = std.mem.indexOf(u8, file, "japan/cherry") != null or std.mem.indexOf(u8, file, "japan/maple") != null or std.mem.indexOf(u8, file, "japan/tree") != null or std.mem.indexOf(u8, file, "japan/bush") != null;
            break;
        }

        if (k >= slot.steps.len or (k >= 5 and !deepLods(stem))) continue;

        const err = std.fmt.parseFloat(f32, tok) catch break;
        var path_buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.lod{d}.glb", .{ dir, stem, k + 1 }, 0) catch break;

        if (!assets.exists(path)) break;

        const model = rl.LoadModel(path.ptr);

        if (model.meshCount == 0) break;

        etc.apply(model, path);
        borrowTextures(model, owner);

        if (step_used == step_pool.len) break;

        tint(model, info, slot.leafy);

        propao.transfer(model, ao, path);

        if (solid) bound.rects[k + 1] = occlude.extract(std.heap.page_allocator, model);

        widen(bound, model);
        mesh.dropCpu(model);
        step_pool[step_used] = model;
        step_used += 1;
        slot.steps[k] = @intCast(step_used);
        slot.step_err[k] = if (k == 0) err else err / info.mid_lod_tolerance;
    }
}

fn tolerance(slot: *const Slot, flat: f32) f32 {
    const bias = (1 + (coarse - 1) * std.math.clamp((flat - coarse_from) / coarse_ramp, 0, 1)) * (if (slot.soft and coarse > 1) @as(f32, 2.4) else 1);

    if (!slot.chain or flat <= near_start) return lod_tolerance * bias;

    const t = @min((flat - near_start) / @max(near_ramp, 0.001), 1);

    return (lod_tolerance + (@min(far_tolerance, far_cap) - lod_tolerance) * t) * bias;
}

fn choose(slot: *const Slot, flat: f32, lod_from: f32, scale: f32, before: u8) usize {
    const level = pickLevel(slot, flat, lod_from, scale);

    if (before == none or before == level) return level;

    const nearer = pickLevel(slot, flat * (1 - hysteresis), lod_from, scale);
    const farther = pickLevel(slot, flat * (1 + hysteresis), lod_from, scale);

    return if (before >= nearer and before <= farther) before else level;
}

fn wanted(slot: *const Slot, model: rl.Model, sp: Sphere, eye: Vec3, lod_from: f32, limit: f32, scale: f32, f: *const Shown) u8 {
    if (lod_ref) return 0;

    const d = sp.center.sub(eye);
    const flat = @sqrt(d.x * d.x + d.z * d.z) - sp.radius;
    const before = if (shown_frame -% f.seen <= 8) f.level else none;
    const keep: f32 = if (before == none) 1 else 1 + hysteresis;

    if (flat > limit * keep) return none;

    if (slot.size * keep < gfx.pixelAngle() * min_pixels * coarse * @max(flat, 1)) return none;

    if (slot.chain and flat > keep_near and slot.size * keep < chain_min_pixels * gfx.pixelAngle() * flat) return none;

    const level = choose(slot, flat, lod_from, scale, before);

    return if (levelModel(slot, model, level) == null) none else @intCast(level);
}

fn cellLevel(slot: *const Slot, model: rl.Model, level: u8) u8 {
    return if (levelModel(slot, model, level) == null) none else level;
}

fn coverageAt(slot: *const Slot, sp: Sphere, eye: Vec3, limit: f32) f32 {
    if (shrink_band <= 0 or lod_ref) return 1;

    const d = sp.center.sub(eye);
    const flat = @sqrt(d.x * d.x + d.z * d.z) - sp.radius;
    const pixel = gfx.pixelAngle();
    var cull = @min(limit, slot.size / (pixel * min_pixels));

    if (slot.chain) cull = @min(cull, @max(keep_near, slot.size / (pixel * chain_min_pixels)));

    return 1 - shared.terrain.smooth(cull * (1 - shrink_band), cull, flat);
}

fn track(f: *Shown, want: u8) void {
    f.level = want;
    f.seen = shown_frame;
}

fn raceFoliageScale(slot: *const Slot) f32 {
    if (assets.mobile and slot.impostor_pixels > 0 and shared.terrain.current == .forest_race) return race_foliage_lod;
    return 1;
}

fn farDistance(slot: *const Slot) f32 {
    if (slot.lod == null) return 1e9;
    const pixels = if (slot.impostor_pixels > 0) slot.impostor_pixels else lod_pixels;
    return slot.size / (gfx.pixelAngle() * pixels * coarse * raceFoliageScale(slot));
}

fn pickLevel(slot: *const Slot, flat: f32, lod_from: f32, scale: f32) usize {
    if (lod_ref) return 0;

    const bias = raceFoliageScale(slot);
    const near_band = bias > 1 and flat < race_detail_radius;
    const far_at = if (near_band) lod_from * bias else lod_from;

    if ((!slot.chain or slot.impostor_pixels > 0) and flat >= far_at) return far_level;

    const allowed = @max(flat, 0) * gfx.pixelAngle() * tolerance(slot, flat) * (if (near_band) @as(f32, 1) else bias);
    const forest_race_foliage = assets.mobile and shared.terrain.current == .forest_race and slot.leafy and slot.impostor_pixels > 0;
    var level: usize = if (forest_race_foliage and steps_allowed > 0 and slot.steps[0] != 0 and flat >= far_at * forest_tree_lod_start) 1 else 0;

    for (slot.steps[0..steps_allowed], slot.step_err[0..steps_allowed], 0..) |step, err, k| {
        if (step != 0 and err * scale <= allowed) level = k + 1;
    }

    return level;
}

fn authored(gpa: std.mem.Allocator, dir: []const u8, stem: []const u8) ?[]occlude.Box {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.occ", .{ dir, stem }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const text = rl.LoadFileText(path.ptr);

    if (text == null) return null;

    defer rl.UnloadFileText(text);

    var list: std.ArrayList(occlude.Box) = .empty;
    var lines = std.mem.tokenizeScalar(u8, std.mem.sliceTo(text, 0), '\n');

    while (lines.next()) |line| {
        var it = std.mem.tokenizeScalar(u8, line, ' ');
        var v: [6]f32 = undefined;

        for (&v) |*x| x.* = std.fmt.parseFloat(f32, it.next() orelse "") catch return list.toOwnedSlice(gpa) catch null;

        list.append(gpa, .{ .lo = .{ .x = v[0], .y = v[1], .z = v[2] }, .hi = .{ .x = v[3], .y = v[4], .z = v[5] } }) catch break;
    }

    return list.toOwnedSlice(gpa) catch null;
}

fn levelModel(slot: *const Slot, model: rl.Model, level: usize) ?rl.Model {
    return switch (level) {
        0 => model,
        far_level => slot.lod,
        distant_level => slot.distant,
        else => if (slot.steps[level - 1] == 0) null else step_pool[slot.steps[level - 1] - 1],
    };
}

const deep_footing: f32 = -10;

fn drawnLate(i: usize) bool {
    return props.info(@fromBackingInt(@intCast(i))).min[1] < deep_footing;
}

const KitAtlas = enum { islands_harbour, frontier, frontier_rock, frontier_bend_rock, frontier_bend_brush, forest_camp, japan_shopfront, alpine, cargo_steel };
var atlas_textures: [@typeInfo(KitAtlas).@"enum".field_names.len]rl.Texture2D = @splat(.{});

fn harbourKit(file: []const u8) bool {
    const prefix = "islands/";
    if (!std.mem.startsWith(u8, file, prefix)) return false;
    const name = file[prefix.len..];
    if (std.mem.startsWith(u8, name, "cube") or std.mem.startsWith(u8, name, "dome")) return true;
    for ([_][]const u8{
        "quay.glb", "swall.glb", "stair.glb", "block.glb", "parapet.glb", "boathouse.glb", "cave1.glb", "arch.glb", "windmill.glb", "parasol.glb",
        "olive.glb", "pine.glb", "cypress.glb", "bush.glb", "rbush.glb", "shrub.glb", "basil.glb", "geranium.glb", "bougain.glb", "lemon.glb",
        "outcrop.glb", "rock.glb", "pot.glb", "jar.glb", "sack.glb", "barrel.glb", "chair.glb", "kafe.glb", "taverna.glb",
        "ac.glb", "crates.glb", "awning.glb", "pipes.glb", "wire.glb", "tank.glb",
    }) |part| {
        if (std.mem.eql(u8, name, part)) return true;
    }
    return false;
}

fn namedModel(file: []const u8, names: []const []const u8) bool {
    for (names) |name| {
        if (std.mem.eql(u8, file, name)) return true;
    }
    return false;
}

fn kitAtlas(info: props.Info) ?KitAtlas {
    const file = info.file;
    const separator = std.mem.indexOfScalar(u8, file, '/') orelse return null;
    const kit = file[0..separator];
    const name = file[separator + 1 ..];
    if (std.mem.eql(u8, kit, "frontier")) return .frontier;
    if (std.mem.eql(u8, kit, "frontier_bend") and info.group == .rock) return .frontier_bend_rock;
    if (std.mem.eql(u8, kit, "frontier_bend") and std.mem.startsWith(u8, name, "bend_brush.")) return .frontier_bend_brush;
    if (std.mem.eql(u8, kit, "frontier_ph") and info.group == .rock) return .frontier_rock;
    if (std.mem.eql(u8, kit, "alpine")) return .alpine;
    if (std.mem.eql(u8, kit, "construction") and std.mem.startsWith(u8, name, "box_")) return .cargo_steel;
    if (std.mem.eql(u8, kit, "forest") and !std.mem.endsWith(u8, name, ".impostor.glb") and !namedModel(name, &.{
        "pine.glb", "pine_hp.glb", "pines.glb", "oak.glb", "maple.glb", "birch.glb", "young.glb", "tent.glb", "walltent.glb", "flower.glb",
    })) return .forest_camp;
    if (std.mem.eql(u8, kit, "japan") and namedModel(name, &.{ "board.glb", "noren.glb", "kanji.glb", "vending.glb" })) return .japan_shopfront;
    if (harbourKit(file)) return .islands_harbour;
    return null;
}

fn atlasMaterial(model: rl.Model, atlas: KitAtlas) void {
    const texture = &atlas_textures[@backingInt(atlas)];
    if (texture.id == 0) {
        var path: [512]u8 = undefined;
        var name_buf: [96]u8 = undefined;
        const extension = if (assets.mobile) "etc" else if (atlas == .frontier_bend_brush) "png" else "jpg";
        const name = std.fmt.bufPrint(&name_buf, "textures/{s}.{s}", .{ @tagName(atlas), extension }) catch return;
        if (assets.mobile) {
            texture.* = etc.load(assets.file(&path, name)) orelse return;
        } else {
            texture.* = if (atlas == .frontier_bend_brush) @import("mips.zig").load(assets.file(&path, name).ptr) else rl.LoadTexture(assets.file(&path, name).ptr);
            if (texture.id == 0) return;
            if (texture.mipmaps <= 1) rl.GenTextureMipmaps(texture);
        }
        rl.SetTextureFilter(texture.*, rl.TEXTURE_FILTER_TRILINEAR);
        if (atlas == .frontier_rock or atlas == .frontier_bend_rock) {
            rl.SetTextureFilter(texture.*, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
        }
        rl.SetTextureWrap(texture.*, if (atlas == .frontier_rock or atlas == .frontier_bend_rock) rl.TEXTURE_WRAP_REPEAT else rl.TEXTURE_WRAP_CLAMP);
    }
    for (model.materials[0..@intCast(model.materialCount)]) |*material| {
        material.maps[0].texture = texture.*;
    }
}

fn sharedAtlasTexture(id: c_uint) bool {
    for (atlas_textures) |texture| {
        if (texture.id == id) return true;
    }
    return false;
}

fn dropModel(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        for (m.maps[0..11]) |map| {
            if (map.texture.id > 0 and map.texture.id != rlgl.rlGetTextureIdDefault() and !sharedAtlasTexture(map.texture.id)) rl.UnloadTexture(map.texture);
        }
    }

    rl.UnloadModel(model);
}

fn glassy(i: usize) bool {
    return std.mem.startsWith(u8, props.info(@fromBackingInt(@intCast(i))).file, "prism/glass_pane");
}

var load_counts: [kind_count]usize = @splat(0);
var load_next: usize = 0;

pub const Props = struct {
    slots: [kind_count]Slot = @splat(.{}),

    pub fn unload(p: *Props, gpa: std.mem.Allocator) void {
        batches_ready = false;

        for (&p.slots) |*slot| {
            if (slot.model) |m| dropModel(m);

            // The distant card borrows the main impostor's textures.
            if (slot.distant) |m| rl.UnloadModel(m);
            if (slot.lod) |m| dropModel(m);

            if (slot.vbo != 0) rlgl.rlUnloadVertexBuffer(slot.vbo);

            gpa.free(slot.all);
            gpa.free(slot.spots);
            gpa.free(slot.visible);
            gpa.free(slot.cells);
            slot.* = .{};
        }

        for (&bounds) |*b| {
            gpa.free(b.spheres);
            gpa.free(b.flat);

            for (b.rects) |list| gpa.free(list);

            b.* = .{};
        }

        gpa.free(stage);
        stage = &.{};
        picks.free(gpa);
        gpa.free(shown);
        shown = &.{};
        occluders.free(gpa);

        for (&stream) |*vbo| {
            if (vbo.* != 0) rlgl.rlUnloadVertexBuffer(vbo.*);

            vbo.* = 0;
        }

        for (step_pool[0..step_used]) |m| dropModel(m);
        for (&atlas_textures) |*texture| {
            if (texture.id != 0) rl.UnloadTexture(texture.*);
            texture.* = .{};
        }

        step_used = 0;
    }

    pub fn load(p: *Props, gpa: std.mem.Allocator, dir: []const u8) void {
        p.loadBegin();

        while (p.loadStep(gpa, dir)) {}

        p.loadEnd(gpa);
    }

    pub fn loadBegin(p: *Props) void {
        if (std.c.getenv("DF_FTOL")) |t| far_tolerance = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch far_tolerance;

        lod_ref = std.c.getenv("DF_LODREF") != null;

        if (std.c.getenv("DF_MINPX")) |t| chain_min_pixels = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch chain_min_pixels;

        step_used = 0;
        p.* = .{};
        load_counts = @splat(0);
        load_next = 0;

        for ([_][]const world.Placement{ world.placements, world.scenery }) |group| {
            for (group) |pl| load_counts[@backingInt(pl.kind)] += 1;
        }
    }

    pub fn loadStep(p: *Props, gpa: std.mem.Allocator, dir: []const u8) bool {
        while (load_next < kind_count and load_counts[load_next] == 0) load_next += 1;

        if (load_next >= kind_count) return false;

        const i = load_next;

        load_next += 1;
        assets.pace();
        p.loadSlot(gpa, dir, i, load_counts[i]);

        return true;
    }

    fn loadSlot(p: *Props, gpa: std.mem.Allocator, dir: []const u8, i: usize, count: usize) void {
        const slot = &p.slots[i];
        var buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}", .{ dir, props.info(@fromBackingInt(@intCast(i))).file }, 0) catch return;
        const model = rl.LoadModel(path.ptr);

        if (model.meshCount == 0) return;

        etc.apply(model, path);

        const info = props.info(@fromBackingInt(@intCast(i)));
        const file = info.file;
        var own: ?[]occlude.Box = null;
        var ao = propao.source(model, path);

        defer if (ao) |*src| src.deinit();

        if (std.mem.endsWith(u8, std.mem.sliceTo(file, 0), ".glb")) {
            var lod_buf: [512]u8 = undefined;
            const name = std.mem.sliceTo(file, 0);
            own = if (occluder(i)) authored(gpa, dir, name[0 .. name.len - 4]) else null;

            loadSteps(slot, dir, name[0 .. name.len - 4], info, &bounds[i], occluder(i) and own == null, if (ao) |*src| src else null, model);

            const suffix: []const u8 = if (info.impostor_pixels > 0 or slot.impostor_pixels > 0) ".impostor.glb" else ".lod.glb";
            const lod_path = std.fmt.bufPrintSentinel(&lod_buf, "{s}/{s}{s}", .{ dir, name[0 .. name.len - 4], suffix }, 0) catch "";

            if (lod_path.len > 0 and assets.exists(lod_path)) {
                const lod = rl.LoadModel(lod_path.ptr);

                if (lod.meshCount > 0) {
                    etc.apply(lod, lod_path);

                    tint(lod, info, slot.leafy);

                    if (info.impostor_pixels > 0 or slot.impostor_pixels > 0) {
                        slot.impostor_pixels = @max(slot.impostor_pixels, info.impostor_pixels);
                    } else propao.transfer(lod, if (ao) |*src| src else null, lod_path);

                    if (occluder(i) and own == null) bounds[i].rects[far_level] = occlude.extract(gpa, lod);

                    widen(&bounds[i], lod);
                    mesh.dropCpu(lod);
                    slot.lod = lod;

                    // A transition may borrow a cheaper mesh only if that mesh
                    // plus the billboard fits the original single-mesh budget.
                    if (slot.impostor_pixels > 0) {
                        const card_tris = modelTris(lod);
                        for (&slot.card_step, 0..) |*step, l| {
                            const fine = levelModel(slot, model, l) orelse continue;
                            const next = levelModel(slot, model, l + 1) orelse continue;
                            if (l + 1 < far_level and modelTris(next) + card_tris <= modelTris(fine)) step.* = @intCast(l + 1);
                        }
                    }

                    if (assets.mobile and shared.terrain.current == .forest_race and slot.impostor_pixels > 0)
                        slot.distant = loadDistantCard(dir, name[0 .. name.len - 4], lod);
                }
            }
        }

        tint(model, info, slot.leafy);

        if (ao) |*src| propao.shade(model, src);

        const box = rl.GetModelBoundingBox(model);

        slot.extent = (Vec3{ .x = @max(@abs(box.min.x), @abs(box.max.x)), .y = @max(@abs(box.min.y), @abs(box.max.y)), .z = @max(@abs(box.min.z), @abs(box.max.z)) }).length();
        if (own) |boxes| {
            for (&bounds[i].rects, 0..) |*r, level| r.* = if (level == 0) boxes else gpa.dupe(occlude.Box, boxes) catch &.{};
        } else if (occluder(i)) bounds[i].rects[0] = occlude.extract(gpa, model);

        widen(&bounds[i], model);
        mesh.dropCpu(model);
        slot.model = model;
        slot.all = gpa.alloc(rl.Matrix, count) catch return;
        slot.spots = gpa.alloc(Vec3, count) catch return;
        slot.visible = gpa.alloc(rl.Matrix, count) catch return;
        slot.count = 0;
    }

    pub fn loadEnd(p: *Props, gpa: std.mem.Allocator) void {
        var scales: [kind_count][]f32 = @splat(&.{});

        for (&p.slots, 0..) |*slot, i| {
            if (slot.model != null) scales[i] = gpa.alloc(f32, slot.all.len) catch &.{};
        }

        for ([_][]const world.Placement{ world.placements, world.scenery }) |group| {
            for (group) |pl| {
                const k = @backingInt(pl.kind);
                const slot = &p.slots[k];

                if (slot.model == null or slot.count >= slot.all.len) continue;

                slot.all[slot.count] = mesh.transform(pl.pos, mesh.Basis.yawed(pl.yaw), pl.scale);
                slot.spots[slot.count] = pl.pos;

                if (slot.count < scales[k].len) scales[k][slot.count] = pl.scale;

                slot.count += 1;
            }
        }

        for (&p.slots, 0..) |*slot, i| {
            const model = slot.model orelse continue;
            if (glassy(i)) continue;

            buildCells(gpa, slot, scales[i]);
            const width = model.materials[0].maps[0].texture.width;
            const finish = buildingfinish.forFile(props.info(@fromBackingInt(@intCast(i))).file, width);
            buildSpheres(gpa, slot, &bounds[i], finish);
        }

        var total: usize = 0;

        for (bounds) |b| total += b.spheres.len;

        stage = gpa.alloc([16]f32, total) catch &.{};
        picks = Picks.alloc(gpa, total);
        shown = gpa.alloc(Shown, total) catch &.{};
        @memset(shown, .{});
        occluders = Picks.alloc(gpa, total);

        var next: u32 = 0;

        for (&p.slots, 0..) |*slot, i| {
            first_id[i] = next;

            if (slot.model != null and !glassy(i)) next += @intCast(bounds[i].spheres.len);
        }

        loadSeen(p, next);

        for (scales) |sc| gpa.free(sc);
    }

    pub var shadow_reach: f32 = 75;
    pub var shadow_bush: f32 = 30;
    pub var cast_min: f32 = small_cast;

    fn tooSmallToCast(i: usize, slot: *const Slot) bool {
        if (slot.count == 0) return false;

        const m = slot.all[0];
        const scale = (Vec3{ .x = m.m0, .y = m.m1, .z = m.m2 }).length();
        const size = bounds[i].max.sub(bounds[i].min);

        return @max(size.x, @max(size.y, size.z)) * scale < cast_min;
    }

    fn reach(group: props.Group, shadow: bool) f32 {
        const base: f32 = switch (group) {
            .ground => 55,
            .bush => 90,
            .rock => 220,
            .street => 160,
            else => 1000,
        };

        const stretch = if (group == .rock) @min(reach_scale, 1.3) else reach_scale;
        const cast: f32 = if (group == .rock or group == .street) 1000 else base;

        return if (shadow) @min(cast, if (group == .bush) shadow_bush else shadow_reach) else base * stretch;
    }

    pub fn bakeSeen(p: *Props, out_dir: []const u8) void {
        const gpa = std.heap.page_allocator;
        const res = 256;
        const t0 = rl.GetTime();
        var total: usize = 0;

        for (&p.slots, bounds, 0..) |*slot, b, i| {
            if (slot.model != null and !glassy(i)) total += b.spheres.len;
        }

        Seen.layout(total);

        const cells = Seen.n * Seen.n;
        const raw = gpa.alloc(u64, cells * Seen.words) catch return;
        const staging = gpa.alloc([16]f32, total) catch return;
        const leafy = gpa.alloc(u32, total) catch return;
        var shader = rl.LoadShaderFromMemory(id_vs, id_fs);

        @memset(raw, 0);
        shader.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(shader, "instanceTransform");
        shader.locs[@intCast(rl.SHADER_LOC_MATRIX_MVP)] = rl.GetShaderLocation(shader, "mvp");

        const target = rl.LoadRenderTexture(res, res);
        const vbo = rlgl.rlLoadVertexBuffer(null, @intCast(total * 64), true);
        var queries: [4096]c_uint = undefined;

        glGenQueries(queries.len, &queries);

        const dirs = [6]Vec3{ .{ .x = 1 }, .{ .x = -1 }, .{ .z = 1 }, .{ .z = -1 }, .{ .y = 1 }, .{ .y = -1 } };
        const ups = [6]Vec3{ .{ .y = 1 }, .{ .y = 1 }, .{ .y = 1 }, .{ .y = 1 }, .{ .z = 1 }, .{ .z = 1 } };
        const spread = Seen.cell * 0.3;
        const offsets = [_][2]f32{ .{ 0, 0 }, .{ -spread, -spread }, .{ spread, -spread }, .{ -spread, spread }, .{ spread, spread } };
        const Run = struct { kind: u16, start: u32, count: u32 };
        var runs: [kind_count]Run = undefined;

        for (0..cells) |c| {
            const cx = Seen.origin + (@as(f32, @floatFromInt(c % Seen.n)) + 0.5) * Seen.cell;
            const cz = Seen.origin + (@as(f32, @floatFromInt(c / Seen.n)) + 0.5) * Seen.cell;
            const row = raw[c * Seen.words .. (c + 1) * Seen.words];

            for (offsets) |o| {
                const x = cx + o[0];
                const z = cz + o[1];

                for (Seen.heights) |lift| {
                    const eye = Vec3{ .x = x, .y = shared.terrain.height(x, z) + lift, .z = z };

                    for (dirs, ups) |dir, up| {
                        const side = dir.cross(up);
                        var used: usize = 0;
                        var run_n: usize = 0;
                        var leaf_n: usize = 0;

                        for (&p.slots, 0..) |*slot, i| {
                            if (slot.model == null or glassy(i)) continue;

                            const info = props.info(@fromBackingInt(@intCast(i)));
                            const foliage = info.foliage or info.group == .tree or info.group == .bush;
                            const start = used;

                            for (bounds[i].spheres, 0..) |sp, k| {
                                const to = sp.center.sub(eye);
                                const along = to.dot(dir);
                                const pad = sp.radius * 1.42;

                                if (along < -sp.radius or @abs(to.dot(side)) > along + pad or @abs(to.dot(up)) > along + pad) continue;

                                staging[used] = bounds[i].flat[k];
                                staging[used][3] = @floatFromInt(first_id[i] + k + 1);
                                staging[used][7] = 0;
                                staging[used][11] = 0;

                                if (foliage) {
                                    leafy[leaf_n] = @intCast(used);
                                    leaf_n += 1;
                                }

                                used += 1;
                            }

                            if (used > start) {
                                runs[run_n] = .{ .kind = @intCast(i), .start = @intCast(start), .count = @intCast(used - start) };
                                run_n += 1;
                            }
                        }

                        if (used == 0) continue;

                        rlgl.rlUpdateVertexBuffer(vbo, staging.ptr, @intCast(used * 64), 0);
                        rl.BeginTextureMode(target);
                        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
                        rl.BeginMode3D(.{ .position = toRl(eye), .target = toRl(eye.add(dir)), .up = toRl(up), .fovy = 90, .projection = rl.CAMERA_PERSPECTIVE });
                        rlgl.rlDrawRenderBatchActive();

                        for (runs[0..run_n]) |run| {
                            const info = props.info(@fromBackingInt(@intCast(run.kind)));

                            if (info.foliage or info.group == .tree or info.group == .bush) continue;

                            drawWith(p.slots[run.kind].model.?, shader, vbo, run.start, run.count);
                        }

                        glColorMask(0, 0, 0, 0);
                        glDepthMask(0);
                        rlgl.rlDisableBackfaceCulling();

                        const asked = @min(leaf_n, queries.len);

                        for (leafy[0..asked], 0..) |at, q| {
                            const kind = kindOf(p, first_id, @as(u32, @intFromFloat(staging[at][3])) - 1);

                            glBeginQuery(0x8914, queries[q]);
                            drawWith(p.slots[kind].model.?, shader, vbo, at, 1);
                            glEndQuery(0x8914);
                        }

                        rlgl.rlEnableBackfaceCulling();
                        glDepthMask(1);
                        glColorMask(1, 1, 1, 1);
                        rl.EndMode3D();
                        rl.EndTextureMode();

                        for (leafy[0..asked], 0..) |at, q| {
                            var samples: c_uint = 0;

                            glGetQueryObjectuiv(queries[q], 0x8866, &samples);

                            if (samples > 0) mark(row, @as(u32, @intFromFloat(staging[at][3])) - 1);
                        }

                        for (leafy[asked..leaf_n]) |at| mark(row, @as(u32, @intFromFloat(staging[at][3])) - 1);

                        const image = rl.LoadImageFromTexture(target.texture);
                        const px: [*]const u8 = @ptrCast(image.data.?);

                        for (0..res * res) |q| {
                            const id = @as(u32, px[q * 4]) | (@as(u32, px[q * 4 + 1]) << 8) | (@as(u32, px[q * 4 + 2]) << 16);

                            if (id > 0 and id <= total) mark(row, id - 1);
                        }

                        rl.UnloadImage(image);
                    }
                }
            }

            if (c % Seen.n == 0) std.debug.print("seen row {d}/{d} {d:.0} s\n", .{ c / Seen.n, Seen.n, rl.GetTime() - t0 });
        }

        const merged = gpa.alloc(u64, cells * Seen.words) catch return;

        @memset(merged, 0);

        for (0..cells) |c| {
            const cx: isize = @intCast(c % Seen.n);
            const cz: isize = @intCast(c / Seen.n);

            for ([_]isize{ -1, 0, 1 }) |dz| {
                for ([_]isize{ -1, 0, 1 }) |dx| {
                    const nx = cx + dx;
                    const nz = cz + dz;

                    if (nx < 0 or nz < 0 or nx >= Seen.n or nz >= Seen.n) continue;

                    const from: usize = @intCast(nz * @as(isize, @intCast(Seen.n)) + nx);

                    for (merged[c * Seen.words .. (c + 1) * Seen.words], raw[from * Seen.words .. (from + 1) * Seen.words]) |*m, r| m.* |= r;
                }
            }
        }

        var seen_count: usize = 0;

        for (merged) |w| seen_count += @popCount(w);

        const head = Seen.Header{ .magic = Seen.magic, .n = @intCast(Seen.n), .origin = Seen.origin, .count = @intCast(total), .hash = placementHash(p) };
        var path_buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.props", .{ out_dir, @tagName(shared.terrain.current) }, 0) catch return;
        const data = gpa.alloc(u8, @sizeOf(Seen.Header) + merged.len * 8) catch return;

        @memcpy(data[0..@sizeOf(Seen.Header)], std.mem.asBytes(&head));
        @memcpy(data[@sizeOf(Seen.Header)..], std.mem.sliceAsBytes(merged));
        _ = rl.SaveFileData(path.ptr, data.ptr, @intCast(data.len));
        std.debug.print("seen {s}: {d} cells, {d} instances, {d}% visible per cell, {d:.0} s\n", .{ @tagName(shared.terrain.current), cells, total, seen_count * 100 / @max(1, cells * total), rl.GetTime() - t0 });
    }

    pub fn drawGlass(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        if (r.phase == .shadow) return;

        r.setGlass(0.22);
        p.drawWhere(r, eye, forward, true, false);
        r.setGlass(0);
    }

    pub fn draw(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        p.drawWhere(r, eye, forward, false, false);
    }

    pub fn drawFootings(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        p.drawWhere(r, eye, forward, false, true);
    }

    fn pickCells(pass: *const Pass, i: usize) void {
        const slot = &pass.p.slots[i];
        const bound = &bounds[i];

        occluder_count[i] = 0;

        const model = slot.model orelse return;
        const info = props.info(@fromBackingInt(@intCast(i)));

        if (glassy(i) or bound.spheres.len == 0) return;

        const eye = pass.eye;
        const limit = reach(info.group, false) * settings.view_dist;
        const pixel_limit = gfx.pixelAngle() * min_pixels * coarse;
        const lod_from = farDistance(slot);
        const scale = slot.size / @max(slot.extent, 0.001);
        const cells = slot.cells[0..@min(slot.cells.len, max_cells)];
        const out_index = occluders.index[first_id[i]..][0..bound.spheres.len];
        const out_level = occluders.level[first_id[i]..][0..bound.spheres.len];
        var found: u32 = 0;

        for (cells, 0..) |c, ci| {
            const d = c.center.sub(eye);
            const flat = @sqrt(d.x * d.x + d.z * d.z) - c.radius;

            chosen[i][ci] = 255;

            const band: f32 = if (slot.chain or slot.impostor_pixels > 0) 1 + hysteresis else 1;

            if (!(flat < limit * band and slot.size * band > pixel_limit * @max(flat, 1) and gfx.sphereVisible(c.bound, c.bound_radius))) continue;

            const level = pickLevel(slot, flat, lod_from, scale);

            if (levelModel(slot, model, level) == null) continue;

            chosen[i][ci] = @intCast(level);

            if (bound.rects[level].len == 0) continue;

            for (c.start..c.start + c.count) |k| {
                const sp = bound.spheres[k];
                const to = sp.center.sub(eye);

                if (to.dot(to) > @min(sp.radius * sp.radius * 900, pass.occluder_reach * pass.occluder_reach) or !gfx.sphereVisible(sp.center, sp.radius)) continue;

                out_index[found] = @intCast(k);
                out_level[found] = @intCast(level);
                found += 1;
            }
        }

        occluder_count[i] = found;
    }

    fn pickInstances(pass: *const Pass, i: usize) void {
        const slot = &pass.p.slots[i];
        const bound = &bounds[i];

        picked[i] = 0;
        blends[i] = 0;
        level_counts[i] = @splat(0);

        const model = slot.model orelse return;
        const info = props.info(@fromBackingInt(@intCast(i)));

        if (glassy(i) or bound.spheres.len == 0) return;

        const eye = pass.eye;
        const cells = slot.cells[0..@min(slot.cells.len, max_cells)];
        const sway: f32 = switch (info.group) {
            .tree => 1.0,
            .bush => 0.8,
            .ground => 0.6,
            else => 0,
        };
        const bend = sway * @max(bound.max.y, 0) * 0.015;
        const low = Vec3{ .x = bound.min.x - bend, .y = bound.min.y, .z = bound.min.z - bend };
        const high = Vec3{ .x = bound.max.x + bend, .y = bound.max.y, .z = bound.max.z + bend };
        const lod_from = farDistance(slot);
        const limit = reach(info.group, false) * settings.view_dist;
        const out_index = picks.index[first_id[i]..][0..bound.spheres.len];
        const out_level = picks.level[first_id[i]..][0..bound.spheres.len];
        const out_coverage = picks.coverage[first_id[i]..][0..bound.spheres.len];
        const has_lods = slot.lod != null or slot.steps[0] != 0;
        const max_scale = slot.size / @max(slot.extent, 0.001);
        const impostor_distance = if (assets.mobile and slot.impostor_pixels > 0) lod_from / @max(max_scale, 0.001) else 0;
        const distant_distance = if (slot.distant != null) slot.extent / (gfx.pixelAngle() * distant_card_pixels * raceFoliageScale(slot)) else 0;
        var found: u32 = 0;

        for (cells, 0..) |c, ci| {
            if (chosen[i][ci] == 255) continue;
            // A cell leaving the PVS can still provide an occluder. Track its
            // LOD history so it reappears at the same detail as a continuous view.
            const in_pvs = pass.visibility.visible(c.bound, c.bound_radius);
            const far_cards = if (slot.impostor_pixels > 0 and chosen[i][ci] == far_level) blk: {
                const d = c.center.sub(eye);
                const distance = @sqrt(d.x * d.x + d.z * d.z);
                const fade = @min(limit, slot.size / (gfx.pixelAngle() * min_pixels)) * (1 - shrink_band);
                break :blk distance - c.radius > lod_from / (1 - hysteresis) and distance + c.radius < fade;
            } else false;

            // One conservative occlusion query covers an entire distant stand.
            if (far_cards) {
                const radius: Vec3 = .{ .x = c.bound_radius, .y = c.bound_radius, .z = c.bound_radius };
                if (occlude.hidden(c.bound.sub(radius), c.bound.add(radius), null)) continue;
            }
            for (c.start..c.start + c.count) |k| {
                const sp = bound.spheres[k];

                if (!gfx.sphereVisible(sp.center, sp.radius)) continue;

                if (pass.seen) |sc| {
                    if (!Seen.has(sc, first_id[i] + k)) continue;
                }

                if (!far_cards and occlude.hidden(low, high, &bound.flat[k])) continue;

                const f = &shown[first_id[i] + k];

                // Cells reject groups of objects, but visible meshes switch at their own thresholds.
                const individual = !far_cards and (slot.chain or has_lods);
                const scale = if (assets.mobile) sp.scale else max_scale;
                const lod_distance = if (impostor_distance > 0) impostor_distance * scale else lod_from;

                track(f, if (individual) wanted(slot, model, sp, eye, lod_distance, limit, scale, f) else cellLevel(slot, model, chosen[i][ci]));

                var level = f.level;

                if (!in_pvs or level == none) continue;

                if (level == far_level and distant_distance > 0) {
                    const outer = @max(distant_distance * sp.scale, race_detail_radius) + sp.radius;
                    const to = sp.center.sub(eye);

                    if (to.x * to.x + to.z * to.z > outer * outer) level = distant_level;
                }

                // Keep the authored transform. Fading the footprint avoids
                // trees, roadside debris and buildings growing out of the ground.
                var coverage = if (!far_cards) coverageAt(slot, sp, eye, limit) else 1;
                if (coverage <= 0) continue;

                if (coverage == 1 and level < far_level and slot.card_step[level] != 0 and !lod_ref) {
                    const d = sp.center.sub(eye);
                    const flat = @sqrt(d.x * d.x + d.z * d.z) - sp.radius;
                    const bias = raceFoliageScale(slot);
                    const edge = std.math.clamp(race_detail_radius, lod_distance, lod_distance * bias) / (1 + hysteresis);
                    // Stay inside the approach threshold even when travelling
                    // outwards. Use the same spatial transition in both directions.
                    if (flat >= edge) {
                        level = far_level;
                    } else if (flat > edge * 0.84) {
                        level = slot.card_step[level];
                        coverage = -@max(0.0001, 1 - shared.terrain.smooth(edge * 0.84, edge, flat));
                        blends[i] += 1;
                    }
                }

                out_index[found] = @intCast(k);
                out_level[found] = level;
                out_coverage[found] = coverage;
                level_counts[i][level] += 1;
                found += 1;
            }
        }

        picked[i] = found;
    }

    fn cutoutBatch(p: *Props, b: Batch) bool {
        const slot = &p.slots[b.kind];
        const info = props.info(@fromBackingInt(@intCast(b.kind)));

        return info.foliage or slot.leafy or (slot.impostor_pixels > 0 and b.level >= far_level);
    }

    fn prepass(p: *Props, r: *gfx.Renderer, list: []const Batch, vbo: c_uint, only_cutout: bool) void {
        rlgl.rlDrawRenderBatchActive();
        glColorMask(0, 0, 0, 0);
        rlgl.rlDisableBackfaceCulling();

        for (list) |b| {
            if (!p.cutoutBatch(b)) continue;

            const slot = &p.slots[b.kind];
            const model = slot.model orelse continue;
            const info = props.info(@fromBackingInt(@intCast(b.kind)));
            const m = levelModel(slot, model, b.level) orelse continue;

            const sway: f32 = switch (info.group) {
                .tree => 1.0,
                .bush => 0.8,
                .ground => 0.6,
                else => 0,
            };

            r.prepassRange(m, vbo, b.start, b.count, sway, only_cutout);
        }

        rlgl.rlEnableBackfaceCulling();
        glColorMask(1, 1, 1, 1);
    }

    fn drawBatches(p: *Props, r: *gfx.Renderer, list: []const Batch, vbo: c_uint) void {
        const early = prepass_on and r.phase == .main;
        const opaque_first = early and shared.terrain.current == .forest_race;
        const saved_clock = gfx.clock;

        defer gfx.clock = saved_clock;

        if (early) {
            gfx.clock = saved_clock orelse @floatCast(rl.GetTime());
            if (opaque_first) p.drawBatchColors(r, list, vbo, false, .opaque_mesh);
            p.prepass(r, list, vbo, opaque_first);
        }

        p.drawBatchColors(r, list, vbo, early, if (opaque_first) .cutout else .all);
    }

    fn drawBatchColors(p: *Props, r: *gfx.Renderer, list: []const Batch, vbo: c_uint, early: bool, filter: gfx.Renderer.PropSurface) void {
        var last: usize = kind_count;

        for (list) |b| {
            const cutout = p.cutoutBatch(b);
            if (filter == .cutout and !cutout) continue;

            const slot = &p.slots[b.kind];
            const model = slot.model orelse continue;
            const info = props.info(@fromBackingInt(@intCast(b.kind)));
            const m = levelModel(slot, model, b.level) orelse continue;

            if (last != b.kind) {
                last = b.kind;
                r.setSway(switch (info.group) {
                    .tree => 1.0,
                    .bush => 0.8,
                    .ground => 0.6,
                    else => 0,
                });
                r.setMatId(kitMaterial(b.kind));
                r.setLayered(layered(info));
            }

            const card = slot.impostor_pixels > 0 and b.level >= far_level;
            const equal = early and cutout;

            if (equal != r.equal_cut) {
                glDepthFunc(if (equal) 0x0202 else 0x0203);
                glDepthMask(@intFromBool(!equal));
                r.equal_cut = equal;
            }

            r.drawPropRange(m, vbo, b.start, b.count, info.foliage or slot.leafy or card, filter, b.fading);
        }

        if (r.equal_cut) {
            glDepthFunc(0x0203);
            glDepthMask(1);
            r.equal_cut = false;
        }

        r.setMatId(-1);
        r.setLayered(0);
    }

    fn orderOpaque(p: *Props, list: []Batch, forward: Vec3) void {
        var n: usize = 0;
        for (list) |b| {
            if (p.cutoutBatch(b)) continue;

            const t = stage[b.start];
            opaque_order[n] = .{ .batch = b, .depth = forward.x * t[12] + forward.y * t[13] + forward.z * t[14] };
            n += 1;
        }
        if (n < 2) return;

        std.mem.sort(NearBatch, opaque_order[0..n], {}, NearBatch.nearer);
        var i: usize = 0;
        for (list) |*b| {
            if (p.cutoutBatch(b.*)) continue;

            b.* = opaque_order[i].batch;
            i += 1;
        }
    }

    fn prepareBatches(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        reuse_tick +%= 1;
        if (reuse_every > 1 and batches_ready and reuse_tick % reuse_every != 0) return;

        for (&batches) |*group| group.n = 0;
        if (stage.len == 0 or picks.index.len < stage.len or occluders.index.len < stage.len or shown.len < stage.len) return;

        shown_frame +%= 1;
        const w: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferWidth()));
        const h: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferHeight()));
        seen_cell = Seen.at(eye);

        occlude.begin(r.viewProjection(), eye, w / h);

        const pass = Pass{
            .p = p,
            .eye = eye,
            .visibility = pvs.fromEye(eye),
            .seen = seen_cell,
            .occluder_reach = if (seen_cell == null) 1e9 else near_occluders,
        };
        jobs.each(kind_count, &pass, pickCells);

        for (0..kind_count) |i| {
            const base = first_id[i];

            for (occluders.index[base..][0..occluder_count[i]], occluders.level[base..][0..occluder_count[i]]) |k, level| {
                occlude.push(bounds[i].rects[level], &bounds[i].flat[k]);
            }
        }

        occlude.flush();
        jobs.each(kind_count, &pass, pickInstances);

        // Cross-fades use only vacant entries in the existing instance buffer.
        var spare = stage.len;
        for (picked) |count| spare -= count;

        // Both passes use the same frustum and occluders. Upload their transforms together.
        var n: usize = 0;
        for (&p.slots, 0..) |*slot, i| {
            const model = slot.model orelse continue;
            const bound = &bounds[i];

            if (glassy(i) or bound.spheres.len == 0) continue;

            tri_count[i] = 0;

            const group = &batches[@intFromBool(drawnLate(i))];
            const base = first_id[i];
            const kind_index = picks.index[base..][0..picked[i]];
            const kind_level = picks.level[base..][0..picked[i]];
            const kind_coverage = picks.coverage[base..][0..picked[i]];
            var offsets: [level_count]usize = undefined;
            var batch_index: [level_count]usize = undefined;
            var cards = @min(spare, blends[i]);
            spare -= cards;
            level_counts[i][far_level] += @intCast(cards);

            for (0..level_count) |level| {
                if (level_counts[i][level] == 0) continue;

                const m = levelModel(slot, model, level) orelse continue;
                const count = level_counts[i][level];

                offsets[level] = n;
                batch_index[level] = group.n;
                tri_count[i] += count * modelTris(m);
                group.list[group.n] = .{ .kind = @intCast(i), .level = @intCast(level), .start = @intCast(n), .count = count };
                group.n += 1;
                n += count;
            }

            for (kind_index, kind_level, kind_coverage) |k, level, coverage| {
                const at = offsets[level];
                offsets[level] += 1;
                stage[at] = bound.flat[k];

                if (level == distant_level) faceCard(&stage[at], eye, bound.spheres[k].scale);

                if (coverage == 1) continue;
                if (coverage < 0) {
                    if (cards == 0) continue;
                    cards -= 1;
                    const card = offsets[far_level];
                    offsets[far_level] += 1;
                    stage[card] = bound.flat[k];
                    stage[card][15] = coverage;
                }

                group.list[batch_index[level]].fading = true;
                stage[at][15] = @abs(coverage);
            }
        }

        batches_ready = true;
        if (n == 0) return;

        if (assets.mobile and shared.terrain.current == .japan) {
            const early = &batches[0];
            p.orderOpaque(early.list[0..early.n], forward);
        }

        stream_frame = (stream_frame + 1) % stream.len;
        const vbo = &stream[stream_frame];
        if (vbo.* == 0) vbo.* = rlgl.rlLoadVertexBuffer(null, @intCast(stage.len * 64), true);

        gfx.stream(vbo.*, stage.ptr, n * 64);
    }

    fn drawWhere(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3, glass: bool, late: bool) void {
        const shadow = r.phase == .shadow;

        if (!glass and !shadow) {
            if (!late) p.prepareBatches(r, eye, forward);

            const group = &batches[@intFromBool(late)];
            return drawBatches(p, r, group.list[0..group.n], stream[stream_frame]);
        }

        for (&p.slots, 0..) |*slot, i| {
            const model = slot.model orelse continue;
            const info = props.info(@fromBackingInt(@intCast(i)));

            if (glassy(i) != glass or (!glass and drawnLate(i) != late)) continue;
            const limit = reach(info.group, shadow) * (if (shadow) @min(settings.view_dist, 1) else settings.view_dist);
            const limit2 = limit * limit;
            var n: usize = 0;

            if (shadow and (info.group == .road or info.group == .ground or tooSmallToCast(i, slot))) continue;

            for (slot.spots[0..slot.count], 0..) |spot, k| {
                if (glass and world.paneBroken(spot)) continue;

                const d = spot.sub(eye);
                const flat2 = d.x * d.x + d.z * d.z;

                if (flat2 > limit2) continue;

                if (!shadow and flat2 > 400) {
                    const len = @sqrt(flat2 + d.y * d.y);

                    if (d.dot(forward) < -len * 0.35 - 12) continue;
                }

                slot.visible[n] = slot.all[k];
                n += 1;
            }

            r.setSway(switch (info.group) {
                .tree => 1.0,
                .bush => 0.8,
                .ground => 0.6,
                else => 0,
            });
            r.setMatId(kitMaterial(i));
            // The shadow shader writes solid depth. Keep the inexpensive three-dimensional
            // canopy here so the transparent parts of a card cannot cast rectangular shadows.
            const shadow_model = if (slot.impostor_pixels > 0)
                levelModel(slot, model, 2) orelse levelModel(slot, model, 1) orelse model
            else
                slot.lod orelse model;
            r.drawInstanced(if (shadow and r.coarse) shadow_model else model, slot.visible[0..n], info.foliage or slot.leafy or glass);
            r.setMatId(-1);
        }
    }
};

const KitMat = struct { prefix: []const u8, side: u8, top: u8 };

const kit_mats = [_]KitMat{
    .{ .prefix = "iv_hut", .side = 8, .top = 19 },
    .{ .prefix = "iv_hay", .side = 19, .top = 19 },
    .{ .prefix = "iv_compound", .side = 2, .top = 2 },
    .{ .prefix = "vl_house", .side = 4, .top = 7 },
    .{ .prefix = "iv_dock", .side = 8, .top = 8 },
    .{ .prefix = "iv_boardwalk", .side = 8, .top = 8 },
    .{ .prefix = "mil_barracks", .side = 11, .top = 11 },
    .{ .prefix = "mil_comms", .side = 10, .top = 12 },
    .{ .prefix = "mil_hangar_doors", .side = 11, .top = 11 },
    .{ .prefix = "sv_shop", .side = 0, .top = 12 },
    .{ .prefix = "sv_shed", .side = 11, .top = 11 },
    .{ .prefix = "sv_watertower", .side = 10, .top = 10 },
    .{ .prefix = "sv_fuel", .side = 12, .top = 12 },
    .{ .prefix = "fc_office", .side = 12, .top = 12 },
    .{ .prefix = "fc_workshop", .side = 11, .top = 11 },
    .{ .prefix = "fc_pipebridge", .side = 10, .top = 10 },
    .{ .prefix = "vl_paving", .side = 6, .top = 6 },
    .{ .prefix = "vl_fountain", .side = 4, .top = 4 },
    .{ .prefix = "iv_tower", .side = 2, .top = 2 },
    .{ .prefix = "iv_gate", .side = 2, .top = 2 },
    .{ .prefix = "iv_landmark", .side = 2, .top = 7 },
    .{ .prefix = "iv_bridge", .side = 8, .top = 8 },
    .{ .prefix = "iv_platform", .side = 8, .top = 8 },
    .{ .prefix = "iv_stall", .side = 8, .top = 8 },
    .{ .prefix = "iv_cart", .side = 8, .top = 8 },
    .{ .prefix = "iv_fence", .side = 8, .top = 8 },
    .{ .prefix = "iv_logs", .side = 8, .top = 8 },
    .{ .prefix = "iv_ruin", .side = 4, .top = 4 },
    .{ .prefix = "iv_terrace", .side = 4, .top = 16 },
    .{ .prefix = "iv_cliff", .side = 17, .top = 17 },
    .{ .prefix = "iv_ridge", .side = 17, .top = 17 },
    .{ .prefix = "iv_range", .side = 17, .top = 18 },
    .{ .prefix = "iv_rock", .side = 17, .top = 17 },
    .{ .prefix = "iv_under", .side = 17, .top = 15 },
    .{ .prefix = "mil_container", .side = 11, .top = 11 },
    .{ .prefix = "mil_hesco", .side = 11, .top = 16 },
    .{ .prefix = "mil_bunker", .side = 12, .top = 12 },
    .{ .prefix = "mil_trench", .side = 12, .top = 16 },
    .{ .prefix = "mil_checkpoint", .side = 12, .top = 12 },
    .{ .prefix = "mil_kerb", .side = 12, .top = 12 },
    .{ .prefix = "mil_barrier", .side = 12, .top = 12 },
    .{ .prefix = "mil_office", .side = 12, .top = 12 },
    .{ .prefix = "mil_warehouse", .side = 11, .top = 11 },
    .{ .prefix = "mil_quonset", .side = 11, .top = 11 },
    .{ .prefix = "mil_workshop", .side = 11, .top = 11 },
    .{ .prefix = "hangar_", .side = 11, .top = 11 },
    .{ .prefix = "mil_watchtower", .side = 8, .top = 11 },
    .{ .prefix = "mil_pallets", .side = 8, .top = 8 },
    .{ .prefix = "mil_powerpole", .side = 8, .top = 8 },
    .{ .prefix = "mil_fueltank", .side = 10, .top = 10 },
    .{ .prefix = "mil_pipe_rack", .side = 10, .top = 10 },
    .{ .prefix = "mil_generator", .side = 10, .top = 10 },
    .{ .prefix = "mil_forklift", .side = 10, .top = 10 },
    .{ .prefix = "mil_drums", .side = 10, .top = 10 },
    .{ .prefix = "mil_cable_drum", .side = 8, .top = 8 },
    .{ .prefix = "mil_light_tower", .side = 10, .top = 10 },
    .{ .prefix = "mil_mast", .side = 10, .top = 10 },
    .{ .prefix = "mil_rock", .side = 17, .top = 17 },
    .{ .prefix = "mil_outcrop", .side = 17, .top = 17 },
};

fn layered(info: props.Info) f32 {
    const d = shared.maps.current() orelse return 0;

    if (!d.layers) return 0;

    if (info.foliage) return 4;

    return switch (info.group) {
        .building => 1,
        .street, .rock => 2,
        .road, .ground => 3,
        .tree, .bush => 4,
        else => 0,
    };
}

fn kitMaterial(i: usize) f32 {
    if (i >= props.named_kinds) return -1;

    const name = @tagName(@as(props.Kind, @fromBackingInt(@intCast(i))));

    for (kit_mats) |k| {
        if (std.mem.startsWith(u8, name, k.prefix)) return @floatFromInt(@as(u32, k.side) * 32 + k.top);
    }

    return -1;
}

fn blossomPatches(model: rl.Model) void {
    for (model.meshes[0..@intCast(model.meshCount)]) |*m| {
        const n: usize = @intCast(m.vertexCount);

        if (n == 0 or m.vertices == null or m.colors == null) continue;

        var top: f32 = 0;

        for (0..n) |i| top = @max(top, m.vertices[i * 3 + 1]);

        for (0..n) |i| {
            const x = m.vertices[i * 3];
            const y = m.vertices[i * 3 + 1];
            const z = m.vertices[i * 3 + 2];

            if (y < top * 0.35) continue;

            const big = @sin(x * 1.3 + z * 0.9) * @sin(z * 1.1 - y * 0.8) * 0.5 + 0.5;
            const fine = @sin(x * 5.1 + y * 4.3) * @sin(z * 4.7 + x * 3.1) * 0.5 + 0.5;
            const lift = std.math.clamp(0.95 + 0.3 * big + 0.1 * fine + 0.06 * (y / top), 0.85, 1.3);
            const white = std.math.clamp((fine - 0.55) * 0.9 + (y / top - 0.6) * 0.25, 0, 0.4);
            const r: f32 = 255 * lift;
            const g: f32 = 255 * lift * (0.9 + 0.2 * white);
            const b: f32 = 255 * lift * (0.94 + 0.1 * white);

            m.colors[i * 4] = @intFromFloat(std.math.clamp(r, 0, 255));
            m.colors[i * 4 + 1] = @intFromFloat(std.math.clamp(g, 0, 255));
            m.colors[i * 4 + 2] = @intFromFloat(std.math.clamp(b, 0, 255));
            m.colors[i * 4 + 3] = 255;
        }
    }
}

fn tint(model: rl.Model, info: props.Info, leafy: bool) void {
    const file = info.file;

    if (kitAtlas(info)) |atlas| {
        if (!leafy or atlas == .frontier_bend_brush) atlasMaterial(model, atlas);
    }
    if (leafy) return;
    const leaf: ?rl.Color = if (std.mem.indexOf(u8, file, "Pine") != null)
        .{ .r = 150, .g = 178, .b = 128, .a = 255 }
    else if (std.mem.indexOf(u8, file, "CommonTree") != null)
        .{ .r = 170, .g = 190, .b = 140, .a = 255 }
    else
        null;
    const plant: ?rl.Color = if (std.mem.indexOf(u8, file, "Grass") != null)
        .{ .r = 125, .g = 172, .b = 72, .a = 255 }
    else if (std.mem.indexOf(u8, file, "Fern") != null or std.mem.indexOf(u8, file, "Plant") != null)
        .{ .r = 120, .g = 160, .b = 80, .a = 255 }
    else
        null;
    const mats = model.materials[0..@intCast(model.materialCount)];
    if (@import("frontier_circuit.zig").rockUsesSediment(info)) {
        for (mats) |*material| material.params[gfx.sediment_material_param] = 2;

        if (assets.mobile) for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
            if (part.colors == null) continue;

            const material = &mats[@intCast(model.meshMaterial[i])];
            const n: usize = @intCast(part.vertexCount);
            for (0..n) |v| {
                if (part.colors[v * 4 + 3] >= 248) continue;

                material.params[gfx.sediment_material_param] = 1;
                break;
            }
        };
    }

    if (shared.terrain.current == .desert_race and info.group == .rock) {
        // Skyline placements explicitly use the coarse mesa and escarpment
        // files. Normal LOD switches retain the source kind's pigment.
        const skyline = info.max[1] > 10 and std.mem.endsWith(u8, file, ".lod2.glb");
        const oxide: [3]u8 = if (skyline) .{ 205, 139, 159 } else if (info.max[1] < 2) .{ 250, 160, 134 } else .{ 225, 126, 98 };
        for (mats) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * oxide[0] / 255);
            c.g = @intCast(@as(u16, c.g) * oxide[1] / 255);
            c.b = @intCast(@as(u16, c.b) * oxide[2] / 255);
        }
    }

    if (shared.terrain.current == .desert_race and std.mem.startsWith(u8, file, "scan/saguaro_")) {
        for (mats) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * 207 / 255);
            c.g = @intCast(@as(u16, c.g) * 169 / 255);
            c.b = @intCast(@as(u16, c.b) * 179 / 255);
        }
    }

    if (std.mem.startsWith(u8, file, "forest/") and (info.group == .tree or info.group == .bush)) {
        for (mats) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * 213 / 255);
            c.g = @intCast(@as(u16, c.g) * 221 / 255);
            c.b = @intCast(@as(u16, c.b) * 221 / 255);
        }
    }

    if (shared.terrain.current == .desert and std.mem.indexOf(u8, file, "Rock") != null) {
        for (mats) |*m| m.maps[0].color = .{ .r = 222, .g = 188, .b = 146, .a = 255 };
    }

    if (std.mem.indexOf(u8, file, "japan/cherry") != null and mats.len <= 2) {
        if (shared.terrain.menu_extras) {
            for (mats) |*m| m.maps[0].color = .{ .r = 255, .g = 208, .b = 226, .a = 255 };

            blossomPatches(model);
        } else {
            for (mats) |*m| m.maps[0].color = .{ .r = 255, .g = 202, .b = 216, .a = 255 };
        }
    }

    if (std.mem.indexOf(u8, file, "Desertjar") != null) {
        for (mats, 0..) |*m, i| m.maps[0].color = if (i % 2 == 0) .{ .r = 196, .g = 112, .b = 70, .a = 255 } else .{ .r = 150, .g = 82, .b = 52, .a = 255 };
    }

    if (std.mem.indexOf(u8, file, "Cactus") != null) {
        for (mats) |*m| m.maps[0].color = .{ .r = 176, .g = 196, .b = 150, .a = 255 };
    }

    if (std.mem.indexOf(u8, file, "Brickwall") != null or std.mem.indexOf(u8, file, "Monument") != null) {
        for (mats) |*m| m.maps[0].color = .{ .r = 255, .g = 214, .b = 170, .a = 255 };
    }

    if (leaf) |c| {
        if (mats.len > 2) mats[2].maps[0].color = c;
    }

    if (plant) |c| {
        for (mats[1..]) |*m| m.maps[0].color = c;
    }
}
