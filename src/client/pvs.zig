const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const assets = @import("assets.zig");
const vishash = @import("vishash.zig");

const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const world = shared.world;
const grid = shared.grid;
const BattleGrid = vishash.BattleGrid;

const cell: f32 = 32;
const reach: f32 = 420;
const eye_h: f32 = 1.7;
const high_eye: f32 = 7;
const min_occluder: f32 = 3.5;
const magic: u32 = 0x31535650;

const Header = extern struct {
    magic: u32,
    n: u32,
    origin: f32,
    pieces: u32,
    hash: u64,
};

var origin_x: f32 = 0;
var origin_z: f32 = 0;
var n: usize = 0;
var bits: []u64 = &.{};
var words: usize = 0;
var ready = false;
var battle = false;

fn index(x: f32, z: f32) ?usize {
    const step = if (battle) BattleGrid.cell else cell;
    const fx = @floor((x - origin_x) / step);
    const fz = @floor((z - origin_z) / step);

    if (fx < 0 or fz < 0) return null;

    const ix: usize = @intFromFloat(fx);
    const iz: usize = @intFromFloat(fz);

    if (ix >= n or iz >= n) return null;

    return iz * n + ix;
}

fn center(i: usize) [2]f32 {
    const ix: f32 = @floatFromInt(i % n);
    const iz: f32 = @floatFromInt(i / n);

    return .{ origin_x + (ix + 0.5) * cell, origin_z + (iz + 0.5) * cell };
}

fn ground(x: f32, z: f32) f32 {
    return terrain.height(x, z);
}

fn clear(a: Vec3, b: Vec3) bool {
    const d = b.sub(a);
    const len = d.length();

    if (len < 0.5) return true;

    const dir = d.scale(1 / len);
    var t: f32 = 6;

    while (t < len - 2) : (t += 6) {
        const p = a.add(dir.scale(t));

        if (p.y < ground(p.x, p.z) - 0.5) return false;
    }

    var near = grid.ray(world.pieces, a, dir, len - 0.3);

    while (near.next()) |piece| {
        const b2 = piece.shape.bounds();

        if (b2.max.y - b2.min.y < min_occluder) continue;

        if (piece.shape.raycast(a, dir, len - 0.3) != null) return false;
    }

    return true;
}

fn sees(from: usize, to: usize) bool {
    if (from == to) return true;

    const a = center(from);
    const b = center(to);
    const dx = b[0] - a[0];
    const dz = b[1] - a[1];

    if (@abs(dx) <= cell * 1.5 and @abs(dz) <= cell * 1.5) return true;

    if (dx * dx + dz * dz > (reach + cell) * (reach + cell)) return true;

    const q = cell * 0.32;
    const eyes = [_][2]f32{ .{ 0, 0 }, .{ -q, -q }, .{ q, -q }, .{ -q, q }, .{ q, q } };
    const targets = [_][2]f32{ .{ 0, 0 }, .{ -q, -q }, .{ q, -q }, .{ -q, q }, .{ q, q } };
    const lifts = [_]f32{ 1.5, 12 };

    for (lifts) |lift| {
        for (targets) |t| {
            const tx = b[0] + t[0];
            const tz = b[1] + t[1];
            const goal = Vec3{ .x = tx, .y = ground(tx, tz) + lift, .z = tz };

            for (eyes) |e| {
                const ex = a[0] + e[0];
                const ez = a[1] + e[1];

                if (clear(.{ .x = ex, .y = ground(ex, ez) + eye_h, .z = ez }, goal)) return true;
            }
        }
    }

    return false;
}

fn set(from: usize, to: usize) void {
    bits[from * words + to / 64] |= @as(u64, 1) << @intCast(to % 64);
}

fn layout() void {
    battle = BattleGrid.active();
    const half = if (battle) BattleGrid.half else terrain.play + cell * 4;

    origin_x = -half;
    origin_z = -half;
    n = if (battle) BattleGrid.side else @intFromFloat(@ceil(half * 2 / cell));
    words = (n * n + 63) / 64;
}

const BattleBake = struct {
    const steps = 8;
    const pitch = BattleGrid.cell / steps;
    const side = BattleGrid.side;
    const across = (side - 1) * steps + 1;

    floor: [across * across]f32,
    ceiling: [side * side]f32,

    fn prepare(b: *BattleBake) void {
        const land = shared.maps.battle.current().?;
        const intervals: usize = @intFromFloat(BattleGrid.cell / terrain.facet);

        for (0..across) |z| {
            for (0..across) |x| {
                const x0 = @as(f32, @floatFromInt(x)) * pitch - BattleGrid.half;
                const z0 = @as(f32, @floatFromInt(z)) * pitch - BattleGrid.half;
                var low: f32 = std.math.inf(f32);
                var high: f32 = 0;

                for (0..intervals + 1) |j| {
                    for (0..intervals + 1) |i| {
                        const y = land.height(x0 + @as(f32, @floatFromInt(i)) * terrain.facet, z0 + @as(f32, @floatFromInt(j)) * terrain.facet);
                        low = @min(low, y);
                        high = @max(high, y);
                    }
                }

                b.floor[z * across + x] = low;
                if (x % steps == 0 and z % steps == 0) b.ceiling[z / steps * side + x / steps] = high + BattleGrid.max_height;
            }
        }
    }

    fn seesPair(b: *const BattleBake, a: usize, d: usize) bool {
        for (1..steps) |k| {
            const x = (a % side) * (steps - k) + (d % side) * k;
            const z = (a / side) * (steps - k) + (d / side) * k;
            const top = std.math.lerp(b.ceiling[a], b.ceiling[d], @as(f32, @floatFromInt(k)) / steps);

            if (b.floor[z * across + x] > top + 1) return false;
        }

        return true;
    }
};

fn compute() bool {
    const gpa = std.heap.page_allocator;

    layout();
    bits = gpa.alloc(u64, n * n * words) catch return false;
    @memset(bits, 0);

    const land = if (battle) gpa.create(BattleBake) catch return false else null;
    defer if (land) |b| gpa.destroy(b);
    if (land) |b| b.prepare();

    for (0..n * n) |from| {
        for (from..n * n) |to| {
            const seen = if (land) |b| b.seesPair(from, to) else sees(from, to);
            if (!seen) continue;

            set(from, to);
            set(to, from);
        }
    }

    return true;
}

pub fn generate(out_dir: []const u8, map_name: []const u8) void {
    const t0 = rl.GetTime();

    if (!compute()) return;

    const head = Header{ .magic = magic, .n = @intCast(n), .origin = origin_x, .pieces = @intCast(world.pieces.len), .hash = vishash.pieces() };
    var path_buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.bin", .{ out_dir, map_name }, 0) catch return;
    const total = @sizeOf(Header) + bits.len * 8;
    const data = std.heap.page_allocator.alloc(u8, total) catch return;

    defer std.heap.page_allocator.free(data);
    @memcpy(data[0..@sizeOf(Header)], std.mem.asBytes(&head));
    @memcpy(data[@sizeOf(Header)..], std.mem.sliceAsBytes(bits));
    _ = rl.SaveFileData(path.ptr, data.ptr, @intCast(total));

    var hidden: usize = 0;

    for (0..n * n) |i| {
        for (0..n * n) |j| {
            if (bits[i * words + j / 64] & (@as(u64, 1) << @intCast(j % 64)) == 0) hidden += 1;
        }
    }

    std.debug.print("pvs {s}: {d}x{d} cells, {d}% hidden pairs, {d:.1} s\n", .{ map_name, n, n, hidden * 100 / (n * n * n * n), rl.GetTime() - t0 });
}

pub fn load(map_name: []const u8) void {
    ready = false;

    if (std.c.getenv("DF_NOPVS") != null) return;

    var rel: [96]u8 = undefined;
    const sub = std.fmt.bufPrint(&rel, "pvs/{s}.bin", .{map_name}) catch return;
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, sub);

    if (!assets.exists(path)) return;

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return;

    defer rl.UnloadFileData(raw);

    const len: usize = @intCast(size);

    if (len < @sizeOf(Header)) return;

    const head = std.mem.bytesToValue(Header, raw[0..@sizeOf(Header)]);

    layout();

    if (head.magic != magic or head.n != n or (battle and head.origin != origin_x) or head.pieces != world.pieces.len or !vishash.Mark.same(head.hash, vishash.pieces())) {
        rl.TraceLog(rl.LOG_WARNING, "%s is out of date, nothing behind walls is skipped: run tools/pvs.sh", path.ptr);

        return;
    }

    if (len != @sizeOf(Header) + n * n * words * 8) return;

    const gpa = std.heap.page_allocator;

    gpa.free(bits);
    bits = gpa.alloc(u64, n * n * words) catch {
        bits = &.{};

        return;
    };
    @memcpy(std.mem.sliceAsBytes(bits), raw[@sizeOf(Header)..len]);
    ready = true;
    if (std.c.getenv("DF_TEST") != null) {
        std.debug.print("pvs loaded {s}: {d}x{d}, {d} pieces\n", .{ map_name, n, n, world.pieces.len });
    }
}

pub fn loaded() bool {
    return ready;
}

pub const View = struct {
    row: []const u64 = &.{},

    pub fn visible(view: View, at: Vec3, radius: f32) bool {
        if (view.row.len == 0) return true;

        const lo = index(at.x - radius, at.z - radius) orelse return true;
        const hi = index(at.x + radius, at.z + radius) orelse return true;

        for (lo / n..hi / n + 1) |z| {
            for (lo % n..hi % n + 1) |x| {
                const to = z * n + x;

                if (view.row[to / 64] & (@as(u64, 1) << @intCast(to % 64)) != 0) return true;
            }
        }

        return battle and at.y + radius > ground(at.x, at.z) + BattleGrid.max_height;
    }
};

pub fn fromEye(eye: Vec3) View {
    if (!ready) return .{};

    const from = index(eye.x, eye.z) orelse return .{};
    if (eye.y > ground(eye.x, eye.z) + (if (battle) BattleGrid.max_height else high_eye)) return .{};
    return .{ .row = bits[from * words ..][0..words] };
}

pub fn visible(eye: Vec3, at: Vec3, radius: f32) bool {
    return fromEye(eye).visible(at, radius);
}
