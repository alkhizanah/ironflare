const settings = @import("settings.zig");

pub const weak = false;
pub var plain = false;

pub fn configure() void {
    plain = !settings.surface_detail;
}
