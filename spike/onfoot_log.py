"""Logs Link's position and the game's live stamina at about 54 readings a second for the on-foot measurements (docs/RESEARCH.md
"The on-foot route's numbers"; summarised by onfoot_stats.py). Needs stamaddr.json from stamina_find.py of the same run of
the game. F8 and F9 are markers the player may press at the start and end of a segment (read from the keyboard whatever
has the focus); the statistics do not depend on them. Runs until a file named STOP exists in ONFOOT_DIR (or the current
folder); writes onfoot.jsonl there. It starts the app's server on port 8799 with its prefs, layouts and guide files
redirected into that folder, so the user's own data is not touched.
"""
import ctypes
import json
import os
import struct
import sys
import time

SPIKE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SPIKE, '..', 'app'))
sys.path.insert(0, SPIKE)
os.chdir(os.path.join(SPIKE, '..', 'app'))
import server
import appstate  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402
import savefields  # noqa: E402

HERE = os.environ.get('ONFOOT_DIR', os.getcwd())      # (stamaddr.json in, onfoot.jsonl and the test server's files out)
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
h = savefields.h
ADDRS = json.load(open(os.path.join(HERE, 'stamaddr.json')))
user32 = ctypes.windll.user32
out = open(os.path.join(HERE, 'onfoot.jsonl'), 'a', buffering=1)
T0 = time.time()


def log(**kw):
    kw['t'] = round(time.time() - T0, 3)
    out.write(json.dumps(kw) + '\n')


def f32(a):
    b = L.proc.read(a, 4)
    return struct.unpack('<f', b)[0] if b else None


def down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


log(ev='start', addrs=ADDRS)
prev = (False, False)
n = 0
while not os.path.exists(os.path.join(HERE, 'STOP')):
    pos = L.position()
    st = [f32(a) for a in ADDRS]
    log(ev='s', p=pos and [round(v, 3) for v in pos], st=[None if v is None else round(v, 2) for v in st])
    k8, k9 = down(0x77), down(0x78)
    if k8 and not prev[0]:
        n += 1
        log(ev='F8', n=n)
    if k9 and not prev[1]:
        log(ev='F9')
    prev = (k8, k9)
    time.sleep(0.012)
log(ev='end')
