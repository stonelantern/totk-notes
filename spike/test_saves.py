"""Checks where a game and its saves are looked for, on made-up folders: the saves folder the player can choose in the
panel's Game setup (totkfmt saves_override, set_saves, clear_saves, save_root, save_files), the player whose saves the recomp
plays with (its totk.ini: ini_value, save_root, cache_root), a game that moved into a folder of its own (game_at,
gamesetup.game_folder, appstate.game_root) and the folders a player may name for a game, however it was installed (find_games,
gamesetup.game_folder). No game has to run, and nothing is written outside a temporary folder.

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
        check_layouts(os.path.join(tmp, 'layouts'))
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
    check('... nor a whole copy there', t.game_at(old) == game and t.find_games(old) == [game], t.game_at(old))
    # A folder called game that Windows will not open hides nothing beside it.
    shut, listdir = old + '-shut', os.listdir
    files(shut, 'game/something', 'installed/romfs/index.json', 'installed/romfs/romfs.bin', 'installed/totk.exe')

    def refusing(path):
        if os.path.basename(path) == 'game':
            raise PermissionError(13, 'Access is denied', path)
        return listdir(path)
    with patched(os, listdir=refusing):
        check('a folder called game that cannot be opened: the game beside it', t.find_games(shut) == [os.path.join(shut, 'installed')], t.find_games(shut))
        check('... and a folder that cannot be opened itself: none', t.find_games(os.path.join(shut, 'game')) == [])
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


# What a folder holds, as the recomp 0.5.4 leaves it: the setup's own (unpacked from GitHub's zip, or by RecompLauncher), and the
# one it installs the game in.
SETUP = ('TotK-Setup.exe', 'VERSION', 'installer/steps.py', 'python/python.exe', 'data/shader_list.tsv')
INSTALLED = ('totk.exe', 'romfs/index.json', 'romfs/romfs.bin', 'totk-install.json', 'build-kit/installer/steps.py')


def check_layouts(base):
    """The two ways the recomp is installed, and each folder a player may name for it (the player, 2026-12-24). RecompLauncher
    unpacks the setup into a folder of its library and has the game put in game/ inside that. The setup from GitHub is run
    from a folder of its own, which many delete after, and puts the game straight into the empty folder it is given."""
    library, games = os.path.join(base, 'library'), os.path.join(base, 'Games')
    launcher, hand = os.path.join(library, 'totk-pc-recomp'), os.path.join(games, 'TotK')
    play, setup = os.path.join(launcher, 'game'), os.path.join(base, 'Downloads', 'TotK-Setup-0.5.4-windows')
    files(launcher, *SETUP)
    files(play, *INSTALLED)
    files(setup, *SETUP)
    files(hand, *INSTALLED)
    files(library, 'another/another.exe', 'another/romfs/World/Map.bin', 'another/game/data.bin', 'read me.txt')

    def choose(*picks):
        """What comes of the folders picked in the dialog one after another, then Cancel: (the game taken, what the app said,
        what it asked), each question answered No."""
        left, said, asked = list(picks), [], []
        with patched(gamesetup, pick_folder=lambda title: left.pop(0) if left else None,
                     message=lambda text, error=False: said.append(text), ask=lambda text: asked.append(text) or False):
            return gamesetup.game_folder(True), said, asked

    for what, named, game in (("RecompLauncher's: the game's own folder", play, play), ("... the recomp's folder", launcher, play),
                              ("... the launcher's library", library, play), ("by hand: the game's own folder", hand, hand),
                              ('... the folder it was made in', games, hand)):
        check(what, t.find_games(named) == [game] and choose(named) == (game, [], []), (t.find_games(named), choose(named)))
    check('both are known as the setup\'s work, its own folder there or not', t.made_by_setup(play) and t.made_by_setup(hand))

    # The setup's own folder has no game in it, and nothing in it to point the app to by hand.
    game, said, asked = choose(setup, hand)
    check("the setup's folder: said so, and the dialog again", game == hand and len(said) == 1 and setup in said[0] and "setup" in said[0] and not asked,
          (game, said, asked))
    files(launcher + '-new', *SETUP)
    files(launcher + '-new', 'game/totk.ini')
    got = choose(launcher + '-new')
    check('... and the launcher\'s before its game is there', got[0] is None and len(got[1]) == 1 and not got[2], got)
    got = choose(os.path.join(library, 'another'))
    check('another game\'s folder: the question about pointing the app to it, as before', got[0] is None and len(got[2]) == 1, got)

    # Several games in the folder: only the player knows which one they play.
    ultra = os.path.join(library, 'ultratears')
    files(ultra, 'UltraTears.exe', 'data/romfs/index.json', 'data/romfs/romfs.bin')
    check('a library with two: both, by name', t.find_games(library) == [play, ultra], t.find_games(library))
    game, said, asked = choose(library, ultra)
    check('... the player is told, and names one', game == ultra and len(said) == 1 and play in said[0] and ultra in said[0] and not asked, (game, said, asked))
    check('... each found from its own folder as before', choose(launcher) == (play, [], []) and choose(ultra) == (ultra, [], []))
    check('... and none is taken unasked at a start', t.game_at(library) is None and t.game_at(launcher) == play, t.game_at(library))

    # Game files alone may be another game's, whose folder comes first by name.
    alone = os.path.join(games, 'Another Zelda')
    files(alone, 'romfs/Pack/ZsDic.pack.zs', 'another.exe')
    check('files without their program do not stand in a whole game\'s way', t.find_games(games) == [hand] and choose(games) == (hand, [], []), t.find_games(games))
    files(base, 'Files/only/romfs/Pack/ZsDic.pack.zs')
    only = os.path.join(base, 'Files', 'only')
    game, said, asked = choose(os.path.join(base, 'Files'))
    check('... and alone they are asked about', game == only and len(asked) == 1 and 'totk.exe' in asked[0] and t.game_at(os.path.join(base, 'Files')) is None,
          (game, said, asked))

    # Weeping of the Empire's setup keeps its program's folder in game/, one further in.
    weeping = os.path.join(base, 'Weeping')
    program = os.path.join(weeping, 'game', 'TotK-PC-1')
    files(weeping, 'data/romfs.bin', 'data/romfs-index.json', 'game/TotK-PC-1/totk.exe')
    files(program, 'player.txt', data=('env.TOTK_ROMFS_PACK=' + os.path.join(weeping, 'data', 'romfs.bin')).encode())
    check("Weeping of the Empire, from its setup's folder", t.find_games(weeping) == [program], t.find_games(weeping))
    newer = os.path.join(weeping, 'game', 'TotK-PC-2')
    files(newer, 'totk.exe')
    files(newer, 'player.txt', data=('env.TOTK_ROMFS_PACK=' + os.path.join(weeping, 'data', 'romfs.bin')).encode())
    game, said, asked = choose(weeping, newer)
    check('... with two builds of it there, the player names one', t.find_games(weeping) == [program, newer] and game == newer and len(said) == 1, (game, said, asked))

    # A release unpacked into the game's own folder, as the recomp was set up before 0.5 (this PC's until 2026-12-23).
    both = os.path.join(base, 'Both in one')
    files(both, *SETUP, *INSTALLED)
    check('the setup and the game in one folder: the game', choose(both) == (both, [], []), choose(both))

    # A game the player pointed the app to by hand is one of them, its program further in or not.
    port = os.path.join(games, 'Port')
    files(port, 'files/Pack/ZsDic.pack.zs', 'bin/Port.exe')
    t.add_custom({'root': port, 'name': 'Port', 'romfs': os.path.join(port, 'files'), 'exes': ['Port.exe']})
    t._CUSTOM['mtime'] = None
    check('a game pointed to by hand counts beside the recomp', t.find_games(games) == [port, hand], t.find_games(games))

    # The name as it is on the disk, or the same folder would have the app's data built again.
    files(base, 'Spelled/GAME/totk.exe', 'Spelled/GAME/romfs/index.json', 'Spelled/GAME/romfs/romfs.bin')
    check('a folder spelled GAME keeps its spelling', t.find_games(os.path.join(base, 'Spelled')) == [os.path.join(base, 'Spelled', 'GAME')],
          t.find_games(os.path.join(base, 'Spelled')))
    check('no folder, none there, or a file: no game', not any(t.find_games(p) for p in ('', None, os.path.join(base, 'nowhere'), os.path.join(library, 'read me.txt'))))


if __name__ == '__main__':
    sys.exit(main())
