const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const game_mod = @import("game.zig");
const tape = @import("dronetape.zig");
const dronehud = @import("dronehud.zig");
const dronemode = @import("dronemode.zig");
const dronematch = @import("dronematch.zig");
const dronemodels = @import("dronemodels.zig");
const dronecrash = @import("dronecrash.zig");
const dronefaction = @import("dronefaction.zig");
const cfg = @import("dronecfg.zig");

const math = shared.math;
const drone = shared.drone;
const movement = shared.movement;
const world = shared.world;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const View = game_mod.View;
const Cam = tape.Cam;

const max_notes = 192;
const max_traces = 2048;
const max_shots = 14;
const online_tail: f32 = 2.5;

pub const What = enum { kill, crash, blast, wreck };

const Note = struct { at: f32 = -1, what: What = .kill, pos: Vec3 = .{}, dir: Vec3 = .{}, normal: Vec3 = .{ .y = 1 }, who: u8 = 0, by: u8 = 255, size: f32 = 1.8 };

const Trace = struct { at: f32 = -1, from: Vec3 = .{}, to: Vec3 = .{} };

const Clip = enum { clip, split };

const Over = enum { none, title, stats };

const Shot = struct {
    kind: Clip = .clip,
    from: f32 = 0,
    to: f32 = 0,
    hot: f32 = -1,
    slow: f32 = 0.3,
    cam: Cam = .chase,
    other: Cam = .chase,
    place: Vec3 = .{},
    turn: f32 = 0,
    foe: tape.Foe = .{},
    over: Over = .none,
    line: [48]u8 = undefined,
    line_len: usize = 0,

    fn words(s: *const Shot) []const u8 {
        return s.line[0..s.line_len];
    }

    fn say(s: *Shot, comptime fmt: []const u8, args: anytype) void {
        s.line_len = (std.fmt.bufPrint(&s.line, fmt, args) catch return).len;
    }

    fn rate(s: *const Shot, at: f32) f32 {
        if (s.hot < 0) return 1;

        const off = at - s.hot;
        const near = if (off < 0) math.clamp01(1 + off / 0.4) else math.clamp01(1 - (off - 0.35) / 0.5);
        const ease = near * near * (3 - 2 * near);

        return tape.mixed(if (s.kind == .split) 0.85 else 1.1, s.slow, ease);
    }

    fn lasts(s: *const Shot) f32 {
        var at = s.from;
        var sum: f32 = 0;

        while (at < s.to and sum < 30) : (sum += 1.0 / 30.0) at += s.rate(at) / 30;

        return sum;
    }
};

pub var playing = false;

var notes: [max_notes]Note = @splat(.{});
var note_next: usize = 0;
var traces: [max_traces]Trace = @splat(.{});
var trace_next: usize = 0;
var round: dronemode.Flight = .{};
var spent_round = false;
var offered = false;

var shots: [max_shots]Shot = undefined;
var shot_count: usize = 0;
var shot: usize = 0;
var reel_from: usize = 0;
var head: f32 = 0;
var speed: f32 = 1;
var dip: f32 = 0;
var spin: f32 = 0;
var ran: f32 = 0;
var ear: f32 = 2;
var closing: f32 = 0;
var swap: u1 = 0;
var panes: [2]?rl.RenderTexture2D = .{ null, null };
var pane_seen: [2]bool = .{ false, false };

pub const bytes = tape.bytes + @sizeOf(@TypeOf(notes)) + @sizeOf(@TypeOf(traces)) + @sizeOf(@TypeOf(shots));

pub fn reset() void {
    end();
    tape.wipe();
    note_next = 0;
    trace_next = 0;
    notes = @splat(.{});
    traces = @splat(.{});
    round = .{};
    spent_round = false;
    offered = false;
}

fn gapNow(st: *const drone.State) f32 {
    if (st.speed() < 13) return tape.no_gap;

    const ahead = st.vel.normalize();
    const side = ahead.cross(math.up).normalize();
    var best = tape.no_gap;

    for ([_]Vec3{ side, side.neg() }) |dir| {
        const h = movement.raycast(world.pieces, st.pos, dir, 1.7) orelse continue;

        best = @min(best, h.t - drone.radius);
    }

    return best;
}

pub fn record(look: [2]f32, bank: f32) void {
    if (playing) return;

    if (dronematch.settled()) {
        spent_round = true;

        return;
    }

    if (spent_round) reset();

    const me = &dronemode.state;

    if (!me.destroyed) {
        round.time += movement.dt;
        round.distance += me.speed() * movement.dt;
        round.top = @max(round.top, me.speed());
        round.high = @max(round.high, dronemode.altitude());
    }

    if (!tape.turn()) return;

    const gap = if (me.destroyed) tape.no_gap else gapNow(me);

    tape.put(.{ .look = look, .bank = bank, .power = if (me.destroyed) 0 else dronemode.power, .speed = me.speed(), .gap = gap, .signal = dronemode.signal });

    if (!(me.destroyed and dronematch.fighters[0].sacrificed)) tape.seat(0, me.pos, if (dronecrash.on) dronecrash.pose() else dronemodels.basis(me.*), dronemode.kind, !me.destroyed);

    for (1..@max(1, dronematch.count)) |i| {
        if (!dronematch.alive(i)) continue;

        const f = &dronematch.fighters[i];

        tape.seat(i, f.state.pos, dronemodels.basis(f.state), f.kind, true);
    }

    if (dronematch.striking()) tape.targets(&dronematch.field);
}

pub fn note(n: Note) void {
    if (playing or !dronemode.active) return;

    notes[note_next % max_notes] = n;
    notes[note_next % max_notes].at = tape.clock;
    note_next += 1;
}

pub fn trace(from: Vec3, to: Vec3) void {
    if (playing or !dronemode.active) return;

    traces[trace_next % max_traces] = .{ .at = tape.clock, .from = from, .to = to };
    trace_next += 1;
}

pub fn ready() bool {
    return tape.samples() > 45;
}

fn crashAt() ?f32 {
    for (0..@min(note_next, max_notes)) |k| {
        const n = notes[(note_next - 1 - k) % max_notes];

        if (n.what != .crash) continue;

        return if (n.at > tape.firstAt() and (dronemode.state.destroyed or tape.lastAt() - n.at < 5)) n.at else null;
    }

    return null;
}

fn add(s: Shot) *Shot {
    const i = @min(shot_count, max_shots - 1);

    shots[i] = s;
    shot_count = i + 1;

    return &shots[i];
}

fn topMoment() f32 {
    var best: f32 = 0;
    var at = tape.lastAt();

    for (0..tape.samples()) |i| {
        const o = tape.sample(i);

        if (o.speed <= best or tape.dead(i)) continue;

        best = o.speed;
        at = o.at;
    }

    return at;
}

const Moment = struct { at: f32, weight: f32, what: enum { kill, wreck, pass, pace }, foe: tape.Foe = .{}, gap: f32 = 0 };

fn foeOf(e: *const Note) tape.Foe {
    return .{ .who = if (e.what == .kill) e.who else 255, .pos = e.pos, .at = e.at };
}

fn moments(out: []Moment, used: f32) usize {
    var list: [96]Moment = undefined;
    var n: usize = 0;
    const until = if (crashAt()) |c| c - 1.8 else tape.lastAt() - 0.5;

    for (notes) |e| {
        if (e.at < tape.firstAt() + 0.8 or e.at > until or n >= 60 or e.by != 0) continue;
        if (e.what == .kill and e.who == 0) continue;
        if (e.what != .kill and e.what != .wreck) continue;

        list[n] = .{ .at = e.at, .weight = if (e.what == .kill) 3 else 2.4, .what = if (e.what == .kill) .kill else .wreck, .foe = foeOf(&e) };
        n += 1;
    }

    for (0..tape.samples()) |i| {
        const o = tape.sample(i);

        if (o.gap > 1.2 or o.at < tape.firstAt() + 0.8 or o.at > until or n >= list.len - 1) continue;

        if (n > 0 and list[n - 1].what == .pass and o.at - list[n - 1].at < 2) {
            if (o.gap < list[n - 1].gap) list[n - 1] = .{ .at = o.at, .weight = 1.2 + o.speed / 25 + (1.2 - o.gap), .what = .pass, .gap = o.gap };

            continue;
        }

        list[n] = .{ .at = o.at, .weight = 1.2 + o.speed / 25 + (1.2 - o.gap), .what = .pass, .gap = o.gap };
        n += 1;
    }

    const top = topMoment();

    if (top > tape.firstAt() + 0.8 and top < until) {
        list[n] = .{ .at = top, .weight = 1.6, .what = .pace };
        n += 1;
    }

    var made: usize = 0;

    while (made < out.len) {
        var best: ?usize = null;

        for (list[0..n], 0..) |m, i| {
            if (m.weight <= 0 or (best != null and list[best.?].weight >= m.weight)) continue;

            best = i;
        }

        const i = best orelse break;
        var apart = @abs(used - list[i].at) > 2.6;

        for (out[0..made]) |m| apart = apart and @abs(m.at - list[i].at) > 2.6;

        if (apart) {
            out[made] = list[i];
            made += 1;
        }

        list[i].weight = 0;
    }

    std.mem.sort(Moment, out[0..made], {}, struct {
        fn less(_: void, a: Moment, b: Moment) bool {
            return a.at < b.at;
        }
    }.less);

    return made;
}

fn clip(cam: Cam, hot: f32, before: f32, after: f32, slow: f32) *Shot {
    const w = tape.stretch(hot, before, after);

    return add(.{ .cam = cam, .from = w[0], .to = w[1], .hot = hot, .slow = slow, .place = if (cam == .tripod) tape.tripod(w[0], w[1], hot) else .{}, .turn = hot * 1.7 });
}

fn against(foe: tape.Foe, before: f32, after: f32, slow: f32, kind: Clip, prefer: f32) *Shot {
    const w = tape.stretch(foe.at, before, after);
    const from = @min(foe.at - 0.2, tape.foeSince(foe, w[0]));

    return add(.{ .kind = kind, .cam = if (kind == .split) .fpv else .duel, .other = .duel, .from = from, .to = w[1], .hot = foe.at, .slow = slow, .foe = foe, .place = tape.duelSpot(foe, from, w[1], prefer, kind == .split) });
}

fn caption(s: *Shot, m: Moment) void {
    switch (m.what) {
        .kill => s.say("{s} shot down", .{dronematch.name(m.foe.who)}),
        .wreck => s.say("Target destroyed", .{}),
        .pass => s.say("{d:.1} m from the wall", .{@max(0.1, m.gap)}),
        .pace => s.say("Top speed, {d} km/h", .{@as(u32, @intFromFloat(@round(tape.ownAt(m.at).speed * 3.6)))}),
    }
}

fn lastHit() ?tape.Foe {
    var last: ?tape.Foe = null;

    for (&notes) |*e| {
        if (e.by != 0 or (e.what != .wreck and (e.what != .kill or e.who == 0)) or e.at < tape.firstAt() + 0.8) continue;

        if (last == null or e.at > last.?.at) last = foeOf(e);
    }

    return last;
}

fn lastFlight() f32 {
    if (crashAt()) |hot| {
        const w = tape.stretch(hot, 4.5, 0.5);

        add(.{ .cam = .chase, .from = w[0], .to = w[1], .hot = hot, .slow = 0.25 }).say("Replay", .{});
        clip(.tripod, hot, 1.1, 1.6, 0.2).say("Replay, slow", .{});

        return hot;
    }

    if (lastHit()) |foe| {
        const back = against(foe, 2.6, 1.3, 0.25, .clip, 0.5);

        if (tape.lastAt() - foe.at < 4) back.say("Final hit", .{}) else if (foe.who < tape.seats) back.say("{s} shot down", .{dronematch.name(foe.who)}) else back.say("Target destroyed", .{});

        return foe.at;
    }

    const w = tape.stretch(tape.lastAt() - 1.2, 3.4, 1.2);

    add(.{ .cam = .chase, .from = w[0], .to = w[1] }).say("Replay", .{});

    return w[0];
}

fn quiet(long: f32) ?[2]f32 {
    var best: ?[2]f32 = null;
    var score: f32 = 0;
    var at = tape.firstAt() + long / 2;

    while (at < tape.lastAt() - long / 2) : (at += 0.5) {
        const w = tape.stretch(at, long / 2, long / 2);

        if (w[1] - w[0] < long - 0.15 or !tape.wholeAt(w[1])) continue;

        var room: f32 = 6;

        for (shots[0..shot_count]) |*s| room = @min(room, @max(s.from - w[1], w[0] - s.to));

        if (room < 0) continue;

        const got = 0.1 + room + tape.ownAt(at).speed * 0.15;

        if (got <= score) continue;

        score = got;
        best = w;
    }

    return best;
}

fn reel(used: f32) void {
    var best: [3]Moment = undefined;
    const n = moments(&best, used);

    reel_from = shot_count;

    const cams = [_]Cam{ .tripod, .orbit, .high };
    const sides = [_]f32{ 0.4, 0.6, 1.2 };

    for (best[0..n], 0..) |m, i| {
        const kind: Clip = if (i == 1) .split else .clip;
        const s = if (m.foe.at >= 0) against(m.foe, 1.5, 1.1, if (kind == .split) 0.4 else 0.28, kind, sides[i % sides.len]) else if (kind == .split) blk: {
            const w = tape.stretch(m.at, 1.4, 1.1);

            break :blk add(.{ .kind = .split, .cam = .fpv, .other = .chase, .from = w[0], .to = w[1], .hot = m.at, .slow = 0.4 });
        } else clip(cams[i % cams.len], m.at, 1.5, 1.1, 0.28);

        caption(s, m);
    }

    const title = quiet(1.9) orelse return;

    _ = add(.{ .cam = .orbit, .from = title[0], .to = title[1], .turn = title[0], .over = .title });
    std.mem.rotate(Shot, shots[reel_from..shot_count], shot_count - reel_from - 1);

    const last = quiet(2.6) orelse return;

    _ = add(.{ .cam = .high, .from = last[0], .to = last[1], .over = .stats });
}

fn trim(room: f32) void {
    var sum: f32 = 0;
    var n: usize = 0;

    for (shots[0..shot_count]) |*s| {
        sum += s.lasts();

        if (sum > room) break;

        n += 1;
    }

    shot_count = n;
}

pub fn begin(g: *Game) void {
    if (!ready() or playing) return;

    shot_count = 0;
    reel(lastFlight());

    if (dronematch.online) trim(dronematch.left - online_tail);

    if (shot_count == 0) return;

    if (std.c.getenv("DF_TEST") != null) report();

    playing = true;
    g.explosions = .{};
    g.puffs = .{};
    g.tracers = .{};
    shot = 0;
    ran = 0;
    enter();
}

fn report() void {
    var sum: f32 = 0;

    for (shots[0..shot_count], 0..) |*s, i| {
        std.debug.print("REEL {d} {s} {s} {d:.1}-{d:.1} hot {d:.1} lasts {d:.1} \"{s}\"\n", .{ i, @tagName(s.kind), @tagName(s.cam), s.from, s.to, s.hot, s.lasts(), s.words() });

        if (s.foe.at >= 0) {
            const at: tape.Rig = .{ .cam = .duel, .place = s.place, .hot = s.hot, .foe = s.foe, .tight = s.kind == .split };
            const v = tape.view(at, s.hot, 0);
            const foe = tape.seen(v, tape.lens(), tape.wide(at.tight), s.foe.pos);
            const own = tape.seen(v, tape.lens(), tape.wide(at.tight), tape.posAt(s.hot));

            std.debug.print("REEL {d} victim at {d:.2} {d:.2} clear {}, shooter at {d:.2} {d:.2} clear {}, {d:.0} m apart, lens {d:.0}\n", .{ i, foe[0], foe[1], tape.open(v.eye, s.foe.pos), own[0], own[1], tape.open(v.eye, tape.posAt(s.hot)), s.foe.pos.sub(tape.posAt(s.hot)).length(), tape.lens() });
        }

        sum += s.lasts();
    }

    std.debug.print("REEL total {d:.1} s, tape {d:.1} s, {d} KB\n", .{ sum, tape.lastAt() - tape.firstAt(), bytes / 1024 });
}

pub fn offer(g: *Game) void {
    if (offered) return;

    offered = true;

    if (cfg.v.replays) begin(g);
}

pub fn end() void {
    if (!playing) return;

    playing = false;
    dronecrash.wipe();
    dropPanes();
}

fn enter() void {
    head = shots[shot].from;
    speed = shots[shot].rate(head);
    dip = 1;
    swap = 0;
    pane_seen = .{ false, false };
    dronecrash.wipe();
}

fn next() void {
    shot += 1;

    if (shot >= shot_count) return end();

    enter();
}

pub fn pace() f32 {
    return if (playing) speed else 1;
}

fn cross(g: *Game, from: f32, to: f32) void {
    for (&notes) |*e| {
        if (e.at <= from or e.at > to) continue;

        switch (e.what) {
            .crash => {
                dronecrash.splash(g, e.pos, e.dir, e.normal, tape.bodyAt(e.at), tape.kindAt(e.at));
                g.explosions.spawn(.{ .pos = e.pos, .radius = e.size, .life = 0.9, .total = 0.9, .fire = true });
            },
            .kill => if (e.who != 0 and e.who != e.by) dronematch.blast(g, e.pos),
            .blast => dronematch.bigBlast(g, e.pos, e.size),
            .wreck => {},
        }
    }

    for (&traces) |*e| {
        if (e.at > from and e.at <= to) g.tracers.spawn(.{ .from = e.from, .to = e.to, .life = 0.06 });
    }
}

pub fn step(g: *Game, dt: f32) void {
    if (!playing) return;

    if (!dronematch.over()) return end();

    const s = &shots[shot];
    const want = s.rate(head);

    speed += (want - speed) * @min(1, dt * 9);
    dip = @max(0, dip - dt * 6);
    ran += dt;

    const was = head;

    head += dt * speed;
    spin = @mod(spin + dt * speed * 26, std.math.tau);
    dronecrash.glow(dt * speed);
    cross(g, was, @min(head, s.to));

    if (head >= s.to) next();
}

fn rig() tape.Rig {
    const s = &shots[shot];

    return .{ .cam = if (s.kind == .split and swap == 1) s.other else s.cam, .place = s.place, .turn = s.turn, .from = s.from, .hot = s.hot, .foe = s.foe, .tight = s.kind == .split };
}

pub fn firstPerson() bool {
    return !split() and rig().cam == .fpv;
}

pub fn view() View {
    return tape.view(rig(), head, ran);
}

pub fn finish(raw: View, dt: f32) View {
    const far = tape.posAt(head).sub(raw.eye).length();

    closing = if (@abs(far - ear) < 4) tape.mixed(closing, (ear - far) / @max(dt, 1e-3), 0.3) else 0;
    ear = far;

    return tape.finish(raw, rig(), head);
}

pub fn draw(r: *gfx.Renderer, v: View) void {
    tape.draw(r, v, rig(), head, spin);
    dronecrash.drawBlades(r);
}

pub const Heard = struct { power: f32, wind: f32, level: f32, pitch: f32 };

pub fn heard() Heard {
    const o = tape.ownAt(head);
    const riding = rig().cam == .fpv or rig().cam == .chase;
    const level = if (!tape.wholeAt(head)) 0 else if (riding or split()) 1 else 1 / (1 + ear * ear / 40);

    return .{ .power = o.power, .wind = if (riding) o.speed else 0, .level = level, .pitch = (0.45 + 0.55 * @min(1, speed)) * (1 + std.math.clamp(closing / 343, -0.12, 0.12)) };
}

pub fn listener() Vec3 {
    return tape.posAt(head);
}

pub fn split() bool {
    return playing and shots[shot].kind == .split;
}

fn dropPanes() void {
    for (&panes) |*p| {
        if (p.*) |rt| rl.UnloadRenderTexture(rt);

        p.* = null;
    }
}

fn pane(i: usize, w: i32, h: i32) rl.RenderTexture2D {
    if (panes[i]) |rt| {
        if (rt.texture.width == w and rt.texture.height == h) return rt;

        rl.UnloadRenderTexture(rt);
    }

    const texture: rl.Texture2D = .{ .id = rlgl.rlLoadTexture(null, w, h, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, 1), .width = w, .height = h, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const rt: rl.RenderTexture2D = .{ .id = rlgl.rlLoadFramebuffer(), .texture = texture, .depth = std.mem.zeroes(rl.Texture2D) };

    rlgl.rlFramebufferAttach(rt.id, texture.id, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_CLAMP);
    panes[i] = rt;

    return rt;
}

pub fn presentSplit(scene: rl.Texture2D) bool {
    if (!split()) return false;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const sw: f32 = @floatFromInt(scene.width);
    const sh: f32 = @floatFromInt(scene.height);
    const rt = pane(swap, @divTrunc(scene.width, 2), scene.height);
    const crop: rl.Rectangle = .{ .x = sw / 4, .y = 0, .width = sw / 2, .height = -sh };
    const slab: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(rt.texture.width), .height = @floatFromInt(rt.texture.height) };

    rl.BeginTextureMode(rt);
    rlgl.rlDisableColorBlend();
    rl.DrawTexturePro(scene, crop, slab, .{}, 0, rl.WHITE);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableColorBlend();
    rl.EndTextureMode();

    pane_seen[swap] = true;

    rl.ClearBackground(kit.navy);

    for (0..2) |i| {
        if (!pane_seen[i]) continue;

        const t = panes[i].?.texture;
        const from: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(t.width), .height = @floatFromInt(-t.height) };
        const slot: rl.Rectangle = .{ .x = if (i == 0) 0 else w / 2, .y = 0, .width = w / 2, .height = h };

        rlgl.rlDrawRenderBatchActive();
        rlgl.rlDisableColorBlend();
        rl.DrawTexturePro(t, from, slot, .{}, 0, rl.WHITE);
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableColorBlend();
    }

    const gap = @max(2, h / 270);

    rl.DrawRectangleRec(.{ .x = w / 2 - gap / 2, .y = 0, .width = gap, .height = h }, kit.navy);
    swap ^= 1;

    return true;
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn place() []const u8 {
    return if (shared.maps.current()) |d| d.name else "Free flight";
}

fn rise(sh: *const Shot, delay: f32) f32 {
    return math.clamp01((head - sh.from - delay) / 0.2) * math.clamp01((sh.to - head) / 0.2);
}

fn titleLine(left: f32, y: f32, s: f32, room: f32) void {
    const sh = &shots[shot];
    const f = dronefaction.mine();
    const e = rise(sh, 0);
    const slide = (1 - math.clamp01((head - sh.from) / 0.3)) * 40 * s;
    var nb: [48]u8 = undefined;
    var tb: [64]u8 = undefined;
    const flown: u32 = @intFromFloat(@round(round.time));
    const x = left + 118 * s;

    dronefaction.insignia(dronefaction.index(), left + 46 * s, y - 38 * s, 92 * s, e);
    big(dronehud.upper(&nb, place()), x + slide, y - 54 * s, 50 * s, room, theme.fade(kit.cream, e), s);
    frame.slash(x, y - 21 * s, 200 * s, 5 * s, -4 * s, theme.fade(f.ink, e));
    say(theme.bold, print(&tb, "{s}   {d}:{d:0>2}", .{ dronehud.modeName(), flown / 60, flown % 60 }), x, y + 4 * s, 20 * s, room, theme.fade(kit.cream, e), s);
}

fn statLine(left: f32, y: f32, s: f32) void {
    const sh = &shots[shot];
    const fl = round;
    var bufs: [3][24]u8 = undefined;
    const labels = [_][:0]const u8{ "Top speed", "Distance", "Highest point" };
    const values = [_][:0]const u8{
        print(&bufs[0], "{d} km/h", .{@as(u32, @intFromFloat(@round(fl.top * 3.6)))}),
        print(&bufs[1], "{d} m", .{@as(u32, @intFromFloat(@round(fl.distance)))}),
        print(&bufs[2], "{d} m", .{@as(u32, @intFromFloat(@round(fl.high)))}),
    };
    var x = left;

    for (labels, values, 0..) |label, value, i| {
        const e = rise(sh, @as(f32, @floatFromInt(i)) * 0.12);

        frame.slash(x, y - 58 * s, 6 * s, 72 * s, -12 * s, theme.fade(dronefaction.mine().ink, e));
        say(theme.heavy, value, x + 22 * s, y - 40 * s, 36 * s, 260 * s, theme.fade(kit.cream, e), s);
        say(theme.bold, label, x + 22 * s, y + 2 * s, 19 * s, 260 * s, theme.fade(kit.cream, e), s);
        x += @max(frame.width(theme.heavy, value, 36 * s), frame.width(theme.bold, label, 19 * s)) + 78 * s;
    }
}

fn camLabel(cam: Cam) [:0]const u8 {
    return switch (cam) {
        .fpv => "Nose camera",
        .chase => "Chase",
        .tripod => "Fixed camera",
        .orbit => "Orbit",
        .high => "Overhead",
        .duel => "Hit camera",
    };
}

const edges = [_][3]f32{ .{ 1, 1, 0.85 }, .{ -0.7, 0.5, 0.6 }, .{ 0.7, -0.6, 0.6 }, .{ -0.7, -0.6, 0.45 } };

fn under(ink: rl.Color, depth: f32) rl.Color {
    return theme.fade(kit.navy, depth * @as(f32, @floatFromInt(ink.a)) / 255);
}

fn say(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, cap: f32, room: f32, ink: rl.Color, s: f32) void {
    const off = @max(1, 1.5 * s);

    for (edges) |d| frame.text(font, str, x + d[0] * off, cy + d[1] * off, cap, room, under(ink, d[2]));

    frame.text(font, str, x, cy, cap, room, ink);
}

fn big(str: [:0]const u8, x: f32, cy: f32, cap: f32, room: f32, ink: rl.Color, s: f32) void {
    const off = @max(1, 2 * s);

    for (edges) |d| frame.slanted(theme.heavy, str, x + d[0] * off, cy + d[1] * off, cap, room, under(ink, d[2]));

    frame.slanted(theme.heavy, str, x, cy, cap, room, ink);
}

fn tag(at: [2]f32, word: [:0]const u8, w: f32, h: f32, s: f32, e: f32) void {
    const sh = &shots[shot];
    const wide: f32 = if (sh.kind == .split) w / 2 else w;
    const cap = 19 * s;
    const long = frame.width(theme.bold, word, cap);
    const x = w - wide / 2 + at[0] * wide / 2;
    const y = h / 2 - at[1] * h / 2 - 46 * s;

    if (@abs(at[0]) > 0.94 or @abs(at[1]) > 0.8) return;

    say(theme.bold, word, x - long / 2, y, cap, long + 8, theme.fade(kit.cream, e), s);
}

fn names(w: f32, h: f32, s: f32, e: f32) void {
    const sh = &shots[shot];

    if (sh.foe.at < 0) return;

    const tight = sh.kind == .split;
    const v = tape.view(.{ .cam = .duel, .place = sh.place, .hot = sh.hot, .foe = sh.foe, .tight = tight }, head, ran);
    const aspect = tape.wide(tight);
    const me = tape.seen(v, tape.lens(), aspect, tape.posAt(head));
    const foe = tape.seen(v, tape.lens(), aspect, tape.foeAt(sh.foe, head));
    const gone = math.clamp01((head - sh.hot) / 0.1);
    var nb: [32]u8 = undefined;

    if (tape.wholeAt(head)) tag(me, "You", w, h, s, e);
    if (sh.foe.who < tape.seats and gone < 1) tag(foe, print(&nb, "{s}", .{dronematch.name(sh.foe.who)}), w, h, s, e * (1 - gone));
}

fn captions(w: f32, h: f32, s: f32, bars: f32) void {
    const sh = &shots[shot];
    const left = @max(theme.screenView().left, 0) + 48 * s;
    const y = h - bars - 58 * s;

    switch (sh.over) {
        .title => return titleLine(left, y, s, w * 0.6),
        .stats => return statLine(left, y, s),
        .none => {},
    }

    const t = (head - sh.from) / @max(0.1, sh.to - sh.from);
    const e = math.clamp01(t * 8) * math.clamp01((1 - t) * 8);
    const top = bars + 36 * s;
    const small = 20 * s;
    var lb: [64]u8 = undefined;
    var sb: [24]u8 = undefined;

    names(w, h, s, e);
    frame.slash(left, y - 22 * s, 7 * s, 42 * s, -8 * s, theme.fade(dronefaction.mine().ink, e));
    say(theme.heavy, print(&lb, "{s}", .{sh.words()}), left + 22 * s, y - 2 * s, 32 * s, w * 0.6, theme.fade(kit.cream, e), s);

    if (sh.kind == .split) {
        say(theme.bold, camLabel(sh.cam), left, top, small, 300 * s, kit.cream, s);
        say(theme.bold, camLabel(sh.other), w / 2 + 28 * s, top, small, 300 * s, kit.cream, s);

        return;
    }

    const label = camLabel(sh.cam);

    say(theme.bold, label, left, top, small, 300 * s, kit.cream, s);

    if (speed < 0.72) say(theme.bold, print(&sb, "{d}% speed", .{@as(u32, @intFromFloat(@round(speed * 20))) * 5}), left + frame.width(theme.bold, label, small) + 22 * s, top, small, 300 * s, kit.yellow, s);
}

pub fn overlay(pad: bool) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const s = frame.scale();
    const v = theme.view();
    const in_reel = shot >= reel_from;
    const bars: f32 = if (in_reel) h * 0.075 else 0;
    const row_h = frame.rowHeight() * 0.86;
    const touch_edge = theme.screenView();
    var skip = false;

    if (bars > 0) {
        rl.DrawRectangleRec(.{ .x = 0, .y = 0, .width = w, .height = bars }, kit.navy);
        rl.DrawRectangleRec(.{ .x = 0, .y = h - bars, .width = w, .height = bars }, kit.navy);
    }

    captions(w, h, s, bars);

    if (dip > 0) rl.DrawRectangleRec(.{ .x = 0, .y = 0, .width = w, .height = h }, theme.fade(kit.navy, dip));

    const keyed = v.keyed() or pad;
    const bw = 168 * s;
    const right = w - @max(w - touch_edge.right, 0) - 40 * s;
    const labels = [_][:0]const u8{ if (in_reel) "NEXT" else "HIGHLIGHTS", "SKIP" };
    const keys = [_][:0]const u8{ if (pad) "X" else "N", if (pad) "B" else "Esc" };

    for (labels, keys, 0..) |label, key, i| {
        const wide = if (i == 0 and !in_reel) bw * 1.35 else bw;
        const x = if (i == 0) right - bw - 12 * s - wide else right - bw;
        const r: rl.Rectangle = .{ .x = x, .y = h - @max(bars, 0) - row_h - 28 * s, .width = wide, .height = row_h };
        const reach = kit.hit(r);

        frame.slim(r, s * 0.86, label, .{ .key = if (keyed) key else "", .hover = kit.hovering(reach) }, 1);

        if (!theme.press(theme.tag("dronereel", i), reach) or ran < 0.4) continue;

        if (i == 1) skip = true else jump();
    }

    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK) or rl.IsKeyPressed(rl.KEY_ENTER)) skip = true;
    if (rl.IsKeyPressed(rl.KEY_N)) jump();

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) skip = true;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) jump();
    }

    if (skip and playing) end();
}

fn jump() void {
    if (!playing) return;

    if (shot < reel_from and reel_from < shot_count) {
        shot = reel_from;

        return enter();
    }

    next();
}

test "a clip slows down around its moment and its length is known" {
    const s: Shot = .{ .from = 0, .to = 3, .hot = 1.5, .slow = 0.25 };

    try std.testing.expect(s.rate(1.5) < 0.26);
    try std.testing.expect(s.rate(0) > 1);
    try std.testing.expect(s.lasts() > 4 and s.lasts() < 7);
}

test "the highlight cut never shows one moment twice" {
    defer {
        tape.wipe();
        notes = @splat(.{});
        note_next = 0;
        shot_count = 0;
    }

    tape.wipe();

    for (0..900) |i| {
        tape.clock = @as(f32, @floatFromInt(i)) / tape.rate;
        tape.put(.{ .speed = 9 });

        const at = Vec3{ .x = 0.3 * @as(f32, @floatFromInt(i)), .y = 60 };

        tape.seat(0, at, .world, dronemodels.fromCode(0), true);
        tape.seat(2, at.add(.{ .z = 20 }), .world, dronemodels.fromCode(0), true);
    }

    for ([_]f32{ 6, 14, 28.6 }, 0..) |at, i| notes[i] = .{ .at = at, .what = .kill, .who = 2, .by = 0, .pos = tape.posAt(at).add(.{ .z = 20 }) };

    note_next = 3;
    shot_count = 0;
    reel(lastFlight());

    try std.testing.expect(shots[reel_from].over == .title);
    try std.testing.expect(shots[shot_count - 1].over == .stats);

    for (shots[0..shot_count], 0..) |*a, i| {
        for (shots[i + 1 .. shot_count]) |*b| try std.testing.expect(a.to <= b.from + 0.05 or b.to <= a.from + 0.05);
    }
}
