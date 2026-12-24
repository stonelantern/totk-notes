"""Runs the main recomp's game by itself for a test: in a small window behind the others, without a sound, on a copy of the
saves, its buttons pressed from a file, and ended after a time. The player goes on using the PC meanwhile, and nothing of
theirs changes: the game saves into the copy, its settings are given for this one run (TOTK_<KEY> wins over totk.ini),
the play time is not counted, and the log of their own last run is put back. (Its shader caches grow, as in any run; its
window took the focus for 4 to 23 s in 3 of 13 runs on 2026-12-24, why is not known.)

  gamerun.py SCRIPT.txt SECONDS FOLDER
      SCRIPT.txt  the buttons (below)
      SECONDS     how long it plays, from the moment the world runs (the recomp's --seconds); 20 s of start come on top
      FOLDER      outside the project: the copy of the saves goes there (FOLDER/profile; one that is there is used again),
                  and all the game says (FOLDER/out.txt); its lines that matter are printed as they come

The script, a line for each event (the program's own texts, 0.5.4, 2026-12-24; its TOTK_INPUT_RECORD=<file> writes the same):
  480 A 6                       at a frame, 60 a second from the first picture; held for 6 of them
  @8000 LSTICK 0 32767 1500     milliseconds since the world runs; a stick: x, y (up is +), how long
  # a remark
Buttons: A B X Y L R ZL ZR PLUS MINUS UP DOWN LEFT RIGHT, the sticks LSTICK and RSTICK, and QUICKSAVE and QUICKLOAD.
The newest save is loaded by an A every 90 frames from 480 to 930: the world runs 17 to 21 s after the start, and the
loading screen is gone 6 s after that (a button before then does nothing). Into a shrine: a travel to it lands Link with his
back to its gate, 2 m from it, so LSTICK 0 -32767 for 2200 walks him in, without a button (the player's tip). He can be moved
17 s after a travel is asked for, and 12 s after he walks into a shrine.

An app under test reads the copy once its own config.json says so (never the player's):
  "saves": {"<game folder>": {"save": "<FOLDER>\\\\profile\\\\save", "users": null}}
"""
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import totkfmt as t         # noqa: E402

SETTINGS = {'TOTK_BACKGROUND_WINDOW': '1', 'TOTK_ASSUME_FOCUS': '1', 'TOTK_AUDIO': 'none', 'TOTK_FULLSCREEN': '0', 'TOTK_WINDOW_SIZE': '960x540',
            'TOTK_OUTPUT_RES': '1920x1080', 'TOTK_FPS_LIMIT': '60', 'TOTK_PERF_OVERLAY': 'none', 'TOTK_QUICKSAVE': '1'}
SAID = ('fs mount save:', 'world clock starts', 'input: script', 'quicksave:', 'the focus', 'FATAL', 'device lost', 'exiting')
LATE = 60            # seconds past its time after which it is ended from here


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    script, seconds, folder = os.path.abspath(sys.argv[1]), int(sys.argv[2]), os.path.abspath(sys.argv[3])
    game = t.RECOMP
    if not game or not t.is_recomp(game):
        sys.exit('no game folder found')
    if any(t.game_pids()):
        sys.exit('a game is running already')
    if os.path.normcase(folder).startswith(os.path.normcase(os.path.dirname(HERE)) + os.sep):
        sys.exit('the copy of the saves belongs outside the project')
    copy = os.path.join(folder, 'profile')
    if not os.path.isdir(copy):
        shutil.copytree(os.path.dirname(t.save_root(game)), copy)
    log, kept = os.path.join(game, 'logs', 'totk.log'), os.path.join(folder, 'last_run.log')
    if os.path.isfile(log):
        shutil.copy2(log, kept)
    out = os.path.join(folder, 'out.txt')
    start, seen, sure = time.time(), 0, False
    with open(out, 'wb') as f:
        run = subprocess.Popen([os.path.join(game, 'totk.exe'), '--profile', copy, '--seconds', str(seconds)], cwd=game, stdout=f, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
                               env={**os.environ, **SETTINGS, 'TOTK_PROFILE_DIR': copy, 'TOTK_INPUT_SCRIPT': script})
    print(f'started, pid {run.pid}', flush=True)
    try:
        while run.poll() is None and time.time() - start < seconds + LATE:
            time.sleep(0.5)
            with open(out, 'rb') as f:
                f.seek(seen)
                text = f.read()
            text = text[:text.rfind(b'\n') + 1]
            seen += len(text)
            for line in text.decode('utf8', 'replace').splitlines():
                if any(s in line for s in SAID):
                    print(f'{time.time() - start:6.1f}  {line[:200]}', flush=True)
                if 'fs mount save:' in line and not sure:
                    sure = os.path.normcase(copy).replace('\\', '/') in os.path.normcase(line).replace('\\', '/')
                    if not sure:
                        sys.exit('that is not the copy of the saves: ended')
    finally:
        if run.poll() is None:
            run.kill()
        print(f'{time.time() - start:6.1f}  ended, code {run.wait()}', flush=True)
        if os.path.isfile(kept):
            shutil.move(kept, log)


if __name__ == '__main__':
    main()
