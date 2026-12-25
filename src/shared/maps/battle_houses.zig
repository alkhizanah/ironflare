const std = @import("std");
const api = @import("api.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");

const Frame = parts.Frame;
const Gap = parts.Gap;
const Rng = api.Rng;
const gpa = std.heap.page_allocator;

pub const storey: f32 = 3.1;
const thick: f32 = 0.3;
const stair_wide: f32 = 1.3;
const stair_run: f32 = 4.5;

pub const Roof = enum { gable, flat, terrace };

pub const House = struct {
    x: f32,
    z: f32,
    q: u2,
    w: f32,
    d: f32,
    floors: u8,
    roof: Roof,
    wall: u8,
    shutter: u8,
    place: u8,
    seed: u64,
};

const Rect = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

pub const Lie = struct { low: f32, high: f32 };

fn rect(x: f32, z: f32, q: u2, w: f32, d: f32) Rect {
    const hx = if (q % 2 == 0) w / 2 else d / 2;
    const hz = if (q % 2 == 0) d / 2 else w / 2;

    return .{ .x0 = x - hx, .z0 = z - hz, .x1 = x + hx, .z1 = z + hz };
}

fn forecourt(h: House, deep: f32) Rect {
    const at = (Frame{ .x = h.x, .z = h.z, .y = 0, .q = h.q }).at(0, 0, h.d / 2 + deep / 2);

    return rect(at.x, at.z, h.q, h.w * 0.8, deep);
}

pub fn Houses(comptime land: type, comptime roads: type, comptime look: type) type {
    return struct {
        var taken: std.ArrayList(Rect) = .empty;

        pub fn reset() void {
            taken.clearRetainingCapacity();
        }

        pub fn claim(x: f32, z: f32, q: u2, w: f32, d: f32) void {
            taken.append(gpa, rect(x, z, q, w, d)) catch {};
        }

        pub fn covered(x: f32, z: f32, gap: f32) bool {
            for (taken.items) |t| {
                if (x > t.x0 - gap and x < t.x1 + gap and z > t.z0 - gap and z < t.z1 + gap) return true;
            }

            return false;
        }

        fn free(r: Rect, gap: f32) bool {
            for (taken.items) |t| {
                if (r.x0 < t.x1 + gap and r.x1 > t.x0 - gap and r.z0 < t.z1 + gap and r.z1 > t.z0 - gap) return false;
            }

            return true;
        }

        pub fn lie(x: f32, z: f32, q: u2, w: f32, d: f32) Lie {
            const r = rect(x, z, q, w, d);
            var out: Lie = .{ .low = 1e9, .high = -1e9 };

            for (0..5) |i| {
                for (0..5) |j| {
                    const h = land.height(std.math.lerp(r.x0, r.x1, @as(f32, @floatFromInt(i)) / 4), std.math.lerp(r.z0, r.z1, @as(f32, @floatFromInt(j)) / 4));

                    out.low = @min(out.low, h);
                    out.high = @max(out.high, h);
                }
            }

            return out;
        }

        fn clearOfRoads(r: Rect, gap: f32) bool {
            for (0..5) |i| {
                for (0..5) |j| {
                    const x = std.math.lerp(r.x0, r.x1, @as(f32, @floatFromInt(i)) / 4);
                    const z = std.math.lerp(r.z0, r.z1, @as(f32, @floatFromInt(j)) / 4);

                    if (roads.distance(x, z) < roads.half_width + gap) return false;
                }
            }

            return true;
        }

        pub fn raise(h: House, gap: f32) bool {
            const r = rect(h.x, h.z, h.q, h.w, h.d);

            const yard = forecourt(h, 1.7);

            if (!free(r, gap) or !free(yard, 0.1) or !clearOfRoads(r, 1.6)) return false;

            const ground = lie(h.x, h.z, h.q, h.w, h.d);

            if (ground.high - ground.low > 2.6 or ground.low < land.sea_level + 0.8) return false;

            const f = Frame{ .x = h.x, .z = h.z, .y = ground.high + 0.14, .q = h.q };
            const step = f.at(0, 0, h.d / 2 + 2.4);
            const outside = land.height(step.x, step.z);

            if (outside > f.y + 0.2 or f.y - outside > 2.4) return false;

            taken.append(gpa, r) catch {};
            taken.append(gpa, yard) catch {};
            parts.owner += 1;
            house(h, f, ground.low);

            var luck: Rng = .{ .state = h.seed +% 5 };

            if (luck.next() < 0.4) yardWall(h, f, &luck);

            return true;
        }

        const Slot = struct { at: f32, door: bool };

        fn slots(r: *Rng, length: f32, door: bool, out: *[6]Slot) []Slot {
            const n: usize = @min(6, @as(usize, @intFromFloat(@max(1, @floor((length - 1.0) / 2.7)))));
            const pitch = length / @as(f32, @floatFromInt(n));
            const pick: usize = @min(n - 1, @as(usize, @intFromFloat(r.next() * @as(f32, @floatFromInt(n)))));

            for (out[0..n], 0..) |*s, i| s.* = .{ .at = -length / 2 + pitch * (@as(f32, @floatFromInt(i)) + 0.5), .door = door and i == pick };

            return out[0..n];
        }

        fn house(h: House, f: Frame, low: f32) void {
            const ground = low;
            var r: Rng = .{ .state = h.seed };
            var tone = look.walls[h.wall % look.walls.len];
            const shutter = look.shutters[h.shutter % look.shutters.len];
            const hw = h.w / 2;
            const hd = h.d / 2;
            const tall = @as(f32, @floatFromInt(h.floors)) * storey;
            const climbs = h.floors > 1 or h.roof == .terrace;
            const base = low - f.y - 0.9;

            f.put(.{ -hw - 0.1, base, -hd - 0.1 }, .{ hw + 0.1, -0.02, hd + 0.1 }, .stone, look.plinth, .{});
            f.put(.{ -hw + thick, -0.02, -hd + thick }, .{ hw - thick, 0, hd - thick }, .floor, look.floors[h.wall % look.floors.len], .{ .solid = false, .inside = true });

            const worn = r.range(0.93, 1.04);

            for (&tone.color) |*c| c.* = @min(236, c.* * worn);

            f.put(.{ -hw, -0.02, -hd }, .{ hw, tall, hd }, tone.mat, tone.color, parts.distant);

            var balcony: ?f32 = null;
            var back: ?f32 = null;

            for (0..h.floors) |s| {
                const y = @as(f32, @floatFromInt(s)) * storey;

                for (0..4) |side| {
                    const front = side == 0;
                    const along_x = side < 2;
                    const length = if (along_x) h.w else h.d - thick * 2;
                    const across: f32 = switch (side) {
                        0 => hd - thick / 2,
                        1 => -hd + thick / 2,
                        2 => hw - thick / 2,
                        else => -hw + thick / 2,
                    };
                    const out: f32 = if (side % 2 == 0) 1 else -1;
                    const want_balcony = front and s > 0 and balcony == null and h.w > 7 and r.next() < 0.55;
                    const back_door = side == 1 and s == 0 and r.next() < 0.6;
                    var store: [6]Slot = undefined;
                    var gaps: [6]Gap = undefined;
                    var n: usize = 0;

                    for (slots(&r, length, (front and s == 0) or want_balcony or back_door, &store)) |slot| {
                        if (!slot.door and r.next() < 0.14) {
                            blind(f, along_x, across + out * thick / 2, out, y, .{ .at = slot.at, .half = if (h.seed % 3 == 0) 0.46 else 0.55, .low = 0.95, .high = 2.25 }, shutter);
                            continue;
                        }

                        const half: f32 = if (slot.door) 0.66 else if (h.seed % 3 == 0) 0.46 else 0.55;
                        const gap = Gap{ .at = slot.at, .half = half, .low = if (slot.door) 0 else 0.95, .high = if (slot.door) 2.35 else 2.25 };

                        if (@hasDecl(look, "pane") and !slot.door and beds.hash(@intFromFloat(@round((f.x + slot.at) * 8)), @intFromFloat(@round((f.z + across) * 8)), 520 + @as(u32, @intCast(s * 4 + side))) < 0.68) {
                            opening(f, along_x, across + out * thick / 2, out, y, gap, false, shutter, r.next());
                            glaze(f, along_x, across, out, y, gap);

                            continue;
                        }

                        gaps[n] = gap;
                        n += 1;
                        hollow(f, along_x, across + out * thick / 2, out, y, gap);

                        opening(f, along_x, across + out * thick / 2, out, y, gap, slot.door, shutter, r.next());

                        if (slot.door and s == 0) f.door(if (along_x) slot.at else across, 0, if (along_x) across else slot.at);
                        if (slot.door and s == 0) doorSteps(f, slot.at, across + out * thick / 2, out);
                        if (back_door and slot.door) back = slot.at;
                        if (front and slot.door and s == 0 and r.next() < 0.3) awning(f, slot.at, hd, shutter, &r);
                        if (want_balcony and slot.door) balcony = slot.at;
                        if (want_balcony and slot.door) ledge(f, slot.at, hd, y, &r);
                    }

                    parts.wall(f, along_x, -length / 2, length / 2, across, thick, y, y + storey, gaps[0..n], tone.mat, tone.color);
                }

                f.room(.{ -hw + thick, y, -hd + thick }, .{ hw - thick, y + storey - 0.2, hd - thick });

                const last = s + 1 == h.floors;
                const hole = climbs and (!last or h.roof == .terrace);

                deck(f, hw, hd, y + storey, hole, if (last) look.screed else look.floors[h.wall % look.floors.len], if (last) .screed else .floor);

                if (hole) stairs_up(f, hw, hd, y);

                furnish(f, hw, hd, y, climbs, h, if (s == 0) back else null, &r);
            }

            if (r.next() < 0.7) f.put(.{ -hw - 0.05, storey - 0.1, -hd - 0.05 }, .{ hw + 0.05, storey + 0.06, hd + 0.05 }, .trim, look.trim, .{ .solid = false });

            dress(f, hw, hd, tall, ground - f.y, &r);
            finish(f, h, hw, hd, tall, tone);

            switch (h.roof) {
                .gable => gable(f, h, tall, tone, &r),
                .flat, .terrace => {
                    parapet(f, h, tall, tone, &r);
                    crown(f, h, tall, tone, shutter);
                },
            }
        }

        fn opening(f: Frame, along_x: bool, face: f32, out: f32, y: f32, g: Gap, door: bool, shutter: [3]f32, luck: f32) void {
            const P = struct {
                fn put(fr: Frame, ax: bool, a: [3]f32, c: [3]f32, mat: parts.Mat, color: [3]f32) void {
                    if (ax) fr.put(a, c, mat, color, parts.deco) else fr.put(.{ a[2], a[1], a[0] }, .{ c[2], c[1], c[0] }, mat, color, parts.deco);
                }
            };
            const lo = y + g.low;
            const hi = y + g.high;
            const near = face - out * 0.14;
            const proud = face + out * 0.07;

            P.put(f, along_x, .{ g.at - g.half - 0.17, hi, near }, .{ g.at + g.half + 0.17, hi + 0.22, proud }, .trim, look.trim);
            P.put(f, along_x, .{ g.at - g.half - 0.15, lo, near }, .{ g.at - g.half, hi, proud }, .trim, look.trim);
            P.put(f, along_x, .{ g.at + g.half, lo, near }, .{ g.at + g.half + 0.15, hi, proud }, .trim, look.trim);

            if (door) return;

            P.put(f, along_x, .{ g.at - g.half - 0.22, lo - 0.12, near }, .{ g.at + g.half + 0.22, lo, face + out * 0.15 }, .trim, look.trim);

            if (luck < 0.72) {
                const reach = g.half * 0.96;

                for ([_]f32{ -1, 1 }) |k| {
                    const a = g.at + k * (g.half + 0.16);

                    P.put(f, along_x, .{ @min(a, a + k * reach), lo + 0.03, face + out * 0.01 }, .{ @max(a, a + k * reach), hi - 0.03, face + out * 0.06 }, .shutter, shutter);
                }
            }
        }

        fn glaze(f: Frame, along_x: bool, across: f32, out: f32, y: f32, g: Gap) void {
            const n = thick / 2 + 0.006;
            const face = across + out * n;
            const proud = face + out * 0.03;
            const lo = @min(face, proud);
            const hi = @max(face, proud);
            const bar = y + g.low + (g.high - g.low) * 0.64;
            const boxes = [_][2][3]f32{
                .{ .{ g.at - g.half, y + g.low, across - n }, .{ g.at + g.half, y + g.high, across + n } },
                .{ .{ g.at - 0.035, y + g.low, lo }, .{ g.at + 0.035, y + g.high, hi } },
                .{ .{ g.at - g.half, bar - 0.025, lo }, .{ g.at + g.half, bar + 0.025, hi } },
            };

            for (boxes, 0..) |b, i| {
                const how: parts.How = if (i == 0) .{ .solid = false } else parts.deco;
                const mat: parts.Mat = if (i == 0) .glass else .trim;
                const color = if (i == 0 and @hasDecl(look, "pane")) look.pane else look.trim;

                if (along_x) f.put(b[0], b[1], mat, color, how) else f.put(.{ b[0][2], b[0][1], b[0][0] }, .{ b[1][2], b[1][1], b[1][0] }, mat, color, how);
            }

            hollow(f, along_x, across + out * thick / 2, out, y, g);
        }

        fn blind(f: Frame, along_x: bool, face: f32, out: f32, y: f32, g: Gap, shutter: [3]f32) void {
            opening(f, along_x, face, out, y, g, false, shutter, 1);

            for ([_]f32{ -1, 1 }) |k| {
                const a = g.at + k * 0.015;
                const b = g.at + k * g.half;
                const from = [3]f32{ @min(a, b), y + g.low, @min(face - out * 0.01, face + out * 0.05) };
                const to = [3]f32{ @max(a, b), y + g.high, @max(face - out * 0.01, face + out * 0.05) };

                if (along_x) f.put(from, to, .shutter, shutter, parts.deco) else f.put(.{ from[2], from[1], from[0] }, .{ to[2], to[1], to[0] }, .shutter, shutter, parts.deco);
            }
        }

        pub fn hollow(f: Frame, along_x: bool, face: f32, out: f32, y: f32, g: Gap) void {
            const a = [3]f32{ g.at - g.half, y + g.low, face };
            const c = [3]f32{ g.at + g.half, y + g.high, face + out * 0.05 };

            if (along_x) f.put(a, c, .dark, look.hollow, parts.distant) else f.put(.{ a[2], a[1], a[0] }, .{ c[2], c[1], c[0] }, .dark, look.hollow, parts.distant);
        }

        fn doorSteps(f: Frame, at: f32, face: f32, out: f32) void {
            const p = f.at(at, 0, face + out * 1.2);
            const fall = f.y - land.height(p.x, p.z);

            if (fall < 0.18) return;

            const run = @max(0.6, fall * 1.6);
            const far = f.at(at, 0, face + out * (run + 0.3));
            const foot = @min(land.height(far.x, far.z), land.height(p.x, p.z)) - f.y - 0.12;

            f.put(.{ at - 0.95, foot - 0.4, @min(face, face + out * 0.35) }, .{ at + 0.95, -0.02, @max(face, face + out * 0.35) }, .stone, look.plinth, .{});
            f.put(.{ at - 0.95, foot, @min(face + out * 0.35, face + out * (0.35 + run)) }, .{ at + 0.95, -0.02, @max(face + out * 0.35, face + out * (0.35 + run)) }, .stone, look.plinth, .{ .shape = .steps, .rise = if (out > 0) .neg_z else .pos_z });
        }

        fn ledge(f: Frame, at: f32, hd: f32, y: f32, r: *Rng) void {
            const half = r.range(1.2, 1.8);
            const deep: f32 = 1.15;

            f.put(.{ at - half, y - 0.18, hd }, .{ at + half, y, hd + deep }, .trim, look.trim, .{});

            for ([_]f32{ -1, 1 }) |k| f.put(.{ at + k * half * 0.7 - 0.1, y - 0.55, hd }, .{ at + k * half * 0.7 + 0.1, y - 0.18, hd + deep * 0.6 }, .wood, look.timber, parts.deco);

            f.put(.{ at - half, y + 0.96, hd + deep - 0.07 }, .{ at + half, y + 1.03, hd + deep }, .metal, look.iron, .{ .fine = true });

            for ([_]f32{ -1, 1 }) |k| {
                const x = at + k * (half - 0.035);

                f.put(.{ x - 0.035, y + 0.96, hd }, .{ x + 0.035, y + 1.03, hd + deep }, .metal, look.iron, .{ .fine = true });
            }

            const bars: usize = @intFromFloat(@floor(half * 2 / 0.3));

            for (0..bars + 1) |i| {
                const x = at - half + 0.02 + (half * 2 - 0.04) * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(bars));

                f.put(.{ x - 0.016, y, hd + deep - 0.05 }, .{ x + 0.016, y + 0.96, hd + deep - 0.018 }, .metal, look.iron, parts.deco);
            }
        }

        fn holeSpan(hw: f32, hd: f32) [4]f32 {
            const x0 = -hw + thick;
            const z1 = hd - thick - 1.15;

            return .{ x0, z1 - stair_run, x0 + stair_wide, z1 };
        }

        fn deck(f: Frame, hw: f32, hd: f32, y: f32, hole: bool, color: [3]f32, mat: parts.Mat) void {
            const x0 = -hw + thick;
            const x1 = hw - thick;
            const z0 = -hd + thick;
            const z1 = hd - thick;
            const how: parts.How = .{ .inside = mat != .screed };

            if (!hole) return f.put(.{ x0, y - 0.2, z0 }, .{ x1, y, z1 }, mat, color, how);

            const s = holeSpan(hw, hd);

            f.put(.{ s[2], y - 0.2, z0 }, .{ x1, y, z1 }, mat, color, how);
            f.put(.{ x0, y - 0.2, z0 }, .{ s[2], y, s[1] }, mat, color, how);
            f.put(.{ x0, y - 0.2, s[3] - 0.7 }, .{ s[2], y, z1 }, mat, color, how);
            f.put(.{ s[2], y, s[1] + 0.9 }, .{ s[2] + 0.07, y + 0.95, s[3] - 0.7 }, .wood, look.timber, .{ .inside = true });
        }

        fn stairs_up(f: Frame, hw: f32, hd: f32, y: f32) void {
            const s = holeSpan(hw, hd);

            f.put(.{ s[0], y, s[1] }, .{ s[2], y + storey, s[3] }, .wood, look.timber, .{ .shape = .steps, .rise = .neg_z, .inside = true });
        }

        fn gable(f: Frame, h: House, y: f32, tone: parts.Wall, r: *Rng) void {
            const hw = h.w / 2;
            const hd = h.d / 2;
            const over: f32 = 0.42;
            const pitch = r.range(0.40, 0.52);
            const up = (hd + over) * pitch;
            const roof = look.tiles[@as(usize, @intCast(h.seed % look.tiles.len))];
            const eave = y - over * pitch;

            f.put(.{ -hw, y, -hd }, .{ hw, y + hd * pitch, hd }, tone.mat, tone.color, .{ .shape = .gable, .rise = .pos_z, .solid = false });
            if (hd * pitch > 1.35 and h.seed % 5 != 0) {
                for ([_]f32{ -1, 1 }) |k| {
                    const x = k * hw;

                    f.put(.{ @min(x, x + k * 0.06), y + 0.24, -0.38 }, .{ @max(x, x + k * 0.06), y + 0.92, 0.38 }, .trim, look.trim, parts.deco);
                    f.put(.{ @min(x, x + k * 0.08), y + 0.33, -0.28 }, .{ @max(x, x + k * 0.08), y + 0.83, 0.28 }, .shutter, look.shutters[h.shutter % look.shutters.len], parts.deco);
                }
            }

            f.put(.{ -hw - 0.28, eave, 0 }, .{ hw + 0.28, eave + up, hd + over }, .tile, roof, .{ .shape = .slope, .rise = .neg_z });
            f.put(.{ -hw - 0.28, eave, -hd - over }, .{ hw + 0.28, eave + up, 0 }, .tile, roof, .{ .shape = .slope, .rise = .pos_z });
            f.put(.{ -hw - 0.3, eave + up + 0.06, -0.14 }, .{ hw + 0.3, eave + up + 0.22, 0.14 }, .tile, roof, .{ .solid = false });

            if (r.next() < 0.75) {
                const x = r.range(-hw + 0.8, hw - 0.8);
                const z = hd * r.range(0.2, 0.5) * @as(f32, if (r.next() < 0.5) -1 else 1);

                f.put(.{ x - 0.36, y, z - 0.3 }, .{ x + 0.36, eave + up + 0.55, z + 0.3 }, tone.mat, tone.color, .{});
                f.put(.{ x - 0.45, eave + up + 0.55, z - 0.39 }, .{ x + 0.45, eave + up + 0.68, z + 0.39 }, .trim, look.trim, .{ .solid = false });
            }
        }

        fn parapet(f: Frame, h: House, y: f32, tone: parts.Wall, r: *Rng) void {
            const hw = h.w / 2;
            const hd = h.d / 2;
            const top = y + r.range(0.55, 0.95);

            for ([_]f32{ -1, 1 }) |k| {
                const z = k * (hd - 0.13);
                const x = k * (hw - 0.13);

                f.put(.{ -hw, y, z - 0.13 }, .{ hw, top, z + 0.13 }, tone.mat, tone.color, .{});
                f.put(.{ x - 0.13, y, -hd + 0.26 }, .{ x + 0.13, top, hd - 0.26 }, tone.mat, tone.color, .{});
                f.put(.{ -hw - 0.06, top, z - 0.19 }, .{ hw + 0.06, top + 0.1, z + 0.19 }, .trim, look.trim, .{ .solid = false });
                f.put(.{ x - 0.19, top, -hd + 0.32 }, .{ x + 0.19, top + 0.1, hd - 0.32 }, .trim, look.trim, .{ .solid = false });
            }

            if (r.next() < 0.6) {
                const x = r.range(0.4, hw - 1.4);
                const z = r.range(-hd + 1.4, hd - 1.4);

                f.put(.{ x - 0.45, y, z - 0.35 }, .{ x + 0.45, y + 0.7, z + 0.35 }, .metal, look.unit, .{});
                f.put(.{ x - 0.36, y + 0.1, z + 0.35 }, .{ x + 0.36, y + 0.6, z + 0.37 }, .dark, look.iron, parts.deco);
            }

            if (h.roof == .terrace) f.drop(hw * 0.4, y + 0.05, -hd * 0.45, h.place);
        }

        pub fn surround(f: Frame, along_x: bool, face: f32, out: f32, y: f32, g: Gap) void {
            opening(f, along_x, face, out, y, g, false, look.trim, 1);
        }

        fn yardWall(h: House, f: Frame, r: *Rng) void {
            const k: f32 = if (r.next() < 0.5) -1 else 1;
            const deep = r.range(2.6, 4.2);
            const from = f.at(k * h.w / 2, 0, h.d / 2);
            const to = f.at(k * h.w / 2, 0, h.d / 2 + deep);

            if (covered(to.x, to.z, 0.3) or roads.distance(to.x, to.z) < roads.half_width + 1.4) return;

            const low = @min(land.height(from.x, from.z), land.height(to.x, to.z)) - f.y - 0.5;
            const top = @max(land.height(from.x, from.z), land.height(to.x, to.z)) - f.y + r.range(1.0, 1.7);

            f.put(.{ k * h.w / 2 - 0.16, low, h.d / 2 }, .{ k * h.w / 2 + 0.16, top, h.d / 2 + deep }, .paving, look.plinth, .{});
            f.put(.{ k * h.w / 2 - 0.21, top, h.d / 2 }, .{ k * h.w / 2 + 0.21, top + 0.09, h.d / 2 + deep }, .trim, look.trim, .{ .solid = false });
        }

        fn awning(f: Frame, at: f32, hd: f32, color: [3]f32, r: *Rng) void {
            const half = r.range(1.2, 1.9);
            const deep: f32 = 1.3;

            f.put(.{ at - half, 2.45, hd }, .{ at + half, 2.95, hd + deep }, .canvas, if (r.next() < 0.5) color else look.trim, .{ .shape = .slope, .rise = .neg_z, .solid = false });

            for ([_]f32{ -1, 1 }) |k| f.put(.{ at + k * (half - 0.05) - 0.02, 2.4, hd }, .{ at + k * (half - 0.05) + 0.02, 2.44, hd + deep }, .metal, look.iron, parts.deco);
        }

        fn finish(f: Frame, h: House, hw: f32, hd: f32, tall: f32, tone: parts.Wall) void {
            var luck: Rng = .{ .state = h.seed +% 41 };
            const quoins = tone.mat != .stone and luck.next() < 0.6;
            const lip = [3]f32{ look.trim[0] * 0.92, look.trim[1] * 0.92, look.trim[2] * 0.92 };

            if (quoins) {
                for ([_]f32{ -1, 1 }) |a| {
                    for ([_]f32{ -1, 1 }) |c| {
                        const x = a * hw;
                        const z = c * hd;
                        const rows: usize = @intFromFloat(@floor(tall / 0.62));

                        for (0..rows) |i| {
                            if (i % 2 == 1) continue;

                            const y = @as(f32, @floatFromInt(i)) * 0.62;

                            f.put(.{ @min(x + a * 0.05, x - a * 0.5), y, @min(z + c * 0.05, z - c * 0.34) }, .{ @max(x + a * 0.05, x - a * 0.5), y + 0.58, @max(z + c * 0.05, z - c * 0.34) }, .trim, lip, parts.deco);
                        }
                    }
                }
            }

            if (h.roof == .gable) {
                const n: usize = @intFromFloat(@floor(h.w / 1.05));

                for ([_]f32{ -1, 1 }) |k| {
                    f.put(.{ -hw - 0.02, tall - 0.3, @min(k * hd, k * (hd + 0.12)) }, .{ hw + 0.02, tall - 0.06, @max(k * hd, k * (hd + 0.12)) }, .trim, lip, .{ .solid = false });

                    for (0..n) |i| {
                        const x = -hw + 0.3 + (h.w - 0.6) * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n - 1));

                        f.put(.{ x - 0.06, tall - 0.24, @min(k * hd, k * (hd + 0.36)) }, .{ x + 0.06, tall - 0.1, @max(k * hd, k * (hd + 0.36)) }, .wood, look.timber, parts.deco);
                    }
                }
            }
        }

        fn crown(f: Frame, h: House, y: f32, tone: parts.Wall, shutter: [3]f32) void {
            var luck: Rng = .{ .state = h.seed +% 91 };
            const hw = h.w / 2;
            const hd = h.d / 2;
            const pick = luck.next();

            if (h.roof == .flat and h.floors > 1 and pick < 0.45) {
                const wide = h.w * luck.range(0.42, 0.56);
                const x0 = if (luck.next() < 0.5) -hw + 0.02 else hw - 0.02 - wide;
                const high = 2.5;
                const middle = x0 + wide / 2;
                const roof = look.tiles[@as(usize, @intCast(h.seed % look.tiles.len))];
                const up = (hd + 0.35) * 0.4;

                f.put(.{ x0, y, -hd + 0.02 }, .{ x0 + wide, y + high, hd - 0.02 }, tone.mat, tone.color, .{});
                f.put(.{ x0, y, -hd + 0.02 }, .{ x0 + wide, y + high, hd - 0.02 }, tone.mat, tone.color, parts.distant);
                f.put(.{ x0, y + high, -hd + 0.02 }, .{ x0 + wide, y + high + hd * 0.4, hd - 0.02 }, tone.mat, tone.color, .{ .shape = .gable, .rise = .pos_z, .solid = false });
                f.put(.{ x0 - 0.25, y + high - 0.14, 0 }, .{ x0 + wide + 0.25, y + high - 0.14 + up, hd + 0.35 }, .tile, roof, .{ .shape = .slope, .rise = .neg_z });
                f.put(.{ x0 - 0.25, y + high - 0.14, -hd - 0.35 }, .{ x0 + wide + 0.25, y + high - 0.14 + up, 0 }, .tile, roof, .{ .shape = .slope, .rise = .pos_z });

                for ([_]f32{ -1, 1 }) |k| blind(f, true, k * (hd - 0.02), k, y, .{ .at = middle, .half = 0.5, .low = 0.7, .high = 1.95 }, shutter);

                return;
            }

            if (h.roof == .terrace and pick < 0.7) {
                const x0 = hw * 0.05;
                const x1 = hw - 0.5;
                const z0 = -hd + 0.5;
                const z1 = hd * 0.35;

                for ([_][2]f32{ .{ x0, z0 }, .{ x1, z0 }, .{ x0, z1 }, .{ x1, z1 } }) |c| f.put(.{ c[0] - 0.07, y, c[1] - 0.07 }, .{ c[0] + 0.07, y + 2.3, c[1] + 0.07 }, .wood, look.timber, .{});
                for ([_]f32{ z0, z1 }) |z| f.put(.{ x0 - 0.3, y + 2.3, z - 0.07 }, .{ x1 + 0.3, y + 2.44, z + 0.07 }, .wood, look.timber, .{ .solid = false });

                if (pick < 0.38) {
                    f.put(.{ x0 - 0.1, y + 2.46, z0 - 0.1 }, .{ x1 + 0.1, y + 2.5, z1 + 0.1 }, .canvas, look.cloth[h.seed % look.cloth.len], .{ .solid = false });

                    return;
                }

                const slats: usize = @intFromFloat(@floor((x1 - x0) / 0.5));

                for (0..slats + 1) |i| {
                    const x = x0 + (x1 - x0) * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(slats));

                    f.put(.{ x - 0.04, y + 2.44, z0 - 0.25 }, .{ x + 0.04, y + 2.54, z1 + 0.25 }, .wood, look.timber, .{ .solid = false, .fine = i % 2 == 1 });
                }
            }
        }

        fn dress(f: Frame, hw: f32, hd: f32, tall: f32, low: f32, r: *Rng) void {
            const k: f32 = if (r.next() < 0.5) -1 else 1;

            f.put(.{ k * (hw - 0.3) - 0.05, low, hd }, .{ k * (hw - 0.3) + 0.05, tall - 0.1, hd + 0.1 }, .metal, look.iron, parts.deco);

            if (r.next() < 0.45) {
                const z = r.range(-hd + 1, hd - 1);
                const x = -k * hw;
                const y = tall - 0.63;

                f.put(.{ @min(x, x - k * 0.34), y, z - 0.42 }, .{ @max(x, x - k * 0.34), y + 0.58, z + 0.42 }, .metal, look.unit, parts.deco);
            }
        }

        fn furnish(f: Frame, hw: f32, hd: f32, y: f32, climbs: bool, h: House, back: ?f32, r: *Rng) void {
            const x1 = hw - thick;
            const z0 = -hd + thick;
            const left = if (climbs) -hw + thick + stair_wide + 0.9 else -hw + thick;
            const how: parts.How = .{ .fine = true, .inside = true };
            const pretty: parts.How = .{ .fine = true, .inside = true, .solid = false };

            const at = back orelse -100;

            if (r.next() < 0.75 and at < x1 - 1.9) {
                f.put(.{ x1 - 0.95, y, z0 + 0.05 }, .{ x1 - 0.03, y + 0.42, z0 + 2.0 }, .wood, look.timber, how);
                f.put(.{ x1 - 0.92, y + 0.42, z0 + 0.1 }, .{ x1 - 0.06, y + 0.58, z0 + 1.96 }, .canvas, look.cloth[h.seed % look.cloth.len], pretty);
            }

            if (r.next() < 0.7) {
                const x = std.math.lerp(left, x1, 0.45);

                f.put(.{ x - 0.65, y + 0.7, -0.4 }, .{ x + 0.65, y + 0.76, 0.4 }, .planks, look.timber, how);

                for ([_][2]f32{ .{ -0.58, -0.33 }, .{ 0.58, -0.33 }, .{ -0.58, 0.33 }, .{ 0.58, 0.33 } }) |c| f.put(.{ x + c[0] - 0.035, y, c[1] - 0.035 }, .{ x + c[0] + 0.035, y + 0.7, c[1] + 0.035 }, .wood, look.timber, pretty);
            }

            if (r.next() < 0.6 and @abs(at - left - 0.85) > 1.5) {
                f.put(.{ left + 0.3, y, z0 + 0.02 }, .{ left + 1.4, y + 1.9, z0 + 0.4 }, .wood, look.timber, how);
            }

            f.drop(r.range(left + 0.7, x1 - 1.2), y + 0.05, hd - thick - 1.0, h.place);

            if (h.w > 8.5 or r.next() < 0.45) f.drop(x1 - 1.6, y + 0.05, r.range(z0 + 0.8, 0.2), h.place);
        }
    };
}
