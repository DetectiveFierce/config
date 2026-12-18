#!/usr/bin/env python3
"""Aggressive fan curve for the GMKtec NucBox K3 Pro (ITE IT5570 EC).

The EC drives the CPU fan through PWM duty register DCR1 (EC address 0x1803,
cycle 0xFF) and slews it back toward its own target by ~5/255 per second.
This daemon rewrites DCR1 every TICK seconds with max(EC value, our curve),
so it only ever *raises* the fan. If it stops, the EC takes back over by itself.
"""
import os, sys, time, glob, signal

TICK = 0.5
# (CPU package temp in C, duty %). Linear between points; below the first point
# we leave the EC alone.
CURVE = [(55, 50), (65, 62), (72, 72), (80, 80), (85, 85)]
MAX_DUTY = 85          # hard cap in %, for noise
RAMP_DOWN = 2          # max duty drop per tick (out of 255), avoids pulsing
STATUS = '/run/k3-fan.status'

# Load-based turbo. Load is averaged over TURBO_WINDOW seconds so brief spikes
# (launching a command, UI redraws) don't trigger it.
NO_TURBO = '/sys/devices/system/cpu/intel_pstate/no_turbo'
TURBO_WINDOW = 2       # seconds of history the load is averaged over
TURBO_ON_CORE = 90     # turn on: any single core this busy (single-threaded work)...
TURBO_ON_TOTAL = 40    # ...or the whole CPU this busy
TURBO_KEEP_CORE = 50   # once on, any core above this still counts as busy
TURBO_KEEP_TOTAL = 15  # ...as does total load above this
TURBO_OFF_AFTER = 10   # seconds of near-idle before turbo goes off

BASE = 0x4E
DCR1, TACH_L, TACH_H = 0x1803, 0x1845, 0x1846
fd = os.open('/dev/port', os.O_RDWR)
def outb(p, v): os.pwrite(fd, bytes([v]), p)
def inb(p): return os.pread(fd, 1, p)[0]
def sio_w(r, v): outb(BASE, r); outb(BASE + 1, v)
def sio_r(r): outb(BASE, r); return inb(BASE + 1)
def d2_w(r, v): sio_w(0x2E, r); sio_w(0x2F, v)
def d2_r(r): sio_w(0x2E, r); return sio_r(0x2F)
def addr(a): d2_w(0x11, a >> 8); d2_w(0x10, a & 0xFF)
def ec_r(a): addr(a); return d2_r(0x12)
def ec_w(a, v): addr(a); d2_w(0x12, v)

def coretemp_path():
    for h in glob.glob('/sys/class/hwmon/hwmon*'):
        if open(f'{h}/name').read().strip() == 'coretemp':
            return f'{h}/temp1_input'
    sys.exit('coretemp hwmon not found')

def curve_duty(t):
    if t < CURVE[0][0]:
        return 0
    for (t0, d0), (t1, d1) in zip(CURVE, CURVE[1:]):
        if t < t1:
            return round(255 * min(MAX_DUTY, d0 + (d1 - d0) * (t - t0) / (t1 - t0)) / 100)
    return round(255 * MAX_DUTY / 100)

def cpu_times():
    """Per-core (busy, total) jiffies from /proc/stat; index 0 is the aggregate."""
    out = []
    for line in open('/proc/stat'):
        if not line.startswith('cpu'):
            break
        v = list(map(int, line.split()[1:]))
        idle = v[3] + v[4]                  # idle + iowait
        total = sum(v[:8])                  # exclude guest (already counted in user)
        out.append((total - idle, total))
    return out

def busy_pct(prev, now):
    return [100 * (b1 - b0) / max(1, t1 - t0) for (b0, t0), (b1, t1) in zip(prev, now)]

def set_turbo(on):
    with open(NO_TURBO, 'w') as f:
        f.write('0' if on else '1')

def main():
    if [ec_r(0x2000), ec_r(0x2001)] != [0x55, 0x70]:
        sys.exit('IT5570 EC not found via I2EC; refusing to write')
    tpath = coretemp_path()
    running = True
    def stop(*_):
        nonlocal running; running = False
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    turbo = True
    set_turbo(True)
    idle_since = time.monotonic()
    window = [cpu_times()]                  # snapshots covering the last TURBO_WINDOW seconds
    held = 0
    hist = []
    while running:
        t = int(open(tpath).read()) / 1000
        hist = (hist + [t])[-6:]            # use the 3 s peak, so spikes don't pulse the fan
        want = curve_duty(max(hist))
        held = max(want, held - RAMP_DOWN)
        cur = ec_r(DCR1)
        if held > cur:
            ec_w(DCR1, held)
        now = cpu_times()
        window = (window + [now])[-(round(TURBO_WINDOW / TICK) + 1):]
        busy = busy_pct(window[0], now)
        total, peak = busy[0], max(busy[1:])
        mono = time.monotonic()
        if not turbo and (total >= TURBO_ON_TOTAL or peak >= TURBO_ON_CORE):
            set_turbo(True); turbo = True
            idle_since = mono
        elif turbo and (total >= TURBO_KEEP_TOTAL or peak >= TURBO_KEEP_CORE):
            idle_since = mono
        elif turbo and mono - idle_since >= TURBO_OFF_AFTER:
            set_turbo(False); turbo = False
        tach = ec_r(TACH_H) << 8 | ec_r(TACH_L)
        try:
            with open(STATUS, 'w') as f:
                f.write(f'temp={t:.0f}C ec_duty={cur * 100 // 255}% '
                        f'our_duty={held * 100 // 255}% tach_period={tach} '
                        f'turbo={"on" if turbo else "off"} load={total:.0f}% peak_core={peak:.0f}%\n')
        except OSError:
            pass
        time.sleep(TICK)
    set_turbo(True)                         # leave the CPU in its default state on exit

if __name__ == '__main__':
    main()
