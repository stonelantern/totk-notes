"""Checks the live sampler's two paces (livedata.live_sample) on a made-up game, on a made-up clock: what the page's
timed features use is read at every reading (Link's position and facing, the camera, the warp word, the loading
screen, the map's name), and the voice memories are asked at every one, with those (a place run past in 0.1 s must not
be missed); what changes at moments (the places, the game's layer and the ground's, the horse, the
riding word, the map area, the number of the map's stamps and pins) at most every 1/30 s, its last value sent in
between and read again at once for another run of the game, another layout (the riding words a worked-out layout
switches to) and a clock gone back; the marks' number read outside LIVE_LOCK (their reader takes its own lock first,
then LIVE_LOCK, as /api/marks does), and not while the game does not run; and a failure
is still kept under the reading's own name (the status rows' keys: 'riding' for the horse and the riding word, 'layer'
for both layers). No stamina while the loading screen is up. That live_done works its strings out again only when something they come from changed (a Bool or an
Enum read, the per-object flags, the save, the slot, the game data, the map tiles' data), while the scalars it sends
(rupees) are read at every refresh. And that Link's position is the first copy another agrees with (Live.agreeing).

  test_livetiers.py         runs every check; exit code 1 if one fails
"""
import collections
import contextlib
import time

from testkit import check, done, patched
import server  # noqa: F401  (puts app/ on the path)
import appstate  # noqa: E402
import applog  # noqa: E402
import health  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402
import voicememories  # noqa: E402
import savefields  # noqa: E402
import savestate  # noqa: E402

# The pace of the readings that change at moments, from its rule (the page's default 30 frames a second), not taken
# from the code's constant.
MOMENT = 1 / 30
STEP = 0.004            # the feed's own pace, a reading every 4 ms
EVERY_READING = ('position', 'facing', 'camera', 'warping', 'loading_screen', 'map_name')
AT_MOMENTS = ('place_now', 'link_layer', 'horse_now', 'riding', 'layer_now', 'area_now', 'stamina', 'marks_version')


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class Game:
    """A made-up running game whose readings count their calls; a reading named in fail raises."""

    def __init__(self):
        self.calls = collections.Counter()
        self.proc, self.pid, self.blocked, self.denied, self.auto = object(), 1, None, False, None
        self.prof = {}          # the layout in use (livegame.Live.prof: made anew when it changes)
        self.ride, self.fail = False, set()
        self.marks_locked = []
        self.load = {'on': False}
        self.heard = []         # what the voice memories were asked with

    def _got(self, name, value):
        self.calls[name] += 1
        if name in self.fail:
            raise OSError(f'{name} could not be read')
        return value

    def position(self):
        return self._got('position', [1.0, 2.0, 3.0])

    def facing(self, pos):
        return self._got('facing', [0.0, 1.0])

    def camera(self, pos):
        return self._got('camera', [1.0, 0.0])

    def warping(self):
        return self._got('warping', False)

    def loading_screen(self):
        return self._got('loading_screen', self.load)

    def map_name(self):
        return self._got('map_name', 'MainField')

    def place_now(self):
        return self._got('place_now', {'here': 7, 'name': 'Lookout Landing', 'baseName': None,
                                       'places': [{'key': 'Lookout', 'name': 'Lookout Landing'}]})

    def horse_now(self, pos):
        return self._got('horse_now', ([5.0, 0.0, 5.0], False))

    def riding(self):
        return self._got('riding', self.ride)

    def stamina(self):
        return self._got('stamina', {'now': 2400, 'tired': False, 'extra': 0})

    def area_now(self, pos, layer):
        return self._got('area_now', 'Hyrule Field')

    def tracked_quest(self):
        return None

    def horse_out(self):
        return None

    def field_array(self, typ, h):
        return None

    def support(self):
        return 'same'

    def marks_version(self):
        # (whether LIVE_LOCK is held at the call: the marks' reader takes its own lock and then LIVE_LOCK, and the
        # sampler holding LIVE_LOCK while it waits for the reader's lock would deadlock against /api/marks)
        self.marks_locked.append(livegame.LIVE_LOCK._is_owned())
        return self._got('marks_version', 0x1234ABCD)

    def note(self, pos, where, loading):
        self.heard.append((pos, where, loading))
        return self._got('voice', [1, 77])


@contextlib.contextmanager
def sampler(game, clock):
    """live_sample on the made-up game: the readings that keep their own once-a-second pace and the status list
    left out, the clock made up, and the caches empty."""
    with contextlib.ExitStack() as s:
        s.enter_context(patched(livegame, LIVE=game))
        s.enter_context(patched(livedata, _SLOW={},
                                link_layer=lambda pos: game._got('link_layer', 'sky'),
                                layer_now=lambda pos, layer: game._got('layer_now', layer or 'by ground'),
                                live_values=lambda: None, live_seen=lambda: None, live_done=lambda: None,
                                pictures_check=lambda: None, played_check=lambda: None, live_spots=lambda: None))
        s.enter_context(patched(health, _FAILED={}, _LOGGED={}, health_note=lambda sample: None, live_health=lambda: None))
        s.enter_context(patched(applog, note=lambda what, err: None))
        s.enter_context(patched(appstate, STATE=None))
        s.enter_context(patched(mapmarks, medallion_spots=lambda a, b: [], marks_version=game.marks_version))
        s.enter_context(patched(voicememories, MEMORIES=game))
        s.enter_context(patched(time, time=clock))
        yield


def by_rule(times):
    """How many readings at moments the rule allows over these times: one, then one each time MOMENT has passed."""
    n, last = 0, None
    for t in times:
        if last is None or t - last >= MOMENT:
            n, last = n + 1, t
    return n


def check_paces():
    game, clock = Game(), Clock(1000.0)
    times = [1000.0 + k * STEP for k in range(100)]
    samples = []
    with sampler(game, clock):
        for k, t in enumerate(times):
            clock.t = t
            if k == 50:
                game.ride = True
            samples.append(livedata.live_sample(True))
        for name in EVERY_READING:
            check(f'{name}: read at every one of 100 readings', game.calls[name] == 100, game.calls[name])
        want = by_rule(times)
        for name in AT_MOMENTS:
            check(f'{name}: read {want} times in 0.4 s (at most every 1/30 s)', game.calls[name] == want,
                  game.calls[name])
        check('between its readings, each sample carries the last values',
              all(s['place'] and s['place']['name'] == 'Lookout Landing' and s['horse'] == [5.0, 0.0, 5.0]
                  and s['area'] == 'Hyrule Field' and s['layer'] == 'sky' and s['riding'] is not None
                  and s['stamina'] == {'now': 2400, 'tired': False, 'extra': 0} for s in samples),
              [(s['place'], s['horse'], s['area'], s['layer'], s['riding']) for s in samples if not s['area']][:2])
        first = next(k for k in range(50, 100) if samples[k]['riding'])
        check('a change shows within 1/30 s and one reading', (first - 50) * STEP <= MOMENT + STEP + 1e-9, first)
        check('... and not before it was read', not any(s['riding'] for s in samples[:50]))
        check("the marks' number in every sample", all(s['marks'] == 0x1234ABCD for s in samples), [s['marks'] for s in samples[:3]])
        check("... read without LIVE_LOCK held, every time", game.marks_locked and not any(game.marks_locked), game.marks_locked[:5])
        check('the voice memories: asked at every one of 100 readings, with the position, the map and that nothing loads',
              game.heard == [([1.0, 2.0, 3.0], 'MainField', False)] * 100 and all(s['voice'] == [1, 77] for s in samples), (len(game.heard), game.heard[:1]))
        # One the server makes for itself (its first one, at the start): a memory found by it would be found unheard.
        check('... but not by a reading that goes to no page', livedata.live_sample()['voice'] is None and len(game.heard) == 100, len(game.heard))
        game.load = {'on': True}
        clock.t += STEP / 2
        livedata.live_sample(True)
        check('... and that something loads, when it does', game.heard[-1] == ([1.0, 2.0, 3.0], 'MainField', True), game.heard[-1])
        game.load = {'on': False}
        # Another run of the game (its pid) within the period: everything is read again at once.
        before = dict(game.calls)
        game.pid = 2
        clock.t = times[-1] + STEP
        livedata.live_sample()
        for name in AT_MOMENTS:
            check(f'{name}: read again at once for another run of the game', game.calls[name] == before[name] + 1,
                  (before[name], game.calls[name]))
        # Another layout within the period (a worked-out one taking the other riding words, health_note): the old
        # words' last value must not answer for the new ones.
        before = dict(game.calls)
        game.prof = dict(game.prof, RIDING='the other words')
        clock.t += STEP
        livedata.live_sample()
        check('another layout: read again at once', all(game.calls[n] == before[n] + 1 for n in AT_MOMENTS),
              [(n, before[n], game.calls[n]) for n in AT_MOMENTS])
        # The clock going back (Windows setting its time): read again, not held until it catches up.
        before = dict(game.calls)
        clock.t -= 10.0
        livedata.live_sample()
        check('the clock gone back: read again at once', all(game.calls[n] == before[n] + 1 for n in AT_MOMENTS),
              [(n, before[n], game.calls[n]) for n in AT_MOMENTS])


def check_loading():
    """No stamina while the loading screen is up: the game shows no wheel then, and that of a loading save is still its default."""
    game, clock = Game(), Clock(4000.0)
    with sampler(game, clock):
        game.load = {'on': True, 'st': 2}
        s = livedata.live_sample()
        check('the loading screen up: no stamina, the rest as ever', s['stamina'] is None and s['pos'] == [1.0, 2.0, 3.0] and s['map'] == 'MainField'
              and s['area'] == 'Hyrule Field', (s['stamina'], s['pos'], s['map'], s['area']))
        game.load = {'on': False}
        clock.t += 0.001
        s = livedata.live_sample()
        check('... gone: read at once', s['stamina'] == {'now': 2400, 'tired': False, 'extra': 0}, s['stamina'])
        game.load = None
        clock.t += 2 * MOMENT
        s = livedata.live_sample()
        check('a game whose loading screen is not read: read all the same', s['stamina'] is not None and game.calls['stamina'] == 2, game.calls['stamina'])


def check_marks_off():
    game, clock = Game(), Clock(3000.0)
    with sampler(game, clock):
        game.proc = None
        s = livedata.live_sample()
        check("the game not running: no marks' number, and their reader not asked", s['marks'] is None and game.calls['marks_version'] == 0,
              (s['marks'], game.calls['marks_version']))
        game.proc = object()
        clock.t += 0.001
        check('... running again: read at once', livedata.live_sample()['marks'] == 0x1234ABCD and game.calls['marks_version'] == 1)


def check_failures():
    game, clock = Game(), Clock(2000.0)
    with sampler(game, clock):
        game.fail = {'riding'}
        s = livedata.live_sample()
        check("the riding word failing: kept under 'riding'", 'riding' in health._FAILED and s['riding'] is None,
              sorted(health._FAILED))
        game.fail = {'horse_now'}
        health._FAILED.clear()
        clock.t += 0.05
        s = livedata.live_sample()
        check("the horse failing: kept under 'riding' too", 'riding' in health._FAILED and s['horse'] is None,
              sorted(health._FAILED))
        game.fail = {'link_layer'}
        health._FAILED.clear()
        clock.t += 0.05
        livedata.live_sample()
        check("the game's layer failing: kept under 'layer'", 'layer' in health._FAILED, sorted(health._FAILED))
        game.fail = {'map_name'}
        health._FAILED.clear()
        clock.t += 0.001
        livedata.live_sample()
        check("the map's name (every reading) failing: kept under 'map'", 'map' in health._FAILED,
              sorted(health._FAILED))
        game.fail = {'voice'}
        health._FAILED.clear()
        clock.t += 0.001
        s = livedata.live_sample(True)
        check("the voice memories failing: kept under 'voice', the reading itself whole", 'voice' in health._FAILED and s['voice'] is None
              and s['pos'] == [1.0, 2.0, 3.0], (sorted(health._FAILED), s['voice']))


# ---- live_done: worked out again only when something it comes from changed

BOOLS = [savefields.h(f'TestFlag{i:02}') for i in range(60)]
ENUMS = [savefields.h(f'TestEnum{i:02}') for i in range(60)]
ENUM_NOT, ENUM_DONE = savefields.h('NotReady'), savefields.h('Complete')
RUPEES = savefields.h('PlayerStatus.CurrentRupee')


class Save:
    """A save of 60 Bools, all off, and 60 Enums, all NotReady (live_done takes the game for the save's only where
    both kinds agree, 98 in a hundred)."""

    def __init__(self):
        self.raw = {'Bool': {f: 0 for f in BOOLS}, 'Enum': {f: ENUM_NOT for f in ENUMS}}

    def get(self, typ, f):
        return self.raw.get(typ, {}).get(f)


class Table:
    """The running game's Bools (or Enums): read_many as gamedata.GameData's, object_flags from a set."""

    def __init__(self, values):
        self.values, self.objects = values, set()

    def read_many(self, typ, hashes):
        return {f: self.values[f] for f in hashes if f in self.values}

    def object_flags(self, saved):
        return None if self.objects is None else set(self.objects)


class State:
    """A shown slot with four markers: three done by the first three Bools, a shrine by the first Enum's Complete."""

    def __init__(self, sv):
        self.base = {'path': 'slot_00', 'sv': sv, 'flags': set()}
        self.markers = [{'type': 'korok', 'done': {'bool': f}} for f in BOOLS[:3]] + [
            {'type': 'shrine', 'done': {'enum': ENUMS[0], 'is': ENUM_DONE}}]
        self.quest_fields = self.book_fields = self.visit_fields = []
        self.tile_exp, self.enum_values = None, {}
        self.adventure, self.sensor = {'quests': []}, None

    quests_done = savestate.SaveState.quests_done
    sensor_fields = savestate.SaveState.sensor_fields
    chest_loot = savestate.SaveState.chest_loot

    def live_refs(self):
        return BOOLS[:3], ENUMS[:1]

    def test_done(self, expr, bo, en, flags=None):
        return en(expr['enum']) == expr['is'] if 'enum' in expr else bool(bo(expr['bool']))

    def test_state(self, expr, bo, en):
        return '0'

    def quest_off(self, quests, mixed):
        return {}

    def shown(self, mixed):
        return {}

    def travel_open(self, bo, en, flags):
        return {}


def check_done():
    bools, enums = Table({f: 0 for f in BOOLS}), Table({f: ENUM_NOT for f in ENUMS})
    scal = {RUPEES: 100}
    game = type('Game', (), {})()
    game.proc, game.pid = object(), 1
    game._gamedata = lambda typ: bools if typ == 'Bool' else enums
    game.field = lambda typ, h: scal.get(h)
    worked = []
    real = livedata._done_from

    def counted(m, sv, flags):
        worked.append(1)
        return real(m, sv, flags)
    clock = Clock(5000.0)
    fresh = {'t': 0.0, 'ver': None, 'bits': None, 'states': None, 'merged': {}, 'checked': (0.0, None, False),
             'cost': 0.0}

    class Tiles:
        def choose(self, evaluate):
            return {'a': 1}
    with patched(livegame, LIVE=game), patched(appstate, STATE=State(Save()), TILES=None), \
            patched(livedata, _DONE=fresh, _done_from=counted, live_heropath=lambda: False), \
            patched(time, time=clock):

        def refresh():
            clock.t += 1.5          # (live_done reads at most once a second)
            return livedata.live_done()
        v1 = refresh()
        check('the first refresh works the strings out',
              worked == [1] and v1 == 1 and livedata._DONE['bits'] == '0000', (worked, v1, livedata._DONE['bits']))
        v2 = refresh()
        check('nothing changed: not worked out again, the same version', worked == [1] and v2 == v1, (worked, v2))
        bools.values[BOOLS[1]] = 1
        v3 = refresh()
        check('a Bool it reads changed: worked out again, a new version, the marker done',
              len(worked) == 2 and v3 == v1 + 1 and livedata._DONE['bits'] == '0100',
              (worked, v3, livedata._DONE['bits']))
        enums.values[ENUMS[0]] = ENUM_DONE
        v4 = refresh()
        check('an Enum it reads changed (a shrine Complete): worked out again, a new version, the shrine done',
              len(worked) == 3 and v4 == v3 + 1 and livedata._DONE['bits'] == '0101',
              (worked, v4, livedata._DONE['bits']))
        scal[RUPEES] = 250
        v5 = refresh()
        check('only the rupees changed: not worked out again, but read and a new version',
              len(worked) == 3 and v5 == v4 + 1 and livedata._DONE['stats'].get('rupees') == 250,
              (worked, v5, livedata._DONE['stats'].get('rupees')))
        bools.objects = {12345}
        refresh()
        check('the per-object flags changed: worked out again', len(worked) == 4, worked)
        refresh()
        check('... and then not again', len(worked) == 4, worked)
        bools.objects = None
        refresh()
        check('the per-object flags unreadable (the last good ones stand): not worked out again', len(worked) == 4,
              worked)
        appstate.TILES = Tiles()
        refresh()
        check('other map tiles data: worked out again, its tiles taken',
              len(worked) == 5 and livedata._DONE.get('tiles') == {'a': 1}, (worked, livedata._DONE.get('tiles')))
        appstate.STATE = State(appstate.STATE.base['sv'])
        refresh()
        check('other game data (another SaveState): worked out again', len(worked) == 6, worked)
        appstate.STATE.base['sv'] = Save()
        refresh()
        check('another save (the shown slot read again): worked out again', len(worked) == 7, worked)
        bools.objects = {12345}         # (readable again, as before: only the slot differs)
        appstate.STATE.base['path'] = 'slot_01'
        refresh()
        check('another slot: worked out again', len(worked) == 8, worked)


def check_load():
    """The game loading another save (its play time jumps) turns the live strings off at the next refresh, not at the
    next 20-second check, and on again once the shown slot is that save."""
    a, b = Save(), Save()
    for f in BOOLS:
        b.raw['Bool'][f] = 1                # (another playthrough: every flag differs from a's)
    bools, enums = Table({f: 0 for f in BOOLS}), Table({f: ENUM_NOT for f in ENUMS})
    play = savefields.PLAYTIME
    scal = {play: 1000}
    game = type('Game', (), {})()
    game.proc, game.pid = object(), 1
    game._gamedata = lambda typ: bools if typ == 'Bool' else enums
    game.field = lambda typ, h: scal.get(h)
    clock = Clock(9000.0)
    fresh = {'t': 0.0, 'ver': None, 'bits': None, 'states': None, 'merged': {}, 'checked': (0.0, None, False),
             'cost': 0.0}
    with patched(livegame, LIVE=game), patched(appstate, STATE=State(a), TILES=None), \
            patched(livedata, _DONE=fresh, live_heropath=lambda: False), patched(time, time=clock):

        def refresh(seconds=1.5):
            clock.t += seconds
            scal[play] += int(seconds)      # (play time runs with the clock)
            return livedata.live_done()
        check('the game playing the shown save: live', refresh() is not None)
        check('... and still a few seconds on', refresh() is not None)
        # Another save loaded: its flags in the game's data, its play time far from the last.
        for f in BOOLS:
            bools.values[f] = 1
        scal[play] = 250000
        got = refresh()
        check('another save loaded: off at the next refresh (it was on for up to 20 s)', got is None, got)
        appstate.STATE.base = {'path': 'slot_01', 'sv': b, 'flags': set()}
        got = refresh()
        check('the shown slot that save: on again', got is not None, got)
        # The same save loaded again (its play time jumps back): checked again, and on, as its data agrees.
        scal[play] = 1000
        got = refresh()
        check('the same save loaded again: still on', got is not None, got)


def check_level():
    """The weapon level and what the upgraded chests hold, live: from the game's own defeat counters, worked out again
    when one changes, a counter that cannot be read keeping its last value; and the quests cleared, live."""
    import levelsensor
    n_h, nd_h, gj_h, ja_h, hs_h = (savefields.h(f'TestDefeated{k}') for k in range(5))
    quest = savefields.h('TestQuestStep')
    # One enemy kind worth 2 points a defeat, up to 100; the level is the points times WeaponAttackPowerRate (0.5).
    sensor = {'points': [(n_h, nd_h, gj_h, ja_h, hs_h, 2.0, 100, False)],
              'rates': {'WeaponAttackPowerRate': 0.5, 'NoDamageDefeatedRate': 0.0, 'HeadShotRate': 0.0,
                        'GuardJustRate': 0.0, 'BossPlayerSkillPonintRate': 1.0},
              # A sword series: a chest's Traveler's Sword becomes the Soldier's above level 0 up to 5, the Knight's
              # (with a bonus) above that (levelsensor.pick).
              'groups': [[['Sword_1', 0.0, False, "Traveler's Sword", None], ['Sword_2', 5.0, False, "Soldier's Broadsword", None],
                          ['Sword_3', 20.0, True, "Knight's Broadsword", None]]]}

    class LevelState(State):
        def __init__(self, sv):
            super().__init__(sv)
            self.sensor, self.upgrades = sensor, {0: {'group': 0, 'actor': 'Sword_1', 'rest': ''}}
            self.adventure = {'quests': [{'values': ['NotReady', 'Ready', 'Complete']}]}
            self.quest_fields = [quest]

        def live_refs(self):
            return BOOLS[:3], ENUMS[:1] + [quest]

        def test_state(self, expr, bo, en):
            if expr and expr.get('enum') == quest:
                return str([savefields.h(n) for n in ('NotReady', 'Ready', 'Complete')].index(en(quest)))
            return '0'
    sv = Save()
    sv.raw['Enum'][quest] = savefields.h('NotReady')
    sv.raw['Int'] = {n_h: 0}
    sv.get = lambda typ, f: sv.raw.get(typ, {}).get(f)
    enum_values = {f: ENUM_NOT for f in ENUMS}
    enum_values[quest] = savefields.h('NotReady')
    bools, enums = Table({f: 0 for f in BOOLS}), Table(enum_values)
    ints = Table({n_h: 10, nd_h: 0, gj_h: 0, ja_h: 0, hs_h: 0})
    game = type('Game', (), {})()
    game.proc, game.pid = object(), 1
    game._gamedata = lambda typ: {'Bool': bools, 'Enum': enums, 'Int': ints}[typ]
    game.field = lambda typ, h: None
    worked = []
    real = levelsensor.weapon_level
    clock = Clock(20000.0)
    fresh = {'t': 0.0, 'ver': None, 'bits': None, 'states': None, 'merged': {}, 'checked': (0.0, None, False),
             'cost': 0.0}
    with patched(livegame, LIVE=game), patched(appstate, STATE=LevelState(sv), TILES=None), \
            patched(livedata, _DONE=fresh, live_heropath=lambda: False), patched(time, time=clock), \
            patched(levelsensor, weapon_level=lambda t, g: worked.append(1) or real(t, g)):

        def refresh():
            clock.t += 1.5
            return livedata.live_done()
        v1 = refresh()
        st = livedata._DONE['stats']
        check('the live weapon level: 10 defeats at 2 points, times 0.5', st.get('weapon_level') == 10.0, st.get('weapon_level'))
        check('... the chest at it: the Knight\'s Broadsword with a bonus',
              livedata._DONE.get('loot') == {0: ["Knight's Broadsword with a random bonus", []]}, livedata._DONE.get('loot'))
        check('the quests cleared, live: none of one', st.get('quests') == [0, 1], st.get('quests'))
        v2 = refresh()
        check('no counter changed: the level not worked out again, the same version', len(worked) == 1 and v2 == v1,
              (worked, v1, v2))
        ints.values[n_h] = 1
        v3 = refresh()
        check('a defeat counter changed: a new level (1.0) and version, the chest the Soldier\'s Broadsword',
              livedata._DONE['stats'].get('weapon_level') == 1.0 and v3 == v2 + 1
              and livedata._DONE.get('loot') == {0: ["Soldier's Broadsword", []]},
              (livedata._DONE['stats'].get('weapon_level'), v3, livedata._DONE.get('loot')))
        del ints.values[n_h]
        refresh()
        check('the counter not read this time: its last value stays (not the save\'s 0)',
              livedata._DONE['stats'].get('weapon_level') == 1.0, livedata._DONE['stats'].get('weapon_level'))
        enums.values[quest] = savefields.h('Complete')
        refresh()
        check('a quest Complete in the game: one of one cleared, live', livedata._DONE['stats'].get('quests') == [1, 1],
              livedata._DONE['stats'].get('quests'))


def check_agreement():
    """Link's position is the first copy another copy agrees with, within the given units in each of x, y and z."""
    a, b, far = (10.0, 2.0, -5.0), (11.5, 2.4, -4.0), (500.0, 2.0, -5.0)
    agree = livegame.Live.agreeing
    check('two copies within the units: the first', agree([a, b], 2.0) == list(a), agree([a, b], 2.0))
    check('a far copy first: the first one another agrees with', agree([far, b, a], 2.0) == list(b),
          agree([far, b, a], 2.0))
    check('one copy alone: no position', agree([a], 2.0) is None, agree([a], 2.0))
    check('none: no position', agree([], 2.0) is None)
    check('apart in one of the three alone: no position', agree([a, (10.0, 2.0, -7.5)], 2.0) is None,
          agree([a, (10.0, 2.0, -7.5)], 2.0))
    check('exactly the units apart: agreement', agree([a, (12.0, 2.0, -5.0)], 2.0) == list(a))
    check('the same copy twice (two chains to one object): agreement', agree([far, a, a], 2.0) == list(a),
          agree([far, a, a], 2.0))
    check('far copies only: no position', agree([far, (900.0, 0.0, 0.0)], 2.0) is None)


def check_stamina():
    """Live.stamina reads Link's stamina by name: the two fields the game does not save with get_unsaved (one copy:
    the word after the value holds the default, so get() would refuse them), the extra one food gives with get()."""
    class GD:
        def __init__(self, unsaved, saved):
            self.unsaved, self.saved, self.asked = unsaved, saved, []

        def get_unsaved(self, typ, h):
            self.asked.append(('unsaved', typ, h))
            return self.unsaved.get((typ, h))

        def get(self, typ, h):
            self.asked.append(('saved', typ, h))
            return self.saved.get((typ, h))

    S, T, X = savefields.STAMINA, savefields.TIRED, savefields.EXTRA_STAMINA
    live = livegame.Live()
    gd = GD({('Float', S): 1820.29, ('Bool', T): 1}, {('Float', X): 450.6})
    with patched(live, _gamedata=lambda typ: gd):
        check('the stamina, whole units; out of breath; the extra rounded',
              live.stamina() == {'now': 1820, 'tired': True, 'extra': 451, 'fall': 0, 'extraFall': 0, 'scale': None, 'max': None}, live.stamina())
        check('... the two unsaved fields read whole, the extra one with its copies',
              ('unsaved', 'Float', S) in gd.asked and ('unsaved', 'Bool', T) in gd.asked and ('saved', 'Float', X) in gd.asked
              and ('saved', 'Float', S) not in gd.asked, gd.asked)
        gd.unsaved[('Bool', T)] = 0
        gd.saved[('Float', X)] = 0.0
        check('not out of breath, no extra', live.stamina() == {'now': 1820, 'tired': False, 'extra': 0, 'fall': 0, 'extraFall': 0, 'scale': None, 'max': None},
              live.stamina())
        del gd.unsaved[('Bool', T)]
        check('the breath flag unreadable: None, the stamina still shown', live.stamina() == {'now': 1820, 'tired': None, 'extra': 0, 'fall': 0, 'extraFall': 0, 'scale': None, 'max': None})
        for bad in (None, float('nan'), float('inf'), -5.0):
            gd.unsaved[('Float', S)] = bad
            check(f'a stamina of {bad}: no reading', live.stamina() is None, live.stamina())
    with patched(live, _gamedata=lambda typ: None):
        check('the game\'s data not found: no reading', live.stamina() is None)
    # Its status row (health.stamina_state), which the report lists with the others.
    st = health.stamina_state     # (a type found is its descriptor, a dict; one not found None)
    check('the status row: read once in this run, ok', st(True, {'Float': {'entries': 1}}, False)[0] == 'ok')
    check('... the Float fields not found: off, saying so', st(False, {'Float': None}, True)[0] == 'off'
          and 'Float' in st(False, {'Float': None}, True)[1])
    check('... the field not found once the data had its time: off, naming it', st(False, {'Float': {'entries': 1}}, True)[0] == 'off'
          and 'PlayerStatus.Stamina' in st(False, {'Float': {'entries': 1}}, True)[1])
    check('... before that: waiting', st(False, {'Float': {'entries': 1}}, False)[0] == 'wait' and st(False, None, False)[0] == 'wait')


def check_looked_up_again():
    """Live._gamedata: what was looked up before a save was loaded is looked up again as soon as one is (at the title screen the fields hold
    their defaults, and their places are told by the save's values), once; and 30 s after a type was not found, as before."""
    import types
    import gamedata
    clock, where, made = [1000.0], [None], []

    class GD:
        def __init__(self, p, mgr, sv):
            self.p, self.types = p, {}
            made.append(self)

    def map_name():
        if isinstance(where[0], Exception):
            raise where[0]
        return where[0]

    live = livegame.Live()
    ask = lambda typ='Float': live._gamedata(typ)
    with patched(live, proc=object(), map_name=map_name, _global=lambda off: 1), patched(gamedata, GameData=GD), \
            patched(livegame, time=types.SimpleNamespace(time=lambda: clock[0]), S=types.SimpleNamespace(Save=types.SimpleNamespace(load=lambda p: None))), \
            patched(livegame.t, save_files=lambda root: [__file__]):
        first = ask()
        clock[0] += 5
        check('at the title screen: looked up, and kept', first is made[0] and ask() is first and len(made) == 1, len(made))
        where[0] = OSError('the game is starting')
        check('... the map not to be read: kept', ask() is first)
        where[0] = 'MainField'
        second = ask()
        check('a save is loaded: looked up again at once', second is not first and len(made) == 2, len(made))
        clock[0] += 100
        check('... once', ask() is second and ask('Bool') is second, len(made))
        where[0] = None
        check('... and kept while the map has no name (between two)', ask() is second and len(made) == 2, len(made))
        where[0] = 'MainField'
        check('... and after', ask() is second and len(made) == 2, len(made))
        second.types['Enum'] = None
        check('a type not found, long after it was made: looked up again', ask('Enum') is made[2] and len(made) == 3, len(made))
        made[2].types['Enum'] = None
        clock[0] += 29
        check('... within 30 s of that: not yet', ask('Enum') is made[2] and len(made) == 3, len(made))
        clock[0] += 2
        check('... after them: again', ask('Enum') is made[3] and len(made) == 4, len(made))
        live.proc, where[0] = object(), None
        check('the game started anew: looked up at its title screen', ask() is made[4] and made[4].p is live.proc and len(made) == 5, len(made))
        where[0] = 'Dungeon029'
        check('... and again once its save is loaded, in a shrine too', ask() is made[5] and ask() is made[5] and len(made) == 6, len(made))
        live.proc = object()
        check('the app started in play: looked up once', ask() is made[6] and ask() is made[6] and len(made) == 7, len(made))


def main():
    check_looked_up_again()
    check_paces()
    check_loading()
    check_marks_off()
    check_failures()
    check_done()
    check_load()
    check_level()
    check_agreement()
    check_stamina()
    done()


if __name__ == '__main__':
    main()
