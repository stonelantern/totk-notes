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
disarms with one more. Measured inside a real server, which is where this runs and the only measurement that counts
(an earlier one made in a process of its own flattered it badly): over 200 arms the call landed 0.1 to 38.0 ms after
arming and the disarm 0.03 to 3.58 ms after the call was seen, against a frame of 16 ms or more, and not one arm
fired twice, while a control left armed fired every frame. `spike/travel_load.py`, and RESEARCH.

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
from ctypes import wintypes as wt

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
# Seconds to wait for the call. Measured inside a real server (spike/travel_load.py): over 200 arms it landed 0.1 to
# 38.0 ms after arming, and in one run where the game was barely drawing most arms never fired at all and the slowest
# that did took 163 ms. So this is about three times that worst case. Waiting longer would only lengthen the armed
# window; a call that comes after it simply does not happen, because the target is back to the harmless stub by then,
# and the player is told the game did not take it and that Link has not moved.
DEADLINE = 0.5
DRAWING = 0.08             # seconds to watch the per-frame counter for a sign of life: two frames at 30 fps, and
                           # on a game that is drawing it costs about a millisecond, since the first change ends it
LISTED = 0.05              # seconds to keep looking for the screen on the per-frame list: the list is rebuilt every
                           # frame, so a single read can catch it half-built
WAKE = 1.5                 # seconds to wait for the game to start drawing after it is brought to the front
                           # (measured: it was drawing again within 0.4 s, 2026-12-01)
SETTLE = 0.1               # seconds between putting the vtable pointer back and zeroing the two words: three frames
                           # at 30 fps, so a worker that had already loaded the pointer is long done with it
MUTEX = r'Local\TotKNotesFastTravel'   # the name the app's copies take it in turns by (one session, this machine)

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
        if not out:
            return out      # (not kept: a read that failed once must not leave the app saying "no such place" for
                            # the rest of the run)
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

    def on_list(self, within=LISTED):
        """Is the screen on the per-frame list? Nothing calls it otherwise, and the app would wait for nothing.

        Read more than once, because the list is not read atomically: the game's own pass clears the counts at the
        top of every frame and fills them again, so a read that lands in that window sees a half-built list. Watched
        at 30 ms for 75 s it happened about once in seventy reads, while four hundred reads back to back a few
        minutes later caught none, so it is a narrow window the app can land in rather than a steady rate. One such
        read would have had the status row say the game was not drawing its screens and the Travel button flicker,
        and the retry costs nothing when the screen is listed: it returns on the first read.
        """
        end = time.perf_counter() + within
        while True:
            d = self.p.read(self.u64(self.u64(self.g(LISTS))), 0x68)
            if SCREEN in d[0x2E:0x2E + d[0x67]]:
                return True
            if time.perf_counter() >= end:
                return False

    def drawing(self, within=DRAWING):
        """Is the game drawing frames at all? The list at LISTS is rebuilt every frame and the job hands its
        entries out through the counter at + 0x68, so that word moves several times a frame while the game runs and
        not at all while it does not. The list itself stays as it was when the game stopped, so being on it says
        nothing: with the game paused or its window not drawing, the app would arm, wait out its deadline and
        report that the game did not take it, which tells the player nothing (seen in the first travel made through
        the app itself, 2026-12-01, with the game at zero frames a second)."""
        at = self.u64(self.u64(self.g(LISTS))) + 0x68
        first = self.u32(at)
        end = time.perf_counter() + within
        while time.perf_counter() < end:
            if self.u32(at) != first:
                return True
        return False

    def close(self):
        if self.h is not None:
            mp.k32.CloseHandle(self.h)
            self.h = None
        self.p.close()

    def write(self, addr, data):
        ls.write(self.h, self.p, addr, data)

    def w64(self, addr, value):
        self.write(addr, struct.pack('<Q', value))


def _open(pid=None):
    """One look at the running game, or Refused. The caller closes it: `why_not` runs once a second from the status
    list, and a handle left behind each time would pile up."""
    if pid is None:
        pid = mp.pid_of('totk.exe')
    if not pid:
        # (pid_of_any answers (pid, name), so taking it for a number gives a tuple that is always truthy: the app
        # then opened nothing and raised something no caller expected, which the status row read as "ready" and
        # offered Travel on a build nobody had measured. Found in review, 2026-12-01.)
        pid = mp.pid_of_any(set(t.game_exes()))[0]
    if not pid:
        raise Refused('the game is not running')
    p = mp.Proc(pid)
    try:
        base = gamecode.main_base(p)
        if not base:
            raise Refused('the game is not running')
        if not builds.is_base(p, base):
            raise Refused('this game version has not been measured for fast travel')
    except BaseException:
        p.close()
        raise
    g = Game(p, base)
    g.pid = pid
    return g


def check(g, s):
    """Everything that must hold before a byte is written, read from the running game: eight ways the app could
    otherwise do harm. (The probe's own gate at gates 5 and 6 has five more that only make sense there, such as the
    canary's own instructions; docs/RESEARCH.md.)"""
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


def wake(g, within=WAKE):
    """Bring the game's own window to the front and wait for it to start drawing again, up to `within` seconds.

    The recomp's `assume_focus = 0` pauses the game whenever its window is not in front, which is every time the
    player clicks the app's map -- so without this, Travel from the app would refuse on exactly the click that asks
    for it. The player pressing Travel is what makes this allowed and expected: the app is the foreground window at
    that moment, which is when Windows lets a program hand the front to another, and the player is about to watch
    the travel anyway. The game is left in front afterwards, for the same reason. Nothing is brought forward unless
    the game is not drawing, and the status list never calls this: it must not take the front once a second.

    Returns whether the game is drawing now.
    """
    if g.drawing():
        return True
    if sys.platform != 'win32':
        return False
    hwnd = _window(g.pid)
    if not hwnd:
        return False
    ctypes.windll.user32.SetForegroundWindow(hwnd)
    end = time.perf_counter() + within
    while time.perf_counter() < end:
        if g.drawing():
            return True
    return False


def _window(pid):
    """The game's own top-level window: the first visible one of that process with no parent."""
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        owner = wt.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and ctypes.windll.user32.IsWindowVisible(hwnd)                 and not ctypes.windll.user32.GetParent(hwnd):
            found.append(hwnd)
        return not found

    ctypes.windll.user32.EnumWindows(each, 0)
    return found[0] if found else None


def _ours(g, s):
    """Whether what is in the game is a setup of the app's own, left behind by an attempt that died: the screen's
    vtable pointer aimed at the copy in its own name buffer, and the two words holding only what this app writes.
    Anything else is the game's own business and is never written over."""
    vt, gt, ga = g.u64(s), g.u64(g.g(G_TARGET)), g.u64(g.g(G_ARG))
    if vt not in (g.g(REAL_VT), s + VPTR):
        return False
    if gt and gt not in (g.g(RET_SLOT7), g.g(TRAVEL_FN)):
        return False
    if ga and ga != s + 0x40:
        return False
    return vt != g.g(REAL_VT) or bool(gt) or bool(ga)


def _unwind(g, s):
    """Take the setup out in the one order that is safe. The stub reads its target every frame, so the target is
    first made harmless rather than zeroed; the screen's own vtable pointer goes back next; and only after two
    frames or more -- long enough for any worker that had already loaded that pointer to be finished with it -- are
    the two words zeroed. Zeroing first would leave a worker caught between the slot's load and the stub's own
    `ldr x2` branching to address 0 (review, 2026-12-01)."""
    g.w64(g.g(G_TARGET), g.g(RET_SLOT7))
    g.w64(s, g.g(REAL_VT))
    time.sleep(SETTLE)
    g.w64(g.g(G_ARG), 0)
    g.w64(g.g(G_TARGET), 0)


def recover(g=None, pid=None):
    """Put back a setup left behind by an attempt that died (the app killed, a crash). Left as it was the game would
    queue a travel every frame for ever, so this repairs rather than refuses -- but only what it can see is the
    app's own. Returns whether it repaired anything. Called as the app attaches to a game, before anything else."""
    own = g is None
    g = g or _open(pid)
    try:
        s = g.screen()
        if not _ours(g, s):
            return False
        if g.h is None:
            g.h = ls.open_writer(g.pid, g.p)
        _unwind(g, s)
        return True
    finally:
        if own:
            g.close()


def why_not():
    """Why fast travel is not on offer, or None when it is. The status list asks this once a second and the page
    shows its action only when it is None, so anything unexpected must come back as a reason and never as None:
    getting that wrong once offered Travel on an unmeasured build (review, 2026-12-01)."""
    g = None
    try:
        g = _open()
        check(g, g.screen())
        return None
    except Refused as e:
        return str(e)
    except Exception as e:                   # noqa: BLE001 (anything at all means the app cannot be sure)
        return 'the game could not be read (%s)' % e
    finally:
        if g is not None:
            g.close()


@contextlib.contextmanager
def _only_one():
    """A Windows mutex by name, so that the player's own app and a test server cannot set the game's two words up at
    once: the second one's recovery would take the first one's setup out from under it and both would then arm
    (review, 2026-12-01). Yields whether it was got."""
    if sys.platform != 'win32':
        yield True
        return
    h = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX)
    if not h:
        yield True
        return
    # 0 signalled, 0x80 abandoned by an owner that died: in both the app may go on, and an abandoned one is exactly
    # the case recover() is there for.
    got = ctypes.windll.kernel32.WaitForSingleObject(h, 0) in (0, 0x80)
    try:
        yield got
    finally:
        if got:
            ctypes.windll.kernel32.ReleaseMutex(h)
        ctypes.windll.kernel32.CloseHandle(h)


def go(name, deadline=DEADLINE):
    """Make the game travel to `name`. Returns {'ok': bool, 'why': str, 'ms': float} and never raises for a reason
    the player should see. One at a time within this process and across them, and never under livegame's lock: this
    writes, and holds one of the game's own vtable pointers while it does."""
    if name not in names():
        return {'ok': False, 'why': 'the game has no such place'}
    if len(name) >= NAME_LIMIT:
        return {'ok': False, 'why': 'that name is too long for the game to be given'}
    if not LOCK.acquire(blocking=False):
        return {'ok': False, 'why': 'a travel is already under way'}
    try:
        with _only_one() as got:
            if not got:
                return {'ok': False, 'why': 'another copy of the app is travelling'}
            return _go(name, deadline)
    except Refused as e:
        return {'ok': False, 'why': str(e)}
    except Exception as e:                   # noqa: BLE001 (the player is told; the game is put back either way)
        return {'ok': False, 'why': 'the game could not be written (%s)' % e}
    finally:
        LOCK.release()


def _go(name, deadline):
    g = _open()
    try:
        s = g.screen()
        if _ours(g, s):                      # a setup left behind by an attempt that died, before the gate reads it
            g.h = ls.open_writer(g.pid, g.p)
            _unwind(g, s)
        # The game pauses when its window is not in front (the recomp's assume_focus), and nothing can be called
        # into a game that is not drawing: bring it forward and wait for it, which is what the player pressing
        # Travel is asking for anyway.
        if not wake(g):
            raise Refused('the game is paused and would not come to the front')
        check(g, s)
        g.h = g.h or ls.open_writer(g.pid, g.p)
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
                try:
                    while time.perf_counter() - t0 < deadline:
                        if g.u64(s + HELPER_POS) != SENTINEL:
                            fired, t1 = True, time.perf_counter()
                            break
                finally:
                    g.w64(g.g(G_TARGET), g.g(RET_SLOT7))   # disarm, whatever happened in there
        finally:
            # One more look before anything is put back: the call can land while the disarm is on its way, and
            # taking that for a failure would also write the sentinel back over what 1fd147c had just filled in.
            if not fired and g.u64(s + HELPER_POS) != SENTINEL:
                fired, t1 = True, time.perf_counter()
            _unwind(g, s)
            if not fired:
                g.write(s + HELPER_POS, head)      # nothing wrote there, so the sentinel comes out again
            g.write(s + NAME_AT, old_name)
            g.write(s + COPY, tail)
        if not fired:
            return {'ok': False, 'why': 'the game did not take it', 'state': g.u32(seq + 0xA8)}
        return {'ok': True, 'why': '', 'ms': (t1 - t0) * 1e3, 'state': g.u32(seq + 0xA8)}
    finally:
        g.close()


def report():
    """What a report carries about fast travel (gamereport.game_report): whether it is on offer, why not, and every
    attempt the app has made in this run, which is what a problem has to be findable from."""
    out = {'why_not': why_not(), 'names': len(names() or ()), 'attempts': []}
    try:
        import health
        out['attempts'] = list(health._HEALTH.get('travel') or ())
    except Exception:                        # noqa: BLE001 (a report must never be the thing that fails)
        pass
    g = None
    try:
        g = _open()
        out['measured_build'] = True
        out['globals'] = [g.u64(g.g(G_TARGET)), g.u64(g.g(G_ARG))]
    except Exception as e:                   # noqa: BLE001
        out['measured_build'] = False
        out['globals_why'] = str(e)
    finally:
        if g is not None:
            g.close()
    return out
