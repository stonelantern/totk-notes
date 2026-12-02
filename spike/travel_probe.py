"""Gate 5 of fast travel route A (docs/RESEARCH.md "Fast travel from the app (route A)"): the canary. It runs the
whole sequence the travel will use, with a harmless target instead of the travel call, and measures the one thing
the design claims and cannot prove on paper -- that exactly one call happens per arming.

Nothing of the travel is involved. The target is `main+0x11e26f4`, four instructions that write the constant
0x5f7ffff0 through x1 and return, touching nothing else; the argument is a spare word of UI screen 0x20's own name
buffer. Per run the probe arms, waits for that word to change, repoints the argument at a SECOND word, disarms, and
then reads the second word: **it must still be zero**. A control run at the end arms and waits half a second before
disarming, which must set the second word -- otherwise the whole measurement would pass without proving anything.

What is written, and nothing else: the 21-word copy of screen 0x20's vtable into the spare tail of that screen's own
name buffer, the screen's vtable pointer, and the two words of the allocator hook at main+0x3a270e0 / +0x3a270e8
that are zero in this build and that nothing in the game writes. No memory is allocated in the game process and no
executable code is written: every address written as a code pointer is a function start of the recomp's lift. Each
pointer goes in one aligned 8-byte write of its own, because a worker thread reads the vtable pointer every frame.

Everything is put back at the end, and `recover` undoes a setup left behind by a probe that died.

  travel_probe.py check      the pre-arm gate only: reads, writes nothing
  travel_probe.py recover    puts back a vtable pointer and globals left behind, if any
  travel_probe.py run [N]    the canary, N arms (20 by default) and the control run
  travel_probe.py travel NAME   gate 6: one real fast travel, the same sequence with the travel call as the target
                             and the destination's start-position name (StartPos_CDungeon133 and the like). Link
                             should be in the open world and the game saved first.
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel                    # noqa: E402
import gamecode                      # noqa: E402
import livestamps as ls              # noqa: E402
import memprobe as mp                # noqa: E402

UIMGR = 0x395dc70        # the UI manager's global: *(*(UIMGR)) -> manager, +0x1e8 its screen manager
SCREEN = 0x20            # the travel helper's screen id
REAL_VT = 0x36d8f38      # that screen's own vtable, 19 entries (slots 19 and 20 are zero, slot 21 another class)
SLOTS = 19
RET_SLOT7 = 0x1fd146c    # its slot 7 today: a bare `ret`
STUB = 0x609848          # x2 = *(G_TARGET); x1 = *(G_ARG); br x2 -- with x0 left as the screen
G_TARGET = 0x3a270e0     # the stub's call target
G_ARG = 0x3a270e8        # the stub's second argument
CANARY = 0x11e26f4       # mov w8, #0x5f7ffff0; str w8, [x1]; mov w0, wzr; ret
MARK = 0x5f7ffff0
STARTPOS_ROOT = 0x3961b10   # 1fd1700 dereferences this; null at the title screen
TRAVEL = 0x1fd1700       # the travel call itself: 1fd1700(helper, &name)
SEQ_MGR = 0x395dff8      # the sequence manager the queue works on; +0xa8 its state word, bit 14 set after queueing
SENTINEL = 0x5EE17E1A5EE17E1A   # written into helper+0x18, which 1fd147c overwrites first thing it does
HELPER_POS = 0x18        # the bytes 1fd147c fills: watching these is how the app knows its call went through
LISTS = 0x396a928        # the per-frame screen id lists, through *(*(LISTS))

COPY = 0x90              # where the copy goes in the screen's name buffer (21 words, so it ends at +0x137)
VPTR = COPY + 0x10       # the vtable pointer the app writes points past the two leading words
WORD_A = 0x138           # the canary's first word, clear of the copy
WORD_B = 0x140           # and the second: a call after the argument is repointed lands here
TAIL = (COPY, 0x148)     # everything the probe touches in the buffer, saved and put back

NAME_LIMIT = 0x44        # a name this long or longer would reach the copy; no game name is near it


class Probe:
    def __init__(self):
        self.p = mp.Proc(mp.pid_of('totk.exe'))
        self.base = gamecode.main_base(self.p)
        self.h = None

    def u64(self, a):
        return struct.unpack('<Q', self.p.read(a, 8))[0]

    def u32(self, a):
        return struct.unpack('<I', self.p.read(a, 4))[0]

    def text(self, a, n=64):
        return self.p.read(a, n).split(b'\x00')[0].decode('ascii', 'replace')

    def g(self, off):
        return self.base + off

    def screen(self):
        """UI screen 0x20, found through the manager each time: a reload makes a new one, and writing at the old
        address would be writing into freed memory."""
        mgr = self.u64(self.u64(self.g(UIMGR)))
        screens = self.u64(mgr + 0x1e8)
        if self.u64(screens + 0x50) & 0xFFFFFFFF <= SCREEN:
            raise SystemExit('the screen manager has no screen %#x' % SCREEN)
        s = self.u64(self.u64(screens + 0x58) + SCREEN * 8)
        if not s:
            raise SystemExit('screen %#x is not resident' % SCREEN)
        return s

    def on_list(self):
        """Is the screen on the per-frame list the job main+0xea5ed0 works through? Without that nothing calls it."""
        lists = self.u64(self.u64(self.g(LISTS)))
        d = self.p.read(lists, 0x68)
        return SCREEN in d[0x2e:0x2e + d[0x67]]

    def open_writer(self):
        self.h = ls.open_writer(self.p.pid if hasattr(self.p, 'pid') else mp.pid_of('totk.exe'), self.p)

    def w(self, addr, data):
        ls.write(self.h, self.p, addr, data)

    def w64(self, addr, value):
        self.w(addr, struct.pack('<Q', value))


def gate(pr, s):
    """Everything that must hold before a single byte is written. Each is read from the running game, so it holds on
    whatever build is running rather than on this one's addresses being assumed."""
    facts, bad = [], []

    def want(name, ok, got):
        facts.append('  %-46s %s' % (name, got))
        if not ok:
            bad.append(name)

    vt = pr.u64(s)
    want('screen 0x20 vtable is its own', vt == pr.g(REAL_VT), 'main+%#x' % (vt - pr.base))
    want('its slot 7 is the bare ret', pr.u64(vt + 7 * 8) == pr.g(RET_SLOT7),
         'main+%#x' % (pr.u64(vt + 7 * 8) - pr.base))
    want('slots 19 and 20 are zero (19 entries)', pr.u64(vt + 19 * 8) == 0 and pr.u64(vt + 20 * 8) == 0,
         '%#x %#x' % (pr.u64(vt + 19 * 8), pr.u64(vt + 20 * 8)))
    want('its name holder points at +0x4c', pr.u64(s + 0x40) == s + 0x4c, '%#x' % (pr.u64(s + 0x40) - s))
    want('its capacity is 0x100', pr.u32(s + 0x48) == 0x100, '%#x' % pr.u32(s + 0x48))
    want('its warp-out events are there',
         pr.text(pr.u64(s + 0x168)) == 'DmF_SY_WarpIn' and pr.text(pr.u64(s + 0x208)) == 'DmF_SY_PadEndAndWarp',
         '%r %r' % (pr.text(pr.u64(s + 0x168)), pr.text(pr.u64(s + 0x208))))
    name = pr.text(pr.u64(s + 0x40), 0x100)
    want('the name in it is short enough', len(name) < NAME_LIMIT, '%r' % name)
    words = pr.p.read(pr.g(STUB), 16).hex(' ')
    import xref
    want('the stub is this build own four words', pr.p.read(pr.g(STUB), 16) == xref.IMG[STUB:STUB + 16], words)
    want('the call target global is zero', pr.u64(pr.g(G_TARGET)) == 0, '%#x' % pr.u64(pr.g(G_TARGET)))
    want('the argument global is zero', pr.u64(pr.g(G_ARG)) == 0, '%#x' % pr.u64(pr.g(G_ARG)))
    want('the start-position root is there', pr.u64(pr.g(STARTPOS_ROOT)) != 0, '%#x' % pr.u64(pr.g(STARTPOS_ROOT)))
    want('the screen is on the per-frame list', pr.on_list(), 'yes' if pr.on_list() else 'NO')
    want('the canary writes a constant through x1', pr.p.read(pr.g(CANARY), 16) == xref.IMG[CANARY:CANARY + 16],
         pr.p.read(pr.g(CANARY), 16).hex(' '))
    print('\n'.join(facts))
    return bad


def recover(pr=None, quiet=False):
    """Put back a setup a probe died in the middle of: the screen's own vtable pointer, then both globals. It
    repairs rather than refuses, because a left-behind swap makes the game queue work every frame for ever."""
    pr = pr or Probe()
    s = pr.screen()
    vt, gt, ga = pr.u64(s), pr.u64(pr.g(G_TARGET)), pr.u64(pr.g(G_ARG))
    if vt == pr.g(REAL_VT) and gt == 0 and ga == 0:
        if not quiet:
            print('nothing to recover (vtable main+%#x, both globals zero)' % (vt - pr.base))
        return False
    print('recovering: vtable main+%#x, target %#x, argument %#x' % (vt - pr.base, gt, ga))
    pr.open_writer()
    if vt != pr.g(REAL_VT):
        pr.w64(s, pr.g(REAL_VT))
    pr.w64(pr.g(G_TARGET), 0)
    pr.w64(pr.g(G_ARG), 0)
    print('recovered: vtable main+%#x, target %#x, argument %#x'
          % (pr.u64(s) - pr.base, pr.u64(pr.g(G_TARGET)), pr.u64(pr.g(G_ARG))))
    return True


def run(runs=20, deadline=2.0):
    pr = Probe()
    print('game at main %#x' % pr.base)
    recover(pr, quiet=True)
    s = pr.screen()
    print('screen 0x20 at %#x' % s)
    bad = gate(pr, s)
    if bad:
        raise SystemExit('the pre-arm gate refused: %s' % bad)
    print('the gate passed; writing.')
    pr.open_writer()
    saved_tail = pr.p.read(s + TAIL[0], TAIL[1] - TAIL[0])
    # The copy is the screen's own vtable with slot 7 alone changed to the stub: the two leading words (both zero in
    # this build, so no typeinfo), then the 19 entries read from the live vtable rather than from the image.
    entries = bytearray(pr.p.read(pr.g(REAL_VT), SLOTS * 8))
    entries[7 * 8:8 * 8] = struct.pack('<Q', pr.g(STUB))
    copy = b'\x00' * 16 + bytes(entries)
    rows = []
    try:
        pr.w(s + COPY, copy)                       # the 21-word copy, in the buffer's spare tail
        pr.w64(pr.g(G_ARG), s + WORD_A)
        pr.w64(pr.g(G_TARGET), pr.g(RET_SLOT7))    # the stub now lands on the bare ret: harmless
        pr.w64(s, s + VPTR)                        # swap: every frame calls that ret and nothing happens
        time.sleep(0.2)
        if pr.u32(s + WORD_A) or pr.u32(s + WORD_B):
            raise SystemExit('a word moved before anything was armed')
        for n in range(runs + 1):
            control = n == runs
            pr.w(s + WORD_A, b'\x00' * 16)
            pr.w64(pr.g(G_ARG), s + WORD_A)
            # The same window the app itself uses (fasttravel.tight): the collector off, a short switch interval
            # and the thread lifted, because this is measured under a server's load and that is what it has to hold
            # under.
            with fasttravel.tight():
                t0 = time.perf_counter()
                pr.w64(pr.g(G_TARGET), pr.g(CANARY))   # arm
                hit = None
                while time.perf_counter() - t0 < deadline:
                    if pr.u32(s + WORD_A) == MARK:
                        hit = time.perf_counter()
                        break
                pr.w64(pr.g(G_ARG), s + WORD_B)
                if not control:
                    pr.w64(pr.g(G_TARGET), pr.g(RET_SLOT7))   # disarm
                    t2 = time.perf_counter()
            if control:
                # The control is what stops this measuring nothing. On an ordinary run the argument is repointed and
                # the target disarmed in the same breath, so the second word staying zero would prove only that no
                # call landed in those few microseconds. Here the target is left armed for a third of a second after
                # the repoint, which is ten frames or more: if the call does not repeat, the second word stays zero
                # and the whole probe is worthless; if it does, the ordinary runs' zeros are the disarm's doing.
                time.sleep(0.33)
                time.sleep(0.33)
                pr.w64(pr.g(G_TARGET), pr.g(RET_SLOT7))   # disarm
                t2 = time.perf_counter()
            time.sleep(0.12)                       # three frames at 30 fps: any further call would show in B
            b = pr.u32(s + WORD_B)
            rows.append((n, control, hit is not None, (hit - t0) * 1e3 if hit else None,
                         (t2 - hit) * 1e3 if hit else None, b))
    finally:
        pr.w64(s, pr.g(REAL_VT))
        pr.w64(pr.g(G_TARGET), 0)
        pr.w64(pr.g(G_ARG), 0)
        pr.w(s + TAIL[0], saved_tail)
        back = (pr.u64(s) == pr.g(REAL_VT) and pr.u64(pr.g(G_TARGET)) == 0 and pr.u64(pr.g(G_ARG)) == 0
                and pr.p.read(s + TAIL[0], TAIL[1] - TAIL[0]) == saved_tail)
        print('put back: %s' % ('everything' if back else 'NOT EVERYTHING -- run `travel_probe.py recover`'))
    print()
    print('%-5s %-8s %-9s %-13s %-13s %s' % ('run', 'kind', 'fired', 'to fire (ms)', 'disarm (ms)', 'second word'))
    for n, control, fired, t_fire, t_dis, b in rows:
        print('%-5d %-8s %-9s %-13s %-13s %#x%s'
              % (n, 'control' if control else 'arm', 'yes' if fired else 'NO',
                 '%.2f' % t_fire if t_fire else '-', '%.2f' % t_dis if t_dis else '-', b,
                 '' if b == 0 else '  <- a further call'))
    armed = [r for r in rows if not r[1]]
    fired = [r for r in armed if r[2]]
    seconds = [r for r in armed if r[5]]
    control = rows[-1]
    print()
    print('%d of %d arms fired; %d had a further call' % (len(fired), len(armed), len(seconds)))
    if fired:
        print('time to fire: %.1f to %.1f ms; disarm after it: %.2f to %.2f ms'
              % (min(r[3] for r in fired), max(r[3] for r in fired),
                 min(r[4] for r in fired), max(r[4] for r in fired)))
    print('the control (left armed a third of a second after the repoint) second word: %#x -- it must NOT be'
          ' zero, or the zeros above measure nothing' % control[5])


def travel(name, deadline=3.0):
    """Gate 6: one real fast travel, driven exactly as the app would drive it. The destination is given by its
    start-position name, which is what the game's own Travel handler builds (gate 4 read three of them off the
    running game). A name the tables do not hold is a no-op, so nothing happening is a result, not a hang."""
    if len(name) >= NAME_LIMIT:
        raise SystemExit('that name would reach the copy (%d bytes, the limit is %d)' % (len(name), NAME_LIMIT))
    pr = Probe()
    print('game at main %#x' % pr.base)
    recover(pr, quiet=True)
    s = pr.screen()
    bad = gate(pr, s)
    if bad:
        raise SystemExit('the pre-arm gate refused: %s' % bad)
    seq = pr.u64(pr.u64(pr.g(SEQ_MGR)))
    print('the gate passed. sequence manager %#x, +0xa8 = %#x' % (seq, pr.u32(seq + 0xa8)))
    print('travelling to %r' % name)
    pr.open_writer()
    saved_tail = pr.p.read(s + TAIL[0], TAIL[1] - TAIL[0])
    saved_head = pr.p.read(s + HELPER_POS, 8)
    saved_name = pr.p.read(s + 0x4c, NAME_LIMIT)
    entries = bytearray(pr.p.read(pr.g(REAL_VT), SLOTS * 8))
    entries[7 * 8:8 * 8] = struct.pack('<Q', pr.g(STUB))
    fired, t_fire, seen = False, None, []
    try:
        pr.w(s + COPY, b'\x00' * 16 + bytes(entries))
        pr.w64(pr.g(G_ARG), s + 0x40)              # the screen's own name holder: no scratch memory anywhere
        pr.w64(pr.g(G_TARGET), pr.g(RET_SLOT7))
        pr.w64(s, s + VPTR)                        # the copy is in; every frame calls the bare ret
        pr.w(s + 0x4c, name.encode('ascii') + b'\x00')
        pr.w64(s + HELPER_POS, SENTINEL)           # 1fd147c overwrites this the moment the call goes through
        t0 = time.perf_counter()
        pr.w64(pr.g(G_TARGET), pr.g(TRAVEL))       # arm
        while time.perf_counter() - t0 < deadline:
            if pr.u64(s + HELPER_POS) != SENTINEL:
                fired, t_fire = True, time.perf_counter()
                break
            w = pr.u32(seq + 0xa8)
            if w & (1 << 14):
                seen.append(w)
        pr.w64(pr.g(G_TARGET), pr.g(RET_SLOT7))    # disarm, whatever happened
        t2 = time.perf_counter()
    finally:
        pr.w64(s, pr.g(REAL_VT))
        pr.w64(pr.g(G_TARGET), 0)
        pr.w64(pr.g(G_ARG), 0)
        if not fired:
            pr.w(s + HELPER_POS, saved_head)       # nothing wrote there, so put the sentinel back
        pr.w(s + 0x4c, saved_name)
        pr.w(s + TAIL[0], saved_tail)
        back = (pr.u64(s) == pr.g(REAL_VT) and pr.u64(pr.g(G_TARGET)) == 0 and pr.u64(pr.g(G_ARG)) == 0
                and pr.p.read(s + TAIL[0], TAIL[1] - TAIL[0]) == saved_tail)
        print('put back: %s' % ('everything' if back else 'NOT EVERYTHING -- run `travel_probe.py recover`'))
    if not fired:
        print('nothing happened in %.1f s: the name is probably not one the tables hold.' % deadline)
        return
    print('the call went through %.1f ms after arming, disarmed %.2f ms after that'
          % ((t_fire - t0) * 1e3, (t2 - t_fire) * 1e3))
    print('the helper now holds: %s' % pr.p.read(s + HELPER_POS, 0x28)[:13].hex(' '))
    print('bit 14 of the state word was seen %d times while watching' % len(seen))
    for n in range(6):
        time.sleep(0.5)
        print('  +%.1fs  +0xa8 = %#x' % ((n + 1) * 0.5, pr.u32(seq + 0xa8)))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if cmd == 'check':
        pr = Probe()
        print('game at main %#x, screen 0x20 at %#x' % (pr.base, pr.screen()))
        bad = gate(pr, pr.screen())
        print('the gate %s' % ('passed' if not bad else 'REFUSED: %s' % bad))
        raise SystemExit(1 if bad else 0)
    if cmd == 'recover':
        recover()
    elif cmd == 'run':
        run(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif cmd == 'travel':
        if len(sys.argv) < 3:
            raise SystemExit('give the destination: travel_probe.py travel StartPos_CDungeon133')
        travel(sys.argv[2])
    else:
        raise SystemExit(__doc__)
