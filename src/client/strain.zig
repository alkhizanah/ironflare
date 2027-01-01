const assets = @import("assets.zig");
const settings = @import("settings.zig");

pub const weak = false;
pub var plain = false;
pub var modest = false;
pub var sampled = true;

pub fn configure() void {
    plain = !settings.surface_detail;
    modest = !assets.mobile and settings.surface_detail;
}
