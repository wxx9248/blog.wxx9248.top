#!/usr/bin/env python3
"""Diagnose cross-device I/O stalls.

Phases: baseline -> load (a dd command) -> recovery.
Meanwhile: 4K O_DIRECT random-read latency probes on given files (separate
processes), and 1 Hz sampling of per-CPU time, selected IRQ rates and the
hottest threads. Read-only unless the load command writes.

usage: iostall_probe.py BASE_S LOAD_S POST_S 'LOAD_CMD' NAME=PROBEFILE [NAME=PROBEFILE ...]
"""
import mmap
import multiprocessing as mp
import os
import random
import shlex
import subprocess
import sys
import time

HZ = os.sysconf("SC_CLK_TCK")
IRQS = {"62": "mmc0(/)", "121": "xhci(usb)", "177": "rk-crypto", "147": "ahci0", "160": "ahci1"}


def probe(spec, stop_at, q):
    kind, path = spec.split(":", 1)
    out = []
    if kind == "wsync":  # 4K write + fdatasync into a scratch file
        fn = f"{path}/.iostall-probe.{os.getpid()}"
        fd = os.open(fn, os.O_WRONLY | os.O_CREAT, 0o600)
        data = os.urandom(4096)
        i = 0
        while time.time() < stop_at:
            t0 = time.perf_counter()
            os.pwrite(fd, data, (i % 256) * 4096)
            os.fdatasync(fd)
            out.append((time.time(), (time.perf_counter() - t0) * 1000))
            i += 1
            time.sleep(0.1)
        os.close(fd)
        os.unlink(fn)
    else:
        flags = os.O_RDONLY | (os.O_DIRECT if kind == "dread" else 0)
        fd = os.open(path, flags)
        size = os.fstat(fd).st_size
        buf = mmap.mmap(-1, 65536 if kind == "bread" else 4096)
        nblk = size // len(buf) - 1
        while time.time() < stop_at:
            off = random.randrange(nblk) * len(buf)
            if kind == "bread":  # drop this range from page cache, then cold buffered read
                os.posix_fadvise(fd, off, len(buf), os.POSIX_FADV_DONTNEED)
            t0 = time.perf_counter()
            os.preadv(fd, [buf], off)
            out.append((time.time(), (time.perf_counter() - t0) * 1000))
            time.sleep(0.05 if kind == "bread" else 0.02)
    q.put((spec, out))


def cpu_stat():
    r = {}
    for line in open("/proc/stat"):
        if line.startswith("cpu") and line[3].isdigit():
            p = line.split()
            # user nice system idle iowait irq softirq steal
            r[p[0]] = list(map(int, p[1:9]))
    return r


def irq_stat():
    r = {}
    for line in open("/proc/interrupts"):
        p = line.split()
        if p and p[0].rstrip(":") in IRQS:
            r[p[0].rstrip(":")] = [int(x) for x in p[1:9]]
    return r


DISKS = ("mmcblk0", "sda", "sdc", "sdb", "dm-0")


def disk_stat():
    r = {}
    for line in open("/proc/diskstats"):
        p = line.split()
        if p[2] in DISKS:
            r[p[2]] = (int(p[5]), int(p[9]), int(p[11]))  # sectors rd, sectors wr, in-flight
    return r


def mem_stat():
    r = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":")
        if k in ("Dirty", "Writeback", "MemFree", "SwapFree"):
            r[k] = int(v.split()[0]) // 1024
    return r


def threads():
    r = {}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            for tid in os.listdir(f"/proc/{pid}/task"):
                try:
                    s = open(f"/proc/{pid}/task/{tid}/stat").read()
                except OSError:
                    continue
                name = s[s.index("(") + 1 : s.rindex(")")]
                f = s[s.rindex(")") + 2 :].split()
                # f[11]=utime f[12]=stime f[36]=processor
                r[tid] = (name, int(f[11]), int(f[12]), int(f[36]))
        except OSError:
            continue
    return r


def main():
    base_s, load_s, post_s = map(float, sys.argv[1:4])
    load_cmd = sys.argv[4]
    probes = dict(a.split("=", 1) for a in sys.argv[5:])
    total = base_s + load_s + post_s
    t_start = time.time()
    stop_at = t_start + total
    q = mp.Queue()
    procs = [mp.Process(target=probe, args=(p, stop_at, q)) for p in probes.values()]
    for p in procs:
        p.start()

    timeline = []
    load = None
    prev_c, prev_i, prev_t, prev_d = cpu_stat(), irq_stat(), threads(), disk_stat()
    prev_ts = time.time()
    while True:
        time.sleep(1)
        now = time.time()
        el = now - t_start
        if load is None and el >= base_s:
            load = subprocess.Popen(shlex.split(load_cmd), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            load_t0 = now
        if load is not None and load.poll() is None and el >= base_s + load_s:
            load.terminate()
        c, i, t, dk, m = cpu_stat(), irq_stat(), threads(), disk_stat(), mem_stat()
        dt = now - prev_ts
        cpus = {}
        for k in c:
            d = [a - b for a, b in zip(c[k], prev_c[k])]
            tot = sum(d) or 1
            cpus[k] = dict(us=100 * (d[0] + d[1]) / tot, sy=100 * d[2] / tot, irq=100 * d[5] / tot,
                           si=100 * d[6] / tot, wa=100 * d[4] / tot, id=100 * d[3] / tot)
        irqr = {n: [(a - b) / dt for a, b in zip(i[n], prev_i[n])] for n in i}
        hot = []
        for tid, (name, ut, st, cpu) in t.items():
            if tid in prev_t:
                d = (ut + st - prev_t[tid][1] - prev_t[tid][2]) * 100 / HZ / dt
                if d >= 5:
                    hot.append((d, name, tid, cpu))
        hot.sort(reverse=True)
        phase = "base" if el < base_s else ("LOAD" if el < base_s + load_s + 0.5 else "post")
        io = {k: ((dk[k][0] - prev_d[k][0]) / 2048 / dt, (dk[k][1] - prev_d[k][1]) / 2048 / dt, dk[k][2]) for k in dk}
        timeline.append(dict(t=el, phase=phase, cpus=cpus, irq=irqr, hot=hot[:6], io=io, mem=m))
        prev_c, prev_i, prev_t, prev_d, prev_ts = c, i, t, dk, now
        if el >= total:
            break

    err = b""
    if load is not None:
        if load.poll() is None:
            load.terminate()
        err = load.communicate()[1]
    lat = {}
    for _ in procs:
        path, out = q.get()
        lat[path] = out
    for p in procs:
        p.join()

    # ---- report ----
    print(f"load cmd: {load_cmd}\nload stderr: {err.decode(errors='replace').strip()[-300:]}\n")
    print("per-second timeline (CPU0 / busiest-other-CPU breakdown, IRQ/s, hottest threads)")
    for row in timeline:
        c0 = row["cpus"]["cpu0"]
        other = max((k for k in row["cpus"] if k != "cpu0"), key=lambda k: 100 - row["cpus"][k]["id"])
        co = row["cpus"][other]
        irq = " ".join(f"{IRQS[n].split('(')[0]}={sum(v):.0f}" for n, v in row["irq"].items() if sum(v) > 50)
        hot = ", ".join(f"{n}[cpu{c}]{d:.0f}%" for d, n, _, c in row["hot"][:4])
        io = " ".join(f"{k}:{r:.0f}r/{w:.0f}w" for k, (r, w, _) in row["io"].items() if r + w >= 1)
        mm = row["mem"]
        print(f"{row['t']:5.1f}s {row['phase']} | cpu0 sy={c0['sy']:3.0f} irq={c0['irq']:3.0f} idle={c0['id']:3.0f} "
              f"| {other} busy={100-co['id']:3.0f} | dirty={mm['Dirty']}M wb={mm['Writeback']}M free={mm['MemFree']}M | MB/s {io} | {irq} | {hot}")

    print("\nper-CPU IRQ distribution during LOAD (avg/s)")
    lrows = [r for r in timeline if r["phase"] == "LOAD"]
    for n in IRQS:
        if lrows and n in lrows[0]["irq"]:
            avg = [sum(r["irq"][n][k] for r in lrows) / len(lrows) for k in range(8)]
            if sum(avg) > 1:
                print(f"  {IRQS[n]:12s} " + " ".join(f"cpu{k}={v:8.0f}" for k, v in enumerate(avg)))

    print("\nprobe latency (ms) per phase  [dread=4K O_DIRECT read, bread=64K cold buffered read, wsync=4K write+fdatasync]")
    load_end = base_s + load_s
    for name, path in probes.items():
        out = lat[path]
        for ph, lo, hi in (("base", 0, base_s), ("LOAD", base_s + 2, load_end), ("post", load_end + 1, total)):
            xs = sorted(l for ts, l in out if lo <= ts - t_start < hi)
            if not xs:
                continue
            pct = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]
            print(f"  {name:10s} {ph}: n={len(xs):4d} p50={pct(.5):7.2f} p90={pct(.9):7.2f} p99={pct(.99):8.2f} max={xs[-1]:8.2f}")


if __name__ == "__main__":
    main()
