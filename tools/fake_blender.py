"""Stands in for Blender: slow, one at a time, and not always well behaved. Do not change this file.

    python tools/fake_blender.py --size-us 7 --out ring.stl

Exit codes: 0 = done, 1 = the build failed, 2 = wrong input, 3 = another Blender is already running.
"""
import argparse
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def only_one():
    handle = open(HERE / ".blender_lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.stderr.write("Another Blender is already running.\n")
        sys.exit(3)
    return handle


def band(inner, thick=1.7, width=2.4, n=96):
    """The triangles of a plain band."""
    r, big, h = inner / 2, inner / 2 + thick, width / 2
    p = lambda rad, k, z: (rad * math.cos(2 * math.pi * k / n), rad * math.sin(2 * math.pi * k / n), z)
    for k in range(n):
        corners = [(r, -h), (big, -h), (big, h), (r, h)]
        for (r1, z1), (r2, z2) in zip(corners, corners[1:] + corners[:1]):
            a, b, c, d = p(r1, k, z1), p(r2, k, z2), p(r2, k + 1, z2), p(r1, k + 1, z1)
            yield a, c, b
            yield a, d, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size-us", type=float, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if not 3 <= a.size_us <= 13:
        sys.stderr.write("Ring size must be US 3 to 13.\n")
        sys.exit(2)
    lock = only_one()
    with open(a.out, "w") as f:
        f.write("solid ring\n")
        f.flush()
        if a.size_us == 13:
            time.sleep(3600)
        time.sleep(2)
        if a.size_us == 3:
            sys.stderr.write("The stone does not fit on a ring this small.\n")
            sys.exit(1)
        for tri in band(11.63 + 0.8128 * a.size_us):
            f.write("facet normal 0 0 0\nouter loop\n")
            for v in tri:
                f.write("vertex %.5f %.5f %.5f\n" % v)
            f.write("endloop\nendfacet\n")
        f.write("endsolid ring\n")
    lock.close()
    print("saved", a.out)


if __name__ == "__main__":
    main()
