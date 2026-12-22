"""Checks how the app tells that the game's Stamp Box is up (livedata.stamp_box, 1.4.0) and how the marks' reply waits
for the box and the pins to settle (mapmarks.marks_sample, settle_seconds, marks_version), on a made-up game: no game
has to run. The page's side, a pin's In and Sp by the box, is spike/test_pinlook.js.

The rules (docs/RESEARCH.md "The Stamp Box's choice and its Set", seen on the game 2026-12-21):
- the box is up while the box cursor's screen (the layout BoxCursor_00) is up over the map's own (AppMenuBG_00); the UI
  manager keeps each in its table under the murmur3 hash of its layout's name (the loading screen, LoadingFade_00, is
  the one the app already read), and a screen is up in its states 1 to 3 (opening, open, closing), closed in 0;
- the box cursor and the box's preview come up to a frame apart, either first, so a reply whose box or pins changed is
  sent once both have held for two of the game's frames (its frame length in seconds, not scaled: the map stops the
  game's clock), at most 0.25 s, two frames of its 30-a-second clock where the frame length is not read; a change of
  the stamps alone is sent at once; and the live readings' number for the marks changes with the box too.

  test_boxcursor.py     runs every check; exit code 1 if one fails
"""
import os
import struct
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import livedata              # noqa: E402
import livegame              # noqa: E402
import loadingfade as lf     # noqa: E402
import mapmarks              # noqa: E402
from testkit import Memory, check, done, patched     # noqa: E402


def murmur3(name, seed=0):
    """MurmurHash3 (x86, 32 bits) of a name's bytes, written out from the algorithm, not taken from the app."""
    data = name.encode()
    c1, c2, h, n = 0xCC9E2D51, 0x1B873593, seed, len(data)

    def rotl(x, r):
        return ((x << r) | (x >> (32 - r))) & 0xFFFFFFFF
    for i in range(0, n - n % 4, 4):
        k = rotl(struct.unpack_from('<I', data, i)[0] * c1 & 0xFFFFFFFF, 15) * c2 & 0xFFFFFFFF
        h = (rotl(h ^ k, 13) * 5 + 0xE6546B64) & 0xFFFFFFFF
    k = 0
    for i, b in enumerate(data[n - n % 4:]):
        k |= b << (8 * i)
    if n % 4:
        h ^= rotl(k * c1 & 0xFFFFFFFF, 15) * c2 & 0xFFFFFFFF
    h ^= n
    h = (h ^ (h >> 16)) * 0x85EBCA6B & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 0xC2B2AE35 & 0xFFFFFFFF
    return h ^ (h >> 16)


BOX, MAP, OTHER = murmur3('BoxCursor_00'), murmur3('AppMenuBG_00'), murmur3('Pouch_00')
UI = 0x7000000


def manager(ids, count=None):
    """A made-up UI manager laid out as the game has it (loadingfade's offsets): its count of screens, its table of
    them, and its lookup (an open-addressing table of (id, index) pairs from id % capacity), each id's screen object at
    table[its index]. (memory, the loading screen's reader as livegame keeps it, {id: screen object})."""
    m = Memory({UI: 0x8000})

    def q(a, v):
        m.put(a, struct.pack('<Q', v))
    mgr, table, look, entries = UI, UI + 0x200, UI + 0x300, UI + 0x400
    q(mgr + lf.MGR_TABLE, table)
    q(mgr + lf.MGR_LOOKUP, look)
    m.put(mgr + lf.MGR_COUNT, struct.pack('<I', len(ids) if count is None else count))
    q(look + lf.LOOK_ENTRIES, entries)
    m.put(look + lf.LOOK_CAPACITY, struct.pack('<I', 16))
    screens = {}
    for n, ident in enumerate(ids):
        i = ident % 16
        while struct.unpack('<I', m.read(entries + i * 8, 4))[0]:
            i = (i + 1) % 16
        m.put(entries + i * 8, struct.pack('<II', ident, n))
        screens[ident] = UI + 0x1000 + n * 0x200
        q(table + 8 * n, screens[ident])
    scr = types.SimpleNamespace(var=UI + 0xF0)
    q(scr.var, mgr)
    return m, scr, screens


def test_names():
    """The ids are the hashes of the layouts' names."""
    check('the box cursor read is BoxCursor_00', livedata.MAP_DIALOG == BOX, hex(livedata.MAP_DIALOG))
    check("the map's screen read is AppMenuBG_00", livedata.MAP_SCREEN == MAP, hex(livedata.MAP_SCREEN))
    check('(the loading screen LoadingFade_00: the same hash names it)', lf.HASH == murmur3('LoadingFade_00'))


def test_stamp_box():
    m, scr, at = manager([OTHER, MAP, BOX])

    def state(ident, v):
        m.put(at[ident] + lf.SCREEN_STATE, bytes([v]))
    lookups = [0]
    real_lookup = lf.lookup

    def counted(*a):
        lookups[0] += 1
        return real_lookup(*a)
    with patched(livegame, LIVE=types.SimpleNamespace(loading=scr, proc=m)), patched(livedata, _BOX_AT={}), \
            patched(lf, lookup=counted):
        check('everything closed: not up', livedata.stamp_box() is False, livedata.stamp_box())
        state(BOX, 2)
        check('the box cursor up, the map closed (the inventory has it too): not the Stamp Box', livedata.stamp_box() is False)
        state(MAP, 2)
        check('the box cursor up over the map: the Stamp Box', livedata.stamp_box() is True)
        for v in (1, 3):
            state(BOX, v)
            check(f'... the box cursor in state {v} (opening, closing): up', livedata.stamp_box() is True)
        state(MAP, 3)
        check('... and the map closing under it: up', livedata.stamp_box() is True)
        state(MAP, 2)
        state(BOX, 0)
        check('the box cursor closed over the open map: not up', livedata.stamp_box() is False)
        state(BOX, 9)
        check('a byte that is no screen state: not read', livedata.stamp_box() is None)
        state(BOX, 2)
        check('the two screens looked up once for the manager, not at every look', lookups[0] == 2, lookups[0])
        m.put(UI + 0x200 + 8 * 2, bytes(8))                    # (the box cursor's entry null: no such screen made)
        check('the box cursor not made: not up', livedata.stamp_box() is False)
        m.put(UI + 0x200 + 8 * 2, struct.pack('<Q', at[BOX]))
        check('... made again: up', livedata.stamp_box() is True)
        m.put(UI + lf.MGR_TABLE, bytes(8))                      # (the manager's table gone after the places were found)
        rep = livedata.stamp_box_report()[0]
        check('the table not readable: not read, and the report names no places', livedata.stamp_box() is None
              and 'not read' in rep and 'entry' not in rep, rep)
        m.put(UI + lf.MGR_TABLE, struct.pack('<Q', UI + 0x200))
        # Another manager (the game made it again): looked up anew.
        m2, scr2, at2 = manager([BOX, MAP])
        m2.put(at2[BOX] + lf.SCREEN_STATE, bytes([2]))
        m2.put(at2[MAP] + lf.SCREEN_STATE, bytes([2]))
        with patched(livegame.LIVE, loading=scr2, proc=m2):
            check('another manager: its own table read', livedata.stamp_box() is True and lookups[0] == 4, lookups[0])
    with patched(livegame, LIVE=types.SimpleNamespace(loading=None, proc=m)), patched(livedata, _BOX_AT={}):
        check('the UI manager not found yet: not read', livedata.stamp_box() is None)
    for ids, count, what in (([OTHER, MAP], None, 'a manager without the box cursor'),
                             ([OTHER, BOX], None, "a manager without the map's screen"),
                             ([OTHER, MAP, BOX], 2, 'an index past the count of screens')):
        m3, scr3, _ = manager(ids, count)
        with patched(livegame, LIVE=types.SimpleNamespace(loading=scr3, proc=m3)), patched(livedata, _BOX_AT={}):
            check(f'{what}: not read', livedata.stamp_box() is None)
    broken = Memory({UI: 0x10})
    with patched(livegame, LIVE=types.SimpleNamespace(loading=scr, proc=broken)), patched(livedata, _BOX_AT={}):
        check('a read that fails: not read, no error', livedata.stamp_box() is None)
    # A manager without them (another build): looked in once, then again only every BOX_RETRY seconds, not at each of
    # the 30 looks a second; the report then names no places in its table.
    m4, scr4, _ = manager([OTHER, MAP])
    lookups[0] = 0
    clock = [100.0]
    with patched(livegame, LIVE=types.SimpleNamespace(loading=scr4, proc=m4)), patched(livedata, _BOX_AT={}), \
            patched(lf, lookup=counted), patched(time, time=lambda: clock[0]):
        for _ in range(10):
            livedata.stamp_box()
        check('a manager without the box cursor: its table looked in once, not at every look', lookups[0] == 2, lookups[0])
        clock[0] += livedata.BOX_RETRY
        check('... and again once BOX_RETRY has passed', livedata.stamp_box() is None and lookups[0] == 4, lookups[0])
        rep = livedata.stamp_box_report()[0]
        check('... the report: not read, and no places named', 'not read' in rep and 'entry' not in rep, rep)


def test_order():
    """mapmarks._box_and_marks: the play time and the box looked at first, under LIVE_LOCK, then the marks with it let go
    (their reader takes its own lock and then LIVE_LOCK: the other way round could leave two threads waiting)."""
    import threading
    seen = []

    def held():
        got = []

        def probe():
            ok = livegame.LIVE_LOCK.acquire(timeout=0.2)
            if ok:
                livegame.LIVE_LOCK.release()
            got.append(ok)
        t = threading.Thread(target=probe)
        t.start()
        t.join()
        return not got[0]
    reader = types.SimpleNamespace(read=lambda: (seen.append(('marks', held())), {'stamps': [], 'pins': []})[1])
    with patched(livedata, stamp_box=lambda: (seen.append(('box', held())), True)[1],
                 play_jump=lambda t: seen.append(('play time', held()))), patched(mapmarks, marks=lambda: reader):
        box, r = mapmarks._box_and_marks()
    check('the play time, then the box, then the marks', [w for w, _ in seen] == ['play time', 'box', 'marks'] and box is True, seen)
    check('... the first two under LIVE_LOCK, the marks without it', seen[0][1] and seen[1][1] and not seen[2][1], seen)


def pins(*xs):
    """Pins as LiveMarks.read gives them, below -65 (the Depths' by the game's rule, no height map needed)."""
    return [{'slot': i, 'colour': 1 + i, 'pos': [float(x), -100.0, 5.0]} for i, x in enumerate(xs)]


def marks(stamps=(), ps=()):
    return {'stamps': [{'slot': i, 'pos': [float(s), 1.0], 'layer': 1, 'symbol': 1} for i, s in enumerate(stamps)], 'pins': list(ps)}


def test_settle():
    seq, sleeps = [], []
    frame = types.SimpleNamespace(seconds=lambda: 1 / 144, scale=lambda: 0.0)     # (the map open: the game's clock stopped)
    lv = types.SimpleNamespace(proc=object(), loading=None, frametime=frame, position=lambda: None)

    def reads():
        return seq.pop(0) if len(seq) > 1 else seq[0]
    with patched(livegame, LIVE=lv), patched(livedata, play_jump=lambda t: None, _DONE={}), \
            patched(mapmarks, _box_and_marks=reads, _SETTLED={'key': None}), patched(time, sleep=sleeps.append):
        two = 2 / 144
        seq[:] = [(False, marks([1], pins(10)))]
        r = mapmarks.marks_sample()
        check('the first reply: taken once it has held two frames', len(sleeps) == 1 and abs(sleeps[0] - two) < 1e-9, sleeps)
        check("... with the box's state", r['box'] is False and len(r['pins']) == 1, r)
        sleeps.clear()
        r = mapmarks.marks_sample()
        check('the same again: sent at once', sleeps == [] and len(r['pins']) == 1, sleeps)
        seq[:] = [(False, marks([1, 2], pins(10)))]
        r = mapmarks.marks_sample()
        check('a stamp more, nothing else: sent at once', sleeps == [] and len(r['stamps']) == 2, sleeps)
        # The box opens with a pin chosen: its cursor first, its preview a frame later.
        seq[:] = [(True, marks([1, 2], pins(10))), (True, marks([1, 2], pins(10, 20))), (True, marks([1, 2], pins(10, 20)))]
        r = mapmarks.marks_sample()
        check('the box up, then its preview: sent once both have held', len(sleeps) == 2 and r['box'] is True
              and len(r['pins']) == 2, (sleeps, r))
        # A cancel with the cursor first: the box closed, the preview still there, gone a frame later.
        sleeps.clear()
        seq[:] = [(False, marks([1, 2], pins(10, 20))), (False, marks([1, 2], pins(10))), (False, marks([1, 2], pins(10)))]
        r = mapmarks.marks_sample()
        check('a cancel read between the two writes: the preview not sent as kept', r['box'] is False and len(r['pins']) == 1
              and len(sleeps) == 2, (sleeps, r))
        # The box's preview first and its cursor a frame later.
        sleeps.clear()
        seq[:] = [(False, marks([1, 2], pins(10, 30))), (True, marks([1, 2], pins(10, 30))), (True, marks([1, 2], pins(10, 30)))]
        r = mapmarks.marks_sample()
        check('a preview read before its box: sent with the box up', r['box'] is True and len(r['pins']) == 2, (sleeps, r))
        # The Set: the box closes, the pin kept.
        sleeps.clear()
        seq[:] = [(False, marks([1, 2], pins(10, 30)))]
        r = mapmarks.marks_sample()
        check('the Set: waited for, then sent with the box closed and the pin', len(sleeps) == 1 and r['box'] is False
              and len(r['pins']) == 2, (sleeps, r))
        # Never settling (the choice moving every read): sent after SETTLE_TRIES looks, the last read.
        sleeps.clear()
        seq[:] = [(True, marks([], pins(*range(k + 1)))) for k in range(5)] + [(True, marks([], pins(1, 2, 3, 4, 5, 6)))]
        r = mapmarks.marks_sample()
        check('a state that never holds: sent after a few looks, as last read', len(sleeps) == mapmarks.SETTLE_TRIES
              and len(r['pins']) == mapmarks.SETTLE_TRIES + 1, (len(sleeps), len(r['pins'])))
        # The game gone between two looks.
        seq[:] = [(True, marks([], pins(1))), (True, None)]
        check('the game gone while it waited: not live', mapmarks.marks_sample() == {'live': False})

    lv = types.SimpleNamespace(proc=object(), frametime=None)
    with patched(livegame, LIVE=lv):
        check('no frame length read: two frames of 30 a second', abs(mapmarks.settle_seconds() - 2 / 30) < 1e-9)
        lv.frametime = types.SimpleNamespace(seconds=lambda: None)
        check('... nor where it is not read now', abs(mapmarks.settle_seconds() - 2 / 30) < 1e-9)
        lv.frametime = types.SimpleNamespace(seconds=lambda: 1 / 60)
        check('the frame length read: two of its frames', abs(mapmarks.settle_seconds() - 2 / 60) < 1e-9)
        lv.frametime = types.SimpleNamespace(seconds=lambda: 0.5)
        check('a frame of half a second (not play): no more than 0.25 s', mapmarks.settle_seconds() == 0.25)


def test_number():
    """The live readings' number for the marks changes when only the box does."""
    box = [False]
    reader = types.SimpleNamespace(peek=lambda: (b'a' * 8, b'b' * 8))
    with patched(livegame, LIVE=types.SimpleNamespace(proc=object(), loading=None)), patched(mapmarks, marks=lambda: reader), \
            patched(livedata, stamp_box=lambda: box[0]):
        shut = mapmarks.marks_version()
        box[0] = True
        up = mapmarks.marks_version()
        box[0] = None
        unread = mapmarks.marks_version()
        box[0] = False
        check('the box up or closed or not read: three numbers', len({shut, up, unread}) == 3 and None not in (shut, up, unread))
        check('... and the same again for the same', mapmarks.marks_version() == shut)
        reader.peek = lambda: None
        check('the marks not read: no number', mapmarks.marks_version() is None)


test_names()
test_stamp_box()
test_order()
test_settle()
test_number()
done()
