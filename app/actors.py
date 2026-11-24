"""Collects every placed actor of the surface (MainField, with its caves, sky islands and temples), the Depths
(MinusField), the shrine interiors (SmallDungeon) and the temple interiors (LargeDungeon) into actors.pkl:
[(map, file, gyaml, hash, (x, y, z), dynamic)]. Shrine interiors have their own coordinates; the map file name
tells the shrine (Dungeon000 ...)."""
import os
import pickle
import sys
import time

sys.path.insert(0, '.')
import totkfmt as t

MAPS = {
    'MainField': ('', 'Cave/', 'Sky/', 'DeepHole/', 'LargeDungeon/', 'Castle/', 'HiddenKorok/', 'DungeonTreasureBox/',
                  'CraftSignboardNpc/', 'TreasureMap/', 'RecycleBox/', 'AlternativeAnchor/'),
    'MinusField': ('', 'LargeDungeon/'),
    'SmallDungeon': ('',),
    'LargeDungeon': ('',),
}


def main():
    r = t.RomFS()
    paths = []
    for m, subs in MAPS.items():
        for sub in subs:
            prefix = f'Banc/{m}/{sub}'
            paths += [(m, p) for p in r.find(prefix, '.bcett.byml.zs') if '/' not in p[len(prefix):]]
    t0 = time.time()
    out = []
    for m, p in paths:
        root = t.byml(r.read(p))
        for a in root.get('Actors', []):
            pos = tuple(a.get('Translate', (0.0, 0.0, 0.0)))
            out.append((m, p[len(f'Banc/{m}/'):], a['Gyaml'], a.get('Hash', 0), pos, a.get('Dynamic')))
    print(f'{len(paths)} files, {len(out)} actors, {time.time() - t0:.0f}s')
    os.makedirs(t.WORK, exist_ok=True)
    pickle.dump(out, open(os.path.join(t.WORK, 'actors.pkl'), 'wb'))


if __name__ == '__main__':
    main()
