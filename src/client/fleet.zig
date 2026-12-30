const shared = @import("shared");
const ride = @import("ride.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;

pub const Hero = struct {
    kind: u8,
    dir: [:0]const u8,
    scale: f32,
    ground: f32,
    split: bool,
    flip: bool,
    front: Vec3,
    rear: Vec3,
    // Some source tyres extend past the authored axle height as they spin.
    tread: [2]f32 = .{ 0, 0 },
    rear_spin: f32 = 1,
    fit: ride.Fit = .{},
    rider_forward: f32 = 0,
    open_roof: bool = false,
    own_art: bool = false,
    strip_lod_wheels: bool = true,
    phone_mid: u8 = 1,
    two_sided: bool = false,
    head: ?Vec3 = null,
    rake: f32 = 0,
    under_wing: ?UnderWing = null,
};

pub const UnderWing = struct { z: f32, low: f32, high: f32, half: f32 };

pub const heroes = [_]Hero{
    .{ .kind = 0, .dir = "trevita", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[0][0], .rear = shared.vehicle.axles[0][1], .rear_spin = 0.936, .strip_lod_wheels = false, .under_wing = .{ .z = -1.95, .low = 0.74, .high = 0.92, .half = 0.80 } },
    .{ .kind = 1, .dir = "vayanne", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[1][0], .rear = shared.vehicle.axles[1][1], .rear_spin = 1.0, .strip_lod_wheels = false },
    .{ .kind = 2, .dir = "supercargt", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[2][0], .rear = shared.vehicle.axles[2][1], .rear_spin = 0.957, .strip_lod_wheels = false },
    .{ .kind = 3, .dir = "zerouno", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[3][0], .rear = shared.vehicle.axles[3][1], .rear_spin = 1.0, .strip_lod_wheels = false },
    .{ .kind = 4, .dir = "veneno", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[4][0], .rear = shared.vehicle.axles[4][1], .rear_spin = 0.919, .strip_lod_wheels = false },
    .{ .kind = 5, .dir = "zonda", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[5][0], .rear = shared.vehicle.axles[5][1], .rear_spin = 0.942, .strip_lod_wheels = false },
    .{ .kind = 6, .dir = "p918", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[6][0], .rear = shared.vehicle.axles[6][1], .tread = .{ 0.3192, 0.3202 }, .rear_spin = 1.0, .strip_lod_wheels = false },
    .{ .kind = 7, .dir = "chiron", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[7][0], .rear = shared.vehicle.axles[7][1], .rear_spin = 0.953, .strip_lod_wheels = false },
    .{ .kind = 8, .dir = "cslhommage", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[8][0], .rear = shared.vehicle.axles[8][1], .rear_spin = 1.0, .strip_lod_wheels = false },
    .{ .kind = 9, .dir = "w1", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[9][0], .rear = shared.vehicle.axles[9][1], .rear_spin = 1.0, .strip_lod_wheels = false },
    .{ .kind = 10, .dir = "venomf5", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[10][0], .rear = shared.vehicle.axles[10][1], .rear_spin = 0.940, .strip_lod_wheels = false },
    .{ .kind = 11, .dir = "gsxr", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = vec(0, 0.2953, 0.6842), .rear = vec(0, 0.3107, -0.6853), .rear_spin = 0.948, .fit = .{ .saddle = vec(0, 0.813, -0.30), .left = vec(0.28, 0.843, 0.37), .peg = vec(0.25, 0.373, -0.25), .pillion = vec(0, 0.913, -0.62), .pillion_peg = vec(0.21, 0.533, -0.50), .lean = 0.80 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.8797, 0.4350), .rake = 0.4156 },
    .{ .kind = 12, .dir = "gsxr750", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[12][0], .rear = shared.vehicle.axles[12][1], .rear_spin = 0.948, .fit = .{ .saddle = vec(0, 0.80, -0.30), .left = vec(0.28, 0.84, 0.37), .peg = vec(0.25, 0.40, -0.25), .pillion = vec(0, 0.96, -0.65), .pillion_peg = vec(0.21, 0.58, -0.52), .lean = 0.80 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.9826, 0.3955), .rake = 0.4061 },
    .{ .kind = 13, .dir = "xdiavel", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = vec(0, 0.2948, 0.8362), .rear = vec(0, 0.3197, -0.7537), .rear_spin = 0.917, .fit = .{ .saddle = vec(0, 0.76, -0.30), .left = vec(0.36, 1.09, 0.20), .peg = vec(0.24, 0.32, 0.10), .pillion = vec(0, 0.86, -0.62), .pillion_peg = vec(0.22, 0.45, -0.45), .lean = 0.35 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.8003, 0.4986), .rake = 0.4887 },
    .{ .kind = 14, .dir = "iron883", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[14][0], .rear = shared.vehicle.axles[14][1], .rear_spin = 1.000, .fit = .{ .saddle = vec(0, 0.709, -0.362), .left = vec(0.341, 1.023, 0.256), .peg = vec(0.266, 0.32, 0.235), .pillion = vec(0, 0.746, -0.661), .pillion_peg = vec(0.235, 0.426, -0.448), .lean = 0.30 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.906, 0.388), .rake = 0.524 },
    .{ .kind = 15, .dir = "motocompo", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[15][0], .rear = vec(0, 0.1691, -0.4129), .rear_spin = 1.0, .fit = .{ .saddle = vec(0, 0.62, -0.28), .left = vec(0.19, 0.84, 0.11), .peg = vec(0.28, 0.13, -0.02), .pillion = vec(0, 0.62, -0.50), .pillion_peg = vec(0.28, 0.2, -0.34), .lean = 0.2, .knee = 0.9 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.5284, 0.2549), .rake = 0.3644 },
    .{ .kind = 16, .dir = "dt125", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = vec(0, 0.3479, 0.7022), .rear = vec(0, 0.3081, -0.6140), .rear_spin = 1.129, .fit = .{ .saddle = vec(0, 0.83, -0.246), .left = vec(0.338, 1.09, 0.205), .peg = vec(0.195, 0.324, -0.123), .pillion = vec(0, 0.871, -0.574), .pillion_peg = vec(0.184, 0.44, -0.43), .lean = 0.25 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.98, 0.2828), .rake = 0.5094 },
    .{ .kind = 17, .dir = "fatboy", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = vec(0, 0.3497, 0.8495), .rear = vec(0, 0.3527, -0.8112), .tread = .{ 0.3535, 0.3557 }, .rear_spin = 1.029, .fit = .{ .saddle = vec(0, 0.70, -0.32), .left = vec(0.40, 1.19, 0.19), .peg = vec(0.24, 0.31, 0.12), .pillion = vec(0, 0.78, -0.62), .pillion_peg = vec(0.22, 0.40, -0.40), .lean = 0.20 }, .two_sided = true, .strip_lod_wheels = false, .phone_mid = 2, .head = vec(0, 1.09, 0.36), .rake = 0.59 },
    .{ .kind = 18, .dir = "sx125", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = vec(0, 0.3585, 0.7203), .rear = vec(0, 0.3585, -0.7203), .tread = .{ 0.3596, 0.3596 }, .rear_spin = 1.000, .fit = .{ .saddle = vec(0, 0.931, -0.25), .left = vec(0.25, 1.248, 0.23), .peg = vec(0.18, 0.468, -0.17), .pillion = vec(0, 0.978, -0.52), .pillion_peg = vec(0.17, 0.535, -0.42), .lean = 0.3 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 1.10, 0.3396), .rake = 0.4276 },
    .{ .kind = 19, .dir = "fz16", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[19][0], .rear = shared.vehicle.axles[19][1], .rear_spin = 0.951, .fit = .{ .saddle = vec(0, 0.78, -0.32), .left = vec(0.22, 1.025, 0.28), .peg = vec(0.19, 0.27, -0.10), .pillion = vec(0, 0.86, -0.62), .pillion_peg = vec(0.2, 0.30, -0.38), .lean = 0.35 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.95, 0.40), .rake = 0.427 },
    .{ .kind = 20, .dir = "nightrod", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[20][0], .rear = shared.vehicle.axles[20][1], .rear_spin = 0.988, .fit = .{ .saddle = vec(0, 0.68, -0.40), .left = vec(0.30, 0.94, 0.34), .peg = vec(0.28, 0.28, 0.24), .pillion = vec(0, 0.76, -0.74), .pillion_peg = vec(0.22, 0.36, -0.55), .lean = 0.25 }, .two_sided = true, .strip_lod_wheels = false, .head = vec(0, 0.95, 0.40), .rake = 0.593 },
    .{ .kind = 21, .dir = "strada", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[21][0], .rear = shared.vehicle.axles[21][1], .rear_spin = 1.0, .strip_lod_wheels = false },
    .{ .kind = 22, .dir = "vesper", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[22][0], .rear = shared.vehicle.axles[22][1], .rear_spin = 0.986, .strip_lod_wheels = false },
    .{ .kind = 23, .dir = "cinnabar", .scale = 1, .ground = 0.0000, .split = true, .flip = false, .front = shared.vehicle.axles[23][0], .rear = shared.vehicle.axles[23][1], .rear_spin = 0.946, .strip_lod_wheels = false },
    .{ .kind = 24, .dir = "dune", .scale = 1, .ground = 0, .split = true, .flip = false, .front = vec(0.9, 0.355, 1.33), .rear = vec(0.87, 0.47, -1.13), .rear_spin = 0.755, .two_sided = true, .strip_lod_wheels = false },
    .{ .kind = 25, .dir = "ridgeback", .scale = 1, .ground = 0, .split = true, .flip = false, .front = vec(0.86, 0.565, 1.24), .rear = vec(0.86, 0.565, -1.24), .two_sided = true, .strip_lod_wheels = false },
    .{ .kind = 26, .dir = "sandviper", .scale = 1, .ground = 0, .split = true, .flip = false, .front = vec(0.9, 0.46, 1.38), .rear = vec(0.9, 0.46, -1.36), .two_sided = true, .strip_lod_wheels = false },
    .{ .kind = 27, .dir = "veloce", .scale = 1, .ground = 0, .split = true, .flip = false, .front = shared.vehicle.axles[27][0], .rear = shared.vehicle.axles[27][1], .strip_lod_wheels = false },
    .{ .kind = 28, .dir = "longtail", .scale = 1, .ground = 0, .split = true, .flip = false, .front = shared.vehicle.axles[28][0], .rear = shared.vehicle.axles[28][1], .strip_lod_wheels = false },
    .{ .kind = 29, .dir = "biomanta", .open_roof = true, .scale = 1, .ground = 0, .split = true, .flip = false, .front = shared.vehicle.axles[29][0], .rear = shared.vehicle.axles[29][1], .strip_lod_wheels = false },
};
