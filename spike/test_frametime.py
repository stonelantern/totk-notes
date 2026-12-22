"""Checks what the stamina wheel's red stretch is worked out from (1.4.0): the game's frame-time object (app/frametime.py:
its arithmetic, the finder on a made-up game and on the game's own code where this PC has it) and the stamina's fall
per second from the reader's readings (livegame.stamina_fall), with Live.stamina sending the frame length only while
something falls. The expected values come from the object's rules and a sprint's measured rate (300 a second), not
from the code's constants.

  test_frametime.py         runs every check; exit code 1 if one fails
"""
import os
import struct
import time

from testkit import check, done, patched, Memory
import server  # noqa: F401  (puts app/ on the path)
import frametime  # noqa: E402
import gamecode  # noqa: E402
import health  # noqa: E402
import livegame  # noqa: E402
import savefields  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def obj(a, speed=1.0):
    """The object's seven floats for a frame of `a` 30-a-second frames at a game speed: a, 1/a, a/30 s, 30/a a second,
    then the scaled three."""
    s = a * speed
    return [a, 1 / a, a / 30, 30 / a] + ([s, 1 / s, s / 30] if s else [0.0, 0.0, 0.0])


def f32(vals):
    return struct.unpack('<7f', struct.pack('<7f', *vals))


def check_valid():
    v = frametime.valid
    check('the object at 106.7 frames a second (as read on the game, 2026-12-19)', v(f32(obj(0.28129))))
    check('... at 30 and at 240 frames a second', v(f32(obj(1.0))) and v(f32(obj(0.125))))
    check('... the game slowed to half: its scaled three half as long', v(f32(obj(0.25, 0.5))))
    check('... the game\'s clock stopped (the scaled three 0)', v(f32(obj(0.25, 0.0))))
    bad = []
    for i, name in enumerate(('length', 'inverse', 'seconds', 'frames a second', 'scaled', 'scaled inverse', 'scaled seconds')):
        f = list(f32(obj(0.28129, 0.9)))
        f[i] *= 1.01
        if v(f32(f)):
            bad.append(name)
    check('... any one of the seven 1% off: not the object', not bad, bad)
    f = list(f32(obj(0.28129)))
    f[2], f[3] = f[2] * 1.01, f[3] / 1.01
    check('... the seconds and the frames a second 1% off together (each other\'s inverse still): not it', not v(f32(f)))
    check('... zeros, NaN, a frame of 60 s, a negative scale: not it',
          not any(v(f) for f in ([0.0] * 7, [float('nan')] * 7, obj(1800.0), obj(0.25)[:4] + [-0.25, -4.0, -0.25 / 30])))
    check('... six floats: not it', not v(f32(obj(0.25))[:6]))


class FakeCode:
    """gamecode as frametime uses it: text_of gives `ins`, locate is the real one."""
    def __init__(self, ins):
        self.ins = ins
        self.locate = gamecode.locate

    def text_of(self, proc, base):
        return self.ins


def finished(ft, wait=5.0):
    end = time.time() + wait
    while ft.state == 'looking' and time.time() < end:
        time.sleep(0.01)
    return ft


def check_finder():
    import numpy as np
    with patched(frametime, gamecode=FakeCode(None)):
        ft = finished(frametime.FrameTime(None, 0))
    check('the code unreadable: missing, saying why', ft.state == 'missing' and 'could not be read' in ft.why, (ft.state, ft.why))
    with patched(frametime, gamecode=FakeCode(np.zeros(4096, np.uint32))):
        ft = finished(frametime.FrameTime(None, 0))
    check('code with none of the loads: missing, saying why', ft.state == 'missing' and 'none of' in ft.why and ft.scale() is None,
          (ft.state, ft.why))

    class Broken:
        def text_of(self, proc, base):
            raise RuntimeError('boom')
    with patched(frametime, gamecode=Broken()):
        ft = finished(frametime.FrameTime(None, 0))
    check('a search that fails: missing, the error kept for the report', ft.state == 'missing' and 'boom' in (ft.error or '')
          and 'boom' in ft.report()[0], ft.report())
    # The game's own code (cache/work/main.bin, game 1.4.3), where this PC has it: the global where 1.4.3 has it.
    main = os.path.join(HERE, '..', 'cache', 'work', 'main.bin')
    meta = os.path.join(HERE, '..', 'cache', 'work', 'main.json')
    if os.path.exists(main) and os.path.exists(meta):
        import json
        end = json.load(open(meta))['text'][1]
        with open(main, 'rb') as f:
            ins = np.frombuffer(f.read(end), '<u4')
        with patched(frametime, gamecode=FakeCode(ins)):
            ft = finished(frametime.FrameTime(None, 0), 60)
        check('1.4.3\'s own code: the global found at main+0x3ada848', ft.state == 'found' and ft.at == 0x3ADA848, (ft.state, ft.at))
    else:
        print('SKIP  the game\'s own code (cache/work/main.bin not built here)')


def check_scale():
    base, objat = 0x10000000, 0x20000000
    mem = Memory({base: 0x100, objat: 0x100})
    ft = frametime.FrameTime.__new__(frametime.FrameTime)
    ft.proc, ft.base, ft.at, ft.state, ft.checked, ft.why, ft.error = mem, base, 0x40, 'found', False, None, None
    ft.rejected, ft.last_bad = 0, None
    mem.put(base + 0x40, struct.pack('<Q', objat))
    mem.put(objat, struct.pack('<7f', *obj(0.25)))
    check('the scaled frame length read: 0.25', abs(ft.scale() - 0.25) < 1e-6 and ft.checked, ft.scale())
    mem.put(objat, struct.pack('<7f', *obj(0.25, 0.5)))
    check('... the game at half speed: 0.125', abs(ft.scale() - 0.125) < 1e-6, ft.scale())
    # The frame's length in seconds, not scaled (the marks' settling, mapmarks.settle_seconds): it goes on with the
    # game's clock stopped, as with its map open, where the scaled three are 0.
    check('the frame length in seconds: 0.25 / 30', abs(ft.seconds() - 0.25 / 30) < 1e-9, ft.seconds())
    mem.put(objat, struct.pack('<7f', *obj(0.21, 0.0)))
    check("... with the game's clock stopped: still the frame's own, 0.21 / 30", abs(ft.seconds() - 0.21 / 30) < 1e-9
          and ft.scale() == 0.0, (ft.seconds(), ft.scale()))
    mem.put(objat, struct.pack('<7f', *obj(0.25, 0.5)))
    mem.put(objat + 4, struct.pack('<f', 7.0))
    check('... an object that fails its arithmetic: no seconds either', ft.seconds() is None)
    ft.rejected, ft.last_bad = 0, None
    check('... an object that fails its arithmetic: none, the reading counted and kept for the report', ft.scale() is None
          and ft.rejected == 1 and ft.last_bad[1] == 7.0 and 'refused by its checks: 1' in ft.report()[0], (ft.rejected, ft.report()))
    fresh = frametime.FrameTime.__new__(frametime.FrameTime)
    fresh.state, fresh.checked, fresh.rejected, fresh.why = 'found', False, 3, None
    st = health.stamina_state(True, {'Float': {'entries': 1}}, True, fresh)
    check('... found but every reading refused: the stamina row read, saying so', st[0] == 'read' and '3 readings refused' in st[1], st)
    fresh.checked = True
    check('... once a reading passed: ok', health.stamina_state(True, {'Float': {'entries': 1}}, True, fresh)[0] == 'ok')
    mem.put(base + 0x40, struct.pack('<Q', 0))
    check('... the global empty: none', ft.scale() is None)
    ft.at = None
    check('... not found: none', ft.scale() is None)
    ft.at, ft.state = 0x3ADA848, 'found'
    check('... its global and that a reading passed its checks', 'main+0x3ada848' in ft.report()[0] and 'yes' in ft.report()[0], ft.report())


def check_fall():
    fall = livegame.stamina_fall
    step = 1 / 30
    sprint = [(i * step, 3000 - 10 * i) for i in range(7)]          # 300 a second, read 30 times a second
    check('a sprint\'s 300 a second read 30 times a second: 300', abs(fall(sprint) - 300) < 1e-6, fall(sprint))
    check('... one reading: no fall yet', fall(sprint[:1]) == 0)
    rise = [(i * step, 1000 + 15 * i) for i in range(5)]
    check('a rising stamina: none', fall(rise) == 0)
    held = sprint[:4] + [(4 * step + 0.06, sprint[3][1])]
    check('held for 60 ms (past 50): stopped', fall(held) == 0, fall(held))
    within = sprint[:4] + [(3 * step + 0.02, sprint[3][1])]
    check('the same value 20 ms on (two readings in one frame): still falling at 300', abs(fall(within) - 300) < 1e-6, fall(within))
    after_rise = [(0.0, 500), (step, 520), (2 * step, 510), (3 * step, 500)]
    check('a rise in the window: only the fall after it (300)', abs(fall(after_rise) - 300) < 1e-6, fall(after_rise))
    drop = [(0.0, 2000), (step, 1880), (2 * step, 1870), (3 * step, 1860)]
    check('a drop of 120 at once (a jump\'s cost): not part of the run', abs(fall(drop) - 300) < 1e-6, fall(drop))
    only_drop = [(0.0, 2000), (step, 1880)]
    check('... the drop alone: no stretch', fall(only_drop) == 0, fall(only_drop))
    long = [(i * step, 3000 - 10 * i) for i in range(20)]
    check('a long sprint: from the last 0.2 s only (still 300)', abs(fall(long) - 300) < 1e-6, fall(long))
    slowing = [(i * step, 3000 - (20 if i < 10 else 5) * i) for i in range(10)] + [(i * step, 3000 - 200 - 5 * (i - 10)) for i in range(10, 17)]
    check('... a fall that slowed from 600 to 150 a second 0.2 s ago: 150', abs(fall(slowing) - 150) < 1e-6, fall(slowing))
    # A sprint from rest, as the game was read (2026-12-19): the stamina held at 3,000, then fell 300 a second from 10 ms
    # before a reading. The HUD shows the whole stretch from the first frames; the still readings are not falling time.
    began = 6 * step - 0.01
    at = lambda t: 3000 if t < began else 3000 - 300 * (t - began)  # noqa: E731
    rest = [(i * step, at(i * step)) for i in range(6)]
    run = rest + [(i * step, at(i * step)) for i in range(6, 8)]
    check('a sprint from rest, at its second falling reading: 300 (the still readings before it not counted)',
          abs(fall(run) - 300) < 1e-6, fall(run))
    first = rest + [(6 * step, at(6 * step))]
    check('... at its first: the fall since the last still reading (3 in 1/30 s, 90)', abs(fall(first) - 90) < 1e-6, fall(first))
    # (read every 0.03 s from the last still reading: 0.18 s on, that reading is the window's oldest, the hold before it
    # only in the readings past the window)
    edge = rest + [(5 * step + 0.03 * k, at(5 * step + 0.03 * k)) for k in range(1, 7)]
    check('... 0.18 s on, the hold reaching back past the window: still 300', abs(fall(edge) - 300) < 1e-6, fall(edge))
    frame = 1 / 30      # the game at 30 frames a second, read twice within its first frame
    shown = lambda t: 3000 - 10 * int(t / frame)  # noqa: E731
    twice = [(t, shown(t)) for t in (0.005, 0.025, 0.04, 0.07, 0.1, 0.135)]
    check('two readings of one frame (20 ms apart) are no hold: from the first of them',
          abs(fall(twice) - 40 / 0.13) < 1e-6, fall(twice))
    refilled = [(0.0, 500), (step, 520), (2 * step, 520), (3 * step, 520), (4 * step, 510), (5 * step, 500)]
    check('a value held after a rise (a refill that stopped, then a sprint): from the next value, 300',
          abs(fall(refilled) - 300) < 1e-6, fall(refilled))


def check_stamina_reading():
    class GD:
        def __init__(self):
            self.v = {('Float', savefields.STAMINA): 3000.0, ('Bool', savefields.TIRED): 0}
            self.extra, self.most = 0.0, 3000.0

        def get_unsaved(self, typ, h):
            return self.v.get((typ, h))

        def get(self, typ, h):
            return self.extra if h == savefields.EXTRA_STAMINA else self.most if h == savefields.MAX_STAMINA else None

    class FT:
        asked = 0

        def scale(self):
            FT.asked += 1
            return 0.25

    gd, clock = GD(), [100.0]
    live = livegame.Live()
    with patched(live, _gamedata=lambda typ: gd, frametime=FT()), patched(livegame.time, perf_counter=lambda: clock[0]):
        r = live.stamina()
        check('at rest: no fall, no frame length sent (a still reading stays the same)',
              r['fall'] == 0 and r['extraFall'] == 0 and r['scale'] is None and FT.asked == 0, (r, FT.asked))
        for i in range(1, 5):
            clock[0] += 1 / 30
            gd.v[('Float', savefields.STAMINA)] -= 10
            r = live.stamina()
        check('sprinting (10 every 1/30 s): a fall of 300 a second, the frame length sent', r['fall'] == 300 and r['scale'] == 0.25
              and r['now'] == 2960, r)
        gd.v[('Float', savefields.STAMINA)] = 0.0
        gd.extra = 500.0
        clock[0] += 1
        live.stamina()
        for i in range(1, 4):
            clock[0] += 1 / 30
            gd.extra -= 10
            r = live.stamina()
        check('the extra stamina falling (10 every 1/30 s): its own fall, 300', r['extraFall'] == 300 and r['fall'] == 0
              and r['extra'] == 470 and r['scale'] == 0.25, r)
        clock[0] += 1
        r = live.stamina()
        check('... stopped a second later: neither falls, no frame length', r['fall'] == 0 and r['extraFall'] == 0 and r['scale'] is None, r)
        check('... the most read with it, at its pace', r['max'] == 3000, r)
        gd.extra = None
        clock[0] += 1 / 30
        r = live.stamina()
        check('the extra refused once (caught between the game\'s two writes): the last one kept', r['extra'] == 470, r)
        gd.extra = 2600.0
        clock[0] += 1
        live.stamina()
        for i in range(1, 4):
            clock[0] += 1 / 30
            gd.extra -= 10
            r = live.stamina()
        check('the extra falling above the two wheels the HUD shows (2,600 to 2,570): no fall', r['extraFall'] == 0, r)
        gd.extra = 2010.0
        clock[0] += 1
        live.stamina()
        for i in range(1, 4):
            clock[0] += 1 / 30
            gd.extra -= 10
            r = live.stamina()
        check('... falling through 2,000 (2,010 to 1,980): only the part below it, 20 in 0.1 s: 200', r['extraFall'] == 200, r)
        # At rest for a second (read 30 times a second), then a sprint from 10 ms before a reading, read every 0.03 s:
        # 0.18 s on, the last still reading is the window's oldest, and the hold before it must still be among the
        # kept readings, or the fall would count the time from that reading (51 in 0.18 s, 283 a second).
        gd.v[('Float', savefields.STAMINA)], gd.extra = 3000.0, 0.0
        for i in range(30):
            clock[0] += 1 / 30
            live.stamina()
        for i in range(6):
            clock[0] += 0.03
            gd.v[('Float', savefields.STAMINA)] = 3000 - 300 * (0.02 + 0.03 * i)
            r = live.stamina()
        check('a sprint from rest, read for 0.18 s: 300 (the hold before it kept)', r['fall'] == 300, r)
    with patched(live, _gamedata=lambda typ: gd, frametime=None):
        clock2 = [5.0]
        with patched(livegame.time, perf_counter=lambda: clock2[0]):
            live.stamina_hist = []
            gd.extra = 0.0
            gd.v[('Float', savefields.STAMINA)] = 1000.0
            live.stamina()
            clock2[0] += 1 / 30
            gd.v[('Float', savefields.STAMINA)] = 990.0
            r = live.stamina()
    check('no frame-time finder (the game not attached yet): the fall, no frame length', r['fall'] == 300 and r['scale'] is None, r)
    # The status row says when the frame length was not found.
    class Missing:
        state, why, checked, rejected = 'missing', 'none of the game code that reads it was found in this version', False, 0
    st = health.stamina_state(True, {'Float': {'entries': 1}}, True, Missing())
    check('the stamina row with the frame length missing: read, saying the red stretch is not drawn and why',
          st[0] == 'read' and 'red stretch' in st[1] and Missing.why in st[1], st)

    class Found:
        state, why, checked, rejected = 'found', None, True, 0
    check('... found: ok', health.stamina_state(True, {'Float': {'entries': 1}}, True, Found())[0] == 'ok')


def main():
    check_valid()
    check_finder()
    check_scale()
    check_fall()
    check_stamina_reading()
    done()


if __name__ == '__main__':
    main()
