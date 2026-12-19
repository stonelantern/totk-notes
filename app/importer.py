"""Phase 1 importer: builds the map markers from the game's own files and writes cache/markers.json.

Each marker: {type, name, layer (sky|surface|depths), pos [x, y, z], done: <save test>} where the save test is one of
  {"bool": field}                 a Bool field of progress.sav is true
  {"enum": field, "is": value}    an Enum field holds the hash of a value
  {"flag": key}                   a Bool64bitKey (per-object flag) is set
  {"any": [test, ...]}            one of several
  {"all": [test, ...]}            every one of several (a travel test, Import.add_travel)
  {"never": true}                 nothing to do (Device Dispensers)
Fields are murmur3 hashes, as in the save. Needs gdl.pkl (GameDataList) and actors.pkl (actors.py).
"""
import json
import math
import os
import pickle
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import totkfmt as t
import levelsensor  # noqa: E402
import korokfx  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = t.DATA
SKY_Y = 950.0   # surface actors above this height are on sky islands
SKY_LOWEST, SURFACE_HIGHEST = 422.6, 993.5     # the sky's lowest ground and the surface's highest (the map's 360 height maps, measured 2026-11-17)


def map_layer(m, f, pos, romfs=None):
    """The map layer of a thing placed in map m's file f at pos (the markers' and the Compendium's places' rule, the
    one place it is written). The game's files keep the sky islands' things in their own folder (Sky/): those are on
    the sky, whatever their height (a low island at 423). Anything else on MainField at a height where both layers
    have ground (the sky's lowest, 422.6, to the surface's highest, 993.5: measured on the map's height maps, 2026-11-17) is on the
    layer whose ground under it is nearest (mapmarks.ground_layer): 6 Device Dispensers, placed by their own table
    with no file, stand on sky islands at 522 to 933 and were put on the surface by height alone (found 2026-11-24).
    romfs: the game's files, listed once by the caller (mapmarks.map_height)."""
    if m == 'MinusField':
        return 'depths'
    if f.startswith('Sky/'):
        return 'sky'
    if m == 'MainField' and SKY_LOWEST <= pos[1] <= SURFACE_HIGHEST:
        import mapmarks
        return mapmarks.ground_layer(pos, romfs)
    return 'sky' if pos[1] >= SKY_Y else 'surface'


def h(s):
    return t.murmur3_32(s)


# The game's names for a hidden Korok's HideType, in the order of their values: the enum game::korok::HiddenKorokHideType
# as its names stand in the game's code (main+0x36B2240 in 1.4.3, "LiftUpRock" to "MakeFire"). A Korok with no
# HideType is the first. Checked against what the map files place at each kind (docs/RESEARCH.md 'Korok puzzles'):
# TimeLimitRing's goals have a TimeLimit, AirlyJump's start is always above its goal, PullOutPlug sits in a bottle.
HIDE_TYPES = ('LiftUpRock', 'LeafEffect', 'Diving', 'TrackingFlower', 'TimeLimitRing', 'InvisibleKorok', 'MissingRock',
              'Offering', 'KorokTarget', 'QuietlyTarget', 'QuietlyPot', 'AirlyJump', 'JizoUnderTheRoof',
              'RepairAbandonedBuilding', 'EscapeFlower', 'SilhouettePazzle', 'SnowballOffering', 'KorokCatch', 'StickWall',
              'PetitKorokCatch', 'PullOutPlug', 'Compass', 'StealthStatue', 'CeilingClipper', 'ReturnPushRock', 'BelRings',
              'MakeFire')
# The object each kind is about (its picture in the Korok's tooltip, web/korok.js), the nearest within this many metres
# of the Korok: the farthest each kind's object stands from its Korok, measured over all 800 (2026-11-24: rocks to
# lift 2 m, flowers to follow 17, rocks of a pattern 10, plates 7, pinwheels 14, pots 6, the broken shelters 0.7 and the
# little statues 2.5), rounded up. The objects found by looking at what the map files place at every Korok of a kind
# (docs/RESEARCH.md 'Korok puzzles'). Races, glides and silhouettes take theirs from their links (korok_puzzles).
PUZZLE_OBJECTS = {
    'LiftUpRock': ({'Obj_LiftRockWhite_Korok_A_01', 'Obj_LiftRockGerudo_Korok_A_01', 'Obj_LiftRockEldin_Korok_A_01'}, 2),
    'TrackingFlower': ({'Obj_Plant_Korok_A_01'}, 18),
    'MissingRock': ({'Obj_DecorationLiftRockWhite_Korok_A_01', 'Obj_DecorationLiftRockGerudo_Korok_A_01',
                     'Obj_DecorationLiftRockEldin_Korok_A_01'}, 11),
    'Offering': ({'Obj_KorokPlate_A_01'}, 8),
    'KorokTarget': ({'FldObj_KorokPinwheel_A_01'}, 15),
    'QuietlyTarget': ({'FldObj_KorokTarget_A_01'}, 2),
    'QuietlyPot': ({'Obj_KorokPot_A_01'}, 7),
    'PetitKorokCatch': ({'FldObj_KorokCatchSeed_A_01'}, 5),
    'PullOutPlug': ({'FldObj_KorokBottle_A_02'}, 2),
    'ReturnPushRock': ({'FldObj_KorokStonePlace_A_01'}, 12),
    # (StickWall's platform on the wall, CeilingClipper's log, KorokCatch's stump and BelRings' bell)
    'StickWall': ({'FldObj_KorokGoalBlock_A_01'}, 12),
    'CeilingClipper': ({'FldObj_KorokTooreRoofTree_Bottom_A_01', 'SkyObj_KorokTooreRoofTree_Bottom_A_01'}, 5),
    'KorokCatch': ({'FldObj_KorokStartingBlock_A_01'}, 12),
    'BelRings': ({'TwnObj_Village_IchikaraBell_A_01', 'TwnObj_Village_HatenoBell_A_01', 'TwnObj_HyruleCastle_Bell_A_01'}, 12),
    # (the broken-down shelter the Korok sits in: each of the 8 is two models at one place and turn, the whole
    # shelter FldObj_[Snow]HyliaWoodRuinShelter_A_01 and one with a gap in its roof, B_01, C_01 or C_02, where the
    # loose plank goes (its _Anchor 3 to 4 m off): drawn, the first is the roof complete, the second the broken one the
    # player finds, so the second is the picture (2026-11-24, 1.8 m from the Korok at most); the little statue that
    # wants a roof)
    'RepairAbandonedBuilding': ({'FldObj_HyliaWoodRuinShelter_B_01', 'FldObj_HyliaWoodRuinShelter_C_01',
                                 'FldObj_HyliaWoodRuinShelter_C_02'}, 2),
    'JizoUnderTheRoof': ({'Obj_TravelersGuardianDeity_A_02'}, 3),
}
# Where a kind's object is not there, another the game places at some of its Koroks: one offering is set before a
# stone owl statue (East Necluda, 1847, -3342: no plate model near, the fruit by the statue 10 m from the Korok; the
# player, 2026-11-24: put a Mighty Banana on the plate in front of the statue).
PUZZLE_OBJECTS_ELSE = {
    'Offering': ({'FldObj_RuinStatueOwl_A_01'}, 11),
}
# A dive's picture is the ring the Korok floats over: 9 water lilies (Obj_Plant_WaterLily_A_01/02) or 15 lotus pads
# (Obj_Plant_Lotus_A_02/03) laid out the same way at every one of them, within 8.8 m across and 4 m below the Korok
# (24 of the 26; the nearest other pad 10.3 m off), kept in the map's merged groups of plants
# (Banc/MainField/Merged: each group's actors placed from the group's position, which is never turned or scaled).
# (the two dives in rivers, Faron Grasslands -105, 3439 and the Lanayru Great Spring 4188, 811, float over 9 seaweeds
# laid out the same way: the player's screenshot of one, 2026-11-24)
# Chests that are not there to be opened (the 6 in the game, all on the surface; checked in the game by the player,
# 2026-11-24): TBox_*_Opened stand open from the start (the three in Misko's Cave of Chests, opened by Priceen and
# Domidak in the quest, and one behind a Zonai shutter in a Popla Foothills cave), and TBox_*_CanNotOpen is the locked
# stand-in of the chest at the very same place, until Riju's Kara Kara Bazaar part of the quest (two in the bazaar).
NOT_CHESTS = ('_Opened', '_CanNotOpen')


def is_chest(gyaml):
    """Whether a map actor is a chest to open (a TBox_ that is not one of NOT_CHESTS)."""
    return gyaml.startswith('TBox_') and not gyaml.endswith(NOT_CHESTS)


def entrance_kind(name, loc_info):
    """The marker kind of a cave entrance's place: 'well', 'chasm' (the location table's category
    CaveEntranceSpecial: the game's map draws it with the cave icon's third pattern) or 'cave'."""
    if name.startswith('Well_'):
        return 'well'
    return 'chasm' if (loc_info.get(name) or {}).get('Category') == 'CaveEntranceSpecial' else 'cave'
DIVE_PADS = ('Obj_Plant_WaterLily_', 'Obj_Plant_Lotus_', 'Obj_Plant_WaterSeaweed_')
DIVE_RING = (9.5, 2.0, 6.0)          # within 9.5 m across, 2 to 6 m below the Korok
# (Swirling leaves and an invisible Korok have no object: their pictures are their sign effects' own textures
# (app/korokfx.py, the marker's 'fx'). A Korok to carry is drawn as itself (partmodel.korok_figure).
# docs/RESEARCH.md 'Korok puzzles'.)


class Import:
    def __init__(self):
        r = t.RomFS()
        self.gdl = pickle.load(open(os.path.join(t.WORK, 'gdl.pkl'), 'rb'))
        self.actors = pickle.load(open(os.path.join(t.WORK, 'actors.pkl'), 'rb'))
        self.links = pickle.load(open(os.path.join(t.WORK, 'links.pkl'), 'rb'))
        mals = t.sarc_files(r.read('Mals/USen.Product.142.sarc.zs'))
        self.loc = t.msbt(mals['LocationMsg/Location.msbt'])
        # The game's location table: each place's category (SpotSmallMountain, City, ShopGeneral, ...) and type, which
        # decide whether and how the map names it.
        self.loc_info = {row['__RowId'].split('/')[-1].split('.')[0]: row
                         for row in t.byml(r.read('RSDB/Location.Product.143.rstbl.byml.zs'))}
        # struct name hash -> {member hash: field hash}
        self.structs = {s['Hash']: {m['Hash']: m['Value'] for m in s['DefaultValue']} for s in self.gdl['Struct']}
        self.b64 = {e['Hash'] for e in self.gdl['Bool64bitKey']}
        # The Depths map's mask: how large a patch each lit lightroot reveals, by its CheckPoint number (Bootup.pack,
        # ModelSceneExtensionParam's MinusFieldMapMaskParam.ArrivalPointMaskParam: 152 entries, PlusMetaballScale 1.0
        # for most, 0.75 to 2.0 for 27 of them). See the Depths reveal in web/mapgl.js.
        boot = t.sarc_files(r.read('Pack/Bootup.Nin_NX_NVN.pack.zs'))
        try:
            mask = t.byml(boot['System/GameGraphics/ModelSceneExtensionParam/Default.game__gfx__ModelSceneExtensionParam.bgyml'])
            self.balls = [(round(e['PlusMetaballScale'], 3), round(e['MinusMetaballScale'], 3))
                          for e in mask['MinusFieldMapMaskParam']['ArrivalPointMaskParam']]
            # The table's extra points: a place (x, z), a Radius and the CheckPoint numbers of the lightroots it joins.
            self.depths = {'extend': [{'pos': [e['Position']['X'], e['Position']['Z']], 'radius': round(e['Radius'], 3),
                                       'links': [int(i) for i in e['LinkArrivalPointIndexList']]}
                                      for e in mask['MinusFieldMapMaskParam']['ExtendArrivalPointList']]}
        except (KeyError, TypeError):
            self.balls, self.depths = [], {'extend': []}
        # The level sensor's tables: what a chest's weapon becomes as the player gets stronger (app/levelsensor.py).
        try:
            self.sensor = levelsensor.read(boot, t.byml)
        except (KeyError, TypeError, ValueError) as e:
            print(f'level sensor not read: {e!r}')
            self.sensor = None
        self.sensor_used = set()                # (the series some chest holds a weapon of, by index)
        self.markers = []
        self.missing = {}
        self.romfs = r
        self.msg = {k: t.msbt(mals[k]) for k in ('ActorMsg/PouchContent.msbt', 'LayoutMsg/AppMap_00.msbt')}
        self.msg['StaticMsg/Tips.msbt'] = t.msbt(mals['StaticMsg/Tips.msbt']) if 'StaticMsg/Tips.msbt' in mals else {}
        self.pray = {}                          # (prays' answers, by actor)
        # (the cooking effects' words, for the dishes' names: a build without them names a dish by its kind)
        self.msg['StaticMsg/CookEffect.msbt'] = t.msbt(mals['StaticMsg/CookEffect.msbt']) \
            if 'StaticMsg/CookEffect.msbt' in mals else {}
        self.cures, self.icons = {}, None       # (cook_effect's and loot_items' look-ups, filled as they are asked)
        self.merged = {}                        # (merged_group's files, read once)
        # Every actor's name in the game's text (ActorMsg/*.msbt, <actor>_Name), the pouch's first: what a chest holds
        # is named from here (chest_loot).
        self.names = {}
        for k in sorted(mals, key=lambda k: k != 'ActorMsg/PouchContent.msbt'):
            if k.startswith('ActorMsg/') and k.endswith('.msbt'):
                for key, text in t.msbt(mals[k]).items():
                    if key.endswith('_Name') and str(text).strip():
                        self.names.setdefault(key[:-5], str(text).strip())
        # The pouch's table: what each item is, and for a bundle the item it holds and how many (BundleActor,
        # BundleActorNum: a pile of 5 Large Brightbloom Seeds, 10 arrows, 3 Rocket capsules).
        self.pouch = {row['__RowId']: row for row in t.byml(r.read('RSDB/PouchActorInfo.Product.143.rstbl.byml.zs'))}

    def member(self, struct, key):
        """Field hash of a struct member, by member name or by an actor hash (members keyed by its decimal)."""
        m = self.structs[h(struct)]
        mh = h(str(key)) if isinstance(key, int) else h(key)
        return m.get(mh)

    def visit_show(self, place):
        """{'show': field} for an icon the game's map shows once Link has been near its place (the place's
        IsVisitLocation, which the game sets as he comes near), or {} where the place has none."""
        fld = self.member('IsVisitLocation', place)
        return {'show': fld} if fld else {}

    def add(self, type_, name, layer, pos, done, state=None, extra=None):
        """state: how to read the marker's state from the save, for icons the game draws by state:
        {"enum": field} the index of the field's value among the enum's values (shrines: Hidden, Appear, Open,
        Enter, Clear), or {"count": [field, ...]} how many of those Bool fields are set (towers: open, activated)."""
        if done is None:
            self.missing[type_] = self.missing.get(type_, 0) + 1
            return
        m = {'type': type_, 'name': name, 'layer': layer, 'pos': [round(c, 2) for c in pos], 'done': done}
        if state:
            m['state'] = state
        if extra:
            m.update(extra)
        self.markers.append(m)

    def layer(self, m, f, pos):
        return map_layer(m, f, pos, self.romfs)

    def prays(self, actor):
        """Whether Link can pray at this actor, as the game decides it: its ActorParam (or the one it inherits,
        `$parent`) names an attention sender whose client list holds an Action of ActionType Pray
        (Attention/ClientParam/Statue_Pray, Statue_Pray_Large, StatueSuper). So found on 1.4.3 (2026-11-30): the 11
        Goddess Statues of the towns and stables (TwnObj_GoddesStatue_A_02), the three Springs' (A_10), the Forgotten
        Temple's (TwnObj_SuperGoddesStatue_A_01) and one on a sky island near Joku-u Shrine (A_04, which inherits
        A_02's), the Temple of Time's (A_01) and the Great Goddess Statue on Great Sky Island; not the six copies
        round the Temple of Time's (A_03), which have no sender. (Also the Horned Statue and seven unnamed statues,
        TwnObj_DemonStatue_*, FldObj_AmosStatue_A_02, which run() leaves out.)"""
        if actor in self.pray:
            return self.pray[actor]
        ok = False
        try:
            fs = t.sarc_files(self.romfs.read(f'Pack/Actor/{actor}.pack.zs'))

            def get(ref):
                # '?Component/X.bgyml' or 'Work/Component/X.gyml': the pack's Component/X.bgyml (anything else: none)
                if not isinstance(ref, str):
                    return None
                p = ref.lstrip('?')
                p = p[5:] if p.startswith('Work/') else p
                p = p[:-5] + '.bgyml' if p.endswith('.gyml') else p
                return t.byml(fs[p]) if p in fs else None

            param, sender = get(f'Actor/{actor}.engine__actor__ActorParam.bgyml'), None
            for _ in range(8):                  # (a chain of parents, never a loop)
                if not isinstance(param, dict):
                    break
                sender = (param.get('Components') or {}).get('AttentionSenderRef')
                if sender:
                    break
                param = get(param['$parent']) if param.get('$parent') else None
            clients = (get(sender) or {}).get('ClientList', ()) if sender else ()
            ok = any((get(c) or {}).get('ActionType') == 'Pray' and (get(c) or {}).get('AttentionType') == 'Action'
                     for c in clients)
        except (KeyError, OSError, ValueError, TypeError) as e:
            # (a build without the actor's pack, or one laid out otherwise: no statue, said why)
            print(f'{actor}: not read ({e!r})')
        self.pray[actor] = ok
        return ok

    def anchors(self):
        """World position, layer and name of each shrine (Dungeon000 ...), for the chests inside it: a shrine's
        interior is a map of its own (SmallDungeon), with its own coordinates."""
        out = {}
        for m, f, gy, ah, pos, dyn in self.actors:
            if m in ('MainField', 'MinusField') and dyn and gy == 'DgnObj_ZonauShrineEntrance_A_01':
                key = dyn['DungeonIndexStr']
                out[key] = (pos, self.layer(m, f, pos), self.loc.get(key, key))
        return out

    def merged_group(self, path):
        """The actors of one of the map's merged groups (Banc/MainField/Merged/...bcett.byml, read once)."""
        if path not in self.merged:
            try:
                self.merged[path] = t.byml(self.romfs.read(path + '.zs')).get('Actors', [])
            except Exception:      # (a group this build keeps otherwise: no ring from it, not a failed build)
                self.merged[path] = []
        return self.merged[path]

    def dive_ring(self, pos, groups):
        """The pads of the ring under a diving Korok at pos (DIVE_PADS, DIVE_RING), as [[actor, 12 floats]]: each one's
        rotation and scale (bfres.euler_matrix: the map files' Rotate, X then Y then Z) and its place from the point
        under the Korok at the pads' height; [] if there is none."""
        import bfres
        import numpy as np
        across, low, high = DIVE_RING
        pads = []
        for at, path in groups:
            if abs(at[0] - pos[0]) > 150 or abs(at[2] - pos[2]) > 150:
                continue
            for a in self.merged_group(path):
                if not str(a.get('Gyaml', '')).startswith(DIVE_PADS):
                    continue
                tr = a.get('Translate') or (0.0, 0.0, 0.0)
                w = [at[k] + tr[k] for k in range(3)]
                if math.hypot(w[0] - pos[0], w[2] - pos[2]) <= across and low <= pos[1] - w[1] <= high:
                    pads.append((a['Gyaml'], w, a.get('Rotate') or (0.0, 0.0, 0.0), a.get('Scale') or (1.0, 1.0, 1.0)))
        if not pads:
            return []
        y = sum(w[1] for _, w, _, _ in pads) / len(pads)
        ring = []
        for actor, w, rot, scale in sorted(pads, key=lambda p: (p[0], p[1])):
            m = bfres.euler_matrix(*rot[:3]) * np.asarray(scale[:3])[None, :]
            off = (w[0] - pos[0], w[1] - y, w[2] - pos[2])
            ring.append([actor, [round(float(v), 4) for r in range(3) for v in (*m[r], off[r])]])
        return ring

    def korok_puzzles(self):
        """What each Korok's puzzle is, the object it is about and, where the map files link its two ends, the other end:
        {actor hash: {'puzzle': kind, 'obj': actor name, 'link': [x, y, z], 'from': [x, y, z]}} for the hidden Koroks
        and the Korok friends' keepers (docs/RESEARCH.md 'Korok puzzles'). The kind is the game's own name for the
        Korok's HideType (HIDE_TYPES). 'obj' is the puzzle's object at that Korok (drawn in its tooltip from its model):
        the nearest of its kind's objects within the distance measured for it, or the object a link names. A line's two
        ends are only ever taken from links: a race's or a glide's start, a silhouette's block, a carried Korok's
        friend."""
        here = [(gy, ah, pos, dyn or {}) for m, f, gy, ah, pos, dyn in self.actors if m == 'MainField']
        where = {ah: pos for gy, ah, pos, dyn in here}
        kind = {ah: gy for gy, ah, pos, dyn in here}
        ht = lambda dyn: dyn.get('HideType', 0) if isinstance(dyn.get('HideType', 0), int) else -1   # noqa: E731
        koroks = [(ah, pos, HIDE_TYPES[ht(dyn)] if 0 <= ht(dyn) < len(HIDE_TYPES) else None)
                  for gy, ah, pos, dyn in here if gy in ('Npc_HiddenKorokFly', 'Npc_HiddenKorokGround')]
        d2 = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b))       # noqa: E731
        rnd = lambda p: [round(c, 1) for c in p]                         # noqa: E731

        def nearest(names, pos, radius):
            best = min(((d2(p, pos), gy) for gy, ah, p, dyn in here if gy in names), default=None)
            return best[1] if best and best[0] <= radius * radius else None

        # The hints that are effects (swirling leaves, an invisible Korok): their textures, for the tooltip.
        try:
            fx = korokfx.textures(self.romfs, t.byml) if getattr(self, 'romfs', None) else {}
        except Exception as e:      # (another build's effect file: no pictures for these two kinds, not no markers)
            print(f'korok effects not read: {e!r}')
            fx = {}
        out = {}
        for ah, pos, name in koroks:
            if not name:
                continue
            out[ah] = {'puzzle': name, **({'fx': fx[name]} if fx.get(name) else {})}
            for table in (PUZZLE_OBJECTS, PUZZLE_OBJECTS_ELSE):
                if name in table and 'obj' not in out[ah]:
                    obj = nearest(table[name][0], pos, table[name][1])
                    if obj:
                        out[ah]['obj'] = obj
        # Dives: the ring of pads, as it lies ('scene': [actor, its 3 x 4 matrix from the point below the Korok]).
        divers = [(ah, pos) for ah, pos, k in koroks if k == 'Diving']
        if divers:
            groups = [(pos, dyn['BancPath']) for gy, ah, pos, dyn in here
                      if gy.startswith('MergedActor') and isinstance(dyn.get('BancPath'), str)]
            for ah, pos in divers:
                ring = self.dive_ring(pos, groups)
                if ring:
                    out[ah]['scene'] = ring

        def pair(ends, ht, obj_of, reach=12):
            """ends: [(the position of the actor beside a Korok, {the hashes its link names})]. Each end is taken for
            the one Korok of kind ht within reach metres of it, when each is the only one within reach of the other,
            and its link names one actor: that actor is the line's other end ('link') and obj_of(it) the picture's."""
            mine = [(ah, pos) for ah, pos, k in koroks if k == ht]
            for end_pos, linked in ends:
                ks = [(ah, pos) for ah, pos in mine if d2(pos, end_pos) <= reach * reach]
                if len(ks) != 1 or sum(1 for p, _ in ends if d2(p, ks[0][1]) <= reach * reach) != 1 or len(linked) != 1:
                    continue
                other = next(iter(linked))
                out[ks[0][0]].update(link=rnd(where[other]), obj=obj_of(other))

        # Races and glides: the Korok appears at its goal, whose link names its start (a set: an actor met twice in the
        # map files must not make its one start look like two). Silhouettes: the block to fit links to its place
        # (_Anchor), beside the Korok; the line goes from the block.
        # (the picture: a race's start, the stump to touch; a glide's goal, the target to land on)
        for goal, ht, obj in (('FldObj_KorokGoal_A_01', 'TimeLimitRing', 'FldObj_KorokStartingBlock_A_01'),
                              ('FldObj_KorokGoalBlock_A_02', 'AirlyJump', 'FldObj_KorokGoalBlock_A_02')):
            pair([(pos, {d for d in self.links.get(ah, ()) if kind.get(d) == 'FldObj_KorokStartingBlock_A_01'})
                  for gy, ah, pos, dyn in here if gy == goal], ht, lambda other, obj=obj: obj)
        # (a silhouette's place is 3 m from its Korok for half of them, 18 m at most: within 20 m)
        ends = []
        for gy, ah, pos, dyn in here:
            if gy.startswith('HiddenKorok_SilhouettePazzle_') and not gy.endswith('_Anchor'):
                places = {d for d in self.links.get(ah, ()) if str(kind.get(d, '')).endswith('_Anchor')}
                if len(places) == 1:
                    ends.append((where[next(iter(places))], {ah}))
        pair(ends, 'SilhouettePazzle', lambda other: kind[other], reach=20)
        # Korok friends: the Korok to carry (KorokCarryPassenger_Pair) links to its keeper (the save's record, the
        # marker) and to its friend (KorokCarry_Destination). The line goes from the Korok itself ('from': the keeper
        # is 3 m from it for most, but 112 m for one) to its friend.
        for gy, ah, pos, dyn in here:
            if gy != 'KorokCarryPassenger_Pair':
                continue
            linked = self.links.get(ah, ())
            keep = list({d for d in linked if kind.get(d) == 'KorokCarryProgressKeeper'})
            dest = list({d for d in linked if kind.get(d) == 'KorokCarry_Destination'})
            if len(keep) == 1 and len(dest) == 1:
                out[keep[0]] = {'puzzle': 'KorokCarry', 'link': rnd(where[dest[0]]), 'from': rnd(pos)}
                # The picture: the Korok to carry itself, with its own skin, mask and backpack (its map entry's
                # looks), put together from the game's UMii parts (partmodel.korok_figure).
                fig = self.korok_figure(dyn)
                if fig:
                    out[keep[0]]['scene'] = fig
        return out

    def korok_figure(self, dyn):
        """The parts of a Korok friend's picture for its looks, or None (a look missing, or the models not read)."""
        import partmodel
        if getattr(self, 'korok_figure_error', None):
            return None             # (tried once: not again for each of the 100, a hang costing a minute each)
        try:
            return partmodel.korok_figure(self.romfs, dyn or {})
        except Exception as e:          # (no picture for it, not no markers)
            self.korok_figure_error = repr(e)
            print(f'korok figure: {e!r}', flush=True)
            return None

    def run(self):
        seen_loc = set()
        puzzles = self.korok_puzzles()
        loc_points, loc_areas = {}, {}
        anchors = self.anchors()
        # Where the Depths map's mask takes each lightroot to be: the place of its LocationArea (Location
        # 'CheckPointNNN'), not of the lightroot itself. For 116 of the 120 they are the same to the hundredth of a
        # unit, for 4 they are 0.26 to 0.87 units apart (found by comparing with the table the game hands its mask
        # shader, see web/mapgl.js).
        cp_area = {dyn['Location']: pos for m, f, gy, ah, pos, dyn in self.actors
                   if m == 'MinusField' and gy == 'LocationArea' and dyn
                   and str(dyn.get('Location', '')).startswith('CheckPoint')}
        statues = []                            # (the Goddess Statues' places so far: one marker a spot)
        # The cooking pots' name: the game's Tips title ("Cooking Pots", StaticMsg/Tips.msbt Material_06_Name) as one.
        tips = self.msg.get('StaticMsg/Tips.msbt', {})
        self.cook_name = re.sub(r's$', '', str(tips.get('Material_06_Name', '')).strip()) or 'Cooking Pot'
        for m, f, gy, ah, pos, dyn in self.actors:
            dyn = dyn or {}
            where = ''
            if m == 'LargeDungeon':
                # The temples' and the Castle's scenes of their own, which the game does not play: it plays their
                # copies placed in the world (MainField/LargeDungeon, MainField/Castle, MinusField/LargeDungeon), read
                # where they stand. The copy is the scene turned and moved; the scene's chests have hashes of their
                # own and hold nothing for 35 of 59 (docs/RESEARCH.md 'Dungeon maps'; dungeonmaps.py).
                continue
            if m == 'SmallDungeon':
                # Shrine interiors: only chests matter, placed at the shrine on the world map.
                key = f.split('_')[0]
                if not gy.startswith('TBox_') or key not in anchors:
                    continue
                pos, lay, where = anchors[key]
            else:
                lay = self.layer(m, f, pos)
            if gy == 'DgnObj_ZonauShrineEntrance_A_01':
                key = dyn['DungeonIndexStr']
                fld = self.member('DungeonState', key)
                # key: the shrine's map (Dungeon000 ...), which the game names as the map Link is on inside it.
                # show: its place's IsVisitLocation, which the game sets as Link comes near (17 m from Tsutsu-um,
                # 2026-11-17, while the shrine's own state stayed at Appear) and from which its map shows the shrine.
                self.add('shrine', self.loc.get(key, key), lay, pos,
                         fld and {'enum': fld, 'is': h('Clear')}, fld and {'enum': fld},
                         {'key': key, **self.visit_show(key)})
            elif gy == 'FldObj_MinusFieldCheckPoint_A_01':
                key = f'CheckPoint{int(dyn["CheckPointNo"]):03}' if str(dyn['CheckPointNo']).isdigit() \
                    else dyn['CheckPointNo']
                fld = self.member('ArrivalPointState', key)
                no = int(key[10:]) if key.startswith('CheckPoint') and key[10:].isdigit() else -1
                self.add('lightroot', self.loc.get(key, key), 'depths', pos,
                         fld and {'enum': fld, 'is': h('Open')}, fld and {'enum': fld},
                         # ball: [the scale of its patch while lit (Plus), of its dark patch while unlit (Minus)].
                         {'key': key, 'ball': list(self.balls[no]) if 0 <= no < len(self.balls) else [1.0, 1.0],
                          # mask: its place (x, z) for the map's mask.
                          'mask': [round(c, 2) for c in cp_area.get(key, pos)[::2]]})
            elif gy in ('Npc_HiddenKorokFly', 'Npc_HiddenKorokGround'):
                fld = self.member('IsAppearKorok', ah)
                self.add('korok', 'Korok', lay, pos, fld and {'bool': fld}, extra=puzzles.get(ah))
            elif gy == 'KorokCarryProgressKeeper':
                fld = self.member('KorokCarryProgress', ah)
                self.add('korok_carry', 'Korok friends', lay, pos, fld and {'enum': fld, 'is': h('Clear')},
                         extra=puzzles.get(ah))
            elif gy == 'Npc_CraftSignboard001':
                # Addison: the actor's per-object flag is set once its sign is done (unconfirmed in game).
                if ah in self.b64:
                    self.add('addison', 'Addison sign', lay, pos, {'flag': ah})
            elif gy == 'FldObj_Cannon_A_01':
                no = dyn.get('TowerNo', '')
                # show: its place's IsVisitLocation (TowerNN, set as Link comes near), as for the shrines.
                # Its name is its place's (LocationMsg: Tower15 "Rospro Pass Skyview Tower"); key: TowerNN, the name its
                # region's mask goes by (tilestore.py open_masks, the reveal in web/mapgl.js).
                self.add('tower', self.loc.get(no, f'Skyview Tower ({no})'), lay, pos, {'bool': h(f'IsActivateCannon.{no}')},
                         {'count': [h(f'IsOpenCannon.{no}'), h(f'IsActivateCannon.{no}')]}, {'key': no, **self.visit_show(no)})
            elif gy.startswith('Enemy_CaveMaster'):
                cave = dyn.get('LocationName', '')
                fld = self.member('IsGetCaveMasterMedal', cave)
                self.add('bubbul', f'Bubbul Frog · {self.loc.get(cave, cave)}', lay, pos, fld and {'bool': fld})
            elif is_chest(gy):
                tests = []
                fld = self.member('IsTreasureBoxOpen', ah)
                if fld:
                    tests.append({'bool': fld})
                if ah in self.b64:
                    tests.append({'flag': ah})
                if tests:
                    loot = self.chest_loot(dyn)
                    # items: the icons of what it holds (loot_items; web/input.js shows them beside the words)
                    items = self.loot_items(dyn) if loot else []
                    extra = {'loot': loot, **({'items': items} if items else {})} if loot else None
                    up = self.chest_upgrade(dyn, loot) if loot else None
                    if up:
                        extra['upgrade'] = up
                    self.add('chest', f'Treasure chest · {where}' if where else 'Treasure chest', lay, pos,
                             tests[0] if len(tests) == 1 else {'any': tests}, extra=extra)
            elif 'GoddesStatue' in gy and self.prays(gy):
                # A Goddess Statue: one Link can pray at (prays), named as the game names it (the Springs' and the
                # Forgotten Temple's "Goddess Statue", the "Temple of Time Statue", the "Great Goddess Statue"; the
                # towns' have no name of their own: "Goddess Statue"). The three Springs' are each placed twice at the
                # same spot (TwnObj_GoddesStatue_A_10 and its _Courage/_Power/_Wisdom one): one marker. Not this kind:
                # the other statues the game lets Link pray at (the Horned Statue and seven unnamed ones).
                if not any(math.dist(pos, p) < 5 for p in statues):
                    statues.append(pos)
                    self.add('statue', self.names.get(gy) or self.names.get('TwnObj_SuperGoddesStatue_A_01', 'Goddess Statue'),
                             lay, pos, {'never': True})
            elif gy.startswith('Item_CookSet'):
                # A cooking pot (lit or not, with its wood or a pan only: every Item_CookSet actor has the game's Cook
                # action), named as the game's Tips name them ("Cooking Pots").
                self.add('cookpot', self.cook_name, lay, pos, {'never': True},
                         extra={'detail': 'Lit' if 'OnFire' in gy else 'Not lit'})
            elif gy.startswith('Obj_TreeCherry_'):
                self.add('cherry', self.names.get('Obj_TreeCherry_A_01', 'Cherry-blossom tree'), lay, pos, {'never': True})
            elif gy == 'LocationArea':
                name = dyn.get('Location', '')
                fld = self.member('IsVisitLocationArea_CaveEntrance', ah)
                if fld:
                    # One per entrance; a cave with several entrances gets several markers. Wells are caves too.
                    # A chasm (the location table's category CaveEntranceSpecial: the 36 'DeepHole_' places) is one
                    # as well, with an icon of its own on the game's map (the cave icon's Pattern 2,
                    # MapIconCaveL_72x72; wells 0, caves 1, as the categories CaveEntranceWell and CaveEntranceNormal).
                    kind = entrance_kind(name, self.loc_info)
                    self.add(kind, self.loc.get(name, name), lay, pos, {'bool': fld})
                elif name.startswith('Well_') and (name, m) not in seen_loc:
                    seen_loc.add((name, m))
                    fld = self.member('IsVisitLocation', name)
                    self.add('well', self.loc.get(name, name), lay, pos, fld and {'bool': fld})
            elif gy == 'LocationMarker':
                name = dyn.get('Location', '')
                if name:
                    loc_points.setdefault((name, m), []).append((pos, lay, dyn))
            if gy == 'LocationArea' and m in ('MainField', 'MinusField'):
                name = dyn.get('Location', '')
                if name and (name, m) not in loc_areas:
                    loc_areas[(name, m)] = (pos, lay)
        self.add_places(loc_points, loc_areas, seen_loc)
        self.add_start_icons()
        self.add_dispensers()
        self.add_old_maps()
        self.add_geoglyphs()
        # Every place fast travel lands Link: the game's warp points (DgnObj_WarpPoint_*: 152 shrines, 15 towers, 120
        # lightroots, the temples' entrances, 302 in all on 1.4.3), where he stands after a travel, within a unit. The
        # page tells a fast travel from going into a shrine by them (web/main.js atTravelPoint); a temple's icon is on
        # the floor of its own (add_dungeons).
        self.warps = [[round(c, 1) for c in pos] for m, f, gy, ah, pos, dyn in self.actors
                      if m in ('MainField', 'MinusField') and 'WarpPoint' in gy]
        self.add_dungeons()
        self.add_travel()

    def add_travel(self):
        """Each icon the game's own map can fast travel to gets `travel`: the test, in the form of `done`, that says the
        game would take a travel there now (savestate.SaveState.travel_open; the card's Travel, livedata.travel_to).

        The icon also gets `dest`, the name the game's Travel is given for it (livedata.travel_to sends that name and
        no other).

        Which icons: those whose key names a destination of the game's Travel (StartPos_C + a shrine's key, StartPos_ +
        any other's, the names the map's travel handler builds, main+0x215b664) whose landing spot, in the game's
        start-position tables, stands on one of its placed warp points within TRAVEL_NEAR: the 152 shrines, 120
        lightroots, 15 Skyview Towers and five temple entrances on 1.4.3, each 0.21 units or less from its warp point
        (2026-12-07); and the three places in OWN_TRAVEL, which the handler sends by names of their own. Hyrule Castle
        has a destination but no warp point (306 units away), Tarrey Town's race likewise (436). The Spirit Temple's
        four depots and two warp points beside Forge Constructs have warp points but are no icon the map travels to
        (docs/RESEARCH.md "Travel on every icon the game's map travels to"). A shrine's place label has its key too:
        the icon takes it, and a place label only where no other icon has that key (the temples).

        The test is the one the game's map reads before it offers Travel on the icon (its guide, main+0x2155190, which
        shows "Travel" or nothing): every one needs the Purah Pad's travel (IsGet.Obj_Warp), then
          a Skyview Tower: activated (IsActivateCannon.<no>, its `done`);
          a shrine: its DungeonState Open, Enter or Clear, or its KeyCrystalDungeonState PointAndActiveWarp (a crystal
            shrine whose warp the crystal has woken while the shrine is still Hidden or Appear);
          a lightroot: its ArrivalPointState Open (its `done`);
          a temple: its EnableWarpFlag in the game's dungeon settings (OpenWarpPoint_LargeDungeonWater and the like,
            the field the map's data parser reads, main+0x207fb5c);
          an OWN_TRAVEL place: its own flags there.
        Medallions (the map's WarpMarker) are placed by the player, and the handler travels to them by a position
        from the save, not by a name: only their test is kept here, `medallion_travel` (docs/RESEARCH.md "Travel to a
        Travel Medallion")."""
        import dungeonmaps
        import fasttravel
        def member(struct, key):
            try:
                return self.member(struct, key)
            except KeyError:              # (another build's game data without that struct: no travel by it)
                return None

        pad = member('IsGet', 'Obj_Warp')
        if not pad:
            print('travel points not read: no IsGet.Obj_Warp in the game data', flush=True)
            return
        # A placed Travel Medallion (kind 23, WarpMarker): the guide sends it to the StartPoint branch, Travel with
        # IsGet.Obj_Warp alone (main+0x2157fe0); which medallions are placed is read live (mapmarks.medallion_spots).
        # Set before the start positions are read: a medallion's travel goes by its position, not by them.
        self.medallion_travel = {'all': [{'bool': pad}]}
        try:
            starts = fasttravel.starts(self.romfs)
        except (OSError, ValueError, KeyError) as e:
            print(f'travel points not read: {e!r}', flush=True)
            return
        try:
            rows = t.byml(self.romfs.read(dungeonmaps.SETTINGS)).get('SettingTable', [])
        except (OSError, ValueError, KeyError):
            rows = []
        flags = {}
        for row in rows:
            flag = str(row.get('EnableWarpFlag', ''))
            m = dungeonmaps.PLACE.search(flag)
            if m:
                flags[m.group(0)] = flag
        icons = {mk['key'] for mk in self.markers if mk.get('key') and mk['type'] != 'location'}
        warps = getattr(self, 'warps', [])
        for mk in self.markers:
            key = mk.get('key')
            if not key or (mk['type'] == 'location' and key in icons):
                continue
            own = OWN_TRAVEL.get(key) if mk['type'] == 'location' and mk.get('icon') else None
            names = (own[0],) if own else ('StartPos_C' + key, 'StartPos_' + key)
            name = next((n for n in names if n in starts), None)
            if not name or not any(math.dist(p, w) <= TRAVEL_NEAR for p in starts[name] for w in warps):
                continue
            if own:
                test = [{'bool': h(f)} for f in own[1]]
            elif mk['type'] == 'location' and key in flags:
                test = [{'bool': h(flags[key])}]
            elif mk['type'] == 'shrine':
                state = mk['done'].get('enum')
                crystal = member('KeyCrystalDungeonState', key)
                # (Open, Enter and Clear are three of the five states; the crystal's arm stands for "Hidden or Appear,
                # and the crystal's warp awake", the guide's branch for those two, since with any other state the
                # shrine already passes)
                test = [{'any': [{'enum': state, 'is': h(s)} for s in ('Open', 'Enter', 'Clear')]
                         + ([{'enum': crystal, 'is': h('PointAndActiveWarp')}] if crystal else [])}] if state else None
            elif mk['type'] in ('tower', 'lightroot'):
                test = [dict(mk['done'])]
            else:
                test = None   # (a temple whose own flag was not read: its done is its visit, earlier than its warp)
            if test is not None:          # (the Room's is empty: the Purah Pad's travel alone)
                mk['travel'] = {'all': [{'bool': pad}] + test}
                mk['dest'] = name

    def add_dungeons(self):
        """The game's maps of the temples and Hyrule Castle (dungeonmaps.py), and for each marker inside one of them its
        dungeon ('dungeon': the place, LargeDungeonFire) and floor ('floor': the map's FloorNumber, 0 the 1F), where its
        map shows it. Place names and labels stay on the world map only."""
        import dungeonmaps
        try:
            self.dungeons = dungeonmaps.build(self.romfs, t.byml, self.actors, self.loc)
        except (KeyError, OSError, ValueError, TypeError) as e:
            # (a game version without these files or of another layout: no dungeon maps, the markers as before)
            print(f'dungeon maps not read: {e!r}')
            self.dungeons = []
        # Each map's layer: its place's icon's on the world map (the Fire Temple's in the Depths, Water and Wind in
        # the sky); the floors' names as the game's map writes them (LayoutMsg/AppMap_00 Floor_B1F: "B1").
        layers = {m.get('key'): m['layer'] for m in self.markers if m['type'] == 'location'}
        words = self.msg['LayoutMsg/AppMap_00.msbt']
        for d in self.dungeons:
            d['layer'] = layers.get(d['key'], 'surface')
            for f in d['floors']:
                f['label'] = str(words.get(f'Floor_{f["label"]}', f['label']))
        for m in self.markers:
            if m['type'] in ('location', 'well'):
                continue
            where = dungeonmaps.locate(self.dungeons, m['pos'])
            if where:
                m['dungeon'], m['floor'] = where
        # A dungeon's own icon on the world map (its place: 'Water Temple Entrance', 'Hyrule Castle') is on its map too,
        # on one floor: seen in the game (2026-11-24, the player and a frame dump of the Water Temple's 1F), the
        # temple's icon at its place, on its entrance floor only. Its floor: the floor area it lies in (the Castle's
        # icon, 1F), else the floor of the dungeon's own warp point (each temple's lies on its 1F, where a travel there
        # lands; the temples' icons stand outside every floor area).
        for m in self.markers:
            d = next((d for d in self.dungeons if m['type'] == 'location' and m.get('key') == d['key']), None)
            if d is None:
                continue
            floor = next((s['n'] for s in d['floorAreas'] if dungeonmaps.inside(s, m['pos'])), None)
            if floor is None:
                own = [w for w in getattr(self, 'warps', []) if (dungeonmaps.locate([d], w) or (None,))[0] == d['key']]
                if own:
                    near = min(own, key=lambda w: sum((a - b) ** 2 for a, b in zip(w, m['pos'])))
                    floor = dungeonmaps.locate([d], near)[1]
            if floor is None:
                floor = (dungeonmaps.locate([d], m['pos']) or (None, d['default']))[1]
            m['dungeon'], m['floor'] = d['key'], floor

    def chest_loot(self, dyn):
        """What a chest holds, in the game's words ("Large Zonai Charge", "Arrow x10", "Soldier's Spear + Horriblin
        Horn"), from its Drop__DropActor (and the attachment fused to a weapon, Drop__DropActor_Attachment), or None
        where it names nothing or nothing the game's text names. A bundle is its item and count (the pouch table); a
        ready-made dish is named as the game names a cooked one: its effect's word (StaticMsg/CookEffect
        <Effect>_Name, "Energizing ") before its kind (Item_Cook_C_17: "Elixir"), the effect being its ingredients'
        (cook_effect)."""
        actor = dyn.get('Drop__DropActor')
        if not isinstance(actor, str) or not actor:
            return None
        actor, count = self.bundle_item(actor)
        name = self.names.get(actor)
        if name is None and actor.startswith('Item_Cook_'):
            name = self.names.get('_'.join(actor.split('_')[:4]))
            effect = self.cook_effect(actor)
            word = self.msg['StaticMsg/CookEffect.msbt'].get(f'{effect}_Name') if effect else None
            if name and word and str(word).strip():
                name = f'{str(word).strip()} {name}'
        if name is None and re.fullmatch(r'Obj_TreasureMap_\d+', actor):
            name = self.names.get('Obj_TreasureMap_00')      # (each Old Map: the game names only the first, "Old Map")
        if name is None:
            return None
        loot = f'{name} \u00d7{count}' if isinstance(count, int) and count > 1 else name
        att = dyn.get('Drop__DropActor_Attachment')
        if isinstance(att, str) and self.names.get(att):
            loot += f' + {self.names[att]}'
        return loot

    def chest_upgrade(self, dyn, loot):
        """For a chest holding a weapon of a level sensor series: {'group': the series' index, 'actor': the weapon,
        'rest': the words after the weapon's name (its fused attachment's, " + Horriblin Horn"), 'rest_items': the
        attachment's icon}; the server names what
        it holds for the save's weapon level from it (savestate.chest_loot, app/levelsensor.py). None for other chests."""
        actor = dyn.get('Drop__DropActor')
        if not self.sensor or not isinstance(actor, str):
            return None
        g = levelsensor.group_of(self.sensor, actor)
        name = self.names.get(actor)
        if g is None or not name or not loot.startswith(name):
            return None
        self.sensor_used.add(g)
        att = self.loot_items({'Drop__DropActor_Attachment': dyn.get('Drop__DropActor_Attachment')})
        return {'group': g, 'actor': actor, 'rest': loot[len(name):], **({'rest_items': att} if att else {})}

    def sensor_tables(self):
        """The level sensor's tables for markers.json: the points' (for the save's weapon level), and the weapon series
        some chest holds, each step [actor, threshold, plus, its name, its icon or None] (the others left empty, so
        the indexes stay the game's)."""
        if not self.sensor:
            return None
        if self.icons is None:
            self.loot_items({})
        groups = [[[a, thr, plus, self.names.get(a, a), a if a in self.icons else None] for a, thr, plus in g]
                  if i in self.sensor_used else [] for i, g in enumerate(self.sensor['groups'])]
        return {'rates': self.sensor['rates'], 'points': self.sensor['points'], 'groups': groups}

    def bundle_item(self, actor):
        """(the item, how many) of a pouch actor: a bundle's item and count (the pouch table's BundleActor and
        BundleActorNum), else (actor, 1)."""
        row = self.pouch.get(actor) or {}
        bundle = row.get('BundleActor')
        if isinstance(bundle, str) and bundle.startswith('Work/Actor/'):
            return bundle[len('Work/Actor/'):].split('.')[0], row.get('BundleActorNum') or 1
        return actor, 1

    def cook_effect(self, dish):
        """The effect of a ready-made dish (Item_Cook_C_17_Stamina_Lv2: 'StaminaRecover'), or None: the first of its
        ingredients (the pouch table's ReadyMadeCookRawMaterials) whose CureParam has an EffectType (each ingredient's
        pack, GameParameter/CureParam/<actor>). Checked on all 14 of the game's ready-made elixirs: each one's effect
        has an icon of that name (Item_Cook_C_17_<Effect>)."""
        for path in (self.pouch.get(dish) or {}).get('ReadyMadeCookRawMaterials') or ():
            if not isinstance(path, str) or not path.startswith('Work/Actor/'):
                continue
            actor = path[len('Work/Actor/'):].split('.')[0]
            if actor not in self.cures:
                self.cures[actor] = None
                try:
                    pack = t.sarc_files(self.romfs.read(f'Pack/Actor/{actor}.pack.zs'))
                except (KeyError, OSError):
                    pack = {}
                for k, v in pack.items():
                    if k.startswith('GameParameter/CureParam/'):
                        effect = t.byml(v).get('EffectType')
                        self.cures[actor] = effect if isinstance(effect, str) and effect != 'None' else None
            if self.cures[actor]:
                return self.cures[actor]
        return None

    def loot_items(self, dyn):
        """The actors whose item icons (UI/Tex/Icon/<actor>, exported by import_ui as icons/Item_<actor>.png) picture
        what a chest holds: its item (a bundle's item), then the attachment fused to a weapon; [] where none has an
        icon. Where the game has one icon for a set: a ready-made dish has its effect's (Item_Cook_C_17_<Effect>, as
        cooked ones do) or else its kind's, every Old Map the first map's (Obj_TreasureMap_00) and every Yiga Schematic the first
        schematic's (Obj_AutoBuilderDraftAssassin_00): the game's icons hold no other of them."""
        if self.icons is None:
            self.icons = {f[len('UI/Tex/Icon/'):-len('.bntx.zs')] for f in self.romfs.files
                          if f.startswith('UI/Tex/Icon/') and f.endswith('.bntx.zs')}
        out = []
        for actor in (dyn.get('Drop__DropActor'), dyn.get('Drop__DropActor_Attachment')):
            if not isinstance(actor, str) or not actor:
                continue
            item = self.bundle_item(actor)[0]
            tries = [item, actor]
            if item.startswith('Item_Cook_'):
                kind = '_'.join(item.split('_')[:4])
                if self.cook_effect(item):
                    tries.append(f'{kind}_{self.cook_effect(item)}')
                tries.append(kind)          # (a dish of no effect: its kind's, Item_Cook_C_16 for the Fairy Tonic)
            series = re.fullmatch(r'(Obj_TreasureMap|Obj_AutoBuilderDraftAssassin)_\d+', item)
            if series:
                tries.append(f'{series.group(1)}_00')
            icon = next((x for x in tries if x in self.icons), None)
            if icon:
                out.append(icon)
        return out

    def item_name(self, actor):
        return self.msg['ActorMsg/PouchContent.msbt'].get(f'{actor}_Name', actor)

    def add_dispensers(self):
        """Device Dispensers (the game's RecycleBox), each with the Zonai devices it gives, from
        Banc/<map>/RecycleBox/<map>.recyclebox.byml: {instance: {Contents: [capsule actor], Trans}}."""
        for m in ('MainField', 'MinusField'):
            data = t.byml(self.romfs.read(f'Banc/{m}/RecycleBox/{m}.recyclebox.byml.zs'))
            for key, e in data.items():
                pos = e['Trans']
                lay = 'depths' if m == 'MinusField' else self.layer(m, '', pos)
                # devices: the capsules' actor names, whose icons (UI/Tex/Icon/<actor>) the tooltip shows.
                extra = {'contents': [self.item_name(a) for a in e['Contents']], 'devices': list(e['Contents'])}
                seen = self.dispenser_seen_fields(key, e['Contents'])
                if seen:
                    extra['seen'] = seen
                # When the game's map shows it: once its RecycleBoxData record's IsVisit Bool is set, which the game
                # does as Link comes near (seen 2026-11-17: the one Bool that changed while the player walked up to a
                # dispenser until it appeared on the map). The map's own test (main+0x20FCC48) reads RecycleBoxData
                # (0xE1131D95), the dispenser's member, then IsVisit (0xA12707A2), and shows the icon only if it is
                # set; it looks at no tower or region.
                try:
                    extra['show'] = self.structs[self.structs[h('RecycleBoxData')][h(str(key))]][h('IsVisit')]
                except KeyError:        # a build without this record: shown always
                    pass
                self.add('dispenser', 'Device Dispenser', lay, pos, {'never': True}, extra=extra)

    def dispenser_seen_fields(self, key, contents):
        """The save's Int field behind each of a dispenser's items, which the game's map reads to show the item or a ?.
        Found in the game's code (the function that fills the map's RecycleBox content screen, main+0x2103218): the
        GameDataList struct RecycleBoxData has one member per dispenser (named by the decimal of its instance hash, as
        the byml has it), which is a struct whose member 0x9A3958E7 is a struct with one Int per item (named by the hash
        of the item's actor name, so an item two of the same dispenser's slots share counts once). The game shows an
        item when its Int is 1 or more (`cmp w8, #1; cset w2, lt` is its unknown flag) and a ? when it is 0: used by
        the player's Put in, not by being near. In the same order as `contents`."""
        try:
            dispenser = self.structs[h('RecycleBoxData')][h(str(key))]
            items = self.structs[self.structs[dispenser][0x9A3958E7]]
        except KeyError:        # a build without this dispenser's record: no `seen`, the items show by name
            return None
        return [items.get(h(a)) for a in contents]

    def add_old_maps(self):
        """Spots marked on old maps: the Depths chests their maps point to, from
        Banc/MinusField/TreasureMap/MinusField.treasuremap.byml ({armor piece: {InstanceID: the chest, Trans}});
        done once the chest is open."""
        data = t.byml(self.romfs.read('Banc/MinusField/TreasureMap/MinusField.treasuremap.byml.zs'))
        for armor, e in sorted(data.items()):
            ah = int(e['InstanceID'])
            tests = []
            fld = self.member('IsTreasureBoxOpen', ah)
            if fld:
                tests.append({'bool': fld})
            if ah in self.b64:
                tests.append({'flag': ah})
            self.add('oldmap', f'Spot Marked on an Old Map · {self.item_name(armor)}', 'depths', e['Trans'],
                     (tests[0] if len(tests) == 1 else {'any': tests}) if tests else None)

    def add_geoglyphs(self):
        """Each Dragon's Tear's geoglyph drawing on the map, as the game's map draws it (read from its layout and checked
        against the panes in the running game's memory): the tears part's P_Geoglyph_00, a 350 x 450 picture pane
        centred on the tear, whose texture (MapIconGeoglyphLarge_<n - 1>, 192 px) is projected from the pane's base at
        its own size (texgen PaneBaseOrthoProjection) through the material's texture SRT. The part's Pattern
        animation (frame n - 1) sets the texture and its SRT translate and rotation for each tear, its Zoom animation
        the SRT scale for the zoom levels where the drawing shows (1.08 nearer, 1.28 farthest), so the drawing is
        192 / scale layout pixels across, the tear at (0.5 + tx, 0.5 + ty) of it, turned by -rotate degrees about it.
        Stored as glyph {tex, a: tx, b: ty, rot: -rotate, scale: [nearer, farthest]}."""
        import layout
        files = t.sarc_files(self.romfs.read('UI/LayoutArchive/Common.Product.140.Nin_NX_NVN.blarc.zs'))

        def curves(anim):
            out = {}
            for e in layout.Animation(files[f'anim/PaMapIconDragonTears_00_{anim}.bflan']).entries:
                if e['name'] == 'P_Geoglyph_00' and e['kind'] == 'material':
                    for c in e['curves']:
                        if c['tag'] == 'FLTS':
                            out[c['target']] = c['keys']
            return out

        def at(keys, frame, default):
            # The value a stepped curve holds at a frame (its last key at or before it).
            v = default
            for k in keys or []:
                if k[0] <= frame + 1e-6:
                    v = k[1]
            return v
        pattern, zoom = curves('Pattern'), curves('Zoom')
        # FLTS targets: 0, 1 translate, 2 rotate, 3, 4 scale.
        scale = [round(at(zoom.get(3), f, 1.0), 3) for f in (2, 3)]
        for mk in self.markers:
            name = mk.get('key', '')
            if not re.fullmatch(r'DragonTears\d\d', name):
                continue
            f = int(name[-2:]) - 1
            if f > 10:
                continue            # the Pattern frames past the eleven drawings hide the pane
            mk['glyph'] = {'tex': f'MapIconGeoglyphLarge_{f:02}~s', 'a': round(at(pattern.get(0), f, 0.0), 4),
                           'b': round(at(pattern.get(1), f, 0.0), 4), 'rot': -round(at(pattern.get(2), f, 0.0), 3) or 0,
                           'scale': scale}

    def add_places(self, loc_points, loc_areas, seen):
        """Named places. A place has its main LocationMarker and sometimes extra ones placed for one zoom level of the
        map (IsPlacementForTargetZoomLevel): the main one names it, or else a zoom-level one (Mabe Village Ruins has
        only those). Cities and stables without a marker (Lookout Landing) are named at their area, and so are the
        places in OWN_ICONS, which have no marker at all (the game draws only their icon)."""
        by_hash = {t.murmur3_32(n): n for n in self.loc_info}
        # A place with only an area and an icon type in the location table is drawn by the game's map as that icon
        # (the Great Fairy Fountains, the Mini Stable by the Digdogg Suspension Bridge, the sand-seal rental shop,
        # South Mine: seen missing 2026-11-17, Link standing at that Mini Stable).
        names = set(loc_points) | {k for k in loc_areas
                                   if (self.loc_info.get(k[0], {}).get('Category') or '') in ('City', 'Stable')
                                   or self.loc_info.get(k[0], {}).get('OverrideIconType')
                                   or k[0] in OWN_ICONS}
        for name, m in sorted(names):
            if (name, m) in seen:
                continue
            points = loc_points.get((name, m), [])
            main = [p for p in points if not p[2].get('IsPlacementForTargetZoomLevel')]
            pos, lay = (main or points)[0][:2] if points else (self.own_warp(name, m) or loc_areas[(name, m)])
            fld = self.member('IsVisitLocation', name)
            kind = 'well' if name.startswith('Well_') else 'location'
            info = self.loc_info.get(name, {})
            extra = {'cat': info.get('Category') or 'Region', 'key': name}
            if info.get('Type'):
                extra['loctype'] = info['Type']
            # Places inside a city (its shops, its stable) are named only close up.
            parent = self.loc_info.get(by_hash.get(info.get('DependenceLocationHash')), {})
            if parent.get('Category') == 'City':
                extra['incity'] = True
            # Shown on the game's map as an icon of its own (the Crystal Refinery's battery), not as a name.
            if info.get('OverrideIconType'):
                extra['icon'] = info['OverrideIconType']
            # When the game's map shows that icon: once the flag the location table names holds (OverrideIconFlagHash, a
            # Bool or a BoolExp: the Crystal Refinery on the Great Sky Island once the Steward Construct is talked to,
            # IsAccessed_BatteryExchangeObj_FirstSkyIsland; each Forge Construct once activated), not once visited.
            if info.get('OverrideIconFlagHash') is not None:
                extra['show'] = info['OverrideIconFlagHash']
            # Places with an icon part of their own on the game's map, which the location table does not name: the
            # Room of Awakening (PaMapIconStartPoint), the tech labs (PaMapIconLabo) and the temples' entrances
            # (PaMapIconDungeonLarge, "<temple> Entrance" in its messages).
            if name in OWN_ICONS:
                extra['icon'] = OWN_ICONS[name]
            # Where the name sits at each zoom level of the map that has a marker of its own (the game's opening
            # zoom is Near: Mabe Village Ruins' Near marker matches the game's label to the pixel).
            zpos = {}
            for ppos, _, d in points:
                for level in ('Farthest', 'Far', 'Near', 'Nearest'):
                    if d.get(f'IsTargetZoomLevel{level}'):
                        zpos[level] = [round(ppos[0], 2), round(ppos[2], 2)]
            if zpos:
                extra['zpos'] = zpos
            # The map's own name for an icon it draws ("Wind Temple Entrance"), where it has one.
            label = self.msg['LayoutMsg/AppMap_00.msbt'].get(f'Name_{name}') or self.loc.get(name, name)
            done = fld and {'bool': fld}
            # A Great Fairy Fountain is done once open: once its Great Fairy has appeared, the flag her own placement
            # names (Npc_DressFairy_NN's AppearGmaeData, the game's spelling). Not by number: the fountain named
            # _DressFairy_01 holds Npc_DressFairy_01, whose flag is IsAppear_DressFairy_02, and _02 the reverse. The
            # map shows the four together (their show flags, set by one event) and each closed until open (markers.js).
            if info.get('OverrideIconType') == 'FairyFountain':
                flag = self.great_fairy(pos)
                if flag:
                    done = {'bool': h(flag)}
                else:
                    # (another build's fountains or fairies placed elsewhere: shown open once visited, as before)
                    print(f'  {name}: no Great Fairy within 50 units; open once visited', flush=True)
            self.add(kind, label, lay, pos, done, extra=extra)

    def own_warp(self, name, m):
        """Where the game's map puts the icon of a place in OWN_WARPS: its fast-travel point, the warp point standing
        on the start position named for it (within a unit), as (pos, layer); None if the files hold no such pair.

        The Room of Awakening has no LocationMarker, and its LocationArea is a box of half size 1000 over the whole
        Great Sky Island, whose middle lies 550 units north of the room (the app drew it there until 2026-12-02, seen
        off by the user). The game's code pairs the place with a warp position of its own (the names
        StartPoint_WakeupAltar and WarpPos_StartIsland_WakeupAltar, the latter in a table with HatenoLabo and its
        HatenoAncientCivilLabo_WarpPos), and its files put the room's travel point, DgnObj_WarpPoint_Zonau_A_02, where
        one of the two StartPos named StartPos_StartIsland_WakeupAltar stands: the room itself (docs/RESEARCH.md
        "The Room of Awakening's icon")."""
        start = OWN_WARPS.get(name)
        if not start:
            return None
        starts = [pos for mm, f, gy, ah, pos, dyn in self.actors
                  if mm == m and gy == 'StartPos' and (dyn or {}).get('PosName') == start]
        for mm, f, gy, ah, pos, dyn in self.actors:
            if mm == m and gy.startswith('DgnObj_WarpPoint') and any(math.dist(pos, s) < 1 for s in starts):
                return pos, self.layer(mm, f, pos)
        print(f'  {name}: no warp point on {start}; placed at its area', flush=True)
        return None

    def add_start_icons(self):
        """The icons of OWN_POINTS: places the game's map names with their LocationMarkers and also marks with an icon
        of their own at their travel point. The Great Abandoned Central Mine is the map's second StartPoint record
        (kind 15, index 1): the map's data reader puts it at the Trans of WarpPoint_BlueprintShrine in the start
        positions (main+0x96f654, as the Room's at WarpPos_StartIsland_WakeupAltar), and draws it only once
        OpenWarpPoint_BlueprintShrine is set (main+0x20fa8d0); the player saw the Room's icon there (2026-12-07). Its
        name stays where its markers put it, a place label of its own; the icon is a second marker with the same key,
        the one a card and Travel are for (add_travel)."""
        import fasttravel
        try:
            starts = fasttravel.starts(self.romfs)
        except (OSError, ValueError, KeyError) as e:
            print(f'own icons not placed: {e!r}', flush=True)
            return
        for name, (m, start, icon, flag) in OWN_POINTS.items():
            at = starts.get(start) or []
            warp = next(((pos, f) for mm, f, gy, ah, pos, dyn in self.actors
                         if mm == m and gy.startswith('DgnObj_WarpPoint') and any(math.dist(pos, s) < 1 for s in at)),
                        None)
            if not warp:
                print(f'  {name}: no warp point on {start}; no icon', flush=True)
                continue
            pos, f = warp
            fld = self.member('IsVisitLocation', name)
            info = self.loc_info.get(name, {})
            self.add('location', self.loc.get(name, name), self.layer(m, f, pos), pos, fld and {'bool': fld},
                     extra={'cat': info.get('Category') or 'Region', 'key': name, 'icon': icon, 'show': h(flag)})

    def great_fairy(self, pos):
        """The flag that says the Great Fairy of the fountain at pos has appeared (her AppearGmaeData), or None: the
        Npc_DressFairy placed nearest to the fountain's place, within 50 units (she stands 0 to 6 from it)."""
        best = None
        for m, f, gy, ah, apos, dyn in self.actors:
            if m != 'MainField' or not gy.startswith('Npc_DressFairy_') or not (dyn or {}).get('AppearGmaeData'):
                continue
            d = math.hypot(apos[0] - pos[0], apos[2] - pos[2])
            if d <= 50 and (best is None or d < best[0]):
                best = (d, dyn['AppearGmaeData'])
        return best and best[1]

    def write(self):
        # Each marker's region: the game's map area it lies in (app/areas.py), without the layer's " Sky" or
        # " Depths" (the counts are per layer).
        import areas
        ar = areas.Areas()
        for m in self.markers:
            name = ar.at(m['layer'], m['pos'][0], m['pos'][2])
            if name:
                m['region'] = re.sub(r' (Sky|Depths)$', '', name)
        os.makedirs(CACHE, exist_ok=True)
        path = os.path.join(CACHE, 'markers.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'format': 1, 'game': '1.4.3', 'markers': self.markers, 'depths': self.depths,
                       'medallion_travel': getattr(self, 'medallion_travel', None),
                       'dungeons': getattr(self, 'dungeons', []), 'levelsensor': self.sensor_tables(),
                       'warps': getattr(self, 'warps', [])},
                      f, ensure_ascii=False, separators=(',', ':'))
        try:
            self.write_schematics()
        except (KeyError, OSError, ValueError, TypeError) as e:
            # A game version without these files (task l): the Autobuild page then shows no schematics.
            print(f'schematics not read: {e!r}')
            with open(os.path.join(CACHE, 'schematics.json'), 'w', encoding='utf-8') as f:
                json.dump({'schematics': [], 'labels': {}}, f)
        return path

    def write_schematics(self):
        """cache/schematics.json, for the Autobuild page's Schematics: every schematic in the order the game's Autobuild
        menu lists them (Game/BluePrint/AutoBuilderDraftOrder), with its name and the save fields that say whether the
        player has it, has it as a favourite and has not looked at it yet; and the menu's own words.

        The fields were found with the menu open (2026-11-10): favouriting the Hot-Air Balloon changed one Bool in the
        running game and in the save, and the game data list has a struct with one member per schematic, named after
        it, each a struct of IsOwned, IsFavorite and IsNew; that Bool is Obj_AutoBuilderDraft_10's IsFavorite. On the
        player's save IsOwned held for exactly the ten schematics the menu lists and IsFavorite for its two starred
        ones. The struct has no known name, so it is found by its members' names."""
        r = t.RomFS()
        boot = t.sarc_files(r.read('Pack/Bootup.Nin_NX_NVN.pack.zs'))
        order = t.byml(boot['Game/BluePrint/AutoBuilderDraftOrder/Default.game__specialpower__AutoBuilderDraftOrder.bgyml'])
        actors = [p.split('/')[-1].split('.')[0] for p in order['Order']]
        mals = t.sarc_files(r.read('Mals/USen.Product.142.sarc.zs'))
        names = t.msbt(mals['ActorMsg/AutoBuilderDraft.msbt'])
        menu = t.msbt(mals['LayoutMsg/AutoBuilder_00.msbt'])
        want = {h(a): a for a in actors}
        table = next((members for members in self.structs.values() if want.keys() <= members.keys()), None)
        fields = {}
        for a in actors:
            sub = self.structs.get(table[h(a)], {}) if table else {}
            fields[a] = {k: sub.get(h(n)) for k, n in (('owned', 'IsOwned'), ('favourite', 'IsFavorite'), ('new', 'IsNew'))}
        out = {'schematics': [{'actor': a, 'name': names.get(f'{a}_Name', a), **fields[a]} for a in actors],
               # The menu's headers and its cards' labels ("Favorites: 1 / 8", "History: 1").
               'labels': {'favorites': menu.get('Header_Favorite', 'Favorites'),
                          'schematics': menu.get('Header_ReadyMadeDraft', 'Schematics'),
                          'history': menu.get('Header_Log', 'History'),
                          'favorite_no': menu.get('0000', 'Favorites:'), 'history_no': menu.get('0001', 'History:'),
                          'favorites_full': menu.get('Info_FavoriteFull', ''), 'new': menu.get('New', 'New')}}
        with open(os.path.join(CACHE, 'schematics.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        missing = [a for a in actors if not fields[a]['owned']]
        print(f'{len(actors)} schematics' + (f' ({len(missing)} without save fields)' if missing else ''))


# (The Akkala Ancient Tech Lab is not one: the map's code names only Hateno's lab, main+0x371F230, as its one Labo
# record, and its files give Akkala's an area and no marker, so the game's map shows nothing there; the app drew a lab
# icon for it until 2026-12-07.)
OWN_ICONS = {'StartPoint_WakeupAltar': 'StartPoint', 'HatenoLabo': 'Labo',
             'LargeDungeonWind': 'LargeDungeonWind', 'LargeDungeonFire': 'LargeDungeonFire',
             'LargeDungeonWater': 'LargeDungeonWater', 'LargeDungeonThunder': 'LargeDungeonThunder',
             'LargeDungeonSoul': 'LargeDungeonSoul'}
# Places named by their markers that the map also marks with an icon at their travel point (Import.add_start_icons):
# {place: (map, start-position name, icon, the flag that shows it)}.
OWN_POINTS = {'MinusField_BluePrintShrine': ('MinusField', 'WarpPoint_BlueprintShrine', 'StartPoint',
                                             'OpenWarpPoint_BlueprintShrine')}
# Places drawn at their own fast-travel point, found by the start position named for it (Import.own_warp).
OWN_WARPS = {'StartPoint_WakeupAltar': 'StartPos_StartIsland_WakeupAltar'}
# The places the game's map travels to by names of their own, not StartPos_ + the icon's key (Import.add_travel): its
# travel handler (main+0x215b664) sends kind 15 (StartPoint) by the record's index from the table main+0x371f220,
# WarpPos_StartIsland_WakeupAltar (the Room of Awakening) or WarpPoint_BlueprintShrine (the Great Abandoned Central
# Mine), and kind 16 (Labo) by the Trans and Rot the map's data reader took from HatenoAncientCivilLabo_WarpPos
# (main+0x96f780) in the very table main+0x1fd1700 looks names up in ([main+0x3961b10]+0xC8), so a travel by that name
# lands Link on the same spot facing the same way. With each, the flags the game reads besides IsGet.Obj_Warp before
# it offers Travel: the lab's guide reads UpgradeOfPurahPad1_WarpPoint_StartUp (main+0x21582c4), and the Central
# Mine's icon is on the map only once OpenWarpPoint_BlueprintShrine is set (main+0x20fa8d0).
OWN_TRAVEL = {'StartPoint_WakeupAltar': ('WarpPos_StartIsland_WakeupAltar', ()),
              'MinusField_BluePrintShrine': ('WarpPoint_BlueprintShrine', ('OpenWarpPoint_BlueprintShrine',)),
              'HatenoLabo': ('HatenoAncientCivilLabo_WarpPos', ('UpgradeOfPurahPad1_WarpPoint_StartUp',))}
# How near a travel destination's landing spot must be to a placed warp point for its icon to be a travel point
# (Import.add_travel): every one of the 292 on 1.4.3 is within 0.21 units, the nearest destination that is not one is
# 306 units off (Hyrule Castle).
TRAVEL_NEAR = 1.0
LAYERS = {'G': 'surface', 'S': 'sky', 'U': 'depths'}
TILE_RE = re.compile(r'UI/Map/MainField/([GSU])_(\d\d)-(\d\d)_(\d\d)(?:_([FT]+))?(?:_([AB]))?(?:_([AB]))?\.bntx\.zs$')


UI_ICONS = re.compile(r'^(LoadingGrid|MapIcon|MapPin|MapPlayer|MapCursor|MapTab|Nt_Map|Nt_AppMapNorth|CaveCheckMark|Kumo64|'
                      r'IconCheckMark|DungeonEntrance|DungeonClear|G_BeamS|Target_Circle144|ShortCutMainItem_CircleSh|'
                      # The side panel's own pieces (2026-11-14): the vitals' heart, rupee and clock, the swirl strip, the ripple
                      # pattern, the underline of the place names, the shield of the shield-surfing goal.
                      r'Nt_HeartNew_00|Nt_RupeeIconNew_00|Nt_ClockIcon_00|AppLine_00\^|DecoPatternRipplesL800|LocationDeco_01|IconShield_72x72|'
                      # The HUD stamina wheel's three rings and their glows (PaStaminaGauge_00: the Link card's wheel,
                      # web/stamina.js; the page loads every picture of a part it has), and the extra stamina wheels'
                      # ring and glow (PaExtraStaminaGauge_00).
                      r'Stamina(?:Glow)?_0[0-2]\^|StaminaiEx(?:Glow)?_00\^|'
                      r'MapStartPoint|Sd_MoveIconDLC|Ofx_Line|G_Beam|Ohtasan_Elec|Sd_MapWarpDLC|DLC_WarpMarkerMapVer|Beam_114|'
                      # The map pin's line under the cursor (PaAppMapPinBtn_00 GradationFire_00: its picture and noise).
                      r'nishikawa_Alpha_007|Abstract04_1|'
                      # The Autobuild menu's tab icons (PaAutoBuilderTabBtn_00's Pattern: star, schematic, history,
                      # each with its shadow) and its favourite badge (PaAutoBuilderPhotoBtn_00).
                      r'Nt_PauseIconL_06|Nt_StarIconSh_00|IconBluePrint|IconHistory|AutoBuilderFavoriteMark)')
# (Item_CookSet: the cooking pot's own item icon, which the map draws a pinned pot with: core.js TYPES.cookpot)
ITEM_ICONS = ('CaveMasterMedal', 'Obj_KorokNuts', 'Item_CookSet')
# The dragons' Hyrule Compendium pictures (the game has no map icon for them), as Dragon_<kind>.
DRAGON_ICONS = ('Light_001', 'Fire', 'Electric', 'Ice')
# Addison's signs have no map icon: the portrait of Hudson painted on the sign boards he holds up
# (TexToGo/Wood_CraftSignBoard_A_Alb, its top-left corner), as HudsonSign_00.
HUDSON_SIGN = ('TexToGo/Wood_CraftSignBoard_A_Alb.txtg', (0, 0, 162, 236))
FONTS = {'rodin-b.otf': 'scft/ninP_RodinNTLG-B_DH_003_subset.bfotf',
         'rodin-m.otf': 'scft/ninP_RodinNTLG-M_DH_003_subset.bfotf',
         # The map's place names (PaAppMapName_00: font NormalS, nintendo_NTLG-DB) and their Hylian line (Ancient).
         'ntlg-db.otf': 'scft/nintendo_NTLG-DB_DH_002.bfotf',
         'hylian.otf': 'scft/Nin-ZeldaBotW-Ancient.bfotf'}


def unpack_bfotf(data):
    """OpenType font from a .bfotf: an 8-byte header, then the font XORed with a 4-byte key. The key comes from the
    font's own first word, 'OTTO' for a CFF font or 00 01 00 00 for a TrueType one: the right guess is the one whose
    table directory then reads as table tags."""
    body = data[8:]
    for magic in (b'OTTO', bytes([0, 1, 0, 0]), b'true'):
        key = bytes(a ^ b for a, b in zip(body[:4], magic))
        head = bytes(b ^ key[i & 3] for i, b in enumerate(body[:12 + 16 * 4]))
        n = int.from_bytes(head[4:6], 'big')
        tags = [head[12 + 16 * i:16 + 16 * i] for i in range(min(n, 4))]
        if 0 < n < 64 and all(all(32 <= c < 127 for c in tag) for tag in tags):
            return bytes(b ^ key[i & 3] for i, b in enumerate(body))
    raise ValueError('not a bfotf font')


# The characters the app's fonts keep (font_chars): the Latin scripts, punctuation, and the symbol blocks the page's own
# text uses (· … → ▲ ▼ ◇ ✓ ✎ ➤ and the like), with every character of the game's English text added. The game's fonts
# also hold Japanese (7,750 to 9,170 glyphs each): unhinted whole, they took 24 s of the first start (Rodin B 7.7 s,
# Rodin M 7.0 s, NTLG 9.6 s, measured 2026-11-30) and 4.7 MB the page loads at every start; kept to these, a few seconds
# and about a tenth of the size. Any other character (a note typed in Japanese) is drawn by the next font of its
# stack in style.css (Segoe UI or Rodin, then the system's sans-serif).
FONT_RANGES = ((0x20, 0x24F), (0x2000, 0x206F), (0x20A0, 0x20CF), (0x2100, 0x23FF), (0x2460, 0x27BF))


def font_chars(r):
    """The code points the fonts keep: FONT_RANGES and every character of the game's English messages."""
    keep = {c for a, b in FONT_RANGES for c in range(a, b + 1)}
    for name, data in t.sarc_files(r.read('Mals/USen.Product.142.sarc.zs')).items():
        if name.endswith('.msbt'):
            for text in t.msbt(data).values():
                keep.update(ord(ch) for ch in str(text))
    return keep


def unhinted(data, keep=None):
    """The font without its hints (fontTools' subsetter, hinting off), keeping the glyphs of the code points in keep
    (font_chars; every glyph when None). The Rodin fonts' CFF hints
    put some letters a pixel off the line on Windows at the panel's sizes: at 13 px (and 19.5 device pixels, 150%)
    i and T sat 1 pixel above the baseline every other letter shares and F and T were 1 pixel taller than H and L,
    though in the outlines every one of them sits on 0 and reaches 780 (measured 2026-11-10). Without the hints the
    letters are drawn as designed. Unchanged if fontTools is missing."""
    try:
        import io
        from fontTools import subset
        from fontTools.ttLib import TTFont
    except ImportError:
        return data
    font = TTFont(io.BytesIO(data))
    opts = subset.Options()
    opts.hinting = False
    opts.glyph_names = True
    opts.notdef_outline = True
    opts.name_IDs, opts.name_languages, opts.layout_features = ['*'], ['*'], ['*']
    sub = subset.Subsetter(opts)
    if keep is None:
        sub.populate(glyphs=font.getGlyphOrder())
    else:
        sub.populate(unicodes=keep)
    sub.subset(font)
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def import_ui():
    """The map's UI pieces from the game: map icons (cache/icons/<texture name>.png, '^' written as '~'), two item
    icons and the Device Dispensers' device icons, the dragons' Compendium pictures, and the UI font (cache/fonts)."""
    import tiles
    r = t.RomFS()
    os.makedirs(os.path.join(CACHE, 'icons'), exist_ok=True)
    os.makedirs(os.path.join(CACHE, 'fonts'), exist_ok=True)
    n = 0
    bank = t.sarc_files(r.read('UI/LayoutArchive/Common.Product.140.Nin_NX_NVN.blarc.zs'))['timg/__Combined.bntx']
    sources = [(bank, name, tex) for name, *tex in tiles.bntx_textures(bank) if UI_ICONS.match(name)]
    # The Zonai device capsules the Device Dispensers give, with the game's own item icons (asked 2026-11-10: the
    # dispenser's tooltip shows them), as Item_<actor>.
    capsules = sorted({a for m in ('MainField', 'MinusField')
                       for e in t.byml(r.read(f'Banc/{m}/RecycleBox/{m}.recyclebox.byml.zs')).values()
                       for a in e['Contents']})
    # And what the chests hold (the markers' items, importer.loot_items: written by the step before this one).
    try:
        with open(os.path.join(CACHE, 'markers.json'), encoding='utf-8') as f:
            mk = json.load(f)
        held = {a for m in mk['markers'] for a in m.get('items', ())}
        # (and every weapon a chest's may become: the level sensor's series, levelsensor.py)
        held |= {e[4] for g in (mk.get('levelsensor') or {}).get('groups', ()) for e in g if e[4]}
        fx = {n for m in mk['markers'] for n, _ in m.get('fx', ())}
    except (OSError, ValueError, KeyError):
        held, fx = set(), set()
    # The Korok hints' effect textures (korokfx.py), as effects/<texture>.png.
    korokfx.export(r, fx, os.path.join(CACHE, 'effects'))
    for item in sorted(set(ITEM_ICONS) | set(capsules) | held):
        try:
            data = r.read(f'UI/Tex/Icon/{item}.bntx.zs')
            sources += [(data, f'Item_{item}', tex) for _, *tex in tiles.bntx_textures(data)]
        except Exception as e:      # (one icon the build cannot give: its picture missing, not the whole step)
            print(f'icon {item}: {e}')
    for kind in DRAGON_ICONS:
        data = r.read(f'UI/Tex/PictureBook/Enemy_Dragon_{kind}_Icon.bntx.zs')
        sources += [(data, f'Dragon_{kind.split("_")[0]}', tex) for _, *tex in tiles.bntx_textures(data)][:1]
    for data, name, (fmt, w, h, mip0, bhl, compsel) in sources:
        px = tiles.decode_texture(data, fmt, w, h, mip0, bhl)
        px = px and tiles.apply_compsel(px, compsel)
        if px is not None:
            tiles.write_png(os.path.join(CACHE, 'icons', name.replace('^', '~') + '.png'), w, h, px, alpha=True)
            n += 1
    n += import_hudson_sign(r)
    n += import_favorite_mark(r)
    fonts = t.sarc_files(r.read('Font/Font.Nin_NX_NVN.bfarc.zs'))
    keep = font_chars(r)
    for out, src in FONTS.items():
        with open(os.path.join(CACHE, 'fonts', out), 'wb') as f:
            # (the Hylian font: its own 102 glyphs, all kept)
            f.write(unhinted(unpack_bfotf(fonts[src]), None if out == 'hylian.otf' else keep))
    print(f'{n} icons, {len(FONTS)} fonts')


def import_favorite_mark(r):
    """The Autobuild menu's favourite badge as the game draws it (icons/AutoBuilderFavoriteMark.png): its texture is a
    white mask (a dark ribbon with a light star) that the card's P_FavoriteIcon_00 material colours, the game's UI
    shader giving black + texture x (white - black) (gl.js, from the ui2d shader): a purple ribbon, a cream star."""
    import layout as L
    import tiles
    fs = t.sarc_files(r.read('UI/LayoutArchive/Common.Product.140.Nin_NX_NVN.blarc.zs'))
    ly = L.Layout(fs['blyt/PaAutoBuilderPhotoBtn_00.bflyt'])
    mat = next((m for m in ly.materials if 'AutoBuilderFavoriteMark^w' in m['textures']), None)
    src = os.path.join(CACHE, 'icons', 'AutoBuilderFavoriteMark~w.png')
    if mat is None or not os.path.isfile(src):
        return 0
    import numpy as np
    import appicon
    # (the project's one PNG reader, which undoes every filter: an inline one here dropped the filter byte, right only
    # because tiles.write_png writes filter 0; same pixels on the real file, checked 2026-11-23)
    px = (appicon.read_png(src) * 255).round().astype(np.float32)
    h, w = px.shape[:2]
    black, white = np.array(mat['black'], np.float32), np.array(mat['white'], np.float32)
    out = black + px / 255 * (white - black)
    tiles.write_png(os.path.join(CACHE, 'icons', 'AutoBuilderFavoriteMark.png'), w, h,
                    np.clip(out + .5, 0, 255).astype(np.uint8).tobytes(), alpha=True)
    return 1


def import_hudson_sign(r):
    """Hudson's portrait from the sign boards' texture, cut to what it covers and centred on a square."""
    import dragonmodel
    import tiles
    path, (x0, y0, x1, y1) = HUDSON_SIGN
    dec = dragonmodel.decode_txtg(r.read(path), largest=4096)
    if not dec:
        return 0
    w, h, px = dec
    cov = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if px[(y * w + x) * 4 + 3] > 24]
    if not cov:
        return 0
    bx0, by0 = min(c[0] for c in cov), min(c[1] for c in cov)
    bx1, by1 = max(c[0] for c in cov) + 1, max(c[1] for c in cov) + 1
    side = max(bx1 - bx0, by1 - by0)
    ox, oy = (side - (bx1 - bx0)) // 2, (side - (by1 - by0)) // 2
    out = bytearray(side * side * 4)
    for y in range(by0, by1):
        row = px[(y * w + bx0) * 4:(y * w + bx1) * 4]
        o = ((y - by0 + oy) * side + ox) * 4
        out[o:o + len(row)] = row
    tiles.write_png(os.path.join(CACHE, 'icons', 'HudsonSign_00~w.png'), side, side, bytes(out), alpha=True)
    return 1


def main():
    if sys.argv[1:2] == ['tiles']:
        # The tiles themselves are decoded by the app on first use (app/tilestore.py); this reads the game's rules for
        # which variant of each it shows.
        import tilerules
        tilerules.main()
        return
    if sys.argv[1:] == ['ui']:
        import_ui()
        import iconparts
        iconparts.main(CACHE)
        return
    t0 = time.time()
    imp = Import()
    imp.run()
    path = imp.write()
    counts = {}
    for mk in imp.markers:
        counts[mk['type']] = counts.get(mk['type'], 0) + 1
    print(f'{len(imp.markers)} markers -> {os.path.relpath(path)} ({time.time() - t0:.0f}s)')
    for k, n in sorted(counts.items()):
        print(f'  {k:12} {n}')
    if imp.missing:
        print('  without a save field:', imp.missing)


if __name__ == '__main__':
    main()
