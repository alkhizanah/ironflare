const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const settings = @import("settings.zig");
const raceside = @import("raceside.zig");
const roadside = @import("forest_roadside.zig");

const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const dress = shared.maps.forest_race.dress;
const Route = shared.maps.api.Route;

const cell: f32 = 12;
const span = 128;
const edge: f32 = 8.6;

const Taken = struct { x: f32, z: f32, r: f32, next: u32 };

var list: std.ArrayList(world.Placement) = .empty;

pub fn extra() []const world.Placement {
    return list.items;
}

pub fn prepare() void {
    list.clearRetainingCapacity();
    spring_count = 0;
    glade_count = 0;

    if (assets.mobile or terrain.current != .forest_race or settings.map_detail == 0) return;

    for ([_][*:0]const u8{ "DF_GROUNDGEN", "DF_LITFILE", "DF_LIGHTBAKE", "DF_PROBEBAKE", "DF_PHONEMODELS", "DF_NOWOODS" }) |name| {
        if (std.c.getenv(name) != null) return;
    }

    const def = shared.maps.current() orelse return;
    const route = def.route orelse return;
    const gpa = std.heap.page_allocator;
    const heads = gpa.create([span * span]u32) catch return;

    defer gpa.destroy(heads);

    heads.* = @splat(0);

    var p: Planter = .{ .route = route, .half = def.half, .water = def.floor_y, .heads = heads };

    defer p.taken.deinit(gpa);

    p.survey();
    if (raceside.rich()) {
        p.crown();
        p.ledges();
    }
    p.glades();
    p.giants();
    p.slopes();
    p.walk();
    p.nursery();
    p.masonry(908, 990);
    p.streamside();
    std.log.info("racewoods: {d} extra plants", .{list.items.len});
}

var springs: [24][2]f32 = undefined;
var spring_count: usize = 0;
var glades_at: [320][3]f32 = undefined;
var glade_count: usize = 0;

fn hollow(x: f32, z: f32, r: f32) void {
    if (glade_count == glades_at.len) return;

    glades_at[glade_count] = .{ x, z, r };
    glade_count += 1;
}

const Grove = struct { from: f32, to: f32, side: f32 };

const groves = [_]Grove{
    .{ .from = 66, .to = 194, .side = 1 },
    .{ .from = 58, .to = 150, .side = -1 },
    .{ .from = 616, .to = 872, .side = 1 },
    .{ .from = 660, .to = 880, .side = -1 },
    .{ .from = 1004, .to = 1132, .side = 1 },
    .{ .from = 1010, .to = 1100, .side = -1 },
    .{ .from = 1690, .to = 1752, .side = 1 },
    .{ .from = 1700, .to = 1842, .side = -1 },
    .{ .from = 1880, .to = 2004, .side = 1 },
    .{ .from = 2100, .to = 2204, .side = 1 },
    .{ .from = 2112, .to = 2200, .side = -1 },
    .{ .from = 2508, .to = 2566, .side = 1 },
    .{ .from = 2452, .to = 2560, .side = -1 },
    .{ .from = 2742, .to = 2884, .side = 1 },
    .{ .from = 2930, .to = 3026, .side = 1 },
    .{ .from = 3250, .to = 3460, .side = 1 },
    .{ .from = 3320, .to = 3440, .side = -1 },
};

pub fn shaded(place: f32, side: f32) bool {
    if (glade_count == 0) return false;

    for (groves) |g| {
        if (g.side == side and place > g.from and place < g.to) return true;
    }

    return false;
}

pub fn cleared(pl: world.Placement) bool {
    if (spring_count == 0) return false;

    if (pl.pos.y > terrain.height(pl.pos.x, pl.pos.z) + 3) return false;

    const file = std.mem.sliceTo(props.info(pl.kind).file, 0);
    const wide: f32 = if (std.mem.eql(u8, file, "forest_race_road/stand.glb")) 5 else 0;

    if (props.info(pl.kind).group == .tree or wide > 0) {
        for (glades_at[0..glade_count]) |g| {
            const dx = pl.pos.x - g[0];
            const dz = pl.pos.z - g[1];

            if (dx * dx + dz * dz < (g[2] + wide) * (g[2] + wide)) return true;
        }
    }

    const room: f32 = if (std.mem.eql(u8, file, "forest_race_road/stand.glb")) 11 else if (std.mem.eql(u8, file, "forest_race_road/wall.glb")) 8.5 else 5.2;

    for (springs[0..spring_count]) |s| {
        const dx = pl.pos.x - s[0];
        const dz = pl.pos.z - s[1];

        if (dx * dx + dz * dz < room * room) return true;
    }

    return false;
}

const Planter = struct {
    route: *const Route,
    half: f32,
    water: f32,
    heads: *[span * span]u32,
    taken: std.ArrayList(Taken) = .empty,
    kinds: [4]?props.Kind = @splat(null),
    course: ?props.Kind = null,
    tower: ?props.Kind = null,
    dice: u32 = 0x5bd1_e995,

    const fir = 0;
    const scotch = 1;
    const stand = 2;
    const scrub = 3;

    fn roll(p: *Planter) f32 {
        p.dice ^= p.dice << 13;
        p.dice ^= p.dice >> 17;
        p.dice ^= p.dice << 5;

        return @as(f32, @floatFromInt(p.dice & 0xffff)) / 65535;
    }

    fn range(p: *Planter, lo: f32, hi: f32) f32 {
        return lo + (hi - lo) * p.roll();
    }

    fn at(v: f32) usize {
        return @intFromFloat(std.math.clamp(v / cell + span / 2, 0, span - 1));
    }

    fn take(p: *Planter, x: f32, z: f32, r: f32) void {
        const head = &p.heads[at(z) * span + at(x)];

        p.taken.append(std.heap.page_allocator, .{ .x = x, .z = z, .r = r, .next = head.* }) catch return;
        head.* = @intCast(p.taken.items.len);
    }

    fn roomy(p: *const Planter, x: f32, z: f32, r: f32) bool {
        const cx = at(x);
        const cz = at(z);

        for (cz -| 2..@min(cz + 3, span)) |j| {
            for (cx -| 2..@min(cx + 3, span)) |i| {
                var k = p.heads[j * span + i];

                while (k != 0) {
                    const t = p.taken.items[k - 1];
                    const dx = t.x - x;
                    const dz = t.z - z;
                    const room = t.r + r;

                    if (dx * dx + dz * dz < room * room) return false;

                    k = t.next;
                }
            }
        }

        return true;
    }

    fn survey(p: *Planter) void {
        const names = [_][]const u8{ "forest_race_road/fir.glb", "forest_race_road/scotch.glb", "forest_race_road/stand.glb", "forest_race_road/scrub.glb" };

        for ([_][]const world.Placement{ world.placements, world.scenery }) |group| {
            for (group) |pl| {
                const info = props.info(pl.kind);
                const file = std.mem.sliceTo(info.file, 0);
                if (std.mem.eql(u8, file, "forest_race_road/wall.glb")) p.course = pl.kind;
                if (std.mem.eql(u8, file, "forest/lookout.glb")) p.tower = pl.kind;

                const known: ?usize = for (names, 0..) |name, i| {
                    if (std.mem.eql(u8, file, name)) break i;
                } else null;

                if (known) |k| {
                    p.kinds[k] = pl.kind;

                    if (k != scrub) p.take(pl.pos.x, pl.pos.z, if (k == stand) 4.6 * pl.scale else 1.5);
                } else {
                    p.take(pl.pos.x, pl.pos.z, 1.5 + 0.5 * pl.scale * @max(info.max[0] - info.min[0], info.max[2] - info.min[2]));
                }
            }
        }
    }

    fn put(p: *Planter, k: usize, x: f32, z: f32, scale: f32) void {
        const kind = p.kinds[k] orelse return;
        const yaw = p.range(0, std.math.tau);
        const root = dress.rootY(x, z, p.half, if (k == scrub) 0.36 else 1);
        const slope = 1 - terrain.normal(x, z).y;
        const drop = if (k == stand) dress.footing(root, x, z, yaw, scale) else 0;

        if (drop > 4.5 * scale) return;

        const sink = if (k == stand) 0.25 + 3.4 * scale * @sqrt(slope) else if (k == scrub) 0.05 + slope * 1.3 * scale else 0.1;

        list.append(std.heap.page_allocator, .{ .kind = kind, .pos = .{ .x = x, .y = root - @max(sink, drop), .z = z }, .yaw = yaw, .scale = scale }) catch return;
    }

    fn usable(p: *const Planter, x: f32, z: f32, gap: f32, steep: f32) bool {
        if (@abs(x) > p.half - 6 or @abs(z) > p.half - 6) return false;
        if (terrain.roadDistance(x, z) < 7 + gap) return false;

        return terrain.height(x, z) > p.water + 0.8 and terrain.normal(x, z).y > steep;
    }

    fn sighted(p: *const Planter, i: usize, x: f32, z: f32, room: f32) bool {
        const samples = p.route.samples;
        const n = samples.len;
        const reach = 46;

        for (0..reach) |back| {
            const a = samples[(i + n - back) % n];
            const c = samples[(i + n - back + reach) % n];
            const dx = c.x - a.x;
            const dz = c.z - a.z;
            const k = std.math.clamp(((x - a.x) * dx + (z - a.z) * dz) / @max(dx * dx + dz * dz, 1), 0, 1);
            const ox = a.x + dx * k - x;
            const oz = a.z + dz * k - z;

            if (ox * ox + oz * oz < room * room) return false;
        }

        return true;
    }

    fn cover(place: f32, side: f32, gap: f32) f32 {
        if (side > 0 and place > 1340 and place < 1476 and gap < 74) return 0;
        if (side < 0 and place > 3196 and place < 3312) return if (gap > 18) 0.75 else 0;
        if (side < 0 and place > 2735 and place < 3275) return 0;
        if (side < 0 and place > 1222 and place < 1350 and gap < 62) return 0.05;
        if (side < 0 and place > 905 and place < 992 and gap < 12) return 0;
        if (place > 200 and place < 396) return if (gap < 15) 0 else 0.85;
        if (place > 2214 and place < 2384) return if (gap < 20) 0 else 0.6;
        if (side < 0 and place > 1845 and place < 2050) return if (gap > 26) 0.24 else 0.10;
        if (side > 0 and place > 1470 and place < 1720) return if (gap < 30) 0.72 else 0.34 * terrain.smooth(104, 40, gap);

        return 0.94;
    }

    fn beside(p: *const Planter, place: f32, off: f32) [2]f32 {
        const samples = p.route.samples;
        const n = samples.len;
        const i = @as(usize, @intFromFloat(place / p.route.spacing)) % n;
        const a = samples[(i + n - 1) % n];
        const c = samples[(i + 1) % n];
        const run = @max(@sqrt((c.x - a.x) * (c.x - a.x) + (c.z - a.z) * (c.z - a.z)), 0.01);

        return .{ samples[i].x + (c.z - a.z) / run * off, samples[i].z - (c.x - a.x) / run * off };
    }

    fn crown(p: *Planter) void {
        for (0..roadside.cragCount()) |k| {
            const seat = roadside.cragSeat(p.route, k);
            const c = seat.crag;
            const wide = @max(c.rx, c.rz);

            hollow(seat.mid.x, seat.mid.z, wide * 0.92);
            p.take(seat.mid.x, seat.mid.z, wide * 1.02);

            if (c.lookout) {
                const top = roadside.cragTop(seat);

                if (p.tower) |kind| list.append(std.heap.page_allocator, .{ .kind = kind, .pos = .{ .x = seat.mid.x, .y = top - 0.1, .z = seat.mid.z }, .yaw = 0.6, .scale = 1.25 }) catch return;
            }

            for (0..c.firs) |i| {
                const kind = p.kinds[if (i % 3 == 2) scotch else fir] orelse continue;
                const perch = roadside.cragPerch(seat, i) orelse continue;

                list.append(std.heap.page_allocator, .{ .kind = kind, .pos = .{ .x = perch.x, .y = perch.y, .z = perch.z }, .yaw = p.range(0, std.math.tau), .scale = p.range(0.30, 0.52) }) catch return;
            }
        }
    }

    fn ledges(p: *Planter) void {
        var spots: [160]shared.math.Vec3 = undefined;

        for (roadside.ledges(p.route, &spots), 0..) |spot, i| {
            const kind = p.kinds[if (i % 3 == 1) scotch else fir] orelse continue;

            list.append(std.heap.page_allocator, .{ .kind = kind, .pos = .{ .x = spot.x, .y = spot.y, .z = spot.z }, .yaw = p.range(0, std.math.tau), .scale = p.range(0.12, 0.30) }) catch return;
        }
    }

    fn glades(p: *Planter) void {
        var place: f32 = 1344;

        while (place < 1474) : (place += 11) {
            for ([_][2]f32{ .{ 13, 7 }, .{ 27, 9 }, .{ 44, 11 }, .{ 63, 11 } }) |row| {
                const at_row = p.beside(place, row[0]);

                hollow(at_row[0], at_row[1], row[1]);
            }
        }

        for ([_][3]f32{
            .{ 124, 56, 21 },   .{ 166, 76, 31 },
            .{ 550, -62, 24 },  .{ 754, -59, 23 },
            .{ 790, -78, 34 },  .{ 912, 65, 27 },
            .{ 1554, -59, 20 }, .{ 2134, 58, 23 },
            .{ 2172, 77, 31 },  .{ 2584, 65, 29 },
            .{ 2626, 82, 36 },  .{ 3280, -65, 25 },
        }) |gap| {
            const center = p.beside(gap[0], gap[1]);

            hollow(center[0], center[1], gap[2]);
        }
    }

    fn slopes(p: *Planter) void {
        for ([_][3]f32{ .{ 1176, 1336, -1 }, .{ 1346, 1478, -1 }, .{ 1700, 1860, 1 } }) |bank| {
            var place = bank[0];

            while (place < bank[1]) : (place += p.range(5, 9)) {
                for ([_]f32{ 24, 38, 54, 74 }) |row| {
                    const gap = row + p.range(-5, 5);
                    const foot = p.beside(place + p.range(-4, 4), bank[2] * gap);

                    if (p.roll() < 0.30 or !p.usable(foot[0], foot[1], 9, 0.4) or !p.roomy(foot[0], foot[1], 1.6)) continue;

                    p.put(fir, foot[0], foot[1], p.range(0.55, 1.05));
                    p.take(foot[0], foot[1], 2.4);
                }
            }
        }
    }

    fn nursery(p: *Planter) void {
        const lap = @as(f32, @floatFromInt(p.route.samples.len)) * p.route.spacing;
        var place: f32 = 70;

        while (place < lap - 40) : (place += p.range(5, 9)) {
            for ([_]f32{ -1, 1 }) |side| {
                const gap = p.range(3.4, 24);
                const foot = p.beside(place, side * (edge + gap));

                if (terrain.fbm(foot[0] * 0.07 + 5, foot[1] * 0.07 - 11) < 0.44) continue;
                if (!p.usable(foot[0], foot[1], gap - 1, 0.52) or !p.roomy(foot[0], foot[1], 0.8)) continue;

                p.put(fir, foot[0], foot[1], p.range(0.13, 0.30));
                p.take(foot[0], foot[1], 0.7);
            }
        }
    }

    fn giants(p: *Planter) void {
        for (groves) |g| {
            var place = g.from + 4 * p.roll();
            var run: u32 = 0;

            while (place < g.to) {
                const gap = p.range(3.3, 5.4) + 2.6 * p.roll() * p.roll();
                const foot = p.beside(place, g.side * (edge + gap));
                const pole = g.side > 0 and @abs(@mod(place + 23, 46) - 23) < 4.5;

                if (!pole and p.usable(foot[0], foot[1], gap - 1, 0.5) and p.roomy(foot[0], foot[1], 1.1)) {
                    p.put(scotch, foot[0], foot[1], p.range(1.50, 1.95));
                    p.take(foot[0], foot[1], 2.2);
                    run += 1;
                }

                place += if (run >= 3) p.range(20, 30) else p.range(6.5, 12);
                if (run >= 3) run = 0;
            }
        }
    }

    fn streamside(p: *Planter) void {
        var place: f32 = 3206;

        while (place < 3306) : (place += 5) {
            const c = raceside.creek(place) orelse continue;

            if (spring_count < springs.len) {
                springs[spring_count] = p.beside(place, -c.off);
                spring_count += 1;
            }

            for ([_]f32{ 1, 1, -1 }) |far| {
                const size = 0.55 + 0.75 * p.roll();
                const foot = p.beside(place + p.range(-2, 2), -(c.off + far * (c.half + 0.6 + 1.3 * size + 2.5 * p.roll())));

                if (p.roll() < 0.72 and p.usable(foot[0], foot[1], 1.9 + 0.8 * size, 0.7)) p.put(scrub, foot[0], foot[1], size);
            }
        }
    }

    fn masonry(p: *Planter, from: f32, to: f32) void {
        const kind = p.course orelse return;
        const samples = p.route.samples;
        const n = samples.len;
        const off = -(edge + 3.3);
        var i: usize = @intFromFloat(from / p.route.spacing);
        const last: usize = @intFromFloat(to / p.route.spacing);

        while (i < last) : (i += 3) {
            var ends: [2][2]f32 = undefined;

            for (&ends, [2]usize{ i, i + 3 }) |*end, k| {
                const a = samples[(k + n - 1) % n];
                const c = samples[(k + 1) % n];
                const s = samples[k % n];
                const run = @max(@sqrt((c.x - a.x) * (c.x - a.x) + (c.z - a.z) * (c.z - a.z)), 0.01);

                end.* = .{ s.x + (c.z - a.z) / run * off, s.z - (c.x - a.x) / run * off };
            }

            const y = @min(terrain.height(ends[0][0], ends[0][1]), terrain.height(ends[1][0], ends[1][1]));

            list.append(std.heap.page_allocator, .{ .kind = kind, .pos = .{ .x = (ends[0][0] + ends[1][0]) / 2, .y = y - 0.02, .z = (ends[0][1] + ends[1][1]) / 2 }, .yaw = std.math.atan2(-(ends[1][1] - ends[0][1]), ends[1][0] - ends[0][0]), .scale = 1.1 }) catch return;
        }
    }

    fn walk(p: *Planter) void {
        const samples = p.route.samples;
        const n = samples.len;

        for (samples, 0..) |sample, i| {
            const before = samples[(i + n - 1) % n];
            const after = samples[(i + 1) % n];
            const run = shared.math.Vec3{ .x = after.x - before.x, .y = 0, .z = after.z - before.z };
            const along = run.normalize();
            const place = @as(f32, @floatFromInt(i)) * p.route.spacing;
            const town = sample.zone == .town;
            const yard = sample.zone == .yard;

            for ([_]f32{ -1, 1 }) |side| {
                const sun = shared.maps.forest_race.noon_sun;
                const sunny = side * (along.z * sun.x - along.x * sun.z) > 0.2;
                const pole = side > 0 and @abs(@mod(place + 23, 46) - 23) < 3.2;

                for ([_]Row{
                    .{ .near = 3.6, .far = 8.5, .chance = 0.16 },
                    .{ .near = 8.5, .far = 20, .chance = 0.26 },
                    .{ .near = 14, .far = 34, .chance = 0.24, .group = true },
                    .{ .near = 34, .far = 66, .chance = 0.26, .group = true },
                    .{ .near = 66, .far = 112, .chance = 0.20, .group = true },
                }) |row| {
                    const luck = p.roll();
                    const gap = p.range(row.near, row.far);
                    const drift = p.range(-1, 1);
                    const big = p.roll();
                    const pick = p.roll();
                    const thin: f32 = if (sunny and gap < 16) 0.6 else 1;

                    if (luck > row.chance * thin * cover(place, side, gap)) continue;
                    if (town and gap < 52 or yard and gap < 15 or pole and gap < 10) continue;

                    const off = side * (edge + gap);
                    const x = sample.x + along.z * off + along.x * drift;
                    const z = sample.z - along.x * off + along.z * drift;

                    if (terrain.fbm(x * 0.031 + 3, z * 0.033 - 9) < 0.33) continue;

                    if (row.group) {
                        const scale = 0.72 + 0.38 * big;

                        if (!p.usable(x, z, gap - 3, 0.55) or !p.roomy(x, z, 3.6 * scale) or !p.sighted(i, x, z, 11 * scale)) continue;

                        p.put(stand, x, z, scale);
                        p.take(x, z, 4.6 * scale);
                    } else {
                        const young = pick < 0.34;
                        const scale = if (young) 0.24 + 0.24 * big else 0.62 + 0.50 * big;

                        if (!p.usable(x, z, gap - 0.8, 0.52) or !p.roomy(x, z, if (young) 0.9 else 1.6) or !p.sighted(i, x, z, 6.4 * scale + 1)) continue;

                        p.put(if (young or pick < 0.72) fir else scotch, x, z, scale);
                        p.take(x, z, if (young) 0.8 else 1.5);
                    }
                }

                for (0..2) |k| {
                    const luck = p.roll();
                    const deep = p.roll();
                    const big = p.roll();
                    const drift = p.range(-1, 1);
                    const size = 0.8 + 1.15 * big * big;
                    const gap = if (k == 0) 1.9 + 1.67 * size + 3 * deep else 6 + 26 * deep;
                    const off = side * (edge + gap);
                    const x = sample.x + along.z * off + along.x * drift;
                    const z = sample.z - along.x * off + along.z * drift;
                    const patch = terrain.fbm(x * 0.058 - 31, z * 0.055 + 17);
                    const wild = @max(cover(place, side, gap), if (place > 1400 and place < 2214) @as(f32, 0.75) else 0);

                    if (luck > (if (k == 0) @as(f32, 0.34) else 0.30) * wild * terrain.smooth(0.34, 0.56, patch)) continue;
                    if (town or yard and gap < 15 or pole and gap < 9) continue;
                    if (!p.usable(x, z, 1.64 + 1.67 * size, 0.55)) continue;

                    p.put(scrub, x, z, size);
                }
            }
        }
    }
};

const Row = struct { near: f32, far: f32, chance: f32, group: bool = false };
