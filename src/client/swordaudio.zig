const std = @import("std");
const shared = @import("shared");
const audio = @import("audio.zig");
const anim = @import("swordanim.zig");
const mode = @import("swordmode.zig");
const ending = @import("finale.zig");
const room = shared.swordroom;
const Vec3 = shared.math.Vec3;

const Beat = enum { swing, follow, dodge };
const Stamp = struct { serial: u8, beat: Beat, frame: u32 };

const Track = struct {
    recent: [4]?Stamp = @splat(null),
    next: u8 = 0,
    foot: [2]bool = .{ false, false },
    known: bool = false,
    planted: ?u32 = null,

    fn first(self: *Track, serial: u8, beat: Beat, now: u32) bool {
        for (self.recent) |s| {
            const mark = s orelse continue;
            if (mark.serial == serial and mark.beat == beat and elapsed(now, mark.frame) < 1.5) return false;
        }
        self.recent[self.next] = .{ .serial = serial, .beat = beat, .frame = now };
        self.next = @intCast((self.next + 1) % self.recent.len);
        return true;
    }

    fn touch(self: *Track, at: Vec3, left: bool, weight: f32) void {
        const now = mode.match.frame;
        if (self.planted) |last| if (elapsed(now, last) < 0.095) return;
        self.planted = now;
        audio.swordPlant(at, left, weight);
    }
};

var tracks: [room.max_fighters]Track = @splat(.{});

pub fn reset() void {
    tracks = @splat(.{});
}

fn elapsed(a: u32, b: u32) f32 {
    return @as(f32, @floatFromInt(@min(a -% b, b -% a))) * room.tick;
}

const Whoosh = struct {
    clip: audio.Clip,
    peak: f32,
    gain: f32,
    pitch: f32,
};

fn wind(act: room.Act, charge: f32) Whoosh {
    return switch (act) {
        .heavy, .light4, .finisher, .spincut, .slam => .{ .clip = .sword_heavy_swing, .peak = 0.143, .gain = 0.71 + 0.12 * charge, .pitch = 1 - 0.05 * charge },
        .thrust, .counter, .jumpcut, .dashcut, .risecut => .{ .clip = .sword_air, .peak = 0.086, .gain = 0.86, .pitch = if (act == .jumpcut) 0.9 else if (act == .risecut) 1.1 else 1.04 },
        else => .{ .clip = .sword_swing, .peak = 0.11, .gain = 0.72, .pitch = if (act == .light2) 1.07 else 1 },
    };
}

fn start(w: Whoosh, at: Vec3, slot: u8, serial: u8, beat: Beat) void {
    if (tracks[slot].first(serial, beat, mode.match.frame)) audio.cue(w.clip, at, w.gain, w.pitch);
}

fn windup(f: *const room.Fighter, slot: u8) void {
    if (f.freeze > 0 or (!f.act.cuts() and f.act != .finisher)) return;

    const w = wind(f.act, f.charge);
    const when = if (f.act == .finisher) blk: {
        if (f.lands >= room.finisher_hits.len) return;
        break :blk room.finisher_hits[f.lands];
    } else blk: {
        const timing = room.spec(f.kit, f.act);
        break :blk std.math.lerp(timing.open, timing.aim, 0.4);
    };
    if (f.t > when or f.t + (w.peak / w.pitch) * f.pace() < when) return;

    const at = if (anim.blade(slot)) |b| b.hilt.lerp(b.tip, 0.72) else f.eye();
    start(w, at, slot, f.serial, if (f.act == .finisher and f.lands == 1) .follow else .swing);
}

pub fn update() void {
    for (&mode.match.fighters, &tracks, 0..) |*f, *track, i| {
        if (!f.alive()) {
            track.* = .{};
            continue;
        }
        const slot: u8 = @intCast(i);
        windup(f, slot);
        const feet = anim.feet(slot) orelse {
            track.known = false;
            continue;
        };
        for (feet, &track.foot, 0..) |toe, *was, side| {
            if (toe) |pos| {
                if (track.known and !was.* and f.body.grounded and f.freeze == 0 and mode.match.phase == .fight) {
                    const speed = shared.math.clamp01(f.body.vel.flatLength() / 6);
                    if (speed > 0.045 or f.act != .idle) track.touch(pos, side == 0, 0.52 + 0.47 * speed);
                }
            }
            was.* = toe != null;
        }
        track.known = true;
    }
}

pub fn finale(s: *const ending.State) void {
    for (s.script.blows, 0..) |b, i| {
        const w = wind(b.act, 0);

        if (s.crossed(b.t - w.peak)) audio.cue(w.clip, s.origin, w.gain, w.pitch);
        if (i + 1 == s.script.blows.len and s.crossed(b.t)) audio.cue(.low_thump, s.origin, 0.55, 0.8);
    }
}

pub fn event(e: room.Event) void {
    if (e.kind == .round and e.strength == 0) reset();
    if (e.by >= tracks.len) return;
    const track = &tracks[e.by];
    const k = shared.math.clamp01(e.strength);
    switch (e.kind) {
        .swing => start(wind(e.act, k), e.at, e.by, e.serial, .swing),
        .warn => audio.cue(.sword_draw, e.at, 0.5, 0.94),
        .step, .slip => {
            if (track.first(e.serial, .dodge, mode.match.frame)) audio.cue(.sword_dodge, e.at, 0.91, 1);
        },
        .land => {
            track.touch(e.at, true, 0.8 + 0.6 * k);
            if (e.act == .slam) audio.cue(.sword_plant, e.at, 1, 0.7);
        },
        .clash, .perfect => audio.cue(.sword_parry, e.at, 0.81 + 0.23 * k, if (e.kind == .perfect) 1.06 else 0.96),
        .block => {
            const shield = mode.match.fighters[e.by].kit == .shield;
            audio.cue(if (shield) .shield_hit else .sword_parry, e.at, 0.67 + 0.18 * k, 0.95);
        },
        .hit, .finisher => {
            const heavy = e.kind == .finisher or e.red or k >= 0.45 or e.act == .light4;
            audio.cue(if (heavy) .sword_heavy_hit else .sword_cloth_hit, e.at, 0.78 + 0.23 * k, 1.045 - 0.115 * k);
        },
        .bash => audio.cue(.shield_hit, e.at, 0.89, 0.83),
        .broken => audio.cue(.shield_break, e.at, 0.91, 1),
        .wall => audio.cue(.sword_parry, e.at, 0.45, 0.86),
        .fall => audio.cue(.sword_plant, e.at, 1, 0.76),
        .round => {},
    }
}

test "sword wind-up and swing event share one voice through prediction rewinds" {
    var t = Track{};
    try std.testing.expect(t.first(255, .swing, 198));
    try std.testing.expect(!t.first(255, .swing, 202));
    try std.testing.expect(t.first(0, .swing, 210));
    try std.testing.expect(!t.first(255, .swing, 197));
    try std.testing.expect(t.first(0, .follow, 225));
    try std.testing.expect(!t.first(0, .follow, 226));
    try std.testing.expect(t.first(1, .dodge, 230));
    try std.testing.expect(!t.first(1, .dodge, 234));
    try std.testing.expect(t.first(1, .dodge, 1000));
}
