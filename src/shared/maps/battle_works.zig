const std = @import("std");
const api = @import("api.zig");
const parts = @import("battle_parts.zig");

const Frame = parts.Frame;
const Gap = parts.Gap;
const Mat = parts.Mat;
const Rng = api.Rng;

pub const Hall = struct {
    w: f32,
    d: f32,
    h: f32,
    rise: f32,
    open: f32,
    mat: Mat,
    color: [3]f32,
    roof: [3]f32,
    place: u8,
    drops: u8 = 2,
};

pub const Curtain = struct { x0: f32, z0: f32, x1: f32, z1: f32, gate: ?f32 = null };

pub fn Works(comptime land: type, comptime look: type, comptime houses: type) type {
    return struct {
        pub fn stand(x: f32, z: f32, q: u2, w: f32, d: f32) Frame {
            const ground = houses.lie(x, z, q, w, d);

            houses.claim(x, z, q, w, d);
            parts.owner += 1;

            return .{ .x = x, .z = z, .y = ground.high + 0.08, .q = q };
        }

        pub fn at(x: f32, z: f32, q: u2) Frame {
            return .{ .x = x, .z = z, .y = land.height(x, z), .q = q };
        }

        // Thin, wall-backed folded steelwork. Use a visible face in the
        // existing fine batch instead of a solid box with buried faces.
        fn strap(f: Frame, x0: f32, y0: f32, x1: f32, y1: f32, z: f32, width: f32, color: [3]f32) void {
            const run = x1 - x0;
            const rise = y1 - y0;
            const k = 0.5 * width / @sqrt(run * run + rise * rise);
            const dx = -rise * k;
            const dy = run * k;
            const dir = f.at(0, 0, 1).sub(f.at(0, 0, 0));
            const n = [3]i8{ @intFromFloat(dir.x * 127), 0, @intFromFloat(dir.z * 127) };
            var a: [3]u8 = undefined;
            var b: [3]u8 = undefined;
            for (color, 0..) |v, i| {
                a[i] = @intFromFloat(v * 0.68);
                b[i] = @intFromFloat(@min(255, v * 1.2));
            }

            parts.cover(.{
                .q = .{ f.at(x0 - dx, y0 - dy, z), f.at(x1 - dx, y1 - dy, z), f.at(x1 + dx, y1 + dy, z), f.at(x0 + dx, y0 + dy, z) },
                .n = @splat(n),
                .c = .{ a, a, b, b },
                .layer = 15,
                .fine = true,
                .near = true,
                .far = false,
            });
        }

        pub fn hall(x: f32, z: f32, q: u2, s: Hall) void {
            const f = stand(x, z, q, s.w, s.d);
            const hw = s.w / 2;
            const hd = s.d / 2;
            const t: f32 = 0.3;
            const bays: usize = @max(2, @as(usize, @intFromFloat(@round(s.d / 6))));
            const pitch = s.d / @as(f32, @floatFromInt(bays));

            f.put(.{ -hw, -1.4, -hd }, .{ hw, 0.04, hd }, .concrete, look.slab, .{});
            f.put(.{ -hw - 0.08, -1.2, -hd - 0.08 }, .{ hw + 0.08, 0.5, -hd + 0.02 }, .concrete, look.footing, .{ .solid = false });
            f.put(.{ -hw, 0, -hd }, .{ hw, s.h, hd }, s.mat, s.color, parts.distant);
            f.put(.{ -s.open, 0.04, hd }, .{ s.open, s.h - 0.7, hd + 0.05 }, .dark, look.gloom, parts.distant);
            f.door(0, 0.04, hd);

            const front = [1]Gap{.{ .at = 0, .half = s.open, .low = 0, .high = s.h - 0.7 }};
            const back = [1]Gap{.{ .at = hw - 2.2, .half = 0.66, .low = 0, .high = 2.35 }};

            parts.wall(f, true, -hw, hw, hd - t / 2, t, 0.04, s.h, &front, s.mat, s.color);
            parts.wall(f, true, -hw, hw, -hd + t / 2, t, 0.04, s.h, &back, s.mat, s.color);

            var lights: [12]Gap = undefined;

            for (lights[0..bays], 0..) |*g, i| g.* = .{ .at = -hd + pitch * (@as(f32, @floatFromInt(i)) + 0.5), .half = pitch * 0.28, .low = s.h - 1.9, .high = s.h - 0.8 };

            for ([_]f32{ -1, 1 }) |k| {
                parts.wall(f, false, -hd + t, hd - t, k * (hw - t / 2), t, 0.04, s.h, lights[0..bays], s.mat, s.color);
                f.put(.{ @min(k * (s.open + 0.1), k * @min(s.open * 1.9, hw - 0.1)), 0.06, hd + 0.03 }, .{ @max(k * (s.open + 0.1), k * @min(s.open * 1.9, hw - 0.1)), s.h - 0.6, hd + 0.13 }, .corrugated, s.roof, .{ .solid = false });
                const leading = k * (s.open + 0.18);
                const trailing = k * @min(s.open * 1.9 - 0.09, hw - 0.2);
                const steel = api.mix3(look.iron, s.roof, 0.35);
                const lip = hd + 0.15;

                strap(f, leading, 0.06, leading, s.h - 0.61, lip + 0.02, 0.16, steel);
                strap(f, trailing, 0.06, trailing, s.h - 0.61, lip + 0.02, 0.14, steel);
                strap(f, leading, 0.21, trailing, 0.21, lip + 0.012, 0.25, look.rust);
                strap(f, leading, 0.34, trailing, s.h - 0.72, lip, 0.125, steel);
                strap(f, leading, 1.07, leading + k * 0.45, 1.07, lip + 0.034, 0.12, look.iron);
                f.put(.{ if (k < 0) -hw - 0.4 else 0, s.h, -hd - 0.35 }, .{ if (k < 0) 0 else hw + 0.4, s.h + s.rise, hd + 0.35 }, .corrugated, s.roof, .{ .shape = .slope, .rise = if (k < 0) .pos_x else .neg_x });
                f.put(.{ -hw, s.h, @min(k * hd, k * (hd - t)) }, .{ hw, s.h + s.rise, @max(k * hd, k * (hd - t)) }, s.mat, s.color, .{ .shape = .gable, .rise = .pos_x, .solid = false });
            }

            f.put(.{ -hw, s.h - 0.7, hd }, .{ hw, s.h - 0.5, hd + 0.2 }, .metal, look.iron, parts.deco);
            f.room(.{ -hw + t, 0.04, -hd + t }, .{ hw - t, s.h + s.rise, hd - t });

            for (0..bays + 1) |i| {
                const bz = std.math.clamp(-hd + pitch * @as(f32, @floatFromInt(i)), -hd + 0.45, hd - 0.45);

                for ([_]f32{ -1, 1 }) |k| f.put(.{ k * (hw - 0.45) - 0.13, 0.04, bz - 0.13 }, .{ k * (hw - 0.45) + 0.13, s.h, bz + 0.13 }, .metal, look.girder, .{ .inside = true });

                f.put(.{ -hw + 0.35, s.h - 0.28, bz - 0.09 }, .{ hw - 0.35, s.h, bz + 0.09 }, .metal, look.girder, .{ .inside = true, .solid = false });
            }

            for (0..2) |i| {
                const vz = hd * (@as(f32, @floatFromInt(i)) - 0.5);

                f.put(.{ -0.5, s.h + s.rise - 0.2, vz - 0.9 }, .{ 0.5, s.h + s.rise + 0.45, vz + 0.9 }, .metal, look.unit, .{ .solid = false, .fine = true });
            }

            var r: Rng = .{ .state = @as(u64, @intFromFloat(@abs(x * 13 + z * 7))) + 91 };

            for (0..s.drops) |i| {
                const k: f32 = if (i % 2 == 0) -1 else 1;
                const cz = -hd + 1.6 + (s.d - 4) * (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(s.drops));

                crates(f, k * (hw - 1.7), cz, 0.04, &r);
                f.drop(k * (hw - 3.4), 0.08, cz, s.place);
            }
        }

        pub fn crates(f: Frame, x: f32, z: f32, y: f32, r: *Rng) void {
            const big = r.range(1.0, 1.25);

            f.put(.{ x - big / 2, y, z - big / 2 }, .{ x + big / 2, y + big, z + big / 2 }, .planks, look.crate, .{});
            f.put(.{ x - big / 2 - 0.03, y + big - 0.12, z - big / 2 - 0.03 }, .{ x + big / 2 + 0.03, y + big + 0.02, z + big / 2 + 0.03 }, .wood, look.timber, parts.deco);

            if (r.next() < 0.6) f.put(.{ x - 0.36, y, z + big / 2 + 0.1 }, .{ x + 0.36, y + 0.62, z + big / 2 + 0.8 }, .planks, look.crate, .{});
            if (r.next() < 0.4) f.put(.{ x - 0.4, y + big + 0.02, z - 0.35 }, .{ x + 0.3, y + big + 0.6, z + 0.35 }, .planks, look.crate, .{});
        }

        pub fn container(f: Frame, y: f32, color: [3]f32, open: bool, place: u8) void {
            const hw: f32 = 3.05;
            const hd: f32 = 1.22;
            const h: f32 = 2.6;

            f.put(.{ -hw, y, -hd }, .{ hw, y + h, hd }, .corrugated, color, parts.distant);

            for ([_]f32{ -1, 1 }) |k| {
                for ([_]f32{ -1, 1 }) |c| f.put(.{ k * hw - 0.09, y, c * hd - 0.09 }, .{ k * hw + 0.09, y + h, c * hd + 0.09 }, .metal, look.iron, parts.deco);
            }

            if (!open) {
                f.put(.{ -hw, y + 0.08, -hd }, .{ hw, y + h, hd }, .corrugated, color, .{});
                f.put(.{ -hw - 0.05, y, -hd - 0.05 }, .{ hw + 0.05, y + 0.14, hd + 0.05 }, .metal, look.iron, parts.deco);

                return;
            }

            f.put(.{ -hw, y - 0.1, -hd }, .{ hw, y + 0.12, hd }, .planks, look.timber, .{});
            f.put(.{ -hw, y + h - 0.08, -hd }, .{ hw, y + h, hd }, .corrugated, color, .{});
            f.put(.{ -hw, y + 0.12, -hd }, .{ -hw + 0.08, y + h - 0.08, hd }, .corrugated, color, .{});

            for ([_]f32{ -1, 1 }) |k| {
                f.put(.{ -hw + 0.08, y + 0.12, @min(k * hd, k * (hd - 0.08)) }, .{ hw, y + h - 0.08, @max(k * hd, k * (hd - 0.08)) }, .corrugated, color, .{});
                f.put(.{ hw, y + 0.12, @min(k * hd, k * (hd + 0.07)) }, .{ hw + 1.15, y + h - 0.1, @max(k * hd, k * (hd + 0.07)) }, .corrugated, color, .{ .solid = false, .fine = true });
            }

            f.room(.{ -hw + 0.08, y + 0.12, -hd + 0.08 }, .{ hw, y + h - 0.08, hd - 0.08 });
            f.drop(-1.4, y + 0.16, 0, place);
        }

        pub fn lamp(x: f32, z: f32, q: u2) void {
            const f = at(x, z, q);

            parts.owner += 1;
            f.put(.{ -0.2, -0.3, -0.2 }, .{ 0.2, 0.5, 0.2 }, .concrete, look.footing, .{});
            f.put(.{ -0.07, 0.5, -0.07 }, .{ 0.07, 6.6, 0.07 }, .metal, look.iron, .{});
            f.put(.{ -0.05, 6.5, 0 }, .{ 0.05, 6.6, 1.5 }, .metal, look.iron, parts.deco);
            f.put(.{ -0.16, 6.38, 1.1 }, .{ 0.16, 6.52, 1.75 }, .metal, look.unit, parts.deco);
        }

        pub fn sandbags(x0: f32, z0: f32, x1: f32, z1: f32) void {
            const course: f32 = 0.17;
            const f = Frame{ .x = 0, .z = 0, .y = @ceil(@min(land.height(x0, z0), land.height(x1, z1)) / course) * course };

            parts.owner += 1;
            f.put(.{ x0, -0.6, z0 }, .{ x1, course * 4, z1 }, .sandbag, look.sack, .{});
            f.put(.{ x0 + 0.12, course * 4, z0 + 0.12 }, .{ x1 - 0.12, course * 6, z1 - 0.12 }, .sandbag, look.sack, .{});
        }

        pub fn stairs(f: Frame, x: f32, z0: f32, run: f32, wide: f32, high: f32, up_z: bool, mat: Mat, color: [3]f32) void {
            f.put(.{ x, 0, z0 }, .{ x + wide, high, z0 + run }, mat, color, .{ .shape = .steps, .rise = if (up_z) .pos_z else .neg_z });
        }

        pub fn watchtower(x: f32, z: f32, q: u2, h: f32, place: u8) void {
            const f = stand(x, z, q, 4, 4);
            const half: f32 = 1.75;

            f.put(.{ -half, h, -half }, .{ half, h + 3.1, half }, .planks, look.timber, parts.distant);

            for ([_]f32{ -1, 1 }) |a| {
                for ([_]f32{ -1, 1 }) |c| {
                    const px = a * (half - 0.15);
                    const pz = c * (half - 0.15);

                    f.put(.{ px - 0.14, -0.6, pz - 0.14 }, .{ px + 0.14, h + 2.5, pz + 0.14 }, .wood, look.timber, .{});
                    f.put(.{ px - 0.14, -0.6, pz - 0.14 }, .{ px + 0.14, h, pz + 0.14 }, .wood, look.timber, parts.distant);
                }

                for ([_]f32{ 0.45, 0.8 }) |k| {
                    f.put(.{ -half + 0.1, h * k, a * (half - 0.15) - 0.06 }, .{ half - 0.1, h * k + 0.14, a * (half - 0.15) + 0.06 }, .wood, look.timber, parts.deco);
                    f.put(.{ a * (half - 0.15) - 0.06, h * k, -half + 0.1 }, .{ a * (half - 0.15) + 0.06, h * k + 0.14, half - 0.1 }, .wood, look.timber, parts.deco);
                }
            }

            f.put(.{ -half, h - 0.16, -half }, .{ half, h, half }, .planks, look.timber, .{});
            f.put(.{ -half, h, half - 0.08 }, .{ half, h + 1.05, half }, .planks, look.timber, .{});
            f.put(.{ -half, h, -half }, .{ half, h + 1.05, -half + 0.08 }, .planks, look.timber, .{});
            f.put(.{ -half, h, -half + 0.08 }, .{ -half + 0.08, h + 1.05, half - 0.08 }, .planks, look.timber, .{});
            f.put(.{ half - 0.08, h, -half + 0.08 }, .{ half, h + 1.05, 0.35 }, .planks, look.timber, .{});
            f.put(.{ -half - 0.4, h + 2.5, -half - 0.4 }, .{ 0, h + 3.1, half + 0.4 }, .corrugated, look.rust, .{ .shape = .slope, .rise = .pos_x, .solid = false });
            f.put(.{ 0, h + 2.5, -half - 0.4 }, .{ half + 0.4, h + 3.1, half + 0.4 }, .corrugated, look.rust, .{ .shape = .slope, .rise = .neg_x, .solid = false });
            f.put(.{ half, h - 0.16, 0.35 }, .{ half + 1.1, h, half }, .planks, look.timber, .{});

            const run = h * 1.25;
            const treads: usize = @intFromFloat(@round(h / 0.25));

            for (0..treads) |i| {
                const k = (@as(f32, @floatFromInt(i)) + 1) / @as(f32, @floatFromInt(treads));
                const tz = 0.35 - run * (1 - k);

                f.put(.{ half + 0.1, h * k - 0.07, tz - 0.32 }, .{ half + 1.1, h * k - 0.01, tz }, .planks, look.timber, .{ .solid = false });
            }

            f.put(.{ half + 0.1, 0, 0.35 - run }, .{ half + 1.1, h, 0.35 }, .planks, look.timber, .{ .shape = .hidden, .rise = .pos_z });
            f.drop(0, h + 0.04, 0, place);
        }

        pub fn crane(x: f32, z: f32, tint: [3]f32) void {
            const f = stand(x, z, 0, 14, 11);
            const top: f32 = 19;

            for ([_]f32{ -6, 6 }) |a| {
                for ([_]f32{ -4.6, 4.6 }) |c| {
                    f.put(.{ a - 0.45, 0.9, c - 0.45 }, .{ a + 0.45, top, c + 0.45 }, .metal, tint, .{});
                    f.put(.{ a - 0.8, -0.4, c - 1.3 }, .{ a + 0.8, 0.95, c + 1.3 }, .metal, look.iron, .{});
                    f.put(.{ a - 0.45, 0, c - 0.45 }, .{ a + 0.45, top, c + 0.45 }, .metal, tint, parts.distant);
                }

                f.put(.{ a - 0.4, 6.4, -4.6 }, .{ a + 0.4, 7.4, 4.6 }, .metal, tint, .{});
                f.put(.{ a - 0.4, top, -5 }, .{ a + 0.4, top + 1.1, 5 }, .metal, tint, .{});
            }

            for ([_]f32{ -1, 1 }) |k| {
                f.put(.{ -6, 11.2, k * 4.6 - 0.35 }, .{ 6, 12, k * 4.6 + 0.35 }, .metal, tint, .{ .solid = false });
                f.put(.{ -16, top + 1.1, k * 1.9 - 0.35 }, .{ 32, top + 2.3, k * 1.9 + 0.35 }, .metal, tint, .{});
                f.put(.{ 5.7, top + 2.3, k * 1.9 - 0.25 }, .{ 6.3, top + 10, k * 1.9 + 0.25 }, .metal, tint, .{});
            }

            f.put(.{ -16, top + 1.1, -2.2 }, .{ 32, top + 2.3, 2.2 }, .metal, tint, parts.distant);
            f.put(.{ 5.7, top + 9.4, -2.15 }, .{ 6.3, top + 10, 2.15 }, .metal, tint, .{});
            f.put(.{ 5.7, top + 2.3, -2.15 }, .{ 6.3, top + 10, 2.15 }, .metal, tint, parts.distant);

            for (0..12) |i| {
                const bx = -15.6 + @as(f32, @floatFromInt(i)) * 4.3;

                f.put(.{ bx - 0.12, top + 1.5, -1.6 }, .{ bx + 0.12, top + 1.8, 1.6 }, .metal, tint, parts.deco);
            }

            // Continuous tension stays replace the old stair-stepped spans.
            // Spend their remaining triangles on secondary ties and knee braces.
            for ([_]f32{ -1, 1 }) |k| {
                const track = k * 1.9;
                const edge = k * 4.6;
                const tie = api.mix3(tint, look.iron, 0.45);

                for ([_]f32{ 13, 24 }) |run| {
                    f.put(.{ 6.0, top + 2.26, track - 0.065 }, .{ 6 + run, top + 9.72, track + 0.065 }, .metal, tie, .{ .shape = .slope, .rise = .neg_x, .solid = false });
                    f.put(.{ 6 - run * 0.84, top + 2.26, track - 0.065 }, .{ 6, top + 9.72, track + 0.065 }, .metal, tie, .{ .shape = .slope, .rise = .pos_x, .solid = false });
                }

                f.put(.{ -6, 12, edge - 0.13 }, .{ -1.9, top, edge + 0.13 }, .metal, tint, .{ .shape = .slope, .rise = .pos_x, .solid = false });
                f.put(.{ 1.9, 12, edge - 0.13 }, .{ 6, top, edge + 0.13 }, .metal, tint, .{ .shape = .slope, .rise = .neg_x, .solid = false });
                f.put(.{ -9, top + 2.96, track - 0.04 }, .{ -6, top + 3.05, track + 0.04 }, .metal, look.hazard, parts.deco);

                for ([_]f32{ -6, 6 }) |x0| {
                    f.put(.{ x0 - 0.12, 7.36, @min(edge, edge * 0.32) }, .{ x0 + 0.12, 11.55, @max(edge, edge * 0.32) }, .metal, tint, .{ .shape = .slope, .rise = if (k > 0) .pos_z else .neg_z, .solid = false });
                }
            }

            for (0..3) |i| {
                const post = -8.98 + @as(f32, @floatFromInt(i)) * 1.44;

                for ([_]f32{ -1, 1 }) |k| {
                    f.put(.{ post - 0.04, top + 2.3, k * 1.9 - 0.04 }, .{ post + 0.04, top + 3, k * 1.9 + 0.04 }, .metal, look.hazard, parts.deco);
                }
            }

            f.put(.{ -15.5, top + 2.3, -2.6 }, .{ -9, top + 5.4, 2.6 }, .corrugated, look.unit, .{});
            f.put(.{ -15.5, top + 2.3, -2.6 }, .{ -9, top + 5.4, 2.6 }, .corrugated, look.unit, parts.distant);
            f.put(.{ 17, top - 1.9, 2.4 }, .{ 19.4, top + 1, 4.4 }, .metal, look.unit, .{});
            f.put(.{ 16.9, top - 1.2, 2.3 }, .{ 19.5, top - 0.2, 4.5 }, .dark, look.iron, parts.deco);
            f.put(.{ 19, top + 0.6, -2.4 }, .{ 22, top + 1.1, 2.4 }, .metal, look.iron, parts.deco);

            for ([_]f32{ -1, 1 }) |k| f.put(.{ 20.45, 11, k * 1.1 - 0.04 }, .{ 20.55, top + 0.6, k * 1.1 + 0.04 }, .metal, look.iron, parts.deco);

            f.put(.{ 19.3, 10.6, -1.3 }, .{ 21.7, 11, 1.3 }, .metal, look.hazard, parts.deco);
        }

        pub fn tent(x: f32, z: f32, q: u2, place: u8) void {
            const f = stand(x, z, q, 5.2, 7);

            f.put(.{ -2.6, 0.5, -3.5 }, .{ 0, 2.9, 3.5 }, .canvas, look.tent, .{ .shape = .slope, .rise = .pos_x, .solid = false });
            f.put(.{ 0, 0.5, -3.5 }, .{ 2.6, 2.9, 3.5 }, .canvas, look.tent, .{ .shape = .slope, .rise = .neg_x, .solid = false });
            f.put(.{ -2.6, 0.5, -3.5 }, .{ 2.6, 2.9, -3.46 }, .canvas, look.tent, .{ .shape = .gable, .solid = false });

            for ([_]f32{ -1, 1 }) |k| {
                f.put(.{ @min(k * 2.5, k * 2.56), -0.3, -3.5 }, .{ @max(k * 2.5, k * 2.56), 0.6, 3.5 }, .canvas, look.tent, .{});
                f.put(.{ -0.06, 0, k * 3.4 - 0.06 }, .{ 0.06, 2.85, k * 3.4 + 0.06 }, .wood, look.timber, parts.deco);
                f.put(.{ k * 1.6 - 0.45, 0, -2.4 }, .{ k * 1.6 + 0.45, 0.45, -0.3 }, .canvas, look.cloth[1], .{ .fine = true });
            }

            f.drop(0, 0.06, 1.2, place);
        }

        pub fn controlTower(x: f32, z: f32, place: u8) void {
            const half: f32 = 3.7;
            const high: f32 = 3.5;
            const floors = 3;
            const f = stand(x, z, 0, half * 2, half * 2);
            const deck = high * floors;

            f.put(.{ -half, 0, -half }, .{ half, deck, half }, .plaster, look.depot, parts.distant);
            f.put(.{ -half - 0.2, -1.2, -half - 0.2 }, .{ half + 0.2, 0.04, half + 0.2 }, .concrete, look.footing, .{});
            f.door(0, 0.04, half);

            for (0..floors) |s| {
                const y = @as(f32, @floatFromInt(s)) * high;

                for (0..4) |side| {
                    const along_x = side < 2;
                    const length = if (along_x) half * 2 else half * 2 - 0.6;
                    const out: f32 = if (side % 2 == 0) 1 else -1;
                    const door = s == 0 and side == 0;
                    const gap = [1]Gap{if (door) .{ .at = 0, .half = 0.7, .low = 0, .high = 2.4 } else .{ .at = 0, .half = 1.0, .low = 1.1, .high = 2.3 }};

                    parts.wall(f, along_x, -length / 2, length / 2, (half - 0.15) * out, 0.3, y, y + high, &gap, .plaster, look.depot);
                    if (!door) houses.surround(f, along_x, out * half, out, y, gap[0]);
                }

                flight(f, y, high, half - 0.3, s % 2 == 1);
                f.put(.{ -half - 0.1, y + high - 0.18, -half - 0.1 }, .{ half + 0.1, y + high + 0.1, half + 0.1 }, .trim, look.trim, .{ .solid = false, .fine = true });
                f.room(.{ -half + 0.3, y, -half + 0.3 }, .{ half - 0.3, y + high - 0.18, half - 0.3 });
                f.drop(0.4, y + 0.06, -0.4, place);
            }

            const cab: f32 = 4.4;

            f.put(.{ -cab, deck + 3, -cab }, .{ cab, deck + 3.3, cab }, .concrete, look.slab, .{});
            f.put(.{ -cab, deck, -cab }, .{ cab, deck + 3.3, cab }, .concrete, look.slab, parts.distant);

            for ([_]f32{ -1, 1 }) |k| {
                f.put(.{ -half, deck, @min(k * half, k * (half - 0.18)) }, .{ half, deck + 1, @max(k * half, k * (half - 0.18)) }, .metal, look.shed, .{});
                f.put(.{ @min(k * half, k * (half - 0.18)), deck, -half + 0.18 }, .{ @max(k * half, k * (half - 0.18)), deck + 1, half - 0.18 }, .metal, look.shed, .{});

                for ([_]f32{ -1, 0, 1 }) |c| {
                    f.put(.{ c * (half - 0.09) - 0.09, deck + 1, k * (half - 0.09) - 0.09 }, .{ c * (half - 0.09) + 0.09, deck + 3, k * (half - 0.09) + 0.09 }, .metal, look.iron, .{});
                    f.put(.{ k * (half - 0.09) - 0.09, deck + 1, c * (half - 0.09) - 0.09 }, .{ k * (half - 0.09) + 0.09, deck + 3, c * (half - 0.09) + 0.09 }, .metal, look.iron, .{ .solid = false });
                }
            }

            f.put(.{ 2.4, deck + 3.3, 2.4 }, .{ 2.52, deck + 8, 2.52 }, .metal, look.iron, parts.deco);
            f.put(.{ -2.6, deck + 3.3, -1 }, .{ -1.2, deck + 4.1, 0.6 }, .metal, look.unit, .{});
        }

        fn flight(f: Frame, y: f32, high: f32, inner: f32, flip: bool) void {
            const run: f32 = 4.9;
            const wide: f32 = 1.2;
            const x0: f32 = if (flip) inner - wide else -inner;
            const z0: f32 = if (flip) -inner else inner - run;
            const a = if (flip) -inner else -inner + wide;
            const cut = if (flip) [2]f32{ z0 + 0.9, z0 + run } else [2]f32{ z0, z0 + run - 0.9 };

            f.put(.{ x0, y, z0 }, .{ x0 + wide, y + high, z0 + run }, .concrete, look.footing, .{ .shape = .steps, .rise = if (flip) .pos_z else .neg_z, .inside = true });
            f.put(.{ a, y + high - 0.18, -inner }, .{ a + inner * 2 - wide, y + high, inner }, .concrete, look.slab, .{ .inside = true });
            f.put(.{ x0, y + high - 0.18, -inner }, .{ x0 + wide, y + high, cut[0] }, .concrete, look.slab, .{ .inside = true });
            f.put(.{ x0, y + high - 0.18, cut[1] }, .{ x0 + wide, y + high, inner }, .concrete, look.slab, .{ .inside = true });
        }

        pub fn rampart(c: Curtain, inward: f32) void {
            const along_x = c.x1 - c.x0 > c.z1 - c.z0;
            const length = if (along_x) c.x1 - c.x0 else c.z1 - c.z0;
            const n: usize = @intFromFloat(@round(length / 18));
            const step = length / @as(f32, @floatFromInt(n));
            const tone = look.walls[4];

            for (0..n) |i| {
                const from = @as(f32, @floatFromInt(i)) * step;
                const mid = from + step / 2;
                const x = if (along_x) c.x0 + mid else c.x0;
                const z = if (along_x) c.z0 else c.z0 + mid;
                const f = Frame{ .x = x, .z = z, .y = land.height(x, z), .q = if (along_x) 0 else 3 };
                const out: f32 = if (along_x) -inward else inward;
                const hs = step / 2;

                parts.owner += 1;

                var spans = [2][2]f32{ .{ -hs, hs }, .{ 0, 0 } };

                if (c.gate) |g| {
                    const local = if (along_x) g - x else g - z;

                    if (@abs(local) < hs + 4.6) {
                        spans = .{ .{ -hs, std.math.clamp(local - 4.6, -hs, hs) }, .{ std.math.clamp(local + 4.6, -hs, hs), hs } };
                    }
                }

                for (spans) |s| {
                    if (s[1] - s[0] < 0.4) continue;

                    f.put(.{ s[0], -3, @min(0, out * 1.3) }, .{ s[1], 4.4, @max(0, out * 1.3) }, tone.mat, tone.color, .{});
                    f.put(.{ s[0], -3, @min(0, out * 1.3) }, .{ s[1], 5.1, @max(0, out * 1.3) }, tone.mat, tone.color, parts.distant);
                    f.put(.{ s[0], -3, @min(0, -out * 1.7) }, .{ s[1], 3.1, @max(0, -out * 1.7) }, .stone, look.plinth, .{});
                    f.put(.{ s[0], -3, @min(out * 1.3, out * 1.6) }, .{ s[1], 0.9, @max(out * 1.3, out * 1.6) }, .stone, look.plinth, .{ .solid = false });

                    face(f, s, out, tone, i);

                    const teeth: usize = @intFromFloat(@max(1, @floor((s[1] - s[0]) / 2.6)));
                    const pitch = (s[1] - s[0]) / @as(f32, @floatFromInt(teeth));

                    for (0..teeth) |t| {
                        const at0 = s[0] + pitch * (@as(f32, @floatFromInt(t)) + 0.22);

                        f.put(.{ at0, 4.4, @min(out * 0.7, out * 1.3) }, .{ at0 + pitch * 0.56, 5.15, @max(out * 0.7, out * 1.3) }, tone.mat, tone.color, .{});
                    }
                }
            }
        }

        fn face(f: Frame, s: [2]f32, out: f32, tone: parts.Wall, seed: usize) void {
            const o = out * 1.3;
            const sides = struct {
                fn put(fr: Frame, x0: f32, x1: f32, y0: f32, y1: f32, a: f32, b: f32, mat: Mat, color: [3]f32, how: parts.How) void {
                    fr.put(.{ x0, y0, @min(a, b) }, .{ x1, y1, @max(a, b) }, mat, color, how);
                }
            };
            const pale = look.trim;
            const dark = [3]f32{ tone.color[0] * 0.8, tone.color[1] * 0.8, tone.color[2] * 0.8 };
            const cast: parts.How = .{ .solid = false };

            sides.put(f, s[0], s[1], 0.9, 1.7, o, o + out * 0.15, .stone, look.plinth, cast);
            sides.put(f, s[0], s[1], 3.72, 4.0, o, o + out * 0.2, .trim, pale, cast);
            sides.put(f, s[0], s[1], 4.0, 4.4, o, o + out * 0.1, tone.mat, dark, cast);

            const length = s[1] - s[0];
            const n: usize = @intFromFloat(@max(1, @round(length / 6)));
            const pitch = length / @as(f32, @floatFromInt(n));

            for (0..n) |i| {
                const at0 = s[0] + pitch * (@as(f32, @floatFromInt(i)) + 0.5);
                const wide: f32 = if ((i + seed) % 3 == 0) 0.95 else 0.65;

                f.put(.{ at0 - wide, -3, @min(o, o + out * 0.95) }, .{ at0 + wide, 2.3, @max(o, o + out * 0.95) }, .stone, look.plinth, .{});
                f.put(.{ at0 - wide, 2.3, @min(o, o + out * 0.95) }, .{ at0 + wide, 3.5, @max(o, o + out * 0.95) }, .stone, look.plinth, .{ .shape = .slope, .rise = if (out > 0) .neg_z else .pos_z, .solid = false });

                if (i + 1 == n) continue;

                const slit = at0 + pitch / 2;

                sides.put(f, slit - 0.09, slit + 0.09, 2.1, 3.3, o - out * 0.02, o + out * 0.03, .dark, look.hollow, cast);
                sides.put(f, slit - 0.36, slit + 0.36, 3.3, 3.52, o, o + out * 0.09, .trim, pale, parts.deco);
                sides.put(f, slit - 0.36, slit + 0.36, 1.9, 2.1, o, o + out * 0.09, .trim, pale, parts.deco);
            }
        }

        pub fn bastion(x: f32, z: f32, half: f32, tall: f32) void {
            const f = stand(x, z, 0, half * 2, half * 2);
            const tone = look.walls[4];

            f.put(.{ -half - 0.4, -4, -half - 0.4 }, .{ half + 0.4, 1.2, half + 0.4 }, .stone, look.plinth, .{});
            f.put(.{ -half, 1.2, -half }, .{ half, tall, half }, tone.mat, tone.color, .{});
            f.put(.{ -half, -4, -half }, .{ half, tall + 0.8, half }, tone.mat, tone.color, parts.distant);
            f.put(.{ -half - 0.18, tall - 0.4, -half - 0.18 }, .{ half + 0.18, tall, half + 0.18 }, .trim, look.trim, .{ .solid = false });
            f.put(.{ -half - 0.22, 1.2, -half - 0.22 }, .{ half + 0.22, 2.3, half + 0.22 }, .stone, look.plinth, .{ .solid = false });

            if (tall > 6) f.put(.{ -half - 0.1, tall - 2.1, -half - 0.1 }, .{ half + 0.1, tall - 1.85, half + 0.1 }, .trim, look.trim, .{ .solid = false });

            if (half > 3) {
                for ([_]f32{ -1, 1 }) |k| {
                    for ([_]f32{ -0.45, 0.45 }) |a| {
                        const e = k * half;
                        const t = a * half;

                        f.put(.{ t - 0.1, 3.0, @min(e - k * 0.02, e + k * 0.04) }, .{ t + 0.1, 4.3, @max(e - k * 0.02, e + k * 0.04) }, .dark, look.hollow, .{ .solid = false });
                        f.put(.{ @min(e - k * 0.02, e + k * 0.04), 3.0, t - 0.1 }, .{ @max(e - k * 0.02, e + k * 0.04), 4.3, t + 0.1 }, .dark, look.hollow, .{ .solid = false });
                    }
                }
            }

            for ([_]f32{ -1, 1 }) |k| {
                const n: usize = @intFromFloat(@round(half));

                for (0..n) |i| {
                    const a = -half + (2 * half) * (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

                    f.put(.{ a - 0.55, tall, @min(k * half, k * (half - 0.55)) }, .{ a + 0.55, tall + 1.0, @max(k * half, k * (half - 0.55)) }, tone.mat, tone.color, .{});
                    f.put(.{ @min(k * half, k * (half - 0.55)), tall, a - 0.55 }, .{ @max(k * half, k * (half - 0.55)), tall + 1.0, a + 0.55 }, tone.mat, tone.color, .{});
                }
            }
        }
    };
}
