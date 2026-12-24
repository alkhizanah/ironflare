const std = @import("std");

const gpa = std.heap.c_allocator;
const plain = "#version 330";
const exact = "#version 300 es\nprecision highp float;\nprecision highp sampler2D;";
const quick = "#version 300 es\nprecision mediump float;\nprecision mediump sampler2D;";

const Kind = enum { whole, quick, sharp };
const Made = struct { vertex: ?[*]const u8, source: [*]const u8, kind: Kind, text: [:0]const u8 };
const Uniform = struct { kind: []const u8, name: []const u8, precision: []const u8 };

const wider = [_][2][]const u8{
    .{ "in vec3 worldPos;", "in highp vec3 worldPos;" },
    .{ "uniform vec3 viewPos;", "uniform highp vec3 viewPos;" },
    .{ "uniform vec3 groundXf;", "uniform highp vec3 groundXf;" },
    .{ "uniform float time;", "uniform highp float time;" },
    .{ "    vec2 guv = ", "    highp vec2 guv = " },
    .{ "    vec2 duv = ", "    highp vec2 duv = " },
};

var made: std.ArrayList(Made) = .empty;

pub fn vertex(source: [:0]const u8) [:0]const u8 {
    if (find(null, source, .whole)) |text| return text;

    const text = std.mem.concatWithSentinel(gpa, u8, &.{ exact, source[plain.len..] }, 0) catch return source;

    keep(null, source, .whole, text);

    return text;
}

pub fn fragment(vs: [:0]const u8, fs: [:0]const u8, fast: bool) [:0]const u8 {
    const kind: Kind = if (fast) .quick else .sharp;

    if (find(vs.ptr, fs, kind)) |text| return text;

    const text = convert(vs, fs, if (fast) quick else exact) catch return fs;

    keep(vs.ptr, fs, kind, text);

    return text;
}

fn find(vs: ?[*]const u8, source: [:0]const u8, kind: Kind) ?[:0]const u8 {
    for (made.items) |m| {
        if (m.source == source.ptr and m.vertex == vs and m.kind == kind) return m.text;
    }

    return null;
}

fn keep(vs: ?[*]const u8, source: [:0]const u8, kind: Kind, text: [:0]const u8) void {
    made.append(gpa, .{ .vertex = vs, .source = source.ptr, .kind = kind, .text = text }) catch {};
}

fn convert(vs: []const u8, fs: []const u8, head: []const u8) ![:0]const u8 {
    var buf: [128]Uniform = undefined;
    const uniforms = try shared(vs, &buf);
    var body: std.ArrayList(u8) = .empty;

    defer body.deinit(gpa);

    const lead = "uniform ";
    const source = fs[plain.len..];
    var at: usize = 0;

    while (std.mem.indexOfPos(u8, source, at, lead)) |i| {
        const after = i + lead.len;

        try body.appendSlice(gpa, source[at..after]);
        at = after;

        for (uniforms) |u| {
            if (!declares(source[after..], u)) continue;

            try body.appendSlice(gpa, u.precision);
            try body.append(gpa, ' ');

            break;
        }
    }

    try body.appendSlice(gpa, source[at..]);

    for (wider) |pair| {
        const next = try std.mem.replaceOwned(u8, gpa, body.items, pair[0], pair[1]);

        body.deinit(gpa);
        body = .fromOwnedSlice(next);
    }

    return std.mem.concatWithSentinel(gpa, u8, &.{ head, body.items }, 0);
}

fn declares(text: []const u8, u: Uniform) bool {
    const size = u.kind.len + u.name.len + 2;

    return text.len >= size and text[u.kind.len] == ' ' and text[size - 1] == ';' and
        std.mem.startsWith(u8, text, u.kind) and std.mem.eql(u8, text[u.kind.len + 1 .. size - 1], u.name);
}

fn shared(vs: []const u8, buf: []Uniform) ![]Uniform {
    var count: usize = 0;
    var lines = std.mem.tokenizeScalar(u8, vs, '\n');

    while (lines.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \t");

        if (!std.mem.startsWith(u8, line, "uniform ") or !std.mem.endsWith(u8, line, ";")) continue;

        var words = std.mem.tokenizeScalar(u8, line[0 .. line.len - 1], ' ');

        _ = words.next();

        var kind = words.next() orelse continue;
        var precision: []const u8 = "highp";

        if (std.mem.eql(u8, kind, "highp") or std.mem.eql(u8, kind, "mediump") or std.mem.eql(u8, kind, "lowp")) {
            precision = kind;
            kind = words.next() orelse continue;
        }

        const name = words.next() orelse continue;

        if (std.mem.startsWith(u8, kind, "sampler")) continue;
        if (count == buf.len) return error.TooManyUniforms;

        buf[count] = .{ .kind = kind, .name = name, .precision = precision };
        count += 1;
    }

    return buf[0..count];
}
