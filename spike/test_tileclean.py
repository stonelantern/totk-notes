"""Checks the cleaning of the closest maps (tiles.decode_clean, astc.c's astc_decode_clean; docs/RESEARCH.md "The small
squares of the closest map") on made-up maps whose original is known: ground that changes slowly, thin dark lines, blocks
of one colour. They are compressed as the game's are, a mask between two rounded colours, and packed here bit by bit from
the ASTC specification, so what each block may become is known without asking the decoder.

  test_tileclean.py          runs every check; exit code 1 if one fails
"""
import functools
import hashlib
import struct
import threading

import numpy as np

from testkit import check, done
import tiles

# Kinds of block, by their mode's 11 bits (the specification's table of block modes), all with a mask of 4 levels: columns
# and rows of the mask, masks, parts, how two colours are stored (the endpoint mode: 8 as they are, 9 as one and the
# difference to the other), and the levels of each colour value, the most that the bits left can hold.
ONE_MASK = {'mode': 0b00001100110, 'grid': (8, 5), 'masks': 1, 'parts': 1, 'ends': 8, 'levels': 32}
TWO_MASKS = {'mode': 0b10110100010, 'grid': (7, 3), 'masks': 2, 'parts': 1, 'ends': 8, 'levels': 16}   # (the second: blue's)
FIFTHS = {'mode': 0b00100101000, 'grid': (7, 6), 'masks': 1, 'parts': 1, 'ends': 8, 'levels': 20}
TWO_PARTS = {'mode': 0b00101000010, 'grid': (6, 4), 'masks': 1, 'parts': 2, 'ends': (9, 8), 'levels': 16}
DIFFERENCE = {**ONE_MASK, 'ends': 9}
BLUE = 2


@functools.cache
def levels(kind_levels):
    """The values (0 to 255) that so many levels stand for, and how far each may be from what was meant: half the way to
    the next ones. 20 levels: one of five and two bits, by the specification's table; else bits alone."""
    if kind_levels == 20:
        v = np.array([value for value, _ in fifths()])
    else:
        bits = kind_levels.bit_length() - 1
        v = np.array([(q << 8 - bits) | (q >> 2 * bits - 8) for q in range(kind_levels)])
    gap = np.diff(v, prepend=2 * v[0] - v[1], append=2 * v[-1] - v[-2])
    return v, (gap[:-1] + gap[1:]) / 4


@functools.cache
def fifths():
    """The 20 levels, from the darkest: (value, (which of five, its two bits))."""
    out = []
    for five in range(5):
        for low in range(4):
            turned = 0x1FF if low & 1 else 0
            t = (five * 54 + (low >> 1) * 0b100001100) ^ turned
            out.append((turned & 0x80 | t >> 2, (five, low)))
    return sorted(out)


@functools.cache
def three_fifths():
    """{three numbers of 0 to 4: the 7 bits that hold them}, from the specification's way of reading those bits."""
    out = {}
    for q in range(128):
        bit = lambda i, n=1: q >> i & (1 << n) - 1
        if bit(1, 2) == 3 and bit(5, 2) == 0:
            three = (4, 4, bit(0) << 2 | (bit(4) & ~bit(0)) << 1 | bit(3) & ~bit(0))
        else:
            c = bit(3, 2) << 3 | (~bit(5, 2) & 3) << 1 | bit(0) if bit(1, 2) == 3 else bit(0, 5)
            three = (*((c >> 3, 4) if c & 7 == 5 else (c & 7, c >> 3)), 4 if bit(1, 2) == 3 else bit(5, 2))
        out.setdefault(three, q)
    return out


def packed(kind_levels, numbers):
    """Colour values (numbers of levels) as the specification packs them, the first in the lowest bits."""
    if kind_levels != 20:
        return sum(int(q) << i * (kind_levels.bit_length() - 1) for i, q in enumerate(numbers))
    v = 0
    for i in range(0, len(numbers), 3):
        five, low = zip(*(fifths()[q][1] for q in numbers[i:i + 3]))
        q = three_fifths()[five]
        v |= (low[0] | (q & 7) << 2 | low[1] << 5 | (q >> 3 & 3) << 7 | low[2] << 9 | q >> 5 << 11) << i // 3 * 13
    return v


def two_colors(kind, dark, ground, masks, pattern=0):
    """16 bytes: a block of dark and ground (numbers of levels, r g b; one after the other for each of its parts) mixed by
    its masks (rows of 0 dark to 3 ground). pattern: which of the specification's ways to cut a block in two."""
    points = [p for both in zip(*(np.ravel(m) for m in masks)) for p in both]
    if kind['parts'] == 1:
        v, start = kind['mode'] | kind['ends'] << 13, 17
    else:                                          # (3: each part has an endpoint mode of its own, 8 to 11 here)
        first, second = kind['ends']
        v, start = kind['mode'] | 1 << 11 | pattern << 13 | 3 << 23 | first - 8 << 27 | second - 8 << 126 - 2 * len(points), 29
    v |= packed(kind['levels'], [q for pair in zip(dark, ground) for q in pair]) << start
    for i, p in enumerate(points):                 # (the mask lies the other way round, from the last bit down)
        v |= (int(p) & 1) << 127 - 2 * i | (int(p) >> 1) << 126 - 2 * i
    if kind['masks'] == 2:
        v |= BLUE << 126 - 2 * len(points)
    return v.to_bytes(16, 'little')


def one_color(color):
    """16 bytes: a block of one colour, stored exactly."""
    v = 0b110111111100 | (1 << 52) - 1 << 12
    for i, c in enumerate((*color, 255)):
        v |= int(c) * 257 << 64 + 16 * i
    return v.to_bytes(16, 'little')


def shares(mask, size):
    """How much of the ground each texel of a block of size x size holds, of 64: the mask's points as the specification
    spreads them."""
    rows, cols = np.shape(mask)
    v = np.pad(np.array([0, 21, 43, 64])[np.asarray(mask)], ((0, 1), (0, 1)))
    at = (1024 + size // 2) // (size - 1) * np.arange(size)
    x, y = (at * (cols - 1) + 32) >> 6, (at * (rows - 1) + 32) >> 6
    fx, fy = (x & 15)[None, :], (y & 15)[:, None]
    both = (fx * fy + 8) >> 4
    point = lambda dy, dx: v[(y >> 4) + dy][:, (x >> 4) + dx]
    return (point(0, 0) * (16 - fx - fy + both) + point(0, 1) * (fx - both) + point(1, 0) * (fy - both) + point(1, 1) * both + 8) >> 4


def texture(blocks, size, fmt=None, wide=None):
    """A texture file as far as tiles.py reads one: n x n blocks (n, n, 16 bytes), in the graphics chip's own order."""
    n = len(blocks)
    around = (n * 16 + 63) // 64 * 4 * ((n + 15) // 16 * 16)
    numbered = np.zeros((around, 4), np.uint32)
    numbered[:, 0] = np.arange(around)
    order = np.zeros((n * n, 4), np.uint32)
    assert tiles._dll.unswizzle(numbered.tobytes(), around * 16, n, n, 16, 1, order.ctypes.data_as(tiles.ctypes.c_char_p)) == 0
    surface = np.zeros((around, 16), np.uint8)
    surface[order[:, 0]] = blocks.reshape(-1, 16)
    head = bytearray(0x40)
    head[8:12] = b'BRTI'
    struct.pack_into('<IIII', head, 8 + 0x1C, fmt or {12: 0x3A06, 8: 0x3406}[size], 0, wide or n * size, wide or n * size)
    struct.pack_into('<I', head, 8 + 0x34, 1)
    return bytes(head) + b'BRTD' + bytes(12) + surface.tobytes()


def picture(got):
    w, h, px = got
    return np.frombuffer(px, np.uint8).reshape(h, w, 4).astype(int)


class Map:
    """A made-up map of n x n blocks: what was meant (each texel, before the colours were rounded), the blocks' bytes, what
    they decode to by the specification, and how far each texel can be from what was meant."""
    def __init__(self, n, size, seed):
        g = np.random.default_rng(seed)
        self.n, self.size = n, size
        self.blocks = np.zeros((n, n, 16), np.uint8)
        self.meant, self.stored, self.room = (np.zeros((n, n, size, size, 3)) for _ in range(3))
        self.exact = np.zeros((n, n), bool)
        for y in range(n):
            for x in range(n):
                ground = np.array([118 + 14 * np.sin(x / 9) + 8 * np.sin(y / 11), 109 + 11 * np.sin(x / 10 + 1), 70 + 8 * np.sin(y / 8 + 2)])
                self.exact[y, x] = g.random() < 0.2
                if self.exact[y, x]:
                    self.meant[y, x] = self.stored[y, x] = c = np.rint(ground)
                    self.blocks[y, x] = np.frombuffer(one_color(c), np.uint8)
                    continue
                kind = g.choice([ONE_MASK, FIFTHS, TWO_MASKS], p=(0.5, 0.3, 0.2))
                cols, rows = kind['grid']
                masks = [np.full((rows, cols), 3) for _ in range(kind['masks'])]
                line = g.integers(6)            # a line down the block, one across it, or none
                if line == 0:
                    masks[0][:, g.integers(cols)] = 0
                elif line == 1:
                    masks[0][g.integers(rows)] = 0
                self.put(y, x, kind, ground * 0.4, ground, masks)

    def put(self, y, x, kind, dark, ground, masks):
        v, half = levels(kind['levels'])
        nearest = lambda c: np.abs(v[None, :] - np.asarray(c)[:, None]).argmin(1)
        a, b = nearest(dark), nearest(ground)
        u = np.stack([shares(masks[-1 if c == BLUE else 0], self.size) for c in range(3)], -1)
        self.blocks[y, x] = np.frombuffer(two_colors(kind, a, b, masks), np.uint8)
        self.meant[y, x] = dark * (1 - u / 64) + ground * (u / 64)
        self.stored[y, x] = ((v[a] * 256 + 128) * (64 - u) + (v[b] * 256 + 128) * u + 32) >> 14
        # (the mask is rounded as well: to half of one of its 3 steps)
        self.room[y, x] = half[a] * (1 - u / 64) + half[b] * (u / 64) + np.abs(v[b] - v[a]) / 6
        self.exact[y, x] = False

    def whole(self, a):
        """(n, n, size, size, 3) as one picture"""
        return a.swapaxes(1, 2).reshape(self.n * self.size, self.n * self.size, 3)

    def tile(self, col, row, n):
        """A tile of n x n blocks as a texture file."""
        return texture(self.blocks[row * n:(row + 1) * n, col * n:(col + 1) * n], self.size)

    def cleaned(self):
        return picture(tiles.decode_clean(texture(self.blocks, self.size), 0, 0, {}))[..., :3]


def beside(tile, col, row, across, down):
    """The tiles around one of a map of across x down tiles, as decode_clean takes them."""
    ways = [(c, r) for c in (-1, 0, 1) for r in (-1, 0, 1) if c or r]
    return {(c, r): tile(col + c, row + r) for c, r in ways if 0 <= col + c < across and 0 <= row + r < down}


def test_decoder(m):
    got = picture(tiles.decode_bntx(texture(m.blocks, m.size)))
    check(f'{m.size} x {m.size} texels: the plain decoder reads the blocks as the specification says', np.array_equal(got[..., :3], m.whole(m.stored))
          and (got[..., 3] == 255).all(), np.abs(got[..., :3] - m.whole(m.stored)).max())
    # Every kind of block there is, from random bytes (one in eleven is a real one, the others are refused): the same as
    # the decoder of 1.3.0 gave, which had been compared with ARM's astcenc bit by bit.
    if m.size == 12:
        seen, n = hashlib.sha256(), 128
        for high, (bw, bh) in tiles.ASTC_BLOCKS.items():
            data = hashlib.shake_256(bytes([high])).digest(n * n * 16)
            for low in (1, 6):
                w, h = n * bw - 3, n * bh - 2
                head = bytearray(0x40)
                head[8:12] = b'BRTI'
                struct.pack_into('<IIII', head, 8 + 0x1C, high << 8 | low, 0, w, h)
                struct.pack_into('<I', head, 8 + 0x34, 1)
                seen.update(tiles.decode_bntx(bytes(head) + b'BRTD' + bytes(12) + data)[2])
        check('...and every other kind as before it was made faster', seen.hexdigest() == RANDOM_BLOCKS, seen.hexdigest())


def test_one_block():
    """One rounded block by itself, with blocks stored exactly beside it."""
    true, black = np.array([61, 77, 94]), np.array([29, 45, 37])              # (two colours that every kind rounds)
    for kind, name in ((ONE_MASK, 'one mask: '), (TWO_MASKS, 'two masks: '), (FIFTHS, 'colours in fifths: ')):
        cols, rows = kind['grid']
        v, half = levels(kind['levels'])
        full = np.full((rows, cols), 3)

        def among(dark, ground, mask, left, right, above, below):
            """What it becomes, what is stored, and how much of the ground each colour of each texel holds. Its mask is for
            red and green; with a second one, blue is all ground."""
            m = Map(3, 12, 1)
            m.blocks[:] = 0                                # (nothing there)
            for (y, x), color in zip(((1, 0), (1, 2), (0, 1), (2, 1)), (left, right, above, below)):
                if color is not None:
                    m.blocks[y, x] = np.frombuffer(one_color(color), np.uint8)
            masks = [mask, full][:kind['masks']]
            m.put(1, 1, kind, dark, ground, masks)
            m.blocks = np.pad(m.blocks, ((2, 2), (2, 2), (0, 0)))
            got = picture(tiles.decode_clean(texture(m.blocks, 12), 0, 0, {}))[3 * 12:4 * 12, 3 * 12:4 * 12, :3]
            return got, m.stored[1, 1], np.stack([shares(masks[-1 if c == BLUE else 0], 12) for c in range(3)], -1) / 64

        line = full.copy()
        line[rows // 2, 2:-2] = 0                          # (inside the block: it reaches none of its edges)
        got, stored, u = among(black, true, line, true, true, true, true)
        off = stored[0, 0] - true
        # Its ground is as far off as its rounding made it; of its dark colour the neighbours tell nothing. So each texel
        # moves by as much of the ground as it holds, each colour by its own mask.
        check(name + 'a rounded block among exact ones takes their colour, and a line inside it stays', np.abs(off).max() >= 4
              and u.min() <= 0.25 and np.abs(got - (stored - off * u)).max() <= 1, (off, np.abs(got - (stored - off * u)).max((0, 1))))
        if kind is ONE_MASK:
            for way, mask, sides in (('left to right', np.tile([0, 0, 0, 1, 2, 3, 3, 3], (5, 1)), (black, true, None, None)),
                                     ('top to bottom', np.repeat([0, 0, 1, 3, 3], 8).reshape(5, 8), (None, None, black, true))):
                got, stored, u = among(black, true, mask, *sides)
                want = black * (1 - u) + true * u
                check(name + f'one that goes from one colour to another, {way}, meets each on its own side', np.abs(stored - want).max() >= 3
                      and np.abs(got - want).max() <= 1, (np.abs(stored - want).max(), np.abs(got - want).max()))
        some = np.array([5, 6, 9] if kind['levels'] == 32 else [4, 5, 6])       # (levels as far from the one below as above)
        ground, reach = v[some], half[some]
        got, stored, u = among(ground, ground, full, *[np.rint(ground + reach + 1)] * 4)
        check(name + 'one a little further off than its rounding explains goes as far as that and no further',
              (np.abs(got - stored - reach) <= 0.5).all(), ((got - stored).min((0, 1)) - reach, (got - stored).max((0, 1)) - reach))
        got, stored, u = among(black, true, line, *[true + (70, 0, 0)] * 4)
        check(name + 'one that is really of another colour stays as it is stored', np.array_equal(got, stored), np.abs(got - stored).max())


def test_difference():
    """A colour stored as another one and the difference to it: the value of the difference holds the other's top bit, so
    its next level can be another colour by 128, which is no rounding."""
    v, _ = levels(32)
    base, diff = np.array([17, 19, 23]), np.array([15, 1, 0])
    signed = (v[diff] >> 1 & 63) - (v[diff] >> 1 & 32) * 2
    stored = (v[base] >> 1 | v[diff] & 128) + signed
    # Red is stored as 70 - 3; the next level of the difference would make it 200. By its real rounding it is 67 +- 2.
    m = Map(5, 12, 1)
    m.blocks[:, :] = np.frombuffer(one_color(stored + (20, 0, 0)), np.uint8)
    m.blocks[2, 2] = np.frombuffer(two_colors(DIFFERENCE, base, diff, [np.full((5, 8), 3)]), np.uint8)
    at = np.s_[24:36, 24:36, :3]
    data = texture(m.blocks, 12)
    plain, got = picture(tiles.decode_bntx(data))[at], picture(tiles.decode_clean(data, 0, 0, {}))[at]
    check('a colour stored as a difference: read as the specification says', signed.tolist() == [-3, 4, 0] and (plain == stored).all(), (stored, plain[0, 0]))
    check('...and its rounding is the difference\'s own, not that of the bit it carries for the other', (got == stored).all(), got[0, 0] - stored)


def test_swapped():
    """Two colours stored the other way round, the brighter one first: by the specification that says to swap them and to
    mix the blue into the red and the green, half and half, which halves their rounding with it."""
    v, half = levels(32)
    bright, dark = np.array([20, 17, 12]), np.array([19, 17, 12])
    mixed = lambda c: np.array([(c[0] + c[BLUE]) / 2, (c[1] + c[BLUE]) / 2, c[BLUE]])
    stored, room = np.floor(mixed(v[bright])), mixed(half[bright])
    for name, off, want in (('a colour stored the other way round takes its neighbours\'', np.array([-3, 2, 3]), np.array([-3, 2, 3])),
                            ('...and goes no further than its rounding', np.rint(room + 1), room)):
        m = Map(5, 12, 1)
        m.blocks[:, :] = np.frombuffer(one_color(stored + off), np.uint8)
        m.blocks[2, 2] = np.frombuffer(two_colors(ONE_MASK, bright, dark, [np.full((5, 8), 3)]), np.uint8)
        at, data = np.s_[24:36, 24:36, :3], texture(m.blocks, 12)
        plain, got = picture(tiles.decode_bntx(data))[at], picture(tiles.decode_clean(data, 0, 0, {}))[at]
        check(name, (plain == stored).all() and np.abs(got - stored - want).max() <= 1, (stored, plain[0, 0], got[6, 6], want))


def test_two_parts():
    """Blocks cut in two parts, each with colours of its own and its own way to store them. The first one's are a colour
    and the difference to the other one, which stores it in halves: it rounds half as much as the second one's."""
    v, half = levels(16)
    first, second = lambda q: (v[q] >> 1, half[q] / 2), lambda q: (v[q], half[q])
    block = lambda p, q, pattern: np.frombuffer(two_colors(TWO_PARTS, [*p, *q], [0, 0, 0, *q], [np.zeros((4, 6), int)], pattern), np.uint8)
    # Which way each pattern cuts: seen in blocks whose one part is black and the other white.
    every = np.array([block([0] * 3, [15] * 3, i) for i in range(1024)]).reshape(32, 32, 16)
    white = picture(tiles.decode_bntx(texture(every, 12)))[..., 0].reshape(32, 12, 32, 12).swapaxes(1, 2).reshape(1024, 12, 12) > 0
    upright = [i for i, p in enumerate(white) if (p == p[0]).all() and not p[0, :4].any() and p[0, 8:].all()][0]
    # Two such blocks side by side, with blocks stored exactly at their ends: the outer parts go to those, and the inner
    # ones, of the same colour, have nowhere to go.
    left, inner, right = np.array([9, 11, 8]), np.array([6, 5, 7]), np.array([6, 4, 5])
    (a, room_a), (m, _), (b, room_b), ways = first(left), second(inner), second(right), np.array([1, -1, 1])
    cut = white[upright, 0].argmax()
    parts = lambda *four: np.repeat(np.array(four), [cut, 12 - cut, cut, 12 - cut], 0)[None]

    def between(off_a, off_b):
        around = Map(6, 12, 1)
        around.blocks[:] = 0
        around.blocks[2, 1], around.blocks[2, 4] = (np.frombuffer(one_color(c), np.uint8) for c in (a + off_a, b + off_b))
        around.blocks[2, 2], around.blocks[2, 3] = block(left, inner, upright), block(2 * inner, right, upright)
        data = texture(around.blocks, 12)
        return [picture(f)[24:36, 24:48, :3] for f in (tiles.decode_bntx(data), tiles.decode_clean(data, 0, 0, {}))]

    plain, got = between(3 * ways, 6 * ways)
    check('two parts: the plain decoder reads them as the specification says', (plain == parts(a, m, m, b)).all(), plain[0, ::6])
    want = parts(a + 3 * ways, m, m, b + 6 * ways)
    check('two parts: each goes by its own neighbours', np.abs(got - want).max() <= 1, np.abs(got - want).max((0, 2)))
    plain, got = between(np.rint(room_a + 1.6) * ways, np.rint(room_b + 1.6) * ways)
    far, room = np.abs(got - plain), parts(room_a, 0 * m, 0 * m, room_b)
    check('two parts: ...each as far as its own rounding and no further', (np.abs(far - room) <= 0.5).all(), (far.max((0, 2)), room[0].max(-1)))


def test_map(m):
    name = f'{m.size} x {m.size} texels: '
    got, stored, meant, room = m.cleaned(), m.whole(m.stored), m.whole(m.meant), m.whole(m.room)
    check(name + 'no texel goes further than its block\'s rounding', (np.abs(got - stored) <= room + 0.5).all(), (np.abs(got - stored) - room).max())
    exact = np.repeat(np.repeat(m.exact, m.size, 0), m.size, 1)
    check(name + 'what is stored exactly stays as it is', exact.any() and np.array_equal(got[exact], stored[exact]))
    ground = ~exact & (m.whole(np.repeat(m.meant.max((2, 3), keepdims=True), m.size, 2).repeat(m.size, 3)) - meant < 1).all(-1)
    before, after = (np.sqrt(((a - meant)[ground] ** 2).mean()) for a in (stored, got))
    check(name + 'the rounded ground comes nearer to what was meant, by a third or more', after < before * 2 / 3, (before, after))

    def steps(a):
        """The share of the blocks' edges, even along both sides in the original, that show: a step of 3 levels or more."""
        seen = []
        for p, q in ((a, meant), (a.swapaxes(0, 1), meant.swapaxes(0, 1))):
            e = np.arange(m.size, len(a), m.size)
            along = lambda b, x: b[:, x].reshape(m.n, m.size, len(e), 3)
            even = np.logical_and(*(np.ptp(along(q, x), axis=1).max(-1) < 1 for x in (e - 1, e)))
            seen.append((np.abs(np.median(along(p, e) - along(p, e - 1), axis=1)).max(-1) >= 3)[even])
        return np.concatenate(seen).mean()
    before, after = steps(stored), steps(got)
    check(name + 'of the steps one can see at the blocks\' edges fewer than one in five is left', before > 0.5
          and after < before / 5, (before, after))


def test_tiles(m, n):
    """Tiles of n x n blocks cleaned one by one against the whole map cleaned at once."""
    name = f'tiles of {n} x {n} blocks: '
    across = m.n // n
    tile = lambda col, row: m.tile(col, row, n)
    whole, got, alone = m.cleaned(), {}, {}
    for col in range(across):
        for row in range(across):
            got[(col, row)] = picture(tiles.decode_clean(tile(col, row), col, row, beside(tile, col, row, across, across)))[..., :3]
            alone[(col, row)] = picture(tiles.decode_clean(tile(col, row), col, row, {}))[..., :3]
    px = n * m.size
    part = {(col, row): whole[row * px:(row + 1) * px, col * px:(col + 1) * px] for col, row in got}
    check(name + 'cleaned one by one they are the whole map cleaned at once, texel for texel', all(np.array_equal(got[k], part[k]) for k in got),
          {k: int((got[k] != part[k]).any(-1).sum()) for k in got})
    check(name + '...which takes the tiles around them', not any(np.array_equal(alone[k], part[k]) for k in got))
    around = beside(tile, 1, 1, across, across)
    others = {(1, 0): texture(m.blocks[:n, :n], m.size, fmt=0x3806, wide=n * 10),       # as many blocks, of 10 x 10 texels
              (0, 1): texture(m.blocks[:n + 1, :n + 1], m.size),                        # a tile of another size
              (-1, 0): around[(-1, 0)][:200],                                           # one cut short
              (0, -1): b''}                                                             # an empty file
    around.update(others)
    some = {k: d for k, d in around.items() if k not in others}
    check(name + 'one of another make, cut short or empty beside it counts as none', np.array_equal(
        picture(tiles.decode_clean(tile(1, 1), 1, 1, around)), picture(tiles.decode_clean(tile(1, 1), 1, 1, some))))
    wrong = []

    def again(k):
        for _ in range(6):
            a = picture(tiles.decode_clean(tile(*k), *k, beside(tile, *k, across, across)))[..., :3]
            if not np.array_equal(a, got[k]):
                wrong.append(k)
    threads = [threading.Thread(target=again, args=(k,)) for k in got]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    check(name + 'many at once: each the same as alone', not wrong, wrong)


def test_others():
    m = Map(6, 12, 3)
    check('a texture that is not made of whole blocks is left to the plain decoder', tiles.decode_clean(texture(m.blocks, 12, wide=70), 0, 0, {}) is None)
    check('...one of other blocks too', tiles.decode_clean(texture(m.blocks, 12, fmt=0x3906), 0, 0, {}) is None)
    check('...and one too small to have a border of its own', tiles.decode_clean(texture(m.blocks[:4, :4], 12), 0, 0, {}) is None)
    m.blocks[2, 3] = 0                            # two blocks that cannot be read: no mode, and a color past white
    m.blocks[4, 4] = np.frombuffer((0b1111111100).to_bytes(16, 'little'), np.uint8)
    plain, got = picture(tiles.decode_bntx(texture(m.blocks, 12))), picture(tiles.decode_clean(texture(m.blocks, 12), 0, 0, {}))
    for y, x in ((2, 3), (4, 4)):
        at = np.s_[y * 12:y * 12 + 12, x * 12:x * 12 + 12]
        check('a block that cannot be read shows as the plain decoder shows it', (plain[at] == (255, 0, 255, 255)).all() and np.array_equal(plain[at], got[at]))


RANDOM_BLOCKS = '134f55722d1b49a66b31163aa38a3f11bb5da750ff7d23a5bb02dbb8b28a6ed1'


def main():
    close, next_ = Map(36, 12, 7), Map(27, 8, 8)
    test_decoder(close)
    test_decoder(next_)
    test_one_block()
    test_difference()
    test_swapped()
    test_two_parts()
    test_map(close)
    test_map(next_)
    test_tiles(close, 12)
    test_tiles(next_, 9)
    test_others()


main()
done()
