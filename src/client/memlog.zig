const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");

const has_mallinfo = builtin.os.tag == .linux;

const Info = extern struct { arena: c_int, ordblks: c_int, smblks: c_int, hblks: c_int, hblkhd: c_int, usmblks: c_int, fsmblks: c_int, uordblks: c_int, fordblks: c_int, keepcost: c_int };

extern fn mallinfo() Info;

pub fn at(tag: []const u8) void {
    if (comptime !has_mallinfo) return;

    const i = mallinfo();
    var buf: [160]u8 = undefined;
    const line = std.fmt.bufPrintSentinel(&buf, "MEM {s} used {d} free {d} mmap {d}", .{ tag, i.uordblks >> 10, i.fordblks >> 10, i.hblkhd >> 10 }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", line.ptr);
}
