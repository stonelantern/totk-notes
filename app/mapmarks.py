"""The map's stamps and pins, and the Autobuild put-in, in the running game: read and written by the
fields' names on any build (after write_proof) or at the places measured on 1.4.3; the ground's heights the pins
are placed at."""
import glob
import math
import os
import struct
import threading
import time
import zlib
import totkfmt as t        # noqa: E402
import save as S           # noqa: E402
import livestamps                   # noqa: E402
import appstate  # noqa: E402
import health  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402
import savefields  # noqa: E402


# A pin has no layer of its own, only a height: the game's three layers by height. The game's map puts a pin it sets on
# the ground there, from the map's height maps (`UI/Map/HeightMap/<G|S|U>_<col>-<row>.bhtmp`, one per map tile and
# layer: a 16-byte header (100, 100, 0, 0), then 100 x 100 (height, ground) float pairs, rows by z, one per 10 x 10
# units, ground 1 where there is ground and 0 where not, as over the sky's open air): the height of the cell the pin
# falls in, as is. Checked on a pin set on the game's map (120.0828 at -881.01, -730.32, the cell's value to every
# digit). The scope instead puts a pin where Link's view meets the world.
#
# Where the game's map takes a pin (its code, game 1.4.3, read 2026-12-19: the map screen at main+0x215ad5c, docs/
# RESEARCH.md "Where a pin can go"): it reads the shown layer's height map cell under the map's cursor, and the cursor's
# spot takes a pin only if the cell has ground and the game's own layer of that point (the cell's height there:
# main+0x401ad0) is the layer shown. So no pin goes on the Depths' black areas (no ground: 47% of the Depths' cells) nor
# over the sky's open air (98% of the sky's), which the player saw refused (2026-12-19). That layer function counts a
# point in the Depths when (A - y) / B > 0.5, with A and B the game's own -40 and 50 (read on the running game,
# 2026-12-19): below DEPTHS_BELOW. Between the surface and the sky it compares y with a height grid the game builds
# at run time (main+0x402180: the surface when y < H - 90, H the larger of a 500-unit grid and 150 + a 100-unit
# grid of the place's heights), which the app does not read yet: there a pin's layer is the nearest ground
# (pin_layer), exact for every pin the game's map sets (on its own layer's ground), and pin_spot checks only the Depths
# half: a pin the app sets on sky ground the game gives to the surface (below H - 90) is not refused yet.
DEPTHS_BELOW = -65.0


# The game takes a pin away once Link has reached it: within 20 m of him across (a cylinder: the radius is the same at
# every height) and from 25 m below his feet to 30 m above. Measured on the running 1.4.3 game, 2026-11-14, by
# bisection: a Red pin written at an offset from a standing Link (the app's own pin writer, both copies), read back
# 0.25 s later; gone means its colour was back to Invalid. Each edge was narrowed to under 0.01 m (the offsets are
# float32 numbers, so the last digit is theirs): across 20.00 m along +x, -x, +z, -z and a diagonal, and at 20.00 m at
# heights of -20, -10, +10, +20, +24 and +27 m; straight above 30.00 m; straight below -25.00 m. (The first
# measurement, 2026-11-13, had only tried a few offsets and took the 28 m it had tried for the edge.) A pin asked for
# inside that is not written (marks_change): it would be gone before the game's map could show it.
# (across, lowest, highest) from Link's feet. The game's own code for it was looked for (the pin array's hash is not in
# the program, the constants 20, 25 and 30 as distances were not found together) and not found; these are the game's
# behaviour measured to its resolution, round numbers that are almost certainly the code's own.
PIN_REACHED = (20.0, -25.0, 30.0)


HEIGHT_LAYER = {'surface': 'G', 'sky': 'S', 'depths': 'U'}


# The game's map: 12 x 10 sections of 1000 units from (-6000, -5000), the grid of its own height maps (UI/Map/HeightMap/
# <layer>_<col>-<row>, map_height) and tiles (web/core.js X0, Z0, SECTION). A stamp or pin is only placed inside it.
MAP_X0, MAP_Z0, MAP_SECTION, MAP_COLS, MAP_ROWS = -6000.0, -5000.0, 1000.0, 12, 10


_MARKS = None


_HEIGHTS = {}


def map_height(layer, x, z, romfs=None):
    """The ground's height under (x, z) on a layer as the game's map has it (see DEPTHS_BELOW), or None. romfs: the game's
    files where the caller has them listed (a new listing takes 0.7 s: the first run's importer passes its own)."""
    if not (math.isfinite(x) and math.isfinite(z)):
        return None
    col, row = int((x - MAP_X0) // MAP_SECTION), int((z - MAP_Z0) // MAP_SECTION)
    if not (0 <= col < MAP_COLS and 0 <= row < MAP_ROWS) or layer not in HEIGHT_LAYER:
        return None
    key = (HEIGHT_LAYER[layer], col, row)
    if key not in _HEIGHTS:
        try:
            b = (romfs or (appstate.TILES.r if appstate.TILES else t.RomFS())).read(f'UI/Map/HeightMap/{key[0]}_{col:02d}-{row:02d}.bhtmp.zs')
            w, h = struct.unpack_from('<II', b, 0)
            _HEIGHTS[key] = (w, h, b)
        except (OSError, KeyError, struct.error, ValueError):
            _HEIGHTS[key] = None
    if _HEIGHTS[key] is None:
        return None
    w, h, b = _HEIGHTS[key]
    i = min(h - 1, int((z + 5000 - 1000 * row) * h / 1000))
    j = min(w - 1, int((x + 6000 - 1000 * col) * w / 1000))
    height, ground = struct.unpack_from('<2f', b, 16 + 8 * (i * w + j))
    return height if ground > 0.5 else None


def height_tile(layer, col, row):
    """The ground heights of one map tile (1000 x 1000 units) as 100 x 100 little-endian float32 (rows by z, 10 units a
    cell), NaN where the layer has no ground, or None; for the app's on-foot route search (focus.js). Uses map_height's
    cache of the raw tiles."""
    if layer not in HEIGHT_LAYER or not (0 <= col < 12 and 0 <= row < 10):
        return None
    map_height(layer, col * 1000 - 6000 + 1, row * 1000 - 5000 + 1)          # loads the tile into _HEIGHTS
    e = _HEIGHTS.get((HEIGHT_LAYER[layer], col, row))
    if e is None:
        return None
    w, h, b = e
    out = bytearray(4 * w * h)
    for k in range(w * h):
        height, ground = struct.unpack_from('<2f', b, 16 + 8 * k)
        struct.pack_into('<f', out, 4 * k, height if ground > 0.5 else float('nan'))
    return bytes(out)


def ground_layer(pos, romfs=None):
    """The layer a thing standing at pos is on: the one whose ground (map_height) is nearest its height; by height
    alone where no layer has ground there."""
    x, y, z = pos
    best = None
    for layer in ('sky', 'surface', 'depths'):
        g = map_height(layer, x, z, romfs)
        if g is not None and (best is None or abs(y - g) < best[0]):
            best = (abs(y - g), layer)
    if best and best[0] < 150:
        return best[1]
    return 'depths' if y < -150 else 'sky' if y >= 950 else 'surface'


def medallion_spots(places, placed):
    """[{pos, layer, i}] of the Travel Medallions placed (MEDALLIONS, MEDALLION_SET), or None if unknown. `i` is the
    medallion's index in the game's arrays, which its travel is asked for by (livedata.travel_to, key Medallion<i>)."""
    if places is None or placed is None or isinstance(places, tuple) or isinstance(placed, tuple):
        return None
    return [{'pos': [round(c, 1) for c in p], 'layer': ground_layer(p), 'i': i}
            for i, (p, s) in enumerate(zip(places, placed)) if s >= 0 and all(abs(c) < 1e4 for c in p)]


# What was found by name in this run of the game (a build other than 1.4.3), and what has been proved against the
# player's save since: {'marks': places, 'autobuild': autobuild.NamedLive, 'proof': {feature}}.
_NAMED = {'proc': None, 'autobuild': None, 'proof': set()}


def _named():
    """_NAMED for this run of the game: emptied whenever the app attaches anew (LIVE.proc is then another object; not
    by the process id, which Windows gives out again). Needs LIVE_LOCK held."""
    if _NAMED['proc'] is not livegame.LIVE.proc:
        _NAMED.update(proc=livegame.LIVE.proc, autobuild=None, proof=set())
    return _NAMED


def _proved(feature, proc):
    """Whether feature may be written into the game read through proc right now: it is the game the app follows, and
    it is 1.4.3 or the feature was proved in this run of it (write_proof)."""
    with livegame.LIVE_LOCK:
        return livegame.LIVE.proc is proc and proc is not None and (livegame.LIVE.found == 'same' or feature in _named()['proof'])


def named_marks():
    """For livestamps.NamedMarks: (what to read the game through, its process id, each array's two addresses), or None
    while the game or its data is not found. By the fields' names, so on any build of the game."""
    with livegame.LIVE_LOCK:
        if livegame.LIVE.proc is None:
            return None
        # Asked of the game each time (five entries read), not kept: an address kept from before the game made its
        # arrays again would be written to as if it were still theirs.
        try:
            gd = livegame.LIVE._gamedata('Int')
            at = {what: gd.field_places(typ, hsh, n) for what, (typ, hsh, n) in savefields.MARK_FIELDS.items()} if gd else None
        except (OSError, struct.error, LookupError, ValueError, TypeError):
            at = None
        if not at or any(len(v) != 2 for v in at.values()):
            return None
        return livegame.LIVE.proc, livegame.LIVE.pid, {what: tuple(v) for what, v in at.items()}


def named_autobuild():
    """autobuild.NamedLive of the running game (its Autobuild history by the fields' names), or None."""
    import autobuild
    with livegame.LIVE_LOCK:
        if livegame.LIVE.proc is None:
            return None
        named = _named()
        if named['autobuild'] is None:
            gd = livegame.LIVE._gamedata('Int')
            if not gd:
                return None
            named['autobuild'] = autobuild.NamedLive(livegame.LIVE.proc, gd)
        return named['autobuild']


def marks():
    """What reads and places the map's stamps and pins in the running game: at the places measured on 1.4.3 for that
    build, by the fields' names for every other."""
    global _MARKS
    if _MARKS is None:
        import livestamps
        ea = appstate.STATE.enum_array
        values = (ea[savefields.STAMP_LAYER]['Values'], ea[savefields.STAMP_SYMBOL]['Values'], ea[savefields.PIN_ENUM]['Values'])
        measured = livestamps.LiveMarks(*values)
        measured.pid_source = lambda: livegame.LIVE.pid          # the game the app follows, not the first program of that name
        named = livestamps.NamedMarks(*values, named_marks)
        named.may_write = lambda proc: _proved('marks', proc)
        _MARKS = {'same': measured, 'named': named}
    return _MARKS['same' if livegame.LIVE.found == 'same' else 'named']


def pin_layer(y, x=None, z=None):
    """The layer a pin at height y is on, as the game's map shows it (the pin at full size on that layer, smaller on
    the others: web/markers.js EVERY_LAYER). Below DEPTHS_BELOW the Depths, by the game's own rule; above, the surface
    or the sky whose ground lies nearest to it under (x, z) (the layers' heights overlap: a low sky island at 423, a
    surface peak at 993), which is the layer it was set on for every pin the game's map sets; else by
    height alone. Seen on the game (2026-12-19): a pin at -500 over a Depths black area (an old pin of the app's) is
    the Depths' there, where the nearest ground had made it the surface's. Not yet exact: one at 1500 over the sky's
    open air is the sky's in the game and the surface's here (the game's grids are not read yet: DEPTHS_BELOW's
    comment)."""
    if y < DEPTHS_BELOW:
        return 'depths'
    if x is not None:
        near = [(abs(y - g), layer) for layer in ('surface', 'sky') if (g := map_height(layer, x, z)) is not None]
        if near:
            return min(near)[1]
    return 'sky' if y >= 950 else 'surface'


def pin_spot(layer, x, z):
    """(the height a pin set on layer at (x, z) gets, '') where the game's map takes one there, else (None, why): the
    shown layer's ground under the spot, and the game's layer of that point is the layer (DEPTHS_BELOW)."""
    y = map_height(layer, x, z)
    if y is None:
        where = {'depths': "the Depths' black areas", 'sky': "the sky's open air"}.get(layer, 'places without ground')
        return None, f"The game's map takes no pin there: it has no ground under that spot ({where})."
    if (y < DEPTHS_BELOW) != (layer == 'depths'):
        return None, "The game's map takes no pin there: it counts that spot as another layer."
    return y, ''


# Nothing is written into a game at places that were neither measured in it nor proved against the player's save
# (until 2026-11-12 any build without a row passed for the places measured on 1.4.3, game 1.2.1 among them, where
# Autobuild's are elsewhere).
def write_proof(feature):
    """(whether pins and stamps ('marks') or an Autobuild ('autobuild') may be written into the running game, why
    not). On 1.4.3 they go to the places measured there. On any other build they go where the fields' names lead,
    and only once that has been proved in this run of the game: with Link in the world, what the names lead to must
    equal one of the player's saves, all of it (300 stamps and 6 pins with their places; 30 builds with their order
    and favourites). Right after a save is loaded or the game is saved it does; otherwise the player is asked to
    save. Reading needs no proof (marks_sample, capture_build_pictures)."""
    import autobuild
    import livestamps
    with livegame.LIVE_LOCK:
        if livegame.LIVE.proc is None:
            livegame.LIVE.position()
        if livegame.LIVE.proc is None:
            return False, 'The game is not running.'
        if livegame.LIVE.found == 'same':
            return True, ''
        named = _named()
        if feature in named['proof']:
            return True, ''
        if appstate.STATE is None:
            return False, "The app's own data is not ready yet."
        if livegame.LIVE.seen is None or time.time() - livegame.LIVE.seen > 10:
            return False, 'The app does not see Link in the game right now: load a save first.'
        reader = livegame.LIVE.proc
    # Not under LIVE_LOCK from here: the marks' own lock is taken before LIVE_LOCK wherever they are read (marks_sample
    # in another request), so holding LIVE_LOCK while asking for theirs could leave two requests waiting on each other.
    what = 'pins and stamps' if feature == 'marks' else 'Autobuild history'
    try:
        if feature == 'marks':
            got = marks().raw()
        else:
            live = named_autobuild()
            got = live.read() if live else None
    except (OSError, struct.error, LookupError, ValueError, TypeError):
        got = None
    if got is None:
        return False, f"The app could not find this game version's {what} in its memory."
    fields = {k: v[1] for k, v in savefields.MARK_FIELDS.items()}
    for s in appstate.STATE.slots():
        try:
            sv = S.Save.load(s['path'])
        except (AssertionError, struct.error, IndexError, KeyError, OSError):
            continue                # being written
        if livestamps.equals_save(got, sv, fields) if feature == 'marks' else autobuild.equals_save(got, sv):
            with livegame.LIVE_LOCK:
                if livegame.LIVE.proc is reader:                             # (still the game that was read)
                    _named()['proof'].add(feature)
                    return True, ''
            return False, 'The game is not running.'
    return False, (f"Save your game once, then try again: on this game version the app first checks the game's {what} "
                   'against your save, and they differ from every save right now.')


def marks_version():
    """A number that changes whenever the running game's stamps or pins do: the CRC-32 of their five arrays' bytes
    (LiveMarks.peek), or None while they are not read. The live readings carry it (livedata.live_sample, 30 times a
    second), and the page asks for the marks at once when it changes (web/stamps.js noteMarks). The game writes a mark
    about a frame after the key that makes it (89 to 146 ms after the key went down, measured on its map with the Stamp
    Box, 2026-12-19), where the page asked once a second before: 0.42 s later on average and up to a second. Two sets
    of marks with the same CRC (one in four billion) would only leave the change to that once-a-second asking."""
    raw = marks().peek()
    # (and whether the game's Stamp Box is up, which the marks' reply carries: its closing asks for them too)
    with livegame.LIVE_LOCK:
        box = livedata.stamp_box()
    return None if raw is None else zlib.crc32(b''.join(raw) + bytes([BOX_CODE[box]]))


# The game's Stamp Box in the marks' reply ('box', livedata.stamp_box): the page plays a pin that comes while it is up as
# the box's preview (its In alone) and the rings (Sp) when it closes with that pin kept, the box's Set (markers.js
# notePins). The box's cursor and the preview's writes come up to a frame apart, either first: at a cancel the preview
# went 7 ms before the cursor's close once and 1 ms after it once, at the box's opening 1 ms after the cursor (the game
# at 144 frames a second, read every 0.5 ms, 2026-12-21). So a reply whose box or pins changed is sent only once both
# have held for SETTLE_FRAMES of the game's own frames (its frame length, frametime.py, else its 30-a-second clock's):
# a cancelled preview read beside a closed box would have played the rings of a Set. A change of the stamps alone is
# sent at once. (Not covered: a frame much longer than the one before it falling between the two writes, a hitch at
# the box's opening or closing, where two frames of the earlier length can pass inside it.)
BOX_CODE = {False: 0, True: 1, None: 2}
SETTLE_FRAMES = 2
SETTLE_MAX = 0.25        # seconds: no longer, whatever the frame length says (a frame of 125 ms is not play)
SETTLE_TRIES = 4
_SETTLED = {'key': None}


def settle_seconds():
    """SETTLE_FRAMES of the game's frames, in seconds (frametime.FrameTime.seconds), at most SETTLE_MAX."""
    with livegame.LIVE_LOCK:
        ft = livegame.LIVE.frametime if livegame.LIVE.proc is not None else None
        sec = ft.seconds() if ft is not None else None
    return min(SETTLE_MAX, SETTLE_FRAMES * (sec if sec else 1 / 30))


def _box_and_marks():
    """(whether the game's Stamp Box is up, the marks as LiveMarks.read gives them), the box read first, and the play
    time looked at with each (a save loaded while marks_sample waits for the marks to settle shows in its 'loaded': the
    review of 1.4.0's Stamp Box). The marks are read after LIVE_LOCK is let go: their reader takes its own lock and then
    LIVE_LOCK (by the fields' names), so holding LIVE_LOCK here would take the two the other way round."""
    with livegame.LIVE_LOCK:
        livedata.play_jump(time.time())
        box = livedata.stamp_box()
    return box, marks().read()


def _settle_key(box, r):
    return box, tuple((p['slot'], p['colour'], tuple(p['pos'])) for p in r['pins'])


def marks_sample():
    """The stamps and pins on the game's map right now, in /api/progress's stamp form, with whether the game's Stamp
    Box is up (see SETTLE_FRAMES); live false if the game is not found. Read on any build (by the fields' names where
    the build is not 1.4.3)."""
    with livegame.LIVE_LOCK:
        if livegame.LIVE.proc is None:
            livegame.LIVE.position()
        if livegame.LIVE.proc is None:
            return {'live': False}
    # (a save loaded shows in 'loaded' at once: the page asks for the marks within 1/30 s of the game changing them,
    # sooner than live_done's once-a-second look at the play time, and took a loaded save's pins for pins just placed:
    # review of 1.4.0 d; _box_and_marks looks at the play time)
    box, r = _box_and_marks()
    if r is None:
        return {'live': False}
    key = _settle_key(box, r)
    if key != _SETTLED['key']:
        for _ in range(SETTLE_TRIES):
            time.sleep(settle_seconds())
            box2, r2 = _box_and_marks()
            if r2 is None:
                return {'live': False}
            key2 = _settle_key(box2, r2)
            box, r = box2, r2
            if key2 == key:
                break
            key = key2
        _SETTLED['key'] = key
    # loaded: when the game last loaded a save (livedata's play time jump), for the page's notes on marks (focus.js
    # pruneMarkNotes: a mark gone with a save loaded is not a mark removed) and its pins' placing (markers.js notePins).
    return {'live': True, 'loaded': livedata._DONE.get('jump_t'), 'box': box,
            'stamps': [{'pos': s['pos'], 'layer': savefields.LAYER_ENUM_NAMES[s['layer']], 'symbol': s['symbol'] - 1,
                        'slot': s['slot']} for s in r['stamps']],
            'pins': [{'pos': [p['pos'][0], p['pos'][2]], 'y': p['pos'][1], 'layer': pin_layer(p['pos'][1], p['pos'][0], p['pos'][2]),
                      'colour': p['colour'] - 1, 'slot': p['slot']} for p in r['pins']]}


_ACTORS = {'key': (), 'names': None}


_ACTORS_LOCK = threading.Lock()


def actor_names():
    """The game's actor names (its Pack/Actor/<name>.pack.zs files): a share code's parts must be among them before it
    is shown as a build or put into the game (autobuild.check). Listed once for the game files in use (15,067 names on
    1.4.3, 2026-11-17)."""
    with _ACTORS_LOCK:
        if _ACTORS['names'] is None or _ACTORS['key'] is not appstate.TILES:
            r = appstate.TILES.r if appstate.TILES else t.RomFS()
            tail = '.pack.zs'
            _ACTORS.update(key=appstate.TILES, names={os.path.basename(p)[:-len(tail)] for p in r.find('Pack/Actor/') if p.endswith(tail)})
        return _ACTORS['names']


def autobuild_put(req):
    """POST /api/autobuild/put {code}: puts the build a share code holds into the running game's Autobuild history,
    as its first build and a favourite (autobuild.Live.put)."""
    import ctypes.wintypes
    import autobuild
    import livestamps
    import memprobe as mp
    try:
        rec, eye, icon = autobuild.decode(req.get('code'), actor_names())
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    ok, why = write_proof('autobuild')
    if not ok:
        return {'ok': False, 'error': why}
    if livegame.LIVE.proc is None:
        livedata.live_sample()                   # attaches to the game, so its data (the cameras' arrays) can be found
    # Everything from here under LIVE_LOCK, held to the end of the write: the app cannot attach to another run of the
    # game in between, so the cameras' places, the history's and the proof all belong to the very game written to
    # (until 2026-11-17 the cameras were found under one hold of the lock and written under another). Written through
    # what the game is read through (a port with the game's memory in a window is written at the window's addresses),
    # with a handle opened for this write and checked to be that same process (livestamps.open_writer).
    with livegame.LIVE_LOCK:
        reader = livegame.LIVE.proc
        if reader is None or not _proved('autobuild', reader):
            return {'ok': False, 'error': 'the game is not running'}
        # Where the game keeps each slot's two cameras for its picture (autobuild.CAMERA, ICON_CAMERA), so the build
        # is drawn from its maker's view; found through the game's data like any field.
        cameras = []
        gd = livegame.LIVE._gamedata('Vector3Array')
        for field, v in ((autobuild.CAMERA, eye), (autobuild.ICON_CAMERA, icon)):
            places = gd.array_places('Vector3Array', field) if gd else None
            if places:
                cameras.append((places, v))
        live = autobuild.Live(reader, livegame.LIVE.base, autobuild.MGR) if livegame.LIVE.found == 'same' else named_autobuild()
        if live is None:
            return {'ok': False, 'error': "the game's data was not found"}
        try:
            handle = livestamps.open_writer(livegame.LIVE.pid, reader)
        except OSError as e:
            return {'ok': False, 'error': f'cannot write into the game: {e}'}
        try:
            slot = live.put(rec, lambda addr, data: livestamps.write(handle, reader, addr, data), cameras)
        except OSError as e:
            # (autobuild.Live.put puts back what it had written before the failure, and says whether it could)
            return {'ok': False, 'error': f'writing into the game failed: {e}'}
        finally:
            mp.k32.CloseHandle(ctypes.wintypes.HANDLE(handle))
    if slot is None:
        return {'ok': False, 'error': "no free slot (every build in the history is a favourite), or the game's data not found"
                if livegame.LIVE.found == 'same' else
                'there is no build in the history that is not a favourite to put it in place of (on this game version the '
                "app does not use an empty history slot), or the game's data was not found"}
    # The menu's pictures of the builds are files the game keeps outside the saves (profile/cache/<n>/icon/
    # Draft_NNN.png, numbered by an id of its own, not by slot) and draws again only when one is missing: removed, it
    # draws them all from the builds as the Autobuild menu next scrolls past them, the new build's with them.
    for f in glob.glob(os.path.join(t.cache_root(appstate.game_root()), '*', 'icon', 'Draft_*.png')):
        try:
            os.remove(f)
        except OSError:
            pass
    return {'ok': True, 'slot': slot, 'camera': len(cameras) == 2}


def _number(v):
    """A finite number from JSON (not a bool: True is an int to Python; json reads NaN and Infinity as floats)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def marks_check(req, symbols, colours):
    """Why a /api/marks request may not be done, or None: every value is checked here, before anything is asked of
    the game (2026-11-17: NaN positions, a symbol of -2 picked an enum value from the end, an unknown kind cleared a
    pin). symbols, colours: how many of each the game's enums have, Invalid not counted."""
    act = req.get('action')
    if act not in ('stamp', 'pin', 'remove'):
        return 'The app asked for something it cannot do with stamps.'
    if act == 'remove':
        kind = req.get('kind')
        if kind not in ('stamp', 'pin'):
            return 'That is neither a stamp nor a pin.'
        n = 2 if kind == 'stamp' else 3
        pos, which = req.get('pos'), req.get('symbol' if kind == 'stamp' else 'colour')
        if not _whole(req.get('slot')) or not (isinstance(pos, list) and len(pos) == n and all(map(_number, pos))) or not _whole(which):
            return 'Which mark to remove was not said.'
        return None
    pos = req.get('pos')
    if not (isinstance(pos, list) and len(pos) == 2 and all(map(_number, pos))):
        return 'That is not a place on the map.'
    x, z = pos
    if not (MAP_X0 <= x < MAP_X0 + MAP_SECTION * MAP_COLS and MAP_Z0 <= z < MAP_Z0 + MAP_SECTION * MAP_ROWS):
        return 'That spot is outside the map.'
    if req.get('layer') not in savefields.LAYER_ENUM_NAMES:
        return 'That is not one of the map\'s layers.'
    if act == 'stamp':
        return None if _whole(req.get('symbol')) and 0 <= req['symbol'] < symbols else 'That is not one of the game\'s stamps.'
    return None if _whole(req.get('colour')) and 0 <= req['colour'] < colours else 'That is not one of the game\'s pin colours.'


def marks_change(req):
    """POST /api/marks: {action: 'stamp', pos [x, z], layer, symbol 0-9} | {action: 'pin', pos, layer, colour 0-5}
    | {action: 'remove', kind: 'stamp', slot, pos [x, z], symbol} | {action: 'remove', kind: 'pin', slot,
    pos [x, y, z], colour}: a removal names the mark as the page showed it, and nothing is removed if that slot no
    longer holds it (the game may have changed its marks since)."""
    # The proof first: it attaches to the game, and marks() picks the measured or the by-name reader by what it found.
    ok, why = write_proof('marks')
    if not ok:
        return {'ok': False, 'error': why, **marks_sample()}
    m = marks()
    why = marks_check(req, len(m.symbols) - 1, len(m.pins) - 1)
    if why:
        return {'ok': False, 'error': why}
    act = req['action']
    try:
        if act == 'remove':
            kind = req['kind']
            expect = {'pos': req['pos'], 'symbol' if kind == 'stamp' else 'colour': req['symbol' if kind == 'stamp' else 'colour'] + 1}
            ok = m.remove(kind, req['slot'], expect)
        elif act in ('stamp', 'pin'):
            layer = req['layer']
            x, z = (float(v) for v in req['pos'])
            if act == 'stamp':
                ok = m.place_stamp(x, z, savefields.LAYER_ENUM_NAMES.index(layer), req['symbol'] + 1) is not None
            else:
                y, why = pin_spot(layer, x, z)
                if y is None:
                    return {'ok': False, 'error': why, **marks_sample()}
                with livegame.LIVE_LOCK:
                    link = livegame.LIVE.position()
                    # (In a shrine his position is the shrine's own, around the world's origin: not where he is on the map.)
                    if link and (health._try('map', livegame.LIVE.map_name) or '').startswith('Dungeon'):
                        link = None
                if link and math.hypot(x - link[0], z - link[2]) < PIN_REACHED[0] and PIN_REACHED[1] <= y - link[1] <= PIN_REACHED[2]:
                    return {'ok': False, 'error': 'Link is within 20 m of that spot, and the game takes a pin away as soon as he reaches it: '
                                                  'place it farther from him.', **marks_sample()}
                ok = m.place_pin(x, y, z, req['colour'] + 1) is not None
    except livestamps.Changed:
        return {'ok': False, 'error': 'That mark has changed in the game since the map showed it: look again.', **marks_sample()}
    except OSError:
        # The write was refused or failed (the game was closed or started again between the check and the write).
        return {'ok': False, 'error': 'The game could not be written to just now: try again.', **marks_sample()}
    return {'ok': bool(ok), **marks_sample()}
