//! Compare all race vehicles under the same inputs, then run two hard solo
//! laps on each circuit. From the project root:
//! zig test -lc -O ReleaseFast --dep shared -Mroot=tools/race_roster.zig -Mshared=src/shared/root.zig
const std = @import("std");
const shared = @import("shared");
const vehicle = shared.vehicle;
const dt = 1.0 / 60.0;

fn ready(kind: u8, speed: f32) vehicle.Vehicle {
    var car = vehicle.spawn(kind, .{ .z = -20, .y = shared.terrain.height(0, -20) }, 0);
    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, &.{});
    car.speed = speed;
    car.nitro = 1;
    return car;
}

test "race launch, braking, turn-in and nitro" {
    shared.terrain.current = .facility;
    shared.terrain.configure();
    const Measurement = struct { ticks: usize, distance: f32, angle: f32, boost: f32 };
    var measured: [vehicle.count]Measurement = undefined;
    for (vehicle.race_setups, 0..) |setup, i| {
        const kind: u8 = @intCast(i);
        var start = ready(kind, 0);
        var ticks: usize = 0;
        while (start.speed < 20 and ticks < 600) : (ticks += 1) {
            vehicle.step(&start, .{ .throttle = 1 }, &.{}, dt);
        }
        try std.testing.expect(ticks < 600);

        var stop = ready(kind, 30);
        const pos = stop.pos;
        for (0..240) |_| {
            vehicle.step(&stop, .{ .throttle = -1 }, &.{}, dt);
            if (stop.speed <= 0.5) break;
        }
        try std.testing.expect(stop.speed <= 0.5);
        const distance = stop.pos.sub(pos).flatLength();
        // Allow for aerodynamic drag and integration at 60 Hz.
        try std.testing.expectApproxEqAbs(450 / setup.brake, distance, 1);

        var turn = ready(kind, 24);
        var boost = ready(kind, 24);
        var cruise = boost;
        for (0..15) |_| {
            vehicle.step(&turn, .{ .steer = 1, .throttle = 1 }, &.{}, dt);
            vehicle.step(&boost, .{ .boost = true, .throttle = 1 }, &.{}, dt);
            vehicle.step(&cruise, .{ .throttle = 1 }, &.{}, dt);
        }
        const angle = std.math.radiansToDegrees(@abs(turn.yaw));
        try std.testing.expect(angle > 0 and boost.speed > cruise.speed);
        // Catch two models driving identically even if their listed top speeds differ.
        const run = Measurement{ .ticks = ticks, .distance = distance, .angle = angle, .boost = boost.speed - cruise.speed };
        for (measured[0..i]) |other| {
            const distinct = run.ticks != other.ticks or @abs(run.distance - other.distance) > 0.1 or
                @abs(run.angle - other.angle) > 0.1 or @abs(run.boost - other.boost) > 0.05;
            try std.testing.expect(distinct);
        }
        measured[i] = run;
        const seconds = @as(f32, @floatFromInt(ticks)) * dt;
        std.debug.print("RUN {d} {d:.3} {d:.2} {d:.2} {d:.3} {s}\n", .{ i, seconds, distance, angle, boost.speed - cruise.speed, setup.name });
    }
}

test "every race vehicle finishes both tracks without a reset" {
    for ([_]shared.terrain.Map{ .desert_race, .forest_race }) |map| {
        for (vehicle.specs, 0..) |car, i| {
            const best = try shared.racebot.soloLap(map, @intCast(i));
            std.debug.print("LAP {s} {d} {d:.3} {s}\n", .{ @tagName(map), i, best, car.name });
        }
    }
}
