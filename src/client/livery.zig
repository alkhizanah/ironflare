const settings = @import("settings.zig");
const shared = @import("shared");
pub const names = [_][:0]const u8{ "Original", "Glacier", "Ember", "Ion" };
pub const count = names.len;
pub const swatches = [_][3]u8{ .{ 186, 194, 199 }, .{ 116, 206, 242 }, .{ 240, 78, 24 }, .{ 168, 49, 234 } };
pub fn current() u8 {
    return if (settings.car_skin < count) settings.car_skin else 0;
}
pub fn select(skin: u8) void {
    settings.car_skin = if (skin < count) skin else 0;
}
pub const shader = @embedFile("paintmask.glsl") ++ "\n" ++ @embedFile("livery.glsl") ++ "\n";
pub const Finish = struct {
    kind: usize = 0,
    skin: u8 = 0,

    pub fn value(self: Finish, index: c_int) [4]f32 {
        if (self.skin == 0 or self.skin >= count) return @splat(0);
        const mode = @import("paintslots.zig").mode(self.kind, index);
        if (mode <= 0) return @splat(0);
        const spec = shared.vehicle.specs[self.kind];
        return .{ 2 / spec.width, 1 / spec.height, 2 / spec.length, @as(f32, @floatFromInt(self.skin)) * 16 + mode };
    }
};
