"""Voice memories, as Nintendo's Zelda Notes has them (1.5.0; docs/RESEARCH.md "Voice memories"): 240 places in the game
where Zelda (the surface), Rauru (the sky) or Master Kohga (the Depths) has something to tell when Link comes near. The
app ships the places and titles (voice_memories.json, made by spike/voice_merge.py) and nothing of Nintendo's: the sounds
and their words are the player's own files (voicefiles.py), the sensor's chimes are read from the player's own game.

This module holds the places, which of them are found (kept by the app, for all saves, as the official app keeps them),
and what the sensor says for Link's position (Memories.note, called for every live reading by livedata.live_sample).
Nothing is looked for while the sensor is off, which it is until the player turns it on."""
import json
import math
import os
import threading
import time

import appstate
import totkfmt as t

HERE = os.path.dirname(os.path.abspath(__file__))
PLACES = os.path.join(HERE, 'voice_memories.json')
LAYERS = {'Zelda': 'surface', 'Rauru': 'sky', 'Kohga': 'depths'}

# How near Link must be, in the game's units, is each memory's own (voice_memories.json, from spike/voice_subjects.tsv): 7 for a thing one
# walks up to, as far as it reaches for a larger one (the fountain's round wall), 15 for a place all round him (a wood, a village, a view).
# Straight through the air, for the height counts: in a recording of the official app Zelda 4, 45 above Zelda 5, is not found with it, and
# Zelda 10, 130 above Zelda 9, only after an Ascend. The nine told in a house (the hall of Lookout Landing, Zelda 69, was the first) are
# found inside its walls alone (beyond), however near he is outside them. Where the guides stand for a memory out of its reach (up to 14
# from it, with a building between), it is found within FOUND_NEAR of there too. docs/RESEARCH.md "Voice memories", "How near".
FOUND_NEAR = 7.0
# No room reaches farther than this from its memory's place (15.1 the farthest corner, Zelda 80): from farther off no wall is looked at.
ROOM_REACH = 20.0
# The sensor's two steps: one pulse a beat while a memory is in its reach, two once it is near. The step between them was
# read off recordings of the official app as about 40 units (two pulses at 39, one at 47). Its outer reach is the player's
# choice (2026-12-25; 200 before): no recording shows where the official one ends.
SENSOR_NEAR = 40.0
SENSOR_FAR = 100.0
# A step already taken is kept until Link is this much farther, so that standing on the line does not make it flutter.
SENSOR_HOLD = 2.0
SILENT, FAR, NEAR = 0, 1, 2

# Between two readings Link's way is taken as straight and the whole of it is looked at, so running past a place finds it
# however fast he goes (the official app looks once every beat of its sensor, 2.5 s, and can miss one: the first of our
# departures from it); but in a room he must stand himself (beyond). A longer step, or one after a longer silence, is a travel or a
# load, not a way he went: the live readings come 4 to 13 ms apart, and nothing in the game carries him 60 units in one.
STEP_LONGEST = 60.0
STEP_SILENCE = 1.0
# How long until voice.json is tried again where another program had it open (Memories.catch_up): a bound on the wait.
RETRY = 2.0
# The maps whose coordinates are the world's; a shrine's inside has its own, round the world's middle. (The running game says
# MainField in the Depths too: 1.4.3, 2026-12-23. MinusField is the Depths in its files.)
WORLD_MAPS = (None, 'MainField', 'MinusField')


def ident(who, no):
    return f'{who.lower()}-{no}'


def way_off(p, a, b):
    """How near the straight way from a to b comes to p."""
    ab = [y - x for x, y in zip(a, b)]
    long = sum(c * c for c in ab)
    k = 0.0 if not long else max(0.0, min(1.0, sum((q - x) * c for q, x, c in zip(p, a, ab)) / long))
    return math.dist(p, [x + k * c for x, c in zip(a, ab)])


def beyond(p, reach, pos, was=None):
    """How far Link at pos is from finding the memory at p: there, and nearer, he does (0 or less). reach: how near to it he must come, on
    his straight way from was where that is told; or the room it is found in, [[its lowest height, its highest], [x, z], [x, z], ...], the
    corners of its outline on the map one after the other: in it he must stand himself, as a way between two readings can cross a corner of
    the house from outside."""
    if isinstance(reach, list):
        far = math.dist(p, pos) - ROOM_REACH
        if far > 0:
            return far                                  # (at least so far: enough to know when to look again, at half the time)
        (low, high), *walls = reach
        x, y, z = pos
        inside, off = False, math.inf
        for a, b in zip(walls, walls[1:] + walls[:1]):
            if (a[1] > z) != (b[1] > z) and x < a[0] + (z - a[1]) / (b[1] - a[1]) * (b[0] - a[0]):
                inside = not inside                     # (a line from him to the east crosses the outline an odd number of times)
            off = min(off, way_off((x, z), a, b))
        return math.hypot(0.0 if inside else off, max(low - y, y - high, 0.0))
    return (math.dist(p, pos) if was is None else way_off(p, was, pos)) - reach


class Memories:
    """The places, what is found of them, and the sensor. File: appstate.VOICE_FILE, {"v": 1, "on": whether the sensor is
    on, "found": {id: when, Unix seconds}, "sounds": {id: the player's file for it (voicefiles.py)}}."""

    def __init__(self):
        self.lock = threading.RLock()
        self.all, self.titles, self.by_id, self.languages = [], {}, {}, []
        self.spots = {}          # where each is found: {id: [(position, how near, or the room)]} (beyond), its own first
        self.data = {'v': 1, 'on': False, 'found': {}, 'sounds': {}}
        self.loaded = self.error = None
        self.unread = False      # voice.json is there and could not be read yet: nothing is changed until it is
        self.unsaved = False     # what was found last is not in it yet
        self.retry = 0.0         # when either is tried again (time.monotonic)
        # (counted on from the clock, as livedata's: a page that outlives a restart of the server must not take the new
        # server's state for the one it has)
        self.ver = int(time.time() * 1000)
        self.prev = None         # the last reading: (when, position)
        self.seen = None         # the last full look: (position, how far Link may go before anything can change)
        self.state = SILENT

    # ---- the file

    def load(self, change=False):
        """The places and the player's file, once (again when VOICE_FILE is another one: a test server's). A file that another
        program has open is whole and holds what the player found: it is tried again, every RETRY seconds and for a change the
        player makes (change), and nothing can be changed before it is read: an OSError then."""
        with self.lock:
            first = self.loaded != appstate.VOICE_FILE
            if not first and not (self.unread and (change or time.monotonic() >= self.retry)):
                return self
            if not self.all:
                with open(PLACES, encoding='utf-8') as f:
                    listed = json.load(f)
                self.languages = listed['languages']
                for who, no, pos, near, titles, *stand in listed['memories']:
                    area = max((int(k), name) for k, name in listed['areas'][who].items() if int(k) <= no)[1]
                    m = {'id': ident(who, no), 'who': who, 'no': no, 'pos': pos, 'layer': LAYERS[who], 'title': titles[0], 'area': area}
                    self.all.append(m)
                    self.spots[m['id']] = [(pos, near), *((p, FOUND_NEAR) for p in stand)]
                    self.by_id[m['id']] = m
                    self.titles[m['id']] = titles
            data = {'v': 1, 'on': False, 'found': {}, 'sounds': {}}
            self.error, self.unread = None, False
            try:
                text = self.text(20 if first or change else 1)
                if text is not None:
                    kept = json.loads(text)
                    # (what a later version wrote beside these is kept as it is)
                    data = {**kept, 'on': bool(kept.get('on')),
                            'found': {k: v for k, v in dict(kept.get('found') or {}).items() if k in self.by_id},
                            'sounds': {k: v for k, v in dict(kept.get('sounds') or {}).items()
                                       if k in self.by_id and isinstance(v, dict) and isinstance(v.get('file'), str)}}
            except (OSError, ValueError, AttributeError, TypeError) as e:
                self.error, self.unread, self.retry = f'{type(e).__name__}: {e}', True, time.monotonic() + RETRY
                if not isinstance(e, OSError):
                    try:
                        self.set_aside()
                    except OSError:
                        pass            # (broken, and held as well: the next try sets it aside)
            self.data, self.loaded = data, appstate.VOICE_FILE
            if first or not self.unread:
                self.changed()
            if change and self.unread:
                raise OSError("another program has the app's file of your voice memories open: try again in a moment")
            return self

    @staticmethod
    def text(tries=20):
        """What stands in the player's file, or None where there is none yet. Another program can have it open for a moment (a
        virus scanner, a backup): tried again for up to a second, as write_json does."""
        for i in range(tries):
            try:
                with open(appstate.VOICE_FILE, encoding='utf-8') as f:
                    return f.read()
            except FileNotFoundError:
                return None
            except PermissionError:
                if i == tries - 1:
                    raise
                time.sleep(0.05)

    def set_aside(self):
        """A file that is broken is set aside, not written over: what the player found may still be read out of it. Each under a
        name of its own, beside it."""
        k, to = 1, appstate.VOICE_FILE + '.unread'
        while os.path.exists(to):
            k += 1
            to = f'{appstate.VOICE_FILE}.unread{k}'
        os.replace(appstate.VOICE_FILE, to)
        self.unread = False

    @staticmethod
    def asides():
        """The files set aside, by name."""
        folder, name = os.path.split(appstate.VOICE_FILE)
        try:
            return sorted(n for n in os.listdir(folder) if n.startswith(name + '.unread'))
        except OSError:                 # (no data folder yet)
            return []

    def changed(self):
        """Something the page shows changed: a new version, and the next reading looks again."""
        self.ver += 1
        self.seen = None

    def keep(self):
        """A change the player made: tells the pages and writes the file. Needs self.lock held, and load(change=True) before it."""
        self.changed()
        self.save()

    def save(self, tries=20):
        self.unsaved = True
        t.write_json(appstate.VOICE_FILE, self.data, tries, ensure_ascii=False)
        self.unsaved = False

    def catch_up(self):
        """What waits for voice.json while another program has it open: reading it, or writing down what was found. The live
        readings call this, so it is tried once and then again RETRY seconds later, and never waited for."""
        with self.lock:
            self.load()
            if self.unsaved and time.monotonic() >= self.retry:
                self.retry = time.monotonic() + RETRY
                try:
                    self.save(1)
                except OSError:
                    pass                # (found all the same: only not in the file yet, and the report says so)

    # ---- what the player changes

    def set_on(self, on):
        with self.lock:
            self.load(change=True)
            if self.data['on'] != bool(on):
                self.data['on'] = bool(on)
                self.prev, self.state = None, SILENT
                self.keep()

    def reset(self):
        """Every memory not found again (the sounds stay)."""
        with self.lock:
            self.load(change=True)
            if self.data['found']:
                self.data['found'] = {}
                self.keep()

    # ---- Link's way

    def note(self, pos, where=None, loading=False, now=None):
        """What a live reading is told: [the sensor's state (None: off), the version]. pos: Link's position or None; where:
        the map he is on (livegame.map_name); loading: a loading screen is up. Marks what he came near to as found.
        A look at every place takes 0.13 ms; between looks Link must have gone as far as the nearest step of the sensor is
        from him (self.seen), so nearly every one of the 250 readings a second costs one distance."""
        if self.loaded != appstate.VOICE_FILE or self.unread or self.unsaved:
            self.catch_up()
        if not self.data['on']:
            return [None, self.ver]
        if pos is None or loading or where not in WORLD_MAPS:
            self.prev, self.state = None, SILENT
            self.seen = None
            return [SILENT, self.ver]
        now = time.perf_counter() if now is None else now
        with self.lock:
            was, self.prev = self.prev, (now, pos)
            if self.seen and math.dist(pos, self.seen[0]) < self.seen[1]:
                return [self.state, self.ver]
            start = pos
            if was and now - was[0] <= STEP_SILENCE and math.dist(was[1], pos) <= STEP_LONGEST:
                start = was[1]
            found = self.data['found']
            # (each spot of those not found: how far it is, and how far he is from finding the memory there)
            left = [(m['id'], math.dist(p, pos), beyond(p, r, pos), p, r) for m in self.all if m['id'] not in found for p, r in self.spots[m['id']]]
            step = math.dist(start, pos)        # (one he is farther from than he went was not reached on the way either)
            near = [i for i, _, off, p, r in left if off <= step and beyond(p, r, pos, start) <= 0]
            if near:
                when = int(time.time())
                for i in near:
                    found[i] = when
                left = [s for s in left if s[0] not in near]
                self.changed()
                self.unsaved = True
                self.catch_up()
            gap = min((s[1] for s in left), default=math.inf)
            edges = [SENSOR_NEAR + (SENSOR_HOLD if self.state == NEAR else 0),
                     SENSOR_FAR + (SENSOR_HOLD if self.state >= FAR else 0)]
            self.state = NEAR if gap <= edges[0] else FAR if gap <= edges[1] else SILENT
            edges = [SENSOR_NEAR + (SENSOR_HOLD if self.state == NEAR else 0),
                     SENSOR_FAR + (SENSOR_HOLD if self.state >= FAR else 0)]
            self.seen = (pos, min(*(abs(gap - e) for e in edges), *(s[2] for s in left)) if left else math.inf)
            return [self.state, self.ver]

    # ---- what the page is sent

    def public(self):
        """GET /api/voice: every memory (the page decides what it shows of one not found), the sensor's switch, and where the
        player's file is in trouble: held (by another program, for now), aside (the names of those that were broken)."""
        self.load()
        with self.lock:
            found, sounds = self.data['found'], self.data['sounds']
            return {'ver': self.ver, 'on': self.data['on'], 'held': self.unread, 'aside': self.asides(), 'memories': [
                {**m, 'found': found.get(m['id'], 0), **({'sound': 1} if m['id'] in sounds else {}),
                 **({'words': 1} if sounds.get(m['id'], {}).get('text') else {}),
                 # (its picture's own name: the page asks for another one by another address)
                 **({'scene': sounds[m['id']]['scene']} if sounds.get(m['id'], {}).get('scene') else {}),
                 **({'exact': 1} if sounds.get(m['id'], {}).get('exact') else {}), **self.looks(sounds.get(m['id'], {}))} for m in self.all]}

    @staticmethod
    def looks(sound):
        """What the page marks a memory for, as something to put right: wrong, the kinds of what is wrong with its sound
        (voicecheck.py), and unlike: its words are known not to be its own to the letter; or fine, where the player has said that it is
        all right as it is."""
        if sound.get('fine'):
            return {'fine': 1}
        wrong = [w[0] for w in sound.get('wrong') or ()]
        return {**({'wrong': wrong} if wrong else {}), **({'unlike': 1} if sound.get('text') and sound.get('exact') is False else {})}

    def report(self):
        """The report's line (gamereport.game_report): numbers only, no names of the player's files."""
        self.load()
        d = self.data
        bad = ''
        if self.error:
            bad = f'; the file could not be read{" yet" if self.unread else " and was set aside"} ({self.error.split(":")[0]})'
        if self.unsaved:
            bad += '; what was found last is not in the file yet'
        return [f"voice memories: the sensor {'on' if d['on'] else 'off'}, {len(d['found'])} of {len(self.all)} found, "
                f"{len(d['sounds'])} with a sound, {sum(1 for s in d['sounds'].values() if s.get('text'))} with words, "
                f"{sum(1 for s in d['sounds'].values() if s.get('scene'))} with a picture; "
                f"the last reading's state {self.state}{bad}"]


MEMORIES = Memories()


# ---- the sensor's chimes

# The game's own sounds of its Shrine Sensor, by how strong they are. The official app has a tone of its own that is in no
# file here; the game's stand in for it, from the player's own copy (bwav.py), so nothing is shipped.
CHIMES = {'low': 'Sound/Resource/Stream/Sys_Item_PuruaSensor_Low.bwav',
          'mid': 'Sound/Resource/Stream/Sys_Item_PuruaSensor_Mid.bwav',
          'high': 'Sound/Resource/Stream/Sys_Item_PuruaSensor_High.bwav'}
_CHIMES = {}


def chime(which):
    """The WAV bytes of one of CHIMES, or None where the game has no such file (the page then makes a tone itself)."""
    if which not in CHIMES:
        return None
    if which not in _CHIMES:
        import bwav
        try:
            _CHIMES[which] = bwav.wav((appstate.TILES.r if appstate.TILES else t.RomFS()).raw(CHIMES[which]))
        except (KeyError, OSError, bwav.BadSound) as e:
            import applog
            applog.note(f'the sensor chime {which}', e)
            _CHIMES[which] = None
    return _CHIMES[which]
