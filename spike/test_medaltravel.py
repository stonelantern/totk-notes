"""Checks a travel to a Travel Medallion (app/fasttravel.py go_medallion) on a made-up game that plays the game's own
code as docs/RESEARCH.md records it ("Travel to a Travel Medallion"): the stub at slot 7 calls the thunk
main+0x283340c, which returns at once unless the screen's word at + 0xF8 is set, then branches through slot 27 of the
screen's vtable with x2 = x1 + 0x60; slot 27 is the copy's main+0x1fd1470, which blanks the name's first byte, fills
the helper's + 0x18 and copies 12 bytes from x1 to + 0x24 and 12 from x2 to + 0x30. So the position and rotation
the game takes are the ones the app placed, read the way the game reads them, not where the module says it put them.

Also: the order of the writes, what is put back when the call never comes, the page of the app's own freed only
once the screen no longer aims into it, the repair of a setup left behind (the medallion's index taken out with it),
and every refusal before anything is written. No game has to run; nothing of the real one is touched.

  test_medaltravel.py     runs every check; exit code 1 if one fails
"""
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import fasttravel as ft    # noqa: E402
import test_fasttravel as tf   # noqa: E402
from test_fasttravel import (BASE, G_ARG, G_TARGET, HELPER_POS, REAL_VT, RET_SLOT7, SCREEN_AT, SLOTS, STUB,   # noqa: E402
                             ENTRIES, build_game, driving, first, nested, q)
from testkit import check, done, patched   # noqa: E402

# The record (docs/RESEARCH.md "Travel to a Travel Medallion"), written out again here.
THUNK = 0x283340C
THUNK_WORDS = bytes.fromhex('087c40f9c80000b4080040f9e303022a22800191046d40f980001fd6c0035fd6')
GUARD, SLOT, GAP = 0xF8, 27, 0x60
POSE_FN = 0x1FD1470
POSE_WORDS = bytes.fromhex('082040f91f01003901000014')
MEDAL_AT = 0x150
PAGE_AT = 0x600000000
SENTINEL = 0x5EE17E1A5EE17E1A
POS, ROT = (4115.968, 211.444, -2692.369), (0.0, -1.0834941, 0.0)     # slot 0's medallion, as the save holds it


class PoseFrames(tf.Frames):
    """The made-up game's frames, which once armed play slot 7 as the game would: through the vtable the screen
    holds at that moment, to whatever the stub's target is, and, for the thunk, its guard and its slot 27."""

    calls = None

    def read(self, addr, size):
        if self.ticking:
            n = struct.unpack('<I', tf.Memory.read(self, tf.LISTS_AT + 0x68, 4))[0]
            self.put(tf.LISTS_AT + 0x68, struct.pack('<I', (n + 1) & 0xFFFFFFFF))
        if self.armed:
            self.armed -= 1
            if not self.armed and self.fire:
                self.frame()
        return tf.Memory.read(self, addr, size)

    def frame(self):
        g = lambda a: struct.unpack('<Q', tf.Memory.read(self, a, 8))[0]   # noqa: E731
        vt = g(SCREEN_AT)
        if g(vt + 7 * 8) != BASE + STUB:
            return
        target, x1 = g(BASE + G_TARGET), g(BASE + G_ARG)
        if target != BASE + THUNK or not g(SCREEN_AT + GUARD):
            return
        fn = g(vt + SLOT * 8)
        self.calls.append((fn, x1))
        if fn == BASE + POSE_FN:
            self.put(g(SCREEN_AT + 0x40), b'\0')
            self.put(SCREEN_AT + HELPER_POS, q(0x1122334455667788))
            self.put(SCREEN_AT + 0x24, tf.Memory.read(self, x1, 12))
            self.put(SCREEN_AT + 0x30, tf.Memory.read(self, x1 + GAP, 12))


def medal_game(index=-1, guard=0, **broken):
    m = build_game(**broken)
    m.__class__ = PoseFrames
    m.calls = []
    m.mem[PAGE_AT] = None                        # (no page until the app asks for one)
    del m.mem[PAGE_AT]
    m.put(BASE + THUNK, bytes(32) if broken.get('thunk') else THUNK_WORDS)
    m.put(BASE + POSE_FN, POSE_WORDS)
    m.put(SCREEN_AT + MEDAL_AT, struct.pack('<i', index))
    m.put(SCREEN_AT + GUARD, q(guard))
    return m


class PoseWriter(tf.Writer):
    def write(self, handle, proc, addr, data):
        tf.Writer.write(self, handle, proc, addr, data)
        if addr == BASE + G_TARGET and bytes(data) == q(BASE + THUNK):
            self.m.armed, self.m.fire = 3, self.fire


class Pages:
    """kernel32's VirtualAllocEx and VirtualFreeEx on the made-up game: a page is a region of its memory, a free
    takes it away (reads of it then fail, as they would) and is recorded with the screen's vtable pointer then."""

    def __init__(self, m):
        self.m, self.allocs, self.frees = m, [], []
        self.real = ft._win32()                  # (the mutex and the rest are the real ones)

    def __getattr__(self, name):
        return getattr(self.real, name)

    def VirtualAllocEx(self, h, at, size, kind, prot):
        self.allocs.append((size, kind, prot))
        self.m.mem[PAGE_AT] = bytearray(size)
        return PAGE_AT

    def VirtualFreeEx(self, h, page, size, kind):
        self.frees.append((page, kind, self.m.u64(SCREEN_AT)))
        self.m.mem.pop(page, None)
        return 1


def run(m, w, *args, **kw):
    pages = Pages(m)
    with nested(*driving(m, w)), patched(ft, _win32=lambda: pages):
        got = ft.go_medallion(*args, **kw)
    return got, pages


def one_travel():
    m = medal_game()
    w = PoseWriter(m)
    name = m.read(SCREEN_AT + tf.NAME_AT, 16)
    got, pages = run(m, w, 0, POS, ROT, deadline=1.0)
    check('a medallion travel is reported as done, its page freed', got.get('ok') is True and got.get('page') == 'freed',
          got)
    check('the game called 1fd1470 once, through the copy', [c[0] for c in m.calls] == [BASE + POSE_FN], m.calls)
    check('it took the medallion\'s position', struct.unpack('<3f', m.read(SCREEN_AT + 0x24, 12))
          == struct.unpack('<3f', struct.pack('<3f', *POS)), m.read(SCREEN_AT + 0x24, 12).hex())
    check('and its rotation, 0x60 after it', struct.unpack('<3f', m.read(SCREEN_AT + 0x30, 12))
          == struct.unpack('<3f', struct.pack('<3f', *ROT)), m.read(SCREEN_AT + 0x30, 12).hex())
    check('the helper holds the medallion\'s index for the arrival', m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', 0))
    check('the name blanked by the game, the rest of it as it was',
          m.read(SCREEN_AT + tf.NAME_AT, 16) == b'\0' + name[1:], m.read(SCREEN_AT + tf.NAME_AT, 16))
    check('the guard word put back', m.u64(SCREEN_AT + GUARD) == 0, hex(m.u64(SCREEN_AT + GUARD)))
    check('the screen has its own vtable back, both words zero',
          m.u64(SCREEN_AT) == BASE + REAL_VT and (m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG)) == (0, 0))
    check('one page asked for, read and write only (MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)',
          pages.allocs == [(0x1000, 0x3000, 0x04)], pages.allocs)
    check('freed once (MEM_RELEASE), after the screen had its own vtable back',
          pages.frees == [(PAGE_AT, 0x8000, BASE + REAL_VT)], pages.frees)

    # The order of the writes.
    swap = first(w, lambda a, d: a == SCREEN_AT and len(d) == 8 and PAGE_AT <= struct.unpack('<Q', d)[0] < PAGE_AT + 0x1000)
    copy = first(w, lambda a, d: a == PAGE_AT)
    harmless = first(w, lambda a, d: a == BASE + G_TARGET and d == q(BASE + RET_SLOT7))
    arg = first(w, lambda a, d: a == BASE + G_ARG and d not in (q(0),))
    armed = [i for i, (a, d, _) in enumerate(w.writes) if a == BASE + G_TARGET and d == q(BASE + THUNK)]
    inputs = [first(w, lambda a, d: a == SCREEN_AT + GUARD and d != q(0)),
              first(w, lambda a, d: a == SCREEN_AT + MEDAL_AT),
              first(w, lambda a, d: a == SCREEN_AT + HELPER_POS and d == q(SENTINEL))]
    back = first(w, lambda a, d: a == SCREEN_AT and d == q(BASE + REAL_VT), swap or 0)
    zero = first(w, lambda a, d: a == BASE + G_TARGET and d == q(0))
    check('the copy, the argument and the harmless target come before the vtable is swapped',
          None not in (copy, arg, harmless, swap) and max(copy, arg, harmless) < swap, (copy, arg, harmless, swap))
    check('the guard, the index and the sentinel are in before the call is armed',
          bool(armed) and None not in inputs and max(inputs) < armed[0], (inputs, armed))
    check('armed exactly once, the next write disarming it',
          len(armed) == 1 and w.writes[armed[0] + 1][:2] == (BASE + G_TARGET, q(BASE + RET_SLOT7)), armed)
    check('the vtable goes back before the target is zeroed', None not in (back, zero) and back < zero, (back, zero))
    # The thunk reads the vtable pointer itself: a frame caught between the stub and that load must still find the
    # page's copy, so the vtable goes back only a settle (three frames or more) after the target was made harmless.
    gap = w.writes[back][2] - w.writes[armed[0] + 1][2] if armed and back is not None else 0
    check('the vtable goes back only after a settle once the target is harmless (the thunk reads it itself)',
          gap >= 0.05, gap)
    vt = struct.unpack('<Q', w.writes[swap][1])[0] if swap is not None else 0
    c = w.writes[copy][1] if copy is not None else b''
    o = vt - PAGE_AT
    slot = lambda i: c[o + 8 * i:o + 8 * i + 8]    # noqa: E731
    check('the copy in the page: the stub at slot 7, 1fd1470 at slot 27',
          slot(7) == q(BASE + STUB) and slot(SLOT) == q(BASE + POSE_FN), (slot(7).hex(), slot(SLOT).hex()))
    check('  every other slot of the class as the real vtable has it, and 19 and 20 zero',
          all(slot(i) == q(BASE + e) for i, e in enumerate(ENTRIES) if i != 7) and slot(19) == slot(20) == q(0))
    check('  the two words before it as the real one has them', c[o - 16:o] == bytes(16))


def failures():
    # A game that never calls: nothing of the app's left in it.
    m = medal_game()
    w = PoseWriter(m, fire=False)
    head = m.read(SCREEN_AT + HELPER_POS, 8)
    got, pages = run(m, w, 1, POS, ROT, deadline=0.2)
    check('a game that never calls: reported, page freed',
          got.get('why') == 'the game did not take it' and got.get('page') == 'freed', got)
    check('  the index, the sentinel and the guard put back',
          m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', -1) and m.read(SCREEN_AT + HELPER_POS, 8) == head
          and m.u64(SCREEN_AT + GUARD) == 0)

    # A call that lands during the unwind (a frame that had loaded the target before the disarm, finishing after the
    # last look before it): counted as the travel it is, and nothing of it undone.
    m = medal_game()
    w = PoseWriter(m, fire=False)
    inner = w.write

    def late(handle, proc, addr, data):
        if addr == SCREEN_AT and bytes(data) == q(BASE + REAL_VT):
            arg = m.u64(BASE + G_ARG)
            m.put(SCREEN_AT + HELPER_POS, q(0x1122334455667788))
            m.put(SCREEN_AT + 0x24, m.read(arg, 12))
            m.put(SCREEN_AT + 0x30, m.read(arg + GAP, 12))
        inner(handle, proc, addr, data)
    w.write = late
    got, _ = run(m, w, 0, POS, ROT, deadline=0.2)
    check('a call that lands during the unwind is reported as the travel it is',
          got.get('ok') is True and got.get('page') == 'freed', got)
    check('  and its index and what the game wrote in the helper are left as the game has them',
          m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', 0) and m.u64(SCREEN_AT + HELPER_POS) == 0x1122334455667788,
          (m.read(SCREEN_AT + MEDAL_AT, 4).hex(), hex(m.u64(SCREEN_AT + HELPER_POS))))

    # The guard is what the thunk tests: a game whose guard word the app did not set would never call. Played here
    # by a game that clears it again at once (the check below would fail if the app forgot it).
    m = medal_game(guard=0x4141)
    w = PoseWriter(m)
    got, _ = run(m, w, 0, POS, ROT, deadline=1.0)
    check('a guard word that was set before is put back as it was', got.get('ok') and m.u64(SCREEN_AT + GUARD) == 0x4141,
          hex(m.u64(SCREEN_AT + GUARD)))

    # The put-back of the vtable pointer failing (the game went away part of the way): the page must stay, since
    # the screen still aims into it; the next attempt's repair finds it by its magic.
    m = medal_game()
    w = PoseWriter(m)
    inner = w.write

    def lose_restore(handle, proc, addr, data):
        if addr == SCREEN_AT and bytes(data) == q(BASE + REAL_VT):
            raise OSError('the game went away')
        inner(handle, proc, addr, data)
    w.write = lose_restore
    got, pages = run(m, w, 0, POS, ROT, deadline=1.0)
    check('the vtable not put back: reported, and the page the screen aims into is not freed',
          got.get('why') == 'the game could not be written' and got.get('page') == 'kept' and not pages.frees
          and m.u64(SCREEN_AT) == PAGE_AT + ft.PAGE_VT and PAGE_AT in m.mem, (got, pages.frees))

    # Refusals before anything is written.
    for label, args, kw, word in (
            ('an index past the three medallions', (3, POS, ROT), {}, 'no such place'),
            ('a position that is not a number', (0, (math.nan, 0, 0), ROT), {}, 'no such place'),
            ('a position past 10,000 units', (0, (12000.0, 0, 0), ROT), {}, 'no such place'),
            ('a rotation past 7 radians', (0, POS, (0, 9.0, 0)), {}, 'no such place'),
            ('a rotation of two numbers', (0, POS, (0, 1.0)), {}, 'no such place')):
        m = medal_game()
        w = PoseWriter(m)
        got, pages = run(m, w, *args, **kw)
        check('refused, nothing written: %s' % label, word in got.get('why', '') and not w.writes and not pages.allocs,
              got)
    for label, game, word in (('the thunk not the measured code', dict(thunk=True), 'not the measured one'),
                              ('an index the game wrote for its own travel', dict(index=2), 'already travelling')):
        m = medal_game(**game)
        w = PoseWriter(m)
        got, pages = run(m, w, 0, POS, ROT, deadline=0.2)
        check('refused, nothing written: %s' % label, word in got.get('why', '') and not w.writes and not pages.allocs,
              got)
    m = medal_game()
    m.start = 0x100000000000                     # a game read through a window of its own (memprobe.GuestProc)
    w = PoseWriter(m)
    got, pages = run(m, w, 0, POS, ROT, deadline=0.2)
    check('a game read through a window of its own: refused before a page is asked for',
          'not been measured' in got.get('why', '') and not pages.allocs, (got, pages.allocs))


def left_page(m, vt_in_page=True, target=BASE + THUNK):
    """A medallion travel's setup as an attempt that died leaves it: the page with its magic and copy, the index and
    the sentinel in the helper, the words set."""
    m.mem[PAGE_AT] = bytearray(0x1000)
    copy = ft.PAGE_MAGIC + bytes(16) + b''.join(q(BASE + e) for e in ENTRIES)
    m.put(PAGE_AT, copy)
    m.put(PAGE_AT + ft.PAGE_VT + 7 * 8, q(BASE + STUB))
    if vt_in_page:
        m.put(SCREEN_AT, q(PAGE_AT + ft.PAGE_VT))
    m.put(BASE + G_TARGET, q(target))
    m.put(BASE + G_ARG, q(PAGE_AT + ft.PAGE_POS))
    m.put(SCREEN_AT + MEDAL_AT, struct.pack('<i', 1))
    m.put(SCREEN_AT + HELPER_POS, q(SENTINEL))
    m.put(SCREEN_AT + GUARD, q(1))


def recovery():
    for label, kw in (('the screen still aiming into the page', {}),
                      ('the vtable already back, the argument still naming the page (died in the settle)',
                       dict(vt_in_page=False, target=BASE + RET_SLOT7))):
        m = medal_game()
        left_page(m, **kw)
        w = PoseWriter(m)
        pages = Pages(m)
        with nested(*driving(m, w)), patched(ft, _win32=lambda: pages):
            fixed = ft.recover()
        check('a medallion setup left behind is repaired: %s' % label, fixed is True)
        check('  the vtable back, both words zero', m.u64(SCREEN_AT) == BASE + REAL_VT
              and (m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG)) == (0, 0))
        check('  the index taken out', m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', -1))
        check('  the thunk\'s guard word 0 again', m.u64(SCREEN_AT + GUARD) == 0, hex(m.u64(SCREEN_AT + GUARD)))
        check('  the page freed, after the vtable was back', pages.frees == [(PAGE_AT, 0x8000, BASE + REAL_VT)],
              pages.frees)

    # An index left alone (the attempt died after its unwind): taken out at the next travel, which then goes.
    m = medal_game(index=1)
    m.put(SCREEN_AT + HELPER_POS, q(SENTINEL))
    w = PoseWriter(m)
    got, _ = run(m, w, 0, POS, ROT, deadline=1.0)
    check('an index of the app\'s left behind (the sentinel beside it): cleared, and the travel goes',
          got.get('ok') is True and m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', 0), got)
    # ... and as the app attaches (recover), and before a travel by name: left there, the game's arrival step would
    # move that medallion to wherever the next warp ends.
    m = medal_game(index=1)
    m.put(SCREEN_AT + HELPER_POS, q(SENTINEL))
    w = PoseWriter(m)
    with nested(*driving(m, w)):
        fixed = ft.recover()
    check('  recover takes an index left alone out too', fixed is True
          and m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', -1), m.read(SCREEN_AT + MEDAL_AT, 4).hex())
    m = build_game()
    m.put(SCREEN_AT + MEDAL_AT, struct.pack('<i', 1))
    m.put(SCREEN_AT + HELPER_POS, q(SENTINEL))
    w = tf.Writer(m)
    with nested(*driving(m, w)):
        got = ft.go('StartPos_CDungeon133', deadline=1.0)
    check('  so does a travel by name, which then goes', got.get('ok') is True
          and m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', -1), (got, m.read(SCREEN_AT + MEDAL_AT, 4).hex()))
    # An index the game wrote for its own travel (no sentinel beside it) is the game's: left alone.
    m = medal_game(index=2)
    w = PoseWriter(m)
    with nested(*driving(m, w)):
        fixed = ft.recover()
    check('  an index without the sentinel is the game\'s: left alone', fixed is False and not w.writes
          and m.read(SCREEN_AT + MEDAL_AT, 4) == struct.pack('<i', 2))

    # A page that is not the app's (no magic) is not touched.
    m = medal_game()
    m.mem[PAGE_AT] = bytearray(0x1000)
    m.put(SCREEN_AT, q(PAGE_AT + ft.PAGE_VT))
    w = PoseWriter(m)
    pages = Pages(m)
    with nested(*driving(m, w)), patched(ft, _win32=lambda: pages):
        check('a vtable pointer into memory without the app\'s magic is not repaired',
              ft.recover() is False and not w.writes and not pages.frees, (w.writes[:2], pages.frees))


class MedalLive(tf.Live):
    """livegame.LIVE with the medallions' arrays as the game holds them (MapData.IconData's medallion member)."""

    def __init__(self, arrays, **kw):
        tf.Live.__init__(self, **kw)
        self.arrays = arrays

    def field_array(self, typ, h):
        return self.arrays.get((typ, h))


def server():
    """livedata.travel_to for a medallion (key Medallion<i>): the game's own Pos and Rot of that one sent, and every
    refusal before it: not placed, no Purah Pad travel, an array that cannot be read, and the other travel points'
    refusals (a menu open, a load) as they are."""
    import appstate
    import health
    import livedata
    import livegame
    import savefields
    PAD = 0x0B0B
    placed = [0, -1, -1]
    pos = [POS, (-789.05, 123.28, 471.45), (0.0, 0.0, 0.0)]
    rot = [ROT, (0.0, -0.172, 0.0), (0.0, 0.0, 0.0)]
    arrays = {('IntArray', 0xC6DC3B56): placed, ('Vector3Array', 0x636B4637): pos, ('Vector3Array', 0x91DF205D): rot}
    check('the save fields are the record\'s: Pos, Rot and the placed flag',
          (savefields.MEDALLIONS, savefields.MEDALLION_ROT, savefields.MEDALLION_SET) == (0x636B4637, 0x91DF205D, 0xC6DC3B56))
    asked = []

    def fake_medal(i, p, r, deadline=None, pid=None, close_map=None):
        asked.append((i, tuple(p), tuple(r), pid, close_map))
        return {'ok': True, 'why': '', 'ms': 1.0, 'page': 'freed'}

    def fake_go(*a, **k):
        asked.append(('by name',) + a)
        return {'ok': True}
    st = tf.State([])
    st.medallion_travel = {'all': [{'bool': PAD}]}
    cases = [
        ('a medallion not placed', 'Medallion1', {}, {}, 'that place is not unlocked yet'),
        ('the Purah Pad\'s travel not had', 'Medallion0', {'fields': {PAD: 0}}, {}, 'that place is not unlocked yet'),
        ('the Purah Pad\'s travel unreadable', 'Medallion0', {'fields': {}}, {},
         'the app cannot tell whether that place is unlocked'),
        ('the medallions unreadable', 'Medallion0', {}, {'arrays': {}}, 'the app cannot tell whether that place is unlocked'),
        ('a fourth medallion', 'Medallion3', {}, {}, 'that is not a place'),
        ('a loading screen up', 'Medallion0', {'load': {'on': True}}, {}, 'the game is loading'),
        ("the title screen's own map", 'Medallion0', {'where': 'TitleScene'}, {}, 'Link is somewhere the app will not travel from'),
        ('the inventory open', 'Medallion0', {'menu': 'the inventory'}, {}, 'a menu is open: the inventory')]
    with patched(health, _log=lambda text: None, note_failure=lambda name, e: None), \
            patched(health, _HEALTH=dict(health._HEALTH, travel=[])), \
            patched(ft, go_medallion=fake_medal, go=fake_go), patched(appstate, STATE=st):
        for label, key, live, extra, code in cases:
            live = dict({'fields': {PAD: 1}}, **live)
            menu = live.pop('menu', None)
            lv = MedalLive(extra.get('arrays', arrays), **live)
            asked.clear()
            with patched(livegame, LIVE=lv), patched(livedata, menu_open=lambda: menu):
                got = livedata.travel_to({'key': key})
            check('medallion refused: %s' % label, got.get('code') == code and not asked, (got.get('code'), asked))
        asked.clear()
        with patched(livegame, LIVE=MedalLive(arrays, fields={PAD: 1})), patched(livedata, menu_open=lambda: None):
            got = livedata.travel_to({'key': 'Medallion0'})
        check('a placed medallion, the Purah Pad\'s travel had: its own Pos and Rot sent, by index, on the game read',
              got.get('ok') is True and asked == [(0, POS, ROT, tf.PID, None)], (got, asked))
        check('  recorded by its name for the report', got.get('name') == 'Travel Medallion 1'
              and health._HEALTH['travel'][-1].get('key') == 'Medallion0', health._HEALTH['travel'][-1:])
        asked.clear()
        with patched(livegame, LIVE=MedalLive(arrays, fields={PAD: 1}, where='Dungeon031')), patched(livedata, menu_open=lambda: None):
            got = livedata.travel_to({'key': 'Medallion0'})
        check('  from inside a shrine too', got.get('ok') is True and asked == [(0, POS, ROT, tf.PID, None)], (got, asked))
        asked.clear()
        closing = {'flag': 1}
        with patched(livegame, LIVE=MedalLive(arrays, fields={PAD: 1})), \
                patched(livedata, menu_open=lambda: 'the map', map_close_plan=lambda: (closing, None, '')):
            got = livedata.travel_to({'key': 'Medallion0'})
        check('  with the map open: the plan to close it given', asked == [(0, POS, ROT, tf.PID, closing)], asked)
    # The page's flag for it: travel_open's 'medallion', the importer's test read as the others are.
    import savestate
    ss = savestate.SaveState.__new__(savestate.SaveState)
    ss.travel_tests, ss.medallion_travel = {3: {'bool': 0x77}}, {'all': [{'bool': PAD}]}
    got = ss.travel_open(lambda h: {PAD: 1, 0x77: 0}.get(h), lambda h: None, set())
    check('travel_open reports the medallions\' Travel beside the icons\'', got == {3: '0', 'medallion': '1'}, got)
    ss.medallion_travel = None
    got = ss.travel_open(lambda h: {PAD: 1, 0x77: 0}.get(h), lambda h: None, set())
    check('  and nothing for them when the importer found no test (another build)', got == {3: '0'}, got)
    import mapmarks
    got = mapmarks.medallion_spots(pos, [-1, 0, 0])
    check('each medallion on the map carries its index in the arrays', [m['i'] for m in got] == [1, 2], got)


def layout():
    for name, want in (('THUNK', THUNK), ('THUNK_WORDS', THUNK_WORDS), ('THUNK_GUARD', GUARD), ('THUNK_SLOT', SLOT),
                       ('ROT_GAP', GAP), ('POSE_FN', POSE_FN), ('POSE_WORDS', POSE_WORDS), ('MEDAL_AT', MEDAL_AT)):
        check('the module holds the measured %s' % name, getattr(ft, name) == want, getattr(ft, name))
    end = ft.PAGE_VT + (SLOT + 1) * 8
    check('the copy in the page ends before the position', end <= ft.PAGE_POS, hex(end))
    check('and the rotation ends inside the page', ft.PAGE_POS + GAP + 12 <= ft.PAGE, ft.PAGE_POS + GAP + 12)
    check('the slots the class has (19) are all copied', SLOTS == ft.SLOTS)


if __name__ == '__main__':
    layout()
    one_travel()
    failures()
    recovery()
    server()
    raise SystemExit(done())
