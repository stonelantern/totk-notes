"""The live readings the page is sent, made from the running game's own data while it runs: the stream
(LiveFeed), rupees and hearts, what is found as it happens (live_done), Hero's Path, the save the game plays, the
map's spots, the Autobuild pictures, and live_sample, which puts one reading together."""
import glob
import json
import os
import re
import struct
import threading
import time
import totkfmt as t        # noqa: E402
import boolexp                      # noqa: E402
import appstate  # noqa: E402
import gameassets  # noqa: E402
import health  # noqa: E402
import levelsensor  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402
import savefields  # noqa: E402
import voicememories  # noqa: E402


def dragons_sample():
    with livegame.LIVE_LOCK:
        if livegame.LIVE.proc is None:
            livegame.LIVE.position()
        found = livegame.LIVE.dragons(gameassets.dragon_rails())
        if livegame.LIVE.proc is not None:
            health._HEALTH['dragons'] = (livegame.LIVE.pid, len(found))       # for the status list (live_health)
        return {'dragons': found}


class LiveFeed:
    """The live readings, made by one thread for every page that streams them (stream_live): the game is read
    LIVE_PERIOD apart while any page listens, whatever their number, and not at all while none does. An event is
    made when the reading changes, and once a second otherwise."""

    def __init__(self):
        self.cond = threading.Condition()
        self.users, self.seq, self.event, self.running = 0, 0, None, False

    def join(self):
        with self.cond:
            self.users += 1
            if not self.running:
                self.running = True
                threading.Thread(target=self._run, daemon=True).start()

    def leave(self):
        with self.cond:
            self.users -= 1

    def wait(self, seq, timeout):
        """(seq, event bytes) of a reading newer than seq, or None after timeout."""
        with self.cond:
            if not self.cond.wait_for(lambda: self.seq != seq, timeout):
                return None
            return self.seq, self.event

    def _run(self):
        last, last_sent, logged = None, 0.0, set()
        while True:
            with self.cond:
                if self.users <= 0:
                    self.running = False
                    return
            try:
                sample = live_sample(True)
            except Exception as e:      # a reading gone wrong must not stop every page's feed
                # (logged once for each kind of error, so a failure that repeats every half second is seen in the
                # log and the report without filling them)
                if (type(e), str(e)) not in logged:
                    logged.add((type(e), str(e)))
                    import applog
                    applog.note('a live reading', e)
                time.sleep(0.5)
                continue
            now = time.perf_counter()
            if sample != last or now - last_sent > 1.0:
                # t: when this was read, in seconds on the server's clock; the page interpolates between readings
                # by it.
                event = b'data: ' + json.dumps(dict(sample, t=round(now, 4)), separators=(',', ':')).encode() + b'\n\n'
                with self.cond:
                    self.seq += 1
                    self.event = event
                    self.cond.notify_all()
                last, last_sent = sample, now
            time.sleep(livegame.LIVE_PERIOD if sample['pos'] else 0.5)


FEED = LiveFeed()


_VALS = {'t': 0.0, 'v': None}


def live_values():
    """Rupees, hearts and play time read live by name (LIVE.field), at most once a second: they change slowly and each
    is a few reads of the game's memory. None while the game is not readable."""
    now = time.time()
    if now - _VALS['t'] < 1.0:
        return _VALS['v']
    _VALS['t'] = now
    rupees = livegame.LIVE.field('Int', savefields.h('PlayerStatus.CurrentRupee'))
    life = livegame.LIVE.field('Int', savefields.h('PlayerStatus.Life'))
    max_life = livegame.LIVE.field('Int', savefields.h('PlayerStatus.MaxLife'))
    play = livegame.LIVE.field('UInt', savefields.PLAYTIME)
    # (the most stamina Link has, 1,000 to a wheel: the card's wheel shows as many, its stamina comes faster: live_sample)
    max_stamina = livegame.LIVE.field('Float', savefields.MAX_STAMINA)
    _VALS['v'] = None if rupees is None and life is None and play is None else {
        'rupees': rupees, 'hearts': None if life is None else life / 4,
        'maxHearts': None if max_life is None else max_life / 4, 'playtime': play,
        'maxStamina': round(max_stamina) if max_stamina is not None and 0 < max_stamina < 1e6 else None}
    return _VALS['v']


_SEEN = {'t': 0.0, 'v': None}


def live_seen():
    """Each Device Dispenser's items as the game's map has them right now (the same 0/1 strings as the save's, see
    SaveState.evaluate), read from the game's memory at most once a second: Put in shows in the game's data at once,
    the save only when the game saves. None where a field cannot be read."""
    now = time.time()
    if now - _SEEN['t'] < 1.0 or not appstate.STATE:
        return _SEEN['v']
    _SEEN['t'] = now
    out, last = {}, _SEEN['v'] or {}
    for i, m in enumerate(appstate.STATE.markers):
        if 'seen' not in m:
            continue
        vals = [livegame.LIVE.field('Int', f) if f is not None else 0 for f in m['seen']]
        # A read caught between the game's two writes fails: that item keeps its last good value (the game writes
        # these Ints exactly as Put in is used), and only a game that cannot be read at all gives None.
        if all(v is None for v in vals) and not last.get(i):
            _SEEN['v'] = None
            return None
        old = last.get(i, '0' * len(vals))
        out[i] = ''.join(('1' if v >= 1 else '0') if v is not None else old[k] for k, v in enumerate(vals))
    _SEEN['v'] = out
    return out


# ---- every marker's done state and icon state, live from the game
#
# The markers' tests (Koroks, caves, wells, towers, places: Bools; shrines, lightroots, carried Koroks: Enums) are read
# from the game's own copy of its save data (gamedata.py read_many: one read of all the Bools, 0.5 MB, and one of the
# Enums) instead of the save file, so a pickup shows the moment the game has it, not when it saves. The per-object
# flags (most chests, Addison signs, Old map spots: Bool64bitKey) are the game's own table of them (gamedata.py object_flags).
# Only used while the game's data agrees with the shown slot's save on 98% of its Bools and all its Enums (checked
# every 20 s, and right after the game loads a save: loading another slot, or another game's data, turns it off), and a
# value caught mid-write keeps its last.
LIVE_DONE_AGREE = 0.98
# Seconds after the game loads a save (play_jump) in which the agreement is checked at every refresh: played_check's
# own wait for the loaded data to settle before it matches the slots (five checks a second apart).
LOAD_SETTLE = 5.0


_DONE = {'t': 0.0, 'ver': None, 'bits': None, 'states': None, 'merged': {}, 'checked': (0.0, None, False),
         'cost': 0.0}


# Hero's Path as the running game holds it (the same array and last index as footprint.sav, in the game's data): read once a
# second while the live flags agree with the shown slot, and only what is new since the last reading (a point is added
# every few seconds of walking; the array has 153,600). 'out' the decoded points, oldest first; 'first' the number of
# the oldest (counted from the start of this reading of the path, 'epoch'): a full ring drops its oldest point as it
# gains one, so the page is sent only the points from where it has them (/api/live/heropath?epoch=&end=), not the whole
# path each time (1.1 MB on the user's saves, re-read and re-encoded in 30 to 120 ms under LIVE_LOCK; audit P-4).
# 'snap' is what the page is served, swapped whole so a reply never mixes two readings.
_HP = {'read': False, 'last': None, 'out': [], 'ver': 0, 'capacity': 0, 'wrapped': False, 'dense': False, 'first': 0,
       'epoch': 0, 'pid': None, 'prev': None, 'snap': (0, 0, 0, [], 0)}


# (counted on from the clock, not from 0: a page that outlives a restart of the server must not take the new server's
# readings for its own, or refuse them as older)
_HP['ver'] = _HP['epoch'] = int(time.time() * 1000)


HP_STEP = 2000          # points a reading may add and still be read as an addition (more: read whole)


def _hp_publish():
    hp = _HP
    hp['ver'] += 1
    hp['snap'] = (hp['ver'], hp['epoch'], hp['first'], hp['out'], hp['capacity'])


def live_heropath():
    """Brings _HP up to the game's Hero's Path; True if it changed."""
    last = livegame.LIVE.field('Int', savefields.FOOTPRINT_LAST)
    gd = livegame.LIVE._gamedata('UIntArray')
    if last is None or gd is None:
        return False
    hp = _HP
    same_game = hp['pid'] == livegame.LIVE.pid
    if last < 0:
        # No path (a new game's save): an empty one, not the last save's kept.
        if hp['out'] or not hp['read']:
            hp.update(read=True, last=last, pid=livegame.LIVE.pid, out=[], first=0, wrapped=False, dense=False, prev=None)
            hp['epoch'] += 1
            _hp_publish()
            return True
        return False
    if hp['read'] and last == hp['last'] and same_game:
        # The newest point moves with Link until the next is added: read again (one word) and sent if it moved.
        if not hp['dense'] or not hp['out']:
            return False
        got = gd.array_range('UIntArray', savefields.FOOTPRINT, last, 1)
        if not got or not got[1] or not got[1][0]:
            return False
        p = savefields.footprint_points(got[1], 0)
        if p == hp['out'][-3:]:
            return False
        hp['out'] = hp['out'][:-3] + p
        _hp_publish()
        return True
    if hp['read'] and same_game and hp['dense'] and 1 <= hp['last'] < last <= hp['last'] + HP_STEP and last < hp['capacity']:
        # New points: from the last one read (it may have been written to since) to the new last, with the point before
        # it, which the game no longer changes: another save loaded can leave the index a little further on, and its
        # points are not this path's (it was taken for new points before, 2026-11-23).
        got = gd.array_range('UIntArray', savefields.FOOTPRINT, hp['last'] - 1, last - hp['last'] + 2)
        if got is None:
            return False
        if got[1] and got[1][0] == hp['prev'] and all(got[1]):
            new = savefields.footprint_points(got[1][1:], len(got[1]) - 2)
            if hp['wrapped']:
                # A full ring: the new points took the places of the oldest, one each.
                drop = last - hp['last']
                hp['out'] = hp['out'][3 * drop:-3] + new
                hp['first'] += drop
            else:
                hp['out'] = hp['out'][:3 * hp['last']] + new
            hp['last'], hp['prev'] = last, got[1][-2]
            _hp_publish()
            return True
    # Everything: the first reading, another run of the game, a load (the index went back or far on), the ring's index
    # coming round to its start, or a point the game had not written yet. The page starts again from it (a new epoch).
    got = gd.array_range('UIntArray', savefields.FOOTPRINT, 0, 1 << 20)
    if got is None:
        return False
    hp['capacity'], arr = got
    hp['wrapped'] = any(arr[last + 1:])
    hp['read'], hp['last'], hp['pid'] = True, last, livegame.LIVE.pid
    hp['prev'] = arr[last - 1] if 1 <= last <= len(arr) else None
    # (no empty slot: points and slots match one to one, so new points can be added to the decoded list)
    hp['dense'] = all(arr) if hp['wrapped'] else all(arr[:last + 1])
    hp['out'] = savefields.footprint_points(arr, last)
    hp['first'] = 0
    hp['epoch'] += 1
    _hp_publish()
    return True


def heropath_reply(epoch=None, end=None):
    """/api/live/heropath: the path from where the page has it. epoch and end: the page's reading and the number after
    its newest point; the reply's points start at `from` (its newest point again, which the game may have rewritten),
    the page's points before `first` dropped. A page with another epoch, or none, gets the whole path (from == first)."""
    ver, ep, first, out, capacity = _HP['snap']
    n = len(out) // 3
    start = first
    if epoch == ep and end is not None and first < end <= first + n:
        start = end - 1
    return {'ver': ver, 'epoch': ep, 'first': first, 'from': start, 'points': out[3 * (start - first):], 'capacity': capacity}


def play_jump(now):
    """A save loaded in the game shows as a jump of the play time counter (it follows the save's, where in play it only
    counts up, by about the time that passed, less while the game is paused): _DONE['jump_t'] is when the last one was
    seen. A tower that opens in the same reading is a load showing the save's towers, not a first activation (the page
    plays no reveal for it); a stamp gone with it was not removed (mapmarks.marks_sample 'loaded'). Read before
    live_done's agreement with the shown save, which a save far from it fails until the page takes it up (up to 20 s,
    review 2026-11-30): the load must be seen at once."""
    play = livegame.LIVE.field('UInt', savefields.PLAYTIME) if livegame.LIVE.proc is not None else None
    if play is None:
        return
    last = _DONE.get('play')
    if last and not (-1 <= play - last[1] <= (now - last[0]) + 3):
        _DONE['jump_t'] = now
    _DONE['play'] = (now, play)


# What the player is told when a travel does not happen, by the reason code fasttravel and travel_to answer in.
# Those codes name vtables and borrowed words; these are the same things said to someone looking at a map. Every
# exit of travel_to goes through _answer, which uses this, so a code missing here is shown through UNSAID rather than
# raw (an audit found half the refusals reaching the card in the app's own words, 2026-12-02).
PLAIN = {
    'that is not a place': 'The app cannot travel there.',
    'the game cannot travel there': 'The game does not know that place.',
    'that place is not unlocked yet': 'You have not unlocked that place yet.',
    'the app cannot tell whether that place is unlocked':
        'The app cannot tell yet whether you have unlocked that place; try again in a moment.',
    'the game is not running': 'The game is not running.',
    'the app cannot see the game yet': 'The app is still finding its way into the game; try again in a moment.',
    'the game is loading': 'The game is loading.',
    'Link is already travelling': 'Link is already travelling.',
    # (an answer that he had not, given while the game stood still: fasttravel.TRAVELLED)
    'Link has travelled since': 'Link has travelled since you asked. Press Travel again if you still want to go there.',
    'Link is somewhere the app will not travel from': 'Link is somewhere the app will not travel from.',
    'a dialog is open on the map': "Close the dialog on the game's map first, then press Travel.",
    'the map is opening or closing': "The game's map is opening or closing; press Travel again in a moment.",
    'the app cannot close the map': "Close the game's map first, then press Travel.",
    'a menu is open: the inventory': 'Close the inventory first, then press Travel.',
    'a menu is open: a menu': "Close the game's menu first, then press Travel.",
    'this game version has not been measured for fast travel':
        'This game version has not been measured for fast travel, so the app will not try it.',
    'travel on this game version is not in a release yet': 'The app cannot travel on this game version yet.',
    "this recomp runs the game's travel another way":
        'This recomp runs the game in a way the app cannot travel in safely, so it will not try it.',
    "the app could not read the game's program": "The app could not read the game's program to check it; try again in a moment.",
    'the game has no travel screen yet': 'The game is not ready yet.',
    'the travel screen is not as the app left it': 'The game is busy with something else; try again in a moment.',
    'the travel screen does not have the empty slot the app uses':
        'This game version is not the one fast travel was measured on.',
    'the travel screen has more methods than the app measured':
        'This game version is not the one fast travel was measured on.',
    'the travel screen keeps its name somewhere else':
        'This game version is not the one fast travel was measured on.',
    'the game code the app uses is not the measured one':
        'This game version is not the one fast travel was measured on.',
    'the game is using the two words the app borrows': 'The game is using something the app needs; try again later.',
    'no save is loaded': 'No save is loaded.',
    'a part of the app is missing (armwatch.dll)':
        'A part of the app is missing (armwatch.dll), so it will not try a travel; installing it again puts it back.',
    'the game is not drawing its screens': 'The game is not ready yet.',
    # The app does not bring the game forward itself: doing that with a bare SetForegroundWindow once left the
    # game drawing but deaf to every key, and it had to be closed and started again (docs/RESEARCH.md).
    # A paused game is waited for (_wait_for_game); this is what the second asking says when the game has paused
    # again between drawing and the travel itself.
    'the game is paused because its window is not in front':
        'The game paused again before the travel could start. Link has not moved; press Travel again.',
    'waiting for the game': 'Click the game to travel there, and stay in it until Link arrives.',
    'bringing the game forward': 'Bringing the game to the front; stay in it until Link arrives.',
    'the travel was cancelled': 'Cancelled. Link has not moved.',
    'the game was not clicked in time': 'The game was not clicked in time. Link has not moved.',
    'the app lost sight of the game while waiting': 'The app lost sight of the game while it waited. Link has not moved.',
    'the game has no such place': 'The game does not know that place.',
    'that name is too long for the game to be given': 'The game does not know that place.',
    'a travel is already under way': 'A travel is already under way.',
    'the game did not take it': 'The game did not take it. Link has not moved.',
    'the game could not be written': 'The app could not reach the game. Link has not moved.',
}
UNSAID = 'It did not go through. Link has not moved.'


# The game's menus, by the ids of the UI screens each one brings up (docs/RESEARCH.md "Telling an open menu
# apart"). Read from the UI manager's own table, the one loadingfade uses, where a screen has a state byte: 0
# closed, 1 opening, 2 open, 3 closing. M does not open a map of its own -- it opens the pause menu on its Map tab
# -- so the frame 0x6735fef9 comes up for both and the others say which tab it is on. 0x2D814BFA is also the layer
# the map's own dialogs are drawn on ("Travel here?": a recording of the game's own Travel, 2026-12-07). An id is the
# murmur3 hash of the screen's layout, in this order PauseMenuBG_00, AppMenuBG_00, AppMenuOverlay_00, Pouch_00,
# PauseMenuOverlay_00 and BoxCursor_00: layouts of 1.4.3, 1.2.1 and 1.0.0 alike, on all of which the map, the
# inventory and nothing open were told apart in the running game (2026-12-24).
MENU_FRAME = 0x6735FEF9
MENU_SCREENS = {MENU_FRAME: 'a menu', 0xB35060D5: 'the map', 0x257932C8: 'the map',
                0xEF4DD7AE: 'the inventory', 0xF97AB744: 'the inventory', 0x2D814BFA: 'the inventory'}
MAP_DIALOG = 0x2D814BFA
UNREAD = 'unread'      # what menu_open answers when it cannot tell, which is not the same as "nothing is open"
# The two MapData flags the map's own graph (Sequence/Map.module.ainb) reads, as GameData Bool hashes (gdl.pkl):
# IsWarpRequested closes the map after a travel (fasttravel._close_map); while IsOpenMessageDialog is set the graph
# does nothing at all.
WARP_REQUESTED = 1140507180
OPEN_DIALOG = 3417405769


def menu_screens():
    """Each of MENU_SCREENS's screens as (its object, its state byte), the object 0 where the game has none, or UNREAD
    when the UI manager cannot be read (menu_open). Needs livegame's lock held."""
    import loadingfade as lf
    scr = livegame.LIVE.loading
    r = livegame.LIVE.proc
    if scr is None or scr.var is None or r is None:
        return UNREAD
    try:
        mgr = r.u64(scr.var)
        table = r.u64(mgr + lf.MGR_TABLE) if mgr else 0
        look = r.u64(mgr + lf.MGR_LOOKUP) if mgr else 0
        entries = r.u64(look + lf.LOOK_ENTRIES) if look else 0
        cap = struct.unpack('<I', r.read(look + lf.LOOK_CAPACITY, 4))[0] if look else 0
        if not table or not entries or not 0 < cap < 1 << 16:
            return UNREAD
        out = {}
        for ident in MENU_SCREENS:
            i = lf.lookup(r.read, entries, cap, ident)
            s = r.u64(table + 8 * i) if i is not None else 0
            out[ident] = (s, r.read(s + lf.SCREEN_STATE, 1)[0] if s else 0)
        return out
    except (OSError, struct.error, TypeError, ValueError):
        return UNREAD


def menu_open():
    """Which of the game's menus is up ('the map', 'the inventory', 'a menu'), None when it can see that none is, or
    UNREAD when it cannot see at all -- the UI manager not found yet (the first 0.6 s after the app attaches,
    measured 2026-12-02) or a read that failed. Needs livegame's lock held. An earlier version answered None in
    both cases, so the first travel after a start skipped the menu check altogether (audit, 2026-12-02).

    A screen counts as up while it is opening, open or closing (states 1, 2 and 3): a travel asked for while the
    menu is still on its way out would meet it as surely as one asked for while it is open."""
    screens = menu_screens()
    if screens == UNREAD:
        return UNREAD
    seen = {MENU_SCREENS[i] for i, (_, st) in screens.items() if st in (1, 2, 3)}
    for what in ('the map', 'the inventory', 'a menu'):
        if what in seen:
            return what
    return None


# The game's Stamp Box on its map (1.4.0, docs/RESEARCH.md "The Stamp Box's choice and its Set"). While the box is up
# the game writes its choice into the pins' arrays as a preview, where its map fades the pin in (the pin part's In) and
# plays no rings; the rings (its Sp) play only when the box is closed with that pin chosen (Set), as they do for a
# pin's own menu (Edit pin). The Set writes nothing (the arrays, both copies, and every scalar of the game data were
# watched), so the box is told by its cursor: the box cursor's screen (BoxCursor_00, MAP_DIALOG) is up while the box or
# a pin's menu is, over the map's own (AppMenuBG_00). The UI manager's ids are murmur3 hashes of those layouts' names
# (the loading screen's 0x012EA343 is LoadingFade_00's), so a build with the same layouts has the same ids.
MAP_SCREEN = 0xB35060D5          # AppMenuBG_00 (MENU_SCREENS: 'the map')
_BOX_AT = {}                     # where stamp_box found the two screens in the manager's table: {'scr', 'mgr', 'at', 'tried'}
BOX_RETRY = 2.0                  # seconds before a manager without them is looked in again (as loadingfade.RETRY)


def stamp_box():
    """Whether the game's map has its Stamp Box (or a pin's menu) up: True, False, or None while the UI manager cannot be
    read or what is read is not a screen's state. The two screens' places in the manager's table are looked up once
    for a manager (a screen keeps its place: loadingfade's index), so a look is six reads; a manager without them is
    looked in again only every BOX_RETRY seconds. Needs livegame's lock held."""
    import loadingfade as lf
    scr, r = livegame.LIVE.loading, livegame.LIVE.proc
    if scr is None or scr.var is None or r is None:
        return None
    try:
        mgr = r.u64(scr.var)
        if not mgr:
            return None
        if _BOX_AT.get('scr') is not scr or _BOX_AT.get('mgr') != mgr or (_BOX_AT.get('at') is None
                                                                          and time.time() - _BOX_AT.get('tried', 0) >= BOX_RETRY):
            _BOX_AT.update(scr=scr, mgr=mgr, at=None, tried=time.time())
            look = r.u64(mgr + lf.MGR_LOOKUP)
            entries = r.u64(look + lf.LOOK_ENTRIES) if look else 0
            cap = struct.unpack('<I', r.read(look + lf.LOOK_CAPACITY, 4))[0] if look else 0
            count = struct.unpack('<I', r.read(mgr + lf.MGR_COUNT, 4))[0]
            if not entries or not 0 < cap < 1 << 16:
                return None
            at = [lf.lookup(r.read, entries, cap, ident) for ident in (MAP_DIALOG, MAP_SCREEN)]
            if any(i is None or i >= count for i in at):
                return None
            _BOX_AT['at'] = at
        if _BOX_AT['at'] is None:
            return None
        table = r.u64(mgr + lf.MGR_TABLE)
        if not table:
            return None
        states = []
        for i in _BOX_AT['at']:
            s = r.u64(table + 8 * i)
            states.append(r.read(s + lf.SCREEN_STATE, 1)[0] if s else 0)
    except (OSError, struct.error, TypeError, ValueError, IndexError):
        return None
    if any(v > 3 for v in states):
        return None
    # (up while opening, open or closing, as menu_open counts a screen)
    return states[0] in (1, 2, 3) and states[1] in (1, 2, 3)


def stamp_box_report():
    """The report's line for stamp_box (gamereport.game_report). Needs livegame's lock held."""
    now = stamp_box()
    at = _BOX_AT.get('at') if _BOX_AT.get('scr') is livegame.LIVE.loading and now is not None else None
    return ["the map's Stamp Box (a pin's rings at its Set, livedata.stamp_box): "
            + ('not read (the UI manager or its two screens not found)' if now is None else f"read, {'up' if now else 'not up'} now")
            + (f"; BoxCursor_00 at entry {at[0]}, AppMenuBG_00 at entry {at[1]} of the manager's table" if at else '')]


def map_close_plan():
    """With the game's map open, what fasttravel needs to close it the way the game's own Travel does after the
    travel has gone (fasttravel._close_map): (plan, None, ''), or (None, the reason code the travel is refused with,
    which reading led to it, for the report: two different readings say a dialog is up).
    Needs livegame's lock held. Everything is found here, before the travel, so that nothing between the travel and
    the flag's write waits for this lock: the game sets the flag a millisecond after its own travel is queued.

    Only one state is closed: the menu's frame and the map tab's screens open (state 2), every other tab's screen
    closed, and both MapData flags 0/0. A map with its own dialog up is refused (the dialog's layer is open; the
    graph's dialog flag was not seen set even then, so it is checked as well but not relied on), and so is a map
    still opening or closing."""
    import loadingfade as lf
    screens = menu_screens()
    if screens == UNREAD:
        return None, 'the app cannot see the game yet', 'the menu screens could not be read'
    maps = [i for i, w in MENU_SCREENS.items() if w == 'the map'] + [MENU_FRAME]
    others = [i for i, w in MENU_SCREENS.items() if w == 'the inventory']
    def states(ids):
        return ', '.join('%#x in state %d' % (i, screens[i][1]) for i in ids)
    if any(screens[i][1] for i in others if i != MAP_DIALOG):
        return None, 'a menu is open: the inventory', states(others)
    if screens[MAP_DIALOG][1]:
        return None, 'a dialog is open on the map', 'its layer: ' + states([MAP_DIALOG])
    if any(screens[i][1] != 2 or not screens[i][0] for i in maps):
        return None, 'the map is opening or closing', states(maps)
    try:
        gd = livegame.LIVE._gamedata('Bool')
        flag = gd.address('Bool', WARP_REQUESTED) if gd else None
        dialog = gd.address('Bool', OPEN_DIALOG) if gd else None
        r = livegame.LIVE.proc
        if flag is None or dialog is None or r is None:
            return None, 'the app cannot close the map', "the MapData flags were not found in the game's data"
        d, f = r.read(dialog, 2), r.read(flag, 2)
        if d != bytes(2):
            return None, 'a dialog is open on the map', 'MapData.IsOpenMessageDialog reads %r' % d
        if f != bytes(2):
            return None, 'the app cannot close the map', 'MapData.IsWarpRequested reads %r' % f
    except (OSError, struct.error, LookupError, ValueError, TypeError) as e:
        return None, 'the app cannot close the map', 'reading the MapData flags: %s' % e
    return {'flag': flag, 'dialog': dialog, 'open': [screens[i][0] for i in maps],
            'shut': [screens[i][0] for i in others if screens[i][0]], 'state': lf.SCREEN_STATE}, None, ''


# The keys the app may ask the game to travel to: an icon's own key (Dungeon133, CheckPoint126, Tower15,
# LargeDungeonWater) where the importer found it to be a travel point of the game's map (importer.add_travel, `travel`).
# The game's start-position tables hold hundreds of other names -- minigames, story events, the places a cutscene puts
# Link -- and the server, not the page, is what keeps them out: anything holding the server's key could otherwise send
# one (audit, 2026-12-02). This is the shape of a key, checked first; _travel_point is the list.
TRAVEL_KEY = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,47}')
# A placed Travel Medallion, by its index in the game's arrays (mapmarks.medallion_spots `i`): Medallion0 to 2.
MEDALLION_KEY = re.compile(r'Medallion([012])')
# The maps a travel may begin on: the world (the surface, the sky, the Depths and the temples are one) and every shrine, a map
# of its own ('Dungeon133'), as on the game's map, which shows Travel by what the icon is and never by where Link stands, and
# whose Travel calls the same function from everywhere (docs/RESEARCH.md "Travel from inside a shrine"). The maps left are the
# title screen's and the opening's. Until 1.4.1 the shrines were left out too, only because it had not been tried (the player,
# 2026-12-24).
TRAVEL_FROM = re.compile(r'MainField|MinusField|Dungeon\d{3}')


def _travel_point(key):
    """The icon with this key that the game's map can travel to, None if there is none, or False when the app's
    icons are not loaded yet."""
    st = appstate.STATE
    if st is None:
        return False
    return next((m for m in st.markers if m.get('key') == key and m.get('travel')), None)


def _unlocked(key):
    """Whether the game, as it holds the save now, would travel to that point: the icon's travel test
    (importer.add_travel: the game's map's own rule, a shrine opened, a temple's warp point open ...), read through
    the live game data. True, False, or None when the app cannot tell -- no markers yet, or no live data. The card
    offers only what this says, and the server checks it again rather than trust the page."""
    st = appstate.STATE
    m = _travel_point(key)
    if not m:
        return None
    seen = {}

    def read(typ):
        def get(h):
            v = livegame.LIVE.field(typ, h)
            if v is None:
                seen['missing'] = True
            return v
        return get

    done = st.test_done(m['travel'], read('Bool'), read('Enum'), set())
    if seen.get('missing'):
        return None                            # (a field that could not be read: not knowing is not "not done")
    return done


def _medallion(i):
    """What a travel to medallion i needs, read from the game now: (unlocked, pos, rot). unlocked is True, False (not
    placed, or the Purah Pad's travel not had: the game's map shows no Travel on it then) or None when the app cannot
    tell. The position and rotation are the game's own MapData.IconData Pos and Rot, the ones its map's Travel reads
    (main+0x215bb4c). Needs livegame's lock held."""
    st = appstate.STATE
    test = getattr(st, 'medallion_travel', None) if st else None
    if not test:
        return None, None, None
    placed = livegame.LIVE.field_array('IntArray', savefields.MEDALLION_SET)
    pos = livegame.LIVE.field_array('Vector3Array', savefields.MEDALLIONS)
    rot = livegame.LIVE.field_array('Vector3Array', savefields.MEDALLION_ROT)
    if not placed or not pos or not rot or min(len(placed), len(pos), len(rot)) <= i:
        return None, None, None
    seen = {}

    def get(h):
        v = livegame.LIVE.field('Bool', h)
        if v is None:
            seen['missing'] = True
        return v
    can = st.test_done(test, get, lambda h: None, set())
    if seen.get('missing'):
        return None, None, None
    return bool(can and placed[i] >= 0), list(pos[i]), list(rot[i])


def _answer(key, name, out):
    """Every exit of travel_to: the reason code kept for the report and the log as it is, the player's words beside
    it, and the attempt recorded either way."""
    why = out.get('why') or ''
    out['code'] = why
    out['why'] = '' if out.get('ok') else PLAIN.get(why, UNSAID)
    out['name'] = name
    health.note_travel(key, name, out)
    return out


def travel_to(req, wait=True):
    """POST /api/travel: make the running game fast travel to the travel point the page names by the game's own key
    (`Dungeon133`, `CheckPoint126`, `Tower15`, `LargeDungeonWater`: importer.add_travel). The app's own refusals come
    first, because fasttravel skips every check
    the game's map makes for itself. Every one of them refuses when its reading cannot be made, rather than letting
    the travel through: an unreadable state is not a safe one (audit, 2026-12-02).

    The reading is taken under the live lock and nothing else is: the travel itself writes into the game and holds
    one of its vtable pointers for a few milliseconds, which must not happen with the lock held.

    A game paused behind the app (its assume_focus = 0) is waited for rather than refused when `wait` is set: the
    answer then says `waiting`, and the travel is made, every check above made again, once the player has clicked
    the game (_wait_for_game)."""
    import fasttravel
    key = (req or {}).get('key')
    if not isinstance(key, str) or not TRAVEL_KEY.fullmatch(key):
        return _answer(key if isinstance(key, str) else '', '', {'ok': False, 'why': 'that is not a place'})
    medal = MEDALLION_KEY.fullmatch(key)
    if medal:
        # (a medallion has no name to send: the game's map sends its Pos and Rot, read below with the rest)
        medal, name = int(medal.group(1)), 'Travel Medallion %d' % (int(medal.group(1)) + 1)
    else:
        point = _travel_point(key)
        if point is False:
            # (the icons not loaded yet: nothing says the key is a travel point, so nothing goes on to the game)
            return _answer(key, '', {'ok': False, 'why': 'the app cannot tell whether that place is unlocked'})
        if point is None:
            return _answer(key, '', {'ok': False, 'why': 'that is not a place'})
        name = point.get('dest')
        if not name:
            return _answer(key, '', {'ok': False, 'why': 'the game cannot travel there'})
    try:
        with livegame.LIVE_LOCK:
            if livegame.LIVE.proc is None:
                livegame.LIVE.position()
            running = livegame.LIVE.proc is not None
            pid = livegame.LIVE.pid
            load = health._try('load', livegame.LIVE.loading_screen) if running else None
            warp = health._try('warp', livegame.LIVE.warping) if running else None
            where = health._try('map', livegame.LIVE.map_name) if running else None
            menu = health._try('menu', menu_open, UNREAD) if running else UNREAD
            plan, closing, why_not = (health._try('mapclose', map_close_plan,
                                                  (None, 'the app cannot close the map', 'its reading raised'))
                                      if running and menu == 'the map' else (None, None, ''))
            pose = (None, None)
            if medal is not None:
                unlocked, *pose = (health._try('unlocked', lambda: _medallion(medal), (None, None, None))
                                   if running else (None, None, None))
            else:
                unlocked = health._try('unlocked', lambda: _unlocked(key)) if running else None
    except Exception as e:                     # noqa: BLE001 (a reading gone wrong refuses; it never lets it through)
        return _answer(key, name, {'ok': False, 'why': 'the app cannot see the game yet', 'detail': str(e)})
    if not running:
        return _answer(key, name, {'ok': False, 'why': 'the game is not running'})
    if load is None or warp is None or where is None or menu == UNREAD:
        return _answer(key, name, {'ok': False, 'why': 'the app cannot see the game yet'})
    if load.get('on'):
        return _answer(key, name, {'ok': False, 'why': 'the game is loading'})
    if warp:
        return _answer(key, name, {'ok': False, 'why': 'Link is already travelling'})
    if not TRAVEL_FROM.fullmatch(where):
        return _answer(key, name, {'ok': False, 'why': 'Link is somewhere the app will not travel from'})
    if menu == 'the map' and plan is None:
        return _answer(key, name, {'ok': False, 'why': closing or 'the app cannot close the map', 'detail': why_not})
    if menu and menu != 'the map':
        # A travel asked for with any other menu up would be taken by the game and the menu would stay over it: only
        # the map has a step that closes it after a travel (MapData.IsWarpRequested, which the app sets for it).
        return _answer(key, name, {'ok': False, 'why': 'a menu is open: ' + menu})
    if unlocked is None:
        return _answer(key, name, {'ok': False, 'why': 'the app cannot tell whether that place is unlocked'})
    if not unlocked:
        return _answer(key, name, {'ok': False, 'why': 'that place is not unlocked yet'})
    if medal is not None:
        out = fasttravel.go_medallion(medal, pose[0], pose[1], pid=pid, close_map=plan)
    else:
        out = fasttravel.go(name, pid=pid, close_map=plan) if plan else fasttravel.go(name, pid=pid)
    if wait and not out.get('ok') and out.get('why') == PAUSED:
        # The game is handed the front when the app's own window is the one in front (the player has just pressed
        # Travel there), and the wait below sees it draw and travels; else the player is asked to click it.
        forward = fasttravel.bring_forward(pid)
        out, start = _wait_for_game(key, name, pid)
        if forward == 'brought forward':
            out['why'] = 'bringing the game forward'
        else:
            out['detail'] = 'not brought forward: ' + forward
        out = _answer(key, name, out)      # recorded before the wait starts, so the report keeps them in order
        start()
        return out
    return _answer(key, name, out)


# A travel asked for while the game is paused behind the app. This recomp can pause whenever its window is not in
# front (assume_focus = 0 in its totk.ini; 1, running behind other windows, is its default since 0.5.2), and a click on
# the app is exactly what puts it behind: nothing can be called into a game that is not drawing. The app hands the
# game the front when its own window is the one in front (fasttravel.bring_forward: Windows allows it only then; a
# call made from the background on 2026-12-01 left the game deaf to keys), else the player clicks the game; either
# way it waits for the game to draw, then travels with every check made again (the player wanted Travel to work with
# either setting, 2026-12-07). One wait at a time; the newest request replaces an older one.
PAUSED = 'the game is paused because its window is not in front'
WAIT_FOR = 60.0       # how long the app waits for the click: the player's time to switch windows, not a measurement
WAIT_STEP = 0.25      # how long between two looks at whether the game draws (fasttravel.Game.drawing)
WAIT_LOOK = 0.04      # how long each look spins: a frame at 25 fps. Shorter than the travel's own look (DRAWING, two
                      # frames at 30 fps), since a look that misses only waits for the next; the spin is what costs
                      # (a quarter of a core at 0.08 s every 0.25 s, for up to a minute; review, 2026-12-07)
_WAIT_LOCK = threading.Lock()
# `going`: the wait has seen the game draw and is travelling. From that moment a cancel is too late and a new request
# is refused, else a cancel the player saw accepted could still travel, or a second travel follow the first (review,
# 2026-12-07).
_WAIT = {'n': 0, 'key': None, 'name': '', 'until': 0.0, 'stop': None, 'last': None, 'going': False}


def _wait_for_game(key, name, pid):
    """Registers a wait for the paused game to draw again. Returns the answer the page is given meanwhile and the
    start of the wait, which the caller runs once that answer is recorded."""
    stop = threading.Event()
    with _WAIT_LOCK:
        old = _WAIT['stop']
        _WAIT['n'] += 1
        n = _WAIT['n']
        _WAIT.update(key=key, name=name, until=time.time() + WAIT_FOR, stop=stop)
    if old is not None:
        old.set()
    thread = threading.Thread(target=_waiter, args=(n, key, name, pid, stop), name='travel-wait', daemon=True)
    return {'ok': False, 'why': 'waiting for the game', 'waiting': True, 'n': n, 'left': WAIT_FOR}, thread.start


def _waiter(n, key, name, pid, stop):
    """The wait itself, on a thread of its own and never under the live lock: it opens the game for itself and
    looks every quarter of a second whether the game draws (fasttravel.Game.drawing, the same look the travel makes).
    The frame counter that look watches counts within a frame and starts again at the next, so two reads a quarter of
    a second apart see the same value whether the game draws or not (measured on the running game, 2026-12-07: the
    first version compared them and would have waited out every minute); only reads in quick succession see it move.
    Once the game draws the travel is asked for again from the start (travel_to, without waiting), so a menu opened,
    a load begun or the place no longer allowed meanwhile refuses it as it would have refused it at first. A game gone or a read that
    failed ends the wait with what went wrong kept for the report; it does not travel."""
    import fasttravel
    until = time.time() + WAIT_FOR
    out, g = None, None
    try:
        g = fasttravel._open(pid)
        while out is None:
            if stop.wait(WAIT_STEP):
                out = _answer(key, name, {'ok': False, 'why': 'the travel was cancelled'})
            elif time.time() > until:
                out = _answer(key, name, {'ok': False, 'why': 'the game was not clicked in time'})
            elif g.drawing(within=WAIT_LOOK):
                break
    except Exception as e:                  # noqa: BLE001 (kept for the report: CLAUDE.md, background searches)
        out = _answer(key, name, {'ok': False, 'why': 'the app lost sight of the game while waiting',
                                  'detail': '%s: %s' % (type(e).__name__, e)})
    finally:
        if g is not None:
            g.close()
    going = False
    if out is None:
        # The last look and the commitment are one step: a request made before it ends this wait (travel_post sets
        # `stop`), and one made after it is refused while this one travels (`going`).
        with _WAIT_LOCK:
            going = _WAIT['n'] == n and not stop.is_set()
            if going:
                _WAIT.update(key=None, going=True)
        if not going:
            out = _answer(key, name, {'ok': False, 'why': 'the travel was cancelled'})
    try:
        if going:
            out = travel_to({'key': key}, wait=False)
    finally:
        with _WAIT_LOCK:
            if going:
                _WAIT['going'] = False
            if _WAIT['n'] == n:
                _WAIT.update(key=None, stop=None,
                             last=dict(out or {'ok': False, 'code': 'the travel could not be finished'}, n=n, key=key))


def travel_state():
    """GET /api/travel: whether a travel is waiting for the game to be clicked, and how the last one ended (`last`,
    with the `n` the waiting answer gave, so that a page knows its own)."""
    with _WAIT_LOCK:
        w = dict(_WAIT)
    waiting = w['key'] is not None or w['going']
    return {'waiting': waiting, 'going': w['going'], 'key': w['key'], 'n': w['n'], 'last': w['last'],
            'left': round(max(0.0, w['until'] - time.time()), 1) if w['key'] is not None else 0.0}


def travel_post(req):
    """POST /api/travel: {"key": ...} asks for a travel (travel_to), {"cancel": true} ends a wait. A new request
    ends an older wait first: the player has chosen somewhere else, or asked again. Once a wait is travelling
    (`going`) neither can stop it: a cancel answers that it is too late, and a new request is refused."""
    cancel = bool((req or {}).get('cancel'))
    with _WAIT_LOCK:
        going = _WAIT['going']
        stop = None if going else _WAIT['stop']
    if going:
        if cancel:
            return dict(travel_state(), too_late=True)
        key = (req or {}).get('key')
        return _answer(key if isinstance(key, str) else '', '', {'ok': False, 'why': 'a travel is already under way'})
    if stop is not None:
        stop.set()
    if cancel:
        return travel_state()
    return travel_to(req)


def live_done():
    """The version of the live done/state strings (bumped when they change), or None where they cannot be had; the
    strings are served by /api/live/done. At most one reading a second."""
    now = time.time()
    if now - _DONE['t'] < 1.0:
        return _DONE['ver']
    _DONE['t'] = now
    play_jump(now)
    base = appstate.STATE.base if appstate.STATE else None
    gb, ge = (livegame.LIVE._gamedata('Bool'), livegame.LIVE._gamedata('Enum')) if base else (None, None)
    if not gb or not ge:
        _DONE['ver'] = None
        return None
    t0 = time.perf_counter()
    sv = base['sv']
    bools, enums = appstate.STATE.live_refs()
    lb, le = gb.read_many('Bool', bools), ge.read_many('Enum', enums)
    if lb is None or le is None:
        _DONE['ver'] = None
        return None
    # Agreement with the shown slot's save, over every Bool and Enum it has (every 20 s, and when the slot changes); and
    # at every refresh for LOAD_SETTLE seconds after the game loaded a save (play_jump): before, the loaded save's flags
    # were laid over the shown slot's for up to 20 s when it was another one (the player's list of 2026-11-30, 11), and a
    # single check at the load can catch the loaded data before it has settled (played_check waits as long).
    when, key, ok = _DONE['checked']
    if key != (id(gb), base['path']) or now - when > 20 or now - _DONE.get('jump_t', -99.0) <= LOAD_SETTLE:
        hs = list(sv.raw.get('Bool', {}))
        allb = gb.read_many('Bool', hs) or {}
        agree = sum(1 for f in hs if f in allb and allb[f] == int(bool(sv.get('Bool', f))))
        es = list(sv.raw.get('Enum', {}))
        alle = ge.read_many('Enum', es) or {}
        eagree = sum(1 for f in es if f in alle and alle[f] == sv.get('Enum', f))
        ok = bool(hs) and agree >= LIVE_DONE_AGREE * len(hs) and eagree >= LIVE_DONE_AGREE * max(1, len(es))
        _DONE['checked'] = (now, (id(gb), base['path']), ok)
        _DONE['agree'] = (agree, len(hs), eagree, len(es))
    if not ok:
        _DONE['ver'] = None
        return None
    # A value that could not be read this time keeps its last good one, else the save's.
    m = _DONE['merged']
    if m.get('path') != base['path']:
        m.clear()
        m['path'] = base['path']
    # The per-object flags (chests, Addison signs, Old map spots) from the game's own table; the save's set if it cannot
    # be read, and the last good reading if one fails.
    flags = gb.object_flags(base['flags'])
    if flags is None:
        flags = m.get('flags', base['flags'])
    # What the strings, the tiles and the sums are worked out from: the flags just read (over the last good ones and the
    # save's) and the per-object flags, for this save and this game data. When none of it changed since the last
    # refresh, that refresh's results stand: working them out again for every marker was most of the refresh, once a
    # second while nothing changed, inside the live readings' lock (the 250-a-second feed stood still meanwhile). The
    # refresh took 2.0% of a core before and 0.84% with this and gamedata.read_many's change (95 us and 39 spread over
    # each reading; spike/liveprof.py prof, 2026-12-18, Link standing still).
    memo = _DONE.get('memo')
    if not (memo and memo[0] is appstate.STATE and memo[1] is appstate.TILES and memo[2] is sv
            and memo[3] == base['path'] and memo[4] == lb and memo[5] == le and memo[6] == flags):
        m.update({('b', f): v for f, v in lb.items()})
        m.update({('e', f): v for f, v in le.items()})
        m['flags'] = flags
        memo = _DONE['memo'] = (appstate.STATE, appstate.TILES, sv, base['path'], lb, le, flags,
                                _done_from(m, sv, flags))
    bits, states, quests, qoff, shown, travel, tiles, book, sums = memo[7]
    # The scalars are read by name through the game's own data at every refresh (play time ticks, and none of them is
    # a flag).
    stats = dict(sums, **savefields.story_counts(livegame.LIVE.field))
    for key, typ, name, scale in (('playtime', 'UInt', savefields.PLAYTIME, 1), ('playtime_total', 'UInt', savefields.PLAYTIME_TOTAL, 1),
                                  ('max_hearts', 'Int', 'PlayerStatus.MaxLife', 4),
                                  ('stamina', 'Float', 'PlayerStatus.MaxStamina', 1000),
                                  ('rupees', 'Int', 'PlayerStatus.CurrentRupee', 1)):
        v = livegame.LIVE.field(typ, name if isinstance(name, int) else savefields.h(name))
        if v is not None:
            stats[key] = v / scale if scale != 1 else v
    # The weapon level, from the game's own counters of the enemies Link defeated (levelsensor.py: 325 Ints, one read
    # of the game's Int table, 0.6 ms), and what the chests whose weapon the game upgrades hold at it: live, not from
    # the last save (the player's list of 2026-11-30, 11). A counter that could not be read keeps its last good value,
    # else the save's, as the flags do; worked out again only when one changed.
    fields = appstate.STATE.sensor_fields()
    gi = livegame.LIVE._gamedata('Int') if fields else None
    ints = gi.read_many('Int', fields) if gi else None
    if ints:
        m.update({('i', f): v for f, v in ints.items()})
    have = tuple(m.get(('i', f), sv.get('Int', f)) for f in fields)
    lv = _DONE.get('level')
    if not (lv and lv[0] is appstate.STATE and lv[1] == have):
        level = levelsensor.weapon_level(appstate.STATE.sensor, lambda f: m.get(('i', f), sv.get('Int', f))) if fields else None
        lv = _DONE['level'] = (appstate.STATE, have, level, appstate.STATE.chest_loot(level))
    stats['weapon_level'] = None if lv[2] is None else round(lv[2], 2)
    return _done_version(now, t0, bits, states, quests, qoff, tiles, shown, travel, book, stats, lv[3])


def _done_from(m, sv, flags):
    """What live_done works out from the flags m (the live ones over the save's, by ('b' or 'e', hash)), sv the shown
    slot's save and the per-object flags: (bits, states, quests, qoff, shown, travel, tiles, book, sums), sums being the
    stats list's numbers that come from the flags (the counts by kind, Korok seeds, places visited, the Compendium)."""
    bits = ''.join('1' if appstate.STATE.test_done(
        x['done'], lambda f: bool(m[('b', f)]) if ('b', f) in m else sv.get('Bool', f),
        lambda f: m[('e', f)] if ('e', f) in m else sv.get('Enum', f), flags) else '0' for x in appstate.STATE.markers)
    states = ''.join(appstate.STATE.test_state(
        x.get('state'), lambda f: bool(m[('b', f)]) if ('b', f) in m else sv.get('Bool', f),
        lambda f: m[('e', f)] if ('e', f) in m else sv.get('Enum', f)) for x in appstate.STATE.markers)
    def en(f):
        return m[('e', f)] if ('e', f) in m else sv.get('Enum', f)

    def bo(f):
        return bool(m[('b', f)]) if ('b', f) in m else sv.get('Bool', f)

    quests = [int(appstate.STATE.test_state({'enum': f}, bo, en)) for f in appstate.STATE.quest_fields]

    class Mixed:
        """The live Bools and Enums over the save's, as boolexp.evaluate reads a save."""
        @staticmethod
        def get(typ, f):
            return bo(f) if typ == 'Bool' else en(f) if typ == 'Enum' else sv.get(typ, f)

    qoff = appstate.STATE.quest_off(quests, Mixed)
    # What the game's map shows by flag (the Crystal Refinery once its Steward Construct is talked to, a dispenser once
    # its tower is open): at once, as the game's map does.
    shown = appstate.STATE.shown(Mixed)
    # Which travel points the game's map would travel to now (importer.add_travel): a temple's the moment its warp
    # point opens, as its map offers it.
    travel = appstate.STATE.travel_open(bo, en, flags)
    # The map tiles' variants, as the save's evaluation gives them but from the live flags: a Skyview Tower's region
    # appears the moment the tower opens it.
    tiles = appstate.TILES.choose(lambda name: boolexp.evaluate(savefields.h(name), appstate.STATE.tile_exp, Mixed, appstate.STATE.enum_values)) if appstate.TILES else None
    book = ''.join(appstate.STATE.test_state({'enum': f}, bo, en) for f in appstate.STATE.book_fields)
    # The numbers the stats list and cards show (the same sums as SaveState.evaluate), from the live flags; the
    # scalars are read by name through the game's own data too (live_done). A value that cannot be read is left out
    # (the page keeps the save's).
    counts = {}
    for mk, b in zip(appstate.STATE.markers, bits):
        n, d = counts.get(mk['type'], (0, 0))
        counts[mk['type']] = (n + 1, d + (b == '1'))
    k_n, k_d = counts.get('korok', (0, 0))
    c_n, c_d = counts.get('korok_carry', (0, 0))
    # (the quests cleared too, by the save's own rule: only the save's count showed before, the player's list of
    # 2026-11-30, 11)
    sums = {'counts': counts, 'korok_seeds': [k_d + 2 * c_d, k_n + 2 * c_n],
            'places': [sum(bo(f) for f in appstate.STATE.visit_fields), len(appstate.STATE.visit_fields)],
            'compendium': [sum(c != '0' for c in book), len(book)],
            'quests': appstate.STATE.quests_done(quests)}
    return bits, states, quests, qoff, shown, travel, tiles, book, sums


def _done_version(now, t0, bits, states, quests, qoff, tiles, shown, travel, book, stats, loot):
    """live_done's last step: a new version when anything the page is sent changed (or Hero's Path grew). loot: what
    the upgraded chests hold, which follows the weapon level in stats (a new level makes a new version)."""
    _DONE['loot'] = loot
    hp_changed = live_heropath()
    if tiles != _DONE.get('tiles'):
        _DONE['tiles_load'] = now - _DONE.get('jump_t', -99.0) < 3
    # Play time ticks every second, so it alone does not make a new version (it is current at the next change).
    stats_key = json.dumps({k: v for k, v in stats.items() if k not in ('playtime', 'playtime_total')}, sort_keys=True)
    if hp_changed or (bits, states, quests, book, stats_key, qoff, tiles, shown, travel) != (
            _DONE['bits'], _DONE['states'], _DONE.get('quests'), _DONE.get('book'), _DONE.get('stats_key'),
            _DONE.get('qoff'), _DONE.get('tiles'), _DONE.get('shown'), _DONE.get('travel')):
        _DONE['bits'], _DONE['states'], _DONE['quests'], _DONE['book'] = bits, states, quests, book
        _DONE['shown'] = shown
        _DONE['travel'] = travel
        _DONE['tiles'] = tiles
        _DONE['qoff'] = qoff
        _DONE['stats'], _DONE['stats_key'] = stats, stats_key
        _DONE['ver'] = (_DONE['ver'] or 0) + 1
    elif _DONE['ver'] is None:
        _DONE['ver'] = 1
    _DONE['cost'] = time.perf_counter() - t0
    return _DONE['ver']


# ---- the Autobuild menu's pictures, kept by the app
#
# The game draws a picture of each build when its Autobuild menu shows it (autobuild.store_pictures), and gives the
# numbers out again on the next draw. While the game runs, the server copies them as they appear (checking the game's
# picture folder every PICTURE_CHECK seconds), whether or not the app's Autobuild page is open, so they are there after
# the game closes. Only files the game wrote in this run of it are taken: at its start the live list is still the
# save's, and pictures left from an earlier run can carry those numbers for other builds.
PICTURE_CHECK = 10.0


_PICTURES = {'t': 0.0, 'seen': None, 'pid': None, 'start': 0.0}


def game_start_time():
    """When the attached game's process started (Unix seconds), from Windows; 0 if unknown."""
    import ctypes
    import memprobe as mp
    if livegame.LIVE.proc is None:
        return 0.0
    ft = [ctypes.c_ulonglong() for _ in range(4)]
    if not mp.k32.GetProcessTimes(livegame.LIVE.proc.h, *[ctypes.byref(f) for f in ft]):
        return 0.0
    return ft[0].value / 1e7 - 11644473600       # FILETIME: 100 ns since 1601


def capture_build_pictures():
    """Copies the pictures the running game has drawn (needs LIVE_LOCK held); returns its (records, places,
    favourites) or None."""
    import autobuild
    try:
        # (at the places measured on 1.4.3 for that build, by the fields' names for every other)
        named = None if livegame.LIVE.found == 'same' else mapmarks.named_autobuild()
        live = autobuild.Live(livegame.LIVE.proc, livegame.LIVE.base, autobuild.MGR).read() if livegame.LIVE.found == 'same' else named.read() if named else None
        numbers = livegame.LIVE.field_array('IntArray', autobuild.PIC_LIST) if live else None
    except (OSError, struct.error, TypeError):
        return None
    if live and numbers:
        if _PICTURES['pid'] != livegame.LIVE.pid:
            _PICTURES.update(pid=livegame.LIVE.pid, start=game_start_time())
        icons = glob.glob(os.path.join(t.cache_root(appstate.game_root()), '*', 'icon'))
        autobuild.store_pictures(live[0], numbers, icons, os.path.join(appstate.CACHE, 'autobuild'), since=_PICTURES['start'])
    return live


def pictures_check():
    """The background check (from live_sample): copy when the game's picture folder changed."""
    now = time.time()
    if livegame.LIVE.proc is None or now - _PICTURES['t'] < PICTURE_CHECK:
        return
    _PICTURES['t'] = now
    try:
        # The newest picture (a redraw can write over a file of the same name, which leaves the folder's time as is).
        seen = max((os.path.getmtime(f) for f in glob.glob(os.path.join(t.cache_root(appstate.game_root()), '*', 'icon', 'Draft_*.png'))),
                   default=None)
    except OSError:
        return
    if seen is not None and seen != _PICTURES['seen']:
        _PICTURES['seen'] = seen
        capture_build_pictures()


# ---- the save the game is playing
#
# The page shows the save the running game plays (asked 2026-11-10: no slot picker). When a save is loaded (the play
# time counter jumps back or ahead of the clock, or first appears) the game's Bools and Enums are compared with every
# slot's save, and the slot is picked among those that match (SaveState.match_slot, savestate.pick_slot): the one the
# game names as loaded from its save list (savefields.SAVE_SLOT, 1.4.0 f), checked against the play time at a load the
# app sees and against the saves the game wrote since at its first sight of a game; the game's own Hero's Path rules out
# the saves of other branches. The loaded one matches exactly (checked on the 6 slots of this PC: 0 differences against
# 7 to 17 for the others). The choice then holds while he plays, since other slots of the same playthrough also differ
# by only a few flags; a save the game writes takes over (it is the game as it is now). Without the game, the newest
# save. 'jump': when the load was seen, None at the first sight of a game that had a save loaded already; 'empty': the
# game was seen with no save loaded (its title screen), so the next play time is a load seen; 'named': the slot the game
# named at the last check; 'first': the slot shown came from a first sight (no load or save seen since), so a change of
# the game's word for it is matched again (the word is set as a save is chosen in the game's list, before its "Load save
# data?" is answered, and goes back to -1 at a Cancel: an app that came in between would keep a slot never loaded).
_PLAYED = {'t': 0.0, 'play': None, 'at': 0.0, 'mtimes': None, 'repick': 0, 'jump': None, 'empty': False,
           'named': None, 'first': False}


def played_check():
    now = time.time()
    if not appstate.STATE or now - _PLAYED['t'] < 1.0:
        return
    _PLAYED['t'] = now
    if livegame.LIVE.proc is None:
        appstate.STATE.played = appstate.STATE.played_how = appstate.STATE.match_info = None
        _PLAYED.update(play=None, mtimes=None, repick=0, jump=None, empty=False, named=None, first=False)
        return
    mt = {s['slot']: s['mtime'] for s in appstate.STATE.slots()}
    play = livegame.LIVE.field('UInt', savefields.PLAYTIME)
    if play:
        last, at = _PLAYED['play'], _PLAYED['at']
        # Play time never runs ahead of the clock (it stops in menus) and never goes back, but on loading a save.
        if last is None or play < last - 2 or play > last + (now - at) + 10:
            _PLAYED['repick'] = 5       # matched over the next seconds, while the loaded data settles
            _PLAYED['jump'] = now if last is not None or _PLAYED['empty'] else None
        _PLAYED['play'], _PLAYED['at'] = play, now
    elif play is not None:
        _PLAYED['empty'] = True
    named = livegame.LIVE.field_unsaved('Int', savefields.SAVE_SLOT)
    if named != _PLAYED['named'] and _PLAYED['first'] and not _PLAYED['repick']:
        _PLAYED['repick'], _PLAYED['jump'] = 1, None
    _PLAYED['named'] = named
    old = _PLAYED['mtimes']
    if old is not None:
        written = [s for s in mt if mt[s] != old.get(s)]
        if written:
            appstate.STATE.played = max(written, key=lambda s: mt[s])
            appstate.STATE.played_how = 'wrote'
            _PLAYED['repick'], _PLAYED['first'] = 0, False
    _PLAYED['mtimes'] = mt
    if _PLAYED['repick'] and play:
        got = appstate.STATE.match_slot(play, None if _PLAYED['jump'] is None else now - _PLAYED['jump'])
        if got is not None:
            appstate.STATE.played, appstate.STATE.played_how = got
        _PLAYED['first'] = _PLAYED['jump'] is None
        _PLAYED['repick'] -= 1


_SPOTS = {}


def live_spots():
    """The Last Location flag and the R.I.P. mark as the game has them right now ({'lastloc', 'rip'}: {pos, layer}
    or None for none), read by name from the game's own data; None while they cannot be read. The game moves the
    Last Location as Link goes (asked 2026-11-11: the map showed the save's until the game saved; the game's data held
    the new place, 1,000 units from the save's). Each place's layer is worked out once (SaveState.spot)."""
    out = {}
    path = appstate.STATE.base['path'] if appstate.STATE and appstate.STATE.base else None
    for key, field in (('lastloc', savefields.FRONTIER_POS), ('rip', savefields.DEAD_POS)):
        v = livegame.LIVE.field('Vector3', field)
        if v is None:
            return None
        k = (field, tuple(round(c, 1) for c in v), path)
        if k not in _SPOTS:
            if len(_SPOTS) > 64:
                _SPOTS.clear()
            _SPOTS[k] = appstate.STATE.spot(v, path) if path else None
        out[key] = _SPOTS[k]
    return out


_SLOW = {}           # key -> (pid, layout, when, value): the readings live_sample takes less often than every reading (_slow)


SLOW_PERIOD = 1.0    # seconds between readings of what changes rarely


# Seconds between readings of what changes at moments, not with every frame the game draws: the places Link is in, his
# layer (the game's and the ground's) and map area, the horse and the riding word. 1/30 s: the page draws 30 frames a
# second by default (frames.js, the frame rate setting), so such a change reaches the page at most 1/30 s and one
# reading later than at every reading, about one drawn frame. What shows them has no timing of its own: the card's
# place line and region; the map's layer (main.js puts it on the position; travel.js's test for the travel's jump goes
# by the distance); the temple map (its switch at a travel's black, dungeonArrive, takes the last reading's places and
# keeps following the next); the riding mark; and the horse's icon, which the page does not interpolate: at the Unlocked
# frame rate it now moves 30 times a second, a horse cantering at 12 units a second (health.py BESIDE_PACE's note) 0.4
# units at a time. A fast travel on the game (2026-12-18, two, the player's) had the layer and the map area follow the
# position's jump within 4 to 20 ms. What the timed features use stays at every reading: Link's position and facing,
# the camera, the warp word, the loading screen's frames and the map's name (travel.js compares the warp word, the map
# and the position of one reading; noteLoad starts the travel's animations from the frame the game is at). At every one
# of 209 readings a second these took 0.14 ms of a reading's 0.41 (profiled 2026-12-18 on the running game: places
# 34 us, the game's layer 21, the ground's 21, the horse 20, riding 20, the map area 26); together with live_done's
# results kept (below), memprobe's kept buffers and read_many, the reader went from 12.4% to 7.2% of a core with Link
# standing still and from 13.2% to 9.0% with him moving (spike/liveprof.py, docs/RESEARCH.md "The live readings' two
# paces").
MOMENT_PERIOD = 1 / 30


def _slow(name, fn, default=None, period=None, key=None):
    '''_try(name, fn) at most once every period seconds (SLOW_PERIOD unless given) for this run of the game, else its
    last value. For what changes rarely (the medallions, R.I.P. and Last Location, the tracked quest, the horse out, the
    save files): read at every one of the 250 samples a second they were most of a sample's 1.2 ms (the medallions alone
    two array reads and a height lookup each: profiled 2026-11-17, audit P-1); and for what changes at moments
    (MOMENT_PERIOD). key: where the value is kept, when two readings share the name their failures are kept under (the
    status rows' keys: 'riding' is the horse and the riding word, 'layer' the game's layer and the ground's). Read again
    at once for another run of the game, another layout (LIVE.prof, made anew at each change: a worked-out layout taking
    the other riding words, health_note, must not be answered by the old words' last value; review 2026-12-18), and a
    clock that went back.'''
    key = key or name
    now, last, prof = time.time(), _SLOW.get(key), getattr(livegame.LIVE, 'prof', None)
    if (last and last[0] == livegame.LIVE.pid and last[1] is prof
            and 0 <= now - last[2] < (SLOW_PERIOD if period is None else period)):
        return last[3]
    v = health._try(name, fn, default)
    _SLOW[key] = (livegame.LIVE.pid, prof, now, v)
    return v


# Link's map layer as the game has it: the layer of the newest point of Hero's Path, which the game keeps at Link as he
# moves (it is rewritten in place until the next point is added: live_heropath) with the layer it has him on (bits 3
# and 4: 0 sky, 1 surface, 2 depths, SaveState.hero_path). His height alone does not tell: on a sky island at 907 (below
# the 950 the height rule took for the sky's start) the game's map and that point said sky while the app said surface
# (found 2026-11-24, Link standing at -1398, 907, 1525). Taken only while the point is at Link (LINK_LAYER_NEAR across:
# both are read in the same sample, and the point's coordinates are whole units); else, as on a build where the path
# is not read, the layer whose ground is nearest under him (mapmarks.ground_layer: worked out after LIVE_LOCK is let
# go, as it reads the map's height files, not the game).
LINK_LAYER_NEAR = 30.0


def link_layer(pos):
    """'sky', 'surface' or 'depths': the layer the game has Link on (see LINK_LAYER_NEAR), or None where it does not
    say (layer_now then goes by the ground)."""
    last = livegame.LIVE.field('Int', savefields.FOOTPRINT_LAST)
    gd = livegame.LIVE._gamedata('UIntArray') if last is not None and last >= 0 else None
    got = gd.array_range('UIntArray', savefields.FOOTPRINT, last, 1) if gd is not None else None
    if got and got[1] and got[1][0]:
        x, z, bits = savefields.footprint_points(got[1][:1], 0)
        if abs(x - pos[0]) <= LINK_LAYER_NEAR and abs(z - pos[2]) <= LINK_LAYER_NEAR and bits & 3 < 3:
            return savefields.LAYER_ENUM_NAMES[bits & 3]
    return None


def layer_now(pos, game_layer):
    """Link's layer: the game's (link_layer), else the one whose ground under him is nearest."""
    return game_layer or mapmarks.ground_layer(pos)


def live_sample(page=False):
    """One reading of the running game, for the page. page: it goes to one (the stream, /api/live), and is not one the
    server makes for itself."""
    with livegame.LIVE_LOCK:
        if livegame.LIVE.proc is not None or appstate.STATE and appstate.STATE.played is not None:
            _slow('save', played_check)
        health._try('pictures', pictures_check)
        vals = health._try('vals', live_values) if livegame.LIVE.proc is not None else None
        seen = health._try('seen', live_seen) if livegame.LIVE.proc is not None else None
        dv = health._try('done', live_done) if livegame.LIVE.proc is not None else None
        fail = health._FAILED.get('done')
        if fail and time.time() - fail[1] < health.FAILED_FOR:
            # live_done raised part of the way: its last version must not pass for a reading (it answers from its
            # own one-second memory in between).
            dv = _DONE['ver'] = None
        pos = health._try('pos', livegame.LIVE.position)
        facing = health._try('facing', lambda: livegame.LIVE.facing(pos)) if pos else None
        camera = health._try('camera', lambda: livegame.LIVE.camera(pos)) if pos else None
        warp = health._try('warp', livegame.LIVE.warping) if livegame.LIVE.proc is not None else None
        load = health._try('load', livegame.LIVE.loading_screen) if livegame.LIVE.proc is not None else None
        # The places Link is inside now, the game's own list (places.py): what the game would answer as the current one
        # ('here', with its text) and all of them, in the list's order; 'base' is the area of his last arrival. 'keys':
        # the places' own names (LargeDungeonThunder, LargeDungeonThunder_2F: the dungeon map and its floor he is on,
        # web/dungeon.js).
        spot = _slow('place', livegame.LIVE.place_now, None, MOMENT_PERIOD) if livegame.LIVE.proc is not None else None
        place = None if spot is None else {'here': spot['here'], 'name': spot['name'], 'base': spot['baseName'],
                                           'all': [p['name'] or p['key'] for p in spot['places']],
                                           'keys': [p['key'] for p in spot['places']]}
        # (the places, the layers, the horse and riding at most MOMENT_PERIOD apart; the map's name at every reading)
        layer = _slow('layer', lambda: link_layer(pos), None, MOMENT_PERIOD, 'layer: game') if pos else None
        where = health._try('map', livegame.LIVE.map_name) if pos else None
        quest = _slow('quest', livegame.LIVE.tracked_quest) if pos else None
        horse, horse_gone = _slow('riding', lambda: livegame.LIVE.horse_now(pos), (None, False), MOMENT_PERIOD,
                                  'riding: horse') if pos else (None, False)
        horse_out = _slow('horse out', livegame.LIVE.horse_out) if pos else None
        riding = _slow('riding', livegame.LIVE.riding, None, MOMENT_PERIOD, 'riding: word') if pos else None
        # Link's stamina by name (Live.stamina), at most MOMENT_PERIOD apart: it moves every frame while he runs, climbs
        # or rests (5 a frame down sprinting, 15 up resting, 2026-12-18), and the card's wheel follows it (web/stamina.js).
        # Not while the loading screen is up, where the game shows no wheel either: as a save loads, the stamina stands at
        # its default, one wheel, for the first 3 to 4 s that Link is there (2026-12-24), and the card's wheel then showed
        # that and flashed as if it had filled.
        stamina = _slow('stamina', livegame.LIVE.stamina, None, MOMENT_PERIOD) if pos and not (load and load.get('on')) else None
        medallions = _slow('medallions', lambda: mapmarks.medallion_spots(livegame.LIVE.field_array('Vector3Array', savefields.MEDALLIONS),
                                                                 livegame.LIVE.field_array('IntArray', savefields.MEDALLION_SET))) if pos else None
        spots = _slow('spots', live_spots) if pos else None
        blocked_for = time.time() - livegame.LIVE.blocked[1] if livegame.LIVE.blocked and livegame.LIVE.proc is None else 0
        sample = {'running': livegame.LIVE.proc is not None, 'pos': pos, 'layer': layer, 'facing': facing, 'camera': camera, 'warp': warp, 'load': load, 'place': place, 'area': None,
                  'map': where, 'horse': horse, 'horseGone': horse_gone, 'horseOut': horse_out, 'riding': riding,
                  'stamina': stamina, 'medallions': medallions, 'spots': spots, 'vals': vals, 'seen': seen, 'dv': dv,
                  'tracked': appstate.STATE.quest_index(quest) if quest is not None and appstate.STATE else None,
                  'support': livegame.LIVE.support(), 'blocked': blocked_for > health.BLOCKED_AFTER, 'starting': 0 < blocked_for <= health.BLOCKED_AFTER,
                  'denied': livegame.LIVE.denied and livegame.LIVE.proc is None,
                  # A game version with no table of its own, whose layout the app is still working out (autolayout.py).
                  'learning': bool(livegame.LIVE.proc is not None and livegame.LIVE.auto and livegame.LIVE.auto['state'] == 'looking')}
        health.health_note(sample)
        # How many live features do not work on this game (the panel's line; the list is /api/live/health).
        # 'noLink': Link's position is known not to be readable on this game (the panel then says live tracking does not
        # work with this version or recomp, and not only that some features do not).
        h = health._try('health', health.live_health, None) if sample['running'] else None
        guide = h and h.get('guide')
        sample = dict(sample, health=h['problems'] if h else (1 if sample['running'] else 0),
                      # (the experimental version's steps: how many of those that must be done are, for the panel's line)
                      experimental=None if not guide else {'done': sum(s['state'] in ('ok', 'earlier') for s in guide if not s['optional']),
                                                           'total': sum(not s['optional'] for s in guide)},
                      noLink=bool(h and any(r['key'] == 'pos' and r['state'] == 'off' for r in h['rows'])) or sample['blocked'] or sample['denied'],
                      # Whether the app can make the game fast travel (fasttravel.py): the status row
                      # works it out once a second, and the page shows its action only where it is on.
                      travel=bool(h and any(r['key'] == 'travel' and r['state'] == 'ok' for r in h['rows'])))
    if pos:
        # (from the game's files, not its memory: after the lock) His layer where the game does not say it, and the
        # map area he is in on it, from the game's own area grid (areagrid.py): exact, at most MOMENT_PERIOD apart.
        layer = sample['layer'] = _slow('layer', lambda: layer_now(pos, layer), layer, MOMENT_PERIOD, 'layer: ground')
        sample['area'] = _slow('area', lambda: livegame.LIVE.area_now(pos, layer), None, MOMENT_PERIOD)
    # The map's stamps and pins: a number that changes whenever they do (mapmarks.marks_version), at most MOMENT_PERIOD
    # apart, on which the page asks for them at once (web/stamps.js noteMarks). After LIVE_LOCK: the marks' reader takes
    # its own lock and then LIVE_LOCK (by the fields' names, mapmarks.named_marks), as /api/marks does.
    sample['marks'] = _slow('marks', mapmarks.marks_version, None, MOMENT_PERIOD) if sample['running'] else None
    # The voice memories (voicememories.py): [what their sensor says for where Link is, or None while it is off; the
    # version of what is found]. At every reading, as his whole way is looked at and not only where he is now and then.
    # (With the game closed too: both windows learn from it that a memory was given its sound, or the switch turned.)
    # Only a reading that goes to a page: one found by a reading no page hears of, as the first one the server makes at its
    # start, would be found without its sheet and its sound.
    sample['voice'] = health._try('voice', lambda: voicememories.MEMORIES.note(
        pos, sample['map'], bool(load and load.get('on')))) if page else None
    return sample
