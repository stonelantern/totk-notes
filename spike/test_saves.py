"""Checks the saves folder the player can choose in the panel's Game setup (totkfmt saves_override, set_saves, clear_saves,
save_root, save_files) on made-up folders: no game has to run, and nothing is written outside a temporary folder.

  test_saves.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done, patched, scratch  # noqa: E402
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


if __name__ == '__main__':
    sys.exit(main())
