pub const folders = [_][:0]const u8{
    "kestrel",
    "lancer",
    "harrow",
    "monsoon",
    "gale",
    "cobra",
    "sickle",
    "marlin",
    "specter",
    "nightfall",
};

pub const fleet = every();
pub const heights = [folders.len]f32{ 5.75, 3.77, 4.45, 5.22, 5.94, 5.22, 4.69, 4.54, 1.96, 1.87 };
pub const missiles = [folders.len]u8{ 4, 2, 4, 4, 4, 2, 6, 4, 3, 6 };
pub const hull_hp = [folders.len]f32{ 850, 780, 800, 860, 880, 840, 980, 950, 900, 1700 };

fn every() [folders.len]u8 {
    var out: [folders.len]u8 = undefined;

    for (&out, 0..) |*slot, i| slot.* = @intCast(i);

    return out;
}
