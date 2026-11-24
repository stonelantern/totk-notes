"""Checks how the first run names what a chest holds (app/importer.py Import.chest_loot) on made-up names and pouch rows
laid out as the game's (ActorMsg <actor>_Name; RSDB PouchActorInfo's BundleActor and BundleActorNum): an item by its
name, a bundle as its item and count, a weapon with the attachment fused to it, a ready-made dish by its kind, every
Old Map as the game's one name, and nothing where the game's text names nothing. Nothing is read from the game.

  test_chests.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done  # noqa: E402
import importer  # noqa: E402


def main():
    imp = importer.Import.__new__(importer.Import)         # (no game: only what chest_loot reads)
    imp.names = {'Item_Enemy_131': 'Large Zonai Charge', 'BombFruit': 'Bomb Flower', 'SpObj_Rocket_Capsule_A_01': 'Rocket',
                 'NormalArrow': 'Arrow', 'Weapon_Sword_112': "Soldier's Broadsword", 'Item_Enemy_168': 'Horriblin Horn',
                 'Item_Cook_C_17': 'Elixir', 'Obj_TreasureMap_00': 'Old Map', 'PutRupee_Purple': 'Purple Rupee'}
    imp.pouch = {
        'BombFruit_Bundle_B': {'BundleActor': 'Work/Actor/BombFruit.engine__actor__ActorParam.gyml', 'BundleActorNum': 5},
        'SpObj_Rocket_Capsule_A_01_Bundle_A': {'BundleActor': 'Work/Actor/SpObj_Rocket_Capsule_A_01.engine__actor__ActorParam.gyml',
                                               'BundleActorNum': 3},
        'Obj_ArrowBundle_A_01': {'BundleActor': 'Work/Actor/NormalArrow.engine__actor__ActorParam.gyml', 'BundleActorNum': 1},
        'PutRupee_Purple': {'BundleActorNum': 1},
    }
    loot = lambda **dyn: imp.chest_loot(dyn)       # noqa: E731
    check('an item: its name', loot(Drop__DropActor='Item_Enemy_131') == 'Large Zonai Charge', loot(Drop__DropActor='Item_Enemy_131'))
    check('a bundle: its item and how many', loot(Drop__DropActor='BombFruit_Bundle_B') == 'Bomb Flower ×5',
          loot(Drop__DropActor='BombFruit_Bundle_B'))
    check('a bundle of capsules: the device', loot(Drop__DropActor='SpObj_Rocket_Capsule_A_01_Bundle_A') == 'Rocket ×3',
          loot(Drop__DropActor='SpObj_Rocket_Capsule_A_01_Bundle_A'))
    check('a bundle of one: no count', loot(Drop__DropActor='Obj_ArrowBundle_A_01') == 'Arrow', loot(Drop__DropActor='Obj_ArrowBundle_A_01'))
    check('a rupee: its name', loot(Drop__DropActor='PutRupee_Purple') == 'Purple Rupee', loot(Drop__DropActor='PutRupee_Purple'))
    got = loot(Drop__DropActor='Weapon_Sword_112', Drop__DropActor_Attachment='Item_Enemy_168')
    check('a weapon with its attachment', got == "Soldier's Broadsword + Horriblin Horn", got)
    got = loot(Drop__DropActor='Weapon_Sword_112', Drop__DropActor_Attachment='Unnamed_Thing')
    check('an attachment the game does not name is left out', got == "Soldier's Broadsword", got)
    check('a ready-made dish: its kind', loot(Drop__DropActor='Item_Cook_C_17_Stamina_Lv2') == 'Elixir',
          loot(Drop__DropActor='Item_Cook_C_17_Stamina_Lv2'))
    check('any Old Map: the game\'s one name', loot(Drop__DropActor='Obj_TreasureMap_14') == 'Old Map', loot(Drop__DropActor='Obj_TreasureMap_14'))
    check('something the game\'s text does not name: nothing (no inner names shown)', loot(Drop__DropActor='Obj_Mystery_01') is None)
    check('a chest that names nothing: nothing', loot() is None and loot(Drop__DropActor='') is None)
    done()


if __name__ == '__main__':
    main()
