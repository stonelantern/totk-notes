"""Fast travel from the app's map: the app makes the running game perform its own fast travel, the one its map does,
with Link's warp-out and the loading screen (docs/RESEARCH.md "Fast travel from the app (route A)", gates 1 to 6).

How it works, in one paragraph. UI screen 0x20 is the helper the game's own Travel handler passes to
`main+0x1fd1700(helper, &name)`, and the screen manager's per-frame job calls every resident screen's vtable slot 7
with x0 = that screen. Screen 0x20's slot 7 is a bare `ret`: the game does no work there and never reads its result.
So the app puts a copy of that screen's vtable in the spare tail of the screen's own name buffer with slot 7 changed
to `main+0x609848` -- four instructions of the game's own that read a call target and a second argument from two
globals and branch, leaving x0 alone -- writes the travel call into the first global and the screen's own name
holder into the second, and the game calls `1fd1700(screen 0x20, its own name holder)` on its next frame. Nothing is
allocated in the game's process, no executable code is written anywhere, and every address written as a code pointer
is a function start of the recomp's own lift. The two globals are an allocator hook this build leaves null and that
nothing in the game ever writes; the app refuses to act unless it reads them as null, which is also what proves the
hook's hundred-odd call sites are unreachable here (any of them, reached, would branch to address 0).

The one-shot is the target global, not the name: the call fires every frame while the vtable is swapped, so the app
arms with one aligned 8-byte write, watches a sentinel in helper+0x18 that `1fd147c` overwrites first thing, and
disarms with one more. Measured over 100 arms on the running game: the call lands on the next frame (0.5 to 23.6 ms)
and the disarm lands 0.02 to 0.07 ms after it is seen, against a frame of 16 ms or more; not one arm fired twice,
while a control left armed fired every frame. The numbers are in RESEARCH.

Only the build the whole of this was measured on offers it. Every address below is that build's, and unlike the rest
of the app's live reading they cannot be found by signature alone: what makes this safe is not where the stub is but
that its globals are null and its call sites dead, which has to be re-read per build. `builds.is_base` names that
build, and anywhere else `why_not` says so and nothing is offered.
"""
import contextlib
import ctypes
import gc
import struct
import sys
import threading
import time

import builds
import gamecode
import livestamps as ls
import memprobe as mp
import totkfmt as t

# --- the measured layout (TotK 1.4.3, the main recomp; builds.is_base) -------------------------------------------
UIMGR = 0x395DC70          # the UI manager: *(*(UIMGR)) -> it, + 0x1E8 its screen manager
SCREEN = 0x20              # the travel helper's screen id
REAL_VT = 0x36D8F38        # that screen's own vtable: 19 entries, slots 19 and 20 zero, slot 21 another class
SLOTS = 19
RET_SLOT7 = 0x1FD146C      # its slot 7 today: a bare `ret`
STUB = 0x609848            # x2 = *(G_TARGET); x1 = *(G_ARG); br x2, with x0 left as the screen
# the stub's own seven instructions, checked live before anything is written
STUB_WORDS = bytes.fromhex('e8a001d008810391020140f9e8a001d008a10391010140f940001fd6')
G_TARGET = 0x3A270E0       # the stub's call target: null in this build, and nothing in the game writes it
G_ARG = 0x3A270E8          # its second argument: the same
TRAVEL_FN = 0x1FD1700      # 1fd1700(helper, &name): looks the name up and queues the game's scene change
STARTPOS_ROOT = 0x3961B10  # 1fd1700 dereferences this; null at the title screen and during a boot
LISTS = 0x396A928          # the per-frame screen id lists: *(*(LISTS)), the long one at + 0x2E, its count at + 0x67
SEQ_MGR = 0x395DFF8        # the sequence manager the queue works on; + 0xA8 its state word

COPY = 0x90                # where the copy goes in the screen's 256-byte name buffer (21 words, ending at + 0x137)
VPTR = COPY + 0x10         # the vtable pointer the app writes points past the two leading words
HELPER_POS = 0x18          # the bytes 1fd147c fills: a sentinel here is how the app knows its call went through
SENTINEL = 0x5EE17E1A5EE17E1A
NAME_AT = 0x4C             # the name buffer itself (the screen's + 0x40 holder points here)
NAME_LIMIT = 0x44          # a name this long would reach the copy; the game's longest is 31 bytes
DEADLINE = 2.0             # seconds to wait for the call before giving up and disarming

# The game's own start-position tables: every name its Travel can be given, with the place each one lands Link.
TABLES = {f: f'Banc/{f}/StartPos/{f}.startpos.byml.zs' for f in ('MainField', 'MinusField', 'LargeDungeon')}

LOCK = threading.Lock()    # one travel at a time in this process
_names = None              # the set of names the tables hold, read once


def names(romfs=None):
    """Every name the game's Travel can be given, from its own files. `StartPos_CDungeon133` and the like: the keys
    of the tables main+0x1fd1700 looks up (the format string main+0x2c3cde6 names the files)."""
    global _names
    if _names is None:
        r = romfs or t.RomFS()
        out = set()
        for path in TABLES.values():
            try:
                out |= {k for k in t.byml(r.read(path)) if k.startswith('StartPos_')}
            except (OSError, ValueError, KeyError):
                pass
        _names = out
    return _names


def name_of(key, romfs=None):
    """The start-position name for a point the app knows by the game's own key (a shrine's `Dungeon133`, a
    lightroot's `CheckPoint126`), or None. The handler builds either `StartPos_C%s` or `StartPos_%s` by the point's
    sub-kind, but no name exists in both forms, so looking both up is exact rather than a guess."""
    have = names(romfs)
    for n in ('StartPos_C' + key, 'StartPos_' + key):
        if n in have:
            return n
    return None


@contextlib.contextmanager
def tight():
    """The arm, the watch and the disarm, with as little between them as this process can manage.

    Measured, and this is why it exists: run on its own, the disarm landed 0.02 to 0.07 ms after the call was seen,
    and no arm ever fired twice. Run inside a real server, with the live sampler and a page's stream going, it
    landed 0.06 to 31.66 ms after it and 6 of 40 arms travelled twice -- Python switches between threads about
    every 5 ms and the collector can stop them all for tens of milliseconds, and the disarm has to land inside one
    frame. So for the length of the window the collector is off, the switch interval is cut to a fifth of a
    millisecond, and the thread is lifted above the rest of the process; everything goes back afterwards whatever
    happens. `spike/travel_load.py` is the measurement, and it is the one that counts, not the quiet one.
    """
    was, switch = gc.isenabled(), sys.getswitchinterval()
    thread = ctypes.windll.kernel32.GetCurrentThread() if sys.platform == 'win32' else None
    before = ctypes.windll.kernel32.GetThreadPriority(thread) if thread else None
    try:
        gc.disable()
        sys.setswitchinterval(0.0002)
        if thread is not None:
            ctypes.windll.kernel32.SetThreadPriority(thread, 2)    # THREAD_PRIORITY_HIGHEST
        yield
    finally:
        if thread is not None and before is not None:
            ctypes.windll.kernel32.SetThreadPriority(thread, before)
        sys.setswitchinterval(switch)
        if was:
            gc.enable()


class Refused(Exception):
    """The app will not touch the game: the reason is the message, and it is what the player is shown."""


class Game:
    """One look at the running game, for one attempt. Nothing is cached between attempts: a reload makes a new
    screen object, and writing at the old address would be writing into freed memory."""

    def __init__(self, proc, base):
        self.p, self.base = proc, base
        self.h = None

    def g(self, off):
        return self.base + off

    def u64(self, a):
        return struct.unpack('<Q', self.p.read(a, 8))[0]

    def u32(self, a):
        return struct.unpack('<I', self.p.read(a, 4))[0]

    def screen(self):
        mgr = self.u64(self.u64(self.g(UIMGR)))
        screens = self.u64(mgr + 0x1E8)
        if not screens or self.u32(screens + 0x50) <= SCREEN:
            raise Refused('the game has no travel screen yet')
        s = self.u64(self.u64(screens + 0x58) + SCREEN * 8)
        if not s:
            raise Refused('the game has no travel screen yet')
        return s

    def on_list(self):
        """Is the screen on the per-frame list? Nothing calls it otherwise, and the app would wait for nothing."""
        d = self.p.read(self.u64(self.u64(self.g(LISTS))), 0x68)
        return SCREEN in d[0x2E:0x2E + d[0x67]]

    def write(self, addr, data):
        ls.write(self.h, self.p, addr, data)

    def w64(self, addr, value):
        self.write(addr, struct.pack('<Q', value))


def _open(pid=None):
    pid = pid or mp.pid_of('totk.exe') or mp.pid_of_any(t.game_exes())
    if not pid:
        raise Refused('the game is not running')
    p = mp.Proc(pid)
    base = gamecode.main_base(p)
    if not base:
        raise Refused('the game is not running')
    if not builds.is_base(p, base):
        raise Refused('this game version has not been measured for fast travel')
    g = Game(p, base)
    g.pid = pid
    return g


def check(g, s):
    """Everything that must hold before a byte is written, read from the running game. The list is the gate the
    probe used at gates 5 and 6 (docs/RESEARCH.md); each one is a way the app could otherwise do harm."""
    vt = g.u64(s)
    if vt != g.g(REAL_VT):
        raise Refused('the travel screen is not as the app left it')
    if g.u64(vt + 7 * 8) != g.g(RET_SLOT7):
        raise Refused('the travel screen does not have the empty slot the app uses')
    if g.u64(vt + 19 * 8) or g.u64(vt + 20 * 8):
        raise Refused('the travel screen has more methods than the app measured')
    if g.u64(s + 0x40) != s + NAME_AT or g.u32(s + 0x48) != 0x100:
        raise Refused('the travel screen keeps its name somewhere else')
    if g.p.read(g.g(STUB), len(STUB_WORDS)) != STUB_WORDS:
        raise Refused('the game code the app uses is not the measured one')
    if g.u64(g.g(G_TARGET)) or g.u64(g.g(G_ARG)):
        raise Refused('the game is using the two words the app borrows')
    if not g.u64(g.g(STARTPOS_ROOT)):
        raise Refused('no save is loaded')
    if not g.on_list():
        raise Refused('the game is not drawing its screens')


def recover(g=None, pid=None):
    """Put back a setup left behind by an attempt that died (the app killed, a crash). Called before anything else
    reads or writes: left as it was, the game would queue a travel every frame for ever. It repairs, never refuses."""
    g = g or _open(pid)
    if g.h is None:
        g.h = ls.open_writer(g.pid, g.p)
    s = g.screen()
    vt, gt, ga = g.u64(s), g.u64(g.g(G_TARGET)), g.u64(g.g(G_ARG))
    if vt == g.g(REAL_VT) and not gt and not ga:
        return False
    if vt != g.g(REAL_VT):
        g.w64(s, g.g(REAL_VT))
    g.w64(g.g(G_TARGET), 0)
    g.w64(g.g(G_ARG), 0)
    return True


def why_not():
    """Why fast travel is not on offer, or None when it is. The page asks this before it shows the action."""
    try:
        g = _open()
        check(g, g.screen())
        return None
    except Refused as e:
        return str(e)
    except OSError as e:
        return 'the game could not be read (%s)' % e


def go(name, deadline=DEADLINE):
    """Make the game travel to `name`. Returns {'ok': bool, 'why': str, 'ms': float} and never raises for a reason
    the player should see. One at a time, and never under livegame's lock: this writes, and holds the game's own
    vtable pointer for a few milliseconds."""
    if name not in names():
        return {'ok': False, 'why': 'the game has no such place'}
    if len(name) >= NAME_LIMIT:
        return {'ok': False, 'why': 'that name is too long for the game to be given'}
    if not LOCK.acquire(blocking=False):
        return {'ok': False, 'why': 'a travel is already under way'}
    try:
        return _go(name, deadline)
    except Refused as e:
        return {'ok': False, 'why': str(e)}
    except OSError as e:
        return {'ok': False, 'why': 'the game could not be written (%s)' % e}
    finally:
        LOCK.release()


def _go(name, deadline):
    g = _open()
    g.h = ls.open_writer(g.pid, g.p)
    recover(g)
    s = g.screen()
    check(g, s)
    seq = g.u64(g.u64(g.g(SEQ_MGR)))
    tail = g.p.read(s + COPY, 0xB8)
    head = g.p.read(s + HELPER_POS, 8)
    old_name = g.p.read(s + NAME_AT, NAME_LIMIT)
    entries = bytearray(g.p.read(g.g(REAL_VT), SLOTS * 8))
    entries[7 * 8:8 * 8] = struct.pack('<Q', g.g(STUB))
    fired, t0, t1 = False, 0.0, 0.0
    try:
        g.write(s + COPY, bytes(16) + bytes(entries))
        g.w64(g.g(G_ARG), s + 0x40)            # the screen's own name holder: no scratch memory anywhere
        g.w64(g.g(G_TARGET), g.g(RET_SLOT7))   # the stub lands on the bare ret: harmless
        g.w64(s, s + VPTR)                     # the copy is in; every frame calls that ret and nothing happens
        g.write(s + NAME_AT, name.encode('ascii') + bytes(1))
        g.w64(s + HELPER_POS, SENTINEL)
        with tight():
            t0 = time.perf_counter()
            g.w64(g.g(G_TARGET), g.g(TRAVEL_FN))   # arm
            while time.perf_counter() - t0 < deadline:
                if g.u64(s + HELPER_POS) != SENTINEL:
                    fired, t1 = True, time.perf_counter()
                    break
            g.w64(g.g(G_TARGET), g.g(RET_SLOT7))   # disarm, fired or not
    finally:
        g.w64(s, g.g(REAL_VT))
        g.w64(g.g(G_TARGET), 0)
        g.w64(g.g(G_ARG), 0)
        if not fired:
            g.write(s + HELPER_POS, head)      # nothing wrote there, so the sentinel comes out
        g.write(s + NAME_AT, old_name)
        g.write(s + COPY, tail)
    if not fired:
        return {'ok': False, 'why': 'the game did not take it', 'state': g.u32(seq + 0xA8)}
    return {'ok': True, 'why': '', 'ms': (t1 - t0) * 1e3, 'state': g.u32(seq + 0xA8)}


def report():
    """What `gamereport` puts in a report about fast travel: whether it is on offer and why not."""
    out = {'measured_build': False, 'why_not': None, 'names': len(names() or ())}
    try:
        g = _open()
        out['measured_build'] = True
        out['why_not'] = why_not()
        out['globals'] = [g.u64(g.g(G_TARGET)), g.u64(g.g(G_ARG))]
    except (Refused, OSError) as e:
        out['why_not'] = str(e)
    return out
