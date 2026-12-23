"""Records the game's map for the view cone's measurement (cone_fit.py, docs/RESEARCH.md "The map's view cone"): at each F8 (read
from the keyboard whatever has the focus) it grabs full-size frames of the game window for BURST seconds (default 8) and
saves their per-pixel mean as mean_NN.npy (and the spread as std_NN.npy), with Link's position and the camera's direction
in burst.jsonl, in MAPBURST_DIR or the current folder. Averaging a burst removes the map's idle animation (a glow ring that
pulses round the screen's centre, the icons' pulses), which changes a single frame by far more than the cone does.
Use: Link standing still, the map open with its cursor moved away from him (with the cursor on him the game draws only its
reticle), the map not touched for the burst; the camera turned to another heading between shots. Runs until a file named
STOP exists there. It starts the app's server on port 8799 with its prefs, layouts and guide files redirected into that
folder, so the user's own data is not touched.
"""
import ctypes
import ctypes.wintypes
import json
import os
import sys
import time

import numpy as np

SPIKE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SPIKE, '..', 'app'))
sys.path.insert(0, SPIKE)
os.chdir(os.path.join(SPIKE, '..', 'app'))
import server
import appstate  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402

BURST = float(os.environ.get('BURST', '8'))
HERE = os.environ.get('MAPBURST_DIR', os.getcwd())
appstate.PREFS_FILE = os.path.join(HERE, 'prefs.json')
appstate.LAYOUTS_FILE = os.path.join(HERE, 'layouts.json')
appstate.GUIDE_FILE = os.path.join(HERE, 'guide.json')
appstate.VOICE_FILE = os.path.join(HERE, 'voice.json')         # (Link moved by a script finds no memory for the player)
server.serve(8799)
for _ in range(40):
    if livedata.live_sample().get('pos'):
        break
    time.sleep(0.5)
L = livegame.LIVE
user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
OUT = HERE
os.makedirs(OUT, exist_ok=True)
log = open(os.path.join(HERE, 'burst.jsonl'), 'a', buffering=1)


def game_rect(pid):
    found = []
    cb = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def each(hwnd, _):
        p = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            r = ctypes.wintypes.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(r))
            pt = ctypes.wintypes.POINT(0, 0)
            user32.ClientToScreen(hwnd, ctypes.byref(pt))
            if r.right > 300 and r.bottom > 300:
                found.append((pt.x, pt.y, r.right, r.bottom))
        return True
    user32.EnumWindows(cb(each), 0)
    return max(found, key=lambda f: f[2] * f[3]) if found else None


class BMI(ctypes.Structure):
    _fields_ = [('size', ctypes.c_uint32), ('w', ctypes.c_int32), ('h', ctypes.c_int32), ('planes', ctypes.c_uint16),
                ('bits', ctypes.c_uint16), ('comp', ctypes.c_uint32), ('img', ctypes.c_uint32), ('xp', ctypes.c_int32),
                ('yp', ctypes.c_int32), ('used', ctypes.c_uint32), ('imp', ctypes.c_uint32)]


def grab(rect):
    x, y, w, h = rect
    sdc = user32.GetDC(0)
    mdc = gdi32.CreateCompatibleDC(sdc)
    bmp = gdi32.CreateCompatibleBitmap(sdc, w, h)
    old = gdi32.SelectObject(mdc, bmp)
    gdi32.BitBlt(mdc, 0, 0, w, h, sdc, x, y, 0x00CC0020 | 0x40000000)
    bmi = BMI(ctypes.sizeof(BMI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    gdi32.SelectObject(mdc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(0, sdc)
    return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3][:, :, ::-1]


def down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


rect = game_rect(L.pid)
print('window', rect, 'burst', BURST, flush=True)
n, prev = 0, False
while not os.path.exists(os.path.join(HERE, 'STOP')):
    k = down(0x77)
    if k and not prev:
        pos = L.position()
        cam = L.camera(pos) if pos else None
        acc = np.zeros((rect[3], rect[2], 3), np.float32)
        sq = np.zeros((rect[3], rect[2], 3), np.float32)
        t0, frames = time.time(), 0
        while time.time() - t0 < BURST:
            a = grab(rect).astype(np.float32)
            acc += a
            sq += a * a
            frames += 1
        mean = acc / frames
        std = np.sqrt(np.maximum(sq / frames - mean * mean, 0))
        n += 1
        np.save(os.path.join(OUT, f'mean_{n:02d}.npy'), mean)
        np.save(os.path.join(OUT, f'std_{n:02d}.npy'), std.astype(np.float16))
        log.write(json.dumps({'n': n, 'pos': pos, 'camera': cam, 'frames': frames, 'secs': round(time.time() - t0, 1)}) + '\n')
        print('burst', n, frames, 'frames', pos, cam, flush=True)
    prev = k
    time.sleep(0.03)
