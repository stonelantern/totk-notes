"""Catches the table the game hands its Depths map mask shader, in the running game's memory.

The mask of the Depths map (which part shows) is drawn by a shader from a table of 100 entries (x, y, rate, weight),
x and y a lightroot's place in thousands of units. The table is in memory only while the mask is drawn: when a save
is loaded and when a lightroot is lit. So this scans the game's memory again and again (a pass takes about 5 seconds)
for at least MIN rows, 16 bytes apart, that each hold some lightroot's place, and at every hit saves 4 MiB round it
(1 before, 3 after: the 80 tiles' tables lie one after the other, 208 rows each, row 200 the tile's offset, row 201
(0.1, K, 1.25, 0)) to OUT/big_<address>_<seconds>.bin, again whenever what is there has changed.

  maskwatch.py OUT SECONDS [MIN]     start it, then load a save or light a lightroot in the game

How the dumps were read (2026-11-10) and what they showed is in web/mapgl.js (the Depths' reveal).
On 2026-11-11 the table was built only when a save loaded (not on lighting) and this scan missed it: run
spike/maskfast.py beside it.
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import json
import os
import sys
import time

import numpy as np

import memprobe as mp

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    out, seconds = sys.argv[1], float(sys.argv[2])
    least = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    os.makedirs(out, exist_ok=True)
    ms = json.load(open(os.path.join(HERE, '..', 'cache', 'markers.json'), encoding='utf8'))['markers']
    lr = np.array([[m['pos'][0] / 1000, m['pos'][2] / 1000] for m in ms if m['type'] == 'lightroot'], np.float32)
    xs = np.sort(lr[:, 0])
    p = mp.Proc(mp.pid_of('totk.exe'))
    hot, last, count, lastd = [], {}, [0], [0.0]
    t0 = time.time()

    def dumphot():
        """Saves the surroundings of every place the table was seen at, each time they have changed, for as long as
        the table's first rows are still there (at most 40 files)."""
        for h, addr, sig in hot:
            if p.read(addr, 32) != sig or count[0] > 40:
                continue
            d = b''.join(p.read(a0, 65536) or bytes(65536) for a0 in range(h - 0x100000, h + 0x300000, 65536))
            k = hash(d)
            if last.get(h) != k:
                last[h] = k
                count[0] += 1
                open(os.path.join(out, f'big_{h:x}_{time.time() - t0:06.1f}.bin'), 'wb').write(d)
                print(f'{time.time() - t0:7.1f}s saved {h:#x}', flush=True)

    n = 0
    while time.time() - t0 < seconds:
        n += 1
        ts = time.time()
        total = 0
        dumphot()
        for base, size, _ in p.regions():
            if size > 1 << 30:
                continue
            for off in range(0, size, 1 << 25):
                b = p.read(base + off, min(1 << 25, size - off))
                if time.time() - lastd[0] > 1:
                    lastd[0] = time.time()
                    dumphot()
                if not b:
                    continue
                total += len(b)
                a = np.frombuffer(b[:len(b) // 16 * 16], np.float32).reshape(-1, 4)
                x, y = a[:, 0], a[:, 1]
                with np.errstate(all='ignore'):
                    # x near some lightroot's x (binary search), then y near that lightroot's z
                    k = np.clip(np.searchsorted(xs, x), 1, len(xs) - 1)
                    near = (np.abs(xs[k] - x) < 3e-4) | (np.abs(xs[k - 1] - x) < 3e-4)
                    cand = np.nonzero(near)[0]
                    if len(cand) < least:
                        continue
                    ok = np.zeros(len(a), bool)
                    for i in cand:
                        d = np.abs(lr[:, 0] - x[i]) < 3e-4
                        if d.any() and (np.abs(lr[d, 1] - y[i]) < 3e-4).any():
                            ok[i] = True
                idx = np.nonzero(ok)[0]
                run = 1
                for j in range(1, len(idx)):
                    run = run + 1 if idx[j] == idx[j - 1] + 1 else 1
                    if run == least:
                        addr = base + off + int(idx[j] - least + 1) * 16
                        ent = (addr & ~0xFFFFF, addr, bytes(b[addr - base - off:addr - base - off + 32]))
                        if not any(abs(addr - e[1]) < 4096 and e[2] == ent[2] for e in hot):
                            hot.append(ent)
                            last.clear()
                            print(f'{time.time() - t0:7.1f}s pass {n}: the table at {addr:#x}', flush=True)
                            dumphot()
        if not total:
            print('the game is not running any more')
            return
        print(f'pass {n}: {total / 1e9:.2f} GB in {time.time() - ts:.1f} s', flush=True)


if __name__ == '__main__':
    main()
