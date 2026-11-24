"""How the game picks each map tile's variant: cache/tile_rules.json, from its own table.

The game's map builds a tile's name (UI/Map/MainField/<S|G>_<col>-<row>_<zoom>_<suffix>.bntx) from
UI/RelatedLocationListArray2 (in Pack/Bootup): one LocationListArray per column, one entry per row, each with
  LocationList: the Skyview Towers whose regions lie over the tile (Work/Location/TowerNN), one F/T letter each, in
                order: T once that tower has opened its map;
  DependFlagSet: [{DependFlag, DependTargetLayer: Sky | Ground}], one _A/_B part each on that layer, in order: _A
                once the flag (a Bool, or a BoolExp evaluated as the game does) is true, else _B.
(Read from the game's code: the name is put together at main+0x9ef048, the letters and parts at main+0x9eea88; and
checked against the table in the running game's memory, which holds exactly this.)

Writes {'tiles': {'cc-rr': {'towers': [...], 'flags': [[name, 'S'|'G'], ...]}}, 'exp': {name: program}} with the
BoolExp programs the flags need, from GameDataList (as name-keyed ops; see app/boolexp.py)."""
import json
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import totkfmt as t      # noqa: E402

TABLE = 'UI/RelatedLocationListArray2/RelatedLocationListArray2.game__ui__RelatedLocationListArray2.bgyml'
LAYERS = {'Sky': 'S', 'Ground': 'G'}


def main():
    r = t.RomFS()
    files = t.sarc_files(r.read('Pack/Bootup.Nin_NX_NVN.pack.zs'))
    table = t.byml(files[TABLE])['RelatedLocationListArray2']
    tiles = {}
    flags = set()
    for col, column in enumerate(table):
        for row, cell in enumerate(column['LocationListArray']):
            towers = [p.split('/')[-1].split('.')[0] for p in cell.get('LocationList', [])]
            deps = [[d['DependFlag'], LAYERS[d['DependTargetLayer']]] for d in cell.get('DependFlagSet', [])]
            flags.update(d[0] for d in deps)
            tiles[f'{col:02}-{row:02}'] = {'towers': towers, 'flags': deps}
    with open(os.path.join(t.WORK, 'gdl.pkl'), 'rb') as f:
        gdl = pickle.load(f)
    exp = boolexp_programs(gdl, flags)
    out = {'tiles': tiles, 'exp': exp}
    path = os.path.join(t.DATA, 'tile_rules.json')
    json.dump(out, open(path, 'w'), indent=0)
    print(f'{len(tiles)} tiles, {sum(len(v["flags"]) for v in tiles.values())} flag parts, {len(exp)} BoolExps ->', path)


def boolexp_programs(gdl, wanted):
    """{BoolExp hash (str): ops} for the wanted flags that are BoolExps and every BoolExp they use, operands kept as
    hashes (the server reads the save by hash)."""
    by_hash = {e['Hash']: e['Values'] for e in gdl['BoolExp']}
    todo = [t.murmur3_32(n.encode()) for n in wanted]
    out = {}
    while todo:
        h = todo.pop()
        if h in out or h not in by_hash:
            continue
        out[h] = [list(i) for i in by_hash[h]]
        todo += [i[1] for i in by_hash[h] if i[0] == 10]
    return {str(k): v for k, v in out.items()}


if __name__ == '__main__':
    main()
