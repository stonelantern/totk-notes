"""Checks app/armwatch.dll (tools/armwatch/armwatch.c) through fasttravel's own call into it, against a real second
process: a stand-in for the game that, once per "frame", sees whether the target word holds the armed value and, if
so, counts a call and overwrites the watched word, as the game's 1fd147c overwrites the sentinel. What a real game
does with a call is not needed here; what is checked is what made the DLL necessary: the number of calls while armed.

  test_armwatch.py     runs every check; exit code 1 if one fails

The case it exists for (docs/RESEARCH.md "The disarm outside Python"): another thread of the app holds Python's lock
in one long C call (here a sort of three million numbers, as the place and pin searches did for tens of ms) at the
moment the call is seen. Through the DLL the game is called once; through the Python loop, the same moment, many
times -- the check makes both happen, so a change that puts the disarm back under Python's lock fails it.
"""
import os
import random
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import fasttravel as ft  # noqa: E402
import livestamps as ls  # noqa: E402
import memprobe as mp  # noqa: E402
from testkit import check, done  # noqa: E402

# The stand-in game. Its words: 0 the target, 1 the watched word, 2 the calls counted, 3 the hit's word, 4 the armed
# value it answers to (0: none), 5 stop, 6 the frame length in microseconds, 7 a counter that moves as the game's
# per-frame counter does (drawing's look): it climbs for 2 ms at the start of each frame and stands at the same value
# (7) for the rest of it, so that only a look that keeps reading sees it move; 8 paused (it stands still).
GAME = r'''
import ctypes, sys, time
w = (ctypes.c_uint64 * 10)()
w[6] = 30000
print(ctypes.addressof(w), flush=True)
while not w[5]:
    if w[4] and w[0] == w[4]:
        w[2] += 1
        w[1] = 0
    if not w[8]:
        t = time.perf_counter()
        while time.perf_counter() - t < 0.002:
            w[7] += 1
    w[7] = 7
    time.sleep(w[6] / 1e6)
'''
TARGET, WATCH, CALLS, HIT, ANSWER, STOP, FRAME, COUNTER, PAUSED = range(9)
ARMED, HARMLESS, SENTINEL = 0x1111222233334444, 0x5555666677778888, 0x5EE17E1A5EE17E1A


class Child:
    def __init__(self):
        # (the base interpreter: a venv's python.exe is a launcher that runs it as a further child, another pid)
        exe = getattr(sys, '_base_executable', None) or sys.executable
        self.proc = subprocess.Popen([exe, '-I', '-c', GAME], stdout=subprocess.PIPE, text=True)
        self.at = int(self.proc.stdout.readline())
        p = mp.Proc(self.proc.pid)
        # base chosen so that the game's G_TARGET falls on the stand-in's word 0, and RET_SLOT7 (the harmless value)
        # on HARMLESS: what fasttravel computes as g.g(...) lands on the stand-in's words.
        self.g = ft.Game(p, self.at - ft.G_TARGET, self.proc.pid)
        self.g.h = ls.open_writer(self.proc.pid, p)

    def word(self, i):
        return self.g.u64(self.at + i * 8)

    def put(self, i, v):
        self.g.w64(self.at + i * 8, v)

    def reset(self, answer=None):
        harmless = self.g.g(ft.RET_SLOT7)
        for i, v in ((TARGET, harmless), (WATCH, SENTINEL), (CALLS, 0), (HIT, 0)):
            self.put(i, v)
        self.put(ANSWER, ARMED if answer is None else answer)
        return harmless

    def close(self):
        try:
            self.put(STOP, 1)
            self.proc.wait(5)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
            self.g.close()


def watch(c):
    return (c.at + WATCH * 8, 8, SENTINEL, False)


def main():
    f = ft._armwatch()
    check('armwatch.dll loads and has arm_watch', f is not None)
    if f is None:
        done()
    c = Child()
    try:
        check('a real process is armed through the DLL', c.g.native)

        # 1. An ordinary arm: the call is seen, the target goes back to harmless, the game was called once.
        harmless = c.reset()
        fired, t0, t1, t2 = ft._arm_native(c.g, ARMED, watch(c), 0.5, None, 0)
        time.sleep(0.1)                                    # three frames more: a call left armed would show
        check('fires', fired)
        check('the target is the harmless value afterwards', c.word(TARGET) == harmless, hex(c.word(TARGET)))
        check('one call', c.word(CALLS) == 1, c.word(CALLS))
        check('times on perf_counter: arm <= fire <= disarm, within the deadline',
              t0 <= t1 <= t2 and t2 - t0 < 0.5, (t0, t1, t2))
        check('the disarm comes within a millisecond of the fire', (t2 - t1) * 1e3 < 1.0, (t2 - t1) * 1e3)

        # 2. Nothing answers: not fired, disarmed at the deadline, no call.
        harmless = c.reset(answer=0)
        s = time.perf_counter()
        fired, t0, t1, t2 = ft._arm_native(c.g, ARMED, watch(c), 0.15, None, 0)
        took = time.perf_counter() - s
        check('no call: not fired', not fired)
        check('no call: back at the deadline (0.15 s)', 0.15 <= took < 0.3, took)
        check('no call: disarmed', c.word(TARGET) == harmless)

        # 3. A 4-byte watch that fires when equal (the canary's), with the hit written and held (the control's): the
        #    hit lands, and held armed for 0.2 s the game is called on several more frames.
        harmless = c.reset()
        c.put(WATCH, 0xFFFFFFFF00000001)                   # the high half must not count for a 4-byte watch
        # (and the value's high half does not count either: 0 is looked for, given with its high half set)
        fired, t0, t1, t2 = ft._arm_native(c.g, ARMED, (c.at + WATCH * 8, 4, 0xFFFFFFFF00000000, True), 0.5,
                                           (c.at + HIT * 8, 0xABCD), 0.2)
        check('4-byte equal watch: fires', fired)
        check('the hit is written', c.word(HIT) == 0xABCD, hex(c.word(HIT)))
        check('the hold keeps it armed about 0.2 s', 0.19 <= t2 - t1 < 0.35, t2 - t1)
        check('held armed, the game is called again (the control sees repeats)', c.word(CALLS) >= 3, c.word(CALLS))
        check('held: disarmed after', c.word(TARGET) == harmless)
        check("the Python side's look at the same watch agrees (the high half of word and value ignored)",
              ft._seen(c.g, (c.at + WATCH * 8, 4, 0xFFFFFFFF00000000, True)), hex(c.word(WATCH)))

        # 4. Errors. A watched word that cannot be read: OSError, disarmed all the same.
        harmless = c.reset()
        try:
            ft._arm_native(c.g, ARMED, (0x10, 8, SENTINEL, False), 0.5, None, 0)
            check('an unreadable watch raises', False)
        except OSError as e:
            check('an unreadable watch raises, saying so', str(e) == ft.ARMWATCH_ERRORS[-2], str(e))
        check('an unreadable watch: disarmed all the same', c.word(TARGET) == harmless, hex(c.word(TARGET)))
        #    A writer that may not write: OSError, and nothing was armed.
        harmless = c.reset()
        h, c.g.h = c.g.h, c.g.p.h                          # the reading handle has no right to write
        try:
            ft._arm_native(c.g, ARMED, watch(c), 0.5, None, 0)
            check('an arm that cannot be written raises', False)
        except OSError as e:
            check('an arm that cannot be written raises, saying so', str(e) == ft.ARMWATCH_ERRORS[-1], str(e))
        finally:
            c.g.h = h
        check('an arm that cannot be written: the target untouched', c.word(TARGET) == harmless)
        #    A watch size the DLL does not know: refused before anything is written.
        c.reset()
        try:
            ft._arm_native(c.g, ARMED, (c.at + WATCH * 8, 2, 0, True), 0.5, None, 0)
            check('a 2-byte watch is refused', False)
        except OSError as e:
            check('a 2-byte watch is refused before anything is written',
                  str(e) == ft.ARMWATCH_ERRORS[-5] and c.word(CALLS) == 0 and c.word(TARGET) == c.g.g(ft.RET_SLOT7),
                  str(e))

        # 5. The case the DLL is for: another thread holds Python's lock in one long C call when the call comes.
        #    The stand-in's frames are 30 ms; the sort starts 1 ms after the arm, so the call nearly always comes
        #    during it (tried up to five times until it does).
        numbers = [random.random() for _ in range(3_000_000)]

        def stalled(arm, during):
            for _ in range(5):
                c.reset()
                span = {}

                def hog():
                    time.sleep(0.001)
                    span['from'] = time.perf_counter()
                    sorted(numbers)                         # list.sort holds Python's lock throughout
                    span['to'] = time.perf_counter()
                t = threading.Thread(target=hog)
                t.start()
                fired, t0, t1, t2 = arm(c.g, ARMED, watch(c), 2.0, None, 0)
                t.join()
                time.sleep(0.1)
                # (through the DLL the call must be seen during the sort; through Python it can only be seen after
                # it, so there: not yet seen when the sort began)
                if fired and span['from'] <= t1 and (t1 <= span['to'] or not during):
                    return c.word(CALLS), (span['to'] - span['from']) * 1e3
                if not fired:
                    return None, None
            return None, None

        calls, ms = stalled(ft._arm_native, True)
        check('Python held up by another thread (%s ms): the DLL disarms, one call' % (ms and round(ms)), calls == 1,
              calls)
        calls, ms = stalled(ft._arm_python, False)
        check('the same through the Python loop calls the game more than once (what the DLL fixes)',
              calls is not None and calls > 1, calls)

        # 6. watch_change, drawing's look: a counter that moves only in a 2 ms burst of each 30 ms frame is seen
        #    moving within 80 ms, every time; a paused one is not, and the look ends at 80 ms; an unreadable one is an
        #    error. (Whether it ends while another thread holds Python's lock cannot be timed from Python, which has
        #    to take the lock back before it can read a clock; section 5 shows the DLL runs through such a hold.)
        look = f.watch_change
        at = c.at + COUNTER * 8
        c.put(PAUSED, 0)
        moved = [look(c.g.p.h, at, 80.0) for _ in range(20)]
        check('a moving counter is seen moving, 20 looks of 20', moved == [1] * 20, moved)
        c.put(PAUSED, 1)
        time.sleep(0.1)
        s = time.perf_counter()
        r = look(c.g.p.h, at, 80.0)
        took = time.perf_counter() - s
        check('a still counter is not, and the look ends at 80 ms', r == 0 and 0.08 <= took < 0.15, (r, took))
        check('an unreadable counter is an error', look(c.g.p.h, 0x10, 80.0) == -2)
        c.put(PAUSED, 0)
    finally:
        c.close()
    done()


if __name__ == '__main__':
    main()
