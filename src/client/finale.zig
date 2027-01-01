const std = @import("std");
const shared = @import("shared");
const swordmode = @import("swordmode.zig");
const blades = @import("bladesweep.zig");

const math = shared.math;
const rules = shared.swordroom;
const Vec3 = math.Vec3;
const Act = rules.Act;
const Spot = [3]f32;

pub const ends: f32 = 5.4;

const most = 14;
const slow_s: f32 = 0.95;
const slowest: f32 = 0.18;
const stop_s: f32 = 0.055;

const Step = struct {
    t: f32,
    act: Act = .idle,
    from: f32 = 0,
    rate: f32 = 1,
    hit: ?f32 = null,
    at: ?Spot = null,
    wait: f32 = 0,
    over: f32 = 0,
    arc: f32 = 0,
    pull: f32 = 0,
    yaw: ?f32 = null,
    turn: f32 = 0.16,
};

const Blow = struct {
    t: f32,
    act: Act,
    kind: rules.Kind = .hit,
    foe: bool = false,
    strength: f32 = 0.5,
    high: f32 = 1.15,
    way: Spot = .{ 1, 0, 0.2 },
};

const Shot = struct { t: f32, from: Spot, to: Spot, look: Spot, gaze: Spot, lens: f32 = 44 };

const Play = struct {
    hero: []const Step,
    foe: []const Step,
    blows: []const Blow,
    shots: []const Shot,
    slow: f32,
};

const pi = std.math.pi;

fn play(tone: blades.Tone) *const Play {
    return switch (tone) {
        .plasma => &.{
            .slow = 2.93,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.9 }, .over = 0.55, .yaw = 0.0 },
                .{ .t = 0.98, .act = .dodge, .at = .{ -1.2, 0, -0.8 }, .over = 0.32, .yaw = 1.75, .turn = 0.36 },
                .{ .t = 1.42, .act = .light1, .hit = 1.66, .at = .{ -1.05, 0, -0.85 }, .over = 0.2 },
                .{ .t = 1.9, .act = .light2, .hit = 2.1, .at = .{ -1.0, 0, -0.85 }, .over = 0.2 },
                .{ .t = 2.36, .act = .charge, .at = .{ -2.2, 0, -0.8 }, .over = 0.34 },
                .{ .t = 2.78, .act = .dashcut, .hit = 3.02, .at = .{ 1.9, 0, -1.1 }, .wait = 0.08, .over = 0.3, .yaw = 1.66 },
                .{ .t = 3.72, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.25 }, .over = 0.4, .yaw = 3.1416 },
                .{ .t = 0.55, .act = .charge },
                .{ .t = 0.98, .act = .heavy, .hit = 1.24, .at = .{ 0, 0, -1.0 }, .wait = 0.04, .over = 0.26 },
                .{ .t = 1.66, .act = .hurt, .yaw = 4.7124, .turn = 0.3 },
                .{ .t = 2.1, .act = .stagger, .at = .{ 0.2, 0, -1.0 }, .over = 0.3 },
                .{ .t = 3.02, .act = .stagger, .rate = 0.45 },
                .{ .t = 3.62, .act = .fall, .at = .{ -0.25, 0, -1.1 }, .over = 0.6 },
            },
            .blows = &.{
                .{ .t = 1.24, .act = .heavy, .kind = .swing, .foe = true, .way = .{ 0, -1, 0.3 } },
                .{ .t = 1.66, .act = .light1, .way = .{ 0.9, -0.3, 0.2 } },
                .{ .t = 2.1, .act = .light2, .high = 1.25, .way = .{ 0.7, 0.35, -0.7 } },
                .{ .t = 3.02, .act = .dashcut, .strength = 0.9, .way = .{ 1, 0.05, 0.1 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.4, 1.3, -3.9 }, .to = .{ 1.0, 1.1, -5.2 }, .look = .{ 0, 1.15, -0.8 }, .gaze = .{ -0.5, 1.1, -0.9 }, .lens = 44 },
                .{ .t = 2.3, .from = .{ -0.2, 0.95, -5.3 }, .to = .{ 0.5, 1.0, -5.0 }, .look = .{ -0.9, 1.1, -0.95 }, .gaze = .{ 0.8, 1.05, -1.05 }, .lens = 46 },
            },
        },
        .flame => &.{
            .slow = 2.66,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.75 }, .over = 0.5, .yaw = 0.0 },
                .{ .t = 0.74, .act = .block },
                .{ .t = 1.2, .act = .risecut, .hit = 1.46, .at = .{ 0, 0, -1.2 }, .wait = 0.05, .over = 0.18 },
                .{ .t = 1.84, .act = .spincut, .hit = 2.14, .at = .{ 0, 0.3, -0.85 }, .over = 0.32, .pull = -1 },
                .{ .t = 2.42, .act = .slam, .hit = 2.76, .at = .{ 0, 0, -0.75 }, .wait = 0.08, .over = 0.26, .arc = 0.45 },
                .{ .t = 3.7, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.2 }, .over = 0.4, .yaw = 3.1416 },
                .{ .t = 0.6, .act = .light1, .hit = 0.93, .at = .{ 0, 0, -0.2 }, .wait = 0.05, .over = 0.25 },
                .{ .t = 0.94, .act = .recoil },
                .{ .t = 1.46, .act = .aloft, .rate = 0.42, .at = .{ 0, 0.4, 0.35 }, .over = 0.5, .pull = -1 },
                .{ .t = 2.14, .act = .aloft, .from = 0.3, .rate = 0.3, .at = .{ 0, 0.3, 0.55 }, .over = 0.5 },
                .{ .t = 2.76, .act = .fall, .from = 0.16, .rate = 0.95, .at = .{ 0, 0, 0.85 }, .over = 0.16, .pull = 1 },
            },
            .blows = &.{
                .{ .t = 0.93, .act = .light1, .kind = .perfect, .strength = 1.0, .way = .{ 0, -0.2, 1 } },
                .{ .t = 1.46, .act = .risecut, .way = .{ 0.2, 1, 0.2 } },
                .{ .t = 2.14, .act = .spincut, .high = 1.0, .way = .{ 1, 0.15, 0.2 } },
                .{ .t = 2.76, .act = .slam, .strength = 0.9, .high = 1.1, .way = .{ 0.15, -1, 0.35 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.9, 1.2, -3.1 }, .to = .{ 3.8, 1.0, -1.9 }, .look = .{ 0, 1.15, -0.8 }, .gaze = .{ 0, 1.25, -0.5 }, .lens = 45 },
                .{ .t = 1.95, .from = .{ 4.3, 0.85, -0.9 }, .to = .{ 4.0, 0.85, 0.6 }, .look = .{ 0, 1.45, -0.3 }, .gaze = .{ 0, 0.95, 0.05 }, .lens = 48 },
            },
        },
        .water => &.{
            .slow = 2.86,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.85 }, .over = 0.45, .yaw = 0.0 },
                .{ .t = 0.64, .act = .block },
                .{ .t = 1.58, .act = .spincut, .hit = 1.88, .at = .{ -1.05, 0, 0.1 }, .over = 0.48, .yaw = 1.95, .turn = 0.5 },
                .{ .t = 2.3, .act = .charge, .at = .{ -0.25, 0, 1.2 }, .over = 0.42, .yaw = 3.0, .turn = 0.4 },
                .{ .t = 2.76, .act = .heavy, .hit = 2.95, .at = .{ -0.15, 0, 0.95 }, .over = 0.16 },
                .{ .t = 3.6, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.2 }, .over = 0.35, .yaw = 3.1416 },
                .{ .t = 0.5, .act = .light1, .hit = 0.82, .at = .{ 0, 0, -0.3 }, .wait = 0.05, .over = 0.25 },
                .{ .t = 1.02, .act = .light2, .hit = 1.28, .at = .{ 0, 0, -0.5 }, .over = 0.2 },
                .{ .t = 1.29, .act = .recoil },
                .{ .t = 1.88, .act = .hurt, .yaw = 3.927, .turn = 0.4 },
                .{ .t = 2.2, .act = .stagger, .rate = 0.7 },
                .{ .t = 2.95, .act = .fall, .rate = 0.9, .at = .{ 0, 0, -1.25 }, .over = 0.5, .pull = -1 },
            },
            .blows = &.{
                .{ .t = 0.82, .act = .light1, .kind = .block, .strength = 0.5, .way = .{ 0.6, -0.2, 0.6 } },
                .{ .t = 1.28, .act = .light2, .kind = .perfect, .strength = 1.0, .way = .{ -0.6, -0.1, 0.6 } },
                .{ .t = 1.88, .act = .spincut, .way = .{ 0.9, 0.2, 0.5 } },
                .{ .t = 2.95, .act = .heavy, .strength = 0.9, .high = 1.3, .way = .{ 0.3, -0.8, -0.7 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.9, 1.2, -3.0 }, .to = .{ 3.3, 1.05, -2.8 }, .look = .{ 0, 1.15, -0.9 }, .gaze = .{ -0.2, 1.15, -0.5 }, .lens = 44 },
                .{ .t = 2.0, .from = .{ 4.2, 0.95, -0.6 }, .to = .{ 3.9, 0.9, 0.9 }, .look = .{ -0.3, 1.1, -0.1 }, .gaze = .{ 0, 1.0, -0.2 }, .lens = 44 },
            },
        },
        .abyss => &.{
            .slow = 2.02,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.8 }, .over = 0.45, .yaw = 0.0 },
                .{ .t = 0.96, .act = .dodge, .at = .{ -1.05, 0, -0.75 }, .over = 0.3, .yaw = 1.5, .turn = 0.3 },
                .{ .t = 1.36, .act = .idle, .at = .{ -0.2, 0, 0.7 }, .over = 0.4, .yaw = 3.05, .turn = 0.36 },
                .{ .t = 1.84, .act = .thrust, .hit = 2.12, .at = .{ 0, 0, 0.4 }, .wait = 0.06, .over = 0.2 },
                .{ .t = 2.95, .act = .light3, .hit = 3.2, .at = .{ 0, 0, 0.6 }, .over = 0.2 },
                .{ .t = 3.85, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.2 }, .over = 0.35, .yaw = 3.1416 },
                .{ .t = 0.5, .act = .charge },
                .{ .t = 0.92, .act = .thrust, .hit = 1.2, .at = .{ 0, 0, -0.85 }, .wait = 0.05, .over = 0.24 },
                .{ .t = 2.12, .act = .hurt, .rate = 0.5 },
                .{ .t = 2.45, .act = .broken, .from = 0.24, .rate = 0.3, .at = .{ 0, 0, -0.95 }, .over = 0.3 },
                .{ .t = 3.2, .act = .fall, .at = .{ 0, 0, -1.45 }, .over = 0.45, .pull = -1 },
            },
            .blows = &.{
                .{ .t = 1.2, .act = .thrust, .kind = .swing, .foe = true, .way = .{ 0, 0, -1 } },
                .{ .t = 2.12, .act = .thrust, .strength = 0.8, .way = .{ 0.05, 0.05, -1 } },
                .{ .t = 3.2, .act = .light3, .strength = 0.9, .high = 1.05, .way = .{ 0.9, -0.3, -0.4 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.8, 1.2, -3.1 }, .to = .{ 2.9, 1.05, -3.5 }, .look = .{ 0, 1.15, -0.8 }, .gaze = .{ -0.3, 1.15, -0.5 }, .lens = 44 },
                .{ .t = 1.78, .from = .{ 3.5, 1.05, -1.9 }, .to = .{ 3.6, 0.9, -0.6 }, .look = .{ 0, 1.15, -0.35 }, .gaze = .{ 0, 1.0, -0.3 }, .lens = 42 },
            },
        },
        .venom => &.{
            .slow = 2.98,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.7 }, .over = 0.4, .yaw = 0.0 },
                .{ .t = 0.6, .act = .dodge, .at = .{ 0, 0, -2.75 }, .over = 0.34 },
                .{ .t = 1.14, .act = .light2, .hit = 1.4, .at = .{ 0, 0, -1.95 }, .over = 0.24 },
                .{ .t = 1.74, .act = .bash, .hit = 1.98, .at = .{ 0, 0, -1.45 }, .over = 0.2 },
                .{ .t = 2.28, .act = .charge },
                .{ .t = 2.86, .act = .heavy, .hit = 3.08, .at = .{ 0, 0, -1.0 }, .over = 0.2 },
                .{ .t = 3.8, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.15 }, .over = 0.35, .yaw = 3.1416 },
                .{ .t = 0.5, .act = .light3, .hit = 0.82, .at = .{ 0, 0, -0.5 }, .wait = 0.05, .over = 0.25 },
                .{ .t = 1.4, .act = .hurt },
                .{ .t = 1.98, .act = .stagger, .at = .{ 0, 0, 0.35 }, .over = 0.36, .pull = -1 },
                .{ .t = 2.5, .act = .broken, .from = 0.24, .rate = 0.35 },
                .{ .t = 3.08, .act = .fall, .rate = 0.95, .at = .{ 0, 0, 0.95 }, .over = 0.45, .pull = -1 },
            },
            .blows = &.{
                .{ .t = 0.82, .act = .light3, .kind = .swing, .foe = true, .way = .{ -0.8, -0.3, -0.5 } },
                .{ .t = 1.4, .act = .light2, .high = 1.2, .way = .{ -0.9, 0.3, 0.3 } },
                .{ .t = 1.98, .act = .bash, .kind = .bash, .strength = 0.7, .high = 1.05, .way = .{ 0, 0.1, 1 } },
                .{ .t = 3.08, .act = .heavy, .strength = 0.9, .high = 1.3, .way = .{ 0.15, -0.9, 0.5 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.9, 1.2, -3.4 }, .to = .{ 3.8, 1.05, -2.2 }, .look = .{ 0, 1.15, -1.1 }, .gaze = .{ 0, 1.15, -1.1 }, .lens = 44 },
                .{ .t = 1.66, .from = .{ 4.0, 0.95, -1.6 }, .to = .{ 3.6, 0.85, 0.1 }, .look = .{ 0, 1.1, -0.7 }, .gaze = .{ 0, 1.1, -0.25 }, .lens = 44 },
            },
        },
        .ice => &.{
            .slow = 3.0,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.85 }, .over = 0.45, .yaw = 0.0 },
                .{ .t = 0.84, .act = .block },
                .{ .t = 1.24, .act = .counter, .hit = 1.42, .at = .{ 0, 0, -1.75 }, .over = 0.16 },
                .{ .t = 1.9, .act = .idle, .at = .{ 0, 0, -1.75 }, .over = 0.1 },
                .{ .t = 2.05, .act = .finisher },
                .{ .t = 3.76, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.15 }, .over = 0.35, .yaw = 3.1416 },
                .{ .t = 0.46, .act = .charge },
                .{ .t = 0.82, .act = .heavy, .hit = 1.06, .at = .{ 0, 0, -0.3 }, .over = 0.24 },
                .{ .t = 1.07, .act = .recoil },
                .{ .t = 1.42, .act = .hurt, .at = .{ 0, 0, -0.35 }, .over = 0.1 },
                .{ .t = 1.72, .act = .broken, .from = 0.24, .rate = 0.5, .at = .{ 0, 0, -0.4 }, .over = 0.2 },
                .{ .t = 2.05, .act = .finished },
            },
            .blows = &.{
                .{ .t = 1.06, .act = .heavy, .kind = .perfect, .strength = 1.0, .way = .{ 0, -0.4, 1 } },
                .{ .t = 1.42, .act = .counter, .way = .{ -1, 0.1, 0.3 } },
                .{ .t = 2.71, .act = .finisher, .strength = 0.7, .way = .{ 0.2, 0.1, 1 } },
                .{ .t = 3.2, .act = .finisher, .kind = .finisher, .strength = 1.0, .way = .{ 0.8, -0.5, 0.3 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.8, 1.2, -3.2 }, .to = .{ 3.6, 1.05, -2.1 }, .look = .{ 0, 1.15, -1.0 }, .gaze = .{ 0, 1.15, -1.1 }, .lens = 43 },
                .{ .t = 1.96, .from = .{ 3.3, 0.9, 0.3 }, .to = .{ 3.5, 1.0, -0.9 }, .look = .{ 0, 1.1, -0.9 }, .gaze = .{ 0, 1.0, -0.9 }, .lens = 42 },
            },
        },
        .flash => &.{
            .slow = 3.0,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.7 }, .over = 0.4, .yaw = 0.0 },
                .{ .t = 0.62, .act = .dodge, .at = .{ -1.3, 0, -0.6 }, .over = 0.26, .yaw = 1.35, .turn = 0.26 },
                .{ .t = 0.98, .act = .light1, .hit = 1.16, .at = .{ -1.2, 0, -0.45 }, .over = 0.14 },
                .{ .t = 1.36, .act = .dodge, .at = .{ 0.1, 0, 1.1 }, .over = 0.26, .yaw = 3.25, .turn = 0.26 },
                .{ .t = 1.66, .act = .light2, .hit = 1.82, .at = .{ 0.1, 0, 1.0 }, .over = 0.12 },
                .{ .t = 2.02, .act = .dodge, .at = .{ 1.2, 0, -0.5 }, .over = 0.26, .yaw = 4.85, .turn = 0.26 },
                .{ .t = 2.3, .act = .light3, .hit = 2.48 },
                .{ .t = 2.64, .act = .dodge, .at = .{ 0.45, 0, -2.3 }, .over = 0.24, .yaw = 6.05, .turn = 0.22 },
                .{ .t = 2.92, .act = .dashcut, .hit = 3.1, .at = .{ -0.25, 0, 1.9 }, .wait = 0.05, .over = 0.24, .yaw = 6.1 },
                .{ .t = 3.8, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.15 }, .over = 0.3, .yaw = 3.1416 },
                .{ .t = 0.46, .act = .light2, .hit = 0.78, .at = .{ 0, 0, -0.3 }, .wait = 0.05, .over = 0.22 },
                .{ .t = 1.16, .act = .hurt, .yaw = 4.5, .turn = 0.35 },
                .{ .t = 1.82, .act = .hurt, .yaw = 6.0, .turn = 0.4 },
                .{ .t = 2.48, .act = .stagger, .yaw = 7.6, .turn = 0.45 },
                .{ .t = 3.1, .act = .stagger, .rate = 0.5 },
                .{ .t = 3.65, .act = .fall, .at = .{ 0, 0, 0.15 }, .over = 0.5 },
            },
            .blows = &.{
                .{ .t = 0.78, .act = .light2, .kind = .swing, .foe = true, .way = .{ 1, 0, -0.4 } },
                .{ .t = 1.16, .act = .light1, .way = .{ 0.9, -0.2, 0.3 } },
                .{ .t = 1.82, .act = .light2, .high = 1.25, .way = .{ -0.5, 0.3, -0.9 } },
                .{ .t = 2.48, .act = .light3, .high = 1.05, .way = .{ -0.9, -0.1, -0.4 } },
                .{ .t = 3.1, .act = .dashcut, .strength = 0.9, .way = .{ -0.1, 0.05, 1 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.7, 1.3, -3.5 }, .to = .{ 3.3, 1.15, -3.4 }, .look = .{ 0, 1.1, -0.6 }, .gaze = .{ 0, 1.1, -0.3 }, .lens = 47 },
                .{ .t = 2.6, .from = .{ 4.2, 0.95, -1.1 }, .to = .{ 4.0, 1.0, 0.7 }, .look = .{ 0, 1.1, -0.7 }, .gaze = .{ -0.1, 1.05, 0.5 }, .lens = 48 },
            },
        },
        .bloom => &.{
            .slow = 2.28,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.7 }, .over = 0.4, .yaw = 0.0 },
                .{ .t = 0.58, .act = .dodge, .at = .{ -1.3, 0, -1.25 }, .over = 0.36, .yaw = 1.05, .turn = 0.36 },
                .{ .t = 1.34, .act = .dodge, .at = .{ -1.1, 0, 0.55 }, .over = 0.38, .yaw = 2.6, .turn = 0.4 },
                .{ .t = 2.06, .act = .spincut, .hit = 2.4, .at = .{ -0.5, 0, 0.62 }, .over = 0.3, .yaw = 3.05 },
                .{ .t = 3.1, .act = .idle, .at = .{ -0.1, 0, 3.1 }, .over = 1.7, .pull = 4, .yaw = 6.28, .turn = 0.6 },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.15 }, .over = 0.35, .yaw = 3.1416 },
                .{ .t = 0.44, .act = .light1, .hit = 0.76, .at = .{ 0, 0, -0.5 }, .wait = 0.05, .over = 0.24 },
                .{ .t = 1.2, .act = .thrust, .hit = 1.52, .at = .{ -0.42, 0, -0.78 }, .wait = 0.05, .over = 0.24, .yaw = 4.15, .turn = 0.24 },
                .{ .t = 2.4, .act = .stagger, .rate = 0.34 },
                .{ .t = 3.55, .act = .fall, .rate = 0.85, .at = .{ -0.45, 0, -1.1 }, .over = 0.6 },
            },
            .blows = &.{
                .{ .t = 0.76, .act = .light1, .kind = .swing, .foe = true, .way = .{ 0.8, -0.2, -0.6 } },
                .{ .t = 1.52, .act = .thrust, .kind = .swing, .foe = true, .way = .{ -0.8, 0, -0.5 } },
                .{ .t = 2.4, .act = .spincut, .strength = 0.9, .way = .{ 0.9, 0.15, -0.5 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.5, 1.2, -3.6 }, .to = .{ 3.2, 1.05, -3.3 }, .look = .{ 0, 1.15, -0.9 }, .gaze = .{ -0.5, 1.1, -0.5 }, .lens = 45 },
                .{ .t = 1.96, .from = .{ 3.7, 0.95, -1.7 }, .to = .{ 3.4, 0.95, -0.9 }, .look = .{ -0.4, 1.1, -0.1 }, .gaze = .{ -0.4, 1.1, 0.1 }, .lens = 43 },
                .{ .t = 3.0, .from = .{ 2.9, 1.0, 5.2 }, .to = .{ 2.5, 1.05, 5.0 }, .look = .{ -0.3, 1.1, 0.4 }, .gaze = .{ -0.25, 1.1, 1.1 }, .lens = 42 },
            },
        },
        .crimson => &.{
            .slow = 1.72,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -2.3 }, .over = 0.55, .yaw = 0.0 },
                .{ .t = 0.8, .act = .charge },
                .{ .t = 1.56, .act = .dashcut, .hit = 1.86, .at = .{ -0.4, 0, 2.1 }, .wait = 0.1, .over = 0.34 },
                .{ .t = 2.5, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.5 }, .over = 0.4, .yaw = 3.1416 },
                .{ .t = 0.5, .act = .charge, .at = .{ 0, 0, 1.0 }, .over = 0.4 },
                .{ .t = 1.56, .act = .dashcut, .hit = 1.88, .at = .{ 0.35, 0, -1.5 }, .wait = 0.1, .over = 0.34 },
                .{ .t = 2.44, .act = .idle, .rate = 0.1 },
                .{ .t = 3.15, .act = .stagger, .rate = 0.5 },
                .{ .t = 3.6, .act = .fall, .rate = 0.85, .at = .{ 0.35, 0, -1.8 }, .over = 0.6 },
            },
            .blows = &.{
                .{ .t = 1.84, .act = .dashcut, .kind = .swing, .foe = true, .way = .{ 1, 0, -1 } },
                .{ .t = 1.86, .act = .dashcut, .strength = 0.9, .way = .{ 0.35, 0.05, 1 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 4.5, 1.15, -2.4 }, .to = .{ 4.5, 0.95, -0.9 }, .look = .{ 0, 1.15, -0.9 }, .gaze = .{ 0, 1.1, -0.4 }, .lens = 46 },
                .{ .t = 1.44, .from = .{ 4.4, 0.8, 0.1 }, .to = .{ 4.1, 0.85, 0.3 }, .look = .{ 0, 1.1, 0 }, .gaze = .{ 0, 1.1, 0.1 }, .lens = 50 },
                .{ .t = 2.55, .from = .{ 1.5, 1.1, 4.7 }, .to = .{ 1.3, 1.1, 4.3 }, .look = .{ -0.25, 1.15, 1.0 }, .gaze = .{ -0.2, 1.1, 0.9 }, .lens = 40 },
            },
        },
        .ink => &.{
            .slow = 2.94,
            .hero = &.{
                .{ .t = 0.12, .act = .idle, .at = .{ 0, 0, -1.65 }, .over = 0.4, .yaw = 0.0 },
                .{ .t = 0.72, .act = .light1, .hit = 0.98, .at = .{ 0, 0, -1.45 }, .over = 0.2 },
                .{ .t = 1.24, .act = .light2, .hit = 1.46, .at = .{ 0, 0, -1.2 }, .over = 0.18 },
                .{ .t = 1.72, .act = .light3, .hit = 1.96, .at = .{ 0, 0, -0.95 }, .over = 0.2 },
                .{ .t = 2.26, .act = .dodge, .at = .{ 0, 0, -1.75 }, .over = 0.3 },
                .{ .t = 2.76, .act = .jumpcut, .hit = 3.04, .at = .{ 0, 0, -0.75 }, .over = 0.3, .arc = 0.75 },
                .{ .t = 3.75, .act = .idle },
            },
            .foe = &.{
                .{ .t = 0, .act = .stagger, .at = .{ 0, 0, 0.1 }, .over = 0.35, .yaw = 3.1416 },
                .{ .t = 0.55, .act = .block },
                .{ .t = 0.98, .act = .blocked, .at = .{ 0, 0, 0.25 }, .over = 0.16, .pull = -1 },
                .{ .t = 1.24, .act = .block },
                .{ .t = 1.46, .act = .blocked, .at = .{ 0, 0, 0.5 }, .over = 0.16, .pull = -1 },
                .{ .t = 1.7, .act = .block },
                .{ .t = 1.96, .act = .broken, .rate = 0.7, .at = .{ 0, 0, 0.75 }, .over = 0.3, .pull = -1 },
                .{ .t = 3.04, .act = .fall, .rate = 0.95, .at = .{ 0, 0, 1.15 }, .over = 0.4, .pull = -1 },
            },
            .blows = &.{
                .{ .t = 0.98, .act = .light1, .kind = .block, .foe = true, .strength = 0.5, .way = .{ 0.9, -0.3, 0.4 } },
                .{ .t = 1.46, .act = .light2, .kind = .block, .foe = true, .strength = 0.6, .way = .{ -0.9, 0.3, 0.4 } },
                .{ .t = 1.96, .act = .light3, .kind = .broken, .strength = 1.0, .way = .{ 0.8, -0.5, 0.5 } },
                .{ .t = 3.04, .act = .jumpcut, .strength = 0.9, .high = 1.3, .way = .{ 0.2, -0.95, 0.4 } },
            },
            .shots = &.{
                .{ .t = 0, .from = .{ 3.9, 1.2, -3.0 }, .to = .{ 3.7, 1.05, -1.6 }, .look = .{ 0, 1.15, -0.8 }, .gaze = .{ 0, 1.15, -0.5 }, .lens = 44 },
                .{ .t = 1.64, .from = .{ 4.0, 0.95, -1.5 }, .to = .{ 3.7, 0.75, -0.1 }, .look = .{ 0, 1.1, -0.4 }, .gaze = .{ 0, 1.15, 0.0 }, .lens = 46 },
            },
        },
    };
}

pub const State = struct {
    hero: u8,
    foe: u8,
    tone: blades.Tone,
    round: u8,
    script: *const Play,
    clock: f32 = 0,
    t: f32 = 0,
    was: f32 = 0,
    rate: f32 = 1,
    origin: Vec3,
    x: Vec3,
    z: Vec3,
    starts: [2]Vec3,
    turns: [2]f32,
    spots: [2][most]Vec3 = @splat(@splat(.{})),
    lifts: [4]f32 = @splat(0),
    eye: Vec3,
    look: Vec3,

    pub fn place(s: *const State, p: Spot) Vec3 {
        return s.origin.add(s.x.scale(p[0])).add(s.z.scale(p[2])).add(.{ .y = p[1] });
    }

    pub fn aim(s: *const State, p: Spot) Vec3 {
        return s.x.scale(p[0]).add(s.z.scale(p[2])).add(.{ .y = p[1] });
    }

    pub fn crossed(s: *const State, t: f32) bool {
        return s.was < t and s.t >= t;
    }

    fn steps(s: *const State, hero: bool) []const Step {
        return if (hero) s.script.hero else s.script.foe;
    }
};

pub var now: ?State = null;

pub fn reset() void {
    now = null;
}

pub fn skippable() bool {
    const s = now orelse return false;

    return s.clock >= 1 and s.clock < ends - 0.3;
}

pub fn skip() bool {
    const s = if (now) |*n| n else return false;

    if (!skippable()) return false;

    s.clock = ends;
    s.t = warp(s.script, ends).t;
    s.was = s.t;

    return true;
}

pub fn running() bool {
    return if (now) |s| s.clock < ends + 0.5 else false;
}

pub fn pace() f32 {
    return if (now) |s| s.rate else 1;
}

pub fn frame() f32 {
    const s = now orelse return 0;

    return soft(s.clock / 0.3) * (1 - soft((s.clock - ends - 0.1) / 0.4));
}

const Warped = struct { t: f32, rate: f32 };

fn warp(p: *const Play, clock: f32) Warped {
    const h: f32 = 1.0 / 240.0;
    var out: Warped = .{ .t = 0, .rate = 1 };
    var real: f32 = 0;
    var stop: f32 = 0;
    var slow: ?f32 = null;

    while (real < clock) {
        const dt = @min(h, clock - real);
        const was = out.t;

        out.rate = if (stop > 0) 0.05 else 1;

        if (slow) |since| {
            const k = (real - since) / slow_s;

            out.rate = @min(out.rate, 1 - (1 - slowest) * soft(k / 0.1) * (1 - soft((k - 0.55) / 0.45)));
        }

        out.t += dt * out.rate;
        real += dt;
        stop -= dt;

        if (slow == null and out.t >= p.slow) slow = real;

        for (p.blows) |b| {
            if (b.kind != .swing and was < b.t and out.t >= b.t) stop = stop_s;
        }
    }

    return out;
}

pub fn begin(m: *const rules.Match, eye: Vec3, look: Vec3) void {
    const hero = m.winner;
    const foe = 1 - hero;
    const a = &m.fighters[hero];
    const b = &m.fighters[foe];
    const gap = b.body.pos.sub(a.body.pos);
    const z = if (gap.flatLength() > 0.05) (Vec3{ .x = gap.x, .z = gap.z }).normalize() else math.flatDir(a.yaw);
    const side = math.up.cross(z);
    const x = if (eye.sub(b.body.pos).dot(side) < 0) side.neg() else side;

    now = .{
        .hero = hero,
        .foe = foe,
        .tone = swordmode.toneOf(hero),
        .round = @truncate(m.round),
        .script = play(swordmode.toneOf(hero)),
        .origin = .{ .x = b.body.pos.x, .y = @min(a.body.pos.y, b.body.pos.y), .z = b.body.pos.z },
        .x = x,
        .z = z,
        .starts = .{ a.body.pos, b.body.pos },
        .turns = .{ a.yaw, b.yaw },
        .eye = eye,
        .look = look,
    };

    const s = &now.?;

    gather(s.origin);

    const near = cleared(s);

    s.x = x.neg();

    const far = cleared(s);

    if (near <= far + 0.2) {
        s.x = x;
        _ = cleared(s);
    }

    lay(s);
}

const Plant = struct { at: Vec3, wide: f32, top: f32 };

var plants: [96]Plant = undefined;
var grown: usize = 0;

fn gather(mid: Vec3) void {
    const undergrowth = @import("undergrowth.zig");

    grown = 0;

    for ([_][]const shared.world.Placement{ shared.world.placements, shared.world.scenery, @import("campgrove.zig").extra(), undergrowth.extra() }) |group| {
        for (group) |bare| {
            if (@abs(bare.pos.x - mid.x) > 8 or @abs(bare.pos.z - mid.z) > 8) continue;

            const pl = undergrowth.dress(bare);
            const info = shared.props.info(pl.kind);
            const tall = info.max[1] * pl.scale;

            if (info.group == .tree or tall < 0.6 or tall > 2.6) continue;
            if (grown == plants.len) return;

            plants[grown] = .{ .at = pl.pos, .wide = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale * 0.5 + 0.1, .top = pl.pos.y + tall };
            grown += 1;
        }
    }
}

fn needed(at: Vec3, look: Vec3) f32 {
    const way: Vec3 = .{ .x = look.x - at.x, .z = look.z - at.z };
    const long = @max(0.01, way.dot(way));
    var need = at.y;

    for (plants[0..grown]) |p| {
        const gap: Vec3 = .{ .x = p.at.x - at.x, .z = p.at.z - at.z };
        const k = math.clamp01(gap.dot(way) / long);

        if (k > 0.78 or gap.sub(way.scale(k)).length() > p.wide) continue;

        need = @max(need, (p.top + 0.08 - k * look.y) / (1 - k));
    }

    return need;
}

fn cleared(s: *State) f32 {
    var cost: f32 = 0;

    for (s.script.shots, 0..) |shot, i| {
        var lift: f32 = 0;

        for (0..9) |n| {
            const k = @as(f32, @floatFromInt(n)) / 8;
            const at = s.place(shot.from).lerp(s.place(shot.to), k);
            const look = s.place(shot.look).lerp(s.place(shot.gaze), k);
            const way = at.sub(look);
            const far = way.length();

            lift = @max(lift, needed(at, look) - at.y);

            if (shared.movement.raycast(shared.world.pieces, look, way.scale(1 / far), far + 0.35)) |hit| cost += (far - hit.t) * 0.3;
        }

        s.lifts[i] = @min(lift, 1.7);
        cost += lift;
    }

    return cost;
}

fn floorAt(at: Vec3) f32 {
    const low = shared.terrain.height(at.x, at.z);

    return @max(low, shared.floor.height(at.x, at.z, at.y + 0.6) orelse low);
}

fn lay(s: *State) void {
    for ([_]bool{ true, false }, &s.spots, s.starts) |hero, *spots, start| {
        var from = start;

        from.y = floorAt(start);

        for (s.steps(hero), 0..) |step, i| {
            const goal = step.at orelse continue;
            var to = s.place(.{ goal[0], 0, goal[2] });

            to.y = from.y;

            const way = to.sub(from);
            const far = way.flatLength();

            if (far > 0.05) {
                if (shared.movement.raycast(shared.world.pieces, from.add(.{ .y = 0.9 }), way.scale(1 / far), far + 0.45)) |hit| {
                    to = from.add(way.scale(@max(0, hit.t - 0.45) / far));
                }
            }

            to.y = floorAt(to);
            from = to;
            spots[i] = to.add(.{ .y = goal[1] });
        }
    }
}

pub fn advance(m: *const rules.Match, dt: f32, eye: Vec3, look: Vec3) void {
    if (!m.felled()) {
        now = null;

        return;
    }

    if (now == null) {
        if (m.phase_t > 1) return;

        begin(m, eye, look);

        return;
    }

    const s = &now.?;

    s.was = s.t;
    s.clock += dt;

    if (@abs(s.clock - m.phase_t) > 0.2) s.clock = m.phase_t;

    s.t = warp(s.script, s.clock).t;
    s.rate = if (dt > 0) math.clamp01((s.t - s.was) / dt) else 1;

    if (s.t < s.was) s.was = s.t;
}

fn soft(k: f32) f32 {
    const c = math.clamp01(k);

    return c * c * (3 - 2 * c);
}

fn eased(k: f32, pull: f32) f32 {
    const c = math.clamp01(k);

    if (pull == 1) return c * c;
    if (pull == -1) return 1 - (1 - c) * (1 - c);
    if (pull == 2) return c * (0.55 + 0.45 * c);
    if (pull == 3) return c * (1.45 - 0.45 * c);
    if (pull == 4) return soft(c) * 0.5 + c * 0.5;

    return soft(c);
}

fn locate(s: *const State, hero: bool, t: f32) Vec3 {
    const side: usize = if (hero) 0 else 1;
    var p = s.starts[side];

    for (s.steps(hero), 0..) |step, i| {
        if (t < step.t) break;

        if (step.at == null) continue;

        const at = s.spots[side][i];
        const k = if (step.over <= 0) 1 else math.clamp01((t - step.t - step.wait) / step.over);
        const moved = eased(k, step.pull);

        p = p.lerp(at, moved).add(.{ .y = step.arc * 4 * k * (1 - k) });
    }

    return p;
}

fn heading(s: *const State, steps: []const Step, start: f32, t: f32) f32 {
    var yaw = start;
    var known = false;
    var own: f32 = 0;

    for (steps) |step| {
        if (t < step.t) break;

        const goal = step.yaw orelse continue;
        const k = if (step.turn <= 0) 1 else soft((t - step.t) / step.turn);

        if (!known) {
            const way = s.aim(.{ @sin(goal), 0, @cos(goal) });
            const world = std.math.atan2(way.x, way.z);

            yaw = rules.wrap(start + rules.wrap(world - start) * k);
            own = goal;
            known = k >= 1;

            if (!known) return yaw;

            continue;
        }

        own = std.math.lerp(own, goal, k);
    }

    if (!known) return yaw;

    const way = s.aim(.{ @sin(own), 0, @cos(own) });

    return std.math.atan2(way.x, way.z);
}

fn timed(step: Step, kit: rules.Kit, t: f32) f32 {
    const hit = step.hit orelse return step.from + (t - step.t) * step.rate;
    const aim = rules.spec(kit, step.act).aim;

    if (t >= hit) return aim + t - hit;

    return step.from + (aim - step.from) * (t - step.t) / (hit - step.t);
}

pub fn pose(seen: swordmode.View) swordmode.View {
    const s = if (now) |*n| n else return seen;
    const hero = seen.slot == s.hero;

    if (!hero and seen.slot != s.foe) return seen;

    const steps = s.steps(hero);
    const facing = if (hero) s.turns[0] else s.turns[1];
    var v = seen;
    var on: ?usize = null;

    for (steps, 0..) |step, i| {
        if (s.t >= step.t) on = i;
    }

    const i = on orelse return seen;
    const step = steps[i];

    v.prev = if (i > 0) steps[i - 1].act else seen.act;
    v.prev_t = if (i > 0) timed(steps[i - 1], v.kit, step.t) else 0;
    v.act = step.act;
    v.t = timed(step, v.kit, s.t);
    v.since = s.t - step.t;
    v.serial = seen.serial +% @as(u8, @intCast(i)) +% 11;
    v.pos = locate(s, hero, s.t);
    v.yaw = heading(s, steps, facing, s.t);

    const early = @max(0, s.t - 0.012);

    v.vel = locate(s, hero, s.t + 0.012).sub(locate(s, hero, early)).scale(1 / (0.012 + s.t - early));
    v.speed = v.vel.flatLength();
    v.run = false;
    v.y_vel = v.vel.y;
    v.grounded = v.pos.y < floorAt(v.pos) + 0.06;
    v.frozen = false;
    v.hp = 100;
    v.alive = hero or step.act != .fall or v.since < 0.05;
    v.charge = 0;

    if (step.act == .dodge) {
        const goal = s.spots[if (hero) 0 else 1][i].sub(locate(s, hero, step.t));

        v.dir = rules.wrap(std.math.atan2(goal.x, goal.z) - heading(s, steps, facing, step.t));
    }

    v.red = false;
    v.drive = 1;
    v.foe = if (hero) s.foe else s.hero;

    return v;
}

pub const Lens = struct { at: Vec3, look: Vec3, tall: f32 };

fn around(s: *const State, from: Vec3, to: Vec3, k: f32) Vec3 {
    const mid = s.starts[0].lerp(s.starts[1], 0.5);
    const a = from.sub(mid);
    const b = to.sub(mid);
    const turn = std.math.atan2(a.x, a.z);
    const sweep = rules.wrap(std.math.atan2(b.x, b.z) - turn) * k;
    const reach = std.math.lerp(a.flatLength(), b.flatLength(), k);
    const clear = @max(reach, 2.6 * soft(k * 5));
    const angle = turn + sweep;

    return .{ .x = mid.x + @sin(angle) * clear, .y = std.math.lerp(from.y, to.y, k), .z = mid.z + @cos(angle) * clear };
}

pub fn lens() ?Lens {
    const s = if (now) |*n| n else return null;
    var on: usize = 0;

    for (s.script.shots, 0..) |shot, i| {
        if (s.t >= shot.t) on = i;
    }

    const shot = s.script.shots[on];
    const end = if (on + 1 < s.script.shots.len) s.script.shots[on + 1].t else 4.6;
    const k = math.clamp01((s.t - shot.t) / (end - shot.t));
    const drift = k * (1.35 - 0.35 * k);
    var out: Lens = .{ .at = s.place(shot.from).lerp(s.place(shot.to), drift), .look = s.place(shot.look).lerp(s.place(shot.gaze), drift), .tall = shot.lens };

    out.at.y += s.lifts[on];

    if (on == 0) {
        const join = soft(s.t / 0.5);

        out.at = around(s, s.eye, out.at, join);
        out.look = s.look.lerp(out.look, join);
        out.tall = std.math.lerp(44, out.tall, join);
    }

    out.at.y = @max(out.at.y, floorAt(out.at) + 0.3);

    return out;
}

pub fn blows() []const Blow {
    return if (now) |*s| s.script.blows else &.{};
}

pub fn strike(b: Blow, hero: Vec3, foe: Vec3) rules.Event {
    const s = &now.?;
    const taker = if (b.foe) hero else foe;
    const giver = if (b.foe) foe else hero;
    const gap = giver.sub(taker);
    const flat: Vec3 = .{ .x = gap.x, .z = gap.z };
    const near: f32 = if (b.kind == .block or b.kind == .perfect) 0.5 else 0.12 / @max(0.12, flat.length());

    return .{
        .kind = b.kind,
        .by = if (b.foe) s.foe else s.hero,
        .to = if (b.foe) s.hero else s.foe,
        .at = taker.add(.{ .y = b.high }).add(flat.scale(near)),
        .dir = s.aim(b.way).normalize(),
        .strength = b.strength,
        .act = b.act,
        .serial = @trunc(b.t * 40),
    };
}

pub fn beat(hero: bool) ?rules.Event {
    const s = if (now) |*n| n else return null;

    for (s.steps(hero)) |step| {
        const when = step.t + if (step.act == .fall) 0.34 else if (step.act.leaps()) step.wait + step.over else 0;
        const kind: rules.Kind = if (step.act == .dodge) .step else if (step.act == .fall) .fall else if (step.act.leaps()) .land else continue;

        if (!s.crossed(when)) continue;

        const at = locate(s, hero, when);
        const on = locate(s, hero, when + 0.05).sub(at);

        return .{ .kind = kind, .by = if (hero) s.hero else s.foe, .to = if (hero) s.foe else s.hero, .at = at, .dir = if (on.length() > 0.01) on.normalize() else s.z, .strength = if (kind == .step) 0.3 else 0.6, .act = step.act, .serial = @trunc(step.t * 40) };
    }

    return null;
}

test "finale: every element has a full fight on the ground and never jumps" {
    for (std.enums.values(blades.Tone)) |tone| {
        const p = play(tone);

        try std.testing.expect(p.hero.len > 3 and p.foe.len > 4 and p.blows.len > 1 and p.shots.len > 1);
        try std.testing.expect(p.hero.len <= most and p.foe.len <= most);

        for ([_][]const Step{ p.hero, p.foe }) |steps| {
            for (steps[1..], steps[0 .. steps.len - 1]) |b, a| try std.testing.expect(b.t > a.t);

            for (steps) |step| {
                const hit = step.hit orelse continue;
                var found = false;

                for (p.blows) |b| found = found or (@abs(b.t - hit) < 0.05 and b.act == step.act);

                try std.testing.expect(found);
            }
        }

        for (p.shots[1..], p.shots[0 .. p.shots.len - 1]) |b, a| try std.testing.expect(b.t > a.t);

        const last = p.blows[p.blows.len - 1];

        var slowed = false;

        for (p.blows) |b| slowed = slowed or (b.t > p.slow and b.t - p.slow < 0.25 and !b.foe);

        try std.testing.expect(slowed);
        try std.testing.expect(warp(p, ends).t > last.t + 0.9);

        var s: State = .{ .hero = 0, .foe = 1, .tone = tone, .round = 1, .script = p, .origin = .{}, .x = .{ .x = 1 }, .z = .{ .z = 1 }, .starts = .{ .{ .z = -1.6 }, .{} }, .turns = .{ 0, pi }, .eye = .{}, .look = .{} };

        for ([_]bool{ true, false }, &s.spots) |hero, *spots| {
            for (s.steps(hero), 0..) |step, i| if (step.at) |at| {
                spots[i] = s.place(at);
            };
        }

        for ([_]bool{ true, false }) |hero| {
            var was = locate(&s, hero, 0);
            var t: f32 = 0;

            while (t < 5) : (t += 1.0 / 60.0) {
                const at = locate(&s, hero, t);

                try std.testing.expect(at.sub(was).length() < 0.5);
                try std.testing.expect(at.y > -0.01);

                was = at;
            }
        }
    }
}
