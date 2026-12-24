"""The way fast travel goes on game 1.2.1 and 1.0.0 (docs/RESEARCH.md "Travel on game 1.2.1 and 1.0.0"): where its pieces are in any version of
the game, and what shows on the running game that it works before a travel goes through it.

  travel_pair.py find MAIN.BIN   offline: the two functions, the thunk of a medallion's travel and the travel by a position in an unpacked main
                                 program (the form of cache/work/main.bin). Each by its own words, which must be there once. The rest of
                                 a row's 'travel' (app/builds.py) is found by comparing with the versions in that section's table.
  travel_pair.py canary [N]      on the running game, which must have its row: N (20) calls through the app's own fasttravel._paired, whose
                                 target is the travel screen's own slot 2. That one does nothing but write the screen's vtable pointer
                                 to [x0], here into an object in the app's page. Each must be made once, leave every byte of the screen as
                                 it was, and the page must come back. It writes into the game: on a copy of the saves
                                 (spike/gamerun.py), with Link in the world and no menu open.
  travel_pair.py pauses [N]      the same with the whole game stopped (NtSuspendProcess: every thread wherever it is) at a moment drawn anew round
                                 each call, and let go on 0.02 to 1.6 s later: before the app has given the call up, while it looks
                                 whether the game goes on, and after it has left the pair in the game, to be taken out at the next look. For a
                                 game you started yourself for the test.
  travel_pair.py counter [S]     reads only, for S (10) seconds, on any measured version: what the lists' hand-out counter stood at each time before it
                                 went back to 0, less the entries on the list. Each worker raises it once more than it has calls, after
                                 its last one: always the same number says that no frame began with a call of the one before
                                 still under way, which is what fasttravel.Game.begins rests on.
"""
import collections
import ctypes
import os
import random
import struct
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel as ft    # noqa: E402

PIECES = (('first', ft.FIRST_WORDS), ('second', ft.SECOND_WORDS), ('thunk', ft.PAIR_THUNK_WORDS), ('by_pose', ft.POSE_WORDS))


def find(path):
    with open(path, 'rb') as f:
        image = f.read()
    for name, words in PIECES:
        at, places = image.find(words), []
        while at >= 0:
            places += [at] if at % 4 == 0 else []
            at = image.find(words, at + 1)
        print('%-8s %s%s' % (name, ', '.join(map(hex, places)) or 'not there', '' if len(places) == 1 else '   (must be there once)'))


def counter(seconds):
    g = ft._open()
    try:
        at, size = g.u64(g.u64(g.g(g.l.lists))) + g.l.listed, 0x6C - g.l.listed
        rest, full, was, end = collections.Counter(), None, 0, time.perf_counter() + seconds
        while time.perf_counter() < end:
            d = g.p.read(at, size)
            listed, handed = d[0], int.from_bytes(d[-4:], 'little')
            if handed < was and full:
                rest[full[1] - full[0]] += 1
            was = handed
            if listed:                 # (the game empties the list a moment before the counter)
                full = listed, handed
        print('%d frames; the counter less the entries as each began: %s' % (sum(rest.values()), dict(rest)))
    finally:
        g.close()


def stopped(pid, after, length):
    """Stops a process `after` seconds from now for `length` seconds, on a thread of its own, which is returned."""
    k, nt = ctypes.WinDLL('kernel32'), ctypes.WinDLL('ntdll')
    k.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.OpenProcess(0x0800, False, pid))           # PROCESS_SUSPEND_RESUME

    def run():
        time.sleep(after)
        nt.NtSuspendProcess(h)
        try:
            time.sleep(length)
        finally:
            nt.NtResumeProcess(h)
            k.CloseHandle(h)
    t = threading.Thread(target=run)
    t.start()
    return t


def pauses(count):
    g, how, bad = ft._open(), collections.Counter(), []
    try:
        if not g.l.pair:
            sys.exit('this version travels the other way: spike/travel_probe.py')
        with ft._turn() as got:
            if not got:
                sys.exit('a travel is already under way')
            s = g.screen()
            ft._leftovers(g, s)
            ft.check(g, s)
            g.h = ft.ls.open_writer(g.pid, g.p)
            target = g.u64(g.g(g.l.vtable) + 2 * 8) - g.base
            for i in range(count):
                page, before = ft._alloc_page(g), g.p.read(s, 0x160)
                obj, table = page + 0x800, page + 0x900
                after, length = random.uniform(0, 0.02), random.choice((random.uniform(0.02, 0.5), random.uniform(0.5, 0.62), random.uniform(0.6, 1.6)))
                pause = []

                def prepare():
                    g.write(table, bytes(ft.CALL_SLOT * 8) + struct.pack('<Q', g.g(target)))
                    g.w64(obj, table)
                    pause.append(stopped(g.pid, after, length))
                taken, fired, _ = ft._paired(g, s, page, target, 0, prepare, ft.DEADLINE, obj=obj)
                left = g.u64(s) == page + ft.PAGE_VT
                pause[0].join()
                made = g.u64(obj) == g.g(g.l.vtable)
                out = ft._leftovers(g, s) if left else ft._give_back(g, s, page)
                same = g.p.read(s, 0x160) == before
                how['%s, %s' % ('taken' if taken else 'not taken', 'left in the game, then taken out' if left else 'taken out at once')] += 1
                if fired not in ((None,) if left else (False,)) or taken and not made or not same or out is not True or not g.begins(3):
                    bad.append((i, '%.1f ms, %.2f s' % (after * 1e3, length), taken, fired, left, made, same, out))
        print('%d calls: %s; %d not as they should be %s' % (count, dict(how), len(bad), bad[:5] or ''))
        return not bad
    finally:
        g.close()


def canary(count):
    g = ft._open()
    try:
        if not g.l.pair:
            sys.exit('this version travels the other way: spike/travel_probe.py')
        ms, bad = [], []
        with ft._turn() as got:
            if not got:
                sys.exit('a travel is already under way')
            s = g.screen()
            ft._leftovers(g, s)
            ft.check(g, s)
            g.h = ft.ls.open_writer(g.pid, g.p)
            target = g.u64(g.g(g.l.vtable) + 2 * 8) - g.base
            for i in range(count):
                page, before = ft._alloc_page(g), g.p.read(s, 0x160)
                obj, table = page + 0x800, page + 0x900          # (clear of what _paired writes)

                def prepare():
                    g.write(table, bytes(ft.CALL_SLOT * 8) + struct.pack('<Q', g.g(target)))
                    g.w64(obj, table)
                taken, fired, t = ft._paired(g, s, page, target, 0, prepare, ft.DEADLINE, obj=obj)
                made = g.u64(obj) == g.g(g.l.vtable)
                g.w64(obj, table)
                gone = g.begins(ft.PAIR_FRAMES)                  # (as many frames more: a second call would show)
                again = g.u64(obj) != table
                same = g.p.read(s, 0x160) == before
                freed = gone and ft._free_page(g, s, page)
                ms.append(t)
                if not (taken and fired is False and made and same and freed) or again:
                    bad.append((i, taken, fired, made, again, same, freed))
                time.sleep(0.05)
        print('%d calls, %.1f to %.1f ms until each was seen; %d not as they should be %s' % (count, min(ms), max(ms), len(bad), bad[:5] or ''))
        return not bad
    finally:
        g.close()


if __name__ == '__main__':
    if sys.argv[1:2] == ['find'] and len(sys.argv) == 3:
        find(sys.argv[2])
    elif sys.argv[1:2] in (['canary'], ['pauses']) and len(sys.argv) <= 3:
        sys.exit(0 if {'canary': canary, 'pauses': pauses}[sys.argv[1]](int(sys.argv[2]) if len(sys.argv) == 3 else 20) else 1)
    elif sys.argv[1:2] == ['counter'] and len(sys.argv) <= 3:
        counter(float(sys.argv[2]) if len(sys.argv) == 3 else 10.0)
    else:
        sys.exit(__doc__)
