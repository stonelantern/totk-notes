"""Checks what a chest's weapon becomes (app/levelsensor.py, savestate.chest_loot) on a made-up level sensor table:
the points as the game sums them (each enemy's defeats counted up to its MaxNum, its bonus never more than its base,
a boss's bonus scaled), the weapon level, and the game's step by step search through a weapon series whose thresholds
are not in order. Expected values are worked out by hand from the rules in levelsensor.py's docstring (read in the
game's code), not from the module. Nothing is read from the game.

  test_levelsensor.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done  # noqa: E402
import levelsensor  # noqa: E402

RATES = {'NoDamageDefeatedRate': 0.5, 'GuardJustRate': 1.0, 'JustAvoidRate': 3.0, 'HeadShotRate': 0.5,
         'BossPlayerSkillPonintRate': 0.1, 'WeaponAttackPowerRate': 0.0075}
# [defeated, no damage, guard just, just avoid, head shot, point, max, boss]: the counts' hashes are 1x, 2x, ... by enemy
POINTS = [[10, 11, 12, 13, 14, 5.0, 10, False],
          [20, 21, 22, 23, 24, 300.0, 2, True],
          [30, 31, 32, 33, 34, 7.0, 10, False]]
# A claymore series as the game's: the Traveler's +2 (19) comes before the Soldier's +0 (16).
CLAYMORE = [['T', 11.0, 0], ['T', 15.0, 1], ['T', 19.0, 2], ['S', 16.0, 0], ['S', 20.0, 1], ['S', 24.0, 2],
            ['K', 29.0, 0], ['K', 33.0, 1], ['K', 37.0, 2], ['R', 46.0, 0], ['R', 50.0, 1], ['R', 54.0, 2]]
TABLE = {'rates': RATES, 'points': POINTS, 'groups': [CLAYMORE]}


def main():
    save = {10: 25, 11: 3, 14: 1,      # 25 defeated (10 count), 3 without damage, 1 head shot
            20: 1, 22: 5,               # a boss once, 5 guard-justs
            30: 0, 31: 9}               # never defeated: its other counts do not count
    get = save.get
    # Enemy 1: base 5 x 10 = 50; bonus 5 x (3 x 0.5 + 1 x 0.5) = 10 -> 60.
    # Enemy 2: base 300 x 1 = 300; bonus 300 x 5 x 1.0 = 1500, x 0.1 (a boss) = 150 -> 450. Enemy 3: nothing.
    # Total 510.
    check('the points: defeats capped at MaxNum, a bonus capped at the base, a boss\'s scaled',
          abs(levelsensor.points(TABLE, get) - 510.0) < 1e-3, levelsensor.points(TABLE, get))
    check('the weapon level is the points x WeaponAttackPowerRate',
          abs(levelsensor.weapon_level(TABLE, get) - 3.825) < 1e-4, levelsensor.weapon_level(TABLE, get))
    small = {30: 10, 33: 1}     # 10 defeats, 1 just-avoid: 70 + 7 x 1 x 1.0 (the guard rate, not 3.0) = 77
    check('a just-avoid counts at the guard rate, as in the game', abs(levelsensor.points(TABLE, small.get) - 77.0) < 1e-3,
          levelsensor.points(TABLE, small.get))
    many = {10: 1, 11: 50}      # one defeat, 50 without damage: 5 + min(5 x 50 x 0.5 = 125, 5) = 10
    check('a bonus is never more than the base', abs(levelsensor.points(TABLE, many.get) - 10.0) < 1e-3,
          levelsensor.points(TABLE, many.get))
    check('nothing defeated: 0 points', levelsensor.points(TABLE, {}.get) == 0.0)

    pick = levelsensor.pick
    check('below the placed weapon\'s first threshold: as placed', pick(CLAYMORE, 'K', 29.0) is None and pick(CLAYMORE, 'K', 5) is None)
    check('just past it: the same weapon with a bonus', pick(CLAYMORE, 'K', 30) == ('K', 1), pick(CLAYMORE, 'K', 30))
    check('the player\'s save (57.9): a Knight\'s Claymore chest gives the top Royal Claymore',
          pick(CLAYMORE, 'K', 57.9) == ('R', 2), pick(CLAYMORE, 'K', 57.9))
    check('between steps: the first step at or above the level', pick(CLAYMORE, 'K', 45) == ('R', 0), pick(CLAYMORE, 'K', 45))
    # The Traveler's at 17: its first step (11) is passed; the next step at or above 17 is the Traveler's +2 (19),
    # which comes before the Soldier's +0 (16) in the list: not "the highest step below 17".
    check('a series out of order: followed step by step', pick(CLAYMORE, 'T', 17) == ('T', 2), pick(CLAYMORE, 'T', 17))
    check('the last weapon of a series keeps its name and gets the top bonus', pick(CLAYMORE, 'R', 60) == ('R', 2))
    check('a weapon of no series: as placed', pick(CLAYMORE, 'X', 60) is None)
    check('its series by name', levelsensor.group_of(TABLE, 'S') == 0 and levelsensor.group_of(TABLE, 'X') is None)

    # The server's words for a chest (savestate.chest_loot), from the importer's markers.json form.
    import savestate
    st = savestate.SaveState.__new__(savestate.SaveState)
    st.sensor = {'rates': RATES, 'points': POINTS,
                 'groups': [[e + [n, n and f'Icon{n}'] for e, n in zip(CLAYMORE, ['Trav'] * 3 + ['Sol'] * 3 + ['Kni'] * 3 + [''] * 3)]]}
    st.sensor['groups'][0][9][3:] = ['Royal', 'IconR']
    st.sensor['groups'][0][10][3:] = ['Royal', 'IconR']
    st.sensor['groups'][0][11][3:] = ['Royal', 'IconR']
    st.markers = [{'type': 'chest'}, {'type': 'chest'}, {'type': 'chest'}]
    st.upgrades = {0: {'group': 0, 'actor': 'K', 'rest': ' + Horn', 'rest_items': ['IconH']},
                   1: {'group': 0, 'actor': 'K', 'rest': ''}, 2: {'group': 0, 'actor': 'T', 'rest': ''}}
    out = st.chest_loot(57.9)
    check('a chest\'s new weapon, its bonus, its attachment kept', out.get(0) == ['Royal with a random bonus + Horn', ['IconR', 'IconH']], out.get(0))
    check('every upgraded chest is listed', set(out) == {0, 1, 2}, sorted(out))
    out = st.chest_loot(10)
    check('a weapon level below them all: none listed (the placed words stand)', out == {}, out)
    check('no save level: none listed', st.chest_loot(None) == {})
    done()


if __name__ == '__main__':
    main()
