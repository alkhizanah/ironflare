//! Race-only balance. Speeds are in m/s, acceleration in m/s², slide angles
//! in radians. Drive is sustained thrust, launch fades out at launch_end.
//! Loose is the unpaved speed fraction. Grip, nitro and mass are multipliers.
pub const Setup = struct {
    name: [:0]const u8,
    style: [:0]const u8,
    top: f32,
    drive: f32,
    launch: f32,
    grip: f32,
    brake: f32,
    response: f32,
    angle: f32,
    nitro: f32,
    mass: f32,
    loose: f32,
};

pub const Ride = struct {
    name: [:0]const u8,
    base: f32,
    roll_in: f32,
    front: f32,
    rear: f32,
    front_rate: f32,
    rear_rate: f32,
    damp: f32,
    lift: f32,
    tuck: f32,
    hop: f32,
    flip: f32,
    whip: f32,
};

pub const rides = [_]Ride{
    .{ .name = "GSX-R750", .base = 2.05, .roll_in = 3.35, .front = 0.075, .rear = 0.065, .front_rate = 20, .rear_rate = 19, .damp = 0.42, .lift = 0.16, .tuck = 0.18, .hop = 0.85, .flip = 0.95, .whip = 0.6 },
    .{ .name = "GSX-R750 Sprint", .base = 1.95, .roll_in = 4.2, .front = 0.095, .rear = 0.085, .front_rate = 21, .rear_rate = 20, .damp = 0.3, .lift = 0.44, .tuck = 0.11, .hop = 1.1, .flip = 1.12, .whip = 0.95 },
    .{ .name = "XDiavel S", .base = 2.2, .roll_in = 2.4, .front = 0.07, .rear = 0.06, .front_rate = 17, .rear_rate = 16, .damp = 0.46, .lift = 0.16, .tuck = 0.03, .hop = 0.72, .flip = 0.9, .whip = 0.5 },
    .{ .name = "Iron 883", .base = 2.15, .roll_in = 2.2, .front = 0.065, .rear = 0.05, .front_rate = 16, .rear_rate = 18, .damp = 0.5, .lift = 0.07, .tuck = 0.02, .hop = 0.7, .flip = 0.88, .whip = 0.45 },
    .{ .name = "Motocompo", .base = 1.15, .roll_in = 3.9, .front = 0.05, .rear = 0.05, .front_rate = 25, .rear_rate = 26, .damp = 0.24, .lift = 0.26, .tuck = 0.17, .hop = 1.15, .flip = 1.1, .whip = 0.7 },
    .{ .name = "DT 125", .base = 1.9, .roll_in = 3.2, .front = 0.15, .rear = 0.13, .front_rate = 12.8, .rear_rate = 13.2, .damp = 0.4, .lift = 0.28, .tuck = 0.09, .hop = 0.86, .flip = 1.3, .whip = 1.05 },
    .{ .name = "Fat Boy", .base = 2.2, .roll_in = 1.9, .front = 0.07, .rear = 0.05, .front_rate = 14.5, .rear_rate = 15, .damp = 0.55, .lift = 0.05, .tuck = 0.01, .hop = 0.6, .flip = 0.85, .whip = 0.4 },
    .{ .name = "SX 125", .base = 1.8, .roll_in = 3.6, .front = 0.17, .rear = 0.16, .front_rate = 13.5, .rear_rate = 13.5, .damp = 0.38, .lift = 0.40, .tuck = 0.11, .hop = 0.86, .flip = 1.4, .whip = 1.2 },
    .{ .name = "FZ 16", .base = 1.75, .roll_in = 3.4, .front = 0.075, .rear = 0.07, .front_rate = 18, .rear_rate = 18, .damp = 0.38, .lift = 0.18, .tuck = 0.12, .hop = 0.95, .flip = 1.05, .whip = 0.75 },
    .{ .name = "Night Rod", .base = 2.2, .roll_in = 2.1, .front = 0.06, .rear = 0.055, .front_rate = 18, .rear_rate = 17, .damp = 0.48, .lift = 0.13, .tuck = 0.02, .hop = 0.75, .flip = 0.9, .whip = 0.5 },
};

// Vehicle order is checked against the model names at compile time.
pub const roster = [_]Setup{
    .{ .name = "Trevita", .style = "Balanced", .top = 64.4, .drive = 6.00, .launch = 9.4, .grip = 2.32, .brake = 34.7, .response = 10, .angle = 0.44, .nitro = 1, .mass = 1, .loose = 0.60 },
    .{ .name = "Vayanne", .style = "Instant torque", .top = 65.9, .drive = 5.93, .launch = 13.6, .grip = 2.23, .brake = 33.7, .response = 9.5, .angle = 0.41, .nitro = 0.94, .mass = 1.11, .loose = 0.58 },
    .{ .name = "Supercar GT", .style = "Late braking", .top = 63.9, .drive = 6.36, .launch = 9, .grip = 2.41, .brake = 41.3, .response = 10.8, .angle = 0.38, .nitro = 1.04, .mass = 1.02, .loose = 0.61 },
    .{ .name = "Zerouno", .style = "Long slides", .top = 64.5, .drive = 6.46, .launch = 9.7, .grip = 2.33, .brake = 36.7, .response = 10.1, .angle = 0.50, .nitro = 1.10, .mass = 1.06, .loose = 0.60 },
    .{ .name = "Veneno", .style = "High speed stability", .top = 67.7, .drive = 5.87, .launch = 8.1, .grip = 2.23, .brake = 33.3, .response = 8.7, .angle = 0.39, .nitro = 1.06, .mass = 1.08, .loose = 0.56 },
    .{ .name = "Zonda R", .style = "Corner grip", .top = 63.2, .drive = 6.49, .launch = 9.9, .grip = 2.54, .brake = 39.8, .response = 12.6, .angle = 0.36, .nitro = 0.96, .mass = 0.93, .loose = 0.58 },
    .{ .name = "918 Spyder", .style = "Quick exits", .top = 64.1, .drive = 6.85, .launch = 12.8, .grip = 2.36, .brake = 37.4, .response = 11.5, .angle = 0.42, .nitro = 0.91, .mass = 0.97, .loose = 0.61 },
    .{ .name = "Chiron", .style = "Heavyweight", .top = 68.8, .drive = 5.74, .launch = 9, .grip = 2.12, .brake = 32.3, .response = 7.8, .angle = 0.43, .nitro = 1.08, .mass = 1.18, .loose = 0.57 },
    .{ .name = "CSL Hommage", .style = "Tight turns", .top = 62.7, .drive = 6.88, .launch = 11.9, .grip = 2.60, .brake = 40.6, .response = 13.4, .angle = 0.48, .nitro = 1.14, .mass = 0.9, .loose = 0.65 },
    .{ .name = "W1", .style = "Fast turn-in", .top = 66.8, .drive = 5.81, .launch = 10.4, .grip = 2.29, .brake = 35.8, .response = 12, .angle = 0.40, .nitro = 0.95, .mass = 0.94, .loose = 0.57 },
    .{ .name = "Venom F5", .style = "Straight-line speed", .top = 69.3, .drive = 5.57, .launch = 7.5, .grip = 2.07, .brake = 31.4, .response = 8.5, .angle = 0.46, .nitro = 0.97, .mass = 1.05, .loose = 0.55 },
    .{ .name = "GSX-R750", .style = "Top-end power", .top = 60.6, .drive = 5.12, .launch = 9.6, .grip = 2.2, .brake = 33.2, .response = 12.4, .angle = 0.25, .nitro = 1.08, .mass = 0.94, .loose = 0.57 },
    .{ .name = "GSX-R750 Sprint", .style = "Sprint launch", .top = 57.4, .drive = 6.25, .launch = 17, .grip = 2.38, .brake = 37.4, .response = 15.2, .angle = 0.33, .nitro = 0.92, .mass = 0.91, .loose = 0.59 },
    .{ .name = "XDiavel S", .style = "Strong acceleration", .top = 57.8, .drive = 6.02, .launch = 15.4, .grip = 2.32, .brake = 35.8, .response = 8.2, .angle = 0.34, .nitro = 1.01, .mass = 1.04, .loose = 0.61 },
    .{ .name = "Iron 883", .style = "Stable slides", .top = 55.6, .drive = 6.2, .launch = 10.7, .grip = 2.49, .brake = 38.6, .response = 8.6, .angle = 0.38, .nitro = 1.12, .mass = 1.09, .loose = 0.65 },
    .{ .name = "Motocompo", .style = "Agile lightweight", .top = 53.7, .drive = 7, .launch = 15.7, .grip = 2.73, .brake = 43.0, .response = 16, .angle = 0.28, .nitro = 1.18, .mass = 0.79, .loose = 0.66 },
    .{ .name = "DT 125", .style = "Loose surfaces", .top = 55.2, .drive = 6.47, .launch = 13.2, .grip = 2.54, .brake = 39.1, .response = 12.8, .angle = 0.33, .nitro = 1.09, .mass = 0.87, .loose = 0.80 },
    .{ .name = "Fat Boy", .style = "Heavy cruiser", .top = 56.8, .drive = 6.19, .launch = 15.0, .grip = 2.41, .brake = 36.7, .response = 7.1, .angle = 0.35, .nitro = 1.13, .mass = 1.16, .loose = 0.63 },
    .{ .name = "SX 125", .style = "Quick transitions", .top = 55.9, .drive = 6.09, .launch = 11.7, .grip = 2.46, .brake = 37.2, .response = 14.1, .angle = 0.37, .nitro = 1.02, .mass = 0.86, .loose = 0.76 },
    .{ .name = "FZ 16", .style = "Precision braking", .top = 55.5, .drive = 6.24, .launch = 14.4, .grip = 2.55, .brake = 42.3, .response = 13.4, .angle = 0.25, .nitro = 1.06, .mass = 0.88, .loose = 0.68 },
    .{ .name = "Night Rod", .style = "Nitro surge", .top = 58.3, .drive = 5.53, .launch = 14.4, .grip = 2.29, .brake = 33.5, .response = 7.7, .angle = 0.32, .nitro = 1.20, .mass = 1.1, .loose = 0.60 },
    .{ .name = "Strada", .style = "Fast exits", .top = 65.9, .drive = 6.22, .launch = 9.1, .grip = 2.35, .brake = 35.2, .response = 9.4, .angle = 0.4, .nitro = 1.04, .mass = 1.05, .loose = 0.6 },
    .{ .name = "Vesper", .style = "Strong nitro", .top = 65.2, .drive = 5.78, .launch = 8.3, .grip = 2.38, .brake = 40.9, .response = 9.3, .angle = 0.45, .nitro = 1.16, .mass = 1.07, .loose = 0.60 },
    .{ .name = "Cinnabar", .style = "High speed corners", .top = 65.4, .drive = 6.02, .launch = 8.8, .grip = 2.47, .brake = 38.6, .response = 9.3, .angle = 0.35, .nitro = 1.01, .mass = 1.03, .loose = 0.57 },
    .{ .name = "Dunestorm", .style = "Flies over dunes", .top = 59.4, .drive = 6.30, .launch = 14.6, .grip = 2.20, .brake = 34.5, .response = 10.6, .angle = 0.52, .nitro = 1.06, .mass = 0.8, .loose = 0.90 },
    .{ .name = "Ridgeback", .style = "Climbs anything", .top = 56.2, .drive = 6.50, .launch = 13.8, .grip = 2.24, .brake = 35, .response = 9, .angle = 0.42, .nitro = 1.08, .mass = 1.32, .loose = 0.92 },
    .{ .name = "Sandviper", .style = "Tough all-rounder", .top = 58.2, .drive = 6.40, .launch = 13.9, .grip = 2.27, .brake = 36, .response = 9.8, .angle = 0.46, .nitro = 1.06, .mass = 1.18, .loose = 0.89 },
};
