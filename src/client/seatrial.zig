// Reproducible offline Battle captures. Only supplies a starting grid, input
// and an optional inspection camera. All driving uses the normal fixed tick.
const std = @import("std");
const shared = @import("shared");
const driving = @import("driving.zig");
const game = @import("game.zig");
const battle = @import("battle.zig");
const vec = shared.math.vec;
const wake = @import("carwake.zig");

var started: ?f32 = null;
var next: f32 = 0;
var camera: ?[4]f32 = null;
var formation: [3]?usize = @splat(null);

fn values(comptime n: usize, raw: []const u8) ?[n]f32 {
    var parts = std.mem.splitScalar(u8, raw, ',');
    var a: [n]f32 = undefined;
    for (&a) |*p| p.* = std.fmt.parseFloat(f32, parts.next() orelse return null) catch return null;
    return a;
}

pub fn run(g: *game.Game, c: *game.Controls) bool {
    if (battle.online() or std.c.getenv("DF_TEST") == null) return false;
    const raw = std.c.getenv("DF_SEATRIAL") orelse return false;
    const i = driving.seat orelse return false;
    const v = &g.vehicles[i];
    if (started == null) {
        const start = values(3, std.mem.span(raw)) orelse return false;
        const at = vec(start[0], shared.terrain.height(start[0], start[1]), start[1]);
        if (!driving.set(g, i, at, start[2])) {
            std.debug.print("trial spawn blocked at {any}\n", .{at});
            return false;
        }
        driving.take(g, i);
        started = g.time;
        if (std.c.getenv("DF_SEAVIEW")) |view| camera = values(4, std.mem.span(view));
        if (std.c.getenv("DF_SEAPACK") != null) {
            for ([_]usize{ 26, 28, 29 }, 0..) |j, n| {
                if (j == i) continue;
                if (@import("crews.zig").evict(g, .car, j)) |bot| battle.recall(bot);
                var spot = at.add(v.forward().scale(if (n == 0) @as(f32, 14) else 9)).add(v.right().scale(switch (n) {
                    0 => @as(f32, 0),
                    1 => -4.5,
                    else => 4.5,
                }));
                spot.y = shared.terrain.height(spot.x, spot.z);
                if (driving.set(g, j, spot, start[2])) formation[n] = j;
            }
        }
    }
    const t = g.time - started.?;
    c.forward = 1;
    if (std.c.getenv("DF_SEAINPUT")) |controls| {
        var rows = std.mem.splitScalar(u8, std.mem.span(controls), ';');
        while (rows.next()) |row| {
            const q = values(4, row) orelse continue;
            if (t < q[0]) break;
            c.forward = q[1];
            c.right = q[2];
            c.boost = q[3] != 0;
        }
    }
    if (std.c.getenv("DF_RAILTRIAL")) |raw_aim| {
        const look = values(2, std.mem.span(raw_aim)) orelse return true;
        g.yaw = v.yaw + look[0];
        g.pitch = look[1];
        c.fire_down = (t >= 1.0 and t < 1.09) or (t >= 6.8 and t < 6.89);
        c.fire_pressed = c.fire_down;
        c.aim = (t >= 2.0 and t < 2.1) or (t >= 7.5 and t < 7.6);
    }
    if (t >= next) {
        next += 0.05;
        const m = v.marine;
        std.debug.print("SEA {d:.3} {d:.3} {d:.2} {d:.3} {d:.2} {d:.3} {d:.2} {d:.2} {d:.3} {d:.3} {d:.3} {d:.3} {d} {d} {d} {d:.2} {s}\n", .{ g.time, t, v.pos.x, v.pos.y, v.pos.z, v.yaw, v.speed, v.vy, m.front, m.rear, m.hull, m.support, m.contact, wake.particleCount(), wake.trailCount(), v.nitro, @tagName(m.phase) });
    }
    return true;
}

pub fn beside(i: usize) bool {
    for (formation) |slot| if (slot == i) return true;
    return false;
}

pub fn inspect(v: shared.vehicle.Vehicle) ?game.View {
    const q = camera orelse return null;
    const dir = shared.math.lookDir(v.yaw + q[0], q[1]);
    const right = dir.cross(shared.math.up).normalize();
    const target = v.pos.add(.{ .y = q[3] });
    const eye = target.sub(dir.scale(q[2]));
    return .{ .eye = eye, .forward = dir, .right = right, .up = right.cross(dir), .muzzle = target };
}
