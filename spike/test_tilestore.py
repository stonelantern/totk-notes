"""Checks tilestore.TileStore, which picks the variant of each map tile the game shows for a save (towers opened, story
regions changed) from the game's own tile names and its table of what each tile depends on (tile_rules.json), on a
made-up game folder: a list of tile names, a table, and a decoder that makes plain pictures.

  test_tilestore.py          runs every check; exit code 1 if one fails
"""
import json
import os

import numpy as np

from testkit import check, done, patched, scratch
import tilestore


class FakeRomFS:
    def __init__(self, names):
        self.files = {n: b'' for n in names}

    def find(self, prefix):
        return [n for n in self.files if n.startswith(prefix)]

    def read(self, name):
        return name.encode()


def tile(pre, cr, zoom, suffix=''):
    return f'UI/Map/MainField/{pre}_{cr}_{zoom:02}{"_" + suffix if suffix else ""}.bntx.zs'


NAMES = (
    # Two towers over the tile, a ground part: every combination; 'TT' and 'FT' alone are partial layers (another
    # name extends them), which are not whole tiles.
    [tile('G', '05-03', 0, f'{a}{b}_{p}') for a in 'FT' for b in 'FT' for p in 'AB'] + [tile('G', '05-03', 0, s) for s in ('TT', 'FT')] +
    # The sky over it: the ground's part, then the sky's.
    [tile('S', '05-03', 0, f'{a}{b}_{p}_{q}') for a in 'FT' for b in 'FT' for p in 'AB' for q in 'AB'] +
    [tile('U', '05-03', 0)] +
    # A tile whose zoom-0 names have fewer letters than its towers (G 11-06 in the game): the nearest is taken.
    [tile('G', '11-06', 0, s) for s in ('T', 'F')] +
    # Other zooms are not chosen by a save.
    [tile('G', '05-03', 1, 'TT_A'), 'UI/Map/MainField/readme.txt']
)
RULES = {'05-03': {'towers': ['Tower01', 'Tower02'], 'flags': [['Flag.Ground', 'G'], ['Flag.Sky', 'S']]},
         '06-04': {'towers': ['Tower01'], 'flags': []},
         '11-06': {'towers': ['Tower03', 'Tower04'], 'flags': []}}


def test_choose(ts):
    every = ts.choose(None)
    check('no save: every tower open, every part A', every['surface']['05-03'] == 'TT_A' and every['sky']['05-03'] == 'TT_A_A'
          and every['depths'] == {'05-03': ''}, every)
    check('partial layers and other zooms are not variants', ts.variants[('G', 5, 3, 0)] == {f'{a}{b}_{p}' for a in 'FT' for b in 'FT' for p in 'AB'},
          ts.variants[('G', 5, 3, 0)])
    on = {'IsOpenCannon.Tower02', 'Flag.Sky'}
    got = ts.choose(lambda name: name in on)
    check('one tower of two open: F then T, in the table\'s order', got['surface']['05-03'] == 'FT_B', got['surface'])
    check('the sky: the ground\'s part, then the sky\'s', got['sky']['05-03'] == 'FT_B_A', got['sky'])
    check('the Depths: one variant, whatever the save', got['depths']['05-03'] == '')
    check('fewer letters in the game\'s names than towers: the nearest', got['surface']['11-06'] == 'F'
          and ts.choose(lambda n: n == 'IsOpenCannon.Tower03')['surface']['11-06'] == 'T', got['surface'])
    asked = []
    ts.choose(lambda name: asked.append(name) or False)
    check('the flags asked for are the towers\' and the parts\'', set(asked) == {'IsOpenCannon.Tower01', 'IsOpenCannon.Tower02',
          'IsOpenCannon.Tower03', 'IsOpenCannon.Tower04', 'Flag.Ground', 'Flag.Sky'}, set(asked))


def test_masks(ts):
    masks, by_tile = ts.open_masks()
    check('a tower\'s region: the box of the tiles that name it', masks['Tower01'] == {'col': 5, 'row': 3, 'w': 2, 'h': 2, 'sky': ['05-03']},
          masks['Tower01'])
    check('the towers of each tile', by_tile['11-06'] == ['Tower03', 'Tower04'])


def test_path(ts, out):
    made = []

    def decode(raw):
        made.append(raw)
        px = np.arange(8 * 8 * 4, dtype=np.uint8).reshape(8, 8, 4)
        return 8, 8, px.tobytes()

    def write_png(path, w, h, px, alpha=True):
        with open(path, 'wb') as f:
            f.write(bytes([w, h]) + bytes(px))

    with patched(tilestore.tiles, decode_bntx=decode, write_png=write_png), patched(tilestore, OUT=out):
        p = ts.path('surface', 0, 5, 3, 'FT_B')
        check('a variant is decoded into the cache', p and os.path.basename(p) == 'G_05-03_00_FT_B.png' and os.path.exists(p), p)
        check('... once', ts.path('surface', 0, 5, 3, 'FT_B') == p and len(made) == 1)
        q = ts.path('surface', 0, 5, 3, 'no_such')
        check('a variant the game does not have: the default, all surveyed', q and q.endswith('G_05-03_00_TT_B.png'), q)
        check('a tile the game does not have: None', ts.path('surface', 0, 40, 40, 'TT_A') is None)
        piece = ts.path('surface', 0, 5, 3, 'FT_B', piece=(1, 0))
        with open(piece, 'rb') as f:
            raw = f.read()
        check('a piece of a zoom-0 tile: its quarter', raw[:2] == bytes([2, 2])
              and raw[2:2 + 8] == np.arange(8 * 8 * 4, dtype=np.uint8).reshape(8, 8, 4)[0:2, 2:4].tobytes()[:8], raw[:10])
        check('the decoded tile is kept for its pieces (not decoded again)', len(made) == 2, len(made))
        check('no temporary files left', not any(n.endswith('.tmp') for n in os.listdir(out)), os.listdir(out))


def main():
    with scratch() as tmp:
        with open(os.path.join(tmp, 'tile_rules.json'), 'w') as f:
            json.dump({'tiles': RULES}, f)
        with patched(tilestore, CACHE=tmp):
            ts = tilestore.TileStore(FakeRomFS(NAMES))
        check('the table is read from the data folder', ts.rules == RULES)
        test_choose(ts)
        test_masks(ts)
        test_path(ts, os.path.join(tmp, 'vtiles'))
        with patched(tilestore, CACHE=os.path.join(tmp, 'none')):
            bare = tilestore.TileStore(FakeRomFS(NAMES))
        check('no table: every tile by its own letters, nothing fails', bare.rules == {} and bare.choose(lambda n: False)['surface']['05-03'] != '')
    check('the data folder is put back', tilestore.CACHE == tilestore.t.DATA)


main()
done()
