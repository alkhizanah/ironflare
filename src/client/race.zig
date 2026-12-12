const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");

pub var pending = false;
pub var active = false;
pub var reopen_setup = false;
pub var config: shared.race.Config = .{};

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;

pub fn development() bool {
    if (std.c.getenv("DF_RACE_DEV") != null) return true;

    if (!assets.mobile) return false;

    var prop: [92]u8 = @splat(0);
    const n = __system_property_get("debug.df.racedev", &prop);

    return n > 0 and prop[0] == '1';
}

pub fn resetSelection() void {
    pending = false;
    active = false;
}

pub fn isRaceMap(m: shared.terrain.Map) bool {
    const d = shared.maps.get(m) orelse return false;

    return d.mode == .racing or (m == .racing and development());
}
