const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ride = @import("ride.zig");
const settle = @import("settle.zig");
const clips = @import("swordclips.zig");
const swordanim = @import("swordanim.zig");
const swordmode = @import("swordmode.zig");
const swordgrip = @import("swordgrip.zig");
const vmhands = @import("vmhands.zig");
const mesh = @import("mesh.zig");

const Vec3 = shared.math.Vec3;
const rules = shared.swordroom;
const Button = rules.Button;
const dt = shared.movement.dt;

const hips = 0;
const chest = 3;
const head = 5;
const ankles = [2]usize{ 12, 20 };
const toes = [2]usize{ 13, 21 };
const knees = [2]usize{ 11, 19 };

pub const Frame = struct {
    joints: [clips.count]Vec3,
    hip_way: f32,
    chest_way: f32,
    pos: Vec3,
    yaw: f32,
    act: rules.Act,
    planted: [2]bool,
};

fn triple(v: std.json.Value) rl.Vector3 {
    return .{ .x = number(v.array.items[0]), .y = number(v.array.items[1]), .z = number(v.array.items[2]) };
}

fn number(v: std.json.Value) f32 {
    return switch (v) {
        .integer => |n| @floatFromInt(n),
        .float => |n| @floatCast(n),
        else => 0,
    };
}

const Field = struct {
    pieces: []shared.map.Piece,
    map: shared.terrain.Map,

    fn clear() Field {
        const was: Field = .{ .pieces = shared.world.pieces, .map = shared.terrain.current };

        shared.world.pieces = &.{};
        shared.terrain.current = .facility;
        shared.terrain.configure();
        shared.grid.reset();

        return was;
    }

    fn restore(f: Field) void {
        shared.world.pieces = f.pieces;
        shared.terrain.current = f.map;
        shared.terrain.configure();
        shared.grid.reset();
    }
};

fn rig(gpa: std.mem.Allocator) !void {
    var size: c_int = 0;
    const raw = rl.LoadFileData("src/client/assets/characters/soldier.glb", &size);

    if (raw == null) return error.SkipZigTest;

    defer rl.UnloadFileData(raw);

    const long = std.mem.readInt(u32, raw[12..16], .little);
    const doc = try std.json.parseFromSlice(std.json.Value, gpa, raw[20 .. 20 + long], .{});
    const nodes = doc.value.object.get("nodes").?.array.items;
    const joints = doc.value.object.get("skins").?.array.items[0].object.get("joints").?.array.items;

    defer doc.deinit();

    var bones: [settle.most]rl.BoneInfo = undefined;
    var bind: [settle.most]rl.Transform = undefined;
    var above: [256]i32 = @splat(-1);

    for (nodes, 0..) |node, i| {
        const under = node.object.get("children") orelse continue;

        for (under.array.items) |child| above[@intCast(child.integer)] = @intCast(i);
    }

    for (joints, 0..) |joint, i| {
        const node = nodes[@intCast(joint.integer)].object;
        const name = node.get("name").?.string;

        bones[i] = .{ .name = @splat(0), .parent = -1 };
        for (bones[i].name[0..name.len], name) |*to, from| to.* = @intCast(from);

        for (joints, 0..) |other, k| {
            if (other.integer == above[@intCast(joint.integer)]) bones[i].parent = @intCast(k);
        }

        bind[i] = .{ .translation = .{}, .rotation = .{ .x = 0, .y = 0, .z = 0, .w = 1 }, .scale = .{ .x = 1, .y = 1, .z = 1 } };

        var at: i32 = @intCast(joint.integer);

        while (at >= 0) : (at = above[@intCast(at)]) {
            const up = nodes[@intCast(at)].object;
            const turn: rl.Quaternion = if (up.get("rotation")) |r| .{ .x = number(r.array.items[0]), .y = number(r.array.items[1]), .z = number(r.array.items[2]), .w = number(r.array.items[3]) } else .{ .x = 0, .y = 0, .z = 0, .w = 1 };
            const shift: rl.Vector3 = if (up.get("translation")) |t| triple(t) else .{};
            const moved = settle.turned(turn, bind[i].translation);

            bind[i].translation = .{ .x = moved.x + shift.x, .y = moved.y + shift.y, .z = moved.z + shift.z };
            bind[i].rotation = settle.mul(turn, bind[i].rotation);
        }
    }

    swordanim.learn(ride.Skeleton.init(bones[0..joints.len], bind[0..joints.len]), bones[0..joints.len], bind[0..joints.len]);
}

fn way(slot: u8, bone: usize) f32 {
    const now = swordanim.anchor(slot, bone).?.basis;
    const rest = swordanim.restOf(bone);
    const front = now.x.scale(rest.x).add(now.y.scale(rest.y)).add(now.z.scale(rest.z));

    return std.math.atan2(front.x, front.z);
}

fn kneeling(f: *const Frame) f32 {
    const ahead: Vec3 = .{ .x = @sin(f.yaw), .z = @cos(f.yaw) };
    var least: f32 = 9;

    for (knees, ankles) |knee, ankle| {
        const leg = f.joints[knee - 1].lerp(f.joints[ankle], 0.5);

        least = @min(least, f.joints[knee].sub(leg).dot(ahead));
    }

    return least;
}

fn shot(slot: u8) Frame {
    const at = swordanim.stand(slot);
    const feet = swordanim.feet(slot).?;
    var f: Frame = .{ .joints = undefined, .hip_way = way(slot, hips), .chest_way = way(slot, chest), .pos = at.pos, .yaw = at.yaw, .act = swordmode.match.fighters[slot].act, .planted = .{ feet[0] != null, feet[1] != null } };

    for (&f.joints, 0..) |*j, i| j.* = swordanim.anchor(slot, i).?.pos;

    return f;
}

pub const Tilt = struct { lean: f32, spine: f32, low: f32, wide: f32, toe: f32 = 0, knee: f32 = 9, apart: f32 = 9 };

pub fn tilt(f: *const Frame) Tilt {
    const a = f.joints[ankles[0]];
    const b = f.joints[ankles[1]];
    const up = f.joints[hips].sub(.{ .x = (a.x + b.x) * 0.5, .y = @min(a.y, b.y), .z = (a.z + b.z) * 0.5 });
    const spine = f.joints[head].sub(f.joints[hips]);
    const apart = f.joints[ankles[0]].sub(f.joints[ankles[1]]);

    return .{
        .lean = std.math.radiansToDegrees(std.math.atan2(up.flatLength(), up.y)),
        .spine = std.math.radiansToDegrees(std.math.atan2(spine.flatLength(), spine.y)),
        .low = up.y,
        .wide = apart.flatLength(),
    };
}

pub const Beat = struct { s: f32, x: f32 = 0, z: f32 = 0, held: u8 = 0, turn: f32 = 0 };

pub const Sums = struct {
    worst: f32 = 0,
    lower: f32 = 0,
    dip: f32 = 9,
    spikes: usize = 0,
    slid: f32 = 0,
    down: f32 = 0,
    skate: usize = 0,
    twist: f32 = 0,
    frames: usize = 0,
    at: usize = 0,
    bone: usize = 0,
};

pub fn measure(frames: []const Frame, ground: f32, rest: [2]f32) Sums {
    var out: Sums = .{ .frames = frames.len };

    for (2..frames.len) |i| {
        const a = &frames[i - 2];
        const b = &frames[i - 1];
        const c = &frames[i];
        var spike = false;

        for (0..clips.count) |k| {
            const pull = c.joints[k].sub(c.pos).sub(b.joints[k].sub(b.pos).scale(2)).add(a.joints[k].sub(a.pos)).length() / (dt * dt);

            if (pull > out.worst) {
                out.worst = pull;
                out.at = i;
                out.bone = k;
            }

            const limb = k == hips or k == chest or (k >= 10 and k <= 13) or k >= 18;

            if (limb) out.lower = @max(out.lower, pull);
            spike = spike or (limb and pull > 250);
        }

        out.dip = @min(out.dip, tilt(c).low);
        if (spike) out.spikes += 1;

        out.twist = @max(out.twist, @abs(rules.wrap(c.hip_way - b.hip_way)) / dt);

        for (toes, rest) |toe, height| {
            if (c.joints[toe].y > ground + height + 0.018 or b.joints[toe].y > ground + height + 0.018) continue;

            const far = c.joints[toe].sub(b.joints[toe]).flatLength();

            out.down += dt;
            out.slid += far;
            if (far / dt > 0.35) out.skate += 1;
        }
    }

    return out;
}

const Run = struct {
    frames: std.ArrayList(Frame) = .empty,
    in: [rules.max_fighters]rules.Input = @splat(.{}),

    fn fight(r: *Run, gap: f32) void {
        r.in = @splat(.{});

        while (swordmode.match.phase != .fight) swordmode.Drill.step(&r.in);

        for ([2]f32{ -0.5, 0.5 }, [2]f32{ 0, std.math.pi }, 0..) |side, yaw, i| {
            const f = &swordmode.match.fighters[i];

            f.body.pos.x = 0;
            f.body.pos.z = side * gap;
            f.from = f.body.pos;
            f.yaw = yaw;
            r.in[i] = .of(0, 0, yaw, 0);
        }

        for (0..40) |_| swordmode.Drill.step(&r.in);
    }

    fn play(r: *Run, gpa: std.mem.Allocator, beats: []const Beat) !void {
        for (beats) |b| {
            r.in[0] = .of(b.x, b.z, b.turn, b.held);

            for (0..@intFromFloat(@round(b.s / dt))) |_| {
                swordmode.Drill.step(&r.in);
                try r.frames.append(gpa, shot(0));
            }
        }
    }
};

const Scene = struct { name: []const u8, gap: f32 = 5, jolt: f32 = 650, slide: f32 = 0.45, low: f32 = 0.45, beats: []const Beat };

const scenes = [_]Scene{
    .{ .name = "idle", .beats = &.{.{ .s = 4 }} },
    .{ .name = "forward", .gap = 9, .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.2, .z = 0.5 }, .{ .s = 0.9 } } },
    .{ .name = "back", .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.5, .z = -1 }, .{ .s = 0.9 } } },
    .{ .name = "left", .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.5, .x = -1 }, .{ .s = 0.9 } } },
    .{ .name = "right", .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.5, .x = 1 }, .{ .s = 0.9 } } },
    .{ .name = "fore-left", .gap = 7, .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.2, .x = -0.7, .z = 0.5 }, .{ .s = 0.9 } } },
    .{ .name = "fore-right", .gap = 7, .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.2, .x = 0.7, .z = 0.5 }, .{ .s = 0.9 } } },
    .{ .name = "back-left", .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.5, .x = -0.7, .z = -0.7 }, .{ .s = 0.9 } } },
    .{ .name = "back-right", .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.5, .x = 0.7, .z = -0.7 }, .{ .s = 0.9 } } },
    .{ .name = "reversal", .slide = 0.75, .beats = &.{ .{ .s = 0.3 }, .{ .s = 0.8, .x = 1 }, .{ .s = 0.8, .x = -1 }, .{ .s = 0.8, .x = 1 }, .{ .s = 0.6 } } },
    .{ .name = "run", .jolt = 900, .slide = 1, .low = 0.4, .gap = 15, .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.5, .z = 1 }, .{ .s = 0.9 } } },
    .{ .name = "free run", .jolt = 950, .slide = 2.8, .low = 0.4, .gap = 40, .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.2, .z = 1 }, .{ .s = 1.2, .x = 1 }, .{ .s = 1.2, .z = -1 }, .{ .s = 0.9 } } },
    .{ .name = "turn", .gap = 40, .beats = &.{ .{ .s = 0.3 }, .{ .s = 1.2, .turn = 1.57 }, .{ .s = 1.2, .turn = -1.57 }, .{ .s = 0.6, .turn = -1.57 } } },
    .{ .name = "guard walk", .beats = &.{ .{ .s = 0.4, .held = Button.block }, .{ .s = 1.2, .x = 1, .held = Button.block }, .{ .s = 1.2, .z = -1, .held = Button.block }, .{ .s = 0.9 } } },
    .{ .name = "dodges", .jolt = 950, .slide = 0.65, .low = 0.28, .beats = &.{ .{ .s = 0.3 }, .{ .s = 0.1, .x = 1, .held = Button.dodge }, .{ .s = 0.9 }, .{ .s = 0.1, .z = -1, .held = Button.dodge }, .{ .s = 0.9 }, .{ .s = 0.1, .x = -1, .held = Button.dodge }, .{ .s = 0.9, .x = -1 }, .{ .s = 0.6 } } },
    .{ .name = "jump", .jolt = 650, .slide = 1.2, .low = 0.24, .beats = &.{ .{ .s = 0.3 }, .{ .s = 0.1, .held = Button.jump }, .{ .s = 1.2 }, .{ .s = 0.5, .x = 1 }, .{ .s = 0.1, .x = 1, .held = Button.jump }, .{ .s = 1.2, .x = 1 }, .{ .s = 0.6 } } },
    .{ .name = "cut and walk", .jolt = 1100, .slide = 1.8, .low = 0.18, .gap = 6, .beats = &.{ .{ .s = 0.3 }, .{ .s = 0.1, .held = Button.attack }, .{ .s = 1.1, .x = 1 }, .{ .s = 0.1, .x = 1, .held = Button.attack }, .{ .s = 0.3 }, .{ .s = 0.1, .held = Button.attack }, .{ .s = 1.2, .z = -1 }, .{ .s = 0.6 } } },
};

test "sword contact: bodies move without jolts, skating or collapse" {
    const gpa = std.heap.page_allocator;

    try rig(gpa);
    defer swordmode.Drill.stop();

    const field = Field.clear();
    defer field.restore();

    const only = std.c.getenv("SWORDLAB");

    for ([_]rules.Kit{ .long, .shield }) |kit| {
        if (only != null) std.debug.print("\n{s:<14}{s:>8}{s:>8}{s:>8}{s:>8}{s:>10}{s:>8}{s:>8}{s:>8}   at bone\n", .{ @tagName(kit), "worst", "lower", "dip", "spikes", "slide", "skate", "twist", "frames" });

        for (scenes) |scene| {
            var r: Run = .{};

            swordmode.Drill.start(kit, null, null);
            r.fight(scene.gap);
            try r.play(gpa, scene.beats);

            const sum = measure(r.frames.items, swordmode.match.arena.at.y, swordanim.toeRest());

            if (only != null) std.debug.print("{s:<14}{d:>8.0}{d:>8.0}{d:>8.2}{d:>8}{d:>9.3}m{d:>8}{d:>8.1}{d:>8}   {d} {s}\n", .{ scene.name, sum.worst, sum.lower, sum.dip, sum.spikes, sum.slid, sum.skate, sum.twist, sum.frames, sum.at, clips.bone_names[sum.bone] });

            if (only == null) {
                errdefer std.debug.print("{s} {s}: jolt {d:.0}, slide {d:.3}, low {d:.2}\n", .{ @tagName(kit), scene.name, sum.lower, sum.slid, sum.dip });

                try std.testing.expect(sum.lower < scene.jolt);
                try std.testing.expect(sum.slid < scene.slide);
                try std.testing.expect(sum.dip > scene.low);
            }

            if (only) |want| {
                if (!std.mem.eql(u8, std.mem.sliceTo(want, 0), scene.name)) continue;

                for (r.frames.items, 0..) |f, i| {
                    const t = tilt(&f);
                    var pull: f32 = 0;
                    var bone: usize = 0;

                    if (i > 1) for (0..clips.count) |k| {
                        const a = &r.frames.items[i - 2];
                        const b = &r.frames.items[i - 1];
                        const now = f.joints[k].sub(f.pos).sub(b.joints[k].sub(b.pos).scale(2)).add(a.joints[k].sub(a.pos)).length() / (dt * dt);

                        if (now > pull) bone = k;
                        pull = @max(pull, now);
                    };

                    std.debug.print("{d:>4} {d:>5.0} {s:<16} {s:<8} pos {d:.3} {d:.3} yaw {d:.2} hip {d:.2} chest {d:.2} hy {d:.3} lean {d:.1} spine {d:.1} L {d:.3} {d:.3} {d:.3} {} R {d:.3} {d:.3} {d:.3} {}\n", .{ i, pull, clips.bone_names[bone], @tagName(f.act), f.pos.x, f.pos.z, f.yaw, f.hip_way, f.chest_way, t.low, t.lean, t.spine, f.joints[toes[0]].x, f.joints[toes[0]].y - swordmode.match.arena.at.y, f.joints[toes[0]].z, f.planted[0], f.joints[toes[1]].x, f.joints[toes[1]].y - swordmode.match.arena.at.y, f.joints[toes[1]].z, f.planted[1] });
                }
            }
        }
    }
}

fn stirred(frames: []const Frame, from: usize) [2]usize {
    var out: [2]usize = .{ 0, 0 };
    const base = &frames[from];

    for (frames[from..], 0..) |*f, n| {
        for (0..clips.count) |k| {
            if (out[0] == 0 and f.joints[k].sub(f.pos).sub(base.joints[k].sub(base.pos)).length() > 0.01) out[0] = n;
        }

        for (toes) |toe| {
            if (out[1] == 0 and f.joints[toe].y > base.joints[toe].y + 0.012) out[1] = n;
        }
    }

    return out;
}

test "sword contact: every input shows in the body within three frames" {
    const gpa = std.heap.page_allocator;

    try rig(gpa);
    defer swordmode.Drill.stop();

    const field = Field.clear();
    defer field.restore();

    for ([_]Scene{
        .{ .name = "forward", .gap = 9, .beats = &.{ .{ .s = 1 }, .{ .s = 0.5, .z = 0.5 } } },
        .{ .name = "left", .beats = &.{ .{ .s = 1 }, .{ .s = 0.5, .x = -1 } } },
        .{ .name = "back", .beats = &.{ .{ .s = 1 }, .{ .s = 0.5, .z = -1 } } },
        .{ .name = "run", .gap = 15, .beats = &.{ .{ .s = 1 }, .{ .s = 0.5, .z = 1 } } },
        .{ .name = "cut", .beats = &.{ .{ .s = 1 }, .{ .s = 0.3, .held = Button.attack } } },
        .{ .name = "dodge", .beats = &.{ .{ .s = 1 }, .{ .s = 0.3, .x = 1, .held = Button.dodge } } },
        .{ .name = "jump", .beats = &.{ .{ .s = 1 }, .{ .s = 0.3, .held = Button.jump } } },
        .{ .name = "block", .beats = &.{ .{ .s = 1 }, .{ .s = 0.3, .held = Button.block } } },
    }) |scene| {
        var r: Run = .{};

        swordmode.Drill.start(.long, null, null);
        r.fight(scene.gap);
        try r.play(gpa, scene.beats);

        const at = stirred(r.frames.items, 59);

        if (std.c.getenv("SWORDLAB") != null) std.debug.print("DELAY {s:<8} body {d} frames, foot {d} frames\n", .{ scene.name, at[0], at[1] });

        try std.testing.expect(at[0] > 0 and at[0] <= 3);
    }
}

test "sword contact: stride" {
    if (std.c.getenv("SWORDSTRIDE") == null) return error.SkipZigTest;

    try rig(std.heap.page_allocator);

    for (0..2) |kit| {
        const lap = clips.length(.run, @intCast(kit));
        const table = swordanim.stride(@intCast(kit));

        std.debug.print("lap {d:.3}\n", .{lap});

        for (table, 0..) |both, n| {
            var pose: clips.Pose = undefined;
            const next = table[(n + 1) % table.len];
            const step = lap / @as(f32, @floatFromInt(table.len));

            clips.sample(.run, @intCast(kit), lap * @as(f32, @floatFromInt(n)) / @as(f32, @floatFromInt(table.len)), true, &pose);
            std.debug.print("{d:>3} L {} {d:.3} {d:.3} v {d:.2}   R {} {d:.3} {d:.3} v {d:.2}  hip {d:.3}\n", .{ n, pose.planted[0], both[0].y, both[0].z, (next[0].z - both[0].z) / step, pose.planted[1], both[1].y, both[1].z, (next[1].z - both[1].z) / step, pose.hip.y });
        }
    }
}

test "sword contact: the winner of a round stands upright on both feet" {
    const gpa = std.heap.page_allocator;

    try rig(gpa);
    defer swordmode.Drill.stop();

    const field = Field.clear();
    defer field.restore();

    const only = std.c.getenv("SWORDWIN");

    for ([_]rules.Kit{ .long, .shield }) |kit| {
        for (0..10) |tone| {
            for (0..2) |winner| {
                var r: Run = .{};
                const hero: u8 = @intCast(winner);

                swordmode.Drill.start(kit, @intCast(tone), @intCast((tone + 3) % 10));
                r.fight(2.1);
                swordmode.match.fighters[1 - winner].hp = 1;
                r.in[winner].held = Button.attack;
                for (0..4) |_| swordmode.Drill.step(&r.in);
                r.in[winner].held = 0;

                var limit: usize = 0;

                while (swordmode.match.phase == .fight and limit < 60) : (limit += 1) swordmode.Drill.step(&r.in);

                if (swordmode.match.phase != .over) {
                    std.debug.print("no win {s} {d} {d}\n", .{ @tagName(kit), tone, winner });

                    continue;
                }

                var i: usize = 0;
                var steady: Tilt = .{ .lean = 0, .spine = 0, .low = 9, .wide = 0 };

                while (i < 560) : (i += 1) {
                    swordmode.Drill.step(&r.in);

                    const f = shot(hero);
                    const t = tilt(&f);

                    try r.frames.append(gpa, f);

                    if (i > 300 and i < 430) {
                        steady.apart = @min(steady.apart, f.joints[ankles[0]].sub(f.joints[ankles[1]]).dot(.{ .x = @cos(f.yaw), .z = -@sin(f.yaw) }));
                        steady.knee = @min(steady.knee, kneeling(&f));
                        steady.lean = @max(steady.lean, t.lean);
                        steady.spine = @max(steady.spine, t.spine);
                        steady.low = @min(steady.low, t.low);
                        steady.wide = @max(steady.wide, t.wide);
                        for (toes, swordanim.toeRest(), 0..) |toe, rest, k| {
                            if (f.planted[k]) steady.toe = @max(steady.toe, @abs(f.joints[toe].y - f.pos.y - rest));
                        }
                    }

                    if (only) |want| {
                        if ((std.fmt.parseInt(usize, std.mem.sliceTo(want, 0), 10) catch 99) == tone and winner == 0 and i % 6 == 0) std.debug.print("{d:>4} {s:<8} knee {d:.3} lean {d:.1} spine {d:.1} low {d:.3} wide {d:.3} L {d:.3} R {d:.3}\n", .{ i, @tagName(f.act), kneeling(&f), t.lean, t.spine, t.low, t.wide, f.joints[toes[0]].y - f.pos.y, f.joints[toes[1]].y - f.pos.y });
                    }
                }

                const sum = measure(r.frames.items[240..], swordmode.match.arena.at.y, swordanim.toeRest());

                if (only != null) std.debug.print("{s:<7} {s:<8} winner {d}: hips off feet {d:>5.1} deg, spine {d:>5.1} deg, hip height {d:.2}, feet apart {d:.2}, side by side {d:.2}, knee {d:.3}, worst {d:.0} at {d}\n", .{ @tagName(kit), @tagName(swordmode.toneOf(hero)), winner, steady.lean, steady.spine, steady.low, steady.wide, steady.apart, steady.knee, sum.worst, sum.at + 240 });

                errdefer std.debug.print("{s} tone {d} winner {d}: lean {d:.1}, spine {d:.1}, low {d:.2}, wide {d:.2}, toe {d:.3}\n", .{ @tagName(kit), tone, winner, steady.lean, steady.spine, steady.low, steady.wide, steady.toe });

                try std.testing.expect(steady.lean < 8);
                try std.testing.expect(steady.spine < 17);
                try std.testing.expect(steady.low > 0.52);
                try std.testing.expect(steady.wide < 0.52);
                try std.testing.expect(steady.toe < 0.03);
                try std.testing.expect(steady.apart > 0.1);
                try std.testing.expect(steady.knee > 0);
            }
        }
    }
}

const view: swordgrip.Frame = .{ .eye = .{}, .right = .{ .x = -1 }, .up = .{ .y = 1 }, .forward = .{ .z = 1 } };

fn dump(name: []const u8, t: f32, grip: swordgrip.Grip, arms: []const swordgrip.Arm) void {
    std.debug.print("POSE {s} {d:.3} {d:.4} {d:.4} {d:.4} {d:.4} {d:.4} {d:.4}", .{ name, t, grip.at.x, grip.at.y, grip.at.z, grip.axis.x, grip.axis.y, grip.axis.z });

    for (arms) |*a| {
        const chain = a.bones();

        std.debug.print(" | {s} {d:.1} {d:.1} 0 0", .{ @tagName(a.pose), std.math.radiansToDegrees(a.bend), std.math.radiansToDegrees(a.roll) });

        const world: [4]rl.Matrix = .{ mesh.transform(a.at, a.basis, 1), chain[0], chain[1], chain[2] };

        for (world) |m| std.debug.print(" {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5} {d:.5}", .{ m.m0, m.m4, m.m8, m.m12, m.m1, m.m5, m.m9, m.m13, m.m2, m.m6, m.m10, m.m14 });
    }

    std.debug.print("\n", .{});
}

test "sword contact: first person sheet" {
    if (std.c.getenv("SWORDGRIP") == null) return error.SkipZigTest;

    for ([_]rules.Act{ .idle, .block, .blocked, .bash, .charge, .dodge, .hurt, .recoil, .stagger }) |act| {
        const g = swordgrip.goal(.long, act, 0.15);

        dump(@tagName(act), 0.15, g, &.{ swordgrip.leading(view, view.at(g.at), view.out(g.axis), 1), swordgrip.trailing(view, view.at(g.at), view.out(g.axis)) });
    }

    for ([_]rules.Act{ .light1, .light2, .light3, .light4, .heavy, .thrust }) |act| {
        const s = rules.spec(.long, act);

        for (0..8) |i| {
            const t = s.open - 0.075 + (s.close - s.open + 0.205) * @as(f32, @floatFromInt(i)) / 7;
            const g = swordgrip.goal(.long, act, t);

            dump(@tagName(act), t, g, &.{ swordgrip.leading(view, view.at(g.at), view.out(g.axis), 1), swordgrip.trailing(view, view.at(g.at), view.out(g.axis)) });
        }
    }
}

test {
    _ = @import("swordmode.zig");
    _ = @import("finale.zig");
}
