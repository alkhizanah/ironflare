const std = @import("std");
const api = @import("api.zig");
const dk = @import("desert_kit.zig");
const jumppads = @import("../jumppads.zig");
const Piece = @import("../map.zig").Piece;

const wd = api.world;
const terrain = api.terrain;
const props = api.props;
const geom = api.geom;
const movement = api.movement;
const Builder = api.Builder;
const Rng = api.Rng;
const Kind = api.Kind;
const Vec3 = api.Vec3;
const vec = api.vec;
const half_pi = api.half_pi;
const coverNode = wd.coverNode;
const lowest = wd.lowest;
const covered = wd.covered;
const clearance = wd.clearance;
const safeSpawns = wd.safeSpawns;
const rotPoint = wd.rotPoint;
const kit_houses = wd.kit_houses;
const compound = wd.compound;
const kitHouse = wd.kitHouse;
const kit = dk.kit;

pub const def: api.Def = .{
    .name = "Frontier Town",
    .note = "Western main street, mine camp",
    .tint = .{ 232, 168, 90 },
    .facet = 2.5,
    .configure = setup,
    .height = height,
    .ground = groundColor,
    .road = roadDist,
    .flat = flatMask,
    .water = poolWater,
    .sea = .{ .level = pool_y, .offshore = offshore, .top = pool_y + 0.9, .tone = 0.48, .calm = 0.9, .lake = true },
    .build = frontier,
    .spots = setSpots,
    .props = &dk.table,
    .palette = .{
        .sun_dir = .{ -0.68, 0.51, -0.53 },
        .sun_tint = .{ 1.08, 1.0, 0.92 },
        .grade_tint = .{ 1.0, 1.0, 1.0 },
        .grade_sat = 1.0,
        .fog = 0.0021,
        .fog_start = 33,
        .fog_color = .{ 0.72, 0.60, 0.54 },
        .amb_sky = .{ 0.94, 1.0, 1.08 },
        .amb_ground = .{ 0.80, 0.76, 0.69 },
        .shade_tint = .{ 0.94, 0.98, 1.05 },
        .zenith = .{ 0.24, 0.40, 0.62 },
        .ao = 0.68,
        .sun_light = .{ 0.95, 0.86, 0.74 },
        .sky_fill = .{ 0.66, 0.69, 0.74 },
        .ground_fill = .{ 0.81, 0.73, 0.65 },
        .haze = 0.43,
        .cloud_horizon = 0.23,
        .sun_disk = 0.55,
        .sky = "tropic_cumulus",
        .sky_sun = 0.60,
        .sky_blend = 0.82,
    },
    .backdrop = .{ 206, 186, 146 },
    .floor_y = -3.5,
    .grip = 0.72,
    .scatter = .{ .flowers = 0, .litter = 0.15, .pebbles = 0.6 },
    .layers = true,
    .uv_scale = 64,
};

const HouseSite = struct { first: usize, count: usize, variant: usize, x: f32, z: f32, yaw: f32 };

var house_sites: [128]HouseSite = undefined;
var site_count: usize = 0;

fn frontier(b: *Builder) void {
    site_count = 0;
    desertNature(b);
    refit(b);
    clearHouses(b);
    seatMesas(b);
    dressTown(b);
    dressMine(b);
    dressHills(b);

    clearPads(b);
    // The outer cliff walls use nearby perches to size their collision
    // volumes. Finish fitting them before opening the streets.
    var gaps: std.ArrayList(usize) = .empty;
    defer gaps.deinit(b.gpa);

    fitProps(b, &gaps);
    fitHouses(b);
    fitButtes(b);
    rimWalls(b);
    std.mem.sort(usize, gaps.items, {}, std.sort.asc(usize));
    b.solids.orderedRemoveMany(gaps.items);

    furnish(b);

    for (b.placed.items) |*p| p.kind = reskin(p.kind);

    api.bed(b, &.{ kit.of(.rock_0), kit.of(.rock_1), kit.of(.rock_2), kit.of(.rock_3), kit.of(.rock_4), kit.of(.pillar), kit.of(.crate), kit.of(.barrel), kit.of(.box), kit.of(.bench), kit.of(.tumbleweed) }, 1);
    loadSeats(b.placed.items);
}

fn sameShape(a: geom.Shape, c: geom.Shape) bool {
    const p = a.bounds();
    const q = c.bounds();

    return std.meta.activeTag(a) == std.meta.activeTag(c) and p.min.sub(q.min).length() + p.max.sub(q.max).length() < 0.01;
}

fn clearPads(b: *Builder) void {
    const ring = jumppads.half + 2;

    for (b.placed.items) |*p| {
        if (p.kind != .kd_box and p.kind != .kd_crate and p.kind != .kd_barrel) continue;

        for (jumppads.forMap(.desert)) |pad| {
            const dx = p.pos.x - pad.x;
            const dz = p.pos.z - pad.z;

            if (@max(@abs(dx), @abs(dz)) > ring) continue;

            p.kind = .kd_barrel;

            if (@abs(dx) > @abs(dz)) p.pos.x = pad.x + std.math.copysign(ring, dx) else p.pos.z = pad.z + std.math.copysign(ring, dz);

            p.pos.y = terrain.height(p.pos.x, p.pos.z);
        }
    }
}

// Preserve the corral, wired poles and first barrel at each storefront.
// Evaluate after dressing so openings do not seed replacement clusters.
fn streetGap(p: wd.Placement) bool {
    const sites = @import("sites.zig");
    const x = p.pos.x;
    const z = p.pos.z;

    return switch (p.kind) {
        .kd_flag => sites.has(x, z, &.{ .{ -16.79, -69 }, .{ -1.59, 51 }, .{ 16, 31.3 }, .{ 45.3, -8 }, .{ 38.7, 7 } }),
        .kd_fence => sites.has(x, z, &.{
            .{ -15, -73 }, .{ -12.5, -73 }, .{ -10, -73 },    .{ -7.5, -73 },
            .{ -5, -73 },  .{ -2.5, -73 },  .{ 2.25, -63.6 }, .{ 2.25, -61 },
        }),
        .kd_bench => sites.has(x, z, &.{ .{ 28.95, 3.97 }, .{ -43.51, 48.11 } }),
        .kd_barrel => sites.has(x, z, &.{
            .{ -39.83, 24.24 }, .{ -29.97, -3.33 }, .{ -21.6, -33.73 }, .{ 3.29, -33.73 },
            .{ 8.33, -10.44 },  .{ 9.85, -61.4 },   .{ 12.55, -70.2 },  .{ 13.15, -54.5 },
            .{ 23.77, -34.26 }, .{ 38.29, -10.29 }, .{ 46.56, 23.97 },
        }),
        .kd_rock_0 => sites.has(x, z, &.{ .{ 18.75, -71 }, .{ 2.75, -67.5 }, .{ 21.75, -64 } }),
        .kd_rock_4 => sites.has(x, z, &.{
            .{ -55.79, 34.59 }, .{ -27.62, -62.97 }, .{ 3.95, -66.8 },  .{ 7.75, -59 },
            .{ 18.95, -55.8 },  .{ 22.95, -63.3 },   .{ 66.39, 42.13 },
        }),
        .kd_patch_1 => sites.has(x, z, &.{ .{ 16.75, -55.4 }, .{ 1.75, -66.4 }, .{ 20.75, -62.9 }, .{ -71.2, -55.8 } }),
        else => false,
    };
}

fn fitProps(b: *Builder, gaps: *std.ArrayList(usize)) void {
    const known = b.solids.items.len;
    var kept: usize = 0;

    for (b.placed.items) |p| {
        const skip = streetGap(p);

        if (!skip) {
            b.placed.items[kept] = p;
            kept += 1;
        }

        const info = props.info(p.kind);

        if (info.collide == .none or isMesa(p.kind)) continue;

        var draft: Builder = .{ .gpa = b.gpa };

        defer draft.placed.deinit(b.gpa);
        defer draft.solids.deinit(b.gpa);

        draft.putAt(p.kind, p.pos, p.yaw, p.scale / info.scale);

        if (draft.solids.items.len == 0) continue;

        const shape = draft.solids.items[0].shape;
        const at = for (b.solids.items[0..known], 0..) |s, i| {
            if (sameShape(s.shape, shape)) break i;
        } else null;
        const fitted: geom.Shape = if (info.group == .rock) .{ .box = boulderBox(p) } else shape;

        const index = at orelse b.solids.items.len;

        if (at) |i| b.solids.items[i].shape = fitted else b.solid(fitted);
        if (skip and index < b.solids.items.len) gaps.append(b.gpa, index) catch unreachable;
    }

    b.placed.shrinkRetainingCapacity(kept);
}

fn boulderBox(p: wd.Placement) geom.Aabb {
    const info = props.info(reskin(p.kind));
    const c = @abs(@cos(p.yaw));
    const s = @abs(@sin(p.yaw));
    const cx = (info.max[0] + info.min[0]) / 2 * p.scale;
    const cz = (info.max[2] + info.min[2]) / 2 * p.scale;
    const hx = (info.max[0] - info.min[0]) / 2 * p.scale;
    const hz = (info.max[2] - info.min[2]) / 2 * p.scale;
    const mid = rotPoint(p.pos.x, p.pos.z, p.yaw, cx, cz);
    const rx = 0.98 * @sqrt(hx * c * hx * c + hz * s * hz * s);
    const rz = 0.98 * @sqrt(hz * c * hz * c + hx * s * hx * s);

    return .{ .min = vec(mid[0] - rx, p.pos.y - 0.5, mid[1] - rz), .max = vec(mid[0] + rx, p.pos.y + info.max[1] * p.scale * 0.88, mid[1] + rz) };
}

fn fitHouses(b: *Builder) void {
    for (house_sites[0..site_count]) |s| {
        const y = lowest(s.x, s.z, @max(kit_houses[s.variant].w, kit_houses[s.variant].d) / 2 + 0.5) + 0.4;
        const kind = look(s.variant);

        for (dk.fittings(kind)) |f| {
            const r = wd.rotBox(s.x, s.z, s.yaw, f[0], f[1], f[2], f[3]);

            b.solid(.{ .box = .{ .min = vec(r[0], y + f[4], r[1]), .max = vec(r[2], y + f[5], r[3]) } });
        }

        const porch = dk.porch(kind) orelse continue;
        const r = wd.rotBox(s.x, s.z, s.yaw, -porch.x, porch.z[0], porch.x, porch.z[1]);
        const toward = rotPoint(0, 0, s.yaw, 0, -1);
        const rise: geom.Rise = if (@abs(toward[0]) > @abs(toward[1]))
            (if (toward[0] > 0) .pos_x else .neg_x)
        else
            (if (toward[1] > 0) .pos_z else .neg_z);

        b.solid(.{ .ramp = .{ .min = vec(r[0], y + porch.y[0], r[1]), .max = vec(r[2], y + porch.y[1], r[3]), .rise = rise } });
    }
}

fn isMesa(kind: Kind) bool {
    return kind == .kd_mesa_0 or kind == .kd_mesa_1 or kind == .kd_mesa_2;
}

const pad_free: f32 = 2.6;

const Touch = struct { kind: dk.K, x: f32, z: f32, yaw: f32, scale: f32 };

const touches = [_]Touch{
    .{ .kind = .brush, .x = -60.06, .z = -60.95, .yaw = 0.4, .scale = 0.62 },
    .{ .kind = .straw, .x = -59.46, .z = -46.35, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .straw, .x = -63.06, .z = -41.57, .yaw = 2.0, .scale = 0.42 },
    .{ .kind = .brush, .x = -65.29, .z = -30.89, .yaw = 2.0, .scale = 0.35 },
    .{ .kind = .cobbles, .x = -62.83, .z = -67.83, .yaw = 0.3, .scale = 0.45 },
    .{ .kind = .cobbles, .x = -62.28, .z = -65.28, .yaw = 1.2, .scale = 0.60 },
    .{ .kind = .cobbles, .x = -62.05, .z = -63.07, .yaw = 2.2, .scale = 0.45 },
    .{ .kind = .rubble, .x = -62.01, .z = -66.98, .yaw = 2.0, .scale = 0.45 },
    .{ .kind = .brush, .x = -79.22, .z = -34.08, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .cobbles, .x = -64.01, .z = -52.90, .yaw = 4.0, .scale = 0.35 },
    .{ .kind = .rubble, .x = -67.85, .z = -51.62, .yaw = 4.0, .scale = 0.30 },
    .{ .kind = .brush, .x = -36.81, .z = -55.58, .yaw = 0.0, .scale = 1.15 },
    .{ .kind = .brush, .x = -33.70, .z = -57.87, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .straw, .x = -36.11, .z = -57.03, .yaw = 1.0, .scale = 1.00 },
    .{ .kind = .brush, .x = 2.79, .z = -61.77, .yaw = 3.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 3.62, .z = -58.86, .yaw = 4.4, .scale = 0.90 },
    .{ .kind = .straw, .x = -26.79, .z = -56.15, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 16.93, .z = -48.70, .yaw = 1.0, .scale = 0.75 },
    .{ .kind = .straw, .x = -40.00, .z = -54.23, .yaw = 0.5, .scale = 0.75 },
    .{ .kind = .rubble, .x = -38.85, .z = -55.12, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .cobbles, .x = -38.90, .z = -53.99, .yaw = 2.0, .scale = 0.45 },
    .{ .kind = .rubble, .x = -40.63, .z = -54.31, .yaw = 3.0, .scale = 0.50 },
    .{ .kind = .cobbles, .x = -38.64, .z = -54.46, .yaw = 1.0, .scale = 0.40 },
    .{ .kind = .rubble, .x = -34.24, .z = -54.97, .yaw = 5.0, .scale = 0.40 },
    .{ .kind = .brush, .x = 4.78, .z = -73.07, .yaw = 5.0, .scale = 0.70 },
    .{ .kind = .straw, .x = 5.84, .z = -55.10, .yaw = 5.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 2.32, .z = -62.13, .yaw = 1.0, .scale = 0.70 },
    .{ .kind = .straw, .x = 0.58, .z = -60.32, .yaw = 2.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 6.32, .z = -57.06, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 36.61, .z = -75.70, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .straw, .x = 1.18, .z = -55.49, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .straw, .x = -0.86, .z = -57.34, .yaw = 1.0, .scale = 0.70 },
    .{ .kind = .straw, .x = 3.02, .z = -53.43, .yaw = 3.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 5.20, .z = -65.47, .yaw = 4.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 70.62, .z = 42.76, .yaw = 0.3, .scale = 0.85 },
    .{ .kind = .straw, .x = 70.19, .z = 42.16, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 71.06, .z = 44.22, .yaw = 1.0, .scale = 0.55 },
    .{ .kind = .brush, .x = 72.23, .z = 45.02, .yaw = 2.0, .scale = 0.50 },
    .{ .kind = .brush, .x = 69.99, .z = 44.81, .yaw = 3.0, .scale = 0.75 },
    .{ .kind = .brush, .x = 70.09, .z = 47.28, .yaw = 4.0, .scale = 0.75 },
    .{ .kind = .brush, .x = 69.36, .z = 48.11, .yaw = 5.0, .scale = 0.75 },
    .{ .kind = .brush, .x = 68.34, .z = 49.51, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .straw, .x = 68.03, .z = 45.79, .yaw = 0.4, .scale = 0.85 },
    .{ .kind = .straw, .x = 67.57, .z = 47.87, .yaw = 2.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 64.52, .z = 75.00, .yaw = 1.0, .scale = 0.70 },
    .{ .kind = .brush, .x = 62.94, .z = 72.66, .yaw = 2.0, .scale = 0.75 },
    .{ .kind = .brush, .x = 60.84, .z = 74.78, .yaw = 3.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 58.70, .z = 76.09, .yaw = 4.0, .scale = 0.70 },
    .{ .kind = .brush, .x = 56.81, .z = 77.13, .yaw = 5.0, .scale = 0.70 },
    .{ .kind = .straw, .x = 60.05, .z = 47.22, .yaw = 1.0, .scale = 0.95 },
    .{ .kind = .brush, .x = 60.19, .z = 47.33, .yaw = 4.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 58.14, .z = 51.30, .yaw = 1.0, .scale = 0.70 },
    .{ .kind = .brush, .x = 53.89, .z = 56.28, .yaw = 2.0, .scale = 0.60 },
    .{ .kind = .brush, .x = 50.08, .z = 75.29, .yaw = 3.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 45.38, .z = 64.63, .yaw = 4.0, .scale = 0.80 },
    .{ .kind = .straw, .x = 64.43, .z = 46.38, .yaw = 3.0, .scale = 0.55 },
    .{ .kind = .rubble, .x = 69.86, .z = 44.31, .yaw = 1.2, .scale = 0.55 },
    .{ .kind = .cobbles, .x = 69.16, .z = 43.71, .yaw = 0.2, .scale = 0.35 },
    .{ .kind = .rubble, .x = 66.55, .z = 51.59, .yaw = 2.0, .scale = 0.40 },
    .{ .kind = .rubble, .x = 63.76, .z = 42.37, .yaw = 1.0, .scale = 0.32 },
    .{ .kind = .brush, .x = 72.36, .z = 47.47, .yaw = 1.0, .scale = 0.50 },
    .{ .kind = .straw, .x = 69.16, .z = 43.71, .yaw = 2.0, .scale = 0.40 },
    .{ .kind = .brush, .x = 69.72, .z = 42.74, .yaw = 2.0, .scale = 0.35 },
    .{ .kind = .brush, .x = 35.79, .z = 46.89, .yaw = 0.0, .scale = 1.00 },
    .{ .kind = .brush, .x = 35.42, .z = 46.39, .yaw = 1.0, .scale = 1.10 },
    .{ .kind = .straw, .x = 36.56, .z = 45.71, .yaw = 3.0, .scale = 0.90 },
    .{ .kind = .brush, .x = 34.80, .z = 46.29, .yaw = 5.0, .scale = 0.70 },
    .{ .kind = .brush, .x = 33.31, .z = 46.17, .yaw = 2.0, .scale = 1.00 },
    .{ .kind = .straw, .x = 32.18, .z = 45.71, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 30.21, .z = 45.65, .yaw = 3.0, .scale = 0.90 },
    .{ .kind = .brush, .x = 27.59, .z = 45.87, .yaw = 4.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 35.74, .z = 47.56, .yaw = 4.0, .scale = 1.00 },
    .{ .kind = .cobbles, .x = 37.05, .z = 43.39, .yaw = 3.0, .scale = 0.35 },
    .{ .kind = .brush, .x = -73.62, .z = 55.97, .yaw = 1.0, .scale = 1.00 },
    .{ .kind = .brush, .x = -73.67, .z = 56.12, .yaw = 3.0, .scale = 0.80 },
    .{ .kind = .brush, .x = -73.96, .z = 54.57, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .cobbles, .x = -72.65, .z = 54.36, .yaw = 0.4, .scale = 0.85 },
    .{ .kind = .cobbles, .x = -72.73, .z = 57.02, .yaw = 1.0, .scale = 0.50 },
    .{ .kind = .cobbles, .x = -73.33, .z = 56.63, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .rubble, .x = -72.88, .z = 55.47, .yaw = 2.4, .scale = 0.55 },
    .{ .kind = .cobbles, .x = -72.81, .z = 56.47, .yaw = 4.0, .scale = 0.30 },
    .{ .kind = .cobbles, .x = -72.00, .z = 54.81, .yaw = 2.0, .scale = 0.60 },
    .{ .kind = .rubble, .x = -71.48, .z = 55.09, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .brush, .x = -43.29, .z = 57.55, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .brush, .x = -43.71, .z = 65.00, .yaw = 2.0, .scale = 1.00 },
    .{ .kind = .straw, .x = -45.43, .z = 67.25, .yaw = 3.0, .scale = 0.75 },
    .{ .kind = .straw, .x = -45.81, .z = 66.83, .yaw = 1.0, .scale = 0.75 },
    .{ .kind = .brush, .x = -47.09, .z = 67.54, .yaw = 4.0, .scale = 0.60 },
    .{ .kind = .brush, .x = -48.41, .z = 69.32, .yaw = 2.0, .scale = 0.85 },
    .{ .kind = .brush, .x = -47.51, .z = 69.30, .yaw = 3.0, .scale = 1.00 },
    .{ .kind = .straw, .x = -48.06, .z = 69.65, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .straw, .x = -49.06, .z = 69.50, .yaw = 2.0, .scale = 0.75 },
    .{ .kind = .straw, .x = -48.68, .z = 69.81, .yaw = 4.0, .scale = 0.60 },
    .{ .kind = .straw, .x = -49.22, .z = 69.91, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .brush, .x = -46.80, .z = 67.94, .yaw = 1.0, .scale = 0.40 },
    .{ .kind = .rubble, .x = -47.11, .z = 66.86, .yaw = 0.4, .scale = 0.95 },
    .{ .kind = .cobbles, .x = -47.10, .z = 65.73, .yaw = 1.0, .scale = 0.50 },
    .{ .kind = .cobbles, .x = -47.55, .z = 65.05, .yaw = 2.0, .scale = 0.60 },
    .{ .kind = .rubble, .x = -47.92, .z = 68.27, .yaw = 3.0, .scale = 0.85 },
    .{ .kind = .rubble, .x = -47.90, .z = 67.72, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .rubble, .x = -47.25, .z = 67.92, .yaw = 5.0, .scale = 0.70 },
    .{ .kind = .brush, .x = -47.14, .z = 32.14, .yaw = 1.0, .scale = 0.90 },
    .{ .kind = .brush, .x = -46.79, .z = 38.82, .yaw = 2.0, .scale = 0.90 },
    .{ .kind = .brush, .x = -43.09, .z = 27.82, .yaw = 4.0, .scale = 1.00 },
    .{ .kind = .rubble, .x = -48.59, .z = 44.94, .yaw = 2.0, .scale = 1.10 },
    .{ .kind = .rubble, .x = -47.06, .z = 48.24, .yaw = 3.0, .scale = 1.10 },
    .{ .kind = .rubble, .x = -45.93, .z = 51.83, .yaw = 4.0, .scale = 1.10 },
    .{ .kind = .rubble, .x = -44.90, .z = 54.71, .yaw = 1.0, .scale = 1.10 },
    .{ .kind = .brush, .x = -44.03, .z = 55.85, .yaw = 3.0, .scale = 0.70 },
    .{ .kind = .brush, .x = -16.36, .z = -1.04, .yaw = 1.0, .scale = 0.70 },
    .{ .kind = .straw, .x = -16.53, .z = 1.84, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .straw, .x = -16.61, .z = 3.31, .yaw = 4.0, .scale = 0.70 },
    .{ .kind = .brush, .x = -16.71, .z = -6.58, .yaw = 3.0, .scale = 0.50 },
    .{ .kind = .straw, .x = -14.22, .z = -8.58, .yaw = 1.0, .scale = 0.60 },
    .{ .kind = .cobbles, .x = -13.65, .z = 3.92, .yaw = 1.0, .scale = 0.28 },
    .{ .kind = .rubble, .x = -16.20, .z = 0.89, .yaw = 1.0, .scale = 0.40 },
    .{ .kind = .straw, .x = 38.86, .z = 10.19, .yaw = 3.0, .scale = 0.80 },
    .{ .kind = .straw, .x = 50.93, .z = 10.06, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .brush, .x = 50.39, .z = 7.61, .yaw = 5.0, .scale = 0.60 },
    .{ .kind = .straw, .x = 27.20, .z = -24.52, .yaw = 3.0, .scale = 0.50 },
    .{ .kind = .reeds, .x = -70.90, .z = 55.40, .yaw = 0.4, .scale = 1.00 },
    .{ .kind = .reeds, .x = -70.50, .z = 53.60, .yaw = 2.4, .scale = 0.85 },
    .{ .kind = .reeds, .x = -70.20, .z = 52.00, .yaw = 4.0, .scale = 0.95 },
    .{ .kind = .reeds, .x = -71.00, .z = 57.30, .yaw = 1.2, .scale = 0.75 },
    .{ .kind = .reeds, .x = -69.30, .z = 49.60, .yaw = 3.0, .scale = 0.90 },
    .{ .kind = .shrub, .x = -70.20, .z = 48.60, .yaw = 1.0, .scale = 1.00 },
    .{ .kind = .brush, .x = -71.75, .z = 55.00, .yaw = 2.4, .scale = 0.68 },
    .{ .kind = .straw, .x = -71.87, .z = 53.13, .yaw = 5.4, .scale = 0.61 },
    .{ .kind = .brush, .x = -43.26, .z = 62.71, .yaw = 3.7, .scale = 0.82 },
    .{ .kind = .straw, .x = -42.64, .z = 62.19, .yaw = 0.9, .scale = 0.70 },
    .{ .kind = .brush, .x = -33.20, .z = -55.67, .yaw = 0.8, .scale = 0.80 },
    .{ .kind = .straw, .x = -33.69, .z = -55.48, .yaw = 1.3, .scale = 0.56 },
    .{ .kind = .brush, .x = -29.97, .z = -56.28, .yaw = 1.6, .scale = 1.02 },
    .{ .kind = .brush, .x = -25.05, .z = -57.07, .yaw = 0.8, .scale = 0.60 },
    .{ .kind = .shrub, .x = -63.00, .z = 45.50, .yaw = 3.0, .scale = 1.15 },
    .{ .kind = .shrub, .x = -61.00, .z = 44.60, .yaw = 0.6, .scale = 1.30 },
    .{ .kind = .shrub, .x = -58.70, .z = 45.10, .yaw = 4.0, .scale = 1.00 },
    .{ .kind = .shrub, .x = -69.00, .z = 47.00, .yaw = 2.0, .scale = 0.90 },
    .{ .kind = .willow, .x = -63.90, .z = 42.00, .yaw = 1.0, .scale = 0.62 },
    .{ .kind = .shrub, .x = -56.30, .z = 45.60, .yaw = 2.0, .scale = 0.80 },
    .{ .kind = .reeds, .x = -62.00, .z = 46.70, .yaw = 2.0, .scale = 0.90 },
    .{ .kind = .reeds, .x = -59.60, .z = 46.60, .yaw = 5.0, .scale = 0.80 },
    .{ .kind = .reeds, .x = -64.20, .z = 48.20, .yaw = 1.0, .scale = 0.70 },
};

const outcrops = [_]Touch{
    .{ .kind = .boulder, .x = -55.20, .z = -62.00, .yaw = 0.6, .scale = 1.00 },
    .{ .kind = .boulder, .x = -23.40, .z = -58.70, .yaw = 2.1, .scale = 1.00 },
    .{ .kind = .boulder, .x = 0.20, .z = -63.40, .yaw = 3.6, .scale = 0.75 },
    .{ .kind = .boulder, .x = 0.60, .z = -70.80, .yaw = 1.0, .scale = 0.80 },
    .{ .kind = .rock_4, .x = -69.60, .z = -33.50, .yaw = 0.4, .scale = 1.00 },
    .{ .kind = .rock_0, .x = -68.10, .z = -36.80, .yaw = 1.4, .scale = 0.75 },
    .{ .kind = .cairn, .x = -45.80, .z = 45.40, .yaw = 0.5, .scale = 1.05 },
    .{ .kind = .cairn, .x = -50.60, .z = 41.20, .yaw = 2.5, .scale = 0.80 },
    .{ .kind = .barrel, .x = 25.10, .z = -33.45, .yaw = 0.3, .scale = 1.00 },
    .{ .kind = .barrel, .x = 10.70, .z = -34.10, .yaw = 0.8, .scale = 1.00 },
    .{ .kind = .crate, .x = 1.25, .z = -38.40, .yaw = 1.57, .scale = 0.80 },
    .{ .kind = .crate, .x = -43.70, .z = -44.20, .yaw = 0.08, .scale = 0.72 },
    .{ .kind = .crate, .x = 8.20, .z = -9.13, .yaw = 1.57, .scale = 0.85 },
};

fn furnish(b: *Builder) void {
    for (outcrops) |t| {
        const info = dk.table[@backingInt(t.kind)];
        const low = lowest(t.x, t.z, if (info.group == .rock) 1.1 * t.scale else 0.3);

        b.putAt(kit.of(t.kind), vec(t.x, low + 0.4, t.z), t.yaw, t.scale);
    }

    trestleBridge(b, -66, 45, 8, 2.2);
    openShed(b, 14.5, -49.5, false);
    openShed(b, -15.3, -12.3, true);

    const first = b.scenery.items.len;

    for (touches) |t| garnish(b, t.kind, t.x, t.z, t.yaw, t.scale);

    porches(b);
    bankStones(b);
    footings(b);
    slopes(b);
    windows(b);
    fallen(b);

    for (b.scenery.items[first..]) |*p| p.extra = true;
}

fn windows(b: *Builder) void {
    for ([_]f32{ 5.70, -6.67 }) |z| {
        fixture(b, .cornice, -17.40, 6.72, z, half_pi, 1);

        for ([_]f32{ -2.9, 0, 2.9 }) |o| {
            fixture(b, .casement, -17.41, 4.34, z + o, half_pi, 1);

            if (o == 2.9 and z < 0) {
                fixture(b, .portal, -17.41, 0.05, z + o, half_pi, 1);
                continue;
            }

            fixture(b, .casement, -17.41, 1.05, z + o, half_pi, 1);
            fixture(b, .pane, -17.41, 0.12, z + o, half_pi, 0.40);
        }
    }

    // The painted shop wall sits forward of the collision box. Fit the
    // window between the corner post and the diagonal brace above the keg.
    for ([_]f32{ 18.51, 26.16, 39.81 }) |x| fixture(b, .pane, x - 2.70, 1.87, -36.676, 0, 0.66);
}

fn fixture(b: *Builder, kind: dk.K, x: f32, y: f32, z: f32, yaw: f32, scale: f32) void {
    b.scenery.append(b.gpa, .{ .kind = kit.of(kind), .pos = vec(x, y, z), .yaw = yaw, .scale = scale }) catch return;
}

fn fallen(b: *Builder) void {
    var r: Rng = .{ .state = 90217 };

    for (0..150) |k| {
        const t = r.range(-74, 74);
        const out = r.range(76.6, 79.4);
        const x = switch (k % 4) {
            0 => -out,
            1 => out,
            else => t,
        };
        const z = switch (k % 4) {
            2 => -out,
            3 => out,
            else => t,
        };
        const pick = r.next();
        const spin = r.range(0, 6.283);
        const size = r.range(0.35, 0.84);

        if (terrain.roadDistance(x, z) < terrain.road_half + 2 or terrain.normal(x, z).y < 0.82) continue;
        if (pick < 0.45 and (terrain.height(x, z) > 3.5 or terrain.normal(x, z).y < 0.91)) continue;

        garnish(b, if (pick < 0.45) .boulder else if (pick < 0.75) .rubble else .cobbles, x, z, spin, if (pick < 0.45) size else size * 1.5);
    }
}

fn garnish(b: *Builder, kind: dk.K, x: f32, z: f32, yaw: f32, scale: f32) void {
    const radius: f32 = switch (kind) {
        .rubble, .cobbles => 0.62,
        .boulder => 0.94,
        else => 0.35,
    };

    b.scenery.append(b.gpa, .{ .kind = kit.of(kind), .pos = vec(x, lowest(x, z, radius * scale) + 0.41, z), .yaw = yaw, .scale = scale }) catch return;
}

fn trestleBridge(b: *Builder, x: f32, z0: f32, comptime bays: usize, deck: f32) void {
    const wide: f32 = 1.42;
    const bay: f32 = 3;
    const z1 = z0 + bay * bays;
    const foot = deck - 0.75;

    b.placed.append(b.gpa, .{ .kind = kit.of(.trestle_ramp), .pos = vec(x, deck, z0 - bay), .yaw = 0, .scale = 1 }) catch return;
    b.solid(.{ .ramp = .{ .min = vec(x - wide, foot, z0 - bay), .max = vec(x + wide, deck, z0), .rise = .pos_z } });
    b.solid(.{ .box = .{ .min = vec(x - wide, deck - 0.45, z0), .max = vec(x + wide, deck, z1) } });

    for ([_]f32{ -1, 1 }) |side| {
        const rail = x + side * (wide - 0.05);

        b.solidAs(.{ .box = .{ .min = vec(rail - 0.07, deck, z0), .max = vec(rail + 0.07, deck + 1.15, z1) } }, .open);
        b.solidAs(.{ .box = .{ .min = vec(rail - 0.07, foot, z0 - bay), .max = vec(rail + 0.07, deck + 0.75, z0) } }, .open);
    }

    for (0..bays) |k| {
        const z = z0 + bay * @as(f32, @floatFromInt(k));

        b.placed.append(b.gpa, .{ .kind = kit.of(.trestle), .pos = vec(x, deck, z), .yaw = 0, .scale = 1 }) catch return;
        b.solid(.{ .box = .{ .min = vec(x - 1.57, deck - 0.80, z - 0.17), .max = vec(x + 1.57, deck - 0.45, z + 0.17) } });

        for ([_]f32{ -1.12, 0, 1.12 }) |post| b.solid(.{ .box = .{ .min = vec(x + post - 0.17, deck - 4.6, z - 0.17), .max = vec(x + post + 0.17, deck - 0.80, z + 0.17) } });
    }
}

fn openShed(b: *Builder, x: f32, z: f32, turned: bool) void {
    const y = lowest(x, z, 1.7) + 0.45;
    const long: f32 = 1.70;
    const deep: f32 = 1.35;
    const eave: f32 = 2.12;
    const hx: f32 = if (turned) deep else long;
    const hz: f32 = if (turned) long else deep;

    b.placed.append(b.gpa, .{ .kind = kit.of(.shed), .pos = vec(x, y, z), .yaw = if (turned) half_pi else 0, .scale = 1 }) catch return;

    for ([_]f32{ -1, 1 }) |sx| {
        for ([_]f32{ -1, 1 }) |sz| b.solid(.{ .box = .{ .min = vec(x + sx * hx - 0.1, y - 0.4, z + sz * hz - 0.1), .max = vec(x + sx * hx + 0.1, y + 2.3, z + sz * hz + 0.1) } });
    }

    if (turned) {
        b.solid(.{ .ramp = .{ .min = vec(x - 1.7, y + 2.22, z - eave), .max = vec(x + 1.7, y + 3.32, z), .rise = .pos_z } });
        b.solid(.{ .ramp = .{ .min = vec(x - 1.7, y + 2.22, z), .max = vec(x + 1.7, y + 3.32, z + eave), .rise = .neg_z } });
    } else {
        b.solid(.{ .ramp = .{ .min = vec(x - eave, y + 2.22, z - 1.7), .max = vec(x, y + 3.32, z + 1.7), .rise = .pos_x } });
        b.solid(.{ .ramp = .{ .min = vec(x, y + 2.22, z - 1.7), .max = vec(x + eave, y + 3.32, z + 1.7), .rise = .neg_x } });
    }
}

fn porches(b: *Builder) void {
    for (house_sites[0..site_count], 0..) |s, i| {
        const kind = look(s.variant);
        const porch = dk.porch(kind) orelse continue;
        const y = lowest(s.x, s.z, @max(kit_houses[s.variant].w, kit_houses[s.variant].d) / 2 + 0.5) + 0.4;
        // The raised shop deck starts beyond the canopy's rear edge.
        const seat: ?api.Vec3 = switch (kind) {
            .house_6 => vec(-1.04, 0.1, porch.z[0] + 0.32),
            .house_8 => vec(-2.13, 0.598, 2.99),
            .house_7 => vec(-2.30, 0.1, porch.z[0] + 0.32),
            .house_3 => vec(-1.90, 0.1, porch.z[0] + 0.32),
            else => null,
        };

        if (seat) |p| {
            const at = local(s, p.x, p.z);

            b.scenery.append(b.gpa, .{ .kind = kit.of(.settle), .pos = vec(at[0], y + p.y, at[1]), .yaw = s.yaw, .scale = 1 }) catch return;
        }

        if (kind == .house_6 and s.z < 0) {
            // Centre the tub over the wooden stand beside the barrel.
            const at = local(s, -2.30, 4.72);

            b.scenery.append(b.gpa, .{ .kind = kit.of(.tub), .pos = vec(at[0], y + 0.675, at[1]), .yaw = s.yaw + 0.4, .scale = 0.89 }) catch return;
        }

        const tread = local(s, if (i % 2 == 0) @as(f32, 0.9) else -0.9, porch.z[1] + 0.22);

        if (terrain.height(tread[0], tread[1]) < y - 0.15) garnish(b, .step, tread[0], tread[1], s.yaw, 1);
    }
}

fn onBridge(x: f32, z: f32) bool {
    return @abs(x + 66) < 2.1 and z > 40.5 and z < 70.5;
}

fn bankStones(b: *Builder) void {
    var r: Rng = .{ .state = 60611 };

    for (0..64) |k| {
        const turn = (@as(f32, @floatFromInt(k)) + r.next()) * 6.283 / 64.0;
        const out = r.range(0.1, 2.4);
        const reach = offshore(terrain.oasis[0] + @cos(turn), terrain.oasis[1] + @sin(turn)) + 1 + out;
        const x = terrain.oasis[0] + @cos(turn) * reach;
        const z = terrain.oasis[1] + @sin(turn) * reach;
        const pick = r.next();

        if (onBridge(x, z) or covered(b, x, z, 0.3)) continue;

        if (pick < 0.44) garnish(b, .cobbles, x, z, r.range(0, 6.283), r.range(0.55, 1.35)) else if (pick < 0.72) garnish(b, .rubble, x, z, r.range(0, 6.283), r.range(0.55, 1.15)) else if (pick < 0.90) garnish(b, .reeds, x, z, r.range(0, 6.283), r.range(0.6, 1.0)) else garnish(b, .brush, x, z, r.range(0, 6.283), r.range(0.5, 0.8));
    }
}

fn padNear(x: f32, z: f32) bool {
    for (jumppads.forMap(.desert)) |pad| {
        if (@max(@abs(x - pad.x), @abs(z - pad.z)) < jumppads.half + pad_free) return true;
    }

    return false;
}

fn footings(b: *Builder) void {
    var r: Rng = .{ .state = 73331 };

    for (house_sites[0..site_count]) |s| {
        const info = dk.table[@backingInt(look(s.variant))];

        for (0..9) |k| {
            const side = k % 3;
            const out = r.range(0.15, 0.55);
            const t = r.next();
            const at = switch (side) {
                0 => local(s, info.min[0] - out, std.math.lerp(info.min[2], info.max[2] - 2, t)),
                1 => local(s, info.max[0] + out, std.math.lerp(info.min[2], info.max[2] - 2, t)),
                else => local(s, std.math.lerp(info.min[0], info.max[0], t), info.min[2] - out),
            };

            if (insideHouse(at[0], at[1], 0.05) or padNear(at[0], at[1]) or !api.inArena(at[0], at[1], 0)) continue;

            const pick = r.next();

            if (pick < 0.38) garnish(b, .rubble, at[0], at[1], r.range(0, 6.283), r.range(0.28, 0.5)) else if (pick < 0.72) garnish(b, .straw, at[0], at[1], r.range(0, 6.283), r.range(0.4, 0.75)) else garnish(b, .brush, at[0], at[1], r.range(0, 6.283), r.range(0.35, 0.6));
        }
    }
}

const rockfalls = [_]Touch{
    .{ .kind = .boulder, .x = -34.88, .z = -55.97, .yaw = 2.42, .scale = 0.51 },
    .{ .kind = .rock_0, .x = -35.89, .z = -55.45, .yaw = 3.28, .scale = 0.23 },
    .{ .kind = .rock_0, .x = -34.62, .z = -55.18, .yaw = 1.83, .scale = 0.15 },
    .{ .kind = .brush, .x = -35.95, .z = -56.18, .yaw = 0.31, .scale = 0.76 },
    .{ .kind = .straw, .x = -36.44, .z = -55.18, .yaw = 2.9, .scale = 0.66 },
    .{ .kind = .straw, .x = -32.32, .z = -55.66, .yaw = 0.7, .scale = 0.62 },
    .{ .kind = .brush, .x = -31.32, .z = -56.57, .yaw = 5.53, .scale = 0.92 },
    .{ .kind = .rock_0, .x = -30.63, .z = -55.75, .yaw = 4.37, .scale = 0.37 },
    .{ .kind = .straw, .x = -28.64, .z = -56.34, .yaw = 0.34, .scale = 0.95 },
    .{ .kind = .rock_2, .x = -4.77, .z = -83.65, .yaw = 1.12, .scale = 1.13 },
    .{ .kind = .rock_0, .x = -3.61, .z = -83.28, .yaw = 2.59, .scale = 0.79 },
    .{ .kind = .boulder, .x = 4.36, .z = -76.39, .yaw = 1.62, .scale = 0.95 },
    .{ .kind = .rock_1, .x = 4.85, .z = -77.86, .yaw = 4.02, .scale = 0.51 },
    .{ .kind = .brush, .x = -6.18, .z = -79.52, .yaw = 1.81, .scale = 1.03 },
    .{ .kind = .rock_0, .x = -9.27, .z = -80.91, .yaw = 2.75, .scale = 0.66 },
    .{ .kind = .rock_0, .x = -8.96, .z = -78.18, .yaw = 3.05, .scale = 0.35 },
    .{ .kind = .rock_0, .x = -7.45, .z = -76.14, .yaw = 0.89, .scale = 0.64 },
    .{ .kind = .rock_2, .x = -6.2, .z = -81.84, .yaw = 4.86, .scale = 0.66 },
    .{ .kind = .rock_0, .x = -5.57, .z = -81.07, .yaw = 3.3, .scale = 0.55 },
    .{ .kind = .brush, .x = -4.49, .z = -77.97, .yaw = 2.67, .scale = 0.86 },
    .{ .kind = .boulder, .x = -2.44, .z = -77.35, .yaw = 4.91, .scale = 0.74 },
    .{ .kind = .rock_0, .x = -1.32, .z = -76.6, .yaw = 4.35, .scale = 0.44 },
    .{ .kind = .rock_1, .x = -0.31, .z = -79.4, .yaw = 5.7, .scale = 0.68 },
    .{ .kind = .rock_0, .x = 1.5, .z = -80.85, .yaw = 2.66, .scale = 0.94 },
    .{ .kind = .rock_1, .x = 2.54, .z = -80.13, .yaw = 0.62, .scale = 0.65 },
    .{ .kind = .brush, .x = 2.64, .z = -77.1, .yaw = 1.62, .scale = 1.04 },
    .{ .kind = .rock_0, .x = 6.55, .z = -78.32, .yaw = 2.47, .scale = 1.1 },
    .{ .kind = .rock_2, .x = 8.56, .z = -79.6, .yaw = 4.75, .scale = 0.94 },
    .{ .kind = .rock_0, .x = 72.62, .z = 44.85, .yaw = 3.05, .scale = 0.24 },
    .{ .kind = .straw, .x = 73.85, .z = 45.53, .yaw = 5.26, .scale = 0.68 },
    .{ .kind = .rock_0, .x = 76.96, .z = 47.8, .yaw = 0.19, .scale = 0.71 },
    .{ .kind = .rock_0, .x = 76.14, .z = 48.27, .yaw = 4.26, .scale = 0.32 },
    .{ .kind = .brush, .x = 75.16, .z = 49.96, .yaw = 4.53, .scale = 0.76 },
    .{ .kind = .straw, .x = 74.85, .z = 50.97, .yaw = 5.32, .scale = 0.83 },
    .{ .kind = .rock_1, .x = 78.1, .z = 54.6, .yaw = 2.73, .scale = 0.87 },
    .{ .kind = .rock_0, .x = 77.42, .z = 54.27, .yaw = 1.82, .scale = 0.52 },
    .{ .kind = .rock_0, .x = 76.69, .z = 52.93, .yaw = 5.3, .scale = 0.27 },
    .{ .kind = .brush, .x = 75.36, .z = 56.48, .yaw = 3.38, .scale = 0.83 },
    .{ .kind = .boulder, .x = 77.63, .z = 62.25, .yaw = 5.55, .scale = 0.88 },
    .{ .kind = .straw, .x = 76.21, .z = 60.95, .yaw = 4.5, .scale = 0.95 },
    .{ .kind = .rock_0, .x = 76.86, .z = 63.71, .yaw = 2.77, .scale = 0.41 },
    .{ .kind = .rock_1, .x = 77.23, .z = 67.39, .yaw = 2.9, .scale = 0.83 },
    .{ .kind = .brush, .x = 76.93, .z = 68.24, .yaw = 5.22, .scale = 0.88 },
    .{ .kind = .rock_0, .x = 69.47, .z = 77.25, .yaw = 3.45, .scale = 0.43 },
    .{ .kind = .brush, .x = 68.43, .z = 76.73, .yaw = 1.98, .scale = 0.85 },
    .{ .kind = .rock_0, .x = 66.51, .z = 78.45, .yaw = 5.31, .scale = 0.86 },
    .{ .kind = .rock_0, .x = 65.75, .z = 77.43, .yaw = 2.22, .scale = 0.49 },
};

fn slopes(b: *Builder) void {
    for (rockfalls) |t| {
        const sink: f32 = switch (t.kind) {
            .brush, .straw => 0.11,
            .boulder => 0.47,
            .rock_0 => 0.54,
            .rock_1 => 0.87,
            .rock_2 => 1.19,
            else => unreachable,
        };

        fixture(b, t.kind, t.x, terrain.height(t.x, t.z) - sink * t.scale, t.z, t.yaw, t.scale);
    }

    var r: Rng = .{ .state = 40417 };
    var grown: usize = 0;
    var tries: usize = 0;

    while (grown < 170 - rockfalls.len and tries < 2600) : (tries += 1) {
        const x = r.range(-80, 80);
        const z = r.range(-80, 80);
        const steep = terrain.normal(x, z).y;

        if (@max(@abs(x), @abs(z)) < 54 or steep < 0.74 or steep > 0.985 or offshore(x, z) > -1.5 or onBridge(x, z) or inStreet(x, z, 0.4) or insideHouse(x, z, 0.3) or terrain.roadDistance(x, z) < terrain.road_half + 1) continue;

        const pick = r.next();

        if (pick < 0.55) garnish(b, .brush, x, z, r.range(0, 6.283), r.range(0.45, 0.95)) else if (pick < 0.80) garnish(b, .straw, x, z, r.range(0, 6.283), r.range(0.6, 1.1)) else garnish(b, .rubble, x, z, r.range(0, 6.283), r.range(0.5, 1.2));

        grown += 1;
    }
}

fn fitButtes(b: *Builder) void {
    for (b.placed.items) |p| {
        if (!isMesa(p.kind) or !api.inArena(p.pos.x, p.pos.z, 0)) continue;

        const k: dk.K = switch (p.kind) {
            .kd_mesa_0 => .mesa_0,
            .kd_mesa_1 => .mesa_1,
            else => .mesa_2,
        };

        for (dk.buttes(k)) |f| b.solidAs(.{ .box = .{ .min = vec(p.pos.x + f[0], p.pos.y + f[4], p.pos.z + f[1]), .max = vec(p.pos.x + f[2], p.pos.y + f[5], p.pos.z + f[3]) } }, .rough);
    }
}

const rim_step: f32 = 4;
const rim_near: f32 = 74;
const rim_far: f32 = 76.5;
const rim_slab: f32 = 3.4;
const rim_corner: f32 = 72;
const rim_rise: f32 = 6.8;
const rim_shelf: f32 = 4;

fn rimWalls(b: *Builder) void {
    const known = b.solids.items.len;

    for ([_]bool{ true, false }) |along_z| {
        for ([_]f32{ -1, 1 }) |side| {
            var t: f32 = -rim_corner;

            while (t < rim_corner) : (t += rim_step) rimWall(b, known, along_z, side, t);
        }
    }

    for ([_]f32{ -1, 1 }) |sx| {
        for ([_]f32{ -1, 1 }) |sz| {
            const near = rim_corner;
            const far = rim_far + 5;
            const low = @min(terrain.height(sx * near, sz * near), terrain.height(sx * rim_far, sz * near), terrain.height(sx * near, sz * rim_far));
            const high = @max(terrain.height(sx * near, sz * near), terrain.height(sx * rim_far, sz * near), terrain.height(sx * near, sz * rim_far));

            rimBlock(b, .{ @min(sx * near, sx * far), @min(sz * near, sz * far), @max(sx * near, sx * far), @max(sz * near, sz * far) }, low - 1, high + rim_rise);
        }
    }
}

fn rimHeight(along_z: bool, side: f32, out: f32, t: f32) f32 {
    return if (along_z) terrain.height(side * out, t) else terrain.height(t, side * out);
}

fn rimWall(b: *Builder, known: usize, along_z: bool, side: f32, t: f32) void {
    var out = rim_near + 0.5;
    var low: f32 = 1e9;
    var high: f32 = -1e9;

    while (out < rim_far) : (out += 0.25) {
        var climb: f32 = 0;
        var k: f32 = 0;

        while (k <= rim_step) : (k += 1) climb = @max(climb, rimHeight(along_z, side, out, t + k) - rimHeight(along_z, side, rim_near, t + k));

        if (climb > 1) break;
    }

    var k: f32 = 0;

    while (k <= rim_step) : (k += 1) {
        const y = rimHeight(along_z, side, out, t + k);

        low = @min(low, y);
        high = @max(high, y);

        for ([_]f32{ 66, 69, 72, 74 }) |inner| {
            for ([_]f32{ -rim_step, 0, rim_step }) |beside| high = @max(high, rimHeight(along_z, side, inner, t + k + beside));
        }
    }

    high = @max(high, rimPerch(b.solids.items[0..known], along_z, side, t, high));

    const shelf = high + rim_shelf;
    const back = rimBack(along_z, side, t, out, shelf + 0.4);

    rimStrip(b, along_z, side, t, out, @max(out, back) + 2, low - 0.5, shelf);
    rimStrip(b, along_z, side, t, back, @max(out, back) + 4, shelf, high + rim_rise);
}

fn rimPerch(solids: []const Piece, along_z: bool, side: f32, t: f32, ground: f32) f32 {
    var top = ground;

    for (solids) |s| {
        const box = s.shape.bounds();
        const near = if (along_z) (if (side > 0) box.max.x else -box.min.x) else (if (side > 0) box.max.z else -box.min.z);
        const from = if (along_z) box.min.z else box.min.x;
        const to = if (along_z) box.max.z else box.max.x;

        if (near < rim_near - 6 or near > rim_near + 6 or to < t - 5 or from > t + rim_step + 5) continue;

        if (box.max.y < ground + 6) top = @max(top, box.max.y);
    }

    return top;
}

fn rimBack(along_z: bool, side: f32, t: f32, out: f32, y: f32) f32 {
    var back = out;

    while (back < out + 6) : (back += 0.25) {
        var k: f32 = 0;

        while (k <= rim_step) : (k += 1) {
            if (rimHeight(along_z, side, back, t + k) >= y) return back;
        }
    }

    return out;
}

fn rimStrip(b: *Builder, along_z: bool, side: f32, t: f32, from: f32, to: f32, low: f32, top: f32) void {
    const a = @min(side * from, side * to);
    const c = @max(side * from, side * to);

    rimBlock(b, if (along_z) .{ a, t, c, t + rim_step } else .{ t, a, t + rim_step, c }, low, top);
}

fn rimBlock(b: *Builder, area: [4]f32, low: f32, top: f32) void {
    var foot = low;

    while (foot < top) : (foot += rim_slab) b.solid(.{ .box = .{ .min = vec(area[0], foot, area[1]), .max = vec(area[2], @min(top, foot + rim_slab), area[3]) } });
}

fn house(b: *Builder, x: f32, z: f32, front: [2]f32, v: usize) void {
    const first = b.solids.items.len;
    const placed = b.placed.items.len;

    kitHouse(b, x, z, front, v);

    if (b.placed.items.len > placed + 1 and site_count % 3 != 0) _ = b.placed.pop();

    if (site_count == house_sites.len) return;

    house_sites[site_count] = .{ .first = first, .count = b.solids.items.len - first, .variant = v, .x = x, .z = z, .yaw = std.math.atan2(front[0], front[1]) };
    site_count += 1;
}

fn refit(b: *Builder) void {
    var i = site_count;

    while (i > 0) {
        i -= 1;

        const s = house_sites[i];
        const y = lowest(s.x, s.z, @max(kit_houses[s.variant].w, kit_houses[s.variant].d) / 2 + 0.5) + 0.4;
        const kind = look(s.variant);
        const blocks = dk.blocks(kind);
        var fitted: [8]std.meta.Child(@TypeOf(b.solids.items)) = undefined;

        for (blocks, 0..) |bl, k| {
            const r = wd.rotBox(s.x, s.z, s.yaw, bl[0], bl[1], bl[2], bl[3]);

            fitted[k] = .{ .shape = .{ .box = .{ .min = vec(r[0], y - 0.9, r[1]), .max = vec(r[2], y + bl[4] + 0.1, r[3]) } } };
        }

        var count = blocks.len;
        if (dk.pitchedRoof(kind)) |roof| {
            for (roof.profile[0 .. roof.profile.len - 1], roof.profile[1..], 0..) |low, high, segment| {
                if (segment > 0) {
                    // Fill the attic below the upper sections of the gambrel roof.
                    const r = wd.rotBox(s.x, s.z, s.yaw, -low[0], roof.z_min, low[0], roof.z_max);
                    const eave = roof.profile[0][1];
                    fitted[count] = .{ .shape = .{ .box = .{
                        .min = vec(r[0], y + eave, r[1]),
                        .max = vec(r[2], y + low[1] + roof_skin, r[3]),
                    } } };
                    count += 1;
                }

                for ([_]f32{ -1, 1 }) |side| {
                    fitted[count] = .{ .shape = .{ .ramp = roofRamp(s, y, roof, low, high, side) } };
                    count += 1;
                }
            }
        }

        b.solids.replaceRange(b.gpa, s.first, s.count, fitted[0..count]) catch {};
    }
}

// Covers the shingle and tin relief above the roof profile.
const roof_skin: f32 = 0.08;

fn roofRamp(site: HouseSite, y: f32, roof: dk.PitchedRoof, low: [2]f32, high: [2]f32, side: f32) geom.Ramp {
    const from = side * low[0];
    const to = side * high[0];
    const r = wd.rotBox(site.x, site.z, site.yaw, @min(from, to), roof.z_min, @max(from, to), roof.z_max);
    const direction = rotPoint(0, 0, site.yaw, to - from, 0);
    const rise: geom.Rise = if (@abs(direction[0]) > @abs(direction[1]))
        (if (direction[0] > 0) .pos_x else .neg_x)
    else
        (if (direction[1] > 0) .pos_z else .neg_z);

    return .{ .min = vec(r[0], y + low[1] + roof_skin, r[1]), .max = vec(r[2], y + high[1] + roof_skin, r[3]), .rise = rise };
}

test "Frontier gable roofs support landings and follow the slope at every house rotation" {
    const old_map = terrain.current;
    defer {
        terrain.current = old_map;
        terrain.configure();
        site_count = 0;
    }
    terrain.current = .desert;
    terrain.configure();

    var arena = std.heap.ArenaAllocator.init(std.testing.allocator);
    defer arena.deinit();

    for ([_][2]f32{ .{ 0, 1 }, .{ 1, 0 }, .{ 0, -1 }, .{ -1, 0 } }) |front| {
        var b: Builder = .{ .gpa = arena.allocator() };
        const yaw = std.math.atan2(front[0], front[1]);
        house_sites[0] = .{ .first = 0, .count = 0, .variant = 6, .x = 0, .z = 0, .yaw = yaw };
        site_count = 1;
        refit(&b);
        const house_kit = kit_houses[6];
        const y = lowest(0, 0, @max(house_kit.w, house_kit.d) / 2 + 0.5) + 0.4;

        for ([_]f32{ -3, 0, 3 }) |local_x| {
            const xz = rotPoint(0, 0, yaw, local_x, 0);
            var player = movement.Player.spawn(vec(xz[0], y + 12, xz[1]));
            for (0..90) |_| movement.step(&player, .{}, b.solids.items);

            const slope = (6.15 - 3.52) / 3.70;
            const roof_height = 6.15 - slope * @max(0, @abs(local_x) - movement.radius);
            try std.testing.expect(player.grounded);
            try std.testing.expectApproxEqAbs(y + roof_height + roof_skin, player.pos.y, 0.01);
        }
    }
}

fn clearHouses(b: *Builder) void {
    var i = b.placed.items.len;

    while (i > 0) {
        i -= 1;

        const p = b.placed.items[i];

        if (p.kind != .kd_walk and buried(p.kind, p.pos.x, p.pos.z)) _ = b.placed.orderedRemove(i);
    }
}

fn buried(kind: Kind, x: f32, z: f32) bool {
    for (kit_houses) |h| {
        if (h.kind == kind) return false;
    }

    if (kind == .kd_flag and nearHouse(x, z, 1.2)) return true;

    for (house_sites[0..site_count]) |s| {
        for (dk.blocks(look(s.variant))) |bl| {
            if (bl[4] < 1) continue;

            const r = wd.rotBox(s.x, s.z, s.yaw, bl[0], bl[1], bl[2], bl[3]);

            if (x > r[0] + 0.15 and x < r[2] - 0.15 and z > r[1] + 0.15 and z < r[3] - 0.15) return true;
        }
    }

    return false;
}

fn nearHouse(x: f32, z: f32, margin: f32) bool {
    for (house_sites[0..site_count]) |s| {
        const info = dk.table[@backingInt(look(s.variant))];
        const r = wd.rotBox(s.x, s.z, s.yaw, info.min[0], info.min[2], info.max[0], info.max[2]);

        if (x > r[0] - margin and x < r[2] + margin and z > r[1] - margin and z < r[3] + margin) return true;
    }

    return false;
}

fn seatMesas(b: *Builder) void {
    for (b.placed.items) |*p| {
        if (p.kind != .kd_mesa_0 and p.kind != .kd_mesa_1 and p.kind != .kd_mesa_2) continue;
        if (!api.inArena(p.pos.x, p.pos.z, 0)) continue;

        const info = dk.table[@backingInt(dk.K.mesa_0) + @as(usize, @backingInt(p.kind)) - @backingInt(Kind.kd_mesa_0)];

        const wide = @max(info.max[0], info.max[2]) * p.scale;
        var foot = terrain.height(p.pos.x, p.pos.z) - 1.5 * wide / 8;

        for (0..12) |k| {
            const turn = @as(f32, @floatFromInt(k)) * std.math.pi / 6.0;

            foot = @min(foot, terrain.height(p.pos.x + @cos(turn) * wide * 0.8, p.pos.z + @sin(turn) * wide * 0.8) - 0.4);
        }

        p.pos.y = foot;
    }
}

fn insideHouse(x: f32, z: f32, pad: f32) bool {
    for (house_sites[0..site_count]) |s| {
        for (dk.blocks(look(s.variant))) |bl| {
            const r = wd.rotBox(s.x, s.z, s.yaw, bl[0], bl[1], bl[2], bl[3]);

            if (x > r[0] - pad and x < r[2] + pad and z > r[1] - pad and z < r[3] + pad) return true;
        }
    }

    return false;
}

fn freeSpot(b: *Builder, x: f32, z: f32, pad: f32) bool {
    if (!api.inArena(x, z, 3) or inStreet(x, z, 0.4) or insideHouse(x, z, 0.3) or covered(b, x, z, pad)) return false;

    for (b.placed.items) |p| {
        if (p.pos.sub(vec(x, p.pos.y, z)).flatLength() < pad + 0.4) return false;
    }

    return true;
}

fn local(s: HouseSite, lx: f32, lz: f32) [2]f32 {
    return rotPoint(s.x, s.z, s.yaw, lx, lz);
}

fn stack(b: *Builder, r: *Rng, s: HouseSite, lx: f32, lz: f32, side: f32) void {
    const at = local(s, lx, lz);
    const ground = lowest(at[0], at[1], 1.2) + 0.4;
    const yaw = s.yaw + r.range(-0.12, 0.12);

    b.putAt(.kd_patch_0, vec(at[0], ground - 0.02, at[1]), r.range(0, 6.28), 1.15);
    b.putAt(.kd_crate, vec(at[0], ground, at[1]), yaw, 1);

    if (r.next() < 0.55) b.putAt(.kd_crate, vec(at[0] + r.range(-0.1, 0.1), ground + 0.98, at[1] + r.range(-0.1, 0.1)), yaw + r.range(-0.3, 0.3), 0.82);

    for ([_][3]f32{ .{ 0.15, 1.1, 1 }, .{ 0.8, 1.55, 0.88 } }) |o| {
        const q = local(s, lx + side * o[0], lz + o[1]);

        b.putAt(.kd_barrel, vec(q[0], terrain.height(q[0], q[1]), q[1]), r.range(0, 6.28), o[2]);
    }

    if (r.next() < 0.5) {
        const q = local(s, lx, lz - 1.35);

        b.putAt(.kd_chest, vec(q[0], terrain.height(q[0], q[1]), q[1]), yaw + half_pi, 1);
    }

    const w = local(s, lx + side * 1.3, lz - 0.6);

    b.putAt(if (r.next() < 0.5) .kd_scrub else .kd_patch_0, vec(w[0], terrain.height(w[0], w[1]), w[1]), r.range(0, 6.28), r.range(0.9, 1.3));
}

fn frontSpot(b: *Builder, s: HouseSite, lx: f32, lz: f32) ?Vec3 {
    const at = local(s, lx, lz);

    if (!api.inArena(at[0], at[1], 3) or inStreet(at[0], at[1], 0.3) or covered(b, at[0], at[1], 0.45)) return null;

    for (b.placed.items) |p| {
        if (p.pos.sub(vec(at[0], p.pos.y, at[1])).flatLength() < 0.9) return null;
    }

    return vec(at[0], terrain.height(at[0], at[1]), at[1]);
}

fn dressFront(b: *Builder, r: *Rng, s: HouseSite, right: f32, left: f32, front: f32, i: usize) void {
    const side: f32 = if (i % 2 == 0) 1 else -1;
    const edge = if (side > 0) right else left;
    const z = front + 0.55;

    if (frontSpot(b, s, edge - side * 0.6, z)) |p| {
        b.putAt(.kd_patch_0, p.sub(.{ .y = 0.02 }), r.range(0, 6.28), 0.9);
        b.putAt(.kd_barrel, p, r.range(0, 6.28), 0.95);

        const q = local(s, edge - side * 1.35, z + 0.1);

        b.putAt(.kd_barrel, vec(q[0], terrain.height(q[0], q[1]), q[1]), r.range(0, 6.28), 0.85);
    }

    if (frontSpot(b, s, -edge + side * 0.8, z)) |p| {
        if (i % 3 == 0) {
            b.putAt(.kd_bench, p, s.yaw, 1);
        } else {
            b.putAt(.kd_crate, p, s.yaw + r.range(-0.2, 0.2), 0.85);

            const q = local(s, -edge + side * 1.6, z - 0.05);

            b.putAt(.kd_box, vec(q[0], terrain.height(q[0], q[1]), q[1]), s.yaw + r.range(-0.4, 0.4), 0.7);
        }
    }

    if (i % 2 == 1) {
        if (frontSpot(b, s, 0, front + 1.6)) |p| b.putAt(.kd_lantern, p, s.yaw, 1);
    }
}

fn dressTown(b: *Builder) void {
    var r: Rng = .{ .state = 7781 };
    var clusters: u32 = 0;

    for (house_sites[0..site_count], 0..) |s, i| {
        const info = dk.table[@backingInt(look(s.variant))];

        for ([_]f32{ -1, 1 }) |side| {
            const lx = side * ((if (side > 0) info.max[0] else -info.min[0]) + 0.8);
            const lz = if ((i + @as(usize, @intFromFloat(side + 1))) % 2 == 0) info.max[2] - 2.6 else info.min[2] + 1.6;
            const at = local(s, lx, lz);
            const out = local(s, lx + side * 3.4, lz);

            if (clusters >= 48 or r.next() > 0.7) continue;
            if (!freeSpot(b, at[0], at[1], 1.5) or insideHouse(out[0], out[1], 0.2) or covered(b, out[0], out[1], 0.6)) continue;

            stack(b, &r, s, lx, lz, side);
            clusters += 1;
        }

        dressFront(b, &r, s, info.max[0], info.min[0], info.max[2], i);

        const back = local(s, r.range(-1.5, 1.5), info.min[2] - 1.1);

        if (r.next() < 0.6 and freeSpot(b, back[0], back[1], 0.6)) {
            b.putAt(.kd_patch_0, vec(back[0], terrain.height(back[0], back[1]) - 0.03, back[1]), s.yaw + r.range(-0.2, 0.2), r.range(1.0, 1.3));
            b.put(.kd_scrub, back[0] + r.range(-0.6, 0.6), back[1] + r.range(-0.6, 0.6), r.range(0, 6.28), r.range(0.8, 1.1));
        }
    }

    const tc = terrain.town_center;
    const th = terrain.town_half;

    for (streets()) |l| {
        const a0 = if (l.along_x) tc[0] - th[0] + 6 else tc[1] - th[1] + 6;
        const a1 = if (l.along_x) tc[0] + th[0] - 4 else tc[1] + th[1] - 4;
        var t = a0;
        var k: u32 = 0;

        while (t < a1) : ({
            t += 15;
            k += 1;
        }) {
            const side: f32 = if (k % 2 == 0) 1 else -1;
            const x = if (l.along_x) t else l.line + side * 3.3;
            const z = if (l.along_x) l.line + side * 3.3 else t;

            if (terrain.roadDistance(x, z) < terrain.road_half + 1.5 or covered(b, x, z, 0.5) or insideHouse(x, z, 0.4)) continue;

            b.put(.kd_flag, x, z, if (l.along_x) 0 else half_pi, 1);
        }

        kerbs(b, &r, l, a0, a1);
    }
}

fn scatter(a: f32, c: f32) f32 {
    const v = @sin(a * 12.99 + c * 78.23) * 437.58;

    return v - @floor(v);
}

fn kerbs(b: *Builder, r: *Rng, l: Street, a0: f32, a1: f32) void {
    var t = a0 - 4;

    while (t < a1 + 2) : (t += r.range(3.4, 5.4)) {
        for ([_]f32{ -1, 1 }) |side| {
            var o: f32 = 1.5;

            while (o < 14) : (o += 0.5) {
                const px = if (l.along_x) t else l.line + side * o;
                const pz = if (l.along_x) l.line + side * o else t;

                if (!inStreet(px, pz, 0)) break;
            }

            if (o >= 14) continue;

            const off = o + r.range(-0.6, 0.4);
            const x = if (l.along_x) t else l.line + side * off;
            const z = if (l.along_x) l.line + side * off else t;

            if (!api.inArena(x, z, 2) or insideHouse(x, z, 0.2) or covered(b, x, z, 0.3)) continue;

            const pick = r.next();
            const yaw = if (l.along_x) r.range(-0.3, 0.3) else half_pi + r.range(-0.3, 0.3);

            if (pick < 0.72) {
                b.putAt(.kd_patch_0, vec(x, terrain.height(x, z) - 0.03, z), yaw, r.range(0.8, 1.3));
            } else {
                const spin = r.range(0, 6.28);
                const size = r.range(0.8, 1.15);
                const u = scatter(x, z);
                const v = scatter(z + 3.7, x);
                const sx = if (l.along_x) x + (v - 0.7) * 9.0 else x + side * u * 7.0;
                const sz = if (l.along_x) z + side * u * 7.0 else z + (v - 0.7) * 9.0;

                if (v < 0.42 or !api.inArena(sx, sz, 2) or padNear(sx, sz) or inStreet(sx, sz, 0) or insideHouse(sx, sz, 0.3) or covered(b, sx, sz, 0.3)) continue;

                b.put(.kd_scrub, sx, sz, spin, size * (0.55 + 0.75 * u));

                const first = b.scenery.items.len;

                for (0..3) |k| {
                    const h = scatter(sx + @as(f32, @floatFromInt(k)) * 2.13, sz);
                    const turn = spin + @as(f32, @floatFromInt(k)) * 2.2 + h;
                    const tx = sx + @sin(turn) * (0.45 + 1.1 * h);
                    const tz = sz + @cos(turn) * (0.45 + 1.1 * h);

                    if (h < 0.3 or padNear(tx, tz) or inStreet(tx, tz, 0) or insideHouse(tx, tz, 0.3) or covered(b, tx, tz, 0.1)) continue;

                    garnish(b, .straw, tx, tz, turn, 0.30 + 0.45 * h);
                }

                for (b.scenery.items[first..]) |*p| p.extra = true;
            }
        }
    }
}

fn dressMine(b: *Builder) void {
    const hx = terrain.roadLine(-60) + 16;
    const hz: f32 = -60;
    var r: Rng = .{ .state = 4417 };

    for ([_][4]f32{ .{ 1.8, -2.2, 0, 1.0 }, .{ -1.9, 1.6, 1, 1.0 }, .{ 9.5, 3.5, 2, 1.2 }, .{ -5.5, -7.5, 2, 1.0 }, .{ 4.5, -11, 0, 0.9 }, .{ 13.5, -4, 2, 1.1 } }) |g| {
        const x = hx + g[0];
        const z = hz + g[1];

        b.putAt(.kd_patch_0, vec(x, terrain.height(x, z) - 0.02, z), r.range(0, 6.28), 1.2);

        switch (@as(u8, @intFromFloat(g[2]))) {
            0 => {
                b.put(.kd_barrel, x + 0.5, z + 0.2, r.range(0, 6.28), 1);
                b.put(.kd_barrel, x - 0.2, z + 0.8, r.range(0, 6.28), 0.9);
                b.put(.kd_box, x - 0.6, z - 0.9, r.range(0, 6.28), 0.9);
            },
            1 => {
                b.put(.kd_crate, x, z, 0.3, 1);
                b.putAt(.kd_crate, vec(x, terrain.height(x, z) + 0.98, z), 0.5, 0.8);
                b.put(.kd_rock_4, x + 1.4, z - 0.6, r.range(0, 6.28), 1.1);
            },
            else => {
                b.put(.kd_rock_0, x, z, r.range(0, 6.28), g[3]);
                b.put(.kd_rock_4, x + 1.2, z + 0.7, r.range(0, 6.28), 0.9);
                b.put(.kd_patch_1, x - 1.0, z + 1.1, r.range(0, 6.28), 1.1);
            },
        }
    }
}

fn dressHills(b: *Builder) void {
    var r: Rng = .{ .state = 9907 };
    const rocks = [_]Kind{ .kd_rock_0, .kd_rock_1, .kd_rock_2, .kd_rock_4 };

    for (crowns) |c| {
        const along_z = @abs(c[0]) > @abs(c[1]);
        const inward: f32 = if (along_z) -std.math.sign(c[0]) else -std.math.sign(c[1]);

        for (0..4) |k| {
            const t = r.range(-16, 16) * c[3];
            const n = inward * r.range(11, 19) * c[3];
            const x = c[0] + (if (along_z) n else t);
            const z = c[1] + (if (along_z) t else n);

            if (api.inArena(x, z, -2)) continue;

            if (k == 3) {
                b.put(.kd_scrub, x, z, r.range(0, 6.28), r.range(1.1, 1.5));
            } else {
                b.putAt(rocks[@intFromFloat(@floor(r.next() * 3.99))], vec(x, lowest(x, z, 1) + 0.2, z), r.range(0, 6.28), r.range(1.1, 1.8));
            }
        }
    }
}

fn look(v: usize) dk.K {
    return switch (v) {
        0, 5 => .house_0,
        1 => .house_1,
        3 => .house_3,
        4 => .house_4,
        2, 6 => .house_6,
        7 => .house_7,
        8 => .house_8,
        9, 10 => .house_10,
        else => .house_11,
    };
}

fn reskin(k: Kind) Kind {
    for (kit_houses, 0..) |h, v| {
        if (h.kind == k) return kit.of(look(v));
    }

    return switch (k) {
        .kd_barrel => kit.of(.barrel),
        .kd_bench => kit.of(.bench),
        .kd_box => kit.of(.box),
        .kd_cactus_0 => kit.of(.cactus),
        .kd_cactus_1 => kit.of(.pear),
        .kd_chest => kit.of(.chest),
        .kd_crate => kit.of(.crate),
        .kd_fence => kit.of(.fence),
        .kd_flag => kit.of(.pole),
        .kd_fountain => kit.of(.watertower),
        .kd_lantern => kit.of(.lantern),
        .kd_mesa_0 => kit.of(.mesa_0),
        .kd_mesa_1 => kit.of(.mesa_1),
        .kd_mesa_2 => kit.of(.mesa_2),
        .kd_obelisk => kit.of(.headframe),
        .kd_palm_0 => kit.of(.deadtree),
        .kd_palm_2 => kit.of(.saguaro),
        .kd_patch_0 => kit.of(.gravel),
        .kd_patch_1 => kit.of(.tumbleweed),
        .kd_pillar => kit.of(.pillar),
        .kd_rock_0 => kit.of(.rock_0),
        .kd_rock_1 => kit.of(.rock_1),
        .kd_rock_2 => kit.of(.rock_2),
        .kd_rock_3 => kit.of(.rock_3),
        .kd_rock_4 => kit.of(.rock_4),
        .kd_scrub => kit.of(.sage),
        .kd_stall_2 => kit.of(.windmill),
        .kd_tent_0 => kit.of(.orebin),
        .kd_walk => kit.of(.walk),
        .dk_drift_0 => kit.of(.drift),
        .dk_truck_wreck => kit.of(.spoil),
        else => k,
    };
}

fn setup() void {
    loadGround();
    terrain.town_center = .{ 0, -2 };
    terrain.town_half = .{ 50, 42 };
    terrain.market = .{ 24, 10, 12 };
    terrain.oasis = .{ -58, 57 };
}

fn roadDist(x: f32, z: f32) f32 {
    return @abs(x - terrain.roadLine(z));
}

fn flatMask(x: f32, z: f32) f32 {
    return 1 - terrain.smooth(terrain.road_half + 1, terrain.road_half + 10, terrain.roadDistance(x, z));
}

fn eased(x: f32, z: f32, land: f32) f32 {
    var out = land;
    const box = @max(@abs(x), @abs(z));

    if (x > -75 and x < -41 and z < -47 and box < 74) {
        const reach = @sqrt((x + 58) * (x + 58) + (z + 64) * (z + 64));
        const near = (1 - terrain.smooth(9, 17, reach)) * (1 - terrain.smooth(69, 74, box));
        const crest = @sqrt((x + 58.5) * (x + 58.5) + (z + 60.5) * (z + 60.5));
        const mound = 1.35 + 1.5 * (1 - terrain.smooth(1, 12, crest));

        out = std.math.lerp(out, @min(out, mound), near);
    }

    if (x > -49 and x < -8 and z > -62 and z < -44) {
        const lane = z + 51.6 + 0.8 * @sin(x * 0.075 + 1.0);
        const near = (1 - terrain.smooth(2.8, 8.4, @abs(lane))) * terrain.smooth(-49, -41, x) * (1 - terrain.smooth(-17, -8, x));

        out = std.math.lerp(out, @min(out, 0.07 + 0.03 * @abs(lane)), near);
    }

    if (x > -55 and x < -26 and z > 44 and z < 74) {
        const near = terrain.smooth(-55, -46, x) * (1 - terrain.smooth(-36, -26, x)) * terrain.smooth(44, 49, z) * (1 - terrain.smooth(64, 74, z));

        out = std.math.lerp(out, @min(out, 0.28), near);
    }

    if (x < -69.5 and x > -80 and z > 38 and z < 71) {
        const near = terrain.smooth(38, 44, z) * (1 - terrain.smooth(66, 71, z)) * (1 - terrain.smooth(76.5, 80, -x)) * terrain.smooth(69.5, 71.5, -x);

        out = std.math.lerp(out, @min(out, 0.75 + 0.1 * @max(-x - 71, 0)), near);
    }

    return out;
}

const pool_y: f32 = -1.25;

pub fn offshore(x: f32, z: f32) f32 {
    const dx = x - terrain.oasis[0];
    const dz = z - terrain.oasis[1];
    const a = std.math.atan2(dz, dx);
    const r = 10.5 + 1.8 * @sin(2 * a + 0.6) + 1.1 * @sin(3 * a - 1.0);

    return r - @sqrt(dx * dx + dz * dz);
}

fn poolWater(x: f32, z: f32) bool {
    return offshore(x, z) > 0.5;
}

const wash_pts = [_][2]f32{ .{ -50, 44 }, .{ -60, 26 }, .{ -68, 10 }, .{ -61, -10 }, .{ -69, -28 }, .{ -63, -48 }, .{ -72, -70 } };

fn washDist(x: f32, z: f32) f32 {
    var best: f32 = 1e9;

    for (wash_pts[0 .. wash_pts.len - 1], wash_pts[1..]) |a, b| {
        const ex = b[0] - a[0];
        const ez = b[1] - a[1];
        const t = std.math.clamp(((x - a[0]) * ex + (z - a[1]) * ez) / (ex * ex + ez * ez), 0, 1);
        const qx = x - a[0] - ex * t;
        const qz = z - a[1] - ez * t;

        best = @min(best, @sqrt(qx * qx + qz * qz));
    }

    return best + (terrain.fbm(x * 0.06 + 3, z * 0.06 - 8) - 0.5) * 2.4;
}

fn ranchSite() [2]f32 {
    return .{ terrain.town_center[0] + 48, terrain.town_center[1] - 36 };
}

fn setSpots(gpa: std.mem.Allocator) void {
    roadSpots(gpa);
    townLoot(gpa);
    wd.parkClear(gpa);
    townSpawns(gpa);
}

fn onRoad(z: f32, offset: f32) Vec3 {
    const x = terrain.roadLine(z) + offset;

    return vec(x, terrain.height(x, z), z);
}

fn roadSpots(gpa: std.mem.Allocator) void {
    var spots: std.ArrayList(Vec3) = .empty;
    var anchors: std.ArrayList(Vec3) = .empty;
    var parked: std.ArrayList(wd.Spot) = .empty;
    const reach = api.arena_half - 14;
    var z: f32 = -reach;
    var i: u32 = 0;

    while (z <= reach) : ({
        z += 13;
        i += 1;
    }) {
        const side: f32 = if (i % 2 == 0) 1 else -1;
        const ahead = terrain.roadLine(z + 1) - terrain.roadLine(z);
        const yaw = std.math.atan2(ahead, 1);

        spots.append(gpa, onRoad(z, side * 3)) catch {};
        anchors.append(gpa, onRoad(z, side * 20).add(.{ .y = 12 })) catch {};

        if (i % 2 == 0) parked.append(gpa, .{ .pos = onRoad(z + 4, side * (terrain.road_half - 1.6)), .yaw = if (side > 0) yaw else yaw + std.math.pi }) catch {};
    }

    wd.weapon_spots = spots.toOwnedSlice(gpa) catch &.{};
    wd.drone_anchors = anchors.toOwnedSlice(gpa) catch &.{};
    wd.vehicle_spots = parked.toOwnedSlice(gpa) catch &.{};
}

const crowns = [_][5]f32{
    .{ -76, 91, 2, 1.12, 0.58 },
    .{ -47, 89, 1, 1.08, 0.6 },
    .{ -20, 92, 2, 1.0, 0.58 },
    .{ 36, 90, 1, 1.14, 0.6 },
    .{ 64, 92, 2, 1.06, 0.58 },
    .{ 91, 54, 1, 1.1, 0.6 },
    .{ 90, 23, 2, 1.04, 0.58 },
    .{ 92, -9, 1, 0.96, 0.6 },
    .{ 90, -42, 2, 1.14, 0.58 },
    .{ 73, -91, 1, 1.1, 0.6 },
    .{ 44, -90, 2, 1.04, 0.58 },
    .{ 17, -92, 1, 0.98, 0.6 },
    .{ -35, -90, 2, 1.12, 0.58 },
    .{ -64, -92, 1, 1.06, 0.6 },
    .{ -91, -47, 2, 1.1, 0.58 },
    .{ -89, -17, 1, 1.02, 0.6 },
    .{ -92, 16, 2, 0.96, 0.58 },
    .{ -90, 47, 1, 1.08, 0.6 },
};

const crown_rise: f32 = 8;

fn crownHills(x: f32, z: f32, box: f32) f32 {
    if (box < terrain.play) return 0;

    const wobble = 1 + 0.4 * (terrain.fbm(x * 0.045 - 7, z * 0.045 + 3) - 0.5);
    var top: f32 = 0;

    for (crowns) |c| {
        const dx = x - c[0];
        const dz = z - c[1];

        if (@abs(dx) > 40 or @abs(dz) > 40) continue;

        const info = dk.table[@backingInt(dk.K.mesa_0) + @as(usize, @intFromFloat(c[2]))];
        const along_z = @abs(c[0]) > @abs(c[1]);
        const t = if (along_z) dz else dx;
        const n = if (along_z) dx else dz;
        const out_t = @max(@abs(t) - info.max[0] * c[3] * 0.8, 0);
        const out_n = @max(@abs(n) - info.max[2] * c[3] * 0.7, 0);
        const d = @sqrt(out_t * out_t + out_n * out_n);
        const apron = 15 * wobble;

        top = @max(top, crown_rise * (1 - terrain.smooth(0, apron, d)));
    }

    return top * terrain.smooth(terrain.play + 1, terrain.play + 9, box);
}

fn talus(x: f32, z: f32, box: f32) f32 {
    if (box < terrain.play - 1) return 0;

    const along = if (@abs(x) > @abs(z)) z else x + 170;
    const finger = terrain.smooth(0.42, 0.56, terrain.fbm(along * 0.21 + 21, 3.7)) * (0.65 + 0.7 * terrain.fbm(along * 0.41 - 6, 9.1));
    const rise = (box - terrain.play + 1) * (0.6 + 0.14 * finger);

    return @min(rise, 0.8 + 10 * finger);
}

fn height(x: f32, z: f32) f32 {
    const flat = terrain.flatness(x, z);
    const box = @max(@abs(x), @abs(z));
    const wave = (z * 0.026 + x * 0.008 + terrain.fbm(x * 0.01, z * 0.01) * 2.6) / (2 * std.math.pi);
    const u = wave - @floor(wave);
    const profile = if (u < 0.78) terrain.smooth(0, 0.78, u) else 1 - terrain.smooth(0.78, 1, u);
    const dunes = profile * 6.5 * (0.5 + terrain.fbm(x * 0.014 + 5, z * 0.014));
    const rolling = (terrain.fbm(x * 0.01, z * 0.01) - 0.4) * 7;
    const rim = terrain.smooth(terrain.play - 1, terrain.half - 6, box);
    const crest = terrain.smooth(terrain.play + 6, terrain.half, box) * (6 + 4 * terrain.fbm(x * 0.021 + 11, z * 0.021 - 4));
    const cliff = rim * (8.5 + dunes * 0.56 + @max(rolling, 0) * 1.22) + crest + crownHills(x, z, box);
    const ridge = @max(cliff, talus(x, z, box));
    const od = terrain.oasisDistance(x, z);
    const pool = (1 - terrain.smooth(6, 15, od)) * 2.6;
    const open = terrain.smooth(8, 18, od);

    const inside = terrain.townMask(x, z);
    const wd2 = washDist(x, z);
    const bed = (1 - terrain.smooth(2.5, 7, wd2)) * 0.9;
    const land = eased(x, z, (dunes + @max(rolling, -0.15)) * (1 - flat) * open * (1 - inside) * (1 - bed * 0.7) + ridge - pool - bed * (1 - inside));
    const off = offshore(x, z);

    if (off > 0) return pool_y - 0.02 - 0.95 * terrain.smooth(0, 3.6, off);

    return pool_y + (@max(land, pool_y + 0.25) - pool_y) * terrain.smooth(0, 5, -off);
}

// The painted field spans the arena and its outer rim in world metres. The
// existing ground bake combines this pigment with contact AO and shore depth.
const ground_extent: f32 = 104;
const ground_size: usize = 320;
const ground_pixels = ground_size * ground_size;
var ground_paint: [ground_pixels]api.Rgb = undefined;
var ground_loaded = false;

fn loadGround() void {
    if (ground_loaded) return;

    const allocator = std.heap.page_allocator;
    const predictor = allocator.alloc(u8, ground_pixels * 3) catch @panic("Frontier ground allocation failed");
    defer allocator.free(predictor);

    var file: std.Io.Reader = .fixed(@embedFile("frontier_ground.zlib"));
    var window: [std.compress.flate.max_window_len]u8 = undefined;
    var decoder: std.compress.flate.Decompress = .init(&file, .zlib, &window);
    decoder.reader.readSliceAll(predictor) catch @panic("Invalid Frontier ground field");

    for (0..3) |channel| {
        const plane = predictor[channel * ground_pixels ..][0..ground_pixels];
        for (ground_size..ground_pixels) |i| plane[i] +%= plane[i - ground_size];
    }
    for (&ground_paint, 0..) |*rgb, i| {
        const g = predictor[i];
        rgb.* = .{ g +% predictor[ground_pixels + i], g, g +% predictor[2 * ground_pixels + i] };
    }
    ground_loaded = true;
}

pub var noon = true;
pub var rain = false;
pub var house_shade: u8 = 255;
pub var shed_shade: u8 = 255;
pub var mesa_shade: [3]u8 = @splat(255);

fn hash2(i: i32, j: i32) f32 {
    var h: u32 = @bitCast(i *% 374761393 +% j *% 668265263);

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

const sand = [3]f32{ 185, 160, 147 };

// The 0.3 m paint grid can resolve a wheel path and its displaced rim.
// Keep them together as the vehicle wanders, including at crossroads.
fn wheels(offset: f32, run: f32, phase: f32) f32 {
    const sway = 0.58 * @sin(run * 0.068 + phase) + 0.26 * @sin(run * 0.124 - phase);
    const off = @abs(@abs(offset - sway) - 0.84);
    if (off > 0.69) return 0;

    const imprint = 1 - terrain.smooth(0.085, 0.37, off);
    const lip = terrain.smooth(0.19, 0.38, off) * (1 - terrain.smooth(0.38, 0.69, off));
    const wear = (0.22 + 0.78 * terrain.smooth(0.28, 0.66, terrain.fbm(run * 0.078 + phase, 17 + phase))) * (0.48 + terrain.fbm(run * 0.86, offset * 1.8 + phase));

    // Compact the wheel path. A sunlit shoulder on one edge and a
    // narrow shaded return on the other give the impression of depth.
    const light = std.math.clamp((@abs(offset - sway) - 0.84) * 3.6, -1, 1);
    return (-0.15 * imprint + (0.038 + 0.032 * light) * lip) * wear;
}

const Track = struct { margin: f32, tint: f32 };

fn tracks(x: f32, z: f32) Track {
    const lane = x - terrain.roadLine(z);
    var margin = @max(@abs(lane) - terrain.road_half, @abs(z) - 78);
    var tint: f32 = 0;

    if (margin < 0) {
        tint = (wheels(lane + 2.65, z, 3.6) + wheels(lane - 1.35, z, 0.4) + 0.62 * wheels(lane - 3.9, z, 7.1)) * (1 - terrain.smooth(68, 78, @abs(z)));
    }

    for (streets(), [_]f32{ 45, 46, 33, 34 }) |street, reach| {
        const across = (if (street.along_x) z else x) - street.line;
        const run = if (street.along_x) x else z;
        const edge = @max(@abs(across) - 3.65, @abs(run) - reach - 2);
        margin = @min(margin, edge);
        if (edge >= 0) continue;

        const fade = 1 - terrain.smooth(reach - 5, reach + 2, @abs(run));
        tint += wheels(across, run, street.line * 0.31) * fade * 0.88;
    }

    return .{ .margin = margin, .tint = std.math.clamp(tint, -0.115, 0.079) };
}

fn cobbles(tone: *[3]f32, x: f32, z: f32, shore: f32) void {
    const cell: f32 = 1.2;
    const ci: i32 = @intFromFloat(@floor(x / cell));
    const cj: i32 = @intFromFloat(@floor(z / cell));
    const crowd = 0.85 * (1 - terrain.smooth(0.8, 3.4, shore)) * terrain.smooth(0, 0.35, shore);
    var body: f32 = 0;
    var lit: f32 = 0;
    var shade: f32 = 0;
    var tint: f32 = 0;

    for ([_]i32{ -1, 0, 1 }) |a| {
        for ([_]i32{ -1, 0, 1 }) |b| {
            const i = ci + a;
            const j = cj + b;

            if (hash2(i + 71, j - 13) > crowd) continue;

            const size = 0.36 + 0.3 * hash2(i - 5, j + 29);
            const px = x - (@as(f32, @floatFromInt(i)) + 0.25 + 0.5 * hash2(i + 3, j + 11)) * cell;
            const pz = z - (@as(f32, @floatFromInt(j)) + 0.25 + 0.5 * hash2(i + 17, j - 7)) * cell;
            const turn = hash2(i, j + 41) * 3.1;
            const u = (px * @cos(turn) + pz * @sin(turn)) / size;
            const v = (pz * @cos(turn) - px * @sin(turn)) / (size * 0.76);
            const inside = 1 - terrain.smooth(0.85, 1.2, @sqrt(u * u + v * v));
            const cast = -0.79 * px - 0.61 * pz;
            const sx = px - 0.79 * size * 0.8;
            const sz = pz - 0.61 * size * 0.8;

            shade = @max(shade, 1 - terrain.smooth(size * 0.6, size * 1.1, @sqrt(sx * sx + sz * sz)));

            if (inside > body) {
                body = inside;
                lit = cast / size;
                tint = hash2(i + 9, j + 5);
            }
        }
    }

    for (tone, if (noon) [3]f32{ 208, 185, 165 } else [3]f32{ 245, 224, 208 }, if (noon) [3]f32{ 130, 108, 99 } else [3]f32{ 184, 156, 145 }) |*out, pale, dim| {
        out.* *= 1 - 0.35 * shade;
        out.* = std.math.lerp(out.*, std.math.lerp(dim, pale, tint) * (1 + 0.24 * std.math.clamp(lit, -1, 1)), body);
    }
}

fn weathered(paint: [3]f32, x: f32, z: f32, seat: [6]f32) [3]f32 {
    const ax = @abs(x);
    const az = @abs(z);
    const hill = @max(terrain.smooth(terrain.play - 6, terrain.play + 4, @max(ax, az)), 0.8 * @max(seat[2], seat[5]));
    const speck = hash2(@intFromFloat(@floor(x / 0.3)), @intFromFloat(@floor(z / 0.3)));
    const broad = (terrain.fbm(x * 0.05 + 41, z * 0.05 - 12) - 0.47) * 0.34;
    const drift = (terrain.fbm(x * 0.55 + z * 0.2, z * 0.95 - 7) - 0.47) * 0.42;
    const along = if (ax > az) z else x;
    const streak = (terrain.fbm(along * 0.26 + 9, @max(ax, az) * 0.14) - 0.47) * 0.23 * seat[3];
    const track = tracks(x, z);
    // A single broken verge wraps the street network. Fine gravel comes
    // from the surface scan; the larger painted stones stay at the sides.
    const margin = track.margin + broad * 6 + drift * 3;
    const shoulder = (1 - terrain.smooth(0.24, 2.3, @abs(margin - 0.85))) * (1 - hill);
    const fine = (1 - terrain.smooth(-1.8, 1.85, margin)) * (1 - hill);
    const flint = (speck - 0.5) * std.math.lerp(0.09, 0.24, @max(shoulder, hill * (1 - seat[3]))) * (1 - 0.55 * fine);
    const gravel = @max(shoulder, hill * (1 - seat[3]) * (0.4 + 0.6 * seat[2]));
    const worn = track.tint * (1 - hill) * (1 - seat[0]);
    var out = paint;

    for (&out, [_]f32{ 0.98, 0.98, 0.97 }, [_]f32{ 1.0, 1.02, 1.06 }) |*tone, slope, plum| {
        tone.* *= std.math.lerp(1, slope, hill);
        tone.* *= 1 + (broad + drift * 0.76) * (1 - 0.49 * fine) + flint + streak + worn - 0.04 * shoulder;
        tone.* *= if (streak < 0) 1 - streak * (plum - 1) * 2 else 1;
    }

    if (noon) {
        const flatland = (1 - hill) * (1 - 0.55 * fine);
        const patch = terrain.smooth(0.46, 0.66, terrain.fbm(x * 0.11 - 23, z * 0.14 + 31) + (terrain.fbm(x * 0.7 + 3, z * 0.7 - 19) - 0.47) * 0.3);
        const crumb = terrain.smooth(0.55, 0.7, terrain.fbm(x * 1.7 + 13, z * 1.7 + 5));
        const seam = terrain.smooth(0.52, 0.69, terrain.fbm(along * 0.32 - 14, terrain.height(x, z) * 0.19 + 3)) * seat[3];

        for (&out, [_]f32{ 0.84, 0.815, 0.8 }, [_]f32{ 0.76, 0.61, 0.56 }) |*tone, damp, plum_tone| {
            tone.* *= std.math.lerp(1, damp, patch * flatland);
            tone.* *= 1 - 0.05 * crumb * flatland;
            tone.* *= std.math.lerp(1, plum_tone, seam);
        }

        for (&out, [_]f32{ 0.91, 0.92, 0.93 }, [_]f32{ 0.79, 0.77, 0.78 }) |*tone, dust, rock| tone.* *= std.math.lerp(1, std.math.lerp(dust, rock, seat[3]), hill);
    }

    if (rain) {
        const pool = terrain.fbm(x * 0.3 + 11, z * 0.3 - 37) * 0.6 + terrain.fbm(x * 1.2 - 5, z * 1.2 + 19) * 0.4;
        const soaked = terrain.smooth(0.475, 0.51, pool);

        for (&out, [_]f32{ 0.74, 0.75, 0.78 }) |*tone, wet| tone.* *= std.math.lerp(std.math.lerp(1.2, 0.86, seat[3]), wet, soaked);
    }

    const shore = -offshore(x, z);

    if (shore > 0.1 and shore < 1.9) {
        const pebble = terrain.smooth(1.9, 0.7, shore) * terrain.smooth(0.3, 0.55, speck + 0.3 * terrain.smooth(1.4, 0.5, shore));

        for (&out, [_]f32{ 215, 190, 173 }, [_]f32{ 114, 94, 86 }) |*tone, pale, dim| tone.* = std.math.lerp(tone.*, if (speck > 0.5) pale else dim, pebble * 0.8);
    } else if (speck > 1 - 0.035 * (1 - 0.95 * fine) - 0.09 * gravel) {
        for (&out, [_]f32{ 218, 193, 175 }) |*tone, pale| tone.* = std.math.lerp(tone.*, pale, 0.4);
    } else if (speck < 0.045 * (1 - 0.95 * fine) + 0.09 * gravel) {
        for (&out, [_]f32{ 81, 66, 61 }) |*tone, dim| tone.* = std.math.lerp(tone.*, dim, 0.36);
    }

    if (shore > 0 and shore < 3.6) cobbles(&out, x, z, shore);
    if (shore > -1 and shore < 3) {
        // Damp silt darkens the pebbles as well as the ground beneath them.
        const shoreline = shore + drift * 3.4 + broad * 4.5;
        const wet = terrain.smooth(-1, -0.2, shore) * (1 - terrain.smooth(0.18, 1.65, shoreline));
        for (&out, [_]f32{ 0.82, 0.85, 0.89 }) |*tone, damp| tone.* *= std.math.lerp(1, damp, wet);
    }

    const peak = @max(out[0], @max(out[1], out[2]));

    if (peak > 250) {
        for (&out) |*tone| tone.* *= 250 / peak;
    }

    return out;
}

const seat_cell: f32 = 0.4;
const seat_n: usize = 520;
const seat_half = seat_cell * @as(f32, @floatFromInt(seat_n)) / 2;
const Seat = struct { dark: u8 = 0, dust: u8 = 0, scree: u8 = 0, cliff: u8 = 0, join: u8 = 0, spill: u8 = 0 };

var seats: []Seat = &.{};

fn seatRect(cx: f32, cz: f32, yaw: f32, rect: [4]f32, scale: f32, weight: f32, dust: f32) void {
    const c = @cos(yaw);
    const s = @sin(yaw);
    const mx = (rect[0] + rect[2]) / 2 * scale;
    const mz = (rect[1] + rect[3]) / 2 * scale;
    const hx = (rect[2] - rect[0]) / 2 * scale;
    const hz = (rect[3] - rect[1]) / 2 * scale;
    const ox = cx + mx * c + mz * s;
    const oz = cz - mx * s + mz * c;
    const reach = @sqrt(hx * hx + hz * hz) + 2.4;
    const last: f32 = @floatFromInt(seat_n - 1);
    const x0: usize = @intFromFloat(std.math.clamp((ox - reach + seat_half) / seat_cell, 0, last));
    const x1: usize = @intFromFloat(std.math.clamp((ox + reach + seat_half) / seat_cell, 0, last));
    const z0: usize = @intFromFloat(std.math.clamp((oz - reach + seat_half) / seat_cell, 0, last));
    const z1: usize = @intFromFloat(std.math.clamp((oz + reach + seat_half) / seat_cell, 0, last));

    for (z0..z1 + 1) |j| {
        for (x0..x1 + 1) |i| {
            const dx = @as(f32, @floatFromInt(i)) * seat_cell - seat_half - ox;
            const dz = @as(f32, @floatFromInt(j)) * seat_cell - seat_half - oz;
            const qx = @abs(dx * c - dz * s) - hx;
            const qz = @abs(dx * s + dz * c) - hz;
            const out = @sqrt(@max(qx, 0) * @max(qx, 0) + @max(qz, 0) * @max(qz, 0));
            const seat = &seats[j * seat_n + i];
            const inside = @min(@max(qx, qz), 0);
            const dark = (1 - terrain.smooth(-0.18, 0.2, out + inside)) * weight;
            const drift = terrain.smooth(0.1, 0.5, out) * (1 - terrain.smooth(0.9, 2.6, out)) * dust;

            seat.dark = @max(seat.dark, @as(u8, @intFromFloat(dark * 255)));
            seat.dust = @max(seat.dust, @as(u8, @intFromFloat(drift * 255)));
        }
    }
}

fn seatMesa(pl: wd.Placement, info: api.Info) void {
    const c = @cos(pl.yaw);
    const s = @sin(pl.yaw);
    const hx = info.max[0] * pl.scale * 0.8;
    const hz = info.max[2] * pl.scale * 0.8;

    for (0..seat_n) |j| {
        for (0..seat_n) |i| {
            const dx = @as(f32, @floatFromInt(i)) * seat_cell - seat_half - pl.pos.x;
            const dz = @as(f32, @floatFromInt(j)) * seat_cell - seat_half - pl.pos.z;

            if (@abs(dx) > 36 or @abs(dz) > 36) continue;

            const qx = @max(@abs(dx * c - dz * s) - hx, 0);
            const qz = @max(@abs(dx * s + dz * c) - hz, 0);
            const out = @sqrt(qx * qx + qz * qz);
            const seat = &seats[j * seat_n + i];
            const join = 1 - terrain.smooth(1, 9, out);
            const spill = terrain.smooth(0.5, 3, out) * (1 - terrain.smooth(5, 11, out));

            seat.join = @max(seat.join, @as(u8, @intFromFloat(join * 255)));
            seat.spill = @max(seat.spill, @as(u8, @intFromFloat(spill * 255)));
        }
    }
}

fn seatSlopes() void {
    const step = 4;
    const n = seat_n / step;
    var tops: [n + 1][n + 1]f32 = undefined;
    var steep: [n][n]f32 = undefined;
    const cell = seat_cell * step;

    for (0..n + 1) |j| {
        for (0..n + 1) |i| tops[j][i] = terrain.height(@as(f32, @floatFromInt(i)) * cell - seat_half, @as(f32, @floatFromInt(j)) * cell - seat_half);
    }

    for (0..n) |j| {
        for (0..n) |i| {
            const dx = (tops[j][i + 1] - tops[j][i] + tops[j + 1][i + 1] - tops[j + 1][i]) / (2 * cell);
            const dz = (tops[j + 1][i] - tops[j][i] + tops[j + 1][i + 1] - tops[j][i + 1]) / (2 * cell);

            steep[j][i] = terrain.smooth(0.75, 1.15, @sqrt(dx * dx + dz * dz));
        }
    }

    for (0..seat_n) |j| {
        for (0..seat_n) |i| {
            const v = @as(f32, @floatFromInt(j)) / step - 0.5;
            const u = @as(f32, @floatFromInt(i)) / step - 0.5;
            const reach = 3;
            var near: f32 = 0;
            const cj: isize = @intFromFloat(@round(v));
            const ci: isize = @intFromFloat(@round(u));
            var b: isize = cj - reach;

            while (b <= cj + reach) : (b += 1) {
                var a: isize = ci - reach;

                while (a <= ci + reach) : (a += 1) {
                    if (a < 0 or b < 0 or a >= n or b >= n) continue;

                    const da = @as(f32, @floatFromInt(a)) - u;
                    const db = @as(f32, @floatFromInt(b)) - v;
                    const fall = @max(0, 1 - @sqrt(da * da + db * db) / 3.2);

                    near = @max(near, steep[@intCast(b)][@intCast(a)] * fall);
                }
            }

            const seat = &seats[j * seat_n + i];

            seat.scree = @intFromFloat(terrain.smooth(0.08, 0.5, near) * 255);
            seat.cliff = @intFromFloat(terrain.smooth(0.5, 0.85, near) * 255);
        }
    }
}

fn loadSeats(placed: []const wd.Placement) void {
    if (seats.len == 0) seats = std.heap.page_allocator.alloc(Seat, seat_n * seat_n) catch return;

    @memset(seats, .{});

    for (placed) |pl| {
        const info = props.info(pl.kind);

        if (pl.kind == .kd_mesa_0 or pl.kind == .kd_mesa_1 or pl.kind == .kd_mesa_2) seatMesa(pl, info);

        if (@abs(pl.pos.y - terrain.height(pl.pos.x, pl.pos.z)) > 0.8) continue;

        const box = [4]f32{ info.min[0], info.min[2], info.max[0], info.max[2] };

        for (std.enums.values(dk.K)) |k| {
            if (kit.of(k) != pl.kind) continue;

            const parts = dk.blocks(k);

            for (parts) |b| seatRect(pl.pos.x, pl.pos.z, pl.yaw, b[0..4].*, pl.scale, 1, 1);

            switch (k) {
                .headframe, .watertower, .orebin, .windmill => {
                    for ([_][2]f32{ .{ box[0], box[1] }, .{ box[2] - 0.5, box[1] }, .{ box[0], box[3] - 0.5 }, .{ box[2] - 0.5, box[3] - 0.5 } }) |leg| {
                        seatRect(pl.pos.x, pl.pos.z, pl.yaw, .{ leg[0], leg[1], leg[0] + 0.5, leg[1] + 0.5 }, pl.scale, 1, 0.5);
                    }
                },
                .walk => seatRect(pl.pos.x, pl.pos.z, pl.yaw, box, pl.scale, 1, 0.6),
                .barrel, .crate, .box, .chest, .bench, .lantern, .pole, .rock_0, .rock_1, .rock_2, .rock_3, .rock_4, .pillar, .spoil => seatRect(pl.pos.x, pl.pos.z, pl.yaw, box, pl.scale, 0.9, 0.35),
                .fence => seatRect(pl.pos.x, pl.pos.z, pl.yaw, box, pl.scale, 0.6, 0.5),
                else => {},
            }

            break;
        }
    }

    seatSlopes();
}

fn seatAt(x: f32, z: f32) [6]f32 {
    if (seats.len == 0) return @splat(0);

    const last: f32 = @floatFromInt(seat_n - 2);
    const fx = std.math.clamp((x + seat_half) / seat_cell, 0, last);
    const fz = std.math.clamp((z + seat_half) / seat_cell, 0, last);
    const i: usize = @intFromFloat(fx);
    const j: usize = @intFromFloat(fz);
    const ux = fx - @as(f32, @floatFromInt(i));
    const uz = fz - @as(f32, @floatFromInt(j));
    var out: [6]f32 = @splat(0);

    for ([_]usize{ j * seat_n + i, j * seat_n + i + 1, (j + 1) * seat_n + i, (j + 1) * seat_n + i + 1 }, [_]f32{ (1 - ux) * (1 - uz), ux * (1 - uz), (1 - ux) * uz, ux * uz }) |at, w| {
        const s = seats[at];

        for (&out, [_]u8{ s.dark, s.dust, s.scree, s.cliff, s.join, s.spill }) |*o, b| o.* += @as(f32, @floatFromInt(b)) / 255 * w;
    }

    return out;
}

const CliffPaint = struct { rock: [3]f32 = @splat(0), stain: f32 = 0 };

fn cliffPaint(x: f32, z: f32, seat: [6]f32) CliffPaint {
    const box = @max(@abs(x), @abs(z));

    if (box < terrain.play - 12) return .{};

    const along = if (@abs(x) > @abs(z)) z else x + 170;
    const patchy = terrain.smooth(0.34, 0.62, terrain.fbm(x * 0.17 + 13, z * 0.17 - 29));
    var out: CliffPaint = .{ .stain = terrain.smooth(terrain.play - 12, terrain.play + 1, box) * (0.2 + 0.55 * patchy) };

    if (seat[3] < 0.01) return out;

    const y = terrain.height(x, z);
    // Long dipping beds continue around each buttress. The porous red
    // faces recede between shelves of more resistant, sandier material.
    const bed = y + 1.2 * (patchy - 0.5) + along * 0.028;
    const beds = (terrain.fbm(bed * 0.44 + 5, along * 0.035) - 0.47) * @as(f32, if (noon) 0.42 else 0.32) * (0.15 + 0.85 * terrain.smooth(5, 12, y));
    const reach = 3.2 + (terrain.fbm(along * 0.24 - 8, 1.3) - 0.47) * 9;
    const dust = 1 - terrain.smooth(reach * 0.35, reach + 2.6, y);
    const gully = terrain.smooth(0.48, 0.64, terrain.fbm(along * 0.72 + 31, y * 0.035)) * (1 - terrain.smooth(7, 14, y));
    const pale: [3]f32 = if (noon) .{ 199, 160, 136 } else .{ 173, 138, 116 };

    out.rock = if (noon) .{ 172, 122, 101 } else .{ 148, 97, 79 };

    const steep = std.math.hypot(terrain.height(x + 1.5, z) - terrain.height(x - 1.5, z), terrain.height(x, z + 1.5) - terrain.height(x, z - 1.5)) / 3;
    const drifted = 1 - terrain.smooth(0.95, 1.3, steep);
    const drift: [3]f32 = if (noon) .{ 186, 141, 118 } else .{ 170, 130, 111 };

    for (&out.rock, pale, drift) |*tone, dusty, sandy| {
        tone.* = std.math.lerp(tone.* * (1 + beds), dusty, @max(dust * 0.7, gully * 0.49));
        tone.* = std.math.lerp(tone.*, sandy, drifted);
    }

    for (&out.rock, [_]f32{ 196, 156, 132 }) |*tone, pale_band| tone.* = std.math.lerp(tone.*, pale_band, 0.42);

    return out;
}

fn groundColor(x: f32, z: f32) api.Rgb {
    const last = ground_size - 1;
    const scale = @as(f32, @floatFromInt(last)) / (2 * ground_extent);
    const u = std.math.clamp((x + ground_extent) * scale, 0, @as(f32, @floatFromInt(last)));
    const v = std.math.clamp((z + ground_extent) * scale, 0, @as(f32, @floatFromInt(last)));
    const i: usize = @min(@as(usize, @intFromFloat(u)), last - 1);
    const j: usize = @min(@as(usize, @intFromFloat(v)), last - 1);
    const fx = u - @as(f32, @floatFromInt(i));
    const fz = v - @as(f32, @floatFromInt(j));
    const top = j * ground_size + i;
    const bottom = top + ground_size;
    var result: api.Rgb = undefined;
    var colour: [3]f32 = undefined;

    for (0..3) |k| {
        const a: f32 = @floatFromInt(ground_paint[top][k]);
        const b: f32 = @floatFromInt(ground_paint[top + 1][k]);
        const c: f32 = @floatFromInt(ground_paint[bottom][k]);
        const d: f32 = @floatFromInt(ground_paint[bottom + 1][k]);
        colour[k] = std.math.lerp(std.math.lerp(a, b, fx), std.math.lerp(c, d, fx), fz);
    }

    const seat = seatAt(x, z);
    // Leave the drainage bars, iron-rich wash, ore apron and cross-streets
    // in the baked pigment visible through the windblown surface dust.
    const even = 0.39 * (1 - terrain.smooth(terrain.play - 6, terrain.play + 4, @max(@abs(x), @abs(z)))) * terrain.smooth(0.5, 4.8, -offshore(x, z));

    // Preserve the surveyed washes and swales from the original ochre
    // field, with a thinner cap of pale feldspar dust on the valley floor.
    const base = colour[0] * 0.55 + colour[1] * 0.32 + colour[2] * 0.13;
    for (&colour, sand, [_]f32{ 1.03, 0.954, 0.921 }) |*tone, clean, mineral| {
        tone.* = std.math.lerp(std.math.lerp(tone.*, base * mineral, 0.78), clean, even);
    }

    const broken = terrain.fbm(x * 0.55 + 3, z * 0.55 - 8);
    const edge = seat[1] * terrain.smooth(0.28, 0.58, broken) * 0.75;
    const rubble = seat[2] * terrain.smooth(0.3, 0.52, broken + 0.22 * seat[2]) * (1 - seat[3]);

    const spill = seat[5] * terrain.smooth(0.34, 0.6, terrain.fbm(x * 0.21 - 5, z * 0.21 + 9)) * 0.6;

    const cliff = cliffPaint(x, z, seat);

    for (&colour, [_]f32{ 211, 185, 165 }, [_]f32{ 154, 127, 117 }, cliff.rock, if (noon) [3]f32{ 184, 144, 122 } else [3]f32{ 155, 110, 91 }, [_]f32{ 161, 133, 124 }, [_]f32{ 75, 61, 57 }, if (noon) [3]f32{ 194, 155, 131 } else [3]f32{ 169, 129, 107 }) |*tone, blown, stone, rock, mesa, drift, damp, stain| {
        tone.* = std.math.lerp(tone.*, stain, cliff.stain);
        tone.* = std.math.lerp(tone.*, stone, rubble * 0.7);
        tone.* = std.math.lerp(tone.*, rock, seat[3] * 0.94);
        tone.* = std.math.lerp(tone.*, mesa, seat[4] * 0.92);
        tone.* = std.math.lerp(tone.*, drift, spill);
        tone.* = std.math.lerp(tone.*, blown, edge);
        tone.* = std.math.lerp(tone.*, damp, seat[0] * 0.7);
    }

    colour = weathered(colour, x, z, seat);

    for (&result, colour, [_]f32{ 1.13, 1.13, 1.13 }) |*out, tone, lift| out.* = @intFromFloat(std.math.clamp(tone * lift, 0, 255));

    return result;
}

fn inStreet(x: f32, z: f32, pad: f32) bool {
    if (terrain.roadDistance(x, z) < terrain.road_half + pad) return true;

    for ([_]f32{ -28, 30 }) |oz| {
        if (@abs(z - (terrain.town_center[1] + oz)) < 3.5 + pad) return true;
    }

    for ([_]f32{ -34, 42 }) |ox| {
        if (@abs(x - (terrain.town_center[0] + ox)) < 3.5 + pad) return true;
    }

    const mx = x - terrain.market[0];
    const mz = z - terrain.market[1];

    return @sqrt(mx * mx + mz * mz) < terrain.market[2] + pad;
}

fn facing(x: f32, z: f32) [2]f32 {
    const road = x - terrain.roadLine(z);
    var best: f32 = if (terrain.current == .conquest) 1e9 else @abs(road);
    var dir: [2]f32 = if (road > 0) .{ -1, 0 } else .{ 1, 0 };

    for ([_]f32{ terrain.town_center[1] - 28, terrain.town_center[1] + 30 }) |sz| {
        if (@abs(z - sz) < best) {
            best = @abs(z - sz);
            dir = if (z > sz) .{ 0, -1 } else .{ 0, 1 };
        }
    }

    for ([_]f32{ terrain.town_center[0] - 34, terrain.town_center[0] + 42 }) |sx| {
        if (@abs(x - sx) < best) {
            best = @abs(x - sx);
            dir = if (x > sx) .{ -1, 0 } else .{ 1, 0 };
        }
    }

    return dir;
}

fn plaza(b: *Builder) void {
    const mx = terrain.market[0];
    const mz = terrain.market[1];

    b.putAt(.kd_fountain, vec(mx, lowest(mx, mz, 1.8) + 0.4, mz), 0.3, 1);

    for ([_][2]f32{ .{ 2.2, 7.6 }, .{ 5.4, 7.8 } }) |s| {
        const sx = mx + @cos(s[0]) * s[1];
        const sz = mz + @sin(s[0]) * s[1];

        b.put(.kd_bench, sx, sz, std.math.atan2(mx - sx, mz - sz) + std.math.pi / 2.0, 1);
    }

    const ux = mx + @cos(0.5) * 9;
    const uz = mz + @sin(0.5) * 9;

    b.put(.kd_crate, ux, uz, 0.5, 1);
    b.put(.kd_box, ux + 1.3, uz - 1.1, 0.7, 1);
    b.put(.kd_barrel, ux - 0.9, uz + 1.2, 0.2, 1);
    b.put(.kd_lantern, mx + @cos(1.5) * 10.5, mz + @sin(1.5) * 10.5, 0, 1);
    b.put(.kd_lantern, mx + @cos(4.4) * 10.5, mz + @sin(4.4) * 10.5, 3.1, 1);
}

fn rowFree(built: []const [4]f32, cx: f32, cz: f32, hx: f32, hz: f32) bool {
    for (built) |h| {
        if (@abs(cx - h[0]) < hx + h[2] and @abs(cz - h[1]) < hz + h[3]) return false;
    }

    const mx = cx - terrain.market[0];
    const mz = cz - terrain.market[1];

    if (@sqrt(mx * mx + mz * mz) < terrain.market[2] + @max(hx, hz)) return false;

    for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ -1, 1 }, .{ 1, 1 }, .{ 0, 0 } }) |k| {
        const x = cx + k[0] * hx;
        const z = cz + k[1] * hz;

        if (terrain.roadDistance(x, z) < terrain.road_half + 0.6) return false;
        if (@abs(x - terrain.town_center[0]) > terrain.town_half[0] or @abs(z - terrain.town_center[1]) > terrain.town_half[1]) return false;
    }

    return true;
}

const Street = struct { along_x: bool, line: f32 };

fn streets() [4]Street {
    const tc = terrain.town_center;

    return .{
        .{ .along_x = true, .line = tc[1] - 28 },
        .{ .along_x = true, .line = tc[1] + 30 },
        .{ .along_x = false, .line = tc[0] - 34 },
        .{ .along_x = false, .line = tc[0] + 42 },
    };
}

fn streetDress(b: *Builder, r: *Rng, along_x: bool, line: f32, a0: f32, a1: f32) void {
    var t = a0;

    while (t < a1) : (t += 4) {
        for ([_]f32{ -1, 1 }) |side| {
            const x = if (along_x) t + 2 else line + side * 4.05;
            const z = if (along_x) line + side * 4.05 else t + 2;

            if (terrain.roadDistance(x, z) < terrain.road_half + 2 or !nearHouse(x, z, 0.9)) continue;

            for ([_]f32{ -1, 1 }) |h| {
                const wx = if (along_x) x + h else x;
                const wz = if (along_x) z else z + h;

                // East-west boards are placed first. Recess the crossing
                // section by one plank so the two decks cannot z-fight.
                const crossing = if (along_x) false else for (b.placed.items) |p| {
                    if (p.kind == .kd_walk and p.yaw == 0 and @abs(p.pos.x - wx) < 1.49 and @abs(p.pos.z - wz) < 1.49) break true;
                } else false;
                const bed: f32 = if (crossing) 0.16 else 0.12;
                b.putAt(.kd_walk, vec(wx, terrain.height(wx, wz) - bed, wz), if (along_x) 0 else std.math.pi / 2.0, 1);
            }

            const roll = r.next();

            if (roll < 0.07) {
                const lx = if (along_x) x else x - side * 0.4;
                const lz = if (along_x) z - side * 0.4 else z;

                b.putAt(.kd_lantern, vec(lx, terrain.height(lx, lz), lz), if (along_x) -side * std.math.pi / 2.0 else (if (side > 0) std.math.pi else 0), 1);
            } else if (roll < 0.1) {
                const px = if (along_x) x + r.range(-1, 1) else line + side * 2.4;
                const pz = if (along_x) line + side * 2.4 else z + r.range(-1, 1);
                const yaw: f32 = if (along_x) 0 else std.math.pi / 2.0;

                b.putAt(.kd_bench, vec(px, terrain.height(px, pz), pz), yaw, 1);
            } else if (roll < 0.14) {
                const px = if (along_x) x else line + side * 2.6;
                const pz = if (along_x) line + side * 2.6 else z;

                b.putAt(r.pick(Kind, &.{ .kd_barrel, .kd_crate, .kd_barrel }), vec(px, terrain.height(px, pz), pz), r.range(0, 6.28), r.range(0.9, 1.1));

                if (r.next() < 0.35) b.putAt(.kd_barrel, vec(px + 0.7, terrain.height(px + 0.7, pz + 0.5), pz + 0.5), r.range(0, 6.28), 0.9);
            }
        }
    }
}

fn rowHouses(b: *Builder, built: *std.ArrayList([4]f32)) void {
    const tc = terrain.town_center;
    const th = terrain.town_half;

    for (streets()) |l| {
        const a0 = if (l.along_x) tc[0] - th[0] + 1 else tc[1] - th[1] + 1;
        const a1 = if (l.along_x) tc[0] + th[0] - 1 else tc[1] + th[1] - 1;

        for ([_]f32{ -1, 1 }) |side| {
            var t = a0 + b.rng.range(0, 2);
            var run: u32 = 0;

            while (t < a1) {
                const variant: usize = @intFromFloat(@floor(b.rng.next() * (@as(f32, @floatFromInt(kit_houses.len)) - 0.01)));
                const w = kit_houses[variant].w;
                const d = kit_houses[variant].d;
                const off = 4.6 + d / 2;
                const cx = if (l.along_x) t + w / 2 else l.line + side * off;
                const cz = if (l.along_x) l.line + side * off else t + w / 2;
                const hx = (if (l.along_x) w else d) / 2 + 0.05;
                const hz = (if (l.along_x) d else w) / 2 + 0.05;
                const front: [2]f32 = if (l.along_x) .{ 0, -side } else .{ -side, 0 };

                if (rowFree(built.items, cx, cz, hx, hz)) {
                    built.append(b.gpa, .{ cx, cz, hx, hz }) catch {};
                    house(b, cx, cz, front, variant);
                    run += 1;
                    t += w + 0.15;

                    if (run >= 3 and b.rng.next() < 0.5) {
                        t += b.rng.range(3.2, 4.5);
                        run = 0;
                    }
                } else {
                    t += 1.5;
                    run = 0;
                }
            }
        }
    }
}

fn desertTown(b: *Builder) void {
    var built: std.ArrayList([4]f32) = .empty;
    var tries: u32 = 0;
    const tc = terrain.town_center;
    const th = terrain.town_half;

    const ranch = ranchSite();

    built.append(b.gpa, .{ ranch[0] + 4, ranch[1], 6, 6 }) catch {};

    rowHouses(b, &built);

    while (tries < 900 and built.items.len < 50) : (tries += 1) {
        const cx = tc[0] + b.rng.range(-th[0] + 4, th[0] - 4);
        const cz = tc[1] + b.rng.range(-th[1] + 4, th[1] - 4);
        const front = facing(cx, cz);
        const variant: usize = @intFromFloat(@floor(b.rng.next() * (@as(f32, @floatFromInt(kit_houses.len)) - 0.01)));
        const w = kit_houses[variant].w;
        const d = kit_houses[variant].d;
        const hx = (if (front[0] != 0) d else w) / 2 + 0.9;
        const hz = (if (front[0] != 0) w else d) / 2 + 0.9;
        var clear_spot = true;

        for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ -1, 1 }, .{ 1, 1 }, .{ 0, 0 }, .{ 0, -1 }, .{ 0, 1 }, .{ -1, 0 }, .{ 1, 0 } }) |k| {
            if (inStreet(cx + k[0] * hx, cz + k[1] * hz, 0.2)) clear_spot = false;
        }

        for (built.items) |h| {
            if (@abs(cx - h[0]) < hx + h[2] and @abs(cz - h[1]) < hz + h[3]) clear_spot = false;
        }

        if (!clear_spot) continue;

        built.append(b.gpa, .{ cx, cz, hx, hz }) catch {};
        house(b, cx, cz, front, variant);
    }

    var r: Rng = .{ .state = 5531 };

    for (streets()) |l| {
        const a0 = if (l.along_x) tc[0] - th[0] + 1 else tc[1] - th[1] + 1;
        const a1 = if (l.along_x) tc[0] + th[0] - 1 else tc[1] + th[1] - 1;

        streetDress(b, &r, l.along_x, l.line, a0, a1);
    }

    plaza(b);

    b.put(.kd_pillar, tc[0] - th[0] - 3, tc[1] + th[1] + 4, 0.7, 1.1);
    b.put(.kd_pillar, tc[0] + th[0] + 4, tc[1] - th[1] - 2, 2.3, 0.85);
}

fn telegraph(b: *Builder) void {
    var z: f32 = -terrain.play + 6;

    while (z < terrain.play - 4) : (z += 24) {
        const x = terrain.roadLine(z) - terrain.road_half - 1.8;

        if (terrain.townMask(x, z) > 0.1 or nearHouse(x, z, 1.5) or covered(b, x, z, 0.8)) continue;

        b.put(.kd_flag, x, z, 0, 1);
    }
}

fn openDesert(x: f32, z: f32, pad: f32) bool {
    if (!api.inArena(x, z, 5)) return false;

    if (terrain.townMask(x, z) > 0.02 or terrain.roadDistance(x, z) < terrain.road_half + pad or offshore(x, z) > -14) return false;

    return 1 - terrain.normal(x, z).y < 0.18;
}

fn boulder(b: *Builder, kind: Kind, x: f32, z: f32, yaw: f32, k: f32) void {
    b.putAt(kind, vec(x, lowest(x, z, k) + 0.2, z), yaw, k);
}

const Part = struct { kind: Kind, dx: f32, dz: f32, s: f32 };

fn group(b: *Builder, cx: f32, cz: f32, turn: f32, parts: []const Part) void {
    const c = @cos(turn);
    const sn = @sin(turn);

    for (parts, 0..) |q, i| {
        const x = cx + q.dx * c - q.dz * sn;
        const z = cz + q.dx * sn + q.dz * c;
        const yaw = turn * 1.7 + @as(f32, @floatFromInt(i)) * 2.1;

        switch (q.kind) {
            .kd_rock_0, .kd_rock_1, .kd_rock_2, .kd_rock_3, .kd_rock_4 => boulder(b, q.kind, x, z, yaw, q.s),
            else => b.put(q.kind, x, z, yaw, q.s),
        }
    }
}

const butte = [_]Part{ .{ .kind = .kd_rock_3, .dx = 0, .dz = 0, .s = 1.15 }, .{ .kind = .kd_rock_1, .dx = 2.6, .dz = 1.2, .s = 1.1 }, .{ .kind = .kd_rock_4, .dx = -1.9, .dz = 2.0, .s = 1.0 }, .{ .kind = .kd_scrub, .dx = 1.0, .dz = -2.6, .s = 1.2 } };
const split = [_]Part{ .{ .kind = .kd_rock_2, .dx = 0, .dz = 0, .s = 1.2 }, .{ .kind = .kd_rock_0, .dx = -2.8, .dz = -0.6, .s = 1.0 }, .{ .kind = .kd_scrub, .dx = 2.2, .dz = 1.6, .s = 1.0 } };
const ledge = [_]Part{ .{ .kind = .kd_rock_1, .dx = 0, .dz = 0, .s = 1.35 }, .{ .kind = .kd_rock_0, .dx = 2.7, .dz = -0.8, .s = 0.9 }, .{ .kind = .kd_rock_4, .dx = 1.2, .dz = 2.3, .s = 1.1 } };
const stand = [_]Part{ .{ .kind = .kd_palm_2, .dx = 0, .dz = 0, .s = 1.25 }, .{ .kind = .kd_palm_2, .dx = 3.4, .dz = 1.4, .s = 0.8 }, .{ .kind = .kd_cactus_0, .dx = -2.2, .dz = 1.8, .s = 0.85 }, .{ .kind = .kd_scrub, .dx = 1.4, .dz = -2.2, .s = 1.1 } };
const pears = [_]Part{ .{ .kind = .kd_cactus_1, .dx = 0, .dz = 0, .s = 1.15 }, .{ .kind = .kd_cactus_1, .dx = 1.7, .dz = 0.5, .s = 0.8 }, .{ .kind = .kd_rock_4, .dx = -1.3, .dz = 1.4, .s = 1.2 } };
const snag = [_]Part{ .{ .kind = .kd_palm_0, .dx = 0, .dz = 0, .s = 1.0 }, .{ .kind = .kd_rock_0, .dx = 2.4, .dz = 0.8, .s = 0.85 }, .{ .kind = .kd_patch_1, .dx = -1.8, .dz = -1.6, .s = 1.0 } };

fn wash(b: *Builder) void {
    const spots = [_]struct { x: f32, z: f32, turn: f32, parts: []const Part }{
        .{ .x = -56, .z = 32, .turn = 0.4, .parts = &ledge },
        .{ .x = -72, .z = 15, .turn = 2.2, .parts = &butte },
        .{ .x = -54, .z = -5, .turn = 4.1, .parts = &split },
        .{ .x = -72, .z = -22, .turn = 1.3, .parts = &ledge },
        .{ .x = -56, .z = -45, .turn = 5.0, .parts = &butte },
        .{ .x = -73.6, .z = -56, .turn = 2.5, .parts = &snag },
    };

    for (spots) |sp| group(b, sp.x, sp.z, sp.turn, sp.parts);
}

fn outland(b: *Builder) void {
    const spots = [_]struct { x: f32, z: f32, turn: f32, parts: []const Part }{
        .{ .x = 58, .z = 64, .turn = 0.9, .parts = &stand },
        .{ .x = 66, .z = 44, .turn = 2.6, .parts = &pears },
        .{ .x = 64, .z = 14, .turn = 1.8, .parts = &split },
        .{ .x = 62, .z = -53, .turn = 3.3, .parts = &stand },
        .{ .x = -30, .z = -64, .turn = 5.6, .parts = &ledge },
    };

    for (spots) |sp| {
        if (!openDesert(sp.x, sp.z, 3)) continue;

        group(b, sp.x, sp.z, sp.turn, sp.parts);
    }
}

fn desertNature(b: *Builder) void {
    desertTown(b);
    oasis(b);
    mineCamp(b);
    ranchYard(b);
    telegraph(b);
    compounds(b);
    roadCover(b);
    wash(b);
    outland(b);
    edgeRocks(b);
}

fn oasis(b: *Builder) void {
    const ox = terrain.oasis[0];
    const oz = terrain.oasis[1];

    for ([_][4]f32{
        .{ 1.45, 13.5, 2, 1.25 },
        .{ 1.75, 15.8, 2, 0.8 },
        .{ 2.3, 19.2, 0, 1.1 },
        .{ 2.74, 17.2, 2, 1.05 },
        .{ 0.55, 15.5, 0, 0.9 },
    }) |t| {
        b.put(if (t[2] > 1) .kd_palm_2 else .kd_palm_0, ox + @cos(t[0]) * t[1], oz + @sin(t[0]) * t[1], t[0] * 2.3, t[3]);
    }

    for ([_][4]f32{ .{ 2.0, 15.2, 0, 1.1 }, .{ 3.75, 14.0, 1, 1.0 }, .{ 3.95, 15.8, 1, 0.75 }, .{ 1.1, 14.2, 0, 0.9 } }) |t| {
        b.put(if (t[2] > 0.5) .kd_cactus_1 else .kd_scrub, ox + @cos(t[0]) * t[1], oz + @sin(t[0]) * t[1], t[0] * 3.1, t[3]);
    }

    const a: f32 = -0.55;
    const cx = ox + @cos(a) * 17;
    const cz = oz + @sin(a) * 17;

    b.put(.kd_bench, cx, cz, 1.2, 1);
    b.put(.kd_barrel, cx + 1.8, cz - 0.9, 0.4, 1);
    b.put(.kd_crate, cx + 1.2, cz + 2.2, 0.3, 1);
}

fn mineCamp(b: *Builder) void {
    const hx = terrain.roadLine(-60) + 16;
    const hz: f32 = -60;

    b.put(.kd_obelisk, hx, hz, 0.3, 1);
    b.putAt(.kd_tent_0, vec(hx + 7, terrain.height(hx + 7, hz + 3), hz + 3), 1.9, 1);
    b.putAt(.dk_truck_wreck, vec(hx + 2, terrain.height(hx + 2, hz - 8) - 0.05, hz - 8), 0.5, 1);
    b.putAt(.dk_drift_0, vec(hx + 6.5, lowest(hx + 6.5, hz - 6, 3) + 0.15, hz - 6), 2.2, 1);
    b.putAt(.kd_patch_0, vec(hx - 3.5, lowest(hx - 3.5, hz - 4, 3) + 0.38, hz - 4), 0.7, 1.1);
    b.putAt(.kd_patch_0, vec(hx + 10, lowest(hx + 10, hz - 2, 3) + 0.38, hz - 2), 2.6, 0.8);
    b.put(.kd_barrel, hx + 4.2, hz + 4.8, 0.2, 1);
    b.put(.kd_barrel, hx + 4.9, hz + 5.5, 1.3, 0.9);
    b.put(.kd_crate, hx - 2.6, hz + 3.4, 0.4, 1);
    b.put(.kd_box, hx - 3.6, hz + 5.0, 1.9, 1);
    boulder(b, .kd_rock_3, hx + 12, hz - 9, 0.8, 1.6);
    boulder(b, .kd_rock_0, hx + 10.5, hz - 11, 2.0, 0.9);
    b.putAt(.kd_fence, vec(hx - 6, lowest(hx - 6, hz - 1, 3) + 0.3, hz - 1), 1.57, 1.1);
    b.putAt(.kd_fence, vec(hx - 6, lowest(hx - 6, hz - 3.6, 3) + 0.3, hz - 3.6), 1.62, 1.1);
}

fn ranchYard(b: *Builder) void {
    const r = ranchSite();
    const wx = r[0];
    const wz = r[1];

    b.putAt(.kd_stall_2, vec(wx, lowest(wx, wz, 2.4) + 0.4, wz), std.math.pi / 2.0, 1);

    const x0 = wx + 4;
    const x1 = wx + 14.8;
    const z0 = wz - 4.4;
    const z1 = wz + 5.2;
    var x = x0 + 1.2;

    while (x < x1) : (x += 2.4) {
        for ([_]f32{ z0, z1 }) |fz| {
            if (fz == z0 and @abs(x - (x0 + 6)) < 1.3) continue;

            b.putAt(.kd_fence, vec(x, lowest(x, fz, 1.2) + 0.3, fz), 0, 1);
        }
    }

    var z = z0 + 1.2;

    while (z < z1) : (z += 2.4) {
        b.putAt(.kd_fence, vec(x1 + 0.2, lowest(x1 + 0.2, z, 1.2) + 0.3, z), std.math.pi / 2.0, 1);
    }

    b.put(.kd_barrel, wx + 1.6, wz - 2.4, 0.6, 1);
    b.put(.kd_chest, wx + 2.2, wz + 2.6, 2.8, 1);
}

fn spire(b: *Builder, x: f32, z: f32) void {
    const y = lowest(x, z, 2) + 0.4;

    b.placed.append(b.gpa, .{ .kind = kit.of(.spire), .pos = vec(x, y, z), .yaw = 0, .scale = 1 }) catch return;

    for ([_][6]f32{
        .{ -1.80, -1.95, 1.95, 1.80, -1.2, 0.3 },
        .{ -1.62, -1.68, 1.95, 1.52, 0.3, 3.6 },
        .{ -1.48, -1.55, 1.72, 1.38, 3.6, 5.4 },
        .{ -1.15, -1.40, 1.52, 1.28, 5.4, 7.2 },
        .{ -0.75, -0.75, 0.95, 0.78, 7.2, 8.0 },
    }) |f| b.solidAs(.{ .box = .{ .min = vec(x + f[0], y + f[4], z + f[1]), .max = vec(x + f[2], y + f[5], z + f[3]) } }, .rough);
}

fn compounds(b: *Builder) void {
    const c = terrain.play - 13;
    const sites = [_][4]f32{ .{ -c, -c, 0, 0.36 }, .{ c, -c, 1, 0.3 }, .{ c, c, 2, 0.34 } };
    const mesas = [_]Kind{ .kd_mesa_0, .kd_mesa_1, .kd_mesa_2 };

    for (sites, 0..) |o, i| {
        const kind = mesas[@intFromFloat(o[2])];
        const sx: f32 = if (o[0] > 0) 1 else -1;
        const sz: f32 = if (o[1] > 0) 1 else -1;
        const ax = o[0] - sx * 2;
        const az = o[1] - sz * 2;

        if (i == 0) {
            spire(b, ax, az);
            continue;
        }

        b.putAt(kind, vec(ax, lowest(ax, az, 4) - 1.5, az), @as(f32, @floatFromInt(i)) * 2.2 + 0.7, o[3]);
    }
}

fn roadCover(b: *Builder) void {
    const tc = terrain.town_center;
    const th = terrain.town_half;
    const sets = [_]struct { z: f32, side: f32, parts: []const Part, turn: f32 }{
        .{ .z = tc[1] + th[1] + 14, .side = 1, .parts = &split, .turn = 0.6 },
        .{ .z = tc[1] + th[1] + 34, .side = -1, .parts = &ledge, .turn = 2.0 },
        .{ .z = tc[1] - th[1] - 30, .side = -1, .parts = &split, .turn = 4.2 },
        .{ .z = tc[1] - th[1] - 46, .side = 1, .parts = &ledge, .turn = 1.1 },
    };

    for (sets) |c| {
        const cx = terrain.roadLine(c.z) + c.side * (terrain.road_half + 6);

        if (covered(b, cx, c.z, 4)) continue;

        group(b, cx, c.z, c.turn, c.parts);
    }
}

fn edgeRocks(b: *Builder) void {
    const mesas = [_]Kind{ .kd_mesa_0, .kd_mesa_1, .kd_mesa_2 };

    for (crowns, 0..) |m, i| {
        const n: usize = @intFromFloat(m[2]);
        const info = dk.table[@backingInt(dk.K.mesa_0) + n];
        const along_z = @abs(m[0]) > @abs(m[1]);
        const turn: f32 = if (i % 2 == 0) 0 else std.math.pi;
        const yaw = (if (along_z) half_pi else 0) + turn + @sin(@as(f32, @floatFromInt(i)) * 2.3) * 0.08;
        const y = terrain.height(m[0], m[1]) - m[4] * info.max[1] * m[3];

        b.putAt(mesas[n], vec(m[0], y, m[1]), yaw, m[3]);
    }

    for ([_]f32{ -1, 1 }) |side| {
        const z = side * (terrain.play - 2);
        const rx = terrain.roadLine(z);
        var o: f32 = -terrain.road_half;

        while (o <= terrain.road_half) : (o += 2.5) b.putAt(.kd_fence, vec(rx + o, lowest(rx + o, z, 1.2) + 0.3, z), 0, 1);

        b.putAt(.kd_rock_1, vec(rx - terrain.road_half - 2, lowest(rx - terrain.road_half - 2, z, 1) + 0.2, z), 0.4, 1.2);
        b.putAt(.kd_rock_2, vec(rx + terrain.road_half + 2, lowest(rx + terrain.road_half + 2, z, 1) + 0.2, z), 1.9, 1.1);
    }
}

fn clearOfJumpPads(p: Vec3) bool {
    for (jumppads.forMap(.desert)) |pad| {
        if (p.sub(pad.pos()).flatLength() < 10 or p.sub(pad.landing()).flatLength() < 3) return false;
    }
    return true;
}

fn townSpawns(gpa: std.mem.Allocator) void {
    var list: std.ArrayList(Vec3) = .empty;
    var yaws: std.ArrayList(f32) = .empty;
    var r: Rng = .{ .state = 9191 };
    const tc = terrain.town_center;
    const th = terrain.town_half;
    const c = terrain.play - 13;
    const fixed = [_][3]f32{ .{ 14, 2, -1.5 }, .{ 26, -4, -1.45 }, .{ -c, -c + 14, 0.8 }, .{ c - 14, -c, -0.8 }, .{ c, c - 14, -2.4 }, .{ -c + 18, c, 2.4 } };

    for (fixed) |f| {
        const p = vec(f[0], terrain.height(f[0], f[1]), f[1]);

        if (!clearOfJumpPads(p) or clearance(p) < 2) continue;

        list.append(gpa, p) catch {};
        yaws.append(gpa, f[2]) catch {};
    }

    var tries: u32 = 0;

    while (tries < 6000 and list.items.len < 12) : (tries += 1) {
        const x = tc[0] + r.range(-th[0] + 6, th[0] - 6);
        const z = tc[1] + r.range(-th[1] + 6, th[1] - 6);

        if (terrain.townMask(x, z) < 0.6 or !inStreet(x, z, 0)) continue;

        const p = vec(x, terrain.height(x, z), z);

        if (!clearOfJumpPads(p) or clearance(p) < 3) continue;

        var spread = true;

        for (list.items) |q| {
            if (q.sub(p).length() < 20) spread = false;
        }

        if (!spread) continue;

        var best_yaw: f32 = 0;
        var best: f32 = 0;
        var i: u32 = 0;

        while (i < 16) : (i += 1) {
            const yaw = @as(f32, @floatFromInt(i)) * (std.math.pi / 8.0);
            const dir = vec(@sin(yaw), 0, @cos(yaw));
            const reach = if (movement.raycast(wd.pieces, p.add(.{ .y = 1.6 }), dir, 45)) |h| h.t else 45;
            const ahead = p.add(dir.scale(@min(reach, 30)));

            if (terrain.townMask(ahead.x, ahead.z) < 0.5) continue;

            if (reach > best) {
                best = reach;
                best_yaw = yaw;
            }
        }

        if (best < 20) continue;

        list.append(gpa, p) catch {};
        yaws.append(gpa, best_yaw) catch {};
    }

    if (list.items.len < 3) return safeSpawns(gpa);

    wd.spawns = list.toOwnedSlice(gpa) catch wd.spawns;
    wd.spawn_yaws = yaws.toOwnedSlice(gpa) catch wd.spawn_yaws;
}

fn townLoot(gpa: std.mem.Allocator) void {
    if (wd.town_loot.items.len == 0) return;

    var all: std.ArrayList(Vec3) = .empty;

    all.appendSlice(gpa, wd.weapon_spots) catch return;

    var i: usize = 0;

    while (i < wd.town_loot.items.len and all.items.len < 60) : (i += 3) all.append(gpa, wd.town_loot.items[i]) catch {};

    wd.weapon_spots = all.toOwnedSlice(gpa) catch wd.weapon_spots;
}
