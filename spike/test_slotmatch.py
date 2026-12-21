"""Checks which save the running game plays: savestate.pick_slot (the decision), SaveState.match_slot (its candidates
and the game's Hero's Path) and livedata.played_check (when it asks), on made-up saves (testkit.save_bytes) and a
made-up game; then the status row's and the report's words (health.played_note, gamereport.played_report).

The rules, as the game showed them (docs/RESEARCH.md "Which save the game is playing", 2026-12-21): the game names the
slot of its last load from its own save list (CaptionData.SelectedSavePathIndex), keeps naming it through its own
saves after that load, and says -1 once the list is opened again without loading; a save the game wrote since the load
is the game as it is now; its play time counts on from the loaded save's, never faster than the clock; its own Hero's
Path goes on from the loaded (or last written) save's and not from a save of another branch, but with Link standing
still a later save of the same playthrough can share it. Saves of one playthrough often share every flag (2026-12-18:
the save just loaded, 395,964 s, tied with others), and 1.3.0's rule, the play time nearest at or below the game's,
took a later save once the game had played past it.

  test_slotmatch.py          runs every check; exit code 1 if one fails
"""
import os

from testkit import check, done, patched, save_bytes, scratch
import savestate
import savefields
import livegame
import livedata

BOOLS = {0x1000 + k: k % 3 == 0 for k in range(200)}
ENUMS = {0x5000 + k: 0x7777_0000 + k % 5 for k in range(50)}

STARTED = 2_000_000.0       # when the made-up game's process started
NOW = 2_010_000.0


def cand(slot, play, mtime, off=0, on=None, dist=None):
    return {'slot': slot, 'play': play, 'mtime': mtime, 'off': off, 'on': on, 'dist': dist}


def pick(cands, play, load_age=None, named=-1, started=STARTED, now=NOW, why=False):
    c, how, because = savestate.pick_slot(cands, play, load_age, named, started, now)
    return (c['slot'], how, because) if why else (c['slot'], how)


# ---- the decision

# The case of 1.4.0 f: slot 1 loaded from the game's list (395,964 s, written days before this run of the game), slot 0
# a save of the same playthrough made 36 s of play after it (also before this run), every flag alike; the game has
# played past slot 0's play time when the app first sees it.
before = [cand(1, 395964, 1_000_000), cand(0, 396000, 1_000_100), cand(3, 393267, 1_036_000)]
got = pick(before, 396200, named=1)
check('first sight: the slot the game names, though a later save of its playthrough is nearer in play time',
      got == (1, 'loaded'), got)
got = pick(before, 396200, named=-1)
check('... named by nothing: the play time nearest at or below the game\'s, and only a guess', got == (0, 'guess'), got)
# A save the game wrote in this run since loading slot 1: 100 s ago, with the game's play time 100 s past it. The load
# came at most 396,200 - 395,964 = 236 s before now, so a save written 100 s ago is surely after it.
wrote = before + [cand(2, 396100, NOW - 100)]
got = pick(wrote, 396200, named=1)
check('a save written in this run since the load, surely after it: that save, the game as it is now',
      got == (2, 'wrote'), got)
got = pick(before + [cand(2, 396100, STARTED + 500)], 396200, named=1, why=True)
check('... written in this run, but early enough to have come before the load: taken, as a guess', got == (2, 'guess', 'later'), got)
got = pick(before + [cand(2, 396100, NOW - 236 + 2.5)], 396200, named=1)
check('... the latest moment the load can have been: 2 s for whole seconds, then it is sure',
      got == (2, 'wrote'), got)
got = pick(before + [cand(2, 396100, NOW - 236 + 1.5)], 396200, named=1)
check('... within those 2 s: still a guess', got == (2, 'guess'), got)
got = pick(before + [cand(2, 396100, NOW - 100), cand(4, 396150, NOW - 50)], 396200, named=1)
check('... two saves since the load: the newest', got == (4, 'wrote'), got)
got = pick(before + [cand(4, 395900, STARTED + 50)], 396200, named=1)
check('a save of this run with a play time below the named slot\'s was made before that load: the named slot',
      got == (1, 'loaded'), got)
got = pick([cand(0, 396150, NOW - 50), cand(4, 395900, 1_000_000)], 396200, named=0)
check('the named slot itself saved in this run (a manual save into the slot loaded): the game saved it last',
      got == (0, 'wrote'), got)
got = pick([cand(0, 396150, STARTED - 10), cand(4, 395900, 1_000_000)], 396200, named=0)
check('... saved before this run: loaded', got == (0, 'loaded'), got)
got = pick(before + [cand(2, 396100, NOW - 100)], 396200, named=1, started=0)
check('the game\'s start not known: no save can be told to be of this run, the named slot', got == (1, 'loaded'), got)

# A load the app saw: right after it the game's play time is the loaded save's own.
got = pick(before, 395966, load_age=2, named=1)
check('a load seen: the named slot, its play time the game\'s', got == (1, 'loaded'), got)
got = pick([cand(1, 395964, 1_000_000), cand(0, 396000, 1_000_100)], 395966, load_age=0.0, named=-1)
check('... read at once, 2 s of play counted already (whole seconds, the read\'s own moment): still the load\'s',
      got == (1, 'loaded'), got)
reload = before + [cand(2, 396100, NOW - 300)]
got = pick(reload, 396101, load_age=1, named=1)
check('a load seen that the list did not make (a death\'s reload): the one save whose play time is the game\'s',
      got == (2, 'loaded'), got)
got = pick([cand(1, 395964, 1_000_000), cand(5, 395965, 1_000_000)], 395966, load_age=2, named=-1)
check('... two saves within those seconds and none named: not taken as the load\'s', got[1] == 'guess', got)

# The game's Hero's Path rules out saves of other branches.
path = [cand(1, 395964, 1_000_000, on=False), cand(3, 393267, 1_036_000, on=True), cand(5, 393261, 1_000_000, on=None)]
got = pick(path, 396200, named=1)
check('a named slot the game\'s path does not go on from (another branch, a stale name): not taken', got[0] != 1, got)
got = pick([cand(1, 395964, 1_000_000, on=False), cand(3, 393267, 1_036_000, on=True)], 396200, named=-1)
check('nothing named: the only save the path goes on from', got == (3, 'path'), got)
got = pick(path, 396200, named=-1)
check('... a save whose path is not known could be it too: a guess', got[1] == 'guess', got)
got = pick([cand(3, 393267, 1_036_000, on=True), cand(5, 393261, 1_000_000, on=True)], 393300, named=-1)
check('... two on the path (Link standing still between them): the play time\'s rule, a guess', got == (3, 'guess'), got)
got = pick([cand(1, 395964, 1_000_000, on=True, dist=31), cand(0, 396000, 1_000_100, on=True, dist=11)], 396200,
           named=1, why=True)
check('a later save the game\'s path goes on from further than from the named slot\'s (a death\'s reload of it, or Link '
      'standing still where it was made): that save, as a guess', got == (0, 'guess', 'further'), got)
got = pick([cand(1, 395964, 1_000_000, on=True, dist=31), cand(0, 393000, 1_000_100, on=True, dist=500)], 396200, named=1)
check('... a save the path went past before the named slot\'s: the named slot, loaded', got == (1, 'loaded'), got)
got = pick([cand(1, 395964, 1_000_000, on=None), cand(0, 396000, 1_000_100, on=True, dist=11)], 396200, named=1)
check('... the named slot\'s own path not known: nothing to compare, the named slot', got == (1, 'loaded'), got)
got = pick([cand(1, 395964, 1_000_000, on=False), cand(3, 393267, 1_036_000, on=False)], 396200, named=1)
check('every save ruled out by the path: none is left out (the path is then no help)', got == (1, 'loaded'), got)
got = pick(before + [cand(2, 396100, NOW - 100, on=False)], 396200, named=1)
check('a save of this run on another branch is not the game as it is now', got == (1, 'loaded'), got)

# Flags: the game's word now comes before the fewest differing flags (an item picked up since the load).
got = pick([cand(1, 395964, 1_000_000, off=1), cand(3, 393267, 1_036_000, off=0)], 396022, named=1)
check('the named slot over a save with fewer differing flags', got == (1, 'loaded'), got)
got = pick([cand(1, 395964, 1_000_000, off=1), cand(3, 393267, 1_036_000, off=0)], 396022, named=-1)
check('nothing named: fewer differing flags first, as before', got == (3, 'guess'), got)
got = pick([cand(1, 395964, 1_000_000), cand(0, 396000, 1_052_000)], None, named=-1)
check('nothing named and no play time: the newest of those alike', got == (0, 'guess'), got)


# ---- the candidates, on made-up saves and a made-up game

class GD:
    """The running game's data as gamedata.GameData gives it: Bools and Enums (read_many), the slot it names
    (get_unsaved: savefields.SAVE_SLOT), Hero's Path (array_range, and get for its last point's index)."""

    def __init__(self, bools, enums, named=-1, path=(), last=-1):
        self.vals = {'Bool': {h: int(v) for h, v in bools.items()}, 'Enum': dict(enums)}
        self.named, self.path, self.last = named, list(path), last

    def read_many(self, typ, hashes):
        return {h: self.vals[typ][h] for h in hashes if h in self.vals[typ]}

    def get_unsaved(self, typ, h):
        return self.named if (typ, h) == ('Int', savefields.SAVE_SLOT) else None

    def get(self, typ, h):
        return self.last if (typ, h) == ('Int', savefields.FOOTPRINT_LAST) else None

    def array_range(self, typ, h, start, count):
        if (typ, h) != ('UIntArray', savefields.FOOTPRINT):
            return None
        return len(self.path), self.path[start:start + count]


CAP = 400                   # the made-up Hero's Path's room for points


def ring(points, last):
    """A footprint.sav's array: the points from the start, zeros after."""
    return (list(points) + [0] * CAP)[:CAP], last


def slots_in(folder, saves):
    """Writes the saves (slot -> (play time, bools, mtime, Hero's Path (array, last) or None)) as the game does
    (progress.sav, footprint.sav beside it) and gives them as SaveState.slots does."""
    out = []
    for slot, (play, bools, mtime, fp) in saves.items():
        p = os.path.join(folder, f'slot_0{slot}', 'progress.sav')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(save_bytes({'Bool': bools, 'Enum': ENUMS, 'UInt': {savefields.PLAYTIME: play}}))
        os.utime(p, (mtime, mtime))
        q = os.path.join(os.path.dirname(p), 'footprint.sav')
        if fp is not None:
            with open(q, 'wb') as f:
                f.write(save_bytes({'UIntArray': {savefields.FOOTPRINT: fp[0]}, 'Int': {savefields.FOOTPRINT_LAST: fp[1]}}))
        elif os.path.exists(q):
            os.remove(q)
        out.append({'slot': slot, 'path': p, 'mtime': mtime})
    return out


def matched(folder, saves, game, play, load_age=None, started=STARTED):
    st = savestate.SaveState.__new__(savestate.SaveState)
    st.parsed, st.tails, st.match_info = {}, {}, None
    slots = slots_in(folder, saves)
    with patched(st, slots=lambda: slots), patched(livegame.LIVE, _gamedata=lambda typ: game), \
            patched(livedata, game_start_time=lambda: started):
        got = st.match_slot(play, load_age)
    return got, {c['slot']: c['on'] for c in (st.match_info or {}).get('cands', [])}, st.match_info


common = [10_000 + i for i in range(100)]                    # the path up to slot 1's newest point (index 99)
walk_then = [50_000 + i for i in range(40)]                  # where Link went after slot 1, the first time
walk_now = [90_000 + i for i in range(40)]                   # where he went after slot 1 was loaded again
branch = common[:60] + [70_000 + i for i in range(40)]       # another branch, apart from index 60
with scratch() as folder:
    live = GD(BOOLS, ENUMS, named=1, path=ring(common + walk_now[:31], 130)[0], last=130)
    # (the newest point of a save is where Link was when it was made; the game moved it on with him until the next
    # point was added, so the game's own differs there)
    live.path[99] = 12_345
    saves = {1: (395964, BOOLS, 1_000_000, ring(common, 99)),
             0: (396000, BOOLS, 1_000_100, ring(common + walk_then[:20], 119)),
             2: (393500, BOOLS, 1_000_200, ring(branch, 99)),
             4: (395990, BOOLS, 1_000_300, None)}
    got, on, info = matched(folder, saves, live, 396200)
    check('match: the slot the game names', got == (1, 'loaded'), got)
    check('... the game\'s path goes on from the loaded save\'s', on.get(1) is True, on)
    check('... not from the save made later the first time (Link went elsewhere then)', on.get(0) is False, on)
    check('... nor from another branch', on.get(2) is False, on)
    check('... a slot with no footprint.sav: not known', 4 in on and on[4] is None, on)
    check('... the evidence kept for the report', info and info['named'] == 1 and info['started'] == STARTED
          and info['play'] == 396200 and info['load_age'] is None and len(info['cands']) == 4, info)
    # Link standing still after the load, as the first time: the game adds the same points at the same spot.
    still = GD(BOOLS, ENUMS, named=1, path=ring(common + walk_then[:31], 130)[0], last=130)
    got, on, info = matched(folder, saves, still, 396200)
    check('Link standing still at the same spot both times: the later save shares the path', on.get(0) is True, on)
    check('... and goes further along it: a guess, the later save shown (as if the game had reloaded it)',
          got == (0, 'guess') and info['why'] == 'further', (got, info and info['why']))
    dists = {c['slot']: c['dist'] for c in info['cands']}
    check('... how far along the game has gone on from each: 130 - 99 and 130 - 119 points', dists.get(1) == 31
          and dists.get(0) == 11 and dists.get(2) is None, dists)
    got, on, _ = matched(folder, saves, GD(BOOLS, ENUMS, named=-1, path=ring(common + walk_now[:31], 130)[0], last=130),
                         396200)
    check('nothing named: slots 0 and 2 ruled out, slot 4 not known: a guess between 1 and 4', got[1] == 'guess'
          and got[0] in (1, 4), got)
    # A save whose newest point is past the game's: the game cannot have gone on from it, whatever its points say.
    ahead = dict(saves)
    ahead[5] = (395995, BOOLS, 1_000_400, ring(common + walk_now[:36], 135))
    game = GD(BOOLS, ENUMS, named=1, path=ring(common + walk_now[:36], 130)[0], last=130)
    got, on, _ = matched(folder, ahead, game, 396200)
    check('a save whose newest point lies past the game\'s: not on its path (the points beyond are left over)',
          on.get(5) is False, on)
    # The play time: a save the game has not reached is not a candidate, however alike.
    got, on, _ = matched(folder, {1: saves[1], 6: (396300, BOOLS, 1_000_500, ring(common, 99))}, live, 396200)
    check('a save past the game\'s play time is not one of the candidates', 6 not in on and got == (1, 'loaded'), (got, on))
    # A footprint.sav caught while the game writes it (cut short): not known, and no error.
    torn = dict(saves)
    got, on, _ = matched(folder, torn, live, 396200)
    fp = os.path.join(folder, 'slot_01', 'footprint.sav')
    with open(fp, 'rb') as f:
        whole = f.read()
    with open(fp, 'wb') as f:
        f.write(whole[:200])          # (the header and part of the table: the points are not there yet)
    os.utime(fp, (1_000_001, 1_000_001))
    st = savestate.SaveState.__new__(savestate.SaveState)
    st.tails = {}
    tail = st._footprint_tail(os.path.join(folder, 'slot_01', 'progress.sav'))
    check('a footprint.sav cut short (being written): no tail, no error', tail is None, tail)
    # Flags far from every save (another playthrough's data): none.
    other = GD({h: not v for h, v in BOOLS.items()}, ENUMS, named=1, path=live.path, last=130)
    got, _, _ = matched(folder, saves, other, 396200)
    check('a game whose flags are not a save\'s: no slot', got is None, got)
    # The Hero's Path not readable: the decision without it.
    nopath = GD(BOOLS, ENUMS, named=1)
    got, on, _ = matched(folder, saves, nopath, 396200)
    check('the game\'s path not readable: nothing ruled out, the named slot', got == (1, 'loaded')
          and set(on.values()) == {None}, (got, on))

# ---- when the match is asked, and what it is told

import appstate  # noqa: E402
asked = []


class State:
    played = None
    played_how = None
    match_info = None

    def __init__(self, mtimes=None):
        self.mt = mtimes or {}

    def slots(self):
        return [{'slot': s, 'mtime': m} for s, m in self.mt.items()]

    def match_slot(self, play=None, load_age=None):
        asked.append((play, load_age))
        return 1, 'loaded'


CLOCK = [5_000_000.0]       # played_check's clock, going on from one run to the next


def run_checks(plays, state, played, names=None, proc=True):
    """played_check run once per play time given, 1.5 s apart on its clock; names: the slot the game names at each."""
    it, nm = iter(plays), iter(names or [-1] * len(plays))
    clock = CLOCK
    with patched(appstate, STATE=state), patched(livegame.LIVE, proc=object() if proc else None, field=lambda typ, h: next(it),
                                                 field_unsaved=lambda typ, h: next(nm)), \
            patched(livedata, _PLAYED=played), patched(livedata.time, time=lambda: clock[0]):
        for _ in plays:
            clock[0] += 1.5
            livedata.played_check()


def fresh():
    return {'t': 0.0, 'play': None, 'at': 0.0, 'mtimes': None, 'repick': 0, 'jump': None, 'empty': False,
            'named': None, 'first': False}


asked.clear()
run_checks([396022], State(), fresh())
check('first sight of a game with a save loaded: the match is told so (no load seen)', asked == [(396022, None)], asked)
asked.clear()
run_checks([500000, 396022, 396023], State(), fresh())
check('a load seen while the app runs: told the seconds since it', len(asked) == 3 and asked[1] == (396022, 0.0)
      and asked[2] == (396023, 1.5), asked)
asked.clear()
run_checks([0, 0, 396022], State(), fresh())
check('the title screen, then a load: a load seen', asked == [(396022, 0.0)], asked)
asked.clear()
st = State({0: 100.0, 1: 200.0})
pl = fresh()
run_checks([396022], st, pl)
st.mt = {0: 400.0, 1: 200.0}
run_checks([396023], st, pl)
check('a save written while the app runs: that slot, written', (st.played, st.played_how) == (0, 'wrote'),
      (st.played, st.played_how))
check('... and no more matching', pl['repick'] == 0, pl)
# The game's word for the slot changing after a first sight: the slot is matched again (the app may have come while a
# save was chosen in the game's list and its "Load save data?" was up; Cancel then says -1).
asked.clear()
pl = fresh()
run_checks([396022] * 7, State(), pl, names=[3, 3, 3, 3, 3, 3, -1])
check('first sight, then the game\'s word changes: matched again, as a first sight', len(asked) == 6
      and asked[-1] == (396022, None), asked)
asked.clear()
pl = fresh()
run_checks([500000, 396022, 396022, 396022, 396022, 396022, 396022, 396022], State(), pl,
           names=[1, 3, 3, 3, 3, 3, 3, -1])
check('... not after a load the app saw (opening the game\'s Load menu then is no load)', len(asked) == 6
      and all(a[1] is not None for a in asked[1:]), asked)
st = State()
st.played, st.played_how, st.match_info = 1, 'loaded', {'slot': 1}
run_checks([None], st, fresh(), proc=False)
check('the game closed: no slot, and no evidence left for the next run\'s report',
      (st.played, st.played_how, st.match_info) == (None, None, None), (st.played, st.played_how, st.match_info))

# ---- the words

import health  # noqa: E402
import gamereport  # noqa: E402
info = {'cands': [{'slot': 1, 'on': True}, {'slot': 0, 'on': True}, {'slot': 2, 'on': False}, {'slot': 4, 'on': None}]}
note = health.played_note(1, 'guess', info)
check('a guess says so, and names the slots that could be it (not those of another branch)',
      note.startswith('Slot 1 is a guess') and 'slots 0, 4 could be it too' in note and '2' not in note, note)
check('the game\'s word: loaded', health.played_note(3, 'loaded', None) == 'Slot 3: the game loaded it')
note = health.played_note(2, 'guess', {'why': 'later', 'named': 1, 'cands': []})
check('a guess over the named slot names it, and says why (a save of this run maybe after the load)',
      'game names slot 1' in note and 'slot 2, saved in this run' in note and 'has not said' not in note, note)
note = health.played_note(0, 'guess', {'why': 'further', 'named': 1, 'cands': []})
check('... (the path going on further)', 'game names slot 1' in note and "Hero's Path" in note, note)
check('... saved', health.played_note(3, 'wrote', None) == 'Slot 3: the game saved it last')
check('... the path', 'Hero\'s Path' in health.played_note(3, 'path', None))
check('nothing known: no words', health.played_note(None, 'loaded', None) is None and health.played_note(1, None, None) is None)
import types  # noqa: E402
st = types.SimpleNamespace(played=1, played_how='loaded', match_info={
    'slot': 1, 'how': 'loaded', 'named': 1, 'started': STARTED, 'play': 396200, 'load_age': None, 'at': NOW,
    'cands': [{'slot': 1, 'off': 0, 'play': 395964, 'mtime': 1_000_000, 'on': True, 'dist': 31},
              {'slot': 2, 'off': 3, 'play': 396100, 'mtime': STARTED + 10, 'on': False}]})
with patched(livegame.LIVE, proc=object()):
    rep = gamereport.played_report(st)
text = '\n'.join(rep)
check('the report: the slot, how, what the game named and its play time',
      'slot 1 (loaded)' in rep[0] and 'the game names slot 1' in text and 'play time 396200' in text, text)
check('... every candidate, with what the pick weighed', 'slot 2: 3 flags differ, play time 396100' in text
      and 'by this run of the game' in text and "Hero's Path: another branch" in text
      and "Hero's Path: goes on from it (31 points on)" in text, text)
with patched(livegame.LIVE, proc=None):
    check('... nothing while no game runs', gamereport.played_report(st) == [])
done()
