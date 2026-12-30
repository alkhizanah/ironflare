const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const assets = @import("assets.zig");
const mips = @import("mips.zig");
const net = @import("net.zig");
const touch = @import("touch.zig");
const driving = @import("driving.zig");
const vehicleart = @import("vehicleart.zig");
const air = @import("air.zig");
const battle = @import("battle.zig");
const soldier = @import("soldier.zig");
const game_mod = @import("game.zig");
const pointshud = @import("pointshud.zig");

const geom = shared.geom;
const movement = shared.movement;
const Vec3 = shared.math.Vec3;
const Game = game_mod.Game;

const slots = shared.net.max_slots;
const fade_from: f32 = 40;
const fade_to: f32 = 60;
const focus_range: f32 = 160;
const checks_per_frame = 2;
const none = std.math.maxInt(usize);
const stack_most = 3;
const face_cell = 96;
const face_edge = 4;
const face_cols = 5;
const hostile: rl.Color = .{ .r = 255, .g = 62, .b = 50, .a = 255 };
const empty: rl.Color = .{ .r = 38, .g = 20, .b = 24, .a = 255 };
const friend_empty: rl.Color = .{ .r = 18, .g = 28, .b = 46, .a = 255 };

const Spot = struct {
    anchor: Vec3,
    head: Vec3,
    body: Vec3,
    car: usize = none,
    craft: usize = none,
};

const Mark = struct {
    spot: Spot,
    screen: rl.Vector2,
    dist: f32,
    aimed: bool,
    slot: usize,
    box: rl.Rectangle = undefined,
    crowded: bool = false,
};

const Tag = struct {
    seen: bool = false,
    alpha: f32 = 0,
    focus: f32 = 0,
    lift: f32 = 0,
    placed: bool = false,
};

var tags: [slots]Tag = @splat(.{});
var cursor: usize = 0;
var faces: ?rl.Texture2D = null;

fn spotOf(g: *const Game, b: game_mod.Bot) Spot {
    const pos = b.body.pos;

    if (b.riding) {
        if (b.seat) |k| {
            if (k < g.vehicles.len) {
                const car = g.vehicles[k];
                const seat = driving.riderPoint(car, 1, b.place, vehicleart.bodyBasis(car));
                const rise: f32 = if (car.twoWheeled()) 1.75 else 0.8;
                const top = @max(car.pos.y + car.spec().height, seat.y + rise);

                return .{
                    .anchor = .{ .x = seat.x, .y = top + 0.35, .z = seat.z },
                    .head = .{ .x = seat.x, .y = top - 0.15, .z = seat.z },
                    .body = car.center(),
                    .car = k,
                };
            }
        }

        const mid = pos.add(.{ .y = 0.9 });

        for (air.crafts, 0..) |a, i| {
            if (!a.alive() or a.center().distance(mid) > 5) continue;

            const roof = a.center().add(.{ .y = a.spec().height * 0.55 });

            return .{ .anchor = roof.add(.{ .y = 0.6 }), .head = roof, .body = a.center(), .craft = i };
        }
    }

    if (shared.robots.kindOf(b.look)) |kind| {
        const top = shared.robots.of(kind).top.y;

        return .{ .anchor = pos.add(.{ .y = top + 0.5 }), .head = pos.add(.{ .y = top }), .body = pos.add(.{ .y = shared.robots.of(kind).torso.y }) };
    }

    return .{ .anchor = pos.add(.{ .y = 2.12 }), .head = pos.add(.{ .y = 1.68 }), .body = pos.add(.{ .y = 1.1 }) };
}

fn open(g: *const Game, eye: Vec3, at: Vec3, spot: Spot) bool {
    const to = at.sub(eye);
    const dist = to.length();

    if (dist < 0.6) return true;

    const dir = to.scale(1 / dist);
    const reach = dist - 0.35;

    if (movement.raycast(shared.world.pieces, eye, dir, reach) != null) return false;

    if (driving.hitVehicle(g, eye, dir, reach)) |h| {
        if (h.index != spot.car) return false;
    }

    if (air.hitCraft(eye, dir, reach, air.seat)) |h| {
        if (h.index != spot.craft) return false;
    }

    return true;
}

fn look(g: *const Game, eye: Vec3, m: Mark) bool {
    return open(g, eye, m.spot.head, m.spot) or open(g, eye, m.spot.body, m.spot);
}

fn underCross(g: *const Game, eye: Vec3, ahead: Vec3, spot: Spot, dist: f32) bool {
    const slack = dist * 0.006;
    const wide: f32 = if (spot.car != none or spot.craft != none) 1.2 else 0.45;
    const t = geom.raySphere(eye, ahead, focus_range, spot.head, 0.3 + slack) orelse geom.raySphere(eye, ahead, focus_range, spot.body, wide + slack) orelse return false;

    return open(g, eye, eye.add(ahead.scale(t)), spot);
}

pub fn showing(slot: usize) bool {
    return slot < slots and tags[slot].alpha > 0.2;
}

pub fn draw(g: *const Game, cam: rl.Camera3D, dt: f32) void {
    if (!net.active and g.racing) return;

    const eye: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const target: Vec3 = .{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z };
    const ahead = target.sub(eye).normalize();
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    var marks: [slots]Mark = undefined;
    var count: usize = 0;
    var live: [slots]bool = @splat(false);

    for (g.bots.items, 0..) |b, i| {
        if (i >= slots) break;
        if (!b.alive() or b.remote != net.active) continue;
        if (net.active and net.slotName(i).len == 0) continue;

        const spot = spotOf(g, b);
        const to = spot.anchor.sub(eye);
        const mate = battle.active() and battle.mates(game_mod.you, i);
        const dist = if (mate) @min(to.length(), fade_from) else to.length();

        if (dist > focus_range or to.dot(ahead) < 0.3) continue;

        const screen = rl.GetWorldToScreen(.{ .x = spot.anchor.x, .y = spot.anchor.y, .z = spot.anchor.z }, cam);

        if (screen.x < 0 or screen.x > w or screen.y < 0 or screen.y > h) continue;

        const aimed = underCross(g, eye, ahead, spot, dist);

        if (dist >= fade_to and !aimed) continue;
        if (battle.active() and (battle.airborne() or (!aimed and !mate))) continue;

        marks[count] = .{ .spot = spot, .screen = screen, .dist = dist, .aimed = aimed, .slot = i };
        count += 1;
        live[i] = true;
    }

    for (&tags, live) |*t, on| {
        if (!on) t.* = .{};
    }

    for (marks[0..count]) |m| {
        if (m.aimed) tags[m.slot].seen = look(g, eye, m);
    }

    var checked: usize = 0;
    var step: usize = 0;
    const from = cursor;

    while (step < slots and checked < checks_per_frame) : (step += 1) {
        const slot = (from + step) % slots;

        for (marks[0..count]) |m| {
            if (m.slot != slot or m.aimed) continue;

            tags[slot].seen = look(g, eye, m);
            checked += 1;
            cursor = (slot + 1) % slots;
        }
    }

    var focus: usize = none;
    var nearest: f32 = focus_range;

    for (marks[0..count]) |m| {
        if (m.aimed and tags[m.slot].seen and m.dist < nearest) {
            nearest = m.dist;
            focus = m.slot;
        }
    }

    std.mem.sort(Mark, marks[0..count], focus, struct {
        fn under(top: usize, a: Mark, b: Mark) bool {
            if (a.slot == top) return false;
            if (b.slot == top) return true;

            return a.dist > b.dist;
        }
    }.under);

    const blocked: ?touch.Layout = if (touch.shown) touch.layout(w, h) else null;

    stack(g, marks[0..count], dt);

    for (marks[0..count]) |m| {
        const t = &tags[m.slot];
        const ranged = std.math.clamp((fade_to - m.dist) / (fade_to - fade_from), 0, 1);
        const want: f32 = if (!t.seen or m.crowded or pointshud.covers(m.box)) 0 else if (m.slot == focus) 1 else ranged * 0.92;
        const k = @min(1, dt * 14);

        t.alpha += (want - t.alpha) * k;
        t.focus += ((if (m.slot == focus) @as(f32, 1) else 0) - t.focus) * k;

        if (t.alpha < 0.02) continue;

        paint(g.bots.items[m.slot], m.slot, m.box, t.*, blocked);
    }
}

fn touches(r: rl.Rectangle, l: touch.Layout) bool {
    for (l.buttons) |maybe| {
        const c = maybe orelse continue;

        if (rl.CheckCollisionCircleRec(.{ .x = c.x, .y = c.y }, c.r, r)) return true;
    }

    if (rl.CheckCollisionCircleRec(.{ .x = l.stick.x, .y = l.stick.y }, l.stick.r, r)) return true;

    return if (l.bar) |bar| rl.CheckCollisionRecs(bar, r) else false;
}

pub fn loadPortraits() void {
    if (faces != null) return;

    var buf: [512]u8 = undefined;
    const t = mips.load(assets.file(&buf, "ui/faces.png").ptr);

    if (t.id == 0) return;

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
    faces = t;
}

fn stack(g: *const Game, marks: []Mark, dt: f32) void {
    const gap = @max(2, @round(4 * theme.screenView().u));
    var taken: [slots]rl.Rectangle = undefined;
    var used: usize = 0;
    var i = marks.len;

    while (i > 0) {
        i -= 1;

        const m = &marks[i];
        const t = &tags[m.slot];
        var buf: [24]u8 = undefined;
        const base = boxOf(label(g.bots.items[m.slot], m.slot, &buf), m.screen, t.focus);

        m.box = base;

        if (!t.seen) {
            t.placed = false;

            continue;
        }

        var spot = base;
        var tries: usize = 0;

        while (tries <= slots) : (tries += 1) {
            const hit = for (taken[0..used]) |other| {
                if (rl.CheckCollisionRecs(theme.grow(spot, gap / 2), other)) break other;
            } else break;

            spot.y = hit.y - spot.height - gap;
        }

        const raised = base.y - spot.y;

        m.crowded = raised > (base.height + gap) * stack_most or spot.y < 0;

        if (!m.crowded) {
            taken[used] = spot;
            used += 1;
            t.lift = if (t.placed) t.lift + (raised - t.lift) * @min(1, dt * 12) else raised;
            t.placed = true;
        }

        m.box.y = @round(base.y - t.lift);
    }
}

fn label(b: game_mod.Bot, slot: usize, buf: *[24]u8) [:0]const u8 {
    const named = if (net.active or net.local or battle.active() or game_mod.team_mode.active()) net.slotName(slot) else "";
    const raw = if (named.len > 0) named else soldier.nameOf(b, slot);
    const len = @min(raw.len, buf.len - 1);

    _ = std.ascii.upperString(buf[0..len], raw[0..len]);
    buf[len] = 0;

    return buf[0..len :0];
}

const Metrics = struct {
    size: f32,
    line: f32,
    cap: f32,
    bar_h: f32,
    side: f32,
    space: f32,
};

fn metrics(focus: f32) Metrics {
    const v = theme.screenView();
    const size = @round(std.math.lerp(v.fs(19), v.fs(22), focus));
    const line = @max(1, @floor(v.u));
    const cap = theme.capHeight(theme.heavy, size);
    const bar_h = @max(4, @round(size * 0.26));

    return .{ .size = size, .line = line, .cap = cap, .bar_h = bar_h, .side = cap + @round(size * 0.34) + bar_h + line * 2, .space = @max(3, @round(size * 0.26)) };
}

fn boxOf(name: [:0]const u8, at: rl.Vector2, focus: f32) rl.Rectangle {
    const v = theme.screenView();
    const m = metrics(focus);
    const column = @round(@max(theme.measure(theme.heavy, name, m.size), m.size * 3.4));
    const width = m.side + m.space + column + m.line;
    var r: rl.Rectangle = .{ .x = @round(at.x - width / 2), .y = @round(at.y - m.side), .width = width, .height = m.side };
    const clear = @max(28, 40 * @min(v.h / 900, v.w / 1500));
    const centre: rl.Rectangle = .{ .x = v.w / 2 - clear, .y = v.h / 2 - clear, .width = clear * 2, .height = clear * 2 };

    if (rl.CheckCollisionRecs(r, centre)) r.y = @round(centre.y - m.side - v.unit);

    return r;
}

fn paint(b: game_mod.Bot, slot: usize, r: rl.Rectangle, t: Tag, blocked: ?touch.Layout) void {
    const worn = soldier.lookOf(b, slot);
    const friend = game_mod.friendly(slot);
    const tint = if (friend) kit.ally else hostile;
    const dark = if (friend) friend_empty else empty;
    var buf: [24]u8 = undefined;
    const name = label(b, slot, &buf);
    const m = metrics(t.focus);
    const size = m.size;
    const line = m.line;
    const cap = m.cap;
    const bar_h = m.bar_h;
    const side = m.side;
    const space = m.space;
    const column = r.width - side - space - line;

    if (blocked) |l| {
        if (touches(r, l)) return;
    }

    const a = t.alpha;
    const shade = theme.fade(kit.navy, a * 0.75);
    const frame: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = side, .height = side };
    const inner = theme.grow(frame, -line);
    theme.round(theme.offset(frame, line, line), side / 4, shade);
    theme.round(frame, side / 4, theme.fade(tint, a));

    if (faces) |sheet| {
        const src: rl.Rectangle = .{
            .x = @floatFromInt(worn % face_cols * face_cell + face_edge),
            .y = @floatFromInt(worn / face_cols * face_cell + face_edge),
            .width = face_cell - face_edge * 2,
            .height = face_cell - face_edge * 2,
        };

        rl.DrawTexturePro(sheet, src, inner, .{}, 0, theme.fade(rl.WHITE, @min(1, a * 1.6)));
    }

    const left = r.x + side + space;
    const middle = r.y + cap / 2;

    theme.write(theme.heavy, name, left + line, middle + line, size, shade);
    theme.write(theme.heavy, name, left, middle, size, theme.fade(if (b.charging and !friend) hostile else kit.cream, a));

    const track: rl.Rectangle = .{ .x = left + line, .y = r.y + side - bar_h - line, .width = column - line * 2, .height = bar_h };
    const frac = std.math.clamp(b.hp / @max(1, b.max_hp), 0, 1);

    theme.round(theme.grow(track, line), bar_h / 2 + line, theme.fade(kit.navy, a * 0.9));
    theme.round(track, bar_h / 2, theme.fade(dark, a * 0.85));

    if (frac > 0) theme.round(.{ .x = track.x, .y = track.y, .width = @max(bar_h, @round(track.width * frac)), .height = track.height }, bar_h / 2, theme.fade(tint, a));
}
