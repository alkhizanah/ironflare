const std = @import("std");
const api = @import("api.zig");

const Vec3 = api.Vec3;
const gpa = std.heap.page_allocator;

pub const reach = 1100;

const side = reach * 2;

pub const Plant = struct { kind: u8, pos: Vec3, yaw: f32, scale: f32 };
pub const Cell = struct { ix: i32, iz: i32, x: f32, z: f32 };

pub var list: std.ArrayList(Plant) = .empty;

var busy: [side * side / 64 + 1]u64 = @splat(0);

pub fn reset() void {
    list.clearRetainingCapacity();
    @memset(&busy, 0);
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

        pub fn place(b: *api.Builder) void {
            for (list.items) |p| b.putAt(api.kind(p.kind), p.pos, p.yaw, p.scale);
        }
    };
}
