"""Map tiles straight from the game's files, in the variant a save calls for, decoded the first time they are asked for
and kept in cache/vtiles/.

A tile (UI/Map/MainField/<layer>_<col>-<row>_<zoom>[_<letters>][_<A|B>[_<A|B>]].bntx.zs) is named as the game names
it, from its own table (cache/tile_rules.json, app/tilerules.py, UI/RelatedLocationListArray2): one F/T letter per
Skyview Tower over the tile, T once that tower has opened its map (IsOpenCannon.TowerNN), then the A/B parts: on the
ground, its ground flag's; in the sky, the ground flag's and then the sky flag's (the sky map shows the ground
through it), each _A once its flag is true (a Bool, or a BoolExp evaluated as the game does), else _B. That is the
Zora sludge, the Wind Temple's storm and the Rito bridge, the Gerudo pyramid, Great Sky Island's waters and the
storm over the Thunderhead Isles."""
import contextlib
import os
import re
import threading
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
import tiles      # noqa: E402
import totkfmt as t      # noqa: E402

CACHE = t.DATA
OUT = os.path.join(CACHE, 'vtiles')
LAYERS = {'surface': 'G', 'sky': 'S', 'depths': 'U'}
NAME_RE = re.compile(r'UI/Map/MainField/([GSU])_(\d\d)-(\d\d)_(\d\d)((?:_[FT]+)?(?:_[AB])?(?:_[AB])?)\.bntx\.zs$')
PIECES = 4         # zoom-0 tiles (3000 px) are also served as 4 x 4 pieces of 750 px
CLEANED = (0, 1)   # the zooms whose compression shows as small squares, decoded without them (tiles.decode_clean)
DECODES = 3        # game tiles decoded at once (path): a bound on memory, not a timing


class TileStore:
    def __init__(self, romfs=None):
        self.r = romfs or t.RomFS.shared()
        self.files = {}                       # (pre, col, row, zoom, suffix) -> romfs path
        names = defaultdict(set)
        for p in self.r.find('UI/Map/MainField/'):
            m = NAME_RE.match(p)
            if m:
                pre, col, row, zoom, suffix = m.groups()
                key = (pre, int(col), int(row), int(zoom))
                names[key].add(suffix.lstrip('_'))
                self.files[key + (suffix.lstrip('_'),)] = p
        # Whole tiles only: a suffix that another one extends is a partial layer.
        self.variants = {k: {s for s in v if not any(o != s and o.startswith(s + '_') for o in v)}
                         for k, v in names.items()}
        path = os.path.join(CACHE, 'tile_rules.json')
        import json
        self.rules = json.load(open(path))['tiles'] if os.path.exists(path) else {}
        self.lock = threading.Lock()          # (guards the two below and the open masks' making)
        self.decoded = {}                     # romfs path -> RGBA array, for cutting pieces (a few at a time)
        self.locks = {}                       # romfs path -> its own lock (path)
        self.decodes = threading.BoundedSemaphore(DECODES)
        self.placing = threading.Lock()       # (held while a finished picture gets its name: there, keep)

    def choose(self, flag):
        """{layer: {'cc-rr': suffix}} for a save; flag(name) -> bool. None: every tower open, every part A."""
        flag = flag or (lambda name: True)
        return {layer: {f'{col:02}-{row:02}': self.variant(pre, col, row, zoom, flag)
                        for p, col, row, zoom in self.variants if p == pre and zoom == 0}
                for layer, pre in LAYERS.items()}

    def told(self, pre, col, row):
        """What a tile's name tells, in its order: ([its towers' flags], F or T each; [its parts' flags], A or B)."""
        # The Depths' tiles have one variant: no towers, no parts.
        rule = self.rules.get(f'{col:02}-{row:02}', {}) if pre != 'U' else {}
        flags = rule.get('flags', [])
        # The ground's part first, then the sky's: the sky shows both, the ground its own.
        parts = [f for f, lay in flags if lay == 'G']
        if pre == 'S':
            parts += [f for f, lay in flags if lay == 'S']
        return [f'IsOpenCannon.{tw}' for tw in rule.get('towers', [])], parts

    def variant(self, pre, col, row, zoom, flag):
        """The suffix of the tile the game shows where flag(name) -> bool tells what is so."""
        towers, parts = self.told(pre, col, row)
        letters = ''.join('T' if flag(f) else 'F' for f in towers)
        name = '_'.join([letters] + ['A' if flag(f) else 'B' for f in parts]).strip('_')
        suffixes = self.variants[(pre, col, row, zoom)]
        if name not in suffixes:
            # Not the game's own (a tile whose zoom-0 file has fewer letters, G 11-06): its nearest.
            name = next((s for s in sorted(suffixes, key=len, reverse=True)
                         if s.split('_')[0] == letters[:len(s.split('_')[0])]), sorted(suffixes)[-1])
        return name

    def beside(self, pre, col, row, zoom, suffix):
        """{(-1, -1): romfs path, ...}: the tiles around one, by their way from it, as the game shows them beside this
        variant: what its name tells holds for them too, and what it does not tell is taken as open and after."""
        towers, parts = self.told(pre, col, row)
        letters, *rest = suffix.split('_')
        so = {f: x == 'T' for f, x in zip(towers, letters)}
        so.update((f, x == 'A') for f, x in zip(parts, rest))
        out = {}
        for way in ((c, r) for r in (-1, 0, 1) for c in (-1, 0, 1) if c or r):
            there = (pre, col + way[0], row + way[1], zoom)
            if there in self.variants:
                out[way] = self.files[there + (self.variant(*there, lambda f: so.get(f, True)),)]
        return out

    def decode(self, pre, col, row, zoom, suffix):
        """(width, height, RGBA) of a tile variant."""
        data = self.r.read(self.files[(pre, col, row, zoom, suffix)])
        if zoom in CLEANED:
            around = {}
            for way, p in self.beside(pre, col, row, zoom, suffix).items():
                # (a file that cannot be read fails for the tile it is, not for the eight around it: none there then)
                try:
                    around[way] = self.r.read(p)
                except (OSError, t.zstd.ZstdError):
                    pass
            cleaned = tiles.decode_clean(data, col, row, around)
            if cleaned:
                return cleaned
        return tiles.decode_bntx(data)

    def open_masks(self):
        """{tower: {col, row, w, h, sky: [tiles with a sky flag]}} and {tile: [its towers]}: where each Skyview Tower's
        region lies on the map. The game's own region masks (UI/Map/MainFieldOpenMask, the textures of its map-opening
        effect) are 135 pixels to a 1000-unit tile, and every one is exactly the size of the bounding box of the tiles
        that name its tower (checked for all 15, 2026-11-11), so it lies at that box's corner."""
        if getattr(self, '_masks', None) is None:
            boxes = {}
            for cr, r in self.rules.items():
                col, row = int(cr[:2]), int(cr[3:])
                for tw in r['towers']:
                    b = boxes.setdefault(tw, {'c0': col, 'r0': row, 'c1': col, 'r1': row, 'sky': []})
                    b['c0'], b['r0'], b['c1'], b['r1'] = min(b['c0'], col), min(b['r0'], row), max(b['c1'], col), max(b['r1'], row)
                    if any(lay == 'S' for _, lay in r['flags']):
                        b['sky'].append(cr)
            self._masks = ({tw: {'col': b['c0'], 'row': b['r0'], 'w': b['c1'] - b['c0'] + 1, 'h': b['r1'] - b['r0'] + 1,
                                 'sky': b['sky']} for tw, b in boxes.items()},
                           {cr: r['towers'] for cr, r in self.rules.items()})
        return self._masks

    def open_mask(self, layer, n, ab):
        """The PNG of a tower's region mask as the game has it (white, its alpha the region on the ground, the sky islands
        in the sky; the sky's come in _A and _B for the towers whose region has a sky story flag), cached. None if the
        game has no such file."""
        pre = LAYERS.get(layer)
        name = f'UI/Map/MainFieldOpenMask/{pre}_OpenMask_{n:02d}{"_" + ab if ab and pre == "S" else ""}.bntx.zs'
        if pre not in ('G', 'S') or name not in self.r.files:
            return None
        out = os.path.join(OUT, f'openmask_{pre}_{n:02d}{ab if pre == "S" else ""}.png')
        if not self.there(out):
            with self.lock:
                if self.there(out):          # (made while this one waited)
                    return out
                os.makedirs(OUT, exist_ok=True)
                self.keep(out, *tiles.decode_bntx(self.r.read(name)), alpha=True)
        return out

    def there(self, out):
        """Whether a picture is made, and can be opened to be sent (keep)."""
        with self.placing:
            return os.path.exists(out)

    def keep(self, out, w, h, px, **how):
        """Writes a picture (tiles.write_png) under a name of this thread's own, then gives it its own name, which nothing but a
        whole one has. Both windows ask for a new tile at once and each request makes a copy; Windows refuses to open a file in
        the moment it is given its name (0.08 ms on the median), so a request that saw it there already failed, and the square
        stayed unsharp in that window. So nobody looks while a name is given (placing), and a finished picture is never touched
        again: rename, which Windows refuses where there is one, and the second copy, the same picture, is thrown away. Of
        24,000 requests, six at the same moment for each new piece, 3,300 were refused with os.replace, 2,900 with the rename
        alone and none since (2026-12-25: docs/RESEARCH.md "Map tiles")."""
        tmp = f'{out}.{threading.get_ident()}.tmp'
        try:
            tiles.write_png(tmp, w, h, px, **how)
            with self.placing:
                os.rename(tmp, out)
        except OSError:
            # (one is there already; or this one could not be written, on a full disk, and no part of it is left behind)
            with contextlib.suppress(OSError):
                os.remove(tmp)
            if not self.there(out):
                raise
        return out

    def path(self, layer, zoom, col, row, suffix, piece=None):
        """The PNG of a tile variant (or of piece (i, j) of a zoom-0 tile), decoded from the game's file if not yet
        cached. None if the game has no such tile."""
        pre = LAYERS.get(layer)
        if (pre, col, row, zoom, suffix) not in self.files:
            # Not a variant at this zoom (or an old URL): the zoom's default, all surveyed and after.
            options = sorted(self.variants.get((pre, col, row, zoom), ()))
            if not options:
                return None
            suffix = options[-1]
        src = self.files[(pre, col, row, zoom, suffix)]
        name = os.path.basename(src)[:-len('.bntx.zs')]
        out = os.path.join(OUT, name + (f'-{piece[0]}-{piece[1]}' if piece else '') + '.png')
        if self.there(out):
            return out
        # One lock per tile of the game's, not one for all: the browser asks for six tiles at once, and decoding (astc.dll)
        # and compressing (zlib) let other threads run, so different tiles are made side by side; a tile's pieces wait for
        # its one decode. With the PNG level (tiles.FAST) it took 12 cold tiles of 840 px, asked six at a time as the
        # browser does, from 1.25 to about 0.55 s, 32 pieces of 750 px from 1.53 to about 0.66 s and 30 tiles of 300 px
        # from 0.47 to about 0.20 s (medians of 4 runs, 2026-11-30, the game running: docs/RESEARCH.md "Map tiles"). Taking
        # the small squares out (CLEANED) adds 0.1 to 0.2 s to the first two (2026-12-22).
        with self.lock:
            lock = self.locks.setdefault(src, threading.Lock())
        # (the lock only for the decode: a tile's 16 pieces are then compressed side by side, each into a file of its
        # own thread's before it takes its place, so that two asking for the same piece do not write one file)
        with lock:
            if self.there(out):
                return out
            os.makedirs(OUT, exist_ok=True)
            with self.lock:
                img = self.decoded.get(src)
            if img is None:
                # (at most DECODES at once: each zoom-0 tile is 36 MB decoded, and the 5 kept besides; audit 2026-11-30)
                with self.decodes:
                    w, h, px = self.decode(pre, col, row, zoom, suffix)
                img = np.frombuffer(px, np.uint8).reshape(h, w, 4)
                with self.lock:
                    if len(self.decoded) > 4:
                        self.decoded.clear()
                    self.decoded[src] = img
        if piece:
            step = img.shape[1] // PIECES
            i, j = piece
            img = np.ascontiguousarray(img[j * step:(j + 1) * step, i * step:(i + 1) * step])
        return self.keep(out, img.shape[1], img.shape[0], img.tobytes(), level=tiles.FAST)
