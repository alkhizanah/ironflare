const std = @import("std");
const isleforest = @import("isleforest.zig");
const plantdetail = @import("plantdetail.zig");
const flora = @import("flora.zig");
const bigground = @import("bigground.zig");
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
const vishash = @import("vishash.zig");
const assets = @import("assets.zig");
const racewoods = @import("racewoods.zig");
const snowscape = @import("snowscape.zig");
const campgrove = @import("campgrove.zig");
const undergrowth = @import("undergrowth.zig");
const occlude = @import("occlude.zig");
const etc = @import("etc.zig");
const buildingfinish = @import("buildingfinish.zig");
const propao = @import("propao.zig");
const jobs = @import("jobs.zig");
const ridgeline = @import("ridgeline.zig");
const gpuparts = @import("gpuparts.zig");

const glGenQueries = @import("glproc.zig").genQueries;
const glBeginQuery = @import("glproc.zig").beginQuery;
const glEndQuery = @import("glproc.zig").endQuery;
const glGetQueryObjectuiv = @import("glproc.zig").getQueryObjectuiv;
extern fn glColorMask(r: u8, g: u8, b: u8, a: u8) void;
extern fn glDepthMask(f: u8) void;
extern fn glDepthFunc(f: c_uint) void;

const kind_count = props.kind_capacity;
const max_steps = 7;
pub var steps_allowed: usize = if (assets.mobile) 5 else max_steps;
const far_level = max_steps + 1;
const distant_level = far_level + 1;
const grove_level = distant_level + 1;
const level_count = grove_level + 1;

const Slot = struct {
    model: ?rl.Model = null,
    lod: ?rl.Model = null,
    lighter: [8]bool = @splat(false),
    taut: bool = false,
    distant: ?rl.Model = null,
    grove: ?rl.Model = null,
    borrowed_grove: bool = false,
    snow_crown: bool = false,
    impostor_pixels: f32 = 0,
    distant_pixels: f32 = distant_card_pixels,
    steps: [max_steps]u16 = @splat(0),
    step_err: [max_steps]f32 = @splat(0),
    card_step: [max_steps + 1]u8 = @splat(0),
    chain: bool = false,
    lean: bool = false,
    soft: bool = false,
    leafy: bool = false,
    floor: u8 = 0,
    painted: bool = false,
    kit_material: f32 = -1,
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
    mesh_boxes: [level_count]rl.BoundingBox = undefined,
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
    card_scale: f32,
    card_bottom: f32,
    card_top: f32,
    grove: bool,
    decorative: bool = false,
};

const Batch = struct {
    kind: u16,
    level: u8,
    fading: bool = false,
    start: u32,
    count: u32,
    opaque_prefix: u32 = 0,
    depth: u32 = 0,
    near: f32 = 0,

    fn arrange(b: *Batch, eye: Vec3) void {
        const Order = struct {
            fn distance(at: Vec3, t: [16]f32) f32 {
                const x = t[12] - at.x;
                const y = t[13] - at.y;
                const z = t[14] - at.z;

                return x * x + y * y + z * z;
            }

            fn before(at: Vec3, l: [16]f32, r: [16]f32) bool {
                return distance(at, l) < distance(at, r);
            }
        };

        const first = b.start + b.opaque_prefix;

        std.mem.sortUnstable([16]f32, stage[b.start..first], eye, Order.before);
        std.mem.sortUnstable([16]f32, stage[first .. b.start + b.count], eye, Order.before);
        b.near = std.math.inf(f32);

        if (b.opaque_prefix != 0) b.near = Order.distance(eye, stage[b.start]);
        if (first < b.start + b.count) b.near = @min(b.near, Order.distance(eye, stage[first]));
    }

    fn closer(_: void, a: Batch, b: Batch) bool {
        const late = a.depth & (1 << 10);
        const other = b.depth & (1 << 10);

        return if (late != other) late < other else a.near < b.near;
    }

    fn nearer(_: void, a: Batch, b: Batch) bool {
        if (a.depth == b.depth) return a.start < b.start;
        return a.depth < b.depth;
    }

    // One fading instance otherwise forces the coverage shader and late
    // depth writes on the entire draw. Partition the existing upload in
    // place. Keep the order of the fully covered instances.
    fn splitOpaque(b: *Batch) void {
        const items = stage[b.start..][0..b.count];
        for (items, 0..) |*inst, i| {
            if (inst[15] != 1) continue;
            if (i != b.opaque_prefix) std.mem.swap([16]f32, &items[b.opaque_prefix], inst);
            b.opaque_prefix += 1;
        }
    }
};

var stage: [][16]f32 = &.{};
var stream: [3]c_uint = @splat(0);
var stream_frame: usize = 0;
pub var reuse_every: u32 = 1;
var reuse_tick: u32 = 0;

const Batches = struct { list: [kind_count * level_count]Batch = undefined, n: usize = 0 };

var batches: [2]Batches = @splat(.{});
var batches_ready = false;

const Staging = struct {
    eye: Vec3 = .{},
    forward: Vec3 = .{},
    origin: f32 = 0,
    group: [kind_count]u8 = @splat(0),
    cards: [kind_count]usize = @splat(0),
    offsets: [kind_count][level_count]usize = undefined,
    batch_index: [kind_count][level_count]usize = undefined,
};

var stage_jobs: Staging = .{};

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
    now: u8 = none,
    past: u8 = none,
    drawn: u32 = 0,
    began: f32 = 0,
    solid: f32 = 0,
};

const Ghost = struct { index: u32 = 0, level: u8 = 0, coverage: f32 = 0 };
const ghost_room = 14;
const blend_time: f32 = 0.6;
const melt_time: f32 = 0.5;
const melt_pixels: f32 = 60;
const melt_room = 256;
const Melt = struct { kind: u16 = 0, level: u8 = 0, index: u32 = 0, at: u32 = 0, share: f32 = 0, rising: bool = false };
var melted_props: [melt_room]Melt = undefined;
var melt_count: usize = 0;
var haunted: [kind_count]u32 = @splat(0);

var shown: []Shown = &.{};
var shown_frame: u32 = 1;
var shown_eye: Vec3 = .{};
pub const melt_leap: f32 = 12;
pub var capturing = false;
pub var hysteresis: f32 = 0.12;
pub var coarse: f32 = 1;
pub var coarse_from: f32 = 10;
pub var coarse_ramp: f32 = 20;
pub var near_start: f32 = 10;
pub var near_ramp: f32 = 8;
pub var shrink_band: f32 = 0.25;
pub var reach_scale: f32 = 1;
pub var tree_reach: f32 = 1000;
pub var tree_band: f32 = 1;
pub var far_cap: f32 = 1e9;

pub fn invalidateViewHistory() void {
    shown_frame +%= 16;
    batches_ready = false;
}

// Keep the padded visibility test for LOD history. Only the final draw
// uses these four clip planes, derived from the actual projection (including
// off-axis views). Each SIMD lane tests a different side of the viewport.
const DrawFrustum = struct {
    const Lanes = @Vector(4, f32);
    x: Lanes,
    y: Lanes,
    z: Lanes,
    d: Lanes,
    far: Vec3,
    far_d: f32,

    fn init(m: rl.Matrix) DrawFrustum {
        const x = Lanes{ m.m3 + m.m0, m.m3 - m.m0, m.m3 + m.m1, m.m3 - m.m1 };
        const y = Lanes{ m.m7 + m.m4, m.m7 - m.m4, m.m7 + m.m5, m.m7 - m.m5 };
        const z = Lanes{ m.m11 + m.m8, m.m11 - m.m8, m.m11 + m.m9, m.m11 - m.m9 };
        const d = Lanes{ m.m15 + m.m12, m.m15 - m.m12, m.m15 + m.m13, m.m15 - m.m13 };
        const length = @sqrt(x * x + y * y + z * z);
        // w - z is nonnegative on the visible side of the far clip plane.
        // Derive it from the active projection, including off-axis cameras.
        const far = Vec3{ .x = m.m3 - m.m2, .y = m.m7 - m.m6, .z = m.m11 - m.m10 };
        const norm = far.length();
        return .{
            .x = x / length,
            .y = y / length,
            .z = z / length,
            .d = d / length,
            .far = if (norm > 0) far.scale(1 / norm) else .{},
            .far_d = if (norm > 0) (m.m15 - m.m14 + 0.001) / norm else 0,
        };
    }

    fn dot(f: *const DrawFrustum, a: f32, b: f32, c: f32) Lanes {
        return f.x * @as(Lanes, @splat(a)) + f.y * @as(Lanes, @splat(b)) + f.z * @as(Lanes, @splat(c));
    }

    fn visible(f: *const DrawFrustum, sp: Sphere, basis: *const [16]f32, box: rl.BoundingBox, sway: f32, facing: bool, eye: Vec3) bool {
        const sides = f.dot(sp.center.x, sp.center.y, sp.center.z) + f.d;
        if (@reduce(.Min, sides) > sp.radius) return true;

        var card: [16]f32 = undefined;
        const m = if (facing) blk: {
            card = basis.*;
            faceCard(&card, eye, sp.card_scale);
            break :blk &card;
        } else basis;
        const dx = f.dot(m[0], m[1], m[2]);
        const dy = f.dot(m[4], m[5], m[6]);
        const dz = f.dot(m[8], m[9], m[10]);
        // Max projection of the oriented box, with a world-space guard
        // for the vertex shader's independent X and Z wind displacements.
        const wind = @abs(gfx.sway_boost) * sway * @max(box.max.y, 0) * 0.014;
        const edge = f.dot(m[12], m[13], m[14]) + f.d +
            @max(dx * @as(Lanes, @splat(box.min.x)), dx * @as(Lanes, @splat(box.max.x))) +
            @max(dy * @as(Lanes, @splat(box.min.y)), dy * @as(Lanes, @splat(box.max.y))) +
            @max(dz * @as(Lanes, @splat(box.min.z)), dz * @as(Lanes, @splat(box.max.z))) +
            (@abs(f.x) + @abs(f.z)) * @as(Lanes, @splat(wind));
        return !@reduce(.Or, edge < @as(Lanes, @splat(-0.04)));
    }
};

// Each entry certifies that rays between two slopes cross a continuous
// patch of the terrain drawn this frame. Use only complete 28 x 28 patches
// of the fine Forest Camp terrain. Low LOD transitions and skirts are
// never assumed to cover the view.
const Ridge = struct {
    const bins = 80;
    const half = 32;
    const Band = struct { low: f32 = 1e8, high: f32 = -1e8, depth: f32 = 0 };
    slices: [4][bins]Band = @splat(@splat(.{})),
    skyline: [4][bins]Band = @splat(@splat(.{})),

    // Combine only overlapping slope intervals. Use the farther depth so
    // every possible ray crosses a submitted patch before the object.
    fn extend(sky: *Band, low: f32, high: f32, z: f32) void {
        if (low >= high) return;
        if (low < sky.high and high > sky.low) {
            if (low >= sky.low and high <= sky.high) return;
            sky.* = .{ .low = @min(sky.low, low), .high = @max(sky.high, high), .depth = @max(z, sky.depth) };
        } else if (high > sky.high) {
            sky.* = .{ .low = low, .high = high, .depth = z };
        }
    }

    fn add(self: *Ridge, eye: Vec3, box: rl.BoundingBox, rows: *const [5][29]f32, comptime swap: bool) void {
        const lo = if (swap) box.min.z else box.min.x;
        const hi = if (swap) box.max.z else box.max.x;
        const side = if (swap) box.min.x else box.min.z;
        const end = if (swap) box.max.x else box.max.z;
        if (hi - lo != 84 or end - side != 84) return;
        const e = if (swap) eye.z else eye.x;
        const cross = if (swap) eye.x else eye.z;
        const neg = e > (lo + hi) * 0.5;
        const axis = @as(usize, if (swap) 2 else 0) + @as(usize, @intFromBool(neg));
        const stripe = &self.slices[axis];
        var start: [bins]f32 = @splat(1e8);
        // Sample mesh edges along the grid. For each angular bin bound the
        // entire interval using all vertices of overlapping linear segments.
        for (0..5) |k| {
            const shift: f32 = @floatFromInt(21 * k);
            const along = if (neg) hi - shift else lo + shift;
            const z = if (neg) e - along else along - e;
            if (z < 3) continue;
            const gain = half / z;
            const left = @ceil((side - cross + 0.1) * gain + bins / 2);
            const right = @floor((end - cross - 0.1) * gain + bins / 2);
            if (left >= right or left >= bins or right <= 0) continue;
            const heights = &rows[if (neg) 4 - k else k];
            const first: usize = @intFromFloat(@max(left, 0));
            const last: usize = @intFromFloat(@min(right, bins));
            for (first..last) |i| {
                const x = cross - side + (@as(f32, @floatFromInt(i)) - bins / 2) * z / half;
                const a: usize = @intFromFloat(@max(0, @floor((x - 0.05) / 3)));
                const b: usize = @intFromFloat(@min(28, @ceil((x + z / half + 0.05) / 3)));
                var low = heights[a];
                var high = low;
                for (heights[a + 1 .. b + 1]) |h| {
                    low = @min(low, h);
                    high = @max(high, h);
                }
                // An earlier point on every ray must be above this mesh and
                // a later point below it, well away from depth ties.
                const slope = (low - eye.y - 0.15) / z;
                extend(&self.skyline[axis][i], start[i], slope, z);
                const band = &stripe[i];
                if (slope > start[i] and slope - start[i] > band.high - band.low) {
                    band.* = .{ .low = start[i], .high = slope, .depth = z };
                }
                start[i] = @min(start[i], (high - eye.y + 0.15) / z);
            }
        }
    }

    // Pick the dominant horizontal axis, then test every angular bin
    // touched by the card. A partial intersection must stay visible.
    fn hidden(self: *const Ridge, p: Vec3, radius: f32, ymin: f32, ymax: f32) bool {
        const swap = @abs(p.z) > @abs(p.x);
        const along = if (swap) p.z else p.x;
        const cross = if (swap) p.x else p.z;
        const depth = @abs(along);
        if (depth < 40 or depth <= radius + 1) return false;
        const axis = 2 * @as(usize, @intFromBool(swap)) + @as(usize, @intFromBool(along < 0));
        const close = depth - radius;
        const far = depth + radius;
        const inv_close = 1 / close;
        const inv_far = 1 / far;
        const left = (cross - radius) * (if (cross - radius > 0) inv_far else inv_close);
        const right = (cross + radius) * (if (cross + radius > 0) inv_close else inv_far);
        const top = (p.y + ymax) * (if (p.y + ymax > 0) inv_close else inv_far);
        const bottom = (p.y + ymin) * (if (p.y + ymin > 0) inv_far else inv_close);
        const a = @floor(left * half + bins / 2);
        const b = @floor(right * half + bins / 2);
        if (a < 0 or b >= bins) return false;
        for (@as(usize, @intFromFloat(a))..@as(usize, @intFromFloat(b)) + 1) |i| {
            const cut = self.slices[axis][i];
            if (close > cut.depth + 1 and bottom > cut.low and top < cut.high) continue;
            const sky = self.skyline[axis][i];
            if (close <= sky.depth + 1 or bottom <= sky.low or top >= sky.high) return false;
        }
        return true;
    }
};
var ridge: Ridge = .{};
pub var use_ridge = false;

pub fn beginRidge(enable: bool) void {
    use_ridge = enable and assets.mobile and shared.terrain.current == .forest_race and shared.terrain.facet == 3;
    if (use_ridge) ridge = .{};
}

pub fn addRidge(eye: Vec3, box: rl.BoundingBox, samples: *const [2][5][29]f32) void {
    ridge.add(eye, box, &samples[0], false);
    ridge.add(eye, box, &samples[1], true);
}

// Ridge.hidden tests a square in XZ and the full vertical interval.
// Enclose the mesh bounds, including any skirts, with a small margin.
pub fn ridgeHidesBox(eye: Vec3, box: rl.BoundingBox) bool {
    const center = Vec3{
        .x = (box.min.x + box.max.x) * 0.5 - eye.x,
        .z = (box.min.z + box.max.z) * 0.5 - eye.z,
    };
    const radius = 0.5 * @max(box.max.x - box.min.x, box.max.z - box.min.z) + 0.1;
    return ridge.hidden(center, radius, box.min.y - eye.y - 0.1, box.max.y - eye.y + 0.1);
}

const Pass = struct {
    frustum: DrawFrustum,
    p: *Props,
    eye: Vec3,
    visibility: pvs.View,
    seen: ?usize,
    hills: bool,
    occluder_reach: f32,
    time: f32,
};

var picks: Picks = .{};

const PickTask = struct {
    kind: u16,
    first: u32,
    last: u32,
    out: u32,
    found: u32 = 0,
    blends: u32 = 0,
    levels: [level_count]u32 = @splat(0),
    ghosts: u32 = 0,
    booked: u32 = 0,
    ghost: [ghost_room]Ghost = @splat(.{}),
};

const max_pick_tasks = 4096;
const pick_chunk = 192;
var pick_tasks: [max_pick_tasks]PickTask = undefined;
var pick_task_count: usize = 0;
// Jobs use a dense index. Only loaded, non-glass kinds own pick ranges.
var pick_kinds: [kind_count]u16 = undefined;
var pick_kind_count: usize = 0;
// Adjacent tasks belong to one kind and retain cell order, even if
// workers finish them out of order. The last entry ends the final range.
var pick_task_starts: [kind_count + 1]usize = undefined;

const TaskPass = struct {
    pass: *const Pass,
};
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

const cell_size = vishash.cell_size;
const min_pixels: f32 = 5;
pub var lod_pixels: f32 = 100;
pub var prepass_on = true;
const distant_card_pixels: f32 = 20;
pub var lod_tolerance: f32 = 1;
pub var far_tolerance: f32 = 8;
pub var chain_min_pixels: f32 = if (assets.mobile) 24 else 8;
pub var lod_ref = false;
var light_far = !assets.mobile;
const forest_tree_lod_start: f32 = 0.45;
pub const default_race_foliage_lod: f32 = 2.4;
pub const default_race_detail_radius: f32 = 8;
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
    var sum: vishash.Mark = .{};

    for (&p.slots, 0..) |*slot, i| {
        if (slot.model == null or glassy(i)) continue;

        if (i >= undergrowth.first) break;

        sum.add(@floatFromInt(i * 16));

        for (slot.spots[0..slot.count]) |spot| sum.addVec(spot);
    }

    return sum.stamp();
}

fn seenPath(buf: []u8) [:0]const u8 {
    var rel: [96]u8 = undefined;
    const sub = std.fmt.bufPrint(&rel, "pvs/{s}.props", .{@tagName(shared.terrain.current)}) catch return "";

    return assets.file(buf, sub);
}

const Made = struct {
    hash: u64,
    count: usize,
    ids: []const u32 = &.{},
};

const shown_always = std.math.maxInt(u32);

fn pcGroups() [3]vishash.Group {
    const scenery = if (world.full_scenery.len > 0) world.full_scenery else world.scenery;

    return .{ .{ .list = world.placements }, .{ .list = scenery, .kept = dressing().len > 0 }, .{ .list = snowscape.all(), .kept = false } };
}

fn pcSpot(pl: world.Placement) Vec3 {
    var m = mesh.transform(pl.pos, mesh.Basis.yawed(pl.yaw), pl.scale);

    @import("alpinelift.zig").fit(std.mem.sliceTo(props.info(pl.kind).file, 0), &m, true);

    return .{ .x = m.m12, .y = m.m13, .z = m.m14 };
}

fn made(p: *const Props, gpa: std.mem.Allocator, total: usize) !Made {
    if (!assets.mobile) return .{ .hash = placementHash(p), .count = total };

    const groups = pcGroups();
    var sum: vishash.Mark = .{};
    var count: u32 = 0;
    var ids: std.ArrayList(u32) = .empty;

    errdefer ids.deinit(gpa);

    for (&p.slots, 0..) |*slot, i| {
        if (i >= undergrowth.first) break;

        const all = try vishash.roster(gpa, &groups, i, pcSpot);

        defer all.deinit(gpa);

        if (all.spots.len == 0) continue;

        const drawn: usize = if (slot.model != null and !glassy(i)) slot.count else 0;

        if (drawn > 0 and drawn != all.kept.len) return error.Mismatch;

        if (pcGlass(i)) {
            try ids.appendNTimes(gpa, shown_always, drawn);

            continue;
        }

        sum.add(@floatFromInt(i * 16));

        for (all.spots) |spot| sum.addVec(spot);

        if (drawn > 0) {
            for (all.kept) |k| try ids.append(gpa, count + k);
        }

        count += @intCast(all.spots.len);
    }

    if (ids.items.len != total) return error.Mismatch;

    return .{ .hash = sum.stamp(), .count = count, .ids = try ids.toOwnedSlice(gpa) };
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

    const gpa = std.heap.page_allocator;
    const head = std.mem.bytesToValue(Seen.Header, raw[0..@sizeOf(Seen.Header)]);
    const now: Made = made(p, gpa, total) catch .{ .hash = 0, .count = 0 };

    defer gpa.free(now.ids);

    Seen.layout(total);

    if (head.magic != Seen.magic or head.n != Seen.n or head.count != now.count or !vishash.Mark.same(head.hash, now.hash)) {
        rl.TraceLog(rl.LOG_WARNING, "%s is out of date (made for %u props, now %u), hidden props are drawn: run tools/pvs.sh", path.ptr, head.count, @as(c_uint, @intCast(now.count)));

        return;
    }

    const wide = (now.count + 63) / 64;

    if (len != @sizeOf(Seen.Header) + Seen.n * Seen.n * wide * 8) return;

    const next = gpa.alloc(u64, Seen.n * Seen.n * Seen.words) catch return;

    if (now.ids.len == 0) {
        @memcpy(std.mem.sliceAsBytes(next), raw[@sizeOf(Seen.Header)..len]);
    } else {
        @memset(next, 0);

        const n = Seen.n;

        for (0..n * n) |c| {
            const row = raw[@sizeOf(Seen.Header) + c * wide * 8 ..][0 .. wide * 8];
            const x = c % n;
            const z = c / n;

            for (now.ids, 0..) |id, k| {
                if (id != shown_always and row[id / 8] & (@as(u8, 1) << @intCast(id % 8)) == 0) continue;

                for (z -| 1..@min(z + 2, n)) |j| {
                    for (x -| 1..@min(x + 2, n)) |i| next[(j * n + i) * Seen.words + k / 64] |= @as(u64, 1) << @intCast(k % 64);
                }
            }
        }
    }

    gpa.free(Seen.bits);
    Seen.bits = next;
    Seen.ready = true;
    rl.TraceLog(rl.LOG_INFO, "Prop visibility loaded (%u instances)", @as(c_uint, @intCast(total)));
}

const buried_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in mat4 instanceTransform;
    \\uniform mat4 mvp;
    \\flat out int vid;
    \\out vec2 uv;
    \\void main() {
    \\    mat4 m = instanceTransform;
    \\    vid = int(m[0][3] + 0.5);
    \\    m[0][3] = 0.0;
    \\    uv = vertexTexCoord;
    \\    gl_Position = mvp * m * vec4(vertexPosition, 1.0);
    \\}
;

const buried_fs =
    \\#version 330
    \\flat in int vid;
    \\in vec2 uv;
    \\uniform sampler2D texture0;
    \\uniform float cut;
    \\out vec4 finalColor;
    \\void main() {
    \\    if (cut > 0.0 && texture(texture0, uv).a < 0.45) discard;
    \\    finalColor = vec4(float(vid & 255), float((vid >> 8) & 255), float((vid >> 16) & 255), 255.0) / 255.0;
    \\}
;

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

const cellKey = vishash.cellKey;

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

const Crown = struct {
    width: f32 = 1,
    sink: f32 = 0,
    grove: bool = false,
    decorative: bool = false,
};

// Choose from the fixed road field, never the camera distance. Leave pines
// along the route tall and broaden individual crowns on the lower slopes.
fn shapePine(m: *rl.Matrix, scale: f32, has_groves: bool) Crown {
    const distance = shared.terrain.roadDistance(m.m12, m.m14);
    if (distance <= 26) return .{};

    const stand = groveNoise(m.m12 / 34, m.m14 / 34);
    const spread = shared.terrain.smooth(26, 56, distance) * (0.20 + 0.10 * stand);
    var crown: Crown = .{ .width = 1 + spread };
    var height = 1 - spread;

    // Keep some taller individuals between the groups. Sink the baked roots
    // on sloping ground, retaining individual trees on the steepest banks.
    if (has_groves and (distance - 94) * scale > 26 * @abs(m.m2) and @abs(m.m0) < 0.984 * scale) {
        const n = shared.terrain.normal(m.m12, m.m14);
        if (n.y > 0.86) {
            const slope = @sqrt(n.x * n.x + n.z * n.z) / n.y;
            const width = 1.58 + 0.24 * stand - 0.36 * slope;
            crown = .{ .width = width, .sink = scale * width * slope * 1.96, .grove = true };
            // The broader cutout has 1.17 times the original mesh area.
            // Keep its projected area below the single mobile card.
            height = 0.82 / width;
        }
    }

    m.m0 *= crown.width;
    m.m2 *= crown.width;
    m.m8 *= crown.width;
    m.m10 *= crown.width;
    m.m5 *= height;
    return crown;
}

fn ridgeAnchor(m: *const rl.Matrix) bool {
    return @max(@abs(m.m12), @abs(m.m14)) >= shared.terrain.play + 7 and
        shared.terrain.normal(m.m12, m.m14).y >= 0.45;
}

fn timberline(m: *rl.Matrix, scale: f32) Crown {
    const shelf = plantdetail.isLedge(m.m12, m.m14) or m.m15 < 0;
    m.m15 = 1;
    if (!shelf and !ridgeAnchor(m)) return .{};

    // Lay the saplings across this contour. Keep the leader at its original
    // anchor and the whole stand fixed through camera and LOD changes.
    const n = shared.terrain.normal(m.m12, m.m14);
    const steep = @sqrt(n.x * n.x + n.z * n.z);
    if (steep > 0.08) {
        const sign: f32 = if (m.m0 * n.z - m.m2 * n.x < 0) -1 else 1;
        m.m0 = n.z * sign * scale / steep;
        m.m2 = -n.x * sign * scale / steep;
        m.m8 = -m.m2;
        m.m10 = m.m0;
    }
    var sink: f32 = 0;
    for ([_]f32{ plantdetail.flank, plantdetail.other_flank }) |d| {
        const ground = shared.terrain.height(m.m12 + m.m0 * d, m.m14 + m.m2 * d);
        sink = @max(sink, m.m13 - ground - 0.70 * scale);
    }
    return .{ .grove = true, .decorative = shelf, .sink = sink };
}

// A fixed group uses eight of the original sixteen faces. Spend only the
// difference on client scenery beyond the arena, without extra shadow casters.
fn dressLedges(slot: *Slot, scales: []f32, file: []const u8) void {
    const pair = modelTris(slot.grove orelse return);
    const single = modelTris(slot.lod orelse return);
    if (pair == 0 or pair >= single or scales.len < slot.all.len) return;
    var budget: u64 = 0;
    for (slot.all[0..slot.count]) |*m| {
        if (ridgeAnchor(m)) budget += single - pair;
    }
    // High and Medium may use the remaining surveyed shelf sites too.
    // These are visual instances outside the playable area.
    if (nearDetail() > 0) budget = @max(budget, pair * plantdetail.ledges(file).len * @as(usize, nearDetail()) / 2);
    for (plantdetail.ledges(file)) |ledge| {
        if (budget < pair or slot.count >= slot.all.len) break;
        const spot = shared.math.vec(ledge.x, shared.terrain.height(ledge.x, ledge.z) - 0.32, ledge.z);
        const yaw = if (@abs(ledge.x) > @abs(ledge.z)) @as(f32, 1.57) else 0;
        const turn = if (@sin(ledge.x * 0.79 + ledge.z * 0.37) > 0) yaw else yaw + std.math.pi;
        slot.all[slot.count] = mesh.transform(spot, mesh.Basis.yawed(turn), ledge.scale);
        slot.spots[slot.count] = spot;
        scales[slot.count] = ledge.scale;
        slot.count += 1;
        budget -= pair;
    }
    // Stagger a second treeline behind the foothills, only on stable soil.
    // The sites use the existing three-tree mesh and its culling cells.
    if (nearDetail() == 0) return;
    for (plantdetail.ledges(file), 0..) |ledge, i| {
        if (slot.count >= slot.all.len) break;
        if (nearDetail() == 1 and i % 2 == 0) continue;
        const phase = ledge.x * 0.473 + ledge.z * 0.827;
        const x_face = @abs(ledge.x) > @abs(ledge.z);
        const uphill = 6.9 + 2.2 * @sin(phase);
        const along = 3.3 * @cos(phase * 2.32);
        const x = ledge.x + if (x_face) uphill * std.math.sign(ledge.x) else along;
        const z = ledge.z + if (x_face) along else uphill * std.math.sign(ledge.z);
        const ground = shared.terrain.height(x, z);
        if (ground < 0.8 or shared.terrain.normal(x, z).y < 0.48) continue;
        const spot = shared.math.vec(x, ground - 0.36, z);
        const size = 0.99 + 0.29 * @cos(phase * 1.32) + ledge.scale * 0.46;
        slot.all[slot.count] = mesh.transform(spot, mesh.Basis.yawed(phase), size);
        slot.all[slot.count].m15 = -1; // Client-only shelf marker consumed in timberline.
        slot.spots[slot.count] = spot;
        scales[slot.count] = size;
        slot.count += 1;
    }
}

fn buildSpheres(gpa: std.mem.Allocator, slot: *const Slot, bound: *Bounds, finish: ?buildingfinish.Finish, race_pine: bool) void {
    const spheres = gpa.alloc(Sphere, slot.count) catch return;
    const flat = gpa.alloc([16]f32, slot.count) catch return gpa.free(spheres);

    const c = bound.min.add(bound.max).scale(0.5);
    const radius = bound.max.sub(bound.min).length() / 2 + slot.extent * 0.021;

    const card = if (slot.distant != null) bound.mesh_boxes[distant_level] else std.mem.zeroes(rl.BoundingBox);
    for (slot.all[0..slot.count], spheres, flat) |*m, *s, *f| {
        const scale = (Vec3{ .x = m.m0, .y = m.m1, .z = m.m2 }).length();
        const crown = if (race_pine) shapePine(m, scale, slot.grove != null and !lod_ref) else if (slot.borrowed_grove and !lod_ref) timberline(m, scale) else Crown{};
        const box = if (crown.grove) bound.mesh_boxes[grove_level] else card;
        // Reflect alternate groups. Double-sided foliage corrects the normal
        // on the reverse winding just as it does on crossed tree cards.
        const mirror: f32 = if (crown.grove and m.m2 < 0) -1 else 1;

        s.* = .{
            .center = .{
                .x = m.m0 * c.x + m.m4 * c.y + m.m8 * c.z + m.m12,
                .y = m.m1 * c.x + m.m5 * c.y + m.m9 * c.z + m.m13 - crown.sink,
                .z = m.m2 * c.x + m.m6 * c.y + m.m10 * c.z + m.m14,
            },
            .radius = radius * scale + 0.1,
            .scale = scale,
            .card_scale = scale * crown.width * mirror,
            .card_bottom = box.min.y * m.m5 - crown.sink - 0.25,
            .card_top = box.max.y * m.m5 - crown.sink + 0.25,
            .grove = crown.grove,
            .decorative = crown.decorative,
        };
        // The smaller crown extends beyond the original trunk sphere.
        // Bound only its own group, keeping all other LOD distances intact.
        if (slot.borrowed_grove and crown.grove) {
            const dx = @max(@abs(box.max.x - c.x), @abs(box.min.x - c.x));
            const dy = @max(@abs(box.max.y - c.y), @abs(box.min.y - c.y));
            const dz = @max(@abs(box.max.z - c.z), @abs(box.min.z - c.z));
            s.radius = (@sqrt(dx * dx + dy * dy + dz * dz) + slot.extent * 0.021) * scale + 0.1;
        }
        f.* = .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13 - crown.sink, m.m14, m.m15 };
        if (finish) |palette| {
            // The lit instance shader uses the unused last row of the affine basis.
            if (slot.count > 1) f[3] = if (palette.plaster) buildingfinish.plaster(m.m12, m.m14) else if (slot.painted and evenPaint()) 0 else buildingfinish.pigment(m.m12, m.m14);
            f[7] = @floatFromInt(palette.surfaces | if (assets.mobile) 0 else buildingfinish.sage(palette.sage, m.m12, m.m14));
            f[11] = if (palette.pane) |cell| -3 - @as(f32, @floatFromInt(cell)) else palette.rows;
            if (palette.rows == -1 and shared.terrain.current == .japan and !slot.painted)
                f[11] = -1 - (@as(f32, @floatFromInt(buildingfinish.shop(m.m12, m.m14))) + 1) / 16;
        }
    }

    bound.spheres = spheres;
    bound.flat = flat;
}

fn widen(bound: *Bounds, level: usize, model: rl.Model) void {
    const box = rl.GetModelBoundingBox(model);
    bound.mesh_boxes[level] = box;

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
    if (!assets.mobile) return false;

    const name_only = std.fs.path.basename(stem);

    for ([_][]const u8{ "tower", "apartment", "corner", "shop2", "shop3", "wide", "parlour" }) |name| {
        if (std.mem.eql(u8, name_only, name)) return true;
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

fn loadDistantCard(bound: *Bounds, dir: []const u8, stem: []const u8, impostor: rl.Model, painted: bool) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.distant.glb", .{ dir, stem }, 0) catch return null;
    if (!assets.exists(path)) return null;

    const model = rl.LoadModel(path.ptr);
    if (model.meshCount == 0) return null;

    borrowTextures(model, impostor);
    if (painted) {
        for (model.meshes[0..@intCast(model.meshCount)]) |part| {
            if (part.texcoords == null) continue;

            for (0..@intCast(part.vertexCount)) |v| part.texcoords[v * 2] *= 0.5;
            rl.UpdateMeshBuffer(part, 1, part.texcoords, part.vertexCount * 2 * @sizeOf(f32), 0);
        }

        const shade = impostor.materials[@intCast(impostor.materialCount - 1)].maps[0].color;

        for (model.materials[1..@intCast(model.materialCount)]) |*material| material.maps[0].color = shade;
    } else if (shared.maps.forest_race.noon) noonPines(model, stem);

    bound.mesh_boxes[distant_level] = rl.GetModelBoundingBox(model);
    mesh.dropCpu(model);
    return model;
}

fn loadGrove(bound: *Bounds, dir: []const u8, info: props.Info) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/forest/pine_hp.grove.glb", .{dir}, 0) catch return null;
    if (!assets.exists(path)) return null;

    const model = rl.LoadModel(path.ptr);
    if (model.meshCount == 0) return null;

    etc.apply(model, path);
    tint(model, info, true, false);
    bound.mesh_boxes[grove_level] = rl.GetModelBoundingBox(model);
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
        // Entries after this marker are extra distance levels for Android.
        if (std.mem.eql(u8, tok, "mobile")) {
            if (!assets.mobile) break;
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "foliage")) {
            slot.leafy = true;
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "impostor")) {
            const pixels = std.fmt.parseFloat(f32, it.next() orelse "") catch 0;

            slot.impostor_pixels = @max(info.impostor_pixels, pixels);
            slot.snow_crown = !assets.mobile and shared.terrain.current == .alpine and
                (std.mem.eql(u8, stem, "alpine/pine.hd") or std.mem.eql(u8, stem, "alpine/spruce.hd"));
            if (!assets.mobile and settings.map_detail == 2 and std.mem.eql(u8, file, "japan/bush.glb")) slot.impostor_pixels = @min(slot.impostor_pixels, 64);
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "distant")) {
            slot.distant_pixels = std.fmt.parseFloat(f32, it.next() orelse "") catch distant_card_pixels;
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "chain")) {
            slot.chain = true;
            slot.soft = std.mem.indexOf(u8, file, "japan/cherry") != null or std.mem.indexOf(u8, file, "japan/maple") != null or std.mem.indexOf(u8, file, "japan/tree") != null or std.mem.indexOf(u8, file, "japan/bush") != null;
            break;
        }

        if (std.mem.eql(u8, tok, "exact")) {
            k -%= 1;
            continue;
        }

        if (std.mem.eql(u8, tok, "lean")) {
            if (assets.mobile) break;

            slot.chain = true;
            slot.lean = true;
            k -%= 1;
            continue;
        }

        if (k >= slot.steps.len or (k >= 5 and assets.mobile and !deepLods(stem))) continue;

        const err = std.fmt.parseFloat(f32, tok) catch break;
        var path_buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.lod{d}.glb", .{ dir, stem, k + 1 }, 0) catch break;

        if (!assets.exists(path)) break;

        const model = rl.LoadModel(path.ptr);

        if (model.meshCount == 0) break;

        etc.apply(model, path);
        borrowTextures(model, owner);

        if (step_used == step_pool.len) break;

        tint(model, info, slot.leafy, slot.painted);

        propao.transfer(model, ao, path);
        isleforest.stuff(model, info);

        if (solid) bound.rects[k + 1] = occlude.extract(std.heap.page_allocator, model);

        widen(bound, k + 1, model);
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

fn wanted(slot: *const Slot, model: rl.Model, flat: f32, lod_from: f32, limit: f32, scale: f32, f: *const Shown) u8 {
    if (lod_ref) return 0;

    const before = if (shown_frame -% f.seen <= 8) f.level else none;
    const keep: f32 = if (before == none) 1 else 1 + hysteresis;

    if (flat > limit * keep) return none;

    if (slot.size * keep < gfx.pixelAngle() * min_pixels * coarse * @max(flat, 1)) return none;

    if (slot.chain and flat > keep_near and slot.size * keep < chain_min_pixels * gfx.pixelAngle() * flat) return none;

    const level = choose(slot, flat, lod_from, scale, before);

    return if (levelModel(slot, model, level) == null) none else @intCast(level);
}

const fade_time: f32 = 0.45;
var fade_step: f32 = 1;
var fade_clock: f64 = 0;

fn standing(f: *Shown, fresh: bool, flat: f32, cull: f32, vanish: f32) f32 {
    const leave = @min(cull, vanish * 0.9);
    const near_enough = flat < leave * @as(f32, if (f.solid > 0.5) 1 else 0.93);
    const aim: f32 = if (near_enough) 1 else 0;

    f.solid = if (fresh) aim else std.math.clamp(f.solid + if (near_enough) fade_step else -fade_step, 0, 1);

    return @min(f.solid, 1 - shared.terrain.smooth(leave, vanish, flat));
}

fn track(f: *Shown, want: u8) void {
    f.level = want;
    f.seen = shown_frame;
}

fn raceFoliageScale(slot: *const Slot) f32 {
    if (assets.mobile and slot.impostor_pixels > 0 and shared.terrain.current == .forest_race) return race_foliage_lod;
    return 1;
}

const card_from: f32 = 120;

fn closer(slot: *const Slot) f32 {
    // Keep actual branch and trunk meshes visible through the first
    // band of trees. The ridge still uses its own lightweight groups.
    if (shared.terrain.current == .forest and slot.leafy and slot.extent > 3.0) {
        return switch (settings.map_detail) {
            2 => 0.81,
            1 => 0.91,
            else => 1,
        };
    }
    if (!assets.mobile and slot.leafy and (shared.terrain.current == .forest_race or shared.terrain.current == .desert_race)) {
        const step = @min(settings.map_detail, 2);

        return if (slot.size < 3.6) ([_]f32{ 0.7, 0.45, 0.45 })[step] else ([_]f32{ 1, 0.75, 0.75 })[step];
    }
    if (!assets.mobile and slot.leafy and shared.terrain.current == .desert) {
        const step = @min(settings.map_detail, 2);

        return ([_]f32{ 0.8, 0.55, 0.32 })[step];
    }
    if (assets.mobile or !bigground.active()) return 1;

    return if (slot.size < 3.6) 0.5 else 0.32;
}

fn farDistance(slot: *const Slot) f32 {
    if (slot.lod == null) return 1e9;

    if (!assets.mobile and slot.leafy and slot.impostor_pixels > 0 and shared.terrain.current == .islands) {
        const step = @min(settings.map_detail, 2);
        const share = if (slot.size < 3.6) ([_]f32{ 0.7, 0.4, 0.22 })[step] else ([_]f32{ 0.9, 0.65, 0.45 })[step];

        return slot.size / (gfx.pixelAngle() * slot.impostor_pixels * share * coarse);
    }

    if (slot.snow_crown and settings.map_detail == 2) {
        return slot.size / (gfx.pixelAngle() * 136 * coarse);
    }
    const pixels = if (slot.impostor_pixels > 0) slot.impostor_pixels * closer(slot) else lod_pixels * closer(slot);
    const away = slot.size / (gfx.pixelAngle() * pixels * coarse * raceFoliageScale(slot));

    // The 120 m floor is specific to distant battle scenery. Applying it
    // to shrubs would keep thousands of hidden triangles across the arena.
    if (shared.terrain.current == .forest or shared.terrain.current == .desert) return away;
    return if (closer(slot) < 1) @max(away, card_from) else away;
}

fn thrift(slot: *const Slot) f32 {
    if (assets.mobile or !slot.painted) return 1;

    return ([_]f32{ 3.2, 2, 1 })[@min(settings.map_detail, 2)];
}

fn pickLevel(slot: *const Slot, flat: f32, lod_from: f32, scale: f32) usize {
    if (lod_ref) return 0;
    if (slot.taut and @import("strain.zig").widened) return slot.floor;

    const bias = raceFoliageScale(slot);
    const near_band = bias > 1 and flat < race_detail_radius;
    const far_at = if (near_band) lod_from * bias else lod_from;

    const far = (!slot.chain or slot.impostor_pixels > 0) and flat >= far_at;

    if (far and !slot.lighter[0]) return far_level;

    const allowed = @max(flat, 0) * gfx.pixelAngle() * @max(tolerance(slot, flat), thrift(slot)) * closer(slot) * (if (near_band) @as(f32, 1) else bias);
    const forest_race_foliage = assets.mobile and shared.terrain.current == .forest_race and slot.leafy and slot.impostor_pixels > 0;
    var level: usize = if (forest_race_foliage and steps_allowed > 0 and slot.steps[0] != 0 and flat >= far_at * forest_tree_lod_start) 1 else 0;

    for (slot.steps[0..steps_allowed], slot.step_err[0..steps_allowed], 0..) |step, err, k| {
        if (step != 0 and err * scale <= allowed) level = k + 1;
    }

    if (far and (level == 0 or !slot.lighter[level])) return far_level;

    return @max(level, slot.floor);
}

fn tieredMap() bool {
    return switch (shared.terrain.current) {
        .islands, .desert, .alpine, .construction, .japan, .forest, .battle_island, .battle_volcano, .forest_race, .desert_race => true,
        else => false,
    };
}

pub fn nearDetail() u8 {
    if (!tieredMap() or (!assets.mobile and std.c.getenv("DF_PHONEMODELS") != null)) return 0;
    return settings.map_detail;
}

fn stepsDown(dir: []const u8, plain: []const u8) bool {
    if (std.mem.eql(u8, plain, "japan/boughs")) return true;

    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.hd.lods", .{ dir, plain }, 0) catch return false;

    if (!assets.exists(path)) return true;

    const text = rl.LoadFileText(path.ptr) orelse return false;

    defer rl.UnloadFileText(text);

    const words = std.mem.sliceTo(text, 0);

    return std.mem.indexOf(u8, words, "foliage") == null or std.mem.indexOf(u8, words, "lean") != null or std.mem.indexOf(u8, words, "exact") != null;
}

fn paintedStem(buf: []u8, dir: []const u8, plain: []const u8) ?[]const u8 {
    const full = !assets.mobile and std.c.getenv("DF_PHONEMODELS") == null and (settings.map_detail == 2 or stepsDown(dir, plain));

    for ([_][]const u8{ if (full) ".hd" else ".ph", ".ph" }) |suffix| {
        var path_buf: [512]u8 = undefined;
        const painted = std.fmt.bufPrint(buf, "{s}{s}", .{ plain, suffix }) catch return null;
        const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.glb", .{ dir, painted }, 0) catch return null;

        if (assets.exists(path)) return painted;
    }

    return null;
}

fn denseStem(buf: []u8, dir: []const u8, plain: []const u8) ?[]const u8 {
    if (assets.mobile or std.c.getenv("DF_PCMODELS") == null) return null;

    var path_buf: [512]u8 = undefined;
    const dense = std.fmt.bufPrint(buf, "{s}.pc", .{plain}) catch return null;
    const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.glb", .{ dir, dense }, 0) catch return null;

    return if (assets.exists(path)) dense else null;
}

fn isPainted(stem: []const u8) bool {
    return std.mem.endsWith(u8, stem, ".hd") or std.mem.endsWith(u8, stem, ".ph");
}

fn paintedModel(model: rl.Model) bool {
    if (model.materialCount < 2) return false;

    const texture = model.materials[1].maps[@intCast(rl.MATERIAL_MAP_ALBEDO)].texture;

    return texture.id != 0 and texture.id != rlgl.rlGetTextureIdDefault();
}

fn modelStem(buf: []u8, dir: []const u8, name: []const u8) ?[]const u8 {
    if (!std.mem.endsWith(u8, name, ".glb")) return null;

    const named = name[0 .. name.len - 4];
    const planted = shared.terrain.current == .battle_island or shared.terrain.current == .battle_volcano;
    var plain = undergrowth.replacement(named) orelse named;

    if (planted) {
        inline for (.{ "forest/oak", "islands/pine", "islands/cypress", "islands/olive", "forest/bush", "islands/shrub", "islands/rbush" }) |file| {
            if (std.mem.eql(u8, named, file)) plain = "battle/" ++ comptime file[std.mem.indexOfScalar(u8, file, '/').? + 1 ..];
        }
    }

    // Legacy desktop meshes can cost many times the base mesh. Use only
    // audited replacements and build local fittings on the base otherwise.
    if (tieredMap()) {
        const detail = nearDetail();

        if (denseStem(buf, dir, plain)) |dense| return dense;
        if (roundSpan(plain)) |span| return span;
        if (paintedStem(buf, dir, plain)) |painted| return painted;

        if (detail > 0 and shared.terrain.current == .battle_volcano) {
            inline for (.{ "columns_a", "columns_b", "stack_a", "stack_b", "steps" }) |rock| {
                if (std.mem.eql(u8, plain, "volcano/" ++ rock)) {
                    return if (detail == 1) "volcano/" ++ rock ++ ".pc.lod1" else "volcano/" ++ rock ++ ".pc";
                }
            }
        }
        return plain;
    }

    if (assets.mobile or std.c.getenv("DF_PHONEMODELS") != null) return plain;

    var path_buf: [512]u8 = undefined;

    const dense = std.fmt.bufPrint(buf, "{s}.pc", .{plain}) catch return plain;
    const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.glb", .{ dir, dense }, 0) catch return plain;

    return if (assets.exists(path)) dense else plain;
}

fn roundSpan(plain: []const u8) ?[]const u8 {
    if (assets.mobile or std.c.getenv("DF_PHONEMODELS") != null) return null;

    inline for (.{ "japan/span", "japan/longspan" }) |name| {
        if (std.mem.eql(u8, plain, name)) return name ++ ".hd.lod";
    }

    return null;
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

const small_prop = 600;

fn budgetStep(slot: *const Slot, stem: []const u8, model: rl.Model) u8 {
    if (assets.mobile or (slot.leafy and !slot.lean) or !std.mem.endsWith(u8, stem, ".hd")) return 0;

    const plain = @import("propbudget.zig").faces(stem[0 .. stem.len - 3]) orelse return 0;
    const allowed = plain + plain * settings.map_detail / 2;

    if (modelTris(model) <= allowed) return 0;

    var best: u8 = 0;
    var before = modelTris(model);

    for (slot.steps, 1..) |step, k| {
        if (step == 0) break;

        const faces = modelTris(step_pool[step - 1]);

        if (faces * 5 < allowed * 3 and before <= small_prop) break;

        best = @intCast(k);
        before = faces;

        if (faces <= allowed) break;
    }

    return best;
}

fn levelModel(slot: *const Slot, model: rl.Model, level: usize) ?rl.Model {
    return switch (level) {
        0 => model,
        far_level => slot.lod,
        distant_level => slot.distant,
        grove_level => slot.grove,
        else => if (slot.steps[level - 1] == 0) null else step_pool[slot.steps[level - 1] - 1],
    };
}

const deep_footing: f32 = -10;

fn drawnLate(i: usize) bool {
    return props.info(@fromBackingInt(@intCast(i))).min[1] < deep_footing;
}

const KitAtlas = enum { plants, frontier_sage, islands_harbour, islands_climbers, frontier, frontier_rock, frontier_bend_brush, forest_camp, japan_shopfront, japan_shops, alpine, cargo_steel };
var atlas_textures: [@typeInfo(KitAtlas).@"enum".field_names.len]rl.Texture2D = @splat(.{});

fn harbourKit(file: []const u8) bool {
    const prefix = "islands/";
    if (!std.mem.startsWith(u8, file, prefix)) return false;
    const name = file[prefix.len..];
    if (std.mem.startsWith(u8, name, "cube") or std.mem.startsWith(u8, name, "dome")) return true;
    for ([_][]const u8{
        "quay.glb",    "swall.glb",  "stair.glb",   "block.glb", "parapet.glb", "boathouse.glb", "cave1.glb", "arch.glb",     "windmill.glb", "parasol.glb",
        "olive.glb",   "pine.glb",   "cypress.glb", "bush.glb",  "rbush.glb",   "shrub.glb",     "basil.glb", "geranium.glb", "bougain.glb",  "lemon.glb",
        "outcrop.glb", "rock.glb",   "pot.glb",     "jar.glb",   "sack.glb",    "barrel.glb",    "chair.glb", "kafe.glb",     "taverna.glb",  "ac.glb",
        "crates.glb",  "awning.glb", "pipes.glb",   "wire.glb",  "tank.glb",    "haystack.glb",  "rope.glb",  "bollard.glb",  "lamp.glb",     "light.glb",
        "laundry.glb", "solar.glb",  "hay.glb",
    }) |part| {
        if (std.mem.eql(u8, name, part)) return true;
    }
    return false;
}

fn streetCable(file: []const u8) bool {
    return namedModel(file, &.{ "japan/span.glb", "japan/longspan.glb", "japan/drop.glb" });
}

fn thinCable(file: []const u8) bool {
    return streetCable(file) or namedModel(file, &.{"alpine/rope.glb"});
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
    if (std.mem.eql(u8, kit, "frontier_bend") and info.group == .rock) return .frontier_rock;
    if (std.mem.eql(u8, kit, "frontier_bend") and std.mem.startsWith(u8, name, "bend_brush.")) return .frontier_bend_brush;
    if (std.mem.eql(u8, kit, "frontier_ph") and info.group == .rock) return .frontier_rock;
    if (std.mem.eql(u8, kit, "frontier_sections") and (std.mem.startsWith(u8, name, "cut.") or std.mem.startsWith(u8, name, "buttress."))) return .frontier_rock;
    if (std.mem.eql(u8, kit, "alpine")) return .alpine;
    if (std.mem.eql(u8, kit, "construction") and
        (std.mem.startsWith(u8, name, "box_") or namedModel(name, &.{ "hoarding.glb", "barrier.glb", "pedbar.glb" }))) return .cargo_steel;
    if (std.mem.eql(u8, kit, "forest") and !std.mem.endsWith(u8, name, ".impostor.glb") and !namedModel(name, &.{
        "pine.glb", "pine_hp.glb", "pines.glb", "oak.glb", "maple.glb", "birch.glb", "young.glb", "tent.glb", "walltent.glb", "flower.glb",
    })) return .forest_camp;
    if (std.mem.eql(u8, kit, "japan") and namedModel(name, &.{ "board.glb", "noren.glb", "kanji.glb", "vending.glb" })) return .japan_shopfront;
    if (std.mem.eql(u8, kit, "japan") and namedModel(name, &.{ "shop2.glb", "corner.glb", "shop3.glb", "konbini.glb", "wide.glb", "parlour.glb", "barhut.glb" })) return .japan_shops;
    if (harbourKit(file)) return .islands_harbour;
    return null;
}

fn islandClimber(file: []const u8) bool {
    return namedModel(file, &.{ "islands/cube1p.glb", "islands/cube2c.glb", "islands/bougain.glb", "islands/lemon.glb", "islands/basil.glb", "islands/geranium.glb" });
}

fn leafCards(file: []const u8) bool {
    return namedModel(file, &.{
        "japan/bush.glb",  "japan/potted.glb",  "japan/olive.glb",   "japan/planter.glb",       "japan/bed.glb",   "japan/sunflower.glb",
        "forest/fern.glb", "forest/flower.glb", "frontier/sage.glb", "frontier/tumbleweed.glb", "battle/palm.glb",
    });
}

fn plantMaterials(model: rl.Model) void {
    if (model.materialCount < 2) return;

    var leaves = model;
    leaves.materials += @as(usize, @intCast(model.materialCount - 1));
    leaves.materialCount = 1;

    if (leaves.materials[0].maps[0].texture.id != rlgl.rlGetTextureIdDefault()) return;

    plantSheet(leaves);
    if (model.materialCount == 3) model.materials[1].params[gfx.one_sided_material_param] = 1;
}

pub fn plantSheet(model: rl.Model) void {
    atlasMaterial(model, .plants);
}

pub fn sageSheet(model: rl.Model) void {
    atlasMaterial(model, .frontier_sage);
}

// The two sage cells on the small shared sheet are downsampled from
// the same two shoots used for ground cover. Use their original UVs here.
fn sageSprays(model: rl.Model) void {
    if (model.meshCount != 1 or model.materialCount < 2) return;
    const part = model.meshes[0];
    if (part.texcoords == null or part.vboId == null) return;
    var leaves = model;
    leaves.materials += @as(usize, @intCast(model.materialCount - 1));
    leaves.materialCount = 1;
    const old = leaves.materials[0].maps[0].texture.id;
    sageSheet(leaves);
    if (leaves.materials[0].maps[0].texture.id == old) return;
    for (0..@intCast(part.vertexCount)) |i| {
        const uv = part.texcoords[2 * i ..][0..2];
        uv[0] *= 256.0 / 96.0;
        uv[1] = (uv[1] - 0.25) * (320.0 / 128.0);
    }
    rl.UpdateMeshBuffer(part, 1, part.texcoords, part.vertexCount * 8, 0);
}

fn cutoutAtlas(atlas: KitAtlas) bool {
    return atlas == .plants or atlas == .frontier_sage or atlas == .frontier_bend_brush or atlas == .islands_climbers;
}

fn climberMaterials(model: rl.Model) void {
    var leaves = model;

    atlasMaterial(model, .islands_harbour);
    if (model.materialCount < 3) return;

    leaves.materials += 2;
    leaves.materialCount = 1;
    atlasMaterial(leaves, .islands_climbers);
    model.materials[1].params[gfx.one_sided_material_param] = 1;
}

fn atlasMaterial(model: rl.Model, atlas: KitAtlas) void {
    const texture = &atlas_textures[@backingInt(atlas)];
    if (texture.id == 0) {
        var path: [512]u8 = undefined;
        var name_buf: [96]u8 = undefined;
        const extension = if (assets.mobile) "etc" else if (cutoutAtlas(atlas)) "png" else "jpg";
        const sheet = if (atlas == .frontier_rock and !shared.maps.forest_race.noon) (if (assets.mobile) "frontier_rock_pale" else if (@import("strain.zig").plain) "frontier_rock" else "frontier_rock_pale.pc") else @tagName(atlas);
        const name = std.fmt.bufPrint(&name_buf, "textures/{s}.{s}", .{ sheet, extension }) catch return;
        if (assets.mobile) {
            texture.* = etc.load(assets.file(&path, name)) orelse return;
        } else {
            texture.* = if (cutoutAtlas(atlas)) @import("mips.zig").load(assets.file(&path, name).ptr) else rl.LoadTexture(assets.file(&path, name).ptr);
            if (texture.id == 0) return;
            if (texture.mipmaps <= 1) rl.GenTextureMipmaps(texture);
        }
        @import("mips.zig").surface(texture.*);
        if (assets.mobile and atlas == .frontier_rock) rl.SetTextureFilter(texture.*, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
        if (atlas == .japan_shops) @import("mips.zig").limit(texture.*, 5);
        rl.SetTextureWrap(texture.*, if (atlas == .frontier_rock) rl.TEXTURE_WRAP_REPEAT else rl.TEXTURE_WRAP_CLAMP);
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
    return if (assets.mobile) std.mem.startsWith(u8, props.info(@fromBackingInt(@intCast(i))).file, "prism/glass_pane") else pcGlass(i);
}

fn pcGlass(i: usize) bool {
    const file = props.info(@fromBackingInt(@intCast(i))).file;

    return std.mem.startsWith(u8, file, "prism/glass_pane") or std.mem.eql(u8, std.mem.sliceTo(file, 0), "construction/netting.glb");
}

fn dressing() []const world.Placement {
    return if (assets.mobile and shared.terrain.current == .construction) &.{} else world.scenery;
}

var load_counts: [kind_count]usize = @splat(0);
var load_next: usize = 0;

const solid_tris = 8000;

pub const Props = struct {
    slots: [kind_count]Slot = @splat(.{}),
    has_glass: bool = false,

    pub fn unload(p: *Props, gpa: std.mem.Allocator) void {
        batches_ready = false;
        if (!assets.mobile) flora.unload();

        for (&p.slots) |*slot| {
            if (slot.model) |m| dropModel(m);

            // The distant card borrows the main impostor's textures.
            if (slot.distant) |m| rl.UnloadModel(m);
            if (slot.grove) |m| {
                if (slot.borrowed_grove) rl.UnloadModel(m) else dropModel(m);
            }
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
        light_far = !assets.mobile;

        if (std.c.getenv("DF_MINPX")) |t| chain_min_pixels = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch chain_min_pixels;

        step_used = 0;
        p.* = .{};
        load_counts = @splat(0);
        load_next = 0;
        racewoods.prepare();
        snowscape.prepare();
        campgrove.prepare();
        undergrowth.prepare();

        for ([_][]const world.Placement{ world.placements, dressing(), racewoods.extra(), campgrove.extra(), snowscape.extra(), undergrowth.extra() }) |group| {
            for (group) |pl| load_counts[@backingInt(undergrowth.dress(pl).kind)] += 1;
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
        const listed = std.mem.sliceTo(props.info(@fromBackingInt(@intCast(i))).file, 0);
        var stem_buf: [256]u8 = undefined;
        const stem = modelStem(&stem_buf, dir, listed);
        const path = if (stem) |s|
            std.fmt.bufPrintSentinel(&buf, "{s}/{s}.glb", .{ dir, s }, 0) catch return
        else
            std.fmt.bufPrintSentinel(&buf, "{s}/{s}", .{ dir, listed }, 0) catch return;
        const model = rl.LoadModel(path.ptr);

        if (model.meshCount == 0) return;

        if (stem) |s| @import("sharpleaf.zig").apply(model, dir, s);

        etc.apply(model, path);
        slot.painted = stem != null and isPainted(stem.?);

        const info = props.info(@fromBackingInt(@intCast(i)));
        const file = info.file;

        slot.taut = !assets.mobile and streetCable(file);

        if (!assets.mobile and thinCable(file)) mesh.smoothModel(model, 180);

        if (slot.taut and std.mem.indexOf(u8, path, ".hd.lod.") != null) {
            for (model.materials[0..@intCast(model.materialCount)]) |*material| material.maps[0].color = .{ .r = 34, .g = 35, .b = 38, .a = 255 };
        }

        var own: ?[]occlude.Box = null;
        var ao = propao.source(model, path);

        defer if (ao) |*src| src.deinit();

        if (std.mem.endsWith(u8, std.mem.sliceTo(file, 0), ".glb")) {
            var lod_buf: [512]u8 = undefined;
            const name = std.mem.sliceTo(file, 0);
            own = if (occluder(i)) authored(gpa, dir, name[0 .. name.len - 4]) else null;

            const lod_stem = if (tieredMap() and !isPainted(stem.?)) name[0 .. name.len - 4] else stem.?;
            loadSteps(slot, dir, lod_stem, info, &bounds[i], occluder(i) and own == null, if (ao) |*src| src else null, model);

            slot.floor = budgetStep(slot, lod_stem, model);

            const suffix: []const u8 = if (info.impostor_pixels > 0 or slot.impostor_pixels > 0) ".impostor.glb" else ".lod.glb";
            var lod_path = std.fmt.bufPrintSentinel(&lod_buf, "{s}/{s}{s}", .{ dir, lod_stem, suffix }, 0) catch "";

            const painted_lod = slot.painted and lod_path.len > 0 and assets.exists(lod_path);

            if (lod_path.len > 0 and !assets.exists(lod_path)) lod_path = std.fmt.bufPrintSentinel(&lod_buf, "{s}/{s}{s}", .{ dir, name[0 .. name.len - 4], suffix }, 0) catch "";

            if (lod_path.len > 0 and assets.exists(lod_path)) {
                const lod = rl.LoadModel(lod_path.ptr);

                if (lod.meshCount > 0) {
                    etc.apply(lod, lod_path);

                    if (painted_lod) borrowTextures(lod, model);
                    tint(lod, info, slot.leafy, painted_lod);

                    if (painted_lod and slot.impostor_pixels > 0 and shared.terrain.current == .forest and shared.maps.forest.hour == .day) {
                        for (lod.materials[0..@intCast(lod.materialCount)]) |*material| {
                            const shade = &material.maps[0].color;

                            shade.r = @intCast(@as(u16, shade.r) * 72 / 100);
                            shade.g = @intCast(@as(u16, shade.g) * 76 / 100);
                            shade.b = @intCast(@as(u16, shade.b) * 82 / 100);
                        }
                    }

                    if (info.impostor_pixels > 0 or slot.impostor_pixels > 0) {
                        slot.impostor_pixels = @max(slot.impostor_pixels, info.impostor_pixels);
                        if (!assets.mobile or shared.terrain.current != .forest_race) mesh.roundCards(lod);
                    } else propao.transfer(lod, if (ao) |*src| src else null, lod_path);

                    if (occluder(i) and own == null) bounds[i].rects[far_level] = occlude.extract(gpa, lod);

                    widen(&bounds[i], far_level, lod);
                    mesh.dropCpu(lod);
                    slot.lod = lod;

                    if (light_far and !slot.leafy and slot.impostor_pixels == 0) {
                        for (slot.steps, 0..) |step, k| {
                            if (step != 0 and modelTris(step_pool[step - 1]) <= modelTris(lod)) slot.lighter[k + 1] = true;
                        }

                        slot.lighter[0] = std.mem.indexOfScalar(bool, slot.lighter[1..], true) != null;
                    }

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

                    if ((assets.mobile or std.c.getenv("DF_PHONEMODELS") != null) and shared.terrain.current == .forest_race and slot.impostor_pixels > 0) {
                        slot.distant = loadDistantCard(&bounds[i], dir, name[0 .. name.len - 4], lod, painted_lod);
                        if (painted_lod and slot.distant != null) slot.distant_pixels = @max(slot.distant_pixels, @as(f32, if (std.mem.endsWith(u8, listed, "stand.glb")) 80 else 108));
                    }
                    if (shared.terrain.current == .forest_race and std.mem.eql(u8, file, "forest/pine_hp.glb"))
                        slot.grove = loadGrove(&bounds[i], dir, info);
                    if (shared.terrain.current == .forest and (std.mem.eql(u8, file, "forest/pine.glb") or std.mem.eql(u8, file, "forest/pines.glb"))) {
                        const grove = plantdetail.treeline(lod, std.mem.eql(u8, file, "forest/pines.glb"), nearDetail(), painted_lod);
                        bounds[i].mesh_boxes[grove_level] = rl.GetModelBoundingBox(grove);
                        mesh.dropCpu(grove);
                        slot.grove = grove;
                        slot.borrowed_grove = true;
                    }
                }
            }
        }

        tint(model, info, slot.leafy, slot.painted);

        if (ao) |*src| propao.shade(model, src);
        const detail = nearDetail();
        // The three shared near trees already use the full Low allowance.
        // Fill their sparse distance crowns as before, and charge any extra
        // near crown to the selected tier rather than inflating the baseline.
        const shared_tree = (shared.terrain.current == .battle_island or shared.terrain.current == .battle_volcano) and
            namedModel(listed, &.{ "forest/oak.glb", "islands/olive.glb", "islands/pine.glb" });
        const low_faces = modelTris(model);
        if (!slot.painted and (detail != 0 or !shared_tree)) isleforest.stuff(model, info);
        const base = if (shared_tree) low_faces else modelTris(model);
        if (detail > 0 and stem != null and stem.?.len + 4 == listed.len) {
            const cap: usize = @intCast(base + base * detail / 2);
            const stone = @import("stonedetail.zig");
            if (plantdetail.supported(listed)) {
                plantdetail.refine(model, listed, detail, cap);
            } else if (stone.supported(listed)) {
                stone.refine(model, listed, detail);
            } else if (@import("battledetail.zig").supported(listed)) {
                @import("battledetail.zig").refine(model, listed, detail, cap);
            } else if (std.mem.startsWith(u8, listed, "japan/") or std.mem.startsWith(u8, listed, "islands/")) {
                @import("facadedetail.zig").refine(model, listed, detail, cap);
            } else {
                @import("workdetail.zig").refine(model, listed, detail, cap);
            }
            if (std.mem.startsWith(u8, listed, "islands/")) {
                @import("islanddetail.zig").refine(model, listed, detail, cap);
            } else if (std.mem.startsWith(u8, listed, "japan/")) {
                @import("suburbdetail.zig").refine(model, listed, detail, cap);
            } else if (std.mem.startsWith(u8, listed, "frontier/")) {
                @import("frontierdetail.zig").refine(model, listed, detail, cap);
            }
            @import("alpinetrim.zig").refine(model, listed, detail, cap);
            @import("frontierfittings.zig").refine(model, listed, detail, cap);
            @import("understory.zig").refine(model, listed, detail, cap);
            @import("campwood.zig").refine(model, listed, detail, cap);
            @import("trackfittings.zig").refine(model, listed, detail, cap);
            @import("trackedge.zig").refine(model, listed, detail, cap);
            @import("harbourcraft.zig").refine(model, listed, detail, cap);
            @import("streettrim.zig").refine(model, listed, detail, cap);
            @import("campgear.zig").refine(model, listed, detail, cap);
            @import("rootdetail.zig").refine(model, listed, detail, cap);
            @import("alpinegear.zig").refine(model, listed, detail, cap);
            std.debug.assert(modelTris(model) <= cap);
        }
        if (stem != null and stem.?.len + 4 == listed.len) {
            const cap: usize = @intCast(base + base * detail / 2);
            if (detail == 0) @import("frontierfittings.zig").refine(model, listed, detail, cap);
            @import("woodlanddetail.zig").refine(model, listed, detail, cap);
        }
        if (!slot.painted) @import("propfaces.zig").compact(model, listed);
        if (!slot.painted) @import("cratetrim.zig").refine(model, listed, detail, @intCast(base + base * detail / 2));
        if (std.mem.eql(u8, listed, "frontier/sage.glb")) sageSprays(model);
        if (!assets.mobile and std.c.getenv("DF_DETAIL_DIR") != null) {
            std.debug.print("prop tier={d} file={s} source={s} loaded={d} near={d}\n", .{ detail, listed, stem orelse listed, base, modelTris(model) });
            @import("propdump.zig").save(model, listed, detail);
        }

        const box = rl.GetModelBoundingBox(model);

        slot.extent = (Vec3{ .x = @max(@abs(box.min.x), @abs(box.max.x)), .y = @max(@abs(box.min.y), @abs(box.max.y)), .z = @max(@abs(box.min.z), @abs(box.max.z)) }).length();
        if (own) |boxes| {
            for (&bounds[i].rects, 0..) |*r, level| r.* = if (level == 0) boxes else gpa.dupe(occlude.Box, boxes) catch &.{};
        } else if (occluder(i)) bounds[i].rects[0] = occlude.extract(gpa, model);

        widen(&bounds[i], 0, model);
        mesh.dropCpu(model);
        slot.model = model;
        const reserve = if (slot.borrowed_grove and !lod_ref) plantdetail.ledges(file).len * @as(usize, if (nearDetail() > 0) 2 else 1) else 0;
        slot.all = gpa.alloc(rl.Matrix, count + reserve) catch return;
        slot.spots = gpa.alloc(Vec3, count + reserve) catch return;
        slot.visible = gpa.alloc(rl.Matrix, count + reserve) catch return;
        slot.count = 0;
    }

    pub fn leafHue(p: *const Props, kind: usize, hue: rl.Color) void {
        const slot = &p.slots[kind];

        if (slot.model) |model| model.materials[@intCast(model.materialCount - 1)].maps[0].color = hue;
        if (slot.lod) |model| model.materials[@intCast(model.materialCount - 1)].maps[0].color = hue;

        for (slot.steps) |step| {
            if (step == 0) continue;

            const model = step_pool[step - 1];

            model.materials[@intCast(model.materialCount - 1)].maps[0].color = hue;
        }
    }

    pub fn loadEnd(p: *Props, gpa: std.mem.Allocator) void {
        var scales: [kind_count][]f32 = @splat(&.{});

        for (&p.slots, 0..) |*slot, i| {
            if (slot.model != null) scales[i] = gpa.alloc(f32, slot.all.len) catch &.{};
        }

        const walkcam = @import("walkcam.zig");
        const keep = std.math.clamp(walkcam.setting("DF_TREEKEEP", "debug.df.treekeep") orelse 1, 0, 1);
        const near = walkcam.setting("DF_TREENEAR", "debug.df.treenear") orelse 30;
        grove_size = walkcam.setting("DF_GROVE", "debug.df.grove") orelse 70;
        const ground_keep = std.math.clamp(walkcam.setting("DF_GROUNDKEEP", "debug.df.groundkeep") orelse 1, 0, 1);
        const ground_near = walkcam.setting("DF_GROUNDNEAR", "debug.df.groundnear") orelse 12;

        for ([_][]const world.Placement{ world.placements, dressing(), racewoods.extra(), campgrove.extra(), snowscape.extra(), undergrowth.extra() }) |group| {
            for (group) |bare| {
                const pl = undergrowth.dress(bare);
                const k = @backingInt(pl.kind);
                const slot = &p.slots[k];

                if (slot.model == null or slot.count >= slot.all.len or racewoods.cleared(pl)) continue;

                const kind_group = props.info(pl.kind).group;
                const ground = kind_group == .ground or kind_group == .bush;
                const share = if (kind_group == .tree) keep else if (ground) ground_keep else 1;
                const spare = if (ground) ground_near else near;

                if (share < 1 and shared.terrain.roadDistance(pl.pos.x, pl.pos.z) > spare) {
                    if (groveNoise(pl.pos.x / grove_size, pl.pos.z / grove_size) >= share) continue;
                }

                const instance = &slot.all[slot.count];
                instance.* = mesh.transform(pl.pos, mesh.Basis.yawed(pl.yaw), pl.scale);
                @import("alpinelift.zig").fit(std.mem.sliceTo(props.info(pl.kind).file, 0), instance, slot.painted);
                slot.spots[slot.count] = .{ .x = instance.m12, .y = instance.m13, .z = instance.m14 };

                if (slot.count < scales[k].len) scales[k][slot.count] = pl.scale;

                slot.count += 1;
            }
        }

        for (&p.slots, 0..) |*slot, i| {
            const model = slot.model orelse continue;
            slot.kit_material = kitMaterial(i);
            if (!assets.mobile and slot.painted and !slot.leafy and slot.kit_material == -1 and model.materialCount > 1) {
                const info = props.info(@fromBackingInt(@intCast(i)));
                // UV scale determines the tangent basis precision. Atlas
                // colour tags select grain and must not disable normal relief
                // on painted steel, buildings, stone or ground fittings.
                if (!info.foliage) {
                    for (model.materials[1..@intCast(model.materialCount)]) |material| {
                        if (@import("mips.zig").pictured(material.maps[rl.MATERIAL_MAP_NORMAL].texture.id)) {
                            slot.kit_material = -3;
                            break;
                        }
                    }
                }
            }
            if (glassy(i)) {
                p.has_glass = true;
                continue;
            }

            if (!assets.mobile) {
                for (0..level_count) |level| {
                    const step = levelModel(slot, model, level) orelse continue;

                    for (step.materials[0..@intCast(step.materialCount)]) |material| @import("mips.zig").relief(material.maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture);
                }
            }

            const file = props.info(@fromBackingInt(@intCast(i))).file;
            if (slot.borrowed_grove and !lod_ref) dressLedges(slot, scales[i], file);
            buildCells(gpa, slot, scales[i]);
            const width = model.materials[0].maps[0].texture.width;
            var finish = buildingfinish.forFile(file, width);
            if (slot.painted and alpineWindowChart(model, file) != null) {
                if (finish) |*palette| palette.pane = 31;
            }
            const race_pine = shared.terrain.current == .forest_race and std.mem.eql(u8, file, "forest/pine_hp.glb");
            buildSpheres(gpa, slot, &bounds[i], finish, race_pine);

            const group = props.info(@fromBackingInt(@intCast(i))).group;

            if (isleforest.blended() and (group == .tree or group == .bush)) {
                for (bounds[i].flat) |*f| isleforest.shadeOf(f);
            }
        }

        var total: usize = 0;

        for (bounds) |b| total += b.spheres.len;

        stage = gpa.alloc([16]f32, total) catch &.{};
        picks = Picks.alloc(gpa, total);
        shown = gpa.alloc(Shown, total) catch &.{};
        // A newly loaded model has no visibility history. A zero timestamp
        // otherwise falls inside the eight-frame hysteresis window at startup,
        // fading solid walls in from transparent on the very first map.
        const unseen = if (tieredMap()) shown_frame -% 9 else 0;
        @memset(shown, .{ .seen = unseen });
        occluders = Picks.alloc(gpa, total);

        var next: u32 = 0;

        for (&p.slots, 0..) |*slot, i| {
            first_id[i] = next;

            if (slot.model != null and !glassy(i)) next += @intCast(bounds[i].spheres.len);
        }

        // Cell membership and pick ranges are fixed until the next load.
        // Only task results and the visibility decisions change each frame.
        p.planPicks();
        loadSeen(p, if (undergrowth.first < kind_count) first_id[undergrowth.first] else next);

        for (scales) |sc| gpa.free(sc);
    }

    pub var shadow_reach: f32 = 75;
    pub var shadow_bush: f32 = 30;
    pub var shadow_tree: f32 = 1e9;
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
            .tree => tree_reach,
            else => 1000,
        };

        const stretch = if (group == .rock) @min(reach_scale, 1.3) else reach_scale;
        const cast: f32 = if (group == .rock or group == .street) 1000 else base;

        return if (shadow) @min(cast, if (group == .bush) shadow_bush else if (group == .tree) @min(shadow_tree, shadow_reach) else shadow_reach) else base * stretch;
    }

    fn sight(slot: *const Slot, group: props.Group) f32 {
        const wide = !assets.mobile and group == .rock and bigground.active();
        const usual = reach(group, false) * (if (wide) @max(settings.view_dist, 1) else settings.view_dist);

        if (!assets.mobile and group == .building and slot.size > 40 and shared.terrain.current == .battle_volcano) return @max(usual, 3400);
        if (assets.mobile or group != .rock or slot.size < 10) return usual;

        return @max(usual, @min(slot.size * 26, 900));
    }

    pub fn bakeBuried(p: *Props, out: []const u8) void {
        const gpa = std.heap.page_allocator;
        const w = 960;
        const h = 432;
        var total: usize = 0;

        for (&p.slots, bounds, 0..) |*slot, b, i| {
            if (slot.model != null and !glassy(i)) total += b.spheres.len;
        }

        const staging = gpa.alloc([16]f32, total) catch return;
        const most = gpa.alloc(f32, total) catch return;
        const sum = gpa.alloc(f64, total) catch return;
        const cost = gpa.alloc(f64, total) catch return;
        const now = gpa.alloc(u32, total) catch return;
        @memset(most, 0);
        @memset(sum, 0);
        @memset(cost, 0);

        var shader = rl.LoadShaderFromMemory(buried_vs, buried_fs);
        const cut_loc = rl.GetShaderLocation(shader, "cut");
        shader.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(shader, "instanceTransform");
        shader.locs[@intCast(rl.SHADER_LOC_MATRIX_MVP)] = rl.GetShaderLocation(shader, "mvp");

        const target = rl.LoadRenderTexture(w, h);
        const vbo = rlgl.rlLoadVertexBuffer(null, @intCast(total * 64), true);
        const lap = shared.maps.current().?.route.?;
        const n = lap.samples.len;
        const step: usize = @max(1, @as(usize, @intFromFloat(5 / lap.spacing)));
        const t0 = rl.GetTime();
        var at: usize = 0;
        var views: usize = 0;

        while (at < n) : (at += step) {
            const a = lap.samples[at];
            const c = lap.samples[(at + 2) % n];
            const along = Vec3{ .x = c.x - a.x, .y = 0, .z = c.z - a.z };
            const run = along.scale(1 / @sqrt(along.x * along.x + along.z * along.z));
            const right = Vec3{ .x = run.z, .y = 0, .z = -run.x };

            for ([_]f32{ -1, 1 }) |way| for ([_]f32{ -0.6, 0, 0.6 }) |lane| for ([_]f32{ -0.45, 0, 0.45 }) |turn| {
                const spot = Vec3{ .x = a.x, .y = 0, .z = a.z };
                const flat = spot.add(right.scale(lane * a.left));
                const eye = Vec3{ .x = flat.x, .y = shared.terrain.height(flat.x, flat.z) + 2.4, .z = flat.z };
                const dir = run.scale(way * @cos(turn)).add(right.scale(@sin(turn)));
                const side = Vec3{ .x = -dir.z, .y = 0, .z = dir.x };
                var used: usize = 0;

                rl.BeginTextureMode(target);
                rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
                rl.BeginMode3D(.{ .position = toRl(eye), .target = toRl(eye.add(dir)), .up = .{ .x = 0, .y = 1, .z = 0 }, .fovy = 62, .projection = rl.CAMERA_PERSPECTIVE });
                rlgl.rlDrawRenderBatchActive();
                rlgl.rlDisableBackfaceCulling();

                for (&p.slots, 0..) |*slot, i| {
                    if (slot.model == null or glassy(i)) continue;

                    const start = used;
                    for (bounds[i].spheres, 0..) |sp, k| {
                        const to = sp.center.sub(eye);
                        const depth = to.dot(dir);
                        if (depth < -sp.radius or depth > 700 or @abs(to.dot(side)) > @max(depth, 0) * 1.36 + sp.radius * 1.7) continue;

                        staging[used] = bounds[i].flat[k];
                        staging[used][3] = @floatFromInt(first_id[i] + k + 1);
                        staging[used][7] = 0;
                        staging[used][11] = 0;
                        used += 1;
                        const near = @max(depth, 4);
                        cost[first_id[i] + k] += @min(1, sp.radius * sp.radius * 1.4 / (near * near));
                    }
                    if (used == start) continue;

                    rlgl.rlUpdateVertexBuffer(vbo, staging.ptr + start, @intCast((used - start) * 64), @intCast(start * 64));
                    const cut: f32 = if (slot.leafy) 1 else 0;
                    rl.SetShaderValue(shader, cut_loc, &cut, rl.SHADER_UNIFORM_FLOAT);
                    drawWith(slot.model.?, shader, vbo, start, used - start);
                }

                rlgl.rlEnableBackfaceCulling();
                rl.EndMode3D();
                rl.EndTextureMode();

                const image = rl.LoadImageFromTexture(target.texture);
                const px: [*]const u8 = @ptrCast(image.data.?);
                @memset(now, 0);

                for (0..w * h) |q| {
                    const id = @as(u32, px[q * 4]) | (@as(u32, px[q * 4 + 1]) << 8) | (@as(u32, px[q * 4 + 2]) << 16);
                    if (id > 0 and id <= total) now[id - 1] += 1;
                }

                rl.UnloadImage(image);

                for (now, 0..) |v, id| {
                    const part = @as(f32, @floatFromInt(v)) / (w * h);
                    most[id] = @max(most[id], part);
                    sum[id] += part;
                }

                views += 1;
            };
        }

        const file = std.c.fopen(out.ptr[0..out.len :0], "w") orelse return;
        defer _ = std.c.fclose(file);
        var ordinal: usize = 0;

        for (world.scenery) |pl| {
            const info = props.info(pl.kind);
            if (!std.mem.startsWith(u8, info.file, "forest_race_road/")) continue;

            defer ordinal += 1;
            const i = @backingInt(pl.kind);
            const slot = &p.slots[i];
            for (slot.spots[0..slot.count], 0..) |spot, k| {
                if (spot.x != pl.pos.x or spot.z != pl.pos.z) continue;

                const id = first_id[i] + k;
                var buf: [256]u8 = undefined;
                const line = std.fmt.bufPrint(&buf, "{d},{s},{d:.5},{d:.5},{d:.2},{d:.1},{d:.8},{d:.8},{d:.6}\n", .{ ordinal, info.file, pl.pos.x, pl.pos.z, pl.scale, shared.terrain.roadDistance(pl.pos.x, pl.pos.z), most[id], sum[id] / @as(f64, @floatFromInt(views)), cost[id] / @as(f64, @floatFromInt(views)) }) catch continue;
                _ = std.c.fwrite(line.ptr, 1, line.len, file);
                break;
            }
        }

        std.debug.print("buried {d} views {d:.0} s\n", .{ views, rl.GetTime() - t0 });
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

    pub const Where = enum { all, wet, dry };

    pub fn drawMelts(p: *Props, r: *gfx.Renderer, where: Where) void {
        if (assets.mobile or melt_count == 0 or r.phase != .main) return;

        rlgl.rlDrawRenderBatchActive();
        r.setDetailMode(0);
        r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
        r.setPropDetail(true);
        r.blend(true);

        for (melted_props[0..melt_count]) |melted| {
            const slot = &p.slots[melted.kind];
            const info = props.info(@fromBackingInt(melted.kind));
            const m = levelModel(slot, slot.model orelse continue, melted.level) orelse continue;

            if (where != .all) {
                const top = if (shared.terrain.sea()) |sea| sea.top else -1e9;

                if ((stage[melted.at][13] < top + 0.1) != (where == .wet)) continue;
            }

            r.setSway(switch (info.group) {
                .tree => 1.0,
                .bush => 0.8,
                .ground => 0.6,
                else => 0,
            });
            r.setMatId(slot.kit_material);
            r.setLayered(layered(info));
            @import("glproc.zig").blendShare(melted.share);
            @import("glproc.zig").depthLean(if (melted.rising) -1 else 1);
            r.drawPropRange(m, stream[stream_frame], melted.at, 1, info.foliage or slot.leafy, .all, false, &stage[melted.at]);
        }

        @import("glproc.zig").blendShare(null);
        @import("glproc.zig").depthLean(0);
        r.blend(false);
        r.setMatId(-1);
        r.setLayered(0);
        r.setPropDetail(false);
        r.setSurface(.{ .roughness = 1, .metallic = 0 });
    }

    pub fn drawGlass(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        if (!p.has_glass or r.phase == .shadow) return;

        r.setGlass(if (shared.terrain.current == .construction) 0.76 else 0.22);
        p.drawWhere(r, eye, forward, true, false);
        r.setGlass(0);
    }

    pub fn draw(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        p.drawWhere(r, eye, forward, false, false);

        if (!assets.mobile and flora.gardens()) {
            flora.load(p);

            if (r.phase == .shadow) flora.cast(r, eye, 1e9) else flora.draw(r, eye);
        }
    }

    pub fn castExtra(p: *Props, r: *gfx.Renderer, list: []const world.Placement) void {
        var batch: [128]rl.Matrix = undefined;
        var i: usize = 0;

        while (i < list.len) {
            const kind = list[i].kind;
            var n: usize = 0;

            while (i < list.len and n < batch.len and list[i].kind == kind) : (i += 1) {
                batch[n] = mesh.transform(list[i].pos, mesh.Basis.yawed(list[i].yaw), list[i].scale);
                n += 1;
            }

            const model = p.slots[@backingInt(kind)].model orelse continue;

            r.drawInstanced(model, batch[0..n], true);
        }
    }

    pub fn drawFootings(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        p.drawWhere(r, eye, forward, false, true);
    }

    fn pickCells(pass: *const Pass, index: usize) void {
        const i = pick_kinds[index];
        const slot = &pass.p.slots[i];
        const bound = &bounds[i];
        const model = slot.model.?;
        const info = props.info(@fromBackingInt(i));

        const eye = pass.eye;
        const reach_limit = sight(slot, info.group);
        const limit = if (i >= undergrowth.first) @min(reach_limit, slot.size / (gfx.pixelAngle() * 19)) else reach_limit;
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

            if (!(flat < limit * band and slot.size * band > pixel_limit * @max(flat, 1) and gfx.sphereVisible(c.bound, c.bound_radius)) or (pass.hills and ridgeline.buries(c.bound, c.bound_radius))) continue;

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

    fn settle(pass: *const Pass, task: *PickTask, f: *Shown, k: u32, level: u8, flat: f32, coverage: *f32) u8 {
        const fresh = shown_frame -% f.drawn > 8 or f.now == none;

        f.drawn = shown_frame;

        if (fresh or coverage.* != 1) {
            f.now = level;
            f.past = none;

            return level;
        }

        if (f.past == none and f.now != level and task.booked < ghost_room) {
            task.booked += 1;
            f.past = f.now;
            f.now = level;
            f.began = pass.time;
        }

        if (f.past == none) return f.now;

        const along = (pass.time - f.began) / (blend_time * std.math.clamp(flat / 28, 0.3, 1));

        if (along >= 1 or along < 0 or task.ghosts >= ghost_room) {
            f.past = none;

            return f.now;
        }

        const share = std.math.clamp(shared.terrain.smooth(0, 1, along), 0.004, 0.996);

        task.ghost[task.ghosts] = .{ .index = k, .level = f.past, .coverage = -share };
        task.ghosts += 1;
        coverage.* = share;

        return f.now;
    }

    fn melt(pass: *const Pass, task: *PickTask, f: *Shown, k: u32, level: u8) u8 {
        const fresh = shown_frame -% f.drawn > 8 or f.now == none;

        f.drawn = shown_frame;

        if (fresh) {
            f.now = level;
            f.past = none;

            return level;
        }

        if (f.past == none and f.now != level and task.booked < ghost_room) {
            task.booked += 1;
            f.past = f.now;
            f.now = level;
            f.began = pass.time;
        }

        if (f.past == none) return f.now;

        const along = (pass.time - f.began) / melt_time * 2;

        if (along >= 2 or along < 0 or task.ghosts >= ghost_room) {
            f.past = none;

            return f.now;
        }

        const rising = along < 1;
        const share = shared.terrain.smooth(0, 1, if (rising) along else 2 - along);

        task.ghost[task.ghosts] = .{ .index = k, .level = if (rising) f.now else f.past, .coverage = if (rising) share else -share };
        task.ghosts += 1;

        return if (rising) f.past else f.now;
    }

    fn pickTask(job: *const TaskPass, t: usize) void {
        const task = &pick_tasks[t];

        task.found = 0;
        task.blends = 0;
        task.booked = task.ghosts;
        task.ghosts = 0;
        task.levels = @splat(0);
        pickRange(job.pass, task);
    }

    fn pickRange(pass: *const Pass, task: *PickTask) void {
        const i: usize = task.kind;
        const slot = &pass.p.slots[i];
        const bound = &bounds[i];
        const model = slot.model orelse return;
        const info = props.info(@fromBackingInt(@intCast(i)));

        const eye = pass.eye;
        const cells = slot.cells[task.first..task.last];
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
        const reach_limit = sight(slot, info.group);
        const limit = if (i >= undergrowth.first) @min(reach_limit, slot.size / (gfx.pixelAngle() * 19)) else reach_limit;
        const out_index = picks.index[task.out..];
        const out_level = picks.level[task.out..];
        const out_coverage = picks.coverage[task.out..];
        const has_lods = slot.chain or slot.lod != null or slot.steps[0] != 0;
        const fade_limit = @min(limit, slot.size / (gfx.pixelAngle() * min_pixels));
        const cull = if (slot.chain) @min(fade_limit, @max(keep_near, slot.size / (gfx.pixelAngle() * chain_min_pixels))) else fade_limit;
        const fade_start = cull * (1 - if (info.group == .tree) @min(shrink_band, tree_band) else shrink_band);
        const melts = info.group == .tree and bigground.active();
        const race_trees = !assets.mobile and shared.terrain.current == .forest_race and info.group == .tree;
        const slack: f32 = if (slot.chain or slot.impostor_pixels > 0) 1 + hysteresis else 1;
        const widest = @min(limit, slot.size / (gfx.pixelAngle() * min_pixels * coarse)) * slack;
        const vanish = if (slot.chain) @min(widest, @max(keep_near, slot.size * slack / (gfx.pixelAngle() * chain_min_pixels))) else widest;
        const max_scale = slot.size / @max(slot.extent, 0.001);
        const impostor_distance = if (assets.mobile and slot.impostor_pixels > 0) lod_from / @max(max_scale, 0.001) else 0;
        const distant_distance = if (slot.distant != null) slot.extent / (gfx.pixelAngle() * slot.distant_pixels * raceFoliageScale(slot)) else 0;
        // The billboard rotates about the tree base. Its XZ support,
        // full vertical extent and wind envelope bound every orientation.
        const card = if (slot.distant != null) bound.mesh_boxes[distant_level] else if (slot.grove != null) bound.mesh_boxes[grove_level] else std.mem.zeroes(rl.BoundingBox);
        const card_width = @max(@abs(card.min.x), @abs(card.max.x)) + @max(@abs(card.min.z), @abs(card.max.z));
        const wind = @abs(gfx.sway_boost) * sway * @max(0, card.max.y) * 0.02 + 0.25;
        const reach_card = card_width + @max(@abs(card.min.y), @abs(card.max.y));
        var found: u32 = 0;

        for (cells, task.first..) |c, ci| {
            const cell_level = chosen[i][ci];
            if (cell_level == none) continue;
            // A cell leaving the PVS can still provide an occluder. Track its
            // LOD history so it reappears at the same detail as a continuous view.
            const in_pvs = pass.visibility.visible(c.bound, c.bound_radius);
            const far_cards = if (slot.impostor_pixels > 0 and cell_level == far_level) blk: {
                const d = c.center.sub(eye);
                const distance = @sqrt(d.x * d.x + d.z * d.z);
                const fade = fade_limit * (1 - shrink_band);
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
                if (pass.hills and ridgeline.buries(sp.center, sp.radius + 1)) continue;

                if (pass.seen) |sc| {
                    if (i < undergrowth.first and !Seen.has(sc, first_id[i] + k)) continue;
                }

                if (!far_cards) {
                    if (slot.borrowed_grove and sp.grove) {
                        const box = bound.mesh_boxes[grove_level];
                        const lo = shared.math.vec(box.min.x - bend, box.min.y, box.min.z - bend);
                        const hi = shared.math.vec(box.max.x + bend, box.max.y, box.max.z + bend);
                        if (occlude.hidden(lo, hi, &bound.flat[k])) continue;
                    } else if (occlude.hidden(low, high, &bound.flat[k])) continue;
                }

                const f = &shown[first_id[i] + k];

                // pickCells already validated the shared level. Non-card
                // instances reuse one distance for LOD, coverage and card blends.
                const d = sp.center.sub(eye);
                const flat2 = d.x * d.x + d.z * d.z;
                const flat = if (far_cards) 0 else @sqrt(flat2) - sp.radius;
                const scale = if (assets.mobile) sp.scale else max_scale;
                const lod_distance = if (impostor_distance > 0) impostor_distance * scale else lod_from;

                const fresh = shown_frame -% f.seen > 8;

                track(f, if (!far_cards and has_lods) wanted(slot, model, flat, lod_distance, limit, scale, f) else cell_level);

                var level = f.level;

                if (!in_pvs or level == none) continue;

                if (sp.grove) {
                    level = grove_level;
                } else if (level == far_level and distant_distance > 0) {
                    const outer = @max(distant_distance * sp.scale, race_detail_radius) + sp.radius;
                    if (flat2 > outer * outer) level = distant_level;
                }

                if (use_ridge and level >= distant_level and reuse_every <= 1) {
                    // Test the rotating billboard at its original anchor
                    // before touching its full matrix or computing fades.
                    const origin = slot.spots[k];
                    if (pass.frustum.far.dot(origin) + pass.frustum.far_d < -reach_card * scale - wind) continue;
                    if (ridge.hidden(origin.sub(eye), card_width * @abs(sp.card_scale) + wind, sp.card_bottom, sp.card_top)) continue;
                }
                // Keep the authored transform. Fading the footprint avoids
                // trees, roadside debris and buildings growing out of the ground.
                if (race_trees and flat < fade_start) f.solid = 1;
                var coverage: f32 = if (far_cards or shrink_band <= 0 or lod_ref) 1 else if (melts) 1 - shared.terrain.smooth(fade_start, cull, flat) else standing(f, fresh, flat, cull, vanish);
                if (coverage <= 0) continue;

                if (pass.time >= 0 and has_lods and level < distant_level and bigground.active()) {
                    const edge = lod_distance / (if (f.now == far_level) 1 + 2 * hysteresis else 1 + hysteresis);

                    if (slot.impostor_pixels > 0 and level < far_level) {
                        if (flat >= edge) level = far_level else if (flat > edge * 0.84 and slot.card_step[level] != 0) level = slot.card_step[level];
                    }

                    if (assets.mobile) level = settle(pass, task, f, @intCast(k), level, flat, &coverage);
                } else if (coverage == 1 and level < far_level and slot.card_step[level] != 0 and !lod_ref) {
                    const bias = raceFoliageScale(slot);
                    const edge = std.math.clamp(race_detail_radius, lod_distance, lod_distance * bias) / (1 + hysteresis);
                    // Stay inside the approach threshold even when travelling
                    // outwards. Use the same spatial transition in both directions.
                    const merge = if (!assets.mobile and shared.terrain.current == .forest_race and info.group == .tree) edge * 0.93 else edge;

                    const winter = slot.snow_crown and settings.map_detail == 2;
                    const start = edge * (if (winter) @as(f32, 0.92) else 0.84);
                    if (flat >= merge) {
                        level = far_level;
                    } else if (flat > start) {
                        level = slot.card_step[level];

                        if (pass.time < 0 or shared.terrain.current == .forest_race) {
                            coverage = -@max(0.0001, 1 - shared.terrain.smooth(start, merge, flat));
                            task.blends += 1;
                        }
                    } else if (winter and flat > edge * 0.50) {
                        level = slot.card_step[level];
                    }
                }

                if (!assets.mobile and pass.time >= 0 and has_lods and level < distant_level) {
                    const small = slot.size < melt_pixels * gfx.pixelAngle() * @max(flat, 1);
                    const carded = shared.terrain.current == .forest_race and slot.impostor_pixels > 0 and (level == far_level or f.now == far_level);

                    if (small or carded) {
                        f.drawn = shown_frame;
                        f.now = level;
                        f.past = none;
                    } else if (coverage == 1) level = melt(pass, task, f, @intCast(k), level);
                }

                // Blends submit two different meshes. Keep the pair intact.
                if (assets.mobile and coverage >= 0 and reuse_every <= 1 and
                    !pass.frustum.visible(sp, &bound.flat[k], bound.mesh_boxes[level], sway, level >= distant_level and !slot.borrowed_grove, eye)) continue;

                // The existing ridge bands also cover rocks and low roadside props.
                // Test only the selected mesh, after visibility history and fades.
                if (use_ridge and reuse_every <= 1 and coverage >= 0 and level < distant_level) {
                    const box = bound.mesh_boxes[level];
                    const bend_pad = @abs(gfx.sway_boost) * sway * @max(0, box.max.y) * 0.02 + 0.05;
                    const base_y = slot.spots[k].y - eye.y;
                    if (ridge.hidden(.{ .x = sp.center.x - eye.x, .y = base_y, .z = sp.center.z - eye.z }, sp.radius + bend_pad, box.min.y * scale - 0.05, box.max.y * scale + 0.05)) continue;
                }

                out_index[found] = @intCast(k);
                out_level[found] = level;
                out_coverage[found] = coverage;
                task.levels[level] += 1;
                found += 1;
            }
        }

        task.found = found;
    }

    pub const TreeFade = struct { from: f32, to: f32, radius: f32 };

    pub fn treeFade(p: *const Props, k: usize) TreeFade {
        const slot = &p.slots[k];
        const limit = @min(reach(.tree, false) * settings.view_dist, slot.size / (gfx.pixelAngle() * min_pixels));
        const cull = if (slot.chain) @min(limit, @max(keep_near, slot.size / (gfx.pixelAngle() * chain_min_pixels))) else limit;
        const spheres = bounds[k].spheres;

        return .{ .from = cull * (1 - @min(shrink_band, tree_band)), .to = cull, .radius = if (spheres.len > 0) spheres[0].radius / @max(spheres[0].scale, 0.01) else 0 };
    }

    fn planPicks(p: *Props) void {
        pick_task_count = 0;
        pick_kind_count = 0;

        var out: u32 = 0;

        for (&p.slots, 0..) |*slot, i| {
            if (slot.model == null or glassy(i) or bounds[i].spheres.len == 0 or flora.owns(props.info(@fromBackingInt(@intCast(i))))) continue;
            pick_task_starts[pick_kind_count] = pick_task_count;
            pick_kinds[pick_kind_count] = @intCast(i);
            pick_kind_count += 1;
            if (pick_task_count == max_pick_tasks) continue;

            const cells = slot.cells[0..@min(slot.cells.len, max_cells)];
            var first: u32 = 0;
            var weight: u32 = 0;
            var span: u32 = 0;

            for (cells, 0..) |c, ci| {
                weight += c.count;
                span += c.count;

                if (weight < pick_chunk and ci + 1 < cells.len) continue;

                if (pick_task_count == max_pick_tasks) {
                    if (pick_tasks[pick_task_count - 1].kind == i) pick_tasks[pick_task_count - 1].last = @intCast(cells.len);

                    span = 0;

                    break;
                }

                pick_tasks[pick_task_count] = .{ .kind = @intCast(i), .first = first, .last = @intCast(ci + 1), .out = out };
                pick_task_count += 1;
                out += span;
                span = 0;
                weight = 0;
                first = @intCast(ci + 1);
            }

            if (span > 0) {
                pick_tasks[pick_task_count - 1].last = @intCast(cells.len);
            }
        }
        pick_task_starts[pick_kind_count] = pick_task_count;
    }

    fn countPicks() void {
        picked = @splat(0);
        blends = @splat(0);
        haunted = @splat(0);

        for (&level_counts) |*l| l.* = @splat(0);

        for (pick_tasks[0..pick_task_count]) |*task| {
            const i: usize = task.kind;
            picked[i] += task.found;
            blends[i] += task.blends;
            haunted[i] += task.ghosts;

            for (&level_counts[i], task.levels) |*total, part| total.* += part;
        }
    }

    fn stageKind(job: *Staging, index: usize) void {
        const i = pick_kinds[index];
        if (picked[i] == 0) return;

        const bound = &bounds[i];
        const group = &batches[job.group[i]];
        const batch_index = job.batch_index[i];
        var offsets = job.offsets[i];
        var cards = job.cards[i];
        var nearest: [level_count]f32 = @splat(std.math.inf(f32));

        // Read the pick workers' slices in place. Keep the projected depth
        // while the transform is hot. Facing a card only changes its basis.
        for (pick_tasks[pick_task_starts[index]..pick_task_starts[index + 1]]) |*task| {
            const start = task.out;
            const end = start + task.found;
            for (picks.index[start..end], picks.level[start..end], picks.coverage[start..end]) |k, level, coverage| {
                const at = offsets[level];
                offsets[level] += 1;
                const t = bound.flat[k];
                stage[at] = t;
                const depth = job.forward.x * t[12] + job.forward.y * t[13] + job.forward.z * t[14];
                nearest[level] = @min(nearest[level], depth);
                if (level >= distant_level and shared.terrain.current == .forest_race) faceCard(&stage[at], job.eye, bound.spheres[k].card_scale);

                if (coverage == 1) continue;
                if (coverage < 0) {
                    if (cards == 0) continue;
                    cards -= 1;
                    const card = offsets[far_level];
                    offsets[far_level] += 1;
                    stage[card] = t;
                    stage[card][15] = coverage;
                    nearest[far_level] = @min(nearest[far_level], depth);
                    group.list[batch_index[far_level]].fading = true;
                }

                group.list[batch_index[level]].fading = true;
                stage[at][15] = @abs(coverage);
            }

            if (haunted[i] == 0) continue;

            for (task.ghost[0..task.ghosts]) |g| {
                const at = offsets[g.level];

                offsets[g.level] += 1;
                stage[at] = bound.flat[g.index];
                stage[at][15] = g.coverage;
                group.list[batch_index[g.level]].fading = true;

                nearest[g.level] = @min(nearest[g.level], job.forward.x * stage[at][12] + job.forward.y * stage[at][13] + job.forward.z * stage[at][14]);
            }
        }

        // Two depth bands per octave. The upper bit puts cutouts after
        // opaque batches. Equal depths retain the original stream order.
        if (!gpuparts.plain()) {
            for (nearest, 0..) |near, level| {
                if (level_counts[i][level] == 0) continue;
                const z: u32 = @bitCast(@max(near - job.origin, 1.0));
                group.list[batch_index[level]].depth |= z >> 22;
            }
        }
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

        const lean = !assets.mobile and @import("strain.zig").modest;

        if (lean) @import("glproc.zig").plainSampling(true);
        defer if (lean) @import("glproc.zig").plainSampling(false);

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

            r.prepassRange(m, vbo, b.start, b.count, sway, only_cutout, b.fading);
        }

        rlgl.rlEnableBackfaceCulling();
        glColorMask(1, 1, 1, 1);
    }

    fn prepassSolid(p: *Props, r: *gfx.Renderer, list: []const Batch, vbo: c_uint) void {
        rlgl.rlDrawRenderBatchActive();
        glColorMask(0, 0, 0, 0);

        for (list) |b| {
            if (p.cutoutBatch(b)) continue;

            const slot = &p.slots[b.kind];
            const model = slot.model orelse continue;
            const m = levelModel(slot, model, b.level) orelse continue;

            if (slot.taut or modelTris(m) > solid_tris) continue;

            const sway: f32 = switch (props.info(@fromBackingInt(@intCast(b.kind))).group) {
                .tree => 1.0,
                .bush => 0.8,
                .ground => 0.6,
                else => 0,
            };

            r.prepassRange(m, vbo, b.start, if (b.fading) b.opaque_prefix else b.count, sway, false, false);
        }

        glColorMask(1, 1, 1, 1);
    }

    fn drawBatches(p: *Props, r: *gfx.Renderer, list: []const Batch, vbo: c_uint) void {
        const early = prepass_on and r.phase == .main;
        const opaque_first = early and !gpuparts.plain();
        const saved_clock = gfx.clock;

        defer gfx.clock = saved_clock;

        gfx.beginDrawRun();
        defer gfx.endDrawRun();

        if (early) {
            gfx.clock = saved_clock orelse @floatCast(rl.GetTime());
            p.prepass(r, list, vbo, opaque_first);
            if (opaque_first and !assets.mobile) p.prepassSolid(r, list, vbo);
            if (opaque_first) p.drawBatchColors(r, list, vbo, false, .opaque_mesh);
        }

        p.drawBatchColors(r, list, vbo, early, if (opaque_first) .cutout else .all);
    }

    fn drawBatchColors(p: *Props, r: *gfx.Renderer, list: []const Batch, vbo: c_uint, early: bool, filter: gfx.Renderer.PropSurface) void {
        const cable: f32 = if (assets.mobile or r.fx.samples > 2) 0 else -@as(f32, if (r.fx.samples == 2) 0.48 else 0.68) * gfx.pixelAngle() / r.render_scale;
        const audit = if (assets.mobile or filter == .cutout) null else @import("walkcam.zig").stillCapture();
        var last: usize = kind_count;
        var last_sway: f32 = -1;
        var last_layer: f32 = -1;
        var last_material: f32 = -2;

        for (list) |b| {
            const cutout = p.cutoutBatch(b);
            if (filter == .cutout and !cutout) continue;

            const slot = &p.slots[b.kind];
            const model = slot.model orelse continue;
            const info = props.info(@fromBackingInt(@intCast(b.kind)));
            const m = levelModel(slot, model, b.level) orelse continue;

            if (last != b.kind) {
                last = b.kind;
                // Different models often share all three uniforms. The
                // prepass pins wind time across both colour passes.
                const sway: f32 = if (thinCable(info.file)) cable else switch (info.group) {
                    .tree => 1.0,
                    .bush => 0.8,
                    .ground => 0.6,
                    else => 0,
                };
                const layer = layered(info);
                if (gfx.clock == null or sway != last_sway) r.setSway(sway);
                if (slot.kit_material != last_material) r.setMatId(slot.kit_material);
                if (layer != last_layer) r.setLayered(layer);
                last_sway = sway;
                last_material = slot.kit_material;
                last_layer = layer;
            }

            const card = slot.impostor_pixels > 0 and b.level >= far_level;
            const equal = early and cutout;

            if (equal != r.equal_cut) {
                glDepthFunc(if (equal) 0x0202 else 0x0203);
                glDepthMask(@intFromBool(!equal));
                r.equal_cut = equal;
            }

            if (b.opaque_prefix != 0) r.drawPropRange(m, vbo, b.start, b.opaque_prefix, false, filter, false, if (b.opaque_prefix == 1) &stage[b.start] else null);
            const start = b.start + b.opaque_prefix;
            const count = b.count - b.opaque_prefix;
            r.drawPropRange(m, vbo, start, count, info.foliage or slot.leafy or card, filter, b.fading, if (count == 1) &stage[start] else null);
            if (audit) |shot| {
                // Record the submitted LOD and its closest instance on the captured frame only.
                const eye = stage_jobs.eye;
                var nearest: f32 = std.math.inf(f32);
                var at = b.start;
                for (b.start..b.start + b.count) |j| {
                    const t = stage[j];
                    const d = (Vec3{ .x = t[12], .y = t[13], .z = t[14] }).sub(eye);
                    const q = d.dot(d);
                    if (q < nearest) {
                        nearest = q;
                        at = @intCast(j);
                    }
                }
                const t = stage[at];
                std.debug.print("still {d} {s} lod={d} tris={d} instances={d} xyz={d:.3},{d:.3},{d:.3}\n", .{ shot, info.file, b.level, modelTris(m), b.count, t[12], t[13], t[14] });
            }
        }

        if (r.equal_cut) {
            glDepthFunc(0x0203);
            glDepthMask(1);
            r.equal_cut = false;
        }

        r.setMatId(-1);
        r.setLayered(0);
    }

    fn prepareBatches(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3) void {
        reuse_tick +%= 1;
        if (reuse_every > 1 and batches_ready and reuse_tick % reuse_every != 0) return;

        for (&batches) |*group| group.n = 0;
        if (stage.len == 0 or picks.index.len < stage.len or occluders.index.len < stage.len or shown.len < stage.len) return;

        const leap = eye.sub(shown_eye);

        shown_eye = eye;
        shown_frame +%= if (capturing or !assets.mobile and leap.dot(leap) > melt_leap * melt_leap) 16 else 1;

        const clock: f64 = gfx.clock orelse rl.GetTime();

        fade_step = @floatCast(std.math.clamp(clock - fade_clock, 0, 0.1) / fade_time);
        fade_clock = clock;

        const w: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferWidth()));
        const h: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferHeight()));
        seen_cell = Seen.at(eye);

        const hills = bigground.active() or ridgeline.active();

        if (hills) ridgeline.look(eye);

        const view_proj = r.viewProjection();
        occlude.begin(view_proj, eye, w / h);

        const pass = Pass{
            .frustum = DrawFrustum.init(view_proj),
            .p = p,
            .eye = eye,
            .visibility = pvs.fromEye(eye),
            .seen = seen_cell,
            .hills = hills,
            .occluder_reach = if (seen_cell == null) 1e9 else near_occluders,
            .time = if ((bigground.active() or !assets.mobile) and !lod_ref) gfx.clock orelse @floatCast(rl.GetTime()) else -1,
        };
        jobs.each(pick_kind_count, &pass, pickCells);

        for (pick_kinds[0..pick_kind_count]) |i| {
            const base = first_id[i];

            for (occluders.index[base..][0..occluder_count[i]], occluders.level[base..][0..occluder_count[i]]) |k, level| {
                occlude.push(bounds[i].rects[level], &bounds[i].flat[k]);
            }
        }

        occlude.flush();

        const task_pass = TaskPass{ .pass = &pass };

        jobs.each(pick_task_count, &task_pass, pickTask);
        countPicks();

        // Cross-fades use only vacant entries in the existing instance buffer.
        var spare = stage.len;
        for (picked) |count| spare -= count;

        // Both passes use the same frustum and occluders. Upload their transforms together.
        var n: usize = 0;
        melt_count = 0;

        for (pick_kinds[0..pick_kind_count], 0..) |i, job_at| {
            tri_count[i] = 0;
            if (picked[i] == 0) continue;
            const slot = &p.slots[i];
            const model = slot.model.?;
            const group_index = @intFromBool(drawnLate(i));
            const group = &batches[group_index];
            var offsets: [level_count]usize = undefined;
            var batch_index: [level_count]usize = undefined;
            const cards = @min(spare, blends[i]);
            spare -= cards;
            level_counts[i][far_level] += @intCast(cards);

            if (haunted[i] > 0 and haunted[i] <= spare and !assets.mobile) {
                for (pick_tasks[pick_task_starts[job_at]..pick_task_starts[job_at + 1]]) |*task| {
                    for (task.ghost[0..task.ghosts]) |g| {
                        if (melt_count == melt_room or spare == 0) break;

                        melted_props[melt_count] = .{ .kind = @intCast(i), .level = g.level, .index = g.index, .share = @abs(g.coverage), .rising = g.coverage > 0 };
                        melt_count += 1;
                        spare -= 1;
                    }
                }

                haunted[i] = 0;
            } else if (haunted[i] > 0 and haunted[i] <= spare) {
                spare -= haunted[i];

                for (pick_tasks[pick_task_starts[job_at]..pick_task_starts[job_at + 1]]) |*task| {
                    for (task.ghost[0..task.ghosts]) |g| level_counts[i][g.level] += 1;
                }
            } else haunted[i] = 0;

            for (0..level_count) |level| {
                if (level_counts[i][level] == 0) continue;

                const m = levelModel(slot, model, level) orelse continue;
                const count = level_counts[i][level];

                offsets[level] = n;
                batch_index[level] = group.n;
                tri_count[i] += count * modelTris(m);
                group.list[group.n] = .{ .kind = @intCast(i), .level = @intCast(level), .start = @intCast(n), .count = count };
                if (p.cutoutBatch(group.list[group.n])) group.list[group.n].depth = 1 << 10;
                group.n += 1;
                n += count;
            }

            stage_jobs.group[i] = group_index;
            stage_jobs.offsets[i] = offsets;
            stage_jobs.batch_index[i] = batch_index;
            stage_jobs.cards[i] = cards;
        }

        stage_jobs.eye = eye;
        stage_jobs.forward = forward;
        stage_jobs.origin = forward.dot(eye);
        jobs.each(pick_kind_count, &stage_jobs, stageKind);

        for (melted_props[0..melt_count]) |*m| {
            m.at = @intCast(n);
            stage[n] = bounds[m.kind].flat[m.index];
            n += 1;
        }

        batches_ready = true;
        if (n == 0) return;

        if (!gpuparts.plain()) {
            for (&batches) |*group| {
                const list = group.list[0..group.n];
                // A fading neighbour must not force the entire building batch
                // through the coverage shader. Reuse the existing stream.
                if (shared.terrain.current == .forest_race or gfx.combatMap()) {
                    for (list) |*b| {
                        if (b.fading and b.count > 1 and !p.cutoutBatch(b.*)) b.splitOpaque();
                    }
                }

                if (assets.mobile) std.mem.sort(Batch, list, {}, Batch.nearer) else {
                    for (list) |*b| b.arrange(eye);

                    std.mem.sort(Batch, list, {}, Batch.closer);
                }
            }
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
            if (group.n == 0) return;
            return drawBatches(p, r, group.list[0..group.n], stream[stream_frame]);
        }

        for (&p.slots, 0..) |*slot, i| {
            if (shadow) {
                if (i < cast_from) continue;

                if (cast_until) |until| {
                    if (rl.GetTime() > until) {
                        cast_from = i;

                        return;
                    }
                }
            }

            const model = slot.model orelse continue;
            const info = props.info(@fromBackingInt(@intCast(i)));

            if (glassy(i) != glass or (!glass and drawnLate(i) != late) or flora.owns(info)) continue;
            const limit = reach(info.group, shadow) * (if (shadow) @min(settings.view_dist, 1) else settings.view_dist);
            const limit2 = limit * limit;
            var n: usize = 0;

            if (shadow and (info.group == .road or info.group == .ground or tooSmallToCast(i, slot) or streetCable(info.file))) continue;

            for (slot.spots[0..slot.count], 0..) |spot, k| {
                if (glass and world.paneBroken(spot)) continue;
                if (shadow and slot.borrowed_grove and k < bounds[i].spheres.len and bounds[i].spheres[k].decorative) continue;

                const d = spot.sub(eye);
                const flat2 = d.x * d.x + d.z * d.z;

                if (flat2 > limit2) continue;

                if (shadow and bigground.caster_clip != null and k < bounds[i].spheres.len) {
                    // Enclose the loaded instance sphere in a world-space
                    // box. Missing bounds always keep the original draw.
                    const sp = bounds[i].spheres[k];
                    if (bigground.outsideCaster(sp.center, sp.center, sp.radius)) continue;
                }

                if (!shadow and flat2 > 400) {
                    const len = @sqrt(flat2 + d.y * d.y);

                    if (d.dot(forward) < -len * 0.35 - 12) continue;
                }

                slot.visible[n] = slot.all[k];
                n += 1;
            }

            if (n == 0) continue;
            if (shadow and noonCrown(info.file)) slideCasters(slot.visible[0..n], r.sun_dir);
            r.setSway(switch (info.group) {
                .tree => 1.0,
                .bush => 0.8,
                .ground => 0.6,
                else => 0,
            });
            r.setMatId(slot.kit_material);
            // The shadow shader writes solid depth. Keep the inexpensive three-dimensional
            // canopy here so the transparent parts of a card cannot cast rectangular shadows.
            const shadow_model = if (slot.impostor_pixels > 0)
                levelModel(slot, model, 2) orelse levelModel(slot, model, 1) orelse model
            else
                slot.lod orelse model;
            const inner = shadow and !r.coarse and std.mem.startsWith(u8, std.mem.sliceTo(info.file, 0), "frontier/mesa_");

            if (inner) rlgl.rlSetCullFace(rlgl.RL_CULL_FACE_FRONT);

            r.drawInstanced(if (shadow and r.coarse) shadow_model else if (shadow) casterModel(slot, model, r.static_metres) else model, slot.visible[0..n], info.foliage or slot.leafy or glass);

            if (inner) rlgl.rlSetCullFace(rlgl.RL_CULL_FACE_BACK);

            r.setMatId(-1);
        }

        if (shadow and cast_until != null) cast_from = p.slots.len;
    }

    fn casterModel(slot: *const Slot, model: rl.Model, texel: f32) rl.Model {
        if (!assets.mobile or !bigground.active() or slot.leafy or slot.impostor_pixels > 0) return model;

        const scale = slot.size / @max(slot.extent, 0.001);
        var best = model;

        for (slot.steps, slot.step_err) |step, err| {
            if (step == 0 or err * scale > texel * 0.4) break;

            best = step_pool[step - 1];
        }

        return best;
    }

    pub fn castSome(p: *Props, r: *gfx.Renderer, eye: Vec3, forward: Vec3, from: usize, until: f64) ?usize {
        cast_from = from;
        cast_until = until;

        defer {
            cast_from = 0;
            cast_until = null;
        }

        p.drawWhere(r, eye, forward, false, false);

        return if (cast_from >= p.slots.len) null else cast_from;
    }
};

var cast_from: usize = 0;
var cast_until: ?f64 = null;

fn noonCrown(file: []const u8) bool {
    if (shared.terrain.current != .forest or shared.maps.forest.hour != .day) return false;

    return std.mem.eql(u8, file, "forest/birch.glb") or std.mem.eql(u8, file, "forest/maple.glb") or std.mem.eql(u8, file, "forest/oak.glb");
}

fn slideCasters(list: []rl.Matrix, sun: Vec3) void {
    const back = sun.normalize().scale(-2.4);

    for (list) |*m| {
        m.m12 += back.x;
        m.m13 += back.y;
        m.m14 += back.z;
    }
}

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

pub fn warmKinds(p: *const Props, r: *gfx.Renderer) void {
    if (assets.mobile) return;

    for (&p.slots, 0..) |*slot, k| {
        const model = slot.model orelse continue;
        const info = props.info(@fromBackingInt(@intCast(k)));
        const rigid = switch (info.group) {
            .tree, .bush, .ground => false,
            else => true,
        };

        for ([_]usize{ 0, far_level, distant_level }) |level| {
            const m = levelModel(slot, model, level) orelse continue;

            for (0..@intCast(m.meshCount)) |i| r.warmKind(m.materials[@intCast(m.meshMaterial[i])], rigid, layered(info) == 0);
        }
    }
}

fn layered(info: props.Info) f32 {
    const d = shared.maps.current() orelse return 0;

    if (!d.layers) return 0;

    if (info.foliage) return 4;
    if (kitAtlas(info) == .cargo_steel) return if (info.group == .building) 1 + gfx.sheet_layer else 2 + gfx.sheet_layer;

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

// A material can be shared by multiple meshes. Only bypass the layer
// lookup when every one of their vertex colors has unit alpha. Missing
// colors keep the original path, including its fallback attributes.
fn markUnlayered(model: rl.Model) void {
    const mats = model.materials[0..@intCast(model.materialCount)];
    for (mats) |*mat| mat.params[gfx.unlayered_material_param] = 1;
    for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
        const flag = &mats[@intCast(model.meshMaterial[i])].params[gfx.unlayered_material_param];
        if (flag.* == 0) continue;
        if (part.colors == null) {
            flag.* = 0;
            continue;
        }
        for (0..@as(usize, @intCast(part.vertexCount))) |v| {
            if (part.colors[v * 4 + 3] >= @import("finish.zig").lowest_alpha) continue;
            flag.* = 0;
            break;
        }
    }
}

fn noonPines(model: rl.Model, file: []const u8) void {
    const amber = std.mem.indexOf(u8, file, "scotch") != null;
    const shade: rl.Color = if (assets.mobile or !shared.maps.forest_race.noon) (if (amber) .{ .r = 98, .g = 110, .b = 62, .a = 255 } else .{ .r = 92, .g = 110, .b = 66, .a = 255 }) else if (amber) .{ .r = 124, .g = 172, .b = 56, .a = 255 } else .{ .r = 104, .g = 172, .b = 64, .a = 255 };
    const part = model.meshes[0];
    const n: usize = @intCast(part.vertexCount);

    const bark = rl.Color{ .r = 138, .g = 118, .b = 102, .a = 255 };

    if (model.materialCount != 2 or n < 150 or part.colors == null or part.texcoords == null) {
        if (model.materialCount == 2 and part.colors != null) return noonCards(part, shade);
        if (model.materialCount == 3) model.materials[1].maps[0].color = bark;
        model.materials[@intCast(model.materialCount - 1)].maps[0].color = shade;
        return;
    }

    for (0..n) |v| {
        const c = part.colors[v * 4 ..];
        const wood = part.texcoords[v * 2 + 1] > 0.8;
        const paint = if (wood) bark else shade;

        for (c[0..3], [3]u8{ paint.r, paint.g, paint.b }) |*channel, k| {
            const value = @as(f32, @floatFromInt(channel.*)) / 255;
            const deep = if (wood) value else @min(1, std.math.pow(f32, value, 2.5) * 1.42);

            channel.* = @intFromFloat(deep * @as(f32, @floatFromInt(k)));
        }
    }

    rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
}

fn noonCards(part: rl.Mesh, shade: rl.Color) void {
    const n: usize = @intCast(part.vertexCount);
    var low: f32 = std.math.floatMax(f32);
    var high: f32 = -std.math.floatMax(f32);

    for (0..n) |v| {
        low = @min(low, part.vertices[v * 3 + 1]);
        high = @max(high, part.vertices[v * 3 + 1]);
    }

    for (0..n) |v| {
        const rise = @min(1, (part.vertices[v * 3 + 1] - low) / @max(0.01, (high - low) * 0.6));
        const c = part.colors[v * 4 ..];

        for (c[0..3], [3]u8{ shade.r, shade.g, shade.b }, [3]f32{ 150, 134, 118 }) |*channel, leaf, trunk| {
            const k = trunk + (@as(f32, @floatFromInt(leaf)) - trunk) * rise;
            channel.* = @intFromFloat(@as(f32, @floatFromInt(channel.*)) * k / 255);
        }
    }

    rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
}

fn chill(model: rl.Model, tone: [3]f32) void {
    if (model.meshCount < 2) {
        const c = &model.materials[@intCast(model.meshMaterial[0])].maps[0].color;

        c.r = @intFromFloat(@min(255, @as(f32, @floatFromInt(c.r)) * tone[0]));
        c.g = @intFromFloat(@min(255, @as(f32, @floatFromInt(c.g)) * tone[1] * 1.02));
        c.b = @intFromFloat(@min(255, @as(f32, @floatFromInt(c.b)) * tone[2] * 0.93));

        return;
    }

    for (0..@intCast(model.meshCount)) |m| {
        const part = model.meshes[m];
        const n: usize = @intCast(part.vertexCount);

        if (model.meshMaterial[m] != model.materialCount - 1 or part.colors == null) continue;

        for (0..n) |v| {
            const c = part.colors[v * 4 ..][0..3];
            const least: f32 = @floatFromInt(@min(c[0], c[1], c[2]));
            const most: f32 = @floatFromInt(@max(c[0], c[1], c[2], 1));
            const green = std.math.clamp((0.9 - least / most) / 0.22, 0, 1);

            for (c, tone, [3]f32{ 0.84, 0.95, 1.08 }) |*channel, needle, frost| {
                channel.* = @intFromFloat(@min(255, @as(f32, @floatFromInt(channel.*)) * std.math.lerp(frost, needle, green)));
            }
        }

        rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
    }
}

fn dapple(model: rl.Model, file: []const u8) void {
    if (shared.maps.battle.current().?.look.needles) |tone| return chill(model, tone);
    if (model.materialCount < 2) return;

    const bare: f32 = if (std.mem.startsWith(u8, file, "forest/oak")) 2.7 else 0;
    const fresh: [3]f32 = if (std.mem.startsWith(u8, file, "islands/pine")) .{ 2.3, 1.95, 1.6 } else if (std.mem.startsWith(u8, file, "islands/cypress")) .{ 2.1, 1.9, 1.6 } else if (std.mem.startsWith(u8, file, "islands/olive")) .{ 0.62, 0.70, 0.58 } else if (bare > 0) .{ 0.88, 0.94, 0.90 } else .{ 1, 1, 1 };

    for (0..@intCast(model.meshCount)) |m| {
        const part = model.meshes[m];
        const n: usize = @intCast(part.vertexCount);

        if (model.meshMaterial[m] != model.materialCount - 1 or part.colors == null or part.indices == null) continue;

        const card = std.heap.page_allocator.alloc(u16, n) catch return;
        defer std.heap.page_allocator.free(card);

        for (card, 0..) |*c, v| c.* = @intCast(v);

        for (0..4) |_| {
            for (0..@intCast(part.triangleCount)) |t| {
                const k = part.indices[t * 3 ..][0..3];
                const least = @min(card[k[0]], card[k[1]], card[k[2]]);

                for (k) |v| card[v] = least;
            }
        }

        const box = rl.GetMeshBoundingBox(part);
        const tall = @max(0.01, box.max.y - box.min.y);

        for (0..n) |v| {
            const at = part.vertices[v * 3 ..][0..3];
            const roll = @as(f32, @floatFromInt((@as(u32, card[v]) *% 0x9e3779b1) >> 22)) / 1023;
            const rise = (at[1] - box.min.y) / tall;
            const tip = @as(f32, @floatFromInt((@as(u32, @intCast(v)) *% 0x85ebca77) >> 22)) / 1023;
            const thin = std.math.clamp(1.25 - rise * 1.5, 0, 1) * roll;
            const k = 0.82 + 0.5 * roll * roll + 0.2 * tip + 0.25 * thin;

            for (part.colors[v * 4 ..][0..3], [3]f32{ 0.22, 0.16, -0.1 }, if (bare > 0 and part.triangleCount <= 32) [3]f32{ 0.95, 0.93, 0.74 } else fresh) |*channel, warm, lift| {
                channel.* = @intFromFloat(@min(255, @as(f32, @floatFromInt(channel.*)) * k * lift * (1 + warm * thin)));
            }
        }

        rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);

        if (bare == 0 or part.triangleCount <= 32) continue;

        for (0..n) |v| {
            const lead = card[v];

            if (part.vertices[v * 3 + 1] < bare) part.vertices[@as(usize, lead) * 3 + 1] = -1;
        }

        for (0..n) |v| {
            const lead = @as(usize, card[v]) * 3;

            if (part.vertices[lead + 1] < 0) @memcpy(part.vertices[v * 3 ..][0..3], &[3]f32{ part.vertices[lead], -1, part.vertices[lead + 2] });
        }

        rl.UpdateMeshBuffer(part, 0, part.vertices, @intCast(n * 12), 0);
    }
}

fn weatheredRoofs(model: rl.Model) void {
    for (model.meshes[0..@intCast(model.meshCount)]) |part| {
        if (part.colors == null or part.texcoords == null) continue;

        const n: usize = @intCast(part.vertexCount);
        var changed = false;

        for (0..n) |v| {
            const at = [2]f32{ part.texcoords[v * 2], part.texcoords[v * 2 + 1] };
            if (at[0] < 0.5 or at[1] < 0.3125 or at[1] > 0.5) continue;

            const c = part.colors[v * 4 ..];
            c[0] = @intFromFloat(@as(f32, @floatFromInt(c[0])) * 0.52);
            c[1] = @intFromFloat(@as(f32, @floatFromInt(c[1])) * 0.415);
            c[2] = @intFromFloat(@as(f32, @floatFromInt(c[2])) * 0.445);
            changed = true;
        }

        if (changed) rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
    }
}

fn noonTimber(model: rl.Model, crossing: bool) void {
    const Wash = struct { box: [4]f32, scale: [3]f32 };
    const washes = [_]Wash{
        .{ .box = .{ 0.5, 0, 1, 0.3125 }, .scale = .{ 0.42, 0.5, 0.66 } },
        .{ .box = .{ 0, 0, 0.25, 0.25 }, .scale = .{ 0.84, 0.75, 0.46 } },
        .{ .box = .{ 0.5, 0.3125, 1, 0.5 }, .scale = .{ 1, 0.8, 0.9 } },
        .{ .box = .{ 0, 0.25, 0.25, 0.375 }, .scale = .{ 0.58, 0.58, 0.38 } },
        .{ .box = .{ 0.75, 0.8125, 1, 1 }, .scale = .{ 0.76, 0.62, 0.36 } },
        .{ .box = .{ 0.25, 0, 0.5, 0.25 }, .scale = if (crossing) .{ 1.25, 1.0, 0.7 } else .{ 1.6, 0.86, 0.24 } },
    };

    for (model.meshes[0..@intCast(model.meshCount)]) |part| {
        if (part.colors == null or part.texcoords == null) continue;

        const n: usize = @intCast(part.vertexCount);
        var changed = false;

        for (0..n) |v| {
            const at = [2]f32{ part.texcoords[v * 2], part.texcoords[v * 2 + 1] };

            for (washes) |wash| {
                if (at[0] < wash.box[0] or at[1] < wash.box[1] or at[0] > wash.box[2] or at[1] > wash.box[3]) continue;

                for (part.colors[v * 4 ..][0..3], wash.scale) |*channel, k| channel.* = @intFromFloat(@min(255, @as(f32, @floatFromInt(channel.*)) * k));
                changed = true;

                break;
            }
        }

        if (changed) rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
    }
}

fn paleBark(model: rl.Model) void {
    for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
        if (part.colors == null or model.meshMaterial[i] == model.materialCount - 1) continue;

        const n: usize = @intCast(part.vertexCount);

        for (0..n) |v| {
            for (part.colors[v * 4 ..][0..3]) |*channel| channel.* += (255 - channel.*) / 2;
        }

        rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
    }
}

fn basaltStone(model: rl.Model, file: []const u8) void {
    if (shared.terrain.current != .battle_volcano) return;

    const pale = std.mem.eql(u8, file, "islands/rock.glb") or std.mem.eql(u8, file, "islands/outcrop.glb");

    if (!pale and !std.mem.eql(u8, file, "forest/boulder.glb")) return;

    const shade: rl.Color = if (pale) .{ .r = 60, .g = 62, .b = 72, .a = 255 } else .{ .r = 104, .g = 102, .b = 110, .a = 255 };

    for (model.materials[0..@intCast(model.materialCount)]) |*material| material.maps[0].color = shade;
}

fn evenPaint() bool {
    return switch (shared.terrain.current) {
        .alpine, .forest, .desert => true,
        else => false,
    };
}

fn paintedWash(info: props.Info, leafy: bool) [3]u8 {
    const wild = leafy or info.group == .tree or info.group == .bush;
    const growing = (info.group == .tree or info.group == .bush) and !namedModel(info.file, &.{ "islands/bougain.glb", "islands/cypress.glb" });

    if (shared.terrain.current == .forest and std.mem.startsWith(u8, info.file, "forest/maple")) return .{ 90, 102, 92 };

    return switch (shared.terrain.current) {
        .forest => if (namedModel(info.file, &.{"forest/dead.glb"})) .{ 150, 146, 142 } else if (namedModel(info.file, &.{"forest/oak.glb"})) .{ 68, 84, 82 } else if (wild) .{ 82, 94, 88 } else if (std.mem.startsWith(u8, info.file, "forest/walltent")) .{ 150, 156, 164 } else if (namedModel(info.file, &.{ "forest/fallen.glb", "forest/logpile.glb", "forest/roots.glb", "forest/stump.glb", "forest/cordwood.glb", "forest/firewood.glb" })) .{ 190, 186, 176 } else if (info.group == .rock) .{ 138, 146, 156 } else if (namedModel(info.file, &.{ "forest/dock.glb", "forest/bridge.glb" })) .{ 134, 132, 131 } else if (namedModel(info.file, &.{"forest/bench.glb"})) .{ 170, 164, 158 } else .{ 204, 198, 190 },
        .forest_race => if (info.group == .bush) (if (!assets.mobile and shared.maps.forest_race.noon) .{ 96, 120, 62 } else .{ 88, 104, 78 }) else if (wild) (if (assets.mobile) .{ 108, 120, 96 } else if (shared.maps.forest_race.noon) .{ 96, 116, 62 } else .{ 95, 104, 84 }) else if (!assets.mobile and info.group == .street) .{ 238, 232, 222 } else .{ 196, 192, 186 },
        .desert => if (std.mem.indexOf(u8, info.file, "mesa") != null or std.mem.indexOf(u8, info.file, "house_") != null) .{ 200, 208, 218 } else .{ 206, 206, 208 },
        .desert_race => if (assets.mobile or !leafy) .{ 186, 184, 184 } else if (info.group == .tree) .{ 158, 148, 146 } else if (info.group == .bush) .{ 236, 204, 148 } else .{ 190, 189, 183 },
        .battle_volcano => if (namedModel(info.file, &.{ "volcano/crust_a.glb", "volcano/crust_b.glb" })) .{ 128, 134, 142 } else if (namedModel(info.file, &.{ "volcano/columns_a.glb", "volcano/columns_b.glb" })) .{ 157, 159, 166 } else if (namedModel(info.file, &.{ "volcano/stack_a.glb", "volcano/stack_b.glb" })) .{ 154, 153, 158 } else if (namedModel(info.file, &.{ "volcano/flow_a.glb", "volcano/flow_b.glb" })) .{ 146, 153, 162 } else if (namedModel(info.file, &.{"volcano/steps.glb"})) .{ 190, 190, 194 } else if (namedModel(info.file, &.{"islands/rock.glb"})) .{ 94, 93, 99 } else if (namedModel(info.file, &.{"islands/outcrop.glb"})) .{ 122, 121, 128 } else if (namedModel(info.file, &.{"forest/boulder.glb"})) .{ 98, 94, 102 } else if (growing) .{ 192, 184, 172 } else .{ 250, 246, 240 },
        .islands => if (namedModel(info.file, &.{"islands/olive.glb"})) .{ 214, 202, 208 } else if (namedModel(info.file, &.{"islands/cypress.glb"})) .{ 158, 164, 166 } else if (namedModel(info.file, &.{ "islands/bush.glb", "islands/rbush.glb", "islands/shrub.glb" })) .{ 186, 168, 166 } else if (growing) .{ 204, 210, 206 } else if (namedModel(info.file, &.{ "islands/quay.glb", "islands/block.glb" })) .{ 212, 209, 213 } else if (namedModel(info.file, &.{ "islands/steps.glb", "islands/rampart.glb" })) .{ 204, 206, 216 } else if (namedModel(info.file, &.{ "islands/swall.glb", "islands/gwall.glb", "islands/stair.glb", "islands/sblock.glb", "islands/qface.glb" })) .{ 220, 214, 214 } else .{ 246, 243, 239 },
        .alpine => if (wild) .{ 236, 234, 230 } else .{ 244, 243, 243 },
        .construction => if (std.mem.startsWith(u8, info.file, "construction/box_blue")) .{ 146, 168, 188 } else if (std.mem.startsWith(u8, info.file, "construction/box_")) .{ 200, 196, 196 } else if (std.mem.startsWith(u8, info.file, "construction/stone_")) .{ 216, 212, 206 } else if (namedModel(info.file, &.{"construction/spoil.glb"})) .{ 178, 196, 214 } else if (namedModel(info.file, &.{"construction/sand.glb"})) .{ 186, 206, 236 } else if (namedModel(info.file, &.{"construction/hoarding.glb"})) .{ 214, 212, 208 } else if (namedModel(info.file, &.{"construction/roofpour.glb"})) .{ 192, 190, 187 } else .{ 226, 226, 230 },
        .japan => .{ 214, 214, 207 },
        .battle_island => if (info.group == .rock) .{ 186, 176, 164 } else if (growing) .{ 200, 206, 202 } else .{ 250, 246, 240 },
        else => if (growing and bigground.active()) .{ 200, 206, 202 } else .{ 250, 246, 240 },
    };
}

const WindowChart = struct {
    x0: f32,
    y0: f32,
    x1: f32,
    y1: f32,

    fn contains(chart: WindowChart, u: f32, v: f32) bool {
        const x = u * 2048;
        const y = v * 2048;
        return x >= chart.x0 and y >= chart.y0 and x < chart.x1 and y < chart.y1;
    }
};

fn alpineWindowChart(model: rl.Model, file: []const u8) ?WindowChart {
    if (assets.mobile or shared.terrain.current != .alpine or model.materialCount < 2) return null;
    const texture = model.materials[1].maps[0].texture;
    if (texture.width != 2048 or texture.height != 2048) return null;

    if (std.mem.eql(u8, file, "alpine/barn.glb")) return .{ .x0 = 1684, .y0 = 1304, .x1 = 2044, .y1 = 1504 };
    if (std.mem.eql(u8, file, "alpine/cabin.glb")) return .{ .x0 = 1260, .y0 = 1300, .x1 = 1800, .y1 = 1500 };
    if (std.mem.eql(u8, file, "alpine/chalet.glb")) return .{ .x0 = 1024, .y0 = 1694, .x1 = 1718, .y1 = 2046 };
    if (std.mem.eql(u8, file, "alpine/logcabin.glb")) return .{ .x0 = 1708, .y0 = 1056, .x1 = 1948, .y1 = 1536 };
    if (std.mem.eql(u8, file, "alpine/refuge.glb")) return .{ .x0 = 1600, .y0 = 915, .x1 = 2000, .y1 = 1135 };
    return null;
}

fn markAlpineWindows(model: rl.Model, chart: WindowChart) void {
    for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
        if (model.meshMaterial[i] != 1 or part.colors == null or part.texcoords == null or part.indices == null) continue;
        var changed = false;
        for (0..@as(usize, @intCast(part.triangleCount))) |t| {
            const tri = part.indices[t * 3 ..][0..3];
            for (tri) |idx| {
                const k = @as(usize, idx) * 2;
                if (chart.contains(part.texcoords[k], part.texcoords[k + 1])) break;
            } else continue;
            for (tri) |idx| part.colors[@as(usize, idx) * 4 + 3] = @import("finish.zig").alpha(.glass);
            changed = true;
        }
        if (changed) rl.UpdateMeshBuffer(part, 3, part.colors, part.vertexCount * 4, 0);
    }
}

fn strawLight(model: rl.Model) void {
    for (model.materials[1..@intCast(model.materialCount)]) |*material| {
        const c = &material.maps[0].color;

        c.r = @intCast(@min(255, @as(u16, c.r) * 117 / 100));
        c.g = @intCast(@min(255, @as(u16, c.g) * 112 / 100));
        c.b = @intCast(@min(255, @as(u16, c.b) * 103 / 100));
    }

    for (model.meshes[0..@intCast(model.meshCount)]) |part| {
        if (part.vertices == null or part.colors == null or part.vboId == null) continue;

        const n: usize = @intCast(part.vertexCount);
        var top: f32 = 0.04;

        for (0..n) |i| top = @max(top, part.vertices[i * 3 + 1]);

        for (0..n) |i| {
            const pos = part.vertices[i * 3 ..][0..3];
            const c = part.colors[i * 4 ..][0..3];
            const sunward = @sin(pos[0] * 13 + pos[2] * 18);
            const rise = std.math.clamp(pos[1] / top * (1.65 + 0.39 * sunward), 0, 1);
            const tips = rise * rise;
            const tint_rgb = [3]f32{ 0.61 + 0.39 * rise, 0.70 + 0.30 * rise, 0.73 + 0.27 * tips };

            for (c, tint_rgb) |*channel, factor| channel.* = @intFromFloat(@as(f32, @floatFromInt(channel.*)) * factor);
        }

        rl.UpdateMeshBuffer(part, 3, part.colors, @intCast(n * 4), 0);
    }
}

fn steelFittings(file: []const u8) bool {
    const prefix = "construction/";
    if (!std.mem.startsWith(u8, file, prefix)) return false;

    return namedModel(file[prefix.len..], &.{
        "box_blue.glb", "box_green.glb", "box_red.glb",  "cabins.glb",    "crane.glb",
        "drums.glb",    "fence.glb",     "frame.glb",    "framebay.glb",  "genset.glb",
        "ibc.glb",      "lamp.glb",      "lights.glb",   "mixer.glb",     "pedbar.glb",
        "pilewall.glb", "rebar.glb",     "scaffold.glb", "scafstack.glb", "silo.glb",
        "skip.glb",     "tplate.glb",    "tubes.glb",
    });
}

fn treeColour(model: rl.Model, file: []const u8) void {
    const noon_conifer = !assets.mobile and shared.terrain.current == .forest_race and shared.maps.forest_race.noon and
        namedModel(file, &.{ "forest_race_road/fir.glb", "forest_race_road/scotch.glb", "forest_race_road/stand.glb" });
    if (noon_conifer and model.materialCount >= 2) {
        if (model.materialCount == 3) model.materials[1].maps[0].color = .{ .r = 138, .g = 122, .b = 106, .a = 255 };
        const needles = &model.materials[@intCast(model.materialCount - 1)].maps[0];
        needles.color = if (std.mem.endsWith(u8, file, "/scotch.glb"))
            .{ .r = 108, .g = 103, .b = 83, .a = 255 }
        else
            .{ .r = 101, .g = 102, .b = 89, .a = 255 };
        if (needles.texture.mipmaps > 1) rlgl.rlTextureParameters(needles.texture.id, rlgl.RL_TEXTURE_MIPMAP_BIAS_RATIO, if (model.materialCount == 2) 22 else 38);
    }
    if (assets.mobile or model.materialCount != 3 or !namedModel(file, &.{
        "forest/oak.glb",           "forest/birch.glb",            "forest/maple.glb",
        "forest/pine.glb",          "forest/young.glb",            "forest/pines.glb",
        "forest_race_road/fir.glb", "forest_race_road/scotch.glb", "forest_race_road/stand.glb",
        "islands/pine.glb",         "islands/cypress.glb",         "islands/olive.glb",
        "islands/lemon.glb",        "alpine/spruce.glb",           "alpine/larch.glb",
        "alpine/pine.glb",
    })) return;

    const winter = std.mem.startsWith(u8, file, "alpine/");
    const woods = shared.terrain.current == .forest and std.mem.startsWith(u8, file, "forest/");
    const peak: [3]f32 = if (woods) .{ 1.06, 1.06, 0.98 } else if (noon_conifer) .{ 1.08, 1.08, 1.06 } else if (winter) .{ 1.06, 1.05, 1.04 } else .{ 1.18, 1.13, 1.08 };
    const inner: [3]f32 = if (woods) .{ 0.26, 0.33, 0.34 } else if (noon_conifer) .{ 0.84, 0.89, 0.91 } else if (winter) .{ 0.90, 0.93, 0.97 } else .{ 0.78, 0.84, 0.96 };
    const leaf = &model.materials[2].maps[0].color;

    inline for (.{ "r", "g", "b" }, peak) |field, gain| {
        const c = &@field(leaf.*, field);
        c.* = @intFromFloat(@min(255, @as(f32, @floatFromInt(c.*)) * gain + 0.5));
    }

    for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
        if (part.colors == null or part.vertexCount <= 0) continue;
        const count: usize = @intCast(part.vertexCount);

        if (model.meshMaterial[i] == 1) {
            for (0..count) |v| part.colors[v * 4 + 3] = 251;
        } else if (model.meshMaterial[i] == 2) {
            const box = rl.GetMeshBoundingBox(part);
            const sx = 2 / @max(0.01, box.max.x - box.min.x);
            const sz = 2 / @max(0.01, box.max.z - box.min.z);
            const sy = 1 / @max(0.01, box.max.y - box.min.y);

            for (0..count) |v| {
                const at = part.vertices[v * 3 ..][0..3];
                const x = (at[0] - box.min.x) * sx - 1;
                const z = (at[2] - box.min.z) * sz - 1;
                const h = (at[1] - box.min.y) * sy;
                const open = if (woods) std.math.clamp((x * x + z * z) * 0.72 + h * h * 0.62 - 0.10, 0, 1) else @min(1, (x * x + z * z) * 1.14 + h * h * 0.98);

                for (part.colors[v * 4 ..][0..3], inner, peak) |*channel, shade, gain| {
                    const k = std.math.lerp(shade / gain, 1, open);
                    const value = @as(f32, @floatFromInt(channel.*)) / 255;
                    const deep = if (woods) @min(1, std.math.pow(f32, value, 1.9) * 1.22) else value;

                    channel.* = @intFromFloat(deep * 255 * k + 0.5);
                }
            }
        } else continue;

        rl.UpdateMeshBuffer(part, 3, part.colors, part.vertexCount * 4, 0);
    }
}

fn desertScrub(model: rl.Model, file: []const u8) void {
    if (assets.mobile or (shared.terrain.current != .desert and shared.terrain.current != .desert_race)) return;

    const sage = std.mem.startsWith(u8, file, "undergrowth/sage_");
    const rabbit = std.mem.startsWith(u8, file, "undergrowth/rabbit_") or std.mem.eql(u8, file, "frontier/shrub.glb");
    const thorn = std.mem.startsWith(u8, file, "undergrowth/thorn_");
    const spray = namedModel(file, &.{ "frontier/sage.glb", "desert_race_road/sage_b.glb" });
    if (!sage and !rabbit and !thorn and !spray) return;

    const tip: [3]u8 = if (sage) .{ 238, 213, 219 } else if (rabbit) .{ 223, 202, 212 } else if (thorn) .{ 214, 198, 201 } else .{ 204, 198, 229 };
    const last: usize = @intCast(model.materialCount - 1);

    if (last > 1) model.materials[1].maps[0].color = .{ .r = 212, .g = 190, .b = 172, .a = 255 };
    model.materials[last].maps[0].color = .{ .r = tip[0], .g = tip[1], .b = tip[2], .a = 255 };
}

fn tint(model: rl.Model, info: props.Info, leafy: bool, painted: bool) void {
    const race_mesa = !assets.mobile and shared.terrain.current == .desert_race and std.mem.startsWith(u8, info.file, "desert_race_road/mesa_");

    if (painted and paintedModel(model)) {
        if (!assets.mobile and !leafy) @import("finish.zig").assignPainted(model, info.file);
        if (alpineWindowChart(model, info.file)) |chart| markAlpineWindows(model, chart);
        if (undergrowth.tint(model, info)) {
            desertScrub(model, info.file);
            return;
        }
        const wash = paintedWash(info, leafy);
        const frontier = shared.terrain.current == .desert;
        const facade = frontier and (std.mem.startsWith(u8, info.file, "frontier/house_") or namedModel(info.file, &.{ "frontier/casement.glb", "frontier/pane.glb", "frontier/portal.glb", "frontier/cornice.glb" }));
        const sandstone = frontier and (std.mem.startsWith(u8, info.file, "frontier/rock_") or namedModel(info.file, &.{ "frontier/boulder.glb", "frontier/cairn.glb", "frontier/pillar.glb" }));
        const surface: u8 = if (assets.mobile or leafy) 255 else if (steelFittings(info.file)) 248 else if (namedModel(info.file, &.{ "construction/tower.glb", "construction/tower2.glb" })) 249 else if (shared.terrain.current == .desert_race and (info.group == .rock or race_mesa)) 250 else if (frontier and std.mem.indexOf(u8, info.file, "mesa") != null) 253 else if (sandstone) 254 else if (facade) 251 else 252;

        const last: usize = @intCast(model.materialCount - 1);
        const barked = info.group == .tree and last > 1 and wash[1] > @as(u16, wash[0]) + 6;
        const grey: u8 = @intCast(@min(250, (@as(u32, wash[0]) + wash[1] + wash[2]) * @as(u32, if (shared.terrain.current == .forest) 44 else 45) / 100));

        for (model.materials[1..@intCast(model.materialCount)], 1..) |*material, i| {
            const c: [3]u8 = if (barked and i != last) (if (shared.terrain.current == .forest) .{ grey, grey, grey } else .{ grey, grey - grey / 14, grey - grey / 8 }) else wash;

            material.maps[0].color = .{ .r = c[0], .g = c[1], .b = c[2], .a = surface };
        }

        if (!assets.mobile and namedModel(info.file, &.{ "frontier/straw.glb", "desert_race_road/straw.glb" })) strawLight(model);

        if (leafy and info.group == .bush) desertScrub(model, info.file);
        if (leafy) treeColour(model, info.file);
        return;
    }

    const forest_noon = shared.terrain.current == .forest and shared.maps.forest.hour == .day;
    if (shared.terrain.current == .forest_race and std.mem.startsWith(u8, info.file, "forest/") and info.group != .tree) weatheredRoofs(model);
    if (forest_noon and !leafy and kitAtlas(info) == .forest_camp) noonTimber(model, std.mem.startsWith(u8, info.file, "forest/bridge") or std.mem.startsWith(u8, info.file, "forest/dock"));
    if (forest_noon and std.mem.startsWith(u8, info.file, "forest/birch") and model.materialCount > 1) paleBark(model);
    if (!leafy and kitAtlas(info) != null) @import("finish.zig").assign(model, info.file);
    if (assets.mobile) markUnlayered(model);

    const file = info.file;

    if (leafCards(file)) {
        plantMaterials(model);
    } else if (kitAtlas(info)) |atlas| {
        if (islandClimber(file)) climberMaterials(model) else if (!leafy or atlas == .frontier_bend_brush) atlasMaterial(model, atlas);
    }
    if (std.mem.eql(u8, file, "forest/maple.glb") and model.materialCount > 2) model.materials[1].maps[0].color = .{ .r = 232, .g = 194, .b = 156, .a = 255 };
    basaltStone(model, file);
    if (tieredMap()) @import("stonedetail.zig").surface(model, file);

    const frontier_mesa = std.mem.startsWith(u8, file, "frontier/mesa_");

    if (shared.terrain.current == .desert and (frontier_mesa or std.mem.startsWith(u8, file, "frontier/house_"))) {
        const shed = std.mem.startsWith(u8, file, "frontier/house_8") or std.mem.startsWith(u8, file, "frontier/house_10") or std.mem.startsWith(u8, file, "frontier/house_11");
        const shade: [3]u8 = if (frontier_mesa) shared.maps.desert.mesa_shade else @splat(if (shed) shared.maps.desert.shed_shade else shared.maps.desert.house_shade);

        for (model.materials[0..@intCast(model.materialCount)]) |*material| material.maps[0].color = .{ .r = shade[0], .g = shade[1], .b = shade[2], .a = 255 };
    }
    if (forest_noon and std.mem.startsWith(u8, file, "forest/dock")) {
        for (model.materials[0..@intCast(model.materialCount)]) |*material| material.maps[0].color = .{ .r = 150, .g = 166, .b = 190, .a = 255 };
    }
    if (forest_noon and std.mem.startsWith(u8, file, "forest/maple")) model.materials[@intCast(model.materialCount - 1)].maps[0].color = .{ .r = 118, .g = 112, .b = 92, .a = 255 };
    if (leafy and shared.terrain.current == .forest and std.mem.startsWith(u8, file, "forest/") and std.mem.indexOf(u8, file, "maple") == null)
        model.materials[@intCast(model.materialCount - 1)].maps[0].color = if (forest_noon and info.group == .bush) .{ .r = 92, .g = 118, .b = 70, .a = 255 } else if (info.group == .bush) .{ .r = 158, .g = 196, .b = 178, .a = 255 } else if (forest_noon and std.mem.indexOf(u8, file, "birch") != null) .{ .r = 88, .g = 106, .b = 42, .a = 255 } else if (forest_noon and std.mem.indexOf(u8, file, "pine") != null) if (std.mem.indexOf(u8, file, "pines") != null) .{ .r = 104, .g = 122, .b = 82, .a = 255 } else .{ .r = 98, .g = 117, .b = 74, .a = 255 } else if (std.mem.indexOf(u8, file, "pine") != null) .{ .r = 158, .g = 190, .b = 196, .a = 255 } else if (shared.maps.forest.hour == .dusk) .{ .r = 206, .g = 206, .b = 152, .a = 255 } else if (forest_noon) .{ .r = 126, .g = 146, .b = 104, .a = 255 } else .{ .r = 178, .g = 210, .b = 180, .a = 255 };
    if (shared.maps.battle.current()) |battle| if (info.group == .tree or info.group == .bush and battle.look.needles != null) dapple(model, file);
    if (shared.terrain.current == .forest_race and (shared.maps.forest_race.noon or !assets.mobile and shared.maps.desert.rain) and info.group == .tree) noonPines(model, file);
    if (shared.terrain.current == .forest_race and shared.maps.forest_race.noon and std.mem.eql(u8, file, "forest_race_road/scrub.glb")) {
        for (model.materials[0..@intCast(model.materialCount)]) |*material| material.maps[0].color = if (assets.mobile) .{ .r = 116, .g = 138, .b = 93, .a = 255 } else .{ .r = 176, .g = 190, .b = 122, .a = 255 };
    }
    // The sage and straw LOD lists both declare foliage. Tint the cards
    // before the foliage return, including the distant sage clusters.
    if (shared.terrain.current == .desert_race and shared.maps.forest_race.noon and (std.mem.startsWith(u8, file, "desert_race_road/sage") or std.mem.startsWith(u8, file, "desert_race_road/straw"))) {
        const wash: [3]u8 = if (info.group == .ground) .{ 191, 174, 152 } else if (assets.mobile) .{ 193, 230, 226 } else .{ 217, 218, 207 };
        for (model.materials[0..@intCast(model.materialCount)]) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * wash[0] / 255);
            c.g = @intCast(@as(u16, c.g) * wash[1] / 255);
            c.b = @intCast(@as(u16, c.b) * wash[2] / 255);
        }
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
        const photographed = std.mem.indexOf(u8, file, "bedrock") != null or std.mem.indexOf(u8, file, "debris") != null;
        const oxide: [3]u8 = if (photographed and shared.maps.forest_race.noon) .{ 244, 226, 206 } else if (shared.maps.forest_race.dusk) .{ 255, 224, 178 } else if (!shared.maps.forest_race.noon) .{ 255, 255, 255 } else .{ 255, 255, 255 };
        for (mats) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * oxide[0] / 255);
            c.g = @intCast(@as(u16, c.g) * oxide[1] / 255);
            c.b = @intCast(@as(u16, c.b) * oxide[2] / 255);
            if (!assets.mobile and std.mem.indexOf(u8, file, "road/mesa_") == null) c.a = 250;
        }
    }

    if (race_mesa) {
        for (mats) |*material| material.maps[0].color.a = 250;
    }

    if (shared.terrain.current == .desert_race and shared.maps.forest_race.noon and std.mem.startsWith(u8, file, "desert_race_road/mesa")) {
        // Only the distant skyline uses these meshes. Cool the far beds
        // toward the horizon while keeping the roadside cuts iron-red.
        const oxide: [3]u8 = if (std.mem.indexOf(u8, file, "mesa_b") != null) .{ 175, 198, 233 } else .{ 196, 209, 229 };

        for (mats) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * oxide[0] / 255);
            c.g = @intCast(@as(u16, c.g) * oxide[1] / 255);
            c.b = @intCast(@as(u16, c.b) * oxide[2] / 255);
        }
    }

    if (shared.terrain.current == .desert and info.group == .rock and !frontier_mesa) {
        // Windblown sand belongs to the town floor, outside the oxide
        // wash applied to the iron-bearing stone kit.
        const wash: [3]u16 = if (std.mem.eql(u8, file, "frontier/drift.glb")) .{ 218, 232, 247 } else if (shared.maps.forest_race.noon) .{ 226, 192, 158 } else .{ 246, 232, 224 };

        for (mats) |*material| {
            const c = &material.maps[0].color;
            c.r = @intCast(@as(u16, c.r) * wash[0] / 255);
            c.g = @intCast(@as(u16, c.g) * wash[1] / 255);
            c.b = @intCast(@as(u16, c.b) * wash[2] / 255);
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

    if (shared.maps.battle.current()) |battle| {
        const wash: ?[3]u8 = switch (info.group) {
            .rock => battle.look.rock,
            .tree, .bush => battle.look.tree,
            else => null,
        };

        if (wash) |cast| {
            for (mats) |*material| {
                const c = &material.maps[0].color;

                c.r = @intCast(@as(u16, c.r) * cast[0] / 255);
                c.g = @intCast(@as(u16, c.g) * cast[1] / 255);
                c.b = @intCast(@as(u16, c.b) * cast[2] / 255);
            }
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
            for (mats) |*m| m.maps[0].color = .{ .r = 150, .g = 130, .b = 131, .a = 255 };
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

var grove_size: f32 = 70;

fn groveHash(x: i32, z: i32) f32 {
    var h = @as(u32, @bitCast(x)) *% 0x9E3779B1 ^ @as(u32, @bitCast(z)) *% 0x85EBCA77;
    h ^= h >> 13;
    h *%= 0xC2B2AE35;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xFFFF)) / 65536.0;
}

fn groveNoise(x: f32, z: f32) f32 {
    const fx = @floor(x);
    const fz = @floor(z);
    const ix: i32 = @intFromFloat(fx);
    const iz: i32 = @intFromFloat(fz);
    const tx = x - fx;
    const tz = z - fz;
    const sx = tx * tx * (3 - 2 * tx);
    const sz = tz * tz * (3 - 2 * tz);
    const a = std.math.lerp(groveHash(ix, iz), groveHash(ix + 1, iz), sx);
    const b = std.math.lerp(groveHash(ix, iz + 1), groveHash(ix + 1, iz + 1), sx);
    const v = std.math.lerp(a, b, sz);

    return std.math.clamp((v - 0.5) * 1.8 + 0.5, 0, 1);
}
