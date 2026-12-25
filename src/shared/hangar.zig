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

fn every() [folders.len]u8 {
    var out: [folders.len]u8 = undefined;

    for (&out, 0..) |*slot, i| slot.* = @intCast(i);

    return out;
}
