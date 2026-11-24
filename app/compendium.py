"""The Hyrule Compendium from the game's files, for the app's Compendium view: cache/compendium.json and each entry's
picture (cache/compendium/<actor>.png).

The entries are the game's own tables, Pack/ResidentCommon: Game/PictureBookInfo/<category>.game__ui__PictureBookInfo
(Animal, Enemy, Material, Weapon, Treasure, in that order; an entry's number is its place across them), each with its
common locations (MapArea_... names, named by LocationMsg/Location) and recoverable materials. Names come from
ActorMsg/PictureBook, pictures from UI/Tex/PictureBook/<actor>_Icon. Whether an entry is registered is the save's
PictureBookData.<actor>.State (Unopened, TakePhoto, Buy); a photo the player took is in the save folder's
picturebook/<actor>_Icon.jpg. Where each one is placed in the world comes from actors.pkl (app/actors.py).

  compendium.py        writes both
"""
import json
import os
import pickle
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t      # noqa: E402
import importer          # noqa: E402

CATEGORIES = [('Animal', 'Creatures'), ('Enemy', 'Monsters'), ('Material', 'Materials'), ('Weapon', 'Equipment'),
              ('Treasure', 'Treasure')]
PLACES_PER_ENTRY = 600
OUT_DIR = os.path.join(t.DATA, 'compendium')


def layer_of(m, pos):
    if m == 'MinusField':
        return 'depths'
    if m != 'MainField':
        return None             # shrine and temple interiors have coordinates of their own
    return 'sky' if pos[1] >= importer.SKY_Y else 'surface'        # (the importer's rule, the one place it is written)


def main(pictures=True):
    r = t.RomFS()
    mals = t.sarc_files(r.read('Mals/USen.Product.142.sarc.zs'))
    names = t.msbt(mals['ActorMsg/PictureBook.msbt'])
    loc = t.msbt(mals['LocationMsg/Location.msbt'])
    pouch = t.msbt(mals['ActorMsg/PouchContent.msbt'])
    common = t.sarc_files(r.read('Pack/ResidentCommon.pack.zs'))
    places = defaultdict(list)
    with open(os.path.join(t.WORK, 'actors.pkl'), 'rb') as f:
        for m, _file, gyaml, _hash, pos, _dyn in pickle.load(f):
            layer = layer_of(m, pos)
            if layer:
                places[gyaml].append([round(pos[0], 1), round(pos[1], 1), round(pos[2], 1), layer])
    entries, no = [], 0
    for key, label in CATEGORIES:
        rows = t.byml(common[f'Game/PictureBookInfo/{key}.game__ui__PictureBookInfo.bgyml'])['PictureBookParamArray']
        for row in rows:
            no += 1
            a = row['ActorNameShort']
            where = places.get(a, [])
            if len(where) > PLACES_PER_ENTRY:
                where = where[::len(where) // PLACES_PER_ENTRY + 1]
            entries.append({
                'no': no, 'cat': label, 'actor': a, 'name': names.get(f'{a}_Name', a),
                'caption': names.get(f'{a}_Caption', ''),
                'locations': [loc.get(x, 'Unknown' if x == 'Unknown' else x) for x in row.get('LocationShort', [])],
                'drops': [pouch.get(f'{d}_Name', d) for d in row.get('DropMaterialsShort', [])],
                'places': where,
            })
    with open(os.path.join(t.DATA, 'compendium.json'), 'w', encoding='utf-8') as f:
        json.dump(entries, f, ensure_ascii=False, separators=(',', ':'))
    if pictures:
        import tiles
        os.makedirs(OUT_DIR, exist_ok=True)
        for e in entries:
            src = f'UI/Tex/PictureBook/{e["actor"]}_Icon.bntx.zs'
            try:
                data = r.read(src)
            except (KeyError, OSError):
                continue
            for _, fmt, w, h, mip0, bhl, compsel in tiles.bntx_textures(data)[:1]:
                px = tiles.decode_texture(data, fmt, w, h, mip0, bhl)
                px = px and tiles.apply_compsel(px, compsel)
                if px is not None:
                    tiles.write_png(os.path.join(OUT_DIR, e['actor'] + '.png'), w, h, px, alpha=True)
    print(f'{len(entries)} entries')


if __name__ == '__main__':
    main()
