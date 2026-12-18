"""Checks savestate.SaveState.match_slot, which finds the save the running game loaded by matching its Bools and Enums
against every slot's save, on made-up saves (testkit.save_bytes) and a made-up game: slots of one playthrough that
share every flag are told apart by the play time, the loaded one's being the nearest at or below the game's own (on the
game, 2026-12-18: the save just loaded tied with an autosave written later from an older playthrough, and the newer, the
wrong one, was taken); fewer differing flags still win over the play time; without the play time, the newest.

  test_slotmatch.py          runs every check; exit code 1 if one fails
"""
import os

from testkit import check, done, patched, save_bytes, scratch
import savestate
import savefields
import livegame

BOOLS = {0x1000 + k: k % 3 == 0 for k in range(200)}
ENUMS = {0x5000 + k: 0x7777_0000 + k % 5 for k in range(50)}


class GD:
    """The running game's Bools and Enums, as gamedata.GameData.read_many gives them."""

    def __init__(self, bools, enums):
        self.vals = {'Bool': {h: int(v) for h, v in bools.items()}, 'Enum': dict(enums)}

    def read_many(self, typ, hashes):
        return {h: self.vals[typ][h] for h in hashes if h in self.vals[typ]}


def slots_in(folder, saves):
    """Writes the saves (slot number -> (play time, bools, mtime)) and gives them as SaveState.slots does."""
    out = []
    for slot, (play, bools, mtime) in saves.items():
        p = os.path.join(folder, f'slot_0{slot}', 'progress.sav')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(save_bytes({'Bool': bools, 'Enum': ENUMS, 'UInt': {savefields.PLAYTIME: play}}))
        os.utime(p, (mtime, mtime))
        out.append({'slot': slot, 'path': p, 'mtime': mtime})
    return out


def matched(folder, saves, live_bools, play):
    st = savestate.SaveState.__new__(savestate.SaveState)
    st.parsed = {}
    slots = slots_in(folder, saves)
    game = GD(live_bools, ENUMS)
    with patched(st, slots=lambda: slots), patched(livegame.LIVE, _gamedata=lambda typ: game):
        return st.match_slot(play)


with scratch() as folder:
    # The case seen on the game: slot 1 just loaded (play 395,964 s, saved at 1:04), slot 3 an autosave of an older
    # playthrough written later (393,267 s, at 11:18), the same flags; the game has played 58 s since the load.
    saves = {1: (395964, BOOLS, 1_000_000), 3: (393267, BOOLS, 1_036_000), 0: (400601, BOOLS, 1_052_000)}
    got = matched(folder, saves, BOOLS, 396022)
    check('flags alike: the slot whose play time is the nearest at or below the game\'s (not the newest)', got == 1, got)
    check('... a later save, its play time not reached yet, is not the one loaded', got != 0, got)
    got = matched(folder, saves, BOOLS, 393270)
    check('... the older playthrough loaded: its slot', got == 3, got)
    got = matched(folder, saves, BOOLS, None)
    check('the play time not read: the newest of those alike, as before', got == 0, got)
    # A save the game has not reached that is nearer in seconds (38 s above, against 58 below): still not it.
    near = {1: (395964, BOOLS, 1_000_000), 0: (396060, BOOLS, 1_052_000)}
    got = matched(folder, near, BOOLS, 396022)
    check('a save ahead of the game\'s play time, however near, is not the one loaded', got == 1, got)
    # Flags first: the game picked up an item after a load (one Bool differs from slot 1, none from slot 3).
    changed = {**BOOLS, 0x1001: True}
    saves2 = {1: (395964, BOOLS, 1_000_000), 3: (393267, changed, 1_036_000)}
    got = matched(folder, saves2, changed, 396022)
    check('fewer differing flags win over the play time', got == 3, got)
    # A game far from every save (another playthrough's data): none.
    other = {h: not v for h, v in BOOLS.items()}
    got = matched(folder, {1: (395964, BOOLS, 1_000_000)}, other, 396022)
    check('a game whose flags are not a save\'s: no slot', got is None, got)

# played_check hands the game's play time to the match when a save is loaded (the play time jumping).
import appstate  # noqa: E402
import livedata  # noqa: E402
asked = []


class State:
    played = None

    def slots(self):
        return []

    def match_slot(self, play=None):
        asked.append(play)
        return 1


plays = iter([396022, 100, 100])
with patched(appstate, STATE=State()), patched(livegame.LIVE, proc=object(), field=lambda typ, h: next(plays)), \
        patched(livedata, _PLAYED={'t': 0.0, 'play': 500000, 'at': 0.0, 'mtimes': None, 'repick': 0}):
    livedata.played_check()
check('a save loaded: the match is given the game\'s play time', asked == [396022], asked)
done()
