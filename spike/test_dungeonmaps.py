"""Checks app/dungeonmaps.py (the temples' and Hyrule Castle's own maps) on made-up data: how an area's Translate and
Scale make its shape, the copy's turn and shift worked out from the actors it shares with its scene, a world point's
pixel on a map, which dungeon and floor a point is on, and build() on a made-up game (its table's rows, a missing
MapImageScale, a dungeon without a map, the place named by the warp flag). The importer's own part (add_dungeons) is
checked on a made-up importer, and, where the app's data has been built here, that no chest of the dungeons' unplayed
scenes is left in it. Expected values come from the rules (docs/RESEARCH.md 'Dungeon maps'), not from the module.

  test_dungeonmaps.py     runs every check; exit code 1 if one fails
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

from testkit import check, done, patched  # noqa: E402
import dungeonmaps as dm  # noqa: E402

# ---- an area: Translate the middle of its bottom, Scale its half size
box = dm.shape({'Translate': (10.0, 100.0, -5.0), 'Scale': (4.0, 3.0, 2.0)})
check('a box reaches from its Translate up twice its Scale', dm.inside(box, (10, 100.5, -5)) and dm.inside(box, (10, 105.9, -5))
      and not dm.inside(box, (10, 99.5, -5)) and not dm.inside(box, (10, 106.5, -5)))
check('a box reaches its Scale to each side', dm.inside(box, (13.9, 101, -5)) and not dm.inside(box, (14.1, 101, -5))
      and dm.inside(box, (10, 101, -6.9)) and not dm.inside(box, (10, 101, -7.1)))
# Turned 90 degrees about the vertical: its x size lies along the world's z.
turned = dm.shape({'Translate': (0.0, 0.0, 0.0), 'Scale': (10.0, 1.0, 2.0), 'Rotate': (0.0, math.pi / 2, 0.0)})
check('a turned box: its sizes turn with it', dm.inside(turned, (0, 1, 9)) and not dm.inside(turned, (9, 1, 0)))
cyl = dm.shape({'Translate': (0.0, 0.0, 0.0), 'Scale': (5.0, 1.0, 5.0), 'Dynamic': {'RigidBodyShapeType': 3}})
check('a cylinder: round, its radius the x half size', dm.inside(cyl, (3.5, 1, 3.5)) and not dm.inside(cyl, (4, 1, 4))
      and dm.inside(cyl, (4.9, 1, 0)))
check('distance: 0 inside, the gap outside', dm.distance(box, (10, 101, -5)) == 0 and abs(dm.distance(box, (16, 101, -5)) - 2) < 1e-9)

# ---- the copy's turn and shift
ANGLE, OFF = math.radians(160), (3382.432, 1827.395, -732.192)


def world_of(p):
    # The map files turn an actor by its Rotate Y: x' = x cos + z sin, z' = -x sin + z cos.
    c, s = math.cos(ANGLE), math.sin(ANGLE)
    return (OFF[0] + c * p[0] + s * p[2], OFF[1] + p[1], OFF[2] - s * p[0] + c * p[2])


scene = [{'Gyaml': f'DgnObj_{i}', 'Translate': (i * 7.0 - 50, i * 0.5, (i * 13) % 40 - 20.0), 'Scale': (1.0, 1.0, 1.0)}
         for i in range(20)]
copy = [{'Gyaml': a['Gyaml'], 'Translate': world_of(a['Translate']), 'Scale': a['Scale']} for a in scene]
copy[3] = dict(copy[3], Translate=(copy[3]['Translate'][0] + 8, copy[3]['Translate'][1], copy[3]['Translate'][2]))  # moved
scene += [{'Gyaml': 'TBox_Twice', 'Translate': (1.0, 0.0, 1.0)}, {'Gyaml': 'TBox_Twice', 'Translate': (2.0, 0.0, 2.0)}]
copy += [{'Gyaml': 'TBox_Twice', 'Translate': (900.0, 0.0, 900.0)}]          # (not alone of its kind: no pair)
fit = dm.placement(scene, copy)
check('placement: the turn', abs(fit['turn'][0] - math.cos(ANGLE)) < 1e-6 and abs(fit['turn'][1] - math.sin(ANGLE)) < 1e-6, fit)
check('placement: the shift (the scene origin in the world)', all(abs(fit['origin'][i] - OFF[i]) < 1e-3 for i in range(3)), fit)
check('placement: an actor moved in the copy is left out', fit['pairs'] == 19 and fit['of'] == 20, fit)
check('placement: too few pairs give none', dm.placement(scene[:2], copy[:2]) is None)

# ---- a world point's pixel: 1500 + 6 x MapImageScale x its place in the scene
d = {'turn': fit['turn'], 'origin': fit['origin'], 'k': 3 * 2 * 1.4, 'size': 3000}
px = dm.to_texture(d, world_of((10.0, 5.0, -20.0)))
check('to_texture: the scene point (10, -20) at 1500 + 8.4 x (10, -20)',
      abs(px[0] - (1500 + 84)) < 0.01 and abs(px[1] - (1500 - 168)) < 0.01, px)
check('px_per_unit: the main map\'s 3 a unit, times 2, times the scale', dm.px_per_unit(1.6) == 3 * 2 * 1.6)

# ---- which dungeon and floor
place = dm.shape({'Translate': (0.0, 0.0, 0.0), 'Scale': (100.0, 50.0, 100.0)})
f1 = dict(dm.shape({'Translate': (0.0, 0.0, 0.0), 'Scale': (50.0, 10.0, 50.0)}), n=0, loc='X_1F')
f2 = dict(dm.shape({'Translate': (0.0, 15.0, 0.0), 'Scale': (50.0, 10.0, 50.0)}), n=1, loc='X_2F')
dg = [{'key': 'LargeDungeonX', 'areas': [place], 'floorAreas': [f1, f2], 'default': 0}]
check('locate: the floor area it is in', dm.locate(dg, (0, 5, 0)) == ('LargeDungeonX', 0))
check('locate: of two that overlap, the one whose bottom is higher', dm.locate(dg, (0, 17, 0)) == ('LargeDungeonX', 1))
check('locate: inside the dungeon, in no floor area: the nearest', dm.locate(dg, (70, 2, 0)) == ('LargeDungeonX', 0))
check('locate: outside the dungeon: none', dm.locate(dg, (500, 2, 0)) is None)


# ---- build() on a made-up game
class Romfs:
    def __init__(self, files):
        self.files = files

    def read(self, path):
        if path not in self.files:
            raise KeyError(path)
        return path


SET = {'SettingTable': [
    {'DungeonType': 'LargeDungeonElectric_', 'EnableWarpFlag': 'OpenWarpPoint_LargeDungeonThunder', 'MapImageScale': 1.6,
     'ZoomRateDefault': 1.8},
    {'DungeonType': 'LargeDungeonFire_', 'EnableWarpFlag': 'OpenWarpPoint_LargeDungeonFire', 'DefaultFloor': 'Floor_2F'},
    {'DungeonType': 'LargeDungeonSoul_', 'EnableWarpFlag': 'OpenWarpPoint_LargeDungeonSoul'}]}


def floors(prefix, *names):
    out = {f'Floor_{n}': {'FloorNumber': i, 'Texture': {'Opened': f'{prefix}{n}'}, 'Type': 0} for n, i in names}
    out['Outline'] = {'FloorNumber': 0, 'Texture': {'Opened': f'{prefix}Outline'}, 'Type': 1}
    return out


def actors_of(key, world):
    acts = [dict(a) for a in (copy if world else scene) if a['Gyaml'] != 'TBox_Twice']
    area = {'Gyaml': 'LocationArea', 'Translate': (0.0, 0.0, 0.0), 'Scale': (100.0, 50.0, 100.0), 'Dynamic': {'Location': key}}
    fa = {'Gyaml': 'LargeDungeonFloorArea', 'Translate': (0.0, 0.0, 0.0), 'Scale': (50.0, 10.0, 50.0),
          'Dynamic': {'Location': f'{key}_B1', 'FloorNumber': -1}}
    return acts + ([area, fa] if world else [])


FILES = {dm.SETTINGS: SET,
         'UI/Map/LargeDungeon/LargeDungeonElectric_data.byml.zs': floors('LargeDungeonElectric_', ('1F', 0), ('B1F', -1), ('2F', 1)),
         'UI/Map/LargeDungeon/LargeDungeonFire_data.byml.zs': floors('LargeDungeonFire_', ('1F', 0), ('2F', 1)),
         'UI/Map/LargeDungeon/LargeDungeonSoul_data.byml.zs': {},
         'Banc/LargeDungeon/LargeDungeonThunder_Static.bcett.byml.zs': {'Actors': actors_of('LargeDungeonThunder', False)},
         'Banc/MainField/LargeDungeon/LargeDungeonThunder_Static.bcett.byml.zs': {'Actors': actors_of('LargeDungeonThunder', True)},
         'Banc/LargeDungeon/LargeDungeonFire_Static.bcett.byml.zs': {'Actors': actors_of('LargeDungeonFire', False)},
         'Banc/MinusField/LargeDungeon/LargeDungeonFire_Static.bcett.byml.zs': {'Actors': actors_of('LargeDungeonFire', True)}}
ACTORS = [('MainField', 'LargeDungeon/LargeDungeonThunder_Static.bcett.byml.zs', 'LocationArea', 1, (0, 0, 0),
           {'Location': 'LargeDungeonThunder'}),
          ('MinusField', 'LargeDungeon/LargeDungeonFire_Static.bcett.byml.zs', 'LocationArea', 2, (0, 0, 0),
           {'Location': 'LargeDungeonFire'}),
          ('LargeDungeon', 'LargeDungeonThunder_Static.bcett.byml.zs', 'LocationArea', 3, (0, 0, 0), {'Location': 'LargeDungeonThunder'})]
built = dm.build(Romfs(FILES), lambda p: FILES[p], ACTORS, {'LargeDungeonThunder': 'Lightning Temple'})
by = {b['key']: b for b in built}
check('build: the place named by the warp flag (Electric maps, Thunder place)', set(by) == {'LargeDungeonThunder', 'LargeDungeonFire'}, list(by))
check('build: a dungeon whose data names no floor has no map (Soul)', 'LargeDungeonSoul' not in by)
th = by.get('LargeDungeonThunder', {})
check('build: the floors top first, their textures', [f['tex'] for f in th.get('floors', [])] ==
      ['LargeDungeonElectric_2F', 'LargeDungeonElectric_1F', 'LargeDungeonElectric_B1F'], th.get('floors'))
check('build: the outline', th.get('outline') == 'LargeDungeonElectric_Outline')
check('build: px per unit from MapImageScale 1.6: 9.6', th.get('k') == 9.6, th.get('k'))
check('build: no MapImageScale: the game\'s default 1.0, 6 px a unit', by.get('LargeDungeonFire', {}).get('k') == 6.0)
check('build: DefaultFloor names the opening floor', by.get('LargeDungeonFire', {}).get('default') == 1)
check('build: no DefaultFloor: the 1F (FloorNumber 0)', th.get('default') == 0)
check('build: the turn and shift of the copy', th and abs(th['turn'][1] - math.sin(ANGLE)) < 1e-6
      and abs(th['origin'][0] - OFF[0]) < 1e-3, th.get('turn'))
check('build: the floor areas of the copy, with their floor', [(s['n'], s['loc']) for s in th.get('floorAreas', [])] ==
      [(-1, 'LargeDungeonThunder_B1')])
check('build: the place\'s name', th.get('name') == 'Lightning Temple' and by['LargeDungeonFire']['name'] == 'LargeDungeonFire')


# ---- the importer's part: markers in a dungeon get it and their floor; places and wells do not
import importer  # noqa: E402


class Imp:
    add_dungeons = importer.Import.add_dungeons


imp = Imp()
imp.romfs, imp.loc, imp.actors = None, {}, []
imp.msg = {'LayoutMsg/AppMap_00.msbt': {'Floor_B1F': 'B1', 'Floor_1F': '1F'}}
imp.markers = [{'type': 'chest', 'pos': [0, 5, 0], 'layer': 'sky'}, {'type': 'location', 'key': 'LargeDungeonX', 'pos': [0, 1, 0], 'layer': 'sky'},
               {'type': 'well', 'pos': [1, 1, 1], 'layer': 'sky'}, {'type': 'korok', 'pos': [900, 5, 0], 'layer': 'sky'},
               {'type': 'location', 'key': 'Elsewhere', 'pos': [0, 1, 0], 'layer': 'sky'}]
made = [dict(dg[0], floors=[{'n': 0, 'label': '1F', 'tex': 'a'}, {'n': -1, 'label': 'B1F', 'tex': 'b'}])]
with patched(dm, build=lambda *a: made):
    imp.add_dungeons()
check('add_dungeons: a chest inside gets the dungeon and its floor', imp.markers[0].get('dungeon') == 'LargeDungeonX'
      and imp.markers[0].get('floor') == 0, imp.markers[0])
check('add_dungeons: other places and wells stay world icons (no floor)', 'dungeon' not in imp.markers[4]
      and 'dungeon' not in imp.markers[2], (imp.markers[2], imp.markers[4]))
check("add_dungeons: the dungeon's own place icon is on the floor it lies in", imp.markers[1].get('dungeon') == 'LargeDungeonX'
      and imp.markers[1].get('floor') == 0, imp.markers[1])
check('add_dungeons: a marker outside is left as it is', 'dungeon' not in imp.markers[3])
check('add_dungeons: the map\'s layer is its place\'s icon\'s', imp.dungeons[0].get('layer') == 'sky')
check('add_dungeons: the floors named in the game\'s words', [f['label'] for f in imp.dungeons[0]['floors']] == ['1F', 'B1'])
with patched(dm, build=lambda *a: (_ for _ in ()).throw(KeyError('no table'))):
    imp.add_dungeons()
check('add_dungeons: a game without the files: no maps, no failure', imp.dungeons == [])

# ---- the build's step for the pictures is optional (firstrun.dungeon_maps): a failure leaves no dungeon maps
import firstrun  # noqa: E402
import totkfmt  # noqa: E402
from testkit import scratch  # noqa: E402

with scratch() as tmp:
    path = os.path.join(tmp, 'markers.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'markers': [{'type': 'chest', 'dungeon': 'LargeDungeonX', 'floor': 0}], 'dungeons': made}, f)

    def broken(*a):
        raise ValueError('LargeDungeonX_1F: texture format 0x1234 not read')
    with patched(totkfmt, DATA=tmp, RomFS=lambda *a: None), patched(dm, export=broken):
        note = firstrun.dungeon_maps()
    with open(path, encoding='utf-8') as f:
        after = json.load(f)
    check('a picture that does not decode: the build goes on, with a note', isinstance(note, str) and 'not read' in note, note)
    check('... and no dungeon maps for the page', after['dungeons'] == [] and after['markers'][0]['dungeon'] == 'LargeDungeonX', after)
    with patched(totkfmt, DATA=tmp, RomFS=lambda *a: None), patched(dm, export=lambda *a: 3):
        check('pictures written: no note', firstrun.dungeon_maps() is None)

# ---- the app's own data, where it was built here: no chest of the unplayed scenes (named after their dungeon)
data = os.path.join(HERE, '..', 'cache', 'markers.json')
if os.path.exists(data):
    with open(data, encoding='utf-8') as f:
        M = json.load(f)
    names = {d['name'] for d in M.get('dungeons', [])}
    left = [m for m in M['markers'] if m['type'] == 'chest' and m['name'].split(' · ')[-1] in names]
    check('built data: no chest of a dungeon\'s own scene (named "Treasure chest, <dungeon>")', not left and names,
          [m['name'] for m in left][:3])
    check('built data: each dungeon\'s chests on its map', all(any(m.get('dungeon') == d['key'] and m['type'] == 'chest'
                                                                    for m in M['markers']) for d in M.get('dungeons', [])))
done()
