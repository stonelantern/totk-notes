"""Checks fast travel on the older versions, 1.2.1 and 1.0.0 (app/fasttravel.py _paired and _unpair), on a made-up game that runs the
instructions the app's pair is made of, one load or store at a time: the words docs/RESEARCH.md "Travel on game 1.2.1 and 1.0.0" records,
written out again here with every place, so that a number that drifts in builds.py or in the module fails.

The app's own reads and writes come between any two of the game's, in an order drawn anew for every run, which is what a second process
does to it: a frame may have loaded the screen's vtable pointer and not yet the slot, or the trigger and not yet the rest. The made-up
game stops, as the recomps do, at a call of anything that is no function of its own, and at a read where nothing is (a page given back
too early). What must hold whatever the order: it never stops, it is asked to travel once and with the right place, and nothing
of the app's is left in it. The same with the app dying at every one of its writes, and the next start then putting everything back,
with the game pausing at any step and going on at any other, and with its screens made anew in between.

  test_travelpair.py     runs every check; exit code 1 if one fails
"""
import collections
import importlib.util
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import builds              # noqa: E402
import fasttravel as ft    # noqa: E402
import gamecode            # noqa: E402
import livestamps as ls    # noqa: E402
import memprobe as mp      # noqa: E402
from test_fasttravel import K32, nested, q   # noqa: E402
from testkit import Memory, check, done, patched   # noqa: E402

BASE, S, MGR, LISTS_AT, SEQ, PAGE_AT, PID = 0x7000000000, 0x100000000, 0x200000000, 0x300000000, 0x400000000, 0x600000000, 4242
COUNTER = LISTS_AT + 0x68
# The record: where each version has it (the build id and its place too).
VERSIONS = {
    '1.2.1': dict(id='9b4e43650501a4d4489b4bbfdb740f26af3cf850', at=0x41A9F88, uimgr=0x462E180, lists=0x46398A8, listed=0x67, starts=0x4631658,
                  seq=0x462E3E8, vtable=0x4391788, empty=0x2807760, by_name=0x198CE64, by_pose=0x198CA5C, first=0x2A8EE64, second=0x21CE614,
                  thunk=0x2A3F120),
    '1.0.0': dict(id='082ce09b06e33a123cb1e2770f5f9147709033db', at=0x40DF790, uimgr=0x4557A20, lists=0x4563018, listed=0x66, starts=0x455ADF0,
                  seq=0x4557B30, vtable=0x42C5EF8, empty=0x27A3E74, by_name=0x19437FC, by_pose=0x1943438, first=0x2A1C68C, second=0x21598D4,
                  thunk=0x29CCACC)}
# and the code, the same words in both: the two functions, the thunk, and how the travel by a position begins (it goes on at + 0xC).
CODE = {
    'first': (0xA9BE7BFD, 0xF9000BF3, 0x910003FD, 0xAA0003F3, 0xF9404800, 0xB5000080, 0xF9400BF3, 0xA8C27BFD, 0xD65F03C0, 0xF9400008,
              0xAA1303E1, 0xF9401108, 0xD63F0100, 0xF9004A7F, 0x17FFFFF8),
    'second': (0xA9408408, 0xAA0803E0, 0xF9400109, 0xF9407122, 0xD61F0040),
    'thunk': (0xF9408008, 0xB40000C8, 0xF9400008, 0x2A0203E3, 0x91018022, 0xF9406904, 0xD61F0080, 0xD65F03C0),
    'by_pose': (0xF9402008, 0x3900011F, 0x14000001),
    'empty': (0xD65F03C0,)}
SLOTS, SENTINEL = 19, 0x5EE17E1A5EE17E1A
HOLDER, NAME_AT, TRIGGER, GUARD, INDEX = 0x40, 0x4C, 0x90, 0x100, 0x150
NAMES = {'StartPos_CDungeon133', 'StartPos_CDungeon090'}
POS, ROT = (4115.968, 211.444, -2692.369), (0.0, -1.0834941, 0.0)
PAUSED, SINCE, NOT_TAKEN = 'the game is paused because its window is not in front', 'Link has travelled since', 'the game did not take it'
floats = lambda *v: struct.pack('<3f', *v)       # noqa: E731


class Stopped(Exception):
    """What ends the made-up game, as it would the recomp's."""


class Game(Memory):
    """The game: its memory, and its frames, one after the other for ever, by steps: the lists made anew, then their entries handed out to three
    workers, one of which gets the travel screen, and may stand still anywhere in it (`held`: so many steps) while the others go on. `pace` says
    how many steps go by at each read and write of the app's; none while `running` is off (a game that is paused: until `wakes` more of the
    app's reads, where that is a number). `idle`: it draws and does not call the screen."""

    def __init__(self, version, seed=0, trigger=0, guard=0, **broken):
        v = self.v = VERSIONS[version]
        super().__init__({S: 0x208 if version == '1.0.0' else 0x258, LISTS_AT: 0x100, MGR: 0x400, SEQ: 0x200}      # (the most read first)
                         | {BASE + at: size for at, size in ((v['at'], 20), (v['uimgr'], 8), (v['lists'], 8), (v['starts'], 8), (v['seq'], 8),
                                                             (v['vtable'] - 0x10, 0x10 + 32 * 8), *((v[k], 4 * len(w)) for k, w in CODE.items()))})
        self.rng, self.died, self.now, self.running, self.calls, self.clock, self.jobs = random.Random(seed), None, None, True, [], 0.0, 0
        self.idle, self.wakes, self.others, self.busy, self.held = False, None, 0, False, 0
        self.usual = self.pace = lambda: self.rng.choice((0, 0, 1, 1, 2, 3, 7))
        if seed % 5 == 4:                                  # (as the app's own look at the counter is: many reads to a step of the game's)
            self.pace = lambda: self.rng.random() < 0.1
        put = lambda a, x: self.put(a, q(x))     # noqa: E731
        self.put(BASE + v['at'], bytes.fromhex(v['id']))
        put(BASE + v['uimgr'], MGR + 0x200)
        put(MGR + 0x200, MGR)
        put(MGR + 0x1E8, MGR + 0x100)
        self.put(MGR + 0x150, struct.pack('<I', 0x37))
        put(MGR + 0x158, MGR + 0x280)
        put(MGR + 0x280 + 0x20 * 8, S)
        put(BASE + v['starts'], MGR + 0x210)
        put(MGR + 0x210, 0 if broken.get('no_starts') else MGR)
        put(BASE + v['lists'], LISTS_AT + 0x80)
        put(LISTS_AT + 0x80, LISTS_AT)
        listed = bytes([5, 9, 0x21 if broken.get('off_list') else 0x20, *range(0x31, 0x38)])
        self.put(LISTS_AT + 0x2E, listed)
        self.put(LISTS_AT + v['listed'], bytes([len(listed)]))
        put(BASE + v['seq'], SEQ + 0x100)
        put(SEQ + 0x100, SEQ)
        self.put(SEQ + 0xA8, struct.pack('<I', 3))
        # The screen: its vtable of 19 (what follows them belongs to another class: a function too, and the wrong one).
        self.starts = {BASE + v[k] for k in ('first', 'second', 'thunk', 'by_pose', 'by_name', 'empty')}
        for i in range(32):
            put(BASE + v['vtable'] - 0x10 + 8 * i, 0 if i in (0, 1, 21, 22) else BASE + 0x1000 + 8 * i)
        put(BASE + v['vtable'] + 7 * 8, BASE + (0x1234 if broken.get('slot7') else v['empty']))
        if broken.get('more_slots'):
            put(BASE + v['vtable'] + 19 * 8, 1)
        self.words = {}
        for k, words in CODE.items():
            code = struct.pack('<%dI' % len(words), *words)
            self.put(BASE + v[k], bytes(len(code)) if broken.get(k) else code)
            self.words.update({BASE + v[k] + 4 * i: w for i, w in enumerate(words)})
        put(S, BASE + (0x2000 if broken.get('vtable') else v['vtable']))
        put(S + HOLDER, S + (0x50 if broken.get('holder') else NAME_AT))
        self.put(S + 0x48, struct.pack('<I', 0x100))
        self.put(S + NAME_AT, b'StartPos_Old\0')
        self.put(S + 0x18, bytes(range(1, 0x25)))
        self.put(S + INDEX, struct.pack('<i', broken.get('index', -1)))
        put(S + TRIGGER, trigger)
        put(S + GUARD, guard)
        self.screen = Memory.read(self, S, 0x208)

    # ---- the worker
    def load(self, at, size=8):
        yield
        b = Memory.read(self, at, size)
        if b is None:
            raise Stopped('a read of %#x, where nothing is' % at)
        return int.from_bytes(b, 'little')

    def store(self, at, data):
        yield
        if Memory.read(self, at, len(data)) is None:
            raise Stopped('a write at %#x, where nothing is' % at)
        self.put(at, data)

    def hand(self):
        """A worker asks for the next entry: the counter one higher (far below 256: the first of its four bytes will do)."""
        yield
        self.mem[LISTS_AT][COUNTER - LISTS_AT] += 1

    def frame(self):
        """The counter goes back to 0 as the lists are made anew; two entries of the job's own and the list's ten are handed out by it, the
        screen the fifth of them; and each of the three workers asks once more, after its last (so it ends 5 above the list's number, as on
        the running games: the record). While the one is in the screen's call the others may go through all the rest (step), so that a counter
        that moves, however often, says nothing about the call."""
        yield from self.store(COUNTER, bytes(4))
        for _ in range(5):
            yield from self.hand()
        self.others = 9                                    # (the last seven entries, and the other two workers' last asking)
        if not self.idle:
            self.busy = True
            yield from self.job()
            self.busy = False
        while self.others:
            self.others -= 1
            yield from self.hand()
        yield from self.hand()

    def job(self):
        """One frame's call: slot 7 of the screen's vtable, with the screen in x0. x1 is the job's own, x2 to x18 hold what they held."""
        x = [0xBAD0000 + i for i in range(32)]
        x[0], x[29], x[30], x[31] = S, 0, 0, 0x1000
        stack, pc = {}, 0
        pc = yield from self.load((yield from self.load(S)) + 7 * 8)
        called = True
        while pc:
            if called and pc not in self.starts:
                raise Stopped('a call of %#x, which is no function of this game' % pc)
            called = False
            if pc == BASE + self.v['by_name']:
                yield from self.by_name(x[0], x[1])
                pc = x[30]
                continue
            if pc == BASE + self.v['by_pose'] + 0xC:
                yield from self.travel(x[0], (yield from self.triple(x[1])), (yield from self.triple(x[2])))
                pc = x[30]
                continue
            w, at = self.words[pc], pc
            pc += 4
            d, n, m = w & 31, w >> 5 & 31, w >> 16 & 31
            imm12, imm7 = w >> 10 & 0xFFF, ((w >> 15 & 0x7F) ^ 0x40) - 0x40
            if w & 0xFFC00000 in (0xA9800000, 0xA8C00000):          # stp to [sp, #imm]! and ldp from [sp], #imm
                if w & 0x00400000:
                    x[d], x[w >> 10 & 31] = stack[x[n]], stack[x[n] + 8]
                x[n] += 8 * imm7
                if not w & 0x00400000:
                    stack[x[n]], stack[x[n] + 8] = x[d], x[w >> 10 & 31]
            elif w & 0xFFC00000 == 0xA9400000:                      # ldp from [xn, #imm]
                a = x[n] + 8 * imm7
                x[d], x[w >> 10 & 31] = (yield from self.load(a)), (yield from self.load(a + 8))
            elif w & 0xFFC00000 == 0xF9400000:                      # ldr from [xn, #imm]
                x[d] = stack[x[n] + 8 * imm12] if n == 31 else (yield from self.load(x[n] + 8 * imm12))
            elif w & 0xFFC00000 == 0xF9000000:                      # str to [xn, #imm], x31 the zero register
                if n == 31:
                    stack[x[n] + 8 * imm12] = x[d]
                else:
                    yield from self.store(x[n] + 8 * imm12, q(0 if d == 31 else x[d]))
            elif w & 0xFFC0001F == 0x3900001F:                      # strb wzr
                yield from self.store(x[n] + imm12, b'\0')
            elif w & 0xFFE0FFE0 in (0xAA0003E0, 0x2A0003E0):        # mov from a register
                x[d] = x[m] & (0xFFFFFFFFFFFFFFFF if w >> 31 else 0xFFFFFFFF)
            elif w & 0xFFC00000 == 0x91000000:                      # add of a constant (mov x29, sp too)
                x[d] = x[n] + imm12
            elif w & 0xFE000000 == 0xB4000000:                      # cbz, cbnz
                if (x[d] == 0) != bool(w & 0x01000000):
                    pc = at + 4 * (((w >> 5 & 0x7FFFF) ^ 0x40000) - 0x40000)
            elif w & 0xFC000000 == 0x14000000:                      # b
                pc = at + 4 * (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000)
            elif w & 0xFFFFFC1F in (0xD63F0000, 0xD61F0000):        # blr, br
                called = True
                if w & 0x00200000:
                    x[30] = pc
                pc = x[n]
            elif w == 0xD65F03C0:                                   # ret
                pc = x[30]
            else:
                raise AssertionError('no such instruction in the record: %#x' % w)

    def triple(self, at):
        lo, hi = (yield from self.load(at)), (yield from self.load(at + 8, 4))
        return struct.pack('<QI', lo, hi)

    def by_name(self, helper, name):
        """The travel by a name: x1 is the address of the name's place. It copies the name into the helper's own buffer, whose last byte it
        makes 0, and looks it up; one it does not know changes nothing else."""
        at, text = (yield from self.load(name)), b''
        while not text.endswith(b'\0'):
            text += bytes([(yield from self.load(at + len(text), 1))])
        if at != helper + NAME_AT:
            yield from self.store(helper + NAME_AT, text)
        yield from self.store(helper + NAME_AT + 0xFF, b'\0')
        if text[:-1].decode() in NAMES:
            yield from self.travel(helper, floats(1.0, 2.0, 3.0), floats(0.0, 4.0, 0.0), text[:-1].decode())

    def travel(self, helper, pos, rot, name=None):
        """What both calls go on to: the helper filled, its + 0x18 first."""
        yield from self.store(helper + 0x18, q(0x1122334455667788))
        yield from self.store(helper + 0x20, floats(0, *struct.unpack('<2f', pos[:8])))
        yield from self.store(helper + 0x24, pos)
        yield from self.store(helper + 0x30, rot)
        self.calls.append((helper, name, struct.unpack('<3f', pos), struct.unpack('<3f', rot), struct.unpack('<i', Memory.read(self, helper + INDEX, 4))[0]))

    def step(self, n):
        for _ in range(n):
            if self.died or not self.running:
                return
            if self.now is None:
                self.now, self.jobs = self.frame(), self.jobs + 1
            if self.busy and not self.held and self.rng.random() < 0.01:
                self.held = self.rng.randrange(60)         # (the system gives the worker's time to something else)
            if self.others and self.rng.random() < (0.5 if self.held else 0.1):
                self.others -= 1
                list(self.hand())
            if self.held:
                self.held -= 1
                continue
            try:
                next(self.now)
            except StopIteration:
                self.now = None
            except Stopped as e:
                self.died = str(e)

    def frames(self, n):
        """The frame under way to its end, and n more."""
        end = self.jobs + n
        while self.running and not self.died and (self.jobs < end or self.now is not None):
            self.step(1)

    # ---- as the app sees it
    def read(self, addr, size):
        if not self.running and self.wakes is not None:
            self.wakes -= 1
            if self.wakes <= 0:                            # (its threads do not go on all at once)
                self.running, self.held = True, self.rng.randrange(60) if self.busy else 0
        self.step(self.pace())
        return Memory.read(self, addr, size)

    def perf_counter(self):
        self.clock += 1e-5 if self.running and not self.died else 2e-3       # (a look at a paused game takes its whole time: in fewer steps)
        return self.clock

    def sleep(self, seconds):
        """The app sleeping: three frames go by in a tenth of a second, at the 30 a second the game is slowest at; fewer in less."""
        self.clock += seconds
        self.frames(int(seconds * 30)) if seconds >= 1 / 30 else self.step(self.usual())


class App:
    """The app's hands on the made-up game: each write in order, and one at which the app dies (dies_at: it and all that would come after
    never happen), that alone fails (fails_at), or that is taken and does not hold (lost_at)."""

    def __init__(self, m, dies_at=None, fails_at=None, lost_at=None):
        self.m, self.dies_at, self.fails_at, self.lost_at, self.writes, self.pages, self.asked = m, dies_at, fails_at, lost_at, [], [], []
        self.real = ft._win32()                            # (the mutex and the rest are the real ones)

    @property
    def dead(self):
        return self.dies_at is not None and len(self.writes) >= self.dies_at

    def write(self, handle, proc, addr, data):
        self.m.step(self.m.pace())
        self.writes.append((addr, bytes(data)))
        if self.dead or len(self.writes) == self.fails_at:
            raise OSError('the write did not go through')
        if len(self.writes) != self.lost_at:
            self.m.put(addr, data)
        self.m.step(self.m.pace())

    def sleep(self, seconds):
        if not self.dead:
            self.m.sleep(seconds)

    def perf_counter(self):
        return self.m.perf_counter()

    def __getattr__(self, name):
        return getattr(self.real, name)

    def VirtualAllocEx(self, h, at, size, kind, prot):
        self.pages.append((size, kind, prot))
        self.m.mem[PAGE_AT] = bytearray(size)
        return PAGE_AT

    def VirtualFreeEx(self, h, page, size, kind):
        if self.dead:
            return 0
        self.pages.append((page, size, kind))
        self.m.mem.pop(page)
        return 1

    def __enter__(self):
        self.all = nested(patched(mp, Proc=lambda pid: self.m, pid_of_any=lambda names: (PID, 'totk.exe'), k32=K32), patched(gamecode, main_base=lambda p: BASE),
                          patched(ls, open_writer=lambda pid, reader: 1, write=self.write),
                          patched(ft, time=self, _win32=lambda: self, MUTEX=r'Local\TotKNotesTest-%d' % os.getpid(), names=lambda romfs=None: NAMES,
                                  _lacks=lambda pid, base, wanted: self.asked.append((pid, base, set(wanted))) or []))
        self.all.__enter__()
        return self

    def __exit__(self, *e):
        self.all.__exit__(*e)


by_name = lambda **kw: ft.go('StartPos_CDungeon133', pid=PID, **kw)                      # noqa: E731
by_pose = lambda **kw: ft.go_medallion(1, POS, ROT, pid=PID, **kw)                       # noqa: E731
CALLS = {by_name: (S, 'StartPos_CDungeon133', (1.0, 2.0, 3.0), (0.0, 4.0, 0.0), -1),
         by_pose: (S, None, struct.unpack('<3f', floats(*POS)), struct.unpack('<3f', floats(*ROT)), 1)}
# (a call held up by a pause and made after the app has answered: a medallion's index has been taken out by then)
HELD = {way: (*call[:4], -1) for way, call in CALLS.items()}
WAYS = ((by_name, 'to a place by its name'), (by_pose, 'to a medallion'))
MANY = 250               # orders of the two processes' steps tried for each kind of run


def clean(m):
    """What must hold when the app is through, whatever happened: the game alive, and nothing of the app's in it. Returns what does not."""
    m.frames(3)
    bad = [m.died] if m.died else []
    if Memory.read(m, S, 8) != q(BASE + m.v['vtable']):
        bad.append('the vtable pointer')
    bad += ['a word at + %#x' % at for at in (TRIGGER, GUARD) if Memory.read(m, S + at, 8) != q(0)]
    if PAGE_AT in m.mem:
        bad.append('the page')
    return bad


def untouched(m):
    """Whether the screen is, byte for byte, what it was before the app came."""
    return Memory.read(m, S, 0x208) == m.screen


def travels():
    for version in VERSIONS:
        for way, what in WAYS:
            wrong, ms = {}, []
            for seed in range(MANY):
                m = Game(version, seed)
                with App(m) as app:
                    got = way()
                bad = clean(m)
                if not (got.get('ok') and got.get('page') == 'freed' and got.get('state') == 3 and got['why'] == ''):
                    bad.append(got)
                if m.calls != [CALLS[way]]:
                    bad.append(m.calls)
                if m.screen[0x3C:NAME_AT] != Memory.read(m, S + 0x3C, NAME_AT - 0x3C) or m.screen[0x154:] != Memory.read(m, S + 0x154, 0x208 - 0x154):
                    bad.append('something else of the screen')
                if app.pages != [(0x1000, 0x3000, 0x04), (PAGE_AT, 0, 0x8000)]:
                    bad.append(app.pages)
                wrong.update({seed: bad} if bad else {})
                ms.append(got.get('ms'))
            check('%s, %s: %d orders, one call each, with the right place, and nothing left' % (version, what, MANY), not wrong, dict(list(wrong.items())[:3]))
            check('... in a few ms', all(x is not None and 0 < x < 100 for x in ms), ms[:9])
            check('... the program asked for the five functions the game is given', app.asked and all(a == (PID, BASE, {
                m.v[k] for k in ('first', 'second', 'by_name', 'thunk', 'by_pose')}) for a in app.asked), app.asked)
            named = Memory.read(m, S + NAME_AT, 0x44).split(b'\0')[0]
            check('... and the name and the index as the game\'s own travel leaves them',
                  (named, Memory.read(m, S + INDEX, 4)) == ((b'StartPos_CDungeon133', b'\xff' * 4) if way is by_name else (b'', b'\1\0\0\0')), named)

    # With the game's map open: closed by the app's step for it, only after the travel and with the screen its own again.
    m, seen = Game('1.2.1'), []
    with App(m), patched(ft, _close_map=lambda g, plan: seen.append((plan, len(m.calls), g.u64(S))) or 'closed'):
        got = by_name(close_map={'the': 'plan'})
    check('the open map is closed once Link travels', got.get('map') == 'closed' and seen == [({'the': 'plan'}, 1, BASE + m.v['vtable'])], (got, seen))


def not_taken():
    for version in VERSIONS:
        for way, what in WAYS:
            # A game that draws and does not make the call: given up on, everything as it was.
            m = Game(version)
            m.idle = True
            with App(m) as app:
                got = way()
            m.idle = False
            check('%s, %s: a game that never calls is told so' % (version, what), got.get('why') == NOT_TAKEN and got.get('page') == 'freed', got)
            check('... and every byte is as it was', untouched(m) and not clean(m) and not m.calls, clean(m))
            # One that pauses once the app has begun (at any of its writes, and any number of steps into a frame) and goes on much later: what
            # is in it by then stays in it, harmless. The app that waited for it asks again as it goes on, as livedata._waiter does (or the next
            # start's recover looks first): in all of it Link is to travel once.
            wrong, paused, late, before = {}, 0, 0, 0
            for seed in range(MANY * 4):
                m = Game(version, seed)
                with App(m) as app:
                    write, at, steps = app.write, seed % 8 + 1, seed % 41

                    def halts(handle, proc, addr, data):
                        write(handle, proc, addr, data)
                        if len(app.writes) == at:
                            m.step(steps)
                            m.running = False
                    with patched(ls, write=halts):
                        got = way()
                    if m.running:
                        continue                                   # (that many writes were not made)
                    paused += 1
                    # (begun: the helper's first word is the travel's, so the call under way will end as the game goes on)
                    begun, bad = bool(m.calls) or Memory.read(m, S + 0x18, 8) == q(0x1122334455667788), []
                    before += begun and not m.calls
                    if (got.get('ok'), got.get('why')) != ((True, '') if begun else (False, PAUSED)):
                        bad.append((got, begun, m.calls[:]))
                    # (the medallion's index: with a pair left in the game it would be there for the game's own map to travel with)
                    if not begun and Memory.read(m, S + INDEX, 4) != b'\xff' * 4:
                        bad.append('the index left in a paused game')
                    held = Memory.read(m, S, 8) != q(BASE + m.v['vtable'])
                    if ft.why_not(PID, m, BASE) is not None or ft.recover(pid=PID) or held != (Memory.read(m, S, 8) != q(BASE + m.v['vtable'])):
                        bad.append('looked at while it is paused')
                    m.running = True
                    if seed % 3 == 0:
                        ft.recover(pid=PID)
                    again = way() if not begun else {}
                    late += again.get('why') == SINCE
                    if again and not again.get('ok') and again.get('why') != SINCE:
                        bad.append(again)
                    m.frames(4)
                    ft.recover(pid=PID)
                    bad += [x for x in clean(m) if x != 'the page']    # (one no longer in use, 4 KB, may stay: it cannot be known to be free)
                    # (looked at by recover in between, a call made since is no longer told apart from no call: the one case of two)
                    if m.calls not in ([[CALLS[way]]] if begun or again.get('why') != SINCE else [[HELD[way]]]) \
                            and not (seed % 3 == 0 and not begun and m.calls == [HELD[way], CALLS[way]]):
                        bad.append(m.calls[:])
                wrong.update({(seed, at, steps): bad} if bad else {})
            check('... one that pauses anywhere in between and goes on later (%d runs; %d calls half made, %d made as it went on): one travel, and all put back'
                  % (paused, before, late), not wrong and paused > MANY and late and before, (paused, before, late, dict(list(wrong.items())[:3])))
            # One whose pause ends while the app still waits for the call, or while it looks whether the game goes on (review, 2026-12-24): the
            # app then answers at once, and what it answers is so. The pause begins at any step after the arming; told that the game is
            # paused, the player asks again at once, until it goes on: in some of the runs that is while the second or the third request looks.
            wrong, ends = {}, collections.Counter()
            for seed in range(MANY * 4):
                m = Game(version, seed)
                with App(m) as app:
                    write = app.write

                    def halts(handle, proc, addr, data):
                        write(handle, proc, addr, data)
                        if addr == S + TRIGGER and data != q(0):
                            m.step(seed % 41)
                            m.running, m.wakes = False, m.rng.randrange(1, 1100 if seed % 3 == 0 else 420)
                    with patched(ls, write=halts):
                        got = way()
                    why = got.get('why')
                    ends[why] += 1
                    again = got
                    for _ in range(20):                            # (it goes on after a few, unless the game is dead)
                        again = way() if again.get('why') == PAUSED else again
                    m.running = True
                    m.frames(4)
                    ft.recover(pid=PID)
                bad = clean(m)
                if not (again.get('ok') if again.get('why') == '' else again['why'] in ((NOT_TAKEN,) if why == NOT_TAKEN else (SINCE,))):
                    bad.append((got, again))
                # (with its index or without: the game may go on between the app's last look at the helper and its next write)
                if m.calls not in ([[]] if why == NOT_TAKEN else [[CALLS[way]], [HELD[way]]][:1 + (again.get('why') == SINCE)]) or why == NOT_TAKEN and not untouched(m):
                    bad.append((got, again, m.calls[:]))
                wrong.update({seed: bad} if bad else {})
            check('... one whose pause ends while the app waits or looks (%s): the answer is so, one travel at the most, and all put back'
                  % ', '.join('%d %s' % (n, {'': 'made', NOT_TAKEN: 'given up on', PAUSED: 'left in it'}.get(w, w)) for w, n in ends.most_common()),
                  not wrong and set(ends) == {'', NOT_TAKEN, PAUSED} and min(ends.values()) > MANY // 10, (ends, dict(list(wrong.items())[:3])))
        # A name the travel call does not know: it returns, the trigger is back at 0, and the helper says that nothing went.
        m = Game(version)
        with App(m), patched(ft, names=lambda romfs=None: {'StartPos_Nowhere'}):
            got = ft.go('StartPos_Nowhere', pid=PID)
        check('%s: a call that comes to nothing is no travel, and every byte is as it was' % version,
              got.get('why') == NOT_TAKEN and not clean(m) and untouched(m), (got, clean(m)))


def made_anew():
    """The game makes its screens anew while the app waits for the call or looks whether the game goes on (a save loaded, the title screen): what
    stands where the screen was is the game's then, and not one byte of it is written."""
    for version in VERSIONS:
        for way, what in WAYS:
            wrong = {}
            for seed in range(MANY):
                m = Game(version, seed)
                m.idle, left = True, [m.rng.randrange(560), None]
                other = bytearray(m.rng.randrange(256) for _ in range(0x208))
                if seed % 2:                                   # (nothing where the trigger was: as if the game had put it back)
                    other[TRIGGER:TRIGGER + 8] = bytes(8)
                with App(m) as app:
                    write, read = app.write, m.read

                    def armed(handle, proc, addr, data):
                        write(handle, proc, addr, data)
                        if addr == S + TRIGGER and data != q(0):
                            m.read = anew

                    def anew(addr, size):
                        # (at a look that something may have changed before: the wait's own, the counter's, or whose screen it is)
                        left[0] -= 1
                        if left[0] < 0 and (addr in (S, COUNTER) or addr == left[1] == S + TRIGGER):
                            m.put(S, other)
                            m.read = read
                        left[1] = addr
                        return read(addr, size)
                    with patched(ls, write=armed):
                        got = way()
                if Memory.read(m, S, 0x208) != other or got.get('why') != NOT_TAKEN or got.get('page') != 'freed' or m.calls or m.died:
                    wrong[seed] = got, m.died, [i for i, (a, b) in enumerate(zip(Memory.read(m, S, 0x208), other)) if a != b][:9]
            check('%s, %s: the screens made anew meanwhile: not a byte written to what is there now' % (version, what), not wrong, dict(list(wrong.items())[:3]))


def the_answer_stands():
    """Link travels, and the game goes away before the app is through: he travelled all the same, and the page counts as kept."""
    for way, what in WAYS:
        m = Game('1.2.1')
        with App(m) as app:
            write = app.write

            def gone(handle, proc, addr, data):
                write(handle, proc, addr, data)
                if addr == S and data == q(BASE + m.v['vtable']):
                    m.read = lambda addr, size: None           # (as memprobe answers for memory that is not there)
            with patched(ls, write=gone):
                got = way()
        check('%s: the game gone after the travel: it is still said to have been made' % what, got.get('ok') is True and got.get('page') == 'kept'
              and m.calls == [CALLS[way]], got)


def cut_short():
    for version in VERSIONS:
        for way, what, idle in [(*w, i) for w in WAYS for i in (False, True)]:
            # (idle: the game draws and does not make the call, so that everything is put back; from the writes on it does again)
            m = Game(version)
            m.idle = idle
            with App(m) as app:
                way()
            what += ', given up on' if idle else ''
            count, fails, dies, again = len(app.writes), {}, {}, {}
            for at in range(1, count + 1):
                for seed in range(20):
                    # one write that fails: the app is still there, and puts back what it can
                    m = Game(version, seed)
                    m.idle = idle
                    with App(m, fails_at=at) as app:
                        got = way()
                        m.idle = False
                        left = clean(m)
                        ft.recover(pid=PID)
                    if got.get('ok') or len(m.calls) > 1 or m.died or clean(m) or not (m.calls or untouched(m)):
                        fails[at, seed] = got, left, clean(m)
                    # the app gone from that write on: the game goes on, with one travel at the most ...
                    m = Game(version, seed)
                    m.idle = idle
                    with App(m, dies_at=at):
                        way()
                    m.idle = False
                    m.frames(5)
                    if m.died or len(m.calls) > 1:
                        dies[at, seed] = m.died, m.calls
                    # ... and the app's next start takes out what was left, or its next travel does
                    with App(m) as app:
                        fixed = ft.recover(pid=PID)
                        bad = [x for x in clean(m) if x != 'the page']      # (one never swapped in is not found again: 4 KB)
                        if bad or fixed is not any(a == S for a, _ in app.writes) or not (m.calls or untouched(m)):
                            again[at, seed] = bad, fixed, m.calls, untouched(m)
                        made = len(m.calls)
                        got = by_name()
                    if not got.get('ok') or len(m.calls) != made + 1 or m.died:
                        again[at, seed] = got, m.calls, m.died
            check('%s, %s: any of the %d writes failing: no second call, and nothing left after a repair' % (version, what, count), not fails, dict(list(fails.items())[:3]))
            check('... the app gone at any of them: the game goes on, with one travel at the most', not dies, dict(list(dies.items())[:3]))
            check('... and what it left is put back at the next start, every byte of it where Link did not travel', not again, dict(list(again.items())[:3]))
            m = Game(version)
            with App(m, lost_at=1) as app:
                got = way()
            check('... a page that does not hold what was written to it: nothing else is written', got.get('why') == 'the game could not be written'
                  and got.get('page') == 'freed' and [a for a, _ in app.writes] == [PAGE_AT] and untouched(m) and not clean(m) and not m.calls, (got, clean(m)))
    m = Game('1.0.0')
    with App(m) as app:
        check('a game with nothing of the app\'s in it needs no repair', ft.recover(pid=PID) is False and not app.writes, app.writes)
    # A vtable pointer that is neither the screen's own nor the app's page: not the app's to touch.
    m = Game('1.0.0', vtable=True)
    with App(m) as app:
        check('... nor is another vtable pointer touched', ft.recover(pid=PID) is False and not app.writes, app.writes)


def gate():
    for version in VERSIONS:
        for broken, word in ((dict(vtable=True), 'as the app left it'), (dict(slot7=True), 'empty slot'), (dict(more_slots=True), 'more methods'),
                             (dict(holder=True), 'somewhere else'), (dict(first=True), 'not the measured one'), (dict(second=True), 'not the measured one'),
                             (dict(trigger=1), 'as the app left it'), (dict(guard=1), 'as the app left it'), (dict(no_starts=True), 'no save'),
                             (dict(off_list=True), 'not drawing')):
            m = Game(version, **broken)
            m.idle = True                                          # (it goes on: with some of these its own call would be of nothing)
            with App(m) as app:
                why, got = ft.why_not(PID, m, BASE), by_name()
            check('%s: refused, nothing written: %s' % (version, broken), why and word in why and got.get('why') == why and not app.writes and not app.pages, (why, got))
        for broken, word in ((dict(thunk=True), 'not the measured one'), (dict(by_pose=True), 'not the measured one'), (dict(index=2), 'already travelling')):
            m = Game(version, **broken)
            with App(m) as app:
                why, got = ft.why_not(PID, m, BASE), by_pose()
            check('%s: a medallion refused, nothing written: %s' % (version, broken), why is None and word in got.get('why', '') and not app.writes and not app.pages, (why, got))
        m = Game(version)
        m.running = False
        with App(m) as app:
            why, got = ft.why_not(PID, m, BASE), by_name()
        check('%s: a paused game is refused, nothing written' % version, why is None and 'paused' in got.get('why', '') and not app.writes, (why, got))
        with App(Game(version)) as app:
            check('%s: a sound game is offered it' % version, ft.why_not(PID, app.m, BASE) is None and ft.why_not() is None and not app.writes, ft.why_not())
            kept = ft.report(PID)
            check('... and the report has the two words of the screen it takes', kept['globals'] == [0, 0] and kept['why_not'] is None, kept)
        with App(Game(version)), patched(ft, _lacks=lambda *a: [VERSIONS[version]['second']]):
            check('%s: a program without one of the functions is not' % version, ft.why_not() == ft.ANOTHER_WAY and by_name()['why'] == ft.ANOTHER_WAY)
        m = Game(version)
        m.start = 0x100000000000
        with App(m) as app:
            check('%s: nor one that keeps the game in a window of its own' % version, ft.why_not() == ft.ANOTHER_WAY and by_name()['why'] == ft.ANOTHER_WAY and not app.writes)
        # Held back from the releases until the player has watched a run of it.
        with App(Game(version)) as app, patched(ft, OLDER_VERSIONS=False):
            check('%s: held back, and nothing written' % version, ft.why_not() == ft.NOT_RELEASED and by_name()['why'] == ft.NOT_RELEASED
                  and by_pose()['why'] == ft.NOT_RELEASED and not app.writes and not app.pages, ft.why_not())
        # A version nobody has measured, by its build id; and one that has a row but no places for this.
        m = Game(version)
        m.put(BASE + m.v['at'], b'\1')
        with App(m) as app:
            check('%s with another build id: not measured' % version, 'not been measured' in ft.why_not() and 'not been measured' in by_name()['why'] and not app.writes)
        rows = [{k: x for k, x in b.items() if k != 'travel'} for b in builds.BUILDS]
        with App(Game(version)) as app, patched(builds, BUILDS=rows):
            check('%s with no places for a travel in its row: not measured' % version, 'not been measured' in ft.why_not() and not app.writes)


def not_the_other_way():
    """1.4.3's way borrows two words that these versions' own menus write, at places that are 1.4.3's: never here, whoever asks for it."""
    for version in VERSIONS:
        with App(Game(version)) as app:
            g = ft._open(PID)
            g.h = 1
            try:
                got = ft._armed(g, S, BASE + 0x1000, S, lambda: None, (S + 0x18, 8, SENTINEL, False), 0.01)
            except ft.Refused as e:
                got = str(e)
        check('%s: 1.4.3\'s way refuses it, and nothing is written' % version, got == ft.ANOTHER_WAY and not app.writes and untouched(app.m), got)


def held_back():
    """No release has this way before the player has watched it: the module as the packaged program loads it (PyInstaller sets
    sys.frozen) and as the scripts do. 1.4.3's own way does not go by it (test_fasttravel.py)."""
    def loaded(**packaged):
        spec = importlib.util.spec_from_file_location('fasttravel_again', ft.__file__)
        mod = importlib.util.module_from_spec(spec)
        try:
            vars(sys).update(packaged)
            spec.loader.exec_module(mod)
        finally:
            for k in packaged:
                delattr(sys, k)
        return mod.OLDER_VERSIONS
    check('the older versions: on offer from the scripts, not in the packaged program', loaded() is True and loaded(frozen=True) is False)


def the_canary():
    """The research canary's call (spike/travel_pair.py): _paired with a function of the game's own that is no travel, on an object of its own."""
    m = Game('1.2.1')
    m.starts.add(BASE + 0x5000)
    m.words[BASE + 0x5000] = 0x3900003F                    # strb wzr, [x1]
    m.words[BASE + 0x5004] = 0xD65F03C0
    m.mem[0x700000000] = bytearray(0x200)
    m.put(0x700000000, q(0x700000008))                     # (its vtable, whose slot 28 is the function)
    m.put(0x700000008 + 28 * 8, q(BASE + 0x5000))
    m.put(0x700000180, b'\7\7')
    with App(m) as app:
        g = ft._open(PID)
        g.h = 1
        page = ft._alloc_page(g)
        got = ft._paired(g, S, page, 0x5000, 0x700000180, lambda: None, 0.5, obj=0x700000000)
        ft._free_page(g, S, page)
    check('a canary: the function called once on the object it is given, and no travel seen', got[:2] == (True, False) and not clean(m) and untouched(m)
          and Memory.read(m, 0x700000180, 2) == b'\0\7' and not m.calls and app.writes, (got, clean(m)))


if __name__ == '__main__':
    travels()
    not_taken()
    made_anew()
    the_answer_stands()
    cut_short()
    gate()
    not_the_other_way()
    held_back()
    the_canary()
    raise SystemExit(done())
