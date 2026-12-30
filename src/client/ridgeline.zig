const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");

const Vec3 = shared.math.Vec3;
const gfx = @import("gfx.zig");
const battle = shared.maps.battle;
const terrain = shared.terrain;
const jobs = @import("jobs.zig");

const cell: f32 = 32;
const across = 128;
const spokes = 256;
const rings = 44;
const nearest: f32 = 40;
const growth: f32 = 1.095;
const deep: f32 = -1e4;
const margin: f32 = 1.5;

const battle_reach = steps(nearest, growth, cell);

fn steps(start: f32, grow: f32, wide: f32) [rings]f32 {
    var out: [rings]f32 = undefined;
    var at: f32 = start;

    for (&out) |*r| {
        r.* = at;
        at = @max(at * grow, at + wide * 0.5);
    }

    return out;
}

const track_step: f32 = 3;
const track_apron: f32 = 15;

var reach = battle_reach;
var grid_cell: f32 = cell;
var grid_half: f32 = battle.half;
var surveyed = false;

var floor: [across * across]f32 = @splat(deep);
var rise: [spokes][rings]f32 = undefined;
var stood: ?Vec3 = null;
var ways: [spokes][2]f32 = undefined;
var ways_ready = false;
var wanted: ?bool = null;
var from: Vec3 = .{};

pub var hidden: u32 = 0;

pub fn reset() void {
    floor = @splat(deep);
    stood = null;
    surveyed = false;
    reach = battle_reach;
    grid_cell = cell;
    grid_half = battle.half;
}

const Survey = struct {
    side: usize,
    heights: []f32,

    fn measure(s: *const Survey, j: usize) void {
        const z = -terrain.half + @as(f32, @floatFromInt(j)) * track_step;

        for (s.heights[j * s.side ..][0..s.side], 0..) |*h, i| {
            h.* = terrain.height(@min(-terrain.half + @as(f32, @floatFromInt(i)) * track_step, terrain.half), @min(z, terrain.half));
        }
    }

    fn span(s: *const Survey, k: usize) [2]usize {
        const low = @as(f32, @floatFromInt(k)) * grid_cell - track_apron;
        const high = @as(f32, @floatFromInt(k + 1)) * grid_cell + track_apron;

        return .{ @intFromFloat(@max(0, @floor(low / track_step))), @min(s.side - 1, @as(usize, @intFromFloat(@ceil(high / track_step)))) };
    }

    fn lower(s: *const Survey, j: usize) void {
        const rows = s.span(j);

        for (floor[j * across ..][0..across], 0..) |*low, i| {
            const columns = s.span(i);
            var least: f32 = 1e9;

            for (rows[0]..rows[1] + 1) |z| {
                for (s.heights[z * s.side ..][columns[0] .. columns[1] + 1]) |h| least = @min(least, h);
            }

            low.* = least - 0.4;
        }
    }
};

pub fn survey() void {
    reset();

    if (@import("assets.zig").mobile) return;
    if (terrain.current != .forest_race and terrain.current != .desert_race) return;

    const side = @as(usize, @intFromFloat(@ceil(terrain.half * 2 / track_step))) + 1;
    const gpa = std.heap.page_allocator;
    const heights = gpa.alloc(f32, side * side) catch return;

    defer gpa.free(heights);

    grid_half = terrain.half;
    grid_cell = terrain.half * 2 / across;
    reach = steps(18, 1.055, grid_cell);

    const plan = Survey{ .side = side, .heights = heights };

    jobs.each(side, &plan, Survey.measure);
    jobs.each(across, &plan, Survey.lower);
    surveyed = true;
}

pub fn active() bool {
    return surveyed and (terrain.current == .forest_race or terrain.current == .desert_race);
}

pub fn settle(x: f32, z: f32, low: f32) void {
    const i = slot(x) orelse return;
    const j = slot(z) orelse return;

    floor[j * across + i] = low - margin;
}

fn slot(v: f32) ?usize {
    const k = @floor((v + grid_half) / grid_cell);

    return if (k < 0 or k >= across) null else @intFromFloat(k);
}

fn lowAt(x: f32, z: f32) f32 {
    const i = slot(x) orelse return deep;
    const j = slot(z) orelse return deep;

    return floor[j * across + i];
}

pub fn look(eye: Vec3) void {
    hidden = 0;

    const track = active();

    if (battle.current() == null and !track) return;

    if (wanted == null) wanted = std.c.getenv("DF_NORIDGE") == null;
    if (!wanted.?) return;

    if (track and (!gfx.matchesCullEye(eye) or eye.y < terrain.height(eye.x, eye.z) + 0.3)) {
        stood = null;

        return;
    }

    if (stood) |s| if (s.sub(eye).length() < 0.01) return;

    stood = eye;
    from = eye;

    if (!ways_ready) {
        for (&ways, 0..) |*way, k| {
            const a = (@as(f32, @floatFromInt(k)) + 0.5) / spokes * std.math.tau;

            way.* = .{ @cos(a), @sin(a) };
        }

        ways_ready = true;
    }

    for (&rise, ways) |*spoke, way| {
        const dx = way[0];
        const dz = way[1];
        var top: f32 = deep;

        for (spoke, reach) |*tan, r| {
            top = @max(top, (lowAt(eye.x + dx * r, eye.z + dz * r) - eye.y) / r);
            tan.* = top;
        }
    }
}

pub fn hides(box: rl.BoundingBox) bool {
    const eye = stood orelse return false;
    const dx = @max(0, box.min.x - eye.x, eye.x - box.max.x);
    const dz = @max(0, box.min.z - eye.z, eye.z - box.max.z);
    const gap = @sqrt(dx * dx + dz * dz);

    if (gap <= reach[1]) return false;

    var ring: usize = 0;

    while (ring + 1 < rings and reach[ring + 1] + grid_cell * 1.5 <= gap) ring += 1;

    const far = @sqrt(square(@max(@abs(box.min.x - eye.x), @abs(box.max.x - eye.x))) + square(@max(@abs(box.min.z - eye.z), @abs(box.max.z - eye.z))));
    const tall = box.max.y - eye.y;
    const tan = tall / if (tall > 0) gap else far;
    const middle = std.math.atan2((box.min.z + box.max.z) * 0.5 - eye.z, (box.min.x + box.max.x) * 0.5 - eye.x);
    var spread: f32 = 0;

    for ([4][2]f32{ .{ box.min.x, box.min.z }, .{ box.max.x, box.min.z }, .{ box.min.x, box.max.z }, .{ box.max.x, box.max.z } }) |c| {
        var turn = @abs(std.math.atan2(c[1] - eye.z, c[0] - eye.x) - middle);

        if (turn > std.math.pi) turn = std.math.tau - turn;

        spread = @max(spread, turn);
    }

    const scale = @as(f32, spokes) / std.math.tau;
    const first: i32 = @intFromFloat(@floor((middle - spread) * scale - 1));
    const last: i32 = @intFromFloat(@floor((middle + spread) * scale + 1));
    var k = first;

    while (k <= last) : (k += 1) {
        if (rise[@intCast(@mod(k, spokes))][ring] <= tan) return false;
    }

    hidden += 1;

    return true;
}

pub fn buries(center: Vec3, radius: f32) bool {
    const eye = stood orelse return false;
    const x = center.x - eye.x;
    const z = center.z - eye.z;
    const away = @sqrt(x * x + z * z);
    const gap = away - radius;

    if (gap <= reach[2]) return false;

    var ring: usize = 0;

    while (ring + 1 < rings and reach[ring + 1] + grid_cell * 1.5 <= gap) ring += 1;

    const tall = center.y + radius - eye.y;
    const tan = tall / if (tall > 0) gap else away + radius;
    const scale = @as(f32, spokes) / std.math.tau;
    const middle = std.math.atan2(z, x);
    const spread = std.math.asin(radius / away);
    const last: i32 = @intFromFloat(@floor((middle + spread) * scale + 1));
    var k: i32 = @intFromFloat(@floor((middle - spread) * scale - 1));

    while (k <= last) : (k += 1) {
        if (rise[@intCast(@mod(k, spokes))][ring] <= tan) return false;
    }

    return true;
}

fn square(v: f32) f32 {
    return v * v;
}

test "a wall hides what stands behind it and nothing else" {
    reset();
    defer reset();

    for (0..across) |j| {
        for (0..across) |i| {
            const x = @as(f32, @floatFromInt(i)) * cell - battle.half + 1;
            const z = @as(f32, @floatFromInt(j)) * cell - battle.half + 1;

            settle(x, z, if (@abs(x - 300) < cell) 100 else 0);
        }
    }

    stood = .{ .x = 0, .y = 3, .z = 0 };

    const eye = stood.?;

    for (&rise, 0..) |*spoke, k| {
        const a = (@as(f32, @floatFromInt(k)) + 0.5) / spokes * std.math.tau;
        var top: f32 = deep;

        for (spoke, reach) |*tan, r| {
            top = @max(top, (lowAt(eye.x + @cos(a) * r, eye.z + @sin(a) * r) - eye.y) / r);
            tan.* = top;
        }
    }

    const boxAt = struct {
        fn at(x: f32, top: f32) rl.BoundingBox {
            return .{ .min = .{ .x = x, .y = 0, .z = -20 }, .max = .{ .x = x + 40, .y = top, .z = 20 } };
        }
    }.at;

    try std.testing.expect(hides(boxAt(600, 60)));
    try std.testing.expect(!hides(boxAt(600, 400)));
    try std.testing.expect(!hides(boxAt(200, 60)));
    try std.testing.expect(!hides(boxAt(-600, 60)));
    try std.testing.expect(buries(.{ .x = 620, .y = 30 }, 20));
    try std.testing.expect(!buries(.{ .x = 620, .y = 300 }, 20));
    try std.testing.expect(!buries(.{ .x = 200, .y = 30 }, 20));
    try std.testing.expect(!buries(.{ .x = -620, .y = 30 }, 20));
}
