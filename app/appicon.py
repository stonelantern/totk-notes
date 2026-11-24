"""The app's window icon, made on the first run from the game's own map icon pictures (cache/icons, written by
importer.py): the Travel Medallion's Zonai eye as the map's warp marker part draws it (PaMapIconWarpMarker_00: its
frame and core in the pane colour (0, 150, 255), a glow of the same in (0, 72, 255) added under them), on a dark round
tile. Written as cache/app.ico (PNG images at 16 to 256 pixels) and cache/app.png. The program file's own icon is not
this (that one ships with the program, so it carries no game picture): tools/app.ico, drawn for the app.

  appicon.py [OUT_DIR]
"""
import os
import struct
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t   # noqa: E402

SIZES = (16, 24, 32, 48, 64, 128, 256)
LINEAR = np.array([((c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in range(256)])


def read_png(path):
    """RGBA float array (0..1) of a PNG as this project writes them (8-bit RGB or RGBA, any filter)."""
    b = open(path, 'rb').read()
    w, h = struct.unpack('>II', b[16:24])
    bpp = 4 if b[25] == 6 else 3
    data, i = b'', 8
    while i < len(b):
        n = struct.unpack('>I', b[i:i + 4])[0]
        if b[i + 4:i + 8] == b'IDAT':
            data += b[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(data)
    stride = w * bpp
    out = np.zeros((h, stride), np.int32)
    prev = np.zeros(stride, np.int32)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = np.frombuffer(raw, np.uint8, stride, y * (stride + 1) + 1).astype(np.int32)
        cur = np.zeros(stride, np.int32)
        if f == 0:
            cur = line
        elif f == 2:
            cur = (line + prev) & 255
        else:
            for x in range(stride):
                a = cur[x - bpp] if x >= bpp else 0
                c = prev[x - bpp] if x >= bpp else 0
                up = prev[x]
                if f == 1:
                    v = a
                elif f == 3:
                    v = (a + up) // 2
                else:
                    pa, pb, pc = abs(up - c), abs(a - c), abs(a + up - 2 * c)
                    v = a if pa <= pb and pa <= pc else up if pb <= pc else c
                cur[x] = (line[x] + v) & 255
        out[y] = cur
        prev = cur
    img = out.reshape(h, w, bpp).astype(np.float64) / 255
    if bpp == 3:
        img = np.concatenate([img, np.ones((h, w, 1))], 2)
    return img


def resize(img, n):
    """Box-filtered (then bilinear) resize of a square RGBA image to n x n, premultiplied."""
    h = img.shape[0]
    pre = img.copy()
    pre[..., :3] *= pre[..., 3:4]
    while h >= 2 * n:
        pre = (pre[0::2, 0::2] + pre[1::2, 0::2] + pre[0::2, 1::2] + pre[1::2, 1::2]) / 4
        h //= 2
    ys = (np.arange(n) + 0.5) * h / n - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, h - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    fy = (ys - y0)[:, None, None]
    rows = pre[y0] * (1 - fy) + pre[y1] * fy
    xs = ys
    fx = (xs - y0)[None, :, None]
    out = rows[:, y0] * (1 - fx) + rows[:, y1] * fx
    a = np.maximum(out[..., 3:4], 1e-6)
    out[..., :3] /= a
    return out


def png(img):
    h, w = img.shape[:2]
    a = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    raw = b''.join(b'\0' + a[y].tobytes() for y in range(h))

    def ch(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))
    return (b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))


def ico(images):
    """An .ico of PNG images, {size: RGBA array}."""
    pngs = [(n, png(images[n])) for n in sorted(images)]
    head = struct.pack('<HHH', 0, 1, len(pngs))
    off = 6 + 16 * len(pngs)
    dirs, body = b'', b''
    for n, p in pngs:
        dirs += struct.pack('<BBBBHHII', n % 256, n % 256, 0, 0, 1, 32, len(p), off + len(body))
        body += p
    return head + dirs + body


def tile(n, inner, outer):
    """A round tile n pixels across: a vertical gradient from inner to outer colour (sRGB), with a soft rim."""
    yy, xx = np.mgrid[0:n, 0:n] + 0.5
    r = np.hypot(xx - n / 2, yy - n / 2) / (n / 2)
    t_ = (yy / n)[..., None]
    rgb = np.array(inner) / 255 * (1 - t_) + np.array(outer) / 255 * t_
    a = np.clip((1 - r) * n / 2, 0, 1)
    rim = np.clip(1 - abs(r - 0.93) * 18, 0, 1)[..., None] * 0.35
    rgb = rgb * (1 - rim) + np.array([0.35, 0.75, 1.0]) * rim
    return np.concatenate([rgb, a[..., None]], 2)


def over(dst, src):
    a = src[..., 3:4]
    out = dst.copy()
    out[..., :3] = src[..., :3] * a + dst[..., :3] * (1 - a)
    out[..., 3:4] = a + dst[..., 3:4] * (1 - a)
    return out


def add(dst, src, k=1.0):
    out = dst.copy()
    out[..., :3] = np.clip(dst[..., :3] + src[..., :3] * src[..., 3:4] * k, 0, 1)
    return out


def tinted(img, rgb, alpha=1.0):
    """The picture's alpha (its white shape) in a layout colour (linear rgb, written to sRGB)."""
    lin = np.array([LINEAR[c] for c in rgb])
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    out = np.zeros_like(img)
    out[..., :3] = srgb * img[..., :3]
    out[..., 3] = img[..., 3] * alpha
    return out


def make(icons_dir, n=256):
    core = read_png(os.path.join(icons_dir, 'DLC_WarpMarkerMapVer_005_1_Core~w.png'))
    frame = read_png(os.path.join(icons_dir, 'DLC_WarpMarkerMapVer_005_1_Frame~w.png'))
    s = int(n * 0.84)
    core, frame = resize(core, s), resize(frame, s)
    pad = (n - s) // 2
    place = lambda im: np.pad(im, ((pad, n - s - pad), (pad, n - s - pad), (0, 0)))
    core, frame = place(core), place(frame)
    out = tile(n, (14, 26, 38), (4, 8, 14))
    # The glow: the shapes blurred, added in the marker's glow colour.
    shape = np.maximum(core[..., 3], frame[..., 3])
    glow = shape.copy()
    for _ in range(int(n / 32)):
        glow = (glow + np.roll(glow, 2, 0) + np.roll(glow, -2, 0) + np.roll(glow, 2, 1) + np.roll(glow, -2, 1)) / 5
    g = np.zeros((n, n, 4))
    g[..., :3] = np.array([0.05, 0.45, 1.0])
    g[..., 3] = np.clip(glow * 1.6, 0, 1) * out[..., 3]
    out = add(out, g, 0.9)
    out = over(out, tinted(frame, (0, 150, 255), 0.95))
    out = over(out, tinted(core, (0, 150, 255), 0.95))
    # The white flash the marker's Loop pulses over them, at its softer level.
    out = add(out, np.concatenate([frame[..., :3], frame[..., 3:4] * 0.18], 2))
    out = add(out, np.concatenate([core[..., :3], core[..., 3:4] * 0.18], 2))
    return out


def main(out_dir=None):
    out_dir = out_dir or t.DATA
    big = make(os.path.join(out_dir, 'icons'))
    images = {n: (resize(big, n) if n < 256 else big) for n in SIZES}
    with open(os.path.join(out_dir, 'app.ico'), 'wb') as f:
        f.write(ico(images))
    with open(os.path.join(out_dir, 'app.png'), 'wb') as f:
        f.write(png(big))
    print('app icon ->', os.path.join(out_dir, 'app.ico'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
