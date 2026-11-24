"""The Depths mask table's fast watcher: re-reads one window of the game's memory about ten times a second and saves
4 MiB round any run of rows holding lightroot places, each time it changes (spike/maskwatch.py's full scan takes 5 s
a pass and missed the table, 2026-11-11: it sat in a buffer that is mapped only part of the time).

  maskfast.py OUT LO HI SECONDS      e.g. maskfast.py out 15c000000 160000000 900, then load a save in the game

Found 2026-11-11 at 0x15CAEA900 to 0x15CE88E00, there for about 15 s after a save had loaded.
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import sys, os, json, time, ctypes
import numpy as np
import memprobe as mp
out, lo, hi, seconds = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16), float(sys.argv[4])
os.makedirs(out, exist_ok=True)
ms = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cache', 'markers.json'), encoding='utf8'))['markers']
pts = []
for m in ms:
    if m['type'] == 'lightroot':
        pts.append([m['pos'][0] / 1000, m['pos'][2] / 1000])
        if m.get('mask'): pts.append([m['mask'][0] / 1000, m['mask'][1] / 1000])
lr = np.array(pts, np.float32); order = np.argsort(lr[:, 0]); lr = lr[order]; xs = lr[:, 0]
p = mp.Proc(mp.pid_of('totk.exe'))
mbi = mp.MBI(); t0 = time.time(); n = 0; last = {}; saved = 0

def windows():
    a = lo
    while a < hi and mp.k32.VirtualQueryEx(p.h, a, ctypes.byref(mbi), ctypes.sizeof(mbi)):
        base, size = mbi.BaseAddress, mbi.RegionSize
        if mbi.State == 0x1000 and (mbi.Protect & 0xFF) in (0x04, 0x40) and not mbi.Protect & 0x100:
            yield max(base, lo), min(base + size, hi)
        a = base + size

def find(b, base, least=6):
    a = np.frombuffer(b[:len(b) // 16 * 16], np.float32).reshape(-1, 4)
    x, y = a[:, 0], a[:, 1]
    with np.errstate(all='ignore'):
        k = np.clip(np.searchsorted(xs, x), 1, len(xs) - 1)
        cand = np.nonzero((np.abs(xs[k] - x) < 3e-4) | (np.abs(xs[k - 1] - x) < 3e-4))[0]
    if len(cand) < least: return None
    ok = [i for i in cand if (np.abs(lr[:, 0] - x[i]) < 3e-4).any() and (np.abs(lr[np.abs(lr[:, 0] - x[i]) < 3e-4, 1] - y[i]) < 3e-4).any()]
    run = 1
    for j in range(1, len(ok)):
        run = run + 1 if ok[j] == ok[j - 1] + 1 else 1
        if run == least: return base + (ok[j] - least + 1) * 16
    return None

print('watching', hex(lo), hex(hi), flush=True)
while time.time() - t0 < seconds:
    n += 1
    for a, b_ in windows():
        b = p.read(a, b_ - a)
        if not b: continue
        hit = find(b, a)
        if hit is None: continue
        h = hit & ~0xFFFFF
        d = b''.join(p.read(x, 65536) or bytes(65536) for x in range(h - 0x100000, h + 0x300000, 65536))
        k = hash(d)
        if last.get(h) != k and saved < 60:
            last[h] = k; saved += 1
            open(os.path.join(out, f'fast_{hit:x}_{time.time() - t0:06.2f}.bin'), 'wb').write(d)
            print(f'{time.time() - t0:7.2f}s table at {hit:#x} (cycle {n})', flush=True)
    if n % 2000 == 0: print(f'{time.time() - t0:7.1f}s cycle {n}', flush=True)
    time.sleep(0.02)
