"""Checks how the first run gives each Korok its puzzle and its line (app/importer.py Import.korok_puzzles) on made-up
map actors: a kind only where the objects at that Korok prove it, a line only where links give both ends, and no
line where the pairing of a Korok with its goal is not one to one. Nothing is read from the game.

  test_korok.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done  # noqa: E402
import importer  # noqa: E402

FLY, GROUND = 'Npc_HiddenKorokFly', 'Npc_HiddenKorokGround'


def run(actors, links):
    imp = importer.Import.__new__(importer.Import)        # (no game: only what korok_puzzles reads)
    imp.actors = [('MainField', 'x.bcett.byml.zs', gy, ah, pos, dyn) for gy, ah, pos, dyn in actors]
    imp.links = links
    return imp.korok_puzzles()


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
        # a circle of stones, and the same kind of Korok with none near it
        (GROUND, 61, (4000, 0, 0), {'HideType': 15}), ('FldObj_KorokStone_A_01', 62, (4003, 0, 0), {}),
        (GROUND, 63, (4500, 0, 0), {'HideType': 15}),
        # a kind the objects do not prove (a pot): no words
        (GROUND, 71, (5000, 0, 0), {'HideType': 10}), ('Obj_KorokPot_A_01', 72, (5000, 0, 0), {}),
        # a Korok friend: the one to carry links to its keeper (the marker) and to its friend
        ('KorokCarryPassenger_Pair', 81, (6000, 0, 0), {}), ('KorokCarryProgressKeeper', 82, (6002, 0, 0), {}),
        ('KorokCarry_Destination', 83, (6300, 10, 0), {}),
    ]
    L = {2: [3], 12: [13], 22: [24], 23: [24], 33: [34], 42: [43], 81: [82, 83]}
    p = run(A, L)
    check('a race: its kind, and its line to the start its goal links', p.get(1) == {'puzzle': 'race', 'link': [0, 20, 50]}, p.get(1))
    check('a glide: its kind, and its line to its start', p.get(11) == {'puzzle': 'glide', 'link': [500, 30, 40]}, p.get(11))
    check('two goals in reach of one Korok: nothing', 21 not in p, p.get(21))
    check('one goal in reach of two Koroks: nothing for either', 31 not in p and 32 not in p, (p.get(31), p.get(32)))
    check('a goal linked to something that is no start: nothing', 41 not in p, p.get(41))
    check('a Korok under a rock', p.get(51) == {'puzzle': 'rock'}, p.get(51))
    check('a rock 10 m away is not its rock', 53 not in p, p.get(53))
    check('a circle of stones', p.get(61) == {'puzzle': 'stones'}, p.get(61))
    check('the same kind with no stones near: nothing', 63 not in p, p.get(63))
    check('a puzzle its objects do not explain gets no words', 71 not in p, p.get(71))
    check('a Korok friend: the keeper gets the line, from the Korok itself to its friend',
          p.get(82) == {'puzzle': 'carry', 'link': [6300, 10, 0], 'from': [6000, 0, 0]}, p.get(82))
    # The same actor met twice in the map files (its links listed twice): still one start.
    p2 = run(A, {**L, 2: [3, 3]})
    check('a start linked twice is still one start', p2.get(1) == {'puzzle': 'race', 'link': [0, 20, 50]}, p2.get(1))
    check('nothing else is given a puzzle', set(p) == {1, 11, 51, 61, 82}, sorted(p))
    done()


if __name__ == '__main__':
    main()
