#!/usr/bin/env python3
"""Run one Ironflare capture offscreen on Linux. Build with zig build -Dheadless -p zig-out.

Examples:
    tools/offscreen.py forest_race grid.png --frame 24
    tools/offscreen.py desert_race jump.mp4 --seconds 4 --start 3.14
    tools/offscreen.py desert street.png --camera=-35,-999,-6,1.41,0.005
"""
import argparse
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from PIL import Image


def reserve():
    info = {line.split(':')[0]: int(line.split()[1])
            for line in Path('/proc/meminfo').read_text().splitlines()}
    return info['MemAvailable'] // 1024, (info['SwapTotal'] - info['SwapFree']) // 1024


def run(binary, env, log):
    available, swap = reserve()
    # Keep headroom for the owner and stop if the driver retains allocations.
    if available < 8192:
        raise SystemExit('Less than 8 GiB of available RAM before capture')
    with log.open('w') as out:
        proc = subprocess.Popen([binary], env=env, cwd=binary.parents[1],
                                stdout=out, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 120
        try:
            while proc.poll() is None:
                free, used = reserve()
                if free < max(4096, available - 6144) or used > swap + 128:
                    raise SystemExit('Capture stopped due to memory pressure')
                if time.monotonic() > deadline:
                    raise SystemExit('Capture timed out')
                time.sleep(.15)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    lines = log.read_text(errors='replace').splitlines()
    renderer = next((line for line in lines if 'Renderer:' in line), '')
    if proc.returncode or not renderer:
        raise SystemExit('\n'.join(lines[-15:]) or f'Capture failed ({proc.returncode})')
    print(renderer)
    if any(sw in renderer.lower() for sw in ('llvmpipe', 'softpipe', 'swrast')):
        raise SystemExit('Software renderer detected')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map')
    parser.add_argument('output', type=Path)
    parser.add_argument('--camera', help='x,y,z,yaw,pitch')
    parser.add_argument('--frame', type=int, default=24)
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--seconds', type=int, default=4)
    parser.add_argument('--tier', type=int, choices=(0, 1, 2), default=2)
    args = parser.parse_args()
    video = args.output.suffix == '.mp4'
    if args.output.suffix not in ('.mp4', '.png') or args.frame < 1:
        parser.error('Use a .png or .mp4 output and a positive frame number')
    if video and (not args.map.endswith('_race') or not 1 <= args.seconds <= 30 or args.start < 0):
        parser.error('Video requires a racing map, a nonnegative start and 1 to 30 seconds')
    binary = Path(__file__).resolve().parents[1] / 'zig-out/bin/ironflare-headless'
    if not binary.is_file():
        parser.error('Build with zig build -Dheadless -p zig-out first')
    tmp = Path(os.environ.get('TMPDIR', Path.home() / 'ssd/tmp'))
    tmp.mkdir(parents=True, exist_ok=True)
    with (tmp / 'ironflare-offscreen.lock').open('a') as lock, \
            tempfile.TemporaryDirectory(dir=tmp, prefix='ironflare-shot-') as directory:
        fcntl.flock(lock, fcntl.LOCK_EX)
        work = Path(directory)
        cfg = work / 'config/ironflare'
        cfg.mkdir(parents=True)
        (cfg / 'settings.ini').write_text(
            'tuning=3\nfullscreen=0\nvsync=0\nmsaa=1\nrender_scale=1\nfov=80\n'
            f'head_bob=0\nshow_fps=0\nhints_seen=255\nmap_detail={args.tier}\n')
        env = {k: v for k, v in os.environ.items()
               if k not in ('DISPLAY', 'WAYLAND_DISPLAY') and not k.startswith('DF_')}
        env.update(TMPDIR=str(tmp), XDG_CONFIG_HOME=str(work / 'config'),
                   XDG_DATA_HOME=str(work / 'data'), XDG_STATE_HOME=str(work / 'state'),
                   XDG_CACHE_HOME=str(work / 'cache'), EGL_PLATFORM='surfaceless',
                   DF_MUTE='1', DF_TEST='1', DF_HIDDEN='1', DF_MAP=args.map,
                   DF_WIN='1920x1080', DF_STEP='0.016666667', DF_NOHUD='1',
                   DF_GOD='1', DF_TEST_SEED='7', DF_BATTLESEED='7', DF_TOD='midday')
        if args.map.endswith('_race'):
            env.update(DF_RACE_CAR='0', DF_NITRO=os.getenv('DF_NITRO', ''))
        if args.camera:
            env.update(DF_CAM=args.camera, DF_HOLDCAM='1', DF_FREECAM='1', DF_LINEUP='')
        if video:
            if not shutil.which('ffmpeg') or shutil.disk_usage(tmp).free < args.seconds * 260_000_000:
                parser.error('Video needs FFmpeg and temporary space for its frames')
            env.update(DF_RECDIR=str(work), DF_RACEREC=f'{args.start},{30 * args.seconds},2')
            if not env['DF_NITRO']:
                env['DF_RACE_AUTO'] = '1'
        else:
            env.update(DF_SHOT=str(work / 'shot.png'), DF_SHOTAT=str(args.frame))
        run(binary, env, work / 'run.log')
        frames = sorted(work.glob('*.png'))
        if len(frames) != (args.seconds * 30 if video else 1):
            raise SystemExit('Missing frames')
        for frame in frames:
            with Image.open(frame) as image:
                if image.size != (1920, 1080):
                    raise SystemExit(f'Unexpected resolution {image.size}')
                image.verify()
        if video:
            subprocess.run(['ffmpeg', '-v', 'error', '-framerate', '30', '-i', str(work / 'r%04d.png'),
                            '-an', '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p',
                            '-crf', '16', '-movflags', '+faststart', str(work / 'shot.mp4')],
                           env=env, check=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / ('shot' + args.output.suffix), args.output)
        print(args.output)


if __name__ == '__main__':
    main()
