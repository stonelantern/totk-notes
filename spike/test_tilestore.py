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

    def write_png(path, w, h, px, alpha=True, level=6):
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


def test_threads(ts, out):
    """The browser asks for six tiles at once (2026-11-30: a lock per game tile, not one for all): many threads asking
    for the 16 pieces of a tile, one piece twice, and another tile, decode each game tile once, leave every file whole
    and no temporary one, and compress side by side."""
    import threading
    import time
    made, lock, now, most = [], threading.Lock(), [0], [0]

    def decode(raw):
        time.sleep(0.05)
        with lock:
            made.append(raw)
        return 8, 8, np.arange(8 * 8 * 4, dtype=np.uint8).tobytes()

    def write_png(path, w, h, px, alpha=False, level=6):
        with lock:
            now[0] += 1
            most[0] = max(most[0], now[0])
        time.sleep(0.02)
        with open(path, 'wb') as f:
            f.write(bytes([w, h]) + bytes(px))
        with lock:
            now[0] -= 1

    asks = [('surface', 0, 5, 3, 'TT_A', (i, j)) for i in range(4) for j in range(4)]
    asks += [('surface', 0, 5, 3, 'TT_A', (2, 2)), ('surface', 0, 5, 3, 'FF_B', None)]
    got = {}
    with patched(tilestore.tiles, decode_bntx=decode, write_png=write_png), patched(tilestore, OUT=out):
        threads = [threading.Thread(target=lambda a=a: got.setdefault(a, ts.path(*a[:5], piece=a[5]))) for a in asks]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
    check('many at once: each game tile decoded once', len(made) == 2, len(made))
    check('...every one answered with its file, whole', all(got.get(a) and os.path.getsize(got[a]) == 2 + (2 * 2 if a[5] else 8 * 8) * 4
                                                             for a in asks), got)
    check('...no temporary files left', not any(n.endswith('.tmp') for n in os.listdir(out)), os.listdir(out))
    check('...a tile\'s pieces compressed side by side, not one at a time', most[0] >= 3, most[0])


def test_png(out):
    """tiles.write_png (numpy rows, a zlib level, 2026-11-30): what it writes reads back as the same pixels, RGB and RGBA,
    at the fast level and the default (read by appicon.read_png, which knows nothing of how it was written)."""
    import appicon
    os.makedirs(out, exist_ok=True)
    rgba = np.random.default_rng(5).integers(0, 256, (7, 5, 4), dtype=np.uint8)
    for alpha in (False, True):
        for level in (tilestore.tiles.FAST, 6):
            p = os.path.join(out, f'png_{alpha}_{level}.png')
            tilestore.tiles.write_png(p, 5, 7, rgba.tobytes(), alpha=alpha, level=level)
            back = np.round(appicon.read_png(p) * 255).astype(np.uint8)
            want = rgba if alpha else rgba[:, :, :3]
            check(f'a PNG written {"with" if alpha else "without"} alpha at level {level} reads back the same',
                  back.shape[:2] == (7, 5) and np.array_equal(back[:, :, :want.shape[2]], want), back.shape)


def test_race(ts, out):
    """Two requests for the same piece: while one is sending the file (open for reading), the other finishing its own
    copy gets the file there, not an error (Windows refuses to replace a file open for reading; audit 2026-11-30)."""
    def decode(raw):
        return 8, 8, np.arange(8 * 8 * 4, dtype=np.uint8).tobytes()

    def write_png(path, w, h, px, alpha=False, level=6):
        with open(path, 'wb') as f:
            f.write(bytes([w, h]) + bytes(px))

    with patched(tilestore.tiles, decode_bntx=decode, write_png=write_png), patched(tilestore, OUT=out):
        first = ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))
        real_exists, calls = os.path.exists, []

        def exists(p):
            # (the second request saw no file at its checks, as one that started before the first finished)
            calls.append(p)
            return False if p == first and len(calls) <= 2 else real_exists(p)
        with open(first, 'rb'), patched(tilestore.os.path, exists=exists):
            try:
                again = ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))
            except OSError as ex:
                again = ex
        check('the same piece made twice while the first is being sent: its file, no error', again == first, again)
        check('...no temporary file left', not any(n.endswith('.tmp') for n in os.listdir(out)), os.listdir(out))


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
        test_threads(ts, os.path.join(tmp, 'vtiles2'))
        test_png(os.path.join(tmp, 'png'))
        test_race(ts, os.path.join(tmp, 'vtiles3'))
        with patched(tilestore, CACHE=os.path.join(tmp, 'none')):
            bare = tilestore.TileStore(FakeRomFS(NAMES))
        check('no table: every tile by its own letters, nothing fails', bare.rules == {} and bare.choose(lambda n: False)['surface']['05-03'] != '')
    check('the data folder is put back', tilestore.CACHE == tilestore.t.DATA)


main()
done()
