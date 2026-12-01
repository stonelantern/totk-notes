"""The game's own maps of the temples and Hyrule Castle (UI/Map/LargeDungeon), docs/RESEARCH.md 'Dungeon maps'.

Five places have a map of their own, with floors: Hyrule Castle and the Wind, Fire, Water and Lightning Temples (the
Spirit Temple's data file is empty: it has none). Everything here is read from the game's files:

- Game/LargeDungeonFloorDefaultSettingTable: one row per dungeon, its textures' prefix (DungeonType,
  'LargeDungeonElectric_'), MapImageScale (1.6; a row without one takes the game's default, 1.0, the parser's
  default value at main 0x2d14f38 in 1.4.3, read where it fills the field at 0x207ff24), its DefaultFloor and the flag
  that opens its warp, which names the dungeon's place ('OpenWarpPoint_LargeDungeonThunder': the Lightning Temple's
  maps are 'Electric', its place and map files 'Thunder').
- UI/Map/LargeDungeon/<prefix>data.byml: its floors (FloorNumber, the texture; Type 0) and its outline (Type 1); each
  texture is 3000 x 3000 (a '_L' twin of 2100 has thicker lines, for a far zoom).
- Each dungeon exists twice in the game's files: as a scene of its own (Banc/LargeDungeon/<place>_*: the dungeon round
  its own origin, the scene the maps were drawn from) and as the copy the game plays, placed in the world
  (Banc/MainField/LargeDungeon/, MainField/Castle/, MinusField/LargeDungeon/: baked prefabs,
  'Work/Banc/Scene/Prefab/<place>.bcett.json'). The copy is the scene turned about the vertical and moved: 45 degrees
  for the Fire and Wind Temples, 90 for Lightning, 160 for Water, none for the Castle. The turn and shift are worked
  out here from the actors the two have in common (`placement`: 85 to 280 pairs, every one within 0.05 units).
  Where the game itself keeps them was not found (not as floats in its program; not in its data tables).
- A texture's pixel of a point of the scene is 1500 + MAP_PX x FIELD_ZOOM x MapImageScale x (x, z) (`PX_PER_UNIT`):
  the main map's layout unit is a third of a world unit (the dungeon map layout's background P_BG_00 is 36000 x
  30000 for the 12,000 x 10,000 units of the world), and the factor 2 was measured: fitting each map's outline over
  its scene's actors gives 6.0 (Fire, scale 1.0), 7.5 (Castle 1.25), 9.6 (Lightning 1.6), 8.4 (Water 1.4) to 0.05,
  centred on the scene's origin to 2 units, and Wind (1.5) 9.0 along its long axis (the fits: docs/RESEARCH.md).
- Floors: the copy's LargeDungeonFloorArea actors (FloorNumber, absent = 0; Location '<place>_2F', which is also a
  place of the game's location table, category SpotMiddle). The dungeon itself: the copy's LocationArea actors named
  the place.
"""
import math
import re

import numpy as np

SETTINGS = 'Game/LargeDungeonFloorDefaultSettingTable/LargeDungeonFloorDefaultSettingTable.game__ui__LargeDungeonFloorDefaultSettingTable.bgyml'
SCALE_DEFAULT = 1.0     # MapImageScale's default in the game's parser (above)
MAP_PX = 3              # layout units per world unit on the game's maps
FIELD_ZOOM = 2          # measured (above)
TEX = 3000              # the textures' size, as in the files
PLACE = re.compile(r'LargeDungeon[A-Z][A-Za-z]*')
# The areas' shapes. An area's Translate is the middle of its bottom and its Scale its half size: so the Lightning
# Temple's floor areas stack exactly (1F from 128.7 up 2 x 7 to 142.7, 2F from 142.7 up 2 x 6 to 154.7, ... 7F from
# 230.7), and so do its place's areas (51.67 + 2 x 44 = 139.67, the next from 138.67), where as boxes round their
# Translate of their Scale they leave gaps and overlaps; and so read, every chest of the Fire, Water and Wind Temples'
# and the Castle's copies lies in its place's area (13, 6, 10 and 19), where the other reading held 3 of 48.
# RigidBodyShapeType 3 is a cylinder, its radius the x half size (every such area has equal x and z sizes: the Wind
# Temple's 200, a Fire Temple floor's 70); none or another type is taken as a box.
CYLINDER = 3


def px_per_unit(scale):
    return MAP_PX * FIELD_ZOOM * scale


def floor_label(key):
    """'Floor_B1F' -> 'B1F' (the data file's own key)."""
    return key[6:] if key.startswith('Floor_') else key


def euler(rot):
    """The rotation matrix of a map actor's Rotate (radians, X then Y then Z, as the map files and bfres use)."""
    rx, ry, rz = (list(rot or (0.0, 0.0, 0.0)) + [0.0, 0.0, 0.0])[:3]
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X


def shape(a):
    """An area actor as {c, h, m, cyl}: centre, half sizes, the world-to-box rotation (9 numbers, rows) and whether it
    is a cylinder (CYLINDER: the Translate is the middle of the bottom, the Scale the half size)."""
    sc = [float(v) for v in (a.get('Scale') or (1.0, 1.0, 1.0))][:3]
    rot = euler(a.get('Rotate'))
    up = rot[:, 1]                       # the box's own up, in the world
    c = np.asarray(a.get('Translate') or (0.0, 0.0, 0.0), float) + up * sc[1]
    return {'c': [round(float(v), 3) for v in c],
            'h': [round(v, 3) for v in sc],
            'm': [round(float(v), 6) for v in rot.T.reshape(-1)],
            'cyl': (a.get('Dynamic') or {}).get('RigidBodyShapeType') == CYLINDER}


def inside(s, p, pad=0.0):
    """Whether point p lies in shape s (within pad units of it)."""
    d = [p[i] - s['c'][i] for i in range(3)]
    m = s['m']
    lx = m[0] * d[0] + m[1] * d[1] + m[2] * d[2]
    ly = m[3] * d[0] + m[4] * d[1] + m[5] * d[2]
    lz = m[6] * d[0] + m[7] * d[1] + m[8] * d[2]
    hx, hy, hz = s['h']
    if abs(ly) > hy + pad:
        return False
    if s['cyl']:
        return math.hypot(lx, lz) <= hx + pad
    return abs(lx) <= hx + pad and abs(lz) <= hz + pad


def distance(s, p):
    """How far point p lies outside shape s (0 inside)."""
    d = [p[i] - s['c'][i] for i in range(3)]
    m = s['m']
    lx = m[0] * d[0] + m[1] * d[1] + m[2] * d[2]
    ly = m[3] * d[0] + m[4] * d[1] + m[5] * d[2]
    lz = m[6] * d[0] + m[7] * d[1] + m[8] * d[2]
    hx, hy, hz = s['h']
    oy = max(0.0, abs(ly) - hy)
    if s['cyl']:
        oxz = max(0.0, math.hypot(lx, lz) - hx)
        return math.hypot(oxz, oy)
    return math.hypot(max(0.0, abs(lx) - hx), oy, max(0.0, abs(lz) - hz))


def placement(scene, copy):
    """How the copy in the world lies to the scene: {'turn': [cos, sin], 'origin': [x, y, z], 'pairs', 'error'}, with
    world (x, z) = origin + [[cos, sin], [-sin, cos]] . scene (x, z) (a turn about the vertical, as a map actor's
    Rotate Y turns) and world y = scene y + origin y. Fitted over the actors the two have alone of their kind and size
    (least squares, then again without those more than twice the median off: a few were moved in the copy), so it
    follows the files to their own precision."""
    def key(a):
        return a['Gyaml'], tuple(round(float(v), 2) for v in (a.get('Scale') or (1.0, 1.0, 1.0)))
    groups = {}
    for side, acts in ((0, scene), (1, copy)):
        for a in acts:
            if a.get('Translate'):
                groups.setdefault(key(a), ([], []))[side].append(a['Translate'])
    pairs = [(g[0][0], g[1][0]) for g in groups.values() if len(g[0]) == 1 and len(g[1]) == 1]
    if len(pairs) < 3:
        return None
    P = np.array([p for p, _ in pairs], float)
    Q = np.array([q for _, q in pairs], float)
    use = np.arange(len(P))
    for _ in range(4):
        pc, qc = P[use].mean(0), Q[use].mean(0)
        A, B = (P[use] - pc)[:, [0, 2]], (Q[use] - qc)[:, [0, 2]]
        U, _, Vt = np.linalg.svd(A.T @ B)
        R = Vt.T @ U.T
        if np.linalg.det(R) < 0:
            Vt[1] *= -1
            R = Vt.T @ U.T
        off = qc[[0, 2]] - R @ pc[[0, 2]]
        dy = float(np.median((Q - P)[use, 1]))
        err = np.hypot(*((P[:, [0, 2]] @ R.T + off) - Q[:, [0, 2]]).T)
        keep = np.nonzero(err <= max(0.05, 2 * float(np.median(err))))[0]
        if len(keep) == len(use) and (keep == use).all():
            break
        use = keep
    # R is [[cos, sin], [-sin, cos]] of the turn
    c, s = float(R[0, 0]), float(R[0, 1])
    return {'turn': [round(c, 7), round(s, 7)], 'origin': [round(float(off[0]), 3), round(dy, 3), round(float(off[1]), 3)],
            'pairs': int(len(use)), 'of': len(pairs), 'error': round(float(err[use].max()), 4)}


def build(romfs, byml, actors, names):
    """The dungeons' maps: [{key, name, prefix, scale, k, turn, origin, floors, outline, default, areas, floorAreas,
    zoom, fit}], from the game's files. actors: the importer's [(map, file, gyaml, hash, pos, dynamic)] (to find which
    world files hold each dungeon's copy); byml(path) reads a map file; names: the places' names."""
    rows = byml(romfs.read(SETTINGS)).get('SettingTable', [])
    out = []
    for row in rows:
        prefix = row.get('DungeonType', '')
        m = PLACE.search(str(row.get('EnableWarpFlag', '')))
        if not prefix or not m:
            continue
        key = m.group(0)
        try:
            data = byml(romfs.read(f'UI/Map/LargeDungeon/{prefix}data.byml.zs'))
        except (KeyError, OSError):
            continue
        floors = sorted(({'n': int(v.get('FloorNumber', 0)), 'label': floor_label(k), 'key': k,
                          'tex': v['Texture']['Opened']} for k, v in data.items() if v.get('Type', 0) == 0),
                        key=lambda f: -f['n'])
        outline = next((v['Texture']['Opened'] for v in data.values() if v.get('Type') == 1), None)
        if not floors:
            continue                    # (the Spirit Temple: no map)
        # The copy in the world: the world files with a LocationArea of the place.
        files = sorted({(mp, f) for mp, f, gy, ah, pos, dyn in actors
                        if mp in ('MainField', 'MinusField') and gy == 'LocationArea' and (dyn or {}).get('Location') == key})
        copy = []
        for mp, f in files:
            for kind in ('Static', 'Dynamic'):
                path = f'Banc/{mp}/' + re.sub(r'_(Static|Dynamic)\.', f'_{kind}.', f)
                try:
                    copy += byml(romfs.read(path)).get('Actors', [])
                except (KeyError, OSError):
                    pass
        scene = []
        for kind in ('Static', 'Dynamic'):
            try:
                scene += byml(romfs.read(f'Banc/LargeDungeon/{key}_{kind}.bcett.byml.zs')).get('Actors', [])
            except (KeyError, OSError):
                pass
        fit = placement(scene, copy)
        if not fit:
            continue
        areas = [shape(a) for a in copy if a['Gyaml'] == 'LocationArea' and (a.get('Dynamic') or {}).get('Location') == key]
        fareas = []
        for a in copy:
            if a['Gyaml'] == 'LargeDungeonFloorArea':
                s = shape(a)
                s['n'] = int((a.get('Dynamic') or {}).get('FloorNumber', 0))
                s['loc'] = (a.get('Dynamic') or {}).get('Location', '')
                fareas.append(s)
        default = row.get('DefaultFloor')
        dn = next((f['n'] for f in floors if f['key'] == default), 0)
        if not any(f['n'] == dn for f in floors):
            dn = floors[-1]['n']
        scale = float(row.get('MapImageScale', SCALE_DEFAULT))
        out.append({'key': key, 'name': names.get(key, key), 'prefix': prefix, 'scale': round(scale, 4),
                    'k': round(px_per_unit(scale), 4), 'size': TEX, 'turn': fit['turn'], 'origin': fit['origin'],
                    'floors': [{'n': f['n'], 'label': f['label'], 'tex': f['tex']} for f in floors], 'outline': outline,
                    'default': dn, 'areas': areas, 'floorAreas': fareas,
                    'zoom': {k: round(float(row[k]), 4) for k in ('ZoomRateMin', 'ZoomRateDefault', 'ZoomRateMax') if k in row},
                    'fit': {k: fit[k] for k in ('pairs', 'of', 'error')}})
    return out


def locate(dungeons, p):
    """(dungeon key, floor number) of a point in a dungeon's copy, else None. The floor is the floor area the point lies
    in (of two that overlap, the one whose bottom is higher: the floor it stands on), else the nearest one."""
    for d in dungeons:
        if not any(inside(s, p) for s in d['areas']):
            continue
        hit, near = None, None
        for s in d['floorAreas']:
            if inside(s, p):
                bottom = s['c'][1] - s['h'][1]
                if hit is None or bottom > hit[0]:
                    hit = (bottom, s['n'])
            else:
                dist = distance(s, p)
                if near is None or dist < near[0]:
                    near = (dist, s['n'])
        return d['key'], (hit or near or (0, d['default']))[1]
    return None


def to_texture(d, p):
    """A world point's pixel on its dungeon's textures (x right, y down, as the picture's)."""
    c, s = d['turn']
    o = d['origin']
    wx, wz = p[0] - o[0], p[2] - o[2]
    # world = R . scene with R = [[c, s], [-s, c]]: scene = R^T . world
    lx, lz = c * wx - s * wz, s * wx + c * wz
    return d['size'] / 2 + d['k'] * lx, d['size'] / 2 + d['k'] * lz


def export(romfs, dungeons, out_dir):
    """Each map's textures as PNG in out_dir (<texture>.png, 3000 x 3000 with alpha)."""
    import os
    import tiles
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(out_dir, exist_ok=True)

    def one(name):
        data = romfs.read(f'UI/Map/LargeDungeon/{name}.bntx.zs')
        tex_name, fmt, w, h, mip0, bhl, cs = tiles.bntx_textures(data)[0]
        rgba = tiles.decode_texture(data, fmt, w, h, mip0, bhl)
        if rgba is None:
            raise ValueError(f'{name}: texture format {fmt:#x} not read')
        tiles.write_png(os.path.join(out_dir, f'{name}.png'), w, h, tiles.apply_compsel(rgba, cs), alpha=True,
                        level=tiles.FAST)

    # Four at a time (the decoder and zlib let other threads run) and at zlib's fast level: 17.0 s with the game running
    # beside it, one at a time at level 6 (29 MB); 10.4 s one at a time at level 1 (44 MB); 3.5 s four at a time
    # (2026-11-30, the same 27 pictures, measured the same way).
    names = [n for d in dungeons for n in [f['tex'] for f in d['floors']] + ([d['outline']] if d['outline'] else [])]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, names))            # (a picture's error is raised here, as before)
    return len(names)
