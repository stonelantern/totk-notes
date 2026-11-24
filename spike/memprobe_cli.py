"""Research commands on a running totk.exe through memprobe (app/memprobe.py, which the app ships; these do not):

  memprobe_cli.py info                 attach, check the main module, summarize readable memory
  memprobe_cli.py find X Y Z [tol]     scan writable memory for a float triple, save the hits to hits.txt
  memprobe_cli.py watch [seconds]      reread the hits and print those that change (move Link while it runs)
  memprobe_cli.py pointers ADDR        find pointers from the main module's data to within 4 KiB below ADDR
"""
import os
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from memprobe import *     # noqa: E402,F401,F403

def cmd_info(p):
    head = p.read(MAIN_BASE, 16)
    if not head:
        sys.exit('main module not readable at 0x7000000000')
    mod0 = struct.unpack_from('<I', head, 4)[0]
    magic = p.read(MAIN_BASE + mod0, 4)
    print(f'main @ {MAIN_BASE:#x}: MOD0 at +{mod0:#x} -> {magic}')
    for base, size, prot in main_regions(p):
        print(f'  main {base:#x} +{size:#x} prot={prot:#x}')
    total = n = 0
    for base, size, _ in p.regions():
        total += size
        n += 1
    print(f'writable guest memory: {n} regions, {total / 2**30:.2f} GiB')


def cmd_find(p, x, y, z, tol=1.0):
    """Finds x's exact float32 bytes (fast), then checks y and z either right after it (a vector) or one row below
    it (the translation column of a 3x4 row-major matrix, stride 16)."""
    hits = []
    t0 = time.time()
    needle = struct.pack('<f', x)
    for base, size, _ in p.regions():
        for off in range(0, size, 1 << 24):
            chunk = p.read(base + off, min(1 << 24, size - off))
            if not chunk:
                continue
            i = chunk.find(needle)
            while i >= 0:
                if i % 4 == 0:
                    for stride, kind in ((4, 'vec'), (16, 'mtx')):
                        j = i + 2 * stride
                        if j + 4 <= len(chunk):
                            fy, = struct.unpack_from('<f', chunk, i + stride)
                            fz, = struct.unpack_from('<f', chunk, j)
                            if abs(fy - y) <= tol and abs(fz - z) <= tol:
                                hits.append((base + off + i, stride))
                i = chunk.find(needle, i + 1)
    print(f'{len(hits)} hits in {time.time() - t0:.0f}s')
    with open('hits.txt', 'w') as f:
        f.writelines(f'{a:#x} {s}\n' for a, s in hits)
    for a, s in hits[:40]:
        print(f'  {a:#x} {"vec" if s == 4 else "mtx"}', read_pos(p, a, s))


def read_pos(p, a, stride):
    b = p.read(a, 2 * stride + 4)
    return tuple(round(struct.unpack_from('<f', b, k * stride)[0], 2) for k in range(3)) if b else None


def cmd_watch(p, seconds=15):
    hits = [(int(a, 16), int(st)) for a, st in (l.split() for l in open('hits.txt'))]
    first = {a: read_pos(p, a, st) for a, st in hits}
    end = time.time() + seconds
    moved = set()
    while time.time() < end:
        for a, st in hits:
            if read_pos(p, a, st) != first[a]:
                moved.add((a, st))
        time.sleep(0.25)
    print(f'{len(moved)} of {len(hits)} changed')
    for a, st in sorted(moved):
        print(f'  {a:#x} {"vec" if st == 4 else "mtx"}', first[a], '->', read_pos(p, a, st))
    with open('moved.txt', 'w') as f:
        f.writelines(f'{a:#x} {st}\n' for a, st in sorted(moved))


def cmd_chain(p, depth=4, span=0x800, max_prefixes=24):
    """Pointer chains from the main module's data section to the live position. Starts from the copies in
    moved.txt that hold the newest value (the most common one right now)."""
    import bisect
    import collections
    moved = [(int(a, 16), int(st)) for a, st in (l.split() for l in open('moved.txt'))]
    now = {a: read_pos(p, a, st) for a, st in moved}
    common, _ = collections.Counter(v for v in now.values() if v and v != (0.0, 0.0, 0.0)).most_common(1)[0]
    live = [a for a, st in moved if now[a] == common]
    print(f'live value {common}: {len(live)} copies')
    lo_main, hi_main = MAIN_BASE, max(b + s for b, s, _ in main_regions(p))
    frontier = {a: [] for a in live}     # address -> offsets from there down to the position
    found = []
    for level in range(depth):
        # Keep the targets in the most crowded 64 KiB pages: each page costs one pass over memory.
        pages = collections.Counter(t >> 16 for t in frontier)
        keep = {pg for pg, _ in pages.most_common(max_prefixes)}
        frontier = {t: c for t, c in frontier.items() if t >> 16 in keep}
        tsorted = sorted(frontier)
        t0 = time.time()
        nxt = {}
        for where, v in refs_to(p, tsorted, span):
            tgt = tsorted[bisect.bisect_left(tsorted, v)]
            c = [tgt - v] + frontier[tgt]
            if lo_main <= where < hi_main:
                found.append((where - MAIN_BASE, c))
            elif where not in nxt:
                nxt[where] = c
        print(f'level {level + 1}: {len(frontier)} targets, {len(nxt)} pointers to them, '
              f'{len(found)} chains from main, {time.time() - t0:.0f}s', flush=True)
        if found or not nxt:
            break
        frontier = nxt
    for off, c in sorted(found, key=lambda f: len(f[1]))[:30]:
        print(f'  [main+{off:#x}] ' + ' '.join(f'+{x:#x}' for x in c), '->', follow(p, off, c))
    with open('chains.txt', 'w') as f:
        f.writelines(f'{off:#x} ' + ' '.join(f'{x:#x}' for x in c) + '\n' for off, c in found)


def follow(p, main_off, chain):
    """Position at the end of a chain: read the pointer at main+main_off, then add each offset and read the next
    pointer, except after the last offset, where the position is."""
    a = p.u64(MAIN_BASE + main_off)
    for x in chain[:-1]:
        if a is None:
            return None
        a = p.u64(a + x)
    return read_pos(p, a + chain[-1], 4) if a is not None else None


def cmd_track(p, seconds=10, hz=4):
    """Follows every chain in chains.txt and prints the position each one gives, hz times a second."""
    chains = []
    for line in open('chains.txt'):
        off, *c = (int(x, 16) for x in line.split())
        chains.append((off, c))
    end = time.time() + seconds
    while time.time() < end:
        vals = [follow(p, off, c) for off, c in chains]
        agree = sum(v == vals[0] for v in vals)
        print(f'{time.strftime("%H:%M:%S")}  {vals[0]}  ({agree}/{len(vals)} chains agree)', flush=True)
        time.sleep(1 / hz)


def cmd_pointers(p, target, span=0x1000):
    for base, size, prot in main_regions(p):
        if (prot & 0xFF) not in PAGE_RW:
            continue
        chunk = p.read(base, size)
        if not chunk:
            continue
        q = memoryview(chunk)[:len(chunk) // 8 * 8].cast('Q')
        for i, v in enumerate(q):
            if target - span <= v <= target:
                print(f'  [main+{base + 8 * i - MAIN_BASE:#x}] = {v:#x}  (+{target - v:#x})')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    proc = Proc(find_pid())
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'info':
        cmd_info(proc)
    elif cmd == 'find':
        cmd_find(proc, *map(float, args))
    elif cmd == 'watch':
        cmd_watch(proc, *map(float, args))
    elif cmd == 'track':
        cmd_track(proc, *map(float, args))
    elif cmd == 'chain':
        cmd_chain(proc, *map(int, args))
    elif cmd == 'pointers':
        cmd_pointers(proc, int(args[0], 16))
    else:
        sys.exit(__doc__)
