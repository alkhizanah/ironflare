const std = @import("std");
const shared = @import("shared");

const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const grid = shared.grid;
const geom = shared.geom;
const nav = shared.nav;
const jumppads = shared.jumppads;
const Vec3 = shared.math.Vec3;
const Map = terrain.Map;

const gpa = std.heap.page_allocator;

const Surface = struct { y: f32, ramp: ?geom.Ramp = null };

fn surfaceAt(x: f32, z: f32) Surface {
    const foot = geom.Rect.around(.{ .x = x, .z = z }, movement.radius);
    var best: Surface = .{ .y = terrain.height(x, z) };
    var near = grid.rect(world.pieces, foot);

    while (near.next()) |pc| {
        const t = pc.shape.topOver(foot) orelse continue;

        if (t > best.y) best = .{ .y = t, .ramp = if (pc.shape == .ramp) pc.shape.ramp else null };
    }

    return best;
}

fn topAt(x: f32, z: f32) f32 {
    return surfaceAt(x, z).y;
}

const wet = struct {
    fn f(at: Vec3) bool {
        if (movement.adrift(world.pieces, at)) return true;

        if (terrain.offshore(at.x, at.z) > -0.5) return true;

        const def = shared.maps.current() orelse return false;
        const water = def.water orelse return false;

        return water(at.x, at.z);
    }
}.f;

const combat = struct {
    fn f(m: Map) bool {
        const d = shared.maps.get(m) orelse return false;

        return d.ready and d.mode == .combat;
    }
}.f;

const load = struct {
    fn f(m: Map) void {
        terrain.current = m;
        terrain.configure();
        world.build(gpa);
        grid.prepare(world.pieces);
    }
}.f;

const fail = struct {
    fn f(m: Map, i: usize, what: []const u8) error{Pad}!void {
        std.debug.print("{s} pad {d}: {s}\n", .{ @tagName(m), i, what });

        return error.Pad;
    }
}.f;

const Slack = struct {
    side: f32,
    rise: f32,
    slope: Vec3 = .{},

    fn heightTolerance(s: Slack, from: Vec3, to: Vec3) f32 {
        const d = to.sub(from);
        return s.rise + @abs(d.dot(s.slope));
    }
};

const slack = struct {
    fn f(aim: Vec3) Slack {
        const ground = aim.y - terrain.height(aim.x, aim.z) < 0.5;

        if (ground) return .{ .side = 7, .rise = 1.5 };

        var out: Slack = .{ .side = 3.5, .rise = 0.6 };
        const ramp = surfaceAt(aim.x, aim.z).ramp orelse return out;
        const span = ramp.max.sub(ramp.min);
        switch (ramp.rise) {
            .pos_x, .neg_x => out.slope.x = span.y / span.x,
            .pos_z, .neg_z => out.slope.z = span.y / span.z,
        }
        return out;
    }
}.f;

const checkPlacement = struct {
    fn f(m: Map, i: usize, p: jumppads.Pad) !void {
        const d = p.dir();
        const side: Vec3 = .{ .x = d.z, .z = -d.x };
        const at = p.pos();

        for ([_][2]f32{ .{ 0, 0 }, .{ 1, 1 }, .{ 1, -1 }, .{ -1, 1 }, .{ -1, -1 } }) |o| {
            const q = at.add(d.scale(o[0] * jumppads.half)).add(side.scale(o[1] * jumppads.half));

            const g = topAt(q.x, q.z);

            if (g > p.y + 0.02 or g < p.y - 0.3) try fail(m, i, "pad does not sit on the ground");
        }

        const ring = jumppads.half + 1.6;
        const foot: geom.Rect = .{ .min_x = at.x - ring, .max_x = at.x + ring, .min_z = at.z - ring, .max_z = at.z + ring };
        var near = grid.rect(world.pieces, foot);

        while (near.next()) |pc| {
            const t = pc.shape.topOver(foot) orelse continue;

            if (t > p.y + 0.35) try fail(m, i, "pad is boxed in by geometry (door, wall or prop)");
        }

        if (movement.raycast(world.pieces, at.add(.{ .y = 0.3 }), .{ .y = 1 }, 14) != null) try fail(m, i, "pad has a roof over it");

        if (wet(at) or movement.solidAt(world.pieces, at)) try fail(m, i, "pad is in water or geometry");

        for (world.spawns) |s| {
            if (s.sub(at).flatLength() < 10) try fail(m, i, "pad is next to a spawn");

            if (s.sub(p.landing()).flatLength() < 3) try fail(m, i, "pad lands on a spawn");
        }

        for (world.weapon_spots) |s| {
            if (s.sub(at).flatLength() < 3.5) try fail(m, i, "pad covers a weapon spot");
        }

        for (world.vehicle_spots) |s| {
            if (s.pos.sub(at).flatLength() < 6) try fail(m, i, "pad covers a vehicle spot");
        }
    }
}.f;

const checkFlights = struct {
    fn f(m: Map, i: usize, p: jumppads.Pad) !void {
        const aim = p.landing();
        const lim = terrain.play - 5;
        const drift = slack(aim);
        const d = p.dir();
        const side: Vec3 = .{ .x = d.z, .z = -d.x };
        const k: f32 = jumppads.reach - 0.1;
        const starts = [_][2]f32{ .{ 0, 0 }, .{ k, k }, .{ k, -k }, .{ -k, k }, .{ -k, -k } };
        const inputs = [_][2]f32{ .{ 0, 0 }, .{ 1, 0 }, .{ -1, 0 }, .{ 0, 1 }, .{ 0, -1 } };

        for (starts, 0..) |s, si| {
            const q = p.pos().add(d.scale(s[0])).add(side.scale(s[1]));
            const from: Vec3 = .{ .x = q.x, .y = topAt(q.x, q.z), .z = q.z };

            for (inputs, 0..) |in, ii| {
                const fl = jumppads.fly(world.pieces, p, from, in[0], in[1]);

                if (!fl.landed) try fail(m, i, "flight never lands");

                if (fl.clipped) try fail(m, i, "flight passes through geometry");

                if (@abs(fl.at.x) > lim or @abs(fl.at.z) > lim) try fail(m, i, "lands out of bounds");

                if (movement.solidAt(world.pieces, fl.at)) try fail(m, i, "lands inside geometry");

                if (wet(fl.at)) try fail(m, i, "lands in water");

                if (@abs(fl.at.y - aim.y) > drift.heightTolerance(aim, fl.at)) try fail(m, i, "lands off the target surface");

                if (fl.at.sub(aim).flatLength() > drift.side) try fail(m, i, "steering lands too far from the target");

                if (si == 0 and ii == 0 and fl.at.sub(aim).flatLength() > 0.6) try fail(m, i, "straight flight misses the landing point");

                if (jumppads.under(fl.at) != null) try fail(m, i, "lands on a pad");
            }
        }
    }
}.f;

const checkWalkOn = struct {
    fn f(m: Map, i: usize, p: jumppads.Pad) !void {
        const back = p.pos().sub(p.dir().scale(jumppads.half + 2.5));
        var body = movement.Player.spawn(.{ .x = back.x, .y = topAt(back.x, back.z), .z = back.z });
        const input: movement.Input = .{ .forward = 1, .yaw = p.yaw() };
        var launched = false;
        var n: usize = 0;

        while (n < 600) : (n += 1) {
            movement.step(&body, input, world.pieces);

            if (body.launched) launched = true;

            if (launched and body.grounded) break;
        }

        if (!launched) try fail(m, i, "walking onto the pad does not launch");

        const aim = p.landing();
        const drift = slack(aim);

        if (!body.grounded or @abs(body.pos.y - aim.y) > drift.heightTolerance(aim, body.pos) or body.pos.sub(aim).flatLength() > drift.side) try fail(m, i, "walk-on launch misses the landing");
    }
}.f;

test "every jump pad on every combat map launches onto solid ground" {
    var maps_checked: usize = 0;

    for (std.enums.values(Map)) |m| {
        if (!combat(m)) continue;

        load(m);

        defer world.reset(gpa);

        const pads = jumppads.forMap(m);

        if (pads.len < 2 or pads.len > 4) {
            std.debug.print("{s} has {d} pads, wants 2 to 4\n", .{ @tagName(m), pads.len });

            return error.Pad;
        }

        for (pads, 0..) |p, i| {
            try checkPlacement(m, i, p);
            try checkFlights(m, i, p);
            try checkWalkOn(m, i, p);

            for (pads[i + 1 ..]) |o| {
                if (o.pos().sub(p.pos()).flatLength() < 20) try fail(m, i, "pads too close together");
            }
        }

        maps_checked += 1;
    }

    try std.testing.expect(maps_checked >= 8);
}

test "bots route over a jump pad when it is shorter" {
    for (std.enums.values(Map)) |m| {
        if (!combat(m)) continue;

        load(m);

        defer world.reset(gpa);

        const bounds = terrain.play - 4;

        nav.prepare(world.pieces, bounds);

        while (!nav.ready()) nav.prepare(world.pieces, bounds);

        for (jumppads.forMap(m), 0..) |p, i| {
            const goal = nav.goalFor(p.landing());
            var field: nav.Field = .{};
            var rounds: usize = 0;

            while (!field.valid and rounds < 64) : (rounds += 1) field.update(goal, 1 << 20);

            if (!field.valid) try fail(m, i, "bot nav finds no route toward the landing or its pad");

            const near = p.pos().sub(p.dir().scale(jumppads.half + 1.5));
            const start: Vec3 = .{ .x = near.x, .y = topAt(near.x, near.z), .z = near.z };

            if (!field.reaches(start)) try fail(m, i, "bot nav cannot reach the pad");

            const way = field.toward(start, 2) orelse return fail(m, i, "bot nav gives no direction near the pad");

            if (way.normalize().dot(p.dir()) < 0.3) try fail(m, i, "bot nav does not head onto the pad");
        }
    }
}
