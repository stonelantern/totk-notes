"""The page's load order, tried on the real page: a test server whose scripts after main.js are held back, the Nth of
them by N x HOLD seconds, so each moment between two scripts arriving lasts HOLD seconds while the ones already there
run (their frames, the server's replies, the live stream). A callback that reaches a name of a script not come yet
throws then, as it does on a slow start; on a normal one that moment lasts milliseconds and the error shows now and then
(2026-12-22: the page stopped on "The map's data did not load: COMPACT is not defined", main() reaching notes.js; the
frames threw on focusActive, the live stream's handler on sessionWatch). A research check, not one of run_tests.py's:
it needs a browser and the app's data.

  loadorder.py SCRATCH [PORT] [HOLD]       (defaults: 8789, 1.0 s)

It serves a copy of app/web made in SCRATCH, with one script put before the others that runs requestAnimationFrame on a
timer (a hidden browser pane draws no frames otherwise), and keeps the server's prefs, guide, layouts and log there
(server.py --scratch). Open the address it prints in the browser pane, wait until the last script has come (it says
when), then read the console: every error there is such a callback. Set TOTK_NOTES_DATA to a copy of cache/ as for
run_tests.py. The app's own files are not changed: a SCRATCH inside the repository is refused, and a web/ in it that
this script did not make is not replaced. With HOLD 1 s the last script runs about 31 s after the page asks for it (the
browser opens six connections at a time, so the held scripts queue); over about 1.5 s main.js's PAGE_WAIT_MS (a
minute) runs out first, and the page stops on its card saying that a script did not come.
"""
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import server  # noqa: E402

FRAMES = ("'use strict';\n// (spike/loadorder.py: frames on a timer, so that a hidden browser pane draws them too)\n"
          "window.requestAnimationFrame = (cb) => setTimeout(() => cb(performance.now()), 16);\n")


def main():
    folder = os.path.abspath(sys.argv[1])
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8789
    hold = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    repo = os.path.normcase(os.path.abspath(os.path.join(HERE, '..')))
    if os.path.normcase(folder) == repo or os.path.normcase(folder).startswith(repo + os.sep):
        sys.exit(f'{folder} is inside the repository: give a scratch folder (its web/ is replaced at each run)')
    web = os.path.join(folder, 'web')
    if os.path.exists(web) and not os.path.isfile(os.path.join(web, 'loadorder-frames.js')):
        sys.exit(f'{web} is there and was not made by this script: not replaced')
    shutil.rmtree(web, ignore_errors=True)
    shutil.copytree(server.WEB, web)
    with open(os.path.join(web, 'loadorder-frames.js'), 'w', encoding='utf-8') as f:
        f.write(FRAMES)
    page = os.path.join(web, 'index.html')
    with open(page, encoding='utf-8', newline='') as f:
        html = f.read()
    order = re.findall(r'<script src="([^"]+)"></script>', html)
    late = order[order.index('main.js') + 1:]
    first = f'<script src="{order[0]}"></script>'
    with open(page, 'w', encoding='utf-8', newline='') as f:
        f.write(html.replace(first, '<script src="loadorder-frames.js"></script>' + first, 1))

    server.WEB = web                       # (read by the handler at each request)
    send = server.Handler.send_file

    def held(self, path, store=True):
        name = os.path.basename(path or '')
        if name in late:
            time.sleep(hold * (late.index(name) + 1))
        return send(self, path, store)

    server.Handler.send_file = held
    server.scratch(folder)
    import applog
    applog.start(folder)
    server.serve(port)
    print(f'{len(late)} scripts after main.js held back, {hold:g} s apart: the last comes {len(late) * hold:g} s after '
          f'the page asks for it ({", ".join(late)})')
    print(f'open {server.entry_url()}', flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
