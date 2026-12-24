"""Fast travel from the app's map: the app makes the running game perform its own fast travel, the one its map does,
with Link's warp-out and the loading screen (docs/RESEARCH.md "Fast travel from the app (route A)", gates 1 to 6).

How it works, in one paragraph. UI screen 0x20 is the helper the game's own Travel handler passes to
`main+0x1fd1700(helper, &name)`, and the screen manager's per-frame job calls every resident screen's vtable slot 7
with x0 = that screen. Screen 0x20's slot 7 is a bare `ret`: the game does no work there and never reads its result.
So the app puts a copy of that screen's vtable in the spare tail of the screen's own name buffer with slot 7 changed
to `main+0x609848` -- seven instructions of the game's own that read a call target and a second argument from two
globals and branch, leaving x0 alone -- writes the travel call into the first global and the screen's own name
holder into the second, and the game calls `1fd1700(screen 0x20, its own name holder)` on its next frame. Nothing is
allocated in the game's process, no executable code is written anywhere, and every address written as a code pointer
is a function start of the recomp's own lift. The two globals are an allocator hook this build leaves null and that
nothing in the game ever writes; the app refuses to act unless it reads them as null, which is also what proves the
hook's hundred-odd call sites are unreachable here (any of them, reached, would branch to address 0).

The one-shot is the target global, not the name: the call fires every frame while the vtable is swapped, so the app
arms with one aligned 8-byte write, watches a sentinel in helper+0x18 that `1fd147c` overwrites first thing, and
disarms with one more. How tight that has to be was measured inside a real server, which is where this runs and the
only place the measurement counts (one made in a process of its own flattered it badly): see `_armed`, which the
shipped travel and the research canary (`spike/travel_load.py`) both go through, so the numbers are this code's.

That is game 1.4.3's way, and no other version's: 1.2.1 and 1.0.0 write those two words themselves round every menu
they build. There the app chains two functions of the game's own through a small page of data in the game's process
(`_paired`, docs/RESEARCH.md "Travel on game 1.2.1 and 1.0.0"), and the first of the two ends the call itself: it puts
its trigger back to 0 the moment the call returns, so nothing of the app's has to be on time.

Only the measured versions offer it (`_layout`: 1.4.3 from the constants below, 1.2.1 and 1.0.0 from their rows in
builds.py; these two in no release yet: `OLDER_VERSIONS`). Unlike the rest of the app's live reading, what it goes through cannot be found by signature alone: what
makes the first way safe is not where the stub is but that its globals are null and its call sites dead, and what makes
the second safe is that nothing else uses the words it takes, which has to be re-read per build. Which recomp runs that
build does not matter, but each has a lift of its own, so the running program is asked, never known by its name: every
function the app hands the game must be in the program's own table of lifted functions (`_lacking`), and the game's
addresses must be the program's own, as the app's pages and writes take them to be (`_must_be_measured`). Until
2026-12-24 the main recomp's totk.exe alone was let through, as nobody had looked into another. UltraTears has all five
functions too, its table at its own base, and reads the game's memory as plain host loads as well (its
src/runtime/dispatch.c, cpu.h). Anywhere else `why_not` says why and nothing is offered.
"""
import contextlib
import ctypes
import gc
import math
import os
import struct
import sys
import threading
import time
import types
from ctypes import wintypes as wt

import numpy as np

import builds
import gamecode
import livestamps as ls
import memprobe as mp
import totkfmt as t

# --- the measured layout (TotK 1.4.3, measured on the main recomp; builds.is_base) -------------------------------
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
STARTPOS_ROOT = 0x3961B10  # the start positions 1fd1700 looks the name up in: *(*(STARTPOS_ROOT)), which it follows
                           # without a look at whether it is null
LISTS = 0x396A928          # the per-frame screen id lists: *(*(LISTS)), the long one at + 0x2E, its count at + 0x67
SEQ_MGR = 0x395DFF8        # the sequence manager the queue works on; + 0xA8 its state word

COPY = 0x90                # where the copy goes in the screen's 256-byte name buffer: 23 words, ending at + 0x147,
                           # before the NUL sead writes at + 0x14B
VPTR = COPY + 0x10         # the vtable pointer the app writes points past the two leading words
HELPER_POS = 0x18          # the bytes 1fd147c fills: a sentinel here is how the app knows its call went through
SENTINEL = 0x5EE17E1A5EE17E1A
NAME_AT = 0x4C             # the name buffer itself (the screen's + 0x40 holder points here)
NAME_LIMIT = 0x44          # a name this long would reach the copy; the longest its map sends has 31 bytes, the longest
                           # of all its start positions 45
# Seconds to wait for the call. It lands on the game's next frame: 0.1 to 38.0 ms after arming over 200 arms inside a
# real server, and in one run where the game was barely drawing, 163 ms for the slowest that fired at all
# (spike/travel_load.py, docs/RESEARCH.md "The quiet measurement was the wrong one"). This is about three times that
# worst case. Waiting longer would only lengthen the armed window; a call that comes after it does not happen, because
# the target is back to the harmless stub by then, and the player is told the game did not take it.
DEADLINE = 0.5
DRAWING = 0.08             # seconds to watch the per-frame counter for a sign of life: two frames at 30 fps, and
                           # on a game that is drawing it costs about a millisecond, since the first change ends it
STEP = 0.002               # the most one step of that watch counts (a read takes about 0.02 ms): more is this thread
                           # held up, not watching (Game.drawing)
LOOK_LIMIT = 1.0           # seconds after which the watch gives up however it was held up
LISTED = 0.003             # seconds to keep looking for the screen on the per-frame list (Game.on_list): the list is
                           # rebuilt every frame and a read can catch it half-built, in a window of about 0.5 ms
SETTLE = 0.1               # seconds between putting the vtable pointer back and zeroing the two words: three frames
                           # at 30 fps, so a worker that had already loaded the pointer is long done with it
MUTEX = r'Local\TotKNotesFastTravel'   # the name the app's copies take it in turns by (one session, this machine)
# Seconds to wait for the game to clear MapData.IsWarpRequested once the app has set it to close the map (close_map).
# The game clears it on its next frame: 16 ms after it was set, both in the game's own Travel and in the app's
# (2026-12-07, spike/maprecord.py and a watched run). This is a bound, 45 frames at 30 fps, not a calibration: a flag
# still set after it is put back, because nothing else would clear it and the next map opened would close at once.
MAP_CLEAR = 1.5

# --- a travel to a Travel Medallion (docs/RESEARCH.md "Travel to a Travel Medallion", 2026-12-07) -------------------
# The game's map sends a medallion by a position and a rotation, main+0x1fd1470(helper, &pos, &rot), not by a name
# (its handler, main+0x215bb4c). The stub hands its own target over as the third argument, so it reaches that call
# through THUNK, a whole function of the game's own -- in four of its vtables, so a function start of every lift
# (recomp/module.py seeds, every R_AARCH64_RELATIVE target): `if [x0 + 0xF8]: x2 = x1 + 0x60; br [[x0] + 0xD8]`. It
# also sets w3 from w2, which 1fd147c does not read; the game's own call leaves x3 as whatever it held.
THUNK = 0x283340C
THUNK_WORDS = bytes.fromhex('087c40f9c80000b4080040f9e303022a22800191046d40f980001fd6c0035fd6')   # to its ret
THUNK_GUARD = 0xF8         # the screen's word the thunk tests first: the name buffer's tail, 0 with no name that long
THUNK_SLOT = 27            # [x0] + 0xD8: the slot it branches through, set to POSE_FN in the copy
ROT_GAP = 0x60             # x2 = x1 + 0x60: where the rotation stands after the position
POSE_FN = 0x1FD1470        # 1fd1470(helper, &pos, &rot): blanks the name ([x0 + 0x40] gets a 0) and goes on to 1fd147c
POSE_WORDS = bytes.fromhex('082040f91f01003901000014')
# The helper's medallion index. The handler writes the index there just before its call (main+0x215bc18); after the
# arrival the warp's one-shot SeqOneShotSetUsingWarpMarkerPos (main+0x2000340) moves that medallion's stored Pos to
# where the travel ended, if it differs, and puts -1 back. -1 while no medallion travel is under way.
MEDAL_AT = 0x150
# The page of the app's own that holds the copy of the vtable and the pair: the slot the thunk takes lies 0xD8 past the
# vtable pointer, so the copy (2 + 28 words) and the pair 0x60 apart do not fit together in the screen's name buffer.
# The recomp's loads are plain host loads (docs/RESEARCH.md, `LD64(a)`), so game code reads a page the app allocated.
PAGE = 0x1000
PAGE_MAGIC = b'TotKNotes pose 1'   # 16 bytes at the page's start: how a setup left behind is known as the app's
PAGE_VT = 0x20             # the vtable pointer, after the magic and the two words before the vtable
PAGE_POS = 0x100           # the position; the rotation ROT_GAP after it
POSE_LIMIT = (1e4, 7.0)    # a position past 10,000 units, a rotation past 7 radians: not a medallion's (the saves'
                           # turns are yaw alone, -1.08 and 0.79 here), so not sent

# --- the older versions' way: two functions in a row (docs/RESEARCH.md "Travel on game 1.2.1 and 1.0.0", 2026-12-24) --
# Both are whole functions of the game's own, the same bytes in 1.2.1 and 1.0.0 (where each is: builds.py 'travel').
# The first, put in the screen's empty slot 7, gets the screen in x0 as every slot does:
#     x0 = [screen + TRIGGER]; if x0 is 0, return; call slot 4 of the object x0; [screen + TRIGGER] = 0; return
# The second is what that slot 4 is, for an object of the app's own whose next two words are the screen and an argument:
#     x0 = [object + 8]; x1 = [object + 0x10]; branch to slot 28 of x0
# So with a copy of the screen's vtable whose slot 28 is the travel call, one word written to the screen's TRIGGER has
# the game make that call once, on its next frame, and put the word back to 0 itself. The two words of the screen the
# app takes lie in the tail of its name buffer, which only a name of 68 bytes would reach (NAME_LIMIT).
FIRST_WORDS = bytes.fromhex('fd7bbea9f30b00f9fd030091f30300aa004840f9800000b5f30b40f9fd7bc2a8c0035fd6'
                            '080040f9e10313aa081140f900013fd67f4a00f9f8ffff17')
SECOND_WORDS = bytes.fromhex('088440a9e00308aa090140f9227140f940001fd6')
TRIGGER = 0x90
FIRST_CALLS = 4            # the slot of the app's object that the first calls
CALL_SLOT = 28             # [[x0] + 0xE0]: the slot of the screen's vtable that the second branches through
# A medallion's travel goes through these versions' own THUNK, in slot 28, which tests another word and branches through
# another slot than 1.4.3's: `if [x0 + 0x100]: x2 = x1 + 0x60; br [[x0] + 0xD0]`. Their call by a position begins with
# the same three instructions as 1.4.3's (POSE_WORDS).
PAIR_THUNK_WORDS = bytes.fromhex('088040f9c80000b4080040f9e303022a22800191046940f980001fd6c0035fd6')
PAIR_GUARD = 0x100
PAIR_POSE_SLOT = 26
# The page: its magic (with a number that must change whenever anything below moves: a page left behind by one version of
# the app may be found by the next), the copy of the vtable at PAGE_VT as in a medallion's page, the app's object with
# its own vtable after it, a medallion's position and rotation, and what the screen held before (_unpair).
PAIR_MAGIC = b'TotKNotes pair 1'
PAIR_OBJECT = 0x120
PAIR_OBJECT_VT = 0x140
PAIR_POS = 0x200
PAIR_KEPT = 0x300          # the helper's 8 bytes at HELPER_POS, its medallion index, 4 bytes of nothing, its name
PAIR_UNSURE = 0x380        # 1 once the app has had to leave the pair in the game and answer that Link did not travel (_unpair)
PAIR_STEP = 0.001          # seconds between two looks at whether the game has made the call: nothing waits on them
PAIR_FRAMES = 3            # new frames the game has to begin before anything it may be reading is taken back (Game.begins). The first
                           # ends every call of the frame before; the others are for a thread nobody knows of, as SETTLE's

# The game's functions the app gives the game as code pointers. A recomp runs such a pointer through one table of the
# functions it has lifted (_lacking says how each keeps it) and stops the game at one that is not in it. Every recomp
# lifts the game its own way, and every release of one anew: 0.5.4's was the first other program of the main recomp since
# this was measured (2026-12-23), and it has them all, as UltraTears 0.4.0's has. So a program is asked for them before
# travel is offered on it.
CODE_POINTERS = (STUB, RET_SLOT7, TRAVEL_FN, THUNK, POSE_FN)

# Where a build of the game has what a travel goes through: 1.4.3's, from the constants above. The names are those of a
# row's 'travel' in builds.py: the UI manager; the per-frame lists of its screens, whose long one's count is `listed`
# into them; the start positions; the sequence manager; the travel screen's vtable and its empty slot 7; the travel by
# a name and by a position; the thunk. `pair` says that the travel goes the older versions' way.
MAIN = types.SimpleNamespace(
    pair=False, uimgr=UIMGR, lists=LISTS, listed=0x67, starts=STARTPOS_ROOT, seq=SEQ_MGR, vtable=REAL_VT, empty=RET_SLOT7,
    by_name=TRAVEL_FN, by_pose=POSE_FN, thunk=THUNK, thunk_words=THUNK_WORDS, magic=PAGE_MAGIC, pointers=CODE_POINTERS)

# Whether the older versions' way is on offer. It is a new way of writing into the game, so no release has it before the player
# has watched one run of it (PLANNED.md "Fast travel from the app's map"): on in the app run from its scripts, off in the
# packaged program, which says so instead (NOT_RELEASED). Once a run has been watched this becomes True.
OLDER_VERSIONS = not getattr(sys, 'frozen', False)


def _layout(proc, base):
    """The layout of the running game: MAIN for 1.4.3, the row's for another measured version, None for one whose travel nobody
    has measured. Known by the build id, as the rows are."""
    if builds.is_base(proc, base):
        return MAIN
    places = (builds.identify(proc, base) or {}).get('travel')
    if not places:
        return None
    return types.SimpleNamespace(pair=True, thunk_words=PAIR_THUNK_WORDS, magic=PAIR_MAGIC,
                                 pointers=tuple(places[k] for k in ('first', 'second', 'by_name', 'thunk', 'by_pose')), **places)


# The game's own start-position tables: every name its Travel can be given, with the place each one lands Link.
TABLES = {f: f'Banc/{f}/StartPos/{f}.startpos.byml.zs' for f in ('MainField', 'MinusField', 'LargeDungeon')}

LOCK = threading.Lock()    # one travel at a time in this process
_names = None              # the set of names the tables hold, read once


def starts(romfs=None):
    """{name: [where Link lands, ...]} for every name the game's Travel can be given, from its own files:
    `StartPos_CDungeon133` and the like, the keys of the tables main+0x1fd1700 looks up (the format string
    main+0x2c3cde6 names the files), each keyed by a map-grid cell holding its {Rot, Trans}. Every key is taken, not
    only StartPos_ ones: the map's travel sends a few names of their own (importer.OWN_TRAVEL), and which names the
    app may send is the icons' `dest`, not this list (livedata.travel_to). A table that cannot be read is left out."""
    r = romfs or t.RomFS()
    out = {}

    def walk(name, x):
        if isinstance(x, dict):
            if 'Trans' in x:
                out.setdefault(name, []).append([float(c) for c in x['Trans']])
            else:
                for y in x.values():
                    walk(name, y)
        elif isinstance(x, list):
            for y in x:
                walk(name, y)

    for path in TABLES.values():
        try:
            table = t.byml(r.read(path))
        except (OSError, ValueError, KeyError):
            continue
        for k, v in table.items():
            if k:
                out.setdefault(k, [])
                walk(k, v)
    return out


def names(romfs=None):
    """Every name the game's Travel can be given (starts), read once."""
    global _names
    if _names is None:
        out = set(starts(romfs))
        if not out:
            return out      # (not kept: a read that failed once must not leave the app saying "no such place" for
                            # the rest of the run)
        _names = out
    return _names


# Whether the arming thread is lifted above normal for the window (see tight()). Off: what ships is what was
# measured, and every clean run so far was made without it. It goes on only once spike/travel_load.py --priority
# on|off, run back to back on the same game, shows it narrows the disarm's worst case. `raised` says whether the
# last window really was lifted, read back from Windows.
RAISE = False
raised = None


@contextlib.contextmanager
def tight():
    """The arm, the watch and the disarm, with as little between them as this process can manage.

    Measured, and this is why it exists: run on its own, the disarm landed 0.02 to 0.07 ms after the call was seen,
    and no arm ever fired twice. Run inside a real server, with the live sampler and a page's stream going, it
    landed 0.06 to 31.66 ms after it and 6 of 40 arms fired twice -- Python switches between threads about every
    5 ms and the collector can stop them all for tens of milliseconds, and the disarm has to land inside one frame.
    So for the length of the window the collector is off and the switch interval is cut to a fifth of a millisecond.
    That was not enough either: a thread in one long C call holds Python's lock whatever the interval, and on a real
    game the window is now spent in armwatch.dll without the lock (_arm_native); this still covers the Python loop
    the checks' made-up games use, and RAISE.

    The thread is also lifted to THREAD_PRIORITY_HIGHEST when RAISE is set, and read back to make sure it took. An
    earlier version claimed to do this and never did: ctypes passed the thread's 64-bit pseudo-handle as a 32-bit
    int, SetThreadPriority failed with error 6 and nothing checked (audit, 2026-12-02). The reason it is wanted is
    measured, not assumed: this game runs at up to 144 frames a second here, a frame of 6.9 ms, and under load the
    disarm's worst case without it was 6.0 ms -- what is left at that point is the operating system taking the
    thread off its core mid-spin, which only its priority speaks to. Everything goes back afterwards, whatever
    happens.
    """
    global raised
    was, switch = gc.isenabled(), sys.getswitchinterval()
    k = _win32() if sys.platform == 'win32' else None
    me = k.GetCurrentThread() if k else None
    before = k.GetThreadPriority(me) if k else None
    lifted = False
    try:
        gc.disable()
        sys.setswitchinterval(0.0002)
        if RAISE and k and before != 0x7FFFFFFF:
            lifted = bool(k.SetThreadPriority(me, 2)) and k.GetThreadPriority(me) == 2   # THREAD_PRIORITY_HIGHEST
        raised = lifted
        yield
    finally:
        if lifted:
            k.SetThreadPriority(me, before)
        sys.setswitchinterval(switch)
        if was:
            gc.enable()


class ArmWatch(ctypes.Structure):
    """armwatch.dll's arm_watch() argument, field for field (tools/armwatch/armwatch.c says what each one is)."""
    _fields_ = [('target_at', ctypes.c_uint64), ('armed', ctypes.c_uint64), ('harmless', ctypes.c_uint64),
                ('watch_at', ctypes.c_uint64), ('watch_value', ctypes.c_uint64),
                ('watch_size', ctypes.c_uint32), ('fire_when_equal', ctypes.c_uint32),
                ('hit_at', ctypes.c_uint64), ('hit_value', ctypes.c_uint64),
                ('hit', ctypes.c_uint32), ('_pad', ctypes.c_uint32),
                ('deadline_ms', ctypes.c_double), ('hold_ms', ctypes.c_double),
                ('t_fire_ms', ctypes.c_double), ('t_disarm_ms', ctypes.c_double)]


_ARMWATCH = []             # [armwatch.dll, or None when it could not be loaded], once loaded
# What arm_watch()'s negative answers mean (the C source's contract).
ARMWATCH_ERRORS = {-1: 'the arm was not written', -2: 'a read of the game failed while armed',
                   -3: "the canary's second write failed", -4: 'the disarm was not written',
                   -5: 'the watch is not 4 or 8 bytes'}
# The process class the DLL may be handed: the real one, as imported. The checks put made-up processes in its place
# (memprobe.Proc patched); those go through the Python loop instead, which reads them through their own read().
_REAL_PROC = mp.Proc


def _armwatch():
    """armwatch.dll (its arm_watch and watch_change), loaded once from beside this module (where build.py puts it in
    the program too), or None when it is missing or cannot be loaded: then a real game is refused (check), since
    travelling without it is exactly what asked the game twice (docs/RESEARCH.md "The disarm outside Python")."""
    if not _ARMWATCH:
        try:
            dll = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'armwatch.dll'))
            dll.arm_watch.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ArmWatch)]
            dll.arm_watch.restype = ctypes.c_int
            dll.watch_change.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_double]
            dll.watch_change.restype = ctypes.c_int
        except (OSError, AttributeError) as e:
            # Kept in the log, which the report carries: the refusal itself says only that the part is missing, and a
            # DLL that is there but will not load (a damaged copy, a scanner holding it) needs its own reason (review,
            # 2026-12-07). Printed, as every line of the log is.
            print('fast travel: armwatch.dll could not be loaded: %s: %s' % (type(e).__name__, e), flush=True)
            dll = None
        _ARMWATCH.append(dll)
    return _ARMWATCH[0]


class Refused(Exception):
    """The app will not touch the game: the message is a reason code, which livedata.PLAIN turns into the player's
    words and the report keeps as it is."""


class Game:
    """One look at the running game, for one attempt. Nothing is cached between attempts: a reload makes a new
    screen object, and writing at the old address would be writing into freed memory. `owned` says whether this
    look opened the process itself and so closes it; the status list lends it livegame's, which it must not close.
    `lay` is where this build has things (_layout)."""

    def __init__(self, proc, base, pid=None, owned=True, lay=MAIN):
        self.p, self.base, self.pid, self.owned, self.l = proc, base, pid, owned, lay
        self.h = None
        # Whether the arm goes through armwatch.dll (a real game) or the Python loop (a made-up one in the checks).
        self.native = type(proc) is _REAL_PROC

    def g(self, off):
        return self.base + off

    def u64(self, a):
        return struct.unpack('<Q', self.p.read(a, 8))[0]

    def u32(self, a):
        return struct.unpack('<I', self.p.read(a, 4))[0]

    def screen(self):
        mgr = self.u64(self.u64(self.g(self.l.uimgr)))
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
        at 30 ms for 75 s it happened about once in seventy reads, which puts the window near half a millisecond of
        a 33 ms frame. A few milliseconds of looking is therefore well past it; it returns on the first read that
        finds the screen, so it costs nothing when the game is running, and at most `within` when it is not (the
        title screen, a load) -- which matters, because the status list asks this with livegame's lock held.
        """
        end = time.perf_counter() + within
        while True:
            d = self.p.read(self.u64(self.u64(self.g(self.l.lists))), 0x68)
            if SCREEN in d[0x2E:0x2E + d[self.l.listed]]:
                return True
            if time.perf_counter() >= end:
                return False

    def drawing(self, within=DRAWING):
        """Is the game drawing frames at all? The list at LISTS is rebuilt every frame and the job hands its
        entries out through the counter at + 0x68, so that word moves several times a frame while the game runs and
        not at all while it does not. The list itself stays as it was when the game stopped, so being on it says
        nothing: this recomp pauses whenever its window is not in front (its `assume_focus = 0`), and the app would
        otherwise arm, wait out its deadline and report that the game did not take it.

        Only time this thread spends looking counts towards `within`: while another thread holds Python's lock this
        one is not looking, and the server's first seconds after it attaches to the game held it up 84 to 176 ms, past
        the whole window, so that 9 asks of 63 answered "paused" about a game that was drawing (2026-12-07). Each step
        counts at most STEP, and the whole look gives up after LOOK_LIMIT seconds however it was held up. Even so the
        reads came out too far apart under that load (each waiting for the lock) and fell between the counter's moves:
        2 and 4 asks of 57 still said "paused". So on a real game the look is armwatch.dll's watch_change, one
        continuous spin without the lock; this loop is left to the checks' made-up games (and a missing DLL, which
        check() then refuses anyway)."""
        dll = _armwatch() if self.native else None
        if dll is not None:
            r = dll.watch_change(self.p.h, self.u64(self.u64(self.g(self.l.lists))) + 0x68, within * 1e3)
            if r < 0:
                raise OSError('the game could not be read')
            return r == 1
        first = self.frames()
        start = last = time.perf_counter()
        spent = 0.0
        while spent < within and last - start < LOOK_LIMIT:
            if self.frames() != first:
                return True
            now = time.perf_counter()
            spent += min(now - last, STEP)
            last = now
        return False

    def frames(self):
        """The per-frame list's hand-out counter (see drawing). It counts within a frame and starts again at the
        next, so only reads in quick succession see it move; two reads far apart are equal whether the game draws or
        not (2026-12-07). Use drawing(), which spins, or begins()."""
        return self.u32(self.u64(self.u64(self.g(self.l.lists))) + 0x68)

    def begins(self, count, within=LOOK_LIMIT):
        """Waits for the game to begin `count` new frames and says whether it did in time. What it had under way when this was
        asked is over then, which no time waited can show: a game may pause, or be held up, at any moment and for any time.

        The counter goes back to 0 in one place, as the game starts to make the lists anew, and the workers that go through
        them only raise it, each after its last call has returned (1.4.3 main+0x1fd3340 and 0xea5ed0, 1.2.1 main+0x280a020 and
        0xcd194c, 1.0.0 main+0x27a66b0 and 0xc83f5c; nothing else touches the lists but what makes and frees them). So one that
        has moved and is no higher than before has been at 0 in between: a new frame has begun. There is one set of lists
        for every frame, so the game is through with the one before by then (docs/RESEARCH.md "Travel on game 1.2.1 and
        1.0.0")."""
        end, was = time.perf_counter() + within, self.frames()
        while count:
            left = end - time.perf_counter()
            if left <= 0 or not self.drawing(left):
                return False
            now = self.frames()
            if now <= was:
                count -= 1
            was = now
        return True

    def close(self):
        if self.h is not None:
            mp.k32.CloseHandle(self.h)
            self.h = None
        if self.owned:
            self.p.close()

    def write(self, addr, data):
        ls.write(self.h, self.p, addr, data)

    def w64(self, addr, value):
        self.write(addr, struct.pack('<Q', value))


TABLE_LEAST = 1000         # a run of fewer rising addresses is no table of a program's functions (the game has more than 200,000)
_LACKS = {}                # a program (its file, size and time, where the game's main program sits, the functions) -> which it lacks


def _run(words, i, block=1 << 16):
    """From where to where the numbers round place i of words rise, each beyond the one before it: (first, last + 1)."""
    a, b = i, i + 1
    while a:
        row = words[max(0, a - block):a + 1]
        falls = np.flatnonzero(row[1:] <= row[:-1])
        if len(falls):
            a += int(falls[-1]) + 2 - len(row)
            break
        a -= len(row) - 1
    while b < len(words):
        row = words[b - 1:b + block]
        falls = np.flatnonzero(row[1:] <= row[:-1])
        if len(falls):
            b += int(falls[0])
            break
        b += len(row) - 1
    return a, b


def _not_in_table(words, base, wanted=CODE_POINTERS, beside=None):
    """Which of the functions wanted the table of lifted functions in words (a program file as 8-byte numbers) has not. The table is
    one long run of rising addresses, so they must all be in the same one: a function's address stands in other places too, and by
    chance between others that rise. beside: what the table has at each address, for one that keeps both (_lacking); a function it
    has nothing for counts as lacking."""
    places, best, seen = {off: np.flatnonzero(words == base + off) for off in wanted}, list(wanted), 0
    if beside is not None:
        places = {off: at[beside[at] != 0] for off, at in places.items()}
    for i in sorted({int(i) for some in places.values() for i in some}):
        if i < seen:
            continue                    # (in the run looked at last)
        a, seen = _run(words, i)
        if seen - a >= TABLE_LEAST:
            best = min(best, [off for off, at in places.items() if not ((at >= a) & (at < seen)).any()], key=len)
    return best


def _read_only(words):
    """The part of words (a program file as 8-byte numbers) that is its read-only data, by the file's own list of sections;
    empty where it has none."""
    head = words[:512].tobytes()
    try:
        pe = struct.unpack_from('<I', head, 0x3C)[0]
        n, size = struct.unpack_from('<H', head, pe + 6)[0], struct.unpack_from('<H', head, pe + 20)[0]
        for i in range(n if head[pe:pe + 4] == b'PE\0\0' else 0):
            name, _, _, length, start = struct.unpack_from('<8sIIII', head, pe + 24 + size + 40 * i)
            if name.rstrip(b'\0') == b'.rdata':
                return words[start // 8:(start + length) // 8]
    except struct.error:
        pass
    return words[:0]


def _lacking(exe, base, wanted=CODE_POINTERS):
    """Which of the functions wanted (offsets into the game's main program) the program file exe has not in its table of lifted
    functions. A recomp keeps it in one of two ways, both seen in their sources and files:
      the main recomp (runtime/dispatch.h) and UltraTears (src/runtime/dispatch.c): the functions' addresses in the game, 8 bytes
      each, strictly ascending. base is where the game's main program sits in it, which they are counted from: 0x7000000000 in
      the main recomp, 0x800000000 in UltraTears (looked for at the main recomp's, UltraTears seemed to lack all five, 2026-12-23);
      Weeping of the Empire's engine (its generated dispatch, 2026-12-24): 16 bytes each, the function's offset into the main
      program, ascending, and beside it where its own code for that function is.
    The table is in the program's read-only data, 13 of 0.5.4's 208 MB, as it was in the one the kit 0.4.0 made (both looked
    through whole, 2026-12-24) and in Weeping's; the whole file is looked through where it is not (0.16 s for 271 MB)."""
    words = np.memmap(exe, '<u8', 'r', shape=os.path.getsize(exe) // 8)
    best = list(wanted)
    for part in (_read_only(words), words):
        best = min(best, _not_in_table(part, base, wanted), key=len)
        for k in (0, 1) if best else ():
            n = (len(part) - k) // 2
            best = min(best, _not_in_table(part[k::2][:n], 0, wanted, part[k + 1::2][:n]), key=len)
        if len(best) < len(wanted):
            break
    return best


def _lacks(pid, base, wanted=CODE_POINTERS):
    """_lacking of the running program, asked once for each program; None where its file cannot be read now."""
    try:
        exe = mp.exe_path(pid) or ''        # (asked each time: Windows gives a process's number again, and may not answer once)
        st = os.stat(exe)
        key = exe, st.st_size, st.st_mtime_ns, base, wanted
        if key not in _LACKS:
            _LACKS[key] = _lacking(exe, base, wanted)
        return _LACKS[key]
    except (OSError, ValueError):
        return None


ANOTHER_WAY = "this recomp runs the game's travel another way"
NOT_RELEASED = 'travel on this game version is not in a release yet'


def _must_be_measured(pid, proc, base):
    """The running game's layout (_layout), or Refused: for a game version fast travel was not measured on, for one held back
    from the releases (OLDER_VERSIONS), and for a program it cannot be shown to work in: one that keeps the game's memory in a
    window (memprobe.GuestProc: the game's addresses are not the program's own there, and a page of the app's would not be seen
    by the game), or one whose table lacks a function it needs."""
    lay = _layout(proc, base)
    if lay is None:
        raise Refused('this game version has not been measured for fast travel')
    if lay.pair and not OLDER_VERSIONS:
        raise Refused(NOT_RELEASED)
    if getattr(proc, 'start', 0):
        raise Refused(ANOTHER_WAY)
    lacks = _lacks(pid, base, lay.pointers)
    if lacks is None:
        raise Refused("the app could not read the game's program")
    if lacks:
        raise Refused(ANOTHER_WAY)
    return lay


def _open(pid=None, proc=None, base=None):
    """One look at the running game, or Refused. With `proc` and `base` it borrows a process livegame already holds
    (the status list, once a second, under livegame's lock: finding the game afresh cost 8.8 ms a time, 8.3 of them a
    process snapshot, against 0.05 ms for the checks themselves -- measured 2026-12-02). Otherwise it opens the game
    `pid` names, or the first of the game's programs that runs (totkfmt.game_exes), and the caller closes it."""
    if proc is not None and base and pid:
        return Game(proc, base, pid, owned=False, lay=_must_be_measured(pid, proc, base))
    if pid is None:
        pid = mp.pid_of_any(t.game_exes())[0]
    if not pid:
        raise Refused('the game is not running')
    p = mp.Proc(pid)
    try:
        base = gamecode.main_base(p)
        if not base:
            raise Refused('the game is not running')
        lay = _must_be_measured(pid, p, base)
    except BaseException:
        p.close()
        raise
    return Game(p, base, pid, lay=lay)


def check(g, s):
    """Everything that must hold before a byte is written, read from the running game: eight ways the app could
    otherwise do harm. (The probe's own gate at gates 5 and 6 has five more that only make sense there, such as the
    canary's own instructions; docs/RESEARCH.md.) What the two ways of calling need is checked for the build's own."""
    vt = g.u64(s)
    if vt != g.g(g.l.vtable):
        raise Refused('the travel screen is not as the app left it')
    if g.u64(vt + 7 * 8) != g.g(g.l.empty):
        raise Refused('the travel screen does not have the empty slot the app uses')
    if g.u64(vt + 19 * 8) or g.u64(vt + 20 * 8):
        raise Refused('the travel screen has more methods than the app measured')
    if g.u64(s + 0x40) != s + NAME_AT or g.u32(s + 0x48) != 0x100:
        raise Refused('the travel screen keeps its name somewhere else')
    code = (((g.l.first, FIRST_WORDS), (g.l.second, SECOND_WORDS)) if g.l.pair else ((STUB, STUB_WORDS),))
    if any(g.p.read(g.g(at), len(words)) != words for at, words in code):
        raise Refused('the game code the app uses is not the measured one')
    if g.l.pair:
        if g.u64(s + TRIGGER) or g.u64(s + PAIR_GUARD):
            raise Refused('the travel screen is not as the app left it')
    elif g.u64(g.g(G_TARGET)) or g.u64(g.g(G_ARG)):
        raise Refused('the game is using the two words the app borrows')
    # The travel call follows this without a look at whether it is null. (Until 2026-12-24 only the loader's table entry
    # was read here, which is never null: the check had never refused anything.)
    if not g.u64(g.u64(g.g(g.l.starts))):
        raise Refused('no save is loaded')
    if not g.on_list():
        raise Refused('the game is not drawing its screens')
    if g.native and _armwatch() is None:
        raise Refused('a part of the app is missing (armwatch.dll)')


def _ours(g, s):
    """Whether what is in the game (1.4.3) is a setup of the app's own, left behind by an attempt that died.

    The vtable pointer is the app's when it aims at the copy in the screen's own name buffer. The two words are the
    app's whenever the target holds one of the two values only this app puts there: nothing in the game writes
    either word (all 34 of its code sites that touch them only read, and the 981 that reach their page store
    elsewhere; docs/RESEARCH.md), so they count even when the argument points at an older screen than this one --
    which is what a save loaded after a crash leaves (audit, 2026-12-02). A vtable pointer that is neither the
    screen's own nor the copy is not the app's to touch, and then nothing is."""
    vt, gt, ga = g.u64(s), g.u64(g.g(G_TARGET)), g.u64(g.g(G_ARG))
    mine = vt == s + VPTR or _page_of(g, vt) is not None
    if vt != g.g(REAL_VT) and not mine:
        return False
    return mine or gt in (g.g(RET_SLOT7), g.g(TRAVEL_FN), g.g(THUNK)) or (gt == 0 and ga != 0)


def _page_of(g, at, off=PAGE_VT):
    """The app's own page (a medallion travel's setup; on the older versions any travel's) that an address `off` into it
    is, or None: the vtable pointer (PAGE_VT) or the argument (PAGE_POS)."""
    if not at:
        return None
    page = at - off
    if page & (PAGE - 1):
        return None
    try:
        return page if g.p.read(page, len(g.l.magic)) == g.l.magic else None
    except Exception:                        # noqa: BLE001 (not readable: not the app's)
        return None


def _unwind(g, s):
    """Take the setup out in the one order that is safe. The stub reads its target every frame, so the target is
    first made harmless rather than zeroed; the screen's own vtable pointer goes back next; and only after two
    frames or more -- long enough for any worker that had already loaded that pointer to be finished with it -- are
    the two words zeroed. Zeroing first would leave a worker caught between the slot's load and the stub's own
    `ldr x2` branching to address 0 (review, 2026-12-01). Returns the app's page the vtable pointer aimed into (a
    medallion travel's), which only now, the settle waited out, may be freed (_free_page); else None."""
    g.w64(g.g(G_TARGET), g.g(RET_SLOT7))
    vt = g.u64(s)
    page = _page_of(g, vt)
    if page is not None:
        # The thunk reads the vtable pointer itself (`ldr x8, [x0]`, then slot 27 through it), unlike the stub, which
        # reads only the two words. A frame that loaded the target just before it was made harmless may be between
        # the stub and that load: with the screen's own vtable back by then, it would branch through the real
        # vtable's +0xD8, inside another class's. So the settle is waited out first here too (review, 2026-12-07).
        time.sleep(SETTLE)
    if vt == s + VPTR or page is not None:
        g.w64(s, g.g(REAL_VT))
    # (the vtable already back, the argument may still name the page: an attempt that died during the settle)
    page = page or _page_of(g, g.u64(g.g(G_ARG)), PAGE_POS)
    time.sleep(SETTLE)
    g.w64(g.g(G_ARG), 0)
    g.w64(g.g(G_TARGET), 0)
    return page


def _repair(g, s):
    """_unwind, a medallion's index left behind taken out, and the app's page freed if it held the setup."""
    page = _unwind(g, s)
    try:
        _clear_index(g, s)
        if page is not None:
            # (the thunk's guard, a word of the name buffer the attempt set to 1: 0 as measured with no name that
            # long, and a name the game writes there blanks it again anyway, 1fd1470)
            g.w64(s + THUNK_GUARD, 0)
    finally:
        if page is not None:
            _free_page(g, s, page)


TRAVELLED = 'travelled'


def _leftovers(g, s):
    """Repair whatever an attempt that died left in the game: its setup (_repair), or only a medallion's index, when
    it died after its unwind but before putting the index back. Called before every travel and as the app attaches,
    so an index of the app's own never stays for the game's arrival step to move a medallion with at a later warp
    (review, 2026-12-07). Returns whether there was anything.

    On the older versions the vtable pointer alone tells: it is the last thing put back (_unpair). There a pair left behind does
    no harm, and is left alone, and None returned, while the game does not draw. TRAVELLED where Link has travelled since the
    app answered that he had not: by the app's own call, held up by a pause, or by the game's map."""
    if g.l.pair:
        page = _page_of(g, g.u64(s))
        if page is None:
            return False
        g.h = g.h or ls.open_writer(g.pid, g.p)
        unsure = g.u64(page + PAIR_UNSURE)
        fired = _unpair(g, s, page)
        if g.u64(s) == page + PAGE_VT:
            return None
        _give_back(g, s, page)
        return TRAVELLED if fired and unsure else True
    if _ours(g, s):
        g.h = g.h or ls.open_writer(g.pid, g.p)
        _repair(g, s)
        return True
    if g.u64(s + HELPER_POS) == SENTINEL and g.u32(s + MEDAL_AT) != 0xFFFFFFFF:
        g.h = g.h or ls.open_writer(g.pid, g.p)
        _clear_index(g, s)
        return True
    return False


def _clear_index(g, s):
    """A medallion travel's index left in the helper by an attempt that died before its call went through: -1 again.
    Known by the sentinel still in the helper, which only the app writes and which the game's own travel overwrites
    first thing (1fd147c), so an index the game wrote for its own travel is never taken out. Left there, it would
    refuse every medallion travel after it (check_pose) and the arrival step could act on it at a later warp."""
    if g.u64(s + HELPER_POS) == SENTINEL and g.u32(s + MEDAL_AT) != 0xFFFFFFFF:
        g.write(s + MEDAL_AT, struct.pack('<i', -1))


def _alloc_page(g):
    """A page of the app's own in the game's process, readable and writable, not executable; or Refused."""
    k = _win32()
    page = k.VirtualAllocEx(g.h, None, PAGE, 0x3000, 0x04)        # MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE
    if not page:
        raise Refused('the game could not be written')
    return page


def _free_page(g, s, page):
    """Gives the page back, unless the screen still aims into it (a put-back that failed: then it stays, 4 KB, and the
    next attempt's _repair finds it by its magic). Never raises: the travel's answer must not turn on it."""
    try:
        if g.u64(s) == page + PAGE_VT:
            return False
        return bool(_win32().VirtualFreeEx(g.h, page, 0, 0x8000))   # MEM_RELEASE
    except Exception:                        # noqa: BLE001
        return False


def _give_back(g, s, page):
    """_free_page on the older versions, where a worker may have loaded the vtable pointer while it was the page's and not yet
    the slot: only once the game has begun new frames without it. Never raises either."""
    try:
        return g.u64(s) != page + PAGE_VT and g.begins(PAIR_FRAMES) and _free_page(g, s, page)
    except Exception:                        # noqa: BLE001
        return False


@contextlib.contextmanager
def _turn():
    """This process's lock and the machine-wide mutex together: what every writer into the game holds. Yields whether
    both were got; if not, someone else is in the middle of a travel and nothing is to be touched."""
    if not LOCK.acquire(blocking=False):
        yield False
        return
    try:
        with _only_one() as got:
            yield got
    finally:
        LOCK.release()


def recover(g=None, pid=None):
    """Put back a setup left behind by an attempt that died (the app killed, a crash). Left as it was the game would
    queue a travel every frame for ever, so this repairs rather than refuses -- but only what it can see is the
    app's own, and only while it holds the same lock and mutex a travel does: an earlier version did neither, and a
    second copy of the app starting up could have taken a live travel's setup out from under it (audit,
    2026-12-02). Returns whether it repaired anything. Called as the app attaches to a game, before anything else."""
    with _turn() as got:
        if not got:
            return False
        own = g is None
        g = g or _open(pid)
        try:
            return bool(_leftovers(g, g.screen()))
        finally:
            if own:
                g.close()


def why_not(pid=None, proc=None, base=None):
    """Why fast travel is not on offer, or None when it is. The status list asks this once a second, lending the
    process livegame holds, and the page shows its action only when it is None -- so anything unexpected must come
    back as a reason and never as None: getting that wrong once offered Travel on an unmeasured build (review,
    2026-12-01)."""
    g = None
    try:
        g = _open(pid, proc, base)
        s = g.screen()
        # (a pair of the app's own: a travel on its way, or one left there because the game had paused; the next takes it out)
        if not (g.l.pair and _page_of(g, g.u64(s))):
            check(g, s)
        return None
    except Refused as e:
        return str(e)
    except Exception as e:                   # noqa: BLE001 (anything at all means the app cannot be sure)
        return 'the game could not be read (%s)' % e
    finally:
        if g is not None:
            g.close()


_K32 = None


def _win32():
    """kernel32 with the real argument and result types of every call made here, on an instance of its own so that no
    other module's use of the same calls changes: without the types ctypes passes a handle as a 32-bit int, which is
    what silently broke the thread priority call (audit, 2026-12-02)."""
    global _K32
    if _K32 is None:
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        H, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32
        for name, args, res in (('CreateMutexW', [ctypes.c_void_p, I, ctypes.c_wchar_p], H),
                                ('WaitForSingleObject', [H, U], U), ('ReleaseMutex', [H], I),
                                ('CloseHandle', [H], I), ('GetCurrentThread', [], H),
                                ('GetThreadPriority', [H], I), ('SetThreadPriority', [H, I], I),
                                ('VirtualAllocEx', [H, ctypes.c_void_p, ctypes.c_size_t, U, U], ctypes.c_void_p),
                                ('VirtualFreeEx', [H, ctypes.c_void_p, ctypes.c_size_t, U], I)):
            f = getattr(k, name)
            f.argtypes, f.restype = args, res
        _K32 = k
    return _K32


@contextlib.contextmanager
def _only_one():
    """A Windows mutex by name, so that the player's own app and a test server cannot set the game's two words up at
    once: the second one's recovery would take the first one's setup out from under it and both would then arm
    (review, 2026-12-01). Yields whether it was got. A mutex that cannot be made is not taken as got: the app then
    cannot know it is alone, so it does nothing."""
    if sys.platform != 'win32':
        yield False
        return
    k = _win32()
    h = k.CreateMutexW(None, 0, MUTEX)
    if not h:
        yield False
        return
    # 0 signalled, 0x80 abandoned by an owner that died: in both the app may go on, and an abandoned one is exactly
    # the case recover() is there for.
    got = k.WaitForSingleObject(h, 0) in (0, 0x80)
    try:
        yield got
    finally:
        if got:
            k.ReleaseMutex(h)
        k.CloseHandle(h)


def go(name, deadline=DEADLINE, pid=None, close_map=None):
    """Make the game travel to `name`. Returns {'ok': bool, 'why': reason code, 'ms': float} and never raises for a
    reason the player should see. One at a time within this process and across them, and never under livegame's
    lock: this writes, and holds one of the game's own vtable pointers while it does. `pid` is the game livegame is
    reading, so that the checks made there and the writes made here are on the same game.

    `close_map` (livedata.map_close_plan) is given when the game's map is open: once the travel has gone through, the
    map is closed the way the game's own Travel closes it (_close_map), and the answer's `map` says how that went."""
    if name not in names():
        return {'ok': False, 'why': 'the game has no such place'}
    if len(name) >= NAME_LIMIT:
        return {'ok': False, 'why': 'that name is too long for the game to be given'}
    # (filled as the attempt goes, as go_medallion's is)
    out = {}
    try:
        with _turn() as got:
            if not got:
                return {'ok': False, 'why': 'a travel is already under way'}
            return _go(name, deadline, pid, close_map, out)
    except Refused as e:
        return {**out, 'ok': False, 'why': str(e)}
    except Exception as e:                   # noqa: BLE001 (the player is told; the game is put back either way)
        return {**out, 'ok': False, 'why': 'the game could not be written', 'detail': str(e)}


def _seen(g, watch):
    """Whether the watched word shows the call: watch = (address, 4 or 8 bytes, value, fire when equal)."""
    at, size, value, equal = watch
    v = int.from_bytes(g.p.read(at, size), 'little')
    return (v == value & ((1 << size * 8) - 1)) == bool(equal)


def _arm_native(g, target, watch, deadline, hit, hold):
    """The arm, the watch and the disarm in armwatch.dll: Python's lock is let go for the length of the call, so no
    thread of the app's can hold the disarm up (docs/RESEARCH.md "The disarm outside Python"). Returns (fired, t_arm,
    t_hit, t_disarm) on time.perf_counter()'s clock, or raises OSError once the DLL has disarmed (or could not)."""
    a = ArmWatch(target_at=g.g(G_TARGET), armed=target, harmless=g.g(RET_SLOT7),
                 watch_at=watch[0], watch_size=watch[1], watch_value=watch[2], fire_when_equal=int(bool(watch[3])),
                 deadline_ms=deadline * 1e3, hold_ms=hold * 1e3)
    if hit is not None:
        a.hit, a.hit_at, a.hit_value = 1, hit[0], hit[1]
    t0 = time.perf_counter()
    r = _armwatch().arm_watch(g.p.h, g.h, ctypes.byref(a))
    if r < 0:
        raise OSError(ARMWATCH_ERRORS.get(r, 'arm_watch answered %d' % r))
    return r == 1, t0, t0 + a.t_fire_ms / 1e3, t0 + a.t_disarm_ms / 1e3


def _arm_python(g, target, watch, deadline, hit, hold):
    """The same in Python, for the made-up games of the checks (spike/test_fasttravel.py and others), which are read
    through their own read() and could not be handed to the DLL. Never used on a real game: under the app's own load
    its disarm was held up past a frame (the reason the DLL exists)."""
    t0, t1, done = time.perf_counter(), 0.0, False
    g.w64(g.g(G_TARGET), target)                   # arm
    try:
        while time.perf_counter() - t0 < deadline:
            if _seen(g, watch):
                done, t1 = True, time.perf_counter()
                if hit is not None:
                    g.w64(hit[0], hit[1])
                if hold:
                    time.sleep(hold)
                break
    finally:
        g.w64(g.g(G_TARGET), g.g(RET_SLOT7))       # disarm, whatever happened in there
    return done, t0, t1, time.perf_counter()


def _armed(g, s, target, arg, prepare, watch, deadline, hit=None, hold=0.0, after=None, page=None, slot27=POSE_FN):
    """The arm, the watch and the disarm: the shipped travel and the research canary (spike/travel_probe.py, measured
    under a server's load by spike/travel_load.py) both go through this, so what was measured is what ships. An audit
    found the two had drifted apart -- the numbers quoted for the travel had come from the probe's own loop, with a
    different unwind (2026-12-02).

    On a real game the three steps are one call into armwatch.dll (_arm_native): done in Python, the disarm waited
    for Python's lock whenever another thread of the app held it in a long C call, 47 and 68 ms twice in 600 arms
    while the app was finding its way into the game, and the game was asked twice (2026-12-07).

    target   the code pointer the stub calls: main+0x1fd1700 for a travel, the canary's store for a measurement.
    arg      its second argument.
    prepare  writes the caller's own inputs, once the copy is in and the stub lands harmlessly on the bare `ret`
             (the travel: its name and the sentinel; the canary: its two words cleared).
    watch    (address, 4 or 8, value, fire when equal): the word whose change shows the call went through.
    hit      (address, value) written between seeing the call and disarming, then `hold` seconds waited. Only the
             canary uses them, to point its argument at a second word (and its control, to stay armed after that);
             that makes its window strictly longer than the travel's, so a canary that never fires twice is the
             conservative case for the travel.
    after    the caller's own put-back, given whether it fired, run once the unwind is done.
    page     a page of the app's own (_alloc_page) to hold the copy instead of the name buffer: a medallion's travel,
             whose thunk branches through slot 27 (THUNK_SLOT), which the copy then holds as POSE_FN. The caller frees
             it (_free_page) once this has returned or raised: the unwind has waited out the settle by then.
    slot27   what slot 27 of that copy holds: the medallion's call, or the canary's store (spike/travel_probe.py).
    Returns (fired, t_arm, t_hit, t_disarm) from time.perf_counter().
    """
    if g.l.pair:
        raise Refused(ANOTHER_WAY)                # (its own menus write the two words, and 1.4.3's places are not its: _paired)
    span = 0x10 + (SLOTS + 2) * 8                 # the two words before the vtable, its 19 slots and the 2 after
    # The copy is the screen's own vtable with slot 7 alone changed, read from the game with the two words before it
    # (offset-to-top and typeinfo, both zero in this build) and the two zero words after its last slot, so that
    # everything the gate reads of the real one reads the same in the copy.
    copy = bytearray(g.p.read(g.g(REAL_VT) - 0x10, span))
    copy[0x10 + 7 * 8:0x10 + 8 * 8] = struct.pack('<Q', g.g(STUB))
    if page is None:
        at, vptr, tail = s + COPY, s + VPTR, g.p.read(s + COPY, span)
    else:
        # (in the page: the magic, the copy, zeros up to slot 27, then slot 27; nothing of the game's is overwritten)
        copy = PAGE_MAGIC + copy + bytes((THUNK_SLOT - SLOTS - 2) * 8) + struct.pack('<Q', g.g(slot27))
        at, vptr, tail = page, page + PAGE_VT, None
    done, t0, t1, t2 = False, 0.0, 0.0, 0.0
    try:
        g.write(at, bytes(copy))
        g.w64(g.g(G_ARG), arg)
        g.w64(g.g(G_TARGET), g.g(RET_SLOT7))      # the stub lands on the bare ret: harmless
        g.w64(s, vptr)                             # the copy is in; every frame calls that ret and nothing happens
        prepare()
        with tight():
            done, t0, t1, t2 = (_arm_native if g.native else _arm_python)(g, target, watch, deadline, hit, hold)
    finally:
        fired = lambda: _seen(g, watch)            # noqa: E731
        # One more look before anything is put back: the call can land while the disarm is on its way. A read that
        # fails here must not stop the unwind, which is what keeps the game from being left swapped.
        try:
            if not done and fired():
                done, t1 = True, time.perf_counter()
        except Exception:                          # noqa: BLE001
            pass
        try:
            _unwind(g, s)
        finally:
            # And once more after it: the settle waited out, no call can still be on its way, so this answer is
            # final, and the caller's put-back cannot undo a call that landed during the unwind (review, 2026-12-07).
            try:
                if not done and fired():
                    done, t1 = True, time.perf_counter()
            except Exception:                      # noqa: BLE001
                pass
            try:
                if after is not None:
                    after(done)
            finally:
                if tail is not None:
                    g.write(s + COPY, tail)
    return done, t0, t1, t2


def _paired(g, s, page, target, arg, prepare, deadline, pose=((0.0,) * 3,) * 2, obj=None):
    """One call made by the game through the two functions in a row (FIRST_WORDS, SECOND_WORDS): what _armed is on 1.4.3, for
    the versions whose own menus write the stub's two words. The shipped travel and the research canary
    (spike/travel_pair.py) both go through this, so what is measured is what ships.

    Everything the game will read is written into the app's page first and read back. Then the screen's vtable pointer
    goes to the copy there: from the next frame on the first function runs, finds its word 0 and returns, which is as
    harmless as the bare `ret` it stands for. Then the caller's own words, and the trigger last, in one aligned 8-byte
    write. The game's next frame makes the call and puts the trigger back to 0 itself as the call returns, so that there is one
    call however long this thread is held up: 1.4.3's stub calls again every frame until the app disarms it, which is why
    that way needs armwatch.dll. If the app dies here the game has one travel at the most, and goes on.

    target   the function called with x0 = the screen (obj, where the canary gives another) and x1 = arg: the travel by a
             name, or the thunk that goes on to the travel by a position with x2 = arg + ROT_GAP.
    prepare  writes the caller's own words into the screen: the name, or the thunk's guard and the medallion's index.
    pose     a medallion's position and rotation, for the page (PAIR_POS).
    Returns (whether the game took the trigger, whether the helper shows a travel -- None: _unpair --, milliseconds until the
    first was seen). The page is still the game's to read then: the caller gives it back (_give_back).
    """
    lay, q = g.l, lambda *v: struct.pack('<%dQ' % len(v), *v)
    # The copy is the screen's own vtable with slot 7 changed, read from the game with the two words before it and the two
    # zero words after its last slot (as in _armed), and the two slots further on that the second function and the thunk take.
    copy = bytearray(g.p.read(g.g(lay.vtable) - 0x10, 0x10 + (SLOTS + 2) * 8)) + bytes((CALL_SLOT + 1 - SLOTS - 2) * 8)
    for slot, fn in ((7, lay.first), (PAIR_POSE_SLOT, lay.by_pose), (CALL_SLOT, target)):
        copy[0x10 + slot * 8:0x18 + slot * 8] = q(g.g(fn))
    block = bytearray(PAIR_KEPT + 0x10 + NAME_LIMIT)
    for at, part in ((0, PAIR_MAGIC), (PAGE_VT - 0x10, copy),
                     (PAIR_OBJECT, q(page + PAIR_OBJECT_VT, obj or s, arg)),
                     (PAIR_OBJECT_VT + FIRST_CALLS * 8, q(g.g(lay.second))),
                     (PAIR_POS, struct.pack('<3f', *pose[0])), (PAIR_POS + ROT_GAP, struct.pack('<3f', *pose[1])),
                     (PAIR_KEPT, g.p.read(s + HELPER_POS, 8) + g.p.read(s + MEDAL_AT, 4) + bytes(4) + g.p.read(s + NAME_AT, NAME_LIMIT))):
        block[at:at + len(part)] = part
    g.write(page, bytes(block))
    if g.p.read(page, len(block)) != bytes(block):
        raise OSError('the page the app wrote does not read back')
    taken, ms = False, None
    try:
        g.w64(s, page + PAGE_VT)
        g.w64(s + HELPER_POS, SENTINEL)            # (before the caller's words: _unpair puts those back while it is there)
        prepare()
        t0 = time.perf_counter()
        g.w64(s + TRIGGER, page + PAIR_OBJECT)     # armed
        while not taken and time.perf_counter() - t0 < deadline:
            time.sleep(PAIR_STEP)
            taken = g.u64(s + TRIGGER) == 0
        ms = (time.perf_counter() - t0) * 1e3
    finally:
        fired = _unpair(g, s, page, taken)
    return taken, fired, ms


def _unpair(g, s, page, taken=False):
    """Takes a pair out of the screen again, after a travel or where an attempt that died left it, and says whether the helper shows
    that the game travelled. `taken`: the game has put the trigger back to 0 itself, which it does once the call has returned, so
    nothing of the pair is under way.

    Else the trigger is put to 0 here, and with it 0 the pair does nothing for as long as it stays: so whenever something is not
    certain it is left in the game, for the next look to take out (_leftovers). A frame that had read the trigger before may be
    between the two functions, whose second reads the screen's vtable pointer once more: with the screen's own vtable back by then
    it would branch through slot 28 of a vtable of 19. So nothing more is taken back until the game has begun new frames
    (Game.begins). Where it does not, the pair stays, and the answer is True where the helper shows the travel already, else None:
    a call held up just there may still be made as the game goes on, so the page is marked, and the next travel asked for is not
    a second one (TRAVELLED). The medallion's index alone comes out all the same: no call reads it, only the step after an
    arrival does, and a travel by the game's own map before that next look would move that medallion to where it ends
    (review, 2026-12-24).

    The vtable pointer goes back last, after everything else is as it was: by it alone a pair is known for the app's, and what
    the screen held before is in its page. Where it is no longer the page's, the game has made its screens anew and what stands
    here now is none of the app's: nothing is written, and the answer is that Link did not travel.

    With a travel made, the name and the index stay as the game has them, as after a travel of its own: it blanks the name as
    Link arrives (1.2.1) or leaves it there (1.0.0), and its arrival step takes the index out."""
    if g.u64(s) != page + PAGE_VT:
        return False
    if not taken:
        if g.u64(s + TRIGGER):
            g.w64(s + TRIGGER, 0)
        # (a look at whether it draws at all comes first, so that the player need not wait for the answer that it has paused)
        gone_on = g.drawing() and g.begins(PAIR_FRAMES)
        if g.u64(s) != page + PAGE_VT:
            return False
        if not gone_on:
            if g.u64(s + HELPER_POS) != SENTINEL:
                return True
            g.write(s + MEDAL_AT, g.p.read(page + PAIR_KEPT + 8, 4))
            g.w64(page + PAIR_UNSURE, 1)
            return None
    fired = g.u64(s + HELPER_POS) != SENTINEL
    if not fired:
        kept = g.p.read(page + PAIR_KEPT, 0x10 + NAME_LIMIT)
        g.write(s + NAME_AT, kept[0x10:])
        g.write(s + MEDAL_AT, kept[8:12])
        g.write(s + HELPER_POS, kept[:8])
    if g.u64(s + PAIR_GUARD):
        g.w64(s + PAIR_GUARD, 0)
    g.w64(s, g.g(g.l.vtable))
    return fired


def _go_paired(g, s, deadline, close_map, out, name=None, medal=None):
    """A travel on the older versions, the checks made: to a place by its name, or to a medallion (index, position, rotation)."""
    g.h = g.h or ls.open_writer(g.pid, g.p)
    seq = g.u64(g.u64(g.g(g.l.seq)))
    page = _alloc_page(g)
    try:
        if medal is None:
            _, fired, ms = _paired(g, s, page, g.l.by_name, s + 0x40, lambda: g.write(s + NAME_AT, name.encode('ascii') + bytes(1)), deadline)
        else:
            def prepare():
                g.w64(s + PAIR_GUARD, 1)
                g.write(s + MEDAL_AT, struct.pack('<i', medal[0]))      # as the game's handler does, just before its call
            _, fired, ms = _paired(g, s, page, g.l.thunk, page + PAIR_POS, prepare, deadline, pose=medal[1:])
        if fired is None:
            # (it drew when it was asked, and has paused since: the caller waits for it and asks again, as when it had paused before)
            raise Refused('the game is paused because its window is not in front')
        return _told(g, out, seq, fired, ms, close_map)
    finally:
        out['page'] = 'freed' if _give_back(g, s, page) else 'kept'


def _told(g, out, seq, fired, ms, close_map):
    """What a travel asked for is answered with: whether the game took it, how closing the open map went (_close_map), and the
    sequence manager's state word. That one is read for the report only: a read that fails now must not turn a travel that
    went into "could not be written" (review, 2026-12-07)."""
    if not fired:
        out.update({'ok': False, 'why': 'the game did not take it', 'state': g.u32(seq + 0xA8)})
        return out
    out.update({'ok': True, 'why': '', 'ms': ms})
    if close_map is not None:
        out['map'] = _close_map(g, close_map)
    try:
        out['state'] = g.u32(seq + 0xA8)
    except Exception:                        # noqa: BLE001
        out['state'] = None
    return out


def _ready(g, s):
    """What both travels begin with, or Refused: what an attempt that died left behind taken out, before the gate reads it, and
    the gate. Nothing can be called into a game that is not drawing, and this recomp pauses when its window is not in front (its
    assume_focus setting). The caller hands it the front (bring_forward) and waits for it to draw (livedata._wait_for_game);
    this only refuses."""
    left = _leftovers(g, s)
    if left == TRAVELLED:
        raise Refused('Link has travelled since')
    if left is None or not g.drawing():
        raise Refused('the game is paused because its window is not in front')
    check(g, s)


def _go(name, deadline, pid=None, close_map=None, out=None):
    out = {} if out is None else out
    g = _open(pid)
    try:
        s = g.screen()
        _ready(g, s)
        if g.l.pair:
            return _go_paired(g, s, deadline, close_map, out, name=name)
        g.h = g.h or ls.open_writer(g.pid, g.p)
        seq = g.u64(g.u64(g.g(SEQ_MGR)))
        head = g.p.read(s + HELPER_POS, 8)
        old_name = g.p.read(s + NAME_AT, NAME_LIMIT)

        def prepare():
            g.write(s + NAME_AT, name.encode('ascii') + bytes(1))
            g.w64(s + HELPER_POS, SENTINEL)        # 1fd147c overwrites it the moment the call goes through

        def after(fired):
            if not fired:
                g.write(s + HELPER_POS, head)      # nothing wrote there, so the sentinel comes out again
            g.write(s + NAME_AT, old_name)

        fired, t0, t1, _ = _armed(g, s, g.g(TRAVEL_FN), s + 0x40, prepare,
                                  (s + HELPER_POS, 8, SENTINEL, False), deadline, after=after)
        return _told(g, out, seq, fired, (t1 - t0) * 1e3, close_map)
    finally:
        g.close()


def pose_ok(pos, rot):
    """Whether a position and a rotation may be sent: three finite numbers each, within POSE_LIMIT."""
    try:
        return (len(pos) == 3 and len(rot) == 3
                and all(math.isfinite(c) and abs(c) < POSE_LIMIT[0] for c in pos)
                and all(math.isfinite(c) and abs(c) < POSE_LIMIT[1] for c in rot))
    except TypeError:
        return False


def go_medallion(index, pos, rot, deadline=DEADLINE, pid=None, close_map=None):
    """Make the game travel to its Travel Medallion `index` (0 to 2), as its map's Travel on the medallion does
    (main+0x215bb4c): main+0x1fd1470(helper, &pos, &rot) with the medallion's own Pos and Rot from the game's data
    (MapData.IconData, savefields.MEDALLIONS and MEDALLION_ROT, read by the caller), and its index in the helper's
    +0x150 for the arrival's step. Reached through THUNK, the copy of the vtable in a page of the app's own. Answers as
    go() does."""
    if index not in (0, 1, 2) or not pose_ok(pos, rot):
        return {'ok': False, 'why': 'the game has no such place'}
    # (filled as the attempt goes, so that a failure's answer still says whether the page was freed: the report's)
    out = {}
    try:
        with _turn() as got:
            if not got:
                return {'ok': False, 'why': 'a travel is already under way'}
            return _go_medallion(index, [float(c) for c in pos], [float(c) for c in rot], deadline, pid, close_map, out)
    except Refused as e:
        return {**out, 'ok': False, 'why': str(e)}
    except Exception as e:                   # noqa: BLE001 (the player is told; the game is put back either way)
        return {**out, 'ok': False, 'why': 'the game could not be written', 'detail': str(e)}


def check_pose(g, s):
    """What a medallion's travel needs on top of check(): the game's own code it goes through as measured, and no
    medallion travel of the game's own under way (its index still in the helper)."""
    for at, words in ((g.l.thunk, g.l.thunk_words), (g.l.by_pose, POSE_WORDS)):
        if g.p.read(g.g(at), len(words)) != words:
            raise Refused('the game code the app uses is not the measured one')
    if g.u32(s + MEDAL_AT) != 0xFFFFFFFF:
        raise Refused('Link is already travelling')


def _go_medallion(index, pos, rot, deadline, pid=None, close_map=None, out=None):
    out = {} if out is None else out
    g = _open(pid)
    page = None
    try:
        s = g.screen()
        _ready(g, s)
        check_pose(g, s)
        if g.l.pair:
            return _go_paired(g, s, deadline, close_map, out, medal=(index, pos, rot))
        g.h = g.h or ls.open_writer(g.pid, g.p)
        seq = g.u64(g.u64(g.g(SEQ_MGR)))
        head = g.p.read(s + HELPER_POS, 8)
        guard = g.p.read(s + THUNK_GUARD, 8)
        medal = g.p.read(s + MEDAL_AT, 4)
        page = _alloc_page(g)

        def prepare():
            g.write(page + PAGE_POS, struct.pack('<3f', *pos))
            g.write(page + PAGE_POS + ROT_GAP, struct.pack('<3f', *rot))
            g.w64(s + THUNK_GUARD, 1)              # the thunk's test: any word but 0 (the name buffer's, put back)
            # The index as the game's handler writes it, just before its call; put back below if the call never came.
            g.write(s + MEDAL_AT, struct.pack('<i', index))
            g.w64(s + HELPER_POS, SENTINEL)        # 1fd147c overwrites it the moment the call goes through

        def after(fired):
            if not fired:
                # (the index first: while the sentinel is still in, a put-back that fails between the two leaves an
                # index _leftovers can tell as the app's)
                g.write(s + MEDAL_AT, medal)
                g.write(s + HELPER_POS, head)
            g.write(s + THUNK_GUARD, guard)

        fired, t0, t1, _ = _armed(g, s, g.g(THUNK), page + PAGE_POS, prepare,
                                  (s + HELPER_POS, 8, SENTINEL, False), deadline, after=after, page=page)
        return _told(g, out, seq, fired, (t1 - t0) * 1e3, close_map)
    finally:
        try:
            # (for the report: a page kept stays in the game, 4 KB, until the next attempt's _repair finds it)
            if page is not None:
                out['page'] = 'freed' if _free_page(g, s, page) else 'kept'
        finally:
            g.close()


def _close_map(g, plan):
    """Closes the game's open map after a travel has gone through, as the game's own Travel does: it sets
    MapData.IsWarpRequested, and the map's own graph (Sequence/Map.module.ainb) sees it on its next frame, closes the
    menu and clears the flag. What the game writes is the field's first byte alone, 1, with the byte after it left at
    0 -- a recording of the game's own Travel saw 1/0 and then 0/0 a frame later, never 1/1 -- and the map closed the
    same way when the app did that (2026-12-07); both bytes set, with no travel first, did not close it (2026-12-02).
    Written only into the state it was planned for, read again first: the map tab's screens open, every other tab's
    closed, both flags 0/0. The game normally clears the flag 16 ms later; one still set after MAP_CLEAR is put back.
    It is written once the travel's setup has been put back, about 0.1 s (SETTLE) after the game took the call, where
    the game's own Travel sets it within a millisecond; the watched run wrote it so, and the map closed 71 ms after
    the write and Link arrived.

    plan: {'flag', 'dialog'}: the two flags' addresses (MapData.IsWarpRequested, IsOpenMessageDialog); 'open' and
    'shut': screen objects that must be in state 2 and 0; 'state': the screen's state byte's offset.
    Returns how it went: 'closed' (the flag taken and the map's screens leaving state 2), or why not, which the
    report keeps. The byte at +0xcae of the map's own object, which the game's Travel also clears (it stops the map's
    cursor while the screen closes), is not written: the map closed without it and the game took input after
    (2026-12-07)."""
    def state(obj):
        return g.p.read(obj + plan['state'], 1)[0]
    try:
        if any(state(o) != 2 for o in plan['open']) or any(state(o) != 0 for o in plan['shut']):
            return 'the map was no longer open on its own'
        flag, dialog = g.p.read(plan['flag'], 2), g.p.read(plan['dialog'], 2)
        if flag is None or dialog is None:
            return 'the map flags could not be read'
        if flag != bytes(2) or dialog != bytes(2):
            return 'a map flag was already set'
    except Exception as e:                   # noqa: BLE001 (the travel went; the report says why the map stayed)
        return 'the map could not be read: %s' % e
    try:
        g.write(plan['flag'], b'\x01')
    except Exception as e:                   # noqa: BLE001
        return 'the flag could not be written: %s' % e
    # Then the game's own steps, as recorded: the flag cleared a frame later, the map's screens leaving state 2 some
    # 40 ms after that. Nothing here may raise: the travel has gone, and the answer must say so.
    try:
        t0, taken = time.perf_counter(), False
        while time.perf_counter() - t0 < MAP_CLEAR:
            taken = taken or g.p.read(plan['flag'], 1) == b'\0'
            if taken and any(state(o) != 2 for o in plan['open']):
                return 'closed'
            time.sleep(0.001)
        if taken:
            return 'the game took the flag but the map stayed open'
        if g.p.read(plan['flag'], 1) == b'\x01':
            g.write(plan['flag'], b'\0')
            return 'the game did not take the flag; put back'
        return 'the flag could not be read again; it may still be set'
    except Exception as e:                   # noqa: BLE001
        return 'the map could not be watched closing, and the flag may still be set: %s' % e


def bring_forward(pid):
    """Hands the front to the game's own window when the player has just pressed Travel in the app and the game is
    paused behind it (the recomp's assume_focus = 0), so that the travel goes at once instead of waiting for a click
    on the game (the player asked, 2026-12-07). Returns what happened, for the report: 'brought forward', or why not.

    Only one call, and only when this process owns the window in front -- the app's own window, which the player has
    just clicked: that is when Windows lets a program move the front, and nothing here gets round the rule (no
    AttachThreadInput, no synthesized Alt press, whose lost release would leave the game seeing Alt held). Measured
    that way (spike/bringforward.py, a window of its own whose button did this, 2026-12-07): the game in front and
    drawing 5 ms after the call, and taking the player's own keys normally. The first try (2026-12-01) called it from
    a script in the background, where Windows does not allow it, after another script's runaway key presses, and the
    game was found deaf to input (docs/RESEARCH.md "Withdrawn: the app must not bring the game forward"). In a
    browser the window in front is the browser's, not this process's, so nothing is done there and the player is
    asked to click the game as before."""
    if sys.platform != 'win32':
        return 'not on Windows'
    try:
        user32 = ctypes.windll.user32
        if _front_pid() != os.getpid():
            return 'the app was not the window in front'
        hwnd = _window(pid)
        if not hwnd:
            return 'the game has no window'
        user32.SetForegroundWindow.argtypes = [wt.HWND]
        return 'brought forward' if user32.SetForegroundWindow(hwnd) else 'Windows refused it'
    except Exception as e:                   # noqa: BLE001 (the player is asked to click the game instead)
        return 'failed: %s' % e


def _front_pid():
    """The process that owns the window in front."""
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wt.HWND
    owner = wt.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(owner))
    return owner.value


def _window(pid):
    """The game's own top-level window: the first visible one of that process with neither parent nor owner."""
    user32, found = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd) and not user32.GetParent(hwnd) \
                and not user32.GetWindow(hwnd, 4):           # GW_OWNER
            found.append(hwnd)
        return not found
    user32.EnumWindows(each, 0)
    return found[0] if found else None


def report(pid=None):
    """What a report carries about fast travel (gamereport.game_report): whether it is on offer in the game pid names
    (else the first that runs, _open), why not, and every attempt the app has made in this run, which is what a problem has
    to be findable from."""
    out = {'why_not': why_not(pid), 'names': len(names() or ()), 'attempts': []}
    try:
        import health
        out['attempts'] = list(health._HEALTH.get('travel') or ())
    except Exception:                        # noqa: BLE001 (a report must never be the thing that fails)
        pass
    g = None
    try:
        g = _open(pid)
        out['measured_build'] = True
        # (which of the two ways, by where its two words are: the travel screen's trigger and the thunk's guard, or the stub's)
        out['way'] = "the travel screen's" if g.l.pair else "the menu library's"
        s = g.screen() if g.l.pair else 0
        out['globals'] = [g.u64(s + TRIGGER), g.u64(s + PAIR_GUARD)] if s else [g.u64(g.g(G_TARGET)), g.u64(g.g(G_ARG))]
    except Exception as e:                   # noqa: BLE001
        out['measured_build'] = False
        out['globals_why'] = str(e)
    finally:
        if g is not None:
            g.close()
    # (the functions a program was found to lack, whichever program was asked in this run: _lacks)
    out['lacks'] = {os.path.basename(key[0]): lacks for key, lacks in _LACKS.items() if lacks}
    return out
