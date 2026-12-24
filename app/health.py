"""Which live features work on the running game (the Status tab's list, live_health), what went wrong
with a reading (note_failure, kept for the report), and the experimental version's guide."""
import calendar
import json
import math
import os
import re
import threading
import time
import totkfmt as t        # noqa: E402
import appstate  # noqa: E402
import builds  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402


# ---- which live features work on the running game
#
# The live readings were found in one build of the game (1.4.3, the recomp's): its globals are found again by signature
# and the save's fields by name, but the offsets inside Link's object are that build's, and another game version moves
# them (1.0.0, tried 2026-11-11: one global of ten found, every offset elsewhere). So that such a game shows what it
# cannot do instead of a map that silently stays still, each reading is taken by itself (one that raises no longer
# drops the whole sample, Link's position with it), and live_health() says for each feature whether it works:
#   ok    it reads, and something independent of the reading agrees with it (two position chains agree; the transform's
#         place is Link's position; a field read by name was found by matching the player's save; Link stayed with his
#         horse while the riding word was set; the position jumped right after the warp word was set)
#   read  it reads, with nothing to check it against (yet)
#   wait  nothing to read at the moment (a loading screen, no save loaded)
#   off   it cannot be read on this game
#   bad   it reads, but the independent cue says otherwise, or the reading raised an error
# The cues are noted from the samples as they are taken (health_note), a few comparisons each, no reads of their own.
_FAILED = {}         # reading name -> (what went wrong: the error, its message and where, when), for the readings that raised


_HEALTH = {'pid': None, 'sample': None, 'pos': None, 'warp_on': 0.0, 'warp_ok': False, 'ride': None, 'riding_ok': False,
           'beside': None, 'riding_bad': False, 'dragons': (None, 0), 'rows': (0.0, None), 'got': set(), 'since': None,
           'cam0': None, 'cam_ok': False, 'map_prev': None, 'map_ok': False, 'loaded_since': None,
           # the last few fast travels the app made: what was asked, what the game was told and how it
           # ended. A player's report needs the last few of these, not a log (gamereport).
           'travel': []}


BLOCKED_AFTER = 30.0   # seconds a running game's memory may stay unreadable before the panel says it cannot be read


TRAVEL_SHOWN = 60.0    # seconds a fast travel that did not go through is still reported in its row


SETTLE = 10.0        # seconds with Link's position before a reading that never came counts as missing


# The same for the game's own save data (rupees and hearts, what is found, chests and signs): right after a save is
# loaded the game's data is not the shown save's yet (the app is still working out which slot is playing), and the
# search for the data repeats only every 30 s, so they can take half a minute to be there.
DATA_SETTLE = 45.0


CAMERA_TURN = 0.7071  # the camera confirmed once it has looked in two ways this far apart (cosine: 45 degrees)


FAILED_FOR = 5.0     # seconds a reading that raised counts as failing (the cached ones are tried once a second)


WARP_JUMP, WARP_WITHIN = 300.0, 20.0      # a fast travel: Link this far away within this long of the warp word


# Riding confirmed: the horse's record this near while Link goes this far from where the word came on. The record
# trails the horse by up to a second and a half (20 units at a gallop) where the horse's own position is not found
# (game 1.0.0): so not nearer than that.
RIDE_NEAR, RIDE_FAR = 30.0, 20.0


# Riding missed: the word off while Link goes this far with the horse this near, for this long, at this pace or more
# (units a second: he sprints at about 7, a horse canters at 12 and up), so that a whistled horse running after him
# on foot is not taken for a ride.
BESIDE_NEAR, BESIDE_FAR, BESIDE_FOR, BESIDE_PACE = 25.0, 80.0, 5.0, 9.5


def _try(name, fn, default=None):
    """fn(), or default if it raises: one reading gone wrong must not take the others with it. What raised is kept
    for the status list."""
    try:
        return fn()
    except Exception as e:
        note_failure(name, e)
        return default


def failure_text(e):
    '''An error as the status list and the report say it (applog.describe: its kind, message and line; the bare kind,
    "KeyError", was all there was before: audit 2026-11-17).'''
    import applog
    return applog.describe(e)


_LOGGED = {}         # reading name -> (text, when) last written to the log


def _log(text):
    """A line in the app's log: applog sends the program's output there."""
    print(text, flush=True)


def note_travel(key, name, out):
    """One fast travel the app asked the game for (livedata.travel_to), kept for the status row and the report and
    written to the log. The reason code is kept as fasttravel gave it and the player's words beside it: the words
    merge several codes into one sentence, and a problem has to be findable from the report. Kept across the game
    being restarted, with the game's pid on each: the attempts that led to a crash are the ones a report needs most,
    and an earlier version wiped them as the game went away (audit, 2026-12-02)."""
    entry = {'at': time.time(), 'pid': livegame.LIVE.pid, 'key': key, 'name': name, 'ok': bool(out.get('ok')),
             'code': out.get('code') or '', 'why': out.get('why') or '', 'detail': out.get('detail') or '',
             'ms': out.get('ms'), 'state': out.get('state'), 'map': out.get('map'), 'page': out.get('page')}
    _HEALTH['travel'] = (_HEALTH.get('travel') or [])[-19:] + [entry]
    if entry['ok']:
        how = 'went through in %.1f ms' % entry['ms'] if entry['ms'] is not None else 'went through'
    else:
        how = 'refused: ' + (entry['code'] or 'no reason given')
    if entry['map']:
        how += '; the open map: ' + entry['map']        # fasttravel._close_map: 'closed', or why it stayed
    if entry['page'] == 'kept':                         # (fasttravel._free_page; 'freed' is as it should be)
        how += "; the app's page stays in the game"
    if entry['detail']:
        how += ' (%s)' % entry['detail']
    # Printed, as every line of the log is (applog sends the program's output there). It was applog.note, which
    # takes an error to write the traceback of: called with the text alone it raised, the except below swallowed
    # that, and no travel ever reached the log (found 2026-12-07, a report showed the attempts and the log none).
    try:
        _log('fast travel to %s (%s) %s' % (key, name or 'no name', how))
    except Exception:           # noqa: BLE001 (the record must never be what fails a travel)
        pass


def note_failure(name, e):
    '''Keeps what went wrong with a reading for the status list (_FAILED), and writes it to the log with its traceback
    the first time and then at most once a minute while it stays the same (the readings run up to 250 times a second).'''
    text, now = failure_text(e), time.time()
    _FAILED[name] = (text, now)
    last = _LOGGED.get(name)
    if not last or last[0] != text or now - last[1] > 60:
        _LOGGED[name] = (text, now)
        import applog
        applog.note(f'reading {name!r} failed: {text}', e)


def stamina_state(got, types, settled, frame=None):
    """The status row of Link's stamina: (state, note). got: it was read in this run of the game; types: the game data
    types found (gamedata.GameData.types; a type looked for and not found is None there); settled: the data has had
    its time (DATA_SETTLE) since Link was first read; frame: the game's frame length's finder (frametime.FrameTime),
    which the wheel's red sprint stretch needs: one not found leaves the row read, not ok, and says why."""
    if got:
        if frame is not None and frame.state == 'missing':
            return 'read', ("Read by name from the game's own data (the Link card's wheel); the red stretch the HUD shows "
                            f"while Link sprints is not drawn: the game's frame length was not found ({frame.why})")
        if frame is not None and frame.state == 'found' and not frame.checked and frame.rejected:
            return 'read', ("Read by name from the game's own data (the Link card's wheel); the red stretch the HUD shows "
                            "while Link sprints is not drawn: what the game's frame length was found at did not pass its "
                            f"checks ({frame.rejected} readings refused)")
        return 'ok', "Read by name from the game's own data (the Link card's wheel)"
    if types is not None and 'Float' in types and not types['Float']:
        return 'off', "The game's own Float fields were not found, so the Link card shows no stamina"
    if settled:
        return 'off', "PlayerStatus.Stamina was not found in the game's own data, so the Link card shows no stamina"
    return 'wait', 'Nothing read yet'


def health_note(sample):
    """Notes what the sample shows about riding and warping (see above)."""
    hs, now = _HEALTH, time.time()
    if hs['pid'] != livegame.LIVE.pid:
        hs.update(pid=livegame.LIVE.pid, pos=None, warp_on=0.0, warp_ok=False, ride=None, riding_ok=False, beside=None,
                  riding_bad=False, got=set(), since=None, cam0=None, cam_ok=False, map_prev=None, map_ok=False,
                  loaded_since=None, jumps=0, pos_at=0.0)
        _FAILED.clear()
    hs['sample'] = sample
    pos, horse, riding = sample['pos'], sample['horse'], sample['riding']
    # What has been read at least once in this run of the game. Several readings are empty at times by design (the
    # camera looking straight down or through the scope, the map's name until two copies agree, the warp word before
    # Link exists), so one empty sample says nothing: only a reading that never came is missing.
    hs['got'].update(k for k in ('facing', 'camera', 'map', 'riding', 'warp', 'stamina') if sample[k] is not None)
    if sample['warp']:
        hs['warp_on'] = now
    # The map's name changing (into a shrine, or out of it) right after the warp word was on: two readings of the
    # game agree on an event. The camera looking two ways: it is something that moves around Link, as the camera does.
    where = sample['map']
    if where:
        if hs['map_prev'] and where != hs['map_prev'] and now - hs['warp_on'] < WARP_WITHIN:
            hs['map_ok'] = True
        hs['map_prev'] = where
    cam = sample['camera']
    if cam:
        hs['cam0'] = hs['cam0'] or cam
        if cam[0] * hs['cam0'][0] + cam[1] * hs['cam0'][1] < CAMERA_TURN:
            hs['cam_ok'] = True
    # A save is loaded when the game's own data has hearts or play time (the title screen's is empty), whether or not
    # Link's position can be read: if it cannot, on a game this long, the app does not know this version's layout.
    v = sample['vals']
    loaded = bool(v and ((v.get('hearts') or 0) > 0 or (v.get('playtime') or 0) > 0))
    hs['loaded_since'] = (hs['loaded_since'] or now) if loaded and not pos else None
    if not pos:
        hs['ride'] = hs['beside'] = None
        return
    hs['since'] = hs['since'] or now
    if hs['pos'] and math.dist(pos, hs['pos']) > WARP_JUMP:
        if now - hs['warp_on'] < WARP_WITHIN:
            hs['warp_ok'] = True
            livegame.LIVE.auto_proved('WARP')
        elif livegame.LIVE.auto and not hs['warp_on'] and now - hs.get('pos_at', 0.0) < WARP_WITHIN:
            # Link is suddenly far away, he was there until a moment ago (not a save loaded from the title screen,
            # where he is gone for longer), and the fast-travel word has never been on in this run of the game: on a
            # layout the app worked out by itself the word may be the other known one. The second time, since one
            # such jump may still be a save loaded from the game's own menu.
            hs['jumps'] = hs.get('jumps', 0) + 1
            if hs['jumps'] >= 2 and livegame.LIVE.auto_other('WARP'):
                hs['got'].discard('warp')
    hs['pos'], hs['pos_at'] = pos, now
    near = math.hypot(pos[0] - horse[0], pos[2] - horse[2]) if horse else None
    # Riding, and the horse where Link is, from where the word came on to RIDE_FAR further.
    if riding and near is not None and near < RIDE_NEAR:
        hs['ride'] = hs['ride'] or pos
        if math.dist(pos, hs['ride']) > RIDE_FAR:
            hs['riding_ok'], hs['riding_bad'] = True, False
            livegame.LIVE.auto_proved('RIDING')
    else:
        hs['ride'] = None
    # Not riding by the word, yet going a long way with the horse's record following him.
    if riding is False and near is not None and near < BESIDE_NEAR:
        hs['beside'] = hs['beside'] or (now, pos)
        took, went = now - hs['beside'][0], math.dist(pos, hs['beside'][1])
        if took > BESIDE_FOR and went > BESIDE_FAR and went / took > BESIDE_PACE and not hs['riding_ok']:
            hs['riding_bad'] = True
            if livegame.LIVE.auto and livegame.LIVE.auto_other('RIDING'):
                # A layout the app worked out by itself: the other known riding words are tried from here on.
                hs['riding_bad'], hs['beside'] = False, None
                hs['got'].discard('riding')
    else:
        hs['beside'] = None


# Official and experimental versions (asked 2026-11-13): the app is made and checked on the main recomp's game 1.4.3, and
# that is the one version it calls official. Every other game, version or recomp (UltraTears, 1.0.0, 1.1.0, 1.2.1,
# Weeping of the Empire, SkyboundTOTK, any other) is experimental: found in the game's own code and data, and confirmed
# by what the player does (the panel's steps, built from the rows' own confirmations), not by a table made for it.
OFFICIAL_GAME = 'TotK PC recomp'


GUIDE_VERSION = 1


# The recomp this app is made on is valentderah's totk-pc-recomp (github), and its folder says so: what its setup leaves
# there (totkfmt.made_by_setup), and, inside totk.exe, the paths of the author's source tree.
# Nothing offline can prove who made a folder (a copy of those files would pass), so the check asks for the setup's files
# besides the game's code being the measured 1.4.3 (the build id, `found == 'same'`), the program totk.exe and the
# folder's layout: a recomp that only runs the same game, with another folder layout, is experimental until its own row
# is made. The recomp's release number does not matter (asked 2026-11-14): it is only shown (the status list's Game row,
# the report), for finding a problem.
#
# The recomp's folder is a kit that builds the game's program from the player's own game, and its VERSION file names
# the kit, not always the program that runs (docs/RESEARCH.md "Game versions", "The recomp's VERSION and the program
# that runs", 2026-12-22). A release unpacked into the game's folder has VERSION at the top; a release's setup also
# copies itself into build-kit/ (the recomp's installer/layout.py KIT), whose VERSION is read where the top has none.
RECOMP_VERSION = re.compile(r'^\d+\.\d+\.\d+(\+[0-9a-f]{6,40})?$')
KIT_FILES = ('VERSION', os.path.join('build-kit', 'VERSION'))


_RECOMP_SEEN = {}


def kit_versions(folder):
    """The recomp's kit in folder: [(file, version text, the file's time)] for each of KIT_FILES that holds a version
    ("0.4.0+7a37fc3c"); a file that holds anything else (an installer that is not totk-pc-recomp's) is left out. Each
    file is read again only when its time or size changes."""
    out = []
    for name in KIT_FILES if folder else ():
        p = os.path.join(folder, name)
        try:
            st = os.stat(p)
            stamp = (st.st_mtime_ns, st.st_size)
            if _RECOMP_SEEN.get(p, (None, None))[0] != stamp:
                with open(p, encoding='utf8', errors='replace') as f:
                    text = f.read(200).strip()
                _RECOMP_SEEN[p] = (stamp, text if RECOMP_VERSION.match(text) else None)
        except (OSError, TypeError):
            continue
        if _RECOMP_SEEN[p][1]:
            out.append((name, _RECOMP_SEEN[p][1], st.st_mtime))
    return out


def recomp_version(folder):
    """The recomp's kit's version text ("0.4.0+7a37fc3c"; kit_versions, the folder's own file first), or None when the
    folder has no such file (a loose-file port, UltraTears)."""
    kits = kit_versions(folder)
    return kits[0][1] if kits else None


# What the recomp's setup built, in its own record (totk-install.json; the recomp's installer/state.py, format 1): each
# step's release and finish time, and the compile step's SHA-256 of the program and CPU level. The compile step's
# fingerprint holds the release (installer/steps.py Compile.key: the build writes VERSION into totk.exe, build_game.py
# rt_port_version), so every release's setup builds the program again: a program built by another release than the
# kit's means the kit was replaced and its setup has not built the program since. On this PC (2026-12-22) VERSION reads
# 0.5.3+63570a36 (written 2026-12-14) while totk.exe is 0.2.8+f469c5a's build of 2026-11-01, by its record and by the
# release written in it; the 1.2.1 folder has no VERSION, and its record and program name 0.4.0+7a37fc3c.
INSTALL_RECORD = 'totk-install.json'
# A record is about the program file when the file was written while the setup's compile step ran: the step links the
# program, copies it in (installer/steps.py replace_file keeps the link's time), hashes it, then records 'finished'
# (whole seconds, UTC) and 'seconds' (the step's length, to a tenth). The margin of 2 s takes in that tenth, a step of
# the clock during the build and the coarsest file times of a Windows file system (FAT's). Seen on this PC: both
# folders' programs written 0.15 s past their record's whole second (the main recomp's step took 303.7 s). A program
# outside the span is not said to be the record's build, nor to be another: a compile step run again over the same
# build copies in the program linked before it (Ninja links nothing new; the review of 2026-12-22, steps.py), so the row
# then gives the dates. The report's SHA-256 is the exact check (gamereport.program_scan).
FILE_TIME_STEP = 2.0
_RECORDS = {}


def install_record(folder):
    """The recomp's record of the program its setup built (INSTALL_RECORD's compile step): {'release', 'finished'
    (seconds since 1970, or None), 'seconds' (the step's length, or None), 'sha256', 'cpu', 'last' (the release whose
    setup last finished here)}; None without a record; {'why'} for a file this app does not read (another format is not
    guessed at). Read again only when the file's time or size changes (the status list asks every second), and at the
    next call after it could not be opened (the setup replacing it, a scanner holding it)."""
    if not folder:
        return None
    p = os.path.join(folder, INSTALL_RECORD)
    try:
        st = os.stat(p)
    except (OSError, TypeError):
        return None
    stamp = (st.st_mtime_ns, st.st_size)
    if _RECORDS.get(p, (None, None))[0] != stamp:
        try:
            with open(p, encoding='utf-8') as f:
                raw = f.read()
        except OSError as e:
            return {'why': f'unreadable ({type(e).__name__})'}
        _RECORDS[p] = (stamp, _read_record(raw))
    return _RECORDS[p][1]


def _read_record(raw):
    def text(v):
        return ' '.join(v.split())[:80] if isinstance(v, str) and v.strip() else None
    try:
        data = json.loads(raw)
    except ValueError as e:
        return {'why': f'unreadable ({type(e).__name__})'}
    if not isinstance(data, dict) or data.get('format') != 1:
        return {'why': f"format {data.get('format') if isinstance(data, dict) else 'unknown'}, this app reads 1"}
    steps = data.get('steps')
    step = steps.get('compile') if isinstance(steps, dict) else None
    if not isinstance(step, dict) or not text(step.get('release')):
        return {'why': 'it has no finished compile step'}
    try:
        finished = calendar.timegm(time.strptime(step.get('finished'), '%Y-%m-%dT%H:%M:%SZ'))
    except (TypeError, ValueError):
        finished = None
    seconds = step.get('seconds')
    return {'release': text(step['release']), 'finished': finished,
            'seconds': float(seconds) if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) else None,
            'sha256': text(step.get('exe_sha256')), 'cpu': text(step.get('cpu')), 'last': text(data.get('release'))}


def record_fits(rec, mtime):
    """Whether the program file written at mtime is the one rec's compile step wrote (see FILE_TIME_STEP)."""
    if not rec or 'release' not in rec or rec['finished'] is None or rec['seconds'] is None:
        return False
    return rec['finished'] - rec['seconds'] - FILE_TIME_STEP <= mtime <= rec['finished'] + 1 + FILE_TIME_STEP


def release_numbers(text):
    """A release's numbers, to put releases in order ("0.5.3+63570a36" and "0.1.0-dev+973c626": (0, 5, 3), (0, 1, 0)), or
    None for text of another form."""
    m = re.match(r'(\d+)\.(\d+)\.(\d+)', text or '')
    return tuple(int(x) for x in m.groups()) if m else None


def newer_than(release, built):
    """Whether release is a later one than built (both release texts); False where either has no numbers."""
    a, b = release_numbers(release), release_numbers(built)
    return bool(a and b and a > b)


def day_of(x, form='%Y-%m-%d'):
    """A file's or a record's time as text; a time Windows cannot put in local time (before 1970) is said, not raised."""
    try:
        return time.strftime(form, time.localtime(x))
    except (OSError, ValueError, OverflowError, TypeError):
        return 'an unknown day'


def program_build(exe):
    """The program of the game (exe: its path) and the recomp beside it, from the files' times and the recomp's own
    files: {'name', 'size', 'mtime', 'kits': kit_versions', 'record': install_record's, 'built': the release that built
    the program (the record's, when record_fits), 'kit': the kit to name beside it, 'behind': whether that kit came after
    the program}. Behind is a kit of a later release than the program's build: its setup would have built the program
    again (Compile.key), so it has not run here, or not that far. A kit of an earlier release is not: a release's setup
    writes only build-kit/ (installer/steps.py Kit), so a newer setup run from another folder leaves an older release
    unpacked at the top. With no record to go by, behind is a version file newer than the program. None when exe cannot
    be read. Four file times, and two small files kept by theirs: made for the status list every second (0.03 to 0.05 ms
    a call after the first on this PC's three game folders, 2026-12-22)."""
    try:
        st = os.stat(exe)
    except (OSError, TypeError, ValueError):
        return None
    folder = os.path.dirname(exe)
    kits = kit_versions(folder)
    rec = install_record(folder)
    built = rec['release'] if record_fits(rec, st.st_mtime) else None
    ahead = [k for k in kits if newer_than(k[1], built)] if built else [k for k in kits if k[2] > st.st_mtime]
    kit = max(ahead, key=lambda k: release_numbers(k[1]) if built else k[2]) if ahead else (kits[0] if kits else None)
    return {'name': os.path.basename(exe), 'size': st.st_size, 'mtime': st.st_mtime, 'kits': kits, 'record': rec,
            'built': built, 'kit': kit, 'behind': bool(ahead)}


def game_note(folder, exe):
    """The status list's Game row: the game, its folder and the program that runs (program_build), with the recomp's
    kit where it came after the program."""
    out = f"{(t.game_of(folder) or {}).get('name', 'Game')} in {folder}"
    b = program_build(exe) if exe else None
    if not b:
        return out
    day = day_of(b['mtime'])
    kit, rec = b['kit'], b['record']
    if b['built']:
        out += f"; {b['name']} was built by the recomp's {b['built']} on {day}"
        if b['behind']:
            out += f": the recomp was updated to {kit[1]} without building it again (its setup does that)"
        return out
    # (the dates only, where no record says the program is its build: see FILE_TIME_STEP)
    out += f"; {b['name']} of {day}"
    if kit and b['behind']:
        out += f", older than the recomp's version file ({kit[1]} of {day_of(kit[2])})"
    if rec and 'release' in rec:
        out += f"; the recomp's setup built {rec['release']}" + (f" on {day_of(rec['finished'])}" if rec['finished'] else '')
    if kit and not b['behind']:
        out += f"; the recomp's version file says {kit[1]}"
    return out


def is_official():
    # (the program's name too: a folder of loose files is named 'TotK PC recomp' by game_of whatever port it holds, and what
    # the recomp's setup leaves)
    return (livegame.LIVE.found == 'same' and bool(livegame.LIVE.folder) and getattr(livegame.LIVE, 'exe_name', '') == 'totk.exe'
            and (t.game_of(livegame.LIVE.folder) or {}).get('name') == OFFICIAL_GAME
            and t.made_by_setup(livegame.LIVE.folder))


# The experimental version's steps: (key, what to do, the status row that confirms it, whether it is optional). A step is
# done when its row says 'ok', which the game's own readings set when the player does it (nothing new is detected here).
GUIDE_STEPS = [
    ('pos', 'Load a save and stand in the world', 'pos', False),
    ('walk', 'Walk a few steps', 'build', False),
    ('camera', 'Turn the camera around Link', 'camera', False),
    ('shrine', 'Go into a shrine and come out again', 'map', False),
    ('ride', 'Get on your horse and ride a little', 'riding', True),
    ('travel', 'Fast travel somewhere far away', 'warp', False),
]


_GUIDE_LOCK = threading.Lock()       # (live_health runs on the sampler's thread, the report's and the panel's too)


def _guide_file():
    """The kept steps, {'version', 'builds': {build id: [step keys]}}; anything not of that shape is an empty record."""
    try:
        with open(appstate.GUIDE_FILE, encoding='utf-8') as f:
            data = json.load(f)
        kept = data.get('builds') if isinstance(data, dict) and data.get('version') == GUIDE_VERSION else None
        if not isinstance(kept, dict):
            return {'version': GUIDE_VERSION}
        return {'version': GUIDE_VERSION, 'builds': {k: [x for x in v if isinstance(x, str)] for k, v in kept.items()
                                                      if isinstance(k, str) and isinstance(v, list)}}
    except (OSError, ValueError, AttributeError):
        return {'version': GUIDE_VERSION}


def guide_of(rows):
    """The experimental version's steps from the status rows: [{'key', 'label', 'state', 'note', 'optional', 'row',
    'rowLabel'}] (row: the key and label of the status row the step confirms, which the page names beside it), state 'ok'
    (confirmed now), 'earlier' (confirmed in an earlier session on this build: counts as done, though the row itself is
    still its own), 'todo', or 'off' (cannot be confirmed here: the row says why). None for the official version."""
    if is_official():
        return None
    by = {r['key']: r for r in rows}
    # (kept only for a build that is told by its id or its measured row's name: 'moved', or an id that could not be read,
    # would be one key for builds that are not alike)
    build = (livegame.LIVE.auto or {}).get('build') or livegame.LIVE.build
    with _GUIDE_LOCK:
        return _guide_steps(by, build)


def _guide_steps(by, build):
    saved = _guide_file()
    # (a version that got its measured row since, as 1.1.0 on 2026-12-24: what the player did while the app worked its
    # layout out was kept under the build id, and stays done)
    ids = [build] + [b['id'].hex() for b in builds.BUILDS if b['name'] == build]
    mine = {key for i in ids for key in (saved.get('builds') or {}).get(i, [])} if build else set()
    out, changed = [], False
    for key, label, row_key, optional in GUIDE_STEPS:
        r = by.get(row_key)
        if r is None or key == 'walk' and livegame.LIVE.found != 'auto':
            continue          # (walking only confirms a layout the app worked out itself)
        if r['state'] == 'ok':
            state, note = 'ok', ''
            if build and key not in mine:
                mine.add(key)
                changed = True
        elif r['state'] in ('off', 'bad'):
            state, note = 'off', r['note']          # (a row that is not working now is not done, whatever was confirmed before)
        elif key in mine:
            state, note = 'earlier', 'Confirmed in an earlier session'
        else:
            state, note = 'todo', ''
        if key == 'travel' and state in ('ok', 'earlier'):
            ld = by.get('load')
            note = (note + '; ' if note else '') + ("the loading screen's own timing is read" if ld and ld['state'] == 'ok'
                                                     else "timed from Link's jump (approximate)")
        out.append({'key': key, 'label': label, 'state': state, 'note': note, 'optional': optional,
                    'row': row_key, 'rowLabel': r['label']})
    if changed:
        try:
            saved.setdefault('builds', {})[build] = sorted(mine)
            t.write_json(appstate.GUIDE_FILE, saved)
        except OSError:
            pass          # (not kept: the steps show as todo again next time)
    return out


def played_note(played, how, info):
    """The status row's words for the slot the game plays and how it is known (livedata.played_check), or None while
    none is known. A guess names the other slots that could be it (match_slot's candidates the game's path does not rule
    out)."""
    if played is None or not how:
        return None
    if how == 'wrote':
        return f'Slot {played}: the game saved it last'
    if how == 'loaded':
        return f'Slot {played}: the game loaded it'
    if how == 'path':
        return f"Slot {played}: the only save the game's own Hero's Path goes on from"
    info = info or {}
    why, named, then = info.get('why'), info.get('named'), 'the next save or load in the game settles it'
    if why == 'later':
        return (f'Slot {played} is a guess: the game names slot {named} as the save it loaded, and slot {played}, saved '
                f'in this run of the game, may have come after that load; {then}')
    if why == 'further':
        return (f"Slot {played} is a guess: the game names slot {named} as the save it loaded, but its Hero's Path goes "
                f"on from slot {played}'s, a later point (the game may have loaded it again, or Link stood where it was "
                f"made); {then}")
    others = sorted({c['slot'] for c in info.get('cands', []) if c['on'] is not False and c['slot'] != played})
    alike = f" (slot{'s' if len(others) > 1 else ''} {', '.join(map(str, others))} could be it too)" if others else ''
    return f'Slot {played} is a guess{alike}: the game has not said which save it plays; {then}'


def live_health():
    """{'running', 'problems', 'rows': [{'key', 'label', 'state', 'note'}], 'official', 'guide'}: each live feature's state
    on the running game (see above), made at most once a second; 'problems' counts the off and bad ones; 'guide' the
    experimental version's steps (guide_of), None on the official one."""
    now = time.time()
    when, made = _HEALTH['rows']
    if made is not None and now - when < 1.0:
        return made
    hs, sample = _HEALTH, _HEALTH['sample']
    rows = []
    # Set once it is known that Link is not in the game yet (the title screen or a loading screen on a build the app
    # knows): nothing of the world can be read then, so a failure or a missing reading is not reported until he is.
    no_link = []
    # Set when Link's position is known not to be readable on this game: every row then says so at once.
    unsupported = []
    # Right after a save loads the game is still building its world, and any reading can fail or be empty for a while
    # (seen on the main recomp and UltraTears, 2026-11-12: rupees, what is found, chests, dragons), so no reading that
    # depends on Link counts as missing or failed until he has been there for DATA_SETTLE seconds. What is certain
    # at once is not held back: the build's own list of what it lacks, and a riding mark that stayed off for a long ride.
    long_enough = hs['since'] is not None and now - hs['since'] > DATA_SETTLE

    def row(key, label, state, note, reading=None):
        err = _FAILED.get(reading or key)
        if err and now - err[1] < FAILED_FOR:
            state, note = 'bad', f'Reading it failed ({err[0]})'
        if state in ('off', 'bad') and key not in ('game', 'build', 'pos') and not unsupported \
                and note not in livegame.LIVE.missing.values() and not note.startswith('Link went a long way'):
            if no_link:
                state, note = 'wait', 'Waiting for Link (the game is at its title screen or loading)'
            elif not long_enough:
                state, note = 'wait', "Still looking for it in the game's data"
        rows.append({'key': key, 'label': label, 'state': state, 'note': note})

    if livegame.LIVE.proc is None or not sample or hs['pid'] != livegame.LIVE.pid:
        made = {'running': livegame.LIVE.proc is not None, 'problems': 0, 'rows': []}
        _HEALTH['rows'] = (now, made)
        return made
    import memprobe as mp
    exe = mp.exe_path(livegame.LIVE.pid) or ''
    if livegame.LIVE.folder:
        row('game', 'Game', 'ok', game_note(livegame.LIVE.folder, exe))
    else:
        row('game', 'Game', 'bad', f"Running from a folder whose game files the app does not know ({os.path.dirname(exe)}); "
            f"the saves and the map shown are those of {appstate.game_root() or 'no game'}")
    sig = livegame.LIVE.sig
    if livegame.LIVE.found == 'same':
        row('build', 'Game build', 'ok', 'The build the live readings were made with')
    elif livegame.LIVE.found == 'profile':
        row('build', 'Game build', 'ok', f'{livegame.LIVE.build}: the layout measured for it')
    elif livegame.LIVE.found == 'auto':
        auto = livegame.LIVE.auto or {}
        which = f"a game version the app has no table for (build {(auto.get('build') or 'unknown')[:8]})"
        state = auto.get('state')
        if state in ('confirmed', 'kept'):
            row('build', 'Game build', 'ok', f'{which[0].upper()}{which[1:]}: the app worked out its layout from the '
                'running game, and Link moving confirmed it' + (' (in an earlier session)' if state == 'kept' else ''))
        elif state == 'found':
            row('build', 'Game build', 'read', f'{which[0].upper()}{which[1:]}: the app worked out its layout from the '
                'running game; confirmed once Link walks a few steps')
        else:
            row('build', 'Game build', 'wait', f'{which[0].upper()}{which[1:]}: the app is working out its layout from '
                'the running game (it needs a save loaded, with Link in the world)')
    elif not sig['code']:
        row('build', 'Game build', 'off', "This game's code could not be read, so nothing was looked for in it")
    else:
        lost = sig['total'] - sig['direct'] - sig['guessed']
        parts = [f"{sig['direct']} of {sig['total']} places found in its code"]
        if sig['guessed']:
            parts.append(f"{sig['guessed']} only estimated")
        if lost:
            parts.append(f'{lost} not found')
        # Every global that has a signature found by it: the build is known as well as it can be (the rest are
        # estimates, which the readings' own checks then confirm or not).
        row('build', 'Game build', 'read' if sig['direct'] >= sig['signed'] else 'off', 'Another build: ' + ', '.join(parts))
    pos = sample['pos']
    known_build = livegame.LIVE.found in ('same', 'profile', 'auto') or livegame.LIVE.found == 'moved' and sig['direct'] >= sig['signed']
    # A layout that is still being worked out gets three searches (AUTO_RETRY apart) with a save loaded before the app
    # says it cannot find Link on this version.
    settle = 3.5 * livegame.LIVE.AUTO_RETRY if livegame.LIVE.found == 'auto' else SETTLE
    if pos:
        row('pos', "Link's position", 'ok', 'Two separate readings of it agree')
        lack = None
    elif livegame.LIVE.seen is not None:
        row('pos', "Link's position", 'wait', 'Not right now (a loading screen or the title screen)')
        lack = ('wait', 'Waiting for Link')
        no_link.append(1)
    elif known_build and not (hs['loaded_since'] and now - hs['loaded_since'] > settle):
        auto = livegame.LIVE.auto if livegame.LIVE.found == 'auto' else None
        if auto and now - auto['since'] > 60 and 'data' not in ((auto['layout'] or {}).get('found') or ()):
            # Whether a save is loaded is told by the game's own data, which the search has not found either (no save
            # on disk to know it by, or a game that keeps it otherwise): the app cannot tell the title screen from a
            # version it cannot read, and says both.
            row('pos', "Link's position", 'wait', "Not yet: load a save in the game. The app has not found this "
                "version's save data either: if Link is already walking around, live tracking does not work with it")
        else:
            row('pos', "Link's position", 'wait', 'Not yet: load a save in the game')
        lack = ('wait', 'Waiting for Link')
        no_link.append(1)
    elif known_build:
        # The game's data says a save is loaded, and Link's position still cannot be read: not the title screen.
        row('pos', "Link's position", 'off', "Not found in this game version, though a save is loaded: the app "
            + ("could not work out where this version keeps it" if livegame.LIVE.found == 'auto' else
               "does not know where this version keeps it"))
        lack = ('off', "Needs Link's position")
        unsupported.append(1)
    else:
        row('pos', "Link's position", 'off', 'Not found in this game build')
        lack = ('off', "Needs Link's position")
        unsupported.append(1)

    # A reading that has come at least once in this run works; one that never came is missing once Link has been
    # there for SETTLE seconds, and is waited for until then.
    got = hs['got']
    settled = hs['since'] is not None and now - hs['since'] > SETTLE
    missing = ('off', 'Not found in this game build') if settled else ('wait', 'Nothing read yet')

    def absent(key):
        """The state of a feature that has not been read: its profile's reason where the build has none."""
        return ('off', livegame.LIVE.missing[key]) if key in livegame.LIVE.missing else missing

    def needs_link(key, label, state, note, reading=None):
        row(key, label, *(lack or (state, note)), reading=reading)

    needs_link('facing', 'The way Link faces', *(('ok', 'Its place is his position') if 'facing' in got else missing))
    needs_link('camera', 'The camera', *(('ok', 'Confirmed: it turned round Link') if hs['cam_ok']
                                          else ('read', 'Reads; confirmed once you turn the camera') if 'camera' in got
                                          else absent('camera')))
    needs_link('map', 'Which map Link is on', *(('ok', f"Confirmed: it changed with the shrine ({sample['map']})") if hs['map_ok']
                                                 else ('read', f"Reads ({sample['map']}); confirmed the next time Link enters "
                                                       'or leaves a shrine') if 'map' in got else missing))
    if hs['riding_bad']:
        needs_link('riding', 'Riding', 'bad', "Link went a long way with his horse while the game's riding mark stayed off")
    elif 'riding' not in got:
        needs_link('riding', 'Riding', *missing)
    elif hs['riding_ok']:
        needs_link('riding', 'Riding', 'ok', 'Confirmed: Link rode with his horse under him')
    else:
        needs_link('riding', 'Riding', 'read', 'Reads; confirmed the next time Link rides')
    if 'warp' not in got:
        needs_link('warp', 'Fast travel', *missing)
    elif hs['warp_ok']:
        row('warp', 'Fast travel', 'ok', 'Confirmed: Link travelled')
    else:
        row('warp', 'Fast travel', 'read', 'Reads; confirmed at the next fast travel')
    # The loading screen's own frame counters (loadingfade.py): what makes a fast travel's animations exact. Without
    # them they are timed from Link's jump, which is approximate (and the build is experimental for that).
    ld = livegame.LIVE.loading
    if ld is not None:
        if ld.status == 'unsupported' or ld.status == 'looking' and settled:
            row('load', 'Fast travel timing', 'off', f"Not read in this game version, so fast travel is timed from "
                f"Link's jump (approximate): {ld.why}")
        elif ld.unmatched and not ld.confirmed:
            row('load', 'Fast travel timing', 'off', f"Not read in this game version, so fast travel is timed from "
                f"Link's jump (approximate): {ld.why}")
        elif ld.confirmed:
            row('load', 'Fast travel timing', 'ok', "Confirmed: the loading screen's own frame counters")
        elif ld.status == 'ready':
            row('load', 'Fast travel timing', 'read', 'Found; confirmed at the next fast travel')
        else:
            row('load', 'Fast travel timing', 'wait', "Looking for the loading screen in the game's code")
    # Fast travel from the app's own map: only the game versions the whole of it was measured on offer it (1.4.3, 1.2.1,
    # 1.1.0 and 1.0.0), because what makes it safe is read per build, not found by signature (docs/RESEARCH.md "Fast travel
    # from the app (route A)", "Travel on game 1.2.1, 1.1.0 and 1.0.0"), on any recomp whose program has what it needs. The
    # row says why it is not on offer where it is not, in the words the page's cards use; the report has the reason's own code
    # beside it (gamereport.game_report).
    import fasttravel
    # Lent livegame's own process (this runs with its lock held, once a second): finding the game afresh cost
    # 8.8 ms a time against 0.07 ms this way, measured 2026-12-02. The default is a refusal, not None: this decides
    # whether the page offers Travel at all, so a reading that went wrong must leave it off rather than on.
    live = livegame.LIVE
    why = _try('travel', lambda: fasttravel.why_not(live.pid, live.proc, live.base),
               'The app could not tell whether it can drive this game')
    made = _HEALTH.get('travel') or []
    recent = made[-1] if made and now - made[-1]['at'] < TRAVEL_SHOWN else None
    done = [a for a in made if a['ok']]
    # The row stays 'ok' while Travel is on offer whatever the last attempt did: the page offers Travel by this row,
    # and an earlier version turned it to 'read' for a minute after one refusal -- which hid the very button the
    # refusal told the player to press again (audit, 2026-12-02).
    if why:
        row('travel', 'Fast travel from the map', 'off', livedata.PLAIN.get(why, why[0].upper() + why[1:]))
    elif recent and not recent['ok']:
        row('travel', 'Fast travel from the map', 'ok', 'Ready; the last one did not go through: %s' % recent['why'])
    elif recent and recent.get('map') not in (None, 'closed', 'the map was no longer open on its own'):
        # the travel went with the game's map open, and the map did not close the way the game closes it
        row('travel', 'Fast travel from the map', 'ok', "Ready; Link travelled, but the game's map did not close by "
            "itself (%s): close it with the game's own button" % recent['map'])
    elif done:
        # (the sentinel says the game's own travel code ran with what the app gave it; that the loading screen
        # followed is what the player sees, and the status list does not claim it here)
        row('travel', 'Fast travel from the map', 'ok', '%d asked for; the last was %s' % (len(done), done[-1]['name']))
    else:
        row('travel', 'Fast travel from the map', 'ok', "Ready: from a shrine's or a lightroot's card")
    # The places Link is in, from the game's own location manager (places.py): without it the Link card names the nearest
    # region label instead (an estimate), so a build that cannot be read for it is shown but not counted.
    pl = livegame.LIVE.places
    if pl is not None:
        if pl.status == 'unsupported' or pl.status == 'looking' and settled and not pl.searching and pl.tried:
            row('place', 'Place Link is in', 'off', f"Not read in this game version, so the Link card names the nearest "
                f"region label (an estimate): {pl.why}")
        elif pl.status == 'ready' and not pl.names:
            row('place', 'Place Link is in', 'off', "The game's place names could not be read, so the Link card keeps the "
                f"nearest region label (an estimate){': ' + pl.names_why if pl.names_why else ''}")
        elif pl.status == 'ready' and pl.seen:
            row('place', 'Place Link is in', 'ok', "Confirmed: the game's own list of the places Link is in (towns, caves, shrine doors)")
        elif pl.status == 'ready':
            row('place', 'Place Link is in', 'read', 'Found; confirmed when Link stands in a town, a cave or at a shrine door')
        else:
            row('place', 'Place Link is in', 'wait', "Looking for the game's location manager")
    # The game's own area grid (areagrid.py): names the region line of the Link card; without it the nearest region label
    # (an estimate) does, so a build that cannot be read for it is shown but not counted.
    ag = livegame.LIVE.areagrid
    if ag is not None:
        if ag.status == 'unsupported':
            row('area', 'Map area Link is in', 'off', f"Not read in this game version, so the Link card names the nearest "
                f"region label (an estimate): {ag.why}")
        elif ag.status == 'ready':
            row('area', 'Map area Link is in', 'ok', "The game's own area grid names it (exact)")
        else:
            row('area', 'Map area Link is in', 'wait', "Reading the game's area grid")
    # The save's fields read by name: found by matching the player's save, which is their check.
    # Like the readings above, they are missing only once Link has been there for a while (on the title screen the
    # game's data is not the save's yet, and the first second after attaching nothing has been looked for).
    gd = livegame.LIVE.gd
    types = gd.types if gd is not None and gd.p is livegame.LIVE.proc else None
    labels = (('data', 'Rupees, hearts, horse, quest, medallions'), ('done', 'What is found, as it happens'),
              ('flags', 'Chests and signs, as they happen'))
    found_for = hs['since'] is not None and now - hs['since'] > DATA_SETTLE
    rows_before = len(rows)
    if lack or not settled:
        for key, label in labels:
            row(key, label, *(lack or ('wait', 'Nothing read yet')), reading={'data': 'vals'}.get(key, 'done'))
    elif types is None:
        for key, label in labels:
            row(key, label, 'off', "The game's own save data was not found")
    else:
        lost = any(k in types and not types[k] for k in ('Int', 'UInt', 'Vector3', 'Vector3Array', 'IntArray'))
        row('data', 'Rupees, hearts, horse, quest, medallions',
            *(('off', "Not found in this game's memory") if lost
              else ('ok', "Read by name from the game's own save data") if sample['vals'] else ('wait', 'Nothing read yet')),
            reading='vals')
        no_flags = any(k in types and not types[k] for k in ('Bool', 'Enum'))
        # The last comparison with the shown save (live_done, every 20 s): only a recent one that failed counts.
        when_checked, _, agreed = livedata._DONE['checked']
        differs = not agreed and now - when_checked < 30 and livedata._DONE.get('agree')
        if sample['dv'] is not None:
            row('done', 'What is found, as it happens', 'ok', "The game's data agrees with the save shown")
        elif no_flags:
            row('done', 'What is found, as it happens', 'off', "Not found in this game's memory: the map shows the save")
        elif differs:
            a = livedata._DONE['agree']
            row('done', 'What is found, as it happens', 'off',
                f"The game's data is not the save shown ({a[0]:,} of {a[1]:,} flags agree): the map shows the save")
        else:
            row('done', 'What is found, as it happens', 'wait', 'Nothing read yet')
        row('flags', 'Chests and signs, as they happen',
            *(('ok', "Read from the game's own table of them") if types.get('Bool64bitKey')
              else ('off', "Not found in this game's memory: the map shows the save") if no_flags or sample['dv'] is not None
              else ('wait', 'Nothing read yet')),
            reading='done')
    # Not found in the game's data counts as missing only after DATA_SETTLE seconds: before, it is still being looked for.
    if not found_for:
        for r in rows[rows_before:]:
            if r['state'] == 'off':
                r['state'], r['note'] = 'wait', "Still looking for it in the game's data"
    # The save the game plays (livedata.played_check, savestate.match_slot): the game's word for it, or a guess.
    st = appstate.STATE
    how = getattr(st, 'played_how', None)
    note = played_note(getattr(st, 'played', None), how, getattr(st, 'match_info', None))
    if note:
        row('save', 'The save the game plays', 'read' if how == 'guess' else 'ok', note)
    elif lack is None and settled:
        row('save', 'The save the game plays', 'wait', 'Not known yet: the newest save is shown')
    # Link's stamina, read by name (livegame.Live.stamina: PlayerStatus.Stamina, a field the game does not save, read
    # with gamedata.get_unsaved): the Link card's wheel. A stamina read once in this run of the game counts (a reading
    # is empty by design while Link is not in the world); one never read is missing once the data has had its time.
    needs_link('stamina', "Link's stamina", *stamina_state('stamina' in got, types, found_for, livegame.LIVE.frametime))
    if 'dragons' in livegame.LIVE.missing:
        row('dragons', 'Dragons', 'off', livegame.LIVE.missing['dragons'])
    elif hs['dragons'][0] == livegame.LIVE.pid:
        n = hs['dragons'][1]
        # The first scans after a save loads find none while the game is still building its world (seen on the main
        # recomp and UltraTears, 2026-11-12), so none counts as missing only once Link has been there for a while.
        row('dragons', 'Dragons', *(('ok', f'{n} found on their paths') if n
                                    else ('off', 'None found on their paths') if found_for
                                    else ('wait', "Still looking for them in the game's data")))
    # ('Fast travel timing' is shown but not counted: a build that cannot be read for it still plays the travel, from
    # Link's jump, which is what the app did before the counters; asked 2026-11-13)
    # ('travel' is not counted either: a game the app does not drive is not a problem with the game's reading.)
    # ('save' is counted only when the check itself failed: a guessed slot is 'read', not a problem.)
    made = {'running': True, 'problems': sum(r['state'] in ('off', 'bad') and r['key'] not in ('load', 'place', 'area', 'travel') for r in rows), 'rows': rows,
            'official': is_official(), 'guide': guide_of(rows)}
    _HEALTH['rows'] = (now, made)
    return made
