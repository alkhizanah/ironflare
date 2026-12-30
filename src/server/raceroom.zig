const std = @import("std");
const shared = @import("shared");
const server = @import("main.zig");
const auth = @import("auth.zig");

const c = std.c;
const net = shared.net;
const rr = shared.raceroom;
const race = shared.race;
const vehicle = shared.vehicle;
const terrain = shared.terrain;
const world = shared.world;
const racebot = shared.racebot;
const rush = shared.rush;
const brawl = shared.brawl;
const math = shared.math;
const movement = shared.movement;
const Vec3 = math.Vec3;
const Addr = server.Addr;

extern "c" fn recv(fd: c_int, buf: [*]u8, len: usize, flags: c_int) isize;
extern "c" fn send(fd: c_int, buf: [*]const u8, len: usize, flags: c_int) isize;

const room_idle: f64 = 300;
const parked_y: f32 = -100;
const skip_reach: f32 = 5;
const skip_limit: u8 = 30;

const Seat = struct {
    used: bool = false,
    bot: bool = false,
    name: [net.name_len]u8 = @splat(0),
    acct: u32 = 0,
    addr: Addr = undefined,
    token: u32 = 0,
    nonce: u32 = 0,
    kind: u8 = 0,
    ready: bool = false,
    watching: bool = false,
    start_wish: bool = false,
    joined_at: f64 = 0,
    seen_at: f64 = 0,
    input_at: f64 = 0,
    has_time: bool = false,
    echo_at: f64 = 0,
    ping_ms: f32 = 0,
    last_time: u32 = 0,
    teleports: u32 = 0,
    motion: rr.Motion = .{},
    boosting: bool = false,
    grounded: bool = true,
    leaning: bool = false,
    ghost: bool = false,
    fight: rr.FightInput = .{},
    loadout_revision: u16 = 0,
    issued_guns: u64 = 0,
    skips: u8 = 0,
    spoiled: bool = false,
    lead: rr.Lead = .{},
};

pub const Room = struct {
    environment: shared.environment.Id = .midday,
    code: u16,
    rules: rr.Rules,
    empty_since: f64,
    prng: std.Random.DefaultPrng,
    seats: [rr.slots]Seat = @splat(.{}),
    cars: [rr.slots]vehicle.Vehicle = undefined,
    state: race.State = .{},
    bots: racebot.Field = .{},
    nitro: rush.Field = .{},
    combat: brawl.Field = .{},
    mind: shared.brawlbot.Mind = .{},
    combat_at: u64 = 0,
    host: u8 = net.none,
    owner: u32 = 0,
    phase: rr.Phase = .lobby,
    phase_end: u64 = 0,
    ready_since: u64 = 0,
    first_finish: u64 = 0,
    heat: u8 = 0,
    tick: u64 = 0,
    gridded: bool = false,

    fn config(r: *const Room) race.Config {
        return .{ .player_car = r.rules.firstKind(), .laps = r.rules.laps, .difficulty = r.rules.level };
    }

    fn time(r: *const Room) u32 {
        return @intFromFloat(@as(f64, @floatFromInt(r.tick)) * net.tick_ms);
    }

    fn ticks(seconds: f32) u64 {
        return @intFromFloat(seconds * net.tick_hz);
    }

    pub fn humans(r: *const Room) u8 {
        var n: u8 = 0;

        for (r.seats) |s| {
            if (s.used and !s.bot) n += 1;
        }

        return n;
    }

    fn botCount(r: *const Room) u8 {
        var n: u8 = 0;

        for (r.seats) |s| {
            if (s.used and s.bot) n += 1;
        }

        return n;
    }

    fn free(r: *const Room) ?usize {
        for (r.seats, 0..) |s, i| {
            if (!s.used) return i;
        }

        return null;
    }

    fn expired(r: *Room, t: f64) bool {
        if (r.humans() > 0) {
            r.empty_since = t;

            return false;
        }

        return t - r.empty_since > room_idle;
    }

    fn park(r: *Room, i: usize) void {
        r.cars[i] = vehicle.spawn(r.rules.firstKind(), .{ .y = parked_y }, 0);
        r.cars[i].wreck = 1e9;
        r.state.ignored[i] = true;
        r.state.external[i] = false;
    }

    fn placeOnGrid(r: *Room, i: usize) void {
        const pose = race.gridPose(i);

        r.cars[i] = vehicle.spawn(r.seats[i].kind, pose.pos, pose.yaw);
        r.cars[i].occupied = true;
        r.cars[i].racing = true;
        vehicle.settle(&r.cars[i], world.pieces);
        r.cars[i].prev = r.cars[i].pos;
        r.seats[i].motion = rr.Motion.of(r.cars[i]);
        r.seats[i].leaning = false;
    }

    fn racingSeat(r: *const Room, i: usize) bool {
        const s = r.seats[i];

        return s.used and !s.watching;
    }

    fn syncFlags(r: *Room) void {
        for (0..rr.slots) |i| {
            const on = r.racingSeat(i);

            r.state.ignored[i] = !on;
            r.state.external[i] = on and !r.seats[i].bot and !r.seats[i].ghost;
        }
    }

    fn addBot(r: *Room, i: usize) void {
        r.seats[i] = .{ .used = true, .bot = true, .kind = r.rules.botKind(i), .name = net.nameOf(net.callsigns[i % net.callsigns.len]) };
        r.placeOnGrid(i);
    }

    fn balance(r: *Room) void {
        if (r.phase != .lobby) return;

        const want_bots = r.rules.bots and r.humans() > 0;

        for (0..rr.slots) |i| {
            const s = r.seats[i];

            if (!want_bots and s.used and s.bot) {
                r.seats[i] = .{};
                r.park(i);
            }

            if (want_bots and !s.used) r.addBot(i);
        }

        r.syncFlags();
    }

    fn pickHost(r: *Room) void {
        if (r.host < rr.slots and r.seats[r.host].used and !r.seats[r.host].bot) return;

        r.host = net.none;

        for (r.seats, 0..) |s, i| {
            if (s.used and !s.bot) {
                r.host = @intCast(i);

                return;
            }
        }
    }

    pub fn toLobby(r: *Room) void {
        r.phase = .lobby;
        r.ready_since = 0;
        r.first_finish = 0;
        r.state = race.State.init(r.config());
        r.state.referee = true;

        for (&r.seats, 0..) |*s, i| {
            s.ready = false;
            s.start_wish = false;
            s.watching = false;

            if (s.used) r.placeOnGrid(i) else r.park(i);
        }

        r.balance();
        r.combat = .{};
        r.syncFlags();
        r.gridded = true;
        server.log("race room {d}: lobby, heat {d} next", .{ r.code, r.heat +% 1 });
    }

    pub fn startHeat(r: *Room) void {
        r.heat +%= 1;
        r.phase = .countdown;
        r.first_finish = 0;
        r.ready_since = 0;
        r.state = race.State.init(r.config());
        r.state.referee = true;
        r.state.countdown = rr.countdown_s;
        r.bots.init(r.config());

        for (&r.seats, 0..) |*s, i| {
            s.ready = false;
            s.start_wish = false;
            s.fight = .{};
            s.loadout_revision = 0;
            s.issued_guns = brawl.pistol.bit();
            s.leaning = false;
            s.skips = 0;
            s.spoiled = false;
            s.lead = .{};

            if (s.used and !s.watching) r.placeOnGrid(i) else r.park(i);
        }

        r.nitro.start(&r.cars);
        r.combat.init(r.prng.random().int(u32), &r.cars);
        r.combat.pieces = world.pieces;
        r.mind = .{};
        for (r.seats, 0..) |seat, i| {
            r.combat.unlimited_ammo[i] = seat.used and !seat.bot;
            if (r.rules.bike and seat.used and !seat.bot) r.combat.arm(i, .bat);
        }
        r.syncFlags();
        server.log("race room {d}: heat {d} on the grid, {d} humans {d} bots, {d} laps", .{ r.code, r.heat, r.humans(), r.botCount(), r.rules.laps });
    }

    fn rankedMillis(r: *const Room, i: usize) ?u32 {
        const s = r.seats[i];
        const racer = r.state.racers[i];

        if (!r.rules.ranked or !s.used or s.bot or s.watching or s.spoiled or s.acct == 0 or racer.finish_place == 0) return null;

        return if (racer.finish_time < rr.leastTime(race.route.track.length, r.rules.laps)) null else rr.millisOf(racer.finish_time);
    }

    fn endRanked(r: *Room) void {
        for (&r.seats, 0..) |*s, i| {
            s.ready = false;

            const ms = r.rankedMillis(i) orelse continue;
            const message = (auth.RaceTime{ .account = s.acct, .ms = ms }).encode();

            _ = send(master_fd, &message, message.len, c.MSG.DONTWAIT);
            server.log("race room {d}: ranked time {d} ms", .{ r.code, ms });
        }
    }

    fn endHeat(r: *Room) void {
        r.phase = .results;
        r.phase_end = r.tick + ticks(rr.results_s);

        if (r.rules.ranked) return r.endRanked();

        for (r.seats, r.state.racers) |seat, racer| {
            if (!seat.used or seat.bot or seat.watching or seat.acct == 0 or shared.economy.placementCoins(racer.finish_place) == 0) continue;
            const award: auth.RaceAward = .{ .account = seat.acct, .place = racer.finish_place };
            const message = award.encode();
            _ = send(master_fd, &message, message.len, c.MSG.DONTWAIT);
        }
        server.log("race room {d}: heat {d} over", .{ r.code, r.heat });
    }

    const ReadyCount = struct { humans: u8 = 0, ready: u8 = 0, wish: bool = false };

    fn readyCount(r: *const Room) ReadyCount {
        var out: ReadyCount = .{};

        for (r.seats, 0..) |s, i| {
            if (!s.used or s.bot) continue;

            out.humans += 1;

            if (s.ready) out.ready += 1;

            if (s.start_wish and i == r.host) out.wish = true;
        }

        return out;
    }

    fn seated(r: *const Room, addr: Addr, nonce: u32) bool {
        for (r.seats) |s| {
            if (s.used and !s.bot and s.nonce == nonce and s.addr.addr == addr.addr and s.addr.port == addr.port) return true;
        }

        return false;
    }

    pub fn welcomes(r: *const Room, acct: u32) bool {
        return !r.rules.ranked or (acct != 0 and acct == r.owner);
    }

    pub fn join(r: *Room, addr: Addr, name: [net.name_len]u8, acct: u32, nonce: u32, now: f64) ?usize {
        for (r.seats, 0..) |s, i| {
            if (s.used and !s.bot and s.nonce == nonce and s.addr.addr == addr.addr and s.addr.port == addr.port) return i;
        }

        if (acct != 0) {
            for (&r.seats, 0..) |*s, i| {
                if (s.used and !s.bot and s.acct == acct) {
                    server.log("race room {d}: {s} replaced by a new login", .{ r.code, net.nameSlice(&s.name) });
                    r.drop(i);
                }
            }
        }

        if (r.humans() >= rr.max_humans) return null;

        const slot = r.free() orelse r.worstBot() orelse return null;
        var seat: Seat = .{ .used = true, .addr = addr, .nonce = nonce, .acct = acct, .name = name, .joined_at = now, .seen_at = now, .input_at = now, .token = shared.login.seatToken(), .kind = r.rules.firstKind() };

        if (seat.name[0] == 0) seat.name = net.nameOf("player");

        for (r.seats, 0..) |o, i| {
            if (i != slot and o.used and std.mem.eql(u8, &o.name, &seat.name)) {
                var buf: [net.name_len]u8 = undefined;
                const base = net.nameSlice(&seat.name);
                const label = std.fmt.bufPrint(&buf, "{s} {d}", .{ base[0..@min(base.len, net.name_len - 3)], slot + 1 }) catch base;

                seat.name = net.nameOf(label);

                break;
            }
        }

        seat.watching = r.phase != .lobby;
        r.seats[slot] = seat;

        if (seat.watching) r.park(slot) else r.placeOnGrid(slot);

        r.pickHost();
        r.balance();
        r.syncFlags();

        var text: [32]u8 = undefined;

        server.log("race room {d}: {s} joined slot {d} from {s}{s}", .{ r.code, net.nameSlice(&seat.name), slot, server.addrText(addr, &text), if (seat.watching) ", watching until the next race" else "" });

        return slot;
    }

    fn worstBot(r: *const Room) ?usize {
        var pick: ?usize = null;
        var low: f32 = std.math.inf(f32);

        for (r.seats, 0..) |s, i| {
            if (!s.used or !s.bot) continue;

            const p = r.state.racers[i].progress;

            if (pick == null or p < low) {
                pick = i;
                low = p;
            }
        }

        return pick;
    }

    pub fn drop(r: *Room, i: usize) void {
        const s = r.seats[i];

        if (!s.used) return;

        const racing = (r.phase == .running or r.phase == .countdown) and !s.watching and !s.bot and r.state.racers[i].finish_place == 0;

        if (racing and r.rules.bots) {
            r.seats[i] = .{ .used = true, .bot = true, .kind = s.kind, .name = net.nameOf(net.callsigns[i % net.callsigns.len]) };
            r.cars[i].prev = r.cars[i].pos;
            r.state.external[i] = false;
            server.log("race room {d}: {s} left, a bot takes the car", .{ r.code, net.nameSlice(&s.name) });
        } else if (r.phase == .lobby or !s.bot) {
            const keep_car = !s.bot and r.state.racers[i].finish_place > 0 and r.phase != .lobby;

            r.seats[i] = .{};

            if (!keep_car) r.park(i);

            server.log("race room {d}: {s} left", .{ r.code, net.nameSlice(&s.name) });
        }

        r.pickHost();
        r.balance();
        r.syncFlags();
    }

    pub fn onInput(r: *Room, slot: usize, addr: Addr, in: rr.Input, now: f64) void {
        const s = &r.seats[slot];

        const elapsed = in.time -% s.last_time;
        if (s.has_time and (elapsed == 0 or elapsed >= 0x8000_0000)) return;
        s.has_time = true;
        s.last_time = in.time;
        s.addr = addr;
        s.seen_at = now;

        if (s.ghost) {
            s.ghost = false;
            s.motion = rr.Motion.of(r.cars[slot]);
            r.syncFlags();
            server.log("race room {d}: {s} is back and gets the car", .{ r.code, net.nameSlice(&s.name) });
        }

        s.echo_at = now;
        s.ping_ms = @floatFromInt(@min(in.ping, 2000));

        if (in.flags & rr.InFlag.loading != 0) return;
        s.boosting = in.flags & rr.InFlag.boosting != 0;
        s.grounded = in.flags & rr.InFlag.grounded != 0;

        const dt: f32 = @floatCast(std.math.clamp(now - s.input_at, 0.005, 2));

        s.input_at = now;

        switch (r.phase) {
            .lobby => {
                s.ready = in.flags & rr.InFlag.ready != 0;
                s.start_wish = in.flags & rr.InFlag.start != 0;

                if (r.rules.fits(in.kind) and in.kind != s.kind) {
                    s.kind = in.kind;
                    r.placeOnGrid(slot);
                }
            },
            .running => {
                if (s.watching or r.state.racers[slot].finish_place > 0) {
                    r.follow(slot, in.motion);

                    return;
                }

                if (r.state.crashed(slot)) return;

                const m = in.motion;

                if (!rr.inside(m.pos)) return;

                const car = &r.cars[slot];

                if (!s.lead.allows(car.pos, m.pos, dt)) {
                    s.teleports += 1;

                    if (r.skipsAhead(slot, m.pos)) {
                        s.skips +|= 1;

                        if (s.skips <= skip_limit) return;

                        s.spoiled = true;
                    }

                    car.prev = m.pos;
                    s.lead = .{};
                } else s.skips = 0;

                car.pos = m.pos;
                r.follow(slot, m);
                r.applyLoadout(slot, in.loadout);
                s.leaning = !car.twoWheeled() and in.flags & rr.InFlag.leaning != 0;
                const pending = s.fight;
                s.fight = in.fight;
                s.fight.merge(pending);
            },
            .countdown => if (!s.watching) r.applyLoadout(slot, in.loadout),
            .results => {
                if (r.rules.ranked) s.ready = in.flags & rr.InFlag.ready != 0;
            },
            _ => {},
        }
    }

    fn skipsAhead(r: *const Room, slot: usize, to: Vec3) bool {
        if (!r.rules.ranked) return false;

        const t = &race.route.track;
        const gain = @mod(t.locate(to).distance - r.state.racers[slot].route_distance, t.length);

        return gain > skip_reach and gain < t.length / 2;
    }

    fn applyLoadout(r: *Room, slot: usize, loadout: rr.Loadout) void {
        const seat = &r.seats[slot];
        if (loadout.revision == 0 or loadout.revision == seat.loadout_revision) return;
        seat.loadout_revision = loadout.revision;

        const fighter = &r.combat.fighters[slot];
        var owned = fighter.owned;
        var first: ?brawl.Tool = null;
        for (brawl.gun_list) |gun| owned &= ~gun.bit();

        for (loadout.guns) |weapon| {
            if (weapon >= shared.weapons.count) continue;
            const gun = brawl.Tool.fromWeapon(weapon);
            if (!gun.gun() or owned & gun.bit() != 0) continue;

            if (seat.issued_guns & gun.bit() == 0) {
                fighter.mags[weapon] = brawl.gunSpec(gun).mag;
                seat.issued_guns |= gun.bit();
            }
            if (first == null) first = gun;
            owned |= gun.bit();
        }
        fighter.owned = if (first == null) owned | brawl.pistol.bit() else owned;

        if (loadout.selected < shared.weapons.count) {
            const gun = brawl.Tool.fromWeapon(loadout.selected);
            if (gun.gun() and fighter.has(gun)) return r.combat.swapTo(slot, gun);
        }
        if (!fighter.has(fighter.tool)) r.combat.swapTo(slot, first orelse brawl.pistol);
    }

    fn follow(r: *Room, slot: usize, m: rr.Motion) void {
        const s = &r.seats[slot];
        const car = &r.cars[slot];

        if (!rr.inside(m.pos)) return;

        if (s.watching) return;

        car.pos = m.pos;
        car.yaw = m.yaw;
        car.pitch = m.pitch;
        car.roll = m.roll;
        car.speed = std.math.clamp(m.speed, -rr.max_speed, rr.max_speed);
        car.side = m.side;
        car.vy = m.vy;
        car.steer = m.steer;
        car.rush.spin = m.spin;
        car.grounded = true;
        s.motion = m;
        s.motion.speed = car.speed;
    }

    pub fn step(r: *Room, now: f64) void {
        const dt = movement.dt;

        r.tick += 1;

        if (!r.gridded) r.toLobby();

        for (&r.seats, 0..) |*s, i| {
            if (!s.used or s.bot) continue;

            if (now - s.seen_at > rr.human_timeout) {
                server.log("race room {d}: {s} timed out", .{ r.code, net.nameSlice(&s.name) });
                r.drop(i);
            }
        }

        r.updateGhosts(now);

        switch (r.phase) {
            .lobby => r.lobbyTick(),
            .countdown, .running => r.raceTick(dt, now),
            .results => if (r.rules.ranked) r.rankedTick() else if (r.tick >= r.phase_end) r.toLobby(),
            _ => r.toLobby(),
        }
    }

    fn rankedTick(r: *Room) void {
        const count = r.readyCount();

        if (count.humans == 0 or count.ready < count.humans) return;

        r.toLobby();
        r.startHeat();
    }

    fn updateGhosts(r: *Room, now: f64) void {
        var changed = false;

        for (&r.seats, 0..) |*s, i| {
            if (!s.used or s.bot or s.watching) continue;

            const silent = r.phase == .running and now - s.seen_at > rr.human_ghost;

            if (silent == s.ghost) continue;

            s.ghost = silent;
            s.spoiled = s.spoiled or silent;
            changed = true;

            if (!silent) s.motion = rr.Motion.of(r.cars[i]);

            if (silent) server.log("race room {d}: {s} went quiet, a bot drives the car", .{ r.code, net.nameSlice(&s.name) });
        }

        if (changed) r.syncFlags();
    }

    fn lobbyTick(r: *Room) void {
        const count = r.readyCount();

        if (count.humans == 0) {
            r.ready_since = 0;

            return;
        }

        if (count.ready == 0) r.ready_since = 0 else if (r.ready_since == 0) r.ready_since = r.tick;

        const waited = r.ready_since > 0 and r.tick - r.ready_since >= ticks(rr.lobby_wait_s);

        if (count.ready == count.humans or count.wish or waited) r.startHeat();
    }

    fn catchUp(r: *Room, now: f64) [rr.slots]Vec3 {
        var lag: [rr.slots]Vec3 = @splat(.{});

        for (&r.seats, &r.cars, &lag, 0..) |s, *car, *by, i| {
            if (!r.racingSeat(i) or !r.state.external[i] or r.state.crashed(i)) continue;

            const age: f32 = @floatCast(now - s.input_at);
            const at = s.motion.ahead(@max(0, age) + s.ping_ms / 2000, 0).pos;

            by.* = at.sub(car.pos);
            car.pos = at;
        }

        return lag;
    }

    fn raceTick(r: *Room, dt: f32, now: f64) void {
        const t = &race.route.track;
        const lag = r.catchUp(now);

        r.nitro.prepare(&r.state, &r.cars);

        for (r.seats, 0..) |s, i| {
            if (!s.used or !(s.bot or s.ghost) or r.state.ignored[i]) continue;

            var input = r.bots.drive(&r.state, &r.cars, i, dt);
            const ahead = r.state.racers[i].route_distance + @max(r.cars[i].speed, 10) * 1.3;

            r.nitro.botInput(&r.state, &r.cars, i, &input, r.bots.plannedSpeed(r.cars[i].kind, t.indexAt(ahead)), dt);
            vehicle.step(&r.cars[i], input, world.pieces, dt);
        }

        r.bots.step();
        r.nitro.step(&r.state, &r.cars, dt);
        r.collide();
        var intents: [rr.slots]brawl.Intent = @splat(.{});
        var recovering: [rr.slots]bool = @splat(false);
        const scene: shared.brawlbot.Scene = .{ .state = &r.state, .cars = &r.cars, .drivers = &r.bots, .field = &r.combat };

        r.mind.step();

        for (&r.seats, 0..) |*seat, i| {
            if (!r.racingSeat(i)) continue;

            if (r.state.external[i] and r.phase == .running) {
                const rush_state = &r.cars[i].rush;
                rush_state.guard = @max(0, rush_state.guard - dt);
                rush_state.stun = @max(0, rush_state.stun - dt);
            }
            if (!seat.bot and !seat.ghost and now - seat.input_at < 0.25) {
                intents[i] = seat.fight.intent(seat.leaning);
            } else if (seat.bot or seat.ghost) {
                r.mind.think(scene, i, &intents[i], dt);
            }
            seat.fight.spend();
        }
        const head = r.combat.event_head;
        r.combat.step(&r.state, &r.cars, &intents, dt);
        r.mind.warn(scene);

        var events = r.combat.eventsSince(head);

        while (events.next()) |e| {
            if (e.kind == .knockout) r.state.crash(e.to);
        }

        for (&r.cars, lag) |*car, by| car.pos = car.pos.sub(by);

        if (head != r.combat.event_head) r.combat_at = r.tick;

        for (0..rr.slots) |i| {
            recovering[i] = r.state.external[i] and r.state.crashed(i);
            if (recovering[i]) {
                r.state.external[i] = false;
                vehicle.step(&r.cars[i], .{}, world.pieces, dt);
            }
        }
        r.state.step(&r.cars, dt);
        for (recovering, 0..) |recover, i| {
            if (!recover) continue;
            r.state.external[i] = true;
            r.seats[i].motion = rr.Motion.of(r.cars[i]);
        }
        for (&r.cars, 0..) |*car, i| {
            if (r.state.external[i] and !recovering[i]) {
                for (&car.flat) |*flat| flat.* = @max(0, flat.* - dt);
            }
        }

        for (r.seats, 0..) |s, i| {
            if (s.used and !s.bot and !s.ghost) r.cars[i].prev = r.cars[i].pos;
        }

        if (r.state.phase == .running and r.phase == .countdown) r.phase = .running;

        var racers: u8 = 0;
        var done: u8 = 0;
        var humans_left: u8 = 0;

        for (r.seats, 0..) |s, i| {
            if (!r.racingSeat(i)) continue;

            racers += 1;

            const finished = r.state.racers[i].finish_place > 0;

            if (finished) done += 1 else if (!s.bot) humans_left += 1;
        }

        if (done > 0 and r.first_finish == 0) r.first_finish = r.tick;

        const graced = r.first_finish > 0 and r.tick - r.first_finish >= ticks(rr.finish_grace_s);
        const no_humans = r.humans() == 0;

        if (r.phase == .running and (done == racers or humans_left == 0 or graced or no_humans)) r.endHeat();
    }

    fn collide(r: *Room) void {
        for (0..rr.slots) |i| {
            for (i + 1..rr.slots) |j| {
                const bot_i = r.seats[i].used and r.seats[i].bot and !r.state.ignored[i];
                const bot_j = r.seats[j].used and r.seats[j].bot and !r.state.ignored[j];

                if (!bot_i and !bot_j) continue;

                if (r.seats[i].ghost or r.seats[j].ghost) continue;

                if (r.state.ignored[i] or r.state.ignored[j]) continue;

                push(&r.cars[i], &r.cars[j], if (bot_i) 1 else 0, if (bot_j) 1 else 0);
            }
        }
    }

    fn snapshot(r: *Room, udp: c_int, now: f64) void {
        var s: rr.State = .{ .time = r.time(), .phase = r.phase, .heat = r.heat, .timer_ds = r.timerDs(), .clock_ms = rr.millisOf(r.state.clock) };

        s.event_head = r.combat.event_head;
        var events = r.combat.eventsSince(s.event_head -| rr.combat_events);
        while (r.tick - r.combat_at < ticks(0.3)) {
            const event = events.next() orelse break;
            s.events[s.event_count] = event;
            s.event_count += 1;
        }

        for (r.seats, 0..) |seat, i| {
            if (!seat.used) continue;

            s.cars[s.count] = r.carOf(i, now);
            s.count += 1;
        }

        for (r.seats, 0..) |seat, i| {
            if (!seat.used or seat.bot) continue;

            s.you = @intCast(i);
            s.owned = r.combat.fighters[i].owned;
            s.echo = seat.last_time;
            s.held = @intFromFloat(std.math.clamp((now - seat.echo_at) * 1000, 0, 65535));

            var w: net.Writer = .{};

            w.start(.{ .kind = .race_state, .code = r.code, .token = seat.token });
            s.write(&w);
            server.sendTo(udp, seat.addr, w.bytes());

            if (r.tick % rr.roster_every == 0) r.sendRoster(udp, seat);
        }
    }

    pub fn carOf(r: *const Room, i: usize, now: f64) rr.Car {
        const seat = r.seats[i];
        const racer = r.state.racers[i];
        var flags: u8 = 0;
        const driven = seat.bot or seat.ghost;
        var m = if (driven) rr.Motion.of(r.cars[i]) else seat.motion;

        if (!seat.bot) m.pos = r.cars[i].pos;

        if (driven and r.cars[i].boosting) flags |= rr.CarFlag.boosting;
        if (driven and r.cars[i].grounded) flags |= rr.CarFlag.grounded;
        if (!driven and seat.boosting) flags |= rr.CarFlag.boosting;
        if (!driven and seat.grounded) flags |= rr.CarFlag.grounded;
        if (!driven and seat.leaning and !seat.watching and r.phase == .running and racer.finish_place == 0) flags |= rr.CarFlag.leaning;
        if (seat.ready) flags |= rr.CarFlag.ready;
        if (seat.bot) flags |= rr.CarFlag.bot;
        if (i == r.host) flags |= rr.CarFlag.host;
        if (seat.watching) flags |= rr.CarFlag.watching;

        const age: f64 = if (driven) 0 else (now - seat.input_at) * 1000 + seat.ping_ms / 2;

        const fighter = r.combat.fighters[i];
        var flat: [4]u8 = undefined;
        for (&flat, r.cars[i].flat) |*encoded, seconds| encoded.* = @intFromFloat(@round(seconds * 60));

        return .{
            .slot = @intCast(i),
            .flags = flags,
            .kind = seat.kind,
            .lap = racer.lap,
            .gate = racer.next_gate,
            .place = racer.finish_place,
            .age_ms = @intFromFloat(std.math.clamp(age, 0, 1000)),
            .progress = racer.progress,
            .motion = m,
            .fight = .{
                .tool = fighter.tool,
                .mag = if (fighter.tool.gun()) fighter.mags[fighter.tool.weapon()] else 0,
                .spare = if (fighter.tool.gun()) fighter.spare[fighter.tool.weapon()] else 0,
                .health = fighter.health,
                .hull = fighter.hull,
                .reload = fighter.reload,
                .out = r.state.crashed(i) and !r.cars[i].smash.on(),
                .lock = fighter.lock,
                .wheel = fighter.wheel,
                .aim = .{ .x = fighter.aim_yaw, .y = fighter.aim_pitch },
                .side = fighter.side,
                .move = fighter.move,
                .timer = fighter.timer,
                .charge = fighter.charge,
                .heavy = fighter.heavy,
                .target = fighter.target,
                .held_by = fighter.held_by,
                .spin = fighter.spin,
                .flat = flat,
            },
        };
    }

    fn timerDs(r: *const Room) u16 {
        const left: f32 = switch (r.phase) {
            .lobby => if (r.ready_since > 0) rr.lobby_wait_s - @as(f32, @floatFromInt(r.tick - r.ready_since)) / net.tick_hz else 0,
            .countdown => r.state.countdown,
            .running => if (r.first_finish > 0) rr.finish_grace_s - @as(f32, @floatFromInt(r.tick - r.first_finish)) / net.tick_hz else 0,
            .results => @as(f32, @floatFromInt(r.phase_end -| r.tick)) / net.tick_hz,
            _ => 0,
        };

        return @intFromFloat(std.math.clamp(@ceil(left * 10), 0, 65535));
    }

    pub fn roster(r: *const Room) rr.Roster {
        var ro: rr.Roster = .{ .rules = r.rules.encode() };

        for (r.seats, 0..) |seat, i| {
            if (!seat.used) continue;

            const racer = r.state.racers[i];
            var flags: u8 = 0;

            if (seat.ready) flags |= rr.CarFlag.ready;
            if (seat.bot) flags |= rr.CarFlag.bot;
            if (i == r.host) flags |= rr.CarFlag.host;
            if (seat.watching) flags |= rr.CarFlag.watching;

            ro.entries[ro.count] = .{ .slot = @intCast(i), .flags = flags, .kind = seat.kind, .name = seat.name, .best_ms = rr.millisOf(racer.best_lap), .last_ms = rr.millisOf(racer.last_lap), .finish_ms = if (r.rules.ranked) r.rankedMillis(i) orelse 0 else if (racer.finish_place > 0) rr.millisOf(racer.finish_time) else 0 };
            ro.count += 1;
        }

        return ro;
    }

    fn sendRoster(r: *const Room, udp: c_int, to: Seat) void {
        var w: net.Writer = .{};

        w.start(.{ .kind = .race_roster, .code = r.code, .token = to.token });
        r.roster().write(&w);
        server.sendTo(udp, to.addr, w.bytes());
    }
};

fn extent(v: vehicle.Vehicle, n: Vec3) f32 {
    const s = v.spec();

    return @abs(n.dot(v.nose())) * s.length * 0.46 + @abs(n.dot(v.flank())) * s.width * 0.48;
}

fn velocityOf(v: vehicle.Vehicle) Vec3 {
    return v.forward().scale(v.speed).add(v.right().scale(v.side));
}

fn setVelocity(v: *vehicle.Vehicle, vel: Vec3) void {
    v.speed = vel.dot(v.forward());
    v.side = vel.dot(v.right());
}

pub fn push(a: *vehicle.Vehicle, b: *vehicle.Vehicle, move_a: f32, move_b: f32) void {
    if (move_a + move_b <= 0) return;

    const d = b.pos.sub(a.pos);
    const flat = Vec3{ .x = d.x, .z = d.z };
    const dist = flat.length();
    const reach = (a.spec().length + b.spec().length) * 0.5;

    if (dist >= reach or dist < 0.001 or @abs(d.y) > 2) return;

    const n = flat.scale(1 / dist);
    const overlap = extent(a.*, n) + extent(b.*, n) - dist;

    if (overlap <= 0 or rush.ghosting(a, b)) return;

    const ma = vehicle.massOf(a.*) * (2 - move_a);
    const mb = vehicle.massOf(b.*) * (2 - move_b);
    const wa = if (move_a == 0) 0 else if (move_b == 0) 1 else mb / (ma + mb);
    const wb = if (move_b == 0) 0 else if (move_a == 0) 1 else ma / (ma + mb);

    a.pos = a.pos.sub(n.scale(overlap * wa));
    b.pos = b.pos.add(n.scale(overlap * wb));

    const va = velocityOf(a.*);
    const vb = velocityOf(b.*);
    const closing = va.sub(vb).dot(n);

    if (closing <= 0) return;

    const impulse = closing * 1.2;

    if (wa > 0) setVelocity(a, va.sub(n.scale(impulse * wa)));
    if (wb > 0) setVelocity(b, vb.add(n.scale(impulse * wb)));
}

var rooms: [1000]?*Room = @splat(null);
var udp_fd: c_int = -1;
var master_fd: c_int = -1;
var seed_rng: std.Random.DefaultPrng = undefined;

fn joined(addr: Addr, r: *Room, slot: usize, nonce: u32) void {
    var w: net.Writer = .{};

    w.start(.{ .kind = .joined, .code = r.code, .token = r.seats[slot].token });
    w.u8v(@intCast(slot));
    w.u8v(@backingInt(terrain.current));
    w.u8v(@backingInt(r.environment));
    w.u32v(nonce);
    (net.Clock{}).write(&w);
    w.u8v(2);
    w.u8v(r.rules.encode());
    server.sendTo(udp_fd, addr, w.bytes());
}

fn refuse(addr: Addr, code: u16, reason: net.Reason, nonce: u32) void {
    var w: net.Writer = .{};

    w.start(.{ .kind = .reject, .code = code });
    w.u8v(@backingInt(reason));
    w.u32v(nonce);
    server.sendTo(udp_fd, addr, w.bytes());
}

fn closeRoom(code: u16) void {
    const r = rooms[code] orelse return;

    std.heap.page_allocator.destroy(r);
    rooms[code] = null;

    const msg = [3]u8{ 'x', @truncate(code), @truncate(code >> 8) };

    _ = send(master_fd, &msg, msg.len, c.MSG.DONTWAIT);
    server.log("race room {d} expired", .{code});
}

fn evict(acct: u32) void {
    for (rooms) |maybe| {
        const r = maybe orelse continue;

        for (r.seats, 0..) |s, i| {
            if (s.used and !s.bot and s.acct == acct) r.drop(i);
        }
    }
}

fn findByToken(r: *Room, token: u32) ?usize {
    for (r.seats, 0..) |s, i| {
        if (s.used and !s.bot and s.token == token) return i;
    }

    return null;
}

pub fn newRoom(code: u16, rules: rr.Rules, now: f64, seed: u64) ?*Room {
    const r = std.heap.page_allocator.create(Room) catch return null;

    r.* = .{ .code = code, .rules = rules, .empty_since = now, .prng = std.Random.DefaultPrng.init(seed) };

    for (0..rr.slots) |i| r.park(i);

    r.toLobby();

    return r;
}

fn onPacket(addr: Addr, data: []const u8, now: f64) void {
    var rd: net.Reader = .{ .data = data };
    const h = rd.header() orelse return;

    if (h.code >= rooms.len) return;

    switch (h.kind) {
        .create => {
            _ = rd.u8v();

            const nonce = rd.u32v();
            const name = rd.name();
            const acct = rd.u32v();
            const rules = rr.Rules.decode(rd.u8v());
            _ = rd.u8v(); // Combat room flags.

            if (rules.ranked and acct == 0) return refuse(addr, 0, .no_login, nonce);

            if (rooms[h.code] == null) {
                rooms[h.code] = newRoom(h.code, rules, now, seed_rng.random().int(u64)) orelse return refuse(addr, 0, .busy, nonce);
                rooms[h.code].?.environment = shared.environment.Id.fromByte(rd.u8v());
                rooms[h.code].?.owner = acct;
                server.log("race room {d}: {d} laps, {s}, bots {s}", .{ h.code, rules.laps, if (rules.bike) "bikes" else "cars", if (rules.bots) @tagName(rules.level) else "off" });
            }

            const r = rooms[h.code].?;

            if (!r.welcomes(acct)) return refuse(addr, h.code, .private, nonce);

            if (acct != 0 and !r.seated(addr, nonce)) evict(acct);

            const slot = r.join(addr, name, acct, nonce, now) orelse return refuse(addr, h.code, .full, nonce);

            joined(addr, r, slot, nonce);
        },
        .join => {
            const name = rd.name();
            const nonce = rd.u32v();
            const acct = rd.u32v();
            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, nonce);

            if (!r.welcomes(acct)) return refuse(addr, h.code, .private, nonce);

            if (acct != 0) {
                for (rooms) |maybe| {
                    const other = maybe orelse continue;

                    if (other == r) continue;

                    for (other.seats, 0..) |s, i| {
                        if (s.used and !s.bot and s.acct == acct) other.drop(i);
                    }
                }
            }

            const slot = r.join(addr, name, acct, nonce, now) orelse return refuse(addr, h.code, .full, nonce);

            joined(addr, r, slot, nonce);
        },
        .race_input => {
            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, 0);
            const slot = findByToken(r, h.token) orelse return refuse(addr, h.code, .no_room, 0);
            const in = rr.Input.read(&rd);

            if (!rd.ok) return;

            r.onInput(slot, addr, in, now);
        },
        .input => {
            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, 0);
            const slot = findByToken(r, h.token) orelse return refuse(addr, h.code, .no_room, 0);

            r.seats[slot].seen_at = now;
            r.seats[slot].addr = addr;
        },
        .leave => {
            const r = rooms[h.code] orelse return;
            const slot = findByToken(r, h.token) orelse return;

            r.drop(slot);
        },
        else => {},
    }
}

pub fn worker(map: terrain.Map, udp: c_int, fd: c_int) void {
    udp_fd = udp;
    master_fd = fd;
    seed_rng = std.Random.DefaultPrng.init(@intFromFloat(server.now() * 1e6));
    terrain.current = map;
    terrain.configure();
    world.build(std.heap.page_allocator);
    race.route.load(race.route.current());
    server.log("race world {s} ready: {d} pieces, track {d:.0} m, {d} gates", .{ @tagName(map), world.pieces.len, race.route.track.length, race.route.track.gate_count });

    const tick: f64 = 1.0 / @as(f64, net.tick_hz);
    var next = server.now();

    while (true) {
        const now = server.now();
        const wait: c_int = @intFromFloat(@max(0, (next - now) * 1000));
        var fds = [_]c.pollfd{.{ .fd = fd, .events = c.POLL.IN, .revents = 0 }};

        if (c.poll(&fds, 1, wait) > 0) {
            if (fds[0].revents & (c.POLL.HUP | c.POLL.ERR) != 0) c._exit(0);

            var count: u32 = 0;

            while (count < 512) : (count += 1) {
                var buf: [net.max_packet + @sizeOf(Addr)]u8 = undefined;
                const n = recv(fd, &buf, buf.len, c.MSG.DONTWAIT);

                if (n == 0) c._exit(0);

                if (n < @as(isize, @sizeOf(Addr))) break;

                var addr: Addr = undefined;

                @memcpy(std.mem.asBytes(&addr), buf[0..@sizeOf(Addr)]);
                onPacket(addr, buf[@sizeOf(Addr)..@intCast(n)], server.now());
            }
        }

        var steps: u32 = 0;

        while (server.now() >= next and steps < 10) : (steps += 1) {
            next += tick;

            const t = server.now();

            for (&rooms, 0..) |*slot, code| {
                const r = slot.* orelse continue;

                r.step(t);

                if (r.tick % net.snapshot_every == 0) r.snapshot(udp, t);

                if (r.expired(t)) closeRoom(@intCast(code));
            }
        }

        if (server.now() > next + 1) next = server.now();
    }
}

const test_addr: Addr = .{ .port = 4000, .addr = 0x0100007f };

fn testRoom(rules: rr.Rules) !*Room {
    terrain.current = .courtyard;

    return newRoom(42, rules, 0, 7) orelse error.OutOfMemory;
}

fn dropRoom(r: *Room) void {
    std.heap.page_allocator.destroy(r);
}

fn peer(port: u16) Addr {
    return .{ .port = port, .addr = 0x0100007f };
}

fn ready(r: *Room, slot: usize, flags: u8, now: f64) void {
    r.seats[slot].last_time += 1;
    r.onInput(slot, r.seats[slot].addr, .{ .time = r.seats[slot].last_time + 1, .flags = flags, .kind = r.seats[slot].kind }, now);
}

fn runFor(r: *Room, seconds: f32, now: *f64) void {
    var t: f32 = 0;

    while (t < seconds) : (t += movement.dt) {
        now.* += movement.dt;

        for (&r.seats) |*s| {
            if (s.used and !s.bot) s.seen_at = now.*;
        }

        r.step(now.*);
    }
}

fn drive(r: *Room, slot: usize, to: Vec3, now: *f64) void {
    const s = &r.seats[slot];
    const from = r.cars[slot].pos;
    const steps: usize = @max(1, @as(usize, @intFromFloat(@ceil(from.distance(to) / 1.2))));

    for (1..steps + 1) |k| {
        now.* += 1.0 / 30.0;
        s.seen_at = now.*;

        const at = from.lerp(to, @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(steps)));

        r.onInput(slot, s.addr, .{ .time = s.last_time + 33, .kind = s.kind, .motion = .{ .pos = at, .speed = 36 } }, now.*);
        r.step(now.*);
        r.step(now.*);
    }
}

fn teleport(r: *Room, slot: usize, to: Vec3, now: *f64) void {
    const s = &r.seats[slot];

    now.* += 1.0 / 30.0;
    s.seen_at = now.*;
    r.onInput(slot, s.addr, .{ .time = s.last_time + 33, .kind = s.kind, .motion = .{ .pos = to } }, now.*);
    r.step(now.*);
}

fn lapAround(r: *Room, slot: usize, now: *f64) void {
    const t = &race.route.track;

    for (0..t.gate_count) |gi| {
        const g = t.gates[gi];

        drive(r, slot, g.pos.sub(g.tangent.scale(3)), now);
        drive(r, slot, g.pos.add(g.tangent.scale(3)), now);
    }
}

test "reordered inputs keep the latest race effects and do not reclaim a ghost car" {
    const r = try testRoom(.{ .bots = false });
    defer dropRoom(r);
    const i = r.join(peer(1), net.nameOf("alpha"), 1, 11, 0).?;
    const s = &r.seats[i];
    r.onInput(i, peer(1), .{ .time = 80, .flags = rr.InFlag.boosting | rr.InFlag.grounded, .kind = s.kind }, 1);
    s.ghost = true;
    r.onInput(i, peer(2), .{ .time = 60, .kind = s.kind }, 2);
    try std.testing.expect(s.ghost and s.boosting and s.grounded);
    try std.testing.expectEqual(80, s.last_time);
    try std.testing.expectEqual(1, s.addr.port);
    try std.testing.expectEqual(1, s.seen_at);
    r.onInput(i, peer(2), .{ .time = 100, .kind = s.kind }, 3);
    try std.testing.expect(!s.ghost and !s.boosting and !s.grounded);
    try std.testing.expectEqual(100, s.last_time);
    try std.testing.expectEqual(2, s.addr.port);
}

test "reordered race timestamps cross zero and reset only for a new seat" {
    const r = try testRoom(.{ .bots = false });
    defer dropRoom(r);
    const i = r.join(peer(1), net.nameOf("alpha"), 1, 11, 0).?;
    const s = &r.seats[i];
    r.onInput(i, peer(1), .{ .time = 0xffff_fff0, .kind = s.kind }, 1);
    s.ghost = true;
    r.onInput(i, peer(1), .{ .time = 0, .kind = s.kind }, 2);
    try std.testing.expect(!s.ghost and s.last_time == 0);
    r.onInput(i, peer(1), .{ .time = 0xffff_ffff, .kind = s.kind }, 3);
    try std.testing.expectEqual(0, s.last_time);
    r.onInput(i, peer(1), .{ .time = 300, .kind = s.kind }, 4);
    try std.testing.expectEqual(300, s.last_time);
    r.drop(i);
    const j = r.join(peer(2), net.nameOf("alpha"), 1, 12, 5).?;
    try std.testing.expectEqual(i, j);
    r.onInput(j, peer(2), .{ .time = 5, .kind = s.kind }, 6);
    try std.testing.expectEqual(5, s.last_time);
}

test "a race room fills the grid with bots and waits for ready" {
    const r = try testRoom(.{ .laps = 1 });

    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;

    try std.testing.expectEqual(@as(u8, 1), r.humans());
    try std.testing.expectEqual(@as(u8, rr.slots - 1), r.botCount());
    try std.testing.expectEqual(@as(u8, @intCast(a)), r.host);

    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;

    try std.testing.expect(a != b);
    try std.testing.expectEqual(@as(u8, rr.slots - 2), r.botCount());

    runFor(r, 1, &now);
    try std.testing.expectEqual(rr.Phase.lobby, r.phase);

    ready(r, a, rr.InFlag.ready, now);
    runFor(r, 0.2, &now);
    try std.testing.expectEqual(rr.Phase.lobby, r.phase);

    ready(r, b, rr.InFlag.ready, now);
    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.countdown, r.phase);

    runFor(r, rr.countdown_s + 0.2, &now);
    try std.testing.expectEqual(rr.Phase.running, r.phase);
}

test "the host can start before everyone is ready" {
    const r = try testRoom(.{ .bots = false });

    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;

    try std.testing.expectEqual(@as(u8, 0), r.botCount());

    ready(r, b, rr.InFlag.start, now);
    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.lobby, r.phase);

    ready(r, a, rr.InFlag.start, now);
    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.countdown, r.phase);
}

test "race room relays current car lean and clears it on the next grid" {
    const r = try testRoom(.{ .bots = false });
    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    ready(r, a, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);
    try std.testing.expectEqual(rr.Phase.running, r.phase);

    const motion = rr.Motion.of(r.cars[a]);
    r.onInput(a, peer(1), .{ .time = 100, .flags = rr.InFlag.leaning, .motion = motion }, now);
    try std.testing.expect(r.carOf(a, now).flags & rr.CarFlag.leaning != 0);

    r.onInput(a, peer(1), .{ .time = 99, .motion = motion }, now);
    try std.testing.expect(r.carOf(a, now).flags & rr.CarFlag.leaning != 0);

    r.onInput(a, peer(1), .{ .time = 101, .motion = motion }, now);
    try std.testing.expect(r.carOf(a, now).flags & rr.CarFlag.leaning == 0);

    r.onInput(a, peer(1), .{ .time = 102, .flags = rr.InFlag.leaning, .motion = motion }, now);
    r.toLobby();
    try std.testing.expect(!r.seats[a].leaning);
}

test "laps count only through every gate in order and a teleport skips nothing" {
    const r = try testRoom(.{ .laps = 1, .bots = false });

    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("cheat"), 2, 12, now).?;

    ready(r, a, rr.InFlag.ready, now);
    ready(r, b, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);
    try std.testing.expectEqual(rr.Phase.running, r.phase);

    const t = &race.route.track;
    const mid = t.gates[t.gate_count / 2];

    drive(r, b, r.cars[b].pos.add(.{ .x = 0.5 }), &now);
    teleport(r, b, mid.pos.sub(mid.tangent.scale(2)), &now);
    drive(r, b, mid.pos.add(mid.tangent.scale(3)), &now);

    try std.testing.expect(r.seats[b].teleports > 0);
    try std.testing.expectEqual(@as(u8, 0), r.state.racers[b].next_gate);
    try std.testing.expectEqual(@as(u8, 0), r.state.racers[b].lap);
    try std.testing.expectEqual(@as(u8, 0), r.state.racers[b].finish_place);

    lapAround(r, a, &now);

    try std.testing.expectEqual(@as(u8, 1), r.state.racers[a].lap);
    try std.testing.expectEqual(@as(u8, 1), r.state.racers[a].finish_place);
    try std.testing.expect(r.state.racers[a].finish_time > 0);
    try std.testing.expectEqual(@as(u8, 0), r.state.racers[b].finish_place);

    const snap = r.carOf(a, now);

    try std.testing.expectEqual(@as(u8, 1), snap.place);
    try std.testing.expect(r.roster().entries[0].finish_ms > 0 or r.roster().entries[1].finish_ms > 0);

    lapAround(r, b, &now);

    try std.testing.expectEqual(@as(u8, 2), r.state.racers[b].finish_place);

    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.results, r.phase);

    runFor(r, rr.results_s + 0.1, &now);
    try std.testing.expectEqual(rr.Phase.lobby, r.phase);
    try std.testing.expect(!r.seats[a].ready);
    try std.testing.expectEqual(@as(u8, 0), r.state.racers[a].finish_place);
}

test "a racer who leaves mid race hands the car to a bot and late joiners watch" {
    const r = try testRoom(.{ .laps = 2 });

    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;

    ready(r, a, rr.InFlag.ready, now);
    ready(r, b, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);

    const g = race.route.track.gates[0];

    drive(r, b, g.pos.sub(g.tangent.scale(3)), &now);
    drive(r, b, g.pos.add(g.tangent.scale(3)), &now);

    try std.testing.expectEqual(@as(u8, 1), r.state.racers[b].next_gate);

    r.drop(b);

    try std.testing.expect(r.seats[b].used and r.seats[b].bot);
    try std.testing.expectEqual(@as(u8, 1), r.state.racers[b].next_gate);
    try std.testing.expect(!r.state.external[b]);

    const before = r.cars[b].pos;

    runFor(r, 2, &now);
    try std.testing.expect(r.cars[b].pos.distance(before) > 5);

    const late = r.join(peer(3), net.nameOf("late"), 3, 13, now).?;

    try std.testing.expect(r.seats[late].watching);
    try std.testing.expect(r.state.ignored[late]);
    try std.testing.expectEqual(rr.Phase.running, r.phase);

    r.drop(a);
    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.results, r.phase);

    runFor(r, rr.results_s + 0.1, &now);
    try std.testing.expectEqual(rr.Phase.lobby, r.phase);
    try std.testing.expect(!r.seats[late].watching);
    try std.testing.expect(!r.state.ignored[late]);
    try std.testing.expectEqual(@as(u8, @intCast(late)), r.host);
}

test "a racer who goes quiet becomes a ghost a bot drives and gets the car back on return" {
    const r = try testRoom(.{ .laps = 2 });

    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;

    ready(r, a, rr.InFlag.ready, now);
    ready(r, b, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);

    const g = race.route.track.gates[0];

    drive(r, b, g.pos.sub(g.tangent.scale(3)), &now);
    drive(r, b, g.pos.add(g.tangent.scale(3)), &now);
    try std.testing.expect(r.state.external[b]);

    const frozen = r.cars[b].pos;
    var silent: f32 = 0;

    while (silent < 1.5) : (silent += movement.dt) {
        now += movement.dt;
        r.seats[a].seen_at = now;
        r.step(now);
    }

    try std.testing.expect(!r.seats[b].ghost);
    try std.testing.expect(r.state.external[b]);

    while (silent < 3) : (silent += movement.dt) {
        now += movement.dt;
        r.seats[a].seen_at = now;
        r.step(now);
    }

    try std.testing.expect(r.seats[b].used and !r.seats[b].bot and r.seats[b].ghost);
    try std.testing.expect(!r.state.external[b]);
    try std.testing.expect(r.cars[b].pos.distance(frozen) > 5);
    try std.testing.expect(r.carOf(b, now).flags & rr.CarFlag.bot == 0);

    const home = r.cars[b].pos;

    now += 1.0 / 30.0;
    r.seats[a].seen_at = now;
    r.onInput(b, r.seats[b].addr, .{ .time = r.seats[b].last_time + 33, .kind = r.seats[b].kind, .motion = .{ .pos = home, .speed = 30 } }, now);

    try std.testing.expect(!r.seats[b].ghost);
    try std.testing.expect(r.state.external[b]);
    try std.testing.expect(r.carOf(b, now).flags & rr.CarFlag.watching == 0);

    while (silent < 3 + rr.human_timeout + 1) : (silent += movement.dt) {
        now += movement.dt;
        r.seats[a].seen_at = now;
        r.step(now);
    }

    try std.testing.expect(r.seats[b].used and r.seats[b].bot);
}

test "a keepalive hands a held car back where the bot left it" {
    const r = try testRoom(.{ .laps = 2 });

    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;

    ready(r, a, rr.InFlag.ready, now);
    ready(r, b, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);

    var silent: f32 = 0;

    while (silent < 9) : (silent += movement.dt) {
        now += movement.dt;
        r.seats[a].seen_at = now;
        r.step(now);
    }

    try std.testing.expect(r.seats[b].ghost);

    r.seats[b].seen_at = now;
    r.updateGhosts(now);

    const back = r.carOf(b, now);

    try std.testing.expect(!r.seats[b].ghost and !r.seats[b].watching);
    try std.testing.expectApproxEqAbs(r.cars[b].yaw, back.motion.yaw, 0.001);
    try std.testing.expectApproxEqAbs(r.cars[b].speed, back.motion.speed, 0.001);
}

fn rankedStart(now: *f64) !*Room {
    const r = try testRoom(.solo);

    r.owner = 5;

    const slot = r.join(peer(1), net.nameOf("solo"), 5, 11, now.*).?;

    ready(r, slot, rr.InFlag.ready, now.*);
    runFor(r, rr.countdown_s + 0.2, now);
    try std.testing.expectEqual(rr.Phase.running, r.phase);

    return r;
}

test "a ranked race room times three laps alone and starts again only when asked" {
    var now: f64 = 1;
    const r = try rankedStart(&now);

    defer dropRoom(r);

    try std.testing.expectEqual(@as(u8, 0), r.botCount());
    try std.testing.expect(r.welcomes(5));
    try std.testing.expect(!r.welcomes(6));
    try std.testing.expect(!r.welcomes(0));

    for (0..3) |_| {
        try std.testing.expect(r.rankedMillis(r.host) == null);
        lapAround(r, r.host, &now);
    }

    try std.testing.expectEqual(rr.Phase.results, r.phase);

    const ms = r.rankedMillis(r.host).?;

    try std.testing.expectEqual(rr.millisOf(r.state.racers[r.host].finish_time), ms);
    try std.testing.expectEqual(ms, r.roster().entries[0].finish_ms);

    runFor(r, rr.results_s + 2, &now);
    try std.testing.expectEqual(rr.Phase.results, r.phase);

    ready(r, r.host, rr.InFlag.ready, now);
    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.countdown, r.phase);
    try std.testing.expect(r.rankedMillis(r.host) == null);
}

test "a ranked race room keeps no time after a lost connection or a quit" {
    var now: f64 = 1;
    const r = try rankedStart(&now);

    defer dropRoom(r);

    const slot = r.host;

    lapAround(r, slot, &now);

    var silent: f32 = 0;

    while (silent < 3) : (silent += movement.dt) {
        now += movement.dt;
        r.step(now);
    }

    try std.testing.expect(r.seats[slot].spoiled);

    r.state.racers[slot].finish_place = 1;
    r.state.racers[slot].finish_time = 900;
    try std.testing.expect(r.rankedMillis(slot) == null);
    try std.testing.expectEqual(@as(u32, 0), r.roster().entries[0].finish_ms);

    r.state.racers[slot].finish_place = 0;
    r.drop(slot);
    runFor(r, 0.1, &now);
    try std.testing.expectEqual(rr.Phase.results, r.phase);

    for (0..rr.slots) |i| try std.testing.expect(r.rankedMillis(i) == null);
}

test "a race room counts a gate passed while the connection stuttered" {
    var now: f64 = 1;
    const r = try rankedStart(&now);

    defer dropRoom(r);

    const slot = r.host;
    const s = &r.seats[slot];
    const g = race.route.track.gates[0];

    drive(r, slot, g.pos.sub(g.tangent.scale(9)), &now);
    now += 0.03;
    r.onInput(slot, s.addr, .{ .time = s.last_time + 250, .kind = s.kind, .motion = .{ .pos = g.pos.add(g.tangent.scale(9)), .speed = 72 } }, now);
    r.step(now);

    try std.testing.expectEqual(@as(u8, 1), r.state.racers[slot].next_gate);
    try std.testing.expect(!s.spoiled);
}

test "a ranked race room refuses jumps ahead and times that are too fast" {
    var now: f64 = 1;
    const r = try rankedStart(&now);

    defer dropRoom(r);

    const slot = r.host;
    const first = race.route.track.gates[0];

    drive(r, slot, first.pos.sub(first.tangent.scale(3)), &now);
    drive(r, slot, first.pos.add(first.tangent.scale(3)), &now);

    const before = r.cars[slot].pos;
    const ahead = race.route.track.gates[2];
    const spot = ahead.pos.sub(ahead.tangent.scale(3));

    teleport(r, slot, spot, &now);
    try std.testing.expect(r.cars[slot].pos.distance(before) < 5);
    try std.testing.expect(!r.seats[slot].spoiled);

    for (0..skip_limit + 1) |_| teleport(r, slot, spot, &now);
    try std.testing.expect(r.seats[slot].spoiled);

    r.seats[slot].spoiled = false;
    r.state.racers[slot].finish_place = 1;
    r.state.racers[slot].finish_time = 1;
    try std.testing.expect(r.rankedMillis(slot) == null);
}

test "a repeated create packet keeps the seat it already gave" {
    terrain.current = .courtyard;
    seed_rng = std.Random.DefaultPrng.init(3);

    var w: net.Writer = .{};

    w.start(.{ .kind = .create, .code = 77 });
    w.u8v(0);
    w.u32v(501);
    w.name(net.nameOf("alpha"));
    w.u32v(9);
    w.u8v((rr.Rules{ .laps = 1 }).encode());
    w.u8v(0);
    w.u8v(0);

    onPacket(peer(1), w.bytes(), 1);

    const r = rooms[77].?;

    defer {
        rooms[77] = null;
        dropRoom(r);
    }

    const slot = for (r.seats, 0..) |s, i| {
        if (s.used and !s.bot) break i;
    } else return error.TestUnexpectedResult;
    const token = r.seats[slot].token;

    onPacket(peer(1), w.bytes(), 1.3);

    try std.testing.expectEqual(@as(u8, 1), r.humans());
    try std.testing.expectEqual(token, r.seats[slot].token);
}

test "only cars of the room's class are accepted in the lobby" {
    const r = try testRoom(.{ .bike = false });

    defer dropRoom(r);

    const now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const bike = race.kindOf(.bike, 0);
    const car = race.kindOf(.car, 14);
    try std.testing.expectEqual(@as(u8, 27), car);
    try std.testing.expectEqualStrings("Elysium Veloce", vehicle.specs[car].name);

    r.onInput(a, peer(1), .{ .time = 5, .kind = bike }, now);
    try std.testing.expect(r.rules.fits(r.seats[a].kind));

    r.onInput(a, peer(1), .{ .time = 6, .kind = car }, now);
    try std.testing.expectEqual(car, r.seats[a].kind);
    try std.testing.expectEqual(car, r.cars[a].kind);
}

test "bots push off cars they hit and a human car never moves" {
    var a = vehicle.spawn(race.kindOf(.car, 0), .{}, 0);
    var b = vehicle.spawn(race.kindOf(.car, 1), .{ .x = 1 }, 0);

    push(&a, &b, 0, 1);

    try std.testing.expectEqual(@as(f32, 0), a.pos.x);
    try std.testing.expect(b.pos.x > 1);
}

test "online race aim and fire spend ammo and damage another driver" {
    const r = try testRoom(.{ .bots = false });
    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;
    ready(r, a, rr.InFlag.ready, now);
    ready(r, b, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);
    try std.testing.expectEqual(rr.Phase.running, r.phase);

    const start = r.cars[a].pos;
    const across = brawl.lateral(r.cars[a]);
    const target = start.add(across.scale(6));
    var fight: rr.FightInput = .{ .flags = rr.FightInput.fire };
    fight.angles(std.math.atan2(across.x, across.z) - r.cars[a].yaw, -0.08);

    const ammo = r.carOf(a, now).fight.mag;
    for (0..150) |_| {
        now += 1.0 / 60.0;
        r.onInput(a, peer(1), .{
            .time = r.seats[a].last_time + 1,
            .flags = rr.InFlag.leaning,
            .motion = .{ .pos = start, .yaw = r.cars[a].yaw },
            .fight = fight,
        }, now);
        r.onInput(b, peer(2), .{
            .time = r.seats[b].last_time + 1,
            .motion = .{ .pos = target, .yaw = r.cars[b].yaw },
        }, now);
        r.step(now);
    }

    try std.testing.expect(r.carOf(a, now).fight.mag < ammo);
    try std.testing.expect(r.carOf(b, now).fight.hull < 1);
    var events = r.combat.eventsSince(0);
    while (events.next()) |event| {
        if (event.kind == .shot and event.from == a and event.to == b and event.amount > 0) return;
    }
    return error.TestUnexpectedResult;
}

test "a kick lands on a rider at full speed when one player's packets run late" {
    const r = try testRoom(.{ .bots = false, .bike = true });
    defer dropRoom(r);

    var now: f64 = 1;
    const a = r.join(peer(1), net.nameOf("alpha"), 1, 11, now).?;
    const b = r.join(peer(2), net.nameOf("bravo"), 2, 12, now).?;

    ready(r, a, rr.InFlag.ready, now);
    ready(r, b, rr.InFlag.ready, now);
    runFor(r, rr.countdown_s + 0.2, &now);

    const from = r.cars[a].pos;
    const yaw = r.cars[a].yaw;
    const along = r.cars[a].forward();
    const beside = brawl.lateral(r.cars[a]).scale(1.3);
    const speed: f32 = 25;
    const late: f32 = 0.12;

    for (0..90) |i| {
        now += 1.0 / 60.0;

        const t = @as(f32, @floatFromInt(i)) / 60;
        const fight: rr.FightInput = .{ .flags = if (i == 10) rr.FightInput.kick else 0, .side = 1 };

        r.onInput(a, peer(1), .{
            .time = r.seats[a].last_time + 1,
            .ping = @intFromFloat(late * 2000),
            .motion = .{ .pos = from.add(along.scale(speed * @max(0, t - late))), .yaw = yaw, .speed = speed },
            .fight = fight,
        }, now);
        r.onInput(b, peer(2), .{
            .time = r.seats[b].last_time + 1,
            .motion = .{ .pos = from.add(beside).add(along.scale(speed * t)), .yaw = yaw, .speed = speed },
        }, now);
        r.step(now);
    }

    var events = r.combat.eventsSince(0);

    while (events.next()) |event| {
        if (event.kind == .impact and event.from == a and event.to == b) return;
    }

    return error.TestUnexpectedResult;
}

test "online loadout drives the equipped gun and keeps ammo across replacements" {
    const r = try testRoom(.{ .bots = false });
    defer dropRoom(r);

    const now = 1;
    const slot = r.join(peer(1), net.nameOf("driver"), 1, 11, now).?;
    r.startHeat();

    const liner = brawl.Tool.of("Liner");
    const weapon = liner.weapon();
    var input: rr.Input = .{
        .time = 1,
        .loadout = .{ .revision = 1, .guns = .{ weapon, brawl.pistol.weapon(), net.none, net.none }, .selected = weapon },
    };
    var writer: net.Writer = .{};
    input.write(&writer);
    var reader: net.Reader = .{ .data = writer.bytes() };
    const decoded = rr.Input.read(&reader);
    try std.testing.expect(reader.ok);
    r.onInput(slot, peer(1), decoded, now);
    try std.testing.expectEqual(liner, r.carOf(slot, now).fight.tool);
    try std.testing.expectEqual(brawl.gunSpec(liner).mag, r.carOf(slot, now).fight.mag);

    r.combat.fighters[slot].mags[weapon] = 3;
    input.time = 2;
    input.loadout = .{ .revision = 2, .guns = .{ brawl.pistol.weapon(), net.none, 254, shared.weapons.knife }, .selected = weapon };
    r.onInput(slot, peer(1), input, now);
    try std.testing.expectEqual(brawl.pistol, r.carOf(slot, now).fight.tool);
    try std.testing.expect(!r.combat.fighters[slot].has(liner));

    input.time = 3;
    input.loadout = .{ .revision = 3, .guns = .{ weapon, net.none, net.none, net.none }, .selected = weapon };
    r.onInput(slot, peer(1), input, now);
    try std.testing.expectEqual(liner, r.carOf(slot, now).fight.tool);
    try std.testing.expectEqual(@as(u16, 3), r.carOf(slot, now).fight.mag);
}
