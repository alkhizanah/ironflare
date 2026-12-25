const std = @import("std");
const api = @import("api.zig");

const tr = api.terrain;
const wd = api.world;
const places = @import("airspace_places.zig");
const Vec3 = api.Vec3;
const Rgb = api.Rgb;
const smooth = tr.smooth;
const lerp = std.math.lerp;

pub const sea_level: f32 = 0;
pub const reach: f32 = 20480;
pub const cell: f32 = 40;
pub const bed: f32 = -90;

pub const Runway = struct { x: f32, z: f32, y: f32, length: f32, width: f32, yaw: f32 };
pub const runway = Runway{ .x = 0, .z = 0, .y = 14, .length = 2600, .width = 56, .yaw = 0 };

pub const Pad = struct { x: f32, z: f32, hx: f32, hz: f32, y: f32, soft: f32, island: usize };
pub const airfield = Pad{ .x = -170, .z = 0, .hx = 330, .hz = 1560, .y = 14, .soft = 420, .island = 0 };
pub const quay = Pad{ .x = -6120, .z = 4300, .hx = 260, .hz = 640, .y = 5, .soft = 260, .island = 2 };
pub const town = Pad{ .x = -6720, .z = 4250, .hx = 360, .hz = 760, .y = 16, .soft = 420, .island = 2 };
pub const dock = Pad{ .x = -5370, .z = 4300, .hx = 400, .hz = 620, .y = -36, .soft = 90, .island = 2 };
pub const pads = [_]Pad{ airfield, quay, town, dock };

pub const town_pad: usize = 2;

pub const Island = struct { x: f32, z: f32, r: f32, peak: f32, turn: f32, stretch: f32, seed: f32 };

pub const home: usize = 0;
pub const mountain: usize = 1;
pub const harbour: usize = 2;

pub const islands = [_]Island{
    .{ .x = -900, .z = 100, .r = 3300, .peak = 520, .turn = 0, .stretch = 1.25, .seed = 3 },
    .{ .x = 9600, .z = 8200, .r = 5200, .peak = 1720, .turn = 0.7, .stretch = 1.2, .seed = 17 },
    .{ .x = -8200, .z = 4300, .r = 3500, .peak = 640, .turn = 0.2, .stretch = 1.3, .seed = 29 },
    .{ .x = -5600, .z = -9900, .r = 3400, .peak = 980, .turn = 1.1, .stretch = 1.35, .seed = 41 },
    .{ .x = 8300, .z = -7400, .r = 3900, .peak = 860, .turn = 2.2, .stretch = 1.4, .seed = 53 },
    .{ .x = 3900, .z = -4300, .r = 1000, .peak = 330, .turn = 0.4, .stretch = 1.2, .seed = 67 },
    .{ .x = 14600, .z = -900, .r = 1900, .peak = 460, .turn = 1.7, .stretch = 1.3, .seed = 79 },
    .{ .x = -15200, .z = -2600, .r = 2700, .peak = 720, .turn = 2.6, .stretch = 1.25, .seed = 97 },
    .{ .x = 1500, .z = 14300, .r = 2500, .peak = 560, .turn = 1.3, .stretch = 1.5, .seed = 113 },
};

fn hypot(x: f32, z: f32) f32 {
    return @sqrt(x * x + z * z);
}

pub fn span(o: Island) f32 {
    return @ceil(o.r * o.stretch * 1.2 / (cell * 16)) * cell * 16;
}

fn ridge(x: f32, z: f32) f32 {
    const v = 1 - @abs(tr.fbm(x, z) * 2.13 - 1);

    return v * v;
}

fn rise(o: Island, x: f32, z: f32) f32 {
    const dx = x - o.x;
    const dz = z - o.z;
    const c = @cos(o.turn);
    const s = @sin(o.turn);
    const far = hypot((dx * c + dz * s) * o.stretch, (dz * c - dx * s) / o.stretch * 1.12) / o.r;

    if (far > 1.6) return bed;

    const k = 2.6 / o.r;
    const coast = tr.fbm(x * k + o.seed, z * k - o.seed * 1.7) - 0.47;
    const fine = tr.fbm(x * k * 5.1 - o.seed, z * k * 5.1 + o.seed) - 0.47;
    const inside = 1 - far + coast * 1.05 + fine * 0.16;
    const shore = inside * o.r;

    if (shore <= 0) return @max(shore * 0.11, bed);

    const spine = ridge(x * k * 1.35 + o.seed * 2.3, z * k * 1.35 + 9);
    const spur = ridge(x * k * 3.4 - o.seed, z * k * 3.4 + 31);
    const climb = smooth(0.05, 1.02, inside);
    const beach = @min(shore, 130) * 0.032 + smooth(110, 420, shore) * 18;

    return beach + o.peak * climb * (0.28 + 0.72 * spine) * (0.74 + 0.26 * spur) + (fine * 46 + 6) * smooth(200, 700, shore);
}

pub fn padMask(p: Pad, x: f32, z: f32) f32 {
    const d = hypot(@max(@abs(x - p.x) - p.hx, 0), @max(@abs(z - p.z) - p.hz, 0));

    return 1 - smooth(0, p.soft, d);
}

fn settle(p: Pad, h: f32, m: f32) f32 {
    const to = lerp(h, p.y, m);

    return if (p.y < sea_level) @min(h, to) else to;
}

pub fn own(i: usize, x: f32, z: f32) f32 {
    var h = rise(islands[i], x, z);

    for (pads) |p| {
        if (p.island != i) continue;

        const m = padMask(p, x, z);

        if (m > 0) h = settle(p, h, m);
    }

    return h;
}

pub fn height(x: f32, z: f32) f32 {
    var h: f32 = bed;

    for (islands) |o| {
        const far = @max(@abs(x - o.x), @abs(z - o.z));

        if (far < o.r * o.stretch * 1.6) h = @max(h, rise(o, x, z));
    }

    for (pads) |p| {
        const m = padMask(p, x, z);

        if (m > 0) h = settle(p, h, m);
    }

    return h;
}

pub fn surface(x: f32, z: f32) f32 {
    return @max(tr.height(x, z), places.top(x, z) orelse sea_level, sea_level);
}

pub fn overRunway(x: f32, z: f32) bool {
    return @abs(x - runway.x) < runway.width / 2 and @abs(z - runway.z) < runway.length / 2;
}

fn ground(x: f32, z: f32) Rgb {
    return if (height(x, z) < 3) .{ 196, 180, 140 } else .{ 84, 104, 58 };
}

fn build(b: *api.Builder) void {
    _ = b;
}

fn spots(gpa: std.mem.Allocator) void {
    const start = Vec3{ .x = runway.x, .y = runway.y, .z = runway.z - runway.length * 0.45 };

    wd.spawns = gpa.dupe(Vec3, &.{start}) catch &.{};
    wd.spawn_yaws = gpa.dupe(f32, &.{runway.yaw}) catch &.{};
    wd.weapon_spots = &.{};
    wd.drone_anchors = gpa.dupe(Vec3, &.{start.add(.{ .y = 60 })}) catch &.{};
    wd.vehicle_spots = &.{};
}

pub const def: api.Def = .{
    .name = "Airspace",
    .note = "Forty kilometres of sea, islands and cloud",
    .tint = .{ 92, 140, 190 },
    .ready = false,
    .half = 200,
    .play = 190,
    .facet = cell,
    .car_top = 1e9,
    .height = height,
    .ground = ground,
    .build = build,
    .spots = spots,
    .runway = .{ runway.x, runway.z, runway.length / 2, runway.width / 2 },
    .aircraft = true,
    .palette = .{ .fog = 0 },
};

test "the runway is flat, islands stand clear of the sea and the far edge is open water" {
    const was = tr.current;

    defer {
        tr.current = was;
        tr.configure();
    }

    tr.current = .airspace;
    tr.configure();

    var z: f32 = -runway.length / 2;

    while (z <= runway.length / 2) : (z += 50) {
        for ([_]f32{ -runway.width / 2, 0, runway.width / 2 }) |x| try std.testing.expectApproxEqAbs(runway.y, tr.height(x, z), 0.01);
    }

    for (islands, 0..) |o, k| {
        var top: f32 = bed;
        var dry: usize = 0;

        for (0..60) |i| {
            for (0..60) |j| {
                const x = o.x + (@as(f32, @floatFromInt(i)) / 29.5 - 1) * span(o);
                const at = o.z + (@as(f32, @floatFromInt(j)) / 29.5 - 1) * span(o);
                const h = own(k, x, at);

                top = @max(top, h);

                if (h > 0) dry += 1;

                if (i == 0 or j == 0 or i == 59 or j == 59) try std.testing.expect(h < -8);
            }
        }

        try std.testing.expect(top > o.peak * 0.55 and top < o.peak * 1.3);
        try std.testing.expect(dry > 400);
    }

    for ([_]f32{ -reach, reach }) |e| {
        for (0..41) |i| {
            const t = (@as(f32, @floatFromInt(i)) / 20 - 1) * reach;

            try std.testing.expect(height(e, t) < -20 and height(t, e) < -20);
        }
    }
}
