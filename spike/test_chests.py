"""Checks how the first run names what a chest holds (app/importer.py Import.chest_loot) on made-up names and pouch rows
laid out as the game's (ActorMsg <actor>_Name; RSDB PouchActorInfo's BundleActor and BundleActorNum): an item by its
name, a bundle as its item and count, a weapon with the attachment fused to it, a ready-made dish by its effect's word
and its kind (its ingredients' CureParam, StaticMsg/CookEffect), every Old Map as the game's one name, and nothing where
the game's text names nothing; and the item icons that picture it (Import.loot_items): the item's own, a bundle's
item's, an attachment's, a dish's effect's or kind's, and the one icon the game has for every Old Map and every Yiga
Schematic. Nothing is read from the game.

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
        # (a ready-made dish's ingredients, as the pouch table lists them: two with an effect, one with none, empties)
        'Item_Cook_C_17_Stamina_Lv2': {'ReadyMadeCookRawMaterials': [
            'Work/Actor/Item_Enemy_40.engine__actor__ActorParam.gyml', 'Work/Actor/Animal_Insect_H.engine__actor__ActorParam.gyml',
            'Work/Actor/Animal_Insect_H.engine__actor__ActorParam.gyml', '', '']},
        'Item_Cook_C_16_ReadyMade': {'ReadyMadeCookRawMaterials': ['Work/Actor/Item_Enemy_40.engine__actor__ActorParam.gyml']},
    }
    # (each ingredient's CureParam EffectType, as cook_effect reads it from its pack; None: none)
    imp.cures = {'Item_Enemy_40': None, 'Animal_Insect_H': 'StaminaRecover'}
    imp.msg = {'StaticMsg/CookEffect.msbt': {'StaminaRecover_Name': 'Energizing '}}
    imp.names['Item_Cook_C_16'] = 'Fairy Tonic'
    imp.icons = {'Item_Enemy_131', 'BombFruit', 'Weapon_Sword_112', 'Item_Enemy_168', 'Item_Cook_C_17_StaminaRecover',
                 'Item_Cook_C_16', 'Obj_TreasureMap_00', 'Obj_AutoBuilderDraftAssassin_00', 'PutRupee_Purple'}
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
    check("a ready-made dish: its effect's word and its kind", loot(Drop__DropActor='Item_Cook_C_17_Stamina_Lv2') == 'Energizing Elixir',
          loot(Drop__DropActor='Item_Cook_C_17_Stamina_Lv2'))
    check('a dish of no effect: its kind alone', loot(Drop__DropActor='Item_Cook_C_16_ReadyMade') == 'Fairy Tonic',
          loot(Drop__DropActor='Item_Cook_C_16_ReadyMade'))
    check('any Old Map: the game\'s one name', loot(Drop__DropActor='Obj_TreasureMap_14') == 'Old Map', loot(Drop__DropActor='Obj_TreasureMap_14'))
    check('something the game\'s text does not name: nothing (no inner names shown)', loot(Drop__DropActor='Obj_Mystery_01') is None)
    check('a chest that names nothing: nothing', loot() is None and loot(Drop__DropActor='') is None)

    items = lambda **dyn: imp.loot_items(dyn)       # noqa: E731
    check("icon: an item's own", items(Drop__DropActor='Item_Enemy_131') == ['Item_Enemy_131'])
    check("icon: a bundle's item", items(Drop__DropActor='BombFruit_Bundle_B') == ['BombFruit'], items(Drop__DropActor='BombFruit_Bundle_B'))
    got = items(Drop__DropActor='Weapon_Sword_112', Drop__DropActor_Attachment='Item_Enemy_168')
    check('icons: a weapon, then its attachment', got == ['Weapon_Sword_112', 'Item_Enemy_168'], got)
    got = items(Drop__DropActor='Item_Cook_C_17_Stamina_Lv2')
    check("icon: a ready-made elixir, its effect's", got == ['Item_Cook_C_17_StaminaRecover'], got)
    check("icon: a dish of no effect, its kind's", items(Drop__DropActor='Item_Cook_C_16_ReadyMade') == ['Item_Cook_C_16'])
    check("icon: any Old Map, the first map's", items(Drop__DropActor='Obj_TreasureMap_14') == ['Obj_TreasureMap_00'])
    check("icon: any Yiga Schematic, the first one's",
          items(Drop__DropActor='Obj_AutoBuilderDraftAssassin_22') == ['Obj_AutoBuilderDraftAssassin_00'])
    check('icon: none where the game has none', items(Drop__DropActor='Obj_Mystery_01') == [] and items() == [])
    # Chests not there to be opened are not chests (the 6 the player looked at, 2026-11-24): already open from the start,
    # and the locked stand-in at the same place as a real chest.
    check('a chest to open', importer.is_chest('TBox_Field_Stone') and importer.is_chest('TBox_Dungeon_Iron'))
    check('an open prop chest is not one', not importer.is_chest('TBox_Field_Iron_Opened')
          and not importer.is_chest('TBox_Field_Iron_Zonau_Opened'))
    check('a locked stand-in is not one', not importer.is_chest('TBox_Field_Stone_CanNotOpen'))
    check('not a chest at all', not importer.is_chest('Obj_TreasureMap_00'))
    # Cave entrances by the location table's category: a chasm is CaveEntranceSpecial (its own icon on the game's map).
    info = {'DeepHole_X': {'Category': 'CaveEntranceSpecial'}, 'Cave_X': {'Category': 'CaveEntranceNormal'}}
    check('a chasm by its category', importer.entrance_kind('DeepHole_X', info) == 'chasm')
    check('a cave', importer.entrance_kind('Cave_X', info) == 'cave' and importer.entrance_kind('Unlisted', info) == 'cave')
    check('a well by its name', importer.entrance_kind('Well_Y', info) == 'well')
    done()


if __name__ == '__main__':
    main()
