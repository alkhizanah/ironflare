const api = @import("api.zig");
const scanfield = @import("scanfield.zig");
const math = @import("../math.zig");
const track = @import("roadkit_route.zig");

pub const field = scanfield.Field(@embedFile("roadkit_field.bin"));
pub const route = track.route;

pub fn dress(b: *api.Builder, comptime kit: type, items: anytype) void {
    field.build(b);

    for (items) |it| {
        const kind = kit.kit.of(it.k);
        const info = api.props.info(kind);

        b.placed.append(b.gpa, .{ .kind = kind, .pos = math.vec(it.x, it.y, it.z), .yaw = it.yaw, .scale = info.scale * it.s }) catch return;
    }
}

pub fn ground(x: f32, z: f32, road: [3]f32, land: [3]f32, land_b: [3]f32) api.Rgb {
    const k = api.light(x, z) * 255;

    if (field.edge(x, z) < 0) return api.shade(road, k);

    const variation = api.terrain.fbm(x * 0.08 + 3, z * 0.08 - 2);

    return api.shade(api.mix3(land, land_b, variation), k);
}
