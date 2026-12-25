const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const craft = @import("craft.zig");
const recipes = @import("fjordcraft.zig");
const ridgeline = @import("ridgeline.zig");
const identity = @import("mesh.zig").identity;

const Vec3 = shared.math.Vec3;
const battle = shared.maps.battle;
const ledger = shared.maps.battle_fjord_ledger;
const gpa = std.heap.page_allocator;

const cell: f32 = 32;
const across = 128;

pub const near_reach: f32 = 40;
pub const dense_reach: f32 = 150;
pub const mid_reach: f32 = 900;
const shadow_reach: f32 = 170;
const build_reach: f32 = 72;
const drop_reach: f32 = 130;
const builders = 3;
const sheets_a_frame = 2;

const Level = enum(u8) { near, dense, mid };
const Sheet = struct { mesh: rl.Mesh, box: rl.BoundingBox, buffers: [2]c_uint };
const Stage = enum(u8) { idle, building, built, shown };
const Cell = struct {
    x: f32,
    z: f32,
    from: u32,
    to: u32,
    dense: std.ArrayList(Sheet) = .empty,
    mid: std.ArrayList(Sheet) = .empty,
    near: std.ArrayList(Sheet) = .empty,
    stage: std.atomic.Value(Stage) = .init(.idle),
    hand: ?std.Thread = null,
    out: std.ArrayList(craft.Batch) = .empty,
    sent: usize = 0,
};
const Pick = struct { gap: f32, sheet: *const Sheet };
const Job = struct { cell: u32, level: Level, out: std.ArrayList(craft.Batch) = .empty };
const Item = struct { key: u32, work: u32 };

var cells: std.ArrayList(Cell) = .empty;
var order: std.ArrayList(Item) = .empty;
var jobs: std.ArrayList(Job) = .empty;
var next: std.atomic.Value(u32) = .init(0);
var sentinel: [1]u16 = .{0};
var no_buffers: [16]c_uint = @splat(0);

pub var triangles: u64 = 0;

pub fn wanted() bool {
    return !assets.mobile and std.c.getenv("DF_PHONEMODELS") == null;
}

pub fn active() bool {
    return !assets.mobile and cells.items.len > 0;
}

fn column(v: f32) u32 {
    return @intFromFloat(std.math.clamp(@floor(v / cell) + across / 2, 0, across - 1));
}

fn earlier(_: void, a: Item, b: Item) bool {
    return if (a.key == b.key) a.work < b.work else a.key < b.key;
}

pub fn load() void {
    unload();

    if (!wanted()) return;
    if (battle.current() == null or shared.terrain.current != .battle_fjord) return;

    const started = rl.GetTime();

    for (ledger.works.items, 0..) |w, i| {
        const at = w.spot();

        order.append(gpa, .{ .key = column(at[1]) * across + column(at[0]), .work = @intCast(i) }) catch return;
    }

    std.mem.sort(Item, order.items, {}, earlier);

    var from: usize = 0;

    for (order.items, 0..) |o, i| {
        if (i + 1 < order.items.len and order.items[i + 1].key == o.key) continue;

        const index: u32 = @intCast(cells.items.len);

        cells.append(gpa, .{ .x = place(o.key % across), .z = place(o.key / across), .from = @intCast(from), .to = @intCast(i + 1) }) catch return;

        for ([_]Level{ .dense, .mid }) |level| jobs.append(gpa, .{ .cell = index, .level = level }) catch return;

        from = i + 1;
    }

    next.store(0, .monotonic);

    var hands: [12]?std.Thread = @splat(null);
    const cpus = std.Thread.getCpuCount() catch 4;

    for (hands[0..@min(hands.len, cpus -| 1)]) |*hand| hand.* = std.Thread.spawn(.{ .stack_size = 4 * 1024 * 1024 }, work, .{}) catch null;

    work();

    for (hands) |hand| if (hand) |h| h.join();

    var total: [3]usize = @splat(0);

    for (jobs.items) |*job| {
        const c = &cells.items[job.cell];
        const list = if (job.level == .mid) &c.mid else &c.dense;

        for (job.out.items) |*b| {
            total[@backingInt(job.level)] += b.faces.items.len / 3;
            upload(list, b);
            release(b);
        }

        job.out.deinit(gpa);
    }

    std.debug.print("craft yard {d:.0} ms, {d} works, {d} cells, triangles {any}\n", .{ (rl.GetTime() - started) * 1000, ledger.works.items.len, cells.items.len, total });
    jobs.clearAndFree(gpa);
}

fn release(b: *craft.Batch) void {
    b.corners.deinit(gpa);
    b.faces.deinit(gpa);
}

fn build(c: *const Cell, level: Level, out: *std.ArrayList(craft.Batch)) void {
    craft.out = out;
    craft.fast = level == .mid;
    craft.coarse = level == .dense;

    for (order.items[c.from..c.to]) |o| recipes.build(ledger.works.items[o.work]);
}

fn work() void {
    while (true) {
        const i = next.fetchAdd(1, .monotonic);

        if (i >= jobs.items.len) break;

        const job = &jobs.items[i];

        build(&cells.items[job.cell], job.level, &job.out);
    }

    craft.finish();
}

fn detail(c: *Cell) void {
    build(c, .near, &c.out);
    craft.finish();
    c.stage.store(.built, .release);
}

fn clear(list: *std.ArrayList(Sheet)) void {
    for (list.items) |s| {
        rlgl.rlUnloadVertexArray(s.mesh.vaoId);

        for (s.buffers) |b| rlgl.rlUnloadVertexBuffer(b);
    }

    list.clearAndFree(gpa);
}

fn drop(c: *Cell) void {
    if (c.hand) |hand| hand.join();

    for (c.out.items) |*b| release(b);

    c.hand = null;
    c.out.clearAndFree(gpa);
    c.sent = 0;
    clear(&c.near);
    c.stage.store(.idle, .monotonic);
}

pub fn unload() void {
    for (cells.items) |*c| {
        drop(c);
        clear(&c.dense);
        clear(&c.mid);
    }

    cells.clearAndFree(gpa);
    order.clearAndFree(gpa);
}

fn tend(eye: Vec3) void {
    var busy: usize = 0;
    var pick: ?*Cell = null;
    var best: f32 = build_reach;
    var left: usize = sheets_a_frame;

    for (cells.items) |*c| {
        const gap = gapTo(c, eye);

        switch (c.stage.load(.acquire)) {
            .idle => if (gap < best) {
                best = gap;
                pick = c;
            },
            .building => busy += 1,
            .built => while (left > 0) : (left -= 1) {
                if (c.sent == c.out.items.len) {
                    if (c.hand) |hand| hand.join();

                    c.hand = null;
                    c.out.clearAndFree(gpa);
                    c.sent = 0;
                    c.stage.store(.shown, .monotonic);

                    break;
                }

                upload(&c.near, &c.out.items[c.sent]);
                release(&c.out.items[c.sent]);
                c.out.items[c.sent] = .{};
                c.sent += 1;
            },
            .shown => if (gap > drop_reach) drop(c),
        }
    }

    const c = pick orelse return;

    if (busy >= builders) return;

    c.stage.store(.building, .monotonic);
    c.hand = std.Thread.spawn(.{ .stack_size = 4 * 1024 * 1024 }, detail, .{c}) catch null;

    if (c.hand == null) c.stage.store(.idle, .monotonic);
}

fn place(i: u32) f32 {
    return (@as(f32, @floatFromInt(i)) - across / 2) * cell;
}

fn upload(list: *std.ArrayList(Sheet), b: *const craft.Batch) void {
    if (b.faces.items.len == 0) return;

    var m = std.mem.zeroes(rl.Mesh);
    const stride = @sizeOf(craft.Corner);

    m.vaoId = rlgl.rlLoadVertexArray();
    _ = rlgl.rlEnableVertexArray(m.vaoId);

    const vertex = rlgl.rlLoadVertexBuffer(b.corners.items.ptr, @intCast(b.corners.items.len * stride), false);

    rlgl.rlSetVertexAttribute(0, 3, rlgl.RL_FLOAT, false, stride, 0);
    rlgl.rlEnableVertexAttribute(0);
    rlgl.rlSetVertexAttribute(2, 3, 0x1400, true, stride, 12);
    rlgl.rlEnableVertexAttribute(2);
    rlgl.rlSetVertexAttribute(3, 4, rlgl.RL_UNSIGNED_BYTE, true, stride, 16);
    rlgl.rlEnableVertexAttribute(3);

    const index = rlgl.rlLoadVertexBufferElement(b.faces.items.ptr, @intCast(b.faces.items.len * 2), false);

    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();
    m.vertexCount = @intCast(b.corners.items.len);
    m.triangleCount = @intCast(b.faces.items.len / 3);
    m.indices = &sentinel;
    m.vboId = &no_buffers;

    var box: rl.BoundingBox = .{ .min = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, .max = .{ .x = -1e9, .y = -1e9, .z = -1e9 } };

    for (b.corners.items) |c| {
        box.min = .{ .x = @min(box.min.x, c.x), .y = @min(box.min.y, c.y), .z = @min(box.min.z, c.z) };
        box.max = .{ .x = @max(box.max.x, c.x), .y = @max(box.max.y, c.y), .z = @max(box.max.z, c.z) };
    }

    list.append(gpa, .{ .mesh = m, .box = box, .buffers = .{ vertex, index } }) catch {};
}

fn gapTo(s: *const Cell, eye: Vec3) f32 {
    const dx = @max(0, s.x - eye.x, eye.x - s.x - cell);
    const dy = @max(0, eye.y - 45);
    const dz = @max(0, s.z - eye.z, eye.z - s.z - cell);

    return @sqrt(dx * dx + dy * dy + dz * dz);
}

fn nearer(_: void, a: Pick, b: Pick) bool {
    return a.gap < b.gap;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!active() or r.skip or @import("render.zig").skip & 16 != 0) return;

    const shadow = r.phase == .shadow;
    var list: [512]Pick = undefined;
    var n: usize = 0;

    if (!shadow) tend(eye);

    for (cells.items) |*c| {
        const gap = gapTo(c, eye);

        if (gap > if (shadow) shadow_reach else mid_reach) continue;

        const fine = gap <= near_reach and c.stage.load(.monotonic) == .shown;
        const wants = if (shadow or gap > dense_reach) c.mid.items else if (fine) c.near.items else c.dense.items;

        for (wants) |*s| {
            if (!shadow and (!gfx.boxVisible(s.box) or ridgeline.hides(s.box))) continue;
            if (n == list.len) break;

            list[n] = .{ .gap = gap, .sheet = s };
            n += 1;
        }
    }

    if (shadow) {
        for (list[0..n]) |e| r.draw(e.sheet.mesh, identity, true);

        return;
    }

    std.mem.sort(Pick, list[0..n], {}, nearer);
    triangles = 0;
    r.setDeco(true);
    r.beginWorldBatch();

    for (list[0..n]) |e| {
        triangles += @intCast(e.sheet.mesh.triangleCount);
        r.draw(e.sheet.mesh, identity, true);
    }

    r.endWorldBatch();
    r.setDeco(false);
}
