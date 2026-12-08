"""Checks the save reader (save.py), the game's BoolExp flags (boolexp.py) and the progress the page shows
(savestate.SaveState: evaluate, progress) on saves made from scratch (testkit.save_bytes, whose bytes were checked against
a real slot: 1,099 values written as the game writes them, 2026-11-23). No game, no save of the player's, no data
folder: the cache SaveState reads (markers.json, gdl.pkl) is made up in a scratch folder.

  test_save.py          runs every check; exit code 1 if one fails
"""
import json
import os
import pickle
import struct

from testkit import check, done, patched, save_bytes, scratch
import appstate  # noqa: E402
import mapmarks  # noqa: E402
import savefields  # noqa: E402
import savestate  # noqa: E402
import boolexp
import save as S

# ---- the reader


def test_reader():
    fields = {
        'Bool': {1: True, 2: False},
        'Int': {3: -5, 4: 2 ** 31 - 1},
        'UInt': {5: 4000000000},
        'Float': {6: 2.5},
        'Enum': {7: 0xDEADBEEF},
        'Int64': {8: -(2 ** 40)},
        'UInt64': {9: 2 ** 63 + 5},
        'Vector2': {10: (1.5, -2.0)},
        'Vector3': {11: (1.0, -150.25, 3.0)},
        'String64': {12: 'Lookout Landing'},
        'String16': {13: 'exactly15chars!'},
        'BoolArray': {14: [True, False, False, True, True, False, False, False, True]},
        'IntArray': {15: [-1, 0, 1]},
        'UIntArray': {16: [7, 8]},
        'FloatArray': {17: [0.5]},
        'EnumArray': {18: [11, 12, 13]},
        'Vector2Array': {19: [(1.0, 2.0), (3.0, 4.0)]},
        'Vector3Array': {20: [(1.0, 2.0, 3.0)]},
        'UInt64Array': {21: [1, 2 ** 64 - 1]},
    }
    sv = S.Save(save_bytes(fields))
    for typ, vals in fields.items():
        for h, v in vals.items():
            got = sv.get(typ, h)
            want = list(v) if isinstance(v, list) else v
            check(f'reads a {typ}', got == want, (got, want))
    check('a field the save lacks is None', sv.get('Int', 999) is None and sv.get('BoolArray', 1) is None)
    check('an empty array reads as []', S.Save(save_bytes({'IntArray': {1: []}})).get('IntArray', 1) == [])
    bad = bytearray(save_bytes({}))
    bad[0] = 0
    try:
        S.Save(bytes(bad))
        check('a file that is no save is refused', False)
    except AssertionError:
        check('a file that is no save is refused', True)


# ---- BoolExp

B_YES, B_NO, B_ARR, E_STEP = 100, 101, 102, 103
STEPS = [200, 201, 202, 203]        # an Enum's values in order (a quest's steps)


def test_boolexp():
    sv = S.Save(save_bytes({'Bool': {B_YES: True, B_NO: False}, 'BoolArray': {B_ARR: [False, True]},
                            'Enum': {E_STEP: 202}}))
    enums = {E_STEP: STEPS}

    def ev(ops, programs=None):
        programs = dict(programs or {})
        programs[1] = ops
        return boolexp.evaluate(1, programs, sv, enums)

    check('no program: the plain Bool', boolexp.evaluate(B_YES, {}, sv, enums) is True
          and boolexp.evaluate(B_NO, {}, sv, enums) is False and boolexp.evaluate(555, {}, sv, enums) is False)
    check('0: push a Bool', ev([[0, B_YES]]) and not ev([[0, B_NO]]))
    check('8: push a BoolArray element', ev([[8, B_ARR, 1]]) and not ev([[8, B_ARR, 0]]))
    check('8: an element past the end is false', not ev([[8, B_ARR, 9]]))
    check('8: an array the save lacks is false', not ev([[8, 999, 0]]))
    check('1 then 2: the Enum is that value', ev([[1, E_STEP], [2, 202]]) and not ev([[1, E_STEP], [2, 201]]))
    check('11 then 2: the same', ev([[11, E_STEP], [2, 202]]) and not ev([[11, E_STEP], [2, 203]]))
    check('12 then 2: the Enum is that value or comes after it', ev([[12, E_STEP], [2, 201]]) and ev([[12, E_STEP], [2, 202]])
          and not ev([[12, E_STEP], [2, 203]]))
    check('12 then 2: a value not in the Enum is false', not ev([[12, E_STEP], [2, 999]]))
    check('2 with no Enum before it does nothing', ev([[0, B_YES], [2, 202]]))
    check('3: and', not ev([[0, B_YES], [0, B_NO], [3]]) and ev([[0, B_YES], [0, B_YES], [3]]))
    check('4: or', ev([[0, B_NO], [0, B_YES], [4]]) and not ev([[0, B_NO], [0, B_NO], [4]]))
    check('5: not', ev([[0, B_NO], [5]]) and not ev([[0, B_YES], [5]]))
    check('the last value is the flag\'s', not ev([[0, B_YES], [0, B_NO]]))
    check('an empty program is false', not ev([]))
    check('3 with one value on the stack leaves it', ev([[0, B_YES], [3]]))
    check('10: another BoolExp, evaluated in turn', ev([[10, 2], [0, B_YES], [3]], {2: [[0, B_YES], [5], [5]]})
          and not ev([[10, 2]], {2: [[0, B_NO]]}))
    # A BoolExp that names itself ends (at 16 deep it reads the Bool of that hash: none, false) instead of recursing
    # until Python stops it.
    check('a BoolExp that names itself ends', ev([[10, 1]]) is False)


# ---- the progress the page shows

def h(name):
    import totkfmt as t
    return t.murmur3_32(name)


VISIT = [h('IsVisit.A'), h('IsVisit.B'), h('IsVisit.C')]
B_SHRINE, B_CARRY, B_T1, B_T2, B_T3, B_SHOW = (h(n) for n in ('Shrine.Done', 'Carry.Done', 'T1', 'T2', 'T3', 'Show.Me'))
E_QUEST, Q_NOT, Q_DONE = h('Step_Quest'), h('NotReady'), h('Complete')
EXP_SHOW = h('Exp.Show')
I_SEEN = h('Dispenser.Item0')
FLAG1, FLAG2 = 0x1122334455667788, 0x99AABBCCDDEEFF00
SYM_VALUES = [h('Invalid'), h('Sword'), h('Heart')]
LAYER_VALUES = [h('Sky'), h('Ground'), h('Underground')]

MARKERS = [
    {'type': 'shrine', 'name': 'A', 'layer': 'surface', 'pos': [0, 0, 0], 'done': {'bool': B_SHRINE}},
    {'type': 'korok', 'name': 'B', 'layer': 'surface', 'pos': [1, 0, 0], 'done': {'flag': FLAG1}},
    {'type': 'korok', 'name': 'C', 'layer': 'surface', 'pos': [2, 0, 0], 'done': {'flag': FLAG2}},
    {'type': 'korok_carry', 'name': 'D', 'layer': 'surface', 'pos': [3, 0, 0],
     'done': {'any': [{'bool': B_CARRY}, {'enum': E_QUEST, 'is': Q_DONE}]}},
    {'type': 'lightroot', 'name': 'E', 'layer': 'depths', 'pos': [4, 0, 0], 'done': {'never': 1}, 'show': EXP_SHOW},
    {'type': 'tower', 'name': 'F', 'layer': 'surface', 'pos': [5, 0, 0], 'done': {'bool': B_T1},
     'state': {'count': [B_T1, B_T2, B_T3]}},
    {'type': 'quest', 'name': 'G', 'layer': 'surface', 'pos': [6, 0, 0], 'done': {'enum': E_QUEST, 'is': Q_DONE},
     'state': {'enum': E_QUEST}},
    {'type': 'dispenser', 'name': 'H', 'layer': 'surface', 'pos': [7, 0, 0], 'done': {'never': 1}, 'seen': [I_SEEN, None]},
]
GDL = {
    'Struct': [{'Hash': h('IsVisitLocation'), 'DefaultValue': [{'Value': v} for v in VISIT]}],
    'Enum': [{'Hash': E_QUEST, 'Values': [Q_NOT, h('Ready'), Q_DONE]}],
    'EnumArray': [{'Hash': 349697220, 'Values': SYM_VALUES, 'RawValues': ['Invalid', 'Sword', 'Heart']},
                  {'Hash': 3523368596, 'Values': LAYER_VALUES, 'RawValues': ['Sky', 'Ground', 'Underground']}],
    'BoolExp': [{'Hash': EXP_SHOW, 'Values': [[0, B_SHOW], [0, B_T1], [4]]}],
}


def progress_fields(server, **change):
    f = {
        'Bool': {B_SHRINE: True, B_CARRY: False, B_T1: True, B_T2: True, B_T3: False, B_SHOW: False,
                 VISIT[0]: True, VISIT[1]: True, VISIT[2]: False},
        'Enum': {E_QUEST: Q_DONE},
        'Int': {I_SEEN: 2, h('PlayerStatus.Life'): 40, h('PlayerStatus.MaxLife'): 48,
                h('PlayerStatus.CurrentRupee'): 1234, savefields.HORSE_OUT: -1},
        'UInt': {savefields.PLAYTIME: 3600, savefields.PLAYTIME_TOTAL: 7200},
        'Float': {h('PlayerStatus.MaxStamina'): 2000.0},
        'Vector3': {savefields.FRONTIER_POS: (10.0, -500.0, 20.0), savefields.HORSE_POS: (1.0, 2.0, 3.0)},
        'Vector2Array': {savefields.STAMP_POS: [(5.0, 6.0), (7.0, 8.0), (9.0, 9.0)]},
        'EnumArray': {savefields.STAMP_LAYER: [LAYER_VALUES[1], LAYER_VALUES[2], LAYER_VALUES[1]],
                      savefields.STAMP_SYMBOL: [SYM_VALUES[2], SYM_VALUES[1], SYM_VALUES[0]]},
        'Vector3Array': {savefields.MEDALLIONS: [(100.0, 50.0, 100.0), (0.0, 0.0, 0.0), (5.0, 5.0, 5.0)]},
        'IntArray': {savefields.MEDALLION_SET: [0, -1, -1]},
    }
    for k, v in change.items():
        f[k] = {**f.get(k, {}), **v}
    return f


def test_progress():
    import server
    import appstate  # noqa: E402
    import savefields  # noqa: E402
    import savestate  # noqa: E402
    import totkfmt as t
    with scratch() as tmp:
        cache, work = os.path.join(tmp, 'cache'), os.path.join(tmp, 'work')
        os.makedirs(cache)
        os.makedirs(work)
        with open(os.path.join(cache, 'markers.json'), 'w', encoding='utf-8') as f:
            json.dump({'markers': MARKERS}, f)
        with open(os.path.join(work, 'gdl.pkl'), 'wb') as f:
            pickle.dump(GDL, f)
        slot = {n: os.path.join(tmp, 'save', 'uid', f'slot_0{n}', 'progress.sav') for n in (0, 1)}
        for p in slot.values():
            os.makedirs(os.path.dirname(p))
        with open(slot[0], 'wb') as f:
            f.write(save_bytes(progress_fields(server), flags=[FLAG1]))
        with open(os.path.join(os.path.dirname(slot[0]), 'footprint.sav'), 'wb') as f:
            f.write(save_bytes({'Vector3': {savefields.DEAD_POS: (1.0, -300.0, 2.0)}}))
        real_tiles = appstate.TILES = object()        # (a value of its own, to see that it is put back)
        with patched(appstate, CACHE=cache, TILES=None), patched(mapmarks, map_height=lambda layer, x, z, romfs=None: None), \
                patched(t, WORK=work, save_files=lambda root: list(slot.values()) if os.path.exists(slot[1]) else [slot[0]]):
            ss = savestate.SaveState()
            r = ss.evaluate(slot[0])
            check('done: the Bool, the object flag held and not, any of two, never, an Enum\'s value',
                  r['done'] == '11010110', r['done'])
            check('states: none, a count of Bools, an Enum\'s index', r['states'] == '00000220', r['states'])
            check('the korok seeds: a carried korok counts two', r['stats']['korok_seeds'] == [1 + 2, 2 + 2], r['stats']['korok_seeds'])
            check('the places visited', r['stats']['places'] == [2, 3], r['stats']['places'])
            check('play times, hearts, stamina wheels, rupees', (r['stats']['playtime'], r['stats']['playtime_total'],
                  r['stats']['hearts'], r['stats']['max_hearts'], r['stats']['stamina'], r['stats']['rupees'])
                  == (3600, 7200, 10, 12, 2, 1234), r['stats'])
            check('what the game\'s map shows by a BoolExp', r['shown'] == {4: '1'}, r['shown'])
            check('a dispenser\'s items seen', r['seen'] == {7: '10'}, r['seen'])
            check('stamps: an empty slot left out, layers and symbols by the Enums\' names',
                  r['stamps'] == [{'pos': [5.0, 6.0], 'layer': 'surface', 'symbol': 1},
                                  {'pos': [7.0, 8.0], 'layer': 'depths', 'symbol': 0}], r['stamps'])
            check('medallions: only those placed', r['medallions'] == [{'pos': [100.0, 50.0, 100.0], 'layer': 'surface', 'i': 0}],
                  r['medallions'])
            check('the horse is not out', r['horse'] == {'out': False, 'pos': [1.0, 2.0, 3.0]}, r['horse'])
            check('Last Location below -100 is in the Depths', r['last_location'] == {'pos': [10.0, -500.0, 20.0], 'layer': 'depths'},
                  r['last_location'])
            check('R.I.P. from footprint.sav', r['rip'] == {'pos': [1.0, -300.0, 2.0], 'layer': 'depths'}, r['rip'])
            check('no Compendium, no quests, no tiles: empty, not an error',
                  r['compendium'] == '' and r['quests'] == [] and r['tiles'] is None and r['tracked'] == -1)
            check('the public markers carry no save tests', all('done' not in m for m in ss.public) and ss.public[4].get('gate') == 1)
            bools, enums = ss.live_refs()
            check('the live reading reads what the tests read', {B_SHRINE, B_CARRY, B_T1, B_T2, B_T3, B_SHOW} <= bools
                  and set(VISIT) <= bools and E_QUEST in enums, (bools, enums))

            # progress(): the newest slot, then the one asked for, cached until the file changes.
            p0 = ss.progress()
            check('progress: the only slot', p0.get('slot') == 0 and p0['done'] == r['done'], p0.get('error'))
            with open(slot[1], 'wb') as f:
                f.write(save_bytes(progress_fields(server, Bool={B_SHRINE: False}), flags=[FLAG1, FLAG2]))
            os.utime(slot[1], (os.path.getmtime(slot[0]) + 10,) * 2)
            p1 = ss.progress()
            check('progress: the newest slot', p1['slot'] == 1 and p1['done'][:3] == '011', (p1['slot'], p1['done']))
            check('progress: the slot asked for', ss.progress(0)['slot'] == 0)
            check('progress: no such slot', ss.progress(5) == {'error': 'no slot 5'})
            check('progress: a slot unchanged is not read again', ss.progress(1)['done'] is p1['done'])
            # A save caught while the game writes it: the last result stays (the page does not blank).
            with open(slot[1], 'wb') as f:
                f.write(b'\0' * 64)
            os.utime(slot[1], (os.path.getmtime(slot[0]) + 20,) * 2)
            p2 = ss.progress(1)
            check('a save being written keeps the last result', p2.get('done') == p1['done'], p2)
            with patched(ss, played=0):
                check('the slot the game plays comes before the newest', ss.progress()['slot'] == 0
                      and ss.progress()['played'] is True)
        check('the module\'s paths are put back', appstate.CACHE == t.DATA and appstate.TILES is real_tiles and t.WORK != work)
        appstate.TILES = None


test_reader()
test_boolexp()
test_progress()
done()
