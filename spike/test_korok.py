"""Checks how the first run gives each Korok its puzzle, its object and its line (app/importer.py Import.korok_puzzles)
on made-up map actors: the kind is the game's name for its HideType, the object the nearest of its kind within reach,
a line only where links give both ends, and no line where the pairing of a Korok with its goal is not one to one.
Nothing is read from the game.

  test_korok.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done  # noqa: E402
import importer  # noqa: E402

FLY, GROUND = 'Npc_HiddenKorokFly', 'Npc_HiddenKorokGround'


def run(actors, links, merged=None):
    imp = importer.Import.__new__(importer.Import)        # (no game: only what korok_puzzles reads)
    imp.actors = [('MainField', 'x.bcett.byml.zs', gy, ah, pos, dyn) for gy, ah, pos, dyn in actors]
    imp.links = links
    imp.merged = dict(merged or {})                       # (the merged groups' actors, by path: as if read)
    return imp.korok_puzzles()


def close(a, b):
    return len(a) == len(b) and all(abs(x - y) < 1e-3 for x, y in zip(a, b))


def main():
    A = [
        # a race: the Korok at its goal, the goal linked to its start
        (FLY, 1, (0, 0, 0), {'HideType': 4}), ('FldObj_KorokGoal_A_01', 2, (3, 0, 0), {'TimeLimit': 900.0}),
        ('FldObj_KorokStartingBlock_A_01', 3, (0, 20, 50), {}),
        # a glide
        (FLY, 11, (500, 0, 0), {'HideType': 11}), ('FldObj_KorokGoalBlock_A_02', 12, (502, 0, 0), {}),
        ('FldObj_KorokStartingBlock_A_01', 13, (500, 30, 40), {}),
        # a race Korok with two goals within 12 m: no line
        (FLY, 21, (1000, 0, 0), {'HideType': 4}), ('FldObj_KorokGoal_A_01', 22, (1005, 0, 0), {}),
        ('FldObj_KorokGoal_A_01', 23, (995, 0, 0), {}), ('FldObj_KorokStartingBlock_A_01', 24, (1000, 0, 60), {}),
        # two race Koroks sharing one goal: neither gets it
        (FLY, 31, (2000, 0, 0), {'HideType': 4}), (FLY, 32, (2006, 0, 0), {'HideType': 4}),
        ('FldObj_KorokGoal_A_01', 33, (2003, 0, 0), {}), ('FldObj_KorokStartingBlock_A_01', 34, (2000, 0, 60), {}),
        # a goal whose link is not a start: no line
        (FLY, 41, (2500, 0, 0), {'HideType': 11}), ('FldObj_KorokGoalBlock_A_02', 42, (2502, 0, 0), {}),
        ('DestinationAnchor', 43, (2500, 0, 40), {}),
        # a Korok under a rock, and one whose rock is too far to be its own
        (GROUND, 51, (3000, 0, 0), {}), ('Obj_LiftRockWhite_Korok_A_01', 52, (3001, 0, 0), {}),
        (GROUND, 53, (3500, 0, 0), {}), ('Obj_LiftRockWhite_Korok_A_01', 54, (3510, 0, 0), {}),
        # a silhouette: its stone block links to the place it fits, beside the Korok; and one with no block
        (GROUND, 61, (4000, 0, 0), {'HideType': 15}), ('HiddenKorok_SilhouettePazzle_001', 62, (4008, 0, 0), {}),
        ('HiddenKorok_SilhouettePazzle_001_Anchor', 64, (4002, 0, 0), {}),
        (GROUND, 63, (4500, 0, 0), {'HideType': 15}),
        # a Korok in a pot: the game's name, and the pot for its picture
        (GROUND, 71, (5000, 0, 0), {'HideType': 10}), ('Obj_KorokPot_A_01', 72, (5000, 0, 0), {}),
        # a HideType the game has no name for: nothing
        (GROUND, 75, (5500, 0, 0), {'HideType': 99}),
        # a Korok friend: the one to carry links to its keeper (the marker) and to its friend
        ('KorokCarryPassenger_Pair', 81, (6000, 0, 0), {}), ('KorokCarryProgressKeeper', 82, (6002, 0, 0), {}),
        ('KorokCarry_Destination', 83, (6300, 10, 0), {}),
        # a broken shelter with its Korok in it, and a little statue under its roof
        (GROUND, 91, (7000, 0, 0), {'HideType': 13}), ('FldObj_HyliaWoodRuinShelter_A_01', 96, (7000, 0, 0), {}), ('FldObj_HyliaWoodRuinShelter_B_01', 92, (7000.5, 0, 0), {}),
        (GROUND, 93, (7500, 0, 0), {'HideType': 12}), ('Obj_TravelersGuardianDeity_A_02', 94, (7502, 0, 0), {}),
        # swirling leaves: no object of its own
        (FLY, 95, (8000, 0, 0), {'HideType': 1}),
    ]
    L = {2: [3], 12: [13], 22: [24], 23: [24], 33: [34], 42: [43], 62: [64], 81: [82, 83]}
    p = run(A, L)
    race, glide = 'TimeLimitRing', 'AirlyJump'      # (the game's names for HideType 4 and 11)
    check('a race: the game\'s name, its line to the start its goal links, the start\'s stump for its picture',
          p.get(1) == {'puzzle': race, 'link': [0, 20, 50], 'obj': 'FldObj_KorokStartingBlock_A_01'}, p.get(1))
    check('a glide: its line to its start, the target it lands on for its picture',
          p.get(11) == {'puzzle': glide, 'link': [500, 30, 40], 'obj': 'FldObj_KorokGoalBlock_A_02'}, p.get(11))
    check('two goals in reach of one Korok: its kind, no line', p.get(21) == {'puzzle': race}, p.get(21))
    check('one goal in reach of two Koroks: no line for either', p.get(31) == p.get(32) == {'puzzle': race}, (p.get(31), p.get(32)))
    check('a goal linked to something that is no start: no line', p.get(41) == {'puzzle': glide}, p.get(41))
    check('a Korok with no HideType: under a rock, the rock for its picture',
          p.get(51) == {'puzzle': 'LiftUpRock', 'obj': 'Obj_LiftRockWhite_Korok_A_01'}, p.get(51))
    check('a rock 10 m away is not its rock', p.get(53) == {'puzzle': 'LiftUpRock'}, p.get(53))
    check('a silhouette: the line from its block, the block for its picture',
          p.get(61) == {'puzzle': 'SilhouettePazzle', 'link': [4008, 0, 0], 'obj': 'HiddenKorok_SilhouettePazzle_001'}, p.get(61))
    check('a silhouette with no block near: its kind only', p.get(63) == {'puzzle': 'SilhouettePazzle'}, p.get(63))
    check('a Korok in a pot', p.get(71) == {'puzzle': 'QuietlyPot', 'obj': 'Obj_KorokPot_A_01'}, p.get(71))
    check('a HideType the game does not name: nothing', 75 not in p, p.get(75))
    check('a Korok friend: the keeper gets the line, from the Korok itself to its friend',
          p.get(82) == {'puzzle': 'KorokCarry', 'link': [6300, 10, 0], 'from': [6000, 0, 0]}, p.get(82))
    check('a broken shelter: the shelter for its picture',
          p.get(91) == {'puzzle': 'RepairAbandonedBuilding', 'obj': 'FldObj_HyliaWoodRuinShelter_B_01'}, p.get(91))
    check('a statue to give a roof: the statue for its picture',
          p.get(93) == {'puzzle': 'JizoUnderTheRoof', 'obj': 'Obj_TravelersGuardianDeity_A_02'}, p.get(93))
    check('swirling leaves (no object): its kind only', p.get(95) == {'puzzle': 'LeafEffect'}, p.get(95))
    # The same actor met twice in the map files (its links listed twice): still one start.
    p2 = run(A, {**L, 2: [3, 3]})
    check('a start linked twice is still one start', p2.get(1) == p.get(1), p2.get(1))
    check('nothing else is given a puzzle', set(p) == {1, 11, 21, 31, 32, 41, 51, 53, 61, 63, 71, 82, 91, 93, 95}, sorted(p))

    # A dive: the Korok floats 4 m over a ring of pads kept in a merged group of the map's plants (placed from the
    # group's position).
    path = 'Banc/MainField/Merged/Mrg_X'
    group = [
        {'Gyaml': 'Obj_Plant_WaterLily_A_01', 'Translate': [10, 6, 0]},                         # under the Korok
        {'Gyaml': 'Obj_Plant_WaterLily_A_02', 'Translate': [13, 6, 0], 'Rotate': [0, 1.5707963, 0],
         'Scale': [2, 2, 2]},                                                                     # 3 m off, turned, larger
        {'Gyaml': 'Obj_Plant_WaterLily_A_01', 'Translate': [30, 6, 0]},                         # 20 m off: another pond
        {'Gyaml': 'Obj_Plant_WaterLily_A_01', 'Translate': [10, 9.5, 0]},                       # 0.5 m below: not the ring
        {'Gyaml': 'Obj_Plant_Weed_A', 'Translate': [11, 6, 0]},                                 # not a pad
    ]
    D = [(FLY, 101, (9000, 10, 0), {'HideType': 2}), ('MergedActorD100', 102, (8990, 0, 0), {'BancPath': path}),
         (FLY, 103, (9500, 10, 0), {'HideType': 2})]
    d = run(D, {}, {path: group})
    ring = d.get(101, {}).get('scene') or []
    check('a dive: its ring of pads (two of the five in the group)', [a for a, _ in ring] ==
          ['Obj_Plant_WaterLily_A_01', 'Obj_Plant_WaterLily_A_02'], ring)
    check('a pad under the Korok: at the ring\'s centre, unturned',
          len(ring) == 2 and close(ring[0][1], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]), ring[:1])
    check('a pad turned a quarter about y, twice the size, 3 m east',
          len(ring) == 2 and close(ring[1][1], [0, 0, 2, 3, 0, 2, 0, 0, -2, 0, 0, 0]), ring[1:])
    check('a dive with no pads near: its kind only', d.get(103) == {'puzzle': 'Diving'}, d.get(103))
    # The river dives float over seaweed (Obj_Plant_WaterSeaweed_A_01, 9 of them, 4 m below: the player's screenshot of
    # the one in Faron Grasslands).
    weed = [{'Gyaml': 'Obj_Plant_WaterSeaweed_A_01', 'Translate': [10 + dx, 6, dz]} for dx, dz in ((0, 3), (3, 0), (0, -3))]
    d = run([(FLY, 101, (9000, 10, 0), {'HideType': 2}), ('MergedActorD100', 102, (8990, 0, 0), {'BancPath': path})],
            {}, {path: weed})
    ring = d.get(101, {}).get('scene') or []
    check('a river dive: its ring of seaweed', [a for a, _ in ring] == ['Obj_Plant_WaterSeaweed_A_01'] * 3, ring)
    done()


if __name__ == '__main__':
    main()
