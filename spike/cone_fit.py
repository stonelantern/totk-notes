"""The map's view cone, measured on the game's own map (docs/RESEARCH.md "The map's view cone"): from bursts of full-size screenshots
of the game's map (map_burst.py), one per camera heading, taken with the map's cursor moved away from Link so that his
arrow icon and its cone show (with the cursor on him the game draws only its reticle). Steps:
  1. the player's arrow in each shot (a dark yellow cluster: Link stands still, so the arrow's place is the same point of
     the world in every shot): the shots are shifted onto each other by it (the map pans as the cursor moves);
  2. the plain ground is the per-pixel median of the shifts (the cone covers a different sector in each);
  3. the fan's pivot and scale are fitted by least squares against the cone's own texture (Nt_MapFovy_00, from the game's
     layout archive: white, alpha 0 to 167 of 255), turned to each shot's heading (the camera's direction read from the game);
  4. for the fan pixels, the models of how the cone blends are compared by the rms of the colour they predict.

  cone_fit.py BURSTS_DIR [SHOTS]     BURSTS_DIR holds mean_NN.npy and burst.jsonl of map_burst.py; SHOTS the shots to use
                                     (default 1,2,3,4); the shot with Link nearest the bottom is left out of the fit
"""
import json
import math
import os
import struct
import sys
import zlib

import numpy as np

SPIKE = os.path.dirname(os.path.abspath(__file__))
CONE_TEXTURE = os.path.join(SPIKE, '..', 'cache', 'icons', 'Nt_MapFovy_00~s.png')


def read_png_alpha(path):
    """The alpha channel (0 to 1) of an 8-bit RGBA PNG."""
    d = open(path, 'rb').read()
    w, h, depth, ctype = struct.unpack('>IIBB', d[16:26])
    assert depth == 8 and ctype == 6 and d[28] == 0, 'an 8-bit RGBA PNG, not interlaced, is expected'
    i, idat = 8, b''
    while i < len(d):
        n = struct.unpack('>I', d[i:i + 4])[0]
        if d[i + 4:i + 8] == b'IDAT':
            idat += d[i + 8:i + 8 + n]
        i += 12 + n
    raw, stride = zlib.decompress(idat), w * 4
    out, prev, p = np.zeros((h, stride), np.int32), np.zeros(stride, np.int32), 0
    for y in range(h):
        f = raw[p]
        line = np.frombuffer(raw[p + 1:p + 1 + stride], np.uint8).astype(np.int32)
        p += 1 + stride
        cur = line.copy()
        if f == 1:
            for x in range(4, stride):
                cur[x] = (cur[x] + cur[x - 4]) & 255
        elif f == 2:
            cur = (line + prev) & 255
        elif f == 3:
            for x in range(stride):
                cur[x] = (cur[x] + (((cur[x - 4] if x >= 4 else 0) + prev[x]) >> 1)) & 255
        elif f == 4:
            for x in range(stride):
                a, b, c = (cur[x - 4] if x >= 4 else 0), prev[x], (prev[x - 4] if x >= 4 else 0)
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                cur[x] = (cur[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out[y], prev = cur, cur
    return out.reshape(h, w, 4)[:, :, 3].astype(np.float32) / 255.0


def arrow_centre(m):
    """The centre of the player's arrow in a shot: the dark yellow cluster (blue low, red and green high and close)."""
    R, G, B = m[:, :, 0], m[:, :, 1], m[:, :, 2]
    mask = (B < 40) & (G > 95) & (R > 100) & (np.abs(R - G) < 30)
    score = np.where(mask, R + G - 2 * B, -1e9)          # (the pale yellow of the camp skulls has a blue of about 90)
    score[:, :450] = -1e9             # the layer buttons at the left
    score[:260, :] = -1e9             # the header
    iy0, ix0 = np.unravel_index(np.argmax(score), score.shape)
    near = np.zeros_like(mask)
    near[max(0, iy0 - 45):iy0 + 45, max(0, ix0 - 45):ix0 + 45] = True
    ys, xs = np.nonzero(mask & near)
    return float(xs.mean()), float(ys.mean())


def template(shape, th, s, cx, cy, H, W):
    """The fan's alpha on an H x W grid: the texture (pointing up, its pivot at the bottom centre) turned clockwise by th,
    s screen pixels to a texture pixel, the pivot at (cx, cy)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    qx, qy = xx - cx, yy - cy
    u = 96 + (qx * math.cos(th) + qy * math.sin(th)) / s
    v = 192 - (qx * math.sin(th) - qy * math.cos(th)) / s
    ok = (u >= 0) & (u < 190.99) & (v >= 0) & (v < 190.99)
    u0, v0 = np.clip(u, 0, 189).astype(int), np.clip(v, 0, 189).astype(int)
    fu, fv = u - u0, v - v0
    val = (shape[v0, u0] * (1 - fu) * (1 - fv) + shape[v0, u0 + 1] * fu * (1 - fv)
           + shape[v0 + 1, u0] * (1 - fu) * fv + shape[v0 + 1, u0 + 1] * fu * fv)
    return np.where(ok, val, 0).astype(np.float32)


def main(folder, shots):
    shape = read_png_alpha(CONE_TEXTURE)
    means = {n: np.load(os.path.join(folder, f'mean_{n:02d}.npy')) for n in shots}
    cams = {}
    for line in open(os.path.join(folder, 'burst.jsonl')):
        j = json.loads(line)
        cams[j['n']] = j['camera']
    theta = {n: math.atan2(cams[n][0], -cams[n][1]) for n in shots}          # from north, clockwise
    P = {n: arrow_centre(means[n]) for n in shots}
    ref = shots[1] if len(shots) > 1 else shots[0]
    shifts = {n: (int(round(P[ref][1] - P[n][1])), int(round(P[ref][0] - P[n][0]))) for n in shots}
    print('arrow centres', {n: tuple(round(v, 1) for v in P[n]) for n in shots}, '\nshifts onto shot', ref, shifts)
    al = {n: np.roll(np.roll(means[n], shifts[n][0], axis=0), shifts[n][1], axis=1) for n in shots}
    ground = np.median(np.stack([al[n] for n in shots]), axis=0)
    cx, cy = int(round(P[ref][0])), int(round(P[ref][1]))
    y0, y1, x0, x1 = cy - 320, cy + 320, cx - 320, cx + 320
    al = {n: al[n][y0:y1, x0:x1] for n in shots}
    ground = ground[y0:y1, x0:x1]
    H, W, _ = ground.shape
    # the shot whose arrow was lowest on the screen has the header bar in the crop's bottom: left out
    use = [n for n in shots if P[n][1] < 1250]
    print('shots used in the fit:', use)
    dev = {n: (al[n] - ground).mean(axis=2) for n in use}
    best = None
    for s in np.arange(0.2, 2.41, 0.1):
        for dx in range(-14, 15, 2):
            for dy in range(-14, 15, 2):
                tm = {n: template(shape, theta[n], float(s), W // 2 + dx, H // 2 + dy, H, W) for n in use}
                xs = np.concatenate([tm[n][:300].ravel() for n in use])
                ys = np.concatenate([np.clip(dev[n][:300], -40, 40).ravel() for n in use])
                A = float((xs * ys).sum() / max(1e-9, (xs * xs).sum()))
                r = float(((ys - A * xs) ** 2).sum())
                if best is None or r < best[0]:
                    best = (r, float(s), dx, dy, A)
    print(f'fan fit: {best[1]:.1f} screen px per texture px, pivot {best[2]:+d}, {best[3]:+d} px from the arrow centre, '
          f'{best[4]:.1f} grey levels per unit of texture alpha')
    s, px, py = best[1], W // 2 + best[2], H // 2 + best[3]
    yy = np.mgrid[0:H, 0:W][0]
    Ts, Gs, Is = [], [], []
    for n in use:
        T = template(shape, theta[n], s, px, py, H, W)
        sel = (T > 0.03) & (yy < 300)
        ok = np.abs(al[n][sel] - ground[sel]).max(axis=1) < 45                  # the plain ground, not a contour or the reticle
        Ts.append(T[sel][ok])
        Gs.append(ground[sel][ok])
        Is.append(al[n][sel][ok])
    T, G, I = np.concatenate(Ts), np.concatenate(Gs), np.concatenate(Is)
    print(len(T), 'fan pixels; ground colour median', np.median(G, axis=0))
    lin = lambda v: (np.clip(v, 0, 255) / 255.0) ** 2.2
    rms = lambda pred: float(np.sqrt(((pred - I) ** 2).mean()))
    print('no cone at all: rms', round(rms(G), 2))
    print('the old formula (0.54 T^2.5, white over, sRGB): rms', round(rms(G + 0.54 * T[:, None] ** 2.5 * (255 - G)), 2))
    models = {
        'white over, sRGB, alpha = k T': (lambda k: G + (k * T[:, None]) * (255 - G), np.arange(0.01, 0.6, 0.005)),
        'white add, sRGB, + k T grey levels': (lambda k: G + k * 255 * T[:, None], np.arange(0.01, 0.6, 0.005)),
        'layout material: dest x (1 + k T), linear light': (lambda k: 255 * (lin(G) * (1 + k * T[:, None])) ** (1 / 2.2), np.arange(0.01, 3, 0.02)),
        'white add in linear light: + k T': (lambda k: 255 * (lin(G) + k * T[:, None]) ** (1 / 2.2), np.arange(0.005, 0.3, 0.002)),
    }
    models['dest x (1 + k T), sRGB']= (lambda k: np.clip(G * (1 + k * T[:, None]), 0, 255), np.arange(0.01, 1.5, 0.01))
    models['white over in linear light, alpha = k T'] = (
        lambda k: 255 * (lin(G) * (1 - k * T[:, None]) + k * T[:, None]) ** (1 / 2.2), np.arange(0.01, 1.0, 0.005))
    # a response that is not linear in the texture's alpha (the shape of the cone as drawn, not as stored)
    for p in (0.2, 0.3, 0.4, 0.5, 0.7, 1.5, 2.0):
        models[f'white over, sRGB, alpha = k T^{p}'] = (
            lambda k, p=p: G + (k * T[:, None] ** p) * (255 - G), np.arange(0.01, 0.8, 0.005))
    for name, (f, ks) in models.items():
        r, k = min((rms(f(k)), float(k)) for k in ks)
        print(f'{name:50s} rms {r:.2f} at k = {k:.3f}')
    # does the quad brighten where the texture's alpha is 0 (a light blend whose colour term is not zero there)?
    ones = np.ones_like(shape)
    for n in use:
        quad = template(ones, theta[n], s, px, py, H, W) > 0.99
        zero = quad & (template(shape, theta[n], s, px, py, H, W) < 0.004) & (yy < 300)
        far = ~quad & (yy < 300)
        sel = zero & (np.abs(al[n] - ground).max(axis=2) < 45)
        print(f'shot {n}: {int(sel.sum())} quad pixels with texture alpha 0: mean change {np.round((al[n][sel] - ground[sel]).mean(axis=0), 2) if sel.any() else None}')
    print('white-over alpha / T by channel (texture alpha above 0.2):')
    for c, name in enumerate('RGB'):
        sel = T > 0.2
        w = T[sel] * (255 - G[sel, c])
        print(f'  {name}: {float(((I[sel, c] - G[sel, c]) * w).sum() / (w * w).sum()):.3f}')


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1], [int(v) for v in (sys.argv[2] if len(sys.argv) == 3 else '1,2,3,4').split(',')])
