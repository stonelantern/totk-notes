"""Checks which icons the first run makes travel points and what decides each one (app/importer.py Import.add_travel),
and how the save's travel map is read from them (savestate.SaveState.travel_open), on made-up icons, warp points,
start positions and dungeon settings laid out as the game's files have them (docs/RESEARCH.md "Travel on every icon
the game's map travels to"). Nothing is read from the game.

  test_travelpoints.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done, patched  # noqa: E402
import fasttravel  # noqa: E402
import importer  # noqa: E402
import savefields  # noqa: E402
import savestate  # noqa: E402
import totkfmt  # noqa: E402

SETTINGS = b'settings'


class RomFS:
    def __init__(self, rows):
        self.rows = rows

    def read(self, path):
        if path.endswith('LargeDungeonFloorDefaultSettingTable.game__ui__LargeDungeonFloorDefaultSettingTable.bgyml'):
            if self.rows is None:
                raise KeyError(path)
            return SETTINGS
        raise KeyError(path)


def byml_of(rows):
    def byml(data):
        assert data == SETTINGS, data
        return {'SettingTable': rows}
    return byml


def icons():
    """The icons the importer has made by then, each with its done test."""
    return [
        {'type': 'shrine', 'key': 'Dungeon133', 'done': {'enum': 0x5151, 'is': 7}, 'pos': [0, 0, 0]},
        # the shrine's place label: the same key, no icon of its own
        {'type': 'location', 'key': 'Dungeon133', 'done': {'bool': 0x1331}, 'pos': [0, 0, 0]},
        {'type': 'lightroot', 'key': 'CheckPoint126', 'done': {'enum': 0x1260, 'is': 3}, 'pos': [500, -400, 0]},
        {'type': 'tower', 'key': 'Tower15', 'done': {'bool': 0x1515}, 'pos': [1000, 300, 0]},
        # a temple entrance, its visit as its done; Electric's settings row names it Thunder
        {'type': 'location', 'key': 'LargeDungeonThunder', 'done': {'bool': 0x7777}, 'pos': [2000, 50, 0]},
        # the castle: a destination, no warp point on it
        {'type': 'location', 'key': 'LargeDungeonHyruleCastle', 'done': {'bool': 0xCA57}, 'pos': [3000, 400, 0]},
        # a tower whose destination is 1.5 units off its warp point
        {'type': 'tower', 'key': 'Tower02', 'done': {'bool': 0x0202}, 'pos': [4000, 300, 0]},
        # a place with a warp point but no destination of the travel's form (the Room of Awakening)
        {'type': 'location', 'key': 'StartPoint_WakeupAltar', 'done': {'bool': 0x5A5A}, 'pos': [5000, 2000, 0]},
        # a chest with no key, a minigame's place with a destination far from any warp point
        {'type': 'chest', 'done': {'flag': 1}, 'pos': [6000, 0, 0]},
        {'type': 'location', 'key': 'Circuit_Ichikara', 'done': {'bool': 0xC1C1}, 'pos': [7000, 0, 0]},
    ]


STARTS = {
    'StartPos_CDungeon133': [[0.1, 0.0, 0.1]],
    'StartPos_CDungeon133_Gate': [[0.0, 0.0, 30.0]],
    'StartPos_CheckPoint126': [[500.0, -400.0, 0.2]],
    'StartPos_Tower15': [[1000.0, 300.0, 0.0]],
    'StartPos_LargeDungeonThunder': [[2000.0, 50.0, 0.0]],
    'StartPos_LargeDungeonHyruleCastle': [[3000.0, 400.0, 306.0]],
    'StartPos_Tower02': [[4001.5, 300.0, 0.0]],
    'StartPos_StartIsland_WakeupAltar': [[5000.0, 2000.0, 0.0]],
    'StartPos_Circuit_Ichikara': [[7000.0, 0.0, 436.0]],
}
WARPS = [[0.0, 0.0, 0.0], [500.0, -400.0, 0.0], [1000.0, 300.0, 0.0], [2000.0, 50.0, 0.0], [4000.0, 300.0, 0.0],
         [5000.0, 2000.0, 0.0]]
ROWS = [{'DungeonType': 'LargeDungeonElectric_', 'EnableWarpFlag': 'OpenWarpPoint_LargeDungeonThunder'},
        {'DungeonType': 'LargeDungeonHyruleCastle_', 'EnableWarpFlag': 'IsVisitLocation.LargeDungeonHyruleCastle'}]


def imported(starts=STARTS, rows=ROWS, warps=WARPS):
    imp = importer.Import.__new__(importer.Import)          # (no game: only what add_travel reads)
    imp.romfs = RomFS(rows)
    imp.markers = icons()
    imp.warps = warps
    with patched(fasttravel, starts=lambda romfs=None: starts), patched(totkfmt, byml=byml_of(rows or [])):
        imp.add_travel()
    return {(m['type'], m.get('key')): m.get('travel') for m in imp.markers}


def main():
    got = imported()
    h = savefields.h
    check('a shrine on its warp point: a travel point, by its cleared state',
          got[('shrine', 'Dungeon133')] == {'enum': 0x5151, 'is': 7}, got[('shrine', 'Dungeon133')])
    check('  its place label, with the same key: not one', got[('location', 'Dungeon133')] is None)
    check('a lightroot (StartPos_ + its key): by its lit state',
          got[('lightroot', 'CheckPoint126')] == {'enum': 0x1260, 'is': 3}, got[('lightroot', 'CheckPoint126')])
    check('a tower: by its activation', got[('tower', 'Tower15')] == {'bool': 0x1515}, got[('tower', 'Tower15')])
    check('a temple: by the warp flag its dungeon settings name, not by its visit',
          got[('location', 'LargeDungeonThunder')] == {'bool': h('OpenWarpPoint_LargeDungeonThunder')},
          got[('location', 'LargeDungeonThunder')])
    check('the castle, a destination with no warp point on it: not one',
          got[('location', 'LargeDungeonHyruleCastle')] is None)
    check('a destination 1.5 units off its warp point: not one', got[('tower', 'Tower02')] is None)
    check('a warp point with no destination named for its icon: not one',
          got[('location', 'StartPoint_WakeupAltar')] is None)
    check('a minigame destination far from any warp point: not one', got[('location', 'Circuit_Ichikara')] is None)
    check('an icon with no key: not one', got[('chest', None)] is None)
    # The tests are copies: the save's reading of one cannot change the other.
    imp = importer.Import.__new__(importer.Import)
    imp.romfs, imp.markers, imp.warps = RomFS(ROWS), icons(), WARPS
    with patched(fasttravel, starts=lambda romfs=None: STARTS), patched(totkfmt, byml=byml_of(ROWS)):
        imp.add_travel()
    tower = next(m for m in imp.markers if m.get('key') == 'Tower15')
    check('  a done test taken over is a copy, not the same object', tower['travel'] is not tower['done'])

    got = imported(rows=None)
    check('dungeon settings that cannot be read: the temple is not a travel point (never by its visit)',
          got[('location', 'LargeDungeonThunder')] is None, got[('location', 'LargeDungeonThunder')])
    check('  and the rest still are', got[('shrine', 'Dungeon133')] is not None and got[('tower', 'Tower15')] is not None)
    got = imported(starts={})
    check('no destinations read (another build): no travel point at all', not any(got.values()), got)

    # The save's map of them: one digit a travel point, by icon index, through the done tests' own reading.
    st = savestate.SaveState.__new__(savestate.SaveState)
    st.markers = [{'done': {'bool': 1}}, {'done': {'bool': 2}, 'travel': {'bool': 3}},
                  {'done': {'enum': 4, 'is': 9}, 'travel': {'enum': 4, 'is': 9}}]
    st.travel_tests = {i: m['travel'] for i, m in enumerate(st.markers) if m.get('travel')}
    bools, enums = {2: 1, 3: 0}, {4: 9}
    got = st.travel_open(lambda f: bools.get(f), lambda f: enums.get(f), set())
    check('the travel map: only the travel points, each by its own test (a temple visited, its warp point shut: 0)',
          got == {1: '0', 2: '1'}, got)
    # The live reading reads what the travel tests read: a temple's warp flag is in no done test, and without it the
    # live map would keep the save's value until the next save.
    st.visit_fields, st.show_tests, st.show_exp, st.quest_fields, st.book_fields = [], {}, {}, [], []
    st.adventure, st.quest_exp, st.tile_exp = {'quests': []}, {}, {}
    bools, enums = st.live_refs()
    check('the live reading reads the travel tests too (a flag in no done test)', 3 in bools and 4 in enums, (bools, enums))
    done()


if __name__ == '__main__':
    main()
