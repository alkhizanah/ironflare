pub const Voice = struct { kind: u8, file: []const u8, pitch: f32 = 1, gain: f32 = 1 };

const voices = [_]Voice{
    .{ .kind = 21, .file = "sounds/engine.ogg", .pitch = 0.92 },
    .{ .kind = 22, .file = "sounds/engine_22.ogg" },
    .{ .kind = 23, .file = "sounds/engine_23.ogg" },
    .{ .kind = 24, .file = "sounds/engine_24.ogg", .pitch = 0.94 },
    .{ .kind = 25, .file = "sounds/engine_25.ogg", .pitch = 1.02 },
    .{ .kind = 26, .file = "sounds/engine_26.ogg", .pitch = 0.86 },
};

pub fn of(kind: u8) ?Voice {
    for (voices) |v| {
        if (v.kind == kind) return v;
    }

    return null;
}
