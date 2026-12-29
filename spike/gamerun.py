"""Runs a game by itself for a test (the main recomp's; or an older version's, UltraTears or Weeping of the Empire): in a small
window behind the others, without a sound, on a copy of the saves, its buttons pressed from a file, and ended after a time.
The player goes on using the PC meanwhile, and nothing of theirs changes: the game saves into the copy, its settings are given
for this one run (TOTK_<KEY> wins over totk.ini), the play time is not counted, and the logs of their own runs are put back.
(Its shader caches grow, as in any run; its window took the focus for 4 to 23 s in 3 of 13 runs on 2026-12-24, why is not
known.)

  gamerun.py SCRIPT.txt SECONDS FOLDER [GAME]
      SCRIPT.txt  the buttons (below)
      SECONDS     how long it plays, from the moment the world runs (the recomp's --seconds); 20 s of start come on top
      FOLDER      outside the project: the copy of the saves goes there (FOLDER/profile; one that is there is used again),
                  and all the game says (FOLDER/out.txt); its lines that matter are printed as they come
      GAME        another game's folder, to run that one instead: the recomp of an older version (0.4.0 with game 1.2.1, 0.5.4 with
                  1.1.0, 2026-12-24: all as here; one just set up has no saves, so the main game's profile folder goes into FOLDER
                  first, whose save it takes), UltraTears' or Weeping of the Empire's (the last two paragraphs)

The script, a line for each event (the program's own texts, 0.5.4, 2026-12-24; its TOTK_INPUT_RECORD=<file> writes the same):
  480 A 6                       at a frame, 60 a second from the first picture; held for 6 of them
  @8000 LSTICK 0 32767 1500     milliseconds since the world runs; a stick: x, y (up is +), how long
  # a remark
Buttons: A B X Y L R ZL ZR PLUS MINUS UP DOWN LEFT RIGHT, the sticks LSTICK and RSTICK, and QUICKSAVE and QUICKLOAD.
The newest save is loaded by an A every 90 frames from 480 to 930: the world runs 17 to 21 s after the start, and the
loading screen is gone 6 s after that (a button before then does nothing). Into a shrine: a travel to it lands Link with his
back to its gate, 2 m from it, so LSTICK 0 -32767 for 2200 walks him in, without a button (the player's tip). He can be moved
17 s after a travel is asked for, and 12 s after he walks into a shrine.
To walk him somewhere (2026-12-28): a stick's direction goes by the camera, and a travel lands him at the same place every time, the camera
looking where he does. A turn, 20 s after the travel was asked for or later: the stick towards the new heading for 300 ms (x = 32767 sin a,
y = 32767 cos a, a the angle from the camera's), then ZL for 30 frames, twice, which puts the camera behind him (held for 10 it was not taken 7
times of 26); then the stick straight up, 5.54 units a second. Eight such turns in a row each ended within 3 units of the place meant.
A door: A for 30 frames too, before it (held for 6 it stayed shut in one run of two); the game then walks him in. Give SCRIPT.txt and FOLDER whole, from
the drive on: a path from here is not found, and the game stays at its title.
A run saves into its copy: to begin at the same place again, copy the saves anew.

An app under test reads the copy once its own config.json says so (never the player's):
  "saves": {"<game folder>": {"save": "<FOLDER>\\\\profile\\\\save", "users": null}}

UltraTears (0.4.0, 2026-12-24) runs without any window, its SECONDS count from the program's start, and its SCRIPT.txt is one line of its own
kind: <frame>:<key>, or <frame>:<key>*<frames held>, with commas between. Its keys there are its makers', not its README's: J is A, K is B, I X, U Y,
RETURN +, TAB - (the map), W A S D the left stick. J at 480, 570 and so on to 930 loads the newest save: Link is in the world 28 s after the
start. TOTK_SHOT=<frame>:<file.bmp> in the environment has it write a picture.

Weeping of the Empire (game 1.0.0, its commit 8c61da913, 2026-12-24): its SECONDS count from the program's start too, and the copy is
FOLDER/data/userdata, with its settings beside it. Its SCRIPT.txt is one line again: <button>@<frame>, or <button>@<frame>:<frames held>, or
<button>@<frame>+<every>x<times>, with commas between (LUP LDOWN LLEFT LRIGHT are the left stick). It draws about 30 frames a second here, not
evenly, so what must come at a moment goes into FOLDER/ctl.txt while it runs, a line each: "press A 0.1" (seconds held), "stick L 0 -1" and
"stick L 0 0". An A every 1.6 s until the world is there loads the newest save: Link is in it 17 to 40 s after the start.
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
ULTRATEARS = {'TOTK_HEADLESS': '1', 'TOTK_AUDIO_OFF': '1', 'TOTK_FPS_LIMIT': '60', 'TOTK_OUTPUT_RES': '1280x720'}
# Weeping of the Empire's: lines of its settings.ini (None: left out), and its environment.
WEEPING_INI = {'display.window_mode': 'windowed', 'display.window_size': '960x540', 'display.window_pos': None, 'display.last_monitor': None,
               'display.fps_cap': '60', 'game.pause_unfocused': '0', 'game.discord': '0', 'launcher.auto_update': '0'}
WEEPING = {'TOTK_NO_FOCUS': '1', 'TOTK_AUDIO': 'null', 'TOTK_PAUSE_HOLD': '0', 'TOTK_DISCORD': '0', 'TOTK_PRIORITY': 'normal'}
SAID = ('mount save:', 'world clock starts', 'input: script', 'input script:', 'quicksave:', 'the focus', 'FATAL', 'device lost', 'exiting', 'rt_trap', '[ctl]',
        'TOTK_CTL: ignored')
LATE = 60            # seconds past its time after which it is ended from here
SURE = 25            # seconds after which it must have said that it saves into the copy (2 to 11 s, 2026-12-24); and before its world runs, where
                     # it says when that is


def weeping(game, folder):
    """Weeping of the Empire's environment and the folder it runs in, as its launcher gives them (player.txt beside its program), with the
    copy's data folder: its settings.ini, the player's but for WEEPING_INI, and userdata, the saves."""
    data, user = os.path.join(folder, 'data'), os.path.join(os.environ['APPDATA'], 'nxrecomp', 'TotK-engine')
    with open(os.path.join(user, 'settings.ini'), encoding='utf8') as f:
        lines = f.readlines()
    with open(os.path.join(data, 'settings.ini'), 'w', encoding='utf8') as f:
        for line in lines:
            key = line.split('#')[0].split('=')[0].strip()
            if key not in WEEPING_INI:
                f.write(line)
            elif WEEPING_INI[key]:
                f.write(f'{key} = {WEEPING_INI[key]}\n')
    with open(os.path.join(game, 'player.txt'), encoding='utf8') as f:      # (as it stands: totkfmt.player_file takes quotes off)
        given = dict(line.rstrip('\n').partition('=')[::2] for line in f)
    env = {'TOTK_USERDATA': os.path.join(data, 'userdata'), 'TOTK_IMG': given['img'], 'TOTK_ROMFS': given['romfs'], 'TOTK_OVERLAY': given['overlay'],
           'TOTK_MODS_DIR': os.path.join(game, 'mods'), 'TOTK_AMIIBO_DIR': os.path.join(game, 'amiibo'),
           'TOTK_PRECOMPILE_SEED': os.path.join(game, 'cache-seed'), 'TOTK_CRASH_DIR': os.path.join(folder, 'crashes'),
           'TOTK_PC_SHOT_DIR': os.path.join(folder, 'shots'), 'NXR_LAUNCHER_RESTART': os.path.join(folder, 'restart.env'),
           'TOTK_CTL': os.path.join(folder, 'ctl.txt'), **{k[4:]: v for k, v in given.items() if k.startswith('env.')}, **WEEPING}
    for d in (env['TOTK_CRASH_DIR'], env['TOTK_PC_SHOT_DIR']):
        os.makedirs(d, exist_ok=True)
    open(env['TOTK_CTL'], 'w').close()
    return env, os.path.join(os.environ['LOCALAPPDATA'], 'nxrecomp', 'TotK-engine', 'run')


def put_back(logs, kept):
    """The game's logs as they were before the run: what the run changed or took away comes back first, then what it added goes (files
    alone: no game here makes a folder among them, and one that did would be looked at by hand)."""
    shutil.copytree(kept, logs, dirs_exist_ok=True)
    for n in set(os.listdir(logs)) - set(os.listdir(kept)):
        if os.path.isfile(os.path.join(logs, n)):
            os.remove(os.path.join(logs, n))


def main():
    if len(sys.argv) not in (4, 5):
        sys.exit(__doc__)
    script, seconds, folder = os.path.abspath(sys.argv[1]), int(sys.argv[2]), os.path.abspath(sys.argv[3])
    game = sys.argv[4] if len(sys.argv) == 5 else t.RECOMP
    if not game or not t.is_recomp(game):
        sys.exit('no game folder found')
    name = t.game_of(game)['name']
    ultra, weeps = name == 'UltraTears', name == t.WEEPING['name']
    if any(t.game_pids()):
        sys.exit('a game is running already')
    if os.path.normcase(folder).startswith(os.path.normcase(os.path.dirname(HERE)) + os.sep):
        sys.exit('the copy of the saves belongs outside the project')
    copy = os.path.join(folder, 'data', 'userdata') if weeps else os.path.join(folder, 'profile')
    if not os.path.isdir(copy):
        shutil.copytree(os.path.dirname(t.save_root(game)), copy)
    # (0.4.0 keeps the logs of the last five runs, 0.5.4 the last one's)
    logs, kept = os.path.join(game, 'logs'), os.path.join(folder, 'last_logs')
    had = os.path.isdir(logs)
    if had:
        shutil.rmtree(kept, ignore_errors=True)
        shutil.copytree(logs, kept)
    out, cwd = os.path.join(folder, 'out.txt'), game
    if ultra or weeps:
        with open(script, encoding='utf8') as f:
            line = f.read().strip()
    if ultra:
        command, settings = [os.path.join(game, 'UltraTears.exe')], {**ULTRATEARS, 'TOTK_INPUT_SCRIPT': line}
    elif weeps:
        command, (settings, cwd) = [os.path.join(game, 'totk.exe')], weeping(game, folder)
        settings['TOTK_PRESS'] = line
    else:
        command, settings = [os.path.join(game, 'totk.exe'), '--profile', copy, '--seconds', str(seconds)], {**SETTINGS, 'TOTK_INPUT_SCRIPT': script}
    start, seen, sure = time.time(), 0, False
    with open(out, 'wb') as f:
        run = subprocess.Popen(command, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
                               env={**os.environ, **settings, **({} if weeps else {'TOTK_PROFILE_DIR': copy})})
    print(f'started, pid {run.pid}', flush=True)
    try:
        while run.poll() is None and time.time() - start < seconds + (0 if ultra or weeps else LATE):
            time.sleep(0.5)
            with open(out, 'rb') as f:
                f.seek(seen)
                text = f.read()
            text = text[:text.rfind(b'\n') + 1]
            seen += len(text)
            for line in text.decode('utf8', 'replace').splitlines():
                if any(s in line for s in SAID):
                    print(f'{time.time() - start:6.1f}  {line[:200]}', flush=True)
                if 'world clock starts' in line and not sure:
                    sys.exit('it has not said which saves it uses: ended')
                if 'mount save:' in line and not sure:
                    sure = os.path.normcase(copy).replace('\\', '/') in os.path.normcase(line).replace('\\', '/')
                    if not sure:
                        sys.exit('that is not the copy of the saves: ended')
            if not sure and time.time() - start > SURE:
                sys.exit('it has not said which saves it uses: ended')
    finally:
        if run.poll() is None:
            run.kill()
        print(f'{time.time() - start:6.1f}  ended, code {run.wait()}', flush=True)
        if had:
            time.sleep(0.5)
            put_back(logs, kept)


if __name__ == '__main__':
    main()
