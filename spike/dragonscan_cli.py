"""Looks for the dragons' live positions (research; app/dragonscan.py holds what the app uses):

  dragonscan_cli.py scan [seconds]     two passes `seconds` apart; prints the copies that moved along a rail
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from dragonscan import rails, scan, read3, near_rail, NEAR     # noqa: E402

if __name__ == '__main__':
    import memprobe as mp
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 3
    proc = mp.Proc(mp.find_pid())
    for name, (closed, line) in rails().items():
        if not closed or 'Inter' in name:
            continue
        t0 = time.time()
        hits = scan(proc, line)
        first = {a: read3(proc, a) for a in hits}
        time.sleep(secs)
        moved = []
        for a, p in first.items():
            q = read3(proc, a)
            if p is None or q is None:
                continue
            d = float(np.linalg.norm(q - p))
            if 1.0 < d < 100 * secs and near_rail(q[None], line)[0] < NEAR:
                moved.append((a, p, q, d))
        print(f'{name}: {len(hits)} near the rail, {len(moved)} moved along it ({time.time() - t0:.0f}s)', flush=True)
        for a, p, q, d in moved[:12]:
            print(f'   {a:#x}  {np.round(p, 1)} -> {np.round(q, 1)}  {d:.1f}')
