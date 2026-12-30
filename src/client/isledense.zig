const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const jobs = @import("jobs.zig");
const rich = @import("islerich.zig");
const town = @import("isletown.zig");
const strain = @import("strain.zig");

const Vec3 = shared.math.Vec3;
const parts = shared.maps.battle_parts;
const Part = parts.Part;
const identity = @import("mesh.zig").identity;
const gpa = std.heap.page_allocator;

const grades = 2;
const reach_usual = [grades]f32{ 29, 92 };
const ask = [grades]f32{ 2.1, 1.7 };
const drop = [grades]f32{ 3.0, 2.4 };
const grow_time: f32 = 0.9;
const uploads = 2;
const leap: f32 = 60;
const fine: f32 = 24;
const across = 96;
const cells_max = across * across;

pub const band: f32 = 0.8;

const State = enum(u8) { idle, wanted, busy, ready, live };
const Chunk = struct { corners: []town.Corner, faces: []u16, kind: rich.Kind };
const Item = struct { cell: u32, part: u32 };

const Grade = struct {
    grown: f32 = 0,
    state: std.atomic.Value(State) = .init(.idle),
    chunks: std.ArrayList(Chunk) = .empty,
    sheets: std.ArrayList(town.Dense) = .empty,
};

const Cell = struct {
    id: u32,
    from: u32,
    to: u32,
    box: rl.BoundingBox,
    gap: f32 = 1e9,
    top: f32 = 0,
    grade: [grades]Grade = .{ .{}, .{} },
};

var list: []Part = &.{};
var rooms: []parts.Room = &.{};
var spans: [][4]u32 = &.{};
var order: std.ArrayList(Item) = .empty;
var cells: std.ArrayList(Cell) = .empty;
var index: [cells_max]u16 = @splat(0);
var stop: std.atomic.Value(bool) = .init(false);
var hands: [4]?std.Thread = @splat(null);
var seat: ?Vec3 = null;
var last: f64 = 0;

threadlocal var building: ?*Grade = null;
threadlocal var kind: rich.Kind = .outer;

pub var triangles: u64 = 0;
pub var held: u64 = 0;

pub fn reach(k: usize) f32 {
    return reach_usual[k];
}

fn column(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / fine) + across / 2, 0, across - 1));
}

fn earlier(_: void, a: Item, b: Item) bool {
    return if (a.cell == b.cell) a.part < b.part else a.cell < b.cell;
}

pub fn load(from_spans: []const [4]u32) void {
    if (assets.mobile) return;

    unload();

    // The original mesh study tessellates every pane, brick and hinge. Use
    // the budgeted town sheets for gameplay, leaving this for art previews.
    if (strain.weak or shared.terrain.current != .battle_island or std.c.getenv("DF_PHONEMODELS") != null or std.c.getenv("DF_RICHTOWN") == null) return;

    list = gpa.dupe(Part, parts.list.items) catch return;
    rooms = gpa.dupe(parts.Room, parts.rooms.items) catch return;
    spans = gpa.dupe([4]u32, from_spans) catch return;
    index = @splat(0);

    for (list, 0..) |p, i| {
        if (p.far and p.mat != .dark) continue;
        if (p.shape == .hidden) continue;

        const id: u32 = @intCast(column((p.min.z + p.max.z) / 2) * across + column((p.min.x + p.max.x) / 2));

        order.append(gpa, .{ .cell = id, .part = @intCast(i) }) catch return;
    }

    std.mem.sort(Item, order.items, {}, earlier);

    for (order.items, 0..) |o, i| {
        const p = list[o.part];

        if (cells.items.len == 0 or cells.items[cells.items.len - 1].id != o.cell) {
            cells.append(gpa, .{ .id = o.cell, .from = @intCast(i), .to = @intCast(i), .box = .{ .min = .{ .x = p.min.x, .y = p.min.y, .z = p.min.z }, .max = .{ .x = p.max.x, .y = p.max.y, .z = p.max.z } } }) catch return;
            index[o.cell] = @intCast(cells.items.len);
        }

        const c = &cells.items[cells.items.len - 1];

        c.to = @intCast(i + 1);
        c.box.min = .{ .x = @min(c.box.min.x, p.min.x), .y = @min(c.box.min.y, p.min.y), .z = @min(c.box.min.z, p.min.z) };
        c.box.max = .{ .x = @max(c.box.max.x, p.max.x), .y = @max(c.box.max.y, p.max.y), .z = @max(c.box.max.z, p.max.z) };
    }

    stop.store(false, .release);
    seat = null;

    const spare = (std.Thread.getCpuCount() catch 2) -| 1;

    for (hands[0..std.math.clamp(spare, 1, hands.len)]) |*hand| hand.* = std.Thread.spawn(.{ .stack_size = 2 * 1024 * 1024 }, work, .{}) catch null;
}

pub fn unload() void {
    if (assets.mobile) return;

    stop.store(true, .release);

    for (&hands) |*hand| {
        if (hand.*) |h| h.join();

        hand.* = null;
    }

    for (cells.items) |*c| {
        for (&c.grade) |*g| {
            shed(g);

            for (g.chunks.items) |k| discard(k);

            g.chunks.deinit(gpa);
            g.sheets.deinit(gpa);
        }
    }

    cells.clearAndFree(gpa);
    order.clearAndFree(gpa);
    gpa.free(list);
    gpa.free(rooms);
    gpa.free(spans);
    list = &.{};
    rooms = &.{};
    spans = &.{};
    held = 0;
}

fn discard(k: Chunk) void {
    gpa.free(k.corners);
    gpa.free(k.faces);
}

fn shed(c: *Grade) void {
    for (c.sheets.items) |s| {
        held -|= s.bytes;
        town.release(s);
    }

    c.sheets.clearRetainingCapacity();
    c.grown = 0;
}

fn work() void {
    jobs.background();
    rich.begin(seal);

    while (!stop.load(.acquire)) {
        var best: ?*Cell = null;
        var which: usize = 0;
        var least: f32 = 1e9;

        for (cells.items) |*c| {
            for (&c.grade, 0..) |*g, k| {
                if (g.state.load(.acquire) != .wanted) continue;

                const rank = c.gap + @as(f32, if (k == 0) 30 else 0);

                if (rank >= least) continue;

                least = rank;
                best = c;
                which = k;
            }
        }

        const c = best orelse {
            rl.WaitTime(0.004);

            continue;
        };
        const g = &c.grade[which];

        if (g.state.cmpxchgStrong(.wanted, .busy, .acq_rel, .acquire) != null) continue;

        rich.coarse = which > 0;
        build(c, g);
        g.state.store(.ready, .release);
    }

    town.corners.clearAndFree(gpa);
    town.faces.clearAndFree(gpa);
}

fn build(c: *Cell, g: *Grade) void {
    building = g;

    for ([_]rich.Kind{ .outer, .glass, .inner }) |k| {
        if (rich.coarse and k == .inner) continue;

        kind = k;

        for (order.items[c.from..c.to]) |o| {
            const p = list[o.part];

            if (stop.load(.acquire)) return;
            if (rich.kindOf(p) != k and !(p.mat == .glass and k == .outer)) continue;

            const s = spans[p.owner];

            town.kin = list[s[0]..s[1]];
            town.rooms = rooms[s[2]..s[3]];

            if (p.far) rich.opening(p) else if (p.mat == .glass) rich.window(p, k == .glass) else rich.emit(p);
        }

        seal();
    }
}

fn seal() void {
    defer town.corners.clearRetainingCapacity();
    defer town.faces.clearRetainingCapacity();

    if (town.faces.items.len == 0) return;

    const c = building orelse return;
    const a = gpa.dupe(town.Corner, town.corners.items) catch return;
    const b = gpa.dupe(u16, town.faces.items) catch return gpa.free(a);

    c.chunks.append(gpa, .{ .corners = a, .faces = b, .kind = kind }) catch {};
}

pub fn update(eye: Vec3) void {
    if (assets.mobile or cells.items.len == 0) return;

    const now = rl.GetTime();
    const dt: f32 = @floatCast(std.math.clamp(now - last, 0, 0.05));

    if (now == last) return;

    last = now;
    step(eye, dt, uploads);

    const before = seat;

    seat = eye;

    if (before) |b| {
        if (b.sub(eye).length() < leap) return;
    }

    const until = now + @as(f64, if (before == null) 0.45 else 0.25);

    while (!settled() and rl.GetTime() < until) {
        rl.WaitTime(0.001);
        step(eye, 0, 64);
    }

    std.debug.print("island detail {d:.0} ms, {d} cells, settled {}\n", .{ (rl.GetTime() - now) * 1000, cells.items.len, settled() });

    for (cells.items) |*c| {
        for (&c.grade) |*g| {
            if (g.state.load(.acquire) == .live) g.grown = 1;
        }
    }
}

fn settled() bool {
    for (cells.items) |*c| {
        if (c.gap < reach(0) and c.grade[0].state.load(.acquire) != .live) return false;
        if (c.gap < reach(1) and c.grade[1].state.load(.acquire) != .live) return false;
    }

    return true;
}

fn step(eye: Vec3, dt: f32, most: usize) void {
    var room = most;

    for (cells.items) |*c| {
        if (c.top == 0) c.top = town.topOf(c.id);
        c.gap = town.reachTo(c.box, eye, c.top)[0];

        for (0..grades) |i| {
            const k = grades - 1 - i;
            const g = &c.grade[k];
            const edge = reach(k);

            switch (g.state.load(.acquire)) {
                .idle => if (c.gap < edge * ask[k] and (k > 0 or c.grade[1].state.load(.acquire) == .live)) g.state.store(.wanted, .release),
                .wanted, .busy => {},
                .ready => {
                    while (room > 0) {
                        const q = g.chunks.pop() orelse break;

                        room -= 1;

                        if (town.upload(q.corners, q.faces, q.kind == .inner, q.kind == .glass)) |s| {
                            held += s.bytes;
                            g.sheets.append(gpa, s) catch {};
                        }

                        discard(q);
                    }

                    if (g.chunks.items.len == 0) {
                        g.chunks.clearAndFree(gpa);
                        g.grown = 0;
                        g.state.store(.live, .release);
                    }
                },
                .live => if (c.gap > edge * drop[k] and (k == 0 or c.grade[0].state.load(.acquire) == .idle)) {
                    shed(g);
                    g.state.store(.idle, .release);
                } else {
                    if (g.grown > 0 or together(c.id, k)) g.grown = @min(1, g.grown + dt / grow_time);
                },
            }
        }
    }
}

fn span(c: *const Cell, k: usize) f32 {
    const g = &c.grade[k];

    if (g.state.load(.acquire) != .live) return 0;

    return reach(k) * shared.terrain.smooth(0, 1, g.grown);
}

fn together(id: u32, k: usize) bool {
    const corner = id / (across * 2) * (across * 2) + id % across / 2 * 2;

    for ([_]u32{ 0, 1, across, across + 1 }) |next| {
        const i = index[corner + next];

        if (i > 0 and cells.items[i - 1].grade[k].state.load(.acquire) != .live) return false;
    }

    return true;
}

pub fn hides(id: u32, inner: bool) f32 {
    if (assets.mobile or cells.items.len == 0) return 0;

    const corner = id / (across / 2) * 2 * across + id % (across / 2) * 2;
    var least: f32 = 1e9;

    for ([_]u32{ 0, 1, across, across + 1 }) |k| {
        const i = index[corner + k];

        if (i > 0) least = @min(least, span(&cells.items[i - 1], if (inner) 0 else 1));
    }

    return if (least > 1e8) 0 else least;
}

const Near = struct { gap: f32, grade: *Grade, edge: f32, hide: f32, fades: bool, top: f32 };

fn nearer(_: void, a: Near, b: Near) bool {
    return a.gap < b.gap;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, solid: bool, raining: bool) void {
    if (assets.mobile) return;
    if (solid) triangles = 0;

    var near: [320]Near = undefined;
    var n: usize = 0;

    for (cells.items) |*c| {
        const gap = town.reachTo(c.box, eye, c.top);

        if (gap[0] >= reach(grades - 1) or !gfx.boxVisible(c.box) or @import("ridgeline.zig").hides(c.box)) continue;

        for (&c.grade, 0..) |*g, k| {
            const edge = span(c, k);
            const hide = if (k == 0) 0 else span(c, k - 1);

            if (gap[0] >= edge or gap[1] < hide * band or n == near.len) continue;

            const fades = gap[1] > edge * band or gap[0] < hide;

            if (fades == solid) continue;

            near[n] = .{ .gap = gap[0], .grade = g, .edge = edge, .hide = hide, .fades = fades, .top = c.top };
            n += 1;
        }
    }

    std.mem.sort(Near, near[0..n], {}, nearer);

    const plain = r.surface orelse gfx.Surface{};

    defer r.setSurface(plain);

    for (near[0..n]) |e| {
        for (e.grade.sheets.items) |s| {
            if (!gfx.boxVisible(s.box)) continue;

            triangles += @intCast(s.mesh.triangleCount);
            r.setSurface(if (s.glass) .{ .roughness = 0.12, .metallic = 0.25 } else plain);
            if (raining) town.roofed(r, s.inner);

            if (e.fades) _ = r.drawTierFade(s.mesh, .{ .from = e.edge * band, .to = e.edge, .inner = true, .hide = e.hide, .lift = @max(0, eye.y - e.top), .indoor = raining and s.inner }) else r.draw(s.mesh, identity, true);
        }
    }
}
