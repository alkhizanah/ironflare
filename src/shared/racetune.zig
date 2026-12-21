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

// Vehicle order is checked against the model names at compile time.
pub const roster = [_]Setup{
    .{ .name = "Trevita", .style = "Balanced", .top = 40, .drive = 3.4, .launch = 6.5, .grip = 1.05, .brake = 15, .response = 10, .angle = 0.44, .nitro = 1, .mass = 1, .loose = 0.60 },
    .{ .name = "Vayanne", .style = "Instant torque", .top = 40.9, .drive = 3.36, .launch = 9.4, .grip = 1.01, .brake = 14.6, .response = 9.5, .angle = 0.41, .nitro = 0.94, .mass = 1.11, .loose = 0.58 },
    .{ .name = "Supercar GT", .style = "Late braking", .top = 39.7, .drive = 3.60, .launch = 6.2, .grip = 1.09, .brake = 17.9, .response = 10.8, .angle = 0.38, .nitro = 1.04, .mass = 1.02, .loose = 0.61 },
    .{ .name = "Zerouno", .style = "Long slides", .top = 40.1, .drive = 3.66, .launch = 6.7, .grip = 1.06, .brake = 15.9, .response = 10.1, .angle = 0.50, .nitro = 1.10, .mass = 1.06, .loose = 0.60 },
    .{ .name = "Veneno", .style = "High speed stability", .top = 42.1, .drive = 3.33, .launch = 5.6, .grip = 1.01, .brake = 14.4, .response = 8.7, .angle = 0.39, .nitro = 1.06, .mass = 1.08, .loose = 0.56 },
    .{ .name = "Zonda R", .style = "Corner grip", .top = 39.3, .drive = 3.68, .launch = 6.8, .grip = 1.15, .brake = 17.2, .response = 12.6, .angle = 0.36, .nitro = 0.96, .mass = 0.93, .loose = 0.58 },
    .{ .name = "918 Spyder", .style = "Quick exits", .top = 39.8, .drive = 3.88, .launch = 8.8, .grip = 1.07, .brake = 16.2, .response = 11.5, .angle = 0.42, .nitro = 0.91, .mass = 0.97, .loose = 0.61 },
    .{ .name = "Chiron", .style = "Heavyweight", .top = 42.7, .drive = 3.25, .launch = 6.2, .grip = 0.96, .brake = 14.0, .response = 7.8, .angle = 0.43, .nitro = 1.08, .mass = 1.18, .loose = 0.57 },
    .{ .name = "CSL Hommage", .style = "Tight turns", .top = 38.9, .drive = 3.90, .launch = 8.2, .grip = 1.18, .brake = 17.6, .response = 13.4, .angle = 0.48, .nitro = 1.14, .mass = 0.9, .loose = 0.65 },
    .{ .name = "W1", .style = "Fast turn-in", .top = 41.5, .drive = 3.29, .launch = 7.2, .grip = 1.04, .brake = 15.5, .response = 12, .angle = 0.40, .nitro = 0.95, .mass = 0.94, .loose = 0.57 },
    .{ .name = "Venom F5", .style = "Straight-line speed", .top = 43.1, .drive = 3.16, .launch = 5.2, .grip = 0.94, .brake = 13.6, .response = 8.5, .angle = 0.46, .nitro = 0.97, .mass = 1.05, .loose = 0.55 },
    .{ .name = "GSX-R750", .style = "Top-end power", .top = 42.25, .drive = 3.22, .launch = 7.8, .grip = 1.01, .brake = 14.7, .response = 11, .angle = 0.27, .nitro = 1.04, .mass = 0.92, .loose = 0.57 },
    .{ .name = "GSX-R 750", .style = "Sprint launch", .top = 41.9, .drive = 3.52, .launch = 10.1, .grip = 1.02, .brake = 15.3, .response = 12.7, .angle = 0.31, .nitro = 0.92, .mass = 0.91, .loose = 0.59 },
    .{ .name = "XDiavel S", .style = "Strong acceleration", .top = 41.3, .drive = 3.65, .launch = 8.9, .grip = 1.05, .brake = 15.5, .response = 9.4, .angle = 0.34, .nitro = 1.01, .mass = 1.04, .loose = 0.61 },
    .{ .name = "Iron 883", .style = "Stable slides", .top = 39.75, .drive = 3.76, .launch = 7.4, .grip = 1.13, .brake = 16.7, .response = 9.1, .angle = 0.38, .nitro = 1.12, .mass = 1.09, .loose = 0.65 },
    .{ .name = "Motocompo", .style = "Agile lightweight", .top = 38.35, .drive = 4.24, .launch = 10.8, .grip = 1.24, .brake = 18.6, .response = 14.7, .angle = 0.28, .nitro = 1.18, .mass = 0.79, .loose = 0.66 },
    .{ .name = "DT 125", .style = "Loose surfaces", .top = 39.45, .drive = 3.92, .launch = 9.1, .grip = 1.15, .brake = 16.9, .response = 12.8, .angle = 0.33, .nitro = 1.09, .mass = 0.87, .loose = 0.80 },
    .{ .name = "Fat Boy", .style = "Heavy cruiser", .top = 40.6, .drive = 3.75, .launch = 8.5, .grip = 1.09, .brake = 15.9, .response = 8.1, .angle = 0.35, .nitro = 1.13, .mass = 1.16, .loose = 0.63 },
    .{ .name = "SX 125", .style = "Quick transitions", .top = 39.9, .drive = 3.69, .launch = 8.1, .grip = 1.12, .brake = 16.1, .response = 14.1, .angle = 0.37, .nitro = 1.02, .mass = 0.86, .loose = 0.76 },
    .{ .name = "FZ 16", .style = "Precision braking", .top = 39.65, .drive = 3.78, .launch = 9.9, .grip = 1.16, .brake = 18.3, .response = 12, .angle = 0.25, .nitro = 1.06, .mass = 0.88, .loose = 0.68 },
    .{ .name = "Night Rod", .style = "Nitro surge", .top = 41.65, .drive = 3.35, .launch = 7.0, .grip = 1.04, .brake = 14.5, .response = 8.8, .angle = 0.32, .nitro = 1.20, .mass = 1.1, .loose = 0.60 },
};
