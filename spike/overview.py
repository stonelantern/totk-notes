"""Stitches one zoom level of a map layer into a single PNG and plots markers on it, to check that world
coordinates line up with the tiles. World x -6000..6000 and z -5000..5000 map onto the 12 x 10 tile grid.

  overview.py LAYER ZOOM [type ...]    e.g. overview.py surface 3 shrine tower
"""
import json
import os
import sys
import zlib
import struct

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
import tiles

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '..', 'cache')
COLS, ROWS = 12, 10
X0, Z0, SECTION = -6000.0, -5000.0, 1000.0
COLORS = {'shrine': (255, 220, 60), 'lightroot': (120, 255, 140), 'tower': (80, 200, 255), 'korok': (90, 200, 60),
          'bubbul': (255, 120, 40), 'cave': (200, 150, 255), 'well': (100, 160, 255), 'chest': (230, 180, 90),
          'location': (255, 255, 255), 'korok_carry': (60, 140, 40)}


def read_png_rgb(path):
    """Decodes the RGB PNGs tiles.write_png writes (8-bit RGB, filter 0 on every row)."""
    d = open(path, 'rb').read()
    w, h = struct.unpack_from('>II', d, 16)
    idat, i = b'', 8
    while i < len(d):
        n = struct.unpack_from('>I', d, i)[0]
        tag = d[i + 4:i + 8]
        if tag == b'IDAT':
            idat += d[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(idat)
    stride = w * 3
    return w, h, b''.join(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)] for y in range(h))


def main():
    layer, zoom, types = sys.argv[1], int(sys.argv[2]), sys.argv[3:] or ['shrine', 'lightroot', 'tower']
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
    from tilestore import TileStore
    store = TileStore()
    def tile_png(col, row):
        return store.path(layer, zoom, col, row, '')     # the finished state
    tw = read_png_rgb(tile_png(5, 5))[0]
    W, H = tw * COLS, tw * ROWS
    img = bytearray(W * H * 4)
    for row in range(ROWS):
        for col in range(COLS):
            p = tile_png(col, row)
            if not p:
                continue
            w, h, rgb = read_png_rgb(p)
            for y in range(h):
                for x in range(w):
                    o = ((row * tw + y) * W + col * tw + x) * 4
                    s = (y * w + x) * 3
                    img[o:o + 3] = rgb[s:s + 3]
                    img[o + 3] = 255
    scale = tw / SECTION
    markers = json.load(open(os.path.join(CACHE, 'markers.json'), encoding='utf-8'))['markers']
    n = 0
    for mk in markers:
        if mk['type'] not in types or mk['layer'] != layer:
            continue
        px, py = int((mk['pos'][0] - X0) * scale), int((mk['pos'][2] - Z0) * scale)
        c = COLORS.get(mk['type'], (255, 0, 0))
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if 0 <= px + dx < W and 0 <= py + dy < H:
                    o = ((py + dy) * W + px + dx) * 4
                    img[o:o + 4] = bytes((*c, 255))
        n += 1
    out = os.path.join(CACHE, f'overview_{layer}_{zoom}.png')
    tiles.write_png(out, W, H, bytes(img))
    print(f'{W}x{H}, {n} markers -> {out}')


if __name__ == '__main__':
    main()
