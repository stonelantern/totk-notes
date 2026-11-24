"""Looks for the dragons' live positions in the running game: float triples in writable memory that lie on a
dragon's rail (Banc/MainField/DeepHole/Set_DragonRail_Static) and move along it.

The scan itself is spike/dragonscan_cli.py.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t      # noqa: E402

RAIL_FILE = 'Banc/MainField/DeepHole/Set_DragonRail_Static.bcett.byml.zs'
NEAR = 60.0


def rails(romfs=None):
    """{rail name: (closed, [[x, y, z], ...] sampled along its Bezier segments)}."""
    d = t.byml((romfs or t.RomFS()).read(RAIL_FILE))
    out = {}
    for rl in d['Rails']:
        pts = rl['Points']
        closed = rl.get('IsClosed', False)
        line = []
        n = len(pts)
        for i in range(n if closed else n - 1):
            a, b = pts[i], pts[(i + 1) % n]
            p0, p3 = np.array(a['Translate']), np.array(b['Translate'])
            p1 = np.array(a.get('Control1', a['Translate']))
            p2 = np.array(b.get('Control0', b['Translate']))
            for s in np.linspace(0, 1, 24, endpoint=False):
                line.append(((1 - s) ** 3) * p0 + 3 * ((1 - s) ** 2) * s * p1 + 3 * (1 - s) * s * s * p2 + s ** 3 * p3)
        if not closed:
            line.append(np.array(pts[-1]['Translate']))
        out[rl['Dynamic']['UniqueName']] = (closed, np.array(line, np.float32))
    return out


def near_rail(xyz, line, reach=NEAR):
    """Distance from each point (N x 3) to the nearest sample of the rail."""
    best = np.full(len(xyz), np.inf, np.float32)
    for k in range(0, len(line), 64):
        seg = line[k:k + 64]
        d = np.sqrt(((xyz[:, None, :] - seg[None, :, :]) ** 2).sum(-1)).min(1)
        best = np.minimum(best, d)
    return best


def scan(proc, line):
    """Addresses of float triples within NEAR of the rail (x, y, z consecutive)."""
    lo, hi = line.min(0) - NEAR, line.max(0) + NEAR
    hits = []
    for base, size, _ in proc.regions():
        for off in range(0, size, 1 << 24):
            chunk = proc.read(base + off, min(1 << 24, size - off))
            if not chunk or len(chunk) < 12:
                continue
            f = np.frombuffer(chunk[:len(chunk) // 4 * 4], np.float32)
            with np.errstate(invalid='ignore'):
                ok = (f[:-2] > lo[0]) & (f[:-2] < hi[0]) & (f[1:-1] > lo[1]) & (f[1:-1] < hi[1]) \
                    & (f[2:] > lo[2]) & (f[2:] < hi[2])
            idx = np.nonzero(ok)[0]
            if not len(idx):
                continue
            xyz = np.stack([f[idx], f[idx + 1], f[idx + 2]], 1)
            # Whole-number triples (placements, grid data) are not a flying dragon.
            moving = np.any(xyz != np.round(xyz), 1)
            idx, xyz = idx[moving], xyz[moving]
            keep = near_rail(xyz, line) < NEAR
            hits += [base + off + 4 * int(i) for i in idx[keep]]
    return hits


def read3(proc, a):
    b = proc.read(a, 12)
    return np.frombuffer(b, np.float32) if b and len(b) == 12 else None
