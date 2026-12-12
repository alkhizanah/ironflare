const std = @import("std");
const map = @import("map.zig");
const geom = @import("geom.zig");
const grid = @import("grid.zig");
const movement = @import("movement.zig");
const terrain = @import("terrain.zig");
const jumppads = @import("jumppads.zig");
const Vec3 = @import("math.zig").Vec3;

const max_side: usize = 200;
const rows_per_call: usize = 2;
const settle_cells: usize = 4;
const climb: f32 = movement.step_height + 0.05;
const drop: f32 = 3.5;
const unknown: u16 = 0xffff;
const blocked: f32 = -1e9;
const no_pad: u8 = 0xff;
const max_pads: usize = 4;
const pad_cells: usize = 25;

const gpa = std.heap.page_allocator;

var built_ptr: usize = 0;
var built_len: usize = 0;
var built_map: terrain.Map = .facility;
var built_play: f32 = 0;
var rows_done: usize = 0;
var side: usize = 0;
var cell: f32 = 1;
var origin: f32 = 0;
var floor_y: []f32 = &.{};
var pad_of: []u8 = &.{};
var serial: u32 = 0;

const Link = struct {
    land: ?usize = null,
    cost: u16 = 0,
    cells: [pad_cells]u32 = undefined,
    count: usize = 0,
};

var links: [max_pads]Link = @splat(.{});
var link_count: usize = 0;

fn release() void {
    gpa.free(floor_y);
    gpa.free(pad_of);
    floor_y = &.{};
    pad_of = &.{};
    link_count = 0;
    side = 0;
    rows_done = 0;
}

fn standOn(pieces: []const map.Piece, x: f32, z: f32) f32 {
    const ground = terrain.height(x, z);
    const foot = geom.Rect.around(.{ .x = x, .y = ground, .z = z }, movement.radius);
    var best = ground;
    var pass: u8 = 0;

    while (pass < 3) : (pass += 1) {
        var raised = false;
        var near = grid.rect(pieces, foot);

        while (near.next()) |p| {
            const top = p.shape.topOver(foot) orelse continue;

            if (top > best and top <= best + climb) {
                best = top;
                raised = true;
            }
        }

        if (!raised) break;
    }

    const at: Vec3 = .{ .x = x, .y = best, .z = z };

    if (best < movement.kill_y + 6 or movement.solidAt(pieces, at) or movement.adrift(pieces, at)) return blocked;

    return best;
}

pub fn prepare(pieces: []const map.Piece, bounds: f32) void {
    if (@intFromPtr(pieces.ptr) != built_ptr or pieces.len != built_len or terrain.current != built_map or bounds != built_play) {
        release();
        built_ptr = @intFromPtr(pieces.ptr);
        built_len = pieces.len;
        built_map = terrain.current;
        built_play = bounds;
        serial +%= 1;

        const span = bounds * 2;

        cell = @max(1, span / @as(f32, @floatFromInt(max_side)));
        side = @intFromFloat(@ceil(span / cell));
        origin = -bounds;
        floor_y = gpa.alloc(f32, side * side) catch {
            side = 0;

            return;
        };
        pad_of = gpa.alloc(u8, side * side) catch {
            gpa.free(floor_y);
            floor_y = &.{};
            side = 0;

            return;
        };
    }

    if (side == 0 or rows_done >= side) return;

    grid.prepare(pieces);

    const end = @min(side, rows_done + rows_per_call);

    for (rows_done..end) |z| {
        for (0..side) |x| {
            const y = standOn(pieces, centre(x), centre(z));

            floor_y[z * side + x] = y;
            pad_of[z * side + x] = if (y > blocked) padTag(centre(x), y, centre(z)) else no_pad;
        }
    }

    rows_done = end;

    if (rows_done >= side) linkPads();
}

fn padTag(x: f32, y: f32, z: f32) u8 {
    const i = jumppads.under(.{ .x = x, .y = y, .z = z }) orelse return no_pad;

    return if (i < max_pads) @intCast(i) else no_pad;
}

fn linkPads() void {
    const pads = jumppads.list();

    link_count = @min(pads.len, max_pads);

    for (links[0..link_count], pads[0..link_count], 0..) |*l, p, k| {
        const land = p.landing();
        const ticks: f32 = @floatFromInt(jumppads.ticksTo(p.up, land.y - p.y));
        const walk = ticks * movement.dt * movement.walk_speed / cell;

        l.* = .{ .land = nearestOpen(land, 2), .cost = @intFromFloat(@min(walk * 2 + 4, 4000)) };

        const reach: i32 = @intFromFloat(@ceil(jumppads.half / cell) + 1);
        const cx: i32 = @intCast(cellOf(p.x) orelse continue);
        const cz: i32 = @intCast(cellOf(p.z) orelse continue);
        const n: i32 = @intCast(side);
        var dz: i32 = -reach;

        while (dz <= reach) : (dz += 1) {
            var dx: i32 = -reach;

            while (dx <= reach) : (dx += 1) {
                const x = cx + dx;
                const z = cz + dz;

                if (x < 0 or z < 0 or x >= n or z >= n or l.count >= pad_cells) continue;

                const i: usize = @intCast(z * n + x);

                if (pad_of[i] != k) continue;

                l.cells[l.count] = @intCast(i);
                l.count += 1;
            }
        }
    }
}

pub fn ready() bool {
    return side > 0 and rows_done >= side;
}

fn centre(i: usize) f32 {
    return origin + (@as(f32, @floatFromInt(i)) + 0.5) * cell;
}

fn cellOf(v: f32) ?usize {
    const f = @floor((v - origin) / cell);

    if (f < 0 or f >= @as(f32, @floatFromInt(side))) return null;

    return @intFromFloat(f);
}

fn index(pos: Vec3) ?usize {
    const x = cellOf(pos.x) orelse return null;
    const z = cellOf(pos.z) orelse return null;

    return z * side + x;
}

fn open(i: usize) bool {
    return floor_y[i] > blocked;
}

fn passable(from: usize, to: usize) bool {
    if (!open(from) or !open(to) or pad_of[from] != no_pad) return false;

    const rise = floor_y[to] - floor_y[from];

    return rise <= climb and -rise <= drop;
}

const steps = [8][2]i32{ .{ 1, 0 }, .{ -1, 0 }, .{ 0, 1 }, .{ 0, -1 }, .{ 1, 1 }, .{ 1, -1 }, .{ -1, 1 }, .{ -1, -1 } };

fn neighbour(i: usize, k: usize) ?usize {
    const x: i32 = @intCast(i % side);
    const z: i32 = @intCast(i / side);
    const nx = x + steps[k][0];
    const nz = z + steps[k][1];
    const n: i32 = @intCast(side);

    if (nx < 0 or nz < 0 or nx >= n or nz >= n) return null;

    const j: usize = @intCast(nz * n + nx);

    if (k >= 4) {
        const a: usize = @intCast(z * n + nx);
        const b: usize = @intCast(nz * n + x);

        if (!open(a) or !open(b)) return null;
    }

    return j;
}

fn nearestOpen(pos: Vec3, reach: i32) ?usize {
    const cx: i32 = @intCast(cellOf(pos.x) orelse return null);
    const cz: i32 = @intCast(cellOf(pos.z) orelse return null);
    const n: i32 = @intCast(side);
    var best: ?usize = null;
    var best_d: i32 = 1 << 30;
    var dz: i32 = -reach;

    while (dz <= reach) : (dz += 1) {
        var dx: i32 = -reach;

        while (dx <= reach) : (dx += 1) {
            const x = cx + dx;
            const z = cz + dz;

            if (x < 0 or z < 0 or x >= n or z >= n) continue;

            const i: usize = @intCast(z * n + x);
            const d = dx * dx + dz * dz;

            if (open(i) and @abs(floor_y[i] - pos.y) < 2.5 and d < best_d) {
                best = i;
                best_d = d;
            }
        }
    }

    return best;
}

fn close(a: usize, b: usize) bool {
    const ax: i64 = @intCast(a % side);
    const az: i64 = @intCast(a / side);
    const bx: i64 = @intCast(b % side);
    const bz: i64 = @intCast(b / side);

    return @abs(ax - bx) < settle_cells and @abs(az - bz) < settle_cells;
}

pub fn goalFor(target: Vec3) Vec3 {
    if (!ready() or nearestOpen(target, 3) != null) return target;

    var best = target;
    var best_d: f32 = 12;

    for (jumppads.list()) |p| {
        const land = p.landing();

        if (@abs(land.y - target.y) > 2.5) continue;

        const d = land.sub(target).flatLength();

        if (d < best_d) {
            best_d = d;
            best = p.pos();
        }
    }

    return best;
}

pub const Field = struct {
    dist: []u16 = &.{},
    work: []u16 = &.{},
    queue: []u32 = &.{},
    head: usize = 0,
    tail: usize = 0,
    running: bool = false,
    goal: ?usize = null,
    pending: ?usize = null,
    valid: bool = false,
    serial: u32 = 0,
    pend: [max_pads]u16 = @splat(unknown),

    fn own(f: *Field) bool {
        const n = side * side;

        if (f.serial == serial and f.dist.len == n) return true;

        gpa.free(f.dist);
        gpa.free(f.work);
        gpa.free(f.queue);
        f.* = .{};
        f.dist = gpa.alloc(u16, n) catch return false;
        f.work = gpa.alloc(u16, n) catch return false;
        f.queue = gpa.alloc(u32, n) catch return false;
        f.serial = serial;

        return true;
    }

    pub fn update(f: *Field, target: Vec3, budget: usize) void {
        if (!ready() or !f.own()) return;

        const seed = nearestOpen(target, 3);

        if (!f.running) {
            if (seed == null or (f.valid and f.goal != null and close(seed.?, f.goal.?))) return;

            @memset(f.work, unknown);
            f.work[seed.?] = 0;
            f.queue[0] = @intCast(seed.?);
            f.head = 0;
            f.tail = 1;
            f.pending = seed;
            f.running = true;
            f.pend = @splat(unknown);
        }

        var left = budget;

        while (left > 0) : (left -= 1) {
            if (f.head >= f.tail and !f.flushPads(unknown)) break;

            if (f.head >= f.tail) continue;

            const at: usize = f.queue[f.head];
            const d = f.work[at];

            if (f.flushPads(d)) continue;

            f.head += 1;

            for (links[0..link_count], 0..) |l, k| {
                if (l.land == at) f.pend[k] = @min(f.pend[k], @as(u16, @intCast(@min(@as(u32, d) + l.cost, unknown - 1))));
            }

            for (0..8) |k| {
                const from = neighbour(at, k) orelse continue;

                if (f.work[from] != unknown or !passable(from, at)) continue;

                f.work[from] = @intCast(@min(@as(u32, d) + @as(u32, if (k >= 4) 3 else 2), unknown - 1));
                f.queue[f.tail] = @intCast(from);
                f.tail += 1;
            }
        }

        if (f.head < f.tail) return;

        std.mem.swap([]u16, &f.dist, &f.work);
        f.goal = f.pending;
        f.valid = true;
        f.running = false;
    }

    fn flushPads(f: *Field, below: u16) bool {
        var pushed = false;

        for (links[0..link_count], 0..) |l, k| {
            const due = f.pend[k];

            if (due == unknown or due > below) continue;

            f.pend[k] = unknown;

            for (l.cells[0..l.count]) |c| {
                if (f.work[c] != unknown) continue;

                f.work[c] = due;
                f.queue[f.tail] = c;
                f.tail += 1;
                pushed = true;
            }
        }

        return pushed;
    }

    pub fn reaches(f: *const Field, pos: Vec3) bool {
        if (!f.valid or f.serial != serial) return false;

        const i = nearestOpen(pos, 1) orelse return false;

        return f.dist[i] != unknown;
    }

    pub fn toward(f: *const Field, pos: Vec3, look: usize) ?Vec3 {
        if (!f.valid or f.serial != serial) return null;

        var at = nearestOpen(pos, 2) orelse return null;

        if (f.dist[at] == unknown) return null;

        var hop: usize = 0;

        while (hop < look) : (hop += 1) {
            var best = at;

            for (0..8) |k| {
                const n = neighbour(at, k) orelse continue;

                if (f.dist[n] < f.dist[best] and passable(at, n)) best = n;
            }

            if (best == at) break;

            at = best;
        }

        const goal: Vec3 = .{ .x = centre(at % side), .y = floor_y[at], .z = centre(at / side) };
        const to = goal.sub(pos);

        if (to.flatLength() < 0.2) return null;

        return .{ .x = to.x, .z = to.z };
    }

    pub fn detour(pos: Vec3, pick: f32) ?Vec3 {
        if (!ready()) return null;

        const at = nearestOpen(pos, 1) orelse return null;
        var options: [8]usize = undefined;
        var count: usize = 0;

        for (0..8) |k| {
            const n = neighbour(at, k) orelse continue;

            if (passable(at, n)) {
                options[count] = k;
                count += 1;
            }
        }

        if (count == 0) return null;

        const k = options[@min(count - 1, @as(usize, @intFromFloat(pick * @as(f32, @floatFromInt(count)))))];

        return (Vec3{ .x = @floatFromInt(steps[k][0]), .z = @floatFromInt(steps[k][1]) }).normalize();
    }
};

pub fn Pool(comptime count: usize) type {
    return struct {
        slots: [count]Slot = @splat(.{}),
        tick: u64 = 0,
        left: usize = 0,
        per_field: usize,
        per_tick: usize,

        const Slot = struct { key: u32 = 0xffffffff, seen: u64 = 0, stepped: u64 = 0, field: Field = .{} };
        const Self = @This();

        pub fn get(p: *Self, key: u32, goal: Vec3, tick: u64) ?*Field {
            if (!ready()) return null;

            const now = tick +% 1;
            var pick: *Slot = &p.slots[0];

            for (&p.slots) |*s| {
                if (s.key == key) {
                    pick = s;

                    break;
                }

                if (s.seen < pick.seen) pick = s;
            } else {
                pick.key = key;
                pick.field.valid = false;
                pick.field.running = false;
                pick.field.goal = null;
            }

            pick.seen = now;

            if (p.tick != now) {
                p.tick = now;
                p.left = p.per_tick;
            }

            if (pick.stepped != now and p.left > 0) {
                const share = @min(p.left, p.per_field);

                pick.stepped = now;
                pick.field.update(goal, share);
                p.left -= share;
            }

            return &pick.field;
        }
    };
}
