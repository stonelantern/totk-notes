"""Gate 5 of fast travel route A (docs/RESEARCH.md "Fast travel from the app (route A)"): the canary, and gate 6's
one real travel. Both now go through the shipped code -- `fasttravel._armed`, the arm/watch/disarm core, with its
unwind, its lock and its mutex -- so that what is measured here is what the app does. An audit found the probe had
drifted into a sequence of its own, with an unwind in the order the module documents as able to branch to address 0,
and that the numbers quoted for the feature were this script's and not the module's (2026-12-02).

The canary runs the whole sequence with a harmless target instead of the travel call: `main+0x11e26f4`, four
instructions that store the constant 0x5f7ffff0 through x1 and return, touching nothing else. Its argument is a word
of UI screen 0x20's own name buffer (no name is in use during a canary run, and the buffer is put back after). Per
arm it waits for that word to change, then -- inside the armed window, before the disarm -- points the argument at a
SECOND word; a call that came after that would land there, so **the second word must stay zero**. That repoint makes
the canary's window strictly longer than a travel's, which has nothing between seeing the call and disarming: a
canary that never fires twice is the conservative case. A control at the end stays armed a third of a second after
the repoint, and its second word must be set, or the zeros above it prove nothing.

What is written, and nothing else: the copy of screen 0x20's vtable into the spare tail of that screen's own name
buffer, the screen's vtable pointer, the two words of the allocator hook at main+0x3a270e0 / +0x3a270e8 (zero in
this build, written by nothing in the game), and the canary's two words in the name buffer. Everything is put back.

  travel_probe.py check      the pre-arm gate, with the probe's own extra checks: reads, writes nothing
  travel_probe.py recover    fasttravel.recover: puts back a setup left behind, if any (it takes the lock and mutex)
  travel_probe.py run [N]    the canary, N arms (20 by default) and the control run
  travel_probe.py medal [N]  the medallion travel's canary: the thunk, the page and slot 27 (see medal())
  travel_probe.py travel NAME    gate 6: one real fast travel through fasttravel.go itself, the app's own path
                             (StartPos_CDungeon133 and the like). Link in the open world, the game saved first.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel as ft              # noqa: E402
import livestamps as ls              # noqa: E402

CANARY = 0x11E26F4       # mov w8, #0x5f7ffff0; str w8, [x1]; mov w0, wzr; ret
MARK = 0x5F7FFFF0
WORD_A = ft.NAME_AT + 4  # the canary's first word: in the name buffer, which a canary run leaves unused (8-aligned)
WORD_B = WORD_A + 8      # and the second: a call after the argument is repointed lands here


def text(g, a, n=64):
    return g.p.read(a, n).split(b'\x00')[0].decode('ascii', 'replace')


def extra(g, s):
    """The probe's own checks on top of the shipped gate (fasttravel.check): what only a measurement needs to know.
    Returns the list of the ones that fail, printing each."""
    import xref
    facts, bad = [], []

    def want(name, ok, got):
        facts.append('  %-48s %s' % (name, got))
        if not ok:
            bad.append(name)

    want('its warp-out events are there',
         text(g, g.u64(s + 0x168)) == 'DmF_SY_WarpIn' and text(g, g.u64(s + 0x208)) == 'DmF_SY_PadEndAndWarp',
         '%r %r' % (text(g, g.u64(s + 0x168)), text(g, g.u64(s + 0x208))))
    want('the name in it is short enough', len(text(g, g.u64(s + 0x40), 0x100)) < ft.NAME_LIMIT,
         repr(text(g, g.u64(s + 0x40), 0x100)))
    want('the canary is this build own instructions', g.p.read(g.g(CANARY), 16) == xref.IMG[CANARY:CANARY + 16],
         g.p.read(g.g(CANARY), 16).hex(' '))
    drawing = g.drawing()        # read once: the game can pause between two reads, and did
    want('the game is drawing (not paused behind another window)', drawing, 'yes' if drawing else 'NO')
    print('\n'.join(facts))
    return bad


def check():
    g = ft._open()
    try:
        s = g.screen()
        print('game at main %#x, screen 0x20 at %#x' % (g.base, s))
        try:
            ft.check(g, s)
            print('  the shipped gate                                passes')
            bad = []
        except ft.Refused as e:
            print('  the shipped gate                                REFUSES: %s' % e)
            bad = [str(e)]
        bad += extra(g, s)
        print('the gate %s' % ('passed' if not bad else 'REFUSED: %s' % bad))
        return bad
    finally:
        g.close()


def run(runs=20, deadline=2.0):
    """The canary, through fasttravel._armed. Holds the same lock and mutex a travel does for the whole run."""
    rows = []
    with ft._turn() as got:
        if not got:
            raise SystemExit('a travel is under way (this process or another copy of the app): not now')
        g = ft._open()
        try:
            s = g.screen()
            if ft._ours(g, s):
                raise SystemExit('a setup is left behind in the game: run `travel_probe.py recover` first')
            ft.check(g, s)
            bad = extra(g, s)
            if bad:
                raise SystemExit('the gate refused: %s' % bad)
            g.h = ls.open_writer(g.pid, g.p)
            for n in range(runs + 1):
                control = n == runs
                seen = {}
                old = g.p.read(s + ft.NAME_AT, ft.NAME_LIMIT)

                def prepare():
                    g.write(s + WORD_A, bytes(16))

                def on_hit():
                    g.w64(g.g(ft.G_ARG), s + WORD_B)
                    if control:
                        # Stay armed a third of a second after the repoint, ten frames and more: a call that
                        # repeats must now land in the second word, or the ordinary runs' zeros measure nothing.
                        time.sleep(0.33)

                def after(fired):
                    seen['b'] = g.u32(s + WORD_B)      # before the name buffer is put back over it
                    g.write(s + ft.NAME_AT, old)

                fired, t0, t1, t2 = ft._armed(g, s, g.g(CANARY), s + WORD_A, prepare,
                                              lambda: g.u32(s + WORD_A) == MARK, deadline, on_hit=on_hit, after=after)
                rows.append((n, control, fired, (t1 - t0) * 1e3 if fired else None,
                             (t2 - t1) * 1e3 if fired else None, seen.get('b', 0)))
        finally:
            g.close()
    print()
    print('%-5s %-8s %-6s %-13s %-13s %s' % ('run', 'kind', 'fired', 'to fire (ms)', 'disarm (ms)', 'second word'))
    for n, control, fired, t_fire, t_dis, b in rows:
        print('%-5d %-8s %-6s %-13s %-13s %#x%s' % (
            n, 'control' if control else 'arm', 'yes' if fired else 'NO', '%.2f' % t_fire if t_fire else '-',
            ('%.2f' % t_dis if t_dis is not None else '-') if not control else '(held)', b,
            '' if b == 0 else '  <- a further call'))
    armed = [r for r in rows if not r[1]]
    fired = [r for r in armed if r[2]]
    twice = [r for r in armed if r[5]]
    print()
    print('%d of %d arms fired; %d had a further call' % (len(fired), len(armed), len(twice)))
    if fired:
        print('time to fire: %.1f to %.1f ms; disarm after it: %.2f to %.2f ms' % (
            min(r[3] for r in fired), max(r[3] for r in fired), min(r[4] for r in fired), max(r[4] for r in fired)))
    print('the control (left armed a third of a second after the repoint) second word: %#x -- it must NOT be zero,'
          ' or the zeros above measure nothing' % rows[-1][5])
    return rows


POSE_CANARY = 0x281D510  # mov w0, #1; str wzr, [x2]; ret: a function start of the lift (a seed), zeroes the word at x2
POSE_MARK = 0x5EE17E1A   # what the canary's words hold until it zeroes one
POSE_B = 0x300           # the second argument's place in the page (its rotation word at + 0x60, as the first's)


def medal(runs=20, deadline=2.0):
    """The medallion travel's canary (fasttravel.go_medallion's path): the stub calls the thunk main+0x283340c, which
    must pass its guard (the screen's + 0xF8), take slot 27 of the copy in the app's page and call it with x2 = x1 +
    0x60. Slot 27 holds POSE_CANARY instead of the travel call, so a call zeroes the word ROT_GAP after the argument:
    the rotation's place. As run(): after the hit the argument is repointed to a second pair whose word must stay set,
    and a control stays armed a third of a second after the repoint, whose second word must then be zero."""
    import xref
    rows = []
    with ft._turn() as got:
        if not got:
            raise SystemExit('a travel is under way (this process or another copy of the app): not now')
        g = ft._open()
        page = None
        try:
            s = g.screen()
            if ft._ours(g, s):
                raise SystemExit('a setup is left behind in the game: run `travel_probe.py recover` first')
            ft.check(g, s)
            ft.check_pose(g, s)
            bad = extra(g, s)
            if g.p.read(g.g(POSE_CANARY), 12) != bytes(xref.IMG[POSE_CANARY:POSE_CANARY + 12]):
                bad.append('the pose canary is not this build own instructions')
            if bad:
                raise SystemExit('the gate refused: %s' % bad)
            g.h = ls.open_writer(g.pid, g.p)
            page = ft._alloc_page(g)
            print('page at %#x' % page)
            a, b = page + ft.PAGE_POS, page + POSE_B
            mark = POSE_MARK.to_bytes(4, 'little')
            for n in range(runs + 1):
                control = n == runs
                seen = {}
                guard = g.p.read(s + ft.THUNK_GUARD, 8)

                def prepare():
                    g.write(a + ft.ROT_GAP, mark)
                    g.write(b + ft.ROT_GAP, mark)
                    g.w64(s + ft.THUNK_GUARD, 1)

                def on_hit():
                    g.w64(g.g(ft.G_ARG), b)
                    if control:
                        time.sleep(0.33)

                def after(fired):
                    seen['b'] = g.u32(b + ft.ROT_GAP)
                    g.write(s + ft.THUNK_GUARD, guard)

                fired, t0, t1, t2 = ft._armed(g, s, g.g(ft.THUNK), a, prepare,
                                              lambda: g.u32(a + ft.ROT_GAP) == 0, deadline, on_hit=on_hit,
                                              after=after, page=page, slot27=POSE_CANARY)
                # (here a further call is the second word zeroed: 0 where run() reads nonzero)
                rows.append((n, control, fired, (t1 - t0) * 1e3 if fired else None,
                             (t2 - t1) * 1e3 if fired else None, int(seen.get('b', POSE_MARK) == 0)))
        finally:
            try:
                if page is not None:
                    print('page freed:', ft._free_page(g, g.screen(), page))
            finally:
                g.close()
    print()
    print('%-5s %-8s %-6s %-13s %-13s %s' % ('run', 'kind', 'fired', 'to fire (ms)', 'disarm (ms)', 'second pair called'))
    for n, control, fired, t_fire, t_dis, called in rows:
        print('%-5d %-8s %-6s %-13s %-13s %s' % (
            n, 'control' if control else 'arm', 'yes' if fired else 'NO', '%.2f' % t_fire if t_fire else '-',
            ('%.2f' % t_dis if t_dis is not None else '-') if not control else '(held)', 'YES' if called else 'no'))
    armed = [r for r in rows if not r[1]]
    fired = [r for r in armed if r[2]]
    twice = [r for r in armed if r[5]]
    print()
    print('%d of %d arms fired; %d had a further call' % (len(fired), len(armed), len(twice)))
    if fired:
        print('time to fire: %.1f to %.1f ms; disarm after it: %.2f to %.2f ms' % (
            min(r[3] for r in fired), max(r[3] for r in fired), min(r[4] for r in fired), max(r[4] for r in fired)))
    print('the control: second pair called = %s -- it must be YES, or the "no"s above measure nothing'
          % ('YES' if rows[-1][5] else 'no'))
    return rows


def travel(name):
    """Gate 6, through the app's own path: fasttravel.go, the same call the server makes."""
    print('recover first:', ft.recover())
    got = ft.go(name)
    print('travel to %r: %s' % (name, got))
    return got


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if cmd == 'check':
        raise SystemExit(1 if check() else 0)
    if cmd == 'recover':
        print('repaired' if ft.recover() else 'nothing to repair')
    elif cmd == 'run':
        run(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif cmd == 'medal':
        medal(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif cmd == 'travel':
        if len(sys.argv) < 3:
            raise SystemExit('give the destination: travel_probe.py travel StartPos_CDungeon133')
        travel(sys.argv[2])
    else:
        raise SystemExit(__doc__)
