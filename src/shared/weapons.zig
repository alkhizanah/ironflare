const std = @import("std");

pub const Class = enum { pistol, smg, rifle, dmr, sniper, shotgun, lmg, launcher, special, melee };

pub const Fire = enum { hitscan, rocket, grenade, melee };

pub const Mag = enum { none, box, curved, drum, tube, belt };

pub const Optic = enum { iron, dot, holo, scope2, scope4, scope8, scope12 };

pub const Look = struct {
    body: f32,
    height: f32 = 0.03,
    barrel: f32,
    stock: f32 = 0,
    mag: Mag = .box,
    optic: Optic = .iron,
    guard: bool = false,
    irons: bool = false,
};

pub const Spec = struct {
    name: [:0]const u8,
    class: Class,
    fire: Fire = .hitscan,
    auto: bool = false,
    burst: u8 = 1,
    damage: f32,
    pellets: u8 = 1,
    interval: f32,
    mag: u16,
    reserve: u16,
    reload: f32,
    spread: f32,
    ads_spread: f32,
    ads_zoom: f32 = 2,
    ads_speed: f32 = 9,
    range: f32 = 250,
    recoil: f32,
    splash: f32 = 0,
    blast: f32 = 0,
    speed: f32 = 0,
    gravity: f32 = 0,
    knockback: f32 = 0,
    spinup: f32 = 0,
    pierce: u8 = 0,
    burn: f32 = 0,
    cooling: f32 = 0,
    quiet: bool = false,
    self_loading: bool = false,
    one_shot: bool = true,
    punch: f32 = 1,
    look: Look,

    pub fn reach(s: Spec) f32 {
        return s.look.body + s.look.barrel;
    }
};

pub const Rarity = enum(u8) { common, uncommon, rare, epic, legendary };

pub const rarity_names = [_][:0]const u8{ "Common", "Uncommon", "Rare", "Epic", "Legendary" };
pub const rarity_accent = [_]u8{ 0, 2, 3, 6, 5 };
pub const rarity_damage = [_]f32{ 1, 1.08, 1.16, 1.25, 1.35 };
pub const rarity_reload = [_]f32{ 1, 0.95, 0.9, 0.85, 0.8 };

pub fn gunDamage(s: Spec, rarity: Rarity, power: f32) f32 {
    return s.damage * rarity_damage[@backingInt(rarity)] * power;
}

pub fn bodyHit(s: Spec, base: f32, dist: f32) f32 {
    if (dist > s.range) return 0;

    const falloff: f32 = if (dist > s.range * 0.5) 0.7 else 1;

    return base * falloff;
}

pub const Zone = enum { legs, torso, head };

pub fn lethal(s: Spec, zone: Zone) bool {
    return zone == .head or (s.class == .sniper and s.one_shot and zone == .torso);
}

pub fn zoneHit(s: Spec, base: f32, dist: f32, zone: Zone, health: f32) f32 {
    const amount = bodyHit(s, base, dist);

    if (amount <= 0 or !lethal(s, zone)) return amount;

    return @max(amount, health);
}

fn blade(name: [:0]const u8, damage: f32, interval: f32, range: f32, knockback: f32, length: f32) Spec {
    return .{ .name = name, .class = .melee, .fire = .melee, .damage = damage, .interval = interval, .mag = 0, .reserve = 0, .reload = 0, .spread = 0, .ads_spread = 0, .ads_zoom = 1, .range = range, .recoil = 0, .knockback = knockback, .look = .{ .body = 0.1, .barrel = length - 0.1, .mag = .none } };
}

pub fn isMelee(s: Spec) bool {
    return s.fire == .melee;
}

pub fn boltAction(s: Spec) bool {
    return s.class == .sniper and !s.self_loading;
}

pub fn singleShot(s: Spec) bool {
    return s.class == .sniper and s.mag == 1;
}

fn hand(name: [:0]const u8, damage: f32, interval: f32, mag: u16, reload: f32, spread: f32, recoil: f32, look: Look) Spec {
    return .{ .name = name, .class = .pistol, .damage = damage, .interval = interval, .mag = mag, .reserve = mag * 6, .reload = reload, .spread = spread, .ads_spread = spread * 0.2, .recoil = recoil, .range = 120, .look = look };
}

fn smg(name: [:0]const u8, damage: f32, interval: f32, mag: u16, spread: f32, recoil: f32, look: Look) Spec {
    return .{ .name = name, .class = .smg, .auto = true, .damage = damage, .interval = interval, .mag = mag, .reserve = mag * 5, .reload = 1.6, .spread = spread, .ads_spread = spread * 0.45, .recoil = recoil, .range = 70, .look = look };
}

fn rifle(name: [:0]const u8, damage: f32, interval: f32, mag: u16, spread: f32, recoil: f32, look: Look) Spec {
    return .{ .name = name, .class = .rifle, .auto = true, .damage = damage, .interval = interval, .mag = mag, .reserve = mag * 5, .reload = 1.9, .spread = spread, .ads_spread = spread * 0.15, .ads_zoom = zoomFor(look.optic), .recoil = recoil, .look = look };
}

fn dmr(name: [:0]const u8, damage: f32, interval: f32, mag: u16, recoil: f32, look: Look) Spec {
    return .{ .name = name, .class = .dmr, .damage = damage, .interval = interval, .mag = mag, .reserve = mag * 4, .reload = 2.3, .spread = 0.03, .ads_spread = 0.001, .ads_zoom = zoomFor(look.optic), .recoil = recoil, .range = 400, .look = look };
}

fn sniper(name: [:0]const u8, damage: f32, interval: f32, mag: u16, reload: f32, recoil: f32, look: Look) Spec {
    return .{ .name = name, .class = .sniper, .damage = damage, .interval = interval, .mag = mag, .reserve = mag * 5, .reload = reload, .spread = 0.012, .ads_spread = 0, .ads_zoom = zoomFor(look.optic), .ads_speed = 10, .recoil = recoil, .range = 700, .look = look };
}

fn shotgun(name: [:0]const u8, pellets: u8, damage: f32, interval: f32, mag: u16, reload: f32, spread: f32, look: Look) Spec {
    return .{ .name = name, .class = .shotgun, .damage = damage, .pellets = pellets, .interval = interval, .mag = mag, .reserve = mag * 5, .reload = reload, .spread = spread, .ads_spread = spread * 0.7, .recoil = 0.045, .range = 40, .look = look };
}

fn lmg(name: [:0]const u8, damage: f32, interval: f32, mag: u16, reload: f32, spread: f32, look: Look) Spec {
    return .{ .name = name, .class = .lmg, .auto = true, .damage = damage, .interval = interval, .mag = mag, .reserve = mag * 3, .reload = reload, .spread = spread, .ads_spread = spread * 0.3, .ads_zoom = zoomFor(look.optic), .recoil = 0.006, .look = look };
}

fn special(s: Spec, comptime changes: anytype) Spec {
    var out = s;

    for (@typeInfo(@TypeOf(changes)).@"struct".field_names) |name| @field(out, name) = @field(changes, name);

    return out;
}

fn zoomFor(optic: Optic) f32 {
    return switch (optic) {
        .iron => 2,
        .dot => 2,
        .holo => 2,
        .scope2 => 2,
        .scope4 => 4,
        .scope8 => 7,
        .scope12 => 12,
    };
}

fn burst(s: Spec, shots: u8) Spec {
    var out = s;

    out.burst = shots;
    out.auto = false;

    return out;
}

pub const specs = outfit(&raw_specs);

const raw_specs = [_]Spec{
    hand("Nine", 20, 0.12, 17, 1.2, 0.014, 0.01, .{ .body = 0.1, .barrel = 0.03, .mag = .none, .optic = .dot }),
    hand("Hand Cannon", 55, 0.38, 7, 1.6, 0.016, 0.055, .{ .body = 0.12, .height = 0.034, .barrel = 0.06, .mag = .none }),

    smg("Buzz", 13, 0.06, 36, 0.03, 0.005, .{ .body = 0.12, .barrel = 0.08, .stock = 0.06 }),
    smg("Whip", 12, 0.045, 33, 0.036, 0.0045, .{ .body = 0.1, .barrel = 0.05, .stock = 0.07, .optic = .dot }),

    rifle("Liner", 19, 0.095, 30, 0.018, 0.007, .{ .body = 0.16, .barrel = 0.18, .stock = 0.12, .guard = true }),
    rifle("Brick", 25, 0.12, 30, 0.022, 0.011, .{ .body = 0.17, .height = 0.034, .barrel = 0.17, .stock = 0.14, .mag = .curved, .irons = true }),
    burst(rifle("Tri-Shot", 22, 0.3, 30, 0.014, 0.008, .{ .body = 0.16, .barrel = 0.2, .stock = 0.12, .guard = true, .optic = .dot }), 3),
    rifle("Scout Carbine", 20, 0.09, 30, 0.017, 0.0065, .{ .body = 0.14, .barrel = 0.14, .stock = 0.1, .optic = .holo }),
    rifle("Bruiser", 31, 0.14, 20, 0.016, 0.012, .{ .body = 0.18, .height = 0.036, .barrel = 0.22, .stock = 0.14, .guard = true, .optic = .scope2 }),

    dmr("Marksman", 45, 0.25, 10, 0.022, .{ .body = 0.18, .barrel = 0.26, .stock = 0.14, .optic = .scope4, .guard = true }),
    dmr("Tapper", 38, 0.2, 20, 0.018, .{ .body = 0.17, .barrel = 0.22, .stock = 0.13, .optic = .scope2 }),

    sniper("Longshot", 115, 1.2, 5, 2.5, 0.06, .{ .body = 0.2, .barrel = 0.4, .stock = 0.18, .optic = .scope8 }),

    shotgun("Scatter", 9, 11, 0.75, 6, 2.2, 0.085, .{ .body = 0.13, .barrel = 0.3, .stock = 0.12, .mag = .tube }),

    lmg("Chatter", 20, 0.085, 100, 4.2, 0.03, .{ .body = 0.22, .height = 0.04, .barrel = 0.24, .stock = 0.14, .mag = .belt }),
    blk: {
        var s = lmg("Spinner", 14, 0.04, 200, 5, 0.04, .{ .body = 0.2, .height = 0.05, .barrel = 0.3, .mag = .belt });

        s.spinup = 0.25;
        s.class = .special;

        break :blk s;
    },

    .{ .name = "Bazooka", .class = .launcher, .fire = .rocket, .damage = 95, .interval = 0.9, .mag = 1, .reserve = 12, .reload = 1.3, .spread = 0, .ads_spread = 0, .recoil = 0.065, .splash = 4, .speed = 125, .knockback = 13, .look = .{ .body = 0.36, .barrel = 0.06, .mag = .none } },

    blade("Scimitar", 52, 0.5, 2.8, 5, 0.95),
    blade("Machete", 38, 0.34, 2.3, 3, 0.66),

    .{ .name = "Edge", .class = .melee, .fire = .melee, .auto = true, .damage = 34, .interval = 0.3, .knockback = 2, .mag = 0, .reserve = 0, .reload = 0, .spread = 0, .ads_spread = 0, .ads_zoom = 1, .range = 2.4, .recoil = 0, .look = .{ .body = 0.1, .barrel = 0.15, .mag = .none } },

    blk: {
        var s = sniper("Farsight", 200, 0.6, 1, 1.8, 0.085, .{ .body = 0.21, .barrel = 0.44, .stock = 0.19, .optic = .scope12, .mag = .none });

        s.reserve = 20;
        s.spread = 0.016;
        s.ads_speed = 8;

        break :blk s;
    },

    hand("Wheelgun", 42, 0.3, 7, 2.1, 0.011, 0.032, .{ .body = 0.11, .barrel = 0.08, .mag = .none, .irons = true }),
    rifle("Relic", 27, 0.11, 30, 0.021, 0.0095, .{ .body = 0.17, .barrel = 0.2, .stock = 0.15, .mag = .curved, .irons = true }),
    sniper("Ranger", 98, 0.95, 6, 2.3, 0.05, .{ .body = 0.2, .barrel = 0.38, .stock = 0.17, .optic = .scope8 }),
    shotgun("Breacher", 8, 10, 0.4, 7, 2.5, 0.08, .{ .body = 0.14, .barrel = 0.28, .stock = 0.13, .mag = .tube }),

    special(rifle("Prism", 20, 0.1, 36, 0.011, 0.0035, .{ .body = 0.17, .barrel = 0.2, .stock = 0.14, .optic = .holo, .irons = true }), .{ .reload = 2.1 }),
    special(smg("Needle", 10, 0.05, 50, 0.014, 0.002, .{ .body = 0.12, .barrel = 0.1, .stock = 0.08, .optic = .holo, .irons = true }), .{ .reload = 1.8, .range = 80 }),
    special(dmr("Coil", 62, 0.8, 8, 0.03, .{ .body = 0.18, .barrel = 0.26, .stock = 0.14, .optic = .scope4, .irons = true }), .{ .reload = 2.4, .punch = 1.45, .pierce = 2, .splash = 3.8, .blast = 70, .knockback = 9 }),
    special(shotgun("Quartet", 4, 24, 0.6, 8, 2.4, 0.045, .{ .body = 0.16, .barrel = 0.28, .stock = 0.14, .optic = .holo, .irons = true }), .{ .range = 55, .splash = 3.4, .blast = 55, .knockback = 8 }),
    burst(rifle("Redline", 24, 0.36, 27, 0.012, 0.007, .{ .body = 0.17, .barrel = 0.24, .stock = 0.14, .optic = .scope2, .irons = true }), 3),
    special(sniper("Lancet", 78, 0.6, 8, 2.4, 0.034, .{ .body = 0.2, .barrel = 0.4, .stock = 0.18, .optic = .scope8, .irons = true }), .{ .self_loading = true, .splash = 3.2, .blast = 50, .knockback = 7 }),
    special(lmg("Twinrail", 13, 0.05, 120, 4.2, 0.022, .{ .body = 0.22, .height = 0.04, .barrel = 0.3, .stock = 0.1, .mag = .box, .optic = .scope2, .irons = true }), .{ .recoil = 0.003, .range = 120, .spinup = 0.25 }),
    special(hand("Spark", 26, 0.17, 14, 1.3, 0.014, 0.014, .{ .body = 0.12, .height = 0.034, .barrel = 0.05, .mag = .none, .irons = true }), .{ .range = 90 }),
    special(smg("Scorch", 9, 0.05, 80, 0.028, 0.0015, .{ .body = 0.18, .barrel = 0.18, .stock = 0.14, .mag = .drum, .optic = .holo, .irons = true }), .{ .reload = 2.4, .range = 22, .burn = 24, .cooling = 30 }),
    special(smg("Murmur", 14, 0.07, 30, 0.022, 0.0035, .{ .body = 0.13, .barrel = 0.14, .stock = 0.05, .mag = .drum, .irons = true }), .{ .reload = 1.8, .range = 60, .quiet = true }),
    special(sniper("Zenith", 130, 1.7, 4, 2.6, 0.05, .{ .body = 0.2, .barrel = 0.42, .stock = 0.18, .optic = .scope8, .irons = true }), .{ .self_loading = true, .splash = 5.2, .blast = 115, .knockback = 13 }),
    special(sniper("Harrow", 75, 0.95, 6, 2.7, 0.045, .{ .body = 0.2, .barrel = 0.42, .stock = 0.18, .optic = .scope8, .mag = .none, .irons = true }), .{ .self_loading = true, .splash = 4.4, .blast = 45, .knockback = 11, .one_shot = false }),
};

pub const count = specs.len;

pub const longest = blk: {
    var far: f32 = 0;

    for (specs) |s| far = @max(far, s.range);

    break :blk far;
};

const first_scifi = indexOf("Prism");

pub fn scifi(gun: usize) bool {
    return gun >= first_scifi and gun < count;
}

fn rank(o: Optic) u8 {
    return @backingInt(o);
}

pub fn magnified(o: Optic) bool {
    return rank(o) >= rank(.scope2);
}

pub fn spreadFor(s: Spec, ads: f32, moving: f32, grounded: bool) f32 {
    const airborne: f32 = if (grounded) 0 else 0.02;

    return s.spread + (s.ads_spread - s.spread) * ads + (moving * 0.015 + airborne) * (1 - ads);
}

const hitch: f32 = 0.05;

pub const burn_time: f32 = 1.6;
pub const burn_step: f32 = 0.2;
pub const cooling_delay: f32 = 0.7;

pub fn canReload(full: u16, rounds: u16) bool {
    return full > 0 and rounds < full;
}

pub fn reloaded(full: u16) u16 {
    return full;
}

pub fn cool(left: f32, dt: f32) f32 {
    if (left <= 0) return 0;

    const next = left - dt;

    return if (next < 0 and dt > hitch) 0 else next;
}

pub fn rearm(left: f32, interval: f32) f32 {
    return interval + @min(left, 0);
}

const sight_zoom: f32 = 1.31;

fn defaultOptic(s: Spec) ?Optic {
    const o = s.look.optic;

    return switch (s.class) {
        .pistol => if (o == .iron) .dot else null,
        .smg => if (o == .iron) .holo else null,
        .rifle => if (o == .iron) .scope2 else null,
        .dmr => if (rank(o) < rank(.scope4)) .scope4 else null,
        .sniper => if (rank(o) < rank(.scope8)) .scope8 else null,
        .shotgun => if (o == .iron or o == .dot) .holo else null,
        .lmg => if (rank(o) < rank(.scope2)) .scope2 else null,
        .launcher, .special => if (o == .iron) .holo else null,
        else => null,
    };
}

fn outfit(comptime raw: []const Spec) [raw.len]Spec {
    var out: [raw.len]Spec = raw[0..raw.len].*;

    var laser = false;

    for (&out) |*s| {
        laser = laser or std_eql(s.name, "Prism");

        if (laser) s.recoil = 0;
    }

    for (&out) |*s| {
        if (defaultOptic(s.*)) |o| {
            s.look.optic = o;
            s.ads_zoom = @max(s.ads_zoom, zoomFor(o));
        }

        if (!magnified(s.look.optic) and s.ads_zoom >= 2) s.ads_zoom *= sight_zoom / 2.0;
    }

    return out;
}

pub fn indexOf(comptime name: []const u8) u8 {
    for (specs, 0..) |s, i| {
        if (std_eql(s.name, name)) return @intCast(i);
    }

    @compileError("unknown weapon " ++ name);
}

fn std_eql(a: []const u8, b: []const u8) bool {
    if (a.len != b.len) return false;

    for (a, b) |x, y| {
        if (x != y) return false;
    }

    return true;
}

pub const knife = indexOf("Edge");

pub const sniper_only_gun = indexOf("Longshot");

pub const swords = [_]u8{ indexOf("Scimitar"), indexOf("Machete") };

pub const grenade = Spec{
    .name = "Grenade",
    .class = .launcher,
    .fire = .grenade,
    .damage = 110,
    .interval = 0.8,
    .mag = 3,
    .reserve = 0,
    .reload = 0,
    .spread = 0,
    .ads_spread = 0,
    .recoil = 0,
    .splash = 5,
    .speed = 16,
    .gravity = 18,
    .knockback = 11,
    .look = .{ .body = 0, .barrel = 0 },
};

pub const bot_blast = 0.4;

pub fn splashFalloff(distance: f32, radius: f32) f32 {
    if (distance >= radius) return 0;

    return 1 - (distance / radius) * 0.7;
}

const sniper_test_health = [_]f32{ 70, 100, 135 };

test "every sniper but the Harrow kills a full health target with one torso hit, and all do with a head hit" {
    var found: usize = 0;

    for (specs) |s| {
        if (s.class != .sniper) continue;

        found += 1;

        for ([_]f32{ 0.5, 10, s.range * 0.5, s.range * 0.5 + 1, s.range }) |dist| {
            for (sniper_test_health) |health| {
                for ([_]Rarity{ .common, .legendary }) |rarity| {
                    const base = gunDamage(s, rarity, 1);

                    if (s.one_shot) try std.testing.expect(zoneHit(s, base, dist, .torso, health) >= health) else try std.testing.expectEqual(bodyHit(s, base, dist), zoneHit(s, base, dist, .torso, health));
                    try std.testing.expect(zoneHit(s, base, dist, .head, health) >= health);
                    try std.testing.expectEqual(bodyHit(s, base, dist), zoneHit(s, base, dist, .legs, health));
                }
            }
        }

        try std.testing.expectEqual(@as(f32, 0), zoneHit(s, gunDamage(s, .common, 1), s.range + 1, .torso, 100));
    }

    try std.testing.expect(found >= 3);
}

test "a sniper leg hit keeps its plain falloff damage" {
    const ranger = specs[comptime indexOf("Ranger")];

    try std.testing.expectEqual(@as(f32, 98), zoneHit(ranger, gunDamage(ranger, .common, 1), 100, .legs, 100));
    try std.testing.expectApproxEqAbs(@as(f32, 68.6), zoneHit(ranger, gunDamage(ranger, .common, 1), 600, .legs, 100), 0.01);
}

test "non snipers keep their body damage and only headshots kill outright" {
    for (specs) |s| {
        if (s.class == .sniper) continue;

        for ([_]f32{ 1, s.range * 0.5 + 1, s.range }) |dist| {
            const base = gunDamage(s, .common, 1);

            try std.testing.expectEqual(bodyHit(s, base, dist), zoneHit(s, base, dist, .torso, 1000));
            try std.testing.expectEqual(bodyHit(s, base, dist), zoneHit(s, base, dist, .legs, 1000));

            if (bodyHit(s, base, dist) > 0) try std.testing.expectEqual(@as(f32, 1000), zoneHit(s, base, dist, .head, 1000));
        }

        try std.testing.expect(!lethal(s, .torso));
        try std.testing.expect(!lethal(s, .legs));
    }
}

test "heavy lasers blow up where they land and light ones do not" {
    var heavy: usize = 0;

    for (specs[first_scifi..]) |s| {
        try std.testing.expect((s.splash > 0) == (s.blast > 0));

        if (s.splash > 0) heavy += 1;
    }

    try std.testing.expectEqual(@as(usize, 5), heavy);
    try std.testing.expect(specs[comptime indexOf("Zenith")].blast * splashFalloff(2, 5.2) > 80);
}

test "a magazine empties and reloads forever whatever the old reserve was" {
    for (specs) |s| {
        if (s.mag == 0) continue;

        var rounds = s.mag;
        var reloads: u32 = 0;
        var shots: u32 = 0;

        while (reloads < 100) {
            if (rounds == 0) {
                try std.testing.expect(canReload(s.mag, rounds));

                rounds = reloaded(s.mag);
                reloads += 1;

                try std.testing.expectEqual(s.mag, rounds);

                continue;
            }

            rounds -= 1;
            shots += 1;
        }

        try std.testing.expectEqual(@as(u32, 100) * s.mag, shots);
        try std.testing.expect(!canReload(s.mag, s.mag));
    }
}

test "energy guns have no recoil and bullet guns keep theirs" {
    for (specs, 0..) |s, i| {
        if (scifi(i)) try std.testing.expectEqual(@as(f32, 0), s.recoil);
    }

    try std.testing.expect(specs[comptime indexOf("Liner")].recoil > 0);
}
