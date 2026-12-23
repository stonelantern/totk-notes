"""The state the app's modules share: the loaded data (STATE: savestate.SaveState, TILES:
tilestore.TileStore), the first run's progress (SETUP), the data folder's files, and which game's saves are shown.
Read as appstate.NAME when used (never `from appstate import`), so that what init_data, scratch and the tests set
is what every module sees."""
import os
import totkfmt as t        # noqa: E402


CACHE = t.DATA


# Whose saves the page shows: those of the game running (the recomp or UltraTears: totkfmt.GAMES, by the folder of
# its program), else of the one that ran last (kept in config.json as last_game), else of the folder chosen at the
# first run. The map's data is built once from the chosen folder's game files: both are TotK 1.4.3.
_LAST_GAME = {'folder': None}


def game_root():
    # (imported here, not at the top: appstate is the state the other modules share and loads first, before them)
    import livegame
    if livegame.LIVE.folder:
        return livegame.LIVE.folder
    if _LAST_GAME['folder'] is None:
        last = t.load_config().get('last_game')
        _LAST_GAME['folder'] = last if last and t.is_recomp(last) else ''
    return _LAST_GAME['folder'] or t.RECOMP


def save_root():
    return t.save_root(game_root())



STATE = None


TILES = None


SETUP = None        # firstrun.Progress while the first run builds the app's data


# The page's settings (pins, legend switches, options: its localStorage keys named totknotes.*), kept in the data
# folder. The page's own storage is tied to the server's address, and the port was a new one at every start (now the same where it is free: APP_PORT), so what the
# page stored was gone at the next start (found 2026-11-09: a pinned kind and a legend switch were both lost). The page
# reads them all before its scripts run and sends each change (web/prefs.js).
PREFS_FILE = os.path.join(t.DATA, 'prefs.json')


# The live layouts the app worked out for game builds it has no table for, by build id (autolayout.py).
LAYOUTS_FILE = os.path.join(t.DATA, 'layouts.json')


GUIDE_FILE = os.path.join(t.DATA, 'guide.json')       # the steps of the experimental-version guide done, by build


# The voice memories (voicememories.py): which are found, the sensor's switch and which file is each one's sound; and the
# player's own sound files, copied (voicefiles.py). Both are the player's: no build of the app's data touches them.
VOICE_FILE = os.path.join(t.DATA, 'voice.json')


VOICE_DIR = os.path.join(t.DATA, 'voices')
