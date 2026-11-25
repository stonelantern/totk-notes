"""What a chest's weapon becomes as the player gets stronger: the game's level sensor, from its own file and code.

The game keeps no "level". It works out points from how many of each kind of enemy the player has defeated (and how
well), and when a chest is opened it turns the weapon placed in it into a better one of the same series once those
points pass the weapon's threshold: the Knight's Claymore placed in a Hyrule Castle chest gave a Royal Claymore to the
player (2026-11-24), whose save has 7,720 points, a weapon level of 57.9 (the Royal Claymore's top step is 54).
docs/RESEARCH.md "What a chest's weapon becomes" has the addresses on 1.4.3.

The file (Bootup pack, GameBalance/LevelSensorTargetDefine) lists the points (PointDefineList: an enemy's GameData
counts, its Point, MaxNum, IsEnableBossPlayerSkillRate) and the weapon series (WeaponGroupList: each step an actor,
a ConvertPointThreshold and a Plus, 0 to 2: a step above 0 gives the weapon a bonus the game picks at random).
The code, read in the game's main (spike/xref.py):
  - points (0x22bde4, one enemy per call, and the sum at 0x22b920): for each enemy defeated at least once,
    base = Point x min(defeated, MaxNum), MaxNum 10 where the file gives none (the element's constructor, 0x1da8d3c);
    bonus = Point x (no-damage defeats x NoDamageDefeatedRate + guard-just x GuardJustRate + just-avoid x GuardJustRate
    (the game multiplies these by the guard rate too, not by JustAvoidRate; both are 1.0) + head shots x HeadShotRate),
    times BossPlayerSkillPonintRate for a boss whose IsEnableBossPlayerSkillRate holds; the enemy adds
    base + min(bonus, base), added to the total as (total + base) + min. Summed in the file's order, in 32-bit floats.
    No weapon is in two series in 1.4.3's file (checked), so the series holding it is the one the game finds.
  - the weapon level is the points x WeaponAttackPowerRate (the sum's +8; x EnemyAttackPowerRate is the enemies' +0xC).
  - the weapon (0x21c1498): in the group holding the actor, the first step j (not the last) whose threshold is below
    the level and whose actor is the placed one; then the first step after j whose threshold is at or above the level,
    or the last step. Below the actor's first threshold, it stays as placed with no bonus. The series' thresholds are
    not in order (the Traveler's Claymore +2 at 19 comes before the Soldier's at 16), so this is followed step by step,
    not as "the highest below the level".
Nothing here is guessed; what is not read is said: the bonus's kind (random), and whether a chest's fused attachment
(a horn on a spear) is turned too (the code turns enemies' attachments by the enemy level; a chest's is not followed).
"""
import numpy as np

FILE = 'GameBalance/LevelSensorTargetDefine/Default.game__gamebalance__LevelSensorTargetDefine.bgyml'
MAX_NUM = 10        # an enemy's defeats counted at most, where the file gives no MaxNum (the constructor's default)
F = np.float32


def read(boot_files, byml):
    """The tables the app needs from the game's file (boot_files: the Bootup pack's files, byml: the reader), as JSON:
    {'rates': {...}, 'points': [[defeated, no_damage, guard_just, just_avoid, head_shot (GameData Int hashes), point,
    max_num, boss], ...], 'groups': [[[actor, threshold, plus], ...], ...]}; None where the file is not there."""
    if FILE not in boot_files:
        return None
    d = byml(boot_files[FILE])
    rates = {k: float(d.get(k, 0.0)) for k in ('NoDamageDefeatedRate', 'GuardJustRate', 'JustAvoidRate', 'HeadShotRate',
                                                'BossPlayerSkillPonintRate', 'WeaponAttackPowerRate')}
    points = []
    for p in d.get('PointDefineList', ()):
        e = p['LevelSensorGameDataElement']
        points.append([e['DefeatedNumGameDataHash'], e['DefeatedNoDamageCountHash'], e['GuardJustCountHash'],
                       e['JustAvoidCountHash'], e['HeadShotCountHash'], float(p.get('Point', -1.0)),
                       int(p.get('MaxNum', MAX_NUM)), bool(p.get('IsEnableBossPlayerSkillRate', False))])
    groups = [[[e['ActorName'], float(e['ConvertPointThreshold']), int(e.get('Plus', 0))] for e in g['Elements']]
              for g in d.get('WeaponGroupList', ())]
    return {'rates': rates, 'points': points, 'groups': groups}


def points(table, get_int):
    """The player's points, as the game sums them (get_int: a GameData Int by hash, None or 0 where not set)."""
    r = {k: F(v) for k, v in table['rates'].items()}
    total = F(0)
    for n_h, nd_h, gj_h, ja_h, hs_h, point, max_num, boss in table['points']:
        n = get_int(n_h) or 0
        p = F(point)
        base = p * F(min(max(n, 0), max_num))
        if not base > 0:            # (the game's sum takes an enemy only where its base is above 0)
            continue
        part = {}
        for key, h, rate in (('nd', nd_h, r['NoDamageDefeatedRate']), ('hs', hs_h, r['HeadShotRate']),
                             ('gj', gj_h, r['GuardJustRate']), ('ja', ja_h, r['GuardJustRate'])):
            c = get_int(h) or 0
            part[key] = p * F(c) * rate if c >= 1 else F(0)
        bonus = F(0) + part['gj'] + part['hs'] + part['ja'] + part['nd']
        if boss:
            bonus = bonus * r['BossPlayerSkillPonintRate']
        total = total + base + min(bonus, base)     # ((total + base) + the capped bonus: the game's order)
    return float(total)


def weapon_level(table, get_int):
    return float(F(points(table, get_int)) * F(table['rates']['WeaponAttackPowerRate']))


def pick(group, actor, level):
    """(actor, plus) a chest's `actor` becomes at weapon `level` in its series `group`, or None where it stays as
    placed (the game's 0x21c1498)."""
    level = F(level)
    for j in range(len(group) - 1):
        if not (level > F(group[j][1]) and group[j][0] == actor):
            continue
        k = next((k for k in range(j + 1, len(group)) if F(group[k][1]) >= level), len(group) - 1)
        if k > 0:
            return group[k][0], group[k][2]
    return None


def group_of(table, actor):
    """The index of the weapon series holding actor, or None."""
    return next((i for i, g in enumerate(table['groups']) if any(e[0] == actor for e in g)), None)
