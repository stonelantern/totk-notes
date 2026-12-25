"""Checks tilestore.TileStore, which picks the variant of each map tile the game shows for a save (towers opened, story
regions changed) from the game's own tile names and its table of what each tile depends on (tile_rules.json), on a
made-up game folder: a list of tile names, a table, and a decoder that makes plain pictures.

  test_tilestore.py          runs every check; exit code 1 if one fails
"""
import errno
import json
import os
import threading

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
    [tile('G', '05-03', 1, 'TT_A'), tile('G', '05-03', 2, 'TT_A'), 'UI/Map/MainField/readme.txt', 'UI/Map/MainFieldOpenMask/G_OpenMask_01.bntx.zs'] +
    # The tiles beside it: the one on the right shares a tower with it, the one below has only a tower of its own, the
    # one on the left the same ground part; the sky's on the right the same sky part.
    [tile('G', '06-03', 0, f'{a}{b}') for a in 'FT' for b in 'FT'] + [tile('G', '05-04', 0, s) for s in ('T', 'F')] +
    [tile('G', '04-03', 0, f'{a}_{p}') for a in 'FT' for p in 'AB'] + [tile('G', '06-03', 1, 'TT')] +
    [tile('S', '06-03', 0, f'{a}{b}_{q}') for a in 'FT' for b in 'FT' for q in 'AB'] + [tile('U', '05-04', 0)]
)
RULES = {'05-03': {'towers': ['Tower01', 'Tower02'], 'flags': [['Flag.Ground', 'G'], ['Flag.Sky', 'S']]},
         '06-03': {'towers': ['Tower05', 'Tower02'], 'flags': [['Flag.Sky', 'S']]},
         '05-04': {'towers': ['Tower06'], 'flags': []},
         '04-03': {'towers': ['Tower01'], 'flags': [['Flag.Ground', 'G']]},
         '06-04': {'towers': ['Tower01'], 'flags': []},
         '11-06': {'towers': ['Tower03', 'Tower04'], 'flags': []}}


def test_choose(ts):
    every = ts.choose(None)
    check('no save: every tower open, every part A', every['surface']['05-03'] == 'TT_A' and every['sky']['05-03'] == 'TT_A_A'
          and every['depths'] == {'05-03': '', '05-04': ''}, every)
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
    check('the flags asked for are the towers\' and the parts\'',
          set(asked) == {f'IsOpenCannon.Tower0{n}' for n in range(1, 7)} | {'Flag.Ground', 'Flag.Sky'}, set(asked))


def test_beside(ts):
    """The tiles around one whose edges it is cleaned to (tiles.decode_clean), as the game shows them beside it."""
    def of(*key):
        return {way: os.path.basename(p)[:-len('.bntx.zs')] for way, p in ts.beside(*key).items()}
    got = of('G', 5, 3, 0, 'FT_B')
    check('beside a tile: every tile there is around it, by its way from it, and no other', set(got) == {(-1, 0), (1, 0), (0, 1)}, got)
    check('...a tower they share as this one\'s name tells it, one it does not tell open', got.get((1, 0)) == 'G_06-03_00_TT'
          and of('G', 5, 3, 0, 'TF_B').get((1, 0)) == 'G_06-03_00_TF' and got.get((0, 1)) == 'G_05-04_00_T', got)
    check('...a part they share as its name tells it', got.get((-1, 0)) == 'G_04-03_00_F_B'
          and of('G', 5, 3, 0, 'TT_A').get((-1, 0)) == 'G_04-03_00_T_A', got)
    check('...and the other way round', of('G', 6, 3, 0, 'TF') == {(-1, 0): 'G_05-03_00_TF_A', (-1, 1): 'G_05-04_00_T'}, of('G', 6, 3, 0, 'TF'))
    check('the sky\'s, by its own flag', of('S', 5, 3, 0, 'TT_A_B') == {(1, 0): 'S_06-03_00_TT_B'}, of('S', 5, 3, 0, 'TT_A_B'))
    check('the Depths\', which have one variant', of('U', 5, 3, 0, '') == {(0, 1): 'U_05-04_00'}, of('U', 5, 3, 0, ''))
    check('the same zoom\'s', of('G', 5, 3, 1, 'TT_A') == {(1, 0): 'G_06-03_01_TT'}, of('G', 5, 3, 1, 'TT_A'))


def test_cleaned(ts):
    """Zooms 0 and 1 are decoded without their compression's squares, with the tiles around them; what cannot be, and
    every other zoom, as it is."""
    asked = []

    def clean(data, col, row, beside):
        asked.append((data.decode(), col, row, {way: d.decode() for way, d in beside.items()}))
        return None if row == 4 else (8, 8, b'cleaned')

    with patched(tilestore.tiles, decode_clean=clean, decode_bntx=lambda data: (8, 8, b'as it is ' + data)):
        got = ts.decode('G', 5, 3, 0, 'FT_B')
        check('zoom 0 is cleaned, with its place and the tiles beside it', got == (8, 8, b'cleaned')
              and asked == [(tile('G', '05-03', 0, 'FT_B'), 5, 3, {(1, 0): tile('G', '06-03', 0, 'TT'), (0, 1): tile('G', '05-04', 0, 'T'),
                                                                   (-1, 0): tile('G', '04-03', 0, 'F_B')})], asked)
        check('zoom 1 too', ts.decode('G', 5, 3, 1, 'TT_A') == (8, 8, b'cleaned') and len(asked) == 2)
        check('zoom 2 is not', ts.decode('G', 5, 3, 2, 'TT_A')[2] == b'as it is ' + tile('G', '05-03', 2, 'TT_A').encode() and len(asked) == 2)
        check('a tile that cannot be cleaned is shown as it is',
              ts.decode('G', 5, 4, 0, 'F')[2] == b'as it is ' + tile('G', '05-04', 0, 'F').encode() and len(asked) == 3)
        bad, read = {'06-03': PermissionError('locked'), '05-04': tilestore.t.zstd.ZstdError('damaged')}, ts.r.read

        def some(name):
            for place, e in bad.items():
                if place in name:
                    raise e
            return read(name)
        with patched(ts.r, read=some):
            ts.decode('G', 5, 3, 0, 'FT_B')
            check('a file beside it that cannot be read counts as none', list(asked[-1][3]) == [(-1, 0)] and len(asked) == 4, asked[-1])
            try:
                failed = ts.decode('G', 6, 3, 0, 'TT') and None
            except PermissionError as e:
                failed = e
            check('...and fails for its own tile', failed is bad['06-03'], failed)


def test_masks(ts):
    masks, by_tile = ts.open_masks()
    check('a tower\'s region: the box of the tiles that name it', masks['Tower01'] == {'col': 4, 'row': 3, 'w': 3, 'h': 2, 'sky': ['05-03']},
          masks['Tower01'])
    check('the towers of each tile', by_tile['11-06'] == ['Tower03', 'Tower04'])


def test_path(ts, out):
    made = []

    def decode(raw, *place):
        made.append(raw)
        px = np.arange(8 * 8 * 4, dtype=np.uint8).reshape(8, 8, 4)
        return 8, 8, px.tobytes()

    def write_png(path, w, h, px, alpha=True, level=6):
        with open(path, 'wb') as f:
            f.write(bytes([w, h]) + bytes(px))

    with patched(tilestore.tiles, decode_clean=decode, write_png=write_png), patched(tilestore, OUT=out):
        p = ts.path('surface', 0, 5, 3, 'FT_B')
        check('a variant is decoded into the cache', p and os.path.basename(p) == 'G_05-03_00_FT_B.png' and os.path.exists(p), p)
        check('... once', ts.path('surface', 0, 5, 3, 'FT_B') == p and len(made) == 1)
        q = ts.path('surface', 0, 5, 3, 'no_such')
        check('a variant the game does not have: the default, all surveyed', q and q.endswith('G_05-03_00_TT_B.png')
              and made[1:] == [tile('G', '05-03', 0, 'TT_B').encode()], (q, made))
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
    import time
    made, lock, now, most = [], threading.Lock(), [0], [0]

    def decode(raw, *place):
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
    with patched(tilestore.tiles, decode_clean=decode, write_png=write_png), patched(tilestore, OUT=out):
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
    """Two requests for the same piece, each making its own copy: the second finishing while the first one's file is being
    sent (open for reading) gets that file, not an error (audit 2026-11-30); and a finished file is never replaced
    (2026-12-25: test_naming)."""
    copies = []

    def decode(raw, *place):
        return 8, 8, np.arange(8 * 8 * 4, dtype=np.uint8).tobytes()

    def write_png(path, w, h, px, alpha=False, level=6):
        copies.append(path)
        with open(path, 'wb') as f:
            f.write(bytes([len(copies)]))          # (which copy it is)

    def second(first):
        """What a request gets that saw no file at its checks, as one that started before the first finished."""
        real_exists, calls = os.path.exists, []

        def exists(p):
            calls.append(p)
            return False if p == first and len(calls) <= 2 else real_exists(p)
        with patched(tilestore.os.path, exists=exists):
            try:
                return ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))
            except OSError as ex:
                return ex

    with patched(tilestore.tiles, decode_clean=decode, write_png=write_png), patched(tilestore, OUT=out):
        first = ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))
        with open(first, 'rb') as f:
            again = second(first)
            check('the same piece made twice while the first is being sent: its file, no error', again == first and f.read() == bytes([1]), again)
        again = second(first)
        with open(first, 'rb') as f:
            there = f.read()
        check('...a finished file is never replaced: the second copy is thrown away', again == first and len(copies) == 3 and there == bytes([1]),
              (again, len(copies), there))
        check('...no temporary file left', not any(n.endswith('.tmp') for n in os.listdir(out)), os.listdir(out))

        def held(p):
            raise PermissionError(errno.EACCES, 'held by another program', p)
        with patched(tilestore.os, remove=held):
            again = second(first)
        check('...a copy that cannot be thrown away is no reason to refuse the finished file', again == first and len(copies) == 4, (again, len(copies)))

    def full(path, *a, **k):
        with open(path, 'wb') as f:
            f.write(b'half')
        raise OSError(errno.ENOSPC, 'No space left on device')

    # A disk that is full, and then has room again.
    out += '-full'
    with patched(tilestore.tiles, decode_clean=decode, write_png=full), patched(tilestore, OUT=out):
        try:
            got = ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))
        except OSError as ex:
            got = ex.errno
        check('a tile that cannot be written: said so, and no part of it is left', got == errno.ENOSPC and os.listdir(out) == [], (got, os.listdir(out)))
    with patched(tilestore.tiles, decode_clean=decode, write_png=write_png), patched(tilestore, OUT=out):
        got = ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))
        check('...it is made when asked for again', os.listdir(out) == [os.path.basename(got)], (got, os.listdir(out)))


def test_naming(ts, out):
    """Windows refuses to open a file in the moment it is given its name, and one window's square of the map stayed unsharp by
    that (2026-12-25). So nobody is told that a picture is there before it is over: not of a tile, nor of a tower's mask, which
    both windows ask for as its region is revealed."""
    def picture(raw, *place):
        return 8, 8, np.arange(8 * 8 * 4, dtype=np.uint8).tobytes()

    real = os.rename
    for what, ask in (('a tile', lambda: ts.path('surface', 0, 5, 3, 'TT_B', piece=(0, 0))), ('a tower\'s mask', lambda: ts.open_mask('surface', 1, 'A'))):
        named, over, got = threading.Event(), threading.Event(), []

        def slow(a, b):
            real(a, b)
            named.set()
            over.wait(5)
        with patched(tilestore.tiles, decode_clean=picture, decode_bntx=picture), patched(tilestore, OUT=out), patched(tilestore.os, rename=slow):
            both = [threading.Thread(target=lambda: got.append(ask())) for _ in range(2)]
            both[0].start()
            named.wait(5)
            both[1].start()
            both[1].join(0.2)
            early = len(got)
            over.set()
            for th in both:
                th.join(5)
        check(f'{what} that is just getting its name: nobody is sent to it before it has', early == 0 and len(got) == 2 and got[0] == got[1] and os.path.exists(got[0]), (early, got))

    # And on Windows itself: six requests for each new piece at the same moment, each opening what it gets as the server does.
    # (With the rename alone one in eight was refused, with os.replace one in seven.)
    start, opened, refused = threading.Barrier(6), [], []

    def window():
        for v in sorted(ts.variants[('S', 5, 3, 0)]):
            for k in range(16):
                start.wait(10)
                p = ts.path('sky', 0, 5, 3, v, piece=divmod(k, 4))
                try:
                    with open(p, 'rb') as f:
                        opened.append(f.read()[-8:-4] == b'IEND')
                except PermissionError:
                    refused.append(p)
    with patched(tilestore.tiles, decode_clean=picture), patched(tilestore, OUT=out):
        six = [threading.Thread(target=window) for _ in range(6)]
        for th in six:
            th.start()
        for th in six:
            th.join()
    check('six at once for each of 256 new pieces: every one can open its own, whole', len(opened) == 6 * 256 and all(opened) and not refused, (len(opened), len(refused)))
    check('...and no temporary file left', not any(n.endswith('.tmp') for n in os.listdir(out)))


def main():
    with scratch() as tmp:
        with open(os.path.join(tmp, 'tile_rules.json'), 'w') as f:
            json.dump({'tiles': RULES}, f)
        with patched(tilestore, CACHE=tmp):
            ts = tilestore.TileStore(FakeRomFS(NAMES))
        check('the table is read from the data folder', ts.rules == RULES)
        test_choose(ts)
        test_beside(ts)
        test_cleaned(ts)
        test_masks(ts)
        test_path(ts, os.path.join(tmp, 'vtiles'))
        test_threads(ts, os.path.join(tmp, 'vtiles2'))
        test_png(os.path.join(tmp, 'png'))
        test_race(ts, os.path.join(tmp, 'vtiles3'))
        test_naming(ts, os.path.join(tmp, 'vtiles4'))
        with patched(tilestore, CACHE=os.path.join(tmp, 'none')):
            bare = tilestore.TileStore(FakeRomFS(NAMES))
        check('no table: every tile by its own letters, nothing fails', bare.rules == {} and bare.choose(lambda n: False)['surface']['05-03'] != '')
    check('the data folder is put back', tilestore.CACHE == tilestore.t.DATA)


main()
done()
