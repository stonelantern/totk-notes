"""Checks app/fasttravel.py on a made-up game: the gate that must refuse before anything is written, the recovery of
a setup left behind by an attempt that died, and one travel from arming to everything being put back. No game has to
run, and nothing of the real one is touched.

The made-up game is laid out as the measured build is (docs/RESEARCH.md "Fast travel from the app (route A)"), and
its "frames" are played by the writer: when the app arms, the fake game writes over the sentinel on the next write,
which is what `1fd147c` does first thing. That is how a travel is made to happen here without one.

  test_fasttravel.py     runs every check; exit code 1 if one fails
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import builds              # noqa: E402
import fasttravel as ft    # noqa: E402
import livedata            # noqa: E402
import livegame            # noqa: E402
import loadingfade as lf   # noqa: E402
import gamecode           # noqa: E402
import livestamps as ls    # noqa: E402
import memprobe as mp      # noqa: E402
from testkit import Memory, check, done, patched   # noqa: E402

BASE = 0x7000000000
SCREEN_AT = 0x100000000
MGR = 0x200000000
LISTS_AT = 0x300000000
SEQ = 0x400000000
VT_ENTRIES = [0x1000 + 8 * i for i in range(ft.SLOTS)]


class Frames(Memory):
    """Memory that plays the game's frames. Once the app has armed, the next few reads go by and then the helper is
    filled, which is what 1fd147c does first thing -- the app is spinning on reads at that point, not writing, so
    this is where a frame has to happen."""

    armed = 0
    fire = True
    ticking = True        # the game is drawing: the job's counter moves, which is how fasttravel.drawing tells

    def read(self, addr, size):
        if self.ticking:
            n = struct.unpack('<I', Memory.read(self, LISTS_AT + 0x68, 4))[0]
            self.put(LISTS_AT + 0x68, struct.pack('<I', (n + 1) & 0xFFFFFFFF))
        if self.armed:
            self.armed -= 1
            if not self.armed and self.fire:
                self.put(SCREEN_AT + ft.HELPER_POS, struct.pack('<Q', 0x1122334455667788))
        return Memory.read(self, addr, size)


def build_game(**broken):
    """A game laid out as the measured one, with one thing broken when asked (the gate's checks, one at a time)."""
    m = Frames({BASE: 0x3B00000, SCREEN_AT: 0x400, MGR: 0x300, LISTS_AT: 0x100, SEQ: 0x200})
    q = lambda a, v: m.put(a, struct.pack('<Q', v))
    # the screen manager: *(*(UIMGR)) -> manager, +0x1e8 -> screens, +0x50 count, +0x58 the array
    q(BASE + ft.UIMGR, MGR + 0x200)
    q(MGR + 0x200, MGR)
    q(MGR + 0x1E8, MGR + 0x100)
    m.put(MGR + 0x100 + 0x50, struct.pack('<I', 0x37))
    q(MGR + 0x100 + 0x58, MGR + 0x180)
    q(MGR + 0x180 + ft.SCREEN * 8, SCREEN_AT)
    # the screen: its vtable, its name holder and capacity
    q(SCREEN_AT, BASE + (0x2000 if broken.get('vtable') else ft.REAL_VT))
    for i, e in enumerate(VT_ENTRIES):
        q(BASE + ft.REAL_VT + 8 * i, BASE + e)
    q(BASE + ft.REAL_VT + 7 * 8, BASE + (0x1234 if broken.get('slot7') else ft.RET_SLOT7))
    q(BASE + ft.REAL_VT + 19 * 8, 1 if broken.get('more_slots') else 0)
    q(BASE + ft.REAL_VT + 20 * 8, 0)
    q(SCREEN_AT + 0x40, SCREEN_AT + (0x50 if broken.get('holder') else ft.NAME_AT))
    m.put(SCREEN_AT + 0x48, struct.pack('<I', 0x100))
    # the stub's own instructions, the two globals it reads, and the start-position root
    m.put(BASE + ft.STUB, bytes(28) if broken.get('stub') else ft.STUB_WORDS)
    q(BASE + ft.G_TARGET, 0x1234 if broken.get('globals') else 0)
    q(BASE + ft.G_ARG, 0)
    q(BASE + ft.STARTPOS_ROOT, 0 if broken.get('no_save') else MGR)
    # the per-frame lists: the long one at +0x2e with its count at +0x67
    q(BASE + ft.LISTS, LISTS_AT + 0x80)
    q(LISTS_AT + 0x80, LISTS_AT)
    ids = bytes() if broken.get('off_list') else bytes([ft.SCREEN])
    m.put(LISTS_AT + 0x2E, ids)
    m.put(LISTS_AT + 0x67, bytes([len(ids)]))
    m.ticking = not broken.get('not_drawing')
    q(BASE + ft.SEQ_MGR, SEQ + 0x100)
    q(SEQ + 0x100, SEQ)
    return m


class Writer:
    """Stands in for livestamps' handle. Each write goes into the memory; once the app has armed, the next write is
    taken as a frame having passed and the game fills the helper, as 1fd147c does."""

    def __init__(self, m, fire=True):
        self.m, self.fire, self.armed, self.writes = m, fire, False, []

    def write(self, handle, proc, addr, data):
        self.m.put(addr, data)
        self.writes.append((addr, bytes(data)))
        if addr == BASE + ft.G_TARGET and data == struct.pack('<Q', BASE + ft.TRAVEL_FN):
            self.m.armed, self.m.fire = 3, self.fire


def with_game(m, fire=True):
    w = Writer(m, fire)
    return w, patched(mp, Proc=lambda pid: m, pid_of=lambda *a, **k: 4242), \
        patched(gamecode, main_base=lambda p: BASE), \
        patched(builds, is_base=lambda p, b: True), \
        patched(ls, open_writer=lambda pid, reader: 1, write=w.write)


def run():
    # the gate must refuse every way it can, one at a time
    for broken, word in (('vtable', 'as the app left it'), ('slot7', 'empty slot'), ('more_slots', 'more methods'),
                         ('holder', 'somewhere else'), ('stub', 'not the measured one'),
                         ('globals', 'words the app borrows'), ('no_save', 'no save'), ('off_list', 'not drawing')):
        m = build_game(**{broken: True})
        w, *ctx = with_game(m)
        with ctx[0], ctx[1], ctx[2], ctx[3]:
            why = ft.why_not()
        check('the gate refuses: %s' % broken, why is not None and word in (why or ''), why)
        check('nothing was written: %s' % broken, not w.writes, w.writes)

    # a sound game: the gate passes and nothing has been written
    m = build_game()
    w, *ctx = with_game(m)
    with ctx[0], ctx[1], ctx[2], ctx[3]:
        check('the gate passes on a sound game', ft.why_not() is None, ft.why_not())
        check('still nothing written', not w.writes, w.writes)

        # one travel: it fires, and everything is put back
        tail, head = m.read(SCREEN_AT + ft.COPY, 0xB8), m.read(SCREEN_AT + ft.HELPER_POS, 8)
        with patched(ft, names=lambda romfs=None: {'StartPos_CDungeon133'}):
            got = ft.go('StartPos_CDungeon133', deadline=1.0)
        check('the travel is reported as done', got.get('ok') is True, got)
        check('the screen keeps its own vtable', m.u64(SCREEN_AT) == BASE + ft.REAL_VT, hex(m.u64(SCREEN_AT)))
        check('both borrowed words are zero again',
              (m.u64(BASE + ft.G_TARGET), m.u64(BASE + ft.G_ARG)) == (0, 0), 'not zero')
        check('the name buffer tail is as it was', m.read(SCREEN_AT + ft.COPY, 0xB8) == tail, 'changed')
        check('the helper is left as the game wrote it', m.read(SCREEN_AT + ft.HELPER_POS, 8) != head, 'untouched')
        # the one-shot: the target global is armed once and disarmed before anything else
        armed = [i for i, (a, d) in enumerate(w.writes)
                 if a == BASE + ft.G_TARGET and d == struct.pack('<Q', BASE + ft.TRAVEL_FN)]
        check('the travel call is armed exactly once', len(armed) == 1, armed)
        check('the next write after arming disarms it',
              w.writes[armed[0] + 1][0] == BASE + ft.G_TARGET
              and w.writes[armed[0] + 1][1] != struct.pack('<Q', BASE + ft.TRAVEL_FN), w.writes[armed[0] + 1])

        # The order of the writes, which is what keeps the game alive: a review found that checking only the state
        # at the end let every ordering bug through (the copy without the stub in slot 7, the vtable swapped while
        # the target was still null, the globals zeroed before the vtable went back).
        def first(pred, start=0):
            return next((i for i in range(start, len(w.writes)) if pred(*w.writes[i])), None)

        q = lambda v: struct.pack('<Q', v)
        copy = first(lambda a, d: a == SCREEN_AT + ft.COPY and len(d) > 0x40)
        swap = first(lambda a, d: a == SCREEN_AT and d == q(SCREEN_AT + ft.VPTR))
        harmless = first(lambda a, d: a == BASE + ft.G_TARGET and d == q(BASE + ft.RET_SLOT7))
        arg = first(lambda a, d: a == BASE + ft.G_ARG and d == q(SCREEN_AT + 0x40))
        named = first(lambda a, d: a == SCREEN_AT + ft.NAME_AT and d.startswith(b'StartPos_'))
        back = first(lambda a, d: a == SCREEN_AT and d == q(BASE + ft.REAL_VT), swap or 0)
        zero_t = first(lambda a, d: a == BASE + ft.G_TARGET and d == q(0))
        zero_a = first(lambda a, d: a == BASE + ft.G_ARG and d == q(0))
        check('the copy put in has the stub at slot 7',
              copy is not None and w.writes[copy][1][16 + 7 * 8:16 + 8 * 8] == q(BASE + ft.STUB),
              None if copy is None else w.writes[copy][1][16 + 7 * 8:16 + 8 * 8].hex())
        check('the stub has somewhere harmless to land before the vtable is swapped',
              None not in (harmless, swap) and harmless < swap, (harmless, swap))
        check('the argument is set before the vtable is swapped', None not in (arg, swap) and arg < swap, (arg, swap))
        check('the name is in place before the call is armed',
              None not in (named, armed and armed[0]) and named < armed[0], (named, armed))
        check('the vtable goes back before either word is zeroed',
              None not in (back, zero_t, zero_a) and back < zero_t and back < zero_a, (back, zero_t, zero_a))
        check('the target is made harmless again before it is zeroed',
              w.writes[zero_t - 1][0] != BASE + ft.G_TARGET or w.writes[zero_t - 1][1] != q(BASE + ft.TRAVEL_FN),
              w.writes[zero_t - 1])

    # a game that never calls: the app gives up, puts the sentinel back and says so
    m = build_game()
    w, *ctx = with_game(m, fire=False)
    with ctx[0], ctx[1], ctx[2], ctx[3]:
        head = m.read(SCREEN_AT + ft.HELPER_POS, 8)
        with patched(ft, names=lambda romfs=None: {'StartPos_CDungeon133'}):
            got = ft.go('StartPos_CDungeon133', deadline=0.2)
        check('a game that never calls is reported, not hung', got.get('ok') is False, got)
        check('the sentinel is taken out again', m.read(SCREEN_AT + ft.HELPER_POS, 8) == head, 'left behind')
        check('the screen keeps its own vtable after a failure', m.u64(SCREEN_AT) == BASE + ft.REAL_VT, 'swapped')

    # a write that fails part of the way through: the game must still come out as it went in
    m = build_game()
    w, *ctx = with_game(m)
    before = (m.u64(SCREEN_AT), m.read(SCREEN_AT + ft.COPY, 0xB8), m.u64(BASE + ft.G_TARGET), m.u64(BASE + ft.G_ARG))
    boom = {'n': 0}
    real_write = w.write

    def flaky(handle, proc, addr, data):
        boom['n'] += 1
        if boom['n'] == 5:            # part way through setting up, with the copy and the globals already written
            raise OSError('the game went away')
        return real_write(handle, proc, addr, data)

    w.write = flaky
    with ctx[0], ctx[1], ctx[2], patched(ls, open_writer=lambda pid, reader: 1, write=flaky):
        with patched(ft, names=lambda romfs=None: {'StartPos_CDungeon133'}):
            got = ft.go('StartPos_CDungeon133', deadline=0.2)
    check('a write that fails is reported', got.get('ok') is False and 'could not be written' in got.get('why', ''), got)
    check('and the game is left as it was',
          (m.u64(SCREEN_AT), m.read(SCREEN_AT + ft.COPY, 0xB8), m.u64(BASE + ft.G_TARGET), m.u64(BASE + ft.G_ARG)) == before,
          'changed')

    # a game that will not start drawing: the app tries to bring it forward and then refuses, writing nothing
    m = build_game(not_drawing=True)
    w, *ctx = with_game(m)
    with ctx[0], ctx[1], ctx[2], ctx[3]:
        check('the gate itself does not mind a game that is not drawing', ft.why_not() is None, ft.why_not())
        with patched(ft, names=lambda romfs=None: {'StartPos_CDungeon133'}):
            got = ft.go('StartPos_CDungeon133', deadline=0.2)
        check('a game that is not drawing is refused, and not forced forward',
              got.get('ok') is False and 'not in front' in got.get('why', ''), got)
        check('and nothing was written to it', not w.writes, w.writes[:3])

    # a name too long for the buffer is refused before anything is opened
    with patched(ft, names=lambda romfs=None: {'StartPos_' + 'x' * ft.NAME_LIMIT}):
        got = ft.go('StartPos_' + 'x' * ft.NAME_LIMIT)
    check('a name that would reach the copy is refused', got.get('ok') is False and 'too long' in got.get('why', ''), got)

    # recovery: a setup left behind by an attempt that died is repaired, not refused
    m = build_game()
    m.put(SCREEN_AT, struct.pack('<Q', SCREEN_AT + ft.VPTR))
    m.put(BASE + ft.G_TARGET, struct.pack('<Q', BASE + ft.TRAVEL_FN))
    m.put(BASE + ft.G_ARG, struct.pack('<Q', SCREEN_AT + 0x40))
    w, *ctx = with_game(m)
    with ctx[0], ctx[1], ctx[2], ctx[3]:
        check('recovery reports it repaired something', ft.recover() is True)
        check('the screen has its own vtable back', m.u64(SCREEN_AT) == BASE + ft.REAL_VT, hex(m.u64(SCREEN_AT)))
        check('both words are zero again', (m.u64(BASE + ft.G_TARGET), m.u64(BASE + ft.G_ARG)) == (0, 0))
        check('a sound game needs no recovery', ft.recover() is False)

    # a name the game does not have is refused before anything is opened
    with patched(ft, names=lambda romfs=None: {'StartPos_CDungeon133'}):
        check('an unknown place is refused', ft.go('StartPos_Nowhere').get('why') == 'the game has no such place')


UI = 0x500000000


def menus():
    """livedata.menu_open on a made-up UI manager: the table, the lookup and the state byte laid out as the game
    has them, with the screen ids measured by driving the real one. What the live game cannot show here is a menu
    actually open -- three attempts to catch one found none -- so the states are set by hand instead."""
    m = Memory({UI: 0x4000})   # room for six screen objects 0x200 apart from +0x600
    q = lambda a, v: m.put(a, struct.pack('<Q', v))
    mgr, table, look, entries = UI, UI + 0x200, UI + 0x300, UI + 0x400
    q(mgr + lf.MGR_TABLE, table)
    q(mgr + lf.MGR_LOOKUP, look)
    q(look + lf.LOOK_ENTRIES, entries)
    m.put(look + lf.LOOK_CAPACITY, struct.pack('<I', 16))
    ids = sorted(livedata.MENU_SCREENS)
    screens = {}
    for n, ident in enumerate(ids):
        i = ident % 16
        while struct.unpack('<I', m.read(entries + i * 8, 4))[0]:     # open addressing, as the game's own lookup
            i = (i + 1) % 16
        m.put(entries + i * 8, struct.pack('<II', ident, n))
        screens[ident] = UI + 0x600 + n * 0x200
        q(table + 8 * n, screens[ident])
    var = UI + 0xF0
    q(var, mgr)

    class Scr:
        pass
    scr = Scr()
    scr.var = var

    def state(ident, v):
        m.put(screens[ident] + lf.SCREEN_STATE, bytes([v]))

    with patched(livegame, LIVE=livegame.LIVE):
        with patched(livegame.LIVE, loading=scr, proc=m):
            check('nothing open: no menu', livedata.menu_open() is None, livedata.menu_open())
            state(0x6735FEF9, 2)
            check('the frame alone: a menu', livedata.menu_open() == 'a menu', livedata.menu_open())
            state(0xB35060D5, 2)
            check('the frame and a map tab: the map', livedata.menu_open() == 'the map', livedata.menu_open())
            state(0xB35060D5, 0)
            state(0xEF4DD7AE, 1)        # 1 is opening, which counts as up
            check('an inventory tab opening: the inventory', livedata.menu_open() == 'the inventory',
                  livedata.menu_open())
            state(0xEF4DD7AE, 3)        # 3 is closing, which also counts
            check('a tab closing still counts as up', livedata.menu_open() is not None, livedata.menu_open())
            state(0xEF4DD7AE, 0)
            state(0x6735FEF9, 0)
            check('everything closed: no menu again', livedata.menu_open() is None, livedata.menu_open())
        with patched(livegame.LIVE, loading=None, proc=m):
            check('no UI manager: it says nothing rather than refusing', livedata.menu_open() is None)


if __name__ == '__main__':
    run()
    menus()
    raise SystemExit(done())
