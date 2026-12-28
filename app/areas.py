"""The game's map areas (the regions its Compendium names as common locations): which one a point lies in.

Ecosystem/FieldMapArea/<layer>.beco is a grid over the whole map, 10000 columns across x -5000..5000 and 8000 rows
down z -4000..4000, each row run-length coded: a 16-byte header (magic 0x00112233, row count, divisor, padding), one
u32 offset per row in 2-byte units from the end of the offsets, then (area number u16, run length u16) pairs. An area
number is an entry of the layer's Ecosystem/<layer>.ecocat (in Pack/Bootup), whose Area names a location
(MapArea_...), named in LocationMsg/Location.

  areas.py X Z [layer]     the area at that point
"""
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t      # noqa: E402

FILES = {'surface': 'Ground', 'sky': 'Sky', 'depths': 'MinusField'}
# The grid is the field, one unit a cell, not the map's picture (which shows 12,000 x 10,000): 22 of the game's own 23 labels of
# areas stand in their area then, and its live area changes where the grid does. Taken for the picture's size, as it was until
# 2026-12-25, 9 did: away from the middle of the map everything had a neighbour's name (docs/RESEARCH.md "The area on an icon's card").
X0, Z0, WIDTH, HEIGHT = -5000.0, -4000.0, 10000.0, 8000.0


class Areas:
    def __init__(self, romfs=None):
        r = romfs or t.RomFS()
        boot = t.sarc_files(r.read('Pack/Bootup.Nin_NX_NVN.pack.zs'))
        mals = t.sarc_files(r.read('Mals/USen.Product.142.sarc.zs'))
        loc = t.msbt(mals['LocationMsg/Location.msbt'])
        self.grids, self.names = {}, {}
        for layer, f in FILES.items():
            eco = t.byml(boot[f'Ecosystem/{f}.ecocat.byml'])
            names = {}
            for e in eco:
                key = e['Area'].split('/')[-1].split('.')[0]
                names[e['AreaNumber']] = loc.get(key, key)
            self.names[layer] = names
            self.grids[layer] = self._grid(r.read(f'Ecosystem/FieldMapArea/{f}.beco.zs'))

    @staticmethod
    def _grid(d):
        """(row starts into runs, run ends (cumulative), run values) per row."""
        rows = struct.unpack_from('<I', d, 4)[0]
        offs = np.frombuffer(d, '<u4', rows, 16).astype(np.int64)
        base = 16 + rows * 4
        runs = np.frombuffer(d, '<u2', (len(d) - base) // 2, base).reshape(-1, 2)
        starts = offs // 2                       # 2-byte units -> runs of 4 bytes
        ends = np.empty(len(runs), np.int64)
        for i in range(rows):
            a, b = starts[i], starts[i + 1] if i + 1 < rows else len(runs)
            ends[a:b] = np.cumsum(runs[a:b, 1])
        width = int(ends[starts[1] - 1]) if rows > 1 else int(ends[-1])
        return starts, ends, runs[:, 0].astype(np.int32), rows, width

    def at(self, layer, x, z):
        """The area's name at (x, z) on a layer, or None outside the map."""
        g = self.grids.get(layer)
        if g is None:
            return None
        starts, ends, vals, rows, width = g
        row = int((z - Z0) / HEIGHT * rows)
        col = int((x - X0) / WIDTH * width)
        if not (0 <= row < rows and 0 <= col < width):
            return None
        a, b = starts[row], starts[row + 1] if row + 1 < rows else len(vals)
        k = a + int(np.searchsorted(ends[a:b], col, side='right'))
        return self.names[layer].get(int(vals[min(k, b - 1)]))


if __name__ == '__main__':
    ar = Areas()
    print(ar.at(sys.argv[3] if len(sys.argv) > 3 else 'surface', float(sys.argv[1]), float(sys.argv[2])))
