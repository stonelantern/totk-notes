"""Checks app/loadingfade.py (the fast travel loading screen's own frame counters) on a made-up game: no game has to run.

The made-up game has what the code looks for: a few instructions that build the loading screen's id and load the UI
manager through a global (and a decoy that builds only half of it), the manager with its table of screens and the lookup
that maps an id to a place in it (with a collision), and, while a loading screen exists, the screen with its animation
controllers, each pointing at an animation section (`pai1`) that the game's own file holds. Also, where the game's code
is at hand (cache/work/main.bin), that the real 1.4.3 code gives the real global first.

  test_loadingfade.py     runs every check; exit code 1 if one fails
"""
import os
import struct
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import gamecode          # noqa: E402
import loadingfade as lf     # noqa: E402

BASE, HEAP = 0x7000000000, 0x100000000
SLOT, VAR = 0x3960158, 0x3ACF960
MGR, TABLE, LOOK, ENTRIES, SCREEN = (HEAP + o for o in (0x1000, 0x2000, 0x3000, 0x4000, 0x8000))
CTL = {'warp': HEAP + 0xA000, 'change': HEAP + 0xA200, 'out': HEAP + 0xA400}
DECOY_CTL, OTHER_SCREEN = HEAP + 0xA600, HEAP + 0xC000
PANE = {'pan0': HEAP + 0xB000, 'pan1': HEAP + 0xB200, 'root': HEAP + 0xB400}
SEC = {k: (b'pai1' + struct.pack('<IH', 0x40 + i, f) + bytes(range(i, i + 0x30))) for i, (k, f) in enumerate(
    (('warp', 45), ('change', 140), ('out', 30)))}
SEC_AT = {'warp': HEAP + 0x20000, 'change': HEAP + 0x20400, 'out': HEAP + 0x20800}
DECOY_SEC = HEAP + 0x20C00
INDEX, COUNT, CAPACITY = 7, 20, 11


class Mem:
    """What memprobe.Proc is to the code: read / u64 over a few made-up blocks."""

    def __init__(self):
        self.blocks = {}

    def put(self, addr, data):
        self.blocks[addr] = bytearray(data)

    def poke(self, addr, data):
        for start, b in self.blocks.items():
            if start <= addr < start + len(b):
                b[addr - start:addr - start + len(data)] = data
                return
        raise KeyError(hex(addr))

    def read(self, addr, size):
        for start, b in self.blocks.items():
            if start <= addr and addr + size <= start + len(b):
                return bytes(b[addr - start:addr - start + size])
        return None

    def u64(self, addr):
        b = self.read(addr, 8)
        return struct.unpack('<Q', b)[0] if b else None


def make_code(slot, decoy=True, at=98, ins=None):
    """Instructions as the game's: ADRP + LDR of the global, then the movz/movk pair of the id, at index `at` (and, as
    another function has it, only the low half of it, at 200)."""
    if ins is None:
        ins = np.zeros(400, np.uint32)
        ins[:] = 0xD503201F                             # nop
    pc = at * 4
    imm = (slot & ~0xFFF) - (pc & ~0xFFF) >> 12
    ins[at] = 0x90000000 | (imm & 3) << 29 | (imm >> 2) << 5 | 8                       # adrp x8, page
    ins[at + 1] = 0xF9400000 | ((slot & 0xFFF) // 8) << 10 | 8 << 5 | 8                # ldr x8, [x8, #off]
    ins[at + 2] = 0x52800000 | (lf.HASH & 0xFFFF) << 5 | 1                             # mov w1, #lo
    ins[at + 3] = 0x72A00000 | (lf.HASH >> 16) << 5 | 1                                # movk w1, #hi, lsl #16
    if decoy:
        ins[200] = 0x52800000 | (lf.HASH & 0xFFFF) << 5 | 1                            # only the low half: not the id
        ins[201] = 0x72A00000 | 0x123 << 5 | 1
    return ins


def make_game(screen=True):
    m = Mem()
    m.put(BASE + SLOT, struct.pack('<Q', BASE + VAR))
    m.put(BASE + VAR, struct.pack('<Q', MGR))
    mgr = bytearray(0x40)
    struct.pack_into('<I', mgr, lf.MGR_COUNT, COUNT)
    struct.pack_into('<Q', mgr, lf.MGR_TABLE, TABLE)
    struct.pack_into('<Q', mgr, lf.MGR_LOOKUP, LOOK)
    m.put(MGR, mgr)
    look = bytearray(0x40)
    struct.pack_into('<Q', look, lf.LOOK_ENTRIES, ENTRIES)
    struct.pack_into('<I', look, lf.LOOK_CAPACITY, CAPACITY)
    m.put(LOOK, look)
    entries = bytearray(CAPACITY * 8)
    # (another id sits where the loading screen's belongs, so the lookup has to probe on)
    first = lf.HASH % CAPACITY
    struct.pack_into('<II', entries, first * 8, 0x1234, 3)
    struct.pack_into('<II', entries, (first + 1) % CAPACITY * 8, lf.HASH, INDEX)
    m.put(ENTRIES, entries)
    table = bytearray(COUNT * 8)
    struct.pack_into('<Q', table, 3 * 8, OTHER_SCREEN)
    m.put(TABLE, table)
    other = bytearray(0x200)
    struct.pack_into('<Q', other, 0x18, DECOY_CTL)              # reaches a controller of the decoy section only
    m.put(OTHER_SCREEN, other)
    m.put(DECOY_CTL, bytearray(0x120))
    struct.pack_into('<Q', m.blocks[DECOY_CTL], lf.CTL_ANIM, DECOY_SEC)
    for k, sec in SEC.items():
        m.put(SEC_AT[k], sec)
    m.put(DECOY_SEC, SEC['warp'][:-1] + b'\xff')                # the same head, other bytes
    for k, a in PANE.items():
        m.put(a, bytearray(0x120))
        name = lf.NAMED[k]
        m.blocks[a][lf.PANE_NAME:lf.PANE_NAME + len(name)] = name
    struct.pack_into('<2f', m.blocks[PANE['root']], lf.PANE_SIZE, 1920.0, 1080.0)
    for k, a in CTL.items():
        m.put(a, bytearray(0x120))
        struct.pack_into('<Q', m.blocks[a], lf.CTL_ANIM, SEC_AT[k])
    if screen:
        show(m, True)
    return m


def show(m, on):
    """The screen is made (its entry in the table points at it) or freed."""
    if on:
        scr = bytearray(0x300)
        struct.pack_into('<Q', scr, 0x20, MGR)                  # (it points back at the manager, as the game's does)
        struct.pack_into('<Q', scr, 0x28, OTHER_SCREEN)         # and at another screen: not to be followed
        for i, k in enumerate(CTL):
            struct.pack_into('<Q', scr, 0x60 + 8 * i, CTL[k])
        for i, k in enumerate(PANE):
            struct.pack_into('<Q', scr, 0x90 + 8 * i, PANE[k])
        scr[lf.SCREEN_STATE] = 1
        m.put(SCREEN, scr)
        m.poke(TABLE + INDEX * 8, struct.pack('<Q', SCREEN))
    else:
        m.poke(TABLE + INDEX * 8, struct.pack('<Q', 0))


def pane(m, key, x, y):
    m.poke(PANE[key] + lf.PANE_AT, struct.pack('<2f', x, y))


def frame(m, key, f, state=1):
    m.poke(CTL[key] + lf.CTL_FRAME, struct.pack('<fI', f, state))


FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


def ready(scr, secs=3.0):
    t = time.time() + secs
    while scr.status == 'preparing' and time.time() < t:
        time.sleep(0.01)
    return scr.status


def make_screen(m, ins, folder='x'):
    gamecode.text_of = lambda proc, base: ins
    lf.sections_of = lambda f: dict(SEC)
    return lf.Screen(m, BASE, folder)


def test_code():
    ins = make_code(SLOT)
    check('the global is found from the movz/movk of the id', lf.code_slots(ins) == [SLOT], lf.code_slots(ins))
    check('half of the id builds nothing', lf.code_slots(make_code(SLOT, decoy=True)) == [SLOT])
    two = make_code(0x3971690, decoy=False, at=298, ins=make_code(SLOT))      # (a second place, another global)
    got = lf.code_slots(two)
    check('every global asked through is a candidate', SLOT in got and 0x3971690 in got, [hex(x) for x in got])
    check('no code for it: none', lf.code_slots(np.zeros(100, np.uint32)) == [])
    # the lookup, with a collision and a missing id
    m = make_game(screen=False)
    check('the lookup probes past another id', lf.lookup(m.read, ENTRIES, CAPACITY, lf.HASH) == INDEX)
    check('the lookup says none for an id it has not', lf.lookup(m.read, ENTRIES, CAPACITY, 0x55) is None)
    main = os.path.join(HERE, '..', 'cache', 'work', 'main.bin')
    if os.path.exists(main):
        import xref
        real = lf.code_slots(xref.INS)
        check("1.4.3's real code gives the real global first (0x3960158)", real and real[0] == 0x3960158, [hex(x) for x in real])
    else:
        print('skip  (the game code, cache/work/main.bin, is not here)')


def test_screen():
    m = make_game(screen=False)
    scr = make_screen(m, make_code(SLOT))
    check('a screen starts preparing and is then ready to look', ready(scr) == 'looking', scr.status)
    scr.tried = time.perf_counter()
    check('within the pause before the first look at the manager nothing is read', scr.poll() is None and scr.var is None)
    scr.tried = 0.0
    out = scr.poll()
    check('the manager and the entry of the loading screen are found', scr.status == 'ready' and scr.index == INDEX, (scr.status, scr.why))
    check('no loading screen: {on: False}', out == {'on': False}, out)

    show(m, True)
    out = scr.poll()
    check('the screen made: on, state 1, no animation begun', out and out['on'] and out['st'] == 1 and all(out[k] is None for k in lf.ANIMS), out)
    check('its three controllers are found by their animation data (and not the decoy)', sorted(k for k in scr.ctl if k in CTL) == ['change', 'out', 'warp']
          and all(scr.ctl[k] == CTL[k] for k in CTL), scr.ctl)
    check('its two map panes and the layout root are found by their names', all(scr.ctl.get(k) == PANE[k] for k in PANE), scr.ctl)
    check("the layout's size is read from the root pane", out.get('lay') == [1920.0, 1080.0], out)
    pane(m, 'pan0', -12.5, 3.0)
    pane(m, 'pan1', 37.5, -9.0)
    out = scr.poll()
    check("the panes' translations are read, the old map's first", out.get('pan') == [[-12.5, 3.0], [37.5, -9.0]], out)
    pane(m, 'pan1', 500.0, 0.0)
    check('a translation beyond what a pane could have is not taken for one', 'pan' not in scr.poll())
    pane(m, 'pan1', 37.5, -9.0)
    frame(m, 'warp', 0.208)
    m.poke(SCREEN + lf.SCREEN_STATE, bytes([2]))
    out = scr.poll()
    check('an animation that has begun gives its frame; others stay None', out['warp'] == 0.208 and out['change'] is None and out['out'] is None and out['st'] == 2, out)
    check('one tick is not yet proof that the frames rise', scr.confirmed is None)
    frame(m, 'warp', 12.5)
    frame(m, 'change', 0.208)
    out = scr.poll()
    check('the frames follow', out['warp'] == 12.5 and out['change'] == 0.208, out)
    check('rising frames confirm it', scr.confirmed is not None)
    frame(m, 'warp', 45.0, 0)
    out = scr.poll()
    check('an animation at its end keeps its frame', out['warp'] == 45.0, out)
    frame(m, 'out', 3.0)
    scr.poll()
    show(m, False)
    out = scr.poll()
    check('the screen freed: {on: False} again and the travel recorded', out == {'on': False} and len(scr.travels) == 1, (out, scr.travels))
    ev = scr.travels[0]['events']
    check('the timeline has when each began and the screen closed', all(k in ev for k in ('open', 'warp', 'change', 'out', 'closed')), ev)
    check('the report says what was found', any('travel: found change,out,pan0,pan1,root,warp' in l for l in scr.report()), scr.report())
    # the next travel: a new screen at the same place, its frames reset
    show(m, True)
    for k in CTL:
        frame(m, k, 0.0, 0)
    out = scr.poll()
    check('the next screen starts again from nothing', out['on'] and all(out[k] is None for k in lf.ANIMS), out)
    check('and its objects are found through the places the last search found, with no search',
          scr.rec.get('crawls', 0) == 0 and sorted(scr.ctl) == sorted(list(CTL) + list(PANE)), (scr.rec, scr.ctl))
    # a build whose controllers read state 1 from the start, and a frame left at its end by the screen before
    show(m, False)
    scr.poll()
    show(m, True)
    frame(m, 'warp', 0.0, 1)
    frame(m, 'change', 140.0, 0)
    out = scr.poll()
    check('a state word of 1 and a frame left at its end are not a begun animation', out['warp'] is None and out['change'] is None, out)
    frame(m, 'warp', 0.208, 1)
    out = scr.poll()
    check('the first tick is a begun animation', out['warp'] == 0.208 and out['change'] is None, out)
    frame(m, 'change', 0.0, 1)
    frame(m, 'change', 0.208, 1)
    out = scr.poll()
    check('and a left-over frame that is reset and plays is begun', out['change'] == 0.208, out)
    # a controller whose data is not the game's is not matched
    m2 = make_game()
    m2.poke(SEC_AT['warp'] + 20, b'\x77')
    scr2 = make_screen(m2, make_code(SLOT))
    ready(scr2)
    scr2.tried = 0.0
    scr2.poll()
    check('a section that differs from the game file is not taken', 'warp' not in scr2.ctl and 'change' in scr2.ctl, scr2.ctl)


def test_unmatched():
    # a screen whose animations are not the game's (a layout this reads wrongly): said, not waited for
    m = make_game()
    for k in SEC:
        m.poke(SEC_AT[k] + 20, b'\x77')
    scr = make_screen(m, make_code(SLOT))
    ready(scr)
    scr.tried = 0.0
    out = scr.poll()
    for _ in range(10):
        scr.rec['crawled'] = -9
        out = scr.poll()
    check('a screen with none of the animations is not read, and the report says so', out is None and scr.unmatched == 1 and 'animations' in scr.why, (out, scr.unmatched, scr.why))
    check('and a screen without a Warp does not make the app stop looking for the rest', scr.absent == {}, scr.absent)
    # controllers replaced under the same screen (made again while nobody read) are found again
    m = make_game()
    scr = make_screen(m, make_code(SLOT))
    ready(scr)
    scr.tried = 0.0
    scr.poll()
    check('found at first', len([k for k in scr.ctl if k in CTL]) == 3)
    m.poke(CTL['warp'] + lf.CTL_ANIM, struct.pack('<Q', DECOY_SEC))
    scr.poll()
    check('a controller that no longer holds the animation is dropped for a new look', scr.ctl == {})


def test_absent():
    # a build whose screen lacks an animation: searched to the end on two screens, then not waited for
    m = make_game(screen=False)
    m.poke(SEC_AT['change'] + 20, b'\x77')
    scr = make_screen(m, make_code(SLOT))
    ready(scr)
    scr.tried = 0.0
    scr.poll()
    runs = []
    for travel in range(3):
        show(m, True)
        scr.poll()
        for _ in range(12):
            scr.rec['crawled'] = -9
            scr.poll()
        runs.append(scr.rec.get('crawls', 0))
        show(m, False)
        scr.poll()
    check('a missing animation is searched for 8 times on each of two screens, then not at all', runs == [8, 8, 0], runs)
    show(m, True)
    out = scr.poll()
    check('the others are read all the same', out and out['on'] and 'warp' in scr.ctl and 'change' not in scr.ctl and out.get('change') is None, (out, scr.ctl))


def test_unsupported():
    m = make_game()
    scr = make_screen(m, np.zeros(100, np.uint32))
    check("a game whose code never asks for the screen is unsupported, and says why", ready(scr) == 'unsupported' and 'code' in scr.why and scr.poll() is None, (scr.status, scr.why))
    scr = make_screen(m, make_code(SLOT), folder=None)
    check('no game folder: unsupported (the data comes from the game files)', ready(scr) == 'unsupported' and 'folder' in scr.why, scr.why)
    # a manager that is not one (its lookup holds no id): looked for again, and says what it saw
    m = make_game(screen=False)
    m.poke(ENTRIES, bytes(CAPACITY * 8))
    scr = make_screen(m, make_code(SLOT))
    ready(scr)
    scr.tried = 0.0
    check('a table without the screen is not a manager: still looking, with the reason', scr.poll() is None and scr.status == 'looking' and 'no loading screen' in scr.why, (scr.status, scr.why))
    # a game that has not made its manager yet
    m = make_game(screen=False)
    m.poke(BASE + VAR, bytes(8))
    scr = make_screen(m, make_code(SLOT))
    ready(scr)
    scr.tried = 0.0
    check('no manager yet: looking again later', scr.poll() is None and scr.status == 'looking' and 'no manager' in scr.why, scr.why)
    m.poke(BASE + VAR, struct.pack('<Q', MGR))
    check('not asked again within the pause', scr.poll() is None)
    scr.tried = 0.0
    check('and found once it is there', scr.poll() == {'on': False} and scr.status == 'ready')


if __name__ == '__main__':
    test_code()
    test_screen()
    test_unmatched()
    test_absent()
    test_unsupported()
    print(f'{len(FAILED)} failed' if FAILED else 'all passed')
    sys.exit(1 if FAILED else 0)
