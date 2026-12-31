const std = @import("std");
const rl = @import("raylib");
const Vec3 = @import("shared").math.Vec3;
const audio = @import("audio.zig");
const settings = @import("settings.zig");
const soundrec = @import("soundrec.zig");
const Id = @import("courtstyle.zig").Id;

const Cue = enum { hit, land };
const rate = 48000;
const hits = 5;
const lands = 3;
const Voice = struct {
    stream: rl.AudioStream,
    remaining: []const u8 = &.{},
    done: std.atomic.Value(bool) = .init(false),
    active: bool = false,
    at: Vec3 = .{},
    gain: f32 = 0,
    level: f32 = -1,
    pan: f32 = 0,

    fn stop(v: *Voice) void {
        if (!v.active) return;
        rl.StopAudioStream(v.stream);
        v.active = false;
    }

    fn spatial(v: *Voice) void {
        const to = v.at.sub(eye);
        const d = to.length();
        const level = settings.volume(.sfx) * v.gain / (1 + d * d / (22 * 22));
        const pan = 0.74 * to.dot(right) / @max(1, d);

        if (@abs(level - v.level) > 0.002 or (level == 0 and v.level != 0)) {
            v.level = level;
            rl.SetAudioStreamVolume(v.stream, level);
        }
        if (@abs(pan - v.pan) > 0.005) {
            v.pan = pan;
            rl.SetAudioStreamPan(v.stream, pan);
        }
    }

    fn read(v: *Voice, dst: []u8) void {
        const n = @min(dst.len, v.remaining.len);
        @memcpy(dst[0..n], v.remaining[0..n]);
        @memset(dst[n..], 0);
        v.remaining = v.remaining[n..];
        if (v.remaining.len == 0) v.done.store(true, .release);
    }
};

const clips = blk: {
    var set: [std.enums.values(Id).len][2][]const u8 = undefined;
    for (std.enums.values(Id), &set) |id, *pair| {
        for (std.enums.values(Cue), pair) |cue, *clip| {
            const wav = @embedFile("courtdata/sfx/" ++ @tagName(id) ++ "_" ++ @tagName(cue) ++ ".wav");
            if (!std.mem.eql(u8, wav[0..4], "RIFF") or !std.mem.eql(u8, wav[8..16], "WAVEfmt ") or
                std.mem.readInt(u16, wav[20..22], .little) != 1 or std.mem.readInt(u16, wav[22..24], .little) != 1 or
                std.mem.readInt(u32, wav[24..28], .little) != rate or std.mem.readInt(u16, wav[34..36], .little) != 16 or
                !std.mem.eql(u8, wav[36..40], "data") or std.mem.readInt(u32, wav[40..44], .little) != wav.len - 44)
                @compileError("Badminton cues must be canonical 48 kHz mono PCM16 WAVs");
            clip.* = wav[44..];
        }
    }
    break :blk set;
};

var voices: [hits + lands]Voice = undefined;
var loaded: usize = 0;
var next = [2]usize{ 0, 0 };
var eye: Vec3 = .{};
var right: Vec3 = .{ .x = 1 };

fn feed(comptime index: usize) rl.AudioCallback {
    return struct {
        fn fill(buffer: ?*anyopaque, frames: c_uint) callconv(.c) void {
            const dst: [*]u8 = @ptrCast(buffer orelse return);
            voices[index].read(dst[0 .. frames * 2]);
        }
    }.fill;
}

pub fn active() bool {
    return loaded == voices.len;
}

pub fn init() void {
    if (active() or !audio.waitForDevice()) return;
    for (clips) |pair| for (pair) |pcm| {
        const data: [*]const volatile u8 = pcm.ptr;
        var i: usize = 0;
        while (i < pcm.len) : (i += 4096) _ = data[i];
        _ = data[pcm.len - 1];
    };
    inline for (&voices, 0..) |*voice, i| {
        const stream = rl.LoadAudioStream(rate, 16, 1);
        if (!rl.IsAudioStreamValid(stream)) {
            deinit();
            return;
        }
        voice.* = .{ .stream = stream };
        rl.SetAudioStreamCallback(stream, feed(i));
        loaded += 1;
    }
}

pub fn deinit() void {
    for (voices[0..loaded]) |*v| rl.UnloadAudioStream(v.stream);
    loaded = 0;
    next = .{ 0, 0 };
}

pub fn reset() void {
    for (voices[0..loaded]) |*v| v.stop();
    next = .{ 0, 0 };
}

pub fn hold(on: bool) void {
    for (voices[0..loaded]) |*v| {
        if (!v.active) continue;
        if (on) rl.PauseAudioStream(v.stream) else rl.ResumeAudioStream(v.stream);
    }
}

pub fn update(pos: Vec3, ear: Vec3) void {
    if (!active()) return;
    eye = pos;
    right = ear;
    for (&voices) |*v| {
        if (!v.active) continue;
        if (v.done.load(.acquire)) v.stop() else v.spatial();
    }
}

fn play(at: Vec3, id: Id, cue: Cue) void {
    if (!active()) return;
    const slot = &next[@backingInt(cue)];
    const v = &voices[slot.* + if (cue == .land) @as(usize, hits) else 0];
    slot.* = (slot.* + 1) % @as(usize, if (cue == .land) lands else hits);
    v.stop();
    v.at = at;
    v.gain = if (cue == .land) 1.12 else 0.93;
    v.spatial();
    v.remaining = clips[@backingInt(id)][@backingInt(cue)];
    v.done.store(false, .release);
    v.active = true;
    rl.PlayAudioStream(v.stream);
    if (soundrec.on) std.debug.print("VOICE t={d:.3} {s}_{s} vol={d:.3} pan={d:.2}\n", .{ soundrec.now(), @tagName(id), @tagName(cue), v.level, v.pan });
}

pub fn hit(at: Vec3, id: Id) void {
    play(at, id, .hit);
}

pub fn land(at: Vec3, id: Id) void {
    play(at, id, .land);
}

test "court cues retain PCM samples, zero-fill partial buffers and end once" {
    for (clips) |pair| for (pair) |pcm| {
        try std.testing.expect(pcm.len > 2 * rate);
        var voice = Voice{ .stream = undefined, .remaining = pcm };
        var buffer: [1024]u8 = undefined;
        var offset: usize = 0;
        while (!voice.done.load(.acquire)) {
            voice.read(&buffer);
            const n = @min(buffer.len, pcm.len - offset);
            try std.testing.expectEqualSlices(u8, pcm[offset..][0..n], buffer[0..n]);
            try std.testing.expect(std.mem.allEqual(u8, buffer[n..], 0));
            offset += n;
        }
        try std.testing.expectEqual(pcm.len, offset);
        voice.read(&buffer);
        try std.testing.expect(std.mem.allEqual(u8, &buffer, 0));
    };
}
