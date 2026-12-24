const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const net_mod = @import("net.zig");
const audio = @import("audio.zig");
const dronemode = @import("dronemode.zig");
const dronereplay = @import("dronereplay.zig");
const dronematch = @import("dronematch.zig");
const dronemodels = @import("dronemodels.zig");
const strikeart = @import("strikeart.zig");

const net = shared.net;
const dr = shared.droneroom;
const drone = shared.drone;
const math = shared.math;
const strike = shared.dronestrike;
const Vec3 = math.Vec3;
const Game = game_mod.Game;

const ring = 8;
const delay_ms: f64 = 100;
const send_gap: f64 = 1.0 / 30.0;

var states: [ring]dr.State = @splat(.{});
var arrived: [ring]f64 = @splat(0);
var head: usize = 0;
var stored: usize = 0;
var seq: u16 = 0;
var pending: [dr.max_shots]dr.Shot = @splat(.{});
var pending_count: usize = 0;
var last_event: u16 = 0;
var events_known = false;
var my_life: u8 = 0;
var life_known = false;
var sent_at: f64 = 0;
var names: [dr.slots][net.name_len]u8 = @splat(@splat(0));
var was_results = false;
var goals: [strike.max_targets]Vec3 = @splat(.{});
var goal_yaw: [strike.max_targets]f32 = @splat(0);
var strike_known = false;

pub fn reset() void {
    stored = 0;
    head = 0;
    seq = 0;
    pending_count = 0;
    events_known = false;
    life_known = false;
    was_results = false;
    strike_known = false;
    names = @splat(@splat(0));
}

fn you() usize {
    return if (stored > 0) states[head].you else 0;
}

pub fn localOf(slot: usize) usize {
    const me = you();

    if (slot == me) return 0;

    if (slot == 0) return me;

    return slot;
}

pub fn nameOf(local: usize) []const u8 {
    const slot = localOf(local);
    const n = &names[slot];

    if (n[0] == 0) return net.callsigns[slot % net.callsigns.len];

    return net.nameSlice(n);
}

pub fn onState(r: *net.Reader, now: f64) void {
    const next = (head + 1) % ring;
    const s = &states[next];

    dr.State.read(r, s);

    if (!r.ok) return;

    if (stored > 0 and s.time <= states[head].time) return;

    arrived[next] = now;
    head = next;
    stored = @min(stored + 1, ring);

    if (s.named) names = s.names;
    if (s.has_strike) mirror(&s.strike);

    var keep: usize = 0;

    for (pending[0..pending_count]) |p| {
        if (net.newer(p.seq, s.ack)) {
            pending[keep] = p;
            keep += 1;
        }
    }

    pending_count = keep;
}

fn mirror(net_strike: *const dr.Strike) void {
    const f = &dronematch.field;
    const fresh = !strike_known or f.count != net_strike.count;

    f.count = net_strike.count;
    f.escaped = net_strike.escaped;
    f.score = net_strike.score;
    f.placed = @splat(0);
    f.destroyed = @splat(0);

    for (net_strike.targets[0..net_strike.count], 0..) |n, i| {
        const t = &f.targets[i];
        const was_dead = t.dead;
        const keep_pos = t.pos;
        const keep_yaw = t.yaw;

        strike.unpack(n, t);
        goals[i] = t.pos;
        goal_yaw[i] = t.yaw;

        if (!fresh and t.moving) {
            t.pos = keep_pos;
            t.yaw = keep_yaw;
        }

        if (t.dead and !was_dead) t.burn = 0;

        if (!t.used) continue;

        f.placed[@backingInt(t.kind)] += 1;

        if (t.dead) f.destroyed[@backingInt(t.kind)] += 1;
    }

    if (fresh) strikeart.prepare(f);

    strike_known = true;
}

fn glide(dt: f32) void {
    const f = &dronematch.field;
    const k = @min(1, dt * 8);

    for (f.targets[0..f.count], 0..) |*t, i| {
        if (!t.used) continue;

        t.pos = t.pos.lerp(goals[i], k);
        t.yaw += wrap(goal_yaw[i] - t.yaw) * k;
        t.flash = @max(0, t.flash - dt);

        if (t.dead) t.burn += dt;
    }
}

pub fn shot(kind: dr.ShotKind, from: Vec3, dir: Vec3) void {
    seq +%= 1;

    if (pending_count == pending.len) {
        std.mem.copyForwards(dr.Shot, pending[0 .. pending.len - 1], pending[1..]);
        pending_count -= 1;
    }

    pending[pending_count] = .{ .seq = seq, .kind = kind, .from = from, .dir = dir };
    pending_count += 1;
}

fn sample(slot: usize, now: f64) ?dr.Pilot {
    if (stored == 0) return null;

    const latest = &states[head];
    const est = @as(f64, @floatFromInt(latest.time)) + (now - arrived[head]) * 1000;
    const want = est - delay_ms;
    var newer: ?*const dr.Pilot = null;
    var newer_t: f64 = 0;
    var older: ?*const dr.Pilot = null;
    var older_t: f64 = 0;

    for (0..stored) |back| {
        const idx = (head + ring - back) % ring;
        const s = &states[idx];
        const t: f64 = @floatFromInt(s.time);
        const p = find(s, slot) orelse continue;

        if (t >= want) {
            newer = p;
            newer_t = t;
        } else {
            older = p;
            older_t = t;

            break;
        }
    }

    const b = newer orelse return if (older) |o| o.* else null;
    const a = older orelse return b.*;

    if (a.life != b.life or newer_t <= older_t) return b.*;

    const k: f32 = @floatCast(std.math.clamp((want - older_t) / (newer_t - older_t), 0, 1));
    var out = b.*;

    out.pos = a.pos.lerp(b.pos, k);
    out.yaw = a.yaw + wrap(b.yaw - a.yaw) * k;
    out.roll = a.roll + (b.roll - a.roll) * k;
    out.tilt = a.tilt + (b.tilt - a.tilt) * k;

    return out;
}

fn wrap(a: f32) f32 {
    return @mod(a + std.math.pi, 2 * std.math.pi) - std.math.pi;
}

fn find(s: *const dr.State, slot: usize) ?*const dr.Pilot {
    for (s.pilots[0..s.count]) |*p| {
        if (p.slot == slot) return p;
    }

    return null;
}

fn events(g: *Game) void {
    const s = &states[head];
    var i: usize = s.event_count;

    while (i > 0) {
        i -= 1;

        const e = s.events[i];

        if (events_known and !net.newer(e.id, last_event)) continue;

        play(g, e);
    }

    if (s.event_count > 0) {
        last_event = s.events[0].id;
        events_known = true;
    }
}

fn play(g: *Game, e: dr.Event) void {
    const me = you();
    const a = localOf(e.a);

    switch (e.kind) {
        .shot => {
            if (e.a != me) {
                g.tracers.spawn(.{ .from = e.from, .to = e.to, .life = 0.06 });
                dronereplay.trace(e.from, e.to);
                audio.cue(.drone_zap, e.from, 0.7, 1);
            }

            if (e.a == me and e.b != 255) {
                g.hit_marker = 0.15;
                audio.cue(.hitmark, null, 0.45, 1.05);
            }

            if (e.b == me and e.a != me) {
                const to = e.from.sub(dronemode.state.pos);

                g.hurt_flash = 0.4;
                g.hurt_dir = std.math.atan2(to.x, to.z) - g.yaw;
            }
        },
        .launch => if (e.a != me) dronematch.launch(a, e.from, e.to.sub(e.from).normalize()),
        .blast => {
            if (e.a == dr.nobody) return dronematch.bigBlast(g, e.from, @max(2, (e.to.y - e.from.y) * 0.6));

            g.explosions.spawn(.{ .pos = e.from, .radius = 2.6, .life = 0.8, .total = 0.8, .fire = true });
            audio.cue(.boom1, e.from, 1.1, 1);
        },
        .flak => dronematch.groundEvent(g, .{ .kind = .tracer, .target = e.a, .from = e.from, .to = e.to }),
        .shell => dronematch.groundEvent(g, .{ .kind = .shell, .target = e.a, .from = e.from, .to = e.to }),
        .wreck => {
            if (e.b < dronematch.field.count) dronematch.groundEvent(g, .{ .kind = .wreck, .target = e.b, .by = if (e.a < dr.slots) @intCast(localOf(e.a)) else e.a, .from = e.from, .to = e.to, .radius = strike.spec(dronematch.field.targets[e.b].kind).radius });

            if (e.a == me) g.hit_marker = 0.35;
        },
        .detonate => {
            if (e.a != me) dronematch.bigBlast(g, e.from, 4.5);
        },
        .kill => {
            const v = localOf(e.b);

            if (e.b != me) dronematch.blast(g, e.from);

            if (e.a == me and e.b != me) g.hit_marker = 0.35;

            dronematch.noteKill(a, v);
        },
        _ => {},
    }
}

pub fn frame(g: *Game, dt: f32) void {
    const now = net_mod.wallNow();

    if (stored == 0) return send(now);

    const s = &states[head];
    const me = s.you;

    dronematch.online = true;
    dronematch.mode = s.mode;
    dronematch.wave = s.wave;
    dronematch.wave_left = s.foes;
    dronematch.lives = s.lives;
    dronematch.downs = s.downs;
    dronematch.outcome = s.outcome;
    dronematch.reason = s.reason;
    dronematch.timed = s.mode != .free and s.mode != .survival;
    dronematch.count = dr.slots;
    dronematch.scores = .{ s.scores[0], s.scores[1] };
    dronematch.limit = s.limit;
    dronematch.left = @as(f32, @floatFromInt(s.left_ds)) / 10;

    for (&dronematch.fighters) |*f| f.live = false;

    for (s.pilots[0..s.count]) |p| {
        const local = localOf(p.slot);
        const f = &dronematch.fighters[local];

        f.live = true;
        f.team = p.team;
        f.kills = p.kills;
        f.deaths = p.deaths;
        f.points = p.points;
        f.out = p.flags & dr.PilotFlag.out != 0;
        f.kind = dronemodels.fromCode(p.kind);

        if (p.slot == me) {
            own(g, p);

            continue;
        }

        const view = sample(p.slot, now) orelse p;

        f.state.pos = view.pos;
        f.state.prev = view.pos;
        f.state.vel = view.vel;
        f.state.yaw = view.yaw;
        f.state.pitch = view.pitch;
        f.state.roll = view.roll;
        f.state.tilt = view.tilt;
        drone.equip(&f.state, p.kind);
        f.state.health = @floatFromInt(view.health);
        f.state.shield = @floatFromInt(view.shield);
        f.state.destroyed = view.flags & dr.PilotFlag.destroyed != 0;
        f.state.boosting = view.flags & dr.PilotFlag.boosting != 0;
        f.spin = @mod(f.spin + 0.7 + f.state.speed() * 0.025, std.math.tau);
        f.seen = true;
    }

    events(g);
    glide(dt);

    const results = s.phase == .results;

    if (results and !was_results) dronematch.finishOnline();

    if (!results and was_results) dronematch.phase = .live;

    was_results = results;
    send(now);
}

fn own(g: *Game, p: dr.Pilot) void {
    const st = &dronemode.state;
    const gone = p.flags & dr.PilotFlag.destroyed != 0;

    if (!life_known or p.life != my_life) {
        life_known = true;
        my_life = p.life;

        if (!gone) {
            drone.reset(st, p.pos, p.yaw);
            dronematch.equipPlayer();
            g.yaw = p.yaw;
            g.pitch = 0;
            dronemode.fresh(g);
            g.prev_pos = p.pos;
        }

        return;
    }

    if (gone and !st.destroyed) {
        st.destroyed = true;
        st.health = 0;
        dronematch.killed(g, 0, 0);

        return;
    }

    if (gone) return;

    st.health = @floatFromInt(p.health);
    st.shield = @floatFromInt(p.shield);
}

fn send(now: f64) void {
    if (now - sent_at < send_gap) return;

    sent_at = now;

    const st = dronemode.state;
    var in: dr.Input = .{
        .time = net_mod.clockMs(),
        .pos = st.pos,
        .vel = st.vel,
        .yaw = st.yaw,
        .pitch = st.pitch,
        .roll = st.roll,
        .tilt = st.tilt,
        .life = my_life,
        .kind = dronemodels.code(dronemode.kind),
        .shot_count = @intCast(pending_count),
    };

    if (st.boosting) in.flags |= dr.InFlag.boost;
    if (st.destroyed) in.flags |= dr.InFlag.crashed;

    @memcpy(in.shots[0..pending_count], pending[0..pending_count]);
    net_mod.droneSend(in);
}
