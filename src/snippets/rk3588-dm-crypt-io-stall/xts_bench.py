#!/usr/bin/env python3
"""Benchmark specific kernel xts(aes) drivers via AF_ALG.
Pinned to one A76 core. Python per-call overhead (~4us) caps the small-size numbers."""
import os
import socket
import time

os.sched_setaffinity(0, {4})
print("ops on cpu4 (A76); AES-256-XTS (64-byte key), 1.5 s per cell")
print(f"{'driver':14s} {'req size':>8s} {'MB/s':>9s} {'req/s':>9s}")
for drv in ("xts-aes-ce", "xts-aes-rk2"):
    s = socket.socket(socket.AF_ALG, socket.SOCK_SEQPACKET, 0)
    s.bind(("skcipher", drv))
    s.setsockopt(socket.SOL_ALG, socket.ALG_SET_KEY, os.urandom(64))
    op, _ = s.accept()
    for size in (512, 4096, 65536):
        buf, iv = os.urandom(size), os.urandom(16)
        n = 0
        t0 = time.perf_counter()
        while (el := time.perf_counter() - t0) < 1.5:
            op.sendmsg_afalg([buf], op=socket.ALG_OP_DECRYPT, iv=iv)
            op.recv(size)
            n += 1
        print(f"{drv:14s} {size:8d} {n * size / el / 1e6:9.1f} {n / el:9.0f}")
    op.close()
    s.close()
