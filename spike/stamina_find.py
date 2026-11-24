"""Finds where the running game keeps Link's current stamina (docs/RESEARCH.md "The on-foot route's numbers"). It is not a GameData
field (PlayerStatus.Stamina is in the data list but not in the live tables), so it is found by narrowing, as the
project's "Finding a field" recipe does. Press F8 at each step (read from the keyboard whatever has the focus):
  0  stand still with full stamina, F8              all float 3000.0 words (4,303 in the measured run)
  1  sprint about 4 s (not to exhaustion), F8       those now lower (29)
  2  stand still about 3 s, F8                      those now higher (16)
  3  sprint about 4 s, F8                           those now lower (6)
  4  stand still until the wheel is full, F8        those at 3000.0 again (6: three copies of the stamina)
Writes stamfind.out (progress) and stamaddr.json (the addresses left) to ONFOOT_DIR or the current folder. The addresses
belong to one run of the game: the game's heap moves between runs, so this is done again for every measuring session.
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import ctypes
import json
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memprobe as mp

HERE = os.environ.get('ONFOOT_DIR', os.getcwd())      # (where stamfind.out and stamaddr.json go)
p = mp.Proc(mp.pid_of('totk.exe'))
user32 = ctypes.windll.user32
out = open(os.path.join(HERE, 'stamfind.out'), 'a', buffering=1)


def say(*a):
    out.write(' '.join(str(x) for x in a) + '\n')


def scan_float(value):
    needle = struct.pack('<f', value)
    res = []
    for base, size, _ in p.regions():
        for off in range(0, size, 1 << 24):
            chunk = p.read(base + off, min(1 << 24, size - off))
            if not chunk:
                continue
            i = chunk.find(needle)
            while i >= 0:
                if i % 4 == 0:
                    res.append(base + off + i)
                i = chunk.find(needle, i + 1)
    return res


def wait_key():
    while user32.GetAsyncKeyState(0x77) & 0x8000:
        time.sleep(0.02)
    while not user32.GetAsyncKeyState(0x77) & 0x8000:
        time.sleep(0.02)
    time.sleep(0.15)


def values(addrs):
    out = {}
    for a in addrs:
        b = p.read(a, 4)
        if b:
            out[a] = struct.unpack('<f', b)[0]
    return out


say('ready: step 0 (stand still, full stamina), press F8')
wait_key()
cands = scan_float(3000.0)
prev = values(cands)
say('step 0:', len(prev), 'words at 3000.0; step 1: sprint ~4 s, then F8')
steps = [('lower', lambda v, q: 0.0 <= v < q - 1.0), ('higher', lambda v, q: q + 1.0 < v <= 3000.0),
         ('lower', lambda v, q: 0.0 <= v < q - 1.0), ('full', lambda v, q: v == 3000.0)]
hints = ['step 2: stand still about 3 s, then F8', 'step 3: sprint about 4 s, then F8',
         'step 4: stand still until the wheel is full, then F8', 'done']
for k, (what, ok) in enumerate(steps):
    wait_key()
    cur = values(prev)
    prev = {a: v for a, v in cur.items() if ok(v, prev[a])}
    say(f'step {k + 1} ({what}): {len(prev)} left;', hints[k], [(hex(a), round(v, 1)) for a, v in list(prev.items())[:8]])
json.dump([a for a in prev], open(os.path.join(HERE, 'stamaddr.json'), 'w'))
say('finished with', len(prev), 'addresses')
