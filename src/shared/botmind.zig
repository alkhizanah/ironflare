const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const movement = @import("movement.zig");
const weapons = @import("weapons.zig");
const terrain = @import("terrain.zig");
const net = @import("net.zig");
const nav = @import("nav.zig");
const Vec3 = math.Vec3;

pub const none = net.none;
pub const slots = net.max_slots;
pub const think_s: f32 = 0.2;
pub const sight: f32 = 75;
pub const hearing: f32 = 55;
pub const rays_per_look: u8 = 4;
pub const loud_s: f32 = 0.7;
pub const track_s: f32 = 1.5;
pub var retreats = true;

const forget_s: f32 = 7;
const chase_s: f32 = 4;
const flicker_s: f32 = 0.35;
const beside_mate: f32 = 9;
const beside_hub: f32 = 5.5;
const commit_s: f32 = 1.4;
const close_s: f32 = 8;
const warm_s: f32 = 1.3;
pub const scope_s: f32 = 0.7;
const legs_top: f32 = 0.75;
const torso_top: f32 = 1.48;
const warm_loose: f32 = 0.45;
const lag_stiffness: f32 = 18;
const lag_limit: f32 = 1.5;
const safe_drop: f32 = 9;
const cover_probes = [_]struct { turn: f32, reach: f32 }{
    .{ .turn = 0, .reach = 7 },
    .{ .turn = 0.8, .reach = 6 },
    .{ .turn = -0.8, .reach = 6 },
    .{ .turn = 1.5, .reach = 8 },
    .{ .turn = -1.5, .reach = 8 },
    .{ .turn = 0.35, .reach = 11 },
    .{ .turn = -0.35, .reach = 11 },
    .{ .turn = 2.3, .reach = 5 },
    .{ .turn = -2.3, .reach = 5 },
};

pub const Trait = enum(u8) { aggressive, balanced, careful };

pub const Persona = struct {
    trait: Trait,
    retreat_hp: f32,
    resume_hp: f32,
    reach: f32,
    crowd: u8,
    reload_at: f32,
    hop: f32,
    push: f32,
    patience: f32 = 1,
    rotate: f32 = 0.5,
    tracking: f32 = 1,
    react: f32 = 1,
};

pub fn persona(slot: usize) Persona {
    const trait: Trait = @fromBackingInt(@intCast((slot * 5 + 1) % 3));
    var mix = std.Random.SplitMix64.init(@as(u64, slot) *% 0x9e3779b97f4a7c15 +% 77);
    var p: Persona = switch (trait) {
        .aggressive => .{ .trait = trait, .retreat_hp = 0.3, .resume_hp = 0.65, .reach = 0.8, .crowd = 2, .reload_at = 0.2, .hop = 0.3, .push = 0.3 },
        .balanced => .{ .trait = trait, .retreat_hp = 0.42, .resume_hp = 0.8, .reach = 1, .crowd = 2, .reload_at = 0.35, .hop = 0.15, .push = 0.1 },
        .careful => .{ .trait = trait, .retreat_hp = 0.55, .resume_hp = 0.9, .reach = 1.2, .crowd = 1, .reload_at = 0.5, .hop = 0.08, .push = 0 },
    };

    p.retreat_hp += roll(&mix, -0.05, 0.05);
    p.reach *= roll(&mix, 0.9, 1.1);
    p.patience = roll(&mix, 0.7, 1.3) * @as(f32, switch (trait) {
        .aggressive => 0.75,
        .balanced => 1,
        .careful => 1.25,
    });
    p.rotate = roll(&mix, 0.2, 0.9);
    p.tracking = roll(&mix, 0.85, 1.15);
    p.react = roll(&mix, 0.85, 1.15);

    return p;
}

fn roll(s: *std.Random.SplitMix64, lo: f32, hi: f32) f32 {
    return lo + (hi - lo) * @as(f32, @floatFromInt(s.next() >> 40)) / @as(f32, 1 << 24);
}

pub const Band = struct { near: f32, far: f32 };

pub fn band(spec: weapons.Spec, p: Persona) Band {
    if (weapons.isMelee(spec)) return .{ .near = 0, .far = 1.4 };

    const b: Band = if (spec.look.optic == .scope12) .{ .near = 22, .far = 50 } else switch (spec.class) {
        .shotgun => .{ .near = 3, .far = 8 },
        .smg => .{ .near = 5, .far = 13 },
        .pistol => .{ .near = 7, .far = 17 },
        .rifle, .lmg => .{ .near = 11, .far = 26 },
        .dmr => .{ .near = 16, .far = 36 },
        .sniper => .{ .near = 22, .far = 50 },
        else => .{ .near = 9, .far = 22 },
    };

    return .{ .near = b.near * p.reach, .far = b.far * p.reach };
}

pub const Mode = enum(u8) { roam, hunt, fight, fall_back };

pub const Known = struct {
    pos: Vec3 = .{},
    age: f32 = 1e9,
    seen: bool = false,
    searched: bool = false,
    hp: f32 = 1,
};

pub const Tactic = enum(u8) { duel, push, hold, peek, rotate };

pub const Verdict = enum(u8) { unsure, ignore, watch, poke, fight };

pub const Notice = struct {
    spot: f32 = 0,
    glimpse: Vec3 = .{},
    glimpsed: f32 = -100,
    verdict: Verdict = .unsure,
    left: f32 = 0,
    lost: f32 = 0,
    follow: f32 = -1,
    rest: f32 = 0,
    shun: f32 = 0,
    stirred: bool = false,
    here: bool = false,
};

pub const Other = struct {
    slot: u8,
    center: Vec3,
    look: Vec3,
    hp: f32,
    loud: bool,
};

pub const Me = struct {
    slot: u8,
    pos: Vec3,
    eye: Vec3,
    yaw: f32,
    hp: f32,
    hurt: f32,
    attacker: u8,
    spec: weapons.Spec,
    mag: u16,
    reloading: bool,
    ease: f32 = 1,
    hubs: []const Vec3 = &.{},
    mates: []const Other = &.{},
};

pub const Mind = struct {
    persona: Persona = persona(0),
    known: [slots]Known = @splat(.{}),
    visible: u32 = 0,
    foe: u8 = none,
    lock: f32 = 0,
    mode: Mode = .roam,
    mode_t: f32 = 0,
    hold: f32 = 0,
    goal: Vec3 = .{},
    threat: Vec3 = .{},
    cover: bool = false,
    brave: f32 = 0,
    clock: f32 = 0,
    since: f32 = 0,
    scan: u8 = 0,
    probe: u8 = 0,
    strafe: f32 = 1,
    strafe_t: f32 = 0,
    hop: bool = false,
    loud: f32 = 9,
    roam_slot: u8 = none,
    escort_slot: u8 = none,
    roam_t: f32 = 0,
    want_reload: bool = false,
    aim: bool = false,
    scope: f32 = 0,
    rays: u32 = 0,
    notice: [slots]Notice = @splat(.{}),
    time: f32 = 0,
    eyeing: u8 = none,
    aimed: u8 = none,
    ghost: Vec3 = .{},
    ghost_vel: Vec3 = .{},
    away: f32 = 0,
    ease: f32 = 1,
    warm: f32 = 0,
    shooting: bool = false,
    burst: f32 = 0,
    paused: bool = false,
    hub: u8 = none,
    skip_hub: u8 = none,
    settled: bool = false,
    tactic: Tactic = .duel,
    tactic_t: f32 = 0,
    tactic_end: f32 = 0,
    misses: u8 = 0,
    side: f32 = 1,
    landed: f32 = 0,
    landed_t: f32 = 100,
    peek_hp: f32 = 1,
    peek_landed: f32 = 0,
    heard: bool = false,
    peeked: bool = false,
    last_hurt: f32 = 100,
    quiet: f32 = 0,
    spot: Vec3 = .{},
    tally: Tally = .{},
    turn_v: f32 = 0,
    tilt_v: f32 = 0,
    skirt: f32 = 1,
    swayed: f32 = 0,
    bend: Vec3 = .{},
    bend_t: f32 = 0,
    drift: Vec3 = .{},
    backing: bool = false,

    pub const Tally = struct {
        peeks: u32 = 0,
        failed_peeks: u32 = 0,
        repeat_peeks: u32 = 0,
        holds: u32 = 0,
        rotates: u32 = 0,
        pushes: u32 = 0,
        disengages: u32 = 0,
        replans: u32 = 0,
    };

    pub fn init(slot: usize) Mind {
        return .{ .persona = persona(slot), .clock = @as(f32, @floatFromInt(slot % 5)) * 0.04 };
    }

    pub fn respawn(m: *Mind) void {
        m.* = .{ .persona = m.persona, .clock = m.clock, .rays = m.rays, .tally = m.tally };
    }

    pub fn dealt(m: *Mind, slot: u8, amount: f32) void {
        if (slot >= slots) return;

        const k = &m.known[slot];

        k.hp = @max(0, k.hp - amount / 100);

        if (slot == m.foe) {
            m.landed += amount;
            m.landed_t = 0;
        }
    }

    pub fn holding(m: Mind) bool {
        return m.settled or (m.tactic == .hold and m.mode == .hunt);
    }

    pub fn replan(m: *Mind) void {
        m.roam_t = 0;
        m.cover = false;
        m.tactic = .duel;
        m.skip_hub = m.hub;
        m.hub = none;
        m.roam_slot = none;
        m.escort_slot = none;
        m.tally.replans += 1;
    }

    pub fn trusts(m: Mind, slot: u8, actual: Vec3) bool {
        return m.sees(slot) or m.known[slot].pos.distance(actual) < 8;
    }

    pub fn hubAt(m: Mind) ?u8 {
        return if (m.mode == .roam and m.roam_slot == none and m.hub != none) m.hub else null;
    }

    pub fn fired(m: *Mind) void {
        m.loud = 0;
        m.shooting = true;
    }

    pub fn aimPoint(m: Mind, center: Vec3) Vec3 {
        return if (m.aimed != none and m.aimed == m.foe) m.ghost else center;
    }

    pub fn scoped(m: Mind, spec: weapons.Spec) bool {
        return spec.class != .sniper or m.scope >= scope_s;
    }

    pub fn loose(m: Mind) f32 {
        const cold = 1 - std.math.clamp(m.warm / warm_s, 0, 1);

        return 1 + warm_loose * m.ease * cold * cold;
    }

    pub fn isLoud(m: Mind) bool {
        return m.loud < loud_s;
    }

    pub fn sees(m: Mind, slot: u8) bool {
        return slot < slots and m.visible & (@as(u32, 1) << @intCast(slot)) != 0;
    }

    pub fn escort(m: Mind) ?u8 {
        return if (m.mode == .roam and m.roam_slot == none and m.escort_slot != none) m.escort_slot else null;
    }

    pub fn chase(m: Mind) ?u8 {
        return switch (m.mode) {
            .fight => m.foe,
            .hunt => if (m.foe != none and m.known[m.foe].age < chase_s and (m.tactic == .duel or m.tactic == .push)) m.foe else null,
            .roam => if (m.roam_slot != none and m.known[m.roam_slot].age < track_s) m.roam_slot else null,
            .fall_back => null,
        };
    }

    pub fn update(m: *Mind, me: Me, others: []const Other, pieces: []const map.Piece, rng: std.Random, dt: f32) void {
        m.loud += dt;
        m.time += dt;
        m.since += dt;
        m.lock += dt;
        m.mode_t += dt;
        m.tactic_t += dt;
        m.landed_t += dt;
        m.roam_t -= dt;
        m.brave = @max(0, m.brave - dt);
        m.clock -= dt;

        if (me.hurt <= dt and me.attacker != m.foe and m.since > 0.05) m.clock = 0;

        if (m.clock > 0) return;

        m.clock = think_s + rng.float(f32) * 0.05;

        const step = m.since;

        m.since = 0;
        m.think(me, others, pieces, rng, step);
    }

    fn think(m: *Mind, me: Me, others: []const Other, pieces: []const map.Piece, rng: std.Random, step: f32) void {
        for (&m.known) |*k| k.age += step;

        m.visible = 0;
        m.forgetGone(me, others, rng, step);

        var rays: u8 = 0;
        const fwd = math.flatDir(me.yaw);

        for (others) |o| {
            if (o.slot != me.slot and m.first(me, o.slot)) m.look(me, o, fwd, pieces, &rays, rng);
        }

        if (others.len > 0) {
            var i: usize = 0;

            while (i < others.len) : (i += 1) {
                const o = others[(m.scan + i) % others.len];

                if (o.slot == me.slot or m.first(me, o.slot)) continue;

                m.look(me, o, fwd, pieces, &rays, rng);
            }

            m.scan = @intCast((m.scan + 1) % others.len);
        }

        m.weigh(me, others, rng, step);

        const b = band(me.spec, m.persona);
        var best: u8 = none;
        var best_score: f32 = -1e9;
        var best_hp: f32 = 1;
        var best_loud = false;
        var danger: u8 = 0;

        for (others) |o| {
            if (o.slot == me.slot) continue;

            const k = m.known[o.slot];
            const n = m.notice[o.slot];
            const vis = m.sees(o.slot);

            const keep: f32 = if (o.slot == m.foe and m.tactic == .rotate) forget_s + 4 else forget_s;

            if (!vis and (k.age > keep or k.searched)) continue;

            const d = k.pos.distance(me.eye);
            const at_me = facing(o, me.eye);
            const hit_me = o.slot == me.attacker and me.hurt < 2.5;

            if (vis and d < 40 and (at_me or hit_me)) danger += 1;

            if (n.verdict != .fight and (n.verdict != .poke or n.lost > 0.5)) continue;

            var score: f32 = if (vis) 40 else 28 - k.age * 4;

            score -= if (d < b.far) d * 0.4 else b.far * 0.4 + (d - b.far);
            score += (1 - std.math.clamp(k.hp, 0, 1)) * 28;

            if (n.verdict == .poke) score -= 20;
            if (hit_me) score += 28;
            if (vis and at_me) score += 12;
            if (vis and o.loud and !at_me) score += 14;

            if (o.slot == m.foe) {
                score += 14;

                if (m.lock < commit_s) score += 30;
            }

            score += rng.float(f32) * 5;

            if (score > best_score) {
                best_score = score;
                best = o.slot;
                best_hp = k.hp;
                best_loud = o.loud;
            }
        }

        if (best != m.foe) {
            m.foe = best;
            m.lock = 0;
            m.tactic = .duel;
            m.landed = 0;
            m.misses = 0;
            m.quiet = 0;
        }

        m.quiet = if (best_loud) 0 else m.quiet + step;

        m.eyeing = none;

        var watched: f32 = 1e9;

        for (others) |o| {
            if (m.foe != none or !m.sees(o.slot) or m.notice[o.slot].verdict != .watch) continue;

            const d = o.center.distance(me.eye);

            if (d < watched) {
                watched = d;
                m.eyeing = o.slot;
            }
        }

        const p = m.persona;
        const foe_seen = m.foe != none and m.sees(m.foe);
        const foe_d = if (m.foe != none) m.known[m.foe].pos.distance(me.eye) else 1e9;

        if (me.attacker < slots and me.hurt < 3 and m.known[me.attacker].age < forget_s) m.threat = m.known[me.attacker].pos else if (m.foe != none) m.threat = m.known[m.foe].pos;

        if (m.mode == .fall_back) {
            if (me.hp >= p.resume_hp or m.mode_t > m.hold or (m.foe == none and me.hurt > 6 and me.hp > p.retreat_hp)) {
                m.mode = .roam;
                m.brave = 5;
            }
        } else {
            const low = me.hp < p.retreat_hp and (danger > 0 or me.hurt < 2);
            const swamped = danger > p.crowd and me.hp < 0.85;
            const dry = (me.reloading or me.mag <= reloadBelow(me.spec, 0.15)) and foe_seen and foe_d > b.near + 3 and (p.trait != .aggressive or foe_d > b.far * 0.6) and !weapons.isMelee(me.spec);
            const desperate = me.hp < 0.15 and me.hurt < 1;
            const losing = m.mode == .fight and foe_seen and me.hp < 0.7 and best_hp - me.hp > 0.35 and me.hurt < 1 and p.trait != .aggressive;

            if (retreats and (m.brave <= 0 or desperate) and (low or swamped or dry or losing)) {
                m.mode = .fall_back;
                m.mode_t = 0;
                m.hold = if (low) 11 else if (swamped) 5 else if (losing) 4 else @max(2, me.spec.reload * 1.3);
                m.cover = false;
                m.goal = me.pos;
                m.tactic = .duel;
            }
        }

        if (m.mode != .fall_back) {
            const next: Mode = if (m.foe == none or m.notice[m.foe].verdict == .poke) .roam else if (foe_seen) .fight else .hunt;

            if (next != m.mode) {
                if (next == .roam) {
                    m.roam_t = 0;
                    m.tactic = .duel;
                }

                const was = m.mode;

                m.mode = next;
                m.mode_t = 0;

                if (next == .hunt and was == .fight) m.lostSight(me, pieces, rng);
            }
        }

        switch (m.mode) {
            .fall_back => m.seekCover(me, pieces),
            .fight => {
                m.goal = m.known[m.foe].pos;
                m.pressOn(me, b, foe_d, rng);
            },
            .hunt => m.search(me, pieces, rng),
            .roam => {
                if (m.roam_t <= 0 or m.goal.sub(me.pos).flatLength() < 3 or (m.heard and m.roam_slot == none)) m.wander(me, others, rng);
            },
        }

        m.heard = false;

        m.want_reload = !me.reloading and m.visible == 0 and me.mag < reloadBelow(me.spec, if (m.mode == .fall_back or m.mode == .hunt) 0.6 else p.reload_at);
    }

    fn pressOn(m: *Mind, me: Me, b: Band, foe_d: f32, rng: std.Random) void {
        const k = m.known[m.foe];

        if (m.tactic == .push and m.tactic_t < m.tactic_end) return;

        if (m.tactic == .push or m.tactic == .rotate or m.tactic == .hold) m.tactic = .duel;

        if (weapons.isMelee(me.spec) or foe_d < b.near) return;

        const hurt_them = m.landed_t < 1.5 and m.landed >= 35 and k.hp < 0.5 and me.hp > 0.6 and me.hp >= k.hp + 0.2;
        const keen = me.ease < 1;
        const hesitant = keen and m.quiet > 1.2 and m.mode_t > 1.5 and me.hp > 0.5 and foe_d < b.far;

        if (!hurt_them and !hesitant) return;

        m.tactic = .push;
        m.tactic_t = 0;
        m.tactic_end = (1 + rng.float(f32) * 0.8) / m.persona.patience;
        m.tally.pushes += 1;
    }

    fn lostSight(m: *Mind, me: Me, pieces: []const map.Piece, rng: std.Random) void {
        const k = m.known[m.foe];

        if (m.peeked) {
            const failed = m.peek_hp - me.hp > 0.12 and m.landed - m.peek_landed < 20;

            m.peeked = false;

            if (failed) m.missed() else m.misses = 0;
        }

        if (m.misses >= 2) return m.giveUp(me, pieces, rng);

        if (retreats and me.hp < 0.45) {
            m.mode = .fall_back;
            m.mode_t = 0;
            m.hold = 6;
            m.cover = false;
            m.goal = me.pos;
            m.tactic = .duel;

            return;
        }

        const pushy = m.persona.trait == .aggressive and me.hp >= k.hp;
        const finishing = k.hp < 0.35 and me.hp > 0.5;

        if (pushy or finishing or weapons.isMelee(me.spec)) {
            m.tactic = .duel;

            return;
        }

        m.holdAt(me, (0.9 + rng.float(f32) * 1.3) * m.persona.patience);
    }

    fn holdAt(m: *Mind, me: Me, wait: f32) void {
        m.tactic = .hold;
        m.tactic_t = 0;
        m.tactic_end = wait;
        m.spot = me.pos;
        m.tally.holds += 1;
    }

    fn missed(m: *Mind) void {
        m.misses += 1;
        m.tally.failed_peeks += 1;

        if (m.misses >= 2) m.tally.repeat_peeks += 1;
    }

    fn giveUp(m: *Mind, me: Me, pieces: []const map.Piece, rng: std.Random) void {
        const k = m.known[m.foe];

        m.misses = 0;

        if (rng.float(f32) < m.persona.rotate and me.hp > 0.45) {
            const line = flatUnit(k.pos.sub(me.pos));
            const side: Vec3 = .{ .x = line.z * m.side, .z = -line.x * m.side };
            const spot = k.pos.add(side.scale(9)).sub(line.scale(4));

            if (!dropAt(pieces, spot, me.pos.y)) {
                m.tactic = .rotate;
                m.tactic_t = 0;
                m.tactic_end = 7;
                m.spot = spot;
                m.side = -m.side;
                m.tally.rotates += 1;

                return;
            }
        }

        const n = &m.notice[m.foe];

        n.verdict = .unsure;
        n.rest = 4 + rng.float(f32) * 3;
        n.shun = n.rest;
        m.known[m.foe].searched = true;
        m.foe = none;
        m.tactic = .duel;
        m.mode = .roam;
        m.roam_t = 0;
        m.tally.disengages += 1;
    }

    fn search(m: *Mind, me: Me, pieces: []const map.Piece, rng: std.Random) void {
        const k = &m.known[m.foe];

        switch (m.tactic) {
            .hold => {
                m.goal = m.spot;

                if (m.tactic_t < m.tactic_end) return;

                const line = flatUnit(k.pos.sub(me.pos));
                const side: Vec3 = .{ .x = line.z * m.side, .z = -line.x * m.side };
                var spot = me.pos.add(side.scale(2.4)).add(line.scale(0.8));

                m.rays += 1;

                if (movement.raycast(pieces, me.pos.add(.{ .y = 0.9 }), side, 2.6) != null or dropAt(pieces, spot, me.pos.y)) {
                    m.side = -m.side;
                    spot = me.pos.sub(side.scale(2.4)).add(line.scale(0.8));
                }

                m.tactic = .peek;
                m.tactic_t = 0;
                m.tactic_end = 1.5;
                m.spot = spot;
                m.peeked = true;
                m.peek_hp = me.hp;
                m.peek_landed = m.landed;
                m.tally.peeks += 1;
            },
            .peek => {
                m.goal = m.spot;

                if (m.tactic_t < m.tactic_end and m.spot.sub(me.pos).flatLength() > 0.7) return;

                m.peeked = false;
                m.missed();
                m.side = -m.side;

                if (m.misses >= 2) return m.giveUp(me, pieces, rng);

                m.holdAt(me, (0.6 + rng.float(f32) * 0.8) * m.persona.patience);
            },
            .rotate => {
                m.goal = m.spot;

                if (m.tactic_t < m.tactic_end and m.spot.sub(me.pos).flatLength() > 2.5) return;

                m.tactic = .duel;
                k.age = @min(k.age, forget_s - 2);
            },
            .duel, .push => {
                m.goal = k.pos;

                if (k.pos.sub(me.eye).flatLength() < 3) k.searched = true;
            },
        }
    }

    fn urgent(m: Mind, me: Me, slot: u8) bool {
        return slot == m.foe or (slot == me.attacker and me.hurt < 2);
    }

    fn first(m: Mind, me: Me, slot: u8) bool {
        const n = m.notice[slot];

        return m.urgent(me, slot) or (n.spot > 0 and n.spot < 1 and m.time - n.glimpsed < 0.6);
    }

    fn forgetGone(m: *Mind, me: Me, others: []const Other, rng: std.Random, step: f32) void {
        var here: u32 = 0;

        for (others) |o| here |= @as(u32, 1) << @intCast(o.slot);

        for (&m.notice, 0..) |*n, i| {
            const present = here & (@as(u32, 1) << @intCast(i)) != 0;

            if (n.here and !present) {
                const engaged = m.foe == i or n.verdict == .fight;
                const rest = if (engaged) (5 + rng.float(f32) * 4) * me.ease else n.rest;

                n.* = .{ .rest = rest, .shun = rest };
                m.known[i] = .{};

                if (m.foe == i) m.foe = none;
            }

            n.here = present;
            n.left -= step;

            if (present) {
                n.rest -= step;
                n.shun -= step;
            }
        }
    }

    fn weigh(m: *Mind, me: Me, others: []const Other, rng: std.Random, step: f32) void {
        var crowd: f32 = 0;

        for (others) |o| {
            if (m.sees(o.slot)) crowd += 1;
        }

        for (others) |o| {
            if (o.slot == me.slot) continue;

            const n = &m.notice[o.slot];
            const seen = m.sees(o.slot);
            const hit_me = o.slot == me.attacker and me.hurt < 1.5;

            n.lost = if (seen or (hit_me and me.hurt <= step)) 0 else n.lost + step;

            if (n.verdict == .fight) {
                if (seen) {
                    n.follow = -1;
                } else {
                    if (n.follow < 0) {
                        const keen: f32 = switch (m.persona.trait) {
                            .aggressive => 0.8,
                            .balanced => 0.6,
                            .careful => 0.35,
                        };
                        const odds = keen + (1 - m.known[o.slot].hp) * 0.6 - (1 - me.hp) * 0.4 - (me.ease - 1) * 0.2;

                        n.follow = if (rng.float(f32) < odds) 2 + rng.float(f32) * 2.5 else 0.5 + rng.float(f32) * 0.7;
                    }

                    const working = o.slot == m.foe and (m.tactic == .hold or m.tactic == .peek or m.tactic == .rotate);

                    if (n.lost > n.follow and !working) {
                        n.verdict = .unsure;
                        n.follow = -1;
                        n.shun = 3;
                        m.known[o.slot].searched = true;

                        continue;
                    }
                }
            } else if (n.verdict != .unsure and n.left <= 0) {
                if (n.verdict == .ignore) {
                    n.verdict = .unsure;
                } else {
                    n.verdict = .ignore;
                    n.left = 1.5 + rng.float(f32) * 2;
                }
            }

            if (!seen and !(hit_me and m.known[o.slot].age < 1)) continue;

            const d = m.known[o.slot].pos.distance(me.eye);
            const roused = hit_me or d < close_s;

            if (roused and !n.stirred and n.verdict != .fight) n.verdict = .unsure;

            n.stirred = roused;

            if (n.verdict != .unsure) continue;

            n.verdict = m.judge(me, o, d, crowd, rng);
            n.lost = 0;
            n.follow = -1;
            n.left = switch (n.verdict) {
                .poke => 1.5 + rng.float(f32) * 1.2,
                .watch => 1 + rng.float(f32) * 1.2,
                .ignore => 1.2 + rng.float(f32) * 1.5,
                .unsure, .fight => 0,
            };
        }
    }

    fn judge(m: Mind, me: Me, o: Other, d: f32, crowd: f32, rng: std.Random) Verdict {
        const b = band(me.spec, m.persona);
        const melee = weapons.isMelee(me.spec);
        const reach: f32 = if (melee) 10 else b.far;

        if (o.slot == me.attacker and me.hurt < 1.5) {
            return if (d < reach * 1.7 or m.persona.trait == .aggressive) .fight else .poke;
        }

        if (d < close_s) return .fight;
        if (m.notice[o.slot].rest > 0) return .ignore;

        var want: f32 = switch (m.persona.trait) {
            .aggressive => 0.95,
            .balanced => 0.8,
            .careful => 0.65,
        };

        want += if (d <= reach) 0.2 else -(d - reach) / reach * 0.7;
        want -= (1 - me.hp) * 0.6;
        want += (1 - m.known[o.slot].hp) * 0.35;
        want -= @max(0, crowd - 1) * 0.1;
        want -= (me.ease - 1) * 0.2;
        want += (rng.float(f32) - 0.5) * 0.5;

        if (!melee and (me.reloading or me.mag < reloadBelow(me.spec, 0.34))) want -= 0.35;
        if (m.foe != none and m.foe != o.slot) want -= 0.35;
        if (m.mode == .fall_back) want -= 0.5;
        if (facing(o, me.eye)) want += 0.15;

        if (melee) return if (want > 0.55 and d < 18) .fight else .ignore;

        return if (want > 0.62) .fight else if (want > 0.38) .poke else if (want > 0.15) .watch else .ignore;
    }

    fn look(m: *Mind, me: Me, o: Other, fwd: Vec3, pieces: []const map.Piece, rays: *u8, rng: std.Random) void {
        const k = &m.known[o.slot];
        const to = o.center.sub(me.eye);
        const d = @max(to.length(), 0.01);

        if (d < sight and rays.* < rays_per_look) {
            const flat = to.flatLength();
            const front = if (flat > 0.01) (to.x * fwd.x + to.z * fwd.z) / flat else 1;

            if ((m.urgent(me, o.slot) and (front > -0.3 or me.hurt < 1)) or d < 10 or front > 0.25 or (o.loud and d < hearing)) {
                rays.* += 1;
                m.rays += 1;

                if (movement.raycast(pieces, me.eye, to.scale(1 / d), d - 0.5) == null and m.notices(me, o, d, front, pieces)) {
                    k.* = .{ .pos = o.center, .age = 0, .seen = true, .hp = if (d < 30) o.hp else k.hp };
                    m.visible |= @as(u32, 1) << @intCast(o.slot);

                    return;
                }
            }
        }

        const shot_me = o.slot == me.attacker and me.hurt < 0.5;

        if ((o.loud and d < hearing and k.age > 0.4) or (shot_me and k.age > 0.2)) {
            const blur = d * (if (shot_me) @as(f32, 0.05) else 0.12);

            k.* = .{ .pos = o.center.add(.{ .x = (rng.float(f32) - 0.5) * 2 * blur, .z = (rng.float(f32) - 0.5) * 2 * blur }), .age = 0, .seen = false, .hp = k.hp };
            m.heard = true;
        }
    }

    fn notices(m: *Mind, me: Me, o: Other, d: f32, front: f32, pieces: []const map.Piece) bool {
        const n = &m.notice[o.slot];
        const gap = m.time - n.glimpsed;
        const still = !o.loud and gap < 0.6 and o.center.sub(n.glimpse).flatLength() < gap * 1.2;

        n.glimpsed = m.time;
        n.glimpse = o.center;

        if (gap > 3) {
            n.spot = @min(n.spot, 0.4);
        } else if (gap > 0.8 and n.spot < 1) {
            n.spot = @max(0, n.spot - (gap - 0.8) * 0.5);
        }

        if (n.spot >= 1) return true;

        var need: f32 = 0.12;

        if (!(o.slot == me.attacker and me.hurt < 1.5)) {
            need = 0.25 * (1 + @max(0, d - 10) / 24) * (1 + @max(0, 0.85 - front) * 1.3);

            if (still) need *= 1.5;
            if (o.loud) need *= 0.55;
            if (d < close_s) need *= 0.35;
            if (m.foe != none) need *= 1.3;

            const low = o.center.add(.{ .y = -0.65 }).sub(me.eye);
            const len = @max(low.length(), 0.01);

            m.rays += 1;

            if (movement.raycast(pieces, me.eye, low.scale(1 / len), len - 0.3) != null) need *= 1.5;
        }

        n.spot += (if (gap < 0.8) @min(gap, 0.5) else think_s) / (need * me.ease);

        return n.spot >= 1;
    }

    fn seekCover(m: *Mind, me: Me, pieces: []const map.Piece) void {
        if (m.cover and m.goal.sub(me.pos).flatLength() < 1.5 and m.visible != 0) m.cover = false;

        if (m.cover) return;

        var away = flatUnit(me.pos.sub(m.threat)).scale(0.4);
        var second: ?Vec3 = null;
        var second_d: f32 = 45;

        for (m.known, 0..) |k, i| {
            if (i == me.slot or k.age > 2) continue;

            const off = me.pos.sub(k.pos);
            const d = off.flatLength();

            if (d > 45) continue;

            away = away.add(flatUnit(off).scale(1 / @max(d, 5)));

            if (m.sees(@intCast(i)) and d < second_d and k.pos.sub(m.threat).flatLength() > 3) {
                second_d = d;
                second = k.pos;
            }
        }

        const base = if (away.flatLength() > 0.001) std.math.atan2(away.x, away.z) else me.yaw + std.math.pi;
        const peek = m.threat.add(.{ .y = 0.2 });
        var tries: u8 = 0;
        var far = m.goal.sub(me.pos).flatLength();

        if (far > 2) far = 1e9;

        const budget: u8 = if (m.mode_t < 0.3) 5 else 2;

        while (tries < budget) : (tries += 1) {
            const probe = cover_probes[m.probe % cover_probes.len];

            m.probe +%= 1;

            const dir = math.flatDir(base + probe.turn);
            const waist = me.pos.add(.{ .y = 0.9 });

            m.rays += 1;

            var reach = probe.reach;

            if (movement.raycast(pieces, waist, dir, reach)) |h| {
                if (h.t < 2.5) continue;

                reach = h.t - 0.7;
            }

            const spot = me.pos.add(dir.scale(reach));

            if (dropAt(pieces, spot, me.pos.y)) continue;

            const head = spot.add(.{ .y = movement.eye_height });
            const to = head.sub(peek);
            const len = @max(to.length(), 0.01);

            m.rays += 1;

            if (movement.raycast(pieces, peek, to.scale(1 / len), len - 0.3) != null and hidden(pieces, second, head, &m.rays)) {
                m.goal = spot;
                m.cover = true;

                return;
            }

            if (reach > far) {
                far = reach;
                m.goal = spot;
            }
        }
    }

    fn wander(m: *Mind, me: Me, others: []const Other, rng: std.Random) void {
        var freshest: f32 = 6;

        m.roam_slot = none;
        m.escort_slot = none;
        m.hub = none;

        for (others) |o| {
            if (o.slot == me.slot or m.notice[o.slot].shun > 0) continue;

            const k = m.known[o.slot];

            if (k.searched or k.age >= freshest or k.pos.sub(me.pos).flatLength() < 4) continue;

            freshest = k.age;
            m.roam_slot = o.slot;
            m.goal = k.pos;
        }

        const ang = rng.float(f32) * std.math.tau;

        if (m.roam_slot != none) {
            const blur: f32 = 2 + rng.float(f32) * 3;

            m.goal = m.goal.add(.{ .x = @sin(ang) * blur, .z = @cos(ang) * blur });
            m.roam_t = 3 + rng.float(f32) * 2;

            return;
        }

        if (m.stayWithMates(me, rng, ang)) return;

        var best: f32 = -1;

        for (me.hubs, 0..) |h, i| {
            if (i == m.skip_hub) continue;

            const d = h.sub(me.pos).flatLength();

            if (d < 10) continue;

            const score = rng.float(f32) + (if (d < 70) @as(f32, 0.4) else 0);

            if (score > best) {
                best = score;
                m.hub = @intCast(i);
            }
        }

        m.skip_hub = none;

        if (m.hub != none) {
            const blur: f32 = 1 + rng.float(f32) * 4;

            m.goal = me.hubs[m.hub].add(.{ .x = @sin(ang) * blur, .z = @cos(ang) * blur });
            m.roam_t = 12 + rng.float(f32) * 6;

            return;
        }

        const spread: f32 = 12 + rng.float(f32) * 16;

        m.goal = me.pos.add(.{ .x = @sin(ang) * spread, .z = @cos(ang) * spread });
        m.roam_t = 5 + rng.float(f32) * 3;
    }

    fn stayWithMates(m: *Mind, me: Me, rng: std.Random, ang: f32) bool {
        var pick: ?Other = null;
        var nearest: f32 = 1e9;

        for (me.mates) |o| {
            if (o.slot == me.slot or o.hp <= 0) continue;

            const d = o.center.sub(me.pos).flatLength();

            if (d < nearest) {
                nearest = d;
                pick = o;
            }
        }

        const mate = pick orelse return false;
        const stay: f32 = if (m.persona.trait == .careful) 0.9 else if (m.persona.trait == .balanced) 0.7 else 0.45;

        if (nearest < 12 and rng.float(f32) > 0.25) return false;

        if (rng.float(f32) > stay) return false;

        const reach: f32 = 4 + rng.float(f32) * 5;

        m.escort_slot = mate.slot;
        m.goal = mate.center.add(.{ .x = @sin(ang) * reach, .z = @cos(ang) * reach });
        m.roam_t = 4 + rng.float(f32) * 3;

        return true;
    }

    pub fn steer(m: *Mind, me: Me, yaw: *f32, pitch: *f32, sight_at: ?Vec3, path: ?Vec3, dt: f32, rng: std.Random) movement.Input {
        m.goal = nav.inside(m.goal);

        const near: f32 = if (m.mode != .roam) 0 else if (m.escort_slot != none) beside_mate else if (m.hub != none) beside_hub else 0;
        const route = if (m.goal.sub(me.pos).flatLength() < near) null else path;
        const struck = me.hurt < m.last_hurt;

        m.last_hurt = me.hurt;
        m.strafe_t -= dt;

        m.swayed += dt;

        if (struck and m.strafe_t < 0.9 and m.swayed > 0.45 and rng.float(f32) < 1.1 - me.hp * 0.5) {
            m.strafe = if (m.strafe == 0) (if (rng.boolean()) @as(f32, -1) else 1) else -m.strafe;
            m.strafe_t = 0.8 + rng.float(f32) * 1.2;
            m.swayed = 0;
            m.hop = rng.float(f32) < m.persona.hop * 2;
        } else if (m.strafe_t <= 0) {
            const plant = me.hurt > 2 and rng.float(f32) < 0.15 + 0.2 * @as(f32, @floatFromInt(@backingInt(m.persona.trait)));

            const pressed = me.hurt < 1.2;

            m.strafe = if (plant) 0 else if (rng.boolean()) -1 else 1;
            m.swayed = 0;
            m.strafe_t = if (pressed) 0.5 + rng.float(f32) * 0.6 else 1.2 + rng.float(f32) * 1.6;
        }

        var in: movement.Input = .{};
        const flee = m.mode == .fall_back and m.goal.sub(me.pos).flatLength() > 2.5 and if (sight_at) |at| at.distance(me.eye) > @max(6, band(me.spec, m.persona).near * 0.7) else true;

        m.aim = false;
        const scoped_for = m.scope;

        m.scope = 0;
        m.settled = false;
        m.ease = me.ease;
        m.follow(me, sight_at, dt, rng);

        const watched: ?Vec3 = if (m.eyeing != none and m.mode == .roam and m.known[m.eyeing].age < 0.6) m.known[m.eyeing].pos else null;

        if (sight_at != null and !flee) {
            const at = sight_at.?;
            const to = at.sub(me.eye);
            const d = @max(to.length(), 0.01);
            const flat = flatUnit(to);
            const mark = m.aimPoint(at).sub(me.eye);
            const dir = mark.scale(1 / @max(mark.length(), 0.01));
            const turn = 6 * m.persona.tracking / @sqrt(me.ease);

            m.turnTo(yaw, dir, dt, turn);
            pitch.* = swing(&m.tilt_v, pitch.*, std.math.asin(std.math.clamp(dir.y, -1, 1)), dt, turn * 0.7);

            const fwd = math.flatDir(yaw.*);
            const side = fwd.cross(math.up);
            const b = band(me.spec, m.persona);
            const sway = side.scale(m.strafe);
            var wish: Vec3 = .{};
            var back = false;

            if (m.mode == .fall_back) {
                const go = m.goal.sub(me.pos);

                if (go.flatLength() > 1) wish = flatUnit(go);

                wish = wish.add(sway.scale(0.5));
            } else if (m.mode == .roam) {
                const go = route orelse m.goal.sub(me.pos);

                if (go.flatLength() > 1) wish = flatUnit(go).scale(0.8);

                wish = wish.add(sway.scale(0.4));
            } else if (m.tactic == .push) {
                wish = if (d > @max(2.5, b.near * 0.5)) flat.add(sway.scale(0.3)) else sway.scale(0.85);
            } else if (d > b.far) {
                wish = (if (route) |r| flatUnit(r) else flat).add(sway.scale(0.4));
            } else if (d < b.near * @as(f32, if (m.backing) 1.25 else 1)) {
                wish = flat.scale(-0.8).add(sway.scale(0.85));
                back = true;
            } else {
                wish = flat.scale(m.persona.push).add(sway.scale(0.85));
            }

            m.backing = back;
            m.drift = wish;
            m.tread(&in, me.pos, wish, yaw.*);
            in.jump = m.hop;
            m.hop = false;
            const precise = me.spec.class == .dmr or me.spec.class == .sniper or me.spec.look.optic == .scope12;
            const gate = @max(0.05, std.math.atan2(@as(f32, 1.1), d)) * @as(f32, if (precise) 0.6 else 1);
            const off = std.math.acos(std.math.clamp(math.lookDir(yaw.*, pitch.*).dot(dir), -1, 1));

            m.aim = off < gate and (!m.paused or me.spec.interval >= 0.45 or d < 4);
            m.scope = if (m.aim) scoped_for + dt else 0;
        } else if (m.mode == .fight and m.aimed != none and m.aimed == m.foe and m.away < flicker_s) {
            const mark = m.ghost.sub(me.eye);

            if (mark.flatLength() > 0.5) m.turnTo(yaw, mark, dt, 6);

            m.tread(&in, me.pos, m.drift, yaw.*);
        } else if (watched) |at| {
            const face = at.sub(me.pos);
            const go = route orelse m.goal.sub(me.pos);

            if (face.flatLength() > 0.5) m.turnTo(yaw, face, dt, 4);

            if (go.flatLength() > 1) m.tread(&in, me.pos, flatUnit(go).scale(if (m.persona.trait == .careful) 0.5 else 0.85), yaw.*);

            m.level(pitch, dt);
        } else {
            const go = m.goal.sub(me.pos);
            const settled = (m.mode == .fall_back and m.cover and go.flatLength() < 1.2) or (m.mode == .hunt and m.tactic == .hold);
            const sidestep = m.mode == .hunt and m.tactic == .peek;

            m.settled = settled;

            if (settled or sidestep) {
                const face = m.threat.sub(me.pos);

                if (face.flatLength() > 0.5) m.turnTo(yaw, face, dt, 4);

                if (sidestep and go.flatLength() > 0.3) m.tread(&in, me.pos, flatUnit(go), yaw.*);
            } else if (go.flatLength() > 0.5) {
                const way = if (route) |r| m.trail(r) else m.bendAround(me.pos, flatUnit(go), @min(1.6, go.flatLength()), dt);
                const pace: f32 = if (m.mode == .hunt and m.persona.trait == .careful and go.flatLength() < 8) 0.7 else 1;

                if (way.flatLength() > 0.05) m.turnTo(yaw, way, dt, 6);

                lean(&in, way.scale(pace), yaw.*);
                in.sprint = in.forward > 0.7 and (flee or (m.mode != .fight and go.flatLength() > 18));
            }

            m.level(pitch, dt);
        }

        in.yaw = yaw.*;

        return in;
    }

    pub fn turnTo(m: *Mind, yaw: *f32, to: Vec3, dt: f32, rate: f32) void {
        yaw.* = swing(&m.turn_v, yaw.*, std.math.atan2(to.x, to.z), dt, rate);
    }

    fn level(m: *Mind, pitch: *f32, dt: f32) void {
        pitch.* = swing(&m.tilt_v, pitch.*, 0, dt, 3);
    }

    fn trail(m: *Mind, route: Vec3) Vec3 {
        m.bend = flatUnit(route);
        m.bend_t = 0.45;

        return m.bend;
    }

    fn bendAround(m: *Mind, pos: Vec3, dir: Vec3, reach: f32, dt: f32) Vec3 {
        m.bend_t -= dt;

        if (m.bend_t > 0 and nav.free(pos, m.bend, reach)) return m.bend;

        const way = nav.around(pos, dir, reach, &m.skirt);

        if (way.dot(dir) < 0.95) {
            m.bend = way;
            m.bend_t = 0.45;
        }

        return way;
    }

    fn tread(m: *Mind, in: *movement.Input, pos: Vec3, wish: Vec3, yaw: f32) void {
        const pace = @min(wish.flatLength(), 1);

        if (pace < 0.05) return;

        const dir = flatUnit(wish);
        const way = nav.around(pos, dir, 1.2, &m.skirt);
        const along = way.dot(dir);

        if (along < 0.55) {
            if (m.swayed > 0.5) {
                m.strafe = -m.strafe;
                m.swayed = 0;
                m.strafe_t = @max(m.strafe_t, 0.7);
            }

            return;
        }

        lean(in, way.scale(pace), yaw);
    }

    fn follow(m: *Mind, me: Me, sight_at: ?Vec3, dt: f32, rng: std.Random) void {
        const at = sight_at orelse {
            m.away += dt;

            if (m.away > 0.35) m.aimed = none;

            return;
        };

        if (m.aimed == none or m.aimed != m.foe) {
            m.aimed = m.foe;
            m.ghost = at;
            m.ghost_vel = .{};
            m.warm = 0;
            m.shooting = false;
            m.paused = false;
            m.burst = 0.6 + rng.float(f32) * 0.5;
        }

        m.away = 0;

        const w = lag_stiffness * m.persona.tracking / @sqrt(me.ease);
        const step = @min(dt, 0.05);

        m.ghost = m.ghost.add(m.ghost_vel.scale(step));

        const off = at.sub(m.ghost);

        m.ghost = m.ghost.add(off.scale(@min(1, 2 * w * step)));
        m.ghost_vel = m.ghost_vel.add(off.scale(w * w * step));

        const behind = at.sub(m.ghost);

        if (behind.length() > lag_limit) m.ghost = at.sub(behind.normalize().scale(lag_limit));

        if (!m.shooting) return;

        m.warm += dt;
        m.burst -= dt;

        if (m.burst > 0) return;

        const near = at.distance(me.eye) < close_s;

        m.paused = !m.paused;
        m.burst = if (m.paused) (0.14 + rng.float(f32) * 0.16) * me.ease else 0.7 + rng.float(f32) * 0.8 + @as(f32, if (near) 0.6 else 0);
    }
};

pub fn pickHubs(spots: []const Vec3, out: []Vec3) usize {
    if (spots.len == 0 or out.len == 0) return 0;

    var start: usize = 0;

    for (spots, 0..) |s, i| {
        if (s.flatLength() < spots[start].flatLength()) start = i;
    }

    out[0] = spots[start];

    var n: usize = 1;

    while (n < out.len and n < spots.len) : (n += 1) {
        var far: f32 = -1;
        var pick: usize = 0;

        for (spots, 0..) |s, i| {
            var near: f32 = 1e9;

            for (out[0..n]) |h| near = @min(near, s.sub(h).flatLength());

            if (near > far) {
                far = near;
                pick = i;
            }
        }

        out[n] = spots[pick];
    }

    return n;
}

pub fn shotPoint(eye: Vec3, yaw: f32, pitch: f32, reach: f32) Vec3 {
    return eye.add(math.lookDir(yaw, pitch).scale(reach));
}

pub fn shotDamage(spec: weapons.Spec, dist: f32) f32 {
    return weapons.bodyHit(spec, weapons.gunDamage(spec, .common, 1), dist);
}

pub fn zoneAt(rel_y: f32) weapons.Zone {
    if (rel_y < legs_top) return .legs;

    return if (rel_y < torso_top) .torso else .head;
}

pub fn zoneDamage(spec: weapons.Spec, dist: f32, rel_y: f32, health: f32) f32 {
    if (spec.class != .sniper) return shotDamage(spec, dist);

    return weapons.zoneHit(spec, weapons.gunDamage(spec, .common, 1), dist, zoneAt(rel_y), health);
}

pub fn cadence(spec: weapons.Spec, roll_01: f32) f32 {
    return @max(spec.interval, 0.09) * (1.6 + roll_01 * 0.8);
}

fn facing(o: Other, eye: Vec3) bool {
    const back = eye.sub(o.center);
    const flat = back.flatLength();

    return flat > 0.01 and (back.x * o.look.x + back.z * o.look.z) / flat > 0.94;
}

fn hidden(pieces: []const map.Piece, from: ?Vec3, head: Vec3, rays: *u32) bool {
    const at = from orelse return true;
    const to = head.sub(at);
    const len = @max(to.length(), 0.01);

    rays.* += 1;

    return movement.raycast(pieces, at, to.scale(1 / len), len - 0.3) != null;
}

fn reloadBelow(spec: weapons.Spec, share: f32) u16 {
    return @intFromFloat(@as(f32, @floatFromInt(spec.mag)) * share);
}

fn flatUnit(v: Vec3) Vec3 {
    const l = v.flatLength();

    return if (l > 0.0001) .{ .x = v.x / l, .z = v.z / l } else .{};
}

fn dropAt(pieces: []const map.Piece, at: Vec3, from_y: f32) bool {
    const ground = terrain.height(at.x, at.z);

    if (ground >= from_y - 5) return false;

    if (ground > from_y - safe_drop and ground > movement.kill_y + 6 and !movement.adrift(pieces, .{ .x = at.x, .y = ground, .z = at.z })) return false;

    return movement.raycast(pieces, at.add(.{ .y = 1 }), .{ .y = -1 }, 7) == null;
}

pub fn edgeAhead(pieces: []const map.Piece, pos: Vec3, input: movement.Input) bool {
    const fwd = math.flatDir(input.yaw);
    const side = fwd.cross(math.up);
    const wish = fwd.scale(input.forward).add(side.scale(input.right));

    if (wish.flatLength() < 0.1) return false;

    return dropAt(pieces, pos.add(wish.normalize().scale(1.8)), pos.y);
}

fn lean(in: *movement.Input, way: Vec3, yaw: f32) void {
    const fwd = math.flatDir(yaw);

    in.forward = std.math.clamp(way.dot(fwd), -1, 1);
    in.right = std.math.clamp(way.dot(fwd.cross(math.up)), -1, 1);
}

const swing_gain: f32 = 16;
const swing_push: f32 = 14;

pub fn swing(speed: *f32, current: f32, target: f32, dt: f32, rate: f32) f32 {
    const tau = std.math.pi * 2;
    const diff = @mod(target - current + std.math.pi, tau) - std.math.pi;
    const push = rate * swing_push;
    const gap = @abs(diff);
    const want = std.math.sign(diff) * @min(rate, @min(gap * swing_gain, @sqrt(2 * push * gap) * 0.8));

    speed.* += std.math.clamp(want - speed.*, -push * dt, push * dt);

    const step = speed.* * dt;

    return if (step * diff > 0 and @abs(step) > gap) current + diff else current + step;
}

pub fn turnToward(current: f32, target: f32, max_step: f32) f32 {
    const tau = std.math.pi * 2;
    const diff = @mod(target - current + std.math.pi, tau) - std.math.pi;

    return current + std.math.clamp(diff, -max_step, max_step);
}

test {
    _ = weapons;
}

test "personalities differ across slots" {
    var seen: [3]bool = @splat(false);

    for (0..6) |s| seen[@backingInt(persona(s).trait)] = true;

    try std.testing.expect(seen[0] and seen[1] and seen[2]);
    try std.testing.expect(persona(0).retreat_hp != persona(1).retreat_hp);
}

test "weapon bands put shotguns close and scoped rifles far" {
    const p = persona(1);

    for (weapons.specs) |s| {
        const b = band(s, p);

        try std.testing.expect(b.near <= b.far);

        if (s.class == .shotgun) try std.testing.expect(b.far < 12);
        if (s.look.optic == .scope12) try std.testing.expect(b.near > 15);
    }
}

test "bot sniper shots are lethal on the torso and head only, and other guns keep their damage" {
    const ranger = weapons.specs[comptime weapons.indexOf("Ranger")];
    const liner = weapons.specs[comptime weapons.indexOf("Liner")];

    try std.testing.expectEqual(weapons.Zone.legs, zoneAt(0.3));
    try std.testing.expectEqual(weapons.Zone.torso, zoneAt(1.0));
    try std.testing.expectEqual(weapons.Zone.head, zoneAt(1.6));
    try std.testing.expect(zoneDamage(ranger, 30, 1.0, 100) >= 100);
    try std.testing.expect(zoneDamage(ranger, 30, 1.6, 100) >= 100);
    try std.testing.expect(zoneDamage(ranger, 30, 0.3, 100) < 100);
    try std.testing.expectEqual(shotDamage(liner, 30), zoneDamage(liner, 30, 1.6, 100));
    try std.testing.expectEqual(@as(f32, 0), zoneDamage(ranger, ranger.range + 1, 1.0, 100));
}

test "a sniper must hold its aim before it counts as scoped" {
    const ranger = weapons.specs[comptime weapons.indexOf("Ranger")];
    const liner = weapons.specs[comptime weapons.indexOf("Liner")];
    var m: Mind = .{};

    try std.testing.expect(!m.scoped(ranger));
    try std.testing.expect(m.scoped(liner));

    m.scope = scope_s;

    try std.testing.expect(m.scoped(ranger));
}
