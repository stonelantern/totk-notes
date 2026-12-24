"""Checks where a game and its saves are looked for, on made-up folders: the saves folder the player can choose in the
panel's Game setup (totkfmt saves_override, set_saves, clear_saves, save_root, save_files), the player whose saves the recomp
plays with (its totk.ini: ini_value, save_root, cache_root) and a game that moved into a folder of its own (game_at,
gamesetup.game_folder, appstate.game_root). No game has to run, and nothing is written outside a temporary folder.

  test_saves.py     runs every check; exit code 1 if one fails
"""
import os
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done, patched, scratch  # noqa: E402
import appstate  # noqa: E402
import gameassets  # noqa: E402
import gamesetup  # noqa: E402
import savestate  # noqa: E402
import totkfmt as t  # noqa: E402

def slot(base, *parts):
    d = os.path.join(base, *parts, 'slot_01')
    os.makedirs(d)
    with open(os.path.join(d, 'progress.sav'), 'wb') as f:
        f.write(b'x')


def main():
    # The config in a folder of its own, removed after, and the real config.json's name put back (audit T-4).
    with scratch() as tmp, patched(t, CONFIG=os.path.join(tmp, 'config.json')):
        t._CUSTOM['mtime'] = None
        checks(tmp)
        check_players(os.path.join(tmp, 'players'))
        check_moved(os.path.join(tmp, 'moved'))
    t._CUSTOM['mtime'] = None
    done()


def checks(tmp):
    game = os.path.join(tmp, 'game')
    os.makedirs(game)
    auto = os.path.join(game, 'profile', 'save')
    slot(auto, 'user1')
    check('no choice: the game\'s own place', t.save_root(game) == auto, t.save_root(game))
    check('no choice: its saves found', len(t.save_files(game)) == 1, t.save_files(game))
    check('no choice: nothing overridden', t.saves_override(game) is None)

    # a folder with the slots directly in it ('save'), and one with a user folder
    direct = os.path.join(tmp, 'elsewhere', 'save')
    slot(direct)
    slot(direct, '__x')                     # (a second slot_01 under a folder: not a slot of the direct layout)
    found = t.find_saves(os.path.join(tmp, 'elsewhere'))
    check('find_saves: slots directly in a folder named save', found == {'save': direct, 'users': False}, found)
    t.set_saves(game, found)
    check('chosen: the chosen folder is the saves\'', t.save_root(game) == direct, t.save_root(game))
    check('chosen: the slots directly in it are found, not the user folder\'s', len(t.save_files(game)) == 1, t.save_files(game))
    check('chosen: the override says so', t.saves_override(game)['save'] == direct)
    check('chosen: the same folder spelt another way is the same game', t.saves_override(game.upper() if os.name == 'nt' else game) is not None)

    userdir = os.path.join(tmp, 'saves2')
    slot(userdir, 'u1')
    slot(userdir, 'u2')
    found = t.find_saves(userdir)
    check('find_saves: a user folder of slots', found and found['users'] is None and found['save'] == userdir, found)
    t.set_saves(game, found)
    check('chosen again: replaces the first choice', t.save_root(game) == userdir and len(t.save_files(game)) == 2, t.save_files(game))

    # the folder is gone: back to the game's own place
    import shutil
    shutil.rmtree(userdir)
    check('a chosen folder that is gone: the automatic place again', t.save_root(game) == auto and t.saves_override(game) is None, t.save_root(game))

    # a folder with the slots directly in it that is not called save: itself, not its parent with its neighbours' slots
    backups = os.path.join(tmp, 'profile', 'save-backup')
    slot(backups, 'dated-1')
    slot(backups, 'dated-2')
    one = os.path.join(backups, 'dated-1')
    check('chosen_saves: a folder whose slots are directly in it is used as it is', t.chosen_saves(one) == {'save': one, 'users': False}, t.chosen_saves(one))
    t.set_saves(game, t.chosen_saves(one))
    check("its own slots only, not the neighbours' ones", len(t.save_files(game)) == 1, t.save_files(game))
    check('a folder of user folders is searched as before', t.chosen_saves(backups) == {'save': backups, 'users': None}, t.chosen_saves(backups))
    check('a folder with no saves: none', t.chosen_saves(tmp + os.sep + 'nothing') is None)

    t.set_saves(game, {'save': direct, 'users': False})
    check('cleared: says it had one', t.clear_saves(game) is True)
    check('cleared: the automatic place', t.save_root(game) == auto)
    check('cleared twice: says it had none', t.clear_saves(game) is False)


def files(folder, *names, data=b'x'):
    for n in names:
        p = os.path.join(folder, *n.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)


def check_players(game):
    """The recomp's four players (0.5.4): the menu writes the one chosen into totk.ini as profile_dir, profile for Player 1
    and profile/player-2 to profile/player-4 for the others (the words in its program), a path from totk.exe's folder; a
    key is read in any case, its last line counts, and an empty value is as good as none (its runtime/cfg.h)."""
    files(game, 'romfs/index.json', 'romfs/romfs.bin', 'totk.exe')
    slot(game, 'profile', 'save', 'user1')
    slot(game, 'profile', 'player-2', 'save', 'user1')
    slot(game, 'profile', 'player-2', 'save', 'user2')
    one, two = os.path.join(game, 'profile'), os.path.join(game, 'profile', 'player-2')
    at = [1000]

    def ini(text):
        files(game, 'totk.ini', data=text.encode())
        at[0] += 1
        os.utime(os.path.join(game, 'totk.ini'), (at[0], at[0]))        # (written again within the clock's tick)
        return t.save_root(game), t.cache_root(game)

    def of(folder):
        return os.path.join(folder, 'save'), os.path.join(folder, 'cache')

    check('no totk.ini: Player 1', (t.save_root(game), t.cache_root(game)) == of(one), t.save_root(game))
    got = ini('[files]\r\n# profile_dir = profile/player-3\r\n; profile_dir = profile/player-4\r\nfps_limit = 60\r\n')
    check('a totk.ini that only names it in comments: Player 1', got == of(one), got)
    got = ini('[files]\nprofile_dir = profile/player-2\n')
    check('Player 2: that folder\'s saves and cache', got == of(two), got)
    check('... and its slots', len(t.save_files(game)) == 2 and all('player-2' in p for p in t.save_files(game)), t.save_files(game))
    got = ini('PROFILE_DIR=profile\\player-2\n')
    check('... the key in capitals, no spaces, a backslash', got == of(two), got)
    got = ini('profile_dir = profile/player-2\nprofile_dir = profile\n')
    check('back to Player 1: the last line counts', got == of(one), got)
    # (what counts, as the recomp's own setup reads the file: build-kit/installer/ini.py)
    got = ini('profile_dir = profile/player-2\n[files]\nprofile_dir =\n')
    check('an empty value after it does not count', got == of(two), got)
    got = ini('profile_dir =\nprofile_dir = ""\n')
    check('an empty value alone is none', got == of(one) and t.ini_value(game, 'profile_dir') is None, got)
    got = ini('profile_dir = "profile/player-2"\n')
    check('a value in quotes', got == of(two), got)
    got = ini('profile_dir = profile\nTOTK_PROFILE_DIR = profile/player-2\n')
    check('the key with the prefix it has outside the file', got == of(two), got)
    got = ini('profile_dir = profile/player-4\n')
    check('a player who has not played yet: no saves, not another\'s', got == of(os.path.join(one, 'player-4')) and not t.save_files(game), got)
    away = os.path.join(game, 'far', 'away')
    got = ini('profile_dir = ' + away + '\n')
    check('a full path of the player\'s own', got == of(away), got)
    # The player's own pictures (album, Compendium) are those of the save shown, a save looked through before too.
    st = savestate.SaveState.__new__(savestate.SaveState)
    st.lock, st.cache, st.bases, st.base, st.played, st.played_how = threading.Lock(), {}, {}, None, None, None
    st.evaluate, read, folders = lambda p: read.append(p) or {}, [], []
    os.utime(os.path.join(two, 'save', 'user1', 'slot_01', 'progress.sav'), (2e9, 2e9))       # (Player 2 has two; this one the newest)
    with patched(appstate, game_root=lambda: game):
        for who in ('profile', 'profile/player-2', 'profile'):
            ini('profile_dir = ' + who + '\n')
            st.progress()
            folders.append(st.user_dir)
    check('the album follows the player there and back', folders == [os.path.join(x, 'save', 'user1') for x in (one, two, one)] and len(read) == 2,
          (folders, read))
    t.set_saves(game, {'save': os.path.join(two, 'save'), 'users': None})
    check('the saves folder chosen in the app goes first', t.save_root(game) == os.path.join(two, 'save'), t.save_root(game))
    t.clear_saves(game)
    os.remove(os.path.join(game, 'totk.ini'))
    check('the file gone: Player 1 again', (t.save_root(game), t.cache_root(game)) == of(one), t.save_root(game))
    # (UltraTears keeps its saves elsewhere, whatever a totk.ini beside it says)
    other = game + '-ultra'
    files(other, 'data/romfs/index.json', 'data/romfs/romfs.bin', 'UltraTears.exe')
    files(other, 'totk.ini', data=b'profile_dir = profile/player-2\n')
    check('another recomp is not asked', t.save_root(other) == os.path.join(other, 'userdata', 'save'), t.save_root(other))
    # the output size a build's picture is drawn at, a fifth of it, from the same file
    with patched(appstate, game_root=lambda: game):
        ini('output_res = 1280x720\n')
        a = gameassets.build_picture_size()
        ini('# output_res = 640x360\n')
        b = gameassets.build_picture_size()
        ini('output_res = display\n')
        c = gameassets.build_picture_size()
    check('the output size: set, not set, not a size', (a, b, c) == ([256, 144], [384, 216], [384, 216]), (a, b, c))


def check_moved(old):
    """A recomp's folder whose game is in a folder of its own today (RecompLauncher's game/)."""
    game = os.path.join(old, 'game')
    files(old, 'VERSION', 'TotK-Setup.exe', 'installer/steps.py', 'data/shader_list.tsv')
    check('no game in it or below it: none', t.game_at(old) is None and t.game_at('') is None and t.game_at(None) is None)
    files(old, 'game/romfs/index.json', 'game/romfs/romfs.bin')
    check('game files without their program: not taken unasked', t.game_at(old) is None, t.game_at(old))
    files(old, 'game/totk.exe')
    check('the game in a folder of its own is found from the old one', t.game_at(old) == game, t.game_at(old))
    check('... and from itself', t.game_at(game) == game)
    files(old, 'backup/romfs/index.json', 'backup/romfs/romfs.bin')
    check('... not its files kept in another folder, first by name', t.game_at(old) == game, t.game_at(old))
    files(old, 'backup/totk.exe')
    check('... nor a whole copy there', t.game_at(old) == game and t.find_game(old) == game, t.game_at(old))
    # A folder called game that Windows will not open hides nothing beside it.
    shut, listdir = old + '-shut', os.listdir
    files(shut, 'game/something', 'installed/romfs/index.json', 'installed/romfs/romfs.bin', 'installed/totk.exe')

    def refusing(path):
        if os.path.basename(path) == 'game':
            raise PermissionError(13, 'Access is denied', path)
        return listdir(path)
    with patched(os, listdir=refusing):
        check('a folder called game that cannot be opened: the game beside it', t.find_game(shut) == os.path.join(shut, 'installed'), t.find_game(shut))
        check('... and a folder that cannot be opened itself: none', t.find_game(os.path.join(shut, 'game')) is None)
    asked = []
    with patched(gamesetup, pick_folder=lambda title: asked.append(title), running_game_folder=lambda: None), \
            patched(os, environ={k: v for k, v in os.environ.items() if k != 'TOTK_RECOMP'}):
        with t.editing_config() as cfg:
            cfg['recomp'] = cfg['last_game'] = old
        check('the app starts with it, without asking', gamesetup.game_folder() == game and not asked, asked)
        with patched(appstate, _LAST_GAME={'folder': None}), patched(t, RECOMP='elsewhere'):
            check('... and shows its saves, as the game that ran last', appstate.game_root() == game, appstate.game_root())
        files(old, 'romfs/index.json', 'romfs/romfs.bin')
        check('a folder that still holds the game stays the game\'s', gamesetup.game_folder() == old and t.game_at(old) == old)
        with t.editing_config() as cfg:
            cfg['recomp'] = os.path.join(old, 'installer')
        check('a folder with no game: the player is asked', gamesetup.game_folder() is None and len(asked) == 1, asked)


if __name__ == '__main__':
    sys.exit(main())
