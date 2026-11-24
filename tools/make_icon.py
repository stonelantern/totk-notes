"""Draws app/web/app.ico (and app.png), the app's icon: TotK Notes' own picture (no game art, as it ships with the program):
a glowing cyan diamond and a map pin on a dark round tile. The program, its windows and the page all use it (until
2026-11-24 the windows showed the game's Travel Medallion marker, made from the player's game files on the first run)."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
from appicon import SIZES, ico, png, resize, tile   # noqa: E402

N = 1024


def blur(a, k):
    for _ in range(k):
        a = (a + np.roll(a, 3, 0) + np.roll(a, -3, 0) + np.roll(a, 3, 1) + np.roll(a, -3, 1)) / 5
    return a


def draw():
    yy, xx = (np.mgrid[0:N, 0:N] + 0.5) / N - 0.5
    out = tile(N, (16, 30, 44), (4, 9, 15))
    # The diamond: a band between two squares turned 45 degrees.
    d = np.abs(xx) + np.abs(yy)
    ring = np.clip(1 - np.abs(d - 0.36) / 0.022, 0, 1)
    inner = np.clip(1 - np.abs(d - 0.30) / 0.008, 0, 1) * 0.6
    # The pin: a round head and a point below it, with a hole.
    head = np.hypot(xx, yy + 0.05) < 0.13
    tip = (yy > -0.05) & (yy < 0.20) & (np.abs(xx) < (0.20 - yy) * 0.52)
    hole = np.hypot(xx, yy + 0.05) < 0.05
    pin = (head | tip) & ~hole
    pin = np.clip(blur(pin.astype(float), 1), 0, 1)
    shape = np.maximum(ring, np.maximum(inner, pin))
    glow = np.clip(blur(shape, 14) * 1.8, 0, 1) * out[..., 3]
    cyan = np.array([0.30, 0.85, 1.0])
    out[..., :3] = np.clip(out[..., :3] + glow[..., None] * np.array([0.05, 0.40, 0.75]), 0, 1)
    for a, col in ((ring, cyan), (inner, cyan * 0.8), (pin, np.array([1.0, 0.86, 0.45]))):
        a = a[..., None] * out[..., 3:4]
        out[..., :3] = col * a + out[..., :3] * (1 - a)
    return out


if __name__ == '__main__':
    big = draw()
    images = {n: resize(big, n) for n in SIZES}
    with open(os.path.join(HERE, '..', 'app', 'web', 'app.ico'), 'wb') as f:
        f.write(ico(images))
    with open(os.path.join(HERE, '..', 'app', 'web', 'app.png'), 'wb') as f:
        f.write(png(images[256]))
    print('app/web/app.ico')
