const std = @import("std");
const maps = @import("battle_maps.zig");
const math = @import("../math.zig");
const Vec3 = math.Vec3;
const half = maps.half;

pub const facet: f32 = 4;
pub const side: usize = 1025;

pub fn bankSign() f32 {
    return if (maps.current() != null) -1 else 1;
}

pub fn support(pos: Vec3, yaw: f32, pitch: f32, roll: f32, axles: [2]Vec3, tracks: bool) f32 {
    const land = maps.current() orelse return -1e9;
    const forward = math.flatDir(yaw);
    const left = math.up.cross(forward);
    const z = forward.scale(@cos(pitch)).add(.{ .y = @sin(pitch) });
    const x = left.scale(@cos(roll)).add(z.cross(left).scale(@sin(roll)));
    var y = land.height(pos.x, pos.z);
    for (axles) |axle| {
        const at = pos.add(z.scale(axle.z));
        if (axle.x == 0) {
            y = @max(y, land.height(at.x, at.z) - z.y * axle.z);
            continue;
        }
        for ([_]f32{ -axle.x, axle.x }) |lateral| {
            const p = at.add(x.scale(lateral));
            y = @max(y, land.height(p.x, p.z) - z.y * axle.z - x.y * lateral);
        }
    }
    if (tracks) {
        for ([_]f32{ -axles[0].x, axles[0].x }) |lateral| {
            const p = pos.add(x.scale(lateral));
            y = @max(y, land.height(p.x, p.z) - x.y * lateral);
        }
    }
    return y;
}

pub fn Field(comptime sculpt: fn (x: f32, z: f32) f32, comptime before: fn () void) type {
    return struct {
        var heights: []f32 = &.{};
        var state: std.atomic.Value(u8) = .init(0);

        fn position(i: usize) f32 {
            return -half + @as(f32, @floatFromInt(i)) * facet;
        }

        fn rows(from: usize, to: usize) void {
            for (from..to) |j| {
                for (0..side) |i| heights[j * side + i] = sculpt(position(i), position(j));
            }
        }

        pub fn prepare() void {
            if (state.load(.acquire) == 2) return;

            if (state.cmpxchgStrong(0, 1, .acq_rel, .acquire) != null) {
                while (state.load(.acquire) != 2) std.atomic.spinLoopHint();

                return;
            }

            before();
            heights = std.heap.page_allocator.alloc(f32, side * side) catch @panic("battle map height field");

            const strips = 32;
            const Crew = struct {
                var next: std.atomic.Value(usize) = .init(0);

                fn work() void {
                    while (true) {
                        const s = next.fetchAdd(1, .monotonic);

                        if (s >= strips) return;

                        rows(s * side / strips, (s + 1) * side / strips);
                    }
                }
            };
            const cpus = std.Thread.getCpuCount() catch 1;
            var hands: [7]?std.Thread = @splat(null);

            for (hands[0..@min(hands.len, cpus -| 1)]) |*hand| hand.* = std.Thread.spawn(.{}, Crew.work, .{}) catch null;

            Crew.work();

            for (hands) |hand| {
                if (hand) |t| t.join();
            }

            state.store(2, .release);
        }

        pub fn height(x: f32, z: f32) f32 {
            prepare();

            const last: f32 = @floatFromInt(side - 1);
            const gx = std.math.clamp((x + half) / facet, 0, last);
            const gz = std.math.clamp((z + half) / facet, 0, last);
            const ix: usize = @min(side - 2, @as(usize, @intFromFloat(gx)));
            const iz: usize = @min(side - 2, @as(usize, @intFromFloat(gz)));
            const fx = gx - @as(f32, @floatFromInt(ix));
            const fz = gz - @as(f32, @floatFromInt(iz));
            const k = iz * side + ix;
            const h00 = heights[k];
            const h10 = heights[k + 1];
            const h01 = heights[k + side];
            const h11 = heights[k + side + 1];

            if (fz > fx) return h00 + (h01 - h00) * fz + (h11 - h01) * fx;

            return h00 + (h10 - h00) * fx + (h11 - h10) * fz;
        }

        pub fn fingerprint() u64 {
            prepare();

            var h = std.hash.Wyhash.init(1);

            h.update(std.mem.sliceAsBytes(heights));

            return h.final();
        }
    };
}
