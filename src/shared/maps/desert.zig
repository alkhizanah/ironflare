const std = @import("std");
const api = @import("api.zig");
const dk = @import("desert_kit.zig");
const jumppads = @import("../jumppads.zig");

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
        .sun_tint = .{ 1.12, 1.00, 0.88 },
        .grade_tint = .{ 1.0, 1.0, 1.0 },
        .grade_sat = 1.06,
        .fog = 0.0021,
        .fog_start = 33,
        .fog_color = .{ 0.64, 0.68, 0.73 },
        .amb_sky = .{ 0.94, 1.0, 1.08 },
        .amb_ground = .{ 0.80, 0.76, 0.69 },
        .shade_tint = .{ 0.94, 0.98, 1.05 },
        .zenith = .{ 0.20, 0.315, 0.48 },
        .ao = 0.68,
        .sun_light = .{ 0.94, 0.78, 0.62 },
        .sky_fill = .{ 0.62, 0.68, 0.77 },
        .ground_fill = .{ 0.55, 0.49, 0.45 },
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

    for (b.placed.items) |*p| p.kind = reskin(p.kind);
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

        p.pos.y = terrain.height(p.pos.x, p.pos.z) - 1.5 * @max(info.max[0], info.max[2]) * p.scale / 8;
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
                b.put(.kd_scrub, x, z, r.range(0, 6.28), r.range(0.8, 1.15));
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
    const ridge = rim * (8.5 + dunes * 0.56 + @max(rolling, 0) * 1.22) + crest + crownHills(x, z, box);
    const od = terrain.oasisDistance(x, z);
    const pool = (1 - terrain.smooth(6, 15, od)) * 2.6;
    const open = terrain.smooth(8, 18, od);

    const inside = terrain.townMask(x, z);
    const wd2 = washDist(x, z);
    const bed = (1 - terrain.smooth(2.5, 7, wd2)) * 0.9;
    const land = (dunes + @max(rolling, -0.15)) * (1 - flat) * open * (1 - inside) * (1 - bed * 0.7) + ridge - pool - bed * (1 - inside);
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

    for (0..3) |k| {
        const a: f32 = @floatFromInt(ground_paint[top][k]);
        const b: f32 = @floatFromInt(ground_paint[top + 1][k]);
        const c: f32 = @floatFromInt(ground_paint[bottom][k]);
        const d: f32 = @floatFromInt(ground_paint[bottom + 1][k]);
        result[k] = @intFromFloat(std.math.lerp(std.math.lerp(a, b, fx), std.math.lerp(c, d, fx), fz));
    }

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

                b.putAt(.kd_walk, vec(wx, terrain.height(wx, wz) - 0.12, wz), if (along_x) 0 else std.math.pi / 2.0, 1);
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
        .{ .x = -68, .z = -60, .turn = 3.0, .parts = &snag },
    };

    for (spots) |sp| group(b, sp.x, sp.z, sp.turn, sp.parts);
}

fn outland(b: *Builder) void {
    const spots = [_]struct { x: f32, z: f32, turn: f32, parts: []const Part }{
        .{ .x = 58, .z = 64, .turn = 0.9, .parts = &stand },
        .{ .x = 66, .z = 44, .turn = 2.6, .parts = &pears },
        .{ .x = 64, .z = 14, .turn = 1.8, .parts = &split },
        .{ .x = 62, .z = -58, .turn = 3.3, .parts = &stand },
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
        .{ 2.35, 14.6, 0, 1.1 },
        .{ 3.05, 13.8, 2, 1.05 },
        .{ 3.3, 16.4, 0, 0.8 },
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
