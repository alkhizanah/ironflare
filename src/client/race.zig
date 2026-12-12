const shared = @import("shared");

pub var pending = false;
pub var active = false;
pub var reopen_setup = false;
pub var config: shared.race.Config = .{};

pub fn resetSelection() void {
    pending = false;
    active = false;
}

pub fn isRaceMap(m: shared.terrain.Map) bool {
    const d = shared.maps.get(m) orelse return false;

    return d.mode == .racing;
}
