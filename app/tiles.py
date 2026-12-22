"""Map tiles: BNTX (ASTC, block-linear) -> RGBA via astc.dll -> PNG. Stdlib only besides the DLL."""
import ctypes
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
_dll = ctypes.CDLL(os.path.join(HERE, 'astc.dll'))
_dll.astc_decode_swizzled.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_char_p]

# BNTX format high byte -> ASTC block size
ASTC_BLOCKS = {0x2D: (4, 4), 0x2E: (5, 4), 0x2F: (5, 5), 0x30: (6, 5), 0x31: (6, 6), 0x32: (8, 5), 0x33: (8, 6),
               0x34: (8, 8), 0x35: (10, 5), 0x36: (10, 6), 0x37: (10, 8), 0x38: (10, 10), 0x39: (12, 10),
               0x3A: (12, 12)}


def _first_texture(data):
    """(format, width, height, block height log2, surface) of the first texture of a BNTX file."""
    i = data.find(b'BRTI')
    fmt, _, w, h = struct.unpack_from('<IIII', data, i + 0x1C)
    bh_log2 = struct.unpack_from('<I', data, i + 0x34)[0]
    return fmt, w, h, bh_log2, data[data.find(b'BRTD') + 0x10:]


def decode_bntx(data):
    """(width, height, RGBA bytes) of the first texture of a BNTX file."""
    fmt, w, h, bh_log2, surface = _first_texture(data)
    bw, bhh = ASTC_BLOCKS[fmt >> 8]
    srgb = (fmt & 0xFF) == 0x06
    out = ctypes.create_string_buffer(w * h * 4)
    if _dll.astc_decode_swizzled(surface, len(surface), w, h, bw, bhh, bh_log2, srgb, out) != 0:
        raise ValueError('texture data too short')
    return w, h, out.raw


_dll.unswizzle.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                           ctypes.c_char_p]
_dll.astc_decode_clean.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_char_p]
CLEAN_RIM = _dll.astc_clean_rim()      # the blocks around a tile that decode_clean's result depends on


def _square_blocks(data, like=None):
    """((format, blocks a side), the blocks' 16 bytes each row by row) of a square texture made of whole square blocks;
    None for any other. like: the format and blocks a side it must have."""
    fmt, w, h, bh_log2, surface = _first_texture(data)
    bw, bh = ASTC_BLOCKS.get(fmt >> 8, (0, 1))
    if w != h or bw != bh or w % bw or (like and like != (fmt, w // bw)):
        return None
    n = w // bw
    blocks = ctypes.create_string_buffer(n * n * 16)
    if n < CLEAN_RIM or _dll.unswizzle(surface, len(surface), n, n, 16, bh_log2, blocks) != 0:
        return None
    return (fmt, n), blocks.raw


def decode_clean(data, col, row, beside):
    """(width, height, RGBA buffer) of a map tile without the small squares that its compression leaves (the work is
    astc.c's astc_decode_clean; docs/RESEARCH.md "The small squares of the closest map"). col, row: the tile's place;
    beside: {(-1, -1): data, ...}, the tiles there are around it by their way from it: its squares go by theirs along
    the borders, so that two tiles meet as the inside of one does. None for a texture that is not made of whole square
    blocks (decode_bntx reads it)."""
    own = _square_blocks(data)
    if own is None:
        return None
    (fmt, n), blocks = own
    grids = {(0, 0): blocks}
    for way, other in beside.items():
        try:
            other = _square_blocks(other, own[0])
        except struct.error:                          # (nothing in it: a damaged file)
            other = None
        if other:
            grids[way] = other[1]
    line, rim = n * 16, CLEAN_RIM * 16
    window = []                          # the tile's blocks and CLEAN_RIM more on every side, zeros where there is none
    for y in range(-CLEAN_RIM, n + CLEAN_RIM):
        down, at = divmod(y, n)
        left, middle, right = (grids[(way, down)][at * line:(at + 1) * line] if (way, down) in grids else bytes(line)
                               for way in (-1, 0, 1))
        window += left[-rim:], middle, right[:rim]
    size = ASTC_BLOCKS[fmt >> 8][0]
    w = n * size
    out = ctypes.create_string_buffer(w * w * 4)
    srgb, odd = (fmt & 0xFF) == 0x06, (col + row) * n & 1
    if _dll.astc_decode_clean(b''.join(window), n, n, size, srgb, odd, out) != 0:
        return None
    return w, w, out


_dll.bc_decode.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_char_p]

# BNTX format high byte -> (kind, bytes per element); BC formats count 4x4 blocks as elements
PLAIN = {0x02: ('r8', 1), 0x07: ('rgb565', 2), 0x09: ('rg8', 2), 0x0B: ('rgba8', 4), 0x0C: ('bgra8', 4)}
BC = {0x1A: (1, 8), 0x1D: (4, 8), 0x1E: (5, 16)}


def bntx_textures(data):
    """[(name, format, width, height, mip 0 offset, block height log2, channel selector)] of a BNTX file."""
    cnt = struct.unpack_from('<I', data, 0x24)[0]
    arr = struct.unpack_from('<Q', data, 0x28)[0]
    out = []
    for i in range(cnt):
        bi = struct.unpack_from('<Q', data, arr + 8 * i)[0]
        fmt = struct.unpack_from('<I', data, bi + 0x1C)[0]
        w, h = struct.unpack_from('<II', data, bi + 0x24)
        bhl = struct.unpack_from('<I', data, bi + 0x34)[0]
        no = struct.unpack_from('<Q', data, bi + 0x60)[0]
        name = data[no + 2:no + 2 + struct.unpack_from('<H', data, no)[0]].decode('utf-8')
        mip0 = struct.unpack_from('<Q', data, struct.unpack_from('<Q', data, bi + 0x70)[0])[0]
        compsel = struct.unpack_from('<I', data, bi + 0x58)[0]
        out.append((name, fmt, w, h, mip0, bhl, compsel))
    return out


def apply_compsel(rgba, compsel):
    """Applies a texture's channel selector: what the GPU returns as R, G, B and A (one byte each, low byte first:
    0 zero, 1 one, 2-5 the decoded R, G, B, A). Single-channel UI textures use it: masks read (1, 1, 1, R), the cloud
    noise (R, R, R, 1)."""
    if compsel == 0x05040302:
        return rgba
    n = len(rgba) // 4
    src = [rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4]]
    out = bytearray(len(rgba))
    for k in range(4):
        sel = (compsel >> (8 * k)) & 0xFF
        out[k::4] = bytes(n) if sel == 0 else bytes([255]) * n if sel == 1 else src[sel - 2]
    return bytes(out)


def decode_texture(data, fmt, w, h, mip0, bhl):
    """RGBA8 bytes of one texture of a BNTX file; None for formats not handled."""
    surface = data[mip0:]
    hi = fmt >> 8
    out = ctypes.create_string_buffer(w * h * 4)
    if hi in ASTC_BLOCKS:
        bw, bh = ASTC_BLOCKS[hi]
        if _dll.astc_decode_swizzled(surface, len(surface), w, h, bw, bh, bhl, (fmt & 0xFF) == 0x06, out):
            return None
        return out.raw
    if hi in BC:
        kind, bpe = BC[hi]
        nx, ny = (w + 3) // 4, (h + 3) // 4
        lin = ctypes.create_string_buffer(nx * ny * bpe)
        if _dll.unswizzle(surface, len(surface), nx, ny, bpe, bhl, lin):
            return None
        _dll.bc_decode(lin, w, h, kind, out)
        return out.raw
    if hi in PLAIN:
        kind, bpe = PLAIN[hi]
        lin = ctypes.create_string_buffer(w * h * bpe)
        if _dll.unswizzle(surface, len(surface), w, h, bpe, bhl, lin):
            return None
        src = lin.raw
        px = bytearray(w * h * 4)
        if kind == 'rgba8':
            px[:] = src
        elif kind == 'bgra8':
            px[0::4], px[1::4], px[2::4], px[3::4] = src[2::4], src[1::4], src[0::4], src[3::4]
        elif kind == 'r8':
            px[0::4] = px[1::4] = px[2::4] = px[3::4] = src
        elif kind == 'rg8':
            px[0::4], px[1::4], px[3::4] = src[0::2], src[1::2], bytes([255]) * (w * h)
        else:
            return None
        return bytes(px)
    return None


# zlib's level for write_png: FAST for what is made in numbers or is large and read only on this computer (the map
# tiles, the temples' maps). Measured 2026-11-30 on 1.4.3 tiles: level 6 took 52 ms for an 840 px tile (334 kB), level 1
# 19 ms (449 kB); a 750 px piece 22 ms against 8 ms (116 against 183 kB). Bytes on the same computer cost nothing.
FAST = 1


def write_png(path, w, h, rgba, alpha=False, level=6):
    """RGBA bytes -> PNG (RGB unless alpha), compressed at zlib's level. The rows are made with numpy (a filter byte 0
    before each), 2 to 3 times faster than joining them in Python (3.5 against 8.6 ms for 840 px)."""
    import numpy as np
    bpp = 4 if alpha else 3
    a = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
    rows = np.zeros((h, w * bpp + 1), np.uint8)
    rows[:, 1:] = (a if alpha else a[:, :, :3]).reshape(h, w * bpp)
    raw, ct = rows.tobytes(), 6 if alpha else 2

    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))

    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ct, 0, 0, 0)))
        f.write(chunk(b'IDAT', zlib.compress(raw, level)))
        f.write(chunk(b'IEND', b''))
