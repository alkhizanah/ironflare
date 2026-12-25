const std = @import("std");
const map = @import("map.zig");
const geom = @import("geom.zig");
const grid = @import("grid.zig");
const math = @import("math.zig");
const movement = @import("movement.zig");
const nav = @import("nav.zig");
const terrain = @import("terrain.zig");

const Vec3 = math.Vec3;

pub const n = 128;
pub const walkers = 16;
const cells = n * n;
const rows_per_call = 2;
const no_spot: u8 = 0xff;
const no_link: u8 = 0xff;
const no_part: u16 = 0xffff;
const unit: f32 = 0.5;
const hop_most = 48;
const near_goal: f32 = 20;
const shut_low: f32 = -2e9;
const hop_reach: f32 = 9;
const look_ahead: f32 = 42;
const pops_per_tick = 800;

const tile_side = 16;
const tile_cells = tile_side * tile_side;
const tile_most = 320;
const tiles_per_tick = 2;
const leg_patience = 270;
const wall_toll = 24;
const barrier: u8 = 0xfe;
const barrier_toll = 900;
const lines = 5;
const chest: f32 = 1.2;
const window = 56;
const window_cells = window * window;
const step_most = 14;
const dry_above: f32 = 6;
const climb: f32 = movement.step_height + 0.05;
const drop: f32 = 3.5;
const shut: i16 = std.math.minInt(i16);
const fine: f32 = 64;

const ways = [8][2]i32{ .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 }, .{ -1, 1 }, .{ -1, 0 }, .{ 0, -1 }, .{ -1, -1 }, .{ 1, -1 } };
const shifts = [_][2]f32{ .{ 0, 0 }, .{ 0.26, 0 }, .{ -0.26, 0 }, .{ 0, 0.26 }, .{ 0, -0.26 } };

var pieces: []const map.Piece = &.{};
var reach: f32 = 0;
var cell: f32 = 1;
var rows_done: usize = 0;
var stage: enum { idle, spots, links, done } = .idle;
var built_map: terrain.Map = .town;
var spots: [cells]u8 = @splat(no_spot);
var busy: [cells]bool = @splat(false);
var dry: [cells]bool = @splat(false);
var links: [cells][4]u8 = @splat(@splat(no_link));
var first_links: [cells][4]u8 = undefined;
var parts: [cells]u16 = @splat(no_part);
var main_part: u16 = no_part;

fn Heap(comptime most: usize) type {
    return struct {
        items: [most]u64 = undefined,
        len: usize = 0,

        const Self = @This();

        fn push(h: *Self, cost: u32, id: u32) void {
            if (h.len >= most) return;

            var i = h.len;
            const value = @as(u64, cost) << 32 | id;

            h.len += 1;

            while (i > 0) {
                const up = (i - 1) / 2;

                if (h.items[up] <= value) break;

                h.items[i] = h.items[up];
                i = up;
            }

            h.items[i] = value;
        }

        fn pop(h: *Self) ?u32 {
            if (h.len == 0) return null;

            const top = h.items[0];

            h.len -= 1;

            const value = h.items[h.len];
            var i: usize = 0;

            while (true) {
                var k = i * 2 + 1;

                if (k >= h.len) break;

                if (k + 1 < h.len and h.items[k + 1] < h.items[k]) k += 1;

                if (h.items[k] >= value) break;

                h.items[i] = h.items[k];
                i = k;
            }

            h.items[i] = value;

            return @truncate(top);
        }
    };
}

const Walker = struct {
    goal: Vec3 = .{},
    planned: bool = false,
    waiting: bool = false,
    hops: [hop_most]u16 = undefined,
    count: u8 = 0,
    at: u8 = 0,
    steps: [step_most]Vec3 = undefined,
    step_count: u8 = 0,
    step_at: u8 = 0,
    step_tick: u64 = 0,
    step_to: Vec3 = .{},
    fails: u8 = 0,
    leg: u8 = 0xff,
    leg_tick: u64 = 0,
    leg_least: f32 = 0,
    asked: u64 = 0,
    balks: u8 = 0,
    balk: Vec3 = .{},
};

const Search = struct {
    who: ?usize = null,
    from: usize = 0,
    to: usize = 0,
    cost: [cells]u32 = undefined,
    came: [cells]u8 = undefined,
    closed: [cells]bool = undefined,
    heap: Heap(cells * 2) = .{},
};

const Tile = struct {
    key: u32 = std.math.maxInt(u32),
    seen: u64 = 0,
    floors: [tile_cells]i16 = undefined,
    fences: [tile_cells]u2 = undefined,
};

var crew: [walkers]Walker = @splat(.{});
var search: Search = .{};
var turn: usize = 0;
var tiles: [tile_most]Tile = @splat(.{});
var tick_now: u64 = 0;
var tiles_left: usize = 0;
var local_left: usize = 0;
var local_cost: [window_cells]u32 = undefined;
var local_came: [window_cells]u8 = undefined;
var local_heap: Heap(window_cells * 2) = .{};

pub fn bytes() usize {
    return @sizeOf(@TypeOf(spots)) + @sizeOf(@TypeOf(busy)) + @sizeOf(@TypeOf(dry)) + @sizeOf(@TypeOf(links)) * 2 + @sizeOf(@TypeOf(parts)) + @sizeOf(@TypeOf(crew)) + @sizeOf(Search) + @sizeOf(@TypeOf(tiles)) + @sizeOf(@TypeOf(floors)) + @sizeOf(@TypeOf(fences)) + @sizeOf(@TypeOf(local_cost)) + @sizeOf(@TypeOf(local_came)) + @sizeOf(@TypeOf(local_heap));
}

pub fn refresh() void {
    if (stage == .done) links = first_links;

    crew = @splat(.{});
    search.who = null;
}

pub fn reset() void {
    stage = .idle;
    pieces = &.{};
    main_part = no_part;
    crew = @splat(.{});
    search.who = null;
    tick_now = 0;

    for (&tiles) |*t| {
        t.key = std.math.maxInt(u32);
        t.seen = 0;
    }
}

pub fn ready() bool {
    return stage == .done;
}

pub fn prepare(world: []const map.Piece, span: f32) void {
    if (stage == .idle or world.ptr != pieces.ptr or world.len != pieces.len or span != reach or built_map != terrain.current) {
        reset();
        pieces = world;
        reach = span;
        cell = span * 2 / n;
        built_map = terrain.current;
        rows_done = 0;
        stage = .spots;
        grid.prepare(world);
        nav.prepare(world, 0);
    }

    if (stage == .done) return;

    const end = @min(n, rows_done + rows_per_call);

    for (rows_done..end) |z| {
        for (0..n) |x| if (stage == .spots) settle(x, z) else join(x, z);
    }

    rows_done = end;

    if (rows_done < n) return;

    rows_done = 0;

    if (stage == .spots) {
        stage = .links;

        return;
    }

    sort();
    first_links = links;
    stage = .done;
}

fn corner(x: usize, z: usize) Vec3 {
    return .{ .x = -reach + @as(f32, @floatFromInt(x)) * cell, .z = -reach + @as(f32, @floatFromInt(z)) * cell };
}

fn settle(x: usize, z: usize) void {
    const i = z * n + x;
    const at = corner(x, z);
    var near = grid.rect(pieces, .{ .min_x = at.x - 1, .min_z = at.z - 1, .max_x = at.x + cell + 1, .max_z = at.z + cell + 1 });

    spots[i] = no_spot;
    busy[i] = near.next() != null;

    var best: f32 = 1e9;
    var low: f32 = 1e9;

    for (shifts, 0..) |s, k| {
        const px = at.x + (0.5 + s[0]) * cell;
        const pz = at.z + (0.5 + s[1]) * cell;
        const y = nav.standOn(pieces, px, pz);

        low = @min(low, if (terrain.footing(px, pz) == .ground) y else shut_low);

        if (y < -1e8) continue;

        const off = @min(terrain.roadDistance(px, pz), 6) + @as(f32, if (k == 0) 0 else 1);

        if (off >= best) continue;

        best = off;
        spots[i] = @intCast(k);
    }

    dry[i] = !busy[i] and low > dry_above + if (terrain.sea()) |s| s.level else movement.kill_y;
}

fn flatSpot(i: usize) Vec3 {
    const at = corner(i % n, i / n);
    const s = shifts[spots[i]];

    return .{ .x = at.x + (0.5 + s[0]) * cell, .z = at.z + (0.5 + s[1]) * cell };
}

fn spotOf(i: usize) Vec3 {
    const at = flatSpot(i);

    return .{ .x = at.x, .y = terrain.tread(at.x, at.z), .z = at.z };
}

fn beside(i: usize, k: usize) ?usize {
    const x = @as(i32, @intCast(i % n)) + ways[k][0];
    const z = @as(i32, @intCast(i / n)) + ways[k][1];

    if (x < 0 or z < 0 or x >= n or z >= n) return null;

    return @intCast(z * n + x);
}

fn join(x: usize, z: usize) void {
    const i = z * n + x;

    links[i] = @splat(no_link);
    parts[i] = no_part;

    if (spots[i] == no_spot) return;

    for (0..4) |k| {
        const j = beside(i, k) orelse continue;

        if (spots[j] == no_spot) continue;

        links[i][k] = price(spotOf(i), spotOf(j), busy[i] or busy[j]);
    }
}

fn wetAt(x: f32, z: f32) bool {
    return terrain.footing(x, z) == .shut or terrain.waterSurface(x, z) != null or terrain.height(x, z) < movement.kill_y + 6;
}

fn price(a: Vec3, b: Vec3, built_up: bool) u8 {
    const to = b.sub(a);
    const len = to.flatLength();
    const legs = 8;
    const leg = len / legs;
    var cost: f32 = 0;
    var last = a.y;

    for (1..legs + 1) |k| {
        const p = a.add(to.scale(@as(f32, @floatFromInt(k)) / legs));

        if (terrain.footing(p.x, p.z) == .shut or (!built_up and wetAt(p.x, p.z))) return no_link;

        const y = terrain.tread(p.x, p.z);
        const rise = @abs(y - last);
        const road: f32 = if (terrain.roadDistance(p.x, p.z) < 6) 0.8 else 1;

        cost += leg * road + rise * 0.8 + @max(0, rise - leg * 0.9) * 6;
        last = y;
    }

    if (built_up) {
        const shut_lines = blockage(a, b);

        if (shut_lines == lines) return barrier;

        cost = cost * 1.3 + wall_toll * @as(f32, @floatFromInt(shut_lines));
    }

    return @intFromFloat(std.math.clamp(cost / unit, 1, 250));
}

fn blockage(a: Vec3, b: Vec3) usize {
    if (!walled(a, b)) return 0;

    const line = b.sub(a);
    const side = (Vec3{ .x = -line.z, .z = line.x }).normalize();
    var shut_lines: usize = 1;

    for ([_]f32{ -0.4, -0.2, 0.2, 0.4 }) |share| {
        const shift = side.scale(share * cell);
        const enter = a.add(shift);
        const leave = b.add(shift);

        shut_lines += @intFromBool(walled(enter, leave) or walled(a, enter) or walled(leave, b));
    }

    return shut_lines;
}

fn walled(a: Vec3, b: Vec3) bool {
    const line = b.sub(a);
    const parts_of = 4;
    var from: Vec3 = .{ .x = a.x, .y = terrain.tread(a.x, a.z) + chest, .z = a.z };

    for (1..parts_of + 1) |k| {
        const at = a.add(line.scale(@as(f32, @floatFromInt(k)) / parts_of));
        const next: Vec3 = .{ .x = at.x, .y = terrain.tread(at.x, at.z) + chest, .z = at.z };
        const way = next.sub(from);
        const len = way.length();

        if (movement.raycast(pieces, from, way.scale(1 / @max(len, 0.01)), len) != null) return true;

        from = next;
    }

    return false;
}

fn linkCost(i: usize, k: usize) u8 {
    if (k < 4) return links[i][k];

    const j = beside(i, k) orelse return no_link;

    return links[j][k - 4];
}

fn sort() void {
    var next: u16 = 0;
    var most: usize = 0;

    main_part = no_part;

    for (0..cells) |start| {
        if (spots[start] == no_spot or parts[start] != no_part) continue;

        var count: usize = 0;

        search.heap.len = 0;
        search.heap.push(0, @intCast(start));
        parts[start] = next;

        while (search.heap.pop()) |at| {
            count += 1;

            for (0..8) |k| {
                const j = beside(at, k) orelse continue;

                if (linkCost(at, k) == no_link or parts[j] != no_part) continue;

                parts[j] = next;
                search.heap.push(0, @intCast(j));
            }
        }

        if (count > most) {
            most = count;
            main_part = next;
        }

        next += 1;
    }

    search.heap.len = 0;
}

fn cellAt(x: f32, z: f32) ?usize {
    const cx = @floor((x + reach) / cell);
    const cz = @floor((z + reach) / cell);

    if (cx < 0 or cz < 0 or cx >= n or cz >= n) return null;

    return @as(usize, @intFromFloat(cz)) * n + @as(usize, @intFromFloat(cx));
}

fn nodeNear(pos: Vec3) ?usize {
    const at = cellAt(pos.x, pos.z) orelse return null;

    if (spots[at] != no_spot and parts[at] == main_part and clear(pos, flatSpot(at))) return at;

    var best: ?usize = null;
    var least: f32 = 1e9;

    for (0..9) |k| {
        const i = if (k == 8) at else beside(at, k) orelse continue;

        if (spots[i] == no_spot or parts[i] != main_part) continue;

        const to = flatSpot(i).sub(pos);
        const d = to.flatLength() + @as(f32, if (clear(pos, flatSpot(i))) 0 else if (walled(pos, spotOf(i))) 80 else 6);

        if (d >= least) continue;

        least = d;
        best = i;
    }

    return best;
}

fn clear(from: Vec3, to: Vec3) bool {
    const line = to.sub(from);
    const count: usize = @intFromFloat(@max(1, @ceil(line.flatLength() / 2.5)));

    for (1..count + 1) |k| {
        const p = from.add(line.scale(@as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(count))));
        const i = cellAt(p.x, p.z) orelse return false;

        if (busy[i] or (!dry[i] and wetAt(p.x, p.z))) return false;
    }

    return true;
}

pub fn floorAt(x: f32, z: f32) ?Vec3 {
    if (!ready() or cellAt(x, z) == null) return null;

    const y = nav.standOn(pieces, x, z);

    return if (y < -1e8) null else .{ .x = x, .y = y, .z = z };
}

pub fn beaten(pos: Vec3) bool {
    if (!ready()) return false;

    const at = cellAt(pos.x, pos.z) orelse return false;

    for (0..9) |k| {
        const i = if (k == 0) at else beside(at, k - 1) orelse continue;

        if (spots[i] == no_spot or parts[i] != main_part) continue;

        if (clear(pos, flatSpot(i)) or !walled(pos, spotOf(i))) return true;
    }

    return false;
}

pub fn reaches(pos: Vec3) bool {
    if (!ready()) return false;

    const at = cellAt(pos.x, pos.z) orelse return false;
    const own = spots[at] != no_spot and parts[at] == main_part;

    if (own and clear(pos, flatSpot(at))) return true;

    const node = nodeNear(pos) orelse return false;

    if (!busy[at] and !busy[node]) return clear(pos, flatSpot(node));

    var out: [step_most]Vec3 = undefined;

    tiles_left = tile_most;

    return local(pos, spotOf(node), &out) == .there;
}

pub fn detour(pos: Vec3, pick: f32) ?Vec3 {
    const from = pick * std.math.tau;

    for (0..8) |k| {
        const way = math.flatDir(from + @as(f32, @floatFromInt(k)) * std.math.tau / 8);
        const spot = pos.add(way.scale(2));
        const y = nav.standOn(pieces, spot.x, spot.z);

        if (y > pos.y - drop and y < pos.y + 3) return way;
    }

    return null;
}

pub fn think(tick: u64) void {
    if (!ready() or tick_now == tick + 1) return;

    tick_now = tick + 1;
    tiles_left = tiles_per_tick;
    local_left = 1;

    if (search.who == null) {
        for (0..walkers) |k| {
            const i = (turn + k) % walkers;

            if (!crew[i].waiting) continue;

            turn = i + 1;
            search.who = i;
            search.heap.len = 0;
            search.cost = @splat(std.math.maxInt(u32));
            search.closed = @splat(false);
            search.cost[search_from[i]] = 0;
            search.from = search_from[i];
            search.to = search_to[i];
            search.heap.push(guess(search.from, search.to), @intCast(search.from));

            break;
        }
    }

    if (search.who) |i| dig(i);
}

var search_from: [walkers]usize = @splat(0);
var search_to: [walkers]usize = @splat(0);

fn guess(a: usize, b: usize) u32 {
    const dx: f32 = @floatFromInt(@as(i32, @intCast(a % n)) - @as(i32, @intCast(b % n)));
    const dz: f32 = @floatFromInt(@as(i32, @intCast(a / n)) - @as(i32, @intCast(b / n)));

    return @intFromFloat(@sqrt(dx * dx + dz * dz) * cell / unit);
}

fn dig(who: usize) void {
    const s = &search;
    var left: usize = pops_per_tick;

    while (left > 0) : (left -= 1) {
        const at: usize = s.heap.pop() orelse {
            crew[who].waiting = false;
            crew[who].planned = true;
            crew[who].count = 0;
            s.who = null;

            return;
        };

        if (at == s.to) return finish(who);

        if (s.closed[at]) continue;

        s.closed[at] = true;

        for (0..8) |k| {
            const price_of = linkCost(at, k);

            if (price_of == no_link) continue;

            const j = beside(at, k) orelse continue;
            const cost = s.cost[at] + if (price_of == barrier) @as(u32, barrier_toll) else price_of;

            if (cost >= s.cost[j]) continue;

            s.cost[j] = cost;
            s.came[j] = @intCast(k);
            s.heap.push(cost + guess(j, s.to), @intCast(j));
        }
    }
}

fn finish(who: usize) void {
    const s = &search;
    const w = &crew[who];
    var length: usize = 0;
    var at = s.to;

    while (at != s.from) : (length += 1) at = beside(at, (s.came[at] + 4) % 8).?;

    at = s.to;

    var i = length;

    while (at != s.from) {
        i -= 1;

        if (i < hop_most) w.hops[i] = @intCast(at);

        at = beside(at, (s.came[at] + 4) % 8).?;
    }

    w.count = @intCast(@min(length, hop_most));
    w.at = 0;
    w.leg = 0xff;
    w.waiting = false;
    w.planned = true;
    w.step_count = 0;
    s.who = null;
}

pub fn forget(who: usize) void {
    if (search.who == who) search.who = null;

    crew[who] = .{};
}

pub fn trapped(who: usize) bool {
    const w = &crew[who];

    if (w.balks < 2) return false;

    w.balks = 0;

    return true;
}

pub fn toward(who: usize, pos: Vec3, goal: Vec3) ?Vec3 {
    if (!ready()) return null;

    const w = &crew[who];
    const far = goal.sub(pos).flatLength();

    if (goal.sub(w.goal).flatLength() > 5 or (!w.planned and !w.waiting)) {
        if (search.who == who) search.who = null;

        w.goal = goal;
        w.waiting = false;
        w.leg = 0xff;
        plan(who, pos, goal, far);
    }

    if (w.waiting and w.count == 0) return if (clear(pos, goal)) goal else null;

    while (w.at < w.count and flatSpot(w.hops[w.at]).sub(pos).flatLength() < hop_reach) w.at += 1;

    if (!w.waiting and w.count > 0 and w.at >= w.count and far > near_goal * 2) {
        w.planned = false;
        w.count = 0;

        return goal;
    }

    var target = goal;

    if (far > near_goal and w.at < w.count) {
        target = spotOf(w.hops[w.at]);

        var k = @min(w.count - 1, w.at + 2);

        while (k > w.at) : (k -= 1) {
            const spot = spotOf(w.hops[k]);

            if (spot.sub(pos).flatLength() > look_ahead or !clear(pos, spot)) continue;

            target = spot;
            w.at = k;

            break;
        }
    }

    if (!w.waiting and stalled(w, pos)) {
        w.balks = if (pos.sub(w.balk).flatLength() < 14) w.balks +| 1 else 1;
        w.balk = pos;
        dearer(w, pos);
        w.planned = false;
    }

    if (clear(pos, target)) {
        w.step_count = 0;

        return target;
    }

    return around(w, pos, target);
}

fn plan(who: usize, pos: Vec3, goal: Vec3, far: f32) void {
    const w = &crew[who];

    if (far <= near_goal) {
        w.planned = true;
        w.count = 0;

        return;
    }

    const from = nodeNear(pos);
    const to = nodeNear(goal);

    if (from == null or to == null or from.? == to.?) {
        w.planned = true;
        w.count = 0;

        return;
    }

    search_from[who] = from.?;
    search_to[who] = to.?;
    w.waiting = true;
}

fn around(w: *Walker, pos: Vec3, target: Vec3) Vec3 {
    while (w.step_at < w.step_count and w.steps[w.step_at].sub(pos).flatLength() < 0.7) w.step_at += 1;

    const stale = w.step_at >= w.step_count or tick_now -% w.step_tick > 100 or target.sub(w.step_to).flatLength() > 4;

    if (stale and local_left > 0) {
        local_left -= 1;

        var out: [step_most]Vec3 = undefined;

        switch (local(pos, target, &out)) {
            .there, .part => {
                w.steps = out;
                w.step_count = local_count;
                w.step_at = 0;
                w.step_tick = tick_now;
                w.step_to = target;
                w.fails = 0;
            },
            .building => {},
            .stuck => {
                w.fails +|= 1;

                if (w.fails > 8) {
                    dearer(w, pos);
                    w.planned = false;
                    w.fails = 0;
                }
            },
        }
    }

    return if (w.step_at < w.step_count) w.steps[w.step_at] else target;
}

fn stalled(w: *Walker, pos: Vec3) bool {
    const away = tick_now -% w.asked > 60;

    w.asked = tick_now;

    if (w.at >= w.count) return false;

    const left = flatSpot(w.hops[w.at]).sub(pos).flatLength();

    if (away or w.leg != w.at or left < w.leg_least - 1) {
        w.leg = w.at;
        w.leg_tick = tick_now;
        w.leg_least = left;

        return false;
    }

    return tick_now -% w.leg_tick > leg_patience;
}

fn dearer(w: *const Walker, pos: Vec3) void {
    if (w.at >= w.count) return;

    const to: usize = w.hops[w.at];
    const from: usize = if (w.at > 0) w.hops[w.at - 1] else nodeNear(pos) orelse to;

    for (0..8) |k| {
        const near = beside(to, k) orelse continue;
        const link = if (k < 4) &links[to][k] else &links[near][k - 4];

        if (link.* >= barrier) continue;

        link.* = if (near == from and link.* > 200) barrier else @min(250, link.* +| if (near == from) @as(u8, 160) else 50);
    }
}

fn floorTile(tx: i32, tz: i32) ?*const Tile {
    const key = @as(u32, @intCast(tx + 1024)) << 16 | @as(u32, @intCast(tz + 1024));
    var oldest: *Tile = &tiles[0];

    for (&tiles) |*t| {
        if (t.key == key) {
            t.seen = tick_now;

            return t;
        }

        if (t.seen < oldest.seen) oldest = t;
    }

    if (tiles_left == 0) return null;

    tiles_left -= 1;
    oldest.key = key;
    oldest.seen = tick_now;

    for (0..tile_cells) |i| {
        const x = @as(f32, @floatFromInt(tx * tile_side + @as(i32, @intCast(i % tile_side)))) + 0.5;
        const z = @as(f32, @floatFromInt(tz * tile_side + @as(i32, @intCast(i / tile_side)))) + 0.5;
        const y = nav.standOn(pieces, x, z);

        oldest.fences[i] = 0;

        if (y < -1e8) {
            oldest.floors[i] = shut;

            continue;
        }

        const soil: i16 = if (y - terrain.tread(x, z) < 0.02) 1 else 0;

        oldest.floors[i] = @as(i16, @intFromFloat(std.math.clamp(y * fine, -32000, 32000))) & ~@as(i16, 1) | soil;
        oldest.fences[i] = @as(u2, @intFromBool(fenced(x + 0.5, y, z))) | @as(u2, @intFromBool(fenced(x, y, z + 0.5))) << 1;
    }

    return oldest;
}

fn fenced(x: f32, y: f32, z: f32) bool {
    const foot = geom.Rect.around(.{ .x = x, .y = y, .z = z }, movement.radius);
    var near = grid.rect(pieces, foot);

    while (near.next()) |p| {
        const top = p.shape.topOver(foot) orelse continue;

        if (top > y + climb and p.shape.bottom() < y + chest) return true;
    }

    return false;
}

const Outcome = enum { there, part, building, stuck };

var floors: [window_cells]i16 = undefined;
var fences: [window_cells]u2 = undefined;
var local_count: u8 = 0;

fn local(from: Vec3, to: Vec3, out: *[step_most]Vec3) Outcome {
    const half = window / 2;
    const ox: i32 = @as(i32, @intFromFloat(@floor(from.x))) - half;
    const oz: i32 = @as(i32, @intFromFloat(@floor(from.z))) - half;
    const first_x = @divFloor(ox, tile_side);
    const first_z = @divFloor(oz, tile_side);
    var missing = false;
    var tz = first_z;

    local_count = 0;

    while (tz * tile_side < oz + window) : (tz += 1) {
        var tx = first_x;

        while (tx * tile_side < ox + window) : (tx += 1) {
            const tile = floorTile(tx, tz) orelse {
                missing = true;

                continue;
            };

            for (0..tile_side) |r| {
                const z = tz * tile_side + @as(i32, @intCast(r)) - oz;

                if (z < 0 or z >= window) continue;

                for (0..tile_side) |q| {
                    const x = tx * tile_side + @as(i32, @intCast(q)) - ox;

                    if (x < 0 or x >= window) continue;

                    const i: usize = @intCast(z * window + x);

                    floors[i] = tile.floors[r * tile_side + q];
                    fences[i] = tile.fences[r * tile_side + q];
                }
            }
        }
    }

    if (missing) return .building;

    const start = (openNear(from, ox, oz, 2, true) orelse openNear(from, ox, oz, 2, false)) orelse return .stuck;
    const line = to.sub(from);
    const pull = @min(1, @as(f32, half - 4) / @max(line.flatLength(), 0.01));
    const aim = from.add(line.scale(pull));
    const goal = openNear(aim, ox, oz, 5, false) orelse return .stuck;

    if (goal == start) {
        out[0] = to;
        local_count = 1;

        return .there;
    }

    local_cost = @splat(std.math.maxInt(u32));
    local_heap.len = 0;
    local_cost[start] = 0;
    local_heap.push(crow(start, goal), @intCast(start));

    var best = start;
    var least = crow(start, goal);

    while (local_heap.pop()) |id| {
        const at: usize = id;

        if (at == goal) {
            best = goal;

            break;
        }

        const left = crow(at, goal);

        if (left < least) {
            least = left;
            best = at;
        }

        const x: i32 = @intCast(at % window);
        const z: i32 = @intCast(at / window);

        for (ways, 0..) |way, k| {
            const px = x + way[0];
            const pz = z + way[1];

            if (px < 0 or pz < 0 or px >= window or pz >= window) continue;

            const j: usize = @intCast(pz * window + px);

            if (!stride(at, j)) continue;

            const slant = way[0] != 0 and way[1] != 0;

            if (slant) {
                const across: usize = @intCast(z * window + px);
                const along: usize = @intCast(pz * window + x);

                if (!stride(at, across) or !stride(at, along) or !stride(across, j) or !stride(along, j)) continue;
            }

            const rise: u32 = @intCast(@divTrunc(@abs(@as(i32, floors[j]) - floors[at]), 8));
            const cost = local_cost[at] + @as(u32, if (slant) 14 else 10) + rise;

            if (cost >= local_cost[j]) continue;

            local_cost[j] = cost;
            local_came[j] = @intCast(k);
            local_heap.push(cost + crow(j, goal), @intCast(j));
        }
    }

    if (best == start) return .stuck;

    if (best != goal and least * 10 > crow(start, goal) * 8) return .stuck;

    trace(start, best, ox, oz, out);

    if (best == goal and pull >= 1 and local_count < step_most) {
        out[local_count] = to;
        local_count += 1;
    }

    return if (best == goal) .there else .part;
}

fn crow(a: usize, b: usize) u32 {
    const dx = @abs(@as(i32, @intCast(a % window)) - @as(i32, @intCast(b % window)));
    const dz = @abs(@as(i32, @intCast(a / window)) - @as(i32, @intCast(b / window)));

    return 10 * @max(dx, dz) + 4 * @min(dx, dz);
}

fn parted(a: usize, b: usize) bool {
    return if (b == a + 1) fences[a] & 1 != 0 else b == a + window and fences[a] & 2 != 0;
}

fn stride(a: usize, b: usize) bool {
    if (floors[a] == shut or floors[b] == shut or parted(@min(a, b), @max(a, b))) return false;

    const rise = @as(f32, @floatFromInt(@as(i32, floors[b]) - floors[a])) / fine;
    const soil = floors[a] & 1 != 0 and floors[b] & 1 != 0;

    return rise <= @as(f32, if (soil) 1.6 else climb) and -rise <= drop;
}

fn openNear(pos: Vec3, ox: i32, oz: i32, span: i32, unwalled: bool) ?usize {
    const cx = @as(i32, @intFromFloat(@floor(pos.x))) - ox;
    const cz = @as(i32, @intFromFloat(@floor(pos.z))) - oz;
    var best: ?usize = null;
    var least: f32 = 1e9;
    var z = @max(0, cz - span);

    while (z <= @min(window - 1, cz + span)) : (z += 1) {
        var x = @max(0, cx - span);

        while (x <= @min(window - 1, cx + span)) : (x += 1) {
            const i: usize = @intCast(z * window + x);

            if (floors[i] == shut) continue;

            const dx: f32 = @floatFromInt(x - cx);
            const dz: f32 = @floatFromInt(z - cz);
            const dy = @as(f32, @floatFromInt(floors[i])) / fine - pos.y;
            const d = dx * dx + dz * dz + dy * dy * 0.6;

            if (d >= least) continue;
            if (unwalled and behindWall(pos, ox + x, oz + z)) continue;

            least = d;
            best = i;
        }
    }

    return best;
}

fn behindWall(pos: Vec3, x: i32, z: i32) bool {
    const from = pos.add(.{ .y = chest });
    const way: Vec3 = .{ .x = @as(f32, @floatFromInt(x)) + 0.5 - pos.x, .z = @as(f32, @floatFromInt(z)) + 0.5 - pos.z };
    const len = way.length();

    if (len < 0.05) return false;

    return movement.raycast(pieces, from, way.scale(1 / len), len) != null;
}

fn trace(start: usize, goal: usize, ox: i32, oz: i32, out: *[step_most]Vec3) void {
    var path: [window_cells]u16 = undefined;
    var len: usize = 0;
    var at = goal;

    while (at != start and len < path.len) {
        path[len] = @intCast(at);
        len += 1;

        const way = ways[local_came[at]];

        at = @intCast((@as(i32, @intCast(at / window)) - way[1]) * window + @as(i32, @intCast(at % window)) - way[0]);
    }

    std.mem.reverse(u16, path[0..len]);

    var from = start;
    var i: usize = 0;

    local_count = 0;

    while (i < len and local_count < step_most - 1) {
        var pick = i;
        var k = i + 1;

        while (k < len and k < i + 18) : (k += 1) {
            if (!straight(from, path[k])) break;

            pick = k;
        }

        from = path[pick];
        i = pick + 1;
        out[local_count] = .{
            .x = @as(f32, @floatFromInt(ox + @as(i32, @intCast(from % window)))) + 0.5,
            .y = @as(f32, @floatFromInt(floors[from])) / fine,
            .z = @as(f32, @floatFromInt(oz + @as(i32, @intCast(from / window)))) + 0.5,
        };
        local_count += 1;
    }
}

fn straight(a: usize, b: usize) bool {
    const ax: f32 = @floatFromInt(a % window);
    const az: f32 = @floatFromInt(a / window);
    const dx = @as(f32, @floatFromInt(b % window)) - ax;
    const dz = @as(f32, @floatFromInt(b / window)) - az;
    const count: usize = @intFromFloat(@ceil(@max(@abs(dx), @abs(dz)) * 2));
    var last = a;

    for (1..count + 1) |k| {
        const t = @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(count));
        const x: usize = @intFromFloat(@round(ax + dx * t));
        const z: usize = @intFromFloat(@round(az + dz * t));
        const next = z * window + x;

        if (next == last) continue;

        if (!stride(last, next)) return false;

        if (x != last % window and z != last / window and (!stride(last, last / window * window + x) or !stride(last, z * window + last % window))) return false;

        last = next;
    }

    return true;
}

test "the heap hands back the cheapest entry first" {
    var h: Heap(8) = .{};

    for ([_]u32{ 5, 1, 9, 3, 7 }) |v| h.push(v, v * 10);

    for ([_]u32{ 10, 30, 50, 70, 90 }) |want| try std.testing.expectEqual(want, h.pop().?);

    try std.testing.expectEqual(@as(?u32, null), h.pop());
}

test "a walker finds its way round a long wall" {
    const previous = terrain.current;
    const box = struct {
        fn of(x: f32, z: f32, hx: f32, hz: f32) map.Piece {
            const y = terrain.height(x, z);

            return .{ .shape = .{ .box = .{ .min = .{ .x = x - hx, .y = y - 6, .z = z - hz }, .max = .{ .x = x + hx, .y = y + 6, .z = z + hz } } } };
        }
    }.of;

    terrain.current = .desert;
    terrain.configure();
    defer {
        reset();
        grid.reset();
        terrain.current = previous;
        terrain.configure();
    }

    const wall = [_]map.Piece{box(0, 0, 14, 0.5)};

    while (!ready()) prepare(&wall, 60);

    var body = movement.Player.spawn(.{ .x = 0, .y = terrain.height(0, -8), .z = -8 });
    const goal: Vec3 = .{ .x = 0, .y = terrain.height(0, 8), .z = 8 };
    var tick: u64 = 0;

    while (tick < 900 and body.pos.sub(goal).flatLength() > 1) : (tick += 1) {
        think(tick);

        const to = (toward(0, body.pos, goal) orelse continue).sub(body.pos);

        movement.step(&body, .{ .forward = 1, .yaw = std.math.atan2(to.x, to.z) }, &wall);
    }

    try std.testing.expect(body.pos.sub(goal).flatLength() <= 1);
}
