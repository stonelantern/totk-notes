"""Measures the live sampler where it runs: the app's own server on the running game, with a page's stream open (the
feed reads the game only while one listens). Written for the sampler's rework of 2026-12-18 (docs/RESEARCH.md "The
live readings' two paces"); every number there was made with it.

  liveprof.py SCRATCH MODE SECONDS [WARM] [APP_DIR]

SCRATCH: the test server's own settings folder (server.scratch, as CLAUDE.md requires). MODE:
  cpu    the server process's CPU over SECONDS of steady state, the stream read by a separate curl process (whose own
         CPU is not counted), and how long each live_sample took;
  prof   the same, plus each reading's time by name (health._try and _slow called straight from live_sample; the
         wrappers add a little time of their own, so its total is a little above cpu's);
  cprof  the same, plus Python's profiler over the sampler alone (everything about twice as slow under it: read its
         shares, not its times).
WARM: seconds to let the start's searches finish before measuring (default 25). APP_DIR: the app/ folder to run,
this one unless given. A before and after is made by running it alternately on a checkout of the older commit
(git worktree add --detach FOLDER COMMIT) and on this one, with TOTK_NOTES_DATA set to this cache/ for the checkout,
three times each, and taking the median: single runs moved by about one point of a core (2026-12-18). With Link
standing still the stream sends about one reading a second; moving, one per frame the game draws. Two of it can
measure the before and the after side by side over the same moments (Link moving, which cannot be done the same
way twice): LIVEPROF_PORT gives each its own port, LIVEPROF_AT the moment (time.time()) both start measuring.
Prints one JSON report (and the profile, for cprof).
"""
import json
import os
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

SCRATCH, MODE, SECONDS = sys.argv[1], sys.argv[2], float(sys.argv[3])
WARM = float(sys.argv[4]) if len(sys.argv) > 4 else 25.0
APP = sys.argv[5] if len(sys.argv) > 5 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app')
PORT = int(os.environ.get('LIVEPROF_PORT', 8799))
AT = float(os.environ.get('LIVEPROF_AT', 0))
sys.path.insert(0, APP)
os.chdir(APP)

import server       # noqa: E402
import applog       # noqa: E402
import health       # noqa: E402
import livedata     # noqa: E402

server.scratch(SCRATCH)
applog.start(SCRATCH)
server.serve(PORT)
KEY = server.KEY

durations, with_pos, by_name, measuring = [], [0], {}, [False]
depth = threading.local()
real_sample = livedata.live_sample
import cProfile     # noqa: E402
PROF = cProfile.Profile() if MODE == 'cprof' else None


def timed_sample():
    t0 = time.perf_counter()
    if PROF is not None and measuring[0]:
        PROF.enable()
    s = real_sample()
    if PROF is not None and measuring[0]:
        PROF.disable()
    if measuring[0]:
        durations.append(time.perf_counter() - t0)
        with_pos[0] += bool(s.get('pos'))
    return s


livedata.live_sample = timed_sample

if MODE == 'prof':
    real_try, real_slow = health._try, livedata._slow

    def wrap(label, fn, *a):
        d = getattr(depth, 'n', 0)
        depth.n = d + 1
        t0 = time.perf_counter()
        try:
            return fn(*a)
        finally:
            depth.n = d
            if d == 0 and measuring[0]:
                e = by_name.setdefault(label, [0.0, 0])
                e[0] += time.perf_counter() - t0
                e[1] += 1

    health._try = lambda name, fn, default=None: wrap(name, real_try, name, fn, default)
    import inspect
    if len(inspect.signature(real_slow).parameters) > 3:
        livedata._slow = lambda name, fn, default=None, period=None, key=None: wrap(
            'slow:' + (key or name), real_slow, name, fn, default, period, key)
    else:           # (the sampler before 2026-12-18)
        livedata._slow = lambda name, fn, default=None: wrap('slow:' + name, real_slow, name, fn, default)


def get(path):
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', headers={'X-TotK-Key': KEY})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.read()


# The page asks for the progress first (the live readings of what is found need the save as their base).
deadline = time.time() + 180
while True:
    try:
        if get('/api/progress')[0] == 200:
            break
    except Exception:
        pass
    if time.time() > deadline:
        print(json.dumps({'error': 'no /api/progress'}))
        sys.exit(1)
    time.sleep(1)

out_file = os.path.join(SCRATCH, 'stream.txt')
wait = max(0.0, AT - time.time()) if AT else WARM
curl = subprocess.Popen([os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'curl.exe'), '-s', '-N',
                         '--max-time', str(int(wait + SECONDS + 10)), '-H', f'X-TotK-Key: {KEY}', '-o', out_file,
                         f'http://127.0.0.1:{PORT}/api/live/stream'])
time.sleep(max(0.0, AT - time.time()) if AT else wait)
size0 = os.path.getsize(out_file) if os.path.exists(out_file) else 0
with open(out_file, 'rb') as f:
    events0 = f.read().count(b'data: ')
measuring[0] = True
cpu0, wall0 = time.process_time(), time.perf_counter()
time.sleep(SECONDS)
cpu1, wall1 = time.process_time(), time.perf_counter()
measuring[0] = False
with open(out_file, 'rb') as f:
    data = f.read()
curl.kill()

wall = wall1 - wall0
ms = sorted(d * 1000 for d in durations)
report = {
    'app': APP, 'mode': MODE, 'seconds': round(wall, 1),
    'cpu_pct_of_core': round((cpu1 - cpu0) / wall * 100, 2),
    'samples_per_s': round(len(ms) / wall, 1),
    'with_link_pct': round(100 * with_pos[0] / max(1, len(ms)), 1),
    'sample_ms': {'median': round(statistics.median(ms), 3) if ms else None,
                  'mean': round(statistics.fmean(ms), 3) if ms else None,
                  'p95': round(ms[int(len(ms) * 0.95)], 3) if ms else None,
                  'max': round(ms[-1], 3) if ms else None},
    'sampler_pct_of_core': round(sum(ms) / 1000 / wall * 100, 2),
    'events_per_s': round((data.count(b'data: ') - events0) / wall, 1),
    'bytes_per_s': round((len(data) - size0) / wall),
}
if MODE == 'prof':
    report['by_name'] = {k: {'us_per_call': round(v[0] / v[1] * 1e6, 1), 'calls_per_s': round(v[1] / wall, 1),
                             'pct_of_core': round(v[0] / wall * 100, 2)}
                         for k, v in sorted(by_name.items(), key=lambda kv: -kv[1][0])}
print(json.dumps(report, indent=1))
if PROF is not None:
    import io
    import pstats
    buf = io.StringIO()
    st = pstats.Stats(PROF, stream=buf)
    st.sort_stats('tottime').print_stats(28)
    st.sort_stats('cumulative').print_stats(45)
    print(buf.getvalue())
sys.stdout.flush()
os._exit(0)
