const std = @import("std");
const shared = @import("shared");

const terrain = shared.terrain;
const world = shared.world;
const Map = terrain.Map;
const Hashes = shared.worldhash.Hashes;

const gpa = std.heap.page_allocator;

fn load(m: Map) Hashes {
    terrain.current = m;
    terrain.configure();
    world.build(gpa);

    const out = shared.worldhash.hashes();

    world.reset(gpa);

    return out;
}

test "a map builds the same after another map was built first" {
    var bad: usize = 0;

    for (std.enums.values(Map)) |m| {
        const fresh = load(m);

        for (std.enums.values(Map)) |before| {
            _ = load(before);

            const after = load(m);

            inline for (@typeInfo(Hashes).@"struct".field_names) |f| {
                if (@field(fresh, f) != @field(after, f)) {
                    std.debug.print("{s} {s} differs after {s}\n", .{ @tagName(m), f, @tagName(before) });
                    bad += 1;
                }
            }
        }
    }

    try std.testing.expectEqual(0, bad);
}

test "every map builds the same in a long chain of map changes" {
    var fresh: [std.enums.values(Map).len]Hashes = undefined;

    for (std.enums.values(Map), 0..) |m, i| fresh[i] = load(m);

    var round: usize = 0;

    while (round < 2) : (round += 1) {
        for (0..fresh.len) |i| {
            const at = if (round == 0) i else fresh.len - 1 - i;

            _ = load(std.enums.values(Map)[(at * 7 + 3) % fresh.len]);
            try std.testing.expectEqual(fresh[at], load(std.enums.values(Map)[at]));
        }
    }
}
