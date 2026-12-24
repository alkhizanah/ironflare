const std = @import("std");
const shared = @import("shared");
const room = @import("room.zig");

const net = shared.net;
const math = shared.math;
const rules = shared.parry;
const flight = shared.flight;
const movement = shared.movement;
const weapons = shared.weapons;
const world = shared.world;
const team = shared.team;
const Vec3 = math.Vec3;
const Room = room.Room;
const Ent = room.Ent;
const Flight = flight.Flight;

const skill: rules.Skill = .normal;
const forget_ticks: u32 = 90;
const watch_reach: f32 = 2.5;
const lag_fall_ms: f32 = 0.5;
const tick_ms: f32 = @floatCast(net.tick_ms);

pub const StrikeKind = enum { bullet, melee, other };

pub const Strike = struct {
    from: u8,
    to: u8,
    from_token: u32 = 0,
    to_token: u32 = 0,
    kind: StrikeKind = .other,
    amount: f32,
    head: bool = false,
    group: u64 = 0,
    shot: u16 = 0,
    at: u32 = 0,
    due: u64 = 0,
};

pub const State = struct {
    flights: [48]Flight = @splat(.{}),
    booms: [48]net.Event = @splat(.{}),
    strikes: [96]Strike = undefined,
    strike_count: usize = 0,
    next_id: u16 = 1,
    caught: u32 = 0,
    refused: u32 = 0,
    blocked: u32 = 0,
};

pub fn clear(r: *Room) void {
    r.duel = .{ .next_id = r.duel.next_id };
}

pub fn hear(e: *Ent, seen: u32, now_ms: u32) void {
    if (seen == 0) return;

    const sample: f32 = @floatFromInt(now_ms -| seen);

    e.lag = std.math.clamp(@max(sample, e.lag - lag_fall_ms), 1, 1000);
}

fn holdTicks(e: Ent) u64 {
    return @intFromFloat(@ceil(rules.holdMs(e.lag) / tick_ms));
}

fn clamped(r: *const Room, at: u32) u32 {
    const now_ms = r.time();

    return std.math.clamp(at, now_ms -| @as(u32, rules.look_back_ms), now_ms);
}

fn onFoot(e: Ent) bool {
    return e.used and e.alive and e.spawned and e.ride.kind == net.RideKind.none;
}

fn lookOf(e: Ent) Vec3 {
    return math.lookDir(e.yaw, e.pitch);
}

fn chest(e: Ent) Vec3 {
    return e.pos.add(.{ .y = 1.2 });
}

fn clearWay(from: Vec3, to: Vec3) bool {
    const way = to.sub(from);
    const len = way.length();

    if (len < 0.6) return true;

    return movement.raycast(world.pieces, from, way.scale(1 / len), len - 0.5) == null;
}

pub fn press(r: *Room, slot: usize, touch: bool, at: u32) void {
    const e = &r.ents[slot];

    if (r.phase == .results or !onFoot(e.*)) return;

    if (e.swat.press(touch, clamped(r, at))) e.swing = !e.swing;
}

fn find(r: *Room, owner: u8, id: u16) ?*Flight {
    var best: ?*Flight = null;

    for (&r.duel.flights) |*f| {
        if (f.phase == .free or f.owner != owner or f.id != id) continue;
        if (best == null or f.active()) best = f;
    }

    return best;
}

fn add(r: *Room, f: Flight) *Flight {
    var pick = &r.duel.flights[0];

    for (&r.duel.flights) |*o| {
        if (o.phase == .free) {
            pick = o;

            break;
        }

        if (pick.active() and !o.active()) pick = o else if (pick.active() == o.active() and o.age > pick.age) pick = o;
    }

    pick.* = f.begin();

    return pick;
}

pub fn fired(r: *Room, slot: u8, ev: net.Event) void {
    if (ev.what == net.Shot.fireball or ev.id == 0) return;

    if (find(r, slot, ev.id)) |old| old.phase = .free;

    _ = add(r, .{
        .phase = .flying,
        .owner = slot,
        .id = ev.id,
        .kind = if (ev.what == net.Shot.rocket) .rocket else .grenade,
        .pos = ev.pos,
        .vel = ev.vel,
        .life = ev.life,
        .gravity = ev.gravity,
        .damage = ev.damage,
        .splash = ev.radius,
        .knockback = ev.knockback,
    });
}

fn watchTicks(r: *const Room, f: *const Flight, at: Vec3) u64 {
    var ticks: u64 = 0;

    for (r.ents, 0..) |e, i| {
        if (e.bot or i == f.owner or !onFoot(e)) continue;

        const reach = rules.reach(f.kind) + watch_reach;

        if (e.center().distance(at) > reach and e.center().distance(f.pos) > reach) continue;

        ticks = @max(ticks, holdTicks(e));
    }

    return ticks;
}

fn finish(f: *Flight, phase: flight.Phase) void {
    f.phase = phase;
    f.ended = 0;
}

fn indexOf(r: *const Room, f: *const Flight) usize {
    return (@intFromPtr(f) - @intFromPtr(&r.duel.flights[0])) / @sizeOf(Flight);
}

fn end(r: *Room, f: *Flight, ev: net.Event) void {
    const wait = watchTicks(r, f, ev.pos);

    f.stopped = f.stopped orelse f.age;
    f.at = ev.pos;
    r.duel.booms[indexOf(r, f)] = ev;

    if (wait > 0) {
        f.phase = .ending;
        f.due = r.tick + wait;

        return;
    }

    release(r, f);
}

fn release(r: *Room, f: *Flight) void {
    finish(f, .done);
    r.pushEvent(r.duel.booms[indexOf(r, f)]);

    if (f.served) blast(r, f);
}

fn blast(r: *Room, f: *const Flight) void {
    for (r.ents, 0..) |e, i| {
        if (!onFoot(e) or !team.hostile(r.mode, f.owner, @intCast(i))) continue;

        const share = weapons.splashFalloff(e.center().distance(f.at), f.splash);

        if (share > 0) r.damage(i, f.damage * share, f.owner, false);
    }
}

pub fn boomed(r: *Room, slot: u8, ev: net.Event) void {
    const f = find(r, slot, ev.id) orelse return r.pushEvent(ev);

    if (f.phase == .flying) end(r, f, ev);
}

fn whatOf(kind: rules.Kind) u8 {
    return if (kind == .rocket) net.Shot.rocket else net.Shot.grenade;
}

fn announce(r: *Room, f: *const Flight, from: u8, old: u16) void {
    r.pushEvent(.{
        .kind = .back,
        .slot = f.owner,
        .id = f.id,
        .what = whatOf(f.kind),
        .pos = f.pos,
        .vel = f.vel,
        .radius = f.splash,
        .gravity = f.gravity,
        .life = f.life,
        .damage = f.damage,
        .knockback = f.knockback,
        .from = from,
        .old = old,
        .rally = f.rally,
        .lived = f.lived,
    });
}

pub fn claim(r: *Room, slot: u8, ev: net.Event, body: Vec3) void {
    const f = accepted(r, slot, ev, body) orelse {
        r.duel.refused += 1;
        _ = add(r, .{ .phase = .refused, .owner = slot, .id = ev.id });
        r.pushEvent(.{ .kind = .deny, .slot = slot, .id = ev.id, .from = ev.from, .old = ev.old });

        return;
    };
    const look = math.lookDir(ev.yaw, ev.pitch);
    const eye = body.add(.{ .y = movement.eye_height });
    const sight = movement.raycast(world.pieces, eye, look, rules.sight_reach);
    const own_way = rules.thrown(f.kind, f.rally +| 1, ev.pos, eye, look, if (sight) |h| h.t else null);
    const way = if (ev.vel.distance(own_way) < own_way.length() * 0.2 and ev.vel.length() < own_way.length() * 1.05) ev.vel else own_way;
    const next = f.turned(slot, ev.id, ev.pos, @as(f32, @floatFromInt(ev.age_ms)) / 1000, way);

    finish(f, .returned);
    r.duel.caught += 1;
    announce(r, add(r, next), ev.from, ev.old);
}

fn accepted(r: *Room, slot: u8, ev: net.Event, body: Vec3) ?*Flight {
    const e = &r.ents[slot];

    if (r.phase == .results or !onFoot(e.*) or ev.id == 0 or find(r, slot, ev.id) != null) return null;

    const f = find(r, ev.from, ev.old) orelse return null;

    if (!f.active()) return null;

    const age_ms: f32 = @floatFromInt(ev.age_ms);
    const age = age_ms / 1000;
    const behind = f.seconds() * 1000 - age_ms;

    if (behind < -rules.early_ms or behind > rules.look_back_ms + rules.loose_ms * 2) return null;

    if (f.stopped) |s| if (age > @as(f32, @floatFromInt(s + 3)) * movement.dt) return null;

    if (!rules.free(f.owner == slot, age + 0.02) or !rules.returnable(f.kind, f.lived - behind / 1000 - 0.05)) return null;

    if (ev.pos.distance(f.placeAt(age)) > f.slack()) return null;

    const middle = body.add(.{ .y = movement.height / 2 });
    const look = math.lookDir(ev.yaw, ev.pitch);
    const to = middle.sub(ev.pos);
    const near = ev.pos.add(to.normalize().scale(@min(rules.loose_reach, to.length())));

    if (!rules.reachable(f.kind, middle, look, near, f.vel.scale(0.034)) or !clearWay(body.add(.{ .y = movement.eye_height }), near)) return null;

    if (!e.swat.take(f.kind, clamped(r, ev.at))) return null;

    return f;
}

fn couldParry(e: Ent, s: Strike, from: Vec3) bool {
    if (e.bot or s.kind == .other or !onFoot(e)) return false;

    const way = e.center().sub(from);
    const flat = (Vec3{ .x = way.x, .z = way.z }).normalize();

    return flat.neg().dot(math.flatDir(e.yaw)) > -0.3;
}

pub fn strike(r: *Room, asked: Strike) void {
    var s = asked;
    const e = r.ents[s.to];

    s.at = r.time();
    s.due = r.tick;
    s.from_token = r.ents[s.from].token;
    s.to_token = e.token;

    if (couldParry(e, s, r.ents[s.from].eye())) s.due += holdTicks(e);

    if (s.shot != 0) if (find(r, s.from, s.shot)) |f| switch (f.phase) {
        .returned, .refused => return,
        .ending => s.due = @max(s.due, f.due + 1),
        else => {},
    };

    if (s.due <= r.tick) return settle(r, s);

    if (s.group != 0) for (r.duel.strikes[0..r.duel.strike_count]) |*o| {
        if (o.group != s.group or o.to != s.to or o.from != s.from) continue;

        o.amount += s.amount;
        o.head = o.head or s.head;

        return;
    };

    if (r.duel.strike_count == r.duel.strikes.len) {
        const first = r.duel.strikes[0];

        dropFirst(r);
        settle(r, first);
    }

    r.duel.strikes[r.duel.strike_count] = s;
    r.duel.strike_count += 1;
}

fn dropFirst(r: *Room) void {
    const d = &r.duel;

    std.mem.copyForwards(Strike, d.strikes[0 .. d.strike_count - 1], d.strikes[1..d.strike_count]);
    d.strike_count -= 1;
}

fn settle(r: *Room, s: Strike) void {
    const e = &r.ents[s.to];
    const by = &r.ents[s.from];

    if (!e.used or !e.alive or e.token != s.to_token or !by.used or by.token != s.from_token) return;

    if (s.shot != 0) if (find(r, s.from, s.shot)) |f| {
        if (f.phase == .returned or f.phase == .refused) return;
    };

    if (stopped(r, s)) return;

    r.damage(s.to, if (s.head) @max(s.amount, e.hp) else s.amount, s.from, s.head);
}

fn stopped(r: *Room, s: Strike) bool {
    const e = &r.ents[s.to];
    const by = r.ents[s.from];

    if (e.bot or s.kind == .other or !onFoot(e.*) or r.phase == .results) return false;

    const look = lookOf(e.*);

    if (!rules.faces(look, e.center().sub(by.eye()))) return false;

    if (s.kind == .melee) {
        if (!e.swat.take(.melee, s.at)) return false;

        tellBlock(r, s, false);

        return true;
    }

    const again = e.swat.swat.caught == .bullet and e.swat.swat.shot == s.group;

    if (!e.swat.takeShot(s.group, s.at)) return false;

    if (again) return true;

    const bounced = rules.ricochets(look, e.eye(), if (e.view == 0) chest(by) else r.rewind(s.from, e.view).add(.{ .y = 1.2 }));

    tellBlock(r, s, bounced);

    if (bounced) r.damage(s.from, rules.ricochetDamage(s.amount), s.to, false);

    return true;
}

fn tellBlock(r: *Room, s: Strike, bounced: bool) void {
    const e = r.ents[s.to];

    r.duel.blocked += 1;
    r.pushEvent(.{
        .kind = .block,
        .slot = s.to,
        .what = @backingInt(@as(rules.Kind, if (s.kind == .melee) .melee else .bullet)),
        .pos = e.eye().add(lookOf(e).scale(0.8)).add(.{ .y = -0.2 }),
        .from = s.from,
        .rally = @intFromBool(bounced),
    });
}

pub fn step(r: *Room) void {
    for (&r.ents) |*e| {
        if (e.used and e.bot) e.swat.swat.step(movement.dt);
    }

    for (&r.duel.flights) |*f| {
        switch (f.phase) {
            .free => {},
            .done, .returned, .refused => {
                f.ended += 1;

                if (f.ended > forget_ticks) f.phase = .free;
            },
            .ending => {
                _ = f.step(world.pieces, &.{});

                if (r.tick >= f.due) release(r, f);
            },
            .flying => fly(r, f),
        }
    }

    var kept: usize = 0;
    const waiting = r.duel.strike_count;
    var due: [96]Strike = undefined;
    var count: usize = 0;

    for (r.duel.strikes[0..waiting]) |s| {
        if (s.due <= r.tick) {
            due[count] = s;
            count += 1;
        } else {
            r.duel.strikes[kept] = s;
            kept += 1;
        }
    }

    r.duel.strike_count = kept;

    for (due[0..count]) |s| settle(r, s);
}

fn fly(r: *Room, f: *Flight) void {
    if (f.stopped == null and rules.returnable(f.kind, f.lived) and byBot(r, f)) return;

    var bodies: [net.max_slots]Vec3 = undefined;
    var count: usize = 0;

    if (f.served) for (r.ents, 0..) |e, i| {
        if (!onFoot(e) or !team.hostile(r.mode, f.owner, @intCast(i))) continue;

        bodies[count] = if (e.bot) chest(e) else e.center();
        count += 1;
    };

    const at = f.step(world.pieces, bodies[0..count]);

    if (f.served) {
        if (at) |spot| end(r, f, .{ .kind = .boom, .slot = f.owner, .id = f.id, .what = whatOf(f.kind), .pos = spot, .radius = f.splash, .damage = f.damage, .knockback = f.knockback });

        return;
    }

    if (f.stopped) |s| if (f.age > s + net.tick_hz) finish(f, .done);
}

fn byBot(r: *Room, f: *Flight) bool {
    const travel = f.vel.scale(movement.dt);

    for (&r.ents, 0..) |*b, i| {
        if (!b.bot or !onFoot(b.*) or !team.hostile(r.mode, f.owner, @intCast(i))) continue;

        const facing = math.flatDir(b.yaw);
        const body = b.center();
        const s = &b.swat.swat;

        if (s.openFor(f.kind) and s.age >= rules.wind_s and rules.reachable(f.kind, body, facing, f.pos, travel)) {
            _ = s.take(f.kind);
            botReturn(r, f, @intCast(i));

            return true;
        }

        const bit = @as(u16, 1) << @intCast(i);

        if (f.asked & bit != 0 or !rules.reachable(f.kind, body, facing, f.pos, f.vel.scale(rules.lead_s))) continue;

        f.asked |= bit;

        if (r.rand() >= rules.botChance(f.kind, skill, f.rally) or !clearWay(b.eye(), f.pos) or !s.press(false)) continue;

        b.fire_cd = @max(b.fire_cd, rules.swing_s);
        b.swing = !b.swing;
    }

    return false;
}

fn targetOf(r: *const Room, bot: usize, owner: u8) Vec3 {
    const b = r.ents[bot];

    for ([_]u8{ owner, b.foe }) |i| {
        if (i < r.ents.len and i != bot and r.ents[i].used and r.ents[i].alive and r.ents[i].spawned) return r.ents[i].center();
    }

    return b.center().add(math.flatDir(b.yaw).scale(12));
}

fn botReturn(r: *Room, f: *Flight, bot: u8) void {
    const off = rules.botMiss(skill);
    const spot = targetOf(r, bot, f.owner).add(.{ .x = (r.rand() - 0.5) * 2 * off, .z = (r.rand() - 0.5) * 2 * off });
    const pace = rules.speed(f.kind, f.rally +| 1);
    const way = if (f.kind == .grenade) rules.lob(f.pos, spot, pace, f.gravity) else spot.sub(f.pos).normalize().scale(pace);
    const id = r.duel.next_id;

    r.duel.next_id = if (id == std.math.maxInt(u16)) 1 else id + 1;

    var next = f.turned(bot, id, f.pos, f.seconds(), way);

    next.served = true;
    finish(f, .returned);
    r.duel.caught += 1;

    const from = f.owner;
    const old = f.id;

    announce(r, add(r, next), from, old);
}

const expect = std.testing.expect;
const expectEqual = std.testing.expectEqual;
const tall: f32 = 400;

const Duel = struct {
    r: *Room,
    a: u8,
    b: u8,
    lag: [2]u32 = .{ 0, 0 },
    seq: [2]u16 = .{ 0, 0 },
    hit: [2]u16 = .{ 0, 0 },

    fn init(gap: f32) !Duel {
        world.reset(std.heap.page_allocator);

        const r = try std.testing.allocator.create(Room);

        r.* = .{ .code = 900, .empty_since = 0, .prng = std.Random.DefaultPrng.init(9), .fill = 0, .minutes = 10 };

        const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 0, 1, 0).?;
        const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 0, 2, 0).?;
        var d: Duel = .{ .r = r, .a = @intCast(a), .b = @intCast(b) };

        for ([_]usize{ a, b }) |i| r.onInput(i, r.ents[i].addr, .{ .time = 1, .pos = .{ .y = 2 } }, 0);

        d.place(d.a, .{ .y = tall }, 0);
        d.place(d.b, .{ .y = tall, .z = gap }, std.math.pi);
        d.wait(60);

        return d;
    }

    fn drop(d: Duel) void {
        std.testing.allocator.destroy(d.r);
    }

    fn place(d: *Duel, slot: u8, pos: Vec3, yaw: f32) void {
        d.r.ents[slot].pos = pos;
        d.r.ents[slot].yaw = yaw;
        d.r.ents[slot].pitch = 0;
        d.r.ents[slot].grace = 5;
    }

    fn who(d: Duel, slot: u8) usize {
        return if (slot == d.a) 0 else 1;
    }

    fn seen(d: Duel, slot: u8) u32 {
        return d.r.time() - d.lag[d.who(slot)];
    }

    fn send(d: *Duel, slot: u8, ev: ?net.Event, hit: ?net.Hit, weapon: u8) void {
        const e = d.r.ents[slot];
        var in: net.Input = .{ .time = 5, .seen = if (d.lag[d.who(slot)] == 0) 0 else d.seen(slot), .pos = e.pos, .yaw = e.yaw, .pitch = e.pitch, .weapon = weapon, .shots = e.shots };

        if (ev) |x| {
            d.seq[d.who(slot)] += 1;
            in.events[0] = x;
            in.events[0].seq = d.seq[d.who(slot)];
            in.event_count = 1;
        }

        if (hit) |x| {
            d.hit[d.who(slot)] += 1;
            in.hits[0] = x;
            in.hits[0].id = d.hit[d.who(slot)];
            in.hit_count = 1;
        }

        d.r.onInput(slot, e.addr, in, 0);
    }

    fn wait(d: *Duel, ticks: u32) void {
        for (0..ticks) |_| {
            for (&d.r.ents) |*e| {
                if (!e.bot) e.seen_at = 0;
            }

            d.r.step(0);
        }
    }

    fn fire(d: *Duel, slot: u8, id: u16, what: u8, way: Vec3) void {
        d.send(slot, .{ .kind = .fire, .id = id, .what = what, .pos = d.r.ents[slot].center().add(way.normalize().scale(0.4)), .vel = way, .life = 2.1, .damage = 110, .radius = 5, .knockback = 10 }, null, 0);
    }

    fn boom(d: *Duel, slot: u8, id: u16, target: u8) void {
        const at = d.r.ents[target].center();

        d.send(slot, .{ .kind = .boom, .id = id, .what = net.Shot.grenade, .pos = at, .radius = 5, .damage = 110 }, .{ .id = 0, .target = target, .amount = 110, .at = at, .head = false, .splash = true, .view = d.r.time(), .shot = id }, 0);
    }

    fn shoot(d: *Duel, slot: u8, target: u8, amount: f32, weapon: u8) void {
        d.send(slot, null, .{ .id = 0, .target = target, .amount = amount, .at = d.r.ents[target].center(), .head = false, .splash = false, .view = d.r.time() }, weapon);
    }

    fn swing(d: *Duel, slot: u8) void {
        d.send(slot, .{ .kind = .swing, .at = d.seen(slot) }, null, 0);
    }

    fn claimNow(d: *Duel, slot: u8, from: u8, old: u16, id: u16) void {
        const f = find(d.r, from, old).?;
        const e = d.r.ents[slot];
        const age = f.seconds() - @as(f32, @floatFromInt(d.lag[d.who(slot)])) / 1000;

        d.send(slot, .{ .kind = .claim, .id = id, .what = net.Shot.grenade, .pos = f.placeAt(age), .at = d.seen(slot), .age_ms = @intFromFloat(@max(0, age) * 1000), .yaw = e.yaw, .pitch = e.pitch, .from = from, .old = old }, null, 0);
    }

    fn near(d: *Duel, slot: u8, from: u8, id: u16, reach: f32) !void {
        for (0..240) |_| {
            const f = find(d.r, from, id).?;
            const age = f.seconds() - @as(f32, @floatFromInt(d.lag[d.who(slot)])) / 1000;

            if (age > 0 and f.placeAt(age).distance(d.r.ents[slot].center()) < reach) return;

            d.wait(1);
        }

        return error.NeverCame;
    }
};

test "an on time parry returns the grenade and the kill goes to the parrier" {
    var d = try Duel.init(12);

    defer d.drop();

    d.lag = .{ 40, 40 };
    d.fire(d.a, 7, net.Shot.grenade, .{ .z = 16 });
    try d.near(d.b, d.a, 7, 2.4);
    d.swing(d.b);
    d.claimNow(d.b, d.a, 7, 3);

    try expectEqual(@as(u32, 1), d.r.duel.caught);

    const back = find(d.r, d.b, 3).?;

    try expect(back.vel.z < -16 and back.rally == 1);

    const told = d.r.events[(d.r.event_total - 1) % d.r.events.len];

    try expectEqual(net.EventKind.back, told.kind);
    try expectEqual(d.b, told.slot);
    try expectEqual(d.a, told.from);
    try expectEqual(@as(u16, 7), told.old);

    d.boom(d.a, 7, d.b);
    d.wait(30);
    try expectEqual(@as(f32, 100), d.r.ents[d.b].hp);

    d.boom(d.b, 3, d.a);
    d.wait(30);
    try expect(!d.r.ents[d.a].alive);
    try expectEqual(@as(u32, 1), d.r.ents[d.b].kills);
    try expectEqual(@as(u32, 0), d.r.ents[d.a].kills);
}

test "a late parry, one behind the back, one out of reach and one with no press do not count" {
    for (0..4) |case| {
        var d = try Duel.init(12);

        defer d.drop();

        d.lag = .{ 40, 40 };
        d.fire(d.a, 7, net.Shot.grenade, .{ .z = 16 });

        if (case == 0) {
            try d.near(d.b, d.a, 7, 6.8);
            d.swing(d.b);
        }

        if (case == 1) d.r.ents[d.b].yaw = 0;

        try d.near(d.b, d.a, 7, if (case == 2) 5 else 2.4);

        if (case == 1 or case == 2) d.swing(d.b);

        d.claimNow(d.b, d.a, 7, 3);

        try expectEqual(@as(u32, 0), d.r.duel.caught);
        try expectEqual(@as(u32, 1), d.r.duel.refused);
        try expectEqual(net.EventKind.deny, d.r.events[(d.r.event_total - 1) % d.r.events.len].kind);

        d.boom(d.a, 7, d.b);
        d.wait(30);
        try expect(!d.r.ents[d.b].alive);

        d.r.ents[d.a].hp = 100;
        d.boom(d.b, 3, d.a);
        d.wait(30);
        try expect(d.r.ents[d.a].alive);
    }
}

test "a lagged player's parry still counts after the blast was reported, but only up to the cap" {
    for ([_]u32{ 40, 100, 160, 600 }) |lag| {
        var d = try Duel.init(12);

        defer d.drop();

        d.lag = .{ 40, lag };
        d.fire(d.a, 7, net.Shot.grenade, .{ .z = 16 });
        d.swing(d.b);
        d.wait(60);

        const f = find(d.r, d.a, 7).?;

        d.r.ents[d.b].pos = f.pos.add(.{ .y = -movement.height / 2, .z = 0.8 });
        d.boom(d.a, 7, d.b);

        const lag_ticks: u32 = @intFromFloat(@as(f32, @floatFromInt(lag)) / tick_ms);

        d.wait(lag_ticks);

        if (lag < 300) {
            try expect(d.r.ents[d.b].alive);
            d.swing(d.b);
            d.claimNow(d.b, d.a, 7, 3);
            d.wait(40);
            try expectEqual(@as(u32, 1), d.r.duel.caught);
            try expectEqual(@as(f32, 100), d.r.ents[d.b].hp);
        } else {
            try expect(!d.r.ents[d.b].alive);
        }
    }
}

test "two players rally one grenade and each return is faster" {
    var d = try Duel.init(9);

    defer d.drop();

    d.lag = .{ 50, 80 };
    d.fire(d.a, 1, net.Shot.grenade, .{ .z = 16 });

    var from = d.a;
    var id: u16 = 1;
    var last: f32 = 16;

    for (0..4) |i| {
        const to = if (from == d.a) d.b else d.a;
        const next: u16 = @intCast(20 + i);

        find(d.r, from, id).?.gravity = 0;
        find(d.r, from, id).?.vel.y = 0;
        try d.near(to, from, id, 2.4);
        d.swing(to);
        d.claimNow(to, from, id, next);

        const f = find(d.r, to, next) orelse return error.NoReturn;

        try expectEqual(@as(u8, @intCast(i + 1)), f.rally);
        try expect(f.phase == .flying and @abs(f.vel.z) > last);

        last = @abs(f.vel.z);
        from = to;
        id = next;
    }

    try expectEqual(@as(u32, 4), d.r.duel.caught);
}

test "a bullet or a knife is blocked by a press the server hears later, and an unblocked one still hurts" {
    const rifle = comptime weapons.indexOf("Liner");
    const knife = comptime weapons.indexOf("Machete");

    for ([_]u8{ rifle, knife }) |weapon| {
        for ([_]bool{ true, false }) |parried| {
            var d = try Duel.init(2);

            defer d.drop();

            d.lag = .{ 40, 100 };
            d.send(d.b, null, null, 0);

            const at = d.r.time();

            d.shoot(d.a, d.b, 40, weapon);
            try expectEqual(@as(f32, 100), d.r.ents[d.b].hp);
            d.wait(5);

            if (parried) d.send(d.b, .{ .kind = .swing, .at = at - 60 }, null, 0);

            d.wait(10);
            try expectEqual(@as(f32, if (parried) 100 else 60), d.r.ents[d.b].hp);

            const bounced = parried and weapon == rifle;

            try expectEqual(@as(f32, if (bounced) 100 - rules.ricochetDamage(40) else 100), d.r.ents[d.a].hp);
        }
    }
}

test "a press after the bullet landed or facing away does not block it" {
    const rifle = comptime weapons.indexOf("Liner");

    for ([_]bool{ true, false }) |away| {
        var d = try Duel.init(6);

        defer d.drop();

        d.lag = .{ 40, 80 };

        if (away) d.r.ents[d.b].yaw = 0;

        if (away) d.swing(d.b) else d.send(d.b, null, null, 0);

        d.shoot(d.a, d.b, 40, rifle);
        d.wait(4);

        if (!away) d.send(d.b, .{ .kind = .swing, .at = d.r.time() }, null, 0);

        d.wait(12);
        try expectEqual(@as(f32, 60), d.r.ents[d.b].hp);
    }
}

test "mashing parry against steady fire blocks less than a third" {
    const rifle = comptime weapons.indexOf("Liner");
    var d = try Duel.init(6);

    defer d.drop();

    d.lag = .{ 40, 40 };

    for (0..100) |_| {
        for (0..6) |_| {
            d.swing(d.b);
            d.wait(1);
        }

        d.r.ents[d.a].hp = 100;
        d.r.ents[d.b].hp = 100;
        d.shoot(d.a, d.b, 10, rifle);
    }

    try expect(d.r.duel.blocked > 5 and d.r.duel.blocked < 34);
}

test "server bots return grenades about as often as offline bots and their returns can kill" {
    var d = try Duel.init(300);

    defer d.drop();

    d.r.addBot();

    const bot: u8 = for (d.r.ents, 0..) |e, i| {
        if (e.used and e.bot) break @intCast(i);
    } else return error.NoBot;

    for ([_]u8{ net.Shot.grenade, net.Shot.rocket }) |what| {
        const kind: rules.Kind = if (what == net.Shot.rocket) .rocket else .grenade;
        var caught: f32 = 0;
        var hurt: u32 = 0;

        for (0..600) |i| {
            const b = &d.r.ents[bot];

            clear(d.r);
            b.alive = true;
            b.hp = 100;
            b.swat = .{};
            b.pos = .{ .y = tall, .z = 9 };
            b.yaw = std.math.pi;
            d.r.ents[d.a].alive = true;
            d.r.ents[d.a].hp = 100;
            fired(d.r, d.a, .{ .kind = .fire, .id = @intCast(i + 1), .what = what, .pos = .{ .y = tall + 1, .z = 0.5 }, .vel = .{ .z = 16 }, .life = 2.1, .damage = 110, .radius = 5 });

            for (0..140) |_| {
                d.r.tick += 1;
                step(d.r);
            }

            if (d.r.duel.caught > 0) caught += 1;
            if (d.r.ents[d.a].hp < 100) hurt += 1;
        }

        try std.testing.expectApproxEqAbs(rules.botChance(kind, skill, 0), caught / 600, 0.06);

        if (kind == .grenade) try expect(hurt > 20 and d.r.ents[bot].kills > 0);
    }
}
