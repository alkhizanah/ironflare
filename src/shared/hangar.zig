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
pub const hull_hp = [folders.len]f32{ 850, 780, 800, 860, 880, 840, 980, 950, 900, 1700 };

fn every() [folders.len]u8 {
    var out: [folders.len]u8 = undefined;

    for (&out, 0..) |*slot, i| slot.* = @intCast(i);

    return out;
}
