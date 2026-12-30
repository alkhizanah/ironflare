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
const far_look: usize = 8;
const post_gap: f32 = 0.12;
const deck_rise: f32 = 2.4;
const keep_ticks: u64 = 20;
const free_key: u32 = 0xffffffff;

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
var incoming: []u8 = &.{};
var serial: u32 = 0;
var linked: []bool = &.{};
var link_queue: []u32 = &.{};
var link_head: usize = 0;
var link_tail: usize = 0;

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
    gpa.free(incoming);
    gpa.free(linked);
    gpa.free(link_queue);
    linked = &.{};
    link_queue = &.{};
    link_head = 0;
    link_tail = 0;
    floor_y = &.{};
    pad_of = &.{};
    incoming = &.{};
    link_count = 0;
    side = 0;
    rows_done = 0;
}

fn deckOver(pieces: []const map.Piece, x: f32, ground: f32, z: f32) f32 {
    const foot = geom.Rect.around(.{ .x = x, .y = ground, .z = z }, 0.05);
    var deck = ground;
    var near = grid.rect(pieces, foot);

    while (near.next()) |p| {
        if (p.shape.bottom() > ground - 1) continue;

        const top = p.shape.topOver(foot) orelse continue;

        if (top > deck and top <= ground + deck_rise) deck = top;
    }

    return deck;
}

fn besidePost(pieces: []const map.Piece, at: Vec3) bool {
    const reach = movement.radius + post_gap;
    var near = grid.rect(pieces, geom.Rect.around(at, reach));

    while (near.next()) |p| {
        const post = switch (p.shape) {
            .cylinder => |c| c,
            else => continue,
        };

        if (post.radius > 0.4 or post.base.y > at.y + 1 or post.base.y + post.height < at.y + climb + 0.05) continue;

        if (post.base.sub(at).flatLength() < reach + post.radius) return true;
    }

    return false;
}

pub fn standOn(pieces: []const map.Piece, x: f32, z: f32) f32 {
    const ground = switch (terrain.footing(x, z)) {
        .ground => deckOver(pieces, x, terrain.height(x, z), z),
        .deck => |y| y,
        .shut => return blocked,
    };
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

    if (best < movement.kill_y + 6 or movement.solidAt(pieces, at) or movement.adrift(pieces, at) or besidePost(pieces, at)) return blocked;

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
        incoming = gpa.alloc(u8, side * side) catch &.{};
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

    // A row can be cached once the row below it is built. Keep this work
    // incremental like the floor scan, including the final boundary row.
    if (incoming.len != 0) {
        const first = (rows_done -| 1) * side;
        const stop = (if (end == side) end else end - 1) * side;
        for (first..stop) |at| incoming[at] = incomingMask(at);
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

fn spotOf(i: usize) Vec3 {
    return .{ .x = centre(i % side), .y = floor_y[i], .z = centre(i / side) };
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

// A reverse field visits predecessors. Drops and jump pads make edges
// directional, so the outgoing edges of the current cell cannot be used.
fn incomingMask(at: usize) u8 {
    var mask: u8 = 0;
    for (0..steps.len) |k| {
        const from = neighbour(at, k) orelse continue;
        if (passable(from, at)) mask |= @as(u8, 1) << @intCast(k);
    }
    return mask;
}

fn nearestOpen(pos: Vec3, reach: i32) ?usize {
    return nearestFloor(pos, reach, 2.5);
}

fn nearestFloor(pos: Vec3, reach: i32, tall: f32) ?usize {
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

            if (open(i) and @abs(floor_y[i] - pos.y) < tall and d < best_d) {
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

pub fn readyFor(pieces: []const map.Piece) bool {
    return ready() and @intFromPtr(pieces.ptr) == built_ptr and pieces.len == built_len and terrain.current == built_map;
}

pub fn stamp() u32 {
    return serial;
}

pub fn spread(seeds: []const Vec3, budget: usize) bool {
    if (!ready()) return false;

    if (linked.len == 0) {
        const n = side * side;

        linked = gpa.alloc(bool, n) catch return true;
        link_queue = gpa.alloc(u32, n) catch {
            gpa.free(linked);
            linked = &.{};

            return true;
        };
        link_head = 0;
        link_tail = 0;
        @memset(linked, false);

        for (seeds) |s| {
            const at = nearestOpen(s, 1) orelse continue;

            if (linked[at]) continue;

            linked[at] = true;
            link_queue[link_tail] = @intCast(at);
            link_tail += 1;
        }
    }

    var left = budget;

    while (link_head < link_tail and left > 0) : (left -= 1) {
        var out: [12]usize = undefined;

        for (exits(link_queue[link_head], &out)) |to| {
            if (linked[to]) continue;

            linked[to] = true;
            link_queue[link_tail] = @intCast(to);
            link_tail += 1;
        }

        link_head += 1;
    }

    return link_head >= link_tail;
}

pub fn joined(pos: Vec3) bool {
    if (linked.len == 0 or link_tail == 0) return true;

    return linked[nearestOpen(pos, 1) orelse return false];
}

pub fn sideCells() usize {
    return side;
}

pub fn cellAt(pos: Vec3) ?usize {
    return if (ready()) nearestOpen(pos, 1) else null;
}

pub fn standable(i: usize) bool {
    return open(i);
}

pub fn exits(i: usize, out: *[12]usize) []const usize {
    var n: usize = 0;

    if (pad_of[i] < link_count) {
        if (links[pad_of[i]].land) |to| {
            out[0] = to;
            n = 1;
        }

        return out[0..n];
    }

    for (0..steps.len) |k| {
        const to = neighbour(i, k) orelse continue;

        if (!passable(i, to)) continue;

        out[n] = to;
        n += 1;
    }

    return out[0..n];
}

fn walkable(from: usize, to: usize) bool {
    if (!passable(from, to)) return false;

    const x = from % side;
    const z = from / side;
    const nx = to % side;
    const nz = to / side;

    if (x == nx or z == nz) return true;

    return open(z * side + nx) and open(nz * side + x);
}

fn clearLine(at: usize, from: Vec3, to: Vec3) bool {
    const line = to.sub(from);
    const d = line.flatLength();
    const count: usize = @intFromFloat(@ceil(d / (cell * 0.45)));
    var last = at;

    for (1..count + 1) |i| {
        const p = from.add(line.scale(@as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(count))));
        const next = index(p) orelse return false;

        if (next == last) continue;

        if (!walkable(last, next)) return false;

        last = next;
    }

    return true;
}

const turns = [_]f32{ 0.45, 0.9, 1.35, 1.8 };

pub fn around(pos: Vec3, dir: Vec3, reach: f32, side_pick: *f32) Vec3 {
    if (!ready()) return dir;

    const edge = -origin - cell;

    if (@abs(pos.x) > edge or @abs(pos.z) > edge) return if (dir.x * pos.x + dir.z * pos.z > 0) (Vec3{ .x = -pos.x, .z = -pos.z }).normalize() else dir;

    const at = nearestOpen(pos, 1) orelse return dir;

    if (padFree(at, pos, pos.add(dir.scale(reach)))) return dir;

    const pick: f32 = if (side_pick.* < 0) -1 else 1;

    for ([_]f32{ pick, -pick }) |s| {
        for (turns) |t| {
            const c = @cos(t * s);
            const k = @sin(t * s);
            const way: Vec3 = .{ .x = dir.x * c + dir.z * k, .z = dir.z * c - dir.x * k };

            if (!padFree(at, pos, pos.add(way.scale(reach)))) continue;

            side_pick.* = s;

            return way;
        }
    }

    return dir;
}

pub fn inside(at: Vec3) Vec3 {
    const rim = -origin - cell * 3;

    if (!ready() or rim <= 0) return at;

    return .{ .x = std.math.clamp(at.x, -rim, rim), .y = at.y, .z = std.math.clamp(at.z, -rim, rim) };
}

pub fn free(pos: Vec3, dir: Vec3, reach: f32) bool {
    if (!ready()) return true;

    const at = nearestOpen(pos, 1) orelse return true;

    return padFree(at, pos, pos.add(dir.scale(reach)));
}

fn padFree(at: usize, from: Vec3, to: Vec3) bool {
    const end = index(to) orelse return false;

    return pad_of[end] == no_pad and clearLine(at, from, to);
}

pub fn floorAt(x: f32, z: f32) ?Vec3 {
    if (!ready()) return null;

    const i = index(.{ .x = x, .z = z }) orelse return null;

    if (!open(i) or pad_of[i] != no_pad) return null;

    return spotOf(i);
}

pub fn goalFor(target: Vec3) Vec3 {
    return resolveGoal(target, false);
}

pub fn robotGoal(target: Vec3) Vec3 {
    return resolveGoal(target, true);
}

fn resolveGoal(target: Vec3, robot: bool) Vec3 {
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

    if (!robot or best_d < 12) return best;

    for ([_]i32{ 6, 14, 30 }) |reach| {
        if (nearestFloor(target, reach, 60)) |i| return spotOf(i);
    }

    return target;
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
    next_pad: u16 = unknown,
    spent: usize = 0,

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
        f.spent = 0;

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
            f.next_pad = unknown;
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
                if (l.land == at) {
                    f.pend[k] = @min(f.pend[k], @as(u16, @intCast(@min(@as(u32, d) + l.cost, unknown - 1))));
                    f.next_pad = @min(f.next_pad, f.pend[k]);
                }
            }

            const mask = if (incoming.len != 0) incoming[at] else incomingMask(at);
            inline for (steps, 0..) |step, k| {
                if (mask & (@as(u8, 1) << k) != 0) {
                    const from: usize = @intCast(@as(i32, @intCast(at)) + step[0] + step[1] * @as(i32, @intCast(side)));
                    if (f.work[from] == unknown) {
                        f.work[from] = @intCast(@min(@as(u32, d) + @as(u32, if (k >= 4) 3 else 2), unknown - 1));
                        f.queue[f.tail] = @intCast(from);
                        f.tail += 1;
                    }
                }
            }
        }

        f.spent = budget - left;

        if (f.head < f.tail) return;

        std.mem.swap([]u16, &f.dist, &f.work);
        f.goal = f.pending;
        f.valid = true;
        f.running = false;
    }

    fn flushPads(f: *Field, below: u16) bool {
        if (f.next_pad == unknown or f.next_pad > below) return false;
        f.next_pad = unknown;
        var pushed = false;

        for (links[0..link_count], 0..) |l, k| {
            const due = f.pend[k];

            if (due > below) {
                f.next_pad = @min(f.next_pad, due);
                continue;
            }
            if (due == unknown) continue;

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

    pub fn ahead(f: *const Field, pos: Vec3) ?Vec3 {
        if (!f.valid or f.serial != serial) return null;

        const start = nearestOpen(pos, 2) orelse return null;

        if (f.dist[start] == unknown) return null;

        var path: [far_look]usize = undefined;
        var count: usize = 0;
        var at = start;

        while (count < far_look) {
            var best = at;

            for (0..8) |k| {
                const n = neighbour(at, k) orelse continue;

                if (f.dist[n] < f.dist[best] and passable(at, n)) best = n;
            }

            if (best == at) break;

            at = best;
            path[count] = at;
            count += 1;
        }

        if (count == 0) return null;

        var pick = count;

        while (pick > 1) : (pick = pick / 2) {
            if (clearLine(start, pos, spotOf(path[pick - 1]))) break;
        }

        return spotOf(path[pick - 1]);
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

        const Slot = struct { key: u32 = free_key, seen: u64 = 0, stepped: u64 = 0, field: Field = .{} };
        const Self = @This();

        pub fn get(p: *Self, key: u32, goal: Vec3, tick: u64) ?*Field {
            if (!ready()) return null;

            const now = tick +% 1;
            var pick: *Slot = &p.slots[0];

            if (p.tick != now) {
                p.tick = now;
                p.left = p.per_tick;
            }

            for (&p.slots) |*s| {
                if (s.key == key) {
                    pick = s;

                    break;
                }

                if (s.seen < pick.seen) pick = s;
            } else {
                if (pick.seen + keep_ticks > now and pick.key != free_key) return null;

                pick.key = key;
                pick.field.valid = false;
                pick.field.running = false;
                pick.field.goal = null;
            }

            pick.seen = now;

            if (pick.stepped != now and p.left > 0) {
                const share = @min(p.left, p.per_field);

                pick.stepped = now;
                pick.field.update(goal, share);
                p.left -= pick.field.spent;
            }

            return &pick.field;
        }
    };
}

test "goals stay as they are until the grid is built" {
    const old_origin = origin;
    defer origin = old_origin;

    origin = 0;

    const far: Vec3 = .{ .x = 90, .y = 2, .z = -90 };

    try std.testing.expectEqual(far, inside(far));
}

test "reverse navigation respects drops, jump pads, corners and map edges" {
    const old_side = side;
    const old_floor = floor_y;
    const old_pads = pad_of;
    defer {
        side = old_side;
        floor_y = old_floor;
        pad_of = old_pads;
    }

    var heights: [9]f32 = @splat(0);
    var pads: [9]u8 = @splat(no_pad);
    side = 3;
    floor_y = &heights;
    pad_of = &pads;
    try std.testing.expectEqual(@as(u8, 0xff), incomingMask(4));
    try std.testing.expectEqual(@as(u8, 0x15), incomingMask(0));

    heights[1] = blocked; // A blocked edge also prevents both diagonals across it.
    heights[3] = -2; // Too high a climb into the centre.
    heights[7] = 2; // Dropping into the centre is allowed.
    pads[5] = 0;
    try std.testing.expectEqual(@as(u8, 0x54), incomingMask(4));
}

test "flushing a jump pad keeps the next delayed link scheduled" {
    const old_links = links;
    const old_count = link_count;
    defer {
        links = old_links;
        link_count = old_count;
    }

    link_count = 2;
    for (links[0..link_count], 0..) |*link, i| {
        link.* = .{ .count = 1 };
        link.cells[0] = @intCast(i);
    }
    var work: [2]u16 = @splat(unknown);
    var queue: [2]u32 = undefined;
    var field = Field{ .work = &work, .queue = &queue, .next_pad = 3 };
    field.pend[0] = 8;
    field.pend[1] = 3;
    try std.testing.expect(!field.flushPads(2));
    try std.testing.expect(field.flushPads(3));
    try std.testing.expectEqual(@as(u16, 8), field.next_pad);
    try std.testing.expect(!field.flushPads(7));
    try std.testing.expect(field.flushPads(unknown));
    try std.testing.expectEqual(unknown, field.next_pad);
    try std.testing.expectEqualSlices(u32, &.{ 1, 0 }, queue[0..field.tail]);
    try std.testing.expectEqualSlices(u16, &.{ 8, 3 }, &work);
}
