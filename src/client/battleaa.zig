const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const rules = shared.carguns;
const guided = shared.guided;
const Vec3 = shared.math.Vec3;
const game = @import("game.zig");
const battle = @import("battle.zig");
const arms = @import("arms.zig");
const air = @import("air.zig");
const carguns = @import("carguns.zig");
const ships = @import("ships.zig");
const trucks = @import("samtruck.zig");
const ui = @import("ui.zig");

const Mount = struct {
    kind: enum { car, truck, ship, fighter },
    i: usize,

    fn source(m: Mount) guided.Target {
        return switch (m.kind) {
            .car => .{ .vehicle = @intCast(m.i) },
            .truck => arms.truckTarget(m.i),
            .ship => .{ .ship = @intCast(m.i) },
            .fighter => .{ .jet = @intCast(m.i) },
        };
    }

    fn origin(m: Mount, g: *const game.Game) Vec3 {
        return switch (m.kind) {
            .car => g.vehicles[m.i].center().add(.{ .y = 0.7 }),
            .truck => trucks.trucks[m.i].pos.add(.{ .y = 3.4 }),
            .ship => ships.bridge(ships.ships[m.i]),
            .fighter => air.crafts[m.i].center(),
        };
    }

    fn groundWait(m: Mount, g: *const game.Game) f32 {
        return switch (m.kind) {
            .car => carguns.racks[m.i].missileWait(rules.kindOf(g.vehicles[m.i].kind)),
            .truck => trucks.trucks[m.i].missileWait(),
            else => 0,
        };
    }

    fn dwell(m: Mount) f32 {
        return if (m.kind == .fighter) 0.7 else rules.air_lock;
    }

    fn count(m: Mount) u8 {
        return if (m.kind == .car) rules.pair_count else rules.air_count;
    }
};

var mount: ?Mount = null;
var sight: guided.Lock = .{};
var volley: rules.Volley = .{};
var bank: u8 = 0;
var trigger: enum { free, waiting, fired } = .free;

pub fn reset() void {
    mount = null;
    sight = .{};
    volley.cancel();
    trigger = .free;
}

pub fn tracking() bool {
    return sight.target == .jet;
}

pub fn locked() bool {
    return sight.full;
}

fn selected(g: *const game.Game) ?Mount {
    if (!battle.playing(g) or g.dead > 0 or battle.watching() or battle.picking() or battle.holding() or @import("missilecam.zig").riding()) return null;
    if (air.seat) |i| return if (air.crafts[i].alive()) .{ .kind = .fighter, .i = i } else null;
    if (ships.seat) |i| return if (ships.alive(i)) .{ .kind = .ship, .i = i } else null;
    if (trucks.seat) |i| return if (trucks.trucks[i].alive()) .{ .kind = .truck, .i = i } else null;
    return .{ .kind = .car, .i = carguns.armed(g) orelse return null };
}

pub fn hostile(j: u8) bool {
    if (j >= air.crafts.len or air.seat == @as(usize, j)) return false;
    const a = air.crafts[j];
    if (!a.alive() or a.grounded) return false;
    const pilot = @import("captains.zig").pilotOf(.{ .jet = j }) orelse return false;
    return !battle.protected(pilot) and game.hostileSlot(game.you, pilot);
}

fn acquire(g: *const game.Game, m: Mount) ?guided.Target {
    const from = m.origin(g);
    const look = if (m.kind == .fighter) air.crafts[m.i].forward() else shared.math.lookDir(g.yaw, g.pitch);
    var best: ?u8 = null;
    var least: f32 = 1e9;
    for (air.crafts, 0..) |a, index| {
        const j: u8 = @intCast(index);
        if (!hostile(j)) continue;
        const at = a.center();
        const error_angle = if (m.kind == .fighter) blk: {
            const to = at.sub(from);
            const len = to.length();
            if (len < 12 or len > 1900 or to.dot(look) < 0.9 * len) continue;
            break :blk guided.angle(look, to);
        } else rules.seesJet(from, look, at) orelse continue;
        const score = error_angle - if (tracking() and sight.target.jet == j) @as(f32, 0.025) else 0;
        if (score >= least) continue;
        least = score;
        best = j;
    }
    const j = best orelse return null;
    return if (arms.sees(from, air.crafts[j].center())) .{ .jet = j } else null;
}

fn take(m: Mount) bool {
    const row = @import("weaponrow.zig");
    switch (m.kind) {
        .car => return rules.fire(&carguns.racks[m.i]),
        .truck => {
            const t = &trucks.trucks[m.i];
            if (t.kind == .battle_tank) return shared.samtruck.fireTankVolley(t);
            const gunner = !battle.online() and trucks.place == 1;
            if (!gunner and !t.steady()) row.say("Stop to shoot", .{});
            const prev = t.lock;
            t.lock = sight;
            defer t.lock = prev;
            return shared.samtruck.fire(t, t.pos, t.forward(), game.you, gunner) != null;
        },
        .ship => {
            const s = &ships.ships[m.i];
            if (s.missiles == 0) row.say("Missiles reloading", .{});
            const prev = s.lock;
            s.lock = sight;
            defer s.lock = prev;
            return shared.ship.takeMissile(s);
        },
        .fighter => {
            const a = &air.crafts[m.i];
            if (a.missiles == 0) row.say("Missiles reloading", .{});
            if (a.missiles == 0 or a.missile_cd > 0) return false;
            a.missiles -= 1;
            a.missile_cd = 0.6;
            return true;
        },
    }
}

fn fire(g: *game.Game, m: Mount, j: u8, n: u8) bool {
    const i = m.i;
    const from = switch (m.kind) {
        .car => carguns.airMuzzle(g, i, n, bank),
        .truck => trucks.airMuzzle(i, n),
        .ship => ships.airMuzzle(i, n),
        .fighter => blk: {
            const a = air.crafts[i];
            const b = a.basis();
            const side: f32 = if (n % 2 == 0) 1 else -1;
            break :blk a.center().sub(b.y.scale(1.1)).add(b.x.scale(side * a.spec().radius * 0.3));
        },
    };
    const damage: f32 = switch (m.kind) {
        .car => rules.paired_damage,
        .truck => rules.airDamage(if (trucks.trucks[i].kind == .battle_tank) rules.shell_jet else shared.samtruck.damage),
        .ship => rules.airDamage(shared.ship.missile_damage),
        .fighter => rules.airDamage(1100),
    };
    const a = air.crafts[j];
    const speed: f32 = if (m.kind == .fighter) @max(55, air.crafts[i].speed + 12) else 55;
    const shot = guided.launchMade(.air, rules.air_make, from, rules.airVelocity(from, a.center(), n, speed), game.you, .{ .jet = j });
    const slot = arms.launchVolley(shot, damage, m.source(), n) orelse return false;
    if (m.kind == .car) {
        const v = g.vehicles[i];
        const way = shot.vel.normalize();
        arms.loose(slot, if (v.twoWheeled()) .bike else .car, from.sub(way.scale(0.54)), from.sub(way.scale(1.58)), way, v.forward().scale(v.speed), true);
        arms.shots[slot].size = if (v.twoWheeled()) 0.42 else 0.55;
    }
    if (m.kind == .fighter) {
        @import("jetarms.zig").railDust(air.crafts[i], from);
        arms.shots[slot].kind = .air;
        arms.shots[slot].met = true;
    }
    if (n == 0) {
        arms.kick(0.45);
        @import("haptics.zig").play(.rocket, 0.8);
        g.shots +%= 1;
    }
    return true;
}

pub fn route(g: *game.Game, dt: f32, c: *game.Controls) void {
    const next = if (c.enter or c.seat != null) null else selected(g);
    if (!std.meta.eql(mount, next)) {
        reset();
        mount = next;
    }
    const m = mount orelse return;
    const held = c.fire_down or c.fire_pressed or c.aim;
    if (!held) trigger = .free;

    const seen = acquire(g, m);
    guided.lockStep(&sight, seen, m.dwell(), dt);
    if (volley.remaining > 0) {
        if (!hostile(volley.jet)) volley.cancel() else if (volley.step(dt)) |j| {
            if (!fire(g, m, j, m.count() - 1 - volley.remaining)) volley.cancel();
        }
    }

    if (trigger == .free and seen == null) return;
    if (held and trigger == .free) trigger = .waiting;
    c.fire_down = false;
    c.fire_pressed = false;
    c.aim = false;
    if (!sight.full or trigger != .waiting or volley.remaining != 0) return;
    trigger = .fired;
    const wait = m.groundWait(g);
    if (wait > 0) return @import("weaponrow.zig").reloading(wait);
    const count = m.count();
    if (!carguns.roomFor(if (m.kind == .car) count else 1)) return;
    if (m.kind == .car) bank = carguns.racks[m.i].rounds;
    if (!take(m)) return;
    if (fire(g, m, sight.target.jet, 0)) volley.startCount(sight.target.jet, count);
}

pub fn hud(g: *const game.Game, font: rl.Font, cam: rl.Camera3D) void {
    const m = mount orelse return;
    if (!tracking() or !hostile(sight.target.jet)) return;
    const a = air.crafts[sight.target.jet];
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const p = a.center();
    const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
    const progress = shared.math.clamp01(sight.held / m.dwell());
    const radius = (42 - 14 * progress) * u;
    const wait = m.groundWait(g);
    const ink = if (sight.full and wait <= 0) ui.red else ui.yellow;
    const pair = m.kind == .car;
    var buf: [40]u8 = undefined;
    const label: [:0]const u8 = if (volley.remaining != 0)
        (if (pair) "FIRING x2" else "FIRING x3")
    else if (wait > 0)
        std.fmt.bufPrintSentinel(&buf, "RELOADING  {d:.1} s", .{@max(0.1, wait)}, 0) catch return
    else if (sight.full)
        (if (pair) "JET LOCK   FIRE x2" else "JET LOCK   FIRE x3")
    else
        "LOCKING";
    @import("jetarms.zig").corners(at, radius, 2.5 * u, ink);
    if (!sight.full) ui.bar(at.x - radius, at.y - radius - 7 * u, 2 * radius, 3 * u, progress, ink);
    ui.outlined(font, label, at.x - 0.5 * ui.width(font, label, 18 * u), at.y + radius + 5 * u, 18 * u, ink);
}
