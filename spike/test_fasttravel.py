"""Checks app/fasttravel.py and the refusals in app/livedata.py on a made-up game: the gate that must refuse before
anything is written, the program that may be driven at all, the order of the writes that keep the game alive, the
recovery of a setup left behind, and every refusal travel_to makes before a travel. No game has to run, nothing of
the real one is touched, and no file of the app's is written (the log is patched out).

The made-up game is laid out from the measured layout as docs/RESEARCH.md records it, written out again here, and
not from the module's own constants: CLAUDE.md asks for expected values from the measurements, so that a constant
that drifts in the module fails here instead of being built into the test (audit, 2026-12-02). The game's "frames"
are played by its memory: a few reads after the app arms, it fills the helper, as 1fd147c does first thing.

  test_fasttravel.py     runs every check; exit code 1 if one fails
"""
import ast
import gc
import os
import struct
import sys
import time
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import appstate            # noqa: E402
import builds              # noqa: E402
import fasttravel as ft    # noqa: E402
import gamecode            # noqa: E402
import health              # noqa: E402
import livedata            # noqa: E402
import livegame            # noqa: E402
import livestamps as ls    # noqa: E402
import loadingfade as lf   # noqa: E402
import memprobe as mp      # noqa: E402
import savestate           # noqa: E402
from testkit import Memory, check, done, patched, scratch   # noqa: E402

# The measured layout of game 1.4.3 on the main recomp, as docs/RESEARCH.md records it ("Fast travel from the app
# (route A)", gates 1 to 6, and "The sequence, hardened before any write").
UIMGR, SCREEN_ID, REAL_VT, RET_SLOT7 = 0x395DC70, 0x20, 0x36D8F38, 0x1FD146C
STUB, G_TARGET, G_ARG, TRAVEL_FN = 0x609848, 0x3A270E0, 0x3A270E8, 0x1FD1700
STARTPOS_ROOT, LISTS, SEQ_MGR = 0x3961B10, 0x396A928, 0x395DFF8
SLOTS = 19                      # slots 19 and 20 are zero, slot 21 begins another class's vtable
HOLDER, NAME_AT, CAPACITY = 0x40, 0x4C, 0x100
HELPER_POS = 0x18               # the bytes 1fd147c fills, first thing
COPY, VPTR = 0x90, 0xA0         # the copy: two words before the vtable, then its slots; the pointer past the two
# main+0x609848: adrp/add/ldr x2 from +0xe0, adrp/add/ldr x1 from +0xe8, br x2 (read from the image, gate 2)
STUB_WORDS = bytes.fromhex('e8a001d008810391020140f9e8a001d008a10391010140f940001fd6')

BASE = 0x7000000000
SCREEN_AT = 0x100000000
MGR = 0x200000000
LISTS_AT = 0x300000000
SEQ = 0x400000000
PID = 4242
ENTRIES = [0x1000 + 8 * i for i in range(SLOTS)]


def q(v):
    return struct.pack('<Q', v)


def layout_is_the_measured_one():
    """The module's constants against the record: a constant that drifts there must fail here."""
    for name, want in (('UIMGR', UIMGR), ('SCREEN', SCREEN_ID), ('REAL_VT', REAL_VT), ('RET_SLOT7', RET_SLOT7),
                       ('STUB', STUB), ('G_TARGET', G_TARGET), ('G_ARG', G_ARG), ('TRAVEL_FN', TRAVEL_FN),
                       ('STARTPOS_ROOT', STARTPOS_ROOT), ('LISTS', LISTS), ('SEQ_MGR', SEQ_MGR), ('SLOTS', SLOTS),
                       ('NAME_AT', NAME_AT), ('HELPER_POS', HELPER_POS), ('COPY', COPY), ('VPTR', VPTR),
                       ('STUB_WORDS', STUB_WORDS)):
        check('the module holds the measured %s' % name, getattr(ft, name) == want, getattr(ft, name))
    end = COPY + 0x10 + (SLOTS + 2) * 8
    check('the copy (23 words) ends before the NUL sead writes at +0x14b', end <= 0x14B, hex(end))
    check('the longest name the module allows ends before the copy', NAME_AT + ft.NAME_LIMIT <= COPY,
          hex(NAME_AT + ft.NAME_LIMIT))


class Frames(Memory):
    """Memory that plays the game's frames. Each read moves the per-frame counter, as a game that is drawing does;
    once the app has armed, a few reads go by and then the helper is filled, which is what 1fd147c does first
    thing -- the app is spinning on reads at that point, so that is where a frame has to happen."""

    armed = 0
    fire = True
    ticking = True

    def read(self, addr, size):
        if self.ticking:
            n = struct.unpack('<I', Memory.read(self, LISTS_AT + 0x68, 4))[0]
            self.put(LISTS_AT + 0x68, struct.pack('<I', (n + 1) & 0xFFFFFFFF))
        if self.armed:
            self.armed -= 1
            if not self.armed and self.fire:
                self.put(SCREEN_AT + HELPER_POS, q(0x1122334455667788))
        return Memory.read(self, addr, size)

    def close(self):
        pass


def build_game(**broken):
    """A game laid out as the measured one, with one thing broken when asked (the gate's checks, one at a time)."""
    m = Frames({BASE: 0x3B00000, SCREEN_AT: 0x400, MGR: 0x300, LISTS_AT: 0x100, SEQ: 0x200})

    def put(a, v):
        m.put(a, q(v))
    put(BASE + UIMGR, MGR + 0x200)
    put(MGR + 0x200, MGR)
    put(MGR + 0x1E8, MGR + 0x100)
    m.put(MGR + 0x100 + 0x50, struct.pack('<I', 0x37))
    put(MGR + 0x100 + 0x58, MGR + 0x180)
    put(MGR + 0x180 + SCREEN_ID * 8, SCREEN_AT)
    put(SCREEN_AT, BASE + (0x2000 if broken.get('vtable') else REAL_VT))
    put(BASE + REAL_VT - 0x10, 0)               # offset-to-top
    put(BASE + REAL_VT - 0x08, 0)               # typeinfo
    for i, e in enumerate(ENTRIES):
        put(BASE + REAL_VT + 8 * i, BASE + e)
    put(BASE + REAL_VT + 7 * 8, BASE + (0x1234 if broken.get('slot7') else RET_SLOT7))
    put(BASE + REAL_VT + 19 * 8, 1 if broken.get('more_slots') else 0)
    put(BASE + REAL_VT + 20 * 8, 0)
    put(SCREEN_AT + HOLDER, SCREEN_AT + (0x50 if broken.get('holder') else NAME_AT))
    m.put(SCREEN_AT + 0x48, struct.pack('<I', CAPACITY))
    m.put(SCREEN_AT + NAME_AT, b'old name\0')
    m.put(BASE + STUB, bytes(28) if broken.get('stub') else STUB_WORDS)
    put(BASE + G_TARGET, 0x1234 if broken.get('globals') else 0)
    put(BASE + G_ARG, 0)
    # (the loader's table entry, which is never empty, and what it leads to: 1fd1700 reads through both. Until 2026-12-24 the check
    # read the entry alone, and this game was made to match it.)
    put(BASE + STARTPOS_ROOT, MGR + 0x210)
    put(MGR + 0x210, 0 if broken.get('no_save') else MGR)
    put(BASE + LISTS, LISTS_AT + 0x80)
    put(LISTS_AT + 0x80, LISTS_AT)
    ids = bytes() if broken.get('off_list') else bytes([SCREEN_ID])
    m.put(LISTS_AT + 0x2E, ids)
    m.put(LISTS_AT + 0x67, bytes([len(ids)]))
    m.ticking = not broken.get('not_drawing')
    put(BASE + SEQ_MGR, SEQ + 0x100)
    put(SEQ + 0x100, SEQ)
    return m


class Writer:
    """Stands in for livestamps' handle: each write goes into the memory, in order and with when it was made, and
    arming starts the made-up game's frames."""

    def __init__(self, m, fire=True, fail_at=None):
        self.m, self.fire, self.fail_at, self.writes = m, fire, fail_at, []

    def write(self, handle, proc, addr, data):
        if self.fail_at is not None and len(self.writes) + 1 == self.fail_at:
            self.writes.append((addr, None, time.perf_counter()))
            raise OSError('the game went away')
        self.m.put(addr, data)
        self.writes.append((addr, bytes(data), time.perf_counter()))
        if addr == BASE + G_TARGET and bytes(data) == q(BASE + TRAVEL_FN):
            self.m.armed, self.m.fire = 3, self.fire


class K32:
    """memprobe's kernel32 as far as Game.close uses it: the made-up handle is not the test process's to close."""

    @staticmethod
    def CloseHandle(h):
        return 1


def table(*left_out, base=BASE, only=None):
    """A recomp's table of lifted functions as its program file holds it (the main recomp's runtime/dispatch.h, seen in
    0.5.4's program at a multiple of 8; UltraTears' src/runtime/dispatch.c, its main program at another base): the
    functions' addresses in the game, 8 bytes each, ascending; here every 0x40 bytes of the game's code, and the five
    functions the app names (only: none of them but these)."""
    five, every = {STUB, TRAVEL_FN, RET_SLOT7, 0x283340C, 0x1FD1470}, np.arange(8, 0x2bb9000, 0x40, '<u8')
    others = every[~np.isin(every, np.array([*five, *left_out], '<u8'))]
    named = np.array(sorted((five if only is None else set(only)) - set(left_out)), '<u8')
    return (np.sort(np.concatenate([others, named])) + np.uint64(base)).astype('<u8').tobytes()


def offsets_table(*left_out, only=None, nothing=(), five=(STUB, TRAVEL_FN, RET_SLOT7, 0x283340C, 0x1FD1470)):
    """The same as Weeping of the Empire's program keeps it (seen in it, 2026-12-24): 16 bytes a function, its offset into the game's
    main program, ascending, and beside it where the program's own code for it is; 0 there for the ones in `nothing`."""
    every = np.arange(8, 0x2bb9000, 0x40, '<u8')
    named = np.array(sorted((set(five) if only is None else set(only)) - set(left_out)), '<u8')
    offs = np.sort(np.concatenate([every[~np.isin(every, np.array([*five], '<u8'))], named]))
    code = (np.uint64(0x140001000) + offs[::-1] * np.uint64(8)) * ~np.isin(offs, np.array([*nothing], '<u8'))      # (anywhere: these do not ascend)
    return np.column_stack([offs, code]).astype('<u8').tobytes()


def driving(m, w, lacks=(), measured=True, pid=PID):
    """Everything that would reach the real machine, pointed at the made-up game instead; the mutex given a name of
    its own so that a running copy of the app cannot make this test wait, or be made to wait by it."""
    return (patched(mp, Proc=lambda pid: m, pid_of_any=lambda names: (pid, 'totk.exe'), k32=K32),
            patched(gamecode, main_base=lambda p: BASE),
            patched(builds, is_base=lambda p, b: measured),
            patched(ls, open_writer=lambda pid, reader: 1, write=lambda *a: w.write(*a)),
            patched(ft, _lacks=lambda pid, base, wanted: lacks, MUTEX=r'Local\TotKNotesTest-%d' % os.getpid(),
                    names=lambda romfs=None: {'StartPos_CDungeon133'}))


class nested:
    def __init__(self, *ctx):
        self.ctx = ctx

    def __enter__(self):
        for c in self.ctx:
            c.__enter__()

    def __exit__(self, *e):
        for c in reversed(self.ctx):
            c.__exit__(*e)


def first(w, pred, start=0):
    return next((i for i in range(start, len(w.writes)) if w.writes[i][1] is not None and pred(*w.writes[i][:2])), None)


def gate():
    for broken, word in (('vtable', 'as the app left it'), ('slot7', 'empty slot'), ('more_slots', 'more methods'),
                         ('holder', 'somewhere else'), ('stub', 'not the measured one'),
                         ('globals', 'words the app borrows'), ('no_save', 'no save'), ('off_list', 'not drawing')):
        m = build_game(**{broken: True})
        w = Writer(m)
        with nested(*driving(m, w)):
            why = ft.why_not()
            got = ft.go('StartPos_CDungeon133', deadline=0.2)
        check('the gate refuses: %s' % broken, why is not None and word in why, why)
        check('and a travel writes nothing: %s' % broken, got.get('ok') is False and not w.writes, w.writes[:2])
    m = build_game()
    with nested(*driving(m, Writer(m))):
        check('the gate passes on a sound game', ft.why_not() is None, ft.why_not())
        with patched(ft, OLDER_VERSIONS=False):
            check('... and in a release that holds the older versions back', ft.why_not() is None, ft.why_not())

    # A real game arms through armwatch.dll (spike/test_armwatch.py checks the DLL itself on a real process), and is
    # refused when the DLL is missing: travelling without it is what asked the game twice. Here the made-up game is
    # taken for a real one, and the DLL's call is stood in for by the Python loop, so that the travel can still fire.
    used = []

    def native(*a):
        used.append(a[1])
        return ft._arm_python(*a)
    m = build_game()
    w = Writer(m)
    with nested(*driving(m, w)), patched(ft, _REAL_PROC=type(m), _ARMWATCH=[None]):
        why = ft.why_not()
        got = ft.go('StartPos_CDungeon133', deadline=0.2)
    check('a real game without armwatch.dll is refused', why and 'armwatch.dll' in why, why)
    check('and is not written to', got.get('ok') is False and not w.writes, (got, w.writes[:2]))
    # (its drawing look is the DLL's too: stood in for by one that says the counter moved, and records where it looked)
    looked = []
    dll = types.SimpleNamespace(watch_change=lambda h, at, ms: looked.append((at, ms)) or 1)
    m = build_game()
    m.h = 0
    with nested(*driving(m, Writer(m))), patched(ft, _REAL_PROC=type(m), _ARMWATCH=[dll], _arm_native=native):
        got = ft.go('StartPos_CDungeon133', deadline=0.5)
    check('a real game is armed through the DLL', got.get('ok') and used == [BASE + TRAVEL_FN], (got, used))
    check("and its drawing look is the DLL's, on the per-frame counter, for DRAWING",
          looked == [(LISTS_AT + 0x68, ft.DRAWING * 1e3)], looked)
    used.clear()
    m = build_game()
    with nested(*driving(m, Writer(m))), patched(ft, _arm_native=native):
        got = ft.go('StartPos_CDungeon133', deadline=0.5)
    check('a made-up game is not handed to the DLL', got.get('ok') and not used, (got, used))

    # The running program is asked, never known by its name (2026-12-24): any recomp of the measured build whose own table
    # has the five functions, looked for where the game's main program sits in it. Its name only finds it.
    asked = []
    for exe in ('ultratears.exe', 'some other recomp.exe'):
        m = build_game()
        w = Writer(m)
        with nested(*driving(m, w)), patched(mp, pid_of_any=lambda names: (4343, exe)), patched(ft, _lacks=lambda *a: asked.append(a) or []):
            why = ft.why_not()
            got = ft.go('StartPos_CDungeon133', deadline=0.5)
        check('another recomp of the same build, its functions all there, is offered it: ' + exe, why is None and got.get('ok'), (why, got))
    check('... each asked for them where its main program sits', {a[:2] for a in asked} == {(4343, BASE)}, asked)
    check('... for the five the app names', {frozenset(a[2]) for a in asked} == {frozenset((STUB, TRAVEL_FN, RET_SLOT7, 0x283340C, 0x1FD1470))}, asked)
    with patched(mp, pid_of_any=lambda names: (None, None)):
        check('none of the game\'s programs running: the game is not running', ft.why_not() == 'the game is not running', ft.why_not())
    # One that keeps the game's memory in a window (memprobe.GuestProc: `start`, where the window lies): the game's addresses
    # are not the program's own there, so what the app would write and allocate is not what the game would read.
    m = build_game()
    m.start = 0x100000000000
    w, closed = Writer(m), []
    m.close = lambda: closed.append(1)
    with nested(*driving(m, w)), patched(ft, _lacks=lambda *a: 1 / 0):
        why, borrowed, got = ft.why_not(PID, m, BASE), list(closed), ft.go('StartPos_CDungeon133', deadline=0.2)
    check('a recomp that keeps the game\'s memory in a window is not offered it', why and 'another way' in why, why)
    check('... and is not written to', got.get('ok') is False and got.get('why') == why and not w.writes, (got, w.writes[:2]))
    check('... and closed again where it was opened for this, not where it was borrowed', borrowed == [] and closed == [1], (borrowed, closed))
    with scratch() as d:
        # Its table of lifted functions must have every one the app hands the game (each recomp lifts the game its own way,
        # and each release anew). The program's other bytes hold the same numbers too, but not among ascending ones, or not
        # at a multiple of 8, or in lists of other things that ascend as well.
        lone = b''.join(q(7) * 9 + q(0x7000000000 + a) for a in (STUB, TRAVEL_FN, RET_SLOT7, 0x283340C, 0x1FD1470)) + q(7) * 9
        down = b''.join(q(0x7000000000 + a) for a in range(STUB + 0x400, STUB - 0x400, -4))

        def program(*parts, name='totk.exe'):
            p = os.path.join(d, name)
            with open(p, 'wb') as f:
                f.write(b''.join(parts))
            return p

        def sections(*parts, pe=0x80):
            """A program file as Windows' own format has it (its numbers from Microsoft's description of it): MZ, the place of
            PE\\0\\0 at 0x3C, 20 bytes that say how many sections there are and how long the header between is, then 40 bytes a section."""
            head = bytearray(0x400)
            head[:2], head[0x3C:0x40], head[pe:pe + 4] = b'MZ', struct.pack('<I', pe), b'PE\0\0'
            head[pe + 4:pe + 24] = struct.pack('<HHIIIHH', 0x8664, len(parts), 0, 0, 0, 0xF0, 0x22)
            at, body = 0x400, b''
            for i, (name, data) in enumerate(parts):
                data += b'\0' * (-len(data) % 0x200)
                head[pe + 24 + 0xF0 + 40 * i:pe + 24 + 0xF0 + 40 * i + 40] = struct.pack(
                    '<8sIIIIIIHHI', name, len(data), 0x1000 * (i + 1), len(data), at + len(body), 0, 0, 0, 0, 0)
                body += data
            return bytes(head) + body
        five = (STUB, RET_SLOT7, TRAVEL_FN, 0x283340C, 0x1FD1470)
        for what, wrap in (('in its read-only data', lambda *p: sections((b'.text', lone), (b'.rdata', b''.join(p)), (b'.data', lone))),
                           ('in another part of it', lambda *p: sections((b'.rdata', lone), (b'.data', b''.join(p)))),
                           ('a file that says nothing of its parts', lambda *p: b'MZ' * 40 + b''.join(p))):
            check('a program with all of them, ' + what, ft._lacking(program(wrap(lone, down, table(), lone, b'end')), BASE) == [])
            for off, name in zip(five, ('the stub', 'the empty slot', 'the travel', 'the thunk', 'the medallion\'s')):
                got = ft._lacking(program(wrap(lone, down, table(off), lone)), BASE)
                check('... without ' + name + ', though its number stands elsewhere: named', got == [off], got)
            check('... none at all: all five', sorted(ft._lacking(program(wrap(lone, down)), BASE)) == sorted(five))
        check('... a table not at a multiple of 8 is no table', len(ft._lacking(program(b'MZ' * 42, b'xyz', table()), BASE)) == 5)
        halves = table(only=(STUB, RET_SLOT7)), table(only=(TRAVEL_FN, 0x283340C, 0x1FD1470))
        check('... two lists with some of them each: what the better one lacks', [sorted(ft._lacking(program(*p), BASE)) for p in (halves, halves[::-1])] == [[STUB, RET_SLOT7]] * 2)
        few = b''.join(q(BASE + a) for a in sorted({*five, *range(0x40, 0x2bb9000, 0x20000)}))
        check('... nor are a few hundred that ascend a table, with all five among them', len(few) // 8 < 400 and len(ft._lacking(program(few), BASE)) == 5, len(few) // 8)
        long, small = np.array([7, 7, *range(10, 500), 3, *range(5, 90), 90, 1], np.uint64), [3, 5, 5, 6, 7, 1]
        check('from where to where numbers rise, however far off that is', [ft._run(long, i, block) for i in (1, 200, 491, 493, 577) for block in (4, 50, 1 << 16)] ==
              [r for r in ((1, 492), (1, 492), (1, 492), (492, 579), (492, 579)) for _ in range(3)] and [ft._run(np.array(small), i) for i in range(6)] == [(0, 2), (0, 2), (2, 5), (2, 5), (2, 5), (5, 6)],
              [ft._run(long, i, 4) for i in (1, 200, 491, 493, 577)])
        theirs = program(sections((b'.rdata', table(base=0x800000000))), name='UltraTears.exe')
        check('a program whose main sits elsewhere: its table is looked for there', ft._lacking(theirs, 0x800000000) == [])
        check('... and at the main recomp\'s address it has none', sorted(ft._lacking(theirs, BASE)) == sorted(five))
        read = []
        with patched(ft, _not_in_table=lambda words, *more, real=ft._not_in_table: read.append(words.nbytes) or real(words, *more)):
            ft._lacking(program(sections((b'.text', q(3) * 400000), (b'.rdata', table()))), BASE)
        check('only the read-only data is read where the table is there', set(read) == {len(table()) + -len(table()) % 0x200}, set(read))
        # The other way of keeping it, a function's offset and its code side by side: at a multiple of 16 or only of 8, whatever the base.
        for what, before in (('', b''), (', 8 bytes further on', q(9))):
            check('offsets with the code beside them' + what + ': all there',
                  [ft._lacking(program(sections((b'.rdata', lone + before + offsets_table()))), at) for at in (BASE, 0x800000000)] == [[], []])
            for off in five:
                got = ft._lacking(program(sections((b'.rdata', lone + before + offsets_table(off)))), BASE)
                check('... without %#x: named' % off, got == [off], got)
                got = ft._lacking(program(sections((b'.rdata', lone + before + offsets_table(nothing=(off,))))), BASE)
                check('... with no code beside %#x: named' % off, got == [off], got)
        check('... in another part of the program', ft._lacking(program(sections((b'.rdata', lone), (b'.data', offsets_table()))), BASE) == [])
        split = offsets_table(only=(STUB, RET_SLOT7)) + offsets_table(only=(TRAVEL_FN, 0x283340C, 0x1FD1470))
        check('... two lists with some of them each: what the better one lacks', sorted(ft._lacking(program(split), BASE)) == [STUB, RET_SLOT7])
        other = 0x123456, 0x2A00F0C, 0x1111114
        check('asked for other functions, by either way of keeping them', [ft._lacking(program(p), BASE, other) for p in (
            offsets_table(five=other), offsets_table(other[1], five=other))] == [[], [other[1]]]
              and sorted(ft._lacking(program(table()), BASE, other)) == sorted(other))
        asked = []
        exe = program(table())
        with patched(ft, _LACKS={}, _lacking=lambda p, base, wanted: asked.append((p, base, *wanted)) or []), patched(mp, exe_path=lambda pid: exe):
            five = ft.CODE_POINTERS
            check('a program is asked once, whichever run of it',
                  [ft._lacks(1, BASE), ft._lacks(1, BASE), ft._lacks(2, BASE)] == [[]] * 3 and asked == [(exe, BASE, *five)], asked)
            check('... and again where its main program sits elsewhere', ft._lacks(1, 0x800000000) == [] and asked[1:] == [(exe, 0x800000000, *five)], asked)
            program(table(), b'updated')
            check('... and again once another one is in its place, with the same number too', ft._lacks(2, BASE) == [] and asked[2:] == [(exe, BASE, *five)], asked)
            check('... and again for other functions', ft._lacks(2, BASE, (1, 2)) == [] and asked[3:] == [(exe, BASE, 1, 2)], asked)
        with patched(ft, _LACKS={}), patched(mp, exe_path=lambda pid: None):
            first = ft._lacks(1, BASE)
            with patched(mp, exe_path=lambda pid: exe):
                check('a program Windows did not name: not known, and asked again', first is None and ft._lacks(1, BASE) == [], first)
        # What the gate and the report make of it: the program asked for real, through its file.
        for name, parts, code, lacks in (('totk.exe', (table(STUB),), 'another way', {'totk.exe': [STUB]}),
                                         ('UltraTears.exe', (table(),), None, {}), ('gone.exe', None, 'could not read', {})):
            exe = program(*parts, name=name) if parts else os.path.join(d, name)
            m = build_game()
            w = Writer(m)
            with nested(*driving(m, w)[:-1]), patched(mp, exe_path=lambda pid: exe), \
                    patched(ft, _LACKS={}, MUTEX=r'Local\TotKNotesTest-%d' % os.getpid(), names=lambda romfs=None: {'StartPos_CDungeon133'}):
                why, mine = ft.why_not(), ft.why_not(PID, m, BASE)
                got, kept = ft.go('StartPos_CDungeon133', deadline=0.5), ft.report(PID)
            if code:
                check('a program that lacks one of them (or cannot be asked) is not offered it, and why: ' + name, why and code in why and mine == why, (why, mine))
                check('... and is not written to', got.get('ok') is False and got.get('why') == why and not w.writes, (got, w.writes[:2]))
            else:
                check('... one with all of them is, by whatever name: ' + name, why is None and mine is None and got.get('ok'), (why, mine, got))
            check('... and the report names what it lacks', kept.get('lacks') == lacks and kept['why_not'] == why, kept)
    # Another version of the game: that is what is wrong with it, whatever its program's table has, and the table is not asked.
    m = build_game()
    with nested(*driving(m, Writer(m), measured=False)), patched(ft, _lacks=lambda *a: 1 / 0):
        why = ft.why_not(), ft.why_not(PID, m, BASE), ft.go('StartPos_CDungeon133', deadline=0.2).get('why')
    check('another version of the game is told so, not that its release differs', set(why) == {'this game version has not been measured for fast travel'}, why)

    # A game that is not drawing (this recomp pauses whenever its window is not in front): refused, nothing
    # written, and go itself never touches the game's window (livedata decides that, once, on the player's press).
    m = build_game(not_drawing=True)
    w = Writer(m)
    raised = []
    with nested(*driving(m, w)), patched(ft, bring_forward=lambda pid: raised.append(pid) or 'brought forward'):
        check('the gate itself does not mind a paused game', ft.why_not() is None, ft.why_not())
        got = ft.go('StartPos_CDungeon133', deadline=0.2)
    check('a paused game is refused', got.get('why') == 'the game is paused because its window is not in front', got)
    check('and nothing is written to it', not w.writes, w.writes[:2])
    check('and go does not bring its window forward', not raised, raised)
    held_up_look()
    bring_forward_rule()


class HeldUp(Frames):
    """A game whose reader is held up `stall` seconds just before its second look at the per-frame counter (another
    thread holding Python's lock, as a server's first seconds did for 84 to 176 ms), or before every look. The counter
    moves as the game's does: still for most of each 33 ms frame (7 here, the list's count) and rising only during
    the frame's 3 ms hand-out, so that a read after a stall usually equals the one before it. The first hand-out after
    the stall comes 10 ms after it, so the case is the same every run."""

    def __init__(self, m, stall, every=False):
        Frames.__init__(self, {})
        self.__dict__.update(m.__dict__)
        self.stall, self.every, self.seen, self.drawing, self.frame0 = stall, every, 0, self.ticking, None
        self.ticking = False

    def read(self, addr, size):
        if addr != LISTS_AT + 0x68:
            return Frames.read(self, addr, size)
        self.seen += 1
        if self.seen == 2 or (self.every and self.seen > 2):
            time.sleep(self.stall)
            if self.frame0 is None:
                self.frame0 = time.perf_counter() + 0.010
        value, now = 7, time.perf_counter()
        if self.drawing and self.frame0 is not None and now >= self.frame0:
            into = (now - self.frame0) % 0.033
            if into < 0.003:
                value = 8 + int(into * 1e4)
        return struct.pack('<I', value)[:size]


def held_up_look():
    """drawing() counts only the time it spends looking (2026-12-07: held up past its whole window, it answered
    "paused" about a game that was drawing, 9 times in 63 during a server's start-up)."""
    g = ft.Game(HeldUp(build_game(), 0.15), BASE)
    check('a drawing game whose look was held up past its window is still seen drawing', g.drawing())
    g = ft.Game(HeldUp(build_game(not_drawing=True), 0.15), BASE)
    check('a paused game whose look was held up is still seen paused', not g.drawing())
    g = ft.Game(HeldUp(build_game(not_drawing=True), 0.03, every=True), BASE)
    t = time.perf_counter()
    paused = not g.drawing()
    took = time.perf_counter() - t
    check('held up on every read, a paused game is seen paused within LOOK_LIMIT and a little',
          paused and took < ft.LOOK_LIMIT + 0.2, took)


class FakeUser32:
    """user32 as bring_forward uses it: it records every SetForegroundWindow and answers as told."""

    def __init__(self, answer=1):
        self.calls, self.answer = [], answer

        class Fn:
            def __call__(fn, hwnd):
                self.calls.append(hwnd)
                return self.answer
        self.SetForegroundWindow = Fn()


class FakeCtypes:
    def __init__(self, user32):
        class Windll:
            pass
        self.windll = Windll()
        self.windll.user32 = user32


def bring_forward_rule():
    """fasttravel.bring_forward hands the front to the game only when this process owns the window in front (the
    player has just pressed Travel in the app), with one SetForegroundWindow and nothing else; otherwise it does
    nothing and says why (2026-12-07; spike/bringforward.py measured the call on the game)."""
    if sys.platform != 'win32':
        return
    GAME_HWND = 0x5A5A0
    for label, front, window, answer, said, calls in [
            ('the app in front: one call, for the game\'s window', os.getpid(), GAME_HWND, 1, 'brought forward', [GAME_HWND]),
            ('Windows refusing it: said so', os.getpid(), GAME_HWND, 0, 'Windows refused it', [GAME_HWND]),
            ('another program in front (a browser): nothing is called', os.getpid() + 1, GAME_HWND, 1,
             'the app was not the window in front', []),
            ('the game with no window: nothing is called', os.getpid(), None, 1, 'the game has no window', [])]:
        u = FakeUser32(answer)
        with patched(ft, ctypes=FakeCtypes(u), _front_pid=lambda front=front: front,
                     _window=lambda pid, window=window: window):
            got = ft.bring_forward(PID)
        check('bring forward: %s' % label, got == said and u.calls == calls, (got, u.calls))


def one_travel():
    m = build_game()
    w = Writer(m)
    tail = m.read(SCREEN_AT + COPY, 0xB8)
    head = m.read(SCREEN_AT + HELPER_POS, 8)
    name = m.read(SCREEN_AT + NAME_AT, ft.NAME_LIMIT)
    with nested(*driving(m, w)):
        got = ft.go('StartPos_CDungeon133', deadline=1.0)
    check('the travel is reported as done', got.get('ok') is True, got)
    check('the screen has its own vtable back', m.u64(SCREEN_AT) == BASE + REAL_VT, hex(m.u64(SCREEN_AT)))
    check('both borrowed words are zero again', (m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG)) == (0, 0))
    check('the name buffer tail is as it was', m.read(SCREEN_AT + COPY, 0xB8) == tail)
    check('the name is as it was', m.read(SCREEN_AT + NAME_AT, ft.NAME_LIMIT) == name)
    check('the helper is left as the game wrote it', m.read(SCREEN_AT + HELPER_POS, 8) != head)

    # The order of the writes, which is what keeps the game alive: checking only the end state let every ordering
    # bug through once (review, 2026-12-01).
    copy = first(w, lambda a, d: a == SCREEN_AT + COPY and len(d) > 0x40)
    harmless = first(w, lambda a, d: a == BASE + G_TARGET and d == q(BASE + RET_SLOT7))
    arg = first(w, lambda a, d: a == BASE + G_ARG and d == q(SCREEN_AT + HOLDER))
    swap = first(w, lambda a, d: a == SCREEN_AT and d == q(SCREEN_AT + VPTR))
    named = first(w, lambda a, d: a == SCREEN_AT + NAME_AT and d.startswith(b'StartPos_CDungeon133\0'))
    armed = [i for i, (a, d, _) in enumerate(w.writes) if a == BASE + G_TARGET and d == q(BASE + TRAVEL_FN)]
    back = first(w, lambda a, d: a == SCREEN_AT and d == q(BASE + REAL_VT), swap or 0)
    zero_t = first(w, lambda a, d: a == BASE + G_TARGET and d == q(0))
    zero_a = first(w, lambda a, d: a == BASE + G_ARG and d == q(0))
    c = w.writes[copy][1] if copy is not None else b''
    check('the copy has the stub at slot 7', c[0x10 + 7 * 8:0x10 + 8 * 8] == q(BASE + STUB), c[0x48:0x50].hex())
    check('and every other slot as the real vtable has it',
          len(c) >= 0x10 + SLOTS * 8
          and all(c[0x10 + 8 * i:0x18 + 8 * i] == q(BASE + e) for i, e in enumerate(ENTRIES) if i != 7))
    check('and the two words before it and the two after its last slot as the real one has them',
          c[:0x10] == bytes(16) and c[0x10 + SLOTS * 8:0x10 + (SLOTS + 2) * 8] == bytes(16))
    check('the stub has somewhere harmless to land before the vtable is swapped',
          None not in (harmless, swap) and harmless < swap, (harmless, swap))
    check('the argument is set before the vtable is swapped', None not in (arg, swap) and arg < swap, (arg, swap))
    check('the name is in place before the call is armed', bool(armed) and named is not None and named < armed[0])
    check('the travel call is armed exactly once', len(armed) == 1, armed)
    check('the next write after arming disarms it, to the harmless stub',
          bool(armed) and w.writes[armed[0] + 1][:2] == (BASE + G_TARGET, q(BASE + RET_SLOT7)))
    check('the vtable goes back before either word is zeroed',
          None not in (back, zero_t, zero_a) and back < zero_t and back < zero_a, (back, zero_t, zero_a))
    check('and the words are zeroed only after the settle (three frames)',
          None not in (back, zero_a) and w.writes[zero_a][2] - w.writes[back][2] >= 0.09,
          None if None in (back, zero_a) else w.writes[zero_a][2] - w.writes[back][2])


def failures():
    # a game that never calls: given up on, the sentinel taken out again, nothing left in
    m = build_game()
    w = Writer(m, fire=False)
    head = m.read(SCREEN_AT + HELPER_POS, 8)
    with nested(*driving(m, w)):
        got = ft.go('StartPos_CDungeon133', deadline=0.2)
    check('a game that never calls is reported, not hung', got.get('why') == 'the game did not take it', got)
    check('the sentinel is taken out again', m.read(SCREEN_AT + HELPER_POS, 8) == head)
    check('the screen keeps its own vtable after a failure', m.u64(SCREEN_AT) == BASE + REAL_VT)

    # a call that lands while the disarm is on its way: found by the last look, not reported as a failure, and the
    # helper the game filled not written over
    m = build_game()
    w = Writer(m)
    inner = w.write

    def late(handle, proc, addr, data):
        inner(handle, proc, addr, data)
        if addr == BASE + G_TARGET and bytes(data) == q(BASE + TRAVEL_FN):
            m.armed = 1                     # the first read after arming is the last look, after the disarm
    w.write = late
    with nested(*driving(m, w)):
        got = ft.go('StartPos_CDungeon133', deadline=0.0)
    check('a late call is taken for the travel it is', got.get('ok') is True, got)
    check('and what the game wrote is kept', m.read(SCREEN_AT + HELPER_POS, 8) == q(0x1122334455667788))

    # a write that fails part of the way through: the game comes out as it went in, and the vtable is never left
    for at in (5, 6):
        m = build_game()
        w = Writer(m, fail_at=at)
        before = (m.u64(SCREEN_AT), m.read(SCREEN_AT + COPY, 0xB8), m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG))
        with nested(*driving(m, w)):
            got = ft.go('StartPos_CDungeon133', deadline=0.2)
        check('a write that fails (write %d) is reported' % at, got.get('why') == 'the game could not be written', got)
        check('and the game is left as it was (write %d)' % at,
              (m.u64(SCREEN_AT), m.read(SCREEN_AT + COPY, 0xB8), m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG))
              == before)

    # a name too long for the buffer: refused before anything is opened
    with patched(ft, names=lambda romfs=None: {'StartPos_' + 'x' * ft.NAME_LIMIT}):
        got = ft.go('StartPos_' + 'x' * ft.NAME_LIMIT)
    check('a name that would reach the copy is refused', 'too long' in got.get('why', ''), got)
    with patched(ft, names=lambda romfs=None: {'StartPos_CDungeon133'}):
        check('an unknown place is refused', ft.go('StartPos_Nowhere').get('why') == 'the game has no such place')

    # the window: the collector and the switch interval back afterwards, even when it is left by an error. The
    # starting state is set here rather than taken as found: earlier checks in this run went through tight() too,
    # and a tight() that left the collector off would have made "as found" off as well -- which is how a planted
    # bug of exactly that kind first got past this check.
    gc.enable()
    sys.setswitchinterval(0.005)
    was = (True, 0.005)
    inside = None
    try:
        with ft.tight():
            inside = (gc.isenabled(), sys.getswitchinterval())
            raise ValueError
    except ValueError:
        pass
    check('tight() turns the collector off and shortens the switch interval',
          inside is not None and inside[0] is False and inside[1] < 0.001, inside)
    check('and puts both back, even when left by an error', (gc.isenabled(), sys.getswitchinterval()) == was)


def recovery():
    def left_behind(m, target, arg, swapped=True):
        if swapped:
            m.put(SCREEN_AT, q(SCREEN_AT + VPTR))
        m.put(BASE + G_TARGET, q(target))
        m.put(BASE + G_ARG, q(arg))

    m = build_game()
    left_behind(m, BASE + TRAVEL_FN, SCREEN_AT + HOLDER)
    w = Writer(m)
    with nested(*driving(m, w)):
        check('a setup left behind is repaired', ft.recover() is True)
    check('the screen has its own vtable back', m.u64(SCREEN_AT) == BASE + REAL_VT)
    check('both words are zero again', (m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG)) == (0, 0))
    harmless = first(w, lambda a, d: a == BASE + G_TARGET and d == q(BASE + RET_SLOT7))
    back = first(w, lambda a, d: a == SCREEN_AT and d == q(BASE + REAL_VT))
    zero = first(w, lambda a, d: a in (BASE + G_TARGET, BASE + G_ARG) and d == q(0))
    check('recovery makes the target harmless, then restores the vtable, then zeroes',
          None not in (harmless, back, zero) and harmless < back < zero, (harmless, back, zero))

    # after a save loaded over a crash: the words still hold the app's values, the argument an older screen's
    m = build_game()
    left_behind(m, BASE + TRAVEL_FN, 0x5555000040, swapped=False)
    with nested(*driving(m, Writer(m))):
        check("the app's words are repaired even when they point at an older screen", ft.recover() is True)
    check('and are zero after', (m.u64(BASE + G_TARGET), m.u64(BASE + G_ARG)) == (0, 0))

    # what is not the app's is never touched
    for label, target, vt in (('a value only the game could have put there', BASE + 0x777, None),
                              ('a vtable pointer that is neither its own nor the copy', BASE + TRAVEL_FN, BASE + 0x9000)):
        m = build_game()
        left_behind(m, target, SCREEN_AT + HOLDER, swapped=False)
        if vt is not None:
            m.put(SCREEN_AT, q(vt))
        w = Writer(m)
        with nested(*driving(m, w)):
            check('not repaired: %s' % label, ft.recover() is False and not w.writes, w.writes[:2])

    m = build_game()
    with nested(*driving(m, Writer(m))):
        check('a sound game needs no recovery', ft.recover() is False)

    # recovery takes the same lock a travel does: with a travel under way in this process, it touches nothing
    m = build_game()
    left_behind(m, BASE + TRAVEL_FN, SCREEN_AT + HOLDER)
    w = Writer(m)
    with nested(*driving(m, w)):
        ft.LOCK.acquire()
        try:
            check('recovery waits out a travel under way here', ft.recover() is False and not w.writes)
        finally:
            ft.LOCK.release()

    # and a mutex that cannot be made is not taken as got
    class NoMutex:
        @staticmethod
        def CreateMutexW(*a):
            return None
    with patched(ft, _win32=lambda: NoMutex):
        with ft._only_one() as got:
            check('a mutex that cannot be made is not taken as got', got is False)


UI = 0x500000000


def menus():
    """livedata.menu_open on a made-up UI manager laid out as the game has it, with the screen ids measured by
    driving the real one. A live read cannot show a menu actually open (three attempts to catch one found none), so
    the states are set by hand."""
    m = Memory({UI: 0x4000})

    def put(a, v):
        m.put(a, q(v))
    mgr, table, look, entries = UI, UI + 0x200, UI + 0x300, UI + 0x400
    put(mgr + lf.MGR_TABLE, table)
    put(mgr + lf.MGR_LOOKUP, look)
    put(look + lf.LOOK_ENTRIES, entries)
    m.put(look + lf.LOOK_CAPACITY, struct.pack('<I', 16))
    # the ids, as measured (docs/RESEARCH.md "Telling an open menu apart")
    FRAME, MAP1, MAP2, INV1, INV2, INV3 = 0x6735FEF9, 0xB35060D5, 0x257932C8, 0xEF4DD7AE, 0xF97AB744, 0x2D814BFA
    ids = [FRAME, MAP1, MAP2, INV1, INV2, INV3]
    check('the module knows the measured menu screens', set(livedata.MENU_SCREENS) == set(ids))
    screens = {}
    for n, ident in enumerate(ids):
        i = ident % 16
        while struct.unpack('<I', m.read(entries + i * 8, 4))[0]:
            i = (i + 1) % 16
        m.put(entries + i * 8, struct.pack('<II', ident, n))
        screens[ident] = UI + 0x600 + n * 0x200
        put(table + 8 * n, screens[ident])
    var = UI + 0xF0
    put(var, mgr)

    class Scr:
        pass
    scr = Scr()
    scr.var = var

    def state(ident, v):
        m.put(screens[ident] + lf.SCREEN_STATE, bytes([v]))

    with patched(livegame, LIVE=livegame.LIVE):
        with patched(livegame.LIVE, loading=scr, proc=m):
            check('nothing open: no menu', livedata.menu_open() is None, livedata.menu_open())
            state(FRAME, 2)
            check('the frame alone: a menu', livedata.menu_open() == 'a menu', livedata.menu_open())
            state(MAP1, 2)
            check('the frame and a map tab: the map', livedata.menu_open() == 'the map', livedata.menu_open())
            state(MAP1, 0)
            state(FRAME, 0)
            state(INV1, 1)
            check('an inventory tab opening, on its own: the inventory', livedata.menu_open() == 'the inventory',
                  livedata.menu_open())
            state(INV1, 3)
            check('an inventory tab closing, on its own: still the inventory', livedata.menu_open() == 'the inventory',
                  livedata.menu_open())
            state(INV1, 0)
            check('everything closed: no menu again', livedata.menu_open() is None, livedata.menu_open())
        with patched(livegame.LIVE, loading=None, proc=m):
            check('no UI manager found yet: it says it cannot tell, not that nothing is open',
                  livedata.menu_open() == livedata.UNREAD, livedata.menu_open())
        broken = Memory({UI: 0x10})
        with patched(livegame.LIVE, loading=scr, proc=broken):
            check('a read that fails: it says it cannot tell', livedata.menu_open() == livedata.UNREAD)


MAPZ = 0x500000000
FLAG, DIALOG_FLAG = MAPZ + 0x10, MAPZ + 0x20     # each a GameData Bool: the value, then its second byte
SCREEN_STATE = 0x16E                             # a UI screen's state byte (docs/RESEARCH.md "Telling an open menu apart")
OPEN_OBJS = [MAPZ + 0x200 * (1 + i) for i in range(3)]       # the menu's frame and the map tab's two screens
SHUT_OBJS = [MAPZ + 0x200 * (4 + i) for i in range(3)]       # the inventory tab's two and the map's dialog layer


def map_game(respond='close', **broken):
    """build_game with the game's open map beside it: its screens, the two MapData flags, and the map's graph played
    by the memory -- a few reads after the flag's first byte turns 1 the game clears it ('close' also turns the map's
    screens to closing, as the recording saw), or does nothing ('ignore'), or clears it and leaves the map up
    ('flag_only')."""
    m = build_game(**broken)
    m.mem[MAPZ] = bytearray(0x1000)
    for o in OPEN_OBJS:
        m.put(o + SCREEN_STATE, bytes([2]))
    m.respond, m.countdown = respond, None
    plain = Frames.read

    def read(addr, size):
        if m.respond != 'ignore' and m.countdown is None and Memory.read(m, FLAG, 1) == b'\x01':
            m.countdown = 3
        elif m.countdown is not None and m.countdown > 0:
            m.countdown -= 1
            if not m.countdown:
                m.put(FLAG, b'\0')
                if m.respond == 'close':
                    for o in OPEN_OBJS:
                        m.put(o + SCREEN_STATE, bytes([3]))
        return plain(m, addr, size)
    m.read = read
    return m


def plan():
    return {'flag': FLAG, 'dialog': DIALOG_FLAG, 'open': list(OPEN_OBJS), 'shut': list(SHUT_OBJS),
            'state': SCREEN_STATE}


def map_close():
    """The open map closed after a travel the way the game's own Travel closes it (fasttravel._close_map, 2026-12-07):
    MapData.IsWarpRequested's first byte alone set to 1, only after the travel went through and only into the state
    it was planned for; the flag put back when the game does not take it; and every outcome in the answer."""
    def travel(m, w, **kw):
        with nested(*driving(m, w)):
            return ft.go('StartPos_CDungeon133', deadline=kw.pop('deadline', 1.0), close_map=plan(), **kw)

    def flag_writes(w):
        return [(d, i) for i, (a, d, _) in enumerate(w.writes) if a == FLAG]

    m = map_game()
    w = Writer(m)
    inner = w.write
    helper_then = []

    def watch(handle, proc, addr, data):
        if addr == FLAG:
            helper_then.append(Memory.read(m, SCREEN_AT + HELPER_POS, 8))
        inner(handle, proc, addr, data)
    w.write = watch
    got = travel(m, w)
    fw = flag_writes(w)
    armed = [i for i, (a, d, _) in enumerate(w.writes) if a == BASE + G_TARGET and d == q(BASE + TRAVEL_FN)]
    back = first(w, lambda a, d: a == SCREEN_AT and d == q(BASE + REAL_VT))
    check('the map open: the travel goes and the map is closed', got.get('ok') is True and got.get('map') == 'closed',
          got)
    check('  the flag is written once, its first byte alone, to 1', [d for d, _ in fw] == [b'\x01'], fw)
    check('  only after the game took the call (the helper filled), and after the setup is put back',
          helper_then == [q(0x1122334455667788)] and bool(armed) and back is not None and fw
          and fw[0][1] > armed[0] and fw[0][1] > back, (helper_then, armed, back, fw))
    check('  and the byte after it is left as the game leaves it, 0', Memory.read(m, FLAG + 1, 1) == b'\0')

    m = map_game()
    w = Writer(m, fire=False)
    got = travel(m, w, deadline=0.2)
    check('a travel the game did not take: the flag is never written',
          got.get('ok') is False and not flag_writes(w) and 'map' not in got, (got, flag_writes(w)))

    with patched(ft, MAP_CLEAR=0.2):
        m = map_game('ignore')
        w = Writer(m)
        got = travel(m, w)
        check('a game that does not take the flag: it is put back to 0 and the answer says so',
              got.get('ok') is True and got.get('map') == 'the game did not take the flag; put back'
              and [d for d, _ in flag_writes(w)] == [b'\x01', b'\0'] and Memory.read(m, FLAG, 1) == b'\0',
              (got, flag_writes(w)))
        m = map_game('flag_only')
        w = Writer(m)
        got = travel(m, w)
        check('a game that takes the flag and leaves the map up: said so, and the flag not written again',
              got.get('map') == 'the game took the flag but the map stayed open'
              and [d for d, _ in flag_writes(w)] == [b'\x01'], (got, flag_writes(w)))

    def unchanged(label, spoil, outcome):
        m = map_game()
        spoil(m)
        w = Writer(m)
        got = travel(m, w)
        check('%s: the travel still goes, the flag is not written, the answer says why' % label,
              got.get('ok') is True and got.get('map') == outcome and not flag_writes(w), (got, flag_writes(w)))
    unchanged('the map began closing before the write', lambda m: m.put(OPEN_OBJS[1] + SCREEN_STATE, bytes([3])),
              'the map was no longer open on its own')
    unchanged('a dialog came up on the map', lambda m: m.put(SHUT_OBJS[2] + SCREEN_STATE, bytes([2])),
              'the map was no longer open on its own')
    unchanged("the map's dialog flag set", lambda m: m.put(DIALOG_FLAG, b'\x01\x01'), 'a map flag was already set')
    unchanged('the warp flag already set', lambda m: m.put(FLAG + 1, b'\x01'), 'a map flag was already set')

    m = map_game()
    w = Writer(m)
    inner2 = w.write

    def refuse_flag(handle, proc, addr, data):
        if addr == FLAG:
            raise OSError('the game went away')
        inner2(handle, proc, addr, data)
    w.write = refuse_flag
    got = travel(m, w)
    check('a flag write that fails: the travel is still reported as gone, with why the map stayed',
          got.get('ok') is True and str(got.get('map', '')).startswith('the flag could not be written'), got)

    # livedata's gate: which open map it plans to close, which it refuses, and what travel_to gives fasttravel.
    MAP_IDS = [0x6735FEF9, 0xB35060D5, 0x257932C8]
    INV_IDS, DIALOG_ID = [0xEF4DD7AE, 0xF97AB744], 0x2D814BFA
    WARP_H, OPEN_DIALOG_H = 1140507180, 3417405769       # MapData.IsWarpRequested, IsOpenMessageDialog (gdl.pkl)
    mem = Memory({MAPZ: 0x1000})

    class GD:
        def address(self, typ, h):
            return {WARP_H: FLAG, OPEN_DIALOG_H: DIALOG_FLAG}.get(h) if typ == 'Bool' else None

    def screens(**states):
        out = {i: (OPEN_OBJS[n], 2) for n, i in enumerate(MAP_IDS)}
        out.update({i: (SHUT_OBJS[n], 0) for n, i in enumerate(INV_IDS + [DIALOG_ID])})
        for i, st in states.items():
            out[int(i[1:], 16)] = (out[int(i[1:], 16)][0], st)
        return out

    def gate(states, flags=(bytes(2), bytes(2)), gd=GD()):
        mem.put(FLAG, flags[0])
        mem.put(DIALOG_FLAG, flags[1])
        with patched(livegame, LIVE=livegame.LIVE), patched(livedata, menu_screens=lambda: states):
            with patched(livegame.LIVE, proc=mem, _gamedata=lambda typ: gd):
                return livedata.map_close_plan()
    p, why, _ = gate(screens())
    check('the gate: the map open on its own is planned, with the flags found by their names',
          why is None and p and p['flag'] == FLAG and p['dialog'] == DIALOG_FLAG
          and sorted(p['open']) == sorted(OPEN_OBJS) and sorted(p['shut']) == sorted(SHUT_OBJS)
          and p['state'] == SCREEN_STATE, (p, why))
    for label, states, code in [
            ("the map's dialog up", screens(x2D814BFA=2), 'a dialog is open on the map'),
            ('an inventory tab up', screens(xEF4DD7AE=2), 'a menu is open: the inventory'),
            ('a map screen still opening', screens(xB35060D5=1), 'the map is opening or closing'),
            ('a map screen closing', screens(x257932C8=3), 'the map is opening or closing'),
            ("the menu's frame closing", screens(x6735FEF9=3), 'the map is opening or closing'),
            ('the menus unreadable', livedata.UNREAD, 'the app cannot see the game yet')]:
        p, why, detail = gate(states)
        check('the gate refuses: %s' % label, p is None and why == code and detail, (p, why, detail))
    for label, flags, code in [
            ('the warp flag set', (b'\x01\0', bytes(2)), 'the app cannot close the map'),
            ("the warp flag's second byte set", (b'\0\x01', bytes(2)), 'the app cannot close the map'),
            ("the map's dialog flag set", (bytes(2), b'\x01\x01'), 'a dialog is open on the map')]:
        p, why, detail = gate(screens(), flags)
        check('the gate refuses: %s' % label, p is None and why == code and detail, (p, why, detail))
    p, why, detail = gate(screens(), gd=None)
    check('the gate refuses: the flags not found', p is None and why == 'the app cannot close the map' and detail,
          (p, why, detail))
    _, _, by_layer = gate(screens(x2D814BFA=2))
    _, _, by_flag = gate(screens(), (bytes(2), b'\x01\x01'))
    check("  the report tells the two dialog signs apart (the dialog's layer, the graph's flag)",
          'layer' in by_layer and 'IsOpenMessageDialog' in by_flag, (by_layer, by_flag))
    import contextlib
    import io
    said = io.StringIO()
    with patched(health, _HEALTH=dict(health._HEALTH, travel=[])), contextlib.redirect_stdout(said):
        health.note_travel('Dungeon133', 'StartPos_CDungeon133', {'ok': True, 'code': '', 'ms': 7.0, 'map': 'closed'})
        health.note_travel('Dungeon133', 'StartPos_CDungeon133', {'ok': False, 'code': 'a dialog is open on the map',
                                                                  'detail': 'its layer: 0x2d814bfa in state 2'})
        for page in ('freed', 'kept'):
            health.note_travel('Medallion0', '', {'ok': True, 'code': '', 'ms': 7.0, 'page': page})
        kept = list(health._HEALTH['travel'])
    lines = said.getvalue().splitlines()
    check('a travel reaches the log, with what became of the open map',
          len(lines) == 4 and 'the open map: closed' in lines[0] and 'its layer' in lines[1], lines)
    check('  and the report keeps it', [e.get('map') for e in kept] == ['closed', None, None, None], kept)
    check("  a page of the app's own that stays in the game is said and kept, one given back is not", ['stays in the game' in ln for ln in lines]
          == [False, False, False, True] and [e.get('page') for e in kept] == [None, None, 'freed', 'kept'], (lines, kept))
    for code in ('a dialog is open on the map', 'the map is opening or closing', 'the app cannot close the map'):
        check('  in words for the player: %s' % code, livedata.PLAIN.get(code) not in (None, code))
    # The status list's row, which the page offers Travel by: why it is not on offer, in the card's words.
    with scratch() as d, patched(appstate, GUIDE_FILE=os.path.join(d, 'guide.json')), \
            patched(livegame.LIVE, proc=object(), pid=PID, base=BASE, folder='', found='same'), patched(mp, exe_path=lambda pid: None):
        def travel_row(why):
            # (Link seen well past the time the list waits after a save's load: before that no row says it is missing)
            fresh = dict(health._HEALTH, pid=PID, rows=(0.0, None), got=set(), travel=[], since=time.time() - 3600,
                         sample=dict.fromkeys(('map', 'dv', 'vals', 'horse', 'riding'), None) | {'pos': (1.0, 2.0, 3.0)})
            with patched(health, _HEALTH=fresh, _FAILED={}), patched(ft, why_not=lambda *a: why):
                return next(r for r in health.live_health()['rows'] if r['key'] == 'travel')
        check('the status row: Travel on offer', travel_row(None)['state'] == 'ok', travel_row(None))
        for code in ('this game version has not been measured for fast travel', ft.NOT_RELEASED, ft.ANOTHER_WAY, "the app could not read the game's program", 'no save is loaded'):
            row = travel_row(code)
            check('... not on offer, and why in words for the player: ' + code, row['state'] == 'off' and row['note'] == livedata.PLAIN[code], row)
        row = travel_row('a reason with no words of its own')
        check('... a reason with none: itself', row['state'] == 'off' and row['note'] == 'A reason with no words of its own', row)


class Live:
    """livegame.LIVE as travel_to reads it, every reading settable."""

    def __init__(self, **kw):
        self.proc, self.pid = object(), PID
        self.load, self.warp, self.where, self.fields = {'on': False}, False, 'MainField', {}
        self.__dict__.update(kw)
        self.loading = None

    def position(self):
        return None

    def loading_screen(self):
        return self.load

    def warping(self):
        return self.warp

    def map_name(self):
        return self.where

    def field(self, typ, h):
        return self.fields.get(h)


class State:
    test_done = savestate.SaveState.test_done

    def __init__(self, markers):
        self.markers = markers


def refusals():
    CLEAR = 0xC1EA2
    # The icons as the importer leaves them (importer.add_travel): a travel point carries its travel test and `dest`,
    # the name the game's Travel is given. A shrine's test here is its cleared state; a temple's is its warp point's
    # own flag, apart from its visit (its `done`); a tower's is its activation; the Room of Awakening's is the Purah
    # Pad's travel alone, and its name is not StartPos_ + its key. The shrine's place label shares its key and is not
    # a travel point; Dungeon999 has no name the game's tables hold.
    shrine = {'type': 'shrine', 'key': 'Dungeon133', 'done': {'enum': 0x5151, 'is': CLEAR},
              'travel': {'enum': 0x5151, 'is': CLEAR}, 'dest': 'StartPos_CDungeon133'}
    label = {'type': 'location', 'key': 'Dungeon050', 'done': {'bool': 0x5050}}
    temple = {'type': 'location', 'key': 'LargeDungeonWater', 'done': {'bool': 0x7777}, 'travel': {'bool': 0x7A7A},
              'dest': 'StartPos_LargeDungeonWater'}
    tower = {'type': 'tower', 'key': 'Tower15', 'done': {'bool': 0x1515}, 'travel': {'bool': 0x1515},
             'dest': 'StartPos_Tower15'}
    room = {'type': 'location', 'key': 'StartPoint_WakeupAltar', 'done': {'bool': 0x5A5A},
            'travel': {'all': [{'bool': 0x0B0B}]}, 'dest': 'WarpPos_StartIsland_WakeupAltar'}
    unnamed = {'type': 'shrine', 'key': 'Dungeon999', 'done': {'bool': 0x9999}, 'travel': {'bool': 0x9999}}
    names = {'StartPos_CDungeon133', 'StartPos_CDungeon050', 'StartPos_LargeDungeonWater', 'StartPos_Tower15',
             'WarpPos_StartIsland_WakeupAltar', 'StartPos_StartIsland_WakeupAltar'}
    asked = []

    def fake_go(name, deadline=None, pid=None, close_map=None):
        asked.append((name, pid) if close_map is None else (name, pid, close_map))
        return {'ok': True, 'why': '', 'ms': 1.0}
    cases = [
        ('a key the map of the game does not travel to', {'key': 'BirdManContest'}, {}, 'that is not a place'),
        ('the place label of a shrine, not its icon', {'key': 'Dungeon050'}, {'fields': {0x5050: 1}},
         'that is not a place'),
        ('a key with a path in it', {'key': '../Dungeon133'}, {}, 'that is not a place'),
        ('no key at all', {}, {}, 'that is not a place'),
        ('a shrine the game has no name for', {'key': 'Dungeon999'}, {}, 'the game cannot travel there'),
        ('the game not running', {'key': 'Dungeon133'}, {'proc': None}, 'the game is not running'),
        ('the loading screen unreadable', {'key': 'Dungeon133'}, {'load': None}, 'the app cannot see the game yet'),
        ('the warp unreadable', {'key': 'Dungeon133'}, {'warp': None}, 'the app cannot see the game yet'),
        ('the map unreadable', {'key': 'Dungeon133'}, {'where': None}, 'the app cannot see the game yet'),
        ('the menus unreadable', {'key': 'Dungeon133'}, {'menu': livedata.UNREAD}, 'the app cannot see the game yet'),
        ('a loading screen up', {'key': 'Dungeon133'}, {'load': {'on': True}}, 'the game is loading'),
        ('Link already warping', {'key': 'Dungeon133'}, {'warp': True}, 'Link is already travelling'),
        ("the title screen's own map", {'key': 'Dungeon133'}, {'where': 'TitleScene'},
         'Link is somewhere the app will not travel from'),
        ("the opening's", {'key': 'Dungeon133'}, {'where': 'OpeningField'}, 'Link is somewhere the app will not travel from'),
        ('the inventory open', {'key': 'Dungeon133'}, {'menu': 'the inventory'}, 'a menu is open: the inventory'),
        ('the map open, with a dialog up', {'key': 'Dungeon133'},
         {'menu': 'the map', 'plan': (None, 'a dialog is open on the map', 'its layer')}, 'a dialog is open on the map'),
        ('the map open, its close not found', {'key': 'Dungeon133'},
         {'menu': 'the map', 'plan': (None, 'the app cannot close the map', 'not found')}, 'the app cannot close the map'),
        ('the map open, its close not readable', {'key': 'Dungeon133'},
         {'menu': 'the map', 'plan': RuntimeError('unreadable')}, 'the app cannot close the map'),
        ('the shrine not done', {'key': 'Dungeon133'}, {'fields': {0x5151: 0x0BE4}}, 'that place is not unlocked yet'),
        ('its state unreadable', {'key': 'Dungeon133'}, {'fields': {}},
         'the app cannot tell whether that place is unlocked'),
        ('a temple visited, its warp point not open', {'key': 'LargeDungeonWater'}, {'fields': {0x7777: 1, 0x7A7A: 0}},
         'that place is not unlocked yet'),
        ('a tower not activated', {'key': 'Tower15'}, {'fields': {0x1515: 0}}, 'that place is not unlocked yet'),
        ('the Room of Awakening before the Purah Pad travels', {'key': 'StartPoint_WakeupAltar'},
         {'fields': {0x0B0B: 0}}, 'that place is not unlocked yet'),
    ]
    with patched(health, _log=lambda text: None, note_failure=lambda name, e: None), \
            patched(health, _HEALTH=dict(health._HEALTH, travel=[])):
        with patched(ft, go=fake_go, names=lambda romfs=None: names):
            with patched(appstate, STATE=State([label, shrine, temple, tower, room, unnamed])):
                for label, req, live, code in cases:
                    live = dict(live)
                    menu = live.pop('menu', None)
                    planned = live.pop('plan', None)

                    def plan_of(planned=planned):
                        if isinstance(planned, Exception):
                            raise planned
                        return planned
                    lv = Live(**dict({'fields': {0x5151: CLEAR}}, **live))
                    asked.clear()
                    with patched(livegame, LIVE=lv), patched(livedata, menu_open=lambda: menu, map_close_plan=plan_of):
                        got = livedata.travel_to(req)
                    check('refused: %s' % label, got.get('code') == code and not asked, (got.get('code'), asked))
                    check('  in words the player reads, not the code: %s' % label,
                          got.get('why') == livedata.PLAIN.get(code) and got['why'] != code, got.get('why'))
                    check('  and recorded for the report: %s' % label,
                          (health._HEALTH['travel'] or [{}])[-1].get('code') == code)
                lv = Live(fields={0x5151: CLEAR})
                with patched(livegame, LIVE=lv), patched(livedata, menu_open=lambda: None):
                    got = livedata.travel_to({'key': 'Dungeon133'})
                check('a done shrine, nothing in the way: the travel is asked for, on the game read',
                      got.get('ok') is True and asked == [('StartPos_CDungeon133', PID)], (got, asked))
                # (the game's own map travels from inside a shrine as from anywhere: the player, 2026-12-24)
                for where in ('Dungeon031', 'Dungeon133', 'Dungeon000', 'MinusField'):
                    asked.clear()
                    with patched(livegame, LIVE=Live(fields={0x5151: CLEAR}, where=where)), patched(livedata, menu_open=lambda: None):
                        got = livedata.travel_to({'key': 'Dungeon133'})
                    check('Link on the map %s: the travel is asked for' % where, got.get('ok') is True and asked == [('StartPos_CDungeon133', PID)],
                          (got, asked))
                asked.clear()
                closing = {'flag': 1, 'dialog': 2, 'open': [3], 'shut': [], 'state': 0x16E}
                with patched(livegame, LIVE=lv), patched(livedata, menu_open=lambda: 'the map',
                                                         map_close_plan=lambda: (closing, None, '')):
                    got = livedata.travel_to({'key': 'Dungeon133'})
                check('the map open on its own: the travel is asked for with the plan to close it',
                      got.get('ok') is True and asked == [('StartPos_CDungeon133', PID, closing)], (got, asked))
                asked.clear()
                with patched(livegame, LIVE=lv), patched(livedata, menu_open=lambda: None,
                                                         map_close_plan=lambda: (closing, None, '')):
                    got = livedata.travel_to({'key': 'Dungeon133'})
                check('  and with no map open, no plan is given even if one could be made',
                      got.get('ok') is True and asked == [('StartPos_CDungeon133', PID)], (got, asked))
                for key, fields, name in (('LargeDungeonWater', {0x7777: 0, 0x7A7A: 1}, 'StartPos_LargeDungeonWater'),
                                          ('Tower15', {0x1515: 1}, 'StartPos_Tower15'),
                                          ('StartPoint_WakeupAltar', {0x0B0B: 1}, 'WarpPos_StartIsland_WakeupAltar')):
                    asked.clear()
                    with patched(livegame, LIVE=Live(fields=fields)), patched(livedata, menu_open=lambda: None):
                        got = livedata.travel_to({'key': key})
                    check('%s open (whatever its visit says): the travel is asked for, by its own name' % key,
                          got.get('ok') is True and asked == [(name, PID)], (got, asked))
            with patched(appstate, STATE=None), patched(livegame, LIVE=Live()), patched(livedata, menu_open=lambda: None):
                got = livedata.travel_to({'key': 'Dungeon133'})
            check('no save state yet: refused, not let through',
                  got.get('code') == 'the app cannot tell whether that place is unlocked', got)
    every = {c for _, _, _, c in cases} | {'the game did not take it', 'the game could not be written',
                                           'the game is paused because its window is not in front',
                                           'waiting for the game', 'the travel was cancelled',
                                           'the game was not clicked in time',
                                           'the app lost sight of the game while waiting',
                                           'a part of the app is missing (armwatch.dll)'}
    found = reasons()
    check('the reasons are found in the code', len(found) > 25 and {'no save is loaded', 'the game did not take it', 'the travel was cancelled'} <= found, found)
    every |= found
    missing = sorted(c for c in every if c not in livedata.PLAIN)
    check('every reason travel_to and the module give has its words', not missing, missing)
    check('and every one of those is a whole sentence (the card adds nothing to it)',
          all(v.rstrip().endswith(('.', '!', '?')) for v in livedata.PLAIN.values()))


def reasons():
    """Every reason a travel is answered with, read from the code of both modules: Refused('...') and {'why': '...'}. (A list kept
    by hand here had missed one, 2026-12-24.)"""
    out = set()
    for mod in (ft, livedata):
        with open(mod.__file__, encoding='utf8') as f:
            tree = ast.parse(f.read())
        for x in ast.walk(tree):
            said = []
            if isinstance(x, ast.Call) and getattr(x.func, 'id', '') == 'Refused':
                said = x.args
            elif isinstance(x, ast.Dict):
                said = [v for k, v in zip(x.keys, x.values) if isinstance(k, ast.Constant) and k.value == 'why']
            out |= {c.value for c in said if isinstance(c, ast.Constant) and c.value}
    return out


class Paused:
    """A game the waiting travel watches, with a frame counter that behaves as the game's does: it counts within a
    frame and starts again at the next, so two reads far apart see the same value whether the game draws or not, and
    only reads in quick succession see it move while it draws (measured on the running game, 2026-12-07: read a
    quarter of a second apart it never changed). It starts drawing after `resume_after` looks (drawing() calls);
    None: never."""

    native = False                 # (looked at through the Python loop, which reads frames() below)

    def __init__(self, resume_after=None):
        self.polls, self.calls, self.closed, self.at = 0, 0, False, 0.0
        self.resume_after = resume_after

    def drawing(self, within=None):
        self.polls += 1
        return ft.Game.drawing(self, within=0.02)

    def frames(self):
        self.calls += 1
        now = time.perf_counter()
        moved = self.resume_after is not None and self.polls > self.resume_after and now - self.at < 0.003
        self.at = now
        return 1 if moved else 0

    def close(self):
        self.closed = True


def waiting():
    """A travel asked for while the game is paused behind the app (assume_focus = 0) waits for the player to click
    the game, then is asked for again from the start (2026-12-07). What must hold: nothing is written while it waits;
    the second asking makes every refusal again; it ends by itself after WAIT_FOR; a cancel ends it; a newer request
    replaces it; and the live lock is never held while it waits."""
    CLEAR = 0xC1EA2
    shrine = {'type': 'shrine', 'key': 'Dungeon133', 'done': {'enum': 0x5151, 'is': CLEAR},
              'travel': {'enum': 0x5151, 'is': CLEAR}, 'dest': 'StartPos_CDungeon133'}
    menu = {'now': None}

    def run(answers, game, wait_for=5.0, then=None, req=None):
        """Asks for a travel with fasttravel.go answering from `answers` in turn; returns (first answer, the wait's
        last answer, what go was asked, the game the waiter watched). `then` runs once the wait has begun."""
        asked, seq = [], list(answers)

        def fake_go(name, deadline=None, pid=None, close_map=None):
            asked.append(name if close_map is None else (name, close_map))
            return dict(seq.pop(0) if seq else {'ok': True, 'why': '', 'ms': 1.0})

        def plan_now():
            menu['plans'] = menu.get('plans', 0) + 1
            return ({'made': menu['plans']}, None, '')
        with patched(ft, bring_forward=lambda pid: menu.setdefault('raised', []).append(pid) or menu.get('forward',
                                                                                                    'not tried')), \
                patched(livedata, WAIT_FOR=wait_for, WAIT_STEP=0.01, menu_open=lambda: menu['now'],
                     map_close_plan=plan_now,
                     _WAIT=dict(livedata._WAIT, key=None, stop=None, last=None, going=False)), \
                patched(ft, go=fake_go, names=lambda romfs=None: {'StartPos_CDungeon133'}, _open=lambda pid=None: game):
            first = livedata.travel_post(req or {'key': 'Dungeon133'})
            if then is not None:
                then()
            end = time.time() + wait_for + 3
            while livedata.travel_state()['waiting'] and time.time() < end:
                time.sleep(0.01)
            st = livedata.travel_state()
        return first, st, asked

    PAUSED = {'ok': False, 'why': 'the game is paused because its window is not in front'}
    # (bring_forward stood in for throughout: no check may move the window in front, and run() sets its own)
    with patched(health, _log=lambda text: None), patched(health, _HEALTH=dict(health._HEALTH, travel=[])), \
            patched(appstate, STATE=State([shrine])), patched(livegame, LIVE=Live(fields={0x5151: CLEAR})), \
            patched(ft, bring_forward=lambda pid: 'not tried in a check'):
        menu['now'] = None
        game = Paused(resume_after=5)
        first, st, asked = run([PAUSED], game)
        check('a paused game: the answer says waiting, in words, with its number',
              first.get('waiting') is True and first.get('code') == 'waiting for the game'
              and first.get('why') == livedata.PLAIN['waiting for the game'] and first.get('n'), first)
        check('  once the game draws again, the travel is asked for a second time and goes',
              asked == ['StartPos_CDungeon133'] * 2 and st['last'] and st['last'].get('ok') is True
              and st['last'].get('n') == first.get('n'), (asked, st))
        check('  and nothing was asked of the game before it drew again', game.polls > 5, game.polls)
        check('  the game the waiter opened is closed again', game.closed)
        codes = [e['code'] for e in health._HEALTH['travel'][-2:]]
        check('  both askings are in the report', codes == ['waiting for the game', ''], codes)

        menu['now'], menu['raised'], menu['forward'] = None, [], 'brought forward'
        first, st, asked = run([PAUSED], Paused(resume_after=3))
        check('a paused game with the app in front: brought forward once, and the card says so',
              first.get('code') == 'bringing the game forward' and first.get('waiting') is True
              and first.get('why') == livedata.PLAIN['bringing the game forward'] and menu['raised'] == [PID]
              and st['last'] and st['last'].get('ok') is True, (first, menu['raised'], st))
        menu['raised'], menu['forward'] = [], 'the app was not the window in front'
        first, st, asked = run([PAUSED], Paused(resume_after=3))
        check('  not brought forward (a browser in front): the player is asked to click the game, and why is kept',
              first.get('code') == 'waiting for the game'
              and first.get('detail') == 'not brought forward: the app was not the window in front'
              and menu['raised'] == [PID], (first, menu['raised']))
        menu['raised'], menu['forward'] = [], 'brought forward'
        first, st, asked = run([{'ok': False, 'why': 'the game did not take it'}], Paused(resume_after=3))
        check('  a refusal other than a paused game never brings it forward', not menu['raised'], menu['raised'])
        menu.pop('forward')

        menu['now'], menu['plans'] = 'the map', 0
        first, st, asked = run([PAUSED], Paused(resume_after=3))
        check('the map open while the game is paused: the wait travels with a plan made again at the second asking',
              first.get('waiting') is True and st['last'] and st['last'].get('ok') is True
              and asked == [('StartPos_CDungeon133', {'made': 1}), ('StartPos_CDungeon133', {'made': 2})],
              (first, st, asked))

        menu['now'] = None
        game = Paused(resume_after=3)
        first, st, asked = run([PAUSED], game, then=lambda: menu.__setitem__('now', 'the inventory'))
        check('the inventory opened during the wait: the second asking refuses, and the game is not asked again',
              asked == ['StartPos_CDungeon133'] and st['last'].get('code') == 'a menu is open: the inventory',
              (asked, st['last']))

        menu['now'] = None
        first, st, asked = run([PAUSED], Paused(None), wait_for=0.3)
        check('a game never clicked: the wait ends by itself, and the game is not asked again',
              asked == ['StartPos_CDungeon133'] and st['last'].get('code') == 'the game was not clicked in time',
              (asked, st['last']))

        def cancel():
            time.sleep(0.05)
            livedata.travel_post({'cancel': True})
        first, st, asked = run([PAUSED], Paused(None), then=cancel)
        check('a cancel ends the wait, and the game is not asked again',
              asked == ['StartPos_CDungeon133'] and st['last'].get('code') == 'the travel was cancelled',
              (asked, st['last']))

        first, st, asked = run([PAUSED, PAUSED], Paused(resume_after=4))
        check('the game paused again between the click and the travel: refused, not waited for twice',
              asked == ['StartPos_CDungeon133'] * 2
              and st['last'].get('code') == 'the game is paused because its window is not in front'
              and st['last'].get('why') == livedata.PLAIN[st['last'].get('code')], (asked, st['last']))

        held = {}

        def lock_free():
            time.sleep(0.05)
            held['free'] = livegame.LIVE_LOCK.acquire(timeout=0.2)
            if held['free']:
                livegame.LIVE_LOCK.release()
            livedata.travel_post({'cancel': True})
        run([PAUSED], Paused(None), then=lock_free)
        check('the live lock is free while the wait goes on', held.get('free') is True, held)

        # A second request while one waits: the older wait ends, and only the newer one's answer is the last.
        game = Paused(None)
        older = {}

        def ask_again():
            time.sleep(0.05)
            older['st'] = livedata.travel_state()
            livedata.travel_post({'cancel': True})
        first, st, asked = run([PAUSED], game, then=lambda: (ask_again()))
        with patched(livedata, WAIT_FOR=5.0, WAIT_STEP=0.01, menu_open=lambda: None,
                     _WAIT=dict(livedata._WAIT, key=None, stop=None, last=None, going=False)), \
                patched(ft, go=lambda name, deadline=None, pid=None: dict(PAUSED),
                        names=lambda romfs=None: {'StartPos_CDungeon133'}, _open=lambda pid=None: Paused(None)):
            a = livedata.travel_post({'key': 'Dungeon133'})
            time.sleep(0.05)
            b = livedata.travel_post({'key': 'Dungeon133'})
            time.sleep(0.1)
            mid = livedata.travel_state()
            livedata.travel_post({'cancel': True})
            end = time.time() + 2
            while livedata.travel_state()['waiting'] and time.time() < end:
                time.sleep(0.01)
            last = livedata.travel_state()['last']
        check('a newer request replaces the older wait: one wait, the newer one',
              mid['waiting'] and mid['n'] == b.get('n') and b.get('n') != a.get('n'), (a.get('n'), b.get('n'), mid))
        check('  and the older wait does not overwrite the newer one\'s outcome', last and last.get('n') == b.get('n'),
              last)

        # A request that goes through at once while an older one waits: the older one must not travel as well once
        # the game draws (two travels, the second to the same place, is a state nobody has seen the game in).
        game, asked, seq = Paused(None), [], [PAUSED]

        def go_then_ok(name, deadline=None, pid=None):
            asked.append(name)
            return dict(seq.pop(0) if seq else {'ok': True, 'why': '', 'ms': 1.0})
        with patched(livedata, WAIT_FOR=5.0, WAIT_STEP=0.01, menu_open=lambda: None,
                     _WAIT=dict(livedata._WAIT, key=None, stop=None, last=None, going=False)), \
                patched(ft, go=go_then_ok, names=lambda romfs=None: {'StartPos_CDungeon133'},
                        _open=lambda pid=None: game):
            livedata.travel_post({'key': 'Dungeon133'})
            time.sleep(0.05)
            now = livedata.travel_post({'key': 'Dungeon133'})
            game.resume_after = 0                  # the game draws again: an older wait still going would travel
            time.sleep(0.3)
        check('an older wait does not travel after a newer request went through at once',
              now.get('ok') is True and len(asked) == 2, (now, asked))

        # The same, just before the last look: the newer request arrives after the waiter has seen the game draw
        # and before it commits. The last look must see it.
        asked, seq = [], [PAUSED]

        class Racing(Paused):
            def frames(self):
                self.calls += 1
                if self.calls == 3:                # the game has just drawn: a request comes in, then the waiter sees it
                    self.answer = livedata.travel_post({'key': 'Dungeon133'})
                    return 1
                return 0
        game = Racing(None)
        with patched(livedata, WAIT_FOR=5.0, WAIT_STEP=0.01, menu_open=lambda: None,
                     _WAIT=dict(livedata._WAIT, key=None, stop=None, last=None, going=False)), \
                patched(ft, go=go_then_ok, names=lambda romfs=None: {'StartPos_CDungeon133'},
                        _open=lambda pid=None: game):
            livedata.travel_post({'key': 'Dungeon133'})
            time.sleep(0.3)
        check('  nor when the newer request comes just as the game draws again',
              getattr(game, 'answer', {}).get('ok') is True and len(asked) == 2, (getattr(game, 'answer', None), asked))

        # After the commitment: the waiter is travelling (inside fasttravel.go) when a cancel and a new request come.
        # The cancel is too late and says so, the new request is refused, the game is asked once, and the outcome
        # of the travel that did happen is the one kept (review, 2026-12-07).
        asked, during = [], {}

        def go_committed(name, deadline=None, pid=None):
            asked.append(name)
            if len(asked) == 1:
                return dict(PAUSED)
            during['state'] = livedata.travel_state()
            during['cancel'] = livedata.travel_post({'cancel': True})
            during['again'] = livedata.travel_post({'key': 'Dungeon133'})
            return {'ok': True, 'why': '', 'ms': 1.0}
        with patched(livedata, WAIT_FOR=5.0, WAIT_STEP=0.01, menu_open=lambda: None,
                     _WAIT=dict(livedata._WAIT, key=None, stop=None, last=None, going=False)), \
                patched(ft, go=go_committed, names=lambda romfs=None: {'StartPos_CDungeon133'},
                        _open=lambda pid=None: Paused(resume_after=2)):
            first = livedata.travel_post({'key': 'Dungeon133'})
            end = time.time() + 3
            while livedata.travel_state()['waiting'] and time.time() < end:
                time.sleep(0.01)
            st = livedata.travel_state()
        check('while the wait travels, the page is told it is travelling, not that it can still cancel',
              during.get('state', {}).get('going') is True and during['state'].get('waiting') is True, during.get('state'))
        check('  a cancel then is answered too late', during.get('cancel', {}).get('too_late') is True, during.get('cancel'))
        check('  a new request then is refused, and the game is asked once',
              during.get('again', {}).get('code') == 'a travel is already under way' and len(asked) == 2,
              (during.get('again'), asked))
        check('  the travel that happened is the outcome kept for its page',
              st['last'] and st['last'].get('ok') is True and st['last'].get('n') == first.get('n')
              and not st['waiting'] and st['going'] is False, st)

        def lost(pid=None):
            raise OSError('the game went away')
        asked = []
        with patched(livedata, WAIT_FOR=5.0, WAIT_STEP=0.01, menu_open=lambda: None,
                     _WAIT=dict(livedata._WAIT, key=None, stop=None, last=None, going=False)), \
                patched(ft, go=lambda name, deadline=None, pid=None: (asked.append(name), dict(PAUSED))[1],
                        names=lambda romfs=None: {'StartPos_CDungeon133'}, _open=lost):
            livedata.travel_post({'key': 'Dungeon133'})
            end = time.time() + 3
            while livedata.travel_state()['waiting'] and time.time() < end:
                time.sleep(0.01)
            st = livedata.travel_state()
        codes = [e['code'] for e in health._HEALTH['travel'][-2:]]
        check('a read that fails while waiting: the wait ends, the game is not asked again, the error is kept',
              len(asked) == 1 and st['last'].get('code') == 'the app lost sight of the game while waiting'
              and 'went away' in st['last'].get('detail', ''), (asked, st['last']))
        check('  and the report has the wait before its outcome',
              codes == ['waiting for the game', 'the app lost sight of the game while waiting'], codes)

        with patched(ft, go=lambda name, deadline=None, pid=None: dict(PAUSED),
                     names=lambda romfs=None: {'StartPos_CDungeon133'}), patched(livedata, menu_open=lambda: None):
            got = livedata.travel_to({'key': 'Dungeon133'}, wait=False)
        check('asked without waiting (the second asking itself): a paused game is refused, nothing waits',
              got.get('code') == 'the game is paused because its window is not in front' and not got.get('waiting'),
              got)


if __name__ == '__main__':
    layout_is_the_measured_one()
    gate()
    one_travel()
    failures()
    recovery()
    menus()
    map_close()
    refusals()
    waiting()
    raise SystemExit(done())
