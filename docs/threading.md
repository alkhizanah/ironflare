# Threads

The game runs on one main thread that owns the OpenGL context. Only that thread may call raylib or GL. A small pool of worker threads helps it with pure CPU work inside a frame: it hands them a list of independent tasks, works on the list too, and waits until every task is done before it goes on. Nothing runs in the background between those points, so the frame reads top to bottom exactly as before.

## The pool (`src/client/jobs.zig`)

- `jobs.start(n)` runs once in `main.zig` with `n = min(cores - 1, 4)` and starts that many workers. The A21s has 8 cores, so 4 workers plus the main thread.
- `jobs.each(count, context, task)` calls `task(context, i)` for every `i` in `0..count`, spread over the main thread and the workers, and returns when all calls are finished.
- Workers sleep on a futex between calls. They take tasks one at a time from a shared ticket (round, count, next index packed into one 64-bit atomic), so a slow task does not hold the others back.
- The main thread works through the tasks too and only waits for tasks, never for a worker: a worker that wakes up late finds the round over (its round number no longer matches) and goes back to sleep without touching anything.
- With threads off, `each` is a plain `for` loop on the main thread. Every caller works the same either way.

That is the whole API. There are no locks, queues or futures to learn.

### Rules for a task

1. A task only reads shared data, and writes only to output that belongs to its own index `i`: `bot_clear[i]`, `poses[n]`, the slice of a per-kind array that starts at `first_id[kind]`.
2. A task never calls raylib drawing, GL, or anything that allocates through a shared allocator in the frame.
3. Whatever needs order (draw calls, random numbers, spawning tracers, applying damage) happens on the main thread after `each` returns, in index order. The results are the same as with threads off, bit for bit.

If you are unsure whether something is safe inside a task, leave it on the main thread.

## What runs in parallel

| Where | Task (one per) | Reads | Writes (owned by the task) |
|---|---|---|---|
| `propart.pickCells` | prop kind | cells, frustum, PVS | `chosen[kind]`, the kind's occluder list |
| `occlude.flush` | band of rows in the occlusion buffer | occluders pushed this frame | the depth rows of that band |
| `propart.pickInstances` | prop kind | spheres, occlusion buffer, baked visibility | the kind's pick list and level counts |
| `soldier.draw` | visible soldier | animation clips, the soldier's gait | `poses[n]` (joints and bone matrices for that soldier) |
| `Game.simulate` (`stepBot`) | bot | world pieces through `shared.grid` | that bot's `prev` and `body` |
| `Game.updateBots` (`lookBot`) | bot | world pieces, the player position | `bot_clear[i]` (line of sight) |

After each call the main thread does the ordered part: queueing occluders in kind order, copying picks into the instance buffer, uploading it and drawing; drawing each soldier with its own bone matrices; the rest of the bot logic with `bot_clear` in place of the ray it used to cast.

## Where the main thread runs (Android)

On Android the main thread is pinned to one group of cores with `sched_setaffinity` (`jobs.pin`, called from `pinMain` in `main.zig`).

- `jobs.fastCores()` reads `/sys/devices/system/cpu/cpuN/cpufreq/cpuinfo_max_freq` and `related_cpus` and picks the first frequency domain with the highest maximum clock. On a phone with big and little cores that is the big cluster. When the clusters tie, as on the A21s (two clusters of four Cortex-A55 at 2.0 GHz), it is the first one, cpu0-3.
- Why: the A21s runs the `ondemand` governor with a 95% load threshold per cluster. The main thread is busy about 70% of a frame (it waits in swap), so whatever cluster it lands on slowly drops to 0.25 to 1.7 GHz. cpu0-3 carry the system's own work and stay at 2.0 GHz. Pinned there, the main thread runs at full clock: Suburb went from 57.5 to 59.9 fps and its full match from 50.5 to 57.
- Workers are started before the pin, so they are not pinned; the scheduler places them.
- Override: `adb shell setprop debug.df.pin <hex mask>` (`f` = cpu0-3, `f0` = cpu4-7, `ffff` = no pin, `0` = automatic). Reread every 2 seconds.

## Shared code

`src/shared/grid.zig` keeps its query scratch (`stamp`, `out`, `query_id`) per thread (`threadlocal`), so `movement.step` and `movement.raycast` can run on several threads at once. The grid itself is built lazily, so call `shared.grid.prepare(pieces)` on the main thread before a parallel section that queries it. The server is single threaded and behaves as before; `zig build test-net` covers it.

## Turning it off

- Build without workers: `zig build -Dthreads=false` (works with `-Dandroid` and Windows too).
- At runtime on Android: `adb shell setprop debug.df.threads 0` (back on with `1`). The game rereads it every 2 seconds, so you can compare both in one session. The `frame fps ...` logcat line ends with `threads N`.
- At runtime on desktop: `DF_THREADS=0 ./ironflare`.
- The main-thread pin is separate and stays on with threads off; turn it off with `setprop debug.df.pin ffff`.
- The benchmark respects `debug.df.scale` when it is set, which is how to check whether a map is GPU bound (lower scale, higher fps).

## Adding a new parallel task

1. Measure first (`simpleperf`, see the ironflare-performance skill). Only pure CPU loops over many independent items are worth it. GL driver time can not move to another thread.
2. Give every item an output slot of its own, sized before the call.
3. Write `fn task(context: *const Something, i: usize) void` and call `jobs.each(count, &context, task)`.
4. Apply the results on the main thread in index order.
5. Check the result is identical with `debug.df.threads 0`.
