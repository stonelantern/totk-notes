"""Checks app/places.py on made-up memory: the object's structure as measured on 1.4.3 (the list of places Link is in,
the base location, the getter's flag) built by hand at an address, parsed, and broken in each way parse must refuse;
and the finding of the vtable's slot in a made-up program. No game has to run.

  test_places.py     runs every check; exit code 1 if one fails
"""
import os
import struct
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import places  # noqa: E402
from testkit import patched  # noqa: E402

FAILED = []
ROOT = 0x17D0B47B0


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


def build(entries, flag=0, base='MapArea_HyruleHill', pool=None):
    """The object's bytes with `entries` [(slot, key, on)] in the list, first first: the layout of the module's docstring."""
    raw = bytearray(places.BLOCK)
    put = lambda o, v, fmt='<Q': struct.pack_into(fmt, raw, o, v)
    head = ROOT + places.HEAD
    put(places.POOL, ROOT + places.ENTRIES if pool is None else pool)
    for i in range(places.SLOTS):                       # (every slot of the pool is a string with its own characters)
        at = places.ENTRIES + i * places.STRIDE
        put(at, ROOT + at + places.CHARS_AT)
        put(at + places.CAP_AT, places.CAPACITY, '<I')
    nodes = [ROOT + places.ENTRIES + slot * places.STRIDE + places.NODE for slot, _, _ in entries]
    chain = [head] + nodes + [head]
    put(places.HEAD, chain[1])                           # head.next
    put(places.HEAD + 8, chain[-2])                      # head.prev
    put(places.COUNT, len(entries), '<I')
    for k, (slot, key, on) in enumerate(entries):
        at = places.ENTRIES + slot * places.STRIDE
        raw[at + places.CHARS_AT:at + places.CHARS_AT + len(key)] = key.encode()
        raw[at + places.FLAG] = 1 if on else 0
        put(at + places.NODE, chain[k + 2])              # node.next
        put(at + places.NODE + 8, chain[k])              # node.prev
    raw[places.GETTER_FLAG] = flag
    put(places.BASE_AT, ROOT + places.BASE_AT + 12)
    put(places.BASE_CAP, places.CAPACITY, '<I')
    raw[places.BASE_AT + 12:places.BASE_AT + 12 + len(base)] = base.encode()
    return bytes(raw)


def keys(r):
    return [p['key'] for p in r['places']]


# An empty list (open ground): no place, the base location is still read.
r = places.parse(build([]), ROOT)
check('empty list', r and r['places'] == [] and r['here'] is None and r['base'] == 'MapArea_HyruleHill', r)

# Two places, as measured at Kakariko with a shrine's area: the order of the list is kept, the first is 'here'.
r = places.parse(build([(1, 'Dungeon135', True), (0, 'Kakariko', True)]), ROOT)
check('two places in list order', r and keys(r) == ['Dungeon135', 'Kakariko'] and r['here'] == 'Dungeon135', r)

# Entries in other slots of the pool (the game reuses them).
r = places.parse(build([(31, 'Tower06', True), (5, 'Cave_HateruWest_0008', True), (17, 'Goron', True)]), ROOT)
check('entries anywhere in the pool', r and keys(r) == ['Tower06', 'Cave_HateruWest_0008', 'Goron'], r)

# The getter's flag: set, it skips entries whose own flag is 0 (measured: Goron(off) behind a shrine).
r = places.parse(build([(0, 'Goron', False), (1, 'Dungeon064', True)], flag=1), ROOT)
check('getter flag set: the first one that is on', r and r['here'] == 'Dungeon064' and len(r['places']) == 2, r)
r = places.parse(build([(0, 'Goron', False), (1, 'Dungeon064', True)], flag=0), ROOT)
check('getter flag clear: the head, whatever its flag', r and r['here'] == 'Goron', r)
r = places.parse(build([(0, 'Goron', False)], flag=1), ROOT)
check('getter flag set, none on: no place', r and r['here'] is None and keys(r) == ['Goron'], r)

# An empty base location (during a load).
r = places.parse(build([], base=''), ROOT)
check('empty base location', r and r['base'] is None, r)

# What is not the object is refused.
good = build([(1, 'Dungeon135', True), (0, 'Kakariko', True)])
check('wrong root', places.parse(good, ROOT + 8) is None)
check('short read', places.parse(good[:100], ROOT) is None)
check('none', places.parse(None, ROOT) is None)
check('pool pointer wrong', places.parse(build([(0, 'Kakariko', True)], pool=ROOT + 0x50), ROOT) is None)
bad = bytearray(good)
struct.pack_into('<I', bad, places.COUNT, 3)
check('count larger than the list', places.parse(bytes(bad), ROOT) is None)
struct.pack_into('<I', bad, places.COUNT, 99)
check('count beyond the pool', places.parse(bytes(bad), ROOT) is None)
bad = bytearray(good)
struct.pack_into('<Q', bad, places.HEAD, ROOT + 0x123)
check('first node not an entry', places.parse(bytes(bad), ROOT) is None)
bad = bytearray(good)
at = places.ENTRIES + 1 * places.STRIDE
struct.pack_into('<Q', bad, at, ROOT + 0x1000)
check('name outside its entry', places.parse(bytes(bad), ROOT) is None)
bad = bytearray(good)
bad[at + places.CHARS_AT + 3] = 0xFF
check('name not text', places.parse(bytes(bad), ROOT) is None)
bad = bytearray(good)
struct.pack_into('<I', bad, at + places.CAP_AT, 8)
check('capacity wrong', places.parse(bytes(bad), ROOT) is None)


# The slot of the class's vtable, found from the string and the code that loads it, in a made-up program: 'LocationMgr'
# in its data, a function ADRP x0 / ADD x0 / RET that loads it, and a vtable slot holding the function's address.
class FakeProc:
    def __init__(self, mem, start=0):
        self.mem, self.start = mem, start           # (the program sits at `start` in the made-up game)

    def read(self, addr, size):
        addr -= self.start
        if addr < 0 or addr + size > len(self.mem):
            return None
        return bytes(self.mem[addr:addr + size])


def adrp(rd, page_from, target):
    imm = ((target & ~0xFFF) - (page_from & ~0xFFF)) >> 12
    return 0x90000000 | ((imm & 3) << 29) | (((imm >> 2) & 0x7FFFF) << 5) | rd


def add(rd, rn, imm12):
    return 0x91000000 | (imm12 << 10) | (rn << 5) | rd


import numpy as np  # noqa: E402

mem = bytearray(0x6000)
struct.pack_into('<II', mem, 4, 0x4000, 0)                       # (the header: MOD0 at 0x4000)
mem[0x4000:0x4004] = b'MOD0'
struct.pack_into('<i', mem, 0x4000 + 12, 0x2000)                 # (the bss ends 0x2000 after it)
string_at = 0x3100
mem[string_at - 1:string_at + len('LocationMgr') + 1] = b'\0LocationMgr\0'
fn = 0x100
code = [adrp(0, fn, string_at), add(0, 0, string_at & 0xFFF), places.RET]
struct.pack_into('<3I', mem, fn, *code)
other = 0x200                                                    # another function loading it, but not a name method
struct.pack_into('<3I', mem, other, adrp(9, other, string_at), add(9, 9, string_at & 0xFFF), places.RET)
slot_at = 0x3800
struct.pack_into('<Q', mem, slot_at, fn)                         # the vtable's slot holds the function's address
ins = np.frombuffer(bytes(mem[:0x1000]), np.uint32)

pl = places.Places.__new__(places.Places)
pl.proc, pl.base = FakeProc(mem), 0
check('string found', pl._string_at() == string_at, pl._string_at())
check('slot found by the name method (the other function is not one)', pl._slots(ins, string_at) == [slot_at], pl._slots(ins, string_at))
# Other words that hold the method's address (a relocation table before the data, a second vtable) are all returned,
# and a word that holds base + the offset counts as well.
pl.base = 0x7000000000
pl.proc = FakeProc(mem, pl.base)
struct.pack_into('<Q', mem, 0x2800, fn)
struct.pack_into('<Q', mem, 0x3A00, pl.base + fn)
check('every word that holds the method is a candidate', pl._slots(ins, string_at) == [0x2800, slot_at, 0x3A00],
      [hex(x) for x in pl._slots(ins, string_at)])
struct.pack_into('<Q', mem, 0x2800, 0)
struct.pack_into('<Q', mem, 0x3A00, 0)
struct.pack_into('<Q', mem, slot_at, 0)
check('no slot, nothing found', pl._slots(ins, string_at) == [])


# poll: a read that fails the structure once or twice does not lose the object; BAD_READS in a row do.
class Reads:
    """A process whose reads of the object come from a list (None: a failed read), then the last one again."""

    def __init__(self, reads):
        self.reads = list(reads)

    def read(self, addr, size):
        return self.reads.pop(0) if len(self.reads) > 1 else self.reads[0]


def polled(reads, searches=None):
    """A Places with a found object, its reads `reads`; a search it starts is counted in `searches` and does not end
    until the check says so (pl.searching = False)."""
    pl = places.Places.__new__(places.Places)
    pl.proc, pl.base, pl.status, pl.why = Reads(reads), 0, 'ready', ''
    pl.root, pl.names, pl.names_why, pl.slots = ROOT, {'Kakariko': 'Kakariko Village'}, '', [1]
    pl.tried, pl.searching, pl.misses, pl.bad, pl.seen, pl.last = 0.0, False, 0, 0, None, None
    pl._find = lambda: (searches if searches is not None else []).append(1)
    return pl


class SyncThread:
    """threading.Thread run at once, so that what a search thread did is there when the check looks."""

    def __init__(self, target, daemon=None):
        self.target = target

    def start(self):
        self.target()


good = build([(0, 'Kakariko', True)])
searches = []
sync = patched(places, threading=types.SimpleNamespace(Thread=SyncThread))
sync.__enter__()
pl = polled([good, b'junk', good, b'junk', b'junk', b'junk', b'junk', b'junk'], searches)
r1 = pl.poll()
check('a good read gives the place and its text', r1 and r1['name'] == 'Kakariko Village' and r1['here'] == 'Kakariko', r1)
r2 = pl.poll()
check('one failed read keeps the last reading', r2 is r1 and pl.root == ROOT, r2)
check('a good read after it clears the count', pl.poll()['here'] == 'Kakariko' and pl.bad == 0)
pl.poll()
pl.poll()
check('two failed reads in a row still keep it', pl.root == ROOT and pl.status == 'ready', (pl.root, pl.status))
check('the third lets it go and says so', pl.poll() is None and pl.root is None and pl.status == 'looking', (pl.root, pl.status))
check('... and starts a search for it', searches == [1], searches)
# (the made-up search never ends by itself: pl.searching stays True until it is set here)
pl.poll()
check('no second search while one runs', searches == [1], searches)
pl.searching = False
pl.poll()
check('none either right after one ended (it waits RETRY)', searches == [1], searches)
pl.tried -= places.RETRY * 2 + 1
pl.poll()
check('another once the wait is over', searches == [1, 1], searches)
sync.__exit__(None, None, None)
pl = polled([good])
pl.root = None
check('no object, no reading', pl.poll() is None and pl.status == 'looking')

print(f'\n{len(FAILED)} check(s) failed' if FAILED else '\nno problems')
sys.exit(1 if FAILED else 0)
