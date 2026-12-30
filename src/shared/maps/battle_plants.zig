const std = @import("std");
const api = @import("api.zig");

const props = api.props;
const Vec3 = api.Vec3;
const gpa = std.heap.page_allocator;

pub const reach = 1100;

const side = reach * 2;

pub const Plant = struct { kind: u8, pos: Vec3, yaw: f32, scale: f32 };
const Trunk = struct { file: []const u8, radius: f32, at: [2]f32 = .{ 0, 0 } };

const trunks = [_]Trunk{
    .{ .file = "forest/oak.glb", .radius = 0.205, .at = .{ 0, 0.04 } },
    .{ .file = "islands/pine.glb", .radius = 0.14, .at = .{ 0, 0.02 } },
    .{ .file = "islands/cypress.glb", .radius = 0.125, .at = .{ 0, 0.02 } },
    .{ .file = "islands/olive.glb", .radius = 0.13, .at = .{ 0, -0.02 } },
    .{ .file = "islands/lemon.glb", .radius = 0.155, .at = .{ 0.03, 0.01 } },
    .{ .file = "battle/palm.glb", .radius = 0.16, .at = .{ 0, 0 } },
    .{ .file = "battle/broad.glb", .radius = 0.18, .at = .{ 0, 0 } },
    .{ .file = "battle/slender.glb", .radius = 0.15, .at = .{ 0.03, 0 } },
    .{ .file = "alpine/spruce.glb", .radius = 0.125, .at = .{ -0.27, -0.15 } },
    .{ .file = "alpine/pine.glb", .radius = 0.12, .at = .{ -0.09, -0.04 } },
    .{ .file = "forest/dead.glb", .radius = 0.13, .at = .{ 0, 0.04 } },
    .{ .file = "battle/elder.glb", .radius = 0.30, .at = .{ 0.08, 0.02 } },
};

pub const Cell = struct { ix: i32, iz: i32, x: f32, z: f32 };

pub var list: std.ArrayList(Plant) = .empty;

var busy: [side * side / 64 + 1]u64 = @splat(0);

pub var lawns: []const [4]f32 = &.{};

pub fn onLawn(x: f32, z: f32) bool {
    for (lawns) |r| {
        if (x > r[0] and z > r[1] and x < r[2] and z < r[3]) return true;
    }

    return false;
}

pub fn reset() void {
    lawns = &.{};
    list.clearRetainingCapacity();
    @memset(&busy, 0);
}

pub fn select(from: usize, comptime keep: fn (Plant) bool) void {
    var end = from;
    for (list.items[from..]) |p| {
        if (!keep(p)) continue;
        list.items[end] = p;
        end += 1;
    }
    list.shrinkRetainingCapacity(end);
}

pub fn stands(from: usize, radius: f32, comptime preserve: ?fn (Plant) bool) void {
    const trees = list.items[from..];
    const grouped = gpa.alloc(bool, trees.len) catch @panic("out of memory");
    defer gpa.free(grouped);
    @memset(grouped, false);
    for (trees, 0..) |p, i| {
        for (trees[i + 1 ..], i + 1..) |q, j| {
            const dx = p.pos.x - q.pos.x;
            const dz = p.pos.z - q.pos.z;
            if (dx * dx + dz * dz > radius * radius) continue;
            grouped[i] = true;
            grouped[j] = true;
        }
    }

    var end = from;
    for (trees, grouped) |p, paired| {
        if (!paired and (preserve == null or !preserve.?(p))) continue;
        list.items[end] = p;
        end += 1;
    }
    list.shrinkRetainingCapacity(end);
}

pub fn gates(from: usize, kind: u8, skip: usize, period: usize) void {
    var end = from;
    var panel: usize = 0;
    for (list.items[from..]) |p| {
        if (p.kind == kind) {
            const gap = panel % period < skip;
            panel += 1;
            if (gap) continue;
        }
        list.items[end] = p;
        end += 1;
    }
    list.shrinkRetainingCapacity(end);
}

pub fn hash(x: i32, z: i32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x9e3779b1 ^ @as(u32, @bitCast(z)) *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn index(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v) + reach, 0, side - 1));
}

pub fn mark(x0: f32, z0: f32, x1: f32, z1: f32) void {
    for (index(z0)..index(z1) + 1) |iz| {
        for (iz * side + index(x0)..iz * side + index(x1) + 1) |k| busy[k >> 6] |= @as(u64, 1) << @intCast(k & 63);
    }
}

fn bitAt(k: usize) bool {
    return busy[k >> 6] >> @intCast(k & 63) & 1 != 0;
}

pub fn taken(x: f32, z: f32, r: f32) bool {
    for (index(z - r)..index(z + r) + 1) |iz| {
        for (index(x - r)..index(x + r) + 1) |ix| {
            if (bitAt(iz * side + ix)) return true;
        }
    }

    return false;
}

fn fit(piece: anytype, p: Plant) void {
    const info = props.info(api.kind(p.kind));

    if (info.collide != .trunk) return;

    for (trunks) |t| {
        if (!std.mem.eql(u8, t.file, info.file)) continue;

        const s = info.scale * p.scale;
        const x = t.at[0] * s;
        const z = t.at[1] * s;
        const c = @cos(p.yaw);
        const n = @sin(p.yaw);
        const post = &piece.shape.cylinder;

        post.radius = t.radius * s;
        post.base.x += x * c + z * n;
        post.base.z += z * c - x * n;

        return;
    }
}

pub fn Bed(comptime K: type, comptime land: type) type {
    return struct {
        pub fn slope(x: f32, z: f32) f32 {
            const dx = (land.height(x + 1.5, z) - land.height(x - 1.5, z)) / 3;
            const dz = (land.height(x, z + 1.5) - land.height(x, z - 1.5)) / 3;

            return @sqrt(dx * dx + dz * dz);
        }

        pub fn add(kind: K, x: f32, z: f32, yaw: f32, scale: f32, sink: f32, foot: f32) void {
            const px = @round(x * 32) / 32;
            const pz = @round(z * 32) / 32;

            list.append(gpa, .{
                .kind = @backingInt(kind),
                .pos = .{ .x = px, .y = land.height(px, pz) - sink, .z = pz },
                .yaw = @round(yaw * 256) / 256,
                .scale = @round(scale * 64) / 64,
            }) catch return;

            if (foot > 0) mark(px - foot, pz - foot, px + foot, pz + foot);
        }

        pub fn hang(kind: K, x: f32, y: f32, z: f32, yaw: f32, scale: f32) void {
            list.append(gpa, .{
                .kind = @backingInt(kind),
                .pos = .{ .x = @round(x * 32) / 32, .y = y, .z = @round(z * 32) / 32 },
                .yaw = @round(yaw * 256) / 256,
                .scale = @round(scale * 64) / 64,
            }) catch {};
        }

        pub fn grid(comptime size: f32, comptime salt: u32, comptime visit: fn (c: Cell) void) void {
            const n: i32 = @intFromFloat(reach * 1.33 / size);
            var iz = -n;

            while (iz <= n) : (iz += 1) {
                var ix = -n;

                while (ix <= n) : (ix += 1) {
                    const lean = 0.5 * @as(f32, @floatFromInt(@mod(iz, 2)));
                    const u = (@as(f32, @floatFromInt(ix)) + lean + 1.1 * hash(ix, iz, salt)) * size;
                    const v = (@as(f32, @floatFromInt(iz)) + 1.1 * hash(ix, iz, salt + 1)) * size;
                    const x = u * 0.906 - v * 0.423;
                    const z = u * 0.423 + v * 0.906;

                    if (@max(@abs(x), @abs(z)) > reach - 4) continue;

                    if (land.height(x, z) < land.sea_level + 1.1) continue;

                    visit(.{ .ix = ix, .iz = iz, .x = x, .z = z });
                }
            }
        }

        pub fn clearStones(from: usize, comptime roads: type, limit: f32, comptime extra: ?fn (*api.Builder, Plant) void) void {
            const step = @import("battle_ground.zig").facet;
            var probe = api.Builder{ .gpa = gpa };
            defer probe.placed.deinit(gpa);
            defer probe.solids.deinit(gpa);

            var end = from;
            for (list.items[from..]) |p| {
                const at = p.pos;
                const x = @round(at.x / step) * step;
                const z = @round(at.z / step) * step;
                const dx = land.height(x + step, z) - land.height(x - step, z);
                const dz = land.height(x, z + step) - land.height(x, z - step);

                if (dx * dx + dz * dz < step * step) {
                    probe.placed.clearRetainingCapacity();
                    probe.solids.clearRetainingCapacity();
                    probe.putAt(api.kind(p.kind), at, p.yaw, p.scale);
                    if (extra) |emit| emit(&probe, p);
                    var rise: f32 = 0;
                    for (probe.solids.items) |piece| {
                        const b = piece.shape.bounds();
                        rise = @max(rise, b.max.y - land.height((b.min.x + b.max.x) * 0.5, (b.min.z + b.max.z) * 0.5));
                    }
                    if (rise > 0.08 and (rise < limit or roads.distance(at.x, at.z) <= roads.half_width + 10)) continue;
                }

                list.items[end] = p;
                end += 1;
            }
            list.shrinkRetainingCapacity(end);
        }

        pub fn place(b: *api.Builder) void {
            for (list.items) |p| {
                const before = b.solids.items.len;

                b.putAt(api.kind(p.kind), p.pos, p.yaw, p.scale);

                if (b.solids.items.len > before) fit(&b.solids.items[before], p);
            }
        }
    };
}

test "battle trees stop cars, bikes and shots at the bark" {
    const world = @import("../world.zig");
    const vehicle = @import("../vehicle.zig");
    const movement = @import("../movement.zig");
    const grid = @import("../grid.zig");
    const tr = @import("../terrain.zig");
    const previous = tr.current;

    defer {
        tr.current = previous;
        tr.configure();
        world.reset(gpa);
        grid.reset();
    }

    for ([_]tr.Map{ .battle_island, .battle_volcano }) |map| {
        const name = @tagName(map);
        tr.current = map;
        tr.configure();
        world.reset(gpa);
        world.build(gpa);
        grid.reset();

        const pieces = world.pieces;

        for (trunks) |t| {
            var tried: usize = 0;
            var turn: usize = 0;

            for (world.placements) |p| {
                const info = props.info(p.kind);

                if (tried == 5) break;
                if (info.collide != .trunk or !std.mem.eql(u8, info.file, t.file)) continue;

                const s = p.scale;
                const r = t.radius * s;
                const c = @cos(p.yaw);
                const n = @sin(p.yaw);
                const x = p.pos.x + (t.at[0] * c + t.at[1] * n) * s;
                const z = p.pos.z + (t.at[1] * c - t.at[0] * n) * s;
                const kind: u8 = if (turn % 2 == 0) 0 else 11;
                const wide = vehicle.specs[kind].width;
                const long = vehicle.specs[kind].length;
                const beside = r + @max(wide * 0.42, 0.3) + wide * 0.11 + 0.12;

                turn += 1;

                if (!lane(vehicle, pieces, kind, x, z, 0, 2.2 + long * 0.5) or !lane(vehicle, pieces, kind, x + beside, z, 0, 0)) continue;

                var v = vehicle.spawn(kind, .{ .x = x, .y = tr.height(x, z - 14) + 0.2, .z = z - 14 }, 0);

                vehicle.seated = true;
                defer vehicle.seated = false;
                vehicle.settle(&v, pieces);
                v.speed = 9;

                var frames: usize = 0;

                while (frames < 240 and v.scrape <= 0 and v.impact <= 0.02) : (frames += 1) vehicle.step(&v, .{ .throttle = 0.6 }, pieces, 1.0 / 60.0);

                const gap = z - r - (v.pos.z + long * 0.5);

                std.testing.expect(frames < 240 and gap > -0.35 and gap < 0.45) catch |err| {
                    std.debug.print("{s} {s} vehicle {d}: stopped after {d} frames, {d:.2} m from the bark\n", .{ name, t.file, kind, frames, gap });

                    return err;
                };

                var by = vehicle.spawn(kind, .{ .x = x + beside, .y = tr.height(x + beside, z - 6) + 0.2, .z = z - 6 }, 0);

                vehicle.settle(&by, pieces);
                try std.testing.expect(vehicle.fits(by, pieces));

                const y = p.pos.y + 1.3;

                for ([_]f32{ 1, -1 }) |hand| {
                    for ([_]f32{ -0.03, 0.04 }) |off| {
                        const from: Vec3 = .{ .x = x + hand * (r + off), .y = y, .z = z - 3 };
                        const hit = if (movement.raycast(pieces, from, .{ .z = 1 }, 3 + r)) |h| h.t < 3 + r and h.t > 3 - r - 0.02 else false;

                        try std.testing.expectEqual(off < 0, hit);
                    }
                }

                tried += 1;
            }

            if (tried > 0) std.debug.print("{s} {s}: {d} trees, radius {d:.3} x scale\n", .{ name, t.file, tried, t.radius });
        }
    }
}

fn lane(comptime vehicle: type, pieces: anytype, kind: u8, x: f32, z: f32, yaw: f32, stop: f32) bool {
    const tr = @import("../terrain.zig");
    var far: f32 = -15;

    while (far < 8) : (far += 0.4) {
        const at = z + far;

        if (stop > 0 and @abs(far) < stop) continue;
        if (stop > 0 and far > 0) return true;
        if (@abs(tr.height(x, at) - tr.height(x, z)) > 0.9 or @abs(tr.height(x, at + 0.4) - tr.height(x, at)) > 0.1) return false;
        for ([_]f32{ -0.15, 0, 0.15 }) |off| {
            const from = x + if (stop > 0) off else 0;
            var rider = vehicle.spawn(kind, .{ .x = from, .y = tr.height(from, at) + 0.1, .z = at }, yaw);

            if (!vehicle.fits(rider, pieces)) return false;

            vehicle.settle(&rider, pieces);

            if (stop > 0 and !vehicle.fits(rider, pieces)) return false;
        }
    }

    return true;
}
