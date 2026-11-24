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


def decode_bntx(data):
    """(width, height, RGBA bytes) of the first texture of a BNTX file."""
    i = data.find(b'BRTI')
    fmt, _, w, h = struct.unpack_from('<IIII', data, i + 0x1C)
    bh_log2 = struct.unpack_from('<I', data, i + 0x34)[0]
    j = data.find(b'BRTD')
    surface = data[j + 0x10:]
    bw, bhh = ASTC_BLOCKS[fmt >> 8]
    srgb = (fmt & 0xFF) == 0x06
    out = ctypes.create_string_buffer(w * h * 4)
    if _dll.astc_decode_swizzled(surface, len(surface), w, h, bw, bhh, bh_log2, srgb, out) != 0:
        raise ValueError('texture data too short')
    return w, h, out.raw


_dll.unswizzle.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                           ctypes.c_char_p]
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


def write_png(path, w, h, rgba, alpha=False):
    """RGBA bytes -> PNG (RGB unless alpha)."""
    if alpha:
        rows, ct, bpp = rgba, 6, 4
    else:
        rgb = bytearray(w * h * 3)
        rgb[0::3] = rgba[0::4]
        rgb[1::3] = rgba[1::4]
        rgb[2::3] = rgba[2::4]
        rows, ct, bpp = bytes(rgb), 2, 3
    stride = w * bpp
    raw = b''.join(b'\0' + rows[y * stride:(y + 1) * stride] for y in range(h))

    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))

    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ct, 0, 0, 0)))
        f.write(chunk(b'IDAT', zlib.compress(raw, 6)))
        f.write(chunk(b'IEND', b''))
