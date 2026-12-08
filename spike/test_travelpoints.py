"""Checks which icons the first run makes travel points and what decides each one (app/importer.py Import.add_travel),
and how the save's travel map is read from them (savestate.SaveState.travel_open), on made-up icons, warp points,
start positions and dungeon settings laid out as the game's files have them (docs/RESEARCH.md "Travel on every icon
the game's map travels to"). The rules checked are the game's map guide's (main+0x2155190), not the importer's
constants. Nothing is read from the game.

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
    clear = savefields.h('Clear')
    return [
        {'type': 'shrine', 'key': 'Dungeon133', 'done': {'enum': 0x5151, 'is': clear}, 'pos': [0, 0, 0]},
        # the shrine's place label: the same key, no icon of its own
        {'type': 'location', 'key': 'Dungeon133', 'done': {'bool': 0x1331}, 'pos': [0, 0, 0]},
        # a shrine with no member in KeyCrystalDungeonState (most of them)
        {'type': 'shrine', 'key': 'Dungeon200', 'done': {'enum': 0x2002, 'is': clear}, 'pos': [100, 0, 0]},
        {'type': 'lightroot', 'key': 'CheckPoint126', 'done': {'enum': 0x1260, 'is': 3}, 'pos': [500, -400, 0]},
        {'type': 'tower', 'key': 'Tower15', 'done': {'bool': 0x1515}, 'pos': [1000, 300, 0]},
        # a temple entrance, its visit as its done; Electric's settings row names it Thunder
        {'type': 'location', 'key': 'LargeDungeonThunder', 'done': {'bool': 0x7777}, 'pos': [2000, 50, 0]},
        # the castle: a destination, no warp point on it
        {'type': 'location', 'key': 'LargeDungeonHyruleCastle', 'done': {'bool': 0xCA57}, 'pos': [3000, 400, 0]},
        # a tower whose destination is 1.5 units off its warp point
        {'type': 'tower', 'key': 'Tower02', 'done': {'bool': 0x0202}, 'pos': [4000, 300, 0]},
        # the places the game's map travels to by names of their own
        {'type': 'location', 'key': 'StartPoint_WakeupAltar', 'done': {'bool': 0x5A5A}, 'pos': [5000, 2000, 0],
         'icon': 'StartPoint'},
        {'type': 'location', 'key': 'HatenoLabo', 'done': {'bool': 0x1AB0}, 'pos': [5500, 300, 0], 'icon': 'Labo'},
        # the Central Mine: its name (a place label, first) and its icon at its travel point, the same key
        {'type': 'location', 'key': 'MinusField_BluePrintShrine', 'done': {'bool': 0xB1E0}, 'pos': [5810, -300, 0]},
        {'type': 'location', 'key': 'MinusField_BluePrintShrine', 'done': {'bool': 0xB1E0}, 'pos': [5800, -400, 0],
         'icon': 'StartPoint'},
        # the other lab: a warp point beside it in this made-up world, but the map's kind 16 is Hateno's alone
        {'type': 'location', 'key': 'AncientLabo', 'done': {'bool': 0xA4A4}, 'pos': [5900, 300, 0]},
        # a chest with no key, a minigame's place with a destination far from any warp point
        {'type': 'chest', 'done': {'flag': 1}, 'pos': [6000, 0, 0]},
        {'type': 'location', 'key': 'Circuit_Ichikara', 'done': {'bool': 0xC1C1}, 'pos': [7000, 0, 0]},
    ]


STARTS = {
    'StartPos_CDungeon133': [[0.1, 0.0, 0.1]],
    'StartPos_CDungeon133_Gate': [[0.0, 0.0, 30.0]],
    'StartPos_CDungeon200': [[100.0, 0.0, 0.0]],
    'StartPos_CheckPoint126': [[500.0, -400.0, 0.2]],
    'StartPos_Tower15': [[1000.0, 300.0, 0.0]],
    'StartPos_LargeDungeonThunder': [[2000.0, 50.0, 0.0]],
    'StartPos_LargeDungeonHyruleCastle': [[3000.0, 400.0, 306.0]],
    'StartPos_Tower02': [[4001.5, 300.0, 0.0]],
    # the Room's StartPos_ name stands on its warp point too, but the map sends the WarpPos_ one
    'StartPos_StartIsland_WakeupAltar': [[5000.0, 2000.0, 0.0]],
    'WarpPos_StartIsland_WakeupAltar': [[5000.0, 2000.0, 0.3]],
    'HatenoAncientCivilLabo_WarpPos': [[5500.0, 300.0, 0.0]],
    'WarpPoint_BlueprintShrine': [[5800.0, -400.0, 0.0]],
    'StartPos_AncientLabo': [[5900.0, 300.0, 0.0]],
    'StartPos_Circuit_Ichikara': [[7000.0, 0.0, 436.0]],
}
WARPS = [[0.0, 0.0, 0.0], [100.0, 0.0, 0.0], [500.0, -400.0, 0.0], [1000.0, 300.0, 0.0], [2000.0, 50.0, 0.0],
         [4000.0, 300.0, 0.0], [5000.0, 2000.0, 0.0], [5500.0, 300.0, 0.0], [5800.0, -400.0, 0.0],
         [5900.0, 300.0, 0.0]]
ROWS = [{'DungeonType': 'LargeDungeonElectric_', 'EnableWarpFlag': 'OpenWarpPoint_LargeDungeonThunder'},
        {'DungeonType': 'LargeDungeonHyruleCastle_', 'EnableWarpFlag': 'IsVisitLocation.LargeDungeonHyruleCastle'}]
# A struct member's field is the hash of "Struct.Member" (cache/work/names.tsv: IsGet.Obj_Warp is 0x4B392EBF).
PAD = savefields.h('IsGet.Obj_Warp')
CRYSTAL = savefields.h('KeyCrystalDungeonState.Dungeon133')


def structs(pad=True):
    h = savefields.h
    return {h('IsGet'): {h('Obj_Warp'): PAD} if pad else {},
            h('KeyCrystalDungeonState'): {h('Dungeon133'): CRYSTAL}}


def importer_of(starts=STARTS, rows=ROWS, warps=WARPS, pad=True):
    imp = importer.Import.__new__(importer.Import)          # (no game: only what add_travel reads)
    imp.romfs = RomFS(rows)
    imp.markers = icons()
    imp.warps = warps
    imp.structs = structs(pad)
    with patched(fasttravel, starts=lambda romfs=None: starts), patched(totkfmt, byml=byml_of(rows or [])):
        imp.add_travel()
    return imp


def imported(**kw):
    return {(m['type'], m.get('key')): m.get('travel') for m in importer_of(**kw).markers}


def main():
    imp = importer_of()
    got = {(m['type'], m.get('key')): m.get('travel') for m in imp.markers}
    dest = {(m['type'], m.get('key')): m.get('dest') for m in imp.markers}
    h = savefields.h

    def pad(*tests):
        return {'all': [{'bool': PAD}, *tests]}

    check('a placed Travel Medallion: Travel by the Purah Pad alone (the StartPoint branch, main+0x2157fe0)',
          getattr(imp, 'medallion_travel', None) == pad(), getattr(imp, 'medallion_travel', None))
    shrine = got[('shrine', 'Dungeon133')]
    check('a shrine on its warp point: a travel point, by the Purah Pad and its state',
          shrine is not None and shrine.get('all', [None])[0] == {'bool': PAD}, shrine)
    check('  sent as StartPos_C + its key', dest[('shrine', 'Dungeon133')] == 'StartPos_CDungeon133',
          dest[('shrine', 'Dungeon133')])
    check('  its place label, with the same key: not one', got[('location', 'Dungeon133')] is None)
    check('a lightroot (StartPos_ + its key): by the Purah Pad and its lit state',
          got[('lightroot', 'CheckPoint126')] == pad({'enum': 0x1260, 'is': 3}), got[('lightroot', 'CheckPoint126')])
    check('  sent as StartPos_ + its key', dest[('lightroot', 'CheckPoint126')] == 'StartPos_CheckPoint126')
    check('a tower: by the Purah Pad and its activation', got[('tower', 'Tower15')] == pad({'bool': 0x1515}),
          got[('tower', 'Tower15')])
    check('a temple: by the warp flag its dungeon settings name, not by its visit',
          got[('location', 'LargeDungeonThunder')] == pad({'bool': h('OpenWarpPoint_LargeDungeonThunder')}),
          got[('location', 'LargeDungeonThunder')])
    check('the castle, a destination with no warp point on it: not one',
          got[('location', 'LargeDungeonHyruleCastle')] is None)
    check('a destination 1.5 units off its warp point: not one', got[('tower', 'Tower02')] is None)
    check('the Room of Awakening: by the Purah Pad alone',
          got[('location', 'StartPoint_WakeupAltar')] == pad(), got[('location', 'StartPoint_WakeupAltar')])
    check('  sent by the name the map sends, not its StartPos_',
          dest[('location', 'StartPoint_WakeupAltar')] == 'WarpPos_StartIsland_WakeupAltar',
          dest[('location', 'StartPoint_WakeupAltar')])
    check('the Hateno lab: the Purah Pad and its travel upgrade, sent by the lab warp name',
          got[('location', 'HatenoLabo')] == pad({'bool': h('UpgradeOfPurahPad1_WarpPoint_StartUp')})
          and dest[('location', 'HatenoLabo')] == 'HatenoAncientCivilLabo_WarpPos',
          (got[('location', 'HatenoLabo')], dest[('location', 'HatenoLabo')]))
    check('the Central Mine: the Purah Pad and its warp point opened, sent by its warp name',
          got[('location', 'MinusField_BluePrintShrine')] == pad({'bool': h('OpenWarpPoint_BlueprintShrine')})
          and dest[('location', 'MinusField_BluePrintShrine')] == 'WarpPoint_BlueprintShrine',
          (got[('location', 'MinusField_BluePrintShrine')], dest[('location', 'MinusField_BluePrintShrine')]))
    mine = [m for m in imp.markers if m.get('key') == 'MinusField_BluePrintShrine']
    check('  its name label, the same key with no icon: not a travel point (only its icon is)',
          [bool(m.get('travel')) for m in mine] == [False, True], [m.get('travel') for m in mine])
    check('the Akkala lab, beside a warp point here: not one (the map travels to no other lab)',
          got[('location', 'AncientLabo')] is None, got[('location', 'AncientLabo')])
    check('a minigame destination far from any warp point: not one', got[('location', 'Circuit_Ichikara')] is None)
    check('an icon with no key: not one', got[('chest', None)] is None)
    tower = next(m for m in imp.markers if m.get('key') == 'Tower15')
    check('  a done test taken over is a copy, not the same object', tower['travel']['all'][1] is not tower['done'])

    # The shrine's rule, read the way the save and the live game are (savestate.SaveState.test_done), state by state:
    # the game's map offers Travel once it is Open, Entered or Cleared, or while Hidden or Appear once a crystal has
    # woken its warp (main+0x2155190).
    st = savestate.SaveState.__new__(savestate.SaveState)
    for state, crystal, pad_on, want in (('Hidden', None, True, False), ('Appear', None, True, False),
                                         ('Open', None, True, True), ('Enter', None, True, True),
                                         ('Clear', None, True, True), ('Clear', None, False, False),
                                         ('Appear', 'PointAndActiveWarp', True, True),
                                         ('Hidden', 'PointAndActiveWarp', True, True),
                                         ('Appear', 'Point', True, False),
                                         ('Appear', 'PointAndActiveWarp', False, False)):
        enums = {0x5151: h(state), CRYSTAL: h(crystal) if crystal else None}
        ok = bool(shrine) and st.test_done(shrine, lambda f: f == PAD and pad_on, enums.get, set())
        check(f'  a shrine {state}, crystal {crystal}, Purah Pad travel {pad_on}: Travel {want}', ok == want, ok)
    other = got[('shrine', 'Dungeon200')]
    check('a shrine with no crystal member: Open, Enter or Clear alone',
          other is not None and len(other['all'][1]['any']) == 3, other)

    got = imported(rows=None)
    check('dungeon settings that cannot be read: the temple is not a travel point (never by its visit)',
          got[('location', 'LargeDungeonThunder')] is None, got[('location', 'LargeDungeonThunder')])
    check('  and the rest still are', got[('shrine', 'Dungeon133')] is not None and got[('tower', 'Tower15')] is not None)
    got = imported(starts={})
    check('no destinations read (another build): no travel point at all', not any(got.values()), got)
    imp = importer.Import.__new__(importer.Import)
    imp.romfs, imp.markers, imp.warps, imp.structs = RomFS(ROWS), icons(), WARPS, structs()

    def unread(romfs=None):
        raise OSError('the start positions could not be read')
    with patched(fasttravel, starts=unread), patched(totkfmt, byml=byml_of(ROWS)):
        imp.add_travel()
    check('start positions that cannot be read: no travel point, but the medallions keep theirs (they go by position)',
          not any(m.get('travel') for m in imp.markers) and getattr(imp, 'medallion_travel', None) == pad(),
          getattr(imp, 'medallion_travel', None))
    far = dict(STARTS, WarpPos_StartIsland_WakeupAltar=[[5000.0, 2000.0, 30.0]])
    got = imported(starts=far)
    check('a name of its own that stands on no warp point: not one (the room by StartPos_ is not taken instead)',
          got[('location', 'StartPoint_WakeupAltar')] is None, got[('location', 'StartPoint_WakeupAltar')])
    imp = importer.Import.__new__(importer.Import)
    imp.romfs, imp.markers, imp.warps, imp.structs = RomFS(ROWS), icons(), WARPS, {}
    with patched(fasttravel, starts=lambda romfs=None: STARTS), patched(totkfmt, byml=byml_of(ROWS)):
        imp.add_travel()
    check('game data without the IsGet struct at all (another build): no travel point, and no error',
          not any(m.get('travel') for m in imp.markers))
    check('  and no medallion travel either', getattr(imp, 'medallion_travel', None) is None)
    got = imported(pad=False)
    check('no IsGet.Obj_Warp in the game data: no travel point at all (the map offers none without it)',
          not any(got.values()), got)

    # The save's map of them: one digit a travel point, by icon index, through the done tests' own reading.
    st.markers = [{'done': {'bool': 1}}, {'done': {'bool': 2}, 'travel': {'all': [{'bool': 5}, {'bool': 3}]}},
                  {'done': {'enum': 4, 'is': 9}, 'travel': {'all': [{'bool': 5}, {'enum': 4, 'is': 9}]}},
                  {'done': {'bool': 6}, 'travel': {'all': [{'bool': 7}, {'any': [{'enum': 8, 'is': 1}]}]}}]
    st.travel_tests = {i: m['travel'] for i, m in enumerate(st.markers) if m.get('travel')}
    st.medallion_travel = None                   # (the medallions' own test: spike/test_medaltravel.py)
    bools, enums = {2: 1, 3: 0, 5: 1}, {4: 9}
    got = st.travel_open(lambda f: bools.get(f), lambda f: enums.get(f), set())
    check('the travel map: only the travel points, each by its own test (a temple visited, its warp point shut: 0)',
          got == {1: '0', 2: '1', 3: '0'}, got)
    bools[5] = 0
    got = st.travel_open(lambda f: bools.get(f), lambda f: enums.get(f), set())
    check('  and none without the Purah Pad travel', got == {1: '0', 2: '0', 3: '0'}, got)
    # The live reading reads what the travel tests read: a temple's warp flag, the Purah Pad's and a crystal's are in
    # no done test, and without them the live map would keep the save's value until the next save.
    st.visit_fields, st.show_tests, st.show_exp, st.quest_fields, st.book_fields = [], {}, {}, [], []
    st.adventure, st.quest_exp, st.tile_exp = {'quests': []}, {}, {}
    bools, enums = st.live_refs()
    check('the live reading reads the travel tests too, inside all and any (flags in no done test)',
          {3, 5, 7} <= bools and {4, 8} <= enums, (bools, enums))
    done()


if __name__ == '__main__':
    main()
