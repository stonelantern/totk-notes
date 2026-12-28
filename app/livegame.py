"""Link's live position and what goes with it, read from the running game (class Live: attaching, the
layouts of the known builds and of worked-out ones, the riding and travel words, the camera, the map's name, the
horse, the dragons), and the one Live and its lock that every reading shares."""
import json
import math
import os
import struct
import threading
import time
import totkfmt as t        # noqa: E402
import builds                   # noqa: E402
import save as S           # noqa: E402
import loadingfade                  # noqa: E402
import places                       # noqa: E402
import frametime                    # noqa: E402
import areagrid                     # noqa: E402
import autolayout                   # noqa: E402
import appstate  # noqa: E402
import gameassets  # noqa: E402
import health  # noqa: E402
import livedata  # noqa: E402
import savefields  # noqa: E402


# ---- live position

class Live:
    """Follows Link's position in totk.exe through pointer chains from the game's globals (spike/memprobe_cli.py finds them).
    Reattaches when the game restarts; reports nothing unless two chains agree.

    The globals' addresses below are offsets into the game's main program as built from TotK 1.4.x
    (build id 277178b7). On attaching, gamecode.locate finds each one again in the running game's own code, so that a
    recomp built from another game version (where they sit elsewhere) works too; the structures' field offsets are
    taken to be unchanged, and the agreement checks catch a version where they are not."""

    AGREE = 2.0          # world units
    # A layout the app worked out by itself (autolayout.py) sets this in its profile: Link's position is then his
    # transform's, given only while a copy of it in another object agrees (see position()).
    ANCHOR = False
    AUTO_RETRY = 10.0    # seconds between searches for a layout while Link has not been found
    AUTO_REFRESH = 45.0  # ... and while only the rest is missing (the dragons, the map's name)
    AUTO_MOVED = 5.0     # units Link must go, his copies with him, for a layout found by itself to count as confirmed
    AUTO_JUMP = 30.0     # ... on foot: this far between two readings he was moved by the game (a save loading, a travel)
    AUTO_SHRINE_WAIT = 4.0   # seconds in a shrine before the places of its name are checked (_auto_shrine)
    AUTO_NO_MAP = 6      # searches with a save loaded that did not find Link, before the map's name or the camera alone is enough

    CHAINS = [(0x3AD9308, [0x58]), (0x3A75A40, [0x42C]), (0x3AD99B8, [0x4E4])]
    POS_MATRIX = []      # (global, offset) of 3x4 transforms whose translation is Link's position, beside the chains
    # The copy of Link's position beside the map's name (0xC8 after it in 1.0.0, 1.2.1 and 1.4.3), on a build where
    # the position is not told by it already. On a fast travel the game writes where he is going there as the loading
    # screen begins, 3.4 to 4.0 s before it moves Link himself (his transform, and the first chain), which happens
    # 0.17 s before he forms (measured on the running main recomp, 2026-11-13, each source read every 2 ms). On
    # 1.4.3 that copy and the third chain outvote the first, so the position the app gives jumps at the loading
    # screen's start, and the page's fast travel is timed from that jump (web/travel.js TRAVEL). Where his transform has
    # a vote (a measured row's POS_MATRIX) or is the position (a worked-out layout), it and the first chain won for
    # those seconds, and the map's fade and the icon's warp came that much late (the user's report of 2026-11-13: in
    # step on the main recomp and UltraTears, late on the others). position() gives this copy while it is somewhere
    # else than the rest (_ahead). None here: on 1.4.3 the vote does it.
    AHEAD = None
    AHEAD_FAR = 60.0     # units apart for it to be a travel under way (the page's own measure of a jump)
    AHEAD_FOR = 90.0     # seconds it may stay apart: longer than a loading screen, and it is not what it was taken for
    # Link's transform, a row-major 3x4 matrix (rotation | translation), from two of the chains' common object.
    MATRIX = [(0x3AD92B8, 0xB40), (0x3ADA4E0, 0xB78)]
    # A point 12 bytes after Link's position in this chain's object, a few units behind and above him: taken to be
    # the camera, so the camera looks along camera -> Link.
    CAMERA = (0x3A757F0, 0x2C8 + 0xC)
    # The same object holds the camera's own basis: its forward vector (a unit vector in 3D, pointing at Link) is 0x60
    # before the camera's position, with its right and up vectors after it (found 2026-11-14 by looking for unit vectors
    # in the object that line up with camera -> Link: 29 unit vectors in 0x1000 bytes, and this one at +0x274 matches
    # to 0.0001 horizontally; the object also keeps the previous frame's, negated, at +0x264). It is the game's own
    # value where the line camera -> Link is only where the camera is taken to look. Where it was found in one build,
    # it is trusted only after it has agreed with that line (CAMERA_AGREE of the horizontal cosine or more) in
    # CAMERA_NEEDED readings, so a build whose object differs keeps the line.
    CAMERA_FORWARD_BEFORE = 0x60
    CAMERA_AGREE, CAMERA_NEEDED = 0.98, 30
    # A word of the object holding Link's transform (the first of MATRIX) that is 1 while Link warps: from the moment
    # Travel is confirmed while he dissolves (about 6 seconds), 0 on the loading screen, and 1 again while he forms
    # at the place he travelled to (about 5 seconds); 0 otherwise (walking, gliding, menus). Found by comparing the
    # object before, during and after fast travel (spike: snapshots of the chains' objects).
    WARP = (0x3AD92B8, 0x2EE4)
    # Words of that same object that are 1 while Link is on a horse, from the moment he mounts to the moment he gets
    # (or jumps) off, and 0 otherwise. Found by comparing it on foot and mounted (twice each), then logging it as he
    # mounted, rode and jumped off at a run. Both are taken, so a word used for something else as well is not enough.
    RIDING = (0x3AD92B8, (0xF10, 0x28CC))
    # What those words are (2026-11-12, from a recording of SkyboundTOTK, where the second riding word and the warp word
    # stayed 0 through a ride and a travel): the first riding word is a flag (1), but the second riding word and the
    # warp word are the upper halves of two pointers, each 4 bytes before its word, which the game sets while Link
    # rides (to what he rides) and while it has taken him out of the player's hands. So they held 1 in the recomp
    # they were found in (its heap is at 0x1........), 16 in UltraTears and Weeping of the Empire (0x10........), and 0
    # in SkyboundTOTK, whose pointers are 32 bits wide (the pointer was in the 4 bytes before); a recomp whose heap
    # lands at 0x2........ would have held 2, which the app took for unreadable. They are read as the pointers they
    # are (_pointer_set): set or not, wherever a port keeps its memory. The offsets stay those of the words.
    # The map Link is on, as the save's current-map field (progress.sav, hash 0x1D6189DA) names it: 'MainField' outside,
    # 'Dungeon029' inside Ishodag Shrine, and so on. Inside a shrine Link's position is in the shrine's own space, so
    # this tells which shrine he is in, also when the app starts with him already inside. Found by searching memory
    # for the names with Link inside Ishodag Shrine and outside it: FIELD holds 'MainField' outside and is empty in a
    # shrine; the copies in SHRINE keep the name of the shrine last entered, inside it and after (two that agree are
    # taken).
    FIELD = (0x3A75A40, 0x364)
    # The quest Link tracks (picked in the Adventure Log): the murmur3 hash of its name, 0 for none, as the save's
    # TRACKED_QUEST, live. Found by tracking another quest in the game and seeing which words of memory changed to
    # its hash, then a chain from the globals to them.
    TRACKED = (0x3AD66B0, [0x758, 0x1148C])
    # Where Link's horse is, as the save's horse position (progress.sav Vector3 0x3E8BF898) has it, live: while he
    # rides it follows him (a second behind), and it stays where he gets off. Found by following the horse's copies in
    # memory (it stayed where Link dismounted while Link's own moved on) to a chain from the globals, then logging it
    # as he rode and dismounted.
    HORSE = (0x3AD66B0, [0x398, 0x5A4])
    # The horse itself, every frame: each horse in the world has a position calculator (an object whose first word
    # is this type's vtable, main + HORSE_CALC, and whose second points to its parameter file's name,
    # 'Component/ActorPositionCalculatorParam/GameRomHorseEpona...' and so on), with the horse's position at +0x44.
    # Link's horse is the one where the record above is (that record lags it by a second or more); its saddle's,
    # reins' and mane's calculators follow it and are left out. Found by searching memory for the horse's position,
    # keeping the copies that moved with it when it ran off, and reading what holds them. No pointer chain from the
    # globals reaches them (four levels searched), so the objects are found by scanning memory for the vtable, a few
    # seconds in the background, again whenever the one found stops being the horse.
    HORSE_CALC, HORSE_CALC_POS = 0x366C358, 0x44
    # Which of Link's horses is out of the stables, live: the save's Int 0x8843D8D7 (-1 for none; 0 the first horse
    # registered, and so on), kept twice side by side as the game keeps its values. Found by noting every -1 in the game
    # data manager's blocks with every horse boarded, then which of them turned to Epona's number (1) as she was
    # taken out; the manager's table of Int names gives 0x8843D8D7 the place they are in.
    HORSE_OUT = (0x3AD66B0, [0x18, 0xF8F34])
    HORSE_CALC_NAME = b'ActorPositionCalculatorParam/GameRomHorse'
    SHRINE = [(0x3A4FC48, 0x14C), (0x3A80678, 0x35C), (0x3ADA120, 0x36C)]

    def __init__(self):
        self.proc = None
        self.pid = None
        self.folder = None   # the attached game's folder (its program's), when it holds game files (totkfmt.GAMES)
        self.base = None     # where the main program sits in the game's memory
        self.where = {}      # global offset (as above) -> its offset in the running game's build
        self.prof = {}       # the layout constants of a known build (builds.py) that differ from the class's; {} otherwise
        self.build = None    # the known build's name (builds.py), if it is one
        self.missing = {}    # status row -> why that feature is not available in the known build (builds.py)
        self.found = None    # 'same' (the build above), 'moved' (found in another build's code) or 'missing'
        # How the globals were found in this run's code, for the status list (live_health): 'code' whether the game's
        # code could be read at all, 'total' the globals looked for, 'signed' those that have a signature (four of
        # the ten have none: they are reached only as members of bigger objects), 'direct' those a signature found,
        # 'guessed' those only estimated from a neighbour (gamecode.locate).
        self.sig = {'code': False, 'total': 0, 'signed': 0, 'direct': 0, 'guessed': 0}
        self.checked = 0.0
        # The game's program runs but its main module was not found in its memory (a recomp that keeps the game's memory
        # elsewhere, as SkyboundTOTK does, 2026-11-12): the panel says so rather than that no game runs.
        # (the pid, when it was first found unreadable); said to the panel only after BLOCKED_AFTER seconds, since a game
        # that is still starting has no memory to read yet.
        self.blocked = None
        # A build with no row in builds.py that is not 1.4.3 either: its layout is worked out from the running game
        # (autolayout.py). {'state': 'looking' (nothing of Link yet), 'found' (not confirmed: Link has not moved),
        # 'confirmed' (he moved and his copies with him) or 'kept' (confirmed in an earlier run of this build),
        # 'build': its build id, 'layout': what autolayout.discover returned, ...}; None for a build that needs none.
        self.auto = None
        self.denied = False   # the game's program runs but Windows did not let the app open it (another user or administrator)
        self.seen = None     # when a position was last read in this run of the game
        self.horse_calc = {'pid': None, 'objs': [], 'addr': None, 'scanned': 0.0, 'busy': False, 'lost': 0.0,
                           'hint': [], 'vt': None, 'vt_tried': 0.0}
        self.gd, self.gd_made = None, 0.0     # gamedata.GameData of this run of the game, and when it was made
        self.gd_world = False                 # ... and whether a save was loaded then (_gamedata)
        self.ahead_since = None    # when the copy beside the map's name (AHEAD) went somewhere else than Link's position
        self.cam_agreed = 0        # readings in which the camera's own forward vector agreed with camera -> Link
        self.cam_trusted = False   # ... and whether it has agreed often enough to be used (CAMERA_NEEDED)
        self.loading = None        # loadingfade.Screen: the fast travel's loading screen, by its own frame counters
        self.places = None         # places.Places: the places Link is in, from the game's own location manager
        self.areagrid = None       # areagrid.AreaGrid: the game's map area at Link's position, from its own area grid
        self.frametime = None      # frametime.FrameTime: the game's frame length, for the stamina wheel's red stretch and the marks' settling
        self.stamina_hist = []     # the stamina's last readings, (time read, stamina, extra stamina): Live.stamina

    def _k(self, name):
        """A layout constant of this build: the known build's (builds.py), else the class's (TotK 1.4.3's)."""
        return self.prof[name] if name in self.prof else getattr(self, name)

    def _global(self, off):
        if self.prof and off not in self.where:
            return None         # a known build: only the globals found for it are read, never a 1.4.3 address
        a = self.proc.u64(self.base + self.where.get(off, off))
        return a or None

    def _matrix_pos(self, off, rel):
        """The translation of the 3x4 transform at a global's object + rel (the position the chains give as a triple)."""
        base = self._global(off)
        b = self.proc.read(base + rel, 48) if base else None
        if not b:
            return None
        r = struct.unpack('<12f', b)
        return tuple(round(v, 2) for v in (r[3], r[7], r[11]))

    def _follow(self, off, chain):
        a = self._global(off)
        for x in chain[:-1]:
            if a is None:
                return None
            a = self.proc.u64(a + x)
        if a is None:
            return None
        b = self.proc.read(a + chain[-1], 12)
        return tuple(round(v, 2) for v in struct.unpack('<3f', b)) if b else None

    def facing(self, pos):
        """Link's forward direction on the map as [x, z] (unit length), from his transform; None if unreadable."""
        for off, rel in self._k('MATRIX'):
            base = self._global(off)
            b = self.proc.read(base + rel, 48) if base else None
            if not b:
                continue
            r = struct.unpack('<12f', b)
            # Only a matrix whose translation is Link's position is his.
            # (within 5 units: the copies lag each other by up to a frame, ~1 unit when gliding or falling fast)
            if max(abs(r[3] - pos[0]), abs(r[7] - pos[1]), abs(r[11] - pos[2])) > 5.0:
                continue
            fx, fz = r[2], r[10]
            n = (fx * fx + fz * fz) ** 0.5
            if n > 1e-3:
                return [round(fx / n, 4), round(fz / n, 4)]
        return None

    def warping(self):
        """Whether Link is warping out or in (see WARP); None if unreadable."""
        where = self._k('WARP')
        base = self._global(where[0]) if where else None
        return self._pointer_set(base, where[1]) if base else None

    def _pointer_set(self, base, rel):
        """Whether the pointer whose upper half is the word at base + rel is set (see RIDING): False for a null one,
        True for an address, None if it cannot be read or holds neither."""
        b = self.proc.read(base + rel - 4, 8)
        if not b:
            return None
        q = struct.unpack('<Q', b)[0]
        return bool(q) if q == 0 or 0x10000 < q < 1 << 47 else None

    def riding(self):
        """Whether Link is on a horse (see RIDING); None if unreadable."""
        where = self._k('RIDING')
        base = self._global(where[0]) if where else None
        b = self.proc.read(base + where[1][0], 4) if base else None
        if not b:
            return None
        flag, held = struct.unpack('<I', b)[0], self._pointer_set(base, where[1][1])
        # Both must say so: the flag (1) and the pointer to what he rides.
        return flag == 1 and held if flag in (0, 1) and held is not None else None

    def _name(self, off, rel):
        """The short name at a global's object + rel: '' if empty, None if unreadable or not a name."""
        base = self._global(off)
        b = self.proc.read(base + rel, 32) if base else None
        if not b:
            return None
        s = b.split(b'\0')[0]
        return s.decode() if not s or (s.isascii() and s.replace(b'_', b'').isalnum()) else None

    def map_name(self):
        """The map Link is on ('MainField', 'Dungeon029', ...; see FIELD), or None if unknown."""
        field = self._name(*self._k('FIELD')) if self._k('FIELD') else None
        if field:
            return field
        if field is None:
            return None
        names = [n for n in (self._name(off, rel) for off, rel in self._k('SHRINE')) if n and n.startswith('Dungeon')]
        # The name most of the copies hold, two at least (a layout found by itself has up to six, and a copy that
        # kept an older shrine's name must not outvote the rest by coming first).
        return next((n for n in sorted(set(names), key=lambda n: -names.count(n)) if names.count(n) >= 2), None)

    GAMEDATA_MGR = 0x3AD66B0

    def field(self, typ, hsh):
        """A save field's live value, by name (gamedata.py: found in the game's own data by matching the player's
        save, on any build), or None if it cannot be read."""
        try:
            gd = self._gamedata(typ)
            return gd.get(typ, hsh) if gd else None
        except (OSError, struct.error, LookupError, ValueError, TypeError):
            return None

    def field_unsaved(self, typ, hsh):
        """A field the game does not save, by name (savefields.UNSAVED: gamedata.GameData.get_unsaved), or None."""
        try:
            gd = self._gamedata(typ)
            return gd.get_unsaved(typ, hsh) if gd else None
        except (OSError, struct.error, LookupError, ValueError, TypeError):
            return None

    def stamina(self):
        """Link's stamina by name, from the game's own data (savefields.STAMINA, 1,000 to a wheel): {'now': stamina,
        'tired': whether he is out of breath (the HUD's wheel then shows its recovering look), 'extra': the stamina food
        gave beyond the most he has, its own wheel (PlayerStatus.ExtraStamina: 200 after an Enduring Elixir, 2026-12-19),
        'fall' and 'extraFall': how fast each falls, per second (stamina_fall; the extra as far as the HUD shows it,
        EXTRA_SHOWN), 'scale': the game's frame length (frametime.py) while either falls, else None, 'max': the most
        stamina, read at the same pace (a stamina vessel taken below full must not pass for the stamina reaching the old
        most: web/stamina.js plays the flash then)}, or None if the stamina cannot be read. The HUD's wheels show a
        red stretch at the end of a falling arc, as long as the fall times the frame length gives (web/stamina.js
        gaugeSpeed); the frame length is sent only while something falls, so that a still reading stays the same and
        is not sent again (livedata.LiveFeed). Whole units: the HUD's wheel moves a hundredth of a wheel a frame of its
        animation, ten of these."""
        now = self.field_unsaved('Float', savefields.STAMINA)
        if now is None or not math.isfinite(now) or now < 0:
            return None
        tired = self.field_unsaved('Bool', savefields.TIRED)
        extra = self.field('Float', savefields.EXTRA_STAMINA)
        if extra is None and self.stamina_hist:
            # (a saved field caught between the game's two writes of it is refused: the last one read, not none, so that
            # the yellow wheels do not blink and their fall goes on)
            extra = self.stamina_hist[-1][2]
        extra = extra if extra is not None and math.isfinite(extra) and extra > 0 else 0.0
        most = self.field('Float', savefields.MAX_STAMINA)
        t = time.perf_counter()
        hist = self.stamina_hist = [r for r in self.stamina_hist if 0 <= t - r[0] <= FALL_KEPT]
        hist.append((t, now, extra))
        fall = stamina_fall([(r[0], r[1]) for r in hist])
        extra_fall = stamina_fall([(r[0], min(r[2], EXTRA_SHOWN)) for r in hist])
        scale = self.frametime.scale() if (fall or extra_fall) and self.frametime is not None else None
        return {'now': round(now), 'tired': None if tired is None else bool(tired), 'extra': round(extra),
                'fall': round(fall), 'extraFall': round(extra_fall),
                'scale': None if scale is None else round(scale, 4),
                'max': round(most) if most is not None and math.isfinite(most) and 0 < most < 1e6 else None}

    def field_array(self, typ, hsh):
        """An array field's live elements, by name (as field()), or None."""
        try:
            gd = self._gamedata(typ)
            return gd.get_array(typ, hsh) if gd else None
        except (OSError, struct.error, LookupError, ValueError, TypeError):
            return None

    def _gamedata(self, typ):
        """This run of the game's gamedata.GameData: made again 30 s after a type was not found, and as soon as a save is
        loaded if none was when it was made. At the title screen the fields hold their defaults, so their places, told by
        the save's values, are not found there or are taken for the word beside them (the stamina read 1,000, its
        default). With the app open before the game, the hearts, the rupees and what is found came only with the second
        look, 17.6 s after Link on the recomp 0.5.4, which has him in the world 19 s after its start (2026-12-24)."""
        now = time.time()
        gd = self.gd
        new = gd is None or gd.p is not self.proc
        world = (self.gd_world and not new) or self._loaded()
        if new or world != self.gd_world or (typ in gd.types and gd.types[typ] is None and now - self.gd_made > 30):
            mgr = self._global(self._k('GAMEDATA_MGR'))
            if not mgr:
                return None             # (before the save folder is listed: this is asked several times a sample)
            saves = sorted(t.save_files(appstate.game_root()), key=os.path.getmtime)
            if not saves:
                return None
            import gamedata
            try:
                sv = S.Save.load(saves[-1])
            except (OSError, AssertionError, struct.error):
                return None
            gd = self.gd = gamedata.GameData(self.proc, mgr, sv)
            self.gd_made, self.gd_world = now, world
        return gd

    def _loaded(self):
        """Whether a save is loaded: the game names the map Link is on (the save's data are in their places by then, 0.6 s
        before in the run above). A build whose map is not read never says so, and waits the 30 s."""
        try:
            return bool(self.map_name())
        except (OSError, struct.error, TypeError):
            return False

    def horse(self):
        """The horse's position [x, y, z]: the save's horse position live (field()), else through HORSE; or None."""
        v = self.field('Vector3', savefields.HORSE_POS)
        if v is not None:
            return [round(c, 2) for c in v] if all(abs(c) < 1e4 for c in v) and any(c for c in v) else None
        if self._k('HORSE') is None:
            return None
        off, chain = self._k('HORSE')
        a = self._global(off)
        for x in chain[:-1]:
            a = self.proc.u64(a + x) if a else None
        b = self.proc.read(a + chain[-1], 12) if a else None
        if not b:
            return None
        v = struct.unpack('<3f', b)
        return [round(c, 2) for c in v] if all(abs(c) < 1e4 for c in v) and any(c for c in v) else None

    def _horse_calc_name(self, a):
        """The parameter name of the position calculator at a if it is a horse's (see HORSE_CALC), else None."""
        calc = self._k('HORSE_CALC')
        vt = self.horse_calc['vt'] or (self.base + calc if calc is not None else None)
        if vt is None or self.proc.u64(a) != vt:
            return None
        q = self.proc.u64(a + 8)
        b = self.proc.read(q, 160) if q else None
        name = b.split(b'\0')[0] if b else b''
        i = name.find(self.HORSE_CALC_NAME)
        if i < 0:
            return None
        rest = name[i + len(self.HORSE_CALC_NAME):].split(b'.')[0]
        return None if any(w in rest for w in (b'Saddle', b'Reins', b'Bridle', b'Mane')) else name

    # How near Link must be to where the record has his horse for the horse to be loaded: it is then in the world unless
    # it has been put in a stable (which removes it, and the game's map then shows no horse). Not measured: the game's
    # own distance for loading a horse is not known; 120 units is well inside it (a horse beside Link is always loaded)
    # and only decides how soon a stabled horse is noticed as gone.
    HORSE_LOADED = 120
    HORSE_BACKOFF = 60.0     # seconds: the longest wait between horse scans that keep finding none (horse_now)
    HORSE_LOOK = 4           # times a second the found calculators are looked through for the horse (horse_now)

    def _scan_horses(self, proc, base):
        """Every horse's position calculator in the game's memory (run in a thread)."""
        hc = self.horse_calc
        try:
            started = time.time()
            if hc['vt'] is None and self._k('HORSE_CALC') is None and self.prof:
                hc['scanned'] = started      # a known build whose vtable is not known: none to learn or look for
                return
            if hc['vt'] is None and not hc['objs'] and self.found != 'same' and started - hc['vt_tried'] > hc['vt_wait']:
                # Not this build's vtable, it may be: learn it from the calculators' parameter names. Not on the build
                # the vtable was measured in (1.4.3: HORSE_CALC is its own), where it ran every minute for nothing while
                # no horse was loaded, about 20 s of a core each time (two reads of all the game's memory and a
                # numpy isin over it: profiled 2026-11-17). Where it finds none, the wait before the next try doubles,
                # from a minute to ten.
                hc['vt_tried'] = started
                hc['vt'] = self._horse_calc_vtable(proc, base)
                hc['vt_wait'] = 60.0 if hc['vt'] else min(600.0, hc['vt_wait'] * 2)
            calc = self._k('HORSE_CALC')
            needle, found = struct.pack('<Q', hc['vt'] or base + calc), []
            regions = list(proc.regions())
            # The memory regions horses were found in before first: a horse taken out of a stable is found there in a
            # fraction of the time all memory takes.
            hint = [r for r in regions if r[0] in hc['hint']]
            for rb, size, _ in hint + [r for r in regions if r[0] not in hc['hint']]:
                for off in range(0, size, 1 << 24):
                    chunk = proc.read(rb + off, min(1 << 24, size - off))
                    i = chunk.find(needle) if chunk else -1
                    while i >= 0:
                        if i % 8 == 0:
                            found.append(rb + off + i)
                        i = chunk.find(needle, i + 1)
                if hint and rb == hint[-1][0] and proc is self.proc:
                    early = [a for a in found if self._horse_calc_name(a)]
                    if early:
                        hc['objs'] = early
            if proc is self.proc:
                horses = [a for a in found if self._horse_calc_name(a)]
                hc['hint'] = sorted({rb for rb, size, _ in regions for a in horses if rb <= a < rb + size})
                hc['objs'] = [a for a in found if self._horse_calc_name(a)]
                # A scan that found no horse makes the next one wait longer (horse_now: HORSE_BACKOFF).
                hc['misses'] = 0 if hc['objs'] else hc['misses'] + 1
            hc['scanned'] = started
        finally:
            hc['busy'] = False

    def _horse_calc_vtable(self, proc, base):
        """The horses' position calculators' vtable in this build, from what they hold: find the parameter names
        ('...ActorPositionCalculatorParam/GameRomHorse...') in memory, then the words pointing at them; the word
        before such a pointer is a calculator's vtable, one in the game's program. None if no horse is loaded (or it
        is this build's HORSE_CALC after all)."""
        import numpy as np
        regions = list(proc.regions())
        starts = set()
        for rb, size, _ in regions:
            for off in range(0, size, 1 << 24):
                chunk = proc.read(rb + off, min(1 << 24, size - off))
                i = chunk.find(self.HORSE_CALC_NAME) if chunk else -1
                while i >= 0:
                    j = chunk.rfind(b'\0', max(0, i - 160), i) + 1     # the name starts after the word before it ends
                    starts.add(rb + off + j)
                    i = chunk.find(self.HORSE_CALC_NAME, i + 1)
        if not starts:
            return None
        targets = np.array(sorted(starts), dtype=np.uint64)
        votes = {}
        for rb, size, _ in regions:
            for off in range(0, size, 1 << 24):
                chunk = proc.read(rb + off, min(1 << 24, size - off))
                if not chunk:
                    continue
                q = np.frombuffer(chunk[:len(chunk) // 8 * 8], dtype='<u8')
                for k in np.nonzero(np.isin(q, targets))[0]:
                    vt = int(q[k - 1]) if k else 0
                    if not (base <= vt < base + 0x8000000 and vt % 8 == 0):
                        continue
                    # A calculator holds a position where HORSE_CALC_POS says (other things point at the names too).
                    b = chunk[8 * (k - 1) + self.HORSE_CALC_POS:8 * (k - 1) + self.HORSE_CALC_POS + 12]
                    v = struct.unpack('<3f', b) if len(b) == 12 else None
                    if v and all(math.isfinite(c) and abs(c) < 1e4 for c in v) and any(abs(c) > 1 for c in v):
                        votes[vt] = votes.get(vt, 0) + 1
        return max(votes, key=votes.get) if votes else None

    def _calc_pos(self, a):
        b = self.proc.read(a + self.HORSE_CALC_POS, 12)
        v = struct.unpack('<3f', b) if b else None
        return [round(c, 2) for c in v] if v and all(abs(c) < 1e4 for c in v) else None

    def horse_out(self):
        """The horse out of the stables: -1 for none, its number, or None if unreadable. By name (field()), else
        through HORSE_OUT."""
        v = self.field('Int', savefields.HORSE_OUT)
        if v is not None:
            return v if -1 <= v < 16 else None
        if self._k('HORSE_OUT') is None:
            return None
        off, chain = self._k('HORSE_OUT')
        a = self._global(off)
        a = self.proc.u64(a + chain[0]) if a else None
        b = self.proc.read(a + chain[1], 8) if a else None
        if not b:
            return None
        v, copy = struct.unpack('<2i', b)
        return v if v == copy and -1 <= v < 16 else None

    def horse_now(self, link=None):
        """(where the horse is, gone): its position this frame (see HORSE_CALC), else where the record says (horse()),
        None if neither; gone when it is not in the world although Link is near enough for it to be (HORSE_LOADED): no
        horse's calculator there in a scan made since it was last seen, as when it is in a stable."""
        rec = self.horse()
        hc = self.horse_calc
        if hc['pid'] != self.pid:
            hc.update(pid=self.pid, objs=[], addr=None, scanned=0.0, lost=time.time(), vt=None, vt_tried=0.0, hint=[],
                      vt_wait=60.0, misses=0, rec=None)
        if rec is None:
            return None, False
        out = self.horse_out()
        if out == -1:
            # Boarded: from the moment the stable takes it.
            hc['addr'], hc['lost'] = None, time.time()
            return rec, True

        def near(pos, d):
            return pos is not None and math.hypot(pos[0] - rec[0], pos[2] - rec[2]) < d
        a = hc['addr']
        if a is not None:
            pos = self._calc_pos(a) if self._horse_calc_name(a) else None
            # The record trails the horse by up to about 1.5 s: some 30 units at a gallop (the 1.5 s seen on the running
            # game, not measured further), so 40 keeps it; the 20 below, for taking a calculator that is not yet this
            # horse's, is the stricter choice, not a measurement.
            if near(pos, 40):
                return pos, False
            hc['addr'], hc['lost'] = None, time.time()
        # The calculators a scan found are looked through for the horse at most HORSE_LOOK times a second: every one of
        # them is a few reads, and with the horse not among them (wild horses, another's) it was 1.7 ms of every
        # sample, 250 a second (profiled 2026-11-17). Once it is found its own calculator is read each sample, above.
        now = time.time()
        due = now - hc.get('looked', 0.0) >= 1 / self.HORSE_LOOK
        if due:
            hc['looked'] = now
        best = None
        for o in hc['objs'] if due else ():
            pos = self._calc_pos(o) if self._horse_calc_name(o) else None
            if near(pos, 20) and (best is None or math.hypot(pos[0] - rec[0], pos[2] - rec[2]) < best[0]):
                best = (math.hypot(pos[0] - rec[0], pos[2] - rec[2]), o, pos)
        if best:
            hc['addr'] = best[1]
            return best[2], False
        # Rescanned sooner once the horse is missing near Link: it may only now have been put in the stable.
        nearby = link is not None and near(link, self.HORSE_LOADED)
        # Out but not found near Link: just taken out (it is in the world within a few seconds), so look again at
        # once. Far from Link it is not in the world at all (the game has not loaded it): a scan, which reads all of
        # the game's memory (7 s of a core each on this PC, measured 2026-11-17), would find nothing, so none is made
        # until he comes near it (it ran every 30 s before: about 12% of a core while the horse was far away).
        if not nearby:
            return rec, False
        wait = 0.5 if out is not None and out >= 0 else 3
        # One that found no horse doubles the wait for the next, up to HORSE_BACKOFF seconds, until the horse is found
        # or its record moves (it was taken out, or rides somewhere). Before, a horse that stayed unfound near Link
        # (one the game had not loaded) was scanned for every half second for as long as it lasted.
        # Also from the first wait again when the horse is taken out or put away, and when Link comes near it: a travel to
        # it, or a ride back to it, must not wait out the longest wait (the review of 2026-11-17).
        if hc['rec'] is None or not near(hc['rec'], 20) or hc.get('out_was') != out or (nearby and not hc.get('near_was')):
            hc['rec'], hc['misses'] = rec, 0
        hc['out_was'], hc['near_was'] = out, nearby
        if hc['misses']:
            wait = min(max(wait, self.HORSE_BACKOFF), wait * 2 ** hc['misses'])
        if not hc['busy'] and time.time() - hc['scanned'] > wait:
            hc['busy'] = True
            threading.Thread(target=self._scan_horses, args=(self.proc, self.base), daemon=True).start()
        # Without the live number (another game build): missing near Link in a scan since it was last seen.
        return rec, out is None and nearby and hc['scanned'] > hc['lost']

    def tracked_quest(self):
        """The tracked quest's name hash (0: none), or None if unreadable. By name (field()), else through TRACKED."""
        v = self.field('UInt', savefields.TRACKED_QUEST)
        if v is not None:
            return v
        if self._k('TRACKED') is None:
            return None
        off, chain = self._k('TRACKED')
        a = self._global(off)
        for x in chain[:-1]:
            a = self.proc.u64(a + x) if a else None
        b = self.proc.read(a + chain[-1], 4) if a else None
        return struct.unpack('<I', b)[0] if b else None

    def loading_screen(self):
        """The loading screen's frames (loadingfade.Screen.poll): None where they cannot be read."""
        return self.loading.poll() if self.loading is not None and self.proc is not None else None

    def place_now(self):
        """The places Link is in now (places.Places.poll): None where the game's location manager is not read."""
        return self.places.poll() if self.places is not None and self.proc is not None else None

    def area_now(self, pos, layer=None):
        """The game's map area at Link's position on his layer (areagrid.AreaGrid.at): None where its grid is not
        read."""
        return self.areagrid.at(pos, layer) if self.areagrid is not None and self.proc is not None else None

    def camera(self, pos):
        """Horizontal direction the camera looks in, [x, z] (unit length), or None: the camera's own forward vector
        (CAMERA_FORWARD_BEFORE) once it has been seen to agree with the line camera -> Link, else that line."""
        where = self._k('CAMERA')
        base = self._global(where[0]) if where else None
        before = self.CAMERA_FORWARD_BEFORE
        b = self.proc.read(base + where[1] - before, before + 12) if base and where[1] >= before else None
        if not b or len(b) < before + 12:
            # (a layout whose camera is near the start of its object, or memory before it that cannot be read: the
            # position alone, as before)
            pb = self.proc.read(base + where[1], 12) if base else None
            if not pb:
                return None
            b = bytes(before) + pb
        cx, cy, cz = struct.unpack_from('<3f', b, before)
        dx, dz = pos[0] - cx, pos[2] - cz
        n = (dx * dx + dz * dz) ** 0.5
        line = [round(dx / n, 4), round(dz / n, 4)] if 0.3 < n < 60 else None
        fx, fy, fz = struct.unpack_from('<3f', b, 0)
        flen = (fx * fx + fy * fy + fz * fz) ** 0.5
        fh = (fx * fx + fz * fz) ** 0.5
        own = [round(fx / fh, 4), round(fz / fh, 4)] if abs(flen - 1.0) < 0.01 and fh > 0.05 else None
        if own is not None and line is not None and not self.cam_trusted:
            if own[0] * line[0] + own[1] * line[1] >= self.CAMERA_AGREE:
                self.cam_agreed += 1
                self.cam_trusted = self.cam_agreed >= self.CAMERA_NEEDED
        return own if own is not None and self.cam_trusted else line

    def _attach(self, pid):
        import memprobe as mp
        import gamecode
        proc = mp.Proc(pid)
        # (through a window of the game's own addresses where the port keeps its memory in one: gamecode.attach)
        proc, base = gamecode.attach(proc)
        if base is None:
            proc.close()      # (tried again every two seconds)
            return False
        self.proc, self.pid, self.base, self.seen, self.ahead_since = proc, pid, base, None, None
        self.cam_agreed, self.cam_trusted = 0, False
        exe = mp.exe_path(pid)
        folder = os.path.dirname(exe) if exe else None
        self.folder = folder if folder and t.is_recomp(folder) else None
        self.exe_name = os.path.basename(exe).lower() if exe else ''
        # The loading screen's own clock, looked for in this game's code and files whichever build it is (it is
        # found in the background, and read only while the game has a loading screen: loadingfade.py).
        self.loading = loadingfade.Screen(proc, base, self.folder)
        # The place Link is in, from the game's own location manager (found the same way: places.py).
        self.places = places.Places(proc, base, self.folder)
        # and the game's frame length, which the HUD's stamina wheel times its red stretch with (frametime.py)
        self.frametime = frametime.FrameTime(proc, base)
        self.stamina_hist = []
        # and the map area he is in, from the game's own area grid (areagrid.py)
        self.areagrid = areagrid.of(self.folder, again=True)
        if self.folder and self.folder != appstate._LAST_GAME['folder']:
            # The game that ran last: its saves are shown while none runs.
            appstate._LAST_GAME['folder'] = self.folder
            with t.editing_config() as cfg:
                cfg['last_game'] = self.folder
        self.where, self.found, self.prof, self.build, self.missing = {}, 'missing', {}, None, {}
        self.auto = None
        self.sig = {'code': False, 'total': 0, 'signed': 0, 'direct': 0, 'guessed': 0}
        # A build whose layout was measured (builds.py) is known by its build id and needs no search; another is
        # found again in the game's own code, and takes the layout of the build the addresses were found in.
        known = builds.identify(proc, base)
        if known:
            self.where, self.found, self.prof, self.build = dict(known['where']), 'profile', dict(known['profile']), known['name']
            self.missing = dict(known.get('missing', {}))
            return True
        # With TOTKNOTES_NO_ROWS set (builds.identify), every build is treated as one the app has no table for.
        forced = bool(os.environ.get('TOTKNOTES_NO_ROWS'))
        if builds.is_base(proc, base) and not forced:
            # 1.4.3 itself, by its build id: the class's layout as it is, whatever the signatures would find (2026-11-12;
            # before, a 1.4.3 game whose code could not be read or matched was only 'missing' or 'moved').
            self.found = 'same'
            return True
        guessed = set()
        try:
            ins = gamecode.text_of(proc, base)
            with open(gamecode.SIGS) as f:
                sigs = json.load(f)
            code = ins is not None and len(ins) > 0
            where = gamecode.locate(ins, sigs, guessed) if code else {}
            self.sig = {'code': code, 'total': len(sigs), 'signed': sum(1 for v in sigs.values() if v),
                        'direct': len(where) - len(guessed), 'guessed': len(guessed)}
        except (OSError, ValueError, struct.error, TypeError):
            where = {}
        if where:
            self.where = where
            self.found = 'same' if all(k == v for k, v in where.items()) else 'moved'
        if self.found != 'same' or forced:
            # Not the build the addresses were found in, and no row for it: its layout is worked out from the game
            # itself. (Until 2026-11-12 the globals the signatures found were read with 1.4.3's offsets in them, which
            # held on no other version that was tried: 1.0.0 and 1.2.1 each found one global of ten.)
            self._auto_start(proc, base)
        return True

    def _auto_start(self, proc, base):
        """Begins working out this build's layout: nothing is read until something is found (an empty profile), the
        layout kept for this build id from an earlier run is used at once, and position() starts the searches."""
        self.where, self.prof, self.found = {}, autolayout.empty_profile(), 'auto'
        try:
            build = autolayout.build_id(proc, base)
        except (OSError, struct.error, TypeError):
            build = None
        # 'last': Link's place at the reading before; 'fresh': a search was asked for whose reading replaces the
        # layout's (he has not been read for a while); 'seen': when he was last read; 'nomap': searches in a row that
        # found no map name.
        self.auto = {'state': 'looking', 'build': build, 'tried': 0.0, 'busy': False, 'p0': None, 'layout': None,
                     'checked': False, 'since': time.time(), 'runs': 0, 'switched': set(), 'last': None, 'fresh': False,
                     'seen': None, 'nomap': 0, 'ahead_new': False}
        kept = autolayout.load(appstate.LAYOUTS_FILE, build) if build else None
        if kept:
            self._auto_apply(kept, 'kept')
            self.auto['ahead_new'] = False      # (a layout is saved without a copy that was not proved)

    def _auto_apply(self, layout, state):
        # A copy beside the map's name that this layout has and the one in use did not (a search's merge brings it in
        # whenever something else is new) is used only once Link has walked with it, wherever it came from.
        new_ahead = state in ('confirmed', 'kept') and layout['profile'].get('AHEAD') and not self.prof.get('AHEAD')
        self.auto.update(layout=layout, state=state, p0=None)
        if new_ahead:
            self.auto['ahead_new'] = True
        self.where, self.prof = dict(layout['where']), dict(layout['profile'])

    def _auto_matrix_at(self, layout):
        """Where Link's transform is by a layout, in this run of the game; None if it has none."""
        pm = layout['profile'].get('POS_MATRIX')
        a = self.proc.u64(self.base + layout['where'].get(pm[0][0], pm[0][0])) if pm else None
        return a + pm[0][1] if a else None

    def _auto_kept_with(self, old, lay):
        """A kept layout checked against a search made now, which found Link's transform where the kept one has it: the
        kept layout, with what only the search has (merged), and the search's camera, which is the stricter find: one
        kept from an earlier version of the search read Link's own position (game 1.1.0, 2026-11-13: no camera cone
        until the app's data was cleared). The copy beside the map's name, new to the layout, is used only once Link
        has been seen to move with it (_auto_tick: 'ahead_new')."""
        more = autolayout.merged(old, lay)
        prof, dropped = dict(more['profile']), False
        if lay['profile'].get('CAMERA'):
            prof['CAMERA'] = lay['profile']['CAMERA']
        elif prof.get('CAMERA') and lay['pos']:
            # No camera found now (a search made as he walks may find none), and the kept place holds Link's own
            # position: it is no camera, and 'camera' is asked for again by the next searches.
            where = prof['CAMERA']
            base = self._global(where[0])
            b = self.proc.read(base + where[1], 12) if base else None
            if b and max(abs(x - y) for x, y in zip(struct.unpack('<3f', b), lay['pos'])) <= autolayout.CAM_LAG:
                prof['CAMERA'] = None
                dropped = True
        if prof.get('AHEAD') and not old['profile'].get('AHEAD'):
            self.auto['ahead_new'] = True
        found = old['found'] + [f for f in lay['found'] if f not in old['found']]
        return dict(more, profile=prof, found=[f for f in found if f != 'camera' or not dropped])

    def _auto_keep(self):
        """Keeps the confirmed layout for this build id, without what belongs to this run of the game."""
        a = self.auto
        if not a['build']:
            return
        lay = {k: v for k, v in a['layout'].items() if k not in ('base', 'matrix_at', 'pos')}
        if a['ahead_new']:
            lay['profile'] = dict(lay['profile'], AHEAD=None)       # (not kept before Link has walked with it)
        try:
            autolayout.keep(appstate.LAYOUTS_FILE, a['build'], lay)
        except OSError:
            pass

    def _auto_search(self, proc, base):
        """One search for the layout (a thread; about a second of reading the game's memory), and what to do with it."""
        a = self.auto
        try:
            try:
                saves = sorted(t.save_files(appstate.game_root()), key=os.path.getmtime)
                sv = S.Save.load(saves[-1]) if saves else None
            except (OSError, AssertionError, struct.error):
                sv = None
            try:
                rails = gameassets.dragon_rails()
            except Exception:           # (the app's own data may not be built yet)
                rails = None
            # Link is looked for only in a loaded world, told by the map's name, and taken only with his camera
            # beside him (autolayout.discover, find_link). A version where the search finds no map name or no camera
            # would never show him: after AUTO_NO_MAP searches in a row that did not find him, with a save loaded by
            # the game's own data (hearts or play time), one of the two is enough: the name without a camera, or a
            # camera without the name. Never neither: the title screen has neither, whatever the data says of a save.
            vals = livedata._VALS['v'] or {}
            loaded = (vals.get('hearts') or 0) > 0 or (vals.get('playtime') or 0) > 0
            lay = autolayout.discover(proc, base, sv, rails, gameassets.rail_distance, need_world=not (loaded and a['nomap'] >= self.AUTO_NO_MAP))
            if lay is None or proc is not self.proc or a is not self.auto:
                return
            a['runs'] += 1
            a['nomap'] = 0 if lay['pos'] else a['nomap'] + 1 if loaded else 0
            old = a['layout']
            fresh, a['fresh'] = a['fresh'], False
            if old is None or 'pos' not in old['found']:
                # Nothing yet, or nothing of Link yet: what was found now, if it is more.
                if old is None or lay['pos'] or len(lay['found']) > len(old['found']):
                    self._auto_apply(lay, 'found' if lay['pos'] else 'looking')
            elif a['state'] == 'kept' and not a['checked']:
                # A layout kept from an earlier run holds if Link's transform is where a fresh search finds it.
                if lay['pos']:
                    a['checked'] = True
                    if self._auto_matrix_at(old) == lay['matrix_at']:
                        self._auto_apply(self._auto_kept_with(old, lay), 'kept')
                        self._auto_keep()
                    else:
                        self._auto_apply(lay, 'found')
            elif a['state'] == 'found' and fresh:
                # The search _auto_tick asked for, the layout not having read Link for a while: what it reads now
                # replaces it, and what only the older reading had is kept where both mean the same transform (the
                # words, when he rides just now).
                if lay['pos']:
                    same = self._auto_matrix_at(old) == lay['matrix_at']
                    self._auto_apply(autolayout.merged(lay, old) if same else lay, 'found')
            else:
                more = autolayout.merged(old, lay)
                if more['found'] != old['found']:
                    self._auto_apply(more, a['state'])
                    if a['state'] in ('confirmed', 'kept'):
                        self._auto_keep()
            self._auto_shrine(lay)
        except (OSError, struct.error, ValueError, TypeError, KeyError, IndexError, AttributeError) as e:
            # a search gone wrong finds nothing; the next one is tried in its turn (kept for the report and the log)
            health.note_failure('layout search', e)
        finally:
            a['busy'] = False

    def _auto_shrine(self, lay):
        """The places that hold the shrine's name, checked against a search made while Link is in one: the layout's
        stay as they are (merged keeps what a layout has) even when they are copies that were never updated. Game
        1.1.0, 2026-11-13: two copies picked at a first visit still said Ekochiu's shrine in Jojon's, where 32 others
        said Jojon's. While he is in a shrine, those the search finds (the name most places hold, 8 at least) replace
        the layout's unless the layout's say the same."""
        a = self.auto
        new, cur = lay['profile'].get('SHRINE') or [], self.prof.get('SHRINE') or []
        if not new or a['layout'] is None or set(map(tuple, new)) == set(map(tuple, cur)):
            return
        if cur:
            in_shrine = bool(self.prof.get('FIELD')) and self._name(*self.prof['FIELD']) == ''
            if not in_shrine:
                return                  # (outside a shrine the places hold the last one's name: nothing is judged then)
            have, fresh = [self._name(g, o) for g, o in cur], self._name(*new[0])
            if fresh and have.count(fresh) * 2 > len(have):
                return                  # (the layout's own places say the same name as the most places do)
        self.prof = dict(self.prof, SHRINE=list(new))
        a['layout'] = dict(a['layout'], profile=self.prof,
                           found=a['layout']['found'] + [f for f in ('shrine',) if f not in a['layout']['found']])
        self.where = {**self.where, **{g: g for g, _ in new}}
        a['layout']['where'] = {**a['layout']['where'], **{g: g for g, _ in new}}
        if a['state'] in ('confirmed', 'kept'):
            self._auto_keep()

    def _auto_tick(self, now, pos):
        """For a build whose layout is being worked out: confirms it once Link has moved, and starts the next
        search when one is due."""
        a = self.auto
        if a['busy']:
            # A search is running: it replaces the layout when it ends, so nothing is decided on the one read here.
            return
        lay = a['layout']
        if pos:
            a['seen'] = now
        if (a['state'] == 'found' and not pos and now - (a['seen'] or a['since']) > 2 * self.AUTO_RETRY
                and now - a['tried'] > self.AUTO_RETRY):
            # Found once and not read since (it was read where it did not hold for long): looked for again, and
            # what is found then is taken.
            a.update(busy=True, tried=now, fresh=True)
            threading.Thread(target=self._auto_search, args=(self.proc, self.base), daemon=True).start()
            return
        if pos and a['state'] == 'found':
            # He has to walk there: a save loading, a fast travel or a shrine's door puts him AUTO_JUMP units or
            # more away between two readings, which says nothing about the layout (until 2026-11-13 it counted as
            # Link moving). The count starts again from where he lands.
            last, a['last'] = a['last'], pos
            if a['p0'] is None or (last and math.dist(pos, last) > self.AUTO_JUMP):
                a['p0'] = pos
            if math.dist(pos, a['p0']) > self.AUTO_MOVED:
                # Link moved and a copy in another object moved with him (position() gave pos): the copies that
                # stayed behind were only ever equal to where he stood, and are dropped.
                m = self._matrix_pos(*self.prof['POS_MATRIX'][0])
                live = []
                for c in self.prof['CHAINS']:
                    v = self._follow(*c)
                    if m and v and max(abs(x - y) for x, y in zip(m, v)) <= self.AGREE:
                        live.append(c)
                if live:
                    ahead = self.prof.get('AHEAD')
                    v = self._follow(ahead[0], [ahead[1]]) if ahead else None
                    if ahead and not (m and v and max(abs(x - y) for x, y in zip(m, v)) <= self.AGREE):
                        self.prof = dict(self.prof, AHEAD=None)       # (it stayed behind too)
                    self.prof = dict(self.prof, CHAINS=live)
                    a.update(layout=dict(lay, profile=self.prof), state='confirmed')
                    self._auto_keep()
        if pos and a['ahead_new'] and a['state'] in ('confirmed', 'kept') and self.prof.get('AHEAD'):
            # The copy beside the map's name, added to a kept layout by a search: Link has to walk with it before it
            # is used (a copy left behind would put him where he stood, 90 s after any travel of 60 units).
            last, a['last'] = a['last'], pos
            if a['p0'] is None or (last and math.dist(pos, last) > self.AUTO_JUMP):
                a['p0'] = pos
            if math.dist(pos, a['p0']) > self.AUTO_MOVED:
                m = self._matrix_pos(*self.prof['POS_MATRIX'][0])
                where = self.prof['AHEAD']
                v = self._follow(where[0], [where[1]])
                a['ahead_new'] = False
                if not (m and v and max(abs(x - y) for x, y in zip(m, v)) <= self.AGREE):
                    self.prof = dict(self.prof, AHEAD=None)
                a['layout'] = dict(lay, profile=self.prof)
                lay = a['layout']
                self._auto_keep()
        have = lay['found'] if lay else []
        if 'pos' in have and ('riding' not in have or 'warp' not in have) and now - a.get('words', 0.0) > 1.0:
            # The riding and fast-travel words can be told only while Link neither rides nor travels: a search that
            # fell into a travel (a save loading is one) found none. Asked for again each second, a few reads.
            a['words'] = now
            at = self._auto_matrix_at(lay)
            got = autolayout.words(self.proc, at) if at else None
            if got:
                g, o = lay['profile']['POS_MATRIX'][0]
                self.prof = dict(self.prof, RIDING=(g, tuple(o + r for r in got[0])), WARP=(g, o + got[1]))
                lay = dict(lay, profile=self.prof, found=have + [k for k in ('riding', 'warp') if k not in have])
                a['layout'], have = lay, lay['found']
                if a['state'] in ('confirmed', 'kept'):
                    self._auto_keep()
        # Once a visit to a shrine (the map's name is cleared in one), a few seconds in, when the game has written the
        # shrine's name to every place that keeps it: the layout's places are checked against them (_auto_shrine).
        if lay and self.prof.get('FIELD') and self._name(*self.prof['FIELD']) == '':
            a['shrine_since'] = a.get('shrine_since') or now
            if not a.get('shrine_checked') and now - a['shrine_since'] > self.AUTO_SHRINE_WAIT and now - a['tried'] > 3.0:
                a.update(busy=True, tried=now, shrine_checked=True)
                threading.Thread(target=self._auto_search, args=(self.proc, self.base), daemon=True).start()
                return
        elif a.get('shrine_since') and lay and self.prof.get('FIELD') and self._name(*self.prof['FIELD']):
            a.update(shrine_since=None, shrine_checked=False)
        wait = None
        if 'pos' not in have or (a['state'] == 'kept' and not a['checked']):
            wait = self.AUTO_RETRY
        elif any(k not in have for k in ('data', 'map', 'dragons', 'riding', 'warp', 'camera')):
            # What a later search may still find (the dragons once the world is loaded): a dozen searches in all,
            # then only every ten minutes, since a version that has none of it would be searched for the whole session.
            wait = self.AUTO_REFRESH if a['runs'] < 12 else 600.0
        elif not self.prof['SHRINE'] and now - a['tried'] > self.AUTO_RETRY and self._name(*self.prof['FIELD']) == '':
            wait = self.AUTO_RETRY      # in a shrine, and no place for its name yet: it can be found now
        if wait is not None and now - a['tried'] > wait:
            a['busy'], a['tried'] = True, now
            threading.Thread(target=self._auto_search, args=(self.proc, self.base), daemon=True).start()

    def auto_other(self, kind):
        """Takes the riding words ('RIDING') or the fast-travel word ('WARP') at the other known distance from Link's
        transform, once, after the current ones did not tell a ride or a travel that happened (health_note). True
        if there was another to take."""
        a = self.auto
        if not a or not a['layout'] or kind in a['switched']:
            return False
        a['switched'].add(kind)
        try:
            new = autolayout.other_words(self.proc, dict(a['layout'], base=self.base), kind)
        except (OSError, struct.error, TypeError):
            new = None
        if new is None:
            return False
        self.prof = dict(self.prof, **{kind: new})
        a['layout'] = dict(a['layout'], profile=self.prof)
        # Not kept yet: any word that holds 0 passes for the other one, so it is kept only once it has told a ride
        # or a travel (auto_proved).
        return True

    def auto_proved(self, kind):
        """The words taken by auto_other told a ride or a travel that happened: the layout is kept with them."""
        a = self.auto
        if a and kind in a['switched'] and kind not in a.get('proved', ()) and a['state'] in ('confirmed', 'kept'):
            a['proved'] = set(a.get('proved', ())) | {kind}
            self._auto_keep()

    def position(self):
        now = time.time()
        if self.proc is None and now - self.checked < 2.0:
            return None
        self.checked = now
        try:
            if self.proc is None or not self._alive():
                if self.proc is not None:
                    print(f'the game (pid {self.pid}) is gone', flush=True)
                    self.proc.close()
                self.proc = self.folder = None
                names, folders = self._pids()
                ok = denied = False
                for pid in names + folders:
                    try:
                        ok = self._attach(pid)
                    except OSError:              # (memprobe.Proc: the program could not be opened)
                        denied = denied or pid in names
                        continue
                    if ok:
                        # (in the log: which program was taken for the game, and how its layout is known)
                        print(f'attached to pid {pid} ({self.exe_name}): build {self.build or "-"}, layout {self.found}'
                              + (f", searching for build id {self.auto['build']}" if self.auto else ''), flush=True)
                        break
                # Only a program known by its name counts as the game that cannot be read: one found by its folder may be
                # anything that lives there.
                self.blocked = None if ok or not names else self.blocked if self.blocked and self.blocked[0] == names[0] else (names[0], now)
                self.denied = denied and not ok
                if not ok:
                    return None
            chains = [self._follow(off, c) for off, c in self._k('CHAINS')]
            mats = [self._matrix_pos(off, rel) for off, rel in self._k('POS_MATRIX')]
        except (OSError, TypeError, struct.error):
            chains, mats = [], []
        # A chain followed through a build where it does not hold reads whatever is there: zeroed memory (a triple of
        # zeros from two chains would agree) or numbers far outside the world (it spans 6,000 units each way and 3,500
        # up and down) are not a position.
        # Nor is a spot on the world's origin in x and z: on the title screen of game 1.0.0 Link's object holds
        # (0, -0.15, 0), the same in every copy (seen 2026-11-12), and no one stands there to within half a unit.
        def place(v):
            return bool(v and any(v) and all(abs(c) < 20000 for c in v) and max(abs(v[0]), abs(v[2])) >= 0.5)
        pos = None
        if self._k('ANCHOR'):
            # A layout the app worked out by itself: its copies were picked for being equal to Link's transform at
            # one moment, so two of them agreeing proves nothing (two that only held where he stood still agree for
            # ever). His transform it is, while a copy in another object says the same.
            m = mats[0] if mats else None
            if place(m) and any(place(v) and max(abs(a - b) for a, b in zip(m, v)) <= self.AGREE for v in chains):
                pos = list(m)
        else:
            pos = self.agreeing([v for v in chains + mats if place(v)], self.AGREE)
        pos = self._ahead(pos, now, place)
        if pos:
            self.seen = now
        if self.auto and self.proc is not None:
            try:
                self._auto_tick(now, pos)
            except (OSError, TypeError, struct.error):
                pass
        return pos

    @staticmethod
    def agreeing(copies, agree):
        """The position the copies agree on, as a list, or None: the first copy another one is within agree units of
        in each of x, y and z. The chains reach different objects that each keep a copy of the position, updated at
        different moments of a frame: while Link moves they differ by a fraction of a unit. (Pair by pair, stopping at
        the first that agree: it counted the copies within agree of each one, nine comparisons where one or two decide,
        at 250 readings a second; the same answer on 200,000 made-up sets of copies, 2026-12-18.)"""
        for i, v in enumerate(copies):
            if any(j != i and abs(v[0] - w[0]) <= agree and abs(v[1] - w[1]) <= agree and abs(v[2] - w[2]) <= agree
                   for j, w in enumerate(copies)):
                return list(v)
        return None

    def _ahead(self, pos, now, place):
        """pos, or where the game is taking Link once a fast travel's loading screen has begun (see AHEAD)."""
        where = self._k('AHEAD')
        v = None
        # (On a layout the app worked out, only once it is confirmed: the copy was taken for being equal to Link's
        # position at one moment, and is kept at the confirmation only if it went with him.)
        if where and pos and not (self.auto and (self.auto['state'] not in ('confirmed', 'kept') or self.auto['ahead_new'])):
            try:
                v = self._follow(where[0], [where[1]])
            except (OSError, TypeError, struct.error):
                v = None
        if not place(v) or max(abs(a - b) for a, b in zip(v, pos)) <= self.AHEAD_FAR:
            self.ahead_since = None
            return pos
        self.ahead_since = self.ahead_since or now
        return list(v) if now - self.ahead_since < self.AHEAD_FOR else pos

    # The four dragons, a table of four records 0x68 bytes apart, each with the dragon's position at the same place
    # (found by app/dragonscan.py: float triples moving along the dragons' rails), its rotation (3 x 3, row-major;
    # its third column is the way it faces, the rail's tangent) just before it, and its speed (5 units a second) just
    # after. Reached from two of the globals above; which record is which dragon is told by the rail it is on, which
    # it follows exactly (within 0.1 units).
    DRAGONS = [(0x3A75A40, [0x10, 0x5CC]), (0x3A757F0, [0x10, 0x5CC])]
    DRAGON_STRIDE, DRAGON_COUNT, DRAGON_REACH = autolayout.DRAGON_STRIDE, autolayout.DRAGON_COUNT, 120.0

    def dragons(self, rails):
        """[{'kind', 'pos'}] for each dragon found on its rail; rails: dragon_rails(). [] if the game is not
        attached or none is found."""
        if self.proc is None:
            return []
        for off, chain in self._k('DRAGONS') or []:
            try:
                a = self._global(off)
                a = self.proc.u64(a + chain[0]) if a else None
                b = self.proc.read(a + chain[1] - 0x24, self.DRAGON_STRIDE * self.DRAGON_COUNT) if a else None
            except (OSError, TypeError):
                b = None
            if not b:
                continue
            out = []
            for i in range(self.DRAGON_COUNT):
                f = struct.unpack_from('<13f', b, i * self.DRAGON_STRIDE)
                rot, pos, speed = f[:9], f[9:12], f[12]
                if not all(abs(v) < 1e5 for v in pos):
                    continue
                kind, d, name = min(((r['kind'], gameassets.rail_distance(pos, r['line']), r['name']) for r in rails),
                                    key=lambda x: x[1])
                if d <= self.DRAGON_REACH:
                    out.append({'kind': kind, 'pos': [round(v, 2) for v in pos], 'rail': name,
                                'forward': [round(rot[2], 4), round(rot[5], 4), round(rot[8], 4)],
                                'up': [round(rot[1], 4), round(rot[4], 4), round(rot[7], 4)],
                                'speed': round(speed, 3) if 0 <= speed < 100 else 0})
            if out:
                return out
        return []

    def support(self):
        """How the position is found in this run of the game: 'same' build as the addresses were found in, 'moved'
        (found again in this build's code), 'missing' (not found in its code), or 'unknown' before attaching."""
        return self.found if self.proc is not None else 'unknown'

    def _alive(self):
        """Whether the attached game is still running (STILL_ACTIVE)."""
        import ctypes
        import memprobe as mp
        code = ctypes.c_ulong()
        return bool(mp.k32.GetExitCodeProcess(self.proc.h, ctypes.byref(code))) and code.value == 259

    @staticmethod
    def _pids():
        return t.game_pids()


LIVE = Live()


# (re-entrant: what reads the game for a request may be asked from inside another reading that holds it)
LIVE_LOCK = threading.RLock()


LIVE_PERIOD = 0.004     # 250 reads a second; the game draws at most 240 frames a second

# The stamina's fall (Live.stamina), from the reader's own readings of it (at most 30 a second, livedata.MOMENT_PERIOD),
# each with the moment it was read. The game's HUD takes the fall of each frame it makes (100 to 144 a second on this PC,
# each a different length: 88 to 127 a second within a second and a half of a sprint, 2026-12-19), which no reading at
# 30 a second can see; what the readings give is the fall per second, over the readings of the last FALL_WINDOW seconds
# in which the stamina only fell. A reading falls in the middle of a frame or at its end, so the fall over two readings
# is off by up to a frame's length over their distance: a quarter over 33 ms at 110 frames a second (a sprint's 300 a
# second read as 195 to 376 two readings apart), 5% or less over the window (measured on a sprint read 20 times a second,
# 2026-12-19).
FALL_WINDOW = 0.2
# The readings kept for it: twice the window, so that a value held still before a fall is seen as held (stamina_fall).
FALL_KEPT = 2 * FALL_WINDOW
# A stamina that has not moved for this long has stopped falling (the HUD's stretch goes the first frame without a fall;
# two readings within one frame show no change while it still falls, at 30 frames a second one in three).
FALL_STOPPED = 0.05
# A fall of this much between two readings is one drop, not a run: the HUD's code (0x2129aa0 in 1.4.3) shows no stretch
# for a fall of 10 of its frames, 100 stamina, within one frame (unless its caller's flag is set, when it shows the
# longest for that one frame); a sprint takes 10 in a reading. A smaller drop at once (60) is a stretch of 10 on the
# HUD for that frame, and here for the FALL_STOPPED after it: the one place the card shows a stretch longer than the HUD.
FALL_DROP = 100.0
# The extra stamina the HUD's wheels show: two of 1,000 (its code sets their Gauge to min(extra, 2,000) / 10, 0x20eab54
# in 1.4.3), so a fall above it moves no wheel and shows no stretch.
EXTRA_SHOWN = 2000.0


def stamina_fall(hist):
    """How fast a stamina falls, per second, from readings [(time read, value)], oldest first: over the newest readings
    (at most FALL_WINDOW back) in which it only fell, each step less than FALL_DROP, from the first reading of its oldest
    value to the first reading of its newest; 0 while it rises, holds, or has not moved for FALL_STOPPED seconds. A value
    the stamina held for FALL_STOPPED or more is where a fall began, not part of it (from the next value's first reading;
    from its own last reading when no other comes before the newest): counted as falling time, its readings made a
    sprint's red stretch grow over the sprint's first 0.2 s, while the HUD shows it whole from the first frames (seen on
    the game, 2026-12-19). hist may reach further back than FALL_WINDOW (Live keeps FALL_KEPT), so that such a hold is
    still seen when only its last reading is inside the window."""
    if len(hist) < 2:
        return 0.0
    t_new, v_new = hist[-1]
    start = len(hist) - 1
    for i in range(len(hist) - 2, -1, -1):
        step = hist[i][1] - hist[i + 1][1]
        if t_new - hist[i][0] > FALL_WINDOW or step < 0 or step >= FALL_DROP:
            break
        start = i
    # (the first reading of the newest value: the fall's end, unless the value has held since for FALL_STOPPED)
    end = len(hist) - 1
    while end > start and hist[end - 1][1] == v_new:
        end -= 1
    # (the oldest value's readings, back past the window: held that long, the fall starts at the next value's first reading)
    first = last = start
    while first > 0 and hist[first - 1][1] == hist[start][1]:
        first -= 1
    while last < end and hist[last + 1][1] == hist[start][1]:
        last += 1
    if hist[last][0] - hist[first][0] >= FALL_STOPPED:
        start = last + 1 if last + 1 < end else last
    t0, v0 = hist[start]
    if v0 <= v_new or t_new - hist[end][0] >= FALL_STOPPED or hist[end][0] <= t0:
        return 0.0
    return (v0 - v_new) / (hist[end][0] - t0)
