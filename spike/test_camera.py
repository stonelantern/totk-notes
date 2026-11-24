"""Checks livegame.Live.camera on made-up memory: the camera's own forward vector is used only once it has agreed with the
line camera -> Link in enough readings, never when it does not, and a layout with no room before the camera's position
still gives the line. No game has to run.

  test_camera.py     runs every check; exit code 1 if one fails
"""
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import server  # noqa: E402
import livegame  # noqa: E402

FAILED = []
OBJ, REL = 0x1000, 0x200


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


class FakeProc:
    def __init__(self):
        self.mem = bytearray(0x400)

    def read(self, addr, size):
        a = addr - OBJ
        return bytes(self.mem[a:a + size]) if 0 <= a and a + size <= len(self.mem) else None

    def put(self, rel, fmt, *v):
        struct.pack_into(fmt, self.mem, rel, *v)


class L(livegame.Live):
    """A Live with the camera's place fixed: no game, no profile."""

    def __init__(self, proc, rel=REL):
        self.proc, self.rel = proc, rel
        self.cam_agreed, self.cam_trusted = 0, False

    def _k(self, name):
        return (0, self.rel)

    def _global(self, off):
        return OBJ


def scene(proc, cam, forward):
    """The camera at `cam`, its forward vector `forward` (3D) 0x60 before it."""
    proc.put(REL, '<3f', *cam)
    proc.put(REL - livegame.Live.CAMERA_FORWARD_BEFORE, '<3f', *forward)


def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def turned(v, degrees):
    """The horizontal direction (x, z) of a 3D vector turned by degrees about the vertical."""
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return [v[0] * c - v[2] * s, v[1], v[0] * s + v[2] * c]


link = [10.0, 5.0, 10.0]
cam = [4.0, 8.0, 6.0]                                    # 6 and 4 away: the line camera -> Link
line = unit([link[0] - cam[0], link[2] - cam[2]])
line = [round(line[0], 4), round(line[1], 4)]
fwd = unit([link[0] - cam[0], link[1] - cam[1], link[2] - cam[2]])    # the camera's own forward, 3D, same way

p = FakeProc()
scene(p, cam, fwd)
lv = L(p)
check('the line camera -> Link at first', lv.camera(link) == line, lv.camera(link))
for _ in range(livegame.Live.CAMERA_NEEDED + 2):
    lv.camera(link)
check('trusted after enough agreeing readings', lv.cam_trusted)
r = lv.camera(link)
check('the same direction from its own vector', abs(r[0] - line[0]) < 2e-4 and abs(r[1] - line[1]) < 2e-4, r)

# Trusted, and the camera looking 20 degrees off the line (aiming over a shoulder): its own forward is the truth.
off = turned(fwd, 20)
scene(p, cam, off)
r = lv.camera(link)
hl = math.hypot(off[0], off[2])
want = [round(off[0] / hl, 4), round(off[2] / hl, 4)]
check('trusted: its own vector, not the line, when they differ', r == want and r != line, (r, want, line))
scene(p, cam, [0.0, -1.0, 0.0])                          # straight down: no horizontal direction: the line
check('looking straight down: the line', lv.camera(link) == line, lv.camera(link))
scene(p, cam, [0.5, 0.5, 0.5])                           # not a unit vector: not the camera's
check('not a unit vector: the line', lv.camera(link) == line, lv.camera(link))

# A layout whose object differs: the word at that place is anything but the camera's forward: never trusted.
p2 = FakeProc()
scene(p2, cam, unit([1.0, 0.2, -0.3]))                   # a unit vector, but not along the line
lv2 = L(p2)
for _ in range(100):
    r = lv2.camera(link)
check('never agreeing: never trusted, always the line', not lv2.cam_trusted and r == line, (lv2.cam_trusted, r))

# Agreement is counted once per reading, and only until trusted.
p3 = FakeProc()
scene(p3, cam, fwd)
lv3 = L(p3)
for _ in range(livegame.Live.CAMERA_NEEDED - 1):
    lv3.camera(link)
check('one reading short of trusted', not lv3.cam_trusted and lv3.cam_agreed == livegame.Live.CAMERA_NEEDED - 1, lv3.cam_agreed)

# A camera too near or too far from Link gives no line, so nothing to agree with and no direction before trust.
check('camera on top of Link: no direction yet', L(p3).camera([cam[0], 0, cam[2]]) is None)

# No room before the position (a layout with the camera near the start of its object): the line, as before.
p4 = FakeProc()
p4.put(0x20, '<3f', *cam)
lv4 = L(p4, rel=0x20)
check('no room before the position: the line', lv4.camera(link) == line, lv4.camera(link))
check('unreadable: none', L(FakeProc(), rel=0x10000).camera(link) is None)

print(f'\n{len(FAILED)} check(s) failed' if FAILED else '\nno problems')
sys.exit(1 if FAILED else 0)
